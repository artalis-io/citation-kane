/*
 * Cite Swayze: finds citations of Hungarian law in text and resolves them to
 * canonical provision addresses. The only public header.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * Status of this interface: milestone C2. It finds instrument identifiers
 * (acts, decrees, resolutions, the Fundamental Law, EU acts) and the units
 * after them or on their own (sections, paragraphs, points, articles,
 * annexes, structure; lists and ranges). Abbreviations, carried context and
 * the check API follow in C3-C4; their fields will be appended to these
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

typedef struct {
    size_t struct_size;
    uint32_t api_version;
    csw_allocator allocator;
} csw_options;

#define CSW_OPTIONS_INIT                                                                           \
    {sizeof(csw_options), CSW_API_VERSION, {sizeof(csw_allocator), NULL, NULL, NULL, NULL}}

/* Largest text one csw_scan call accepts, in bytes. */
#define CSW_MAX_TEXT_BYTES ((size_t)64 << 20)

typedef struct {
    size_t struct_size;
    /* The instrument the text belongs to, as an address key ("TV/2012/1"),
     * or NULL: printable ASCII without spaces, shorter than 48 bytes. A bare
     * unit ("a 12. § (3) bekezdése") resolves to it when it has such units and
     * the sentence names no other instrument first; otherwise it is partial.
     * Self-references (e törvény) use it from C3 on. Borrowed for the call. */
    const char *instrument;
    /* The document date, "YYYY-MM-DD", or NULL. Used from C3 on. */
    const char *date;
} csw_scan_options;

#define CSW_SCAN_OPTIONS_INIT {sizeof(csw_scan_options), NULL, NULL}

typedef uint32_t csw_citation_status;

enum {
    CSW_RESOLVED = 0,   /* every target has a known instrument */
    CSW_PARTIAL = 1,    /* units known, instrument unknown ("?") */
    CSW_AMBIGUOUS = 2,  /* several readings (from C3) */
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

/* One citation. Offsets are bytes into the scanned text, end exclusive.
 * Strings and arrays are owned by the result and valid until it is freed. */
typedef struct {
    size_t struct_size;
    size_t start;
    size_t end;
    csw_citation_status status;
    size_t target_count;
    const csw_target *targets;
} csw_citation;

typedef struct csw_context csw_context;
typedef struct csw_result csw_result;

/* A context is immutable after creation and may be shared across threads. */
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
