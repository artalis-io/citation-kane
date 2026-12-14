/*
 * Behavioural tests of the shared quotation analysis (src/quote/quote.h): each
 * closing reason, the rules' negative cases, gaps, and allocation failures.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/quote/quote.h"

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

/* Analyses text and compares the quotations' closing reasons, in order, with
 * want ("explicit,frame", or "" for none), and the number of gaps. */
static void expect(const char *name, const char *text, const char *key, const char *want,
                   size_t gaps) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    qt_quotes q;
    cik_status st = cik_quote_build(&a, (const unsigned char *)text, strlen(text), key, &q);
    EXPECT(st == CIK_OK, "%s: failed: %s", name, cik_last_error());
    if (st)
        return;
    char got[512] = "";
    for (size_t i = 0; i < q.n; i++) {
        size_t l = strlen(got);
        snprintf(got + l, sizeof got - l, "%s%s", i ? "," : "",
                 cik_quote_reason((qt_reason)q.q[i].why));
    }
    EXPECT(strcmp(got, want) == 0, "%s: quotations \"%s\", want \"%s\"", name, got, want);
    EXPECT(q.ng == gaps, "%s: %zu gaps, want %zu", name, q.ng, gaps);
    for (size_t i = 1; i < q.n; i++)
        EXPECT(q.q[i - 1].close <= q.q[i].open, "%s: quotations overlap", name);
    cik_quote_free(&a, &q);
}

/* The quotation holding the first occurrence of probe: does one, and why. */
static void expect_at(const char *name, const char *text, const char *key, const char *probe,
                      const char *want) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    qt_quotes q;
    if (cik_quote_build(&a, (const unsigned char *)text, strlen(text), key, &q)) {
        EXPECT(0, "%s: failed", name);
        return;
    }
    const char *p = strstr(text, probe);
    const qt_quote *h = p ? cik_quote_at(&q, (size_t)(p - text)) : NULL;
    const char *got = h ? cik_quote_reason((qt_reason)h->why) : "outside";
    EXPECT(strcmp(got, want) == 0, "%s: \"%s\" is %s, want %s", name, probe, got, want);
    cik_quote_free(&a, &q);
}

static void test_explicit(void) {
    expect("inline pair", "1. § Az „x” szövegrész helyébe az „y” szöveg lép.", NULL,
           "explicit,explicit", 0);
    expect("nested", "1. § A „(1) Az „a” jel.” szöveg lép.", NULL, "explicit", 0);
    expect("block of several paragraphs, marks opening each",
           "1. § Az Mt. 5. §-a helyébe a következő rendelkezés lép:\n„(1) Első.\n„(2) "
           "Második.”\n2. § Vége.",
           NULL, "explicit", 0);
    expect("a stray mark followed by a space", "1. § „ XII. FEJEZET\nSzöveg.", NULL, "", 0);
    expect("rule M1: a quotation opening with punctuation",
           "1. § a „ , vagy” szövegrész helyébe az „x” szöveg lép.", NULL, "explicit,explicit", 0);
}

static void test_recovered(void) {
    expect("an alternative closer", "1. § a „Hivatal\" szövegrész helyébe a „NÉBIH” szöveg lép.",
           NULL, "alt_closer,explicit", 0);
    expect("frame words end an inline quotation left open",
           "1. § a) a „régi szövegrész helyébe az „új” szöveg,\nb) a „más” szövegrész helyébe az "
           "„egyéb” szöveg lép.",
           NULL, "frame,explicit,explicit,explicit", 0);
    expect("a pre-commencement frame ends one too",
           "1. § a „régi szövegrész a „új” szöveggel lép hatályba.", NULL, "frame,explicit", 0);
    expect("a table's closing mark misprinted as an opening mark",
           "1. § Az R. 1. melléklete helyébe a következő táblázat lép:\n„\nA B\n1 2\n„\n2. § Az R. "
           "3. §-a hatályát veszti.",
           NULL, "table_mark", 0);
    expect(
        "the act's own tabbed heading",
        "1. §\t\t\nAz R. 22. §-a a következő (2a) bekezdéssel egészül ki:\n„(2a) Ha a rendőrség "
        "tudomást "
        "szerez,\na) bírságot szabhat ki.\n2. §\t\t\nAz R. 3. § (1) bekezdése hatályát veszti.\n",
        NULL, "own_heading", 0);
    expect_at("after the tabbed heading, outside",
              "1. §\t\t\nAz R. 22. §-a a következő (2a) bekezdéssel egészül ki:\n„(2a) Ha a "
              "rendőrség tudomást "
              "szerez.\n2. §\t\t\nAz R. 3. § (1) bekezdése hatályát veszti.\n",
              NULL, "Az R. 3.", "outside");
    expect("the instrument's own annex heading (placeholder number)",
           "1. § Az R. 1. melléklete helyébe az 1. melléklet lép.\n1. melléklet a …/2013. (… . …) "
           "NGM rendelethez\n"
           "„1. melléklet a 5/2010. (I. 1.) NGM rendelethez\nA B\n2. melléklet a …/2013. (… . …) "
           "NGM rendelethez\n"
           "„2. melléklet a 6/2010. (I. 1.) NGM rendelethez”\n",
           "R/2013/NGM/77", "own_annex,explicit", 0);
    expect("another instrument's annex heading is quoted wording",
           "1. § Az R. 1. melléklete helyébe az 1. melléklet lép.\n„1. melléklet a 5/2010. (I. 1.) "
           "NGM rendelethez\nA "
           "B\n2. melléklet a 6/2010. (I. 1.) NGM rendelethez\nC D”\n",
           "R/2013/NGM/77", "explicit", 0);
    expect("an inline quotation never spans the next own section",
           "1. § Az R. 2. §-ában a „régi kifejezés áll.\n2. § A rendelet a kihirdetését "
           "követő napon lép hatályba.",
           NULL, "own_section", 0);
    expect("a block quotation may hold a section heading",
           "1. § Az R. a következő 2. §-sal egészül ki:\n„2. § A rendelet hatálya.”\n", NULL,
           "explicit", 0);
    expect("structural: the next own paragraph that reads as an instruction",
           "1. § (1) Az R. 5. § (1) bekezdése helyébe a következő rendelkezés lép:\n„(1) A "
           "díj.\n(2) Az R. 7. § (3) "
           "bekezdésében az „x” szövegrész helyébe az „y” szöveg lép.\n",
           NULL, "structural,explicit,explicit", 0);
    expect("a quoted paragraph with the next number is not an instruction",
           "1. § (1) Az R. 5. §-a helyébe a következő rendelkezés lép:\n„5. § (1) A díj.\n(2) A "
           "díjat havonta kell "
           "megfizetni.”\n",
           NULL, "explicit", 0);
    expect("a reference broken over a line is not a label",
           "1. § (1) Az R. 5. § (1) bekezdése helyébe a következő rendelkezés lép:\n„(1) Az a "
           "37/A. §\n(2) bekezdése szerint jár el, ha az R. 7. §-ában az „x” szövegrész helyébe az "
           "„y” "
           "szöveg lép.”\n",
           NULL, "explicit", 0);
    expect("unresolved: never closed",
           "1. § Az R. 5. §-a helyébe a következő rendelkezés lép:\n„5. § A díj.\n", NULL,
           "unresolved", 0);
}

static void test_gaps(void) {
    expect("an instruction inside an explicitly closed quotation is a gap",
           "1. § Az R. 1. melléklete helyébe a következő rendelkezés lép:\n„1. melléklet\nA B\n7. "
           "Az R. 2. "
           "mellékletében foglalt táblázat 5. sora helyébe a következő sor lép:\nC D”\n",
           NULL, "explicit", 1);
    expect("quoted law with no amendment frame is not a gap",
           "1. § Az R. 5. §-a helyébe a következő rendelkezés lép:\n„5. § (1) A díj.\n(2) A "
           "Kincstár mint szerződő "
           "fél helyett a hatóság jár el.”\n",
           NULL, "explicit", 0);
    expect("an institution's short name names no act",
           "1. § A Magyar Államkincstár (a továbbiakban: Kincstár) jár el. Az R. 5. §-a helyébe a "
           "következő "
           "rendelkezés lép:\n„5. § (1) A díj.\n(2) A Kincstár mint fél helyébe a hatóság lép.”\n",
           NULL, "explicit", 0);
    expect("a short name declared for an act names it",
           "1. § Az egyes adókról szóló 2010. évi I. törvény (a továbbiakban: Atv.) 5. §-a helyébe "
           "a következő "
           "rendelkezés lép:\n„5. § (1) A díj.\n(2) Az Atv. 7. § (3) bekezdésében az „x” "
           "szövegrész helyébe az "
           "„y” szöveg lép.”\n",
           NULL, "explicit", 1);
}

static void test_review_2026_12_15(void) {
    /* an unlabelled instruction line (an annex's single instruction) inside a
     * quotation is a gap */
    expect("an unlabelled instruction inside a quotation is a gap",
           "1. § Az R1. 1. melléklete helyébe a következő melléklet lép:\n„1. melléklet\nA B\nAz "
           "R1. 2. számú "
           "mellékletében foglalt táblázat 3. sora helyébe a következő sor lép:\nC D”\n",
           NULL, "explicit", 1);
    expect("quoted law opening with an article and no instruction is not a gap",
           "1. § Az R. 5. §-a helyébe a következő rendelkezés lép:\n„5. § (1) A díj.\nA Kormány a "
           "díjat évente "
           "felülvizsgálja.”\n",
           NULL, "explicit", 0);
    /* an act's own annex heading closes an open quotation */
    expect("an act's own annex heading (placeholder number)",
           "1. § A Számlaképtv. 6. melléklete helyébe a 7. melléklet lép.\n7. melléklet a 2014. "
           "évi … törvényhez\n"
           "„6. melléklet a 2013. évi CLXXXVIII. törvényhez\nA B\n8. melléklet a 2014. évi … "
           "törvényhez\nC D\n",
           "TV/2014/11", "own_annex", 0);
    expect("an act's own annex heading (its own number)",
           "1. § A Kttv. 1. melléklete helyébe a 2. melléklet lép.\n„1. melléklet a 2011. évi "
           "CXCIX. törvényhez\nA B\n"
           "3. melléklet a 2015. évi LXXVI. törvényhez\nC D\n",
           "TV/2015/76", "own_annex", 0);
    expect("another act's annex heading is quoted wording",
           "1. § A Kttv. 1. melléklete helyébe a 2. melléklet lép.\n„1. melléklet a 2011. évi "
           "CXCIX. törvényhez\nA B\n"
           "3. melléklet a 2015. évi LXXVII. törvényhez\nC D”\n",
           "TV/2015/76", "explicit", 0);
    /* a short name ending in a period at a line end ends no clause */
    expect("an abbreviation's period ends no clause",
           "7. § (7) A közszolgáltatásról szóló 2012. évi XC. törvény (a továbbiakban: Ksktv.) 3. "
           "§-a a következő "
           "rendelkezéssel egészül ki:\n„l) a szabályokat.\"\n(8) A Ksktv.\na) 8. §-a a „x” "
           "szövegrész helyett a "
           "„y” szöveggel lép hatályba.\n",
           NULL, "structural,explicit,explicit", 0);
}

static void test_titles_and_wrapped_references(void) {
    /* an instruction naming its act by a title in lowercase, inside a
     * quotation a misprinted mark opened: a gap */
    expect("an instruction with a lowercase title inside a quotation",
           "1. § Az R. 1. melléklete helyébe a következő melléklet lép:\n„1. melléklet\nA "
           "B”\n„\n\nA távhőszolgáltatási "
           "támogatásról szóló 51/2011. (IX. 30.) NFM rendelet 1. melléklet 1. pontja\nhelyébe az "
           "alábbi rendelkezés "
           "lép:\n„1. Új pont.”\n",
           NULL, "explicit,explicit", 1);
    /* "2. számú mellékletében" on the next line continues the clause, so the
     * line reads as the next own instruction and the quotation closes before it */
    expect("a numbered reference wrapped onto the next line continues the clause",
           "1. § Az R. 1. melléklete helyébe a következő melléklet lép:\n„\nA B\n1. A Kecskemét "
           "fejlesztéséről szóló "
           "192/2008. (VII. 30.) Korm. rendelet\n2. számú mellékletében foglalt táblázat 3. sora "
           "helyébe a következő "
           "sor lép:\nC D”\n",
           NULL, "structural", 0);
}

static void *fail_alloc(void *ctx, size_t n);
static void *fail_realloc(void *ctx, void *p, size_t n);
static void fail_free(void *ctx, void *p);
static int budget;

static void *fail_alloc(void *ctx, size_t n) {
    (void)ctx;
    return budget-- > 0 ? malloc(n ? n : 1) : NULL;
}

static void *fail_realloc(void *ctx, void *p, size_t n) {
    (void)ctx;
    return budget-- > 0 ? realloc(p, n ? n : 1) : NULL;
}

static void fail_free(void *ctx, void *p) {
    (void)ctx;
    free(p);
}

static void test_allocation_failures(void) {
    static const char text[] = "1. § Az egyes adókról szóló 2010. évi I. törvény (a továbbiakban: "
                               "Atv.) 5. §-a helyébe a következő "
                               "rendelkezés lép:\n„5. § (1) A díj.\n(2) Az Atv. 7. § (3) "
                               "bekezdésében az „x” szövegrész helyébe az „y” "
                               "szöveg lép.”\n";
    cik_alloc ok;
    cik_alloc_init(&ok, NULL);
    qt_quotes want;
    if (cik_quote_build(&ok, (const unsigned char *)text, strlen(text), NULL, &want)) {
        EXPECT(0, "allocation: the reference parse failed");
        return;
    }
    for (int b = 0; b < 100; b++) {
        cik_allocator pub = {sizeof pub, NULL, fail_alloc, fail_realloc, fail_free};
        cik_alloc fa;
        cik_alloc_init(&fa, &pub);
        qt_quotes q;
        budget = b;
        cik_status st = cik_quote_build(&fa, (const unsigned char *)text, strlen(text), NULL, &q);
        if (st == CIK_OK) {
            EXPECT(q.n == want.n && q.ng == want.ng, "budget %d: %zu/%zu, want %zu/%zu", b, q.n,
                   q.ng, want.n, want.ng);
            cik_quote_free(&fa, &q);
            break;
        }
        EXPECT(st == CIK_ERROR_OUT_OF_MEMORY && q.n == 0 && q.q == NULL && q.g == NULL,
               "budget %d: status %d", b, (int)st);
    }
    cik_quote_free(&ok, &want);
}

int main(void) {
    test_explicit();
    test_recovered();
    test_gaps();
    test_review_2026_12_15();
    test_titles_and_wrapped_references();
    test_allocation_failures();
    if (failures) {
        fprintf(stderr, "test_quote: %d failure(s)\n", failures);
        return 1;
    }
    printf("test_quote: ok\n");
    return 0;
}
