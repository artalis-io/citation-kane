/*
 * Payload fidelity (A2c.6 A1-A3, docs/design/a2c6-transformation-integrity.md § 3): a record's
 * old or new text as source data.
 *
 * The kernel gives a text field as view spans (am_text_ref). A payload printed over several
 * lines has a line break wherever the gazette broke the line, and the break may sit inside a
 * word: after a hard hyphen ("víziközmű-" / "szolgáltató"), after a discretionary
 * hyphenation point ("szakkép-" / "zettséggel"), inside an identifier ("10032000-" /
 * "01220191") or an EU act number ("2007/575/" / "EK"). Every such break is a JOIN with a
 * reason:
 *
 *   PL_SPACE        a word break: one space (not stored; every other join is)
 *   PL_SUSPENDED    a hyphen before a coordinating word or a comma ("hit- és"): hyphen and space
 *   PL_KEEP_HYPHEN  a hard hyphen: the hyphen stays, no space (digits on both sides, or the
 *                   lexicon attests the hyphenated form only)
 *   PL_DROP_HYPHEN  a hyphenation point: the hyphen goes, no space (the lexicon attests the
 *                   joined form only, and the continuation is lower case)
 *   PL_NONE         a slash between alphanumerics ("2007/575/" / "EK"): no space
 *   PL_UNDECIDED    nothing above decides: corpus frequency alone does not establish it
 *
 * and the payload has one of three outcomes:
 *
 *   PL_EXACT_SOURCE            every join is a space (or a suspended hyphen): the text is the
 *                              view's bytes with whitespace runs as single spaces
 *   PL_VERIFIED_NORMALISATION  some join removes a space or a hyphen, each decided by the
 *                              characters or by the lexicon (pl_payload.lexicon says which)
 *   PL_AMBIGUOUS_PAYLOAD       some join is undecided, or there are more decisions than the
 *                              bound: the payload is not established, and application is
 *                              refused (src/qualify/qualify3.h, Q_PRE_PAYLOAD_JOIN)
 *
 * The rendering is a pure function of the view bytes, the spans and the joins, and every join
 * is invertible: the bytes it replaced are the view's [left, right) (with the hyphen at
 * left - 1 for a dropped hyphen), so the original bytes are always recoverable
 * (formal/payload, F1).
 *
 * The lexicon is versioned evidence (tools/payload_lexicon.py, "cik-lexicon/1"): for each
 * word form, the number of issues that print it unbroken. Its digest is bound into every
 * record a lexicon entry decided (cik-record/3), so a new lexicon invalidates the witnesses
 * of exactly those records.
 *
 * Internal. Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_PAYLOAD_H
#define CIK_PAYLOAD_H

#include "../amend/amend.h"

/* ---- the lexicon ------------------------------------------------------------------------- */

typedef struct {
    char *bytes;       /* a NUL-separated copy of the file (owned) */
    const char **form; /* sorted by bytes (owned array, entries point into bytes) */
    uint32_t *issues;  /* the number of issues printing form[i] unbroken */
    size_t n;
    uint8_t digest[32]; /* SHA-256 of the file */
} pl_lexicon;

/* Parses a "cik-lexicon/1" file: its header, then "FORM\tISSUES" lines sorted by the bytes of
 * FORM and unique. Fails (CIK_ERROR_INVALID_ARGUMENT) on anything else. */
cik_status cik_pl_lexicon_load(const cik_alloc *a, const unsigned char *bytes, size_t len,
                               pl_lexicon *out);
void cik_pl_lexicon_free(const cik_alloc *a, pl_lexicon *lx);
/* The issues printing form[0..n) unbroken; 0 when it is absent or lx is NULL. */
uint32_t cik_pl_lexicon_issues(const pl_lexicon *lx, const unsigned char *form, size_t n);

/* The lexicon's decision threshold: one form attested in at least this many issues, the
 * other in none. */
#define PL_LEXICON_MIN_ISSUES 2u

/* ---- joins ------------------------------------------------------------------------------- */

typedef enum {
    PL_SPACE = 1,
    PL_SUSPENDED,
    PL_KEEP_HYPHEN,
    PL_DROP_HYPHEN,
    PL_NONE,
    PL_UNDECIDED
} pl_reason;

typedef enum {
    PL_EXACT_SOURCE = 0,
    PL_VERIFIED_NORMALISATION = 1,
    PL_AMBIGUOUS_PAYLOAD = 2
} pl_class;

enum { PL_BY_CHARACTERS = 0, PL_BY_LEXICON = 1 };

typedef struct {
    uint64_t left;  /* the end of the left token (exclusive): the break starts here */
    uint64_t right; /* the start of the right token: the break ends here */
    uint64_t at;    /* the join's offset in the rendering: where view[left, right) was (for a
                       dropped hyphen, view[left - 1, right)) */
    uint8_t reason; /* pl_reason, never PL_SPACE */
    uint8_t by;     /* PL_BY_CHARACTERS or PL_BY_LEXICON */
    uint32_t kept, dropped; /* the lexicon's counts, when it was asked */
} pl_join;

#define PL_JOINS_MAX 64u

typedef struct {
    uint32_t breaks; /* every break read (line breaks and span boundaries), spaces included */
    uint32_t n;      /* the joins that are not spaces, in text order */
    bool overflow;   /* more than PL_JOINS_MAX of them: ambiguous */
    uint8_t cls;     /* pl_class */
    bool lexicon;    /* some join was decided by the lexicon */
    pl_join j[PL_JOINS_MAX];
} pl_payload;

/* Reads every break of the text field r of t[0..n): each whitespace run holding a line break
 * (LF, CR or FF) inside a span, and each boundary between two spans. lx may be NULL: every
 * question for the lexicon is then undecided. Deterministic; no allocation. */
void cik_pl_read(const unsigned char *t, size_t n, const am_text_ref *r, const pl_lexicon *lx,
                 pl_payload *out);

/* The rendered text: the spans' bytes, leading and trailing whitespace dropped, every
 * whitespace run one space except at a join that removes it (and its hyphen). Writes at most
 * cap bytes (no terminator) and returns the full length. An undecided join renders as a
 * space. */
size_t cik_pl_render(const unsigned char *t, size_t n, const am_text_ref *r, const pl_payload *p,
                     char *out, size_t cap);

const char *cik_pl_reason_name(uint8_t reason);
const char *cik_pl_class_name(uint8_t cls);

#endif
