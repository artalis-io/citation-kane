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
    if (argc == 4 && !strcmp(argv[1], "clauses")) {
        FILE *g = fopen(argv[2], "rb");
        if (!g)
            return 1;
        fseek(g, 0, SEEK_END);
        long m = ftell(g);
        fseek(g, 0, SEEK_SET);
        unsigned char *u = malloc((size_t)m + 1);
        if (!u || fread(u, 1, (size_t)m, g) != (size_t)m)
            return 1;
        fclose(g);
        cik_alloc a0 = {NULL, xalloc, xrealloc, xfree};
        vf_context vc;
        vf_clauses cl;
        if (cik_vf_prepare(&a0, u, (size_t)m, &vc) != CIK_OK ||
            cik_vf_clauses(&a0, &vc, argv[3], &cl) != CIK_OK)
            return 1;
        static const char *const tk[] = {"", "date", "event", "unread"};
        static const char *const st[] = {"whole", "units", "container"};
        printf("clauses %zu unreadable %zu foreign %zu\n", cl.n, cl.unreadable, cl.foreign);
        for (size_t k = 0; k < cl.n; k++) {
            const vf_clause *c = &cl.c[k];
            printf("[%zu] %s %s eu=%d partial=%d exc=%zu exs=%zu :", k, tk[c->time.kind],
                   c->time.date, c->except_unread, c->partial, c->nexc, c->nexs);
            for (size_t q = 0; q < c->nsel; q++) {
                printf(" %s(", st[c->sel[q].type]);
                for (unsigned z = 0; z < c->sel[q].n; z++)
                    printf("%s%s%s%s", z ? " " : "", c->sel[q].s[z].lo,
                           c->sel[q].s[z].hi[0] ? "-" : "", c->sel[q].s[z].hi);
                printf(")");
            }
            printf("  | %.*s\n", (int)(c->end - c->begin < 160 ? c->end - c->begin : 160),
                   u + c->begin);
        }
        for (size_t k = 0; k < cl.unreadable && k < 8; k++)
            printf("UNREAD | %.*s\n",
                   (int)(cl.unread_at[k][1] - cl.unread_at[k][0] < 220
                             ? cl.unread_at[k][1] - cl.unread_at[k][0]
                             : 220),
                   u + cl.unread_at[k][0]);
        return 0;
    }
    if (argc == 3 && !strcmp(argv[1], "names")) { /* the short names and designations (C2) */
        FILE *g = fopen(argv[2], "rb");
        if (!g)
            return 1;
        fseek(g, 0, SEEK_END);
        long m = ftell(g);
        fseek(g, 0, SEEK_SET);
        unsigned char *u = malloc((size_t)m + 1);
        if (!u || fread(u, 1, (size_t)m, g) != (size_t)m)
            return 1;
        fclose(g);
        cik_alloc a0 = {NULL, xalloc, xrealloc, xfree};
        vf_context vc;
        if (cik_vf_prepare(&a0, u, (size_t)m, &vc) != CIK_OK)
            return 1;
        for (size_t k = 0; k < vc.nnames; k++)
            printf("name %s = %s from %zu\n", vc.names[k].name, vc.names[k].key, vc.names[k].from);
        for (size_t i = 0; i < (size_t)m; i++) {
            vf_inst d;
            size_t e = cik_vf_designation(u, (size_t)m, i, &d);
            if (e) {
                printf("designation %s at %zu%s\n", d.key, i,
                       cik_vf_quoted(&vc, i) ? " (quoted)" : "");
                i = e - 1;
            }
        }
        return 0;
    }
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
    for (size_t i = 0; i < vc.nrecover; i++)
        printf("recover %zu %zu\n", vc.recover[i][0], vc.recover[i][1]);
    for (size_t i = 0; i < vc.norphan; i++)
        printf("orphan %zu\n", vc.orphan[i]);
    for (size_t i = 0; i < vc.nlines; i++)
        printf("%zu\t%s\t%s\n", vc.lines[i].at, kinds[vc.lines[i].kind], vc.lines[i].label);
    cik_vf_free(&a, &vc);
    free(t);
    return 0;
}
