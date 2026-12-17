/*
 * Issue boundary verifier (A2c.5): partitions of synthetic issues. Every text here is
 * invented in the gazette's layout; none is taken from an issue.
 *
 * - established boundaries, with the contents, part headings and the imprint;
 * - each heading variant of design § 2, and the same issue with its rule removed: the
 *   instrument turns unresolved, never concatenated into its neighbour;
 * - a heading without a contents entry, an entry without a heading, the first instrument's
 *   heading unreadable, false headings inside an instrument, an annex of another
 *   instrument; an instrument's own annex after its region, and the captions that are
 *   not its own; the county part heading in both forms;
 * - metamorphic: an entry removed, a heading removed, two instruments exchanged;
 * - conservation on random and truncated texts; invalid input; digests.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/ingest/ingest.h"
#include "view_check.h"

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
    cik_status st = cik_ing_partition_build(ctx, b->s, b->n, off, &p);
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

static const ing_region *find_key(const cik_ing_partition *p, const char *key) {
    for (size_t r = 0; r < p->count; r++)
        if (!strcmp(p->regions[r].key, key))
            return &p->regions[r];
    return NULL;
}

static const ing_region *region_at(const cik_ing_partition *p, size_t off) {
    for (size_t r = 0; r < p->count; r++)
        if (p->regions[r].start <= off && off < p->regions[r].end)
            return &p->regions[r];
    return NULL;
}

static bool established(const cik_ing_partition *p, const char *key) {
    const ing_region *r = find_key(p, key);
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
        const ing_region *r = find_key(p, BASIC[i].key);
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
        cik_ing_free(q);
    }
    size_t at = offset_of(&b, "nyolc napon");
    b.s[at] = 'N';
    q = verify(&b, 0);
    if (q) {
        EXPECT(strcmp(p->text_digest, q->text_digest) && strcmp(p->digest, q->digest),
               "a changed byte changes the digests");
        cik_ing_free(q);
    }
    cik_ing_free(p);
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
            cik_ing_free(p);
        }
        /* the rule removed: the splitter mutant */
        p = verify(&b, x->rule);
        if (p) {
            check_tiles(p, b.n);
            EXPECT(!established(p, x->key), "mutant %zu: %s still established", v, x->key);
            const ing_region *r = region_at(p, offset_of(&b, x->heading));
            EXPECT(r && r->cls == ING_UNRESOLVED, "mutant %zu: the heading falls in class %u", v,
                   r ? r->cls : 0);
            cik_ing_free(p);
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
        const ing_region *r = region_at(p, offset_of(&b, it[1].heading));
        EXPECT(r && r->cls == ING_UNRESOLVED && (r->why & ING_WHY_NO_ENTRY),
               "a heading without an entry: class %u why %u", r ? r->cls : 0, r ? r->why : 0);
        const ing_region *a = find_key(p, BASIC[0].key);
        EXPECT(a && a->end <= offset_of(&b, it[1].heading),
               "the previous instrument ends before it");
        cik_ing_free(p);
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
        const ing_region *r = region_at(p, offset_of(&b, it[1].heading));
        EXPECT(r && r->cls == ING_UNRESOLVED && (r->why & ING_WHY_NO_HEADING),
               "its text is unresolved: class %u", r ? r->cls : 0);
        EXPECT(!established(p, BASIC[0].key), "the instrument holding it is not established");
        EXPECT(established(p, BASIC[1].key), "the next one is");
        cik_ing_free(p);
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
        const ing_region *r = region_at(p, offset_of(&b, it[0].heading));
        EXPECT(r && r->cls == ING_UNRESOLVED, "the first instrument's text: class %u",
               r ? r->cls : 0);
        EXPECT(established(p, BASIC[0].key), "the next instrument is established");
        cik_ing_free(p);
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
        const ing_region *r = find_key(p, BASIC[0].key);
        EXPECT(r && r->cls == ING_INSTRUMENT, "the host is established");
        EXPECT(r && r->end == offset_of(&b, BASIC[1].heading),
               "the host is not split: it ends at the next heading");
        cik_ing_free(p);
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
        const ing_region *r = find_key(p, BASIC[0].key);
        EXPECT(r && r->cls == ING_UNRESOLVED && (r->why & ING_WHY_ANNEX),
               "an annex of another instrument of the issue: class %u", r ? r->cls : 0);
        cik_ing_free(p);
    }
    /* its own annex is fine */
    it[0].extra = "1. melléklet a 87/2014. (III. 20.) Korm. rendelethez\n";
    build(&b, it, 2, 2014);
    p = verify(&b, 0);
    if (p) {
        EXPECT(established(p, BASIC[0].key), "its own annex");
        cik_ing_free(p);
    }
    free(b.s);
}

/* Two decrees, 31/2014 and 41/2014, and a Kúria decision whose contents entry has no key
 * ("1/2014. JEH határozat": located by its identifier "1/2014." on its page). `caption`
 * opens an annex printed on a page without a running header, after decree `after` (31 or
 * 41). Every caption below contains "1/2014." ("31/2014.", "41/2014.", "21/2014."), so the
 * keyless entry's identifier matches it as it matched "1. melléklet az 1/2020. (X. 8.) PTNM
 * rendelethez" (2020-221). */
static void build_annex_issue(buf *b, const char *caption, int after) {
    b->n = 0;
    put(b, "MAGYAR KÖZLÖNY 41. szám\n");
    put(b, "M A G YA R O R S Z ÁG H I VATA LO S L A PJ A\n");
    put(b, "2014. március 20., csütörtök\n");
    put(b, "Tartalomjegyzék\n");
    put(b, "31/2014. (III. 20.) Korm. rendelet A próbaszabályok egyes kérdéseiről 4252\n");
    put(b, "41/2014. (III. 20.) Korm. rendelet A próbaeljárás egyes kérdéseiről 4254\n");
    put(b, "1/2014. JEH határozat A Kúria jogegységi határozata 4256\n");
    static const char *const DEC[2][2] = {
        {"A Kormány 31/2014. (III. 20.) Korm. rendelete\n", "a próbaszabályok egyes kérdéseiről\n"},
        {"A Kormány 41/2014. (III. 20.) Korm. rendelete\n", "a próbaeljárás egyes kérdéseiről\n"}};
    for (int d = 0; d < 2; d++) {
        if (d == 0)
            put(b,
                "\f4252 M A G YA R K Ö Z L Ö N Y • 2014. évi 41. szám\nIII. Kormányrendeletek\n");
        else
            put(b, "\fM A G YA R K Ö Z L Ö N Y • 2014. évi 41. szám 4254\n");
        put(b, DEC[d][0]);
        put(b, DEC[d][1]);
        put(b, "1. § (1) E rendelet hatálya a próbaeljárásokra terjed ki.\n");
        put(b, "2. § Ez a rendelet a kihirdetését követő napon lép hatályba.\n");
        put(b, "\t\t Próba Péter s. k.,\n\t\t miniszterelnök\n");
        if ((d == 0 && after == 31) || (d == 1 && after == 41)) {
            put(b, "\f"); /* the annex's page: no running header, no page number */
            put(b, caption);
            put(b, "\nA próbatáblázat első sora\nA próbatáblázat második sora\n");
        }
    }
    put(b, "\f4256 M A G YA R K Ö Z L Ö N Y • 2014. évi 41. szám\n");
    put(b, "VIII. A Kúria határozatai\n");
    put(b, "A Kúria 1/2014. JEH határozata\n");
    put(b, "a próbaeljárásban hozott döntés elleni jogorvoslatról\n");
    put(b, "A Kúria Jogegységi Panasz Tanácsa meghozta a következő határozatot.\n");
    put(b, "A Magyar Közlönyt a Próbaminisztérium szerkeszti.\n");
    put(b, "A szerkesztésért felelős: dr. Próba Pál.\n");
    put(b, "Felelős kiadó: Próba Kiadó.\n");
}

/* An annex caption naming the instrument whose region it follows, with no other instrument
 * between, belongs to that instrument (A2c.6 D; R/2020/PTNM/1). Any weaker evidence leaves
 * the caption where it was: an `other` region owned by no instrument. */
static void test_own_annex(void) {
    buf b = {0};
    const char *own = "1. melléklet a 31/2014. (III. 20.) Korm. rendelethez";
    build_annex_issue(&b, own, 31);
    cik_ing_partition *p = verify(&b, 0);
    if (p) {
        check_tiles(p, b.n);
        size_t cap = offset_of(&b, own);
        const ing_region *r = region_at(p, cap);
        EXPECT(r && r->cls == ING_INSTRUMENT && !strcmp(r->key, "R/2014/KORM/31"),
               "its own annex belongs to the decree: class %u key %s", r ? r->cls : 0,
               r ? r->key : "-");
        const ing_region *k = region_at(p, offset_of(&b, "A Kúria 1/2014. JEH határozata"));
        EXPECT(k && k->cls == ING_OTHER && k->start == offset_of(&b, "A Kúria 1/2014. JEH"),
               "the decision is located at its own heading: class %u", k ? k->cls : 0);
        EXPECT(established(p, "R/2014/KORM/41"), "the next decree is established");
        EXPECT(p->missing == 0, "nothing missing: %zu", p->missing);
        cik_ing_free(p);
    }

    /* adversarial: the caption names the other decree of the issue, not the preceding one */
    static const struct {
        const char *caption;
        int after;
        const char *why;
    } NOT_OWN[] = {
        {"1. melléklet a 41/2014. (III. 20.) Korm. rendelethez", 31,
         "a later instrument of the issue"},
        {"1. melléklet a 21/2014. (II. 10.) Korm. rendelethez", 31,
         "an instrument of another issue"},
        {"1. melléklet a 31/2014. (III. 20.) Korm. rendelethez", 41,
         "an instrument with another between"},
        {"1. melléklet a 31/2014. (III. 20.) rendelethez", 31, "a designation without a key"},
    };

    for (size_t c = 0; c < sizeof NOT_OWN / sizeof NOT_OWN[0]; c++) {
        build_annex_issue(&b, NOT_OWN[c].caption, NOT_OWN[c].after);
        p = verify(&b, 0);
        if (!p)
            continue;
        check_tiles(p, b.n);
        /* the caption's line starts with its page's form feed */
        size_t cap = offset_of(&b, NOT_OWN[c].caption) - 1;
        const ing_region *r = region_at(p, cap);
        EXPECT(r && r->cls == ING_OTHER && r->start == cap,
               "a caption naming %s stays an other region: class %u", NOT_OWN[c].why,
               r ? r->cls : 0);
        const char *prev = NOT_OWN[c].after == 31 ? "R/2014/KORM/31" : "R/2014/KORM/41";
        const ing_region *a = find_key(p, prev);
        EXPECT(a && a->cls == ING_INSTRUMENT && a->end == cap,
               "%s is established and ends at the caption (%s)", prev, NOT_OWN[c].why);
        cik_ing_free(p);
    }
    free(b.s);
}

/* The part heading of the government offices' decrees in both forms: "megyei" (to 2022) and,
 * after the 2023 rename, "vármegyei" (2023-175: its two lines ended R/2023/IM/18's region). A
 * body line in the same words is not a heading. */
static void test_county_part_heading(void) {
    static const char *const FORMS[] = {"VI. A fővárosi és vármegyei kormányhivatal vezetőjének",
                                        "X. A fővárosi és megyei kormányhivatal vezetőjének"};
    for (size_t f = 0; f < 2; f++) {
        buf b = {0};
        build(&b, BASIC, 2, 2014);
        size_t at = offset_of(&b, "A Magyar Közlönyt a Próbaminisztérium");
        EXPECT(at != (size_t)-1, "layout");
        if (at == (size_t)-1) {
            free(b.s);
            return;
        }
        buf c = {0};
        char *head = malloc(at + 1);
        if (!head)
            exit(1);
        memcpy(head, b.s, at);
        head[at] = 0;
        put(&c, head);
        free(head);
        size_t heading = c.n;
        put(&c, FORMS[f]);
        put(&c, "\na helyi önkormányzat nevében megalkotott rendeletei\n");
        put(&c, b.s + at);
        cik_ing_partition *p = verify(&c, 0);
        if (p) {
            check_tiles(p, c.n);
            const ing_region *r = region_at(p, heading);
            EXPECT(r && r->cls == ING_PART && r->start == heading, "%s: a part heading, class %u",
                   FORMS[f], r ? r->cls : 0);
            const ing_region *a = find_key(p, BASIC[1].key);
            EXPECT(a && a->cls == ING_INSTRUMENT && a->end == heading,
                   "%s: the decree ends at the part heading", FORMS[f]);
            cik_ing_free(p);
        }
        free(c.s);
        free(b.s);
    }
    /* adversarial: the same words as body text, and the heading with words after it */
    item it[2] = {{BASIC[0].entry, BASIC[0].heading, BASIC[0].key,
                   "fővárosi és vármegyei kormányhivatal vezetőjének\n"
                   "VI. A fővárosi és vármegyei kormányhivatal vezetőjének döntése\n"
                   "A fővárosi és vármegyei kormányhivatal vezetőjének\n"},
                  BASIC[1]};
    buf b = {0};
    build(&b, it, 2, 2014);
    cik_ing_partition *p = verify(&b, 0);
    if (p) {
        check_tiles(p, b.n);
        const ing_region *r = find_key(p, BASIC[0].key);
        EXPECT(r && r->cls == ING_INSTRUMENT && r->end == offset_of(&b, BASIC[1].heading),
               "body lines in the heading's words do not split the decree");
        cik_ing_free(p);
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
        const ing_region *r = region_at(p, offset_of(&b, BASIC[1].heading));
        EXPECT(!established(p, BASIC[1].key) && r && r->cls == ING_UNRESOLVED,
               "entry removed: B unresolved");
        EXPECT(find_key(p, BASIC[0].key) && find_key(p, BASIC[0].key)->end <= r->start,
               "entry removed: A does not reach into B");
        cik_ing_free(p);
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
        cik_ing_free(p);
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
            const ing_region *r = find_key(p, BASIC[i].key);
            /* established with exactly its own text, or withheld as uncertain */
            if (r && r->cls == ING_INSTRUMENT) {
                size_t h = offset_of(&b, BASIC[i].heading);
                EXPECT(r->start == h, "swap: %s starts at its heading", BASIC[i].key);
            }
        }
        cik_ing_free(p);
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
        cik_status st =
            cik_ing_partition_build(ctx, b.s ? b.s : "", b.n, lcg(&seed) % 2 ? 0 : 0x3f, &p);
        EXPECT(st == CIK_OK, "random text %d: %s", iter, cik_last_error());
        if (p) {
            check_tiles(p, b.n);
            cik_ing_free(p);
        }
    }
    /* truncations of a real-shaped issue, at character boundaries */
    build(&b, BASIC, 3, 2014);
    for (size_t cut = 0; cut <= b.n; cut += 37) {
        size_t c = cut;
        while (c < b.n && ((unsigned char)b.s[c] & 0xC0) == 0x80)
            c++;
        cik_ing_partition *p = NULL;
        cik_status st = cik_ing_partition_build(ctx, b.s, c, 0, &p);
        EXPECT(st == CIK_OK, "truncation at %zu", c);
        if (p) {
            check_tiles(p, c);
            cik_ing_free(p);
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
            cik_ing_free(q);
        }
        free(at);
        free(c.s);
    }
    cik_ing_free(p);
    free(b.s);
}

/* the map's invariants (test/view_check.h) */
static void check_map(const cik_ing_view *v, const char *t, const char *what) {
    char why[256];
    EXPECT(cik_test_view_check(v, t, why, sizeof why), "%s: %s", what, why);
}

/* Views: each established region's text, cleaned (page furniture, footnotes, folds, garbled
 * pages), with a map back to the issue that stays inside the region. */
static void test_views(void) {
    buf b = {0};
    build(&b, BASIC, 3, 2014);
    /* a footnote at the foot of the second instrument's page, and a no-break space */
    size_t at = offset_of(&b, "2. § Ez a rendelet a kihirdetését követő napon lép hatályba.\n\t\t "
                              "Próba Péter s. k.,\n\t\t miniszterelnök\n\fM A G YA R K Ö Z L Ö N Y "
                              "• 2014. évi 41. szám 4254");
    EXPECT(at != (size_t)-1, "layout");
    cik_ing_partition *p = verify(&b, 0);
    if (!p || at == (size_t)-1) {
        cik_ing_free(p);
        free(b.s);
        return;
    }
    for (size_t i = 0; i < 3; i++) {
        const ing_region *r = find_key(p, BASIC[i].key);
        if (!r)
            continue;
        cik_ing_view *v = NULL;
        EXPECT(cik_ing_view_make(ctx, b.s, b.n, r->start, r->end, 2014, 0, &v) == CIK_OK && v,
               "view %s", BASIC[i].key);
        if (!v)
            continue;
        check_map(v, b.s, BASIC[i].key);
        EXPECT(!strncmp(v->text, BASIC[i].heading, strlen(BASIC[i].heading)),
               "%s: the view starts with its heading", BASIC[i].key);
        EXPECT(!strstr(v->text, "K Ö Z L Ö N Y"), "%s: the running header is removed",
               BASIC[i].key);
        EXPECT(strstr(v->text, "miniszterelnök\n") && v->text[v->length - 1] == '\n' &&
                   v->text[v->length - 2] != '\n',
               "%s: ends with its signature and one LF", BASIC[i].key);
        EXPECT(v->garbled == 0, "%s: no garbled page", BASIC[i].key);
        /* every view offset maps inside the region */
        for (size_t o = 0; o <= v->length; o += 7) {
            size_t s = cik_ing_view_source(v, o, false), e = cik_ing_view_source(v, o, true);
            EXPECT(s >= r->start && s <= r->end && e >= r->start && e <= r->end,
                   "%s: offset %zu maps to %zu/%zu outside the region", BASIC[i].key, o, s, e);
        }
        cik_ing_view_free(v);
    }
    cik_ing_free(p);

    /* footnote, no-break space, a 2011 font substitute, a garbled page */
    buf c = {0};
    put(&c, "A Kormány 1/2011. (I. 5.) Korm. rendelete\n");
    put(&c, "1. § A hatóság\xC2\xA0"
            "eljár el\xC4\x98"
            "tte.\n");
    put(&c, "* A rendeletet a Kormány fogadta el.\n");
    put(&c, "\f2 M A G YA R K Ö Z L Ö N Y • 2011. évi 1. szám\n");
    put(&c, "\x01\x02\x03\x04\x05\x06\x07\x08 x\n");
    put(&c, "\f3 M A G YA R K Ö Z L Ö N Y • 2011. évi 1. szám\n");
    put(&c, "2. § Ez a rendelet a kihirdetését követő napon lép hatályba.\n");
    cik_ing_view *v = NULL;
    EXPECT(cik_ing_view_make(ctx, c.s, c.n, 0, c.n, 2011, 0, &v) == CIK_OK && v, "view");
    if (v) {
        check_map(v, c.s, "cleaning");
        /* the empty line the footnote leaves at the page's foot stays, as in the splitter */
        EXPECT(!strcmp(v->text, "A Kormány 1/2011. (I. 5.) Korm. rendelete\n"
                                "1. § A hatóság eljár előtte.\n"
                                "\n"
                                "[[garbled page]]\n"
                                "2. § Ez a rendelet a kihirdetését követő napon lép hatályba.\n"),
               "cleaned view: [%s]", v->text);
        EXPECT(v->garbled == 1, "one garbled page: %zu", v->garbled);
        cik_ing_view_free(v);
    }
    /* a region that starts mid-page in a garbled page still counts it; its lines are
     * removed with the page, and the view is its final LF */
    size_t g0 = offset_of(&c, "\x01"), g1 = offset_of(&c, "\f3");
    EXPECT(cik_ing_view_make(ctx, c.s, c.n, g0, g1, 2011, 0, &v) == CIK_OK && v &&
               v->garbled == 1 && v->nrm == 1 && v->rm[0].reason == ING_RM_GARBLED &&
               !strcmp(v->text, "\n"),
           "garbled page inside a region that starts mid-page");
    if (v)
        check_map(v, c.s, "mid-page garbled");
    cik_ing_view_free(v);
    /* a region must start and end at lines */
    v = (cik_ing_view *)&v;
    EXPECT(cik_ing_view_make(ctx, c.s, c.n, g0, g0 + 3, 2011, 0, &v) ==
                   CIK_ERROR_INVALID_ARGUMENT &&
               v == NULL,
           "a region ending inside a line");
    EXPECT(cik_ing_view_make(ctx, c.s, c.n, g0 + 1, g1, 2011, 0, &v) == CIK_ERROR_INVALID_ARGUMENT,
           "a region starting inside a line");
    v = (cik_ing_view *)&v;
    EXPECT(cik_ing_view_make(ctx, c.s, c.n, 5, 4, 2011, 0, &v) == CIK_ERROR_INVALID_ARGUMENT &&
               v == NULL,
           "start after end");
    EXPECT(cik_ing_view_make(ctx, "a\xff", 2, 0, 2, 2011, 0, &v) == CIK_ERROR_INVALID_ARGUMENT,
           "invalid UTF-8");
    free(c.s);
    free(b.s);
}

/* The imprint box (printed since 2020 without "Felelős kiadó") that pdftotext emitted before
 * the last instrument's closing lines: the lines after it are the instrument's, never the
 * imprint's (2025-004: R/2025/KKM/3 § 9-10 were read as imprint). */
static void test_early_imprint(void) {
    buf b = {0};
    build(&b, BASIC, 3, 2014);
    /* drop the issue's closing imprint, then put a new-style box before the last closing */
    size_t end = offset_of(&b, "A Magyar Közlönyt a Próbaminisztérium");
    EXPECT(end != (size_t)-1, "layout");
    if (end == (size_t)-1) {
        free(b.s);
        return;
    }
    b.n = end;
    b.s[b.n] = 0;
    size_t last = 0;
    for (const char *f = b.s; (f = strstr(f, "2. § Ez a rendelet")); f++)
        last = (size_t)(f - b.s);
    buf c = {0};
    char *head = malloc(last + 1);
    if (!head)
        exit(1);
    memcpy(head, b.s, last);
    head[last] = 0;
    put(&c, head);
    put(&c,
        "A Magyar Közlönyt az Igazságügyi Minisztérium szerkeszti.\n"
        "A szerkesztésért felelős: dr. Próba Pál.\n"
        "A szerkesztőség címe: 1051 Budapest, Próba utca 22.\n"
        "A Magyar Közlöny hiteles tartalma elektronikus dokumentumként a https://www.example.hu\n"
        "honlapon érhető el.\n");
    put(&c, b.s + last);
    free(head);
    cik_ing_partition *p = verify(&c, 0);
    if (p) {
        check_tiles(p, c.n);
        const ing_region *r = find_key(p, BASIC[2].key);
        EXPECT(r && r->cls == ING_INSTRUMENT && r->end == c.n,
               "%s keeps its closing lines after the early imprint", BASIC[2].key);
        for (size_t k = 0; k < p->count; k++)
            EXPECT(p->regions[k].cls != ING_EDITORIAL, "no imprint region swallows text");
        cik_ing_free(p);
    }
    free(c.s);
    free(b.s);
}

/* The previous instrument's last two lines (an annex's quoted text, its first line starting
 * "Az") are not an issuer's first lines: the heading starts on its own line (R/2011/KIM/42
 * began two lines early when the second line could not start a heading itself). */
static void test_issuer_start(void) {
    buf b = {0};
    build(&b, BASIC, 3, 2014);
    size_t at = offset_of(&b, BASIC[1].heading);
    EXPECT(at != (size_t)-1, "layout");
    if (at == (size_t)-1) {
        free(b.s);
        return;
    }
    buf c = {0};
    char *head = malloc(at + 1);
    if (!head)
        exit(1);
    memcpy(head, b.s, at);
    head[at] = 0;
    put(&c, head);
    put(&c, "Az alnyomati rajzolatrendszer minden típus esetén azonos, kétszínű (bo-\n"
            "színűek.”\n");
    size_t heading = c.n;
    put(&c, b.s + at);
    free(head);
    cik_ing_partition *p = verify(&c, 0);
    if (p) {
        const ing_region *r = find_key(p, BASIC[1].key);
        EXPECT(r && r->cls == ING_INSTRUMENT && r->start == heading,
               "%s starts at its heading (%zu), not %zu", BASIC[1].key, heading, r ? r->start : 0);
        const ing_region *prev = region_at(p, heading - 2);
        EXPECT(prev && !strcmp(prev->key, BASIC[0].key), "the two lines stay with %s",
               BASIC[0].key);
        cik_ing_free(p);
    }
    free(c.s);
    free(b.s);
}

static void test_invalid(void) {
    cik_ing_partition *p = (cik_ing_partition *)&p;
    EXPECT(cik_ing_partition_build(ctx, "a\xff", 2, 0, &p) == CIK_ERROR_INVALID_ARGUMENT &&
               p == NULL,
           "invalid UTF-8");
    EXPECT(cik_ing_partition_build(ctx, "a", 1, 0, NULL) == CIK_ERROR_INVALID_ARGUMENT, "NULL out");
    EXPECT(cik_ing_partition_build(NULL, "a", 1, 0, &p) == CIK_ERROR_INVALID_ARGUMENT,
           "NULL context");
    EXPECT(cik_ing_partition_build(ctx, NULL, 0, 0, &p) == CIK_OK && p && p->count == 1 &&
               p->regions[0].cls == ING_UNRESOLVED && p->regions[0].end == 0,
           "empty text: one empty unresolved region");
    cik_ing_free(p);
    cik_ing_free(NULL);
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
    test_own_annex();
    test_county_part_heading();
    test_metamorphic();
    test_conservation();
    test_line_terminators();
    test_views();
    test_early_imprint();
    test_issuer_start();
    test_invalid();
    cik_context_free(ctx);
    if (failures) {
        fprintf(stderr, "test_ingest: %d failures\n", failures);
        return 1;
    }
    printf("test_ingest: ok\n");
    return 0;
}
