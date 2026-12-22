/*
 * The experimental reconstruction engine (A3 Phase 2, docs/design/mt-phase2-design.md):
 * an act as a tree of units with real text, amendment events applied in a deterministic
 * order, atomically per instruction, with exact preconditions, and every unit's certainty.
 *
 * The reference semantics is formal/lifecycle (Lifecycle.lean); this file follows its
 * definitions (LifecycleDefs.lean) name for name where it can:
 *
 *   preOp    ap_pre       the preconditions and refusal codes (design § 4)
 *   effOp    ap_effect    an operation's effect on the target's subtree
 *   aApply   apply_unit   values, certainty, resolution and history of one operation
 *   tryG     try_group    one instruction, operation by operation
 *   estepG   step_group   held instructions, unresolved times, refusals
 *   stepBlock step_block  one date and phase, with the commutation check
 *   run      cik_ap_run   every event effective by a date
 *
 *   initO    cik_ap_state_own   possible owners of disputed words (notes of 2026-12-18)
 *   fullDet  cik_ap_full_det    a unit's full text determined
 *
 * Beyond the model (tested by test/test_apply.c): real texts with scopes (the whole subtree,
 * opening words, closing words, a sentence, a title), target ranges and lists expanded at
 * application time, payloads split into subtrees by the structural splitter at the unit
 * boundaries cik_ap_payload_bounds finds (refusals AP_R_LABEL, AP_R_BOUNDARY), a subtitle's
 * payload with its sections applied as a compound (refusal AP_R_COMPOUND), the context check
 * (refusal AP_R_CONTEXT, skipped with a note when the parent is uncertain). The splitter's
 * ownership evidence is checked against the model's shapes (LifecycleDefs.lean, `shSplit`) by
 * the `own` tables; each payload unit's ownership comes from the same splitter.
 *
 * Addresses. A unit is a path of (kind, label): "§ 9 (2) a) aa)" is section 9, paragraph 2,
 * point a, subpoint aa; containers (part, chapter, subtitle) are numbered across the act and
 * stand alone ("alcím:87"); the act itself is the empty path. A label is the unit's number or
 * letters without punctuation ("9", "44/A", "2a", "a", "ab", "3").
 *
 * Dates are yyyymmdd numbers; 0 is an unresolved time.
 *
 * Internal and experimental: no public header, no ABI. Allocation through the injected
 * allocator, checked sizes, recoverable errors (cik_fail).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_APPLY_H
#define CIK_APPLY_H

#include "../core/internal.h"

#define AP_DEPTH_MAX 8u
#define AP_LABEL_MAX 16u
#define AP_TEXT_MAX (64u << 20) /* one unit's text, and one payload */
#define AP_NODES_MAX 200000u
#define AP_EVENTS_MAX 200000u

typedef enum {
    AP_K_ROOT = 0,
    AP_K_PART,
    AP_K_CHAPTER,
    AP_K_SUBTITLE,
    AP_K_SECTION,
    AP_K_PARAGRAPH,
    AP_K_POINT,
    AP_K_SUBPOINT,
    AP_K_KINDS
} ap_kind;

typedef struct {
    uint8_t kind;
    char label[AP_LABEL_MAX];
} ap_step;

typedef struct {
    uint8_t n;
    ap_step s[AP_DEPTH_MAX];
} ap_addr;

/* Parses a canonical address: "§ 9 (2) a) aa)", "§ 44/A (1)", "§ 9 3.", "alcím:87" or
 * "alcim:87", "fejezet:XII", "rész:1" or "resz:1"; "" is the act. False when malformed. */
bool cik_ap_addr_parse(const char *s, size_t n, ap_addr *out);
/* The canonical string into buf[0..cap); its length, or 0 when it does not fit. */
size_t cik_ap_addr_format(const ap_addr *a, char *buf, size_t cap);
bool cik_ap_addr_eq(const ap_addr *a, const ap_addr *b);
/* p is a prefix of a: a lies in p's subtree, or is p. */
bool cik_ap_prefix(const ap_addr *p, const ap_addr *a);
/* The order of two labels of one kind: numbers by value then suffix ("2" < "2a" < "3";
 * "44" < "44/A" < "45"), letters by bytes; -1, 0 or 1. */
int cik_ap_label_cmp(const char *a, const char *b);

/* ---- the structural splitter ------------------------------------------------------------- */

typedef struct {
    size_t b, e;
} ap_span;

/* One unit of a split: its own text (label and words before its first child), its closing
 * text (after its last child, when the evidence gives it the words there), its title
 * (containers), its depth below the split's root (0 is the root) and its children, in
 * document order. */
typedef struct {
    uint8_t kind;
    char label[AP_LABEL_MAX];
    uint32_t depth;
    uint32_t parent; /* index in the split; the root's is UINT32_MAX */
    ap_span text, close, title;
    bool has_title;
    bool possible_close; /* a unit above a list's end that may own the words there as its
                            closing words, without evidence that it does */
    uint32_t own_top;    /* its own text is disputed: the piece of the chain's outermost
                            possible owner; UINT32_MAX when its own text is established */
    uint32_t own_n;      /* the number of possible owners of the disputed words */
} ap_piece;

/* Why a list's end has the owner it has (notes of 2026-12-18). A chain is a list's last
 * descendant (the leaf) and the units above it whose last child it lies in, up to the
 * outermost with opening words of its own; words after the leaf's first line (one-line
 * texts: after its first word) may be its own or closing words of any unit of the chain. */
typedef enum {
    AP_OWN_ONE_LINE = 0, /* the leaf has one line: the words are its own */
    AP_OWN_ONE_WORD,     /* one-line text, the leaf has one word: no closing words */
    AP_OWN_NO_OPENING,   /* no unit above the leaf has opening words: no closing words */
    AP_OWN_BLOCK_BREAK,  /* a short line, then a line in lower case: a new block, closing
                            words; established when one unit above can own them */
    AP_OWN_UNDECIDED     /* every unit of the chain may own them */
} ap_own_evidence;

typedef struct {
    uint32_t leaf, top; /* pieces: the chain's last descendant and its outermost owner */
    uint32_t owner;     /* the established owner, UINT32_MAX when disputed */
    uint32_t n;         /* possible owners (1 when established) */
    ap_span span;       /* the words in question (empty when none) */
    uint8_t evidence;   /* ap_own_evidence */
} ap_frag;

/* Named non-normative matter of an act split (--split): "front" (the act's title and
 * enacting words before the first unit), "footnote_marker", "footnote", "signature". */
typedef struct {
    char name[24];
    ap_span span;
} ap_named;

typedef enum {
    AP_SPLIT_OK = 0,
    AP_SPLIT_AMBIGUOUS,  /* a label could start a unit at two places */
    AP_SPLIT_NO_LABEL,   /* the text does not start with a label of the unit's kind */
    AP_SPLIT_ACCOUNTING, /* a byte is unassigned or assigned twice (an engine defect) */
    AP_SPLIT_SEQUENCE    /* labels out of sequence */
} ap_split_status;

typedef struct {
    ap_piece *p;
    size_t n, cap;
    ap_named *named;
    size_t nnamed, capnamed;
    ap_frag *frag; /* every chain ending a list, in document order */
    size_t nfrag, capfrag;
    ap_split_status status;
    size_t at;     /* the byte the status names */
    char why[160]; /* what the status names, in words */
} ap_split;

/* Splits a unit of the given kind (its text starts with its own label) into its own text and
 * children at its next levels, recursively, and checks that the pieces account for every
 * byte exactly once. AP_K_ROOT splits a whole act (containers, sections, named matter).
 * Returns CIK_OK with out->status set (AP_SPLIT_OK, or the refusal and where); an error only
 * for memory or limits. Free with cik_ap_split_free. */
cik_status cik_ap_split(const cik_alloc *a, uint8_t kind, const char *text, size_t n,
                        ap_split *out);
/* cik_ap_split with the line starts the caller gives (A3 Phase 2.3, payload line evidence):
 * ls[p] != 0 when a line starts at byte p of a flat text (ls holds n bytes; NULL: the text's own
 * line breaks, cik_ap_split). A unit may start only at a given line start, and a lettered list
 * may then take the label-sequence gap; the ownership evidence still reads only the text's own
 * line breaks. Not for AP_K_ROOT (ls is ignored there). */
cik_status cik_ap_split_lines(const cik_alloc *a, uint8_t kind, const char *text, size_t n,
                              const uint8_t *ls, ap_split *out);
void cik_ap_split_free(const cik_alloc *a, ap_split *s);
/* The label-sequence gap (formal/structure): b may follow a in a lettered list read at line
 * starts although a letter is skipped: "p" -> "r" or "v" -> "x" (single letters only). */
bool cik_ap_seq_gap(const char *a, const char *b);
/* The splitter's successor relation (labels of one sequence; keep: the bytes of a point's prefix
 * a subpoint's labels carry); with `gap`, also the label-sequence gap. */
bool cik_ap_successor(const char *a, const char *b, size_t keep, bool gap);

/* Date context of a numbered point's label at byte p (formal/structure): the word before it is
 * a month name. AP_DATE_DAY when the label does not start a line (an ordinal day: never a
 * label), AP_DATE_AMBIGUOUS when it starts one (the split abstains), else AP_DATE_NONE. */
enum { AP_DATE_NONE = 0, AP_DATE_DAY = 1, AP_DATE_AMBIGUOUS = 2 };

int cik_ap_date_context(const char *t, size_t p, bool line_start);
/* The accounting check alone: every byte of [0, n) in exactly one span of s. */
bool cik_ap_split_accounts(const ap_split *s, size_t n, size_t *bad);
/* The label the text starts with for a unit of the kind ("9" for "9. § …", "2a" for
 * "(2a) …", "b" for "b) …", "87" for a subtitle "87. …"); its length, 0 when none. */
size_t cik_ap_leading_label(uint8_t kind, const char *t, size_t n, char *label, size_t *used);

/* ---- payload boundaries ------------------------------------------------------------------ */

#define AP_PAY_UNITS_MAX 512u

typedef enum {
    AP_PB_OK = 0,
    AP_PB_NO_LABEL,  /* the payload does not start with a label of the kind */
    AP_PB_LABEL,     /* a unit start whose label the expectation does not name */
    AP_PB_AMBIGUOUS, /* a label that can be read both as a unit start and as a reference, or
                        a label that could start a unit at two places */
    AP_PB_LIMIT      /* more than AP_PAY_UNITS_MAX units */
} ap_pb_status;

typedef enum {
    AP_PB_LIST = 0, /* the units are the labels expect[0..k), in order */
    AP_PB_RANGE,    /* successive labels from the first up to range_to */
    AP_PB_CHAIN     /* sections inside a container's payload: successive labels from the
                       first found after `from` (no unit at the payload's start) */
} ap_pb_mode;

/* The top-level unit starts of a payload of units of a kind (design § 10).
 *
 * A candidate is a label of the kind where a unit may start (at a line start in a multi-line
 * payload, after white space in a single-line one), outside „…”. It is a reference, not a
 * unit start, when the word before makes it one (an article or "§"; for paragraphs and
 * sections also a conjunction, a dash or "szerinti"; for points "bekezdés…") or the words
 * after do ("bekezdés…", "pont…", "§", "alpont"…, also after joined labels: "(2) és (4)
 * bekezdése"). A reference whose preceding text ends a sentence or clause (".", ":", ";") can
 * be read both ways: ambiguous. Every other candidate must be the next expected label, or a
 * subpoint of the current point; an expected label at a second place, or an ambiguous
 * candidate, is AP_PB_AMBIGUOUS, and any other label AP_PB_LABEL. Never guesses.
 *
 * In AP_PB_LIST and AP_PB_RANGE the first unit starts at the payload's first non-blank byte
 * (its label is checked against the target by the engine's precondition; expect[0] is not
 * used); `from` is unused. Errors only for memory. */
typedef struct {
    size_t at[AP_PAY_UNITS_MAX];
    char label[AP_PAY_UNITS_MAX][AP_LABEL_MAX];
    size_t n;
    ap_pb_status status;
    size_t where;
    char why[160];
} ap_bounds;

cik_status cik_ap_payload_bounds(const cik_alloc *a, uint8_t kind, const char *t, size_t n,
                                 ap_pb_mode mode, const char *const *expect, size_t k,
                                 const char *range_to, size_t from, ap_bounds *out);
/* cik_ap_payload_bounds with the line starts the caller gives (ls, n bytes; NULL: the text's
 * own line breaks): a unit starts only at a given line start (A3 Phase 2.3). */
cik_status cik_ap_payload_bounds_lines(const cik_alloc *a, uint8_t kind, const char *t, size_t n,
                                       const uint8_t *ls, ap_pb_mode mode,
                                       const char *const *expect, size_t k, const char *range_to,
                                       size_t from, ap_bounds *out);

/* How a payload's flat reading and its line reading combine (A3 Phase 2.3, formal/structure):
 * the line reading is candidate evidence, never a licence to override the flat one. */
typedef enum {
    AP_LC_FLAT = 0, /* use the flat reading: no line evidence, both refused (the flat refusal
                       stands), or both read the same units */
    AP_LC_LINES,    /* use the line reading: the flat reading refused, the line reading reads */
    AP_LC_REFUSE    /* refuse AP_R_BOUNDARY: the readings disagree (one reads, the other refuses
                       or reads other units) */
} ap_lines_choice;

ap_lines_choice cik_ap_lines_combine(bool have_lines, bool flat_ok, bool lines_ok, bool same);

/* ---- configuration (A3 Phase 2.3, docs/a3/mt-p23-cfg.md) ---------------------------------
 *
 * Line evidence requires the date context. Without the date context the flat reading takes an
 * ordinal day ("július 1.") for a numbered point and the line reading does not; the readings
 * disagree and the payload is refused (AP_R_BOUNDARY), although the flat reading alone applied
 * it (the integration's increments 2.3b and 2.3c: § 298 (1)-(3), § 102 (1)).
 *
 * The date context is not an option of this engine: the splitter always applies it, so no
 * caller can ask for line evidence without it. Line evidence is given per event (ap_event.lines).
 * A build whose splitter does not apply the date context (a scratch copy edited for a
 * leave-one-out measurement) is found by a probe, and cik_ap_prepare refuses its events when
 * any carries line evidence: CIK_ERROR_INVALID_ARGUMENT, with the state's cfg.status set to
 * AP_CFG_LINES_WITHOUT_DATE, before anything is split or added. Formal/structure: `cfgCheck`. */
typedef enum {
    AP_CFG_OK = 0,
    AP_CFG_LINES_WITHOUT_DATE = 1 /* line evidence given, the date context not applied */
} ap_cfg_status;

/* The version of the configuration record amend-apply writes with its states
 * (DIR/engine-config.json) and prints for --engine-config. */
#define AP_CONFIG_RECORD "cik-ap-config/1"

typedef struct {
    size_t struct_size; /* sizeof(ap_config), set by the caller */
    bool date_context;  /* this build's splitter applies the date context (the probe) */
    bool line_evidence; /* some event carries line evidence */
    uint8_t status;     /* ap_cfg_status of the two */
} ap_config;

/* The rule: AP_CFG_LINES_WITHOUT_DATE exactly when line evidence is given without the date
 * context. */
ap_cfg_status cik_ap_config_check(bool line_evidence, bool date_context);
/* The probe: *out is true when this build's splitter and payload boundaries read an ordinal
 * day after a month as no label (the paragraph "(1) E törvény 2012. július 1. napján lép
 * hatályba." splits without a point "1.", and the point payload "1. A határidő 2012. július 1.
 * napján jár le." holds one unit). Errors only for memory. */
cik_status cik_ap_date_context_effective(const cik_alloc *a, bool *out);

/* ---- the engine -------------------------------------------------------------------------- */

typedef enum { AP_ABSENT = 0, AP_AWAITING, AP_IN_FORCE, AP_REPEALED, AP_NEVER } ap_life;

/* The engine's operation types (A3 Phase 2.1, docs/validation/a3-p21-scope-2026-12-18.md).
 * Each legal operation keeps its own type, even where two types have the same textual effect
 * (REPEAL_TEXT and ANNUL_TEXT): the type that changed a unit is reported (ap_chg). Event-file
 * name, type name, scope class:
 *
 *   AP_OP_REENACT       REENACT        ReEnactUnit   unit (replaces the target's subtree)
 *   AP_OP_INSERT        INSERT         Insert        unit (creates the target's subtree)
 *   AP_OP_REPLACE_TEXT  REPLACE_TEXT   ReplaceText   text (old words, exactly once or all)
 *   AP_OP_REPEAL_TEXT   REPEAL_TEXT    DeleteText    text (old words removed by a repeal)
 *   AP_OP_REPLACE_TITLE REPLACE_TITLE  ReplaceTitle  title
 *   AP_OP_REPEAL        REPEAL         RepealUnit    unit end (the target's subtree ends)
 *   AP_OP_ANNUL         ANNUL          AnnulUnit     unit end (annulled by the Court)
 *   AP_OP_COMMENCE      COMMENCE       Commence      unit (awaiting -> in force)
 *   AP_OP_ANNUL_TEXT    ANNUL_TEXT     AnnulText     text (old words annulled by the Court)
 *   AP_OP_UNKNOWN       UNKNOWN        Unknown       none: only an uncertain (held) event
 *
 * No conversion between them: a unit-level type that carries old text or a non-whole scope,
 * a text type without old text, or an UNKNOWN event that is certain, is refused with
 * AP_R_SCOPE and never applied (ap_scope_typed). The numbers are fixed (formal/lifecycle). */
typedef enum {
    AP_OP_REENACT = 0,
    AP_OP_INSERT,
    AP_OP_REPLACE_TEXT,
    AP_OP_REPEAL_TEXT,
    AP_OP_REPLACE_TITLE,
    AP_OP_REPEAL,
    AP_OP_ANNUL,
    AP_OP_COMMENCE,
    AP_OP_ANNUL_TEXT,
    AP_OP_UNKNOWN,
    AP_OP_KINDS
} ap_op;

/* A3 Phase 2.3 (simul): the engine's own operation for one instruction's text replacements of
 * one target taken together (the model's Op.simText). Never in an event file or a report; its
 * scope class is AP_CL_TEXT. */
#define AP_OP_SIM ((uint8_t)AP_OP_KINDS)

/* The scope class of a type: what of the target it can change. */
typedef enum {
    AP_CL_STRUCTURE = 0, /* REENACT, INSERT: the subtree's units and their lifecycles */
    AP_CL_END,           /* REPEAL, ANNUL: the subtree's lifecycles end */
    AP_CL_TEXT,          /* REPLACE_TEXT, REPEAL_TEXT, ANNUL_TEXT: words of live texts only */
    AP_CL_TITLE,         /* REPLACE_TITLE: the target's title only */
    AP_CL_COMMENCE,      /* COMMENCE: awaiting units of the subtree come into force */
    AP_CL_NONE           /* UNKNOWN: nothing (never applied) */
} ap_class;

typedef enum {
    AP_R_ABSENT = 0,
    AP_R_EXISTS,
    AP_R_OCCURRENCE,
    AP_R_LABEL,
    AP_R_STATE,
    AP_R_ANCHOR,
    AP_R_UNCERTAIN_INPUT,
    AP_R_CONTEXT,
    AP_R_SCOPE,      /* the type and its scope or texts disagree (ap_op): never applied */
    AP_R_BOUNDARY,   /* a payload's unit boundaries are ambiguous (cik_ap_payload_bounds) */
    AP_R_COMPOUND,   /* an unsupported compound replacement: a container payload with sections
                        that are not exactly the ones it heads or the instruction names */
    AP_R_MEMBERSHIP, /* a unit-level end of a container whose membership is not established for
                        some unit (cik_ap_member): never guessed; its possible members become
                        uncertain (A3 Phase 2.1 integration, design § 13) */
    AP_R_ORDER       /* A3 Phase 2.3 (iorder): the orders of one instruction's operations are
                        more than AP_IORDER_MAX, so they are not enumerated (fail closed) */
} ap_refusal;

typedef enum {
    AP_SCOPE_WHOLE = 0,
    AP_SCOPE_OPENING,
    AP_SCOPE_CLOSING,
    AP_SCOPE_SENTENCE,
    AP_SCOPE_TITLE
} ap_scope;

typedef enum {
    AP_B_HELD = 0,
    AP_B_TIME,
    AP_B_REFUSED,
    AP_B_INPUT,
    AP_B_CONFLICT,
    AP_B_OWNER, /* a possible owner of disputed words */
    AP_B_IORDER /* A3 Phase 2.3 (iorder): orders of one instruction's operations disagree on the
                   unit; ev names the instruction (its first event in the canonical order) */
} ap_blk_kind;

typedef struct {
    uint8_t kind; /* ap_blk_kind */
    uint8_t code; /* ap_refusal, for AP_B_REFUSED */
    uint32_t ev;  /* the event; AP_B_OWNER: the state's node index of the chain's top */
    uint32_t n;   /* AP_B_OWNER: the number of possible owners */
} ap_blk;

typedef struct {
    char *p;
    size_t n;
} ap_buf;

/* A resolved interval: uncertain from `from` to `to`, resolved by event `by`. */
typedef struct {
    uint32_t from, to, by;
    ap_blk *blk;
    uint32_t nblk;
} ap_iv;

/* One change an applied operation made to a unit (provenance, A3 Phase 2.1): the event, its
 * type, the date, the lifecycle before and after, and whether its text or title changed;
 * `layout` when a text operation's occurrences were matched up to the layout equivalence
 * (A3 Phase 2.3: some occurrence spans a line wrap). */
typedef struct {
    uint32_t ev, date;
    uint8_t op; /* ap_op */
    uint8_t life_from, life_to;
    bool text, title;
    bool layout;
} ap_chg;

/* ---- layout-equivalent occurrences (A3 Phase 2.3, formal/match/MatchDefs.lean) -----------
 *
 * Gazette texts keep their line breaks; amending words do not. Two texts are layout-equivalent
 * when they differ only where one has a line break and the other a space, and the line break
 * stands for an inter-word space: a single break between a character that can end a word or
 * clause (a letter or digit, . , ; : ) ] ? ! %, §, ” or ’) and one that can start one (a letter
 * or digit, ( [, §, „ or “). Never next to a hyphen, dash, slash, soft hyphen or other white
 * space. The relation keeps the length, every non-white-space byte and every white-space
 * position, so token boundaries, numbers, labels, punctuation, hyphens and dashes, and the byte
 * offsets of a match. An occurrence at p: the window t[p, p + on) is layout-equivalent to the
 * old words (each side's breaks judged inside itself). */
typedef struct {
    size_t ex;     /* byte-exact occurrences, non-overlapping, left to right (the legacy count) */
    size_t ex_pos; /* positions where the old words occur byte for byte (overlaps included) */
    size_t eq_pos; /* positions where they occur up to the layout equivalence */
    bool overlap;  /* two layout-equivalent occurrences overlap */
} ap_occ;

/* The occurrences of old[0, on) in t[0, n) (on > 0). */
void cik_ap_occ(const char *t, size_t n, const char *old, size_t on, ap_occ *r);
/* Some occurrence exists only up to the layout equivalence. */
bool cik_ap_occ_layout(const ap_occ *r);
/* The context check's comparison: w[0, wn) matches the start of t[0, n) (closing: its end, after
 * the trailing white space) up to the layout equivalence, with no other white-space tolerance. */
bool cik_ap_ctx_match(const char *t, size_t n, const char *w, size_t wn, bool closing);
/* The precondition: byte-exact as before (exactly one, or at least one for every occurrence)
 * when every occurrence is byte-exact; otherwise a single-occurrence operation needs exactly one
 * admissible occurrence and an every-occurrence operation at least one, none overlapping. */
bool cik_ap_occ_ok(const ap_occ *r, bool all);
/* The occurrence starts an operation replaces: every layout-equivalent one when `layout`, else
 * the byte-exact ones, non-overlapping, left to right. Writes at most cap; returns the number. */
size_t cik_ap_occ_starts(const char *t, size_t n, const char *old, size_t on, bool layout,
                         size_t *out, size_t cap);
/* Rule 2 (evidenced end-of-line hyphenation): removes each hyphen whose offset is in ev[0, nev)
 * and the line break after it, where it stands between two letters; out and map hold n bytes
 * each; map[k] is the original offset of out[k]. Returns the length of out. The engine has no
 * such evidence: the instrument views already carry the evidenced joins (cik-view/2). */
size_t cik_ap_unwrap(const char *t, size_t n, const size_t *ev, size_t nev, char *out, size_t *map);

/* An occurrence check whose byte-exact and layout-equivalent positions differ: the event, its
 * target, the occurrences, whether it is an every-occurrence operation and the decision. */
typedef struct {
    uint32_t ev;
    ap_addr target;
    ap_occ occ;
    bool all, ok;
} ap_layrec;

typedef struct {
    ap_layrec *r;
    size_t n, cap;
    bool oom; /* a record was lost to memory */
} ap_laylog;

/* Frees the records (allocated with the state's allocator). */
void cik_ap_laylog_free(const cik_alloc *a, ap_laylog *lg);

typedef struct {
    ap_addr addr;
    uint8_t life; /* ap_life */
    bool det;
    bool ex; /* its lifecycle and title determined (det, or only its text disputed) */
    bool wd; /* its wording determined: text, title and whether it is live (A3 Phase 2.2: an
                unresolved commencement leaves it, and only it, determined) */
    bool has_title;
    ap_buf text, close, title;
    ap_blk *blk;
    uint32_t nblk;
    uint32_t since;
    ap_iv *hist;
    uint32_t nhist;
    uint32_t *note; /* events whose context check was skipped (parent uncertain) */
    uint32_t nnote;
    size_t doc;       /* its place in the act's document order (base units; cik_ap_state_set_doc) */
    uint32_t cont[3]; /* a base top-level unit's part, chapter and subtitle (node indices, by
                         document order; UINT32_MAX none), set by cik_ap_prepare */
    ap_chg *chg;      /* the changes applied operations made to it, in order */
    uint32_t nchg;
    /* A3 Phase 2.2 (historical membership): the earliest date (eff, or promulgation when the
     * time is unresolved) of an INSERT or REENACT whose target or payload lies in this top-level
     * unit's subtree, or is an ancestor of it; UINT32_MAX when none. A unit added after the
     * base can exist at a date only from then on (cik_ap_prepare) */
    uint32_t made;
} ap_node;

/* A payload unit, relative to its target (rel.n == 0 is the target itself). */
typedef struct {
    ap_addr rel;
    ap_buf text, close, title;
    bool has_title;
    char label[AP_LABEL_MAX]; /* its leading label */
    uint8_t kind;             /* its kind (0: the target's) */
    int32_t own;    /* its own text is disputed (own_n >= 2): the index in the event's pay of the
                       chain's top */
    uint32_t own_n; /* the number of possible owners; below 2: its own text is established */
} ap_part;

typedef struct {
    ap_addr from, to; /* to == from unless a range */
    bool range;
} ap_target;

typedef struct ap_event {
    uint32_t id; /* the event's index (blockers name it) */
    uint32_t group;
    uint8_t op;
    bool pre;
    uint32_t eff; /* 0: unresolved */
    uint32_t prom;
    uint32_t inst;   /* the instrument's rank (instruments in identifier order) */
    uint32_t pos[3]; /* carrier, operation, target index (ties broken by input order) */
    bool certain;
    /* held with a content-only doubt (typed uncertainty, correction 7): set from the record's
     * evidence by cik_ap_content_only; honoured only for a dated text operation (not of a title)
     * or a re-enactment of one target that keeps its title (the model's coEv) */
    bool content_only;
    /* COMMENCE (A3 Phase 2.2): the doubt is its date only (read from a commencement clause, its
     * operation and scope established); honoured only for a COMMENCE of unresolved time (the
     * model's foEv): it then leaves the wording of its scope determined and its lifecycle not */
    bool force_only;
    /* COMMENCE: the exceptions, units of the targets' subtrees whose subtrees it does not reach
     * (a general commencement "with the exception of ..."); owned by the event */
    ap_addr *except;
    uint32_t nexcept;
    /* A3 Phase 2.3: the groups (ap_event.group) this event's instruction must follow when they
     * take effect in the same block (one date and phase): a precedence the driver established
     * with its provenance (an ordering rule, never the order key); owned by the event. A block
     * applies only orders respecting every such precedence, or every order when none does. */
    uint32_t *after;
    uint32_t nafter;
    ap_target *t;
    uint32_t nt;
    uint8_t scope;
    uint32_t sentence; /* AP_SCOPE_SENTENCE: 1-based */
    bool all;
    ap_buf old, new_;
    /* REENACT, INSERT: the payload split into units of the targets' kind (cik_ap_prepare):
     * unit j is parts [top[j], top[j + 1]) (top[ntop] == npay), each relative to its unit;
     * label_bad when the payload cannot be split, with the refusal bad_code (0: AP_R_LABEL):
     * AP_R_LABEL no readable label, labels the targets do not name, or a unit's own split
     * refused; AP_R_BOUNDARY an ambiguous unit boundary; AP_R_COMPOUND an unsupported
     * compound. A subtitle's payload with sections (nsec > 0) is a compound: unit 0 is the
     * subtitle (its title only), units 1..nsec its sections; with one target they must be
     * exactly the sections the subtitle heads when applied, else the instruction names them
     * as its further targets */
    ap_part *pay;
    uint32_t npay;
    uint32_t *top;
    uint32_t ntop;
    uint32_t nsec;
    bool label_bad;
    uint8_t bad_code;
    bool has_anchor;
    ap_addr anchor;
    bool has_ctx_open, has_ctx_close;
    ap_buf ctx_open, ctx_close;
    /* the instruction inventory's reading of the event's provision (A3 Phase 2.2, Mth.
     * inventory): its class (ap_inv_class; AP_INV_NONE: no inventory, the event as given) and
     * the evidence it established independently (AP_EV_* bits). cik_ap_prepare applies
     * cik_ap_inv_gate: an inert event is never scheduled; a held one is uncertain, with an
     * unresolved time when its timing is not established. */
    uint8_t inv;
    uint8_t inv_ev;
    bool inert; /* set by cik_ap_prepare */
    /* REENACT, INSERT (A3 Phase 2.3): the payload's line starts in the instrument's gazette
     * layout, new_.n bytes (lines[p] != 0: a line starts at byte p of the flat payload), owned by
     * the event; NULL when the caller gives none. cik_ap_prepare reads the payload both ways and
     * combines them (cik_ap_lines_combine); the units' texts are always the flat payload's */
    uint8_t *lines;
    /* how the payload was read (set by cik_ap_prepare): ap_lines_choice */
    uint8_t lines_choice;
    /* AP_OP_SIM only (A3 Phase 2.3, simul; built by the engine, never by a caller): the
     * instruction's REPLACE_TEXT events of this target, applied together */
    const struct ap_event *const *sim;
    uint32_t nsim;
} ap_event;

/* An unresolved commencement's scope: the target's subtree outside the exceptions. */
typedef struct {
    ap_addr t;
    ap_addr *ex;
    uint32_t nex;
} ap_fstk;

typedef struct {
    const cik_alloc *a;
    ap_node *node;
    size_t n, cap;
    ap_addr *sticky;
    size_t nsticky, capsticky;
    ap_fstk *fsticky; /* unresolved commencements (the model's fsticky) */
    size_t nfsticky, capfsticky;
    uint32_t *applied;
    size_t napplied, capapplied;
    size_t nbase;      /* the base's units: node[0..nbase), in document order (cik_ap_prepare) */
    ap_laylog *laylog; /* the caller's, or NULL: occurrence checks whose byte-exact and
                          layout-equivalent counts differ (never copied by cik_ap_state_clone) */
    ap_config cfg;     /* the configuration of the events prepared so far (cik_ap_prepare) */
} ap_state;

/* A state from a base: units in document order, each with its address, text, closing text,
 * title and lifecycle (AP_AWAITING for a promulgated act; the act's own unit included). */
cik_status cik_ap_state_init(const cik_alloc *a, ap_state *st);
cik_status cik_ap_state_add(ap_state *st, const ap_addr *addr, uint8_t life, const char *text,
                            size_t tn, const char *close, size_t cn, const char *title, size_t ttn,
                            bool has_title);
/* The document position of the unit added last (the byte where its text starts in the act):
 * a base listed in another order (nested, as --split writes it) must set it for every unit,
 * since which sections a subtitle heads is read in document order. Default: the order added. */
void cik_ap_state_set_doc(ap_state *st, size_t doc);
void cik_ap_state_free(ap_state *st);
/* Marks a base unit a possible owner of disputed words (the model's initO): its text
 * undetermined, its existence determined, blocker AP_B_OWNER naming the chain's top (a unit
 * of the state) and the number of possible owners. */
cik_status cik_ap_state_own(ap_state *st, const ap_addr *addr, const ap_addr *top, uint32_t n);
/* The sections a base subtitle heads (a compound's check): labels in [*lo, *hi), *hi NULL to
 * the act's end; false when they cannot be read. */
bool cik_ap_subtitle_heads(const ap_state *st, const ap_addr *s, const char **lo, const char **hi);
/* The unit at an address, or NULL when the universe has none. */
const ap_node *cik_ap_find(const ap_state *st, const ap_addr *a);

/* Container membership (A3 Phase 2.1 integration, design § 13). Does the top-level unit x lie
 * in the container c (both addresses of one step; part, chapter, subtitle; x of a lower
 * level)? 1 established, 0 established not, -1 not established. A base unit's containers come
 * from the base's document order (doc), never its list order: the last container of the kind
 * before it with no container of a higher level between. A unit added after the base lies in c
 * when its label neighbours of its kind in the base both do, outside when neither does, and
 * is not established otherwise; a container added after the base contains no base unit and no
 * established added one. A base member is not established when a container of c's level or
 * higher, added after the base and not absent, follows c's heading (it may have taken the
 * member). After cik_ap_prepare. */
int cik_ap_member(const ap_state *st, const ap_addr *c, const ap_addr *x);
/* Historical membership (A3 Phase 2.2, design § 15): may the top-level unit x exist at the
 * date d (yyyymmdd)? A base unit always; a unit added after the base only when an INSERT or
 * REENACT that can create it takes effect by d (an unresolved time counts from its
 * promulgation). A container end at d refuses (AP_R_MEMBERSHIP) and covers only the units of
 * unestablished membership that may exist at d: a unit created after d was never a member.
 * After cik_ap_prepare. */
bool cik_ap_may_exist(const ap_state *st, const ap_addr *x, uint32_t d);
/* A base top-level unit's container of the kind (by document order) into *out; false when none
 * or x is not a base top-level unit. After cik_ap_prepare. */
bool cik_ap_base_container(const ap_state *st, const ap_addr *x, uint8_t kind, ap_addr *out);

/* Prepares events (their ids must be their indices): splits each REENACT and INSERT payload
 * (new_) into units of its targets' kind (unless top is already set; a subtitle's into the
 * subtitle and its sections), records the base's extent (nbase) on the first call, and adds to the
 * state's universe every address the events can read or create (targets, their ancestors, anchors,
 * payload units), absent.
 * First it records the configuration in st->cfg (cik_ap_config_of; line evidence stays
 * recorded across calls) and refuses an invalid one (AP_CFG_LINES_WITHOUT_DATE):
 * CIK_ERROR_INVALID_ARGUMENT, nothing prepared. */
cik_status cik_ap_prepare(ap_state *st, ap_event *ev, size_t n);
/* The configuration of a run of ev[0, n) on this build into *out (out->struct_size at least
 * sizeof(ap_config), else CIK_ERROR_INVALID_ARGUMENT). Errors only for arguments and memory; an
 * invalid configuration is reported in out->status. */
cik_status cik_ap_config_of(const cik_alloc *a, const ap_event *ev, size_t n, ap_config *out);
void cik_ap_event_free(const cik_alloc *a, ap_event *e);
/* A copy of a state (the commutation check uses it). */
cik_status cik_ap_state_clone(const ap_state *st, ap_state *out);

/* Applies every event effective by `date`, except inert ones (an unresolved time counts from
 * promulgation) to st, as the model's `run`. The events must be prepared; st is the base. */
cik_status cik_ap_run(ap_state *st, const ap_event *ev, size_t n, uint32_t date);

/* The unit's full text: its own text, its live descendants' in document order, its closing
 * text. Returns the length; writes up to cap bytes when buf is not NULL. */
size_t cik_ap_render(const ap_state *st, const ap_node *u, char *buf, size_t cap);
/* The unit and every descendant in the universe determined. */
bool cik_ap_subtree_det(const ap_state *st, const ap_node *u);
/* The unit's full text determined (the model's fullDet): every unit of its subtree is
 * determined, or has its existence determined and only owner blockers of intact chains
 * inside the unit (top in its subtree, every possible owner still a carrier, one lifecycle). */
bool cik_ap_full_det(const ap_state *st, const ap_node *u);

/* The type's class (AP_CL_NONE for an unknown number). */
uint8_t cik_ap_op_class(uint8_t op);
/* The event-file name ("ANNUL_TEXT") and the type name ("AnnulText"); "?" when unknown. */
const char *cik_ap_op_name(uint8_t op);
const char *cik_ap_op_type(uint8_t op);
/* Does the event's type agree with its scope and texts? False (refusal AP_R_SCOPE) for a
 * unit-level type (AP_CL_STRUCTURE, AP_CL_END, AP_CL_COMMENCE) with old text, or AP_CL_END or
 * AP_CL_COMMENCE with a scope other than whole; a text type (AP_CL_TEXT) without old text; an
 * UNKNOWN event. Checked before every other precondition of a certain event, so such an event
 * is refused and its targets become uncertain; it is never executed at another level. */
bool cik_ap_scope_typed(const ap_event *e);

/* ---- the instruction inventory (A3 Phase 2.2, docs/a3/mt-p22-mth.md) ------------------- */

/* The class an inventory gives a provision of an amending act that mentions the act
 * reconstructed (exactly one): an amendment of its wording, a transitional applicability
 * provision (which law applies to which relationships or time: no change of the text), a
 * reference to an existing provision, a commencement instruction, a repeal; or unclassified.
 * The numbers are fixed (formal/lifecycle). */
typedef enum {
    AP_INV_NONE = 0,
    AP_INV_AMEND,
    AP_INV_TRANSIT,
    AP_INV_REF,
    AP_INV_COMMENCE,
    AP_INV_REPEAL,
    AP_INV_UNCLASSIFIED,
    AP_INV_KINDS
} ap_inv_class;

/* The evidence components an inventory establishes for a transformation, each from the
 * provision's own text: its operation type, its target, its payload, its timing. */
#define AP_EV_OP 1u
#define AP_EV_TARGET 2u
#define AP_EV_PAYLOAD 4u
#define AP_EV_TIME 8u
#define AP_EV_ALL 15u

typedef enum { AP_GATE_APPLY = 0, AP_GATE_INERT, AP_GATE_HOLD } ap_gate;

/* A destructive type: it ends a unit or removes words (REPEAL, ANNUL, REPEAL_TEXT,
 * ANNUL_TEXT). */
bool cik_ap_op_destructive(uint8_t op);

/* The inventory's gate for an event of class cls, evidence ev and type op:
 *   AP_INV_NONE                    apply (the event as given: no inventory);
 *   AP_INV_TRANSIT, AP_INV_REF     inert: the provision changes no text, so the event changes
 *                                  no unit, whatever its type (a reference or an applicability
 *                                  rule is never evidence of a destructive operation);
 *   AP_INV_AMEND, AP_INV_COMMENCE  apply when all four components are established and the type
 *                                  is not destructive, else hold;
 *   AP_INV_REPEAL                  apply when all four are established and the type is
 *                                  destructive, else hold;
 *   AP_INV_UNCLASSIFIED, unknown   hold.
 * "apply" only lets the event's own certainty decide; it never makes an event certain. */
uint8_t cik_ap_inv_gate(uint8_t cls, uint8_t ev, uint8_t op);

/* Applies the gate to an event (cik_ap_prepare does it for every event): inert, or held
 * (uncertain, operation-level: content_only and force_only cleared; its time unresolved when
 * AP_EV_TIME is missing). */
void cik_ap_inv_apply(ap_event *e);

/* ---- typed uncertainty (correction 7, docs/design/mt-p21-typed-uncertainty.md) ----------- */

/* The evidence of a held event's doubt (design § 3). Modes A and B: its records' verifier
 * verdicts, refusals and reason bits; mode C: a ledger operation held by a payload blocker. */
typedef struct {
    bool record;           /* a record's evidence (verify, refusal, reasons below) */
    bool verify_confirmed; /* every verifier verdict present and confirmed */
    bool refusal;          /* the record carries a refusal */
    uint32_t reasons;      /* its reason bits (all of them) */
    bool payload_blocker;  /* mode C: the ledger operation's blocker is a payload blocker */
} ap_doubt;

/* The reason bits that concern only the payload: pre_payload_join, pre_payload_repair. */
#define AP_PAYLOAD_REASONS ((1u << 24) | (1u << 29))

/* The doubt is content only: a record whose operation, target and time are verified (every
 * verdict confirmed, no refusal) and that only payload reasons hold, or a mode C ledger
 * operation with a payload blocker. Anything else is operation-level (Phase 2's rule). */
bool cik_ap_content_only(const ap_doubt *d);

/* A unit's typed status (the model's tstatus and kOf): existence, content (its words, given
 * its existence), structure (who owns its words, its label), time known; and the number of
 * completeness items (missing issues, open items) whose earliest publication is by `date`. */
typedef struct {
    bool e, c, s, t;
    uint32_t k;
} ap_status;

typedef struct {
    uint32_t id;   /* the caller's */
    uint32_t from; /* the earliest possible publication, yyyymmdd */
} ap_kitem;

void cik_ap_status(const ap_state *st, const ap_node *u, const ap_kitem *k, size_t nk,
                   uint32_t date, ap_status *out);
/* An unresolved time, or an unresolved commencement, covers the unit. */
bool cik_ap_time_open(const ap_state *st, const ap_node *u);
/* An unresolved commencement covers the unit (the model's fcov): its entry into force is not
 * determined, its wording may be. */
bool cik_ap_force_open(const ap_state *st, const ap_node *u);
/* Does a commencement event reach the unit: under one of its targets and none of its
 * exceptions? */
bool cik_ap_commence_reaches(const ap_event *e, const ap_addr *a);
/* The blocker raises structure (an owner of disputed words, a refused label). */
bool cik_ap_blk_structural(const ap_blk *b);

const char *cik_ap_life_name(uint8_t life);
const char *cik_ap_refusal_name(uint8_t r);
const char *cik_ap_blk_name(uint8_t k);

#endif /* CIK_APPLY_H */
