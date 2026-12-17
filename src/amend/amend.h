/*
 * The amendment parser (version 2, A2): an amending instrument's text as
 * typed, immutable edit records (docs/design/v2-amendments.md § 9a). It
 * parses legislative instructions; it does not apply them (A4). Internal
 * until the API is fixed in A6.
 *
 * Every text field is a reference into the caller's text: ordered,
 * non-overlapping byte spans, with every excluded gap and its reason. No
 * text is copied, so every field's provenance is an offset in repaired_text.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_AMEND_H
#define CIK_AMEND_H

#include "../core/internal.h"
#include "../segment/segment.h"
#include "../accept/accept.h"

/* ---- text references --------------------------------------------------------- */

typedef struct {
    uint64_t begin, end; /* bytes into the caller's text, end exclusive */
} am_span;

typedef enum {
    AM_EXCLUDED_FOOTNOTE = 1,  /* a page footnote printed inside a quotation */
    AM_EXCLUDED_OTHER_EDIT = 2 /* another edit's text printed inside the same quotation */
} am_excluded_reason;

#define AM_SPANS_MAX 4u

typedef struct {
    uint32_t count; /* 0: the field is absent */
    am_span spans[AM_SPANS_MAX];
    uint32_t excluded_count;
    am_span excluded[AM_SPANS_MAX];
    uint8_t excluded_reason[AM_SPANS_MAX]; /* am_excluded_reason */
} am_text_ref;

/* ---- edits ------------------------------------------------------------------ */

typedef enum {
    AM_REPLACE_TEXT = 1,
    AM_REENACT,
    AM_INSERT,
    AM_REPLACE_TITLE,
    AM_REPEAL,
    AM_REPEAL_TEXT,
    AM_PRE_COMMENCEMENT_CHANGE,
    AM_CANCEL_COMMENCEMENT,
    AM_CHANGE_COMMENCEMENT,
    AM_ANNUL,
    AM_UNRESOLVED
} am_operation;

typedef enum {
    AM_SUPPORTED = 1,
    AM_UNSUPPORTED_TARGET, /* recognised; the target or content is not addressable yet */
    AM_UNRESOLVED_TEMPORAL,
    AM_AMBIGUOUS,
    AM_UNRECOGNIZED, /* a provision holding a formula word no recogniser accepts */
    AM_REFUSED       /* A2b: recognised, refused by acceptance for its targets or texts */
} am_support;

/* Why a stage left its part of an edit incomplete: a bit set. */
enum {
    AM_INC_NO_TARGET = 1u << 0,         /* target resolution found no target */
    AM_INC_TARGET_PARTIAL = 1u << 1,    /* a target without its instrument */
    AM_INC_NO_QUOTE = 1u << 2,          /* the operation needs a quotation that is missing */
    AM_INC_QUOTE_UNBALANCED = 1u << 3,  /* a quotation mark without its partner */
    AM_INC_TIME_CONDITIONAL = 1u << 4,  /* commencement depends on an event */
    AM_INC_TIME_UNREAD = 1u << 5,       /* no commencement clause could be read */
    AM_INC_TABLE = 1u << 6,             /* the target is a table, row, column or cell */
    AM_INC_TITLE = 1u << 7,             /* the target is a title the grammar cannot address */
    AM_INC_ANNEX_DIVISION = 1u << 8,    /* an annex division the grammar cannot address */
    AM_INC_ANNEX_CARRIED = 1u << 9,     /* the content is in the amending instrument's annex */
    AM_INC_FORMULA_UNKNOWN = 1u << 10,  /* recognition: a formula word, no recogniser */
    AM_INC_TWO_READINGS = 1u << 11,     /* two readings remain */
    AM_INC_NAME_CASE_FOLDED = 1u << 13, /* the act was bound through a declared short name
                                           matched without letter case ("Hvt.vhr." /
                                           "Hvt.Vhr."): unique, recorded, not a guess */
    AM_INC_NAME_COLLISION = 1u << 14,   /* a short name declared for two instruments */
    AM_INC_QUOTE_RECOVERED = 1u << 15,  /* a text taken from a quotation whose boundary was
                                           recovered (src/quote/quote.h), not explicit:
                                           provenance, the support class unchanged */
    AM_INC_TIME_TARGET = 1u << 12       /* takes its target's commencement (a pre-commencement
                                           change): resolved with the target's text, after A2 */
    ,
    AM_INC_TIME_PARTIAL = 1u << 16 /* A2b: a commencement clause dates only part of the
                                      carrier's content ("A 19. §-nak az MMA tv. 28/B. §
                                      (2) bekezdését megállapító rendelkezése …"): the
                                      carrier has no single time */
};

#define AM_ADDRESS_MAX SEG_ADDRESS_MAX

typedef struct {
    char from[AM_ADDRESS_MAX];
    char to[AM_ADDRESS_MAX]; /* "" unless a range; from is an instrument key alone for a
                                whole-instrument target */
    uint8_t ev_kind;         /* ac_evidence: what names the target */
    am_span ev;              /* the evidence's span, bytes into the text */
    uint8_t scope;           /* ac_scope: the region of the unit acted in, or AM_SCOPE_UNBOUND */
    am_span scope_ev;        /* the words selecting it ("nyitó szövegrészében"), or {0, 0} */
    uint8_t bind;            /* am_bind: how the scope words were bound to this target */
    uint8_t sentence;        /* am_sentence: whether a list's sentence words name this target */
} am_target;

/* A3 phase 0 (docs/validation/a3-phase0-corrective-2026-12-18.md): a qualifier ("nyitó
 * szövegrészében", "záró szövegrészében", "címében", "második mondatában") binds only the
 * designation it grammatically attaches to. In a list of locations each conjunct ends in its
 * own case-marked head: "2. § (7) bekezdésében" (the whole unit), "17. § (2) bekezdés záró
 * szövegrészében" (the head "bekezdés" unmarked or genitive, the qualifier marked: its region).
 * Labels coordinated under one head share it and what it carries ("(2) és (3) bekezdés nyitó
 * szövegrészében", "a) és b) pontjában"). Whatever the grammar does not settle is refused, never
 * distributed: the target's scope is AM_SCOPE_UNBOUND, which acceptance refuses (it is no
 * ac_scope), with the reason in bind. */
#define AM_SCOPE_UNBOUND 15u

typedef enum {
    AM_BIND_LEGACY = 0, /* no scope words near the list: the scope as read before phase 0 */
    AM_BIND_OWN,        /* the words after the target's own designation */
    AM_BIND_SHARED,     /* a label coordinated under the next designation's head: its words */
    /* refusals (scope AM_SCOPE_UNBOUND) */
    AM_BIND_NO_ANCHOR,     /* a listed designation was not found in the text, in order */
    AM_BIND_REPEATED_HEAD, /* "(2) bekezdés és (3) bekezdés nyitó …": no shared head */
    AM_BIND_UNKNOWN,       /* a qualifier the table does not hold ("nyitó mondata") */
    AM_BIND_UNREAD,        /* a word the grammar does not read before scope words */
    AM_BIND_SENTENCES,     /* sentence words for more than one listed designation */
    AM_BIND_KINDS
} am_bind;

typedef enum {
    AM_SENT_EDIT = 0, /* the edit's sentences (sentence_refs) apply as read */
    AM_SENT_BOUND,    /* a list's sentence words attach to this target */
    AM_SENT_OTHER     /* a list's sentence words attach to another target: none here */
} am_sentence;

const char *cik_am_bind_name(uint8_t bind);

#define AM_TARGETS_MAX 8u

/* What a time is, as the text states it (A2's responsibility); resolving
 * a target's or a condition's time is a later stage's. */
typedef enum {
    AM_TIME_UNRESOLVED = 0,      /* no clause could be read */
    AM_TIME_ABSOLUTE,            /* "2014. március 15-én" */
    AM_TIME_RELATIVE,            /* "a kihirdetését követő 8. napon": resolved from promulgation */
    AM_TIME_TARGET_COMMENCEMENT, /* a pre-commencement change: its target's commencement */
    AM_TIME_CONDITIONAL,         /* "a veszélyhelyzet megszűnésekor" */
    AM_TIME_STATUTORY_DEFAULT    /* a rule of law, not the text: Abtv. § 45 (1) */
} am_time_kind;

typedef struct {
    am_time_kind kind;
    char date[11];  /* "YYYY-MM-DD", or "" when unresolved */
    uint8_t hour;   /* 0-23, or 255 when not given */
    am_span clause; /* the clause the date was read from, or {0, 0} */
} am_time;

typedef struct {
    am_operation operation;
    am_support support;
    uint32_t incomplete; /* AM_INC_* */
    size_t carrier_unit; /* index into the instrument's units */
    char carrier[AM_ADDRESS_MAX];
    uint32_t source_operation; /* edits expanded from one instruction share it */
    uint32_t target_count;
    am_target targets[AM_TARGETS_MAX];
    char within[192]; /* a division the grammar cannot express, or "" */
    am_text_ref old_text, new_text, opening, closing;
    am_text_ref stated_result; /* ANNUL: the text the decision says remains */
    /* the edit amends a pending amending instruction (its target is that
     * instruction's provision): the unit the instruction itself acts on, kept
     * apart, never flattened onto it ("A Módtv. 31. § (2) bekezdésének az Abtv.
     * 11. § (5) bekezdését megállapító rendelkezése …"); "" otherwise */
    char instruction_acts_on[AM_ADDRESS_MAX];
    uint32_t
        sentences; /* bit k-1: the target is limited to its k-th sentence ("második mondatában") */
    char after[AM_ADDRESS_MAX];
    char
        source_annex[AM_ADDRESS_MAX]; /* the amending instrument's annex carrying the edit, or "" */
    am_time commences, executes;
    /* A2b evidence (recognition records it; src/accept decides on it) */
    am_span carrier_span;  /* the carrier's own text */
    am_span opening_words; /* a list item's parent opening words, or {0, 0} */
    bool helyett;          /* "a „X” szövegrész helyett a „Y” szöveggel lép hatályba" */
    uint32_t refusal;      /* the failing invariants (AC_*): 0 exactly when supported */
    uint8_t self_ref;      /* am_self_ref: a target in the amending instrument itself */
    /* A2c: the independent verifier's reading of the evidence (src/verify):
     * per check, 0 unread, 1 confirmed, 2 contradicted */
    uint8_t verify[8];
    /* A2c: accepted after correction by independently established evidence
     * (AM_CORR_*), with the proposal's own value kept */
    uint8_t corrected;
    am_time proposed_commences;
    char proposed_instrument[40]; /* AM_CORR_INSTRUMENT: the proposal's first target's act */
    char verify_instrument[40];   /* the verifier's governing instrument of the first target */
    char proposed_carrier[AM_ADDRESS_MAX]; /* AM_CORR_CARRIER: the proposal's carrier */
    /* the record's amendment group (source_operation) is incomplete: a sibling was refused,
     * or a unit the instruction designates is the target of no record (step 4: no group
     * applies in part) */
    bool group_incomplete;
} am_edit;

enum { AM_CORR_TIME = 1u << 0, AM_CORR_INSTRUMENT = 1u << 1, AM_CORR_CARRIER = 1u << 2 };

/* A target in the amending instrument itself (A2b, decision of 2026-12-15):
 * an identified provision of the same instrument is recognised and, for now,
 * unsupported; a self-reference that only stands for an act the parser could
 * not bind (an unbound short name, a designator) is an error, refused. */
typedef enum {
    AM_SELF_NONE = 0,
    AM_SELF_INTERNAL, /* "e rendelet 5. §-a", or a bare "a 13. §" with no other act named */
    AM_SELF_UNBOUND   /* another act is designated ("Az R. 5. §-a"), but not bound */
} am_self_ref;

/* The instrument's own lifecycle, not an amendment: its sunset ("Ez a
 * rendelet 2025. december 31-én hatályát veszti"). */
typedef enum { AM_EVENT_SUNSET = 1 } am_event_kind;

typedef struct {
    uint8_t kind;                 /* am_event_kind */
    char carrier[AM_ADDRESS_MAX]; /* the clause */
    am_time when;                 /* when it takes effect, as the clause states it */
} am_event;

/* A quotation that may hide an instruction of this instrument
 * (src/quote/quote.h): the parser read none there. An instrument with a gap
 * is not complete: its reconstruction must not be qualified unconditionally
 * over the gap's scope. */
typedef struct {
    size_t open, close;           /* the quotation */
    size_t line;                  /* the instruction-shaped line */
    uint8_t why;                  /* the quotation's closing reason (qt_reason) */
    char carrier[AM_ADDRESS_MAX]; /* the deepest unit holding the quotation */
} am_gap;

typedef struct {
    am_edit *e;
    size_t n, cap;
    am_gap *g; /* gaps: non-empty means the instrument's edits are incomplete */
    size_t ng, gcap;
    am_event *v; /* lifecycle events of the instrument itself */
    size_t nv, vcap;
} am_edits;

/* Parses the amending instrument text[0..len) (repaired_text, valid UTF-8),
 * whose key is key ("TV/2013/252") and promulgation date promulgated
 * ("YYYY-MM-DD"), given its units (cik_seg_build on the same text) and its
 * citations (cik_scan on the same text, with the instrument as context).
 * Deterministic. On failure out is empty. */
cik_status cik_amend_build(const cik_alloc *a, const unsigned char *text, size_t len,
                           const char *key, const char *promulgated, const seg_units *units,
                           const cik_result *citations, am_edits *out);
void cik_amend_free(const cik_alloc *a, am_edits *e);

#endif /* CIK_AMEND_H */
