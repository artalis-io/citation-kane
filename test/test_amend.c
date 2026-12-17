/*
 * Behavioural tests of the amendment parser (version 2, A2), on small
 * synthetic amending texts run through the segmenter, the scanner and the
 * parser: each recogniser, list items read with their parent's words,
 * atomic expansion, insertion targets, the re-enactment split, unsupported
 * targets, commencement; and three properties: deterministic output, text
 * references inside the text and their carrier, clean allocation failure.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/amend/amend.h"
#include "../src/verify/verify.h"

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

typedef struct {
    const char *text;
    seg_units s;
    cik_context *ctx;
    cik_result *res;
    am_edits e;
    cik_alloc a;
    cik_status st;
} parse_t;

/* A fixture naming "the Mt." without declaring it gets the enacting preamble that declares
 * it, as an amending act does: the verifier binds only declared short names (C2). */
#define MT_PREAMBLE                                                                                \
    "Az Országgyűlés a munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) "   \
    "módosítására a következő törvényt alkotja:\n"
static char fixture_buf[8192];
static bool mt_preamble; /* set by the A2b support tests, whose fixtures are support checks */

static void parse(parse_t *p, const char *text, const char *key, const char *date,
                  const cik_alloc *alloc) {
    memset(p, 0, sizeof *p);
    if (mt_preamble && strstr(text, "Mt.") && !strstr(text, "a továbbiakban: Mt.") &&
        strlen(text) + sizeof MT_PREAMBLE < sizeof fixture_buf) {
        snprintf(fixture_buf, sizeof fixture_buf, "%s%s", MT_PREAMBLE, text);
        text = fixture_buf;
    }
    p->text = text;
    if (alloc)
        p->a = *alloc;
    else
        cik_alloc_init(&p->a, NULL);
    cik_options o = CIK_OPTIONS_INIT;
    cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
    so.instrument = key;
    so.date = date;
    size_t n = strlen(text);
    if (cik_seg_build(&p->a, (const unsigned char *)text, n, key, &p->s) ||
        cik_context_create(&o, &p->ctx) || cik_scan(p->ctx, text, n, &so, &p->res)) {
        p->st = CIK_ERROR_INVALID_ARGUMENT;
        return;
    }
    p->st = cik_amend_build(&p->a, (const unsigned char *)text, n, key, date, &p->s, p->res, &p->e);
}

static void done(parse_t *p) {
    cik_amend_free(&p->a, &p->e);
    cik_result_free(p->res);
    cik_context_free(p->ctx);
    cik_seg_free(&p->a, &p->s);
}

/* The text a reference names, its spans joined by one space. */
static void text_of(const parse_t *p, const am_text_ref *r, char *out, size_t cap) {
    size_t n = 0;
    out[0] = '\0';
    for (uint32_t k = 0; k < r->count && n + 1 < cap; k++) {
        if (k)
            out[n++] = ' ';
        size_t b = (size_t)r->spans[k].begin, e = (size_t)r->spans[k].end;
        for (size_t i = b; i < e && n + 1 < cap; i++) {
            char c = p->text[i] == '\n' ? ' ' : p->text[i];
            if (c == ' ' && n && out[n - 1] == ' ')
                continue;
            out[n++] = c;
        }
    }
    while (n && out[n - 1] == ' ')
        n--;
    out[n] = '\0';
}

/* The i-th edit has operation op, first target target (or NULL), and, when
 * given, old and new texts and commencement date. */
static void expect_edit(const parse_t *p, size_t i, am_operation op, const char *target,
                        const char *old, const char *neu, const char *date) {
    if (p->st || i >= p->e.n) {
        failures++;
        fprintf(stderr, "edit %zu missing (%zu edits, status %d) in:\n%s\n", i, p->e.n, (int)p->st,
                p->text);
        return;
    }
    const am_edit *e = &p->e.e[i];
    char buf[512];
    EXPECT(e->operation == op, "edit %zu: operation %d, want %d", i, (int)e->operation, (int)op);
    if (target) {
        EXPECT(e->target_count && strcmp(e->targets[0].from, target) == 0,
               "edit %zu: target %s, want %s", i, e->target_count ? e->targets[0].from : "(none)",
               target);
        /* the parser's own binding: a target the verifier had to rebind (C2) is the
         * parser's error, whatever the record ends with */
        EXPECT(!(e->corrected & AM_CORR_INSTRUMENT), "edit %zu: instrument corrected from %s", i,
               e->proposed_instrument);
    }
    if (old) {
        text_of(p, &e->old_text, buf, sizeof buf);
        EXPECT(strcmp(buf, old) == 0, "edit %zu: old text \"%s\", want \"%s\"", i, buf, old);
    }
    if (neu) {
        text_of(p, &e->new_text, buf, sizeof buf);
        EXPECT(strcmp(buf, neu) == 0, "edit %zu: new text \"%s\", want \"%s\"", i, buf, neu);
    }
    if (date)
        EXPECT(strcmp(e->commences.date, date) == 0, "edit %zu: commences \"%s\", want \"%s\"", i,
               e->commences.date, date);
}

#define CLOSING "\n9. § Ez a törvény a kihirdetését követő napon lép hatályba.\n"

static void test_recognisers(void) {
    parse_t p;
    parse(
        &p,
        "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) 9. § (3) "
        "bekezdésében a „személyhez fűződő jogáról” szövegrész helyébe a „személyiségi jogáról” "
        "szöveg "
        "lép.\n2. § Az Mt. 7. §-a helyébe a következő rendelkezés lép:\n„7. § Tilos a joggal való "
        "visszaélés.”\n3. § Hatályát veszti az Mt. 12. §-a.\n4. § Az Mt. 5. alcímének címe helyébe "
        "a "
        "következő cím lép:\n„5. A személyiségi jogok védelme”" CLOSING,
        "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 4, "%zu edits, want 4", p.e.n);
    expect_edit(&p, 0, AM_REPLACE_TEXT, "TV/2012/1 § 9 (3)", "személyhez fűződő jogáról",
                "személyiségi jogáról", "2020-01-11");
    expect_edit(&p, 1, AM_REENACT, "TV/2012/1 § 7", NULL, "7. § Tilos a joggal való visszaélés.",
                "2020-01-11");
    expect_edit(&p, 2, AM_REPEAL, "TV/2012/1 § 12", NULL, NULL, "2020-01-11");
    expect_edit(&p, 3, AM_REPLACE_TITLE, "TV/2012/1 alcim:5", NULL,
                "5. A személyiségi jogok védelme", NULL);
    done(&p);
}

static void test_list_items(void) {
    parse_t p;
    /* the act and the verb are in the parent's opening and closing words */
    parse(&p,
          "1. § (1) Az Mt.\na) 9. § (2) bekezdésében a „joga” szövegrész helyébe a „személyiségi "
          "joga”,\n"
          "b) 10. § (1) bekezdésében a „jogát” szövegrész helyébe a „személyiségi jogát”\nszöveg "
          "lép.\n"
          "(2) Hatályát veszti az Mt.\na) 2. § (2) bekezdés b) pontja,\nb) 5. §-a." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 4, "%zu edits, want 4", p.e.n);
    expect_edit(&p, 0, AM_REPLACE_TEXT, "TV/2012/1 § 9 (2)", "joga", "személyiségi joga",
                "2020-01-11");
    expect_edit(&p, 1, AM_REPLACE_TEXT, "TV/2012/1 § 10 (1)", "jogát", "személyiségi jogát", NULL);
    expect_edit(&p, 2, AM_REPEAL, "TV/2012/1 § 2 (2) b)", NULL, NULL, NULL);
    expect_edit(&p, 3, AM_REPEAL, "TV/2012/1 § 5", NULL, NULL, NULL);
    done(&p);
}

static void test_expansion(void) {
    parse_t p;
    /* one replacement over two units: two atomic edits of one instruction */
    parse(&p,
          "1. § Az Mt. 10. § (1) bekezdésében és 56. § (2) bekezdésében a „jogát” szövegrész "
          "helyébe a "
          "„személyiségi jogát” szöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "%zu edits, want 2", p.e.n);
    expect_edit(&p, 0, AM_REPLACE_TEXT, "TV/2012/1 § 10 (1)", "jogát", "személyiségi jogát", NULL);
    expect_edit(&p, 1, AM_REPLACE_TEXT, "TV/2012/1 § 56 (2)", "jogát", "személyiségi jogát", NULL);
    if (p.e.n == 2)
        EXPECT(p.e.e[0].source_operation == p.e.e[1].source_operation,
               "one instruction, two source ids");
    done(&p);
    /* a re-enactment that goes on to a new paragraph: REENACT then INSERT */
    parse(&p,
          "1. § Az Mt. 139. § (2) bekezdése helyébe a következő rendelkezés lép, és a § a "
          "következő (3) "
          "bekezdéssel egészül ki:\n„(2) Az első szöveg.\n(3) A második szöveg.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "%zu edits, want 2", p.e.n);
    expect_edit(&p, 0, AM_REENACT, "TV/2012/1 § 139 (2)", NULL, "(2) Az első szöveg.", NULL);
    expect_edit(&p, 1, AM_INSERT, "TV/2012/1 § 139 (3)", NULL, "(3) A második szöveg.", NULL);
    done(&p);
}

static void test_insert_targets(void) {
    parse_t p;
    parse(&p,
          "1. § Az Mt. 55. § (1) bekezdése a következő m) ponttal egészül ki:\n„m) a szülői "
          "szabadság "
          "idejére,”\n2. § Az Mt. a 118. §-t követően a következő 118/A. §-sal egészül "
          "ki:\n„118/A. § Az "
          "apa munkaidő-kedvezményre jogosult.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "%zu edits, want 2", p.e.n);
    expect_edit(&p, 0, AM_INSERT, "TV/2012/1 § 55 (1) m)", NULL, NULL, NULL);
    expect_edit(&p, 1, AM_INSERT, "TV/2012/1 § 118/A", NULL, NULL, NULL);
    if (p.e.n == 2)
        EXPECT(strcmp(p.e.e[1].after, "TV/2012/1 § 118") == 0, "after \"%s\"", p.e.e[1].after);
    done(&p);
}

static void test_insert_headings(void) {
    parse_t p;
    /* a subtitle numbered per chapter, inserted under the cited chapter, with
     * its section; then an unnumbered heading before the new sections */
    parse(&p,
          "1. § A cégnyilvánosságról szóló 2006. évi V. törvény I. Fejezete a következő 9. Címmel "
          "egészül ki:\n„9. Cím\nOnline alapított cég\n9/G. § (1) Az új cég.”\n2. § A "
          "cégnyilvánosságról "
          "szóló 2006. évi V. törvény 10. §-a után a következő alcímmel és 10/A–10/B. §-sal "
          "egészül ki:\n"
          "„Célzott ellenőrzés\n10/A. § Az első.\n10/B. § A második.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "%zu edits, want 2", p.e.n);
    if (p.e.n == 2) {
        EXPECT(p.e.e[0].target_count == 2 &&
                   strcmp(p.e.e[0].targets[0].from, "TV/2006/5 fejezet:I alcim:9") == 0 &&
                   strcmp(p.e.e[0].targets[1].from, "TV/2006/5 § 9/G") == 0,
               "Cím: %s, %s", p.e.e[0].targets[0].from,
               p.e.e[0].target_count > 1 ? p.e.e[0].targets[1].from : "");
        EXPECT(p.e.e[1].target_count == 1 &&
                   strcmp(p.e.e[1].targets[0].from, "TV/2006/5 § 10/A") == 0 &&
                   strcmp(p.e.e[1].targets[0].to, "TV/2006/5 § 10/B") == 0,
               "unnumbered heading: %s – %s", p.e.e[1].targets[0].from, p.e.e[1].targets[0].to);
    }
    done(&p);
}

static void test_short_names(void) {
    parse_t p;
    /* "(a továbbiakban: Hvt.vhr.)" declared inside a spanning citation, used as
     * "Hvt.Vhr.": bound without letter case, recorded */
    parse(
        &p,
        "1. § A honvédelemről szóló 2011. évi CXIII. törvény egyes rendelkezéseinek "
        "végrehajtásáról "
        "szóló 290/2011. (XII. 22.) Korm. rendelet (a továbbiakban: Hvt.vhr.) II. Fejezete helyébe "
        "a "
        "következő fejezet lép:\n„II. FEJEZET\nÚj szöveg.”\n2. § A Hvt.Vhr. 1. § d) pontjában az "
        "„a” "
        "szövegrész helyébe a „b” szöveg lép.\n3. § A Hvt.vhr. 2. § e) pontjában a „c” szövegrész "
        "helyébe a „d” szöveg lép." CLOSING,
        "R/2099/KORM/1", "2020-01-10", NULL);
    EXPECT(p.e.n >= 3, "%zu edits, want at least 3", p.e.n);
    if (p.e.n >= 3) {
        expect_edit(&p, p.e.n - 2, AM_REPLACE_TEXT, "R/2011/KORM/290 § 1 d)", "a", "b", NULL);
        EXPECT(p.e.e[p.e.n - 2].incomplete & AM_INC_NAME_CASE_FOLDED,
               "case-folded binding not recorded");
        expect_edit(&p, p.e.n - 1, AM_REPLACE_TEXT, "R/2011/KORM/290 § 2 e)", "c", "d", NULL);
        EXPECT(!(p.e.e[p.e.n - 1].incomplete & AM_INC_NAME_CASE_FOLDED),
               "exact binding marked case-folded");
    }
    done(&p);
}

static void test_court(void) {
    parse_t p;
    /* the operative part only; an annulment, not a rejection; the stated
     * surviving text; the statutory default, the day after publication */
    parse(
        &p,
        "Az Alkotmánybíróság 9/2099. (I. 9.) AB határozata\nmeghozta a következő h a t á r o z a t "
        "o t:\n"
        "1. Az Alkotmánybíróság megállapítja, hogy a munka törvénykönyvéről szóló 2012. évi I. "
        "törvény "
        "146. § (2) bekezdés második mondatának utolsó fordulata („ , vagy egyébként alkalmatlan”) "
        "alaptörvény-ellenes, és azt megsemmisíti. A munka törvénykönyvéről szóló 2012. évi I. "
        "törvény "
        "146. § (2) bekezdése a következő szöveggel marad hatályban: „Marad.”\n2. Az "
        "Alkotmánybíróság "
        "a 2012. évi I. törvény 55. §-a megsemmisítésére irányuló indítványt "
        "elutasítja.\nIndokolás\n"
        "A megsemmisíti szó itt nem számít.\n",
        "H/2099/AB/9", "2099-01-09", NULL);
    EXPECT(p.e.n == 1, "%zu edits, want 1", p.e.n);
    if (p.e.n == 1) {
        expect_edit(&p, 0, AM_ANNUL, "TV/2012/1 § 146 (2)", NULL, NULL, "2099-01-10");
        EXPECT(strcmp(p.e.e[0].carrier, "H/2099/AB/9 1.") == 0, "carrier %s", p.e.e[0].carrier);
        EXPECT(p.e.e[0].commences.kind == AM_TIME_STATUTORY_DEFAULT, "time kind %d",
               (int)p.e.e[0].commences.kind);
        EXPECT(p.e.e[0].sentences == 2u, "sentences %#x", p.e.e[0].sentences);
        char buf[128];
        text_of(&p, &p.e.e[0].stated_result, buf, sizeof buf);
        EXPECT(strcmp(buf, "Marad.") == 0, "stated result \"%s\"", buf);
        text_of(&p, &p.e.e[0].old_text, buf, sizeof buf);
        EXPECT(strcmp(buf, " , vagy egyébként alkalmatlan") == 0 ||
                   strcmp(buf, ", vagy egyébként alkalmatlan") == 0,
               "annulled words \"%s\"", buf);
    }
    done(&p);
}

static void test_instruction_of_instruction(void) {
    parse_t p;
    /* an amendment of a pending amending instruction: its target is the
     * instruction's provision; what the instruction acts on stays apart */
    parse(&p,
          "1. § (1) Az egyes törvények módosításáról szóló 2026. évi XVIII. törvény (a "
          "továbbiakban: Módtv.) "
          "31. § (2) bekezdésének az Alkotmánybíróságról szóló 2011. évi CLI. törvény 11. § (5) "
          "bekezdését "
          "megállapító rendelkezése a „vagyonnyilatkozatban” szövegrész helyett a "
          "„vagyonnyilatkozatában” "
          "szöveggel lép hatályba." CLOSING,
          "TV/2099/1", "2026-07-01", NULL);
    EXPECT(p.e.n == 1, "%zu edits, want 1", p.e.n);
    if (p.e.n == 1) {
        expect_edit(&p, 0, AM_PRE_COMMENCEMENT_CHANGE, "TV/2026/18 § 31 (2)",
                    "vagyonnyilatkozatban", "vagyonnyilatkozatában", NULL);
        EXPECT(strcmp(p.e.e[0].instruction_acts_on, "TV/2011/151 § 11 (5)") == 0, "acts on \"%s\"",
               p.e.e[0].instruction_acts_on);
        EXPECT(p.e.e[0].commences.kind == AM_TIME_TARGET_COMMENCEMENT, "time kind %d",
               (int)p.e.e[0].commences.kind);
    }
    done(&p);
}

static void test_annex_refs(void) {
    parse_t p;
    /* old-style annex references (the scanner reads "6. számú melléklet"): the
     * annex, a point under it, or a division kept in within */
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény\na) 6. számú melléklet 5. "
          "pontjában az „x” "
          "szövegrész helyébe az „y”,\nb) 2. számú melléklet B részének első sorában a „z” "
          "szövegrész helyébe "
          "a „w”\nszöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "%zu edits, want 2", p.e.n);
    expect_edit(&p, 0, AM_REPLACE_TEXT, "TV/2012/1 melleklet:6 5.", "x", "y", NULL);
    expect_edit(&p, 1, AM_REPLACE_TEXT, "TV/2012/1 melleklet:2", "z", "w", NULL);
    if (p.e.n == 2)
        EXPECT(p.e.e[1].within[0] && (p.e.e[1].incomplete & AM_INC_ANNEX_DIVISION) &&
                   p.e.e[1].support == AM_UNSUPPORTED_TARGET,
               "division: within \"%s\" support %d", p.e.e[1].within, (int)p.e.e[1].support);
    done(&p);
    /* a long division name is cut at a character boundary, never inside one
     * (its 40th byte falls inside "é") */
    parse(
        &p,
        "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény 2. számú melléklet Egészségügyi "
        "Ellátási Különös Részének első sorában a „z” szövegrész helyébe a „w” szöveg lép." CLOSING,
        "TV/2099/1", "2020-01-10", NULL);
    if (p.e.n >= 1) {
        const unsigned char *w = (const unsigned char *)p.e.e[0].within;
        size_t l = strlen(p.e.e[0].within);
        EXPECT(l > 0 && (l < 2 || !(w[l - 1] >= 0xC0)) && (w[l - 1] & 0xC0) != 0xC0,
               "within \"%s\" ends inside a character", p.e.e[0].within);
        bool valid = true;
        for (size_t k = 0; k < l; k++)
            if (w[k] >= 0xC0) {
                if (k + 1 >= l || (w[k + 1] & 0xC0) != 0x80)
                    valid = false;
            }
        EXPECT(valid, "within \"%s\" is not valid UTF-8", p.e.e[0].within);
    } else
        EXPECT(0, "no edit for the long division");
    done(&p);
}

static void test_openings_and_siblings(void) {
    parse_t p;
    /* opening words over two lines; a re-enacted point and a new point beside it */
    parse(&p,
          "1. § Az Mt. 55. § (1) bekezdés j) pontja helyébe a következő rendelkezés lép, és a "
          "bekezdés a "
          "következő l) ponttal egészül ki:\n(Mentesül a munkavállaló a rendelkezésre állási és a\n"
          "munkavégzési kötelezettség teljesítése alól)\n„j) az első,\nl) a harmadik "
          "esetben.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "%zu edits, want 2", p.e.n);
    if (p.e.n == 2) {
        char buf[256];
        text_of(&p, &p.e.e[0].opening, buf, sizeof buf);
        EXPECT(strcmp(buf, "Mentesül a munkavállaló a rendelkezésre állási és a munkavégzési "
                           "kötelezettség teljesítése "
                           "alól") == 0,
               "opening \"%s\"", buf);
        expect_edit(&p, 1, AM_INSERT, "TV/2012/1 § 55 (1) l)", NULL, NULL, NULL);
    }
    done(&p);
}

static void test_broken_references(void) {
    parse_t p;
    /* a reference broken over a line inside re-enacted text is not a new unit */
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény 13. §-a helyébe a következő "
          "rendelkezés "
          "lép:\n„13. § (1) A díj nem lehet a 11. és a\n14. §-ban megállapítottnál alacsonyabb, a "
          "12. §\n(3) "
          "bekezdésére is figyelemmel.\n(2) Pótlékot nem kell fizetni.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1, "%zu edits, want 1", p.e.n);
    if (p.e.n == 1) {
        char buf[512];
        text_of(&p, &p.e.e[0].new_text, buf, sizeof buf);
        EXPECT(strstr(buf, "Pótlékot nem kell fizetni.") != NULL, "new text cut: \"%s\"", buf);
    }
    done(&p);
}

static void test_opening_words_named(void) {
    parse_t p;
    /* "nyitó szövegrészében" names where the pair is, it frames no pair */
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény\na) 5. § (1) bekezdés nyitó "
          "szövegrészében a "
          "„2014. december 31-éig” szövegrész helyébe a „2015. december\n11-éig” szöveg,\nb) 6. § "
          "(1) bekezdés "
          "záró szövegrészében az „x” szövegrész helyébe az „y”\nszöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "%zu edits, want 2", p.e.n);
    expect_edit(&p, 0, AM_REPLACE_TEXT, "TV/2012/1 § 5 (1)", "2014. december 31-éig",
                "2015. december 11-éig", NULL);
    expect_edit(&p, 1, AM_REPLACE_TEXT, "TV/2012/1 § 6 (1)", "x", "y", NULL);
    done(&p);
}

static void test_bracket_declaration(void) {
    parse_t p;
    /* the 2025 gazette declares short names in square brackets; the unit cited
     * after one is the target. "Hatályát veszíti" is a repeal. */
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény [a továbbiakban: 2012. évi I. "
          "törvény] 1. § "
          "(4) bekezdése helyébe a következő rendelkezés lép:\n„(4) Új szöveg.”\n2. § Hatályát "
          "veszíti a 2012. "
          "évi I. törvény 36. § (2) bekezdésében a „régi” szövegrész." CLOSING,
          "TV/2099/1", "2026-01-10", NULL);
    EXPECT(p.e.n == 2, "%zu edits, want 2", p.e.n);
    expect_edit(&p, 0, AM_REENACT, "TV/2012/1 § 1 (4)", NULL, "(4) Új szöveg.", NULL);
    expect_edit(&p, 1, AM_REPEAL_TEXT, "TV/2012/1 § 36 (2)", "régi", NULL, NULL);
    done(&p);
    /* a bracketed short name that is no designation, used later: its instrument */
    parse(&p,
          "1. § Az egyes rendeletek módosításáról szóló 37/2011. (III. 22.) Korm. rendelet [a "
          "továbbiakban: 37/2011. (III. 22.) Korm. r.] 2. §-a hatályát veszti.\n2. § A 37/2011. "
          "(III. "
          "22.) Korm. r. 5. §-a hatályát veszti." CLOSING,
          "TV/2099/1", "2026-01-10", NULL);
    EXPECT(p.e.n == 2, "%zu edits, want 2", p.e.n);
    expect_edit(&p, 1, AM_REPEAL, "R/2011/KORM/37 § 5", NULL, NULL, NULL);
    if (p.e.n == 2)
        EXPECT(p.e.e[1].support == AM_SUPPORTED, "bracket name: support %d", (int)p.e.e[1].support);
    done(&p);
    /* the article dropped: "helyébe következő rendelkezés lép" */
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény 3. § (1) bekezdése helyébe "
          "következő "
          "rendelkezés lép:\n„(1) Új szöveg.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1, "%zu edits, want 1", p.e.n);
    expect_edit(&p, 0, AM_REENACT, "TV/2012/1 § 3 (1)", NULL, "(1) Új szöveg.", NULL);
    done(&p);
}

static void test_titles_and_numbered_refs(void) {
    parse_t p;
    /* "szóló" dropped: the act in the amended decree's title is not the subject */
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény végrehajtásáról 95/2012. (V. "
          "15.) Korm. "
          "rendelet a következő 61/A. §-sal egészül ki:\n„61/A. § Új szakasz.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1, "%zu edits, want 1", p.e.n);
    expect_edit(&p, 0, AM_INSERT, "R/2012/KORM/95 § 61/A", NULL, NULL, NULL);
    done(&p);
    /* "69. cikk" opening a line in a new point is a reference, not a point */
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény 2. § (1) bekezdése a következő "
          "6. ponttal "
          "egészül ki:\n„6. egységes kérelem: a rendelet\n69. cikk (1) bekezdése szerinti "
          "kérelem.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1, "%zu edits, want 1", p.e.n);
    expect_edit(&p, 0, AM_INSERT, "TV/2012/1 § 2 (1) 6.", NULL, NULL, NULL);
    if (p.e.n == 1)
        EXPECT(p.e.e[0].targets[0].to[0] == '\0', "range to \"%s\"", p.e.e[0].targets[0].to);
    done(&p);
}

static void test_annex_repeal(void) {
    parse_t p;
    /* an annex repealed outright, old style ("3. számú melléklete", which
     * the scanner does not cite): the annex reference is the target */
    parse(&p,
          "1. § Hatályát veszti a munka törvénykönyvéről szóló 2012. évi I. törvény 3. számú "
          "melléklete." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1, "%zu edits, want 1", p.e.n);
    expect_edit(&p, 0, AM_REPEAL, "TV/2012/1 melleklet:3", NULL, NULL, NULL);
    done(&p);
}

static void test_table_close_mark(void) {
    parse_t p;
    /* a table closed by a mark alone on its line: the next instruction is
     * read, not swallowed by the table */
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) 1. "
          "melléklete "
          "a következő táblázattal egészül ki:\n„\nE e kiem. főti.\n„\n2. § Az Mt. 3. § (1) "
          "bekezdésében "
          "az „x” szövegrész helyébe az „y” szöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    bool found = false;
    for (size_t i = 0; i < p.e.n; i++)
        if (p.e.e[i].operation == AM_REPLACE_TEXT && p.e.e[i].target_count &&
            strcmp(p.e.e[i].targets[0].from, "TV/2012/1 § 3 (1)") == 0)
            found = true;
    EXPECT(found, "the instruction after the table was not read (%zu edits)", p.e.n);
    done(&p);
}

static void test_unclosed_quotation(void) {
    parse_t p;
    /* a quotation the gazette left unclosed ends at the next section heading */
    parse(&p,
          "1. §\t\t\nA munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) 22. "
          "§-a a következő "
          "(2a) bekezdéssel egészül ki:\n„(2a) Ha a munkáltató tudomást szerez,\na) bírságot "
          "szabhat ki.\n2. §\t\t\n"
          "Az Mt. 3. § (1) bekezdésében az „x” szövegrész helyébe az „y” szöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    bool found = false;
    for (size_t i = 0; i < p.e.n; i++)
        if (p.e.e[i].operation == AM_REPLACE_TEXT && p.e.e[i].target_count &&
            strcmp(p.e.e[i].targets[0].from, "TV/2012/1 § 3 (1)") == 0)
            found = true;
    EXPECT(found, "the section after the unclosed quotation was not read (%zu edits)", p.e.n);
    done(&p);
}

static void test_context(void) {
    parse_t p;
    /* the Mt. cited inside quoted new wording and inside bracketed opening
     * words is context: the only target is the Ptk.'s */
    parse(
        &p,
        "1. § A Polgári Törvénykönyvről szóló 2013. évi V. törvény 6:519. §-a helyébe a következő "
        "rendelkezés lép:\n[A munkáltatóra az Mt. 179. §-a irányadó.]\n„6:519. § Aki másnak kárt "
        "okoz, az Mt. 166. §-ában foglaltak szerint felel.”" CLOSING,
        "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1, "%zu edits, want 1", p.e.n);
    expect_edit(&p, 0, AM_REENACT, "TV/2013/5 § 6:519", NULL, NULL, NULL);
    done(&p);
}

static void test_unsupported_and_time(void) {
    parse_t p;
    parse(&p,
          "1. § Az Mt. 1. melléklete az 1. melléklet szerint módosul.\n2. § Az Mt. 2. melléklet "
          "táblázat B:13 mezőjében a „12” szövegrész helyébe a „13” szöveg lép.\n3. § Az Mt. 3. "
          "§-a a "
          "következő szöveggel lép hatályba:\n„3. § Új szöveg.”\n4. § (1) Ez a törvény – a (2) "
          "bekezdésben "
          "foglalt kivétellel – a kihirdetését követő napon lép hatályba.\n(2) A 2. § a "
          "veszélyhelyzet "
          "megszűnésekor lép hatályba.\n",
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 3, "%zu edits, want 3", p.e.n);
    if (p.e.n == 3) {
        EXPECT(p.e.e[0].operation == AM_UNRESOLVED &&
                   (p.e.e[0].incomplete & AM_INC_ANNEX_CARRIED) &&
                   p.e.e[0].support == AM_UNSUPPORTED_TARGET &&
                   strcmp(p.e.e[0].source_annex, "TV/2099/1 melleklet:1") == 0,
               "annex-carried: op %d support %d source \"%s\"", (int)p.e.e[0].operation,
               (int)p.e.e[0].support, p.e.e[0].source_annex);
        EXPECT((p.e.e[1].incomplete & AM_INC_TABLE) && p.e.e[1].support == AM_UNSUPPORTED_TARGET &&
                   (p.e.e[1].incomplete & AM_INC_TIME_CONDITIONAL),
               "table edit: incomplete %#x support %d", p.e.e[1].incomplete, (int)p.e.e[1].support);
        EXPECT(p.e.e[2].operation == AM_PRE_COMMENCEMENT_CHANGE &&
                   (p.e.e[2].incomplete & AM_INC_TIME_TARGET) && !p.e.e[2].commences.date[0],
               "pre-commencement: its date is its target's");
        EXPECT(strcmp(p.e.e[0].commences.date, "2020-01-11") == 0, "general date \"%s\"",
               p.e.e[0].commences.date);
    }
    done(&p);
    /* section ranges, lists, paragraph restrictions, months */
    parse(&p,
          "1. § Az Mt. 1. §-a helyébe a következő rendelkezés lép:\n„1. § Egy.”\n2. § (1) Az Mt. "
          "2. §-a "
          "helyébe a következő rendelkezés lép:\n„2. § Kettő.”\n(2) Az Mt. 3. §-a helyébe a "
          "következő "
          "rendelkezés lép:\n„3. § Három.”\n3. § Az Mt. 4. §-a helyébe a következő rendelkezés "
          "lép:\n„4. § "
          "Négy.”\n9. § (1) Ez a törvény – a (2)–(4) bekezdésben foglalt kivétellel – 2020. "
          "február 1-jén "
          "lép hatályba.\n(2) Az 1. és 3. § 2020. március 1-jén lép hatályba.\n(3) A 2. § (2) "
          "bekezdése a "
          "kihirdetését követő második hónap első napján lép hatályba.\n",
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 4, "%zu edits, want 4", p.e.n);
    expect_edit(&p, 0, AM_REENACT, "TV/2012/1 § 1", NULL, NULL, "2020-03-01");
    expect_edit(&p, 1, AM_REENACT, "TV/2012/1 § 2", NULL, NULL, "2020-02-01");
    expect_edit(&p, 2, AM_REENACT, "TV/2012/1 § 3", NULL, NULL, "2020-03-01");
    expect_edit(&p, 3, AM_REENACT, "TV/2012/1 § 4", NULL, NULL, "2020-03-01");
    done(&p);
}

/* ---- properties ----------------------------------------------------------------------------- */

static const char *const corpus[] = {
    "1. § (1) Az Mt.\na) 9. § (2) bekezdésében a „joga” szövegrész helyébe a „személyiségi "
    "joga”,\nb) 10. § "
    "(1) bekezdésében a „jogát” szövegrész helyébe a „személyiségi jogát”\nszöveg lép.\n(2) "
    "Hatályát veszti "
    "az Mt.\na) 2. § (2) bekezdés b) pontja,\nb) 5. §-a." CLOSING,
    "1. § Az Mt. 139. § (2) bekezdése helyébe a következő rendelkezés lép:\n„(2) Az első "
    "szöveg.\n(3) A "
    "második szöveg.”\n2. § Az Mt. 55. § (1) bekezdése a következő m) ponttal egészül ki:\n„m) "
    "szöveg,”" CLOSING,
};

static void test_determinism_and_provenance(void) {
    for (size_t c = 0; c < sizeof corpus / sizeof corpus[0]; c++) {
        parse_t p, q;
        parse(&p, corpus[c], "TV/2099/1", "2020-01-10", NULL);
        parse(&q, corpus[c], "TV/2099/1", "2020-01-10", NULL);
        EXPECT(p.st == CIK_OK && q.st == CIK_OK, "parse failed");
        EXPECT(p.e.n == q.e.n && (p.e.n == 0 || memcmp(p.e.e, q.e.e, p.e.n * sizeof p.e.e[0]) == 0),
               "corpus %zu: two runs differ", c);
        size_t len = strlen(corpus[c]);
        for (size_t i = 0; i < p.e.n; i++) {
            const am_edit *e = &p.e.e[i];
            const seg_unit *u = &p.s.u[e->carrier_unit];
            const am_text_ref *refs[] = {&e->old_text, &e->new_text, &e->opening, &e->closing};
            for (size_t r = 0; r < 4; r++) {
                for (uint32_t k = 0; k < refs[r]->count; k++) {
                    am_span sp = refs[r]->spans[k];
                    EXPECT(sp.begin < sp.end && sp.end <= len,
                           "corpus %zu edit %zu: span %llu..%llu", c, i,
                           (unsigned long long)sp.begin, (unsigned long long)sp.end);
                    EXPECT(k == 0 || refs[r]->spans[k - 1].end <= sp.begin, "spans out of order");
                    /* old and new texts lie inside the carrier */
                    if (r < 2)
                        EXPECT(u->start <= sp.begin && sp.end <= u->end,
                               "corpus %zu edit %zu: text outside %s", c, i, u->address);
                }
            }
            EXPECT(e->commences.clause.end <= len, "clause span");
        }
        done(&p);
        done(&q);
    }
}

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
    parse_t ok;
    parse(&ok, corpus[0], "TV/2099/1", "2020-01-10", NULL);
    size_t want = ok.e.n;
    for (int b = 0; b < 400; b++) {
        /* the segmenter and scanner run with the ordinary allocator; only the
         * parser's allocations fail */
        cik_allocator pub = {sizeof pub, NULL, fail_alloc, fail_realloc, fail_free};
        cik_alloc fa;
        cik_alloc_init(&fa, &pub);
        am_edits e;
        budget = b;
        cik_status st = cik_amend_build(&fa, (const unsigned char *)corpus[0], strlen(corpus[0]),
                                        "TV/2099/1", "2020-01-10", &ok.s, ok.res, &e);
        if (st == CIK_OK) {
            EXPECT(e.n == want, "budget %d: %zu edits, want %zu", b, e.n, want);
            cik_amend_free(&fa, &e);
            break;
        }
        EXPECT(st == CIK_ERROR_OUT_OF_MEMORY && e.n == 0 && e.e == NULL, "budget %d: status %d", b,
               (int)st);
    }
    done(&ok);
}

/* The i-th edit's support class, and (when not NULL) a target at index k. */
static const am_edit *edit_at(const parse_t *p, size_t i) {
    if (p->st || i >= p->e.n) {
        failures++;
        fprintf(stderr, "edit %zu missing (%zu edits) in:\n%s\n", i, p->e.n, p->text);
        return NULL;
    }
    return &p->e.e[i];
}

/* A2b: recognition rules for the gaps the A2 held-out evaluation found, each
 * with a case it must not fire on; and every accepted target's evidence. */
static void test_a2b_targets(void) {
    mt_preamble = true;
    parse_t p;
    const am_edit *e;
    /* a whole instrument repealed: the instrument, evidenced by its citation */
    parse(&p,
          "1. § Hatályát veszti a Beruházásfejlesztési Magántőkealap alapkezelési feladatait "
          "ellátó szervezet kijelöléséről szóló 19/2022. (XII. 23.) GFM rendelet." CLOSING,
          "R/2026/NGM/12", "2026-02-26", NULL);
    EXPECT(p.e.n == 1, "whole: %zu edits", p.e.n);
    expect_edit(&p, 0, AM_REPEAL, "R/2022/GFM/19", NULL, NULL, NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_SUPPORTED && e->targets[0].ev_kind == AC_EV_INSTRUMENT,
               "whole: support %d evidence %d", (int)e->support, (int)e->targets[0].ev_kind);
    done(&p);
    /* not when a unit of it follows */
    parse(&p,
          "1. § Hatályát veszti a Beruházásfejlesztési Magántőkealap alapkezelési feladatait "
          "ellátó szervezet kijelöléséről szóló 19/2022. (XII. 23.) GFM rendelet 3. §-a." CLOSING,
          "R/2026/NGM/12", "2026-02-26", NULL);
    expect_edit(&p, 0, AM_REPEAL, "R/2022/GFM/19 § 3", NULL, NULL, NULL);
    done(&p);
    /* nor when words the scanner does not read follow it: never the whole act */
    parse(&p,
          "1. § Hatályát veszti a Beruházásfejlesztési Magántőkealap alapkezelési feladatait "
          "ellátó szervezet kijelöléséről szóló 19/2022. (XII. 23.) GFM rendelet második "
          "fejezete." CLOSING,
          "R/2026/NGM/12", "2026-02-26", NULL);
    for (size_t i = 0; i < p.e.n; i++)
        EXPECT(p.e.e[i].support != AM_SUPPORTED, "unread unit: edit %zu accepted (%s)", i,
               p.e.e[i].target_count ? p.e.e[i].targets[0].from : "-");
    done(&p);

    /* the instrument's own sunset is no amendment; a repeal beside it is */
    parse(&p,
          "1. § Hatályát veszti az Mt. 12. §-a.\n2. § Ez a törvény 2030. december 31-én hatályát "
          "veszti." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1, "sunset: %zu edits, want 1", p.e.n);
    expect_edit(&p, 0, AM_REPEAL, "TV/2012/1 § 12", NULL, NULL, NULL);
    done(&p);

    /* a subtitle named only by its title: the act, the title in within,
     * unsupported */
    parse(&p, "1. § Hatályát veszti az Mt. „Különös szabályok” alcíme." CLOSING, "TV/2099/1",
          "2020-01-10", NULL);
    expect_edit(&p, 0, AM_REPEAL, "TV/2012/1", NULL, NULL, NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_UNSUPPORTED_TARGET &&
                   strcmp(e->within, "„Különös szabályok” alcíme") == 0,
               "title: support %d within \"%s\"", (int)e->support, e->within);
    done(&p);
    /* a nested title: whatever the parser binds, the record that is accepted names the
     * decree, the outermost designation (res-0249, C2) */
    parse(
        &p,
        "1. § A környezetvédelmi termékdíjról szóló 2011. évi LXXXV. törvény végrehajtásáról szóló "
        "343/2011. (XII. 29.)\nKorm. rendelet 2. § (2) bekezdésében az „adó- és vámhatóság” "
        "szövegrész "
        "helyébe az „adóhatóság” szöveg lép." CLOSING,
        "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support != AM_SUPPORTED ||
                   strncmp(e->targets[0].from, "R/2011/KORM/343 ", 16) == 0,
               "nested title: %s support %d", e->targets[0].from, (int)e->support);
    done(&p);
    /* the list form (res-0249 b)): the parser binds the act, the verifier the decree; the
     * record is accepted after correction with the proposal's act kept */
    parse(
        &p,
        "4. § A környezetvédelmi termékdíjról szóló 2011. évi LXXXV. törvény végrehajtásáról szóló "
        "343/2011. (XII. 29.)\nKorm. rendelet\na) 2. § (2) bekezdésében az „adó- és vámhatóság” "
        "szövegrész helyébe az „adóhatóság”,\nb) 2/A. § (1) bekezdésében az „adó- és vámhatóság” "
        "szövegrész helyébe az „adóhatóság”\nszöveg lép." CLOSING,
        "TV/2099/1", "2020-01-10", NULL);
    for (size_t q = 0; q < p.e.n; q++) {
        e = &p.e.e[q];
        if (e->support == AM_SUPPORTED)
            EXPECT(strncmp(e->targets[0].from, "R/2011/KORM/343 ", 16) == 0, "nested list: %s",
                   e->targets[0].from);
        if (strstr(e->carrier, "§ 4 b)"))
            EXPECT(e->support == AM_SUPPORTED && (e->corrected & AM_CORR_INSTRUMENT) &&
                       !strcmp(e->proposed_instrument, "TV/2011/85"),
                   "nested list b): support %d corrected %u proposed %s", (int)e->support,
                   (unsigned)e->corrected, e->proposed_instrument);
    }
    done(&p);
    /* operation-specific completeness (step 4): one instruction's group */
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény 2. § a), b) és c) pontjában az "
          "„x” "
          "szövegrész helyébe az „y” szöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 3, "group: %zu records", p.e.n);
    for (size_t q = 0; q < p.e.n; q++)
        EXPECT(!p.e.e[q].group_incomplete && p.e.e[q].source_operation == p.e.e[0].source_operation,
               "group %zu: incomplete %d", q, p.e.e[q].group_incomplete);
    done(&p);
    parse(&p,
          "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény 2. § a) pontjában és 1. "
          "mellékletének "
          "táblázatában az „x” szövegrész helyébe az „y” szöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    {
        bool refused_sibling = false;
        for (size_t q = 0; q < p.e.n; q++)
            refused_sibling |= p.e.e[q].support != AM_SUPPORTED;
        for (size_t q = 0; q < p.e.n && refused_sibling; q++)
            EXPECT(p.e.e[q].group_incomplete, "a refused sibling: record %zu not marked", q);
    }
    done(&p);
    /* a designated unit targeted by no record: the group is incomplete (one of three points) */
    {
        const char *tx =
            "1. § Az Mt. 2. § a), b) és c) pontjában az „x” szövegrész helyébe az „y” szöveg lép.";
        vf_context vc;
        cik_alloc al;
        cik_alloc_init(&al, NULL);
        EXPECT(cik_vf_prepare(&al, (const unsigned char *)tx, strlen(tx), &vc) == CIK_OK,
               "prepare");
        am_edit one[1];
        memset(one, 0, sizeof one);
        one[0].support = AM_SUPPORTED;
        one[0].source_operation = 1;
        one[0].target_count = 1;
        snprintf(one[0].targets[0].from, sizeof one[0].targets[0].from, "TV/2012/1 § 2 a)");
        one[0].targets[0].ev_kind = AC_EV_CITED;
        one[0].targets[0].ev.begin = (uint64_t)(strstr(tx, "2. §") - tx);
        one[0].targets[0].ev.end = (uint64_t)(strstr(tx, " pontjában") - tx);
        am_edits g;
        memset(&g, 0, sizeof g);
        g.e = one;
        g.n = 1;
        cik_amend_complete_groups((const unsigned char *)tx, strlen(tx), &vc, &g);
        EXPECT(one[0].group_incomplete, "one of three points: the group is not incomplete");
        cik_vf_free(&al, &vc);
    }
    /* the same without the preamble: "Mt." declared nowhere, its instrument unread (C2) */
    mt_preamble = false;
    parse(&p, "1. § Hatályát veszti az Mt. 5. §-a." CLOSING, "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support != AM_SUPPORTED && e->verify[3] == 0, "undeclared Mt.: support %d",
               (int)e->support);
    done(&p);
    mt_preamble = true;
    /* a whole act repealed, without a title: supported */
    parse(&p, "1. § Hatályát veszti az Mt." CLOSING, "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_SUPPORTED && !e->within[0], "act: support %d", (int)e->support);
    done(&p);

    /* previous pair's unit, never every unit of the carrier */
    parse(&p,
          "1. § Az Mt. 10. § (1) bekezdésében a „jogát” szövegrész helyébe a „személyiségi "
          "jogát”, 56. § (2) bekezdésében a „joga” szövegrész helyébe a „személyiségi joga”, a "
          "„jog” szövegrész helyébe a „személyiségi jog” szöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 3, "pairs: %zu edits, want 3", p.e.n);
    expect_edit(&p, 2, AM_REPLACE_TEXT, "TV/2012/1 § 56 (2)", "jog", "személyiségi jog", NULL);
    done(&p);

    /* a table or title word belongs to the unit it follows */
    parse(&p,
          "1. § Az Mt. 6. § (1) bekezdésében, 1. melléklet címében, 2. § (3) bekezdésében a "
          "„prémium” szövegrész helyébe a „zöld prémium” szöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 3, "divisions: %zu edits, want 3", p.e.n);
    for (size_t i = 0; i < p.e.n; i++) {
        e = &p.e.e[i];
        bool annex = strstr(e->targets[0].from, "melleklet") != NULL;
        EXPECT(annex ? (e->incomplete & AM_INC_TITLE) && e->support == AM_UNSUPPORTED_TARGET
                     : !(e->incomplete & AM_INC_TITLE) && e->support == AM_SUPPORTED,
               "division: %s support %d", e->targets[0].from, (int)e->support);
    }
    done(&p);
    /* the same title word over a single unit still applies */
    parse(&p,
          "1. § Az Mt. 1. melléklet címében a „prémium” szövegrész helyébe a „zöld prémium” "
          "szöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_UNSUPPORTED_TARGET, "one title: support %d", (int)e->support);
    done(&p);
}

static void test_a2b_texts(void) {
    mt_preamble = true;
    parse_t p;
    const am_edit *e;
    /* a quotation naming a unit by its title is not the new wording */
    parse(&p,
          "1. § Az Mt. „Különös szabályok” alcíme a következő 12/A. §-sal egészül ki:\n„12/A. § "
          "Új szöveg.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_INSERT, "TV/2012/1 § 12/A", NULL, "12/A. § Új szöveg.", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_SUPPORTED && e->targets[0].ev_kind == AC_EV_LABEL,
               "title name: support %d", (int)e->support);
    done(&p);

    /* a quotation inside bracketed opening words is theirs */
    parse(&p,
          "1. § Az Mt. 55. § (1) bekezdése a következő m) ponttal egészül ki:\n[A „szülői” "
          "szabadság idejére jár]\n„m) a szülői szabadság idejére,”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_INSERT, "TV/2012/1 § 55 (1) m)", NULL, "m) a szülői szabadság idejére,",
                NULL);
    if ((e = edit_at(&p, 0))) {
        char buf[128];
        text_of(&p, &e->opening, buf, sizeof buf);
        EXPECT(strcmp(buf, "A „szülői” szabadság idejére jár") == 0 && e->support == AM_SUPPORTED,
               "bracket: opening \"%s\" support %d", buf, (int)e->support);
    }
    done(&p);

    /* a title replaced as "… címének helyébe a következő rendelkezés lép" */
    parse(&p,
          "1. § Az Mt. XIV. Fejezet címének helyébe a következő rendelkezés lép:\n„ÚJ CÍM”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_REPLACE_TITLE, NULL, NULL, "ÚJ CÍM", NULL);
    done(&p);
    /* "alcíme helyébe": the whole subtitle, not its title */
    parse(&p,
          "1. § Az Mt. 5. alcíme helyébe a következő rendelkezés lép:\n„5. Új alcím\n12. § "
          "Szöveg.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_REENACT, NULL, NULL, NULL, NULL);
    done(&p);
    /* "alcíme helyébe" with no section in the new wording: still the whole
     * subtitle, never its title */
    parse(&p, "1. § Az Mt. 5. alcíme helyébe a következő rendelkezés lép:\n„5. Új alcím”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_REENACT, NULL, NULL, NULL, NULL);
    done(&p);

    /* a new chapter: the chapter first, then its sections */
    parse(&p,
          "1. § Az Mt. a 28. §-t követően a következő III/A. Fejezettel egészül ki:\n„III/A. "
          "FEJEZET\nÚJ FEJEZET\n28/A. § Első.\n28/B. § Második.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_INSERT, "TV/2012/1 fejezet:III/A", NULL, NULL, NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->target_count == 2 && strcmp(e->targets[1].from, "TV/2012/1 § 28/A") == 0 &&
                   strcmp(e->targets[1].to, "TV/2012/1 § 28/B") == 0 && e->support == AM_SUPPORTED,
               "chapter: %u targets, support %d", e->target_count, (int)e->support);
    done(&p);
}

static void test_a2b_time(void) {
    mt_preamble = true;
    parse_t p;
    const am_edit *e;
    /* an hour of a stated day */
    parse(&p,
          "1. § Hatályát veszti az Mt. 12. §-a.\n2. § Ez a törvény 2020. január 20-án 18.00 "
          "órakor lép hatályba.\n",
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_REPEAL, "TV/2012/1 § 12", NULL, NULL, "2020-01-20");
    if ((e = edit_at(&p, 0)))
        EXPECT(e->commences.hour == 18 && e->support == AM_SUPPORTED && !e->corrected,
               "hour %u support %d (the parser's own reading, not a correction)", e->commences.hour,
               (int)e->support);
    done(&p);
    /* an hour in a clause that names the carrier */
    parse(&p,
          "1. § Hatályát veszti az Mt. 12. §-a.\n2. § (1) Ez a törvény a kihirdetését követő "
          "napon lép hatályba.\n(2) Az 1. § 2020. január 20-án 18.00 órakor lép hatályba.\n",
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_REPEAL, "TV/2012/1 § 12", NULL, NULL, "2020-01-20");
    if ((e = edit_at(&p, 0)))
        EXPECT(e->commences.hour == 18 && !e->corrected, "named hour %u (uncorrected)",
               e->commences.hour);
    done(&p);
    /* an hour on a relative day */
    parse(&p,
          "1. § Hatályát veszti az Mt. 12. §-a.\n2. § (1) Ez a törvény 2020. február 1-jén lép "
          "hatályba.\n(2) Az 1. § a kihirdetése napján 14 órakor lép hatályba.\n",
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_REPEAL, "TV/2012/1 § 12", NULL, NULL, "2020-01-10");
    if ((e = edit_at(&p, 0)))
        EXPECT(e->commences.hour == 14 && e->commences.kind == AM_TIME_RELATIVE && !e->corrected,
               "relative hour %u kind %d", e->commences.hour, (int)e->commences.kind);
    done(&p);
    /* "…-kor" without an hour is an event */
    parse(&p,
          "1. § Hatályát veszti az Mt. 12. §-a.\n2. § Ez a törvény a veszélyhelyzet "
          "megszűnésekor lép hatályba.\n",
          "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_UNRESOLVED_TEMPORAL, "event: support %d", (int)e->support);
    done(&p);

    /* a clause dating part of the carrier's content: no single time */
    parse(&p,
          "1. § Az Mt. a 28. §-t követően a következő 28/A. és 28/B. §-sal egészül ki:\n„28/A. § "
          "Első.\n28/B. § Második.”\n2. § (1) Ez a törvény – a (2) bekezdésben foglalt kivétellel "
          "– 2020. február 1-jén lép hatályba.\n(2) Az 1. §-nak az Mt. 28/B. §-át megállapító "
          "rendelkezése 2020. március 1-jén lép hatályba.\n",
          "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT((e->incomplete & AM_INC_TIME_PARTIAL) && e->support == AM_UNRESOLVED_TEMPORAL,
               "partial: incomplete %#x support %d", e->incomplete, (int)e->support);
    done(&p);
    /* a clause naming the whole carrier dates it */
    parse(&p,
          "1. § Az Mt. a 28. §-t követően a következő 28/A. és 28/B. §-sal egészül ki:\n„28/A. § "
          "Első.\n28/B. § Második.”\n2. § (1) Ez a törvény – a (2) bekezdésben foglalt kivétellel "
          "– 2020. február 1-jén lép hatályba.\n(2) Az 1. § 2020. március 1-jén lép hatályba.\n",
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_INSERT, NULL, NULL, NULL, "2020-03-01");
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_SUPPORTED, "whole carrier: support %d", (int)e->support);
    done(&p);
}

/* Every accepted edit's targets carry evidence inside the text, and the
 * stored verdict is the validator's. */
static void test_a2b_evidence(void) {
    mt_preamble = true;
    parse_t p;
    parse(&p,
          "1. § Az Mt. 10. § (1) bekezdésében a „jogát” szövegrész helyébe a „személyiségi jogát” "
          "szöveg lép.\n2. § Az Mt. 7. §-a helyébe a következő rendelkezés lép:\n„7. § Tilos.”\n3. "
          "§ (1) Hatályát veszti az Mt.\na) 2. § (2) bekezdés b) pontja,\nb) 5. §-a." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 4, "evidence: %zu edits", p.e.n);
    for (size_t i = 0; i < p.e.n; i++) {
        const am_edit *e = &p.e.e[i];
        EXPECT(e->support == AM_SUPPORTED && e->refusal == 0, "evidence %zu: support %d", i,
               (int)e->support);
        for (uint32_t k = 0; k < e->target_count; k++)
            EXPECT(e->targets[k].ev_kind != AC_EV_NONE &&
                       e->targets[k].ev.end > e->targets[k].ev.begin &&
                       e->targets[k].ev.end <= strlen(p.text),
                   "evidence %zu/%u: kind %d", i, k, (int)e->targets[k].ev_kind);
    }
    done(&p);
}

/* A2b, from the corpus-differential audit: each rule with its case. */
static void test_a2b_audit(void) {
    mt_preamble = true;
    parse_t p;
    const am_edit *e;
    /* an act named inside another's title: the whole-instrument target is
     * never the first act */
    parse(&p,
          "1. § Hatályát veszti a közbeszerzésekről szóló 2003. évi CXXIX. törvény, valamint a "
          "közbeszerzéssel összefüggésben egyes törvények módosításáról szóló 2004. évi XCVII. "
          "törvény." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    for (size_t i = 0; i < p.e.n; i++)
        EXPECT(p.e.e[i].support != AM_SUPPORTED, "title chain: edit %zu accepted (%s)", i,
               p.e.e[i].target_count ? p.e.e[i].targets[0].from : "-");
    done(&p);

    /* "E törvény hatálybalépésével …": a time, not the instrument's own
     * provision; the repeal is kept, never dropped */
    parse(&p,
          "1. § E törvény hatálybalépésével egyidejűleg hatályát veszti a Polgári Törvénykönyv "
          "hatálybalépéséről és végrehajtásáról szóló 1960. évi 11. törvényerejű rendelet 91/A. "
          "§-a." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n >= 1, "time phrase: %zu edits, want the repeal kept", p.e.n);
    done(&p);

    /* a renumbering: one replacement, refused; no insertion without the removal */
    parse(&p, "1. § Az Mt. 8/A. §-a helyébe a következő 8/B. § lép:\n„8/B. § Új szöveg.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1, "renumbering: %zu edits, want 1", p.e.n);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->operation == AM_REENACT && e->support != AM_SUPPORTED,
               "renumbering: operation %d support %d", (int)e->operation, (int)e->support);
    done(&p);
    /* a replacement that goes on to a new unit still splits */
    parse(&p,
          "1. § Az Mt. 8/A. §-a helyébe a következő rendelkezés lép:\n„8/A. § Régi.\n8/B. § "
          "Új.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "split: %zu edits, want 2", p.e.n);
    done(&p);

    /* a subtitle named by its title as the object: unsupported, not the
     * section it follows */
    parse(&p,
          "1. § Az Mt. 42/B. §-át követő „Régi cím” alcíme helyébe a következő alcím lép:\n„Új "
          "cím”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_UNSUPPORTED_TARGET && strcmp(e->within, "„Régi cím” alcíme") == 0,
               "title object: support %d within \"%s\"", (int)e->support, e->within);
    done(&p);

    /* a title naming the place, not the object: the section is the object */
    parse(&p,
          "1. § Az Mt. „Régi cím” alcímet követő 8/A. §-a helyébe a következő rendelkezés "
          "lép:\n„8/A. § Új.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_REENACT, "TV/2012/1 § 8/A", NULL, "8/A. § Új.", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_SUPPORTED && !e->within[0], "title place: support %d within \"%s\"",
               (int)e->support, e->within);
    done(&p);

    /* a new point in an annex part named by its title: unsupported */
    parse(&p,
          "1. § Az Mt. 2. melléklet „B) Krónikus ellátás” része a következő 20. ponttal egészül "
          "ki:\n„20. gyermek palliatív ellátás”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_UNSUPPORTED_TARGET, "point in a titled part: support %d (%s)",
               (int)e->support, e->target_count ? e->targets[0].from : "-");
    done(&p);

    /* a point re-enacted with its sub-points: one re-enactment, no split */
    parse(&p,
          "1. § Az Mt. 2. § (4) bekezdés a) pontja helyébe a következő rendelkezés lép:\n„aa) "
          "első,\nab) második,\nac) harmadik.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1, "sub-points: %zu edits, want 1", p.e.n);
    expect_edit(&p, 0, AM_REENACT, "TV/2012/1 § 2 (4) a)", NULL, NULL, NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->support == AM_SUPPORTED, "sub-points: support %d", (int)e->support);
    done(&p);

    /* a title replaced with a section: a re-enactment */
    parse(&p,
          "1. § Az Mt. 27/B. §-a és az azt megelőző alcím címe helyébe a következő rendelkezés "
          "lép:\n„Új alcím\n27/B. § Szöveg.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    expect_edit(&p, 0, AM_REENACT, NULL, NULL, NULL, NULL);
    done(&p);

    /* a new chapter in place of a title: refused */
    parse(&p,
          "1. § Az Mt. XIV. Fejezet 7. címe helyébe a következő XIV/A. Fejezet lép:\n„XIV/A. "
          "FEJEZET ÚJ ELJÁRÁS”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    for (size_t i = 0; i < p.e.n; i++)
        EXPECT(p.e.e[i].support != AM_SUPPORTED, "chapter for a title: edit %zu accepted", i);
    done(&p);

    /* a section label printed without its "§": a point directly in an act is
     * no address */
    parse(&p, "1. § Az Mt. a következő 20/B. §-sal egészül ki:\n„20/B. (1) Szöveg.”" CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    for (size_t i = 0; i < p.e.n; i++)
        if (p.e.e[i].target_count && strcmp(p.e.e[i].targets[0].from, "TV/2012/1 20/B.") == 0)
            EXPECT(p.e.e[i].support != AM_SUPPORTED, "point in an act accepted");
    done(&p);
}

/* Review of 2026-12-15: structural scope, self-references, lifecycle events,
 * the act named in an ancestor, declarations in brackets. */
static void test_a2b_decisions(void) {
    mt_preamble = true;
    parse_t p;
    const am_edit *e;
    /* the opening words of one listed unit only */
    parse(&p,
          "1. § Az Mt.\na) 5. § (1) bekezdés nyitó szövegrészében a „jog” szövegrész helyébe a "
          "„személyiségi jog”,\nb) 6. § (2) bekezdésében a „jog” szövegrész helyébe a "
          "„személyiségi jog”\nszöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "scope: %zu edits", p.e.n);
    for (size_t i = 0; i < p.e.n; i++) {
        e = &p.e.e[i];
        bool five = strcmp(e->targets[0].from, "TV/2012/1 § 5 (1)") == 0;
        EXPECT(e->targets[0].scope == (five ? AC_SCOPE_OPENING : AC_SCOPE_UNIT) &&
                   e->support == AM_SUPPORTED,
               "scope: %s scope %u support %d", e->targets[0].from, e->targets[0].scope,
               (int)e->support);
    }
    done(&p);
    parse(&p,
          "1. § Az Mt. 5. § (1) bekezdés záró szövegrészében a „jog” szövegrész helyébe a "
          "„személyiségi jog” szöveg lép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->targets[0].scope == AC_SCOPE_CLOSING && e->support == AM_SUPPORTED,
               "closing: scope %u", e->targets[0].scope);
    done(&p);

    /* an annex named in the parent's words: each item's own scope and
     * division, never a sibling's */
    parse(
        &p,
        "1. § Az Mt. 1. melléklet\na) címében a „x” szövegrész helyébe az „y” szöveg,\nb) II. pont "
        "15. alpontjában a „z” szövegrész helyébe a „w” szöveg\nlép." CLOSING,
        "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "annex items: %zu edits", p.e.n);
    if (p.e.n == 2) {
        EXPECT(p.e.e[0].targets[0].scope == AC_SCOPE_TITLE && p.e.e[0].support != AM_SUPPORTED,
               "annex item a): scope %u support %d", p.e.e[0].targets[0].scope,
               (int)p.e.e[0].support);
        EXPECT(p.e.e[1].targets[0].scope == AC_SCOPE_UNIT && p.e.e[1].support != AM_SUPPORTED &&
                   strstr(p.e.e[1].within, "II. pont") != NULL,
               "annex item b): scope %u support %d within \"%s\"", p.e.e[1].targets[0].scope,
               (int)p.e.e[1].support, p.e.e[1].within);
    }
    done(&p);

    /* a long division in accented text: within is cut at a character */
    parse(&p,
          "1. § Az Mt. 1. melléklet\na) II. fejezet 1. pont A) pontjának d) alpontjában, a 2. pont "
          "A) pontjának b) alpontjában, valamint a 3. pont A) pontjának c) alpontjában az „x” "
          "szövegrész helyébe az „y” szöveg,\nb) címében a „z” szövegrész helyébe a „w” "
          "szöveg\nlép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    for (size_t i = 0; i < p.e.n; i++) {
        const unsigned char *w = (const unsigned char *)p.e.e[i].within;
        size_t n = strlen(p.e.e[i].within), k = 0, len = 1;
        while (k < n && (len = cik_utf8_valid(w + k, n - k)) != 0)
            k += len; /* the whole string, character by character */
        EXPECT(k == n, "within of edit %zu is not valid UTF-8 at byte %zu", i, k);
    }
    EXPECT(p.e.n >= 1 && strlen(p.e.e[0].within) > 100, "long division: \"%s\"",
           p.e.n ? p.e.e[0].within : "");
    done(&p);

    /* an identified provision of the instrument itself: recognised, unsupported */
    parse(&p, "1. § Hatályát veszti e törvény 5. §-a." CLOSING, "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->self_ref == AM_SELF_INTERNAL && e->support == AM_UNSUPPORTED_TARGET,
               "internal: self %u support %d", e->self_ref, (int)e->support);
    done(&p);
    /* a bare unit, no other act designated: internal too */
    parse(&p, "1. § Hatályát veszti a 13. § (2) bekezdése." CLOSING, "TV/2099/1", "2020-01-10",
          NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->self_ref == AM_SELF_INTERNAL && e->support == AM_UNSUPPORTED_TARGET,
               "bare: self %u support %d", e->self_ref, (int)e->support);
    done(&p);
    /* another act designated but not bound: refused */
    parse(&p, "1. § Hatályát veszti az Xyz. 5. §-a." CLOSING, "TV/2099/1", "2020-01-10", NULL);
    if ((e = edit_at(&p, 0)))
        EXPECT(e->self_ref == AM_SELF_UNBOUND && e->support == AM_REFUSED,
               "unbound: self %u support %d", e->self_ref, (int)e->support);
    done(&p);

    /* the instrument's own sunset: a lifecycle event, no edit */
    parse(&p,
          "1. § Hatályát veszti az Mt. 12. §-a.\n2. § Ez a törvény 2030. december 31-én hatályát "
          "veszti." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 1 && p.e.nv == 1 && p.e.v[0].kind == AM_EVENT_SUNSET &&
               strcmp(p.e.v[0].when.date, "2030-12-31") == 0,
           "sunset: %zu edits, %zu events", p.e.n, p.e.nv);
    done(&p);

    /* a sub-point whose act is named in its section's opening words */
    parse(&p,
          "1. § Az Mt.\na) 5. §-ában\naa) az „x” szövegrész helyébe az „y” szöveg,\nab) a „z” "
          "szövegrész helyébe a „w” szöveg\nlép." CLOSING,
          "TV/2099/1", "2020-01-10", NULL);
    for (size_t i = 0; i < p.e.n; i++)
        EXPECT(p.e.e[i].target_count && strncmp(p.e.e[i].targets[0].from, "TV/2012/1", 9) == 0,
               "ancestor act: edit %zu target %s", i,
               p.e.e[i].target_count ? p.e.e[i].targets[0].from : "-");
    EXPECT(p.e.n >= 1, "ancestor act: no edit");
    done(&p);

    /* a sub-point under a declared short name ("2. § Az R4. … b) … ba)") */
    parse(&p,
          "1. § A nemzeti köznevelésről szóló törvény végrehajtásáról szóló 229/2012. (VIII. 28.) "
          "Korm. rendelet (a továbbiakban: R4.) 2. §-a helyébe a következő rendelkezés lép:\n„2. § "
          "Új.”\n2. § Az R4.\na) 29. § (1) bekezdésében a „november” szövegrész helyébe az "
          "„október” szöveg,\nb) 38/A. § (1) bekezdés b) pontjában\nba) az „x” szövegrész helyébe "
          "az „y” szöveg,\nbb) a „z” szövegrész helyébe a „w” szöveg\nlép." CLOSING,
          "R/2099/KORM/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 4, "declared name, sub-points: %zu edits", p.e.n);
    for (size_t i = 2; i < p.e.n; i++)
        EXPECT(strcmp(p.e.e[i].targets[0].from, "R/2012/KORM/229 § 38/A (1) b)") == 0 &&
                   p.e.e[i].support == AM_SUPPORTED,
               "declared name, sub-point %zu: %s", i, p.e.e[i].targets[0].from);
    done(&p);

    /* a short name declared in brackets, holding parentheses */
    parse(&p,
          "1. § (1) A kis- és középvállalkozásokról szóló 37/2011. (III. 22.) Korm. rendelet [a "
          "továbbiakban: 37/2011. (III. 22.) Korm. r.] 1. §-a helyébe a következő rendelkezés "
          "lép:\n„1. § Új.”\n(2) A 37/2011. (III. 22.) Korm. r. 2. §-a helyébe a következő "
          "rendelkezés lép:\n„2. § Más.”" CLOSING,
          "R/2099/KORM/1", "2020-01-10", NULL);
    EXPECT(p.e.n == 2, "bracket declaration: %zu edits", p.e.n);
    if (p.e.n == 2)
        EXPECT(strcmp(p.e.e[1].targets[0].from, "R/2011/KORM/37 § 2") == 0,
               "bracket declaration: %s", p.e.e[1].targets[0].from);
    done(&p);
}

/* A3 phase 0: a qualifier binds only the designation it attaches to (amend.h, am_bind). Each
 * fixture lists its records in order: target, scope (AM_SCOPE_UNBOUND: refused) and the
 * sentence bits the record must carry (-1: not checked). Positive controls bind; negative
 * controls refuse. */
typedef struct {
    const char *target;
    unsigned scope;
    int sentences;
} bind_want;

typedef struct {
    const char *name;
    const char *text;
    size_t n;
    bind_want w[8];
} bind_case;

#define U AC_SCOPE_UNIT
#define OP AC_SCOPE_OPENING
#define CL AC_SCOPE_CLOSING
#define TI AC_SCOPE_TITLE
#define UB AM_SCOPE_UNBOUND
#define RT " az „x” szövegrész helyébe az „y” szöveg lép." CLOSING
#define T(s) "TV/2012/1 § " s

static const bind_case BIND_CASES[] = {
    /* positive controls */
    {"distributed (a6r-0232)",
     "1. § Az Mt. 2. § (7) bekezdésében, 16. § (1) bekezdésében, valamint 17. § (2) bekezdés "
     "záró szövegrészében" RT,
     3,
     {{T("2 (7)"), U, -1}, {T("16 (1)"), U, -1}, {T("17 (2)"), CL, -1}}},
    {"grouped then section (a6r-0973)",
     "1. § Az Mt. 4. § (1) és (3) bekezdésében, 6. § (1) és (2) bekezdésében és 7. § záró "
     "szövegrészében" RT,
     5,
     {{T("4 (1)"), U, -1},
      {T("4 (3)"), U, -1},
      {T("6 (1)"), U, -1},
      {T("6 (2)"), U, -1},
      {T("7"), CL, -1}}},
    {"range then opening (a6r-1486)",
     "1. § Az Mt. 5. § (1)–(3) és (6) bekezdésében, valamint 5. § (7) bekezdés nyitó "
     "szövegrészében" RT,
     5,
     {{T("5 (1)"), U, -1},
      {T("5 (2)"), U, -1},
      {T("5 (3)"), U, -1},
      {T("5 (6)"), U, -1},
      {T("5 (7)"), OP, -1}}},
    {"illetve, section opening (a6r-1265)",
     "1. § Az Mt. 32/A. § (4g) bekezdésében, illetve a 83/A. § nyitó szövegrészében" RT,
     2,
     {{T("32/A (4g)"), U, -1}, {T("83/A"), OP, -1}}},
    {"nested points, plain locative",
     "1. § Az Mt. 20. § (1) bekezdés a) és b) pontjában" RT,
     2,
     {{T("20 (1) a)"), U, -1}, {T("20 (1) b)"), U, -1}}},
    {"nested points, shared opening",
     "1. § Az Mt. 20. § (1) bekezdés a) és b) pont nyitó szövegrészében" RT,
     2,
     {{T("20 (1) a)"), OP, -1}, {T("20 (1) b)"), OP, -1}}},
    {"differently qualified consecutive",
     "1. § Az Mt. 5. § (1) bekezdés nyitó szövegrészében és 5. § (2) bekezdés záró "
     "szövegrészében" RT,
     2,
     {{T("5 (1)"), OP, -1}, {T("5 (2)"), CL, -1}}},
    {"labels under one head share",
     "1. § Az Mt. 5. § (2) és (3) bekezdés nyitó szövegrészében" RT,
     2,
     {{T("5 (2)"), OP, -1}, {T("5 (3)"), OP, -1}}},
    {"qualifier first, locative after",
     "1. § Az Mt. 5. § (1) bekezdés záró szövegrészében, valamint 6. § (2) bekezdésében" RT,
     2,
     {{T("5 (1)"), CL, -1}, {T("6 (2)"), U, -1}}},
    {"genitive head, bevezető rendelkezés (a6i-170)",
     "1. § Az Mt. 12. § (1) bekezdésének bevezető rendelkezésében" RT,
     1,
     {{T("12 (1)"), OP, -1}}},
    {"felvezető szövegrész",
     "1. § Az Mt. 8. § (3) bekezdés felvezető szövegrészében" RT,
     1,
     {{T("8 (3)"), OP, -1}}},
    {"repeal of text",
     "1. § Hatályát veszti az Mt. 2. § (7) bekezdésében és 17. § (2) bekezdés záró "
     "szövegrészében a „régi” szövegrész." CLOSING,
     2,
     {{T("2 (7)"), U, -1}, {T("17 (2)"), CL, -1}}},
    {"sentence words of one designation",
     "1. § Az Mt. 2. § (1) bekezdésében és 3. § (2) bekezdés második mondatában" RT,
     2,
     {{T("2 (1)"), U, 0}, {T("3 (2)"), U, 2}}},
    {"no scope words: unchanged",
     "1. § Az Mt. 2. § (1) bekezdésében és 3. § (2) bekezdésében" RT,
     2,
     {{T("2 (1)"), U, -1}, {T("3 (2)"), U, -1}}},
    {"one designation, closing",
     "1. § Az Mt. 5. § (1) bekezdés záró szövegrészében" RT,
     1,
     {{T("5 (1)"), CL, -1}}},
    {"section range, then plain locatives (R/2016/KORM/328)",
     "1. § Az Mt. 4–6. § nyitó szövegrészében, 7. §-ában, 9. § nyitó szövegrészében" RT,
     3,
     {{T("4"), OP, -1}, {T("7"), U, -1}, {T("9"), OP, -1}}},
    {"provisions of a section: a head, no qualifier",
     "1. § Az Mt. 194. § rendelkezései helyébe az alábbi szövegrész lép: „194. § Új.”" CLOSING,
     1,
     {{T("194"), U, -1}}},
    /* negative controls: refused */
    {"repeated head",
     "1. § Az Mt. 5. § (2) bekezdés és (3) bekezdés nyitó szövegrészében" RT,
     2,
     {{T("5 (2)"), UB, -1}, {T("5 (3)"), OP, -1}}},
    {"qualifier outside the table",
     "1. § Az Mt. 5. § (2) bekezdés nyitó mondatában" RT,
     1,
     {{T("5 (2)"), UB, -1}}},
    {"unknown adjective with szövegrész",
     "1. § Az Mt. 5. § (2) bekezdésében és 6. § (1) bekezdés középső szövegrészében" RT,
     2,
     {{T("5 (2)"), U, -1}, {T("6 (1)"), UB, -1}}},
    {"two sets of sentence words",
     "1. § Az Mt. 2. § (1) bekezdés első mondatában és 3. § (2) bekezdés második mondatában" RT,
     2,
     {{T("2 (1)"), UB, -1}, {T("3 (2)"), UB, -1}}},
    {"a pair whose quotation is not read keeps its designations",
     "1. § Az Mt. 2. § (1) bekezdésében az X szövegrész helyett, valamint a 3. § (2) "
     "bekezdésében" RT,
     1,
     {{T("3 (2)"), U, -1}}},
    {"designation not located",
     "1. § Az Mt. 5. és 6. § nyitó szövegrészében" RT,
     2,
     {{T("5"), UB, -1}, {T("6"), UB, -1}}},
    {"unread word before scope words",
     "1. § Az Mt. 2. § (1) bekezdés szerinti és 3. § (2) bekezdés nyitó szövegrészében" RT,
     2,
     {{T("2 (1)"), UB, -1}, {T("3 (2)"), OP, -1}}},
};

#undef U
#undef OP
#undef CL
#undef TI
#undef UB
#undef RT
#undef T

static int bind_case_failures(const bind_case *c) {
    int before = failures;
    parse_t p;
    parse(&p, c->text, "TV/2099/1", "2020-01-10", NULL);
    EXPECT(p.st == CIK_OK && p.e.n == c->n, "bind %s: %zu edits, want %zu", c->name, p.e.n, c->n);
    for (size_t i = 0; i < p.e.n && i < c->n && p.st == CIK_OK; i++) {
        const am_edit *e = &p.e.e[i];
        const bind_want *w = &c->w[i];
        EXPECT(e->target_count && strcmp(e->targets[0].from, w->target) == 0,
               "bind %s: record %zu target %s, want %s", c->name, i,
               e->target_count ? e->targets[0].from : "(none)", w->target);
        if (!e->target_count)
            continue;
        EXPECT(e->targets[0].scope == w->scope, "bind %s: %s scope %u (%s), want %u", c->name,
               w->target, e->targets[0].scope, cik_am_bind_name(e->targets[0].bind), w->scope);
        if (w->scope == AM_SCOPE_UNBOUND)
            EXPECT(e->support != AM_SUPPORTED, "bind %s: %s unbound but supported", c->name,
                   w->target);
        else if (e->targets[0].scope != AC_SCOPE_UNIT)
            EXPECT(e->support == AM_SUPPORTED, "bind %s: %s support %d", c->name, w->target,
                   (int)e->support);
        if (w->sentences >= 0)
            EXPECT(e->sentences == (uint32_t)w->sentences, "bind %s: %s sentences %u, want %d",
                   c->name, w->target, e->sentences, w->sentences);
    }
    done(&p);
    return failures - before;
}

static void test_phase0_binding(void) {
    mt_preamble = true;
    size_t failed = 0, n = sizeof BIND_CASES / sizeof BIND_CASES[0];
    for (size_t k = 0; k < n; k++)
        failed += bind_case_failures(&BIND_CASES[k]) != 0;
    if (failed)
        fprintf(stderr, "phase 0 binding: %zu of %zu fixtures failed\n", failed, n);
}

int main(void) {
    test_recognisers();
    test_list_items();
    test_expansion();
    test_insert_targets();
    test_insert_headings();
    test_short_names();
    test_court();
    test_instruction_of_instruction();
    test_annex_refs();
    test_openings_and_siblings();
    test_broken_references();
    test_opening_words_named();
    test_bracket_declaration();
    test_titles_and_numbered_refs();
    test_annex_repeal();
    test_table_close_mark();
    test_unclosed_quotation();
    test_context();
    test_unsupported_and_time();
    test_a2b_targets();
    test_a2b_texts();
    test_a2b_time();
    test_a2b_evidence();
    test_a2b_audit();
    test_a2b_decisions();
    test_phase0_binding();
    mt_preamble = false; /* the corpus fixtures check offsets: as written */
    test_determinism_and_provenance();
    test_allocation_failures();
    if (failures) {
        fprintf(stderr, "test_amend: %d failure(s)\n", failures);
        return 1;
    }
    puts("test_amend: ok");
    return 0;
}
