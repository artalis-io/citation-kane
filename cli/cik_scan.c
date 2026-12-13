/*
 * cik-scan: a thin command-line client of the public API.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 *   cik-scan [--date YYYY-MM-DD] [--instrument KEY]
 *            [--source FIXTURE --check-date YYYY-MM-DD] [FILE]
 *                         scan one text (stdin if no file); one JSON line per citation.
 *                         With --source, each citation also carries "check": the
 *                         verdict of cik_check against a fixture source
 *                         (cli/file_source.h) on the check date (default: --date)
 *   cik-scan --frames     read frames from stdin and write one JSON line per frame:
 *                         {"citations":[{"start":..,"end":..,"status":"..","basis":"..",
 *                         "targets":[..]}]}, with "alternatives" instead of "targets"
 *                         for an ambiguous citation
 *
 * A frame is "<bytes> <date|-> <instrument|-> [<n>]\n", then n lines
 * "<abbreviation>\t<instrument>\n" that replace the abbreviation table for
 * this frame, then <bytes> of text. The frame format lets tools/score.py run
 * a whole gold set through one process.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cik.h"
#include "file_source.h"

/* The source and date of --source, or NULL. */
static const cik_source *check_source;
static const char *check_date;

static const char *status_name(cik_citation_status s) {
    switch (s) {
    case CIK_RESOLVED:
        return "resolved";
    case CIK_PARTIAL:
        return "partial";
    case CIK_AMBIGUOUS:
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

static const char *basis_name(cik_basis b) {
    static const char *const names[] = {"none",       "written", "table",
                                        "definition", "context", "carried"};
    return b < sizeof names / sizeof names[0] ? names[b] : "none";
}

static void put_targets(FILE *f, const cik_target *targets, size_t n) {
    fputc('[', f);
    for (size_t t = 0; t < n; t++) {
        const cik_target *x = &targets[t];
        fputs(t ? ",{" : "{", f);
        if (x->to) {
            fputs("\"from\":", f);
            put_json_string(f, x->from);
            fputs(",\"to\":", f);
            put_json_string(f, x->to);
        } else {
            fputs("\"addr\":", f);
            put_json_string(f, x->from);
        }
        fputc('}', f);
    }
    fputc(']', f);
}

/* Writes the citation's fields; the caller closes the object. */
static void put_citation(FILE *f, const cik_citation *c) {
    fprintf(f, "{\"start\":%zu,\"end\":%zu,\"status\":\"%s\",\"basis\":\"%s\",", c->start, c->end,
            status_name(c->status), basis_name(c->basis));
    if (c->status == CIK_AMBIGUOUS && c->reading_count) {
        size_t per = c->target_count / c->reading_count;
        fputs("\"alternatives\":[", f);
        for (size_t r = 0; r < c->reading_count; r++) {
            if (r)
                fputc(',', f);
            put_targets(f, c->targets + r * per, per);
        }
        fputc(']', f);
        return;
    }
    fputs("\"targets\":", f);
    put_targets(f, c->targets, c->target_count);
}

static int put_check(const cik_context *ctx, FILE *f, const cik_citation *c) {
    cik_verdict v;
    memset(&v, 0, sizeof v);
    v.struct_size = sizeof v;
    cik_status st = cik_check(ctx, check_source, c, check_date, NULL, 0, &v);
    if (st) {
        fprintf(stderr, "cik-scan: check: %s: %s\n", cik_status_string(st), cik_last_error());
        return 1;
    }
    fprintf(f, ",\"check\":{\"verdict\":\"%s\"", cik_verdict_string(v.verdict));
    if (v.verdict == CIK_UNCHECKED)
        fprintf(f, ",\"reason\":\"%s\"", cik_reason_string(v.reason));
    if (v.verdict != CIK_VALID && v.reason != CIK_REASON_NOT_RESOLVED &&
        v.reason != CIK_REASON_AMBIGUOUS)
        fprintf(f, ",\"target\":%zu%s", v.target, v.range_end ? ",\"range_end\":\"to\"" : "");
    if (v.verdict == CIK_NOT_IN_FORCE)
        fprintf(f, ",\"in_force\":[\"%s\",\"%s\"]", v.in_force_from, v.in_force_to);
    fputc('}', f);
    return 0;
}

static int scan_one(const cik_context *ctx, const char *text, size_t n, const char *date,
                    const char *instrument, int framed) {
    cik_scan_options opt = CIK_SCAN_OPTIONS_INIT;
    opt.date = date;
    opt.instrument = instrument;
    cik_result *r = NULL;
    cik_status st = cik_scan(ctx, text, n, &opt, &r);
    if (st) {
        fprintf(stderr, "cik-scan: %s: %s\n", cik_status_string(st), cik_last_error());
        return 1;
    }
    if (framed)
        fputs("{\"citations\":[", stdout);
    for (size_t i = 0; i < cik_result_count(r); i++) {
        if (framed && i)
            fputc(',', stdout);
        const cik_citation *c = cik_result_get(r, i);
        put_citation(stdout, c);
        if (check_source && put_check(ctx, stdout, c)) {
            cik_result_free(r);
            return 1;
        }
        fputc('}', stdout);
        if (!framed)
            fputc('\n', stdout);
    }
    if (framed)
        fputs("]}\n", stdout);
    cik_result_free(r);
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
        char *nb = cap > CIK_MAX_TEXT_BYTES ? NULL : realloc(b, cap * 2);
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

/* Abbreviations of one frame: "<abbreviation>\t<instrument>\n" lines. */
typedef struct {
    cik_abbreviation *e;
    char *lines;
    size_t n;
} frame_abbreviations;

static void frame_abbreviations_free(frame_abbreviations *fa) {
    free(fa->e);
    free(fa->lines);
}

static int read_frame_abbreviations(size_t n, frame_abbreviations *fa) {
    fa->n = n;
    fa->e = calloc(n ? n : 1, sizeof *fa->e);
    fa->lines = calloc(n ? n : 1, 256);
    if (!fa->e || !fa->lines)
        return 0;
    for (size_t k = 0; k < n; k++) {
        char *line = fa->lines + 256 * k, *tab;
        if (!fgets(line, 256, stdin) || !(tab = strchr(line, '\t')))
            return 0;
        *tab = '\0';
        line[strcspn(tab + 1, "\r\n") + (size_t)(tab + 1 - line)] = '\0';
        fa->e[k] = (cik_abbreviation){line, tab + 1, NULL, NULL};
    }
    return 1;
}

static int frames(const cik_context *ctx) {
    char header[256];
    int rc = 0;
    while (fgets(header, sizeof header, stdin)) {
        char date[64], inst[128];
        size_t n, nabbr = 0;
        int got = sscanf(header, "%zu %63s %127s %zu", &n, date, inst, &nabbr);
        if (got < 3 || n > CIK_MAX_TEXT_BYTES || nabbr > 4096) {
            fprintf(stderr, "cik-scan: bad frame header\n");
            return 1;
        }
        frame_abbreviations fa = {0};
        const cik_context *use = ctx;
        cik_context *own = NULL;
        if (nabbr) {
            cik_options o = CIK_OPTIONS_INIT;
            if (!read_frame_abbreviations(nabbr, &fa)) {
                fprintf(stderr, "cik-scan: bad frame abbreviations\n");
                frame_abbreviations_free(&fa);
                return 1;
            }
            o.abbreviations = fa.e;
            o.abbreviation_count = fa.n;
            o.abbreviation_flags = CIK_ABBREVIATIONS_NO_BUILTIN;
            if (cik_context_create(&o, &own)) {
                fprintf(stderr, "cik-scan: %s\n", cik_last_error());
                frame_abbreviations_free(&fa);
                return 1;
            }
            use = own;
        }
        char *text = malloc(n ? n : 1);
        if (!text || fread(text, 1, n, stdin) != n) {
            fprintf(stderr, "cik-scan: short frame\n");
            free(text);
            cik_context_free(own);
            frame_abbreviations_free(&fa);
            return 1;
        }
        rc |= scan_one(use, text, n, strcmp(date, "-") ? date : NULL,
                       strcmp(inst, "-") ? inst : NULL, 1);
        free(text);
        cik_context_free(own);
        frame_abbreviations_free(&fa);
    }
    return rc;
}

int main(int argc, char **argv) {
    cik_context *ctx = NULL;
    cik_options opt = CIK_OPTIONS_INIT;
    if (cik_context_create(&opt, &ctx)) {
        fprintf(stderr, "cik-scan: %s\n", cik_last_error());
        return 1;
    }
    const char *date = NULL, *instrument = NULL, *path = NULL, *source_path = NULL;
    int framed = 0, bad = 0;
    for (int k = 1; k < argc; k++) {
        if (strcmp(argv[k], "--frames") == 0)
            framed = 1;
        else if (strcmp(argv[k], "--date") == 0 && k + 1 < argc)
            date = argv[++k];
        else if (strcmp(argv[k], "--instrument") == 0 && k + 1 < argc)
            instrument = argv[++k];
        else if (strcmp(argv[k], "--source") == 0 && k + 1 < argc)
            source_path = argv[++k];
        else if (strcmp(argv[k], "--check-date") == 0 && k + 1 < argc)
            check_date = argv[++k];
        else if (argv[k][0] != '-' && !path)
            path = argv[k];
        else
            bad = 1;
    }
    int rc;
    file_source *fs = NULL;
    cik_source src;
    if (check_date && !source_path)
        bad = 1;
    if (source_path && !check_date)
        check_date = date;
    if (bad || (framed && (path || date || instrument || source_path)) ||
        (source_path && !check_date)) {
        fprintf(stderr, "usage: cik-scan [--date YYYY-MM-DD] [--instrument KEY] "
                        "[--source FIXTURE [--check-date YYYY-MM-DD]] [FILE] | "
                        "cik-scan --frames\n");
        rc = 2;
    } else if (source_path && !(fs = file_source_load(source_path))) {
        rc = 1;
    } else if (framed) {
        rc = frames(ctx);
    } else {
        FILE *f = path ? fopen(path, "rb") : stdin;
        size_t n = 0;
        char *text = f ? read_all(f, &n) : NULL;
        if (f && f != stdin)
            fclose(f);
        if (!text) {
            fprintf(stderr, "cik-scan: cannot read input\n");
            rc = 1;
        } else {
            if (fs) {
                src = file_source_api(fs);
                check_source = &src;
            }
            rc = scan_one(ctx, text, n, date, instrument, 0);
            free(text);
        }
    }
    file_source_free(fs);
    cik_context_free(ctx);
    return rc;
}
