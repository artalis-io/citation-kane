/*
 * Citation Kane: finds citations of Hungarian law in text and resolves them to
 * canonical provision addresses. The only public header.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * Status of this interface: milestone C4. It finds instrument identifiers
 * (acts, decrees, resolutions, the Fundamental Law, EU acts), abbreviations
 * (a dated table and the document's own short titles), self-references, and
 * the units after them or on their own (sections, paragraphs, points,
 * articles, annexes, structure; lists and ranges), carried within a sentence
 * where that is safe. It checks resolved citations against a dated
 * legislation source the caller implements: does the provision exist, was it
 * in force on a date, does a quote match its text. The library holds no law
 * texts.
 */
#ifndef CIK_H
#define CIK_H

#include <stddef.h>
#include <stdint.h>

#if defined(_WIN32) && defined(CIK_SHARED_BUILD)
#define CIK_API __declspec(dllexport)
#elif defined(_WIN32) && defined(CIK_SHARED)
#define CIK_API __declspec(dllimport)
#elif defined(__GNUC__) || defined(__clang__)
#define CIK_API __attribute__((visibility("default")))
#else
#define CIK_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

#define CIK_API_VERSION 2u

/* Public discriminants have a fixed representation; their values are ABI. */
typedef uint32_t cik_status;

enum {
    CIK_OK = 0,
    CIK_ERROR_INVALID_ARGUMENT = 1,
    CIK_ERROR_OUT_OF_MEMORY = 2,
    CIK_ERROR_LIMIT = 3, /* the input exceeds a documented bound */
    CIK_ERROR_INTERNAL = 4
};

typedef void *(*cik_allocate_fn)(void *context, size_t size);
typedef void *(*cik_reallocate_fn)(void *context, void *allocation, size_t size);
typedef void (*cik_release_fn)(void *context, void *allocation);

/* malloc/realloc/free semantics with alignment suitable for every C type. All
 * three must be set, or all NULL for the C library allocator. Callbacks may be
 * called concurrently and must stay valid until the context is freed. */
typedef struct {
    size_t struct_size;
    void *context;
    cik_allocate_fn allocate;
    cik_reallocate_fn reallocate;
    cik_release_fn release;
} cik_allocator;

/* One entry of the abbreviation table. Its layout is fixed: a later version
 * adds a new type rather than growing this one. */
typedef struct {
    const char *abbreviation; /* as written, UTF-8: "Ptk.", "Áfa tv." (under 64 bytes) */
    const char *instrument;   /* an address key: "TV/2013/5" */
    const char *valid_from;   /* "YYYY-MM-DD", or NULL for an open start */
    const char *valid_to;     /* "YYYY-MM-DD", or NULL for an open end */
} cik_abbreviation;

/* Leave out the built-in table (data/abbreviations.json, sourced entries). */
#define CIK_ABBREVIATIONS_NO_BUILTIN 1u

typedef struct {
    size_t struct_size;
    uint32_t api_version;
    cik_allocator allocator;
    /* From C3. Abbreviations the caller adds: an abbreviation listed here
     * replaces every built-in entry for it. Copied at creation. A struct_size
     * that ends before these fields means none and the built-in table. */
    const cik_abbreviation *abbreviations;
    size_t abbreviation_count;
    uint32_t abbreviation_flags; /* CIK_ABBREVIATIONS_* */
} cik_options;

#define CIK_OPTIONS_INIT                                                                           \
    {sizeof(cik_options),                                                                          \
     CIK_API_VERSION,                                                                              \
     {sizeof(cik_allocator), NULL, NULL, NULL, NULL},                                              \
     NULL,                                                                                         \
     0,                                                                                            \
     0}

/* Largest text one cik_scan call accepts, in bytes. */
#define CIK_MAX_TEXT_BYTES ((size_t)64 << 20)

typedef struct {
    size_t struct_size;
    /* The instrument the text belongs to, as an address key ("TV/2012/1"),
     * or NULL: printable ASCII without spaces, shorter than 48 bytes.
     * Self-references ("e törvény 5. §") resolve to it when its type matches;
     * a bare unit ("a 12. § (3) bekezdése") when it has such units and the
     * sentence names no other instrument first. Borrowed for the call. */
    const char *instrument;
    /* The document date, "YYYY-MM-DD", or NULL. Abbreviations resolve through
     * the table entries valid on it; without it, through every entry. */
    const char *date;
} cik_scan_options;

#define CIK_SCAN_OPTIONS_INIT {sizeof(cik_scan_options), NULL, NULL}

typedef uint32_t cik_citation_status;

enum {
    CIK_RESOLVED = 0,  /* every target has a known instrument */
    CIK_PARTIAL = 1,   /* units known, instrument unknown ("?") */
    CIK_AMBIGUOUS = 2, /* several readings: an abbreviation with several
                          table entries valid on the date ("Szt.") */
    CIK_UNRESOLVED = 3 /* recognised, but no address can be formed: a local
                          decree, a range above the last level ("21–28. §
                          (1) bekezdése"), units deeper than the grammar */
};

/* One target: a provision, or a range of provisions when `to` is set.
 * Addresses follow docs/gold-format.md ("TV/2013/5", "R/2011/KORM/338"). */
typedef struct {
    const char *from;
    const char *to; /* NULL unless the target is a range */
} cik_target;

/* How the instrument of a citation was found. */
typedef uint32_t cik_basis;

enum {
    CIK_BASIS_NONE = 0,       /* no instrument: partial or unresolved */
    CIK_BASIS_WRITTEN = 1,    /* its identifier is written out ("2012. évi I. törvény") */
    CIK_BASIS_TABLE = 2,      /* an abbreviation, through the table ("Mt.") */
    CIK_BASIS_DEFINITION = 3, /* a short title the text defines ("(a továbbiakban: Mttv.)") */
    CIK_BASIS_CONTEXT = 4,    /* cik_scan_options.instrument: "e törvény", a bare unit */
    CIK_BASIS_CARRIED = 5     /* an instrument named earlier in the sentence */
};

/* One citation. Offsets are bytes into the scanned text, end exclusive.
 * Strings and arrays are owned by the result and valid until it is freed.
 * An ambiguous citation's targets hold reading_count readings one after
 * another, each target_count / reading_count long; otherwise reading_count
 * is 1, or 0 when there are no targets. */
typedef struct {
    size_t struct_size;
    size_t start;
    size_t end;
    cik_citation_status status;
    size_t target_count;
    const cik_target *targets;
    size_t reading_count; /* from C3 */
    cik_basis basis;      /* from C3 */
} cik_citation;

typedef struct cik_context cik_context;
typedef struct cik_result cik_result;

/* A context is immutable after creation and may be shared across threads.
 * Abbreviation entries are folded as the scanner folds text (no-break
 * spaces, õ/û, typographic quotes). An entry the scanner could never match
 * fails with CIK_ERROR_INVALID_ARGUMENT, as do malformed ones: it must be 1-3
 * words separated by single spaces, start with a capital letter or "tv.",
 * and no word may end in ",;:)]!?\"'" or hold a case suffix ("Art.-vel"). */
CIK_API cik_status cik_context_create(const cik_options *options, cik_context **out);
CIK_API void cik_context_free(cik_context *context); /* NULL is a no-op */

/* Scans `length` bytes of UTF-8 (need not be NUL-terminated). Invalid UTF-8
 * or a date that is not a calendar date fails with CIK_ERROR_INVALID_ARGUMENT;
 * more than CIK_MAX_TEXT_BYTES with CIK_ERROR_LIMIT. On failure *out is NULL.
 * Work is linear in the length: about 35 ns a byte for legislative text on
 * a 2021 laptop core, and up to about 70 times that for text made of nothing
 * but list labels ("1.-2., 1.-2., …"), so a caller scanning untrusted text
 * should bound its length. Memory while scanning: about 10 bytes per input
 * byte, plus the result. */
CIK_API cik_status cik_scan(const cik_context *context, const char *text, size_t length,
                            const cik_scan_options *options, cik_result **out);
CIK_API size_t cik_result_count(const cik_result *result);
/* NULL when i is out of range. */
CIK_API const cik_citation *cik_result_get(const cik_result *result, size_t i);
CIK_API void cik_result_free(cik_result *result); /* NULL is a no-op */

/* ---- checking (C4) ----------------------------------------------------------
 *
 * The caller implements cik_source over its own dated legislation store;
 * cik_check asks it about each target of a citation. Addresses are the
 * strings the scanner returns (docs/gold-format.md, "Addresses"), such as
 * "TV/2013/5 § 6:519 (1) b)" or "TV/2017/150" for a whole instrument. Dates
 * are "YYYY-MM-DD". */

/* Largest quote cik_check accepts, in bytes. */
#define CIK_MAX_QUOTE_BYTES ((size_t)1 << 20)

typedef uint32_t cik_existence;

enum {
    CIK_SOURCE_FOUND = 0,     /* the provision exists in the source */
    CIK_SOURCE_NOT_FOUND = 1, /* the source covers the instrument and the provision
                                 never existed in it, or the instrument is unknown
                                 to a source that claims to cover all of them */
    CIK_SOURCE_NO_DATA = 2    /* the source cannot say (an instrument it lacks) */
};

/* What a source reports about one provision. cik_check sets struct_size and
 * clears the rest before each lookup. */
typedef struct {
    size_t struct_size;
    cik_existence existence;
    /* CIK_SOURCE_FOUND: the in-force interval that contains the date, or else
     * the nearest one; both ends inclusive ("YYYY-MM-DD", the last day in
     * force), NULL for an open end. Both NULL: in force on every date. */
    const char *in_force_from;
    const char *in_force_to;
    /* The provision's text as in force on the date, UTF-8, or NULL when the
     * source has none. Needed only to compare a quote. */
    const char *text;
    size_t text_length;
} cik_provision;

/* Looks up one address as on the date. Returns CIK_OK after filling *out;
 * any other status aborts the check and is returned by cik_check. The
 * strings in *out are borrowed: they must stay valid until the next lookup
 * call on the same source or until cik_check returns. Called from the
 * thread that calls cik_check; a source shared between threads must allow
 * concurrent lookups. */
typedef cik_status (*cik_lookup_fn)(void *user, const char *address, const char *date,
                                    cik_provision *out);

typedef struct {
    size_t struct_size;
    void *user;
    cik_lookup_fn lookup;
} cik_source;

typedef uint32_t cik_verdict_kind;

enum {
    CIK_VALID = 0,             /* exists and in force on the date; the quote, if any, matches */
    CIK_NO_SUCH_PROVISION = 1, /* the source says the instrument or unit does not exist */
    CIK_NOT_IN_FORCE = 2,      /* exists, but not in force on the date (see the interval) */
    CIK_QUOTE_MISMATCH = 3,    /* in force, but the quote differs (see the offsets) */
    CIK_UNCHECKED = 4          /* not checked; the reason says why */
};

typedef uint32_t cik_unchecked_reason;

enum {
    CIK_CHECKED = 0,             /* the verdict is not CIK_UNCHECKED */
    CIK_REASON_NOT_RESOLVED = 1, /* the citation is partial or unresolved */
    CIK_REASON_AMBIGUOUS = 2,    /* the citation has several readings */
    CIK_REASON_NO_DATA = 3,      /* the source lacks the provision */
    CIK_REASON_NO_TEXT = 4,      /* a quote was given, but the source has no text */
    CIK_REASON_RANGE = 5         /* a quote was given, but every target is a range */
};

/* The outcome of a check. Set struct_size before the call. */
typedef struct {
    size_t struct_size;
    cik_verdict_kind verdict;
    cik_unchecked_reason reason;
    /* The target the verdict is about: an index into the citation's targets
     * (0 for cik_check_address), and for a range whether its `to` end. For
     * CIK_VALID, 0. */
    size_t target;
    uint32_t range_end;
    /* CIK_NOT_IN_FORCE: the interval the source reported, "" for an open end. */
    char in_force_from[11];
    char in_force_to[11];
    /* CIK_QUOTE_MISMATCH: the first difference, as byte offsets into the
     * caller's quote and into the target's text (the best-matching target),
     * at the end of the longest part of the quote found in order. */
    size_t quote_offset;
    size_t text_offset;
} cik_verdict;

/* Checks every target of a citation as on the date (both ends of a range).
 * The verdict is the most definite finding over the targets, in this order:
 * CIK_NO_SUCH_PROVISION, CIK_NOT_IN_FORCE, CIK_UNCHECKED (no data), then the
 * quote. A quote (NULL for none) matches when it occurs in the text of one
 * of the single-provision targets after normalisation: whitespace runs are
 * one space, quotation marks and dashes are unified, õ/û read as ő/ű, soft
 * hyphens and zero-width spaces are dropped, and an ellipsis in the quote
 * ("…", "...", "[…]", "(…)") stands for omitted text, its parts matching in
 * order. One pair of quotation marks around the whole quote is ignored.
 * Anything else is a difference; case counts. A partial, unresolved
 * or ambiguous citation is CIK_UNCHECKED without calling the source.
 * Invalid UTF-8 in the quote or the source's text, a date that is not a
 * calendar date, a quote with nothing to compare once normalised (" … ", or
 * a non-NULL quote of length 0), or a source result out of contract fail
 * with CIK_ERROR_INVALID_ARGUMENT; a quote longer than CIK_MAX_QUOTE_BYTES or
 * a source text longer than CIK_MAX_TEXT_BYTES with CIK_ERROR_LIMIT. Memory:
 * about ten times the quote's size plus the text's size, freed on return. */
CIK_API cik_status cik_check(const cik_context *context, const cik_source *source,
                             const cik_citation *citation, const char *date, const char *quote,
                             size_t quote_length, cik_verdict *out);

/* The same for one address the caller already has. */
CIK_API cik_status cik_check_address(const cik_context *context, const cik_source *source,
                                     const char *address, const char *date, const char *quote,
                                     size_t quote_length, cik_verdict *out);

CIK_API const char *cik_verdict_string(cik_verdict_kind verdict);
CIK_API const char *cik_reason_string(cik_unchecked_reason reason);

/* ---- Issue segmentation and instrument views (API version 2) ---------------
 *
 * cik_ing_verify partitions the extracted text of one Magyar Közlöny issue into
 * ordered, disjoint regions covering every byte (conservation). An instrument
 * region is established only when a body heading agrees with a contents entry
 * of the issue and with structural evidence; anything it cannot establish is
 * unresolved, never dropped and never merged into a neighbour. The partition's
 * digest covers CIK_SEGMENTATION_VERSION, the text's SHA-256 and every region,
 * so a witness bound to it goes stale when the segmentation changes.
 *
 * cik_ing_view_create gives the text an amendment parser reads for one region:
 * its lines cleaned of page furniture (CIK_VIEW_VERSION), with a map from every
 * view byte back to the issue's text. Every byte of the region is accounted
 * for exactly once: copied, normalised (a font substitute folded, a line
 * terminator as LF, a garbled page as one marker line) or removed with its
 * reason (running header, page number, footnote, leading or trailing empty
 * line). cik-view/2 maps a line feed to its own terminator; cik-view/1 mapped
 * it to every byte up to the next kept line. The view's text is the same. */

#define CIK_SEGMENTATION_VERSION "cik-ing/1"
#define CIK_VIEW_VERSION "cik-view/2"
/* The identity witness format and the qualification policy that reads it
 * (internal in this release; stated so that consumers can pin them). */
#define CIK_WITNESS_VERSION 2u
#define CIK_QUALIFICATION_POLICY "cik-qualify/2"

typedef uint32_t cik_region_class;

enum {
    CIK_REGION_INSTRUMENT = 1, /* an instrument of the issue, with its key */
    CIK_REGION_CONTENTS = 2,   /* the table of contents */
    CIK_REGION_PART = 3,       /* a part heading ("III. Kormányrendeletek") */
    CIK_REGION_FURNITURE = 4,  /* the masthead, or text before the first part that is
                                  only page furniture */
    CIK_REGION_EDITORIAL = 5,  /* the imprint */
    CIK_REGION_OTHER = 6,      /* a contents item without an instrument key */
    CIK_REGION_UNRESOLVED = 7  /* not established; see `unresolved` */
};

/* What establishes an instrument region (bits of cik_ing_region.evidence). */
enum {
    CIK_EVIDENCE_CONTENTS = 1u << 0,  /* a contents entry with the same key */
    CIK_EVIDENCE_HEADING = 1u << 1,   /* a body heading */
    CIK_EVIDENCE_PAGE = 1u << 2,      /* the heading's printed page equals the entry's */
    CIK_EVIDENCE_SIGNATURE = 1u << 3, /* a signature block or part heading just before it */
    CIK_EVIDENCE_NUMBERING = 1u << 4  /* numbering restarts just after it */
};

/* Why a region is unresolved (bits of cik_ing_region.unresolved). */
enum {
    CIK_UNRESOLVED_NO_ENTRY = 1u << 0,     /* a heading with no contents entry */
    CIK_UNRESOLVED_NO_HEADING = 1u << 1,   /* a contents entry whose heading was not found */
    CIK_UNRESOLVED_NO_STRUCTURE = 1u << 2, /* heading and entry agree; no structural evidence */
    CIK_UNRESOLVED_AMBIGUOUS = 1u << 3,    /* several candidate headings for one entry */
    CIK_UNRESOLVED_ANNEX = 1u << 4,        /* an annex caption names another instrument */
    CIK_UNRESOLVED_UNCLASSIFIED = 1u << 5, /* text no heading accounts for */
    CIK_UNRESOLVED_NO_CONTENTS = 1u << 6   /* no contents, or no part heading after it */
};

typedef struct {
    size_t struct_size;
    size_t start, end;             /* bytes of the issue's text, end exclusive */
    cik_region_class region_class; /* CIK_REGION_* */
    uint32_t evidence;             /* CIK_EVIDENCE_* (instrument regions) */
    uint32_t unresolved;           /* CIK_UNRESOLVED_* (unresolved regions) */
    uint32_t page;                 /* the printed page where it starts; 0 when unknown */
    const char *key; /* an instrument's address key ("R/2014/KORM/87"), or "D:" and its
                        printed designation when it has none; "" for other classes */
} cik_ing_region;

typedef struct cik_ing_partition cik_ing_partition;
typedef struct cik_ing_view cik_ing_view;

/* Partitions `length` bytes of UTF-8 (mk/text-raw; need not be NUL-terminated).
 * Invalid UTF-8 or arguments fail with CIK_ERROR_INVALID_ARGUMENT, a text longer
 * than CIK_MAX_TEXT_BYTES with CIK_ERROR_LIMIT. The partition keeps the
 * context's allocator and outlives the context; it does not keep the text. */
CIK_API cik_status cik_ing_verify(const cik_context *context, const char *text, size_t length,
                                  cik_ing_partition **out);
CIK_API void cik_ing_free(cik_ing_partition *partition); /* NULL is a no-op */
CIK_API size_t cik_ing_region_count(const cik_ing_partition *partition);
/* Region i in text order, valid until the partition is freed; NULL past the end. */
CIK_API const cik_ing_region *cik_ing_region_get(const cik_ing_partition *partition, size_t i);
/* "sha256:" and 64 hex digits: of the partition, and of the text it partitions. */
CIK_API const char *cik_ing_digest(const cik_ing_partition *partition);
CIK_API const char *cik_ing_text_digest(const cik_ing_partition *partition);
/* The issue's date, "YYYY-MM-DD", or "" when the masthead gives none. */
CIK_API const char *cik_ing_date(const cik_ing_partition *partition);
CIK_API const char *cik_ing_class_string(cik_region_class region_class);

/* The view of region i of `partition`, which must partition exactly this text
 * (its digest is checked: another text fails with CIK_ERROR_INVALID_ARGUMENT).
 * Every partition boundary is a line start (LF, CR, CRLF or form feed). */
CIK_API cik_status cik_ing_view_create(const cik_context *context, const char *text, size_t length,
                                       const cik_ing_partition *partition, size_t region,
                                       cik_ing_view **out);
CIK_API void cik_ing_view_free(cik_ing_view *view); /* NULL is a no-op */
/* The view's text (NUL-terminated; *length gets its bytes when not NULL). */
CIK_API const char *cik_ing_view_text(const cik_ing_view *view, size_t *length);
/* The issue offset a view offset maps to: a start offset to the start of the
 * bytes it derives from, an end offset (end nonzero) to the end of those of
 * the byte before it. Every result lies inside the view's region. */
CIK_API size_t cik_ing_view_source(const cik_ing_view *view, size_t offset, int end);

/* The library's version ("0.1.0") and the CIK_API_VERSION it was built with.
 * A program built against this header can compare cik_api_version() with
 * CIK_API_VERSION to detect a different major ABI at run time. */
CIK_API const char *cik_version(void);
CIK_API uint32_t cik_api_version(void);

CIK_API const char *cik_status_string(cik_status status);
/* The message of the calling thread's last failed call, or "" when its last
 * call into the library succeeded. */
CIK_API const char *cik_last_error(void);

#ifdef __cplusplus
}
#endif

#endif /* CIK_H */
