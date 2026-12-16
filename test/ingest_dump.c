/*
 * Corpus driver for the issue boundary verifier (A2c.5): one JSON line per issue.
 *
 *   ingest-dump [--rules-off N] FILE...
 *   ingest-dump --clean FILE         the cleaned issue text (cik-view/1), whole, on stdout
 *   ingest-dump --views FILE DIR     each instrument region's view as DIR/<k>.txt (k from 1),
 *                                    and one JSON line per view:
 *     {"k":..,"region":..,"start":..,"end":..,"key":..,"garbled":..,"length":..,"segments":..}
 *   ingest-dump --check-maps FILE... the view of every region of each issue, and the whole
 *                                    cleaned text, against the map's invariants
 *                                    (test/view_check.h); one JSON line per issue with the
 *                                    segments by kind, the removed intervals by reason and
 *                                    their bytes, and the problems; exits 1 on any
 *
 * The year (for the 2011 font folds) is the file name's first four digits.
 * {"file":..,"len":..,"date":..,"text_digest":..,"digest":..,"entries":..,"keyed":..,
 *  "established":..,"missing":..,"regions":[[start,end,"class","key",evidence,why,page],..],
 *  "entries_list":[[start,end,page,status,"key"],..]}  (status: 1 matched, 2 located, 3 missing)
 *
 * Uses the library's internal header; not installed.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/ingest/ingest.h"
#include "view_check.h"

static char *slurp(const char *path, size_t *len) {
    FILE *f = fopen(path, "rb");
    if (!f)
        return NULL;
    size_t cap = 1 << 20, n = 0, got;
    char *t = malloc(cap);
    while (t && (got = fread(t + n, 1, cap - n, f)) > 0) {
        n += got;
        if (n == cap) {
            char *u = realloc(t, cap * 2);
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
    *len = n;
    return t;
}

static void json_string(const char *s) {
    putchar('"');
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\')
            printf("\\%c", c);
        else if (c < 0x20)
            printf("\\u%04x", c);
        else
            putchar(c);
    }
    putchar('"');
}

static int year_of(const char *path) {
    const char *b = strrchr(path, '/');
    b = b ? b + 1 : path;
    return atoi(b);
}

static int views(cik_context *ctx, const char *path, const char *dir, bool whole) {
    size_t n = 0;
    char *t = slurp(path, &n);
    if (!t) {
        fprintf(stderr, "ingest-dump: cannot read %s\n", path);
        return 1;
    }
    int rc = 0;
    if (whole) {
        cik_ing_view *v = NULL;
        if (cik_ing_view_make(ctx, t, n, 0, n, year_of(path), ING_VIEW_WHOLE, &v)) {
            fprintf(stderr, "ingest-dump: %s: %s\n", path, cik_last_error());
            free(t);
            return 1;
        }
        fwrite(v->text, 1, v->length, stdout);
        cik_ing_view_free(v);
        free(t);
        return 0;
    }
    cik_ing_partition *p = NULL;
    if (cik_ing_partition_build(ctx, t, n, 0, &p)) {
        fprintf(stderr, "ingest-dump: %s: %s\n", path, cik_last_error());
        free(t);
        return 1;
    }
    size_t k = 0;
    for (size_t r = 0; r < p->count; r++) {
        const ing_region *g = &p->regions[r];
        if (g->cls != ING_INSTRUMENT)
            continue;
        cik_ing_view *v = NULL;
        if (cik_ing_view_make(ctx, t, n, g->start, g->end, year_of(path), 0, &v)) {
            fprintf(stderr, "ingest-dump: %s: %s\n", path, cik_last_error());
            rc = 1;
            break;
        }
        char out[4096];
        snprintf(out, sizeof out, "%s/%02zu.txt", dir, ++k);
        FILE *f = fopen(out, "wb");
        if (!f || fwrite(v->text, 1, v->length, f) != v->length) {
            fprintf(stderr, "ingest-dump: cannot write %s\n", out);
            if (f)
                fclose(f);
            cik_ing_view_free(v);
            rc = 1;
            break;
        }
        fclose(f);
        printf("{\"k\":%zu,\"region\":%zu,\"start\":%zu,\"end\":%zu,\"key\":", k, r, g->start,
               g->end);
        json_string(g->key);
        printf(",\"garbled\":%zu,\"length\":%zu,\"segments\":%zu}\n", v->garbled, v->length,
               v->nseg);
        cik_ing_view_free(v);
    }
    cik_ing_free(p);
    free(t);
    return rc;
}

/* every region's view, and the whole text's, against the map's invariants */
static int check_maps(cik_context *ctx, const char *path) {
    size_t n = 0;
    char *t = slurp(path, &n);
    if (!t) {
        fprintf(stderr, "ingest-dump: cannot read %s\n", path);
        return 1;
    }
    cik_ing_partition *p = NULL;
    if (cik_ing_partition_build(ctx, t, n, 0, &p)) {
        fprintf(stderr, "ingest-dump: %s: %s\n", path, cik_last_error());
        free(t);
        return 1;
    }
    size_t kinds[6] = {0}, reasons[7] = {0}, rbytes[7] = {0}, problems = 0, views = 0;
    char why[512] = "";
    for (size_t r = 0; r <= p->count; r++) {
        size_t s = r < p->count ? p->regions[r].start : 0, e = r < p->count ? p->regions[r].end : n;
        cik_ing_view *v = NULL;
        if (cik_ing_view_make(ctx, t, n, s, e, year_of(path), r < p->count ? 0 : ING_VIEW_WHOLE,
                              &v)) {
            snprintf(why, sizeof why, "region %zu: %s", r, cik_last_error());
            problems++;
            continue;
        }
        views++;
        char w[256];
        if (!cik_test_view_check(v, t, w, sizeof w)) {
            if (!problems)
                snprintf(why, sizeof why, "region %zu: %s", r, w);
            problems++;
        }
        for (size_t q = 0; q < v->nseg; q++)
            kinds[v->seg[q].kind < 6 ? v->seg[q].kind : 0]++;
        for (size_t q = 0; q < v->nrm; q++) {
            uint32_t m = v->rm[q].reason < 7 ? v->rm[q].reason : 0;
            reasons[m]++;
            rbytes[m] += v->rm[q].ilen;
        }
        cik_ing_view_free(v);
    }
    printf("{\"file\":");
    json_string(path);
    printf(
        ",\"views\":%zu,\"segments\":[%zu,%zu,%zu,%zu,%zu],\"removed\":[%zu,%zu,%zu,%zu,%zu,%zu],"
        "\"removed_bytes\":[%zu,%zu,%zu,%zu,%zu,%zu],\"problems\":%zu,\"first\":",
        views, kinds[1], kinds[2], kinds[3], kinds[4], kinds[5], reasons[1], reasons[2], reasons[3],
        reasons[4], reasons[5], reasons[6], rbytes[1], rbytes[2], rbytes[3], rbytes[4], rbytes[5],
        rbytes[6], problems);
    json_string(why);
    printf("}\n");
    cik_ing_free(p);
    free(t);
    return problems != 0;
}

int main(int argc, char **argv) {
    unsigned long rules_off = 0;
    int k = 1;
    if (argc >= 3 && !strcmp(argv[1], "--check-maps")) {
        cik_options o = CIK_OPTIONS_INIT;
        cik_context *ctx = NULL;
        if (cik_context_create(&o, &ctx)) {
            fprintf(stderr, "ingest-dump: %s\n", cik_last_error());
            return 1;
        }
        int rc = 0;
        for (int i = 2; i < argc; i++)
            rc |= check_maps(ctx, argv[i]);
        cik_context_free(ctx);
        return rc;
    }
    if ((argc == 3 && !strcmp(argv[1], "--clean")) || (argc == 4 && !strcmp(argv[1], "--views"))) {
        cik_options o = CIK_OPTIONS_INIT;
        cik_context *ctx = NULL;
        if (cik_context_create(&o, &ctx)) {
            fprintf(stderr, "ingest-dump: %s\n", cik_last_error());
            return 1;
        }
        int rc = views(ctx, argv[2], argc == 4 ? argv[3] : NULL, argc == 3);
        cik_context_free(ctx);
        return rc;
    }
    if (k + 1 < argc && !strcmp(argv[k], "--rules-off")) {
        rules_off = strtoul(argv[k + 1], NULL, 0);
        k += 2;
    }
    if (k >= argc) {
        fprintf(stderr, "usage: ingest-dump [--rules-off N] FILE...\n");
        return 2;
    }
    cik_options o = CIK_OPTIONS_INIT;
    cik_context *ctx = NULL;
    if (cik_context_create(&o, &ctx)) {
        fprintf(stderr, "ingest-dump: %s\n", cik_last_error());
        return 1;
    }
    int rc = 0;
    for (; k < argc; k++) {
        size_t n = 0;
        char *t = slurp(argv[k], &n);
        if (!t) {
            fprintf(stderr, "ingest-dump: cannot read %s\n", argv[k]);
            rc = 1;
            continue;
        }
        cik_ing_partition *p = NULL;
        cik_status st = cik_ing_partition_build(ctx, t, n, (uint32_t)rules_off, &p);
        if (st) {
            fprintf(stderr, "ingest-dump: %s: %s\n", argv[k], cik_last_error());
            free(t);
            rc = 1;
            continue;
        }
        printf("{\"file\":");
        json_string(argv[k]);
        printf(",\"len\":%zu,\"date\":\"%s\",\"text_digest\":\"%s\",\"digest\":\"%s\","
               "\"entries\":%zu,\"keyed\":%zu,\"established\":%zu,\"missing\":%zu,\"regions\":[",
               n, p->date, p->text_digest, p->digest, p->entries, p->keyed, p->established,
               p->missing);
        for (size_t r = 0; r < p->count; r++) {
            const ing_region *g = &p->regions[r];
            printf("%s[%zu,%zu,\"%s\",", r ? "," : "", g->start, g->end,
                   cik_ing_class_string(g->cls));
            json_string(g->key);
            printf(",%u,%u,%u]", g->evidence, g->why, g->page);
        }
        printf("],\"entries_list\":[");
        for (size_t m = 0; m < p->entries; m++) {
            const cik_ing_entry *e = &p->entry[m];
            printf("%s[%zu,%zu,%u,%u,", m ? "," : "", e->start, e->end, e->page, e->status);
            json_string(e->key);
            putchar(']');
        }
        printf("]}\n");
        cik_ing_free(p);
        free(t);
    }
    cik_context_free(ctx);
    return rc;
}
