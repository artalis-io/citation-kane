/*
 * The fuzz targets' assertion and redzone allocator. Included by each target.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CSW_FUZZ_REDZONE_H
#define CSW_FUZZ_REDZONE_H

#include <stdlib.h>
#include <string.h>

static void require(int ok) {
    if (!ok)
        abort();
}

/* A redzone allocator: every library allocation goes through the injected
 * allocator, so canaries around each block catch overruns and underruns of
 * even one byte, on platforms without AddressSanitizer too. Checked on
 * every release and reallocation. */
#define RED 32u
static const unsigned char CANARY = 0xA5;

typedef struct {
    size_t size;
    size_t pad; /* keeps the user block 16-byte aligned */
} red_header;

static void red_check(const unsigned char *base) {
    const red_header *h = (const red_header *)base;
    for (size_t i = 0; i < RED; i++)
        require(base[sizeof *h + i] == CANARY &&
                base[sizeof *h + RED + h->size + i] == CANARY);
}

static void *red_allocate(void *c, size_t n) {
    (void)c;
    unsigned char *base = malloc(sizeof(red_header) + 2 * RED + n);
    if (!base)
        return NULL;
    ((red_header *)base)->size = n;
    memset(base + sizeof(red_header), CANARY, RED);
    memset(base + sizeof(red_header) + RED + n, CANARY, RED);
    memset(base + sizeof(red_header) + RED, 0xCD, n); /* never zero: catches reads of unset memory */
    return base + sizeof(red_header) + RED;
}

static void red_release(void *c, void *p) {
    (void)c;
    if (!p)
        return;
    unsigned char *base = (unsigned char *)p - RED - sizeof(red_header);
    red_check(base);
    free(base);
}

static void *red_reallocate(void *c, void *p, size_t n) {
    if (!p)
        return red_allocate(c, n);
    unsigned char *base = (unsigned char *)p - RED - sizeof(red_header);
    red_check(base);
    size_t old = ((red_header *)base)->size;
    void *q = red_allocate(c, n);
    if (!q)
        return NULL;
    memcpy(q, p, old < n ? old : n);
    red_release(c, p);
    return q;
}

#endif /* CSW_FUZZ_REDZONE_H */
