/*
 * Internal interfaces shared by the Citation Kane modules. Not installed.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * The error and allocation parts are copied from Xlm Rose (see PROVENANCE.md).
 */
#ifndef CIK_INTERNAL_H
#define CIK_INTERNAL_H

#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "cik.h"

#if defined(__GNUC__) || defined(__clang__)
#if defined(__MINGW32__)
#define CIK_PRINTF(a, b) __attribute__((format(gnu_printf, a, b)))
#else
#define CIK_PRINTF(a, b) __attribute__((format(printf, a, b)))
#endif
#else
#define CIK_PRINTF(a, b)
#endif

/* ---- errors (foundation.c) ---------------------------------------------- */

/* Records a thread-local message for cik_last_error() and returns status. */
cik_status cik_fail(cik_status status, const char *fmt, ...) CIK_PRINTF(2, 3);
void cik_clear_error(void);

/* ---- allocation (foundation.c) ------------------------------------------ */

typedef struct {
    void *context;
    cik_allocate_fn allocate;
    cik_reallocate_fn reallocate;
    cik_release_fn release;
} cik_alloc;

/* Copies a validated public allocator; all-NULL selects the C library. */
cik_status cik_alloc_init(cik_alloc *out, const cik_allocator *in);
void *cik_malloc(const cik_alloc *a, size_t size);
void *cik_calloc(const cik_alloc *a, size_t count, size_t size); /* overflow-checked */
void *cik_realloc(const cik_alloc *a, void *p, size_t size);
void cik_free(const cik_alloc *a, void *p);
/* count * size with overflow detection. */
bool cik_mul_overflow(size_t count, size_t size, size_t *out);

/* ---- context (scan.c) ------------------------------------------------------ */

/* The allocator a context was created with. */
const cik_alloc *cik_context_alloc(const cik_context *context);

/* ---- UTF-8 (foundation.c) ------------------------------------------------ */

/* Length (1-4) of the valid UTF-8 sequence at p, or 0 if it is invalid or
 * truncated within avail bytes. Rejects overlongs, surrogates, > U+10FFFF. */
size_t cik_utf8_valid(const unsigned char *p, size_t avail);

#endif /* CIK_INTERNAL_H */
