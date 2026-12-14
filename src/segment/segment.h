/*
 * The segmenter (version 2, A1): an instrument's text as its unit tree, each
 * unit with its address (docs/gold-format.md) and byte span. Internal until
 * the API is fixed in A6 (docs/design/v2-amendments.md).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_SEGMENT_H
#define CIK_SEGMENT_H

#include "../core/internal.h"

typedef enum {
    SEG_BOOK = 1,  /* könyv: "HATODIK KÖNYV" */
    SEG_PART,      /* rész: "ELSŐ RÉSZ" */
    SEG_CHAPTER,   /* fejezet: "I. FEJEZET" */
    SEG_SUBTITLE,  /* alcím: "1. A törvény célja" */
    SEG_SECTION,   /* "1. §", "12/A. §", "6:519. §" */
    SEG_PARAGRAPH, /* "(1)", "(3a)" */
    SEG_POINT,     /* "a)", or a numbered point "1." */
    SEG_SUBPOINT,  /* "aa)", or a letter under a numbered point */
    SEG_ITEM,      /* "ca)" under a letter under a numbered point: "24. c) ca)" */
    SEG_ANNEX      /* "1. melléklet a … törvényhez" (listed last: the fuzz target's range) */
} seg_kind;

#define SEG_LABEL_MAX 24u
#ifndef SEG_ADDRESS_MAX /* overridable only to test overflow (tools/amend_mutants.py) */
#define SEG_ADDRESS_MAX 160u
#endif
/* An address that could not be built in full: the poison byte, which no
 * address holds and which every address built on it inherits. */
#define SEG_ADDRESS_FAILED "\x01"

typedef struct {
    seg_kind kind;
    size_t start, end; /* byte span in the text: the label to the next sibling or ancestor */
    size_t parent;     /* index of the enclosing unit, or SIZE_MAX */
    char label[SEG_LABEL_MAX];     /* as the address writes it: "6:519", "3a", "b", "II" */
    char address[SEG_ADDRESS_MAX]; /* "TV/2012/1 § 68 (2) b)", "TV/2012/1 fejezet:II" */
} seg_unit;

typedef struct {
    seg_unit *u;
    size_t n, cap;
    size_t body_end; /* where the signatures begin, or the text's length */
    size_t resyncs;  /* quotations with a recovered boundary (src/quote/quote.h; diagnostic) */
} seg_units;

/* Segments text[0..len) (valid UTF-8, one instrument as mk_instruments.py
 * writes it) for the instrument key ("TV/2012/1"). */
cik_status cik_seg_build(const cik_alloc *a, const unsigned char *text, size_t len, const char *key,
                         seg_units *out);
void cik_seg_free(const cik_alloc *a, seg_units *s);

#endif /* CIK_SEGMENT_H */
