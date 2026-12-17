/*
 * The independent operation reading (A2c.6 B, docs/design/a2c6-transformation-integrity.md
 * § 4): a second reading of each instruction that establishes, without the parser, what the
 * kernel's record must agree with.
 *
 *   S1 operation    the verb of the clause naming the target: repeal ("hatályát veszti"),
 *                   insertion ("egészül ki"), replacement ("helyébe … lép"), deletion of words
 *                   ("elhagyásra kerül"); phrase-level ("szövegrész") against unit-level
 *   S2 granularity  an insertion's or re-enactment's target is the unit its payload's leading
 *                   label opens: "7a." a point, "(1a)" a paragraph, "63/A. §" a section,
 *                   "IX/A. FEJEZET" a chapter, "2. melléklet" an annex, "17." a numbered
 *                   subtitle, with the same label
 *   S3 scope        a clause naming a part of its unit (a sentence, a phrase, the opening or
 *                   closing words, a table's row or column) is never a whole-unit operation
 *   S5 boundaries   a unit's payload opens with its own label: a heading line before the
 *                   label ("Mulasztási bírság 63/A. § …") is a separate structural unit
 *
 * The reading shares with the parser only the text and the canonical address type: its
 * quotation depth is its own (opening „ », closing ” «), its designations are the
 * independent verifier's (src/verify, cik_vf_chain), its words are listed here. It never
 * calls the parser's recognisers or the quotation analysis (src/quote). tools/lint.py
 * enforces this. Disagreement holds the record below application (Q_PRE_SEMANTICS,
 * src/qualify/qualify3.h); a fact the reading cannot establish is reported (SEM_UNREAD_*)
 * and does not by itself refuse.
 *
 * Internal. Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_INTEGRITY_H
#define CIK_INTEGRITY_H

#include "../verify/verify.h"

enum {
    SEM_OPERATION = 1u << 0,   /* S1: the clause's verb is not the record's operation */
    SEM_GRANULARITY = 1u << 1, /* S2: the payload's leading unit is not the record's target */
    SEM_SCOPE = 1u << 2,       /* S3: a part of a unit, recorded as the whole unit */
    SEM_HEADING = 1u << 3,     /* S5: a heading before the payload's own unit label */
    /* what the reading could not establish (reported, not refused) */
    SEM_UNREAD_CLAUSE = 1u << 8, /* no designation in the instruction names the target */
    SEM_UNREAD_VERB = 1u << 9,   /* no verb in the clause */
    SEM_UNREAD_QUOTE = 1u << 10  /* the instruction's quotation marks do not balance */
};

#define SEM_DISAGREE (SEM_OPERATION | SEM_GRANULARITY | SEM_SCOPE | SEM_HEADING)

/* The payload's leading unit label: kind (ca_kind, CA_NONE: no label) and label in the
 * canonical form of src/addr ("63/A", "(1a)", "7a.", "c)", "IX/A", "2"). */
typedef struct {
    uint8_t kind;
    char label[CA_LABEL_MAX];
    bool heading; /* a heading line precedes a section label at a line start */
} sem_label;

/* The reading's own lexical layer, shared by the operation reading and the inventory. */
typedef struct {
    size_t b, e;
} sem_run;

#define SEM_RUNS_MAX 128u

/* The runs of t[b, e) outside quotations (depth 0: „ » open, ” « close); false when the marks
 * do not balance or there are more than max runs. */
bool cik_sem_runs(const unsigned char *t, size_t b, size_t e, sem_run *out, size_t max, size_t *n);
/* The quotations of t[b, e) at depth 1: [out[k].b, out[k].e) the words inside the marks. */
bool cik_sem_quotes(const unsigned char *t, size_t b, size_t e, sem_run *out, size_t max,
                    size_t *n);
/* A word (ASCII case-folded) starting a word at t[i], inside t[b, e). */
bool cik_sem_word(const unsigned char *t, size_t i, size_t b, size_t e, const char *w);
/* The unit label at t[i, e) (no heading search). */
void cik_sem_label_at(const unsigned char *t, size_t i, size_t e, sem_label *out);

/* Reads the leading label of the text t[b, e) (the payload's first span). */
void cik_sem_label(const unsigned char *t, size_t b, size_t e, sem_label *out);

/* What the reading found for one record. */
typedef struct {
    uint32_t bits;        /* SEM_* */
    sem_label lead;       /* the new text's leading label (CA_NONE without a new text) */
    uint32_t verbs;       /* SEM_V_* found in the clause */
    uint32_t scope_words; /* SEM_W_* found in the clause */
    uint64_t clause_begin, clause_end; /* the clause read: the designation naming the target and
                                          the words after it, up to the next designation */
} sem_reading;

enum {
    SEM_V_REPEAL = 1u << 0,   /* "hatályát veszti", "hatályukat vesztik" */
    SEM_V_DELETE = 1u << 1,   /* "elhagyásra kerül", "törlésre kerül", "elmarad" */
    SEM_V_INSERT = 1u << 2,   /* "egészül ki", "kiegészül" */
    SEM_V_REPLACE = 1u << 3,  /* "helyébe", "lép" */
    SEM_W_SENTENCE = 1u << 0, /* "mondat…" */
    SEM_W_PHRASE = 1u << 1,   /* "szövegrész…" */
    SEM_W_OPENING = 1u << 2,  /* "nyitó szövegrész", "bevezető szövegrész" */
    SEM_W_CLOSING = 1u << 3,  /* "záró szövegrész" */
    SEM_W_TABLE = 1u << 4,    /* "táblázat", "sora", "oszlopa" */
    SEM_W_WITH_TEXT = 1u << 5 /* "szöveggel": words inserted, or a unit's new wording */
};

/* The facts the decision rests on: the record's (operation, target, scope, texts) and the
 * reading's (the payload's leading label, the clause's verbs and words). The decision is a pure
 * function of them (formal/completeness, F6 and F7). */
typedef struct {
    uint8_t op;            /* am_operation */
    bool sentences;        /* the record is limited to sentences */
    uint8_t scope;         /* ac_scope of its first target */
    bool has_old, has_new; /* its old and new texts */
    uint8_t target_kind;   /* the first target's deepest unit (ca_kind; CA_NONE: none read) */
    bool whole_instrument; /* the first target is an instrument */
    bool label_equal;      /* the payload's leading label is the target's (a numbered
                              subtitle: its number) */
    uint8_t lead_kind;     /* the payload's leading label's kind */
    bool heading;          /* a heading precedes a section label in the payload */
    uint32_t verbs, words; /* SEM_V_*, SEM_W_* of the clause */
    bool unit_named;       /* a whole-instrument record whose instruction designates a unit */
} sem_facts;

uint32_t cik_sem_decide(const sem_facts *f);

/* Reads the instruction behind record e in t[0..n) and compares it with the record.
 * scratch: one chain's room (no allocation here). Deterministic. */
void cik_sem_check(const unsigned char *t, size_t n, const am_edit *e, vf_chain *scratch,
                   sem_reading *out);

/* ---- the independent inventory (C2, C3, design § 5) ---------------------------------------- */

/* An obligation: what the instruction requires, read from its text alone. */
typedef enum {
    INV_REPLACE_TEXT = 1, /* „A” szövegrész helyébe a „B” szöveg, at one location */
    INV_REPEAL_TEXT,      /* „A” szövegrész hatályát veszti / elhagyásra kerül, at one location */
    INV_REENACT,          /* X helyébe a következő rendelkezés lép */
    INV_INSERT,           /* X a következő N. ponttal egészül ki: one per inserted unit */
    INV_REPEAL,           /* X hatályát veszti, per designated unit (or the instrument) */
    INV_RENUMBER,         /* X számozása … változik, X … számozást kap */
    INV_SUBTITLE          /* a subtitle inserted or replaced with its section ("alcímmel") */
} inv_op;

typedef struct {
    uint8_t op;            /* inv_op */
    bool instrument;       /* a whole instrument (no unit path) */
    vf_path path;          /* the location, as the independent chain reads it */
    sem_label unit;        /* INV_INSERT: the inserted unit's label (CA_NONE: unlabelled) */
    uint64_t old_b, old_e; /* the old words' quotation (inside the marks), or 0, 0 */
    uint64_t new_b, new_e; /* the new words' or payload's quotation, or 0, 0 */
    bool every;            /* one phrase, "szövegrészek": every occurrence of it, which no
                              exactly-once record meets */
} inv_obligation;

#define INV_OBLIGATIONS_MAX 128u

enum {
    INV_WHY_QUOTES = 1u << 0,   /* the quotation marks do not balance */
    INV_WHY_LOCATION = 1u << 1, /* an operation with no location read */
    INV_WHY_PAIR = 1u << 2,     /* old words with no new words, or no verb */
    INV_WHY_QUOTE = 1u << 3,    /* a quotation no clause accounts for */
    INV_WHY_NOTHING = 1u << 4,  /* no obligation read at all */
    INV_WHY_BOUND = 1u << 5,    /* more obligations or quotations than the bounds */
    INV_WHY_OPERATION = 1u << 6 /* a record's operation outside the inventory's grammar */
};

typedef struct {
    const unsigned char *t; /* the text read (borrowed) */
    bool resolved;
    uint32_t why; /* INV_WHY_*, when not resolved */
    uint32_t n;
    inv_obligation o[INV_OBLIGATIONS_MAX];
} inv_reading;

/* The reader's working room (the caller's: no allocation, no shared state). */
#define INV_ELEMENTS_MAX 256u
#define INV_PATHS_MAX 256u

typedef struct {
    uint8_t kind;         /* words, a designation, a quotation */
    size_t b, e;          /* a quotation: the words inside the marks */
    size_t paths, npaths; /* a designation: its paths in the store */
} inv_element;

typedef struct {
    vf_chain chain;
    const unsigned char *t;
    size_t n;
    inv_element el[INV_ELEMENTS_MAX];
    size_t nel;
    vf_path store[INV_PATHS_MAX];
    size_t nstore;
    bool overflow;
} inv_scratch;

/* Reads the instruction of the carrier t[cb, ce), with its list's opening words t[ob, oe) (or
 * ob == oe), into obligations. Deterministic, no allocation. */
void cik_inv_read(const unsigned char *t, size_t n, size_t cb, size_t ce, size_t ob, size_t oe,
                  inv_scratch *scratch, inv_reading *out);

/* The correspondence of an instruction's obligations and its records' targets (C3): a
 * multiplicity-preserving matching, each pair agreeing on operation, unit and quoted words. A
 * range on either side covers the units inside it (a granularity difference, not an
 * incompleteness). */
enum {
    INV_MISSING = 1u << 0,   /* an obligation no record target meets */
    INV_SURPLUS = 1u << 1,   /* a record target no obligation accounts for */
    INV_UNRESOLVED = 1u << 2 /* the instruction was not read */
};

typedef struct {
    uint32_t result; /* INV_MISSING | INV_SURPLUS | INV_UNRESOLVED, 0: complete */
    uint32_t missing, surplus;
} inv_match;

void cik_inv_match(const inv_reading *r, const am_edit *const *recs, size_t nrec, inv_match *out);

/* The correspondence's core (formal/completeness, F3): a maximum matching of no obligations and
 * ni items under the relation rel(ctx, o, i). met[o]: obligation o matched; owner[i]: the
 * obligation item i is matched to, or -1. Returns the matching's size, which equals no and ni
 * exactly when a bijection agreeing everywhere exists. no <= INV_OBLIGATIONS_MAX,
 * ni <= INV_ITEMS_MAX. */
#define INV_ITEMS_MAX 512u
size_t cik_inv_bijection(size_t no, size_t ni, bool (*rel)(void *, size_t, size_t), void *ctx,
                         bool *met, int16_t *owner);

/* A cross-carrier dependency: obligation o renumbers a unit (INV_RENUMBER), and target t is a
 * unit under the same parent (a sibling, or the renumbered unit itself). Applying t without the
 * renumbering would collide with the old numbering ("(2) bekezdése (3) bekezdésre változik" in
 * one point, "a következő (2) bekezdéssel egészül ki" in another), so t's record depends on o's
 * instruction. Conservative: an unreadable address depends. */
bool cik_inv_depends(const inv_obligation *o, const am_target *t);

/* Instrument completeness: every amendment formula of the text outside quotations, accounted
 * for. covered(ctx, pos): whether some record's carrier or opening words hold byte pos. */
typedef struct {
    uint32_t formulas;  /* amendment formulas read outside quotations */
    uint32_t covered;   /* inside a record's carrier or opening words */
    uint32_t own;       /* the instrument's own lifecycle ("Ez a rendelet … hatályát veszti") */
    uint32_t uncovered; /* an instruction with no parser record: the instrument is incomplete */
    uint64_t first_uncovered; /* the first one's byte, for the report */
} inv_instrument;

void cik_inv_instrument(const unsigned char *t, size_t n, bool (*covered)(void *, size_t),
                        void *ctx, inv_instrument *out);

/* Whether the formula at byte i of t is the instrument's own lifecycle (the account's "own"
 * test), for drivers that report every uncovered position. */
bool cik_inv_own(const unsigned char *t, size_t i);

#endif
