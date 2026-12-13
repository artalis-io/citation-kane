/*
 * Abbreviations: the dated table and a document's own short titles.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "abbrev.h"
#include "abbrev_builtin.h"

int cik_key_ok(const char *k) {
    size_t n = 0;
    for (; k[n]; n++)
        if (n + 1 >= CIK_KEY_MAX || k[n] <= ' ' || k[n] > '~')
            return 0;
    return n > 0;
}

static int digits(const char *s, size_t n, unsigned *v) {
    *v = 0;
    for (size_t i = 0; i < n; i++) {
        if (s[i] < '0' || s[i] > '9')
            return 0;
        *v = *v * 10 + (unsigned)(s[i] - '0');
    }
    return 1;
}

uint32_t cik_date_parse(const char *s) {
    unsigned y, m, d;
    if (strlen(s) != 10 || s[4] != '-' || s[7] != '-' || !digits(s, 4, &y) ||
        !digits(s + 5, 2, &m) || !digits(s + 8, 2, &d) || y < 1000 || m < 1 || m > 12 || d < 1 ||
        d > 31)
        return 0;
    return (uint32_t)(y * 10000 + m * 100 + d);
}

/* Bytewise order of s[0..n) against a NUL-terminated string. */
static int cmp_n(const unsigned char *s, size_t n, const char *t) {
    size_t tn = strlen(t), k = n < tn ? n : tn;
    int c = memcmp(s, t, k);
    if (c)
        return c;
    return n < tn ? -1 : n > tn;
}

static int entry_cmp(const void *x, const void *y) {
    const cik_abbrev_entry *a = x, *b = y;
    int c = strcmp(a->abbr, b->abbr);
    if (c)
        return c;
    if (a->from != b->from)
        return a->from < b->from ? -1 : 1;
    return strcmp(a->inst, b->inst);
}

static size_t lower_bound(const cik_abbrev_entry *e, size_t n, const unsigned char *s, size_t len) {
    size_t lo = 0, hi = n;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (cmp_n(s, len, e[mid].abbr) > 0)
            lo = mid + 1;
        else
            hi = mid;
    }
    return lo;
}

size_t cik_abbrev_find(const cik_abbrev_table *t, const unsigned char *s, size_t len,
                       size_t *first) {
    size_t lo = lower_bound(t->e, t->n, s, len), hi = lo;
    while (hi < t->n && cmp_n(s, len, t->e[hi].abbr) == 0)
        hi++;
    *first = lo;
    return hi - lo;
}

static uint32_t entry_date(const char *s, uint32_t open, int *ok) {
    if (!s)
        return open;
    uint32_t d = cik_date_parse(s);
    *ok &= d != 0;
    return d;
}

static int abbr_ok(const char *s) {
    size_t n = strlen(s);
    if (n == 0 || n >= CIK_ABBR_MAX)
        return 0;
    for (size_t i = 0; i < n;) {
        size_t k = cik_utf8_valid((const unsigned char *)s + i, n - i);
        if (k == 0 || (unsigned char)s[i] < 0x20)
            return 0;
        i += k;
    }
    return 1;
}

cik_status cik_abbrev_build(const cik_alloc *a, const cik_abbreviation *add, size_t n,
                            uint32_t flags, cik_abbrev_table *out) {
    memset(out, 0, sizeof *out);
    if (n && !add)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "cik_options.abbreviations is NULL");
    if (flags & ~CIK_ABBREVIATIONS_NO_BUILTIN)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "unknown cik_options.abbreviation_flags");
    size_t bytes = 0;
    for (size_t i = 0; i < n; i++) {
        const cik_abbreviation *e = &add[i];
        int ok = e->abbreviation && e->instrument && abbr_ok(e->abbreviation) &&
                 cik_key_ok(e->instrument);
        uint32_t from = ok ? entry_date(e->valid_from, 0, &ok) : 0;
        uint32_t to = ok ? entry_date(e->valid_to, CIK_DATE_OPEN_END, &ok) : 0;
        if (!ok || from > to)
            return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "abbreviation entry %zu is invalid", i);
        bytes += strlen(e->abbreviation) + strlen(e->instrument) + 2; /* bounded by the checks */
    }
    size_t builtin = flags & CIK_ABBREVIATIONS_NO_BUILTIN ? 0 : CIK_BUILTIN_COUNT;
    if (n > SIZE_MAX / 2 - builtin)
        return cik_fail(CIK_ERROR_LIMIT, "too many abbreviation entries");
    out->e = cik_calloc(a, n + builtin ? n + builtin : 1, sizeof *out->e);
    out->strings = cik_malloc(a, bytes ? bytes : 1);
    if (!out->e || !out->strings) {
        cik_abbrev_free(a, out);
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "out of memory building the abbreviation table");
    }
    char *p = out->strings;
    for (size_t i = 0; i < n; i++) {
        const cik_abbreviation *e = &add[i];
        cik_abbrev_entry *d = &out->e[out->n++];
        int ok = 1;
        size_t la = strlen(e->abbreviation) + 1, li = strlen(e->instrument) + 1;
        memcpy(p, e->abbreviation, la);
        d->abbr = p;
        p += la;
        memcpy(p, e->instrument, li);
        d->inst = p;
        p += li;
        d->from = entry_date(e->valid_from, 0, &ok);
        d->to = entry_date(e->valid_to, CIK_DATE_OPEN_END, &ok);
    }
    qsort(out->e, out->n, sizeof *out->e, entry_cmp);
    size_t callers = out->n;
    for (size_t i = 0; i < builtin; i++) {
        const cik_abbrev_entry *b = &cik_builtin[i];
        size_t first;
        if (cik_abbrev_find(&(cik_abbrev_table){out->e, callers, NULL},
                            (const unsigned char *)b->abbr, strlen(b->abbr), &first) == 0)
            out->e[out->n++] = *b;
    }
    qsort(out->e, out->n, sizeof *out->e, entry_cmp);
    return CIK_OK;
}

void cik_abbrev_free(const cik_alloc *a, cik_abbrev_table *t) {
    cik_free(a, t->e);
    cik_free(a, t->strings);
    memset(t, 0, sizeof *t);
}

/* ---- a document's short titles ----------------------------------------------- */

static size_t hash(const unsigned char *s, size_t n) {
    uint64_t h = 1469598103934665603u;
    for (size_t i = 0; i < n; i++)
        h = (h ^ s[i]) * 1099511628211u;
    return (size_t)h;
}

static size_t probe(const cik_defs *d, const unsigned char *s, size_t len) {
    size_t mask = d->nslot - 1, k = hash(s, len) & mask;
    while (d->slot[k]) {
        const cik_def *e = &d->def[d->slot[k] - 1];
        if (e->len == len && memcmp(d->buf + e->off, s, len) == 0)
            break;
        k = (k + 1) & mask;
    }
    return k;
}

static int rehash(cik_defs *d) {
    size_t next = d->nslot ? d->nslot * 2 : 64;
    size_t *slot = cik_calloc(d->a, next, sizeof *slot);
    if (!slot)
        return 0;
    cik_free(d->a, d->slot);
    d->slot = slot;
    d->nslot = next;
    for (size_t i = 0; i < d->n; i++)
        d->slot[probe(d, (const unsigned char *)d->buf + d->def[i].off, d->def[i].len)] = i + 1;
    return 1;
}

static int reserve(const cik_alloc *a, void **p, size_t *cap, size_t need, size_t size) {
    if (need <= *cap)
        return 1;
    size_t next = *cap ? *cap : 32;
    while (next < need) {
        if (next > SIZE_MAX / 4)
            return 0;
        next *= 2;
    }
    size_t bytes;
    if (cik_mul_overflow(next, size, &bytes))
        return 0;
    void *q = cik_realloc(a, *p, bytes);
    if (!q)
        return 0;
    *p = q;
    *cap = next;
    return 1;
}

int cik_defs_put(cik_defs *d, const unsigned char *s, size_t len, const char *inst) {
    if ((d->n + 1) * 2 > d->nslot && !rehash(d))
        return 0;
    size_t k = probe(d, s, len);
    if (d->slot[k]) { /* a later definition replaces the earlier one */
        snprintf(d->def[d->slot[k] - 1].inst, CIK_KEY_MAX, "%s", inst);
        return 1;
    }
    if (!reserve(d->a, (void **)&d->def, &d->cap, d->n + 1, sizeof *d->def) ||
        !reserve(d->a, (void **)&d->buf, &d->cap_buf, d->used + len, 1))
        return 0;
    memcpy(d->buf + d->used, s, len);
    cik_def *e = &d->def[d->n];
    e->off = d->used;
    e->len = len;
    snprintf(e->inst, CIK_KEY_MAX, "%s", inst);
    d->used += len;
    d->slot[k] = ++d->n;
    return 1;
}

const char *cik_defs_get(const cik_defs *d, const unsigned char *s, size_t len) {
    if (!d->nslot)
        return NULL;
    size_t k = probe(d, s, len);
    return d->slot[k] ? d->def[d->slot[k] - 1].inst : NULL;
}

void cik_defs_free(cik_defs *d) {
    cik_free(d->a, d->slot);
    cik_free(d->a, d->def);
    cik_free(d->a, d->buf);
    d->slot = NULL;
    d->def = NULL;
    d->buf = NULL;
    d->n = d->nslot = d->cap = d->used = d->cap_buf = 0;
}
