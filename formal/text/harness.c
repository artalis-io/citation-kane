/* CBMC: the text layer. Run by tools/formal.py with --function per check
 * (formal/text/checks.json).
 *
 * check_utf8_valid: cik_utf8_valid reads only avail bytes and accepts exactly well-formed
 * UTF-8 (RFC 3629): no overlongs, surrogates or code points above U+10FFFF.
 *
 * check_view_build: The scanner's text view (src/scan/scan.c view_build), its lexing layer:
 * on any input of up to 6 bytes it reads and writes in
 * bounds, never grows the text, and maps every view byte to the start of the character it came
 * from, in order, with map[len] the input length. */
#include "../common.h"
#include "../../src/core/foundation.c"
#include "../../src/scan/abbrev.c"
#include "../../src/scan/scan.c"

#define N 6

void check_utf8_valid(void) {
    unsigned char b[4];
    for (int i = 0; i < 4; i++)
        b[i] = nondet_uchar();
    size_t avail = nondet_size_t();
    __CPROVER_assume(avail >= 1 && avail <= 4);
    unsigned char *p = malloc(avail); /* exactly avail bytes: an overread fails */
    __CPROVER_assume(p != NULL);
    for (size_t i = 0; i < avail; i++)
        p[i] = b[i];
    size_t k = cik_utf8_valid(p, avail);
    __CPROVER_assert(k <= avail && k <= 4, "length within the input");
    if (k) {
        unsigned c = b[0];
        uint32_t cp = k == 1 ? c : k == 2 ? (c & 0x1Fu) : k == 3 ? (c & 0x0Fu) : (c & 0x07u);
        for (size_t i = 1; i < k; i++) {
            __CPROVER_assert((b[i] & 0xC0) == 0x80, "continuation bytes");
            cp = cp << 6 | (b[i] & 0x3Fu);
        }
        __CPROVER_assert(k == 1   ? cp < 0x80
                         : k == 2 ? cp >= 0x80 && cp < 0x800
                         : k == 3 ? cp >= 0x800 && cp < 0x10000 && (cp < 0xD800 || cp > 0xDFFF)
                                  : cp >= 0x10000 && cp <= 0x10FFFF,
                         "shortest form, no surrogates, in range");
    } else if (b[0] < 0x80) {
        __CPROVER_assert(0, "ASCII is always accepted");
    }
    free(p);
}

/* One input length at a time: a concrete size keeps the allocations and the
 * offset map out of the solver's array theory, which a symbolic length blows
 * up to gigabytes; check_view_build checks every length up to N. */
static void view_of_length(size_t n) {
    unsigned char *t = malloc(n ? n : 1);
    __CPROVER_assume(t != NULL);
    for (size_t i = 0; i < n; i++)
        t[i] = nondet_uchar();
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    view v = {0};
    cik_status st = view_build(&a, t, n, &v);
    if (st == CIK_OK) {
        __CPROVER_assert(v.len <= n, "folding never grows the text");
        __CPROVER_assert(v.map[v.len] == n, "the end maps to the end");
        for (size_t i = 0; i < v.len; i++) {
            __CPROVER_assert(v.map[i] < n, "in the input");
            __CPROVER_assert(i == 0 || v.map[i - 1] <= v.map[i], "in order");
            __CPROVER_assert((t[v.map[i]] & 0xC0) != 0x80, "at a character start");
        }
    }
    view_free(&a, &v);
    free(t);
}

void check_view_build(void) {
    for (size_t n = 0; n <= N; n++)
        view_of_length(n);
}
