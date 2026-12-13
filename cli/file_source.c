/*
 * A cik_source over a small tab-separated file (see file_source.h).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "file_source.h"

typedef struct {
    const char *addr, *from, *to; /* from and to NULL for an open end */
    const char *text;             /* NULL when the record has none */
    size_t text_length;
} state;

struct file_source {
    char *buf;
    state *s;
    size_t n;
    const char **covers;
    size_t ncovers;
};

static int is_date(const char *s) {
    return strlen(s) == 10 && s[4] == '-' && s[7] == '-';
}

/* Undoes the \n, \t and \\ escapes in place; returns the new length. */
static size_t unescape(char *s) {
    size_t o = 0;
    for (size_t i = 0; s[i]; i++) {
        if (s[i] == '\\' && (s[i + 1] == 'n' || s[i + 1] == 't' || s[i + 1] == '\\')) {
            i++;
            s[o++] = s[i] == 'n' ? '\n' : s[i] == 't' ? '\t' : '\\';
        } else {
            s[o++] = s[i];
        }
    }
    s[o] = '\0';
    return o;
}

static int parse(file_source *fs, const char *path) {
    size_t lines = 1;
    for (const char *p = fs->buf; *p; p++)
        lines += *p == '\n';
    fs->s = calloc(lines, sizeof *fs->s);
    fs->covers = calloc(lines, sizeof *fs->covers);
    if (!fs->s || !fs->covers)
        return 0;
    size_t no = 0;
    for (char *line = fs->buf, *next; line; line = next) {
        no++;
        next = strchr(line, '\n');
        if (next)
            *next++ = '\0';
        line[strcspn(line, "\r")] = '\0';
        if (!*line || *line == '#')
            continue;
        char *f[4] = {line, NULL, NULL, NULL};
        int k = 1;
        for (char *p = line; *p && k < 4; p++)
            if (*p == '\t') {
                *p = '\0';
                f[k++] = p + 1;
            }
        if (k == 2 && strcmp(f[0], "covers") == 0) {
            fs->covers[fs->ncovers++] = f[1];
            continue;
        }
        if (k < 3 || (strcmp(f[1], "-") && !is_date(f[1])) ||
            (strcmp(f[2], "-") && !is_date(f[2]))) {
            fprintf(stderr, "%s:%zu: expected ADDRESS<TAB>FROM<TAB>TO[<TAB>TEXT]\n", path, no);
            return 0;
        }
        state *s = &fs->s[fs->n++];
        s->addr = f[0];
        s->from = strcmp(f[1], "-") ? f[1] : NULL;
        s->to = strcmp(f[2], "-") ? f[2] : NULL;
        if (f[3]) {
            s->text = f[3];
            s->text_length = unescape(f[3]);
        }
    }
    return 1;
}

file_source *file_source_load(const char *path) {
    FILE *f = fopen(path, "rb");
    file_source *fs = calloc(1, sizeof *fs);
    long size = -1;
    if (f && fs && fseek(f, 0, SEEK_END) == 0 && (size = ftell(f)) >= 0 &&
        fseek(f, 0, SEEK_SET) == 0)
        fs->buf = malloc((size_t)size + 1);
    if (!fs || !fs->buf || fread(fs->buf, 1, (size_t)size, f) != (size_t)size) {
        fprintf(stderr, "%s: cannot read\n", path);
        if (f)
            fclose(f);
        file_source_free(fs);
        return NULL;
    }
    fclose(f);
    fs->buf[size] = '\0';
    if (!parse(fs, path)) {
        file_source_free(fs);
        return NULL;
    }
    return fs;
}

void file_source_free(file_source *fs) {
    if (!fs)
        return;
    free(fs->buf);
    free(fs->s);
    free(fs->covers);
    free(fs);
}

/* Dates compare as strings; NULL is the open end on its side. */
static int before(const char *a, const char *b) { /* a < b, both set */
    return strcmp(a, b) < 0;
}

static cik_status lookup(void *user, const char *address, const char *date, cik_provision *out) {
    const file_source *fs = user;
    const state *hit = NULL, *prev = NULL, *next = NULL;
    for (size_t i = 0; i < fs->n; i++) {
        const state *s = &fs->s[i];
        if (strcmp(s->addr, address))
            continue;
        if (s->to && before(s->to, date)) { /* ended before the date */
            if (!prev || before(prev->to, s->to))
                prev = s;
        } else if (s->from && before(date, s->from)) { /* starts after it */
            if (!next || before(s->from, next->from))
                next = s;
        } else {
            hit = s;
        }
    }
    const state *s = hit ? hit : prev ? prev : next;
    if (!s) {
        size_t inst = strcspn(address, " ");
        out->existence = CIK_SOURCE_NO_DATA;
        for (size_t i = 0; i < fs->ncovers; i++)
            if (strlen(fs->covers[i]) == inst && strncmp(fs->covers[i], address, inst) == 0)
                out->existence = CIK_SOURCE_NOT_FOUND;
        return CIK_OK;
    }
    out->existence = CIK_SOURCE_FOUND;
    out->in_force_from = s->from;
    out->in_force_to = s->to;
    if (hit) { /* the text is the one in force on the date */
        out->text = s->text;
        out->text_length = s->text_length;
    }
    return CIK_OK;
}

cik_source file_source_api(file_source *fs) {
    cik_source src = {sizeof src, fs, lookup};
    return src;
}
