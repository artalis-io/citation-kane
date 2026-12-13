/*
 * Cite Swayze: finds citations of Hungarian law in text and resolves them to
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
#ifndef CSW_H
#define CSW_H

#include <stddef.h>
#include <stdint.h>

#if defined(_WIN32) && defined(CSW_SHARED_BUILD)
#define CSW_API __declspec(dllexport)
#elif defined(_WIN32) && defined(CSW_SHARED)
#define CSW_API __declspec(dllimport)
#elif defined(__GNUC__) || defined(__clang__)
#define CSW_API __attribute__((visibility("default")))
#else
#define CSW_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

#define CSW_API_VERSION 1u

/* Public discriminants have a fixed representation; their values are ABI. */
typedef uint32_t csw_status;

enum {
    CSW_OK = 0,
    CSW_ERROR_INVALID_ARGUMENT = 1,
    CSW_ERROR_OUT_OF_MEMORY = 2,
    CSW_ERROR_LIMIT = 3, /* the input exceeds a documented bound */
    CSW_ERROR_INTERNAL = 4
};

typedef void *(*csw_allocate_fn)(void *context, size_t size);
typedef void *(*csw_reallocate_fn)(void *context, void *allocation, size_t size);
typedef void (*csw_release_fn)(void *context, void *allocation);

/* malloc/realloc/free semantics with alignment suitable for every C type. All
 * three must be set, or all NULL for the C library allocator. Callbacks may be
 * called concurrently and must stay valid until the context is freed. */
typedef struct {
    size_t struct_size;
    void *context;
    csw_allocate_fn allocate;
    csw_reallocate_fn reallocate;
    csw_release_fn release;
} csw_allocator;

/* One entry of the abbreviation table. Its layout is fixed: a later version
 * adds a new type rather than growing this one. */
typedef struct {
    const char *abbreviation; /* as written, UTF-8: "Ptk.", "Áfa tv." (under 64 bytes) */
    const char *instrument;   /* an address key: "TV/2013/5" */
    const char *valid_from;   /* "YYYY-MM-DD", or NULL for an open start */
    const char *valid_to;     /* "YYYY-MM-DD", or NULL for an open end */
} csw_abbreviation;

/* Leave out the built-in table (data/abbreviations.json, sourced entries). */
#define CSW_ABBREVIATIONS_NO_BUILTIN 1u

typedef struct {
    size_t struct_size;
    uint32_t api_version;
    csw_allocator allocator;
    /* From C3. Abbreviations the caller adds: an abbreviation listed here
     * replaces every built-in entry for it. Copied at creation. A struct_size
     * that ends before these fields means none and the built-in table. */
    const csw_abbreviation *abbreviations;
    size_t abbreviation_count;
    uint32_t abbreviation_flags; /* CSW_ABBREVIATIONS_* */
} csw_options;

#define CSW_OPTIONS_INIT                                                                           \
    {sizeof(csw_options), CSW_API_VERSION, {sizeof(csw_allocator), NULL, NULL, NULL, NULL}, NULL,  \
     0, 0}

/* Largest text one csw_scan call accepts, in bytes. */
#define CSW_MAX_TEXT_BYTES ((size_t)64 << 20)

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
} csw_scan_options;

#define CSW_SCAN_OPTIONS_INIT {sizeof(csw_scan_options), NULL, NULL}

typedef uint32_t csw_citation_status;

enum {
    CSW_RESOLVED = 0,   /* every target has a known instrument */
    CSW_PARTIAL = 1,    /* units known, instrument unknown ("?") */
    CSW_AMBIGUOUS = 2,  /* several readings: an abbreviation with several
                           table entries valid on the date ("Szt.") */
    CSW_UNRESOLVED = 3  /* recognised, but no address can be formed: a local
                           decree, a range above the last level ("21–28. §
                           (1) bekezdése"), units deeper than the grammar */
};

/* One target: a provision, or a range of provisions when `to` is set.
 * Addresses follow docs/gold-format.md ("TV/2013/5", "R/2011/KORM/338"). */
typedef struct {
    const char *from;
    const char *to; /* NULL unless the target is a range */
} csw_target;

/* How the instrument of a citation was found. */
typedef uint32_t csw_basis;

enum {
    CSW_BASIS_NONE = 0,       /* no instrument: partial or unresolved */
    CSW_BASIS_WRITTEN = 1,    /* its identifier is written out ("2012. évi I. törvény") */
    CSW_BASIS_TABLE = 2,      /* an abbreviation, through the table ("Mt.") */
    CSW_BASIS_DEFINITION = 3, /* a short title the text defines ("(a továbbiakban: Mttv.)") */
    CSW_BASIS_CONTEXT = 4,    /* csw_scan_options.instrument: "e törvény", a bare unit */
    CSW_BASIS_CARRIED = 5     /* an instrument named earlier in the sentence */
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
    csw_citation_status status;
    size_t target_count;
    const csw_target *targets;
    size_t reading_count; /* from C3 */
    csw_basis basis;      /* from C3 */
} csw_citation;

typedef struct csw_context csw_context;
typedef struct csw_result csw_result;

/* A context is immutable after creation and may be shared across threads.
 * Invalid abbreviation entries fail with CSW_ERROR_INVALID_ARGUMENT. */
CSW_API csw_status csw_context_create(const csw_options *options, csw_context **out);
CSW_API void csw_context_free(csw_context *context); /* NULL is a no-op */

/* Scans `length` bytes of UTF-8 (need not be NUL-terminated). Invalid UTF-8
 * fails with CSW_ERROR_INVALID_ARGUMENT; more than CSW_MAX_TEXT_BYTES with
 * CSW_ERROR_LIMIT. Work is linear in the length. On failure *out is NULL. */
CSW_API csw_status csw_scan(const csw_context *context, const char *text, size_t length,
                            const csw_scan_options *options, csw_result **out);
CSW_API size_t csw_result_count(const csw_result *result);
/* NULL when i is out of range. */
CSW_API const csw_citation *csw_result_get(const csw_result *result, size_t i);
CSW_API void csw_result_free(csw_result *result); /* NULL is a no-op */

/* ---- checking (C4) ----------------------------------------------------------
 *
 * The caller implements csw_source over its own dated legislation store;
 * csw_check asks it about each target of a citation. Addresses are the
 * strings the scanner returns (docs/gold-format.md, "Addresses"), such as
 * "TV/2013/5 § 6:519 (1) b)" or "TV/2017/150" for a whole instrument. Dates
 * are "YYYY-MM-DD". */

/* Largest quote csw_check accepts, in bytes. */
#define CSW_MAX_QUOTE_BYTES ((size_t)1 << 20)

typedef uint32_t csw_existence;

enum {
    CSW_SOURCE_FOUND = 0,     /* the provision exists in the source */
    CSW_SOURCE_NOT_FOUND = 1, /* the source covers the instrument and the provision
                                 never existed in it, or the instrument is unknown
                                 to a source that claims to cover all of them */
    CSW_SOURCE_NO_DATA = 2    /* the source cannot say (an instrument it lacks) */
};

/* What a source reports about one provision. csw_check sets struct_size and
 * clears the rest before each lookup. */
typedef struct {
    size_t struct_size;
    csw_existence existence;
    /* CSW_SOURCE_FOUND: the in-force interval that contains the date, or else
     * the nearest one; both ends inclusive ("YYYY-MM-DD", the last day in
     * force), NULL for an open end. Both NULL: in force on every date. */
    const char *in_force_from;
    const char *in_force_to;
    /* The provision's text as in force on the date, UTF-8, or NULL when the
     * source has none. Needed only to compare a quote. */
    const char *text;
    size_t text_length;
} csw_provision;

/* Looks up one address as on the date. Returns CSW_OK after filling *out;
 * any other status aborts the check and is returned by csw_check. The
 * strings in *out are borrowed: they must stay valid until the next lookup
 * call on the same source or until csw_check returns. Called from the
 * thread that calls csw_check; a source shared between threads must allow
 * concurrent lookups. */
typedef csw_status (*csw_lookup_fn)(void *user, const char *address, const char *date,
                                    csw_provision *out);

typedef struct {
    size_t struct_size;
    void *user;
    csw_lookup_fn lookup;
} csw_source;

typedef uint32_t csw_verdict_kind;

enum {
    CSW_VALID = 0,             /* exists and in force on the date; the quote, if any, matches */
    CSW_NO_SUCH_PROVISION = 1, /* the source says the instrument or unit does not exist */
    CSW_NOT_IN_FORCE = 2,      /* exists, but not in force on the date (see the interval) */
    CSW_QUOTE_MISMATCH = 3,    /* in force, but the quote differs (see the offsets) */
    CSW_UNCHECKED = 4          /* not checked; the reason says why */
};

typedef uint32_t csw_unchecked_reason;

enum {
    CSW_CHECKED = 0,           /* the verdict is not CSW_UNCHECKED */
    CSW_REASON_NOT_RESOLVED = 1, /* the citation is partial or unresolved */
    CSW_REASON_AMBIGUOUS = 2,  /* the citation has several readings */
    CSW_REASON_NO_DATA = 3,    /* the source lacks the provision */
    CSW_REASON_NO_TEXT = 4,    /* a quote was given, but the source has no text */
    CSW_REASON_RANGE = 5       /* a quote was given, but every target is a range */
};

/* The outcome of a check. Set struct_size before the call. */
typedef struct {
    size_t struct_size;
    csw_verdict_kind verdict;
    csw_unchecked_reason reason;
    /* The target the verdict is about: an index into the citation's targets
     * (0 for csw_check_address), and for a range whether its `to` end. For
     * CSW_VALID, 0. */
    size_t target;
    uint32_t range_end;
    /* CSW_NOT_IN_FORCE: the interval the source reported, "" for an open end. */
    char in_force_from[11];
    char in_force_to[11];
    /* CSW_QUOTE_MISMATCH: the first difference, as byte offsets into the
     * caller's quote and into the target's text (the best-matching target),
     * at the end of the longest part of the quote found in order. */
    size_t quote_offset;
    size_t text_offset;
} csw_verdict;

/* Checks every target of a citation as on the date (both ends of a range).
 * The verdict is the most definite finding over the targets, in this order:
 * CSW_NO_SUCH_PROVISION, CSW_NOT_IN_FORCE, CSW_UNCHECKED (no data), then the
 * quote. A quote (NULL for none) matches when it occurs in the text of one
 * of the single-provision targets after normalisation: whitespace runs are
 * one space, quotation marks and dashes are unified, õ/û read as ő/ű, soft
 * hyphens and zero-width spaces are dropped, and an ellipsis in the quote
 * ("…", "...", "[…]", "(…)") stands for omitted text, its parts matching in
 * order. Anything else is a difference; case counts. A partial, unresolved
 * or ambiguous citation is CSW_UNCHECKED without calling the source.
 * Invalid UTF-8 in the quote or the source's text, a malformed date, or a
 * source result out of contract fail with CSW_ERROR_INVALID_ARGUMENT. */
CSW_API csw_status csw_check(const csw_context *context, const csw_source *source,
                             const csw_citation *citation, const char *date, const char *quote,
                             size_t quote_length, csw_verdict *out);

/* The same for one address the caller already has. */
CSW_API csw_status csw_check_address(const csw_context *context, const csw_source *source,
                                     const char *address, const char *date, const char *quote,
                                     size_t quote_length, csw_verdict *out);

CSW_API const char *csw_verdict_string(csw_verdict_kind verdict);
CSW_API const char *csw_reason_string(csw_unchecked_reason reason);

CSW_API const char *csw_status_string(csw_status status);
/* The calling thread's last error message, or "". */
CSW_API const char *csw_last_error(void);

#ifdef __cplusplus
}
#endif

#endif /* CSW_H */
