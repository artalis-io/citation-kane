/*
 * Issue boundary verifier (A2c.5): partitions of synthetic issues. Every text here is
 * invented in the gazette's layout; none is taken from an issue.
 *
 * - established boundaries, with the contents, part headings and the imprint;
 * - each heading variant of design § 2, and the same issue with its rule removed: the
 *   instrument turns unresolved, never concatenated into its neighbour;
 * - a heading without a contents entry, an entry without a heading, the first instrument's
 *   heading unreadable, false headings inside an instrument, an annex of another
 *   instrument;
 * - metamorphic: an entry removed, a heading removed, two instruments exchanged;
 * - conservation on random and truncated texts; invalid input; digests.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/ingest/ingest.h"

static int failures;

#define EXPECT(cond, ...)                                                                          \
    do {                                                                                           \
        if (!(cond)) {                                                                             \
            failures++;                                                                            \
            fprintf(stderr, "%s:%d: ", __FILE__, __LINE__);                                        \
            fprintf(stderr, __VA_ARGS__);                                                          \
            fputc('\n', stderr);                                                                   \
        }                                                                                          \
    } while (0)

/* ---- a text buffer ------------------------------------------------------------------------ */

typedef struct {
    char *s;
    size_t n, cap;
} buf;

static void put(buf *b, const char *t) {
    size_t k = strlen(t);
    if (b->n + k + 1 > b->cap) {
        size_t nc = (b->n + k + 1) * 2;
        char *p = realloc(b->s, nc);
        if (!p) {
            fprintf(stderr, "out of memory\n");
            exit(1);
        }
        b->s = p;
        b->cap = nc;
    }
    memcpy(b->s + b->n, t, k);
    b->n += k;
    b->s[b->n] = 0;
}

static void putf(buf *b, const char *fmt, ...) {
    char tmp[2048];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(tmp, sizeof tmp, fmt, ap);
    va_end(ap);
    put(b, tmp);
}

/* ---- synthetic issues ------------------------------------------------------------------- */

typedef struct {
    const char *entry;   /* the contents line's designation, or NULL for no entry */
    const char *heading; /* the body heading, lines separated by \n; NULL for none */
    const char *key;     /* the expected key */
    const char *extra;   /* extra body lines, or NULL */
} item;

#define PAGE0 4252u

/* An issue of 20 March 2014 (or of year `year`), one instrument per page from PAGE0, each
 * with a title, two sections, a closing provision and a signature. */
static void build(buf *b, const item *it, size_t n, int year) {
    b->n = 0;
    put(b, "MAGYAR KÖZLÖNY 41. szám\n");
    put(b, "M A G YA R O R S Z ÁG H I VATA LO S L A PJ A\n");
    putf(b, "%d. március 20., csütörtök\n", year);
    put(b, "Tartalomjegyzék\n");
    for (size_t i = 0; i < n; i++)
        if (it[i].entry)
            putf(b, "%s A próbaszabályok %zu. egyes kérdéseiről %u\n", it[i].entry, i + 1,
                 PAGE0 + (unsigned)i);
    putf(b, "\f%u M A G YA R K Ö Z L Ö N Y • %d. évi 41. szám\n", PAGE0, year);
    put(b, "III. Kormányrendeletek\n");
    for (size_t i = 0; i < n; i++) {
        if (i)
            putf(b, "\fM A G YA R K Ö Z L Ö N Y • %d. évi 41. szám %u\n", year,
                 PAGE0 + (unsigned)i);
        if (it[i].heading) {
            put(b, it[i].heading);
            put(b, "\n");
        }
        putf(b, "a próbaszabályok %zu. egyes kérdéseiről\n", i + 1);
        put(b, "1. § (1) E rendelet hatálya a próbaeljárásokra terjed ki.\n");
        put(b, "(2) A próbaeljárás során a hatóság a kérelmet nyolc napon belül bírálja el.\n");
        if (it[i].extra)
            put(b, it[i].extra);
        put(b, "2. § Ez a rendelet a kihirdetését követő napon lép hatályba.\n");
        put(b, "\t\t Próba Péter s. k.,\n\t\t miniszterelnök\n");
    }
    put(b, "A Magyar Közlönyt a Próbaminisztérium szerkeszti.\n");
    put(b, "A szerkesztésért felelős: dr. Próba Pál.\n");
    put(b, "Felelős kiadó: Próba Kiadó.\n");
}

static cik_context *ctx;

static cik_ing_partition *verify(const buf *b, uint32_t off) {
    cik_ing_partition *p = NULL;
    cik_status st = cik_ing_verify(ctx, b->s, b->n, off, &p);
    EXPECT(st == CIK_OK, "verify failed: %s", cik_last_error());
    return p;
}

static void check_tiles(const cik_ing_partition *p, size_t len) {
    size_t pos = 0;
    for (size_t r = 0; r < p->count; r++) {
        EXPECT(p->regions[r].start == pos, "region %zu starts at %zu, expected %zu", r,
               p->regions[r].start, pos);
        EXPECT(p->regions[r].end >= p->regions[r].start, "region %zu ends before it starts", r);
        EXPECT(p->regions[r].cls >= ING_INSTRUMENT && p->regions[r].cls <= ING_UNRESOLVED,
               "region %zu class %u", r, p->regions[r].cls);
        pos = p->regions[r].end;
    }
    EXPECT(pos == len, "regions end at %zu, the text has %zu bytes", pos, len);
}

static const cik_ing_region *find_key(const cik_ing_partition *p, const char *key) {
    for (size_t r = 0; r < p->count; r++)
        if (!strcmp(p->regions[r].key, key))
            return &p->regions[r];
    return NULL;
}

static const cik_ing_region *region_at(const cik_ing_partition *p, size_t off) {
    for (size_t r = 0; r < p->count; r++)
        if (p->regions[r].start <= off && off < p->regions[r].end)
            return &p->regions[r];
    return NULL;
}

static bool established(const cik_ing_partition *p, const char *key) {
    const cik_ing_region *r = find_key(p, key);
    return r && r->cls == ING_INSTRUMENT;
}

static size_t offset_of(const buf *b, const char *needle) {
    const char *f = strstr(b->s, needle);
    return f ? (size_t)(f - b->s) : (size_t)-1;
}

/* ---- tests ----------------------------------------------------------------------------- */

static const item BASIC[] = {
    {"87/2014. (III. 20.) Korm. rendelet", "A Kormány 87/2014. (III. 20.) Korm. rendelete",
     "R/2014/KORM/87", NULL},
    {"88/2014. (III. 20.) Korm. rendelet", "A Kormány 88/2014. (III. 20.) Korm. rendelete",
     "R/2014/KORM/88", NULL},
    {"20/2014. (III. 20.) EMMI rendelet",
     "Az emberi erőforrások minisztere 20/2014. (III. 20.) "
     "EMMI rendelete",
     "R/2014/EMMI/20", NULL},
};

static void test_basic(void) {
    buf b = {0};
    build(&b, BASIC, 3, 2014);
    cik_ing_partition *p = verify(&b, 0);
    if (!p)
        return;
    check_tiles(p, b.n);
    for (size_t i = 0; i < 3; i++) {
        const cik_ing_region *r = find_key(p, BASIC[i].key);
        EXPECT(r && r->cls == ING_INSTRUMENT, "%s not established", BASIC[i].key);
        if (r) {
            EXPECT(r->evidence & ING_EV_CONTENTS && r->evidence & ING_EV_HEADING &&
                       r->evidence & ING_EV_PAGE,
                   "%s evidence %u", BASIC[i].key, r->evidence);
            EXPECT(r->page == PAGE0 + i, "%s page %u", BASIC[i].key, r->page);
            EXPECT(r->start == offset_of(&b, BASIC[i].heading), "%s starts at %zu", BASIC[i].key,
                   r->start);
        }
    }
    EXPECT(p->count == 7, "7 regions (furniture, contents, part, 3, imprint): %zu", p->count);
    EXPECT(p->regions[0].cls == ING_FURNITURE && p->regions[1].cls == ING_CONTENTS &&
               p->regions[2].cls == ING_PART && p->regions[6].cls == ING_EDITORIAL,
           "classes");
    EXPECT(p->entries == 3 && p->keyed == 3 && p->established == 3 && p->missing == 0,
           "reconciliation %zu %zu %zu %zu", p->entries, p->keyed, p->established, p->missing);
    EXPECT(!strcmp(p->date, "2014-03-20"), "date %s", p->date);
    EXPECT(!strncmp(p->digest, "sha256:", 7) && strlen(p->digest) == 71, "digest");
    /* determinism, and a byte changed changes both digests */
    cik_ing_partition *q = verify(&b, 0);
    if (q) {
        EXPECT(!strcmp(p->digest, q->digest) && !strcmp(p->text_digest, q->text_digest),
               "same input, same digests");
        cik_ing_free(ctx, q);
    }
    size_t at = offset_of(&b, "nyolc napon");
    b.s[at] = 'N';
    q = verify(&b, 0);
    if (q) {
        EXPECT(strcmp(p->text_digest, q->text_digest) && strcmp(p->digest, q->digest),
               "a changed byte changes the digests");
        cik_ing_free(ctx, q);
    }
    cik_ing_free(ctx, p);
    free(b.s);
}

/* Each heading variant between two ordinary decrees: established; with its rule removed,
 * unresolved and never inside a neighbouring instrument. */
typedef struct {
    const char *entry, *heading, *key;
    uint32_t rule;
    int year;
} variant;

static const variant VARIANTS[] = {
    {"2014. évi XVIII. törvény", "A 2014. évi XVIII. törvény", "TV/2014/18", ING_RULE_ACT_ARTICLE,
     2014},
    {"21/2014. (III. 20.) EMMI rendelet",
     "Az emberi erőforrások\nminisztere 21/2014. (III. 20.) EMMI rendelete", "R/2014/EMMI/21",
     ING_RULE_MULTILINE_ISSUER, 2014},
    {"89/2014. (III. 20.) Korm. rendelet", "A Kormány 89/2014. (III. 20.) Korm. rendelet",
     "R/2014/KORM/89", ING_RULE_BARE_KIND, 2014},
    {"1150/2014. (III. 20.) Korm. határozat", "A Kormány 1150/2014. (III. 20.) Korm. határozat",
     "H/2014/KORM/1150", ING_RULE_BARE_KIND, 2014},
    {"90/2014. (III. 20.) Korm. rendelet", "A Kormány 90/2014 (III. 20.) Korm. rendelete",
     "R/2014/KORM/90", ING_RULE_NUMBER_DOT, 2014},
    {"91/2014. (III. 20.) Korm. rendelet", "A Kormány 91/2014. (III. 20) Korm. rendelete",
     "R/2014/KORM/91", ING_RULE_DATE_DOT, 2014},
    {"92/2014. (III. 20.) Korm. rendelet", "A Kormány 92/2014. (III. 20. ) Korm. rendelete",
     "R/2014/KORM/92", ING_RULE_DATE_SPACE, 2014},
};

static void test_variants(void) {
    for (size_t v = 0; v < sizeof VARIANTS / sizeof VARIANTS[0]; v++) {
        const variant *x = &VARIANTS[v];
        item it[3] = {BASIC[0], {x->entry, x->heading, x->key, NULL}, BASIC[1]};
        buf b = {0};
        build(&b, it, 3, x->year);
        cik_ing_partition *p = verify(&b, 0);
        if (p) {
            check_tiles(p, b.n);
            EXPECT(established(p, x->key), "variant %zu: %s not established", v, x->key);
            EXPECT(established(p, BASIC[0].key) && established(p, BASIC[1].key),
                   "variant %zu: neighbours not established", v);
            cik_ing_free(ctx, p);
        }
        /* the rule removed: the splitter mutant */
        p = verify(&b, x->rule);
        if (p) {
            check_tiles(p, b.n);
            EXPECT(!established(p, x->key), "mutant %zu: %s still established", v, x->key);
            const cik_ing_region *r = region_at(p, offset_of(&b, x->heading));
            EXPECT(r && r->cls == ING_UNRESOLVED, "mutant %zu: the heading falls in class %u", v,
                   r ? r->cls : 0);
            cik_ing_free(ctx, p);
        }
        free(b.s);
    }
}

static void test_heading_without_entry(void) {
    /* a decree heading dated the issue's date, with no contents entry */
    item it[3] = {
        BASIC[0], {NULL, "A Kormány 93/2014. (III. 20.) Korm. rendelete", "", NULL}, BASIC[1]};
    buf b = {0};
    build(&b, it, 3, 2014);
    cik_ing_partition *p = verify(&b, 0);
    if (p) {
        check_tiles(p, b.n);
        const cik_ing_region *r = region_at(p, offset_of(&b, it[1].heading));
        EXPECT(r && r->cls == ING_UNRESOLVED && (r->why & ING_WHY_NO_ENTRY),
               "a heading without an entry: class %u why %u", r ? r->cls : 0, r ? r->why : 0);
        const cik_ing_region *a = find_key(p, BASIC[0].key);
        EXPECT(a && a->end <= offset_of(&b, it[1].heading),
               "the previous instrument ends before it");
        cik_ing_free(ctx, p);
    }
    free(b.s);
}

static void test_entry_without_heading(void) {
    /* the heading misprinted beyond the grammar: the entry finds no heading */
    item it[3] = {BASIC[0],
                  {"94/2014. (III. 20.) Korm. rendelet",
                   "A Kormány 94/214. (III. 20.) Korm. rendelete", "R/2014/KORM/94", NULL},
                  BASIC[1]};
    buf b = {0};
    build(&b, it, 3, 2014);
    cik_ing_partition *p = verify(&b, 0);
    if (p) {
        check_tiles(p, b.n);
        EXPECT(p->missing == 1, "one entry without a heading: %zu", p->missing);
        const cik_ing_region *r = region_at(p, offset_of(&b, it[1].heading));
        EXPECT(r && r->cls == ING_UNRESOLVED && (r->why & ING_WHY_NO_HEADING),
               "its text is unresolved: class %u", r ? r->cls : 0);
        EXPECT(!established(p, BASIC[0].key), "the instrument holding it is not established");
        EXPECT(established(p, BASIC[1].key), "the next one is");
        cik_ing_free(ctx, p);
    }
    free(b.s);
}

static void test_first_heading_unreadable(void) {
    /* the issue's first instrument: its text is unresolved, never dropped */
    item it[2] = {{"95/2014. (III. 20.) Korm. rendelet", "A K@rmány 95/2014. (III. 20.) rendelete",
                   "R/2014/KORM/95", NULL},
                  BASIC[0]};
    buf b = {0};
    build(&b, it, 2, 2014);
    cik_ing_partition *p = verify(&b, 0);
    if (p) {
        check_tiles(p, b.n);
        const cik_ing_region *r = region_at(p, offset_of(&b, it[0].heading));
        EXPECT(r && r->cls == ING_UNRESOLVED, "the first instrument's text: class %u",
               r ? r->cls : 0);
        EXPECT(established(p, BASIC[0].key), "the next instrument is established");
        cik_ing_free(ctx, p);
    }
    free(b.s);
}

static void test_false_headings(void) {
    /* a citation in a table cell and an amending instruction, at line starts */
    item it[2] = {{BASIC[0].entry, BASIC[0].heading, BASIC[0].key,
                   "A szerv megnevezése, székhelye: Sorszám 34/2011. (III. 17.) Korm. rendelet\n"
                   "A 32/2017. (X. 18.) NGM rendelet 8. §-a helyébe a következő rendelkezés lép:\n"
                   "A Kormány 87/2014. (III. 20.) Korm. rendelete\n"},
                  BASIC[1]};
    buf b = {0};
    build(&b, it, 2, 2014);
    cik_ing_partition *p = verify(&b, 0);
    if (p) {
        check_tiles(p, b.n);
        const cik_ing_region *r = find_key(p, BASIC[0].key);
        EXPECT(r && r->cls == ING_INSTRUMENT, "the host is established");
        EXPECT(r && r->end == offset_of(&b, BASIC[1].heading),
               "the host is not split: it ends at the next heading");
        cik_ing_free(ctx, p);
    }
    free(b.s);
}

static void test_annex_owner(void) {
    item it[2] = {{BASIC[0].entry, BASIC[0].heading, BASIC[0].key,
                   "1. melléklet a 88/2014. (III. 20.) Korm. rendelethez\n"},
                  BASIC[1]};
    buf b = {0};
    build(&b, it, 2, 2014);
    cik_ing_partition *p = verify(&b, 0);
    if (p) {
        const cik_ing_region *r = find_key(p, BASIC[0].key);
        EXPECT(r && r->cls == ING_UNRESOLVED && (r->why & ING_WHY_ANNEX),
               "an annex of another instrument of the issue: class %u", r ? r->cls : 0);
        cik_ing_free(ctx, p);
    }
    /* its own annex is fine */
    it[0].extra = "1. melléklet a 87/2014. (III. 20.) Korm. rendelethez\n";
    build(&b, it, 2, 2014);
    p = verify(&b, 0);
    if (p) {
        EXPECT(established(p, BASIC[0].key), "its own annex");
        cik_ing_free(ctx, p);
    }
    free(b.s);
}

static void test_metamorphic(void) {
    buf b = {0};
    /* B's entry removed */
    item it[3] = {BASIC[0], BASIC[1], BASIC[2]};
    it[1].entry = NULL;
    build(&b, it, 3, 2014);
    cik_ing_partition *p = verify(&b, 0);
    if (p) {
        const cik_ing_region *r = region_at(p, offset_of(&b, BASIC[1].heading));
        EXPECT(!established(p, BASIC[1].key) && r && r->cls == ING_UNRESOLVED,
               "entry removed: B unresolved");
        EXPECT(find_key(p, BASIC[0].key) && find_key(p, BASIC[0].key)->end <= r->start,
               "entry removed: A does not reach into B");
        cik_ing_free(ctx, p);
    }
    /* B's heading removed */
    it[1] = BASIC[1];
    it[1].heading = NULL;
    build(&b, it, 3, 2014);
    p = verify(&b, 0);
    if (p) {
        EXPECT(!established(p, BASIC[0].key) && !established(p, BASIC[1].key),
               "heading removed: neither A nor B established");
        EXPECT(established(p, BASIC[2].key), "heading removed: C established");
        cik_ing_free(ctx, p);
    }
    /* A and B exchanged in the body, the contents as printed */
    item sw[3] = {BASIC[1], BASIC[0], BASIC[2]};
    sw[0].entry = BASIC[0].entry;
    sw[1].entry = BASIC[1].entry;
    build(&b, sw, 3, 2014);
    p = verify(&b, 0);
    if (p) {
        check_tiles(p, b.n);
        for (size_t i = 0; i < 3; i++) {
            const cik_ing_region *r = find_key(p, BASIC[i].key);
            /* established with exactly its own text, or withheld as uncertain */
            if (r && r->cls == ING_INSTRUMENT) {
                size_t h = offset_of(&b, BASIC[i].heading);
                EXPECT(r->start == h, "swap: %s starts at its heading", BASIC[i].key);
            }
        }
        cik_ing_free(ctx, p);
    }
    free(b.s);
}

/* Conservation on random texts made of gazette-like lines, and on truncations. */
static uint32_t lcg(uint32_t *s) {
    *s = *s * 1664525u + 1013904223u;
    return *s >> 8;
}

static void test_conservation(void) {
    static const char *const LINES[] = {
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
        "Köf.5045/2013/6. számú határozat A Kúria határozata 4255\n"};
    uint32_t seed = 12345;
    buf b = {0};
    for (int iter = 0; iter < 1500; iter++) {
        b.n = 0;
        if (b.s)
            b.s[0] = 0;
        size_t lines = lcg(&seed) % 60;
        for (size_t k = 0; k < lines; k++)
            put(&b, LINES[lcg(&seed) % (sizeof LINES / sizeof LINES[0])]);
        cik_ing_partition *p = NULL;
        cik_status st = cik_ing_verify(ctx, b.s ? b.s : "", b.n, lcg(&seed) % 2 ? 0 : 0x3f, &p);
        EXPECT(st == CIK_OK, "random text %d: %s", iter, cik_last_error());
        if (p) {
            check_tiles(p, b.n);
            cik_ing_free(ctx, p);
        }
    }
    /* truncations of a real-shaped issue, at character boundaries */
    build(&b, BASIC, 3, 2014);
    for (size_t cut = 0; cut <= b.n; cut += 37) {
        size_t c = cut;
        while (c < b.n && ((unsigned char)b.s[c] & 0xC0) == 0x80)
            c++;
        cik_ing_partition *p = NULL;
        cik_status st = cik_ing_verify(ctx, b.s, c, 0, &p);
        EXPECT(st == CIK_OK, "truncation at %zu", c);
        if (p) {
            check_tiles(p, c);
            cik_ing_free(ctx, p);
        }
    }
    free(b.s);
}

/* Line terminators: the same issue with every LF written as CR, and as CRLF, gives the same
 * regions (each boundary moved by the bytes the terminators add). pdftotext writes a lone
 * CR inside table cells; read as part of a line, a caption joined the next heading. */
static void test_line_terminators(void) {
    buf b = {0};
    build(&b, BASIC, 3, 2014);
    cik_ing_partition *p = verify(&b, 0);
    for (int crlf = 0; crlf < 2 && p; crlf++) {
        buf c = {0};
        size_t *at = calloc(b.n + 1, sizeof *at); /* offset in b -> offset in c */
        if (!at)
            exit(1);
        for (size_t i = 0; i < b.n; i++) {
            at[i] = c.n;
            if (b.s[i] == '\n')
                put(&c, crlf ? "\r\n" : "\r");
            else {
                char one[2] = {b.s[i], 0};
                put(&c, one);
            }
        }
        at[b.n] = c.n;
        cik_ing_partition *q = verify(&c, 0);
        if (q) {
            check_tiles(q, c.n);
            EXPECT(q->count == p->count, "%s: %zu regions, LF %zu", crlf ? "CRLF" : "CR", q->count,
                   p->count);
            for (size_t r = 0; r < p->count && r < q->count; r++)
                EXPECT(q->regions[r].cls == p->regions[r].cls &&
                           !strcmp(q->regions[r].key, p->regions[r].key) &&
                           q->regions[r].evidence == p->regions[r].evidence &&
                           q->regions[r].start == at[p->regions[r].start],
                       "%s: region %zu differs", crlf ? "CRLF" : "CR", r);
            EXPECT(q->established == 3, "%s: %zu established", crlf ? "CRLF" : "CR",
                   q->established);
            cik_ing_free(ctx, q);
        }
        free(at);
        free(c.s);
    }
    cik_ing_free(ctx, p);
    free(b.s);
}

static void test_invalid(void) {
    cik_ing_partition *p = (cik_ing_partition *)&p;
    EXPECT(cik_ing_verify(ctx, "a\xff", 2, 0, &p) == CIK_ERROR_INVALID_ARGUMENT && p == NULL,
           "invalid UTF-8");
    EXPECT(cik_ing_verify(ctx, "a", 1, 0, NULL) == CIK_ERROR_INVALID_ARGUMENT, "NULL out");
    EXPECT(cik_ing_verify(NULL, "a", 1, 0, &p) == CIK_ERROR_INVALID_ARGUMENT, "NULL context");
    EXPECT(cik_ing_verify(ctx, NULL, 0, 0, &p) == CIK_OK && p && p->count == 1 &&
               p->regions[0].cls == ING_UNRESOLVED && p->regions[0].end == 0,
           "empty text: one empty unresolved region");
    cik_ing_free(ctx, p);
    cik_ing_free(ctx, NULL);
}

int main(void) {
    cik_options o = CIK_OPTIONS_INIT;
    if (cik_context_create(&o, &ctx)) {
        fprintf(stderr, "context: %s\n", cik_last_error());
        return 1;
    }
    test_basic();
    test_variants();
    test_heading_without_entry();
    test_entry_without_heading();
    test_first_heading_unreadable();
    test_false_headings();
    test_annex_owner();
    test_metamorphic();
    test_conservation();
    test_line_terminators();
    test_invalid();
    cik_context_free(ctx);
    if (failures) {
        fprintf(stderr, "test_ingest: %d failures\n", failures);
        return 1;
    }
    printf("test_ingest: ok\n");
    return 0;
}
