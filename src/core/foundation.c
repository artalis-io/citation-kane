/*
 * Errors, allocation and UTF-8 validation.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * Copied from Xlm Rose 3ddb521 (src/core/foundation.c errors and allocation,
 * src/core/bounds.c xlm_utf8_valid), renamed xlm_ -> cik_; see PROVENANCE.md.
 */
#if defined(__MINGW32__) && !defined(__USE_MINGW_ANSI_STDIO)
#define __USE_MINGW_ANSI_STDIO 1 /* C99 vsnprintf (%zu) on msvcrt as well as UCRT */
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "internal.h"

#if defined(_MSC_VER)
#define CIK_THREAD_LOCAL __declspec(thread)
#else
#define CIK_THREAD_LOCAL _Thread_local
#endif

/* ---- errors ---------------------------------------------------------------- */

static CIK_THREAD_LOCAL char last_error[512];

cik_status cik_fail(cik_status status, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(last_error, sizeof last_error, fmt, ap);
    va_end(ap);
    return status;
}

void cik_clear_error(void) {
    last_error[0] = '\0';
}

const char *cik_last_error(void) {
    return last_error;
}

#ifndef CIK_VERSION_STRING
#define CIK_VERSION_STRING "0.0.0-unversioned" /* the Makefile passes VERSION */
#endif

const char *cik_version(void) {
    return CIK_VERSION_STRING;
}

uint32_t cik_api_version(void) {
    return CIK_API_VERSION;
}

const char *cik_status_string(cik_status status) {
    switch (status) {
    case CIK_OK:
        return "ok";
    case CIK_ERROR_INVALID_ARGUMENT:
        return "invalid argument";
    case CIK_ERROR_OUT_OF_MEMORY:
        return "out of memory";
    case CIK_ERROR_LIMIT:
        return "limit exceeded";
    case CIK_ERROR_INTERNAL:
        return "internal error";
    default:
        return "unknown status";
    }
}

/* ---- allocation ------------------------------------------------------------ */

static void *std_allocate(void *c, size_t n) {
    (void)c;
    return malloc(n ? n : 1);
}

static void *std_reallocate(void *c, void *p, size_t n) {
    (void)c;
    return realloc(p, n ? n : 1);
}

static void std_release(void *c, void *p) {
    (void)c;
    free(p);
}

cik_status cik_alloc_init(cik_alloc *out, const cik_allocator *in) {
    *out = (cik_alloc){NULL, std_allocate, std_reallocate, std_release};
    if (!in)
        return CIK_OK;
    if (in->struct_size < sizeof(cik_allocator))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_allocator.struct_size is too small");
    int set = (in->allocate != NULL) + (in->reallocate != NULL) + (in->release != NULL);
    if (set == 0)
        return CIK_OK;
    if (set != 3)
        return cik_fail(
            CIK_ERROR_INVALID_ARGUMENT,
            "cik_allocator: allocate, reallocate and release must all be set or all NULL");
    *out = (cik_alloc){in->context, in->allocate, in->reallocate, in->release};
    return CIK_OK;
}

bool cik_mul_overflow(size_t count, size_t size, size_t *out) {
    if (size && count > SIZE_MAX / size)
        return true;
    *out = count * size;
    return false;
}

void *cik_malloc(const cik_alloc *a, size_t size) {
    return a->allocate(a->context, size);
}

void *cik_calloc(const cik_alloc *a, size_t count, size_t size) {
    size_t n;
    if (cik_mul_overflow(count, size, &n))
        return NULL;
    void *p = a->allocate(a->context, n);
    if (p)
        memset(p, 0, n);
    return p;
}

void *cik_realloc(const cik_alloc *a, void *p, size_t size) {
    return a->reallocate(a->context, p, size);
}

void cik_free(const cik_alloc *a, void *p) {
    if (p)
        a->release(a->context, p);
}

/* ---- UTF-8 ------------------------------------------------------------------- */

size_t cik_utf8_valid(const unsigned char *p, size_t avail) {
    if (avail == 0)
        return 0;
    unsigned c = p[0];
    if (c < 0x80)
        return 1;
    size_t n;
    unsigned min;
    if (c >= 0xC2 && c <= 0xDF)
        n = 2, min = 0x80;
    else if (c >= 0xE0 && c <= 0xEF)
        n = 3, min = 0x800;
    else if (c >= 0xF0 && c <= 0xF4)
        n = 4, min = 0x10000;
    else
        return 0;
    if (avail < n)
        return 0;
    unsigned cp = c & (0x7F >> n);
    for (size_t i = 1; i < n; i++) {
        if ((p[i] & 0xC0) != 0x80)
            return 0;
        cp = (cp << 6) | (p[i] & 0x3F);
    }
    if (cp < min || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF))
        return 0;
    return n;
}
