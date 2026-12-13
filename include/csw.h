/*
 * Cite Swayze: finds citations of Hungarian law in text and resolves them to
 * canonical provision addresses. The only public header.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * Status of this interface: milestone C3. It finds instrument identifiers
 * (acts, decrees, resolutions, the Fundamental Law, EU acts), abbreviations
 * (a dated table and the document's own short titles), self-references, and
 * the units after them or on their own (sections, paragraphs, points,
 * articles, annexes, structure; lists and ranges), carried within a sentence
 * where that is safe.
 * The check API follows in C4; its fields will be appended to these
 * structures, so code that sets struct_size keeps working.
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

CSW_API const char *csw_status_string(csw_status status);
/* The calling thread's last error message, or "". */
CSW_API const char *csw_last_error(void);

#ifdef __cplusplus
}
#endif

#endif /* CSW_H */
