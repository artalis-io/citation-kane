/*
 * Issue-level boundary verification (A2c.5, docs/design/a2c5-source-integrity.md § 4A, § 9).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * cik_ing_verify partitions the extracted text of one Magyar Közlöny issue
 * (mk/text-raw, the repaired pdftotext output) into ordered, disjoint regions
 * that cover every byte. It never reads the splitter's instrument files: they
 * are an untrusted proposal. An instrument region is established only when a
 * body heading agrees with a contents entry of the issue and with structural
 * evidence (the contents page, a signature block before it, or numbering
 * restarting after it). Anything it cannot establish is unresolved, never
 * dropped and never merged into a neighbour silently.
 *
 * Public since API version 2 (include/cik.h: cik_ing_verify, the regions, the
 * views); this header is the library's own view of the same objects.
 */
#ifndef CIK_INGEST_H
#define CIK_INGEST_H

#include "../core/internal.h"

/* The segmentation version; part of every partition digest. */
#define CIK_ING_VERSION CIK_SEGMENTATION_VERSION

enum {
    ING_INSTRUMENT = 1, /* an instrument of the issue, with its key */
    ING_CONTENTS = 2,   /* the table of contents */
    ING_PART = 3,       /* a part heading ("III. Kormányrendeletek") */
    ING_FURNITURE = 4,  /* masthead, or text before the first part that is only page furniture */
    ING_EDITORIAL = 5,  /* the imprint at the end of the issue */
    ING_OTHER = 6,      /* a contents item with no instrument key (court decisions, the
                           consolidated Fundamental Law): located, owned by no instrument */
    ING_UNRESOLVED = 7  /* not established; ING_WHY_* says why */
};

/* Evidence of an established boundary. */
enum {
    ING_EV_CONTENTS = 1u << 0,  /* a contents entry with the same key */
    ING_EV_HEADING = 1u << 1,   /* a body heading under the verifier's grammar */
    ING_EV_PAGE = 1u << 2,      /* the heading's printed page equals the entry's */
    ING_EV_SIGNATURE = 1u << 3, /* a signature block (or a part heading) just before it */
    ING_EV_NUMBERING = 1u << 4  /* numbering restarts just after it */
};

/* Why a region is unresolved. */
enum {
    ING_WHY_NO_ENTRY = 1u << 0,     /* a heading with no contents entry */
    ING_WHY_NO_HEADING = 1u << 1,   /* a contents entry whose heading was not found here */
    ING_WHY_NO_STRUCTURE = 1u << 2, /* heading and entry agree, but no structural evidence */
    ING_WHY_AMBIGUOUS = 1u << 3,    /* several headings with evidence for one entry */
    ING_WHY_ANNEX = 1u << 4,        /* an annex caption names another instrument of the issue */
    ING_WHY_UNCLASSIFIED = 1u << 5, /* text after a part heading, or before the first one,
                                       that no heading accounts for */
    ING_WHY_NO_CONTENTS = 1u << 6   /* no contents, or no part heading after it */
};

/* Grammar rules, for the splitter-mutant tests: a set bit removes the rule. */
enum {
    ING_RULE_ACT_ARTICLE = 1u << 0,      /* "A 2012. évi XVIII. törvény" */
    ING_RULE_MULTILINE_ISSUER = 1u << 1, /* an issuer printed over two or three lines */
    ING_RULE_BARE_KIND = 1u << 2,        /* "… NFM rendelet", "… Korm. határozat" */
    ING_RULE_NUMBER_DOT = 1u << 3,       /* "13/2019 (IV. 12.)" */
    ING_RULE_DATE_DOT = 1u << 4,         /* "(XII. 18)" */
    ING_RULE_DATE_SPACE = 1u << 5        /* "(VI. 29. )" */
};

#define ING_KEY_MAX 96

typedef struct {
    size_t start, end;     /* bytes of the issue text, end exclusive */
    uint32_t cls;          /* ING_* */
    char key[ING_KEY_MAX]; /* instrument: the address key ("R/2014/KORM/87"), or "D:" and the
                              designation when the scanner gives none; other: "D:" and the
                              designation, or ""; else "" */
    uint32_t evidence;     /* ING_EV_* */
    uint32_t why;          /* ING_WHY_* when unresolved */
    uint32_t page;         /* printed page where the region starts; 0 when unknown */
} ing_region;

/* A contents entry and what became of it. */
enum {
    ING_ENTRY_MATCHED = 1, /* a body heading with its key (established or not) */
    ING_ENTRY_LOCATED = 2, /* an item without a key, located on its page */
    ING_ENTRY_MISSING = 3  /* no heading found */
};

typedef struct {
    size_t start, end;     /* the entry's lines in the text */
    uint32_t page;         /* the page it gives */
    uint32_t status;       /* ING_ENTRY_* */
    char key[ING_KEY_MAX]; /* the key, "D:" and the designation, or "T:" and the start of
                              its text when it has no designation */
} cik_ing_entry;

/* The partition (public as an opaque cik_ing_partition, include/cik.h). */
struct cik_ing_partition {
    cik_alloc alloc; /* the creating context's allocator: the partition outlives it */
    ing_region *regions;
    size_t count;
    char text_digest[72]; /* "sha256:" and 64 hex digits of the text */
    char digest[72];      /* "sha256:" over CIK_ING_VERSION, the text digest and the regions */
    char date[11];        /* the issue date, "YYYY-MM-DD", or "" */
    /* the contents reconciliation */
    size_t entries;       /* contents entries */
    size_t keyed;         /* entries with a designation */
    size_t established;   /* instrument regions */
    size_t missing;       /* entries with no heading found */
    cik_ing_entry *entry; /* the contents entries, in order (orphan lines excluded) */
    cik_ing_region *pub;  /* the regions in the public layout, keys pointing into `regions` */
};

/* cik_ing_verify (public) with grammar rules removed: `rules_off` (ING_RULE_*; 0 in
 * production) is for the splitter-mutant tests. The context resolves designations to address
 * keys. Freed with cik_ing_free. */
cik_status cik_ing_partition_build(const cik_context *context, const char *text, size_t length,
                                   uint32_t rules_off, cik_ing_partition **out);

/* ---- instrument views (stage 2) ---------------------------------------------------------- */

/* The cleaning version: tools/mk_instruments.py's rules (see view.c). */
#define CIK_ING_VIEW_VERSION CIK_VIEW_VERSION

/* The view's map (A2c.5 stage 4): every byte of the region [start, end) is accounted for
 * exactly once, either by a segment of the view or by a removed interval, each with its
 * provenance. Segments tile the view [0, length) in order, and their issue ranges and the
 * removed intervals, taken together in issue order, tile [start, end).
 *
 *   ING_SEG_COPY      view bytes [vstart, vstart + vlen) are issue bytes [istart, ...): vlen
 *                     == ilen, byte for byte
 *   ING_SEG_FOLD      one character, normalised: a font substitute (õ Õ û Û, and Ę ŋ Ħ ť in
 *                     2011) or a no-break space, as its folded form
 *   ING_SEG_LINE_END  one LF for a line terminator (LF, CR, CRLF or a form feed) of a kept
 *                     line: a line of content, or an empty line between two
 *   ING_SEG_FINAL     the view's final LF, inserted (ilen 0) when its last line has no
 *                     terminator in the region
 *   ING_SEG_MARKER    "[[garbled page]]" for a garbled page's bytes in the region
 *
 * Removed intervals (vlen 0), each a whole line with its terminator unless stated:
 *   ING_RM_HEADER       the running header, among a page's first or last three non-empty
 *                       lines
 *   ING_RM_PAGE_NUMBER  a bare page number there
 *   ING_RM_FOOTNOTE     a footnote block's line at a page's foot
 *   ING_RM_EMPTY        an empty line before the view's first line or after its last
 *   ING_RM_GARBLED      a line of a garbled page whose marker lies before the region
 *   ING_RM_LINE_END     the terminator of a whole view's last line (a whole view has no
 *                       final LF) */
enum { ING_SEG_COPY = 1, ING_SEG_FOLD, ING_SEG_LINE_END, ING_SEG_FINAL, ING_SEG_MARKER };

enum {
    ING_RM_HEADER = 1,
    ING_RM_PAGE_NUMBER,
    ING_RM_FOOTNOTE,
    ING_RM_EMPTY,
    ING_RM_GARBLED,
    ING_RM_LINE_END
};

typedef struct {
    size_t vstart, vlen;
    size_t istart, ilen;
    uint32_t kind; /* ING_SEG_* */
} cik_ing_seg;

typedef struct {
    size_t istart, ilen;
    uint32_t reason; /* ING_RM_* */
} cik_ing_removed;

/* The view (public as an opaque cik_ing_view, include/cik.h). */
struct cik_ing_view {
    cik_alloc alloc; /* the creating context's allocator */
    char *text;      /* NUL-terminated for convenience; `length` bytes */
    size_t length;
    cik_ing_seg *seg; /* ordered, tiling [0, length) */
    size_t nseg;
    cik_ing_removed *rm; /* the removed intervals, in issue order */
    size_t nrm;
    size_t start, end; /* the region of the issue it views */
    size_t garbled;    /* garbled pages overlapping the region */
};

enum {
    ING_VIEW_WHOLE = 1u << 0 /* no stripping and no final LF: the cleaned text itself, as
                                mk_instruments.clean_pages returns it (for the differential) */
};

/* The view of issue bytes [start, end) (a region of the partition). `year` selects the 2011
 * font folds. start and end must be line starts (or the text's end), as every partition
 * boundary is. Fails on invalid UTF-8 or arguments, or memory. Freed with cik_ing_view_free
 * (public). cik_ing_view_create (public) is this for a region of a partition. */
cik_status cik_ing_view_make(const cik_context *context, const char *text, size_t length,
                             size_t start, size_t end, int year, uint32_t flags,
                             cik_ing_view **out);

#endif
