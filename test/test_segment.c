/*
 * Behavioural tests of the segmenter (version 2, A1), on small synthetic
 * instrument texts: numbering, references that look like labels, quoted new
 * wording, out-of-order headings, subtitles, signatures and annexes.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/segment/segment.h"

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

/* Segments text and compares the addresses, in order, with want (NULL-ended). */
static void expect_units(const char *text, const char *const *want) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    seg_units s;
    cik_status st = cik_seg_build(&a, (const unsigned char *)text, strlen(text), "TV/2099/1", &s);
    EXPECT(st == CIK_OK, "segment failed: %s", cik_last_error());
    if (st)
        return;
    size_t n = 0;
    while (want[n])
        n++;
    int same = s.n == n;
    for (size_t i = 0; same && i < n; i++)
        same = strcmp(s.u[i].address, want[i]) == 0;
    if (!same) {
        failures++;
        fprintf(stderr, "units differ for:\n%s\ngot %zu:\n", text, s.n);
        for (size_t i = 0; i < s.n; i++)
            fprintf(stderr, "  %s\n", s.u[i].address);
        fprintf(stderr, "expected %zu:\n", n);
        for (size_t i = 0; i < n; i++)
            fprintf(stderr, "  %s\n", want[i]);
    }
    /* spans nest: every unit lies inside its parent */
    for (size_t i = 0; i < s.n; i++) {
        const seg_unit *u = &s.u[i];
        EXPECT(u->start < u->end && u->end <= strlen(text), "%s: span %zu..%zu", u->address,
               u->start, u->end);
        if (u->parent != SIZE_MAX)
            EXPECT(s.u[u->parent].start <= u->start && u->end <= s.u[u->parent].end,
                   "%s outside its parent %s", u->address, s.u[u->parent].address);
    }
    cik_seg_free(&a, &s);
}

#define UNITS(text, ...)                                                                           \
    do {                                                                                           \
        static const char *const want_[] = {__VA_ARGS__, NULL};                                    \
        expect_units(text, want_);                                                                 \
    } while (0)

static void test_structure(void) {
    UNITS("2099. évi I. törvény\na próbáról\nELSŐ RÉSZ\nÁLTALÁNOS RENDELKEZÉSEK\nI. FEJEZET\n"
          "BEVEZETŐ RENDELKEZÉSEK\n1. A törvény célja\n1. §\nE törvény célja a próba.\n"
          "2. A törvény hatálya\n2. § (1) E törvény hatálya\na) a munkáltatóra,\nb) a "
          "munkavállalóra\nterjed ki.\n(2) A (1) bekezdés\naa) nem így\n",
          "TV/2099/1 resz:1", "TV/2099/1 fejezet:I", "TV/2099/1 alcim:1", "TV/2099/1 § 1",
          "TV/2099/1 alcim:2", "TV/2099/1 § 2", "TV/2099/1 § 2 (1)", "TV/2099/1 § 2 (1) a)",
          "TV/2099/1 § 2 (1) b)", "TV/2099/1 § 2 (2)");
    /* parts and chapters restart in each book: the address names the book */
    UNITS("ELSŐ KÖNYV\nBEVEZETŐ RENDELKEZÉSEK\n1:1. § Első.\nMÁSODIK KÖNYV\nAZ EMBER\nELSŐ RÉSZ\n"
          "JOGKÉPESSÉG\nI. FEJEZET\nA JOGKÉPESSÉG\n2:1. § Második.\nHARMADIK KÖNYV\nA JOGI "
          "SZEMÉLY\nELSŐ RÉSZ\nÁLTALÁNOS SZABÁLYOK\nI. FEJEZET\nALAPELVEK\n3:1. § Harmadik.\n",
          "TV/2099/1 konyv:1", "TV/2099/1 § 1:1", "TV/2099/1 konyv:2", "TV/2099/1 konyv:2 resz:1",
          "TV/2099/1 konyv:2 fejezet:I", "TV/2099/1 § 2:1", "TV/2099/1 konyv:3",
          "TV/2099/1 konyv:3 resz:1", "TV/2099/1 konyv:3 fejezet:I", "TV/2099/1 § 3:1");
    /* tabs after the heading (2018 issues), a bracketed title (Ptk.-style) */
    UNITS("1. §\t\t\n[Hatály]\n(1) Első.\n(2) Második.\n", "TV/2099/1 § 1", "TV/2099/1 § 1 (1)",
          "TV/2099/1 § 1 (2)");
    /* inserted units: 3a after 3, 12/A after 12 */
    UNITS("12. § (1) A.\n(2) B.\n(2a) C.\n(3) D.\n12/A. § E.\n13. § F.\n", "TV/2099/1 § 12",
          "TV/2099/1 § 12 (1)", "TV/2099/1 § 12 (2)", "TV/2099/1 § 12 (2a)", "TV/2099/1 § 12 (3)",
          "TV/2099/1 § 12/A", "TV/2099/1 § 13");
    /* numbered points */
    UNITS("1. § E törvény alkalmazásában\n1. adat: valami,\n2. irat: más.\n", "TV/2099/1 § 1",
          "TV/2099/1 § 1 1.", "TV/2099/1 § 1 2.");
    /* letters under a numbered point (definitions: "10. háború: a) …") */
    UNITS("1. § E törvény alkalmazásában\n1. adat: valami,\n2. háború:\na) a háború,\nb) a "
          "szükségállapot,\n3. irat: más.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 1 1.", "TV/2099/1 § 1 2.", "TV/2099/1 § 1 2. a)",
          "TV/2099/1 § 1 2. b)", "TV/2099/1 § 1 3.");
    /* and two letters under such a letter: "24. c) ca)" */
    UNITS("1. § E törvény alkalmazásában\n1. fegyver:\na) a lőfegyver,\naa) a pisztoly,\nab) a "
          "puska,\nb) a robbanóanyag.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 1 1.", "TV/2099/1 § 1 1. a)", "TV/2099/1 § 1 1. a) aa)",
          "TV/2099/1 § 1 1. a) ab)", "TV/2099/1 § 1 1. b)");
    /* subtitles restarting in each chapter (the Ptk.) carry the chapter */
    UNITS("I. FEJEZET\nELSŐ\n1. Kezdet\n1. § A.\n2. Folytatás\n2. § B.\nII. FEJEZET\nMÁSODIK\n"
          "1. Újrakezdés\n3. § C.\n",
          "TV/2099/1 fejezet:I", "TV/2099/1 alcim:1", "TV/2099/1 § 1", "TV/2099/1 alcim:2",
          "TV/2099/1 § 2", "TV/2099/1 fejezet:II", "TV/2099/1 fejezet:II alcim:1", "TV/2099/1 § 3");
    /* a preamble citing "1. § c) pontjában" is no heading */
    UNITS("A Kormány a rendelet\n1. § c) pontjában meghatározott feladatkörében eljárva\n"
          "a következőket rendeli el:\n1. § (1) E rendelet hatálya.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 1 (1)");
    /* subpoints */
    UNITS("1. § A tag\na) az elnök,\naa) a rendes,\nab) a póttag,\nb) a titkár.\n", "TV/2099/1 § 1",
          "TV/2099/1 § 1 a)", "TV/2099/1 § 1 a) aa)", "TV/2099/1 § 1 a) ab)", "TV/2099/1 § 1 b)");
}

static void test_references(void) {
    /* wrapped lines that start like labels but cite */
    UNITS("1. § (1) A munkáltató a 46. §\n(1) bekezdésében foglaltak szerint jár el.\n"
          "(2) A 208. §\n(2) bekezdése szerint, továbbá a 277. § (1) bekezdés\n"
          "a) pontjában foglaltak szerint.\n2. § A 150. §\n150. § (1) bekezdése szerint.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 1 (1)", "TV/2099/1 § 1 (2)", "TV/2099/1 § 2");
    /* the reference here is the next label in sequence: only its lower-case
       continuation tells it from the paragraph that follows */
    UNITS("1. § (1) A munkáltató a 46. §\n(2) bekezdése szerint jár el.\n(3) Harmadik.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 1 (1)");
    /* the same for a point: "b) pontja" */
    UNITS("1. § Tagjai\na) a 3. § (1) bekezdés\nb) pontja szerinti tag,\nc) a titkár.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 1 a)");
    /* a range in a wrapped citation: "[216. §\n(2)–(3) bekezdés]", "a)–c) pontja" */
    UNITS("1. § (1) Ilyen a közösség tagja elleni erőszak [216. §\n(2)–(3) bekezdés], és a\n"
          "a)–c) pontja szerinti eset.\n(2) Más.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 1 (1)", "TV/2099/1 § 1 (2)");
    /* a label out of sequence is text */
    UNITS("1. § (1) Első.\n(3) Harmadik.\n", "TV/2099/1 § 1", "TV/2099/1 § 1 (1)");
}

static void test_quotes(void) {
    /* new wording inside quotation marks belongs to the amended act */
    UNITS("1. § A Tpvt. a következő 24/A. §-sal egészül ki:\n„24/A. § (1) A Kormány\n"
          "a) első,\nb) második.\n(2) Más.”\n2. § Ez a törvény a kihirdetését követő napon "
          "lép hatályba.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 2");
}

static void test_resync(void) {
    /* a closing mark the gazette dropped: the next section ends the quote */
    UNITS("1. § A Tv. 2. §-ában a „régi” szövegrész helyébe a „új szöveg,\nlép.\n"
          "2. § Ez a törvény hatályba lép.\n3. § Vége.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 2", "TV/2099/1 § 3");
    /* a stray opening mark with a space after it opens nothing */
    UNITS(
        "1. § Eskü: „Isten engem úgy segéljen!”\n„ XII. FEJEZET\nZáró rendelkezések\n2. § Vége.\n",
        "TV/2099/1 § 1", "TV/2099/1 § 2");
    /* a quoted block of several paragraphs opens each one and closes once */
    UNITS("1. § A Tv. alcíme helyébe a következő alcím lép:\n„Munkahelyi bölcsőde\n„44. § (1) A "
          "bölcsőde.\n„(2) Más.”\n2. § Vége.\n",
          "TV/2099/1 § 1", "TV/2099/1 § 2");
    /* but a heading inside new wording that is not this act's next section
       stays quoted */
    {
        const char *t = "1. § A Tv. a következő 7. §-sal egészül ki:\n„7. § Új.\n2. § Más.”\n"
                        "2. § Vége.\n";
        UNITS(t, "TV/2099/1 § 1", "TV/2099/1 § 2");
        cik_alloc a;
        cik_alloc_init(&a, NULL);
        seg_units s;
        if (cik_seg_build(&a, (const unsigned char *)t, strlen(t), "TV/2099/1", &s) == CIK_OK) {
            EXPECT(s.n == 2 && strncmp(t + s.u[1].start, "2. § Vége.", 12) == 0,
                   "§ 2 is the act's own, not the quoted one");
            cik_seg_free(&a, &s);
        }
    }
}

static void test_order(void) {
    /* pdftotext -raw can move a block: a strong heading out of order is taken */
    UNITS("27. § A.\n33. § B.\n28. § C.\n29. § D.\n", "TV/2099/1 § 27", "TV/2099/1 § 33",
          "TV/2099/1 § 28", "TV/2099/1 § 29");
    /* but never twice: a repeated heading is text (a cross-reference line) */
    UNITS("1. § A.\n2. § B.\n2. § Ismét.\n3. § C.\n", "TV/2099/1 § 1", "TV/2099/1 § 2",
          "TV/2099/1 § 3");
    /* a subtitle's title can wrap over lines, one starting with a parenthesis */
    UNITS("1. A közokiratok diplomáciai vagy konzuli hitelesítésének\n(felülhitelesítésének) "
          "mellőzéséről szóló\nrendelet módosítása\n1. § A rendelet módosul.\n",
          "TV/2099/1 alcim:1", "TV/2099/1 § 1");
}

static void test_titles(void) {
    /* an unnumbered section title (the Btk.) belongs to no provision */
    const char *t = "174. § (1) Aki embriót kutat, büntetendő.\n(2) Az előkészület is.\n"
                    "Emberi test tiltott felhasználása\n175. § Aki emberi testet használ.\n";
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    seg_units s;
    if (cik_seg_build(&a, (const unsigned char *)t, strlen(t), "TV/2099/1", &s) == CIK_OK) {
        EXPECT(s.n == 4 && strstr(t, "Emberi") == t + s.u[2].end,
               "(2) ends before the title, not after it");
        cik_seg_free(&a, &s);
    }
}

static void test_end(void) {
    /* signatures end the body; annexes follow */
    UNITS("1. § Szöveg.\nÁder János s. k., Kövér László s. k.,\nköztársasági elnök\n"
          "1. melléklet a 2099. évi I. törvényhez\n1. A táblázat\n2. melléklet a 2099. évi I. "
          "törvényhez\nMás.\n",
          "TV/2099/1 § 1", "TV/2099/1 melleklet:1", "TV/2099/1 melleklet:1 1.",
          "TV/2099/1 melleklet:2");
    /* annex lists nest by the order their styles appear; each style keeps its
       sequence, and a run restarts under its parent */
    UNITS("1. § Szöveg.\nX s. k.\n1. melléklet a 2099. évi I. törvényhez\nAdatok\n"
          "A) Személyi adatok:\na) neve,\nb) címe,\nB) Egyéb:\na) nyelve,\nC) Halála.\n",
          "TV/2099/1 § 1", "TV/2099/1 melleklet:1", "TV/2099/1 melleklet:1 A)",
          "TV/2099/1 melleklet:1 A) a)", "TV/2099/1 melleklet:1 A) b)", "TV/2099/1 melleklet:1 B)",
          "TV/2099/1 melleklet:1 B) a)", "TV/2099/1 melleklet:1 C)");
    UNITS("1. § Szöveg.\nX s. k.\n2. melléklet a 2099. évi I. törvényhez\n1. Általános rész\n"
          "1.1. Első tétel\n1.2. Második tétel\n2. Különös rész\n2.1. Harmadik\n"
          "3.1. Nem ide tartozik\n2016 2017 2018\n",
          "TV/2099/1 § 1", "TV/2099/1 melleklet:2", "TV/2099/1 melleklet:2 1.",
          "TV/2099/1 melleklet:2 1. 1.1.", "TV/2099/1 melleklet:2 1. 1.2.",
          "TV/2099/1 melleklet:2 2.", "TV/2099/1 melleklet:2 2. 2.1.");
}

/* ---- allocation failures -------------------------------------------------------------- */

static long budget;

static void *fail_alloc(void *c, size_t n) {
    (void)c;
    return budget-- > 0 ? malloc(n ? n : 1) : NULL;
}

static void *fail_realloc(void *c, void *p, size_t n) {
    (void)c;
    return budget-- > 0 ? realloc(p, n ? n : 1) : NULL;
}

static void fail_free(void *c, void *p) {
    (void)c;
    free(p);
}

static void test_allocation_failures(void) {
    /* enough sections to grow both the unit array and the seen set */
    size_t cap = 300 * 24, n = 0;
    char *text = malloc(cap);
    if (!text)
        return;
    for (int k = 1; k <= 300; k++)
        n += (size_t)snprintf(text + n, cap - n, "%d. § A szöveg.\n", k);
    cik_allocator pub = {sizeof pub, NULL, fail_alloc, fail_realloc, fail_free};
    cik_alloc a;
    cik_alloc_init(&a, &pub);
    int done = 0;
    for (long b = 0; b < 32 && !done; b++) {
        budget = b;
        seg_units s;
        cik_status st = cik_seg_build(&a, (const unsigned char *)text, n, "TV/2099/1", &s);
        EXPECT(st == CIK_OK || st == CIK_ERROR_OUT_OF_MEMORY, "budget %ld: status %u", b, st);
        if (st == CIK_OK) {
            EXPECT(s.n == 300, "300 sections, got %zu", s.n);
            cik_seg_free(&a, &s);
            done = 1;
        } else {
            EXPECT(s.u == NULL && s.n == 0, "budget %ld: units left after failure", b);
        }
    }
    EXPECT(done, "no budget up to 32 allocations was enough");
    free(text);
}

int main(void) {
    test_structure();
    test_references();
    test_quotes();
    test_order();
    test_resync();
    test_titles();
    test_end();
    test_allocation_failures();
    if (failures) {
        fprintf(stderr, "test_segment: %d failure(s)\n", failures);
        return 1;
    }
    printf("test_segment: ok\n");
    return 0;
}
