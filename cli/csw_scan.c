/*
 * csw-scan: a thin command-line client of the public API.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 *   csw-scan [FILE]       scan one text (stdin if no file); one JSON line per citation
 *   csw-scan --frames     read frames "<bytes> <date|-> <instrument|->\n<text>" from
 *                         stdin and write one JSON line per frame:
 *                         {"citations":[{"start":..,"end":..,"status":"..","targets":[..]}]}
 *
 * The frame format lets tools/score.py run a whole gold set through one process.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "csw.h"

static const char *status_name(csw_citation_status s) {
    switch (s) {
    case CSW_RESOLVED:
        return "resolved";
    case CSW_PARTIAL:
        return "partial";
    case CSW_AMBIGUOUS:
        return "ambiguous";
    default:
        return "unresolved";
    }
}

static void put_json_string(FILE *f, const char *s) {
    fputc('"', f);
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\')
            fprintf(f, "\\%c", c);
        else if (c < 0x20)
            fprintf(f, "\\u%04x", c);
        else
            fputc(c, f);
    }
    fputc('"', f);
}

static void put_citation(FILE *f, const csw_citation *c) {
    fprintf(f, "{\"start\":%zu,\"end\":%zu,\"status\":\"%s\",\"targets\":[", c->start, c->end,
            status_name(c->status));
    for (size_t t = 0; t < c->target_count; t++) {
        fputs(t ? ",{" : "{", f);
        if (c->targets[t].to) {
            fputs("\"from\":", f);
            put_json_string(f, c->targets[t].from);
            fputs(",\"to\":", f);
            put_json_string(f, c->targets[t].to);
        } else {
            fputs("\"addr\":", f);
            put_json_string(f, c->targets[t].from);
        }
        fputc('}', f);
    }
    fputs("]}", f);
}

static int scan_one(const csw_context *ctx, const char *text, size_t n, const char *date,
                    const char *instrument, int framed) {
    csw_scan_options opt = CSW_SCAN_OPTIONS_INIT;
    opt.date = date;
    opt.instrument = instrument;
    csw_result *r = NULL;
    csw_status st = csw_scan(ctx, text, n, &opt, &r);
    if (st) {
        fprintf(stderr, "csw-scan: %s: %s\n", csw_status_string(st), csw_last_error());
        return 1;
    }
    if (framed)
        fputs("{\"citations\":[", stdout);
    for (size_t i = 0; i < csw_result_count(r); i++) {
        if (framed && i)
            fputc(',', stdout);
        put_citation(stdout, csw_result_get(r, i));
        if (!framed)
            fputc('\n', stdout);
    }
    if (framed)
        fputs("]}\n", stdout);
    csw_result_free(r);
    return 0;
}

static char *read_all(FILE *f, size_t *n) {
    size_t cap = 1 << 16, len = 0;
    char *b = malloc(cap);
    while (b) {
        size_t got = fread(b + len, 1, cap - len, f);
        len += got;
        if (len < cap)
            break;
        char *nb = cap > CSW_MAX_TEXT_BYTES ? NULL : realloc(b, cap * 2);
        if (!nb) {
            free(b);
            return NULL;
        }
        b = nb;
        cap *= 2;
    }
    *n = len;
    return b;
}

static int frames(const csw_context *ctx) {
    char header[256];
    int rc = 0;
    while (fgets(header, sizeof header, stdin)) {
        char date[64], inst[128];
        size_t n;
        if (sscanf(header, "%zu %63s %127s", &n, date, inst) != 3 || n > CSW_MAX_TEXT_BYTES) {
            fprintf(stderr, "csw-scan: bad frame header\n");
            return 1;
        }
        char *text = malloc(n ? n : 1);
        if (!text || fread(text, 1, n, stdin) != n) {
            fprintf(stderr, "csw-scan: short frame\n");
            free(text);
            return 1;
        }
        rc |= scan_one(ctx, text, n, strcmp(date, "-") ? date : NULL,
                       strcmp(inst, "-") ? inst : NULL, 1);
        free(text);
    }
    return rc;
}

int main(int argc, char **argv) {
    csw_context *ctx = NULL;
    csw_options opt = CSW_OPTIONS_INIT;
    if (csw_context_create(&opt, &ctx)) {
        fprintf(stderr, "csw-scan: %s\n", csw_last_error());
        return 1;
    }
    int rc;
    if (argc == 2 && strcmp(argv[1], "--frames") == 0) {
        rc = frames(ctx);
    } else if (argc <= 2) {
        FILE *f = argc == 2 ? fopen(argv[1], "rb") : stdin;
        size_t n = 0;
        char *text = f ? read_all(f, &n) : NULL;
        if (f && f != stdin)
            fclose(f);
        if (!text) {
            fprintf(stderr, "csw-scan: cannot read input\n");
            rc = 1;
        } else {
            rc = scan_one(ctx, text, n, NULL, NULL, 0);
            free(text);
        }
    } else {
        fprintf(stderr, "usage: csw-scan [FILE] | csw-scan --frames\n");
        rc = 2;
    }
    csw_context_free(ctx);
    return rc;
}
