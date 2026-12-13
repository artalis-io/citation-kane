/* CBMC: quote normalisation and matching (src/check/check.c). Run by
 * tools/formal.py with --function per check (formal/quote/checks.json).
 *
 * check_quote_normalise: Quote normalisation (src/check/check.c) on every valid UTF-8 quote of up
 * to 3 bytes ("…", "...", any 3-byte character): reads and writes in bounds, never grows the quote,
 * the parts lie in order inside the output with no empty one, the part count stays within the n/3 +
 * 2 that cik_check allocates, and locate maps every output offset back into the input.
 *
 * check_kmp: The quote matcher (src/check/check.c find_parts) on arbitrary byte buffers
 * standing for a normalised quote of up to 3 bytes in one or two parts and a
 * text of up to 5: every access in bounds; a single part is found exactly
 * when a naive search finds it; two parts are found exactly when they occur
 * in order without overlap; a mismatch lies inside both buffers. */
#include "../common.h"
#include "../../src/core/foundation.c"
#include "../../src/scan/abbrev.c"
#include "../../src/check/check.c"

#define NQ 3

static void normalise_of_length(size_t n) {
    unsigned char *s = malloc(n ? n : 1), *q = malloc(n ? n : 1);
    part *parts = malloc((n / 3 + 2) * sizeof *parts);
    __CPROVER_assume(s && q && parts);
    for (size_t i = 0; i < n; i++)
        s[i] = nondet_uchar();
    __CPROVER_assume(utf8_ok(s, n));
    norm z = {0};
    z.out = q;
    z.want = SIZE_MAX;
    z.at = SIZE_MAX;
    z.quote = 1;
    z.parts = parts;
    normalise(&z, s, n);
    __CPROVER_assert(z.n <= n && z.nparts <= n / 3 + 2, "no growth; parts fit");
    for (size_t p = 0; p < z.nparts; p++) {
        __CPROVER_assert(parts[p].start < parts[p].end && parts[p].end <= z.n, "a part");
        __CPROVER_assert(p == 0 || parts[p - 1].end <= parts[p].start, "in order");
    }
    size_t pos = nondet_size_t();
    __CPROVER_assume(pos <= z.n);
    __CPROVER_assert(locate(s, n, 1, pos) <= n, "located in the input");
    free(s);
    free(q);
    free(parts);
}

void check_quote_normalise(void) {
    for (size_t n = 0; n <= NQ; n++)
        normalise_of_length(n);
}

#define QN 3
#define TN 5

static int occurs(const unsigned char *t, size_t tn, size_t from, const unsigned char *p, size_t m,
                  size_t *end) {
    for (size_t i = from; i + m <= tn; i++)
        if (memcmp(t + i, p, m) == 0) {
            *end = i + m;
            return 1;
        }
    return 0;
}

static void match_of_lengths(size_t qn, size_t tn, int split) {
    unsigned char *q = malloc(qn), *t = malloc(tn ? tn : 1);
    size_t *fail = malloc(qn * sizeof *fail);
    __CPROVER_assume(q && t && fail);
    for (size_t i = 0; i < qn; i++)
        q[i] = nondet_uchar();
    for (size_t i = 0; i < tn; i++)
        t[i] = nondet_uchar();
    part parts[2];
    size_t np = 1;
    parts[0] = (part){0, qn};
    if (split) { /* "a…bc": two parts */
        size_t cut = nondet_size_t();
        __CPROVER_assume(cut >= 1 && cut < qn);
        parts[0] = (part){0, cut};
        parts[1] = (part){cut, qn};
        np = 2;
    }
    size_t qpos = 0, tpos = 0;
    int found = find_parts(q, parts, np, t, tn, fail, &qpos, &tpos);
    size_t end = 0;
    int want = occurs(t, tn, 0, q, parts[0].end, &end);
    if (np == 2)
        want = want && occurs(t, tn, end, q + parts[1].start, parts[1].end - parts[1].start, &end);
    __CPROVER_assert(found == want, "agrees with a naive leftmost search");
    if (!found)
        __CPROVER_assert(qpos <= qn && tpos <= tn, "mismatch inside both");
    free(q);
    free(t);
    free(fail);
}

void check_kmp(void) {
    for (size_t qn = 1; qn <= QN; qn++)
        for (size_t tn = 0; tn <= TN; tn++) {
            match_of_lengths(qn, tn, 0);
            if (qn >= 2)
                match_of_lengths(qn, tn, 1);
        }
}
