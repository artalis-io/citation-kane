/* Exports issue segmentation (src/ingest/ingest.c, src/ingest/view.c) for
 * formal/ingest/Ingest.lean.
 *
 *   driver           IngestData.lean: the real C over a bounded domain, as Lean rows; every
 *                    row must satisfy IngestDefs.lean's `checkRow` (`decide`)
 *   driver random N  N random cases as number lines, for IngestRun.lean (the executable
 *                    differential)
 *
 * A row (all numbers):
 *   0 y whole start stop nt t[nt] rc [nv v[nv] nseg (vstart vlen istart ilen kind)[nseg]
 *       nrm (istart ilen reason)[nrm] garbled hs [srcBegin[nv+1] srcEnd[nv+1]]]
 *       a view (cik_ing_view_make): the issue's text as code points (the C reads their
 *       UTF-8), the region, the year (y: 2011), whole; rc 0 with the view, its map, its
 *       garbled count and (hs 1) cik_ing_view_source at every offset, or rc 1 when the
 *       C fails (the table gives the source map for its one-line texts, the random cases
 *       always);
 *       Lean requires the C's view to be IngestDefs.view's, to meet `wf`, and the source
 *       map to be srcBegin/srcEnd
 *   1 d ROW0 ROW0
 *       isolation: the first view is of P ++ C ++ S, the second of C alone, the same
 *       region shifted by d = |P| bytes; P and C end at a page (a form feed) or are empty.
 *       Lean requires both rows to hold and the first view to be the second shifted
 *   2 nt t[nt] rc nreg (start stop class evidence why key)[nreg]
 *       a partition (cik_ing_partition_build): Lean requires rc 0 and `partWf`
 *   3 n ns starts[ns] rc nreg (...)[nreg]
 *       the same with the text's length and line starts in place of the text (the table,
 *       whose issues are long; the random cases give the text)
 *
 * The texts are built from a line alphabet chosen to reach every rule: empty lines, text,
 * footnotes, page numbers, running headers, control characters (garbled pages), font
 * substitutes, no-break spaces, tabs; terminated by LF, CR, CRLF or a form feed. Partitions
 * are of synthetic issues in the gazette's layout (test/test_ingest.c's alphabet). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../src/ingest/ingest.h"

static cik_context *ctx;

/* ---- numbers ---------------------------------------------------------------------------------
 */

static char sep = ' ';
static int at_start = 1;

static void N(unsigned long v) {
    if (at_start)
        printf("%lu", v);
    else
        printf("%c%lu", sep, v);
    at_start = 0;
}

static unsigned long long rng = 88172645463325252ull;

static unsigned rnd(unsigned n) {
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return (unsigned)(rng % n);
}

/* ---- texts as code points ------------------------------------------------------------------ */

#define TMAX 4096

typedef struct {
    unsigned cp[TMAX];
    size_t n;
} text;

static void add(text *t, const unsigned *cps, size_t k) {
    for (size_t i = 0; i < k && t->n < TMAX; i++)
        t->cp[t->n++] = cps[i];
}

static size_t utf8(const text *t, char *out) {
    size_t m = 0;
    for (size_t i = 0; i < t->n; i++) {
        unsigned c = t->cp[i];
        if (c < 0x80)
            out[m++] = (char)c;
        else if (c < 0x800) {
            out[m++] = (char)(0xC0 | (c >> 6));
            out[m++] = (char)(0x80 | (c & 0x3F));
        } else if (c < 0x10000) {
            out[m++] = (char)(0xE0 | (c >> 12));
            out[m++] = (char)(0x80 | ((c >> 6) & 0x3F));
            out[m++] = (char)(0x80 | (c & 0x3F));
        } else {
            out[m++] = (char)(0xF0 | (c >> 18));
            out[m++] = (char)(0x80 | ((c >> 12) & 0x3F));
            out[m++] = (char)(0x80 | ((c >> 6) & 0x3F));
            out[m++] = (char)(0x80 | (c & 0x3F));
        }
    }
    return m;
}

/* The line alphabet of the view cases. */
static const unsigned L_EMPTY[] = {0}, L_A[] = {'a'}, L_SP[] = {' '}, L_FOOT[] = {'*', 'a'},
                      L_NUM[] = {'1', '2'}, L_HDR[] = {'K', 0xD6, 'Z', 'L', 0xD6, 'N', 'Y', 0x2022},
                      L_HDR2[] = {'1', ' ',  'K', ' ', 0xD6, ' ',   'Z',
                                  'L', 0xD6, 'N', 'Y', ' ',  0x2022},
                      L_CTRL[] = {1, 2, 3}, L_FONT[] = {0xF5, ' ', 'a'},
                      L_NBSP[] = {'a', 0xA0, 'b'}, L_2011[] = {0x118, 0x165, 0x14B},
                      L_X1[] = {'x', '1'}, L_TAB[] = {'\t', 'a'},
                      L_UP[] = {0xD5, 0xDB, 0xFB, 0x126, 0x10348};

static const struct {
    const unsigned *cp;
    size_t n;
} ALPHA[] = {{L_EMPTY, 0}, {L_A, 1},     {L_SP, 1},   {L_FOOT, 2}, {L_NUM, 2},
             {L_HDR, 8},   {L_HDR2, 13}, {L_CTRL, 3}, {L_FONT, 3}, {L_NBSP, 3},
             {L_2011, 3},  {L_X1, 2},    {L_TAB, 2},  {L_UP, 5}};

#define NALPHA (sizeof ALPHA / sizeof ALPHA[0])

/* terminators: 0 LF, 1 CR, 2 CRLF, 3 form feed, 4 none */
static void term(text *t, unsigned k) {
    static const unsigned lf[] = {'\n'}, cr[] = {'\r'}, crlf[] = {'\r', '\n'}, ff[] = {'\f'};
    if (k == 0)
        add(t, lf, 1);
    else if (k == 1)
        add(t, cr, 1);
    else if (k == 2)
        add(t, crlf, 2);
    else if (k == 3)
        add(t, ff, 1);
}

/* the byte offsets where lines start, as the view reads them, and the length */
static size_t starts(const char *b, size_t n, size_t *out) {
    size_t k = 0;
    out[k++] = 0;
    for (size_t i = 0; i < n; i++) {
        if (b[i] == '\r' && i + 1 < n && b[i + 1] == '\n') {
            out[k++] = i + 2;
            i++;
        } else if (b[i] == '\n' || b[i] == '\r' || b[i] == '\f')
            out[k++] = i + 1;
    }
    return k;
}

/* ---- a view row -------------------------------------------------------------------------- */

static void num_text(const text *t) {
    N(t->n);
    for (size_t i = 0; i < t->n; i++)
        N(t->cp[i]);
}

/* the view of [start, stop): its row (without a leading kind); src: with the source map */
static int src = 1;

static void view_row(const text *t, size_t start, size_t stop, int y, int whole) {
    static char b[4 * TMAX];
    size_t n = utf8(t, b);
    cik_ing_view *v = NULL;
    cik_status st =
        cik_ing_view_make(ctx, b, n, start, stop, y ? 2011 : 2014, whole ? ING_VIEW_WHOLE : 0, &v);
    N((unsigned long)y);
    N((unsigned long)whole);
    N(start);
    N(stop);
    num_text(t);
    if (st != CIK_OK) {
        N(1);
        return;
    }
    N(0);
    N(v->length);
    for (size_t i = 0; i < v->length; i++)
        N((unsigned char)v->text[i]);
    N(v->nseg);
    for (size_t i = 0; i < v->nseg; i++) {
        N(v->seg[i].vstart);
        N(v->seg[i].vlen);
        N(v->seg[i].istart);
        N(v->seg[i].ilen);
        N(v->seg[i].kind);
    }
    N(v->nrm);
    for (size_t i = 0; i < v->nrm; i++) {
        N(v->rm[i].istart);
        N(v->rm[i].ilen);
        N(v->rm[i].reason);
    }
    N(v->garbled);
    N((unsigned long)src);
    for (size_t o = 0; src && o <= v->length; o++)
        N(cik_ing_view_source(v, o, 0));
    for (size_t o = 0; src && o <= v->length; o++)
        N(cik_ing_view_source(v, o, 1));
    cik_ing_view_free(v);
}

/* a random text of up to `lines` lines; ff: end it with a form feed */
static void random_text(text *t, unsigned lines, int ff) {
    unsigned k = rnd(lines + 1);
    for (unsigned i = 0; i < k; i++) {
        unsigned a = rnd(10) < 3 ? 0 : rnd(NALPHA);
        add(t, ALPHA[a].cp, ALPHA[a].n);
        unsigned r = rnd(20);
        unsigned tk = r < 10 ? 0 : r < 12 ? 1 : r < 14 ? 2 : r < 18 ? 3 : 4;
        if (i + 1 < k && tk == 4)
            tk = 0;
        term(t, tk);
    }
    if (ff)
        term(t, 3);
}

/* a region of t: line starts, now and then a byte inside a line (the C refuses it) */
static void region_of(const text *t, size_t *start, size_t *stop) {
    static char b[4 * TMAX];
    static size_t st[TMAX + 1];
    size_t n = utf8(t, b);
    size_t k = starts(b, n, st);
    st[k++] = n;
    size_t i = rnd((unsigned)k), j = rnd((unsigned)k);
    if (i > j) {
        size_t x = i;
        i = j;
        j = x;
    }
    *start = st[i];
    *stop = st[j];
    if (rnd(25) == 0 && n)
        *stop = rnd((unsigned)n + 1);
}

static void random_view(void) {
    text t = {.n = 0};
    random_text(&t, 12, 0);
    size_t s, e;
    int whole = rnd(8) == 0;
    if (whole && rnd(2)) {
        static char b[4 * TMAX];
        s = 0;
        e = utf8(&t, b);
    } else
        region_of(&t, &s, &e);
    N(0);
    view_row(&t, s, e, (int)rnd(2), whole);
}

/* isolation: P ++ C ++ S against C alone */
static void random_pair(void) {
    text p = {.n = 0}, c = {.n = 0}, s = {.n = 0}, all = {.n = 0};
    random_text(&p, 6, rnd(4) != 0);
    if (p.n && p.cp[p.n - 1] != '\f')
        term(&p, 3);
    random_text(&c, 8, 1);
    random_text(&s, 6, 0);
    add(&all, p.cp, p.n);
    add(&all, c.cp, c.n);
    add(&all, s.cp, s.n);
    static char b[4 * TMAX];
    size_t d = utf8(&p, b), cs, ce;
    region_of(&c, &cs, &ce);
    {
        /* a region at line starts only */
        static size_t st[TMAX + 1];
        size_t n = utf8(&c, b), k = starts(b, n, st);
        st[k++] = n;
        size_t i = rnd((unsigned)k), j = rnd((unsigned)k);
        cs = st[i < j ? i : j];
        ce = st[i < j ? j : i];
    }
    int y = (int)rnd(2);
    N(1);
    N(d);
    view_row(&all, cs + d, ce + d, y, 0);
    view_row(&c, cs, ce, y, 0);
}

/* ---- partitions ----------------------------------------------------------------------------- */

static const char *const PLINES[] = {
    "Tartalomjegyzék\n",
    "III. Kormányrendeletek\n",
    "\f",
    "4252\n",
    "M A G YA R K Ö Z L Ö N Y • 2014. évi 41. szám 4253\n",
    "87/2014. (III. 20.) Korm. rendelet A próba egyes kérdéseiről 4252\n",
    "A Kormány 87/2014. (III. 20.) Korm. rendelete\n",
    "2014. évi XVIII. törvény\n",
    "a próba egyes kérdéseiről\n",
    "1. § Szöveg.\n",
    "\t\t Próba Péter s. k.,\n",
    "A Magyar Közlönyt a Próbaminisztérium szerkeszti.\n",
    "Felelős kiadó: Próba.\n",
    "1. melléklet a 87/2014. (III. 20.) Korm. rendelethez\n",
    "2014. március 20., csütörtök\n",
    "õû Ę ŋ Ħ ť \xc2\xa0x\n",
    "\n",
    "A Kormány 87/2014 (III. 20) Korm. rendelet\n",
    "Az emberi erőforrások\n",
    "minisztere 20/2014. (III. 20.) EMMI rendelete\n",
    "Köf.5045/2013/6. számú határozat A Kúria határozata 4255\n",
    "A Kormány 88/2014. (III. 20.) Korm. rendelete\r\n",
    "88/2014. (III. 20.) Korm. rendelet A próba egyes kérdéseiről 4253\r"};
#define NPLINES (sizeof PLINES / sizeof PLINES[0])

/* decodes UTF-8 into code points */
static void add_utf8(text *t, const char *s) {
    const unsigned char *p = (const unsigned char *)s;
    while (*p && t->n < TMAX) {
        unsigned c;
        if (*p < 0x80)
            c = *p++;
        else if (*p < 0xE0) {
            c = ((unsigned)(p[0] & 0x1F) << 6) | (p[1] & 0x3F);
            p += 2;
        } else if (*p < 0xF0) {
            c = ((unsigned)(p[0] & 0x0F) << 12) | ((unsigned)(p[1] & 0x3F) << 6) | (p[2] & 0x3F);
            p += 3;
        } else {
            c = ((unsigned)(p[0] & 0x07) << 18) | ((unsigned)(p[1] & 0x3F) << 12) |
                ((unsigned)(p[2] & 0x3F) << 6) | (p[3] & 0x3F);
            p += 4;
        }
        t->cp[t->n++] = c;
    }
}

/* an issue in the gazette's layout: masthead, contents, a part, instruments on their pages
 * with signature and numbering, the imprint; `drop` leaves out instrument k's entry (its
 * heading then has none), `nohead` its heading (its entry then has none) */
static void issue(text *t, unsigned ninst, unsigned drop, unsigned nohead) {
    static const char *const ENTRY[] = {"87/2014. (III. 20.) Korm. rendelet",
                                        "88/2014. (III. 20.) Korm. rendelet",
                                        "20/2014. (III. 20.) EMMI rendelet"};
    static const char *const HEAD[] = {
        "A Kormány 87/2014. (III. 20.) Korm. rendelete",
        "A Kormány 88/2014. (III. 20.) Korm. rendelete",
        "Az emberi erőforrások minisztere 20/2014. (III. 20.) EMMI rendelete"};
    char line[512];
    add_utf8(t, "MAGYAR KÖZLÖNY 41. szám\n2014. március 20., csütörtök\nTartalomjegyzék\n");
    for (unsigned i = 0; i < ninst; i++)
        if (i + 1 != drop) {
            snprintf(line, sizeof line, "%s A próbaszabályok %u. egyes kérdéseiről %u\n", ENTRY[i],
                     i + 1, 4252 + i);
            add_utf8(t, line);
        }
    snprintf(line, sizeof line, "\f%u M A G YA R K Ö Z L Ö N Y • 2014. évi 41. szám\n", 4252u);
    add_utf8(t, line);
    add_utf8(t, "III. Kormányrendeletek\n");
    for (unsigned i = 0; i < ninst; i++) {
        if (i) {
            snprintf(line, sizeof line, "\fM A G YA R K Ö Z L Ö N Y • 2014. évi 41. szám %u\n",
                     4252 + i);
            add_utf8(t, line);
        }
        if (i + 1 != nohead) {
            add_utf8(t, HEAD[i]);
            add_utf8(t, "\n");
        }
        snprintf(line, sizeof line, "a próbaszabályok %u. egyes kérdéseiről\n", i + 1);
        add_utf8(t, line);
        add_utf8(t, "1. § E rendelet hatálya a próbaeljárásokra terjed ki.\n");
        add_utf8(t, "2. § Ez a rendelet a kihirdetését követő napon lép hatályba.\n");
        add_utf8(t, "\t\t Próba Péter s. k.,\n\t\t miniszterelnök\n");
    }
    add_utf8(t, "A Magyar Közlönyt a Próbaminisztérium szerkeszti.\nFelelős kiadó: Próba Kiadó.\n");
}

static void part_row(const text *t, int with_text) {
    static char b[4 * TMAX];
    static size_t st0[TMAX + 1];
    size_t n = utf8(t, b);
    cik_ing_partition *p = NULL;
    cik_status st = cik_ing_partition_build(ctx, b, n, 0, &p);
    if (with_text) {
        N(2);
        num_text(t);
    } else {
        size_t k = starts(b, n, st0);
        N(3);
        N(n);
        N(k);
        for (size_t i = 0; i < k; i++)
            N(st0[i]);
    }
    if (st != CIK_OK) {
        N(1);
        return;
    }
    N(0);
    N(p->count);
    for (size_t r = 0; r < p->count; r++) {
        const ing_region *g = &p->regions[r];
        N(g->start);
        N(g->end);
        N(g->cls);
        N(g->evidence);
        N(g->why);
        N(g->key[0] != 0);
    }
    cik_ing_free(p);
}

static void random_part(int with_text) {
    text t = {.n = 0};
    if (rnd(3) == 0) {
        /* sequenced: argument evaluation order is unspecified (gcc on x86-64 goes right to
         * left), and the table must not depend on the compiler */
        unsigned ni = 1 + rnd(3), drop = rnd(4), nohead = rnd(4);
        issue(&t, ni, drop, nohead);
    } else {
        unsigned k = rnd(30);
        for (unsigned i = 0; i < k; i++)
            add_utf8(&t, PLINES[rnd(NPLINES)]);
    }
    part_row(&t, with_text);
}

/* ---- the table --------------------------------------------------------------------------- */

static int first = 1;

static void open_row(void) {
    printf("%s\n  [", first ? "" : ",");
    first = 0;
    at_start = 1;
}

static void close_row(void) {
    putchar(']');
}

static void table(void) {
    sep = ',';
    printf("-- Generated by formal/ingest/driver.c from src/ingest. Do not edit.\n"
           "import IngestDefs\nset_option maxHeartbeats 0\nnamespace CikIngest\n\n"
           "def viewRows : List (List Nat) := [");
    /* every one-line text of the alphabet with every terminator, every region of it, both
     * years; whole too */
    for (unsigned a = 0; a < NALPHA; a++)
        for (unsigned tk = 0; tk < 5; tk++) {
            text t = {.n = 0};
            add(&t, ALPHA[a].cp, ALPHA[a].n);
            term(&t, tk);
            static char b[4 * TMAX];
            static size_t st[TMAX + 1];
            size_t n = utf8(&t, b), k = starts(b, n, st);
            st[k++] = n;
            for (size_t i = 0; i < k; i++)
                for (size_t j = i; j < k; j++)
                    for (int y = 0; y < 2; y++) {
                        if (y && a != 10 && a != 13)
                            continue; /* the year matters for the 2011 folds alone */
                        open_row();
                        N(0);
                        view_row(&t, st[i], st[j], y, 0);
                        close_row();
                    }
            open_row();
            N(0);
            view_row(&t, 0, n, 0, 1);
            close_row();
            if (n > 1) { /* a region inside a line: refused */
                open_row();
                N(0);
                view_row(&t, 0, 1, 0, 0);
                close_row();
            }
        }
    src = 0;
    /* pages: furniture at a page's edges (and not in its middle), footnote blocks, garbled
     * pages and regions starting inside one, empty lines around; then random texts */
    static const unsigned PAGE[][12] = {
        /* alphabet indices, 99 ends the page with a form feed, 98 ends the list */
        {5, 1, 1, 1, 1, 1, 1, 5, 4, 98},     {1, 1, 1, 1, 5, 1, 1, 1, 1, 98},
        {4, 1, 3, 1, 0, 99, 1, 3, 1, 1, 98}, {1, 99, 7, 7, 1, 7, 99, 1, 98},
        {0, 0, 1, 0, 1, 0, 0, 98},           {6, 1, 0, 3, 0, 1, 99, 4, 98},
        {1, 1, 1, 1, 1, 1, 3, 1, 98},        {7, 99, 7, 7, 98},
        {1, 3, 1, 1, 1, 1, 1, 98},           {1, 1, 1, 5, 1, 1, 1, 1, 1, 98}};
    for (size_t p = 0; p < sizeof PAGE / sizeof PAGE[0]; p++) {
        text t = {.n = 0};
        for (size_t i = 0; PAGE[p][i] != 98; i++) {
            if (PAGE[p][i] == 99) {
                term(&t, 3);
                continue;
            }
            add(&t, ALPHA[PAGE[p][i]].cp, ALPHA[PAGE[p][i]].n);
            if (PAGE[p][i + 1] != 99)
                term(&t, 0);
        }
        static char b[4 * TMAX];
        static size_t st[TMAX + 1];
        size_t n = utf8(&t, b), k = starts(b, n, st);
        st[k++] = n;
        for (size_t i = 0; i < k; i++)
            for (size_t j = i; j < k; j += 2) {
                open_row();
                N(0);
                view_row(&t, st[i], st[j], 0, 0);
                close_row();
            }
        open_row();
        N(0);
        view_row(&t, 0, n, 0, 1);
        close_row();
    }
    for (int i = 0; i < 60; i++) {
        open_row();
        random_view();
        close_row();
    }
    printf("]\n\ndef pairRows : List (List Nat) := [");
    first = 1;
    for (int i = 0; i < 16; i++) {
        open_row();
        random_pair();
        close_row();
    }
    printf("]\n\ndef partRows : List (List Nat) := [");
    first = 1;
    for (unsigned ni = 1; ni <= 3; ni++)
        for (unsigned drop = 0; drop <= ni; drop++)
            for (unsigned nohead = 0; nohead <= ni; nohead++) {
                text t = {.n = 0};
                issue(&t, ni, drop, nohead);
                open_row();
                part_row(&t, 0);
                close_row();
            }
    for (int i = 0; i < 20; i++) {
        open_row();
        random_part(0);
        close_row();
    }
    printf("]\n\nend CikIngest\n");
    src = 1;
}

static void random_cases(unsigned n) {
    for (unsigned i = 0; i < n; i++) {
        at_start = 1;
        unsigned k = rnd(20);
        if (k < 14)
            random_view();
        else if (k < 18)
            random_pair();
        else
            random_part(1);
        putchar('\n');
    }
}

int main(int argc, char **argv) {
    cik_options o = CIK_OPTIONS_INIT;
    if (cik_context_create(&o, &ctx)) {
        fprintf(stderr, "driver: %s\n", cik_last_error());
        return 1;
    }
    if (argc == 3 && !strcmp(argv[1], "random"))
        random_cases((unsigned)atoi(argv[2]));
    else
        table();
    cik_context_free(ctx);
    return 0;
}
