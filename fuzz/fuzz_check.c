/*
 * Fuzz target for cik_check_address: quote normalisation and matching
 * against a source whose result comes from the input, hostile results
 * included. libFuzzer entry point; fuzz/standalone.c drives it elsewhere.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * Input: byte 0 picks the source's interval and existence, bytes 1-2 how the
 * rest splits into quote and text. With bit 7 of byte 0 the quote is a
 * slice of the text, so whenever it is valid it must match.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "cik.h"
#include "redzone.h"

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

typedef struct {
    const char *text;
    size_t n;
    unsigned mode;
} fake;

static const char *const dates[] = {NULL,         "2090-01-01", "2092-06-15", "2099-12-31",
                                    "2092-13-01", "garbage",    "2092-06-14"};

static cik_status lookup(void *user, const char *address, const char *date, cik_provision *out) {
    const fake *f = user;
    (void)address, (void)date;
    require(out->struct_size == sizeof *out && out->text == NULL && out->in_force_from == NULL);
    out->existence = f->mode % 4; /* 3 is out of contract */
    out->in_force_from = dates[(f->mode >> 2) % 7];
    out->in_force_to = dates[(f->mode >> 4) % 4 ? 3 : 0];
    out->text = f->text;
    out->text_length = f->n;
    return CIK_OK;
}

static int utf8(const unsigned char *s, size_t n) {
    /* a deliberately independent, simple validator */
    for (size_t i = 0; i < n;) {
        unsigned c = s[i], k = c < 0x80         ? 1
                               : (c >> 5) == 6  ? 2
                               : (c >> 4) == 14 ? 3
                               : (c >> 3) == 30 ? 4
                                                : 0;
        if (!k || i + k > n || (k == 2 && c < 0xC2))
            return 0;
        uint32_t cp = k == 1 ? c : c & (0x7F >> k);
        for (unsigned j = 1; j < k; j++) {
            if ((s[i + j] & 0xC0) != 0x80)
                return 0;
            cp = cp << 6 | (s[i + j] & 0x3F);
        }
        if ((k == 3 && cp < 0x800) || (k == 4 && (cp < 0x10000 || cp > 0x10FFFF)) ||
            (cp >= 0xD800 && cp <= 0xDFFF))
            return 0;
        i += k;
    }
    return 1;
}

static int boundary(const unsigned char *s, size_t n, size_t at) {
    return at == n || (at < n && (s[at] & 0xC0) != 0x80);
}

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    static cik_context *ctx;
    if (!ctx) {
        cik_options o = CIK_OPTIONS_INIT;
        o.allocator =
            (cik_allocator){sizeof(cik_allocator), NULL, red_allocate, red_reallocate, red_release};
        require(cik_context_create(&o, &ctx) == CIK_OK);
    }
    if (size < 3)
        return 0;
    unsigned mode = data[0];
    const unsigned char *rest = data + 3;
    size_t n = size - 3, a = n * data[1] / 256, b = n * data[2] / 256;
    const unsigned char *quote, *text;
    size_t qn, tn;
    int slice = mode & 0x80;
    if (slice) { /* the quote is text[lo, hi) */
        text = rest;
        tn = n;
        quote = rest + (a < b ? a : b);
        qn = (a < b ? b - a : a - b);
    } else {
        quote = rest;
        qn = a;
        text = rest + a;
        tn = n - a;
    }
    if (slice)
        mode &= 0x03 ^ 0xFF; /* a slice is checked against a found provision */
    /* copies, so the library cannot read past either */
    char *q = malloc(qn ? qn : 1), *t = malloc(tn ? tn : 1);
    require(q && t);
    memcpy(q, quote, qn);
    memcpy(t, text, tn);
    fake f = {t, tn, mode};
    cik_source src = {sizeof src, &f, lookup};
    cik_verdict v;
    memset(&v, 0, sizeof v);
    v.struct_size = sizeof v;
    cik_status st = cik_check_address(ctx, &src, "TV/2090/1 § 1", "2092-06-15", q, qn, &v);
    int qok = utf8((const unsigned char *)q, qn), tok = utf8((const unsigned char *)t, tn);
    if (!qok)
        require(st == CIK_ERROR_INVALID_ARGUMENT);
    if (st == CIK_OK) {
        require(v.verdict <= CIK_UNCHECKED);
        require((v.verdict == CIK_UNCHECKED) == (v.reason != CIK_CHECKED));
        if (v.verdict == CIK_QUOTE_MISMATCH) {
            require(tok && v.quote_offset <= qn && v.text_offset <= tn);
            require(boundary((const unsigned char *)q, qn, v.quote_offset) &&
                    boundary((const unsigned char *)t, tn, v.text_offset));
        }
        if (v.verdict == CIK_NOT_IN_FORCE)
            require(v.in_force_from[0] == '\0' || strlen(v.in_force_from) == 10);
        /* in force on the date with its text: a slice of the text matches */
        if (slice && (mode >> 2) % 7 != 3) /* dates[3] starts after the date */
            require(v.verdict == CIK_VALID);
    }
    free(q);
    free(t);
    return 0;
}
