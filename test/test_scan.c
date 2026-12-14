/*
 * Behavioural tests of the scanner (C1 instruments, C2 units, C3 abbreviations,
 * short titles, self-references and carrying) and its failure boundaries.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cik.h"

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

static cik_context *ctx;

/* Scans text (with an optional context instrument and date) and checks the
 * citations against "span|targets" expectations: targets separated by ';', a
 * range written "from..to"; a target starting with '?' means partial, a '~'
 * before the targets ambiguous (every reading's targets in turn), no targets
 * unresolved, otherwise resolved. */
static void expect_scan_with(const cik_context *cx, const char *context, const char *date,
                             const char *text, size_t n, const char *const *want) {
    cik_result *r = NULL;
    cik_scan_options o = CIK_SCAN_OPTIONS_INIT;
    o.instrument = context;
    o.date = date;
    cik_status st = cik_scan(cx, text, strlen(text), &o, &r);
    EXPECT(st == CIK_OK, "scan failed: %s", cik_last_error());
    if (st)
        return;
    EXPECT(cik_result_count(r) == n, "%s: %zu citations, expected %zu", text, cik_result_count(r),
           n);
    for (size_t i = 0; i < n && i < cik_result_count(r); i++) {
        const cik_citation *c = cik_result_get(r, i);
        const char *bar = strchr(want[i], '|');
        size_t span_len = (size_t)(bar - want[i]);
        EXPECT(c->end - c->start == span_len && memcmp(text + c->start, want[i], span_len) == 0,
               "%s: citation %zu is '%.*s', expected '%.*s'", text, i, (int)(c->end - c->start),
               text + c->start, (int)span_len, want[i]);
        /* Render the citation's targets in the expectation syntax. */
        char got[1024] = "";
        size_t len = 0;
        for (size_t t = 0; t < c->target_count; t++)
            len += (size_t)snprintf(got + len, sizeof got - len, "%s%s%s%s", t ? ";" : "",
                                    c->targets[t].from, c->targets[t].to ? ".." : "",
                                    c->targets[t].to ? c->targets[t].to : "");
        const char *addr = bar + 1;
        cik_citation_status want_status = !*addr         ? CIK_UNRESOLVED
                                          : *addr == '~' ? CIK_AMBIGUOUS
                                          : *addr == '?' ? CIK_PARTIAL
                                                         : CIK_RESOLVED;
        if (*addr == '~')
            addr++;
        EXPECT(c->reading_count == (c->status == CIK_AMBIGUOUS ? c->reading_count
                                    : c->target_count          ? 1u
                                                               : 0u) &&
                   (c->status != CIK_AMBIGUOUS ||
                    (c->reading_count > 1 && c->target_count % c->reading_count == 0)),
               "%s: citation %zu has %zu readings of %zu targets", text, i, c->reading_count,
               c->target_count);
        EXPECT(strcmp(got, addr) == 0 && c->status == want_status,
               "%s: citation %zu is %s [%u], expected %s [%u]", text, i, got, c->status, addr,
               want_status);
    }
    cik_result_free(r);
}

#define SCAN_AT(context, date, text, ...)                                                          \
    do {                                                                                           \
        static const char *const want_[] = {__VA_ARGS__};                                          \
        expect_scan_with(ctx, context, date, text, sizeof want_ / sizeof want_[0], want_);         \
    } while (0)

#define SCAN_CTX(context, text, ...) SCAN_AT(context, NULL, text, __VA_ARGS__)
#define SCAN(text, ...) SCAN_AT(NULL, NULL, text, __VA_ARGS__)

static void expect_none_at(const char *context, const char *date, const char *text) {
    expect_scan_with(ctx, context, date, text, 0, NULL);
}

static void expect_none_ctx(const char *context, const char *text) {
    expect_none_at(context, NULL, text);
}

/* The basis of citation i of text. */
static void expect_basis(const char *context, const char *date, const char *text, size_t i,
                         cik_basis want) {
    cik_result *r = NULL;
    cik_scan_options o = CIK_SCAN_OPTIONS_INIT;
    o.instrument = context;
    o.date = date;
    EXPECT(cik_scan(ctx, text, strlen(text), &o, &r) == CIK_OK, "scan failed");
    const cik_citation *c = cik_result_get(r, i);
    EXPECT(c && c->basis == want, "%s: citation %zu has basis %u, expected %u", text, i,
           c ? c->basis : 99u, want);
    cik_result_free(r);
}

static void expect_none(const char *text) {
    expect_none_ctx(NULL, text);
}

static void test_instruments(void) {
    SCAN("A Polgári Törvénykönyvről szóló 2013. évi V. törvény szerint",
         "2013. évi V. törvény|TV/2013/5");
    SCAN("a 2011. évi CXCV. törvényben", "2011. évi CXCV. törvényben|TV/2011/195");
    SCAN("A 2004. évi CIX. törvénnyel kihirdetett", "2004. évi CIX. törvénnyel|TV/2004/109");
    SCAN("A 338/2011. (XII. 29.) Korm. rendelet szerint",
         "338/2011. (XII. 29.) Korm. rendelet|R/2011/KORM/338");
    SCAN("A 338/2011.(XII.29.) Korm. rendelet",
         "338/2011.(XII.29.) Korm. rendelet|R/2011/KORM/338");
    SCAN("90/2026. (V. 13.)\nKorm. rendelet", "90/2026. (V. 13.)\nKorm. rendelet|R/2026/KORM/90");
    SCAN("Az egészségügyi miniszter 13/2026. (XII. 7.) EüM rendelete",
         "13/2026. (XII. 7.) EüM rendelete|R/2026/EUM/13");
    SCAN("A miniszter 27/2026. (XII. 11.) AÉM rendelete",
         "27/2026. (XII. 11.) AÉM rendelete|R/2026/AEM/27");
    SCAN("1383/2026. (XI. 24.) Korm. határozathoz",
         "1383/2026. (XI. 24.) Korm. határozathoz|H/2026/KORM/1383");
    SCAN("a 14/2014. (V. 13.) AB határozat szerint", "14/2014. (V. 13.) AB határozat|H/2014/AB/14");
    SCAN("szóló 14/2025. (XI.15.) önkormányzati rendeletét",
         "14/2025. (XI.15.) önkormányzati rendeletét|");
    SCAN("az Alaptörvény alapján", "Alaptörvény|ALAPTV");
    SCAN("[29] Magyarország Alaptörvényének (a továbbiakban: Alaptörvény) rendelkezései",
         "Magyarország Alaptörvényének|ALAPTV"); /* a short title is not a citation */
    SCAN("az (EU) 2016/679 európai parlamenti és tanácsi rendelet alapján",
         "(EU) 2016/679 európai parlamenti és tanácsi rendelet|EU/32016R0679");
    SCAN("az (EU) 2019/1024 európai parlamenti és tanácsi irányelvet",
         "(EU) 2019/1024 európai parlamenti és tanácsi irányelvet|EU/32019L1024");
    SCAN("a 651/2014/EU bizottsági rendelet szerint",
         "651/2014/EU bizottsági rendelet|EU/32014R0651");
    SCAN("A 2011/83/EU európai parlamenti és tanácsi irányelv",
         "2011/83/EU európai parlamenti és tanácsi irányelv|EU/32011L0083");
    SCAN("A Büntetõ Törvénykönyvrõl szóló 1978. évi IV. törvény",
         "1978. évi IV. törvény|TV/1978/4");
    /* joint decrees: issuers joined by "–" or "-", then "együttes" */
    SCAN("szóló 9/2008. (IV. 10.)\nPM–SZMM együttes rendelet 1. §-ában",
         "9/2008. (IV. 10.)\nPM–SZMM együttes rendelet 1. §-ában|R/2008/PM-SZMM/9 § 1");
    SCAN("a 77/2009. (XII. 15.) KHEM–IRM–KvVM együttes rendelet szerint",
         "77/2009. (XII. 15.) KHEM–IRM–KvVM együttes rendelet|R/2009/KHEM-IRM-KVVM/77");
    SCAN("a 3/2010. (I. 5.) IM-BM együttes rendelete",
         "3/2010. (I. 5.) IM-BM együttes rendelete|R/2010/IM-BM/3");
    expect_none("a 3/2010. (I. 5.) IM–BM rendelet"); /* two issuers without "együttes" */
}

static void test_annexes_and_brackets(void) {
    /* the older annex style, "3. számú melléklete" */
    SCAN("Hatályát veszti a 118/2001. (VI. 30.) Korm. rendelet 3. számú melléklete.",
         "118/2001. (VI. 30.) Korm. rendelet 3. számú melléklete|R/2001/KORM/118 melleklet:3");
    SCAN("a 2012. évi I. törvény 6. számú mellékletében",
         "2012. évi I. törvény 6. számú mellékletében|TV/2012/1 melleklet:6");
    /* read additively: units it cannot address leave the instrument as it was,
     * resolved alone (the modern style keeps its rule: unresolved) */
    SCAN_CTX("TV/2013/200", "Az Szja tv. 1. számú melléklet 8. pont 8.28. alpontja helyébe",
             "Szja tv.|TV/1995/117");
    SCAN_CTX("TV/2013/200", "Az Szja tv. 1. melléklet 8. pont 8.28. alpontja helyébe",
             "Szja tv. 1. melléklet 8. pont|");
    SCAN("A 1595/2023. (XII. 21.) Korm. határozat [a továbbiakban: 1595/2023. (XII. 21.) Korm. "
         "határozat] 2. pont\n"
         "2.9. alpontja helyébe",
         "1595/2023. (XII. 21.) Korm. határozat|H/2023/KORM/1595");
    SCAN_CTX("TV/2011/193",
             "Az Szja tv. 72. § (4) bekezdés o) pontja, 1. számú melléklet 4.4. pontja helyébe",
             "Szja tv. 72. § (4) bekezdés o) pontja|TV/1995/117 § 72 (4) o)",
             "1. számú melléklet|");
    /* units after a bracketed short-title definition (the 2025–26 gazette) */
    SCAN("A 59/2007. (XII. 29.) EüM rendelet [a továbbiakban: 59/2007. (XII. 29.) EüM rendelet] 1. "
         "§ (4) "
         "bekezdése helyébe",
         "59/2007. (XII. 29.) EüM rendelet [a továbbiakban: 59/2007. (XII. 29.) EüM rendelet] 1. § "
         "(4) "
         "bekezdése|R/2007/EUM/59 § 1 (4)");
}

static void test_units(void) {
    /* sections, paragraphs, points, subpoints; suffixes on every level */
    SCAN("a 2011. évi CXCV. törvény 33. § (2) bekezdésében",
         "2011. évi CXCV. törvény 33. § (2) bekezdésében|TV/2011/195 § 33 (2)");
    SCAN("az 1988. évi I. törvény 48. § (3) bekezdés a) pont 24. alpontjában",
         "1988. évi I. törvény 48. § (3) bekezdés a) pont 24. alpontjában|TV/1988/1 § 48 (3) a) "
         "24.");
    SCAN("a 2011. évi CLXII. törvény 90. § h) pont ha) alpontja",
         "2011. évi CLXII. törvény 90. § h) pont ha) alpontja|TV/2011/162 § 90 h) ha)");
    SCAN("a 2012. évi I. törvény 68. §-ának (2) bekezdése",
         "2012. évi I. törvény 68. §-ának (2) bekezdése|TV/2012/1 § 68 (2)");
    SCAN("a 2013. évi V. törvény 6:519. §-a", "2013. évi V. törvény 6:519. §-a|TV/2013/5 § 6:519");
    SCAN("a 2012. évi I. törvény 12/A. §-a", "2012. évi I. törvény 12/A. §-a|TV/2012/1 § 12/A");
    SCAN("a 2011. évi CXCV. törvény 36. § (4c) bekezdés a) pontja",
         "2011. évi CXCV. törvény 36. § (4c) bekezdés a) pontja|TV/2011/195 § 36 (4c) a)");
    SCAN("a 2015. évi XLII. törvény 341. § (1) bekezdés 21. pont f ) alpontjában",
         "2015. évi XLII. törvény 341. § (1) bekezdés 21. pont f ) alpontjában|TV/2015/42 § 341 "
         "(1) 21. f)");
    SCAN("a 2013. évi V. törvény Hatodik Könyve",
         "2013. évi V. törvény Hatodik Könyve|TV/2013/5 konyv:6");
    /* lists and ranges, on one level and across chains */
    SCAN("a 2012. évi I. törvény 68. és 69. §-a",
         "2012. évi I. törvény 68. és 69. §-a|TV/2012/1 § 68;TV/2012/1 § 69");
    SCAN("a 2012. évi I. törvény 12–15. §-a",
         "2012. évi I. törvény 12–15. §-a|TV/2012/1 § 12..TV/2012/1 § 15");
    SCAN("a 2012. évi I. törvény 12/A–12/C. §-a",
         "2012. évi I. törvény 12/A–12/C. §-a|TV/2012/1 § 12/A..TV/2012/1 § 12/C");
    SCAN("a 2013. évi XXXIV. törvény 9. § a), b) és d)–g) pontjában",
         "2013. évi XXXIV. törvény 9. § a), b) és d)–g) pontjában|TV/2013/34 § 9 a);TV/2013/34 § 9 "
         "b);"
         "TV/2013/34 § 9 d)..TV/2013/34 § 9 g)");
    SCAN("a 2018. évi I. törvény 180. § (1) és\n(2) bekezdése",
         "2018. évi I. törvény 180. § (1) és\n(2) bekezdése|TV/2018/1 § 180 (1);TV/2018/1 § 180 "
         "(2)");
    SCAN("a 2020. évi CXXX. törvény 27. § (1) bekezdése és 70. § (2) bekezdés d) pontja szerint",
         "2020. évi CXXX. törvény 27. § (1) bekezdése és 70. § (2) bekezdés d) pontja|"
         "TV/2020/130 § 27 (1);TV/2020/130 § 70 (2) d)");
    SCAN("a 2017. évi I. törvény 116. § d) pontja és a 146. § (5) bekezdése",
         "2017. évi I. törvény 116. § d) pontja és a 146. § (5) bekezdése|TV/2017/1 § 116 "
         "d);TV/2017/1 § 146 (5)");
    SCAN("a 2018. évi CXXV. törvény 96. § (3) bekezdés b) pontjában, valamint c) pontjában",
         "2018. évi CXXV. törvény 96. § (3) bekezdés b) pontjában, valamint c) pontjában|"
         "TV/2018/125 § 96 (3) b);TV/2018/125 § 96 (3) c)");
    SCAN("a 2012. évi I. törvény 68. és 69. § (1) bekezdése",
         "2012. évi I. törvény 68. és 69. § (1) bekezdése|TV/2012/1 § 68 (1);TV/2012/1 § 69 (1)");
    SCAN("a 2012. évi I. törvény 21–28. § (1) bekezdése",
         "2012. évi I. törvény 21–28. § (1) bekezdése|"); /* a range above the last level */
    /* Alaptörvény and EU articles, annexes, resolutions' points */
    SCAN("az Alaptörvény IX. cikk (6) bekezdése és 23. cikke",
         "Alaptörvény IX. cikk (6) bekezdése és 23. cikke|ALAPTV cikk:IX (6);ALAPTV cikk:23");
    SCAN("az Alaptörvény B) cikk (1) bekezdése",
         "Alaptörvény B) cikk (1) bekezdése|ALAPTV cikk:B (1)");
    SCAN("[29] Magyarország Alaptörvényének (a továbbiakban: Alaptörvény) 25. cikk (3) bekezdése",
         "Magyarország Alaptörvényének (a továbbiakban: Alaptörvény) 25. cikk (3) bekezdése|ALAPTV "
         "cikk:25 (3)");
    SCAN("a 651/2014/EU bizottsági rendelet 2. cikk 122. pontja",
         "651/2014/EU bizottsági rendelet 2. cikk 122. pontja|EU/32014R0651 cikk:2 122.");
    SCAN("a 651/2014/EU bizottsági rendelet I. melléklete",
         "651/2014/EU bizottsági rendelet I. melléklete|EU/32014R0651 melleklet:I");
    SCAN("a 17/2026. (V. 9.) OGY határozat (a továbbiakban: OGY határozat) 1. pontja",
         "17/2026. (V. 9.) OGY határozat (a továbbiakban: OGY határozat) 1. pontja|H/2026/OGY/17 "
         "1.");
    SCAN("a 2006. évi CXXVII. törvény 5. mellékletének 24. pontjában",
         "2006. évi CXXVII. törvény 5. mellékletének 24. pontjában|TV/2006/127 melleklet:5 24.");
    SCAN("1. melléklet az 1383/2026. (XI. 24.) Korm. határozathoz\nSorszám",
         "1. melléklet az 1383/2026. (XI. 24.) Korm. határozathoz|H/2026/KORM/1383 melleklet:1");
    SCAN("„2. melléklet a 356/2007. (XII. 23.) Korm. rendelethez",
         "2. melléklet a 356/2007. (XII. 23.) Korm. rendelethez|R/2007/KORM/356 melleklet:2");
    SCAN("A 384/2016. (XII. 2.) Korm. rendelet 3. melléklet 6. pont 6.2. alpont 6.2.9. pontja",
         "384/2016. (XII. 2.) Korm. rendelet 3. melléklet 6. pont|"); /* deeper than the grammar */
    SCAN("a 14/2025. (XI.15.) önkormányzati rendelete 3. § (1) bekezdésének",
         "14/2025. (XI.15.) önkormányzati rendelete 3. § (1) bekezdésének|");
}

static void test_list_ends(void) {
    /* a preamble: the 10. § after a bare comma is the decree's own */
    SCAN("az 1995. évi LVII. törvény 45. § (7) bekezdés n) pontjában, a 10. § tekintetében",
         "1995. évi LVII. törvény 45. § (7) bekezdés n) pontjában|TV/1995/57 § 45 (7) n)",
         "10. §|? § 10");
    SCAN("az 1995. évi LVII. törvény 45. § (7) bekezdés n) pontjában, a 10. § és a 11. § "
         "tekintetében",
         "1995. évi LVII. törvény 45. § (7) bekezdés n) pontjában|TV/1995/57 § 45 (7) n)",
         "10. § és a 11. §|? § 10;? § 11");
    /* a list closed by a conjunction stays one citation */
    SCAN_CTX("TV/2026/73",
             "(3) A Megállapodás, a 2. §, a 3. §, valamint az 1. melléklet és a 2. melléklet "
             "hatálybalépése",
             "2. §, a 3. §, valamint az 1. melléklet és a 2. melléklet|"
             "TV/2026/73 § 2;TV/2026/73 § 3;TV/2026/73 melleklet:1;TV/2026/73 melleklet:2");
}

static void test_bare_units(void) {
    /* resolved to the context instrument, partial without one */
    SCAN_CTX("TV/2010/185", "annak a 212. § (7) bekezdése szerinti folyósításakor.",
             "212. § (7) bekezdése|TV/2010/185 § 212 (7)");
    SCAN("annak a 212. § (7) bekezdése szerinti folyósításakor.",
         "212. § (7) bekezdése|? § 212 (7)");
    SCAN_CTX("R/2026/AEM/27", "a 2. alcím tekintetében", "2. alcím|R/2026/AEM/27 alcim:2");
    SCAN_CTX("H/2026/KORM/1426", "az 1. mellékletben rögzített ütemezés",
             "1. mellékletben|H/2026/KORM/1426 melleklet:1");
    /* the context must have such units: an act has no articles */
    SCAN_CTX("TV/2010/185", "a XV. cikk (2) bekezdése szerint",
             "XV. cikk (2) bekezdése|? cikk:XV (2)");
    /* an instrument named earlier in the sentence: partial, not the context */
    SCAN_CTX(
        "TV/2011/162",
        "a 2019. évi CIX. törvénnyel (a továbbiakban: Módtv.) megállapított 3. § (4) bekezdését",
        "2019. évi CIX. törvénnyel|TV/2019/109", "3. § (4) bekezdését|? § 3 (4)");
    SCAN_CTX("R/2011/KORM/1", "A PM6. rendelet\n1. 3. § (1) bekezdés g) pontjában a szöveg",
             "3. § (1) bekezdés g) pontjában|? § 3 (1) g)");
    /* ... but not across a sentence end; "vö." does not end one */
    SCAN_CTX("TV/2012/1", "A 2013. évi V. törvény szerint jár el. A 12. § szerint",
             "2013. évi V. törvény|TV/2013/5", "12. §|TV/2012/1 § 12");
    SCAN_CTX("TV/2012/1", "A 2013. évi V. törvény, vö. a 12. § szerint",
             "2013. évi V. törvény|TV/2013/5", "12. §|? § 12"); /* not list material */
    /* a type word names an unknown instrument */
    SCAN_CTX("TV/2012/1", "rendelet 22., 32. és 53. cikke szerinti",
             "22., 32. és 53. cikke|? cikk:22;? cikk:32;? cikk:53");
    /* amendment items after a label */
    SCAN("b)\n8/B. § (1) bekezdésében a szöveg", "8/B. § (1) bekezdésében|? § 8/B (1)");
}

static void test_not_units(void) {
    /* units after an abbreviation that declined them are not reported alone */
    expect_none_ctx("TV/2012/1", "a Ptk.-ban 5. §-a szerint");
    expect_none_ctx("TV/2012/1", "Xyztv. 5. §-a szerint"); /* unknown, no article */
    /* headings and labels */
    expect_none_ctx("TV/2012/1", "41. § (1) A 30 év alatti anya");
    expect_none_ctx("TV/2012/1", "„29. § (1) Ha a kormánytisztviselő");
    expect_none_ctx("TV/2012/1", "szöveg lép.\n68. §\n(1) A munkáltató");
    expect_none_ctx("TV/2012/1", "(2) A munkáltató a felmondást köteles megindokolni.");
    expect_none_ctx("TV/2012/1", "a (2) bekezdésben foglalt");
    expect_none_ctx("TV/2012/1", "a szerződés 3. pontja");
    /* units an amendment inserts; budget chapters */
    expect_none_ctx("TV/2012/1", "a következő 12/A. §-sal egészül ki");
    expect_none_ctx("TV/2025/69", "fejezet, 20. Fejezeti kezelésű előirányzatok cím");
    /* not unit words */
    expect_none_ctx("TV/2012/1", "a 3. pontosan meghatározott");
    expect_none_ctx("TV/2012/1", "A § jelet a szöveg nem használja.");
}

static void test_abbreviations(void) {
    /* the table, by the document's date */
    SCAN_AT(NULL, "2024-05-10", "Az Mt. 68. § (2) bekezdés b) pontja szerint",
            "Mt. 68. § (2) bekezdés b) pontja|TV/2012/1 § 68 (2) b)");
    SCAN_AT(NULL, "2010-09-01", "A Ptk. 339. § (1) bekezdése szerint",
            "Ptk. 339. § (1) bekezdése|TV/1959/4 § 339 (1)");
    SCAN_AT(NULL, "2024-05-10", "A Ptk. 6:519. §-a és a 6:520. §-a, valamint az Mt. 5. §-a",
            "Ptk. 6:519. §-a és a 6:520. §-a|TV/2013/5 § 6:519;TV/2013/5 § 6:520",
            "Mt. 5. §-a|TV/2012/1 § 5");
    SCAN_AT(NULL, "2026-11-30", "Az Áfa tv. 268. §-a szerint",
            "Áfa tv. 268. §-a|TV/2007/127 § 268");
    SCAN_AT(NULL, "2026-12-02", "„(3a) A Tao. törvény 22/B. § (6) bekezdés b) pontja szerinti",
            "Tao. törvény 22/B. § (6) bekezdés b) pontja|TV/1996/81 § 22/B (6) b)");
    SCAN_AT(NULL, "2026-11-24", "a Kvtv. 1. melléklet LXV. Bethlen Gábor Alap fejezet",
            "Kvtv. 1. melléklet|TV/2025/69 melleklet:1"); /* the budget act of the year */
    SCAN_AT(NULL, "2024-05-10", "A Ptk. Hatodik Könyve", "Ptk. Hatodik Könyve|TV/2013/5 konyv:6");
    SCAN_AT(NULL, "2026-12-09", "(lásd: Kbftv. 32. §).", "Kbftv. 32. §|TV/2014/16 § 32");
    /* without a date: every entry; the units narrow the Ptk. */
    SCAN("A Ptk. 6:519. §-a szerint", "Ptk. 6:519. §-a|TV/2013/5 § 6:519");
    SCAN("A Ptk. 339. §-a szerint", "Ptk. 339. §-a|TV/1959/4 § 339");
    SCAN("A Btk. 370. §-a szerint", "Btk. 370. §-a|~TV/1978/4 § 370;TV/2012/100 § 370");
    SCAN_AT(NULL, "2026-11-30", "Az Szt. 177. §-a szerint",
            "Szt. 177. §-a|~TV/1993/3 § 177;TV/1993/76 § 177;TV/1995/33 § 177;TV/2000/100 § 177");
    /* alone: a citation of the instrument when it resolves */
    SCAN_AT(NULL, "2026-11-30", "Ez a törvény – az Art.-vel együtt – szolgálja.",
            "Art.-vel|TV/2017/150");
    SCAN_AT(NULL, "2026-12-09", "A pénzügyminiszter a Tpt. módosításával érvel.",
            "Tpt.|TV/2001/120");
    expect_none_at(NULL, "2026-11-30", "az Szt. szerint jár el"); /* ambiguous alone */
    expect_none_at(NULL, NULL, "a Kr. u. 1000 körül");
    /* unknown: partial with units after an article; never alone */
    SCAN("Az adatkezelés a GDPR 6. cikke szerint jogszerű.", "GDPR 6. cikke|? cikk:6");
    SCAN("A Xyztv. 5. §-a szerint", "Xyztv. 5. §-a|? § 5");
    SCAN("a TÉKA 11. § (1) bekezdésének tárgya", "TÉKA 11. § (1) bekezdésének|? § 11 (1)");
    SCAN("A Korm. rendelet 5. §-a szerint", "Korm. rendelet 5. §-a|? § 5");
    expect_none("A GDPR szerint jogszerű.");
    /* Roman numerals are unit labels, not abbreviations */
    SCAN("az Alaptörvény I. cikk (3) bekezdése szerint",
         "Alaptörvény I. cikk (3) bekezdése|ALAPTV cikk:I (3)");
    expect_basis(NULL, "2024-05-10", "Az Mt. 68. §-a", 0, CIK_BASIS_TABLE);
    expect_basis(NULL, "2024-05-10", "A Xyztv. 5. §-a", 0, CIK_BASIS_NONE);
}

static void test_short_titles(void) {
    /* defined in the text, then used; the definition wins over the table */
    SCAN_AT(NULL, "2024-05-10",
            "A fogyasztóvédelemről szóló 1997. évi CLV. törvény (a továbbiakban: Fgytv.) hatálya "
            "kiterjed "
            "a szerződésre. Az Fgytv. 17/A. § (1) bekezdése szerint",
            "1997. évi CLV. törvény|TV/1997/155",
            "Fgytv. 17/A. § (1) bekezdése|TV/1997/155 § 17/A (1)");
    SCAN_AT(NULL, "2026-11-30",
            "a 2000. évi C. törvény (a továbbiakban: Szt.) szerint. Az Szt. 177. §-a szerint",
            "2000. évi C. törvény|TV/2000/100", "Szt. 177. §-a|TV/2000/100 § 177");
    expect_basis(NULL, "2026-11-30",
                 "a 2000. évi C. törvény (a továbbiakban: Szt.) szerint. Az Szt. 177. §-a", 1,
                 CIK_BASIS_DEFINITION);
    /* units after the definition belong to the instrument */
    SCAN("a 2010. évi CLXXXV. törvény (a továbbiakban: Mttv.) 108. § (1) bekezdése. Az Mttv. 212. "
         "§-a",
         "2010. évi CLXXXV. törvény (a továbbiakban: Mttv.) 108. § (1) bekezdése|TV/2010/185 § 108 "
         "(1)",
         "Mttv. 212. §-a|TV/2010/185 § 212");
    /* the latest definition before the use wins */
    SCAN("A 2001. évi I. törvény (a továbbiakban: Xtv.) és a 2002. évi II. törvény (a "
         "továbbiakban: Xtv.) "
         "szerint. Az Xtv. 3. §-a",
         "2001. évi I. törvény|TV/2001/1", "2002. évi II. törvény|TV/2002/2",
         "Xtv. 3. §-a|TV/2002/2 § 3");
    /* a definition of something else: the name is unknown, not the table's */
    SCAN("A Polgári Törvénykönyv (a továbbiakban: Ptk.) szerint. A Ptk. 6:519. §-a szerint",
         "Ptk. 6:519. §-a|? § 6:519");
    expect_none("A Nemzeti Adatvédelmi és Információszabadság Hatóság (a továbbiakban: Hatóság) a "
                "bejelentést kivizsgálja.");
    /* "együtt" names several: not recorded */
    SCAN("A 2001. évi I. törvény és a 2002. évi II. törvény (a továbbiakban együtt: Xtv.) szerint. "
         "A Xtv. 3. §-a",
         "2001. évi I. törvény|TV/2001/1", "2002. évi II. törvény|TV/2002/2", "Xtv. 3. §-a|? § 3");
    /* a numbered short title */
    SCAN(
        "a 232/1996. (XII. 26.) Korm. rendelet (a továbbiakban: 232/1996. Korm. rendelet) szerint. "
        "(5) A 232/1996. Korm. rendelet a 4. §-t követően",
        "232/1996. (XII. 26.) Korm. rendelet|R/1996/KORM/232",
        "232/1996. Korm. rendelet|R/1996/KORM/232", "4. §-t|R/1996/KORM/232 § 4");
}

static void test_self_references(void) {
    SCAN_CTX("TV/2012/1", "E törvény 12. § (3) bekezdése alapján",
             "E törvény 12. § (3) bekezdése|TV/2012/1 § 12 (3)");
    SCAN("E törvény 12. § (3) bekezdése alapján", "E törvény 12. § (3) bekezdése|? § 12 (3)");
    SCAN_CTX("TV/2012/1", "Az e törvény 2. mellékletében foglalt",
             "e törvény 2. mellékletében|TV/2012/1 melleklet:2");
    SCAN_CTX("R/2011/KORM/1", "Az e rendelet 3. §-a szerint",
             "e rendelet 3. §-a|R/2011/KORM/1 § 3");
    SCAN_CTX("R/2011/KORM/1", "E törvény 12. §-a szerint",
             "E törvény 12. §-a|? § 12"); /* not an act */
    SCAN_CTX("EU/32016R0679", "a jelen rendelet 6. cikke",
             "jelen rendelet 6. cikke|EU/32016R0679 cikk:6");
    expect_none_ctx("TV/2012/1", "Ez a törvény a kihirdetését követő napon lép hatályba.");
    expect_none_ctx("TV/2012/1", "E törvény alkalmazásában vállalkozás a társaság.");
    expect_basis("TV/2012/1", NULL, "E törvény 12. §-a", 0, CIK_BASIS_CONTEXT);
}

static void test_carrying(void) {
    /* articles carry across free text; braced asides keep the clause */
    SCAN("Az Alaptörvény XV. cikk (1) bekezdése szerinti szabály, illetve a XV. cikk (2) bekezdése "
         "szerinti tilalom",
         "Alaptörvény XV. cikk (1) bekezdése|ALAPTV cikk:XV (1)",
         "XV. cikk (2) bekezdése|ALAPTV cikk:XV (2)");
    SCAN("az Alaptörvény I. cikk (3) bekezdése szerinti teszt {14/2014. (V. 13.) AB határozat, "
         "Indokolás [32]; "
         "vö. a 42/2012. (XII. 20.) AB határozat szerint a XV. cikk (2) bekezdése",
         "Alaptörvény I. cikk (3) bekezdése|ALAPTV cikk:I (3)",
         "14/2014. (V. 13.) AB határozat|H/2014/AB/14",
         "42/2012. (XII. 20.) AB határozat|H/2012/AB/42",
         "XV. cikk (2) bekezdése|ALAPTV cikk:XV (2)");
    expect_basis(NULL, NULL, "Az Alaptörvény XV. cikke szerint, illetve a XVI. cikk szerint", 1,
                 CIK_BASIS_CARRIED);
    /* sections carry across list material only */
    SCAN_AT(NULL, "2026-11-30",
            "Hatályát veszti a Tpt. a) 21. § (2) bekezdés c) pontja, b) 215. § (1) bekezdése.",
            "Tpt.|TV/2001/120", "21. § (2) bekezdés c) pontja|TV/2001/120 § 21 (2) c)",
            "215. § (1) bekezdése|TV/2001/120 § 215 (1)");
    SCAN("A 2012. évi I. törvény a 12. §-t követően a következő 12/A. §-sal egészül ki:",
         "2012. évi I. törvény|TV/2012/1", "12. §-t|TV/2012/1 § 12");
    SCAN("az MRP tv. szerinti program szervezetében a 15. § (3) bekezdése szerint",
         "MRP tv.|TV/1992/44", "15. § (3) bekezdése|? § 15 (3)");
    /* never across amendment wording, a legal basis, a preamble, a quote */
    SCAN_CTX(
        "TV/2011/162",
        "a 2019. évi CIX. törvénnyel (a továbbiakban: Módtv.) megállapított 3. § (4) bekezdését",
        "2019. évi CIX. törvénnyel|TV/2019/109", "3. § (4) bekezdését|? § 3 (4)");
    SCAN("a 2019. évi CIX. törvény által módosított 90. § szerint",
         "2019. évi CIX. törvény|TV/2019/109", "90. §|? § 90");
    SCAN("a 2011. évi C. törvény 36. § (5) bekezdése alapján jogosult a 4. § (3) bekezdésében "
         "meghatározott",
         "2011. évi C. törvény 36. § (5) bekezdése|TV/2011/100 § 36 (5)",
         "4. § (3) bekezdésében|? § 4 (3)");
    SCAN("a 94/2018. (V. 22.) Korm. rendelet 92. § (1) bekezdés 2. pontjában meghatározott "
         "feladatkörömben "
         "eljárva, az 1. § (2) bekezdése, valamint a 2. melléklet tekintetében",
         "94/2018. (V. 22.) Korm. rendelet 92. § (1) bekezdés 2. pontjában|R/2018/KORM/94 § 92 (1) "
         "2.",
         "1. § (2) bekezdése|? § 1 (2)", "2. melléklet|? melleklet:2");
    SCAN_AT(NULL, "2026-12-11",
            "Az Mttv. 212. §-a helyébe a következő rendelkezés lép: „A 3. § szerint",
            "Mttv. 212. §-a|TV/2010/185 § 212", "3. §|? § 3");
    /* an unknown instrument in between, or a name right before the unit */
    SCAN_AT(NULL, "2011-12-29",
            "A Korm.r. melléklete emellett az Alkotmány 59. § (1) bekezdését is sérti",
            "59. § (1) bekezdését|? § 59 (1)");
    SCAN("az (EU) 2023/2831 bizottsági rendelet, c) az Európai Unió működéséről szóló szerződés "
         "107. cikke",
         "(EU) 2023/2831 bizottsági rendelet|EU/32023R2831", "107. cikke|? cikk:107");
    /* annexes and structure units are not carried */
    SCAN("A 2012. évi I. törvény szerint, illetve a 2. melléklet szerint",
         "2012. évi I. törvény|TV/2012/1", "2. melléklet|? melleklet:2");
    /* with a context that also has such units, both are readings */
    SCAN_CTX("TV/2012/1", "A 2016. évi CL. törvény a 12. §-t követően",
             "2016. évi CL. törvény|TV/2016/150", "12. §-t|~TV/2016/150 § 12;TV/2012/1 § 12");
    SCAN_CTX("TV/2012/1",
             "A 2013. évi V. törvény a 12. §-t követően", /* no plain § in the 2013 Ptk. */
             "2013. évi V. törvény|TV/2013/5", "12. §-t|TV/2012/1 § 12");
    SCAN_AT("TV/2012/1", "2024-05-10",
            "A Ptk. a 6:519. §-t követően", /* the numbering rules the context out */
            "Ptk.|TV/2013/5", "6:519. §-t|TV/2013/5 § 6:519");
    /* not across a sentence or a clause */
    SCAN_CTX("TV/2012/1", "az Alaptörvény 9. cikke alapján eljárva; a XV. cikk szerint",
             "Alaptörvény 9. cikke|ALAPTV cikk:9", "XV. cikk|? cikk:XV");
}

static void test_abbreviation_options(void) {
    /* the caller's entries replace the built-in ones per abbreviation */
    cik_abbreviation add[] = {{"Mt.", "TV/1992/22", NULL, NULL},
                              {"Xyztv.", "TV/2020/5", "2020-01-01", NULL}};
    cik_options o = CIK_OPTIONS_INIT;
    o.abbreviations = add;
    o.abbreviation_count = 2;
    cik_context *c2 = NULL;
    EXPECT(cik_context_create(&o, &c2) == CIK_OK, "create with abbreviations: %s",
           cik_last_error());
    static const char *const w1[] = {"Mt. 5. §-a|TV/1992/22 § 5", "Xyztv. 3. §|TV/2020/5 § 3",
                                     "Ptk. 6:519. §|TV/2013/5 § 6:519"};
    expect_scan_with(c2, NULL, "2024-05-10", "Az Mt. 5. §-a, a Xyztv. 3. § és a Ptk. 6:519. §", 3,
                     w1);
    static const char *const w2[] = {"Xyztv. 3. §|? § 3"};
    expect_scan_with(c2, NULL, "2019-05-10", "A Xyztv. 3. § szerint", 1, w2); /* not yet valid */
    cik_context_free(c2);
    /* without the built-in table */
    o.abbreviation_flags = CIK_ABBREVIATIONS_NO_BUILTIN;
    EXPECT(cik_context_create(&o, &c2) == CIK_OK, "create without the built-in table");
    static const char *const w3[] = {"Ptk. 6:519. §|? § 6:519"};
    expect_scan_with(c2, NULL, "2024-05-10", "A Ptk. 6:519. § szerint", 1, w3);
    cik_context_free(c2);
    /* entries are folded as the text is: a no-break space, õ; leap days */
    cik_abbreviation folded[] = {{"Áfa\xC2\xA0Xtv.", "TV/2020/6", NULL, NULL},
                                 {"Kõtv.", "TV/2020/7", "2024-02-29", "2400-02-29"}};
    o = (cik_options)CIK_OPTIONS_INIT;
    o.abbreviations = folded;
    o.abbreviation_count = 2;
    EXPECT(cik_context_create(&o, &c2) == CIK_OK, "create with folded entries: %s",
           cik_last_error());
    static const char *const wf[] = {"Áfa Xtv. 2. §|TV/2020/6 § 2", "Kőtv. 4. §|TV/2020/7 § 4"};
    expect_scan_with(c2, NULL, "2024-05-10", "Az Áfa Xtv. 2. §, a Kőtv. 4. §", 2, wf);
    cik_context_free(c2);
    /* invalid entries */
    cik_abbreviation bad[][1] = {{{"Mt.", "TV 2012", NULL, NULL}},
                                 {{"", "TV/2012/1", NULL, NULL}},
                                 {{"Mt.", "TV/2012/1", "2012-13-01", NULL}},
                                 {{NULL, "TV/2012/1", NULL, NULL}},
                                 {{"Mt.", "TV/2012/1", "2013-01-01", "2012-01-01"}},
                                 /* not calendar dates */
                                 {{"Mt.", "TV/2012/1", "2023-02-29", NULL}},
                                 {{"Mt.", "TV/2012/1", NULL, "1900-02-29"}},
                                 {{"Mt.", "TV/2012/1", "2023-04-31", NULL}},
                                 /* entries the scanner could never match (2026-12-13 audit) */
                                 {{"kbt.", "TV/2012/1", NULL, NULL}},
                                 {{"Ab Cd Ef Gh.", "TV/2012/1", NULL, NULL}},
                                 {{"Xy:", "TV/2012/1", NULL, NULL}},
                                 {{"Xy.-vel", "TV/2012/1", NULL, NULL}},
                                 {{" Xy.", "TV/2012/1", NULL, NULL}},
                                 {{"Xy.  tv.", "TV/2012/1", NULL, NULL}},
                                 {{"Xy. ", "TV/2012/1", NULL, NULL}},
                                 {{"12/2020.", "TV/2012/1", NULL, NULL}}};
    for (size_t k = 0; k < sizeof bad / sizeof bad[0]; k++) {
        o = (cik_options)CIK_OPTIONS_INIT;
        o.abbreviations = bad[k];
        o.abbreviation_count = 1;
        c2 = (cik_context *)&o;
        EXPECT(cik_context_create(&o, &c2) == CIK_ERROR_INVALID_ARGUMENT && c2 == NULL,
               "bad entry %zu", k);
    }
    o = (cik_options)CIK_OPTIONS_INIT;
    o.abbreviation_count = 1; /* NULL array */
    EXPECT(cik_context_create(&o, &c2) == CIK_ERROR_INVALID_ARGUMENT, "NULL abbreviations");
    o = (cik_options)CIK_OPTIONS_INIT;
    o.abbreviation_flags = 8;
    EXPECT(cik_context_create(&o, &c2) == CIK_ERROR_INVALID_ARGUMENT, "unknown flag");
    /* a caller built before C3: options end before the abbreviations */
    o = (cik_options)CIK_OPTIONS_INIT;
    o.struct_size = offsetof(cik_options, abbreviations);
    o.abbreviation_count = 5; /* beyond struct_size: ignored */
    EXPECT(cik_context_create(&o, &c2) == CIK_OK, "pre-C3 struct_size");
    static const char *const w4[] = {"Mt. 5. §-a|TV/2012/1 § 5"};
    expect_scan_with(c2, NULL, "2024-05-10", "Az Mt. 5. §-a", 1, w4);
    cik_context_free(c2);
    /* the scan date */
    cik_result *r = NULL;
    cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
    const char *dates[] = {"2024-5-10", "2024-05-32", "20240510",  "2024-00-10",
                           "x",         "2023-02-29", "2024-06-31"};
    for (size_t k = 0; k < sizeof dates / sizeof dates[0]; k++) {
        so.date = dates[k];
        EXPECT(cik_scan(ctx, "a", 1, &so, &r) == CIK_ERROR_INVALID_ARGUMENT && r == NULL, "date %s",
               dates[k]);
    }
}

static void test_negatives(void) {
    expect_none("A 2013. évi beszámolót a közgyűlés elfogadta.");
    expect_none("M A G Y A R K Ö Z L Ö N Y • 2026. évi 175. szám");
    expect_none("A 2013. évi V. számú határozat nem jogszabály.");
    expect_none("A 2013. évi IIII. törvény"); /* not a canonical numeral */
    expect_none("az alaptörvény-ellenesség és az Alaptörvény-ellenes rendelkezés");
    expect_none("12/2026. (XIII. 5.) Korm. rendelet"); /* no thirteenth month */
    expect_none("Az 1990-es években 15 új törvényt fogadtak el.");
    expect_none("a 2023. évi szám 12/2025-ös ügyirata");
    expect_none("x2013. évi V. törvény"); /* not at a word boundary */
}

static void test_offsets_are_original_bytes(void) {
    /* Non-breaking spaces and en dashes are folded in the view; spans must
     * still index the caller's bytes. */
    const char *t = "Lásd: 2013.\xC2\xA0"
                    "évi\xC2\xA0V. törvény.";
    cik_result *r = NULL;
    EXPECT(cik_scan(ctx, t, strlen(t), NULL, &r) == CIK_OK, "scan failed");
    EXPECT(cik_result_count(r) == 1, "expected one citation");
    const cik_citation *c = cik_result_get(r, 0);
    if (c) {
        EXPECT(c->start == 7, "start %zu", c->start);
        EXPECT(c->end == strlen(t) - 1, "end %zu", c->end);
    }
    EXPECT(cik_result_get(r, 1) == NULL, "out-of-range get must be NULL");
    cik_result_free(r);
}

/* An allocator that fails after a budget of calls, to reach every
 * out-of-memory path. */
static size_t budget;

static void *fail_alloc(void *c, size_t n) {
    (void)c;
    return budget-- ? malloc(n ? n : 1) : NULL;
}

static void *fail_realloc(void *c, void *p, size_t n) {
    (void)c;
    return budget-- ? realloc(p, n ? n : 1) : NULL;
}

static void fail_free(void *c, void *p) {
    (void)c;
    free(p);
}

static void test_errors(void) {
    cik_result *r = (cik_result *)&r;
    EXPECT(cik_scan(ctx, "a\xC3", 2, NULL, &r) == CIK_ERROR_INVALID_ARGUMENT && r == NULL,
           "truncated UTF-8 must fail and clear out");
    EXPECT(cik_scan(ctx, "\xED\xA0\x80", 3, NULL, &r) == CIK_ERROR_INVALID_ARGUMENT,
           "a surrogate must fail");
    EXPECT(cik_scan(ctx, NULL, 1, NULL, &r) == CIK_ERROR_INVALID_ARGUMENT, "NULL text");
    EXPECT(cik_scan(ctx, "", CIK_MAX_TEXT_BYTES + 1, NULL, &r) == CIK_ERROR_LIMIT, "limit");
    EXPECT(cik_scan(NULL, "a", 1, NULL, &r) == CIK_ERROR_INVALID_ARGUMENT, "NULL context");
    EXPECT(cik_scan(ctx, NULL, 0, NULL, &r) == CIK_OK && cik_result_count(r) == 0, "empty text");
    cik_result_free(r);
    cik_scan_options small = CIK_SCAN_OPTIONS_INIT;
    small.struct_size = 1;
    EXPECT(cik_scan(ctx, "a", 1, &small, &r) == CIK_ERROR_INVALID_ARGUMENT, "struct_size");
    cik_scan_options bad = CIK_SCAN_OPTIONS_INIT;
    bad.instrument = "TV/2012 1";
    EXPECT(cik_scan(ctx, "a", 1, &bad, &r) == CIK_ERROR_INVALID_ARGUMENT,
           "instrument with a space");
    bad.instrument = "";
    EXPECT(cik_scan(ctx, "a", 1, &bad, &r) == CIK_ERROR_INVALID_ARGUMENT, "empty instrument");
    cik_options o = CIK_OPTIONS_INIT;
    o.api_version = 99;
    cik_context *c2 = NULL;
    EXPECT(cik_context_create(&o, &c2) == CIK_ERROR_INVALID_ARGUMENT && c2 == NULL, "api_version");
    o = (cik_options)CIK_OPTIONS_INIT;
    o.allocator.allocate = fail_alloc; /* only one of three set */
    EXPECT(cik_context_create(&o, &c2) == CIK_ERROR_INVALID_ARGUMENT, "partial allocator");
    cik_result_free(NULL);
    cik_context_free(NULL);
}

static void test_allocation_failures(void) {
    const char *t =
        "A 2013. évi V. törvény 6:519. §-a és a 338/2011. (XII. 29.) Korm. rendelet 2. § "
        "a)–c) pontja és az Alaptörvény, valamint a 2011/83/EU irányelv. A 2001. évi I. "
        "törvény (a továbbiakban: Xtv.) szerint. Az Xtv. 3. §-a és az Mt. 5. §-a, "
        "valamint az e törvény 2. §-a.";
    cik_abbreviation add[] = {{"Mt.", "TV/2012/1", "2012-07-01", NULL}};
    int succeeded = 0;
    for (size_t b = 0; b < 64 && !succeeded; b++) {
        cik_options o = CIK_OPTIONS_INIT;
        o.abbreviations = add;
        o.abbreviation_count = 1;
        o.allocator =
            (cik_allocator){sizeof(cik_allocator), NULL, fail_alloc, fail_realloc, fail_free};
        budget = b;
        cik_context *c = NULL;
        if (cik_context_create(&o, &c) != CIK_OK) {
            EXPECT(c == NULL, "failed create must leave out NULL");
            continue;
        }
        cik_result *r = NULL;
        cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
        so.instrument = "TV/2020/1";
        cik_status st = cik_scan(c, t, strlen(t), &so, &r);
        if (st == CIK_OK) {
            EXPECT(cik_result_count(r) == 8, "%zu citations under budget %zu", cik_result_count(r),
                   b);
            succeeded = 1;
        } else {
            EXPECT(st == CIK_ERROR_OUT_OF_MEMORY && r == NULL, "budget %zu: status %u", b, st);
        }
        cik_result_free(r);
        cik_context_free(c);
    }
    EXPECT(succeeded, "no budget up to 64 allocations was enough");
}

#ifndef CIK_EXPECT_VERSION
#error "define CIK_EXPECT_VERSION (the Makefile passes VERSION)"
#endif

int main(void) {
    EXPECT(strcmp(cik_version(), CIK_EXPECT_VERSION) == 0 && cik_api_version() == CIK_API_VERSION,
           "version %s (API %u), expected %s", cik_version(), cik_api_version(),
           CIK_EXPECT_VERSION);
    cik_options o = CIK_OPTIONS_INIT;
    if (cik_context_create(&o, &ctx) != CIK_OK) {
        fprintf(stderr, "context: %s\n", cik_last_error());
        return 1;
    }
    test_instruments();
    test_annexes_and_brackets();
    test_units();
    test_list_ends();
    test_bare_units();
    test_not_units();
    test_abbreviations();
    test_short_titles();
    test_self_references();
    test_carrying();
    test_abbreviation_options();
    test_negatives();
    test_offsets_are_original_bytes();
    test_errors();
    test_allocation_failures();
    cik_context_free(ctx);
    if (failures) {
        fprintf(stderr, "test_scan: %d failure(s)\n", failures);
        return 1;
    }
    printf("test_scan: ok\n");
    return 0;
}
