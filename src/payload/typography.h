/*
 * Typographic fidelity of a payload (A3 phase 0,
 * docs/validation/a3-phase0-corrective-2026-12-18.md).
 *
 * The gazette prints superscripts and subscripts: "4,0 m²/m²", "100 m³/h", "CO₂-kibocsátás".
 * The issue text (pdftotext -raw) keeps the raised or lowered digit as a plain digit and ends
 * the line after it, because the next glyph is back on the baseline: "m2\n/m2\n,",
 * "CO2\n-kibocsátásának". Payload joins (payload.h) read such a break as a word break, so the
 * record said "m2 /m2 ," where the law says "m²/m²,".
 *
 * A SCRIPT SITE is a token of a text field that ends in ASCII letters followed by one or two
 * digits ("m2", "/m3", "CO2"), followed in the view by a whitespace run holding a line break.
 * Measured on the corpus's issue PDFs (word boxes, the receipt): where the byte after the
 * break is a mark that never opens a printed line ("," "." ";" ":" ")" "/" "-" "!" "?" or a
 * closing quotation mark), the digit was a script and nothing separated it from the mark
 * (238 of 238 located occurrences); where it is a letter, the break may be a printed line's
 * end and the digit plain (3 of 80). A digit that stays on its line ("m2 nettó") is plain in
 * the print.
 *
 * Each site is decided by the versioned table TY_TABLE (the letters and digits, and whether
 * the digits are raised or lowered there):
 *
 *   TY_SUPER, TY_SUB  the next byte is such a mark and the table holds the token: the digits
 *                     render as superscripts (subscripts), the break as nothing
 *   TY_UNDECIDED      anything else at a site: the next byte is a letter, digit or other mark
 *                     and the table holds the token (the digit's form and the space are not
 *                     established), or the next byte is such a mark and the table does not
 *                     hold the token (a script it cannot name). The payload is not established:
 *                     application is refused (Q_PRE_PAYLOAD_JOIN)
 *
 * A token outside the table followed by a letter is no site: its break is a word break, as
 * before. Every decision, the table's version and the sites are bound into the record's
 * identity (cik_ty_bind) for every record with a site, so a witness issued before stops
 * qualifying; a record without sites keeps its digest.
 *
 * Internal. Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_TYPOGRAPHY_H
#define CIK_TYPOGRAPHY_H

#include "payload.h"

#define TY_TABLE "cik-typography/1"

typedef enum { TY_SUPER = 1, TY_SUB, TY_UNDECIDED } ty_kind;

typedef struct {
    uint64_t at;    /* the view offset of the script digits */
    uint64_t end;   /* their end: the whitespace run starts here */
    uint64_t right; /* the first byte after the run */
    uint8_t kind;   /* ty_kind */
    uint8_t glued;  /* the break renders as nothing (an established site) */
    uint8_t entry;  /* the table entry, or TY_NO_ENTRY */
} ty_site;

#define TY_NO_ENTRY 255u
#define TY_SITES_MAX 32u

typedef struct {
    uint32_t n;     /* the sites, in text order (the first TY_SITES_MAX) */
    bool overflow;  /* more than TY_SITES_MAX: ambiguous */
    bool ambiguous; /* some site is TY_UNDECIDED, or overflow */
    ty_site s[TY_SITES_MAX];
} ty_payload;

/* Reads the script sites of field r of the view t[0..n). Deterministic; no allocation. */
void cik_ty_read(const unsigned char *t, size_t n, const am_text_ref *r, ty_payload *out);

/* The field rendered as cik_pl_render renders it, with every established site's digits as
 * their superscript or subscript characters and the break after it removed. With no
 * established site it is cik_pl_render's rendering byte for byte. Writes at most cap bytes
 * and returns the full length. */
size_t cik_ty_render(const unsigned char *t, size_t n, const am_text_ref *r, const pl_payload *p,
                     const ty_payload *y, char *out, size_t cap);

/* Binds the sites of a record's four fields into its digest (cik-record/3): unchanged when no
 * field has a site. */
void cik_ty_bind(const ty_payload y[4], uint8_t record[32]);

/* the letters and digits of table entry k ("m2"), or "" */
const char *cik_ty_entry(uint8_t k);
const char *cik_ty_kind_name(uint8_t kind);

#endif
