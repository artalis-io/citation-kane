/* Exports the layout-equivalent occurrence matcher (src/apply/apply.c: cik_ap_occ,
 * cik_ap_occ_ok, cik_ap_occ_starts, cik_ap_unwrap) for formal/match/Match.lean.
 *
 *   driver           MatchData.lean: the real C on small texts, as Lean rows; MatchDefs.lean's
 *                    `check` runs the model's `matchE` on each and must agree (`decide`)
 *   driver random N  N random cases as number lines, for MatchRun.lean
 *
 * A row: E (soft-wrap evidence offsets), the old words, the text and the every-occurrence flag,
 * each list length-prefixed; then the C's report: the byte-exact count, the numbers of
 * byte-exact and of layout-equivalent positions, the latter positions, whether two of them
 * overlap, the decision, and the spans the operation replaces as original offsets (start, end).
 * The C runs as the engine would on the text cik_ap_unwrap leaves (the engine itself passes no
 * evidence, so its text is the original and its map the identity).
 *
 * The tables:
 *   ruleRows   every text of 0-4 characters over {a, b, space, line break, hyphen} against five
 *              old words, single-occurrence (rule 1, multiplicity, hyphens);
 *   flankRows  every pair of characters from a set of 22 (letters, digits, accented letters,
 *              punctuation, brackets, §, quotes, hyphen, dashes, slash, soft hyphen, space, line
 *              break) around a line break and around a space, with an extra letter on either
 *              side, against the words with a space (the flank rule; window edges);
 *   softRows   texts with line-end hyphens against joined, hyphenated and spaced old words,
 *              under every evidence subset of their hyphen offsets and one wrong offset (rule 2,
 *              coordinates);
 *   multRows   every text of 0-5 characters over {a, space, line break} against four old words,
 *              single- and every-occurrence (multiplicity, ambiguity, overlap, legacy). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../src/apply/apply.h"

static int first = 1;
static FILE *out;
static char buf[1 << 14];
static size_t bn;

static void put(size_t v) {
    int k = snprintf(buf + bn, sizeof buf - bn, " %zu", v);
    if (k < 0 || (size_t)k >= sizeof buf - bn)
        exit(2);
    bn += (size_t)k;
}

static void list(const size_t *v, size_t n) {
    put(n);
    for (size_t i = 0; i < n; i++)
        put(v[i]);
}

static void blist(const char *v, size_t n) {
    put(n);
    for (size_t i = 0; i < n; i++)
        put((unsigned char)v[i]);
}

/* One case: the inputs and the C's report, as a Lean string (lean) or a number line. */
static void row(const size_t *ev, size_t nev, const char *old, size_t on, const char *t, size_t n,
                int all, int lean) {
    char u[64];
    size_t map[64], q[64], st[64];
    if (n > 64 || on == 0)
        return;
    size_t un = cik_ap_unwrap(t, n, ev, nev, u, map);
    ap_occ r;
    cik_ap_occ(u, un, old, on, &r);
    size_t nq = cik_ap_occ_starts(u, un, old, on, true, q, 64);
    bool layout = cik_ap_occ_layout(&r);
    size_t ns = cik_ap_occ_starts(u, un, old, on, layout, st, 64);
    bool ok = cik_ap_occ_ok(&r, all != 0);
    if (nq > 64 || ns > 64)
        exit(2);
    bn = 0;
    list(ev, nev);
    blist(old, on);
    blist(t, n);
    put((size_t)all);
    put(r.ex);
    put(r.ex_pos);
    put(r.eq_pos);
    list(q, nq);
    put(r.overlap ? 1 : 0);
    put(ok ? 1 : 0);
    put(2 * ns);
    for (size_t k = 0; k < ns; k++) {
        put(map[st[k]]);
        put(map[st[k] + on - 1] + 1);
    }
    if (!lean) {
        fprintf(out, "%s\n", buf + 1);
        return;
    }
    fprintf(out, "%s\n  \"%s\"", first ? "" : ",", buf + 1);
    first = 0;
}

static void lean_row(const size_t *ev, size_t nev, const char *old, size_t on, const char *t,
                     size_t n, int all) {
    row(ev, nev, old, on, t, n, all, 1);
}

static void begin(const char *name) {
    fprintf(out, "\ndef %s : List String := [", name);
    first = 1;
}

static void end_rows(void) {
    fprintf(out, "]\n");
}

/* ---- the tables --------------------------------------------------------------------------- */

static size_t spell(const char *const *alpha, size_t na, size_t len, size_t code, char *buf) {
    size_t n = 0;
    for (size_t i = 0; i < len; i++) {
        const char *c = alpha[code % na];
        code /= na;
        size_t cl = strlen(c);
        memcpy(buf + n, c, cl);
        n += cl;
    }
    return n;
}

static void rule_rows(void) {
    static const char *const al[] = {"a", "b", " ", "\n", "-"};
    static const char *const olds[] = {"a b", "a-b", "a- b", " b", "ab"};
    begin("ruleRows");
    char t[64];
    for (size_t len = 0; len <= 4; len++) {
        size_t lim = 1;
        for (size_t i = 0; i < len; i++)
            lim *= 5;
        for (size_t c = 0; c < lim; c++) {
            size_t n = spell(al, 5, len, c, t);
            for (size_t k = 0; k < sizeof olds / sizeof *olds; k++)
                lean_row(NULL, 0, olds[k], strlen(olds[k]), t, n, 0);
        }
    }
    end_rows();
}

static void flank_rows(void) {
    static const char *const cs[] = {"a",
                                     "Z",
                                     "7",
                                     "\xC3\xA9",
                                     "\xC5\x91",
                                     ".",
                                     ",",
                                     ")",
                                     "(",
                                     "%",
                                     "\xC2\xA7",
                                     "\xE2\x80\x9D",
                                     "\xE2\x80\x9E",
                                     "-",
                                     "\xE2\x80\x93",
                                     "\xE2\x80\x94",
                                     "/",
                                     "\xC2\xAD",
                                     " ",
                                     "\n",
                                     "\xE2\x80\x99",
                                     "\xE2\x80\x9C"};
    size_t nc = sizeof cs / sizeof *cs;
    begin("flankRows");
    char t[64], o[64];
    for (size_t i = 0; i < nc; i++)
        for (size_t j = 0; j < nc; j++)
            for (int ctx = 0; ctx < 3; ctx++) {
                const char *pre = ctx == 1 ? "x" : "", *post = ctx == 2 ? "y" : "";
                int tn = snprintf(t, sizeof t, "%s%s\n%s%s", pre, cs[i], cs[j], post);
                int on = snprintf(o, sizeof o, "%s %s", cs[i], cs[j]);
                lean_row(NULL, 0, o, (size_t)on, t, (size_t)tn, 0);
                if (ctx == 0) { /* the reverse: a space in the text, a line break in the words */
                    tn = snprintf(t, sizeof t, "%s %s", cs[i], cs[j]);
                    on = snprintf(o, sizeof o, "%s\n%s", cs[i], cs[j]);
                    lean_row(NULL, 0, o, (size_t)on, t, (size_t)tn, 0);
                }
            }
    /* window edges: old words that start or end inside a character, or at a break */
    static const char *const edge[][2] = {{"\x93\nb", "\xE2\x80\x93\nb"},
                                          {"a\n", "a\nb"},
                                          {"\nb", "a\nb"},
                                          {"a ", "a\nb"},
                                          {" b", "a\nb"},
                                          {"\xA9 b", "\xC3\xA9\nb"},
                                          {"a \xC3", "a\n\xC3\xA9"}};
    for (size_t k = 0; k < sizeof edge / sizeof *edge; k++)
        lean_row(NULL, 0, edge[k][0], strlen(edge[k][0]), edge[k][1], strlen(edge[k][1]), 0);
    end_rows();
}

static void soft_rows(void) {
    static const char *const texts[] = {
        "ab-\ncd", "ab-\ncd ab-\ncd", "a-\nb",   "1-\n2",  "a-\n1",
        "a-\nB",   "x a-\nb",         "a-\n\nb", "a -\nb", "\xC3\xA9-\n\xC3\xA1",
        "a-b-\nc", "a-\nb-\nc"};
    static const char *const olds[] = {"abcd",
                                       "ab-cd",
                                       "ab cd",
                                       "ab",
                                       "cd",
                                       "ab",
                                       "a-b",
                                       "a b",
                                       "12",
                                       "1-2",
                                       "a1",
                                       "aB",
                                       "a",
                                       "b",
                                       "abc",
                                       "a-bc",
                                       "\xC3\xA9\xC3\xA1",
                                       "bc",
                                       "abcd abcd",
                                       "ab-\ncd"};
    begin("softRows");
    for (size_t k = 0; k < sizeof texts / sizeof *texts; k++) {
        const char *t = texts[k];
        size_t n = strlen(t), hy[8], nh = 0;
        for (size_t i = 0; i < n && nh < 7; i++)
            if (t[i] == '-')
                hy[nh++] = i;
        hy[nh++] = 0; /* an offset that is no hyphen */
        for (unsigned m = 0; m < 1u << nh; m++) {
            size_t ev[8], ne = 0;
            for (size_t b = 0; b < nh; b++)
                if (m >> b & 1)
                    ev[ne++] = hy[b];
            for (size_t j = 0; j < sizeof olds / sizeof *olds; j++)
                lean_row(ev, ne, olds[j], strlen(olds[j]), t, n, 0);
        }
    }
    end_rows();
}

static void mult_rows(void) {
    static const char *const al[] = {"a", " ", "\n"};
    static const char *const olds[] = {"a a", "a a a", "aa", "a"};
    begin("multRows");
    char t[64];
    for (size_t len = 0; len <= 5; len++) {
        size_t lim = 1;
        for (size_t i = 0; i < len; i++)
            lim *= 3;
        for (size_t c = 0; c < lim; c++) {
            size_t n = spell(al, 3, len, c, t);
            for (size_t k = 0; k < sizeof olds / sizeof *olds; k++)
                for (int all = 0; all <= 1; all++)
                    lean_row(NULL, 0, olds[k], strlen(olds[k]), t, n, all);
        }
    }
    end_rows();
}

/* ---- random cases -------------------------------------------------------------------------- */

static unsigned long long seed = 0x9E3779B97F4A7C15ull;

static unsigned rnd(unsigned n) {
    seed ^= seed << 13;
    seed ^= seed >> 7;
    seed ^= seed << 17;
    return (unsigned)(seed % n);
}

static void random_cases(unsigned count) {
    static const char *const cs[] = {"a",        "b", "c",  "a",        "b",
                                     "1",        " ", "\n", "\n",       "-",
                                     ".",        ",", "(",  "\xC3\xA9", "\xE2\x80\x93",
                                     "\xC2\xA7", "/"};
    size_t nc = sizeof cs / sizeof *cs;
    char t[64], o[64];
    for (unsigned c = 0; c < count; c++) {
        size_t n = 0, on = 0, tl = rnd(14), ol = 1 + rnd(5);
        for (size_t i = 0; i < tl; i++) {
            const char *x = cs[rnd((unsigned)nc)];
            memcpy(t + n, x, strlen(x));
            n += strlen(x);
        }
        if (rnd(2) && n >= 2) { /* old words cut from the text, a line break made a space */
            size_t b = rnd((unsigned)n), e = b + 1 + rnd((unsigned)(n - b));
            on = e - b;
            memcpy(o, t + b, on);
            for (size_t i = 0; i < on; i++)
                if (o[i] == '\n' && rnd(2))
                    o[i] = ' ';
        } else
            for (size_t i = 0; i < ol; i++) {
                const char *x = cs[rnd((unsigned)nc)];
                memcpy(o + on, x, strlen(x));
                on += strlen(x);
            }
        size_t ev[4], ne = 0;
        for (size_t i = 0; i < n && ne < 4; i++)
            if (t[i] == '-' && rnd(2))
                ev[ne++] = i;
        row(ev, ne, o, on, t, n, (int)rnd(2), 0);
    }
}

int main(int argc, char **argv) {
    out = stdout;
    if (argc == 3 && !strcmp(argv[1], "random")) {
        random_cases((unsigned)strtoul(argv[2], NULL, 10));
        return 0;
    }
    printf("-- Generated by formal/match/driver.c from src/apply/apply.c. Do not edit.\n"
           "import MatchDefs\nset_option maxHeartbeats 0\nnamespace CikMatch\n");
    rule_rows();
    flank_rows();
    soft_rows();
    mult_rows();
    printf("\nend CikMatch\n");
    return 0;
}
