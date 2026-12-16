/*
 * Corpus driver for the issue boundary verifier (A2c.5): one JSON line per issue.
 *
 *   ingest-dump [--rules-off N] FILE...
 *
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

int main(int argc, char **argv) {
    unsigned long rules_off = 0;
    int k = 1;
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
        cik_status st = cik_ing_verify(ctx, t, n, (uint32_t)rules_off, &p);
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
            const cik_ing_region *g = &p->regions[r];
            printf("%s[%zu,%zu,\"%s\",", r ? "," : "", g->start, g->end,
                   cik_ing_class_name(g->cls));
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
        cik_ing_free(ctx, p);
        free(t);
    }
    cik_context_free(ctx);
    return rc;
}
