/*
 * Fuzz target for the segmenter (version 2, A1): any valid UTF-8 text gives
 * units whose spans lie in the text, nest inside their parents, keep their
 * order, and carry a non-empty address. libFuzzer entry point;
 * fuzz/standalone.c drives it elsewhere.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "../src/segment/segment.h"
#include "redzone.h"

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    for (size_t i = 0; i < size;) { /* the segmenter takes valid UTF-8 */
        size_t k = cik_utf8_valid(data + i, size - i);
        if (!k)
            return 0;
        i += k;
    }
    unsigned char *t = malloc(size ? size : 1); /* exactly size bytes: an overread trips ASan */
    require(t != NULL);
    memcpy(t, data, size);
    cik_allocator pub = {sizeof pub, NULL, red_allocate, red_reallocate, red_release};
    cik_alloc a;
    require(cik_alloc_init(&a, &pub) == CIK_OK);
    seg_units s;
    cik_status st = cik_seg_build(&a, t, size, "TV/2099/1", &s);
    require(st == CIK_OK);
    require(s.body_end <= size);
    for (size_t i = 0; i < s.n; i++) {
        const seg_unit *u = &s.u[i];
        require(u->kind >= SEG_BOOK && u->kind <= SEG_ANNEX);
        require(u->start < u->end && u->end <= size);
        require(u->address[0] != '\0' && memchr(u->address, 0, SEG_ADDRESS_MAX) != NULL);
        require(i == 0 || s.u[i - 1].start <= u->start);
        if (u->parent != SIZE_MAX) {
            require(u->parent < i);
            require(s.u[u->parent].start <= u->start && u->end <= s.u[u->parent].end);
        }
    }
    cik_seg_free(&a, &s);
    free(t);
    return 0;
}
