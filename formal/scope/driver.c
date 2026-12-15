/* Exports the scope check (src/verify/scope.c) for formal/scope/Scope.lean.
 *
 *   driver           ScopeData.lean: the real C over a bounded domain, as Lean rows
 *                    (the C's result, the target, the paths); ScopeDefs.lean's `scope`
 *                    must agree on every row (`decide`)
 *   driver random N  N random cases as number lines, for ScopeRun.lean (the executable
 *                    differential)
 *
 * The domain: sections 1-2 (level 0), paragraphs (1)-(2) (level 1), points a)-b) (level
 * 2), subpoints aa)-ab) (level 3, random cases only); a step is one label or the range
 * of both; labels map to their order keys 1, 2. A row: result, the target (per level:
 * present, kind, key), the number of paths, then per path: exact, title, steps, and per
 * step: level, kind, lo, hi. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../src/addr/addr.c"
#include "../../src/verify/scope.c"

static const char *const lab[4][3] = {
    {"", "1", "2"}, {"", "(1)", "(2)"}, {"", "a)", "b)"}, {"", "aa)", "ab)"}};
static const uint8_t kind_of[4] = {CA_SECTION, CA_PARAGRAPH, CA_POINT, CA_POINT};

static vf_step step(unsigned level, unsigned lo, unsigned hi) {
    vf_step s;
    memset(&s, 0, sizeof s);
    s.level = (uint8_t)level;
    s.kind = kind_of[level];
    snprintf(s.lo, sizeof s.lo, "%s", lab[level][lo]);
    if (hi != lo)
        snprintf(s.hi, sizeof s.hi, "%s", lab[level][hi]);
    return s;
}

/* a target: key per level, 0 for absent */
static vf_levels target(const unsigned key[4]) {
    vf_levels t;
    memset(&t, 0, sizeof t);
    for (unsigned l = 0; l < 4; l++)
        if (key[l]) {
            t.has[l] = true;
            t.kind[l] = kind_of[l];
            t.label[l] = lab[l][key[l]];
        }
    return t;
}

static char sep = ' ';
static int at_start = 1;

static void N(unsigned long v) {
    if (at_start)
        printf("%lu", v);
    else
        printf("%c%lu", sep, v);
    at_start = 0;
}

static unsigned lkey(unsigned level, const char *l) {
    for (unsigned k = 1; k < 3; k++)
        if (!strcmp(lab[level][k], l))
            return k;
    return 0;
}

static void num_case(const vf_path *p, size_t n, const bool *exact, const unsigned key[4]) {
    vf_levels t = target(key);
    at_start = 1;
    N(cik_vf_scope(p, n, exact, &t));
    for (unsigned l = 0; l < 4; l++) {
        N(key[l] ? 1 : 0);
        N(key[l] ? kind_of[l] : 0);
        N(key[l]);
    }
    N(n);
    for (size_t k = 0; k < n; k++) {
        N(exact[k]);
        N(p[k].title);
        N(p[k].n);
        for (unsigned z = 0; z < p[k].n; z++) {
            const vf_step *s = &p[k].s[z];
            unsigned lo = lkey(s->level, s->lo), hi = s->hi[0] ? lkey(s->level, s->hi) : lo;
            N(s->level);
            N(s->kind);
            N(lo);
            N(hi);
        }
    }
}

/* ---- the table domain: levels 0-2 -------------------------------------------------------- */

/* path number i of 63: a nonempty subset of levels {0,1,2} (7), one of three values per
 * level (1, 2, the range 1-2) */
static size_t npaths;
static vf_path paths[64];

static void make_paths(void) {
    for (unsigned mask = 1; mask < 8; mask++) {
        unsigned lv[3], nl = 0;
        for (unsigned l = 0; l < 3; l++)
            if (mask & (1u << l))
                lv[nl++] = l;
        unsigned combos = 1;
        for (unsigned k = 0; k < nl; k++)
            combos *= 3;
        for (unsigned c = 0; c < combos; c++) {
            vf_path p;
            memset(&p, 0, sizeof p);
            unsigned v = c;
            for (unsigned k = 0; k < nl; k++, v /= 3) {
                unsigned w = v % 3;
                p.s[p.n++] = w == 2 ? step(lv[k], 1, 2) : step(lv[k], w + 1, w + 1);
            }
            paths[npaths++] = p;
        }
    }
}

/* the 18 targets with a section: section 1-2, paragraph none/(1)/(2), point none/a)/b) */
static void target_of(unsigned i, unsigned key[4]) {
    key[0] = 1 + i % 2;
    key[1] = (i / 2) % 3;
    key[2] = (i / 6) % 3;
    key[3] = 0;
}

static void rows(const char *name, int mode) {
    printf("def %s : List (List Nat) := [\n", name);
    int first = 1;
    sep = ',';
    for (size_t a = 0; a < npaths; a++) {
        if (mode == 1 && paths[a].n > 2)
            continue; /* inexact rows: paths of up to two steps */
        size_t bmax = mode == 2 ? npaths : 1;
        for (size_t b = 0; b < bmax; b++) {
            if (mode == 2 && (a * 7 + b * 13) % 167 != 0)
                continue; /* a spread of path pairs */
            for (unsigned i = 0; i < 18; i++) {
                if (mode == 3 && i % 3)
                    continue;
                unsigned key[4];
                target_of(i, key);
                vf_path p[2] = {paths[a], mode == 2 ? paths[b] : paths[a]};
                bool ex[2] = {mode != 1, mode == 2 ? (a + b) % 2 == 0 : true};
                if (mode == 3)
                    p[0].title = true;
                printf("%s  [", first ? "" : ",\n");
                first = 0;
                num_case(p, mode == 2 ? 2 : 1, ex, key);
                printf("]");
            }
        }
    }
    printf("\n]\n\n");
}

static void table(void) {
    make_paths();
    printf("-- Generated by formal/scope/driver.c from src/verify/scope.c. Do not edit.\n"
           "import ScopeDefs\nset_option maxHeartbeats 0\nnamespace CikScope\n\n");
    rows("exactRows", 0);
    rows("inexactRows", 1);
    rows("pairRows", 2);
    rows("titleRows", 3);
    printf("end CikScope\n");
}

/* ---- random cases, levels 0-3 ------------------------------------------------------------ */

static unsigned long long rng = 88172645463325252ull;

static unsigned rnd(unsigned n) {
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return (unsigned)(rng % n);
}

static vf_path random_path(void) {
    vf_path p;
    memset(&p, 0, sizeof p);
    for (unsigned l = 0; l < 4; l++)
        if (rnd(2)) {
            unsigned w = rnd(3);
            p.s[p.n++] = w == 2 ? step(l, 1, 2) : step(l, w + 1, w + 1);
        }
    if (rnd(4) == 0 && p.n > 1) { /* an out-of-order step: the C keeps the last per level */
        vf_step t = p.s[0];
        p.s[0] = p.s[p.n - 1];
        p.s[p.n - 1] = t;
    }
    p.title = rnd(10) == 0;
    return p;
}

static void random_cases(unsigned n) {
    sep = ' ';
    for (unsigned i = 0; i < n; i++) {
        vf_path p[3];
        bool ex[3];
        size_t np = rnd(4); /* 0-3 paths */
        for (size_t k = 0; k < np; k++) {
            p[k] = random_path();
            ex[k] = rnd(3) != 0;
        }
        unsigned key[4];
        for (unsigned l = 0; l < 4; l++)
            key[l] = rnd(3);
        num_case(p, np, ex, key);
        printf("\n");
    }
}

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "random")) {
        random_cases((unsigned)atoi(argv[2]));
        return 0;
    }
    table();
    return 0;
}
