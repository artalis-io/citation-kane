/*
 * Internal interfaces shared by the Cite Swayze modules. Not installed.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * The error and allocation parts are copied from Xlm Rose (see PROVENANCE.md).
 */
#ifndef CSW_INTERNAL_H
#define CSW_INTERNAL_H

#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "csw.h"

#if defined(__GNUC__) || defined(__clang__)
#if defined(__MINGW32__)
#define CSW_PRINTF(a, b) __attribute__((format(gnu_printf, a, b)))
#else
#define CSW_PRINTF(a, b) __attribute__((format(printf, a, b)))
#endif
#else
#define CSW_PRINTF(a, b)
#endif

/* ---- errors (foundation.c) ---------------------------------------------- */

/* Records a thread-local message for csw_last_error() and returns status. */
csw_status csw_fail(csw_status status, const char *fmt, ...) CSW_PRINTF(2, 3);
void csw_clear_error(void);

/* ---- allocation (foundation.c) ------------------------------------------ */

typedef struct {
    void *context;
    csw_allocate_fn allocate;
    csw_reallocate_fn reallocate;
    csw_release_fn release;
} csw_alloc;

/* Copies a validated public allocator; all-NULL selects the C library. */
csw_status csw_alloc_init(csw_alloc *out, const csw_allocator *in);
void *csw_malloc(const csw_alloc *a, size_t size);
void *csw_calloc(const csw_alloc *a, size_t count, size_t size); /* overflow-checked */
void *csw_realloc(const csw_alloc *a, void *p, size_t size);
void csw_free(const csw_alloc *a, void *p);
/* count * size with overflow detection. */
bool csw_mul_overflow(size_t count, size_t size, size_t *out);

/* ---- context (scan.c) ------------------------------------------------------ */

/* The allocator a context was created with. */
const csw_alloc *csw_context_alloc(const csw_context *context);

/* ---- UTF-8 (foundation.c) ------------------------------------------------ */

/* Length (1-4) of the valid UTF-8 sequence at p, or 0 if it is invalid or
 * truncated within avail bytes. Rejects overlongs, surrogates, > U+10FFFF. */
size_t csw_utf8_valid(const unsigned char *p, size_t avail);

#endif /* CSW_INTERNAL_H */
