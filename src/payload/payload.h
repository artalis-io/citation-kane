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

/* ---- repair provenance (A2c.6 § 3 A7; docs/validation/a2c6-space-provenance-2026-12-18.md) ---
 *
 * The issue text a view is made from is the repaired text: the extracted source text plus
 * the spaces tools/mk_text.py --respace inserted where the raw extraction glued words, each
 * recorded in the issue's repair map. A view byte is therefore either an extracted source
 * byte or a recorded insertion. The caller reads the map (the library does no file I/O),
 * converts it to issue byte offsets and passes it; cik_pl_repairs_view maps it through the
 * view's source map, and cik_pl_provenance names every insertion a text field rests on.
 *
 * An insertion is in a field's envelope when it lies in the field's spans, between them, or
 * next to them across whitespace and quotation marks or brackets only. Its class:
 *
 *   PL_INS_OUTSIDE   outside the payload, beyond its delimiting quotation marks: a run of
 *                    marks touches the payload's first (last) token with no whitespace, and
 *                    the space separates that run from a character that is neither whitespace
 *                    nor a mark ("a„P" became "a „P", "P”szöveg" became "P” szöveg"). The
 *                    mark run and the payload's bytes are what they were without it
 *   PL_INS_BOUNDARY  in the envelope, outside the payload's tokens, any other place: between
 *                    two marks ("az„„A" became "az „ „A", R/2016/EMMI/21 § 2), between a mark
 *                    and the payload, in the field's leading or trailing whitespace, between
 *                    spans: it can move where the payload or its quotation begins or ends
 *   PL_INS_WORD      inside the payload, between two letters: two glued words separated
 *   PL_INS_QUOTE     inside the payload, next to a quotation mark
 *   PL_INS_PUNCT     inside the payload, after punctuation (, ; : . ! ? ) ]) and before a
 *                    letter or digit
 *   PL_INS_OTHER     inside the payload, anything else (a digit, a dash, a byte that is no
 *                    space: the map does not fit the view)
 *
 * The repair policy (PL_REPAIR_POLICY, version 1) accepts PL_INS_OUTSIDE only: it is no
 * payload byte and leaves the payload's delimiters intact. Every insertion inside the payload
 * is a byte the print may or may not have; nothing in the text decides it (a glued word pair
 * "azegyéb" and a split word "szak képzettséggel" have the same characters, and the lexicon
 * holds no word forms), so it makes the field unsafe, like every boundary insertion, and the
 * record is refused application (src/qualify/qualify3.h, Q_PRE_PAYLOAD_REPAIR). The policy's
 * version, the map's digest and the insertions are bound into cik-record/3 for every record
 * with an insertion in a field's envelope, so a new map or policy invalidates exactly those
 * witnesses. The corpus evidence for the rule is docs/validation/
 * a2c6-space-provenance-2026-12-18.md. */

#define PL_REPAIR_POLICY "cik-repair-policy/1"

typedef struct {
    const uint64_t *at; /* view offsets of the inserted spaces, ascending and unique (borrowed) */
    size_t n;
    uint8_t digest[32]; /* the repair map's digest, as the caller computed it */
} pl_repairs;

/* Maps inserted spaces at issue offsets issue[0..n) (ascending, unique) to the view v: writes
 * the view offset of each one the view copies to out[0..*nout) (ascending; out holds n). An
 * insertion the view removed (page furniture, a footnote) or replaced by a garbled page's
 * marker has no view byte and is not written. Fails (CIK_ERROR_INVALID_ARGUMENT) when issue is not
 * ascending and unique, or a copied byte is not a space: the map does not belong to the view's
 * issue text. */
cik_status cik_pl_repairs_view(const cik_ing_view *v, const uint64_t *issue, size_t n,
                               uint64_t *out, size_t *nout);

typedef enum {
    PL_INS_WORD = 1,
    PL_INS_QUOTE,
    PL_INS_BOUNDARY,
    PL_INS_PUNCT,
    PL_INS_OTHER,
    PL_INS_OUTSIDE
} pl_ins_class;

typedef struct {
    uint64_t at;  /* the view offset of the inserted space */
    uint8_t cls;  /* pl_ins_class */
    uint8_t safe; /* the repair policy accepts it */
} pl_insertion;

#define PL_INS_MAX 16u

typedef struct {
    uint32_t n;    /* the insertions in the field's envelope (all of them, beyond the bound too) */
    bool overflow; /* more than PL_INS_MAX: unsafe */
    bool unsafe;   /* some insertion the policy does not accept, or overflow */
    pl_insertion i[PL_INS_MAX]; /* the first PL_INS_MAX, in text order */
} pl_provenance;

/* The insertions of rp in the envelope of field r of the view t[0..n). rp may be NULL (no
 * repair map: nothing is inserted). Deterministic; no allocation. */
void cik_pl_provenance(const unsigned char *t, size_t n, const am_text_ref *r, const pl_repairs *rp,
                       pl_provenance *out);

const char *cik_pl_ins_class_name(uint8_t cls);

#endif
