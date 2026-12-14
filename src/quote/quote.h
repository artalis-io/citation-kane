/*
 * Quotation analysis, shared by the segmenter, the amending-provision parser
 * and (through test/quote_dump.c) the amendment finder: where each quotation
 * of an instrument's text opens and closes, why it closes there, and where an
 * instruction may lie hidden inside one (a gap).
 *
 * Evidence, in order (docs/design/v2-amendments.md § 9c):
 *  1. explicit syntax: „…”, with the gazette's repeated opening marks of a
 *     multi-paragraph block, nesting, and stray marks ("„ XII. FEJEZET");
 *  2. the instrument's own structure: its tabbed section headings ("3. §\t"),
 *     its own annex headings, the next label of its own numbering;
 *  3. the amendment formula grammar: a recovered boundary needs the line after
 *     it to read as an instruction (a strict frame and a named act);
 *  4. (PDF layout: not available in the text representation);
 *  5. otherwise unresolved, and any quotation holding an instruction-shaped
 *     line is reported as a gap, never silently treated as quoted wording.
 *
 * Internal until the API is fixed in A6. Copyright 2026 Artalis. Licensed
 * under the Apache License, Version 2.0.
 */
#ifndef CIK_QUOTE_H
#define CIK_QUOTE_H

#include "../core/internal.h"

/* Why a quotation closes where it does. Everything but QT_EXPLICIT is a
 * recovered boundary; QT_UNRESOLVED runs to the end of the text. */
typedef enum {
    QT_EXPLICIT = 0, /* its closing mark ” */
    QT_ALT_CLOSER,   /* an inline quotation closed by " or “ */
    QT_FRAME,        /* an inline quotation left open, before its own frame words (" szöveg lép") */
    QT_TABLE_MARK,   /* a mark alone on its line inside an open block: a table's closing mark
                        misprinted */
    QT_OWN_HEADING,  /* before the instrument's own tabbed section heading, "3. §\t" */
    QT_OWN_ANNEX,    /* before the instrument's own annex heading, "2. melléklet a …/2013. (…) …
                        rendelethez" */
    QT_OWN_SECTION,  /* an inline quotation, before the instrument's next own section heading
                        with strong text after it ("5. § A …", "5. § (1) …") */
    QT_STRUCTURAL,   /* before the instrument's next own provision that reads as an instruction */
    QT_UNRESOLVED,   /* never closed */
    QT_REASONS
} qt_reason;

typedef struct {
    size_t open;   /* byte offset of „ */
    size_t close;  /* byte offset of the closing mark, or of the recovered boundary */
    uint8_t block; /* the quotation opened a line (new wording), not mid-line */
    uint8_t why;   /* qt_reason */
} qt_quote;

/* A quotation holding a line that reads as an amending instruction of this
 * instrument: an instruction may be hidden in it. */
typedef struct {
    size_t open, close; /* the quotation */
    size_t line;        /* the instruction-shaped line */
    uint8_t why;        /* the quotation's qt_reason */
} qt_gap;

typedef struct {
    qt_quote *q;
    size_t n, cap;
    qt_gap *g;
    size_t ng, gcap;
} qt_quotes;

/* Analyses text[0, len). key is the instrument's key ("R/2013/NGM/77"), for its
 * own annex headings; NULL disables that rule. Quotations are outermost, in
 * order, non-overlapping. */
cik_status cik_quote_build(const cik_alloc *a, const unsigned char *text, size_t len,
                           const char *key, qt_quotes *out);
void cik_quote_free(const cik_alloc *a, qt_quotes *q);

/* The quotation holding byte i, or NULL. */
const qt_quote *cik_quote_at(const qt_quotes *q, size_t i);

/* The reason's name, as test/quote_dump.c prints it ("explicit", …). */
const char *cik_quote_reason(qt_reason r);

#endif
