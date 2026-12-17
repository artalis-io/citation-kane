/* Exports payload reading and rendering (cik_pl_read, cik_pl_render, src/payload/payload.c)
 * for formal/payload/Payload.lean.
 *
 *   driver           PayloadData.lean: the real C over small synthetic fields with a small
 *                    synthetic lexicon (loaded by cik_pl_lexicon_load), as Lean rows;
 *                    PayloadDefs.lean's `read` and `render` must give the C's payload and
 *                    rendering on every row (`decide`)
 *   driver random N  the lexicon as its first line, then N random fields as number lines,
 *                    for PayloadRun.lean
 *
 * A row (PayloadDefs.parseRow): lexicon present, the text's length and bytes, the spans'
 * count and (begin, end) pairs; then the C's breaks, joins, overflow, class, lexicon flag,
 * each join's (left, right, at, reason, by, kept, dropped), and the rendering's length and
 * bytes. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../src/payload/payload.c"

/* the synthetic lexicon: every decision of the lexicon rule, and its controls */
static const char *const FORMS[][2] = {
    {"a-b", "2"},  /* KEEP_HYPHEN by the lexicon */
    {"abbc", "3"}, /* DROP_HYPHEN */
    {"abBc", "4"}, /* joined form attested, upper-case continuation */
    {"a-bc", "2"},
    {"abc", "2"},  /* both forms attested: undecided */
    {"A-b", "1"},  /* below the threshold */
    {"x1bc", "1"}, /* the joined form below the threshold */
    {"A-B", "2"},
    {"AB", "1"},               /* the kept form frequent, the joined one attested */
    {"\xc3\xa9\xc5\x91", "2"}, /* "éő": a dropped hyphen before an accented letter */
    {"\xc3\xa9\xc3\xa9", "2"}, /* "éé" */
    {"x1b", "2"},
    {"x1-B", "2"},
    {"1-b", "2"},
    {"ab-2", "2"}, /* one digit side: the lexicon decides */
    {"zz", "0"},   /* an entry with no issues */
};
#define NFORMS (sizeof FORMS / sizeof FORMS[0])

static int cmp_form(const void *a, const void *b) {
    return strcmp(((const char *const *)a)[0], ((const char *const *)b)[0]);
}

static pl_lexicon LX;

static void *sys_alloc(void *ctx, size_t n) {
    (void)ctx;
    return malloc(n ? n : 1);
}

static void *sys_realloc(void *ctx, void *p, size_t n) {
    (void)ctx;
    return realloc(p, n ? n : 1);
}

static void sys_free(void *ctx, void *p) {
    (void)ctx;
    free(p);
}

static void load_lexicon(void) {
    const char *sorted[NFORMS][2];
    memcpy(sorted, FORMS, sizeof sorted);
    qsort(sorted, NFORMS, sizeof sorted[0], cmp_form);
    static char file[4096];
    size_t len = (size_t)snprintf(file, sizeof file,
                                  "cik-lexicon/1\ninputs sha256:00\nviews 1\nrule issues\n");
    for (size_t k = 0; k < NFORMS; k++)
        len +=
            (size_t)snprintf(file + len, sizeof file - len, "%s\t%s\n", sorted[k][0], sorted[k][1]);
    static cik_alloc a;
    a.context = NULL;
    a.allocate = sys_alloc;
    a.reallocate = sys_realloc;
    a.release = sys_free;
    if (cik_pl_lexicon_load(&a, (const unsigned char *)file, len, &LX) != CIK_OK) {
        fprintf(stderr, "driver: the synthetic lexicon does not load\n");
        exit(1);
    }
}

static int at_start = 1;

static void N(unsigned long long v) {
    printf(at_start ? "%llu" : ",%llu", v);
    at_start = 0;
}

static char render_buf[1 << 16];

/* one field: t[0..n) with spans sp[0..ns) */
static void row(const unsigned char *t, size_t n, const am_span *sp, unsigned ns, int lexicon) {
    am_text_ref r;
    memset(&r, 0, sizeof r);
    r.count = ns;
    for (unsigned k = 0; k < ns && k < AM_SPANS_MAX; k++)
        r.spans[k] = sp[k];
    static pl_payload p;
    cik_pl_read(t, n, &r, lexicon ? &LX : NULL, &p);
    size_t len = cik_pl_render(t, n, &r, &p, render_buf, sizeof render_buf);
    if (len > sizeof render_buf) {
        fprintf(stderr, "driver: rendering too long\n");
        exit(1);
    }
    at_start = 1;
    N((unsigned)lexicon);
    N(n);
    for (size_t i = 0; i < n; i++)
        N(t[i]);
    N(ns);
    for (unsigned k = 0; k < ns; k++) {
        N(sp[k].begin);
        N(sp[k].end);
    }
    N(p.breaks);
    N(p.n);
    N(p.overflow);
    N(p.cls);
    N(p.lexicon);
    for (uint32_t k = 0; k < p.n; k++) {
        N(p.j[k].left);
        N(p.j[k].right);
        N(p.j[k].at);
        N(p.j[k].reason);
        N(p.j[k].by);
        N(p.j[k].kept);
        N(p.j[k].dropped);
    }
    N(len);
    for (size_t i = 0; i < len; i++)
        N((unsigned char)render_buf[i]);
}

static int first_row = 1;

static void trow(const char *t, const am_span *sp, unsigned ns, int lexicon) {
    printf(first_row ? "  [" : ",\n  [");
    first_row = 0;
    row((const unsigned char *)t, strlen(t), sp, ns, lexicon);
    putchar(']');
}

/* the whole text as one span */
static void one(const char *t, int lexicon) {
    am_span s = {0, strlen(t)};
    trow(t, &s, 1, lexicon);
}

static const char *const LEFT[] = {"a-", "ab-", "A-", "x1-", "-", "\342\200\236a-",
                                   "a/", "1/",  "./", "a",   "1", "\xc3\xa9-",
                                   "1-", "(a-"};
static const char *const RIGHT[] = {"b",
                                    "B",
                                    "2",
                                    "\xc3\xa9s",
                                    "s",
                                    ",",
                                    "\xe2\x80\x9d",
                                    "b,",
                                    "\342\200\236b",
                                    "(2",
                                    "bc",
                                    "Bc",
                                    "\xc3\xa9",
                                    "\xc5\x91",
                                    "b.\xe2\x80\x9d"};
static const char *const SEP[] = {" ", "\n", " \r\n\t", "\f"};
#define COUNT(x) (sizeof x / sizeof x[0])

static void begin_table(const char *name) {
    printf("def %s : List (List Nat) := [\n", name);
    first_row = 1;
}

static void end_table(void) {
    printf("\n]\n\n");
}

static void table(void) {
    printf("-- Generated by formal/payload/driver.c from src/payload/payload.c. Do not edit.\n"
           "import PayloadDefs\nset_option maxHeartbeats 0\nnamespace CikPayload\n\n");
    /* the lexicon, as the C loaded it */
    printf("def lexicon : List (List Nat × Nat) := [");
    for (size_t k = 0; k < LX.n; k++) {
        printf("%s([", k ? ", " : "");
        for (const char *c = LX.form[k]; *c; c++)
            printf("%s%u", c == LX.form[k] ? "" : ",", (unsigned char)*c);
        printf("], %u)", LX.issues[k]);
    }
    printf("]\n\n");
    char buf[512];
    /* every left token, separator and right token, as one span; a line break without the
     * lexicon */
    for (unsigned half = 0; half < 2; half++) {
        begin_table(half ? "pairRows2" : "pairRows1");
        for (size_t l = 0; l < COUNT(LEFT); l++) {
            if ((l < COUNT(LEFT) / 2) == (half == 1))
                continue;
            for (size_t s = 0; s < COUNT(SEP); s++)
                for (size_t r = 0; r < COUNT(RIGHT); r++) {
                    snprintf(buf, sizeof buf, "%s%s%s", LEFT[l], SEP[s], RIGHT[r]);
                    one(buf, 1);
                }
        }
        end_table();
    }
    begin_table("fieldRows");
    for (size_t l = 0; l < COUNT(LEFT); l++)
        for (size_t r = 0; r < COUNT(RIGHT); r++) {
            snprintf(buf, sizeof buf, "%s\n%s", LEFT[l], RIGHT[r]);
            one(buf, 0);
        }
    /* two spans around an excluded footnote: a span boundary is a line break */
    for (size_t l = 0; l < COUNT(LEFT); l++)
        for (size_t r = 0; r < COUNT(RIGHT); r += 2) {
            snprintf(buf, sizeof buf, "%s[1]%s", LEFT[l], RIGHT[r]);
            size_t ln = strlen(LEFT[l]);
            am_span sp[2] = {{0, ln}, {ln + 3, strlen(buf)}};
            trow(buf, sp, 2, 1);
        }
    /* several breaks, leading and trailing whitespace, empty and absent fields, spans that
     * split a token, gaps, a span past the text's end */
    static const char *const MULTI[] = {"",
                                        " ",
                                        "\n",
                                        "a",
                                        "  a  ",
                                        "\n a-\nb \n",
                                        "ab-\nbc a-\nb",
                                        "a-\nb-\nb",
                                        "1-\n2-\n2",
                                        "a\nb\nc",
                                        "a-\nbc\nab-\nbc",
                                        "x1-\nB ab-\nBc A-\nb",
                                        "2007/\n575/\nEK",
                                        "hit-\n\xc3\xa9s",
                                        "\342\200\236a-\n\342\200\235",
                                        "a -\nb",
                                        "a- \n b",
                                        "a-\n\n\nb",
                                        "a\nb a-\nb",
                                        "a\nb ab-\nbc A-\nB"};
    for (size_t k = 0; k < COUNT(MULTI); k++)
        one(MULTI[k], 1);
    {
        const char *t = "ab-\nbc a-\nb";
        am_span sp1[2] = {{0, 2}, {2, 11}}; /* a span boundary inside "ab-" */
        trow(t, sp1, 2, 1);
        am_span sp2[3] = {{0, 3}, {4, 6}, {6, 11}}; /* boundaries at both ends of "bc" */
        trow(t, sp2, 3, 1);
        am_span sp3[2] = {{0, 4}, {7, 40}}; /* a gap, and an end past the text */
        trow(t, sp3, 2, 1);
        am_span sp4[1] = {{5, 3}}; /* begin after end */
        trow(t, sp4, 1, 1);
        am_span sp5[4] = {{0, 1}, {1, 2}, {2, 3}, {3, 11}}; /* four spans */
        trow(t, sp5, 4, 1);
        am_span sp6[1] = {{0, 0}}; /* no span: the field is absent */
        trow(t, sp6, 0, 1);
        /* overlapping spans (outside the contract: the kernel's spans are in order): a line
         * break inside the first span has the offsets of a join stored for the second, and
         * rendering meets the join there (Payload.lean, `overlap_witness`) */
        am_span sp7[2] = {{1, 4}, {0, 4}};
        trow("1-\n2", sp7, 2, 1);
    }
    end_table();
    /* more joins than PL_JOINS_MAX: the payload overflows and is ambiguous */
    begin_table("overflowRows");
    {
        static char t[1024];
        size_t len = 0;
        for (unsigned k = 0; k < PL_JOINS_MAX + 2; k++)
            len += (size_t)snprintf(t + len, sizeof t - len, "%u-\n", k % 10);
        len += (size_t)snprintf(t + len, sizeof t - len, "1");
        one(t, 1);
        /* exactly PL_JOINS_MAX */
        len = 0;
        for (unsigned k = 0; k < PL_JOINS_MAX; k++)
            len += (size_t)snprintf(t + len, sizeof t - len, "%u-\n", k % 10);
        len += (size_t)snprintf(t + len, sizeof t - len, "ab-\nbc");
        one(t, 1);
    }
    end_table();
    printf("end CikPayload\n");
}

/* ---- random fields ------------------------------------------------------------------------ */

static unsigned long long rng = 88172645463325252ull;

static unsigned rnd(unsigned n) {
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return (unsigned)(rng % n);
}

static const char *const PIECE[] = {"a",
                                    "b",
                                    "A",
                                    "B",
                                    "x",
                                    "1",
                                    "2",
                                    "-",
                                    "/",
                                    "-",
                                    "-",
                                    ",",
                                    ".",
                                    ";",
                                    ":",
                                    ")",
                                    "(",
                                    "\"",
                                    "'",
                                    "\xe2\x80\x9e",
                                    "\xe2\x80\x9d",
                                    "\xc3\xa9",
                                    "\xc3\x89",
                                    "\xc5\x91",
                                    "\xc5\x90",
                                    "s",
                                    "bc",
                                    "Bc",
                                    "ab",
                                    "\xc3\xa9s",
                                    "vagy",
                                    "ill",
                                    "sem"};
static const char *const WS[] = {" ", "\n", "\r", "\f", "\t", " \n", "\n ", "  "};

static void random_cases(unsigned count) {
    /* the lexicon */
    at_start = 1;
    N(LX.n);
    for (size_t k = 0; k < LX.n; k++) {
        N(strlen(LX.form[k]));
        for (const char *c = LX.form[k]; *c; c++)
            N((unsigned char)*c);
        N(LX.issues[k]);
    }
    putchar('\n');
    static unsigned char t[4096];
    for (unsigned i = 0; i < count; i++) {
        size_t n = 0;
        unsigned words = rnd(50) ? 1 + rnd(6) : 60 + rnd(20); /* now and then, past the bound */
        if (i == 0)                                           /* a token past FORM_MAX */
            words = 1;
        if (rnd(4) == 0)
            n += (size_t)snprintf((char *)t + n, sizeof t - n, "%s", WS[rnd(COUNT(WS))]);
        for (unsigned w = 0; w < words; w++) {
            unsigned pieces = 1 + rnd(3);
            if (i == 0) {
                memset(t + n, 'a', 300);
                n += 300;
                n += (size_t)snprintf((char *)t + n, sizeof t - n, "-\nbc");
            }
            for (unsigned k = 0; k < pieces; k++)
                n += (size_t)snprintf((char *)t + n, sizeof t - n, "%s",
                                      words > 20 ? (k ? "-" : "1") : PIECE[rnd(COUNT(PIECE))]);
            if (w + 1 < words || rnd(4) == 0)
                n += (size_t)snprintf((char *)t + n, sizeof t - n, "%s",
                                      words > 20 ? "\n" : WS[rnd(COUNT(WS))]);
        }
        /* spans: one over the whole text; or up to four, in order, with gaps; or any */
        am_span sp[4];
        unsigned ns = 1;
        unsigned mode = rnd(10);
        if (mode < 5) {
            sp[0].begin = 0;
            sp[0].end = n;
        } else if (mode < 9) {
            ns = 1 + rnd(4);
            uint64_t at = rnd(3);
            for (unsigned k = 0; k < ns; k++) {
                sp[k].begin = at;
                at += rnd((unsigned)n + 2);
                sp[k].end = at;
                at += rnd(4);
            }
        } else {
            ns = rnd(5);
            for (unsigned k = 0; k < ns; k++) {
                sp[k].begin = rnd((unsigned)n + 3);
                sp[k].end = rnd((unsigned)n + 3);
            }
        }
        row(t, n, sp, ns, rnd(8) != 0);
        putchar('\n');
    }
}

int main(int argc, char **argv) {
    load_lexicon();
    if (argc == 3 && !strcmp(argv[1], "random"))
        random_cases((unsigned)atoi(argv[2]));
    else
        table();
    return 0;
}
