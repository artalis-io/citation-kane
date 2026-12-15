/*
 * Development driver for the independent verifier (A2c): the unit-opening
 * lines it reads outside quotations, and its runaway-quotation resyncs.
 *
 *   verify-dump FILE            one line per unit opening: offset, kind, label
 *   verify-dump FILE FROM TO    the designator chain read in [FROM, TO)
 *
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/verify/verify.h"

static void *xalloc(void *c, size_t n) {
    (void)c;
    return malloc(n);
}

static void *xrealloc(void *c, void *p, size_t n) {
    (void)c;
    return realloc(p, n);
}

static void xfree(void *c, void *p) {
    (void)c;
    free(p);
}

int main(int argc, char **argv) {
    if (argc != 2 && argc != 4) {
        fprintf(stderr, "usage: verify-dump FILE [FROM TO]\n");
        return 2;
    }
    FILE *f = fopen(argv[1], "rb");
    if (!f)
        return 1;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    unsigned char *t = malloc((size_t)n + 1);
    if (!t || fread(t, 1, (size_t)n, f) != (size_t)n)
        return 1;
    fclose(f);
    cik_alloc a = {NULL, xalloc, xrealloc, xfree};
    static const char *const kinds[] = {"",        "book",    "part",  "chapter",   "subtitle",
                                        "section", "article", "annex", "paragraph", "point"};
    if (argc == 4) {
        vf_chain c;
        size_t k =
            cik_vf_chain(t, (size_t)n, strtoul(argv[2], NULL, 10), strtoul(argv[3], NULL, 10), &c);
        printf("paths %zu overflow %d [%zu,%zu)\n", k, c.overflow, c.begin, c.end);
        for (size_t i = 0; i < c.n; i++) {
            printf(" %s", c.p[i].title ? "title " : "");
            for (unsigned s = 0; s < c.p[i].n; s++)
                printf(" %s:%s%s%s@%u", kinds[c.p[i].s[s].kind], c.p[i].s[s].lo,
                       c.p[i].s[s].hi[0] ? "-" : "", c.p[i].s[s].hi, c.p[i].s[s].level);
            putchar('\n');
        }
        return 0;
    }
    vf_context vc;
    if (cik_vf_prepare(&a, t, (size_t)n, &vc) != CIK_OK)
        return 1;
    printf("lines %zu resyncs %zu depth_end %zu\n", vc.nlines, vc.resyncs, vc.qdepth_end);
    for (size_t i = 0; i < vc.nlines; i++)
        printf("%zu\t%s\t%s\n", vc.lines[i].at, kinds[vc.lines[i].kind], vc.lines[i].label);
    cik_vf_free(&a, &vc);
    free(t);
    return 0;
}
