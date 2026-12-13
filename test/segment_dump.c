/*
 * Development driver for the segmenter (version 2, A1): one instrument's
 * units as JSON lines, for inspection and the segmentation gold set.
 *
 *   segment-dump KEY FILE     {"kind":..,"label":..,"address":..,"start":..,"end":..,"parent":..}
 *
 * Uses the library's internal header; not installed.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>

#include "../src/segment/segment.h"

static const char *const kinds[] = {"",         "book",    "part",      "chapter",
                                    "subtitle", "section", "paragraph", "point",
                                    "subpoint", "item",    "annex"};

int main(int argc, char **argv) {
    if (argc != 3) {
        fprintf(stderr, "usage: segment-dump KEY FILE\n");
        return 2;
    }
    FILE *f = fopen(argv[2], "rb");
    if (!f) {
        fprintf(stderr, "segment-dump: cannot open %s\n", argv[2]);
        return 1;
    }
    size_t cap = 1 << 20, n = 0;
    unsigned char *t = malloc(cap);
    size_t got;
    while (t && (got = fread(t + n, 1, cap - n, f)) > 0) {
        n += got;
        if (n == cap) {
            unsigned char *u = realloc(t, cap * 2);
            if (!u) {
                free(t);
                t = NULL;
                break;
            }
            t = u;
            cap *= 2;
        }
    }
    fclose(f);
    if (!t)
        return 1;
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    seg_units s;
    cik_status st = cik_seg_build(&a, t, n, argv[1], &s);
    if (st) {
        fprintf(stderr, "segment-dump: %s\n", cik_last_error());
        free(t);
        return 1;
    }
    for (size_t i = 0; i < s.n; i++) {
        const seg_unit *u = &s.u[i];
        printf("{\"kind\":\"%s\",\"label\":\"%s\",\"address\":\"%s\",\"start\":%zu,"
               "\"end\":%zu,\"parent\":%lld}\n",
               kinds[u->kind], u->label, u->address, u->start, u->end,
               u->parent == SIZE_MAX ? -1LL : (long long)u->parent);
    }
    if (s.resyncs)
        fprintf(stderr, "segment-dump: %zu quote(s) closed at the next section\n", s.resyncs);
    cik_seg_free(&a, &s);
    free(t);
    return 0;
}
