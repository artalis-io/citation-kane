/*
 * The independent verifier (src/verify, A2c): the designator-chain grammar,
 * address completeness (C5) and the carrier's rebuilt address (item S), each
 * with positive and negative controls. The negative controls are the shapes
 * of the A2b held-out failures (res-0016-e, res-0257, res-0131).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/verify/verify.h"

static int failures;

#define CHECK(c)                                                                                   \
    do {                                                                                           \
        if (!(c)) {                                                                                \
            fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #c);                                \
            failures++;                                                                            \
        }                                                                                          \
    } while (0)

static void *xalloc(void *c, size_t n) {
    (void)c;
    return malloc(n);
}

static void *xrealloc(void *c, void *p, size_t n) {
    (void)c;
    return realloc(p, n);
}

static void xfree(void *c, void *p) {
    (void)c;
    free(p);
}

static const cik_alloc A = {NULL, xalloc, xrealloc, xfree};

/* ---- C5: an edit whose one target is evidenced by the citation at `ev` in `text` ---------- */

static const char *acts_on = "";

static uint8_t c5(const char *text, const char *ev, uint8_t kind, const char *from, const char *to,
                  const char *carrier_text) {
    size_t n = strlen(text);
    vf_context c;
    CHECK(cik_vf_prepare(&A, (const unsigned char *)text, n, &c) == CIK_OK);
    am_edit e;
    memset(&e, 0, sizeof e);
    e.target_count = 1;
    snprintf(e.targets[0].from, sizeof e.targets[0].from, "%s", from);
    snprintf(e.targets[0].to, sizeof e.targets[0].to, "%s", to ? to : "");
    e.targets[0].ev_kind = kind;
    const char *p = strstr(text, ev);
    CHECK(p != NULL);
    e.targets[0].ev.begin = (uint64_t)(p - text);
    e.targets[0].ev.end = e.targets[0].ev.begin + strlen(ev);
    if (carrier_text) {
        const char *q = strstr(text, carrier_text);
        CHECK(q != NULL);
        e.carrier_span.begin = (uint64_t)(q - text);
        e.carrier_span.end = e.carrier_span.begin + strlen(carrier_text);
    }
    snprintf(e.carrier, sizeof e.carrier, "R/2026/IM/4 \xC2\xA7 1");
    snprintf(e.instruction_acts_on, sizeof e.instruction_acts_on, "%s", acts_on);
    vf_result r;
    cik_vf_edit(&c, "R/2026/IM/4", &e, &r);
    cik_vf_free(&A, &c);
    return r.status[0];
}

#define T "R/2004/FVM/150"
#define S "\xC2\xA7"

static void test_c5(void) {
    const char *list = "c) 11. " S " (4), (5), 14. " S " (1) bekezd\xC3\xA9s\xC3\xA9"
                       "ben, 17. " S " (13) \xC3\xA9s (16) bekezd\xC3\xA9s\xC3\xA9"
                       "ben az \xE2\x80\x9E"
                       "az MVH"
                       "\xE2\x80\x9D sz\xC3\xB6vegr\xC3\xA9sz";
    /* positive controls: each unit the list names */
    CHECK(c5(list, "11. " S, AC_EV_CITED, T " " S " 11 (4)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(list, "11. " S, AC_EV_CITED, T " " S " 11 (5)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(list, "14. " S, AC_EV_CITED, T " " S " 14 (1)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(list, "17. " S, AC_EV_CITED, T " " S " 17 (16)", NULL, NULL) == VF_CONFIRMED);
    /* negative control, res-0016-e: the paragraphs dropped, the parser's span cut at "11. §" */
    CHECK(c5(list, "11. " S, AC_EV_CITED, T " " S " 11", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(list, "14. " S, AC_EV_CITED, T " " S " 14 (4)", NULL, NULL) == VF_CONTRADICTED);

    const char *pt = "a 92. " S " c) pontja 2022. november 30-\xC3\xA1n";
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 92 c)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 92 a)", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 9 c)", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 92", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 92 c) ca)", NULL, NULL) == VF_CONTRADICTED);

    const char *deep = "11. " S " (1) bekezd\xC3\xA9s a) pontj\xC3\xA1"
                       "ban \xC3\xA9s 11. " S " (8) bekezd\xC3\xA9s\xC3\xA9"
                       "ben";
    CHECK(c5(deep, "11. " S, AC_EV_CITED, T " " S " 11 (1) a)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(deep, "11. " S, AC_EV_CITED, T " " S " 11 (8)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(deep, "11. " S, AC_EV_CITED, T " " S " 11 (1)", NULL, NULL) == VF_CONTRADICTED);

    /* "(1) és (2) bekezdés b) pontjában": b) of each paragraph, or of the last only */
    const char *dist = "31/D. " S " (1) \xC3\xA9s (2) bekezd\xC3\xA9s b) pontj\xC3\xA1"
                       "ban";
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (1) b)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (2) b)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (1)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (2)", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (3) b)", NULL, NULL) == VF_CONTRADICTED);

    const char *minus = "4. " S " 1\xE2\x88\x92"
                        "4. pontj\xC3\xA1"
                        "ban";
    CHECK(c5(minus, "4. " S, AC_EV_CITED, T " " S " 4 2.", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(minus, "4. " S, AC_EV_CITED, T " " S " 4 5.", NULL, NULL) == VF_CONTRADICTED);

    const char *range = "f) 84. " S " (3)\xE2\x80\x93(5) bekezd\xC3\xA9se.";
    CHECK(c5(range, "84. " S, AC_EV_CITED, "TV/2005/183 " S " 84 (3)", "TV/2005/183 " S " 84 (5)",
             NULL) == VF_CONFIRMED);
    CHECK(c5(range, "84. " S, AC_EV_CITED, "TV/2005/183 " S " 84 (4)", NULL, NULL) ==
          VF_CONFIRMED); /* inside the named range */
    CHECK(c5(range, "84. " S, AC_EV_CITED, "TV/2005/183 " S " 84 (6)", NULL, NULL) ==
          VF_CONTRADICTED);

    const char *annex = "a 8. sz\xC3\xA1m\xC3\xBA mell\xC3\xA9kletének 2. pontj\xC3\xA1"
                        "ban";
    CHECK(c5(annex, "8. sz", AC_EV_CITED, T " melleklet:8 2.", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(annex, "8. sz", AC_EV_CITED, T " melleklet:8", NULL, NULL) == VF_CONTRADICTED);

    /* res-0257: a new annex point "3.7." given as "3." */
    const char *ins =
        "a k\xC3\xB6vetkez\xC5\x91 3.7. ponttal eg\xC3\xA9sz\xC3\xBCl ki: \xE2\x80\x9E"
        "3.7. az a tev\xC3\xA9kenys\xC3\xA9g\xE2\x80\x9D";
    CHECK(c5(ins, "3.7. az", AC_EV_LABEL, "TV/1995/117 melleklet:1 3.7.", NULL, NULL) ==
          VF_CONFIRMED);
    CHECK(c5(ins, "3.7. az", AC_EV_LABEL, "TV/1995/117 melleklet:1 3.", NULL, NULL) ==
          VF_CONTRADICTED);

    /* res-0131: an item naming a subtitle by its title, under the parent's annex */
    const char *par = "Hat\xC3\xA1ly\xC3\xA1t veszti az R. 2. mell\xC3\xA9klet\n"
                      "a) \xE2\x80\x9E"
                      "9. KATONAI SZAK\xE2\x80\x9D alc\xC3\xADm 8. pont 8.2. "
                      "alpontj\xC3\xA1"
                      "ban a \xE2\x80\x9E"
                      "szerinti\xE2\x80\x9D;\n"
                      "b) 8. pont 8.3. alpontj\xC3\xA1"
                      "ban a \xE2\x80\x9E"
                      "x\xE2\x80\x9D.";
    CHECK(c5(par, "R. 2. mell", AC_EV_PARENT, "R/2019/KORM/222 melleklet:2", NULL,
             "a) \xE2\x80\x9E"
             "9.") == VF_CONTRADICTED);
    CHECK(c5(par, "R. 2. mell", AC_EV_PARENT, "R/2019/KORM/222 melleklet:2 8. 8.3.", NULL,
             "b) 8. pont") == VF_CONFIRMED);
    CHECK(c5(par, "R. 2. mell", AC_EV_PARENT, "R/2019/KORM/222 melleklet:2", NULL, "b) 8. pont") ==
          VF_CONTRADICTED);

    /* a pending instruction's provision: the parent names it, the item what it acts on */
    const char *pend = "Nem l\xC3\xA9p hat\xC3\xA1lyba az \xC3\x89tv. m\xC3\xB3"
                       "d. 62. " S " (2) bekezd\xC3\xA9s\xC3\xA9vel meg\xC3\xA1llap\xC3\xADtott\n"
                       "d) 67. " S " (3) bekezd\xC3\xA9se.";
    acts_on = "TV/2012/157 " S " 67 (3)";
    CHECK(c5(pend, "62. " S, AC_EV_PARENT, "TV/2012/157 " S " 62 (2)", NULL, "d) 67.") ==
          VF_CONFIRMED);
    acts_on = "";
    CHECK(c5(pend, "62. " S, AC_EV_PARENT, "TV/2012/157 " S " 62 (2)", NULL, "d) 67.") ==
          VF_CONTRADICTED);

    /* outside the canonical grammar: refused whatever the text says */
    CHECK(c5(pt, "92. " S, AC_EV_CITED, "R/2010/FVM/29 (4a)", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5("a (4a) A szöveg", "(4a) A", AC_EV_LABEL, "R/2010/FVM/29 (4a)", NULL, NULL) ==
          VF_CONTRADICTED);
    /* nothing readable: unread, never confirmed */
    CHECK(c5("Ez a rendelet", "Ez a", AC_EV_CITED, T " " S " 2", NULL, NULL) == VF_UNREAD);
}

/* ---- item S: the carrier's address from the text ------------------------------------------- */

static uint8_t s_check(const char *text, const char *at, const char *carrier) {
    size_t n = strlen(text);
    vf_context c;
    CHECK(cik_vf_prepare(&A, (const unsigned char *)text, n, &c) == CIK_OK);
    am_edit e;
    memset(&e, 0, sizeof e);
    const char *p = strstr(text, at);
    CHECK(p != NULL);
    e.carrier_span.begin = (uint64_t)(p - text);
    e.carrier_span.end = n;
    snprintf(e.carrier, sizeof e.carrier, "%s", carrier);
    vf_result r;
    cik_vf_edit(&c, "R/2026/IM/4", &e, &r);
    cik_vf_free(&A, &c);
    return r.status[1];
}

#define K "R/2026/IM/4 " S

static void test_s(void) {
    const char *txt = "1. " S " (1) Az R. 2. " S "-a hat\xC3\xA1lyát veszti.\n"
                      "(2) Az R. 3. " S "-a helyébe a következő rendelkezés lép:\n"
                      "\xE2\x80\x9E"
                      "3. " S " (1) A quoted section.\n(2) Its paragraph.\xE2\x80\x9D\n"
                      "2. " S " Az R.\na) 5. " S "-a,\nb) 6. " S "-a hatályát veszti.\n"
                      "3. " S " (1) Ez a rendelet a kihirdetését követő napon lép hatályba.\n";
    CHECK(s_check(txt, "(1) Az R. 2.", K " 1 (1)") == VF_CONFIRMED);
    CHECK(s_check(txt, "(2) Az R. 3.", K " 1 (2)") == VF_CONFIRMED);
    CHECK(s_check(txt, "b) 6.", K " 2 b)") == VF_CONFIRMED);
    CHECK(s_check(txt, "(1) Ez a", K " 3 (1)") == VF_CONFIRMED);
    /* negative controls */
    CHECK(s_check(txt, "Az R. 2.", K " 1 (1)") == VF_CONTRADICTED);     /* opens with no label */
    CHECK(s_check(txt, "(2) Az R. 3.", K " 1 (3)") == VF_CONTRADICTED); /* wrong label */
    CHECK(s_check(txt, "b) 6.", K " 1 b)") == VF_CONTRADICTED);         /* wrong section */
    CHECK(s_check(txt, "(1) Ez a", K " 2 (1)") == VF_CONTRADICTED);     /* wrong section */
    CHECK(s_check(txt, "(2) Its", K " 3 (2)") == VF_CONTRADICTED);      /* a quoted paragraph */
    CHECK(s_check(txt, "b) 6.", K " 2 (1) b)") == VF_CONTRADICTED);     /* no paragraph there */
    CHECK(s_check(txt, "b) 6.", "R/2026/IM/5 " S " 2 b)") == VF_CONTRADICTED); /* other act */
    const char *pp = "4. " S " (1) Az R.\na) 7. " S "-a,\nb) 8. " S "-a hatályát veszti.\n";
    CHECK(s_check(pp, "b) 8.", K " 4 (1) b)") == VF_CONFIRMED);
    CHECK(s_check(pp, "b) 8.", K " 4 b)") == VF_CONTRADICTED); /* a paragraph lies between */

    /* a reference broken over a line opens no unit */
    const char *brk = "4. " S " Az R. 37/A. " S "\n(3) bekezdésében a „x” szöveg lép.\n";
    CHECK(s_check(brk, "(3) bekezd", K " 4 (3)") == VF_CONTRADICTED);

    /* a reference broken over a line before a point's label opens no point ("f) pontjában,"),
     * and "8. számú melléklet I. fejezet" is no annex heading */
    const char *cont = "8. " S " (2) Az R.\na) 4. " S " (1) bekezd\xC3\xA9s\n"
                       "f) pontj\xC3\xA1"
                       "ban, 15. sz\xC3\xA1m\xC3\xBA mell\xC3\xA9klet 2.\n"
                       "8. sz\xC3\xA1m\xC3\xBA mell\xC3\xA9klet I. fejezet 3. pontj\xC3\xA1"
                       "ban a „x” sz\xC3\xB6veg,\n"
                       "b) 5. " S "-a\n";
    CHECK(s_check(cont, "b) 5.", K " 8 (2) b)") == VF_CONFIRMED);
    CHECK(s_check(cont, "f) pontj", K " 8 (2) f)") == VF_CONTRADICTED);
    const char *anx =
        "9. " S " Ez a rendelet.\n1. mell\xC3\xA9klet a 4/2026. (I. 5.) IM rendelethez\n"
        "1. Az els\xC5\x91 pont.\n";
    CHECK(s_check(anx, "1. Az", "R/2026/IM/4 melleklet:1 1.") == VF_CONFIRMED);
    CHECK(s_check(anx, "1. Az", K " 9 1.") == VF_CONTRADICTED); /* the annex, not § 9 */
    /* a court's decision: the carrier is the decision itself */
    CHECK(s_check(anx, "9. " S, "R/2026/IM/4") == VF_CONFIRMED);
    CHECK(s_check(anx, "9. " S, "R/2026/IM/5") == VF_CONTRADICTED);

    /* a runaway quotation (its close missing) ends at the next own section */
    const char *run = "5. " S " (1) Az R. 7. " S "-a helyébe a következő rendelkezés lép:\n"
                      "\xE2\x80\x9E"
                      "7. " S " A quoted section, its close missing.\n"
                      "(2) Az R. 8. " S "-a hatályát veszti.\n"
                      "6. " S " (1) Az R. 9. " S "-a hatályát veszti.\n";
    CHECK(s_check(run, "(1) Az R. 9.", K " 6 (1)") == VF_CONFIRMED);
    CHECK(s_check(run, "(2) Az R. 8.", K " 5 (2)") == VF_CONTRADICTED); /* hidden: not confirmed */
    /* ... or at the own list's next item, after a line ending an instruction */
    const char *run2 = "7. " S " Az R.\na) 5. " S "-\xC3\xA1"
                       "ban az \xE2\x80\x9E"
                       "x\xE2\x80\x9D "
                       "sz\xC3\xB6vegr\xC3\xA9sz hely\xC3\xA9"
                       "be az \xE2\x80\x9E"
                       "y sz\xC3\xB6veg,\n"
                       "b) 6. " S "-\xC3\xA1"
                       "ban az \xE2\x80\x9E"
                       "z\xE2\x80\x9D sz\xC3\xB6vegr\xC3\xA9sz,\n"
                       "d) 8. " S "-a\n";
    CHECK(s_check(run2, "b) 6.", K " 7 b)") == VF_CONFIRMED);
    /* ... or at the own section's next paragraph, after a line closing a quotation */
    const char *run4 = "8. " S " (1) Az R. 3. " S "-a helyébe a következő rendelkezés lép:\n"
                       "\xE2\x80\x9E"
                       "3. " S " A \xE2\x80\x9E"
                       "x sz\xC3\xB6veg.\xE2\x80\x9D\n"
                       "(2) Az R. 4. " S "-a hat\xC3\xA1lyát veszti.\n";
    CHECK(s_check(run4, "(2) Az R. 4.", K " 8 (2)") == VF_CONFIRMED);
    /* ... an item whose new text omits "szöveg" ("helyébe „y”,") */
    const char *run5 = "9. " S " Az R.\na) 5. " S "-\xC3\xA1"
                       "ban az \xE2\x80\x9E"
                       "x\xE2\x80\x9D "
                       "hely\xC3\xA9"
                       "be \xE2\x80\x9E"
                       "y \xE2\x80\x9E"
                       "z\xE2\x80\x9D,\n"
                       "b) 6. " S "-a\n";
    CHECK(s_check(run5, "b) 6.", K " 9 b)") == VF_CONFIRMED);
    /* a typewriter mark closing „ */
    const char *run6 = "9. " S " Az R.\na) 5. " S "-\xC3\xA1"
                       "ban \xE2\x80\x9E"
                       "x\",\nb) 6. " S "-a\n";
    CHECK(s_check(run6, "b) 6.", K " 9 b)") == VF_CONFIRMED);
    /* "14. – az …": an item, not a range */
    const char *item = "9. " S " Hat\xC3\xA1lyát veszti\n13. az R.,\n14. \xE2\x80\x93 az R2.\n";
    CHECK(s_check(item, "14. \xE2\x80\x93", K " 9 14.") == VF_CONFIRMED);
    /* not the next label: no resync ("d)" after "b)") */
    const char *run3 = "7. " S " Az R.\na) 5. " S "-\xC3\xA1"
                       "ban az \xE2\x80\x9E"
                       "y sz\xC3\xB6veg,\n"
                       "c) 6. " S "-a\n";
    CHECK(s_check(run3, "c) 6.", K " 7 c)") == VF_CONTRADICTED);
}

/* ---- the chain grammar on its own ---------------------------------------------------------- */

static void test_chain(void) {
    vf_chain c;
    const char *t1 = "az 5. " S " (1) bekezd\xC3\xA9s c) pont cb) alpontj\xC3\xA1"
                     "ban";
    CHECK(cik_vf_chain((const unsigned char *)t1, strlen(t1), 0, strlen(t1), &c) == 1);
    CHECK(c.p[0].n == 4 && c.p[0].s[3].level == 3 && !strcmp(c.p[0].s[3].lo, "cb)"));
    const char *t2 = "a 3\xE2\x80\x93"
                     "6. " S "-a";
    CHECK(cik_vf_chain((const unsigned char *)t2, strlen(t2), 0, strlen(t2), &c) == 1);
    CHECK(!strcmp(c.p[0].s[0].lo, "3") && !strcmp(c.p[0].s[0].hi, "6"));
    const char *t3 = "a 2011. \xC3\xA9vi CXII. t\xC3\xB6rv\xC3\xA9ny"; /* no designator */
    CHECK(cik_vf_chain((const unsigned char *)t3, strlen(t3), 0, strlen(t3), &c) == 0);
    const char *t4 = "a 36\xE2\x80\x93"
                     "46. alc\xC3\xADm";
    CHECK(cik_vf_chain((const unsigned char *)t4, strlen(t4), 0, strlen(t4), &c) == 1);
    CHECK(c.p[0].s[0].kind == CA_SUBTITLE && !strcmp(c.p[0].s[0].hi, "46"));
    const char *t5 = "2. \xC3\xA9s 3. pontj\xC3\xA1"
                     "ban";
    CHECK(cik_vf_chain((const unsigned char *)t5, strlen(t5), 0, strlen(t5), &c) == 2);
    CHECK(!strcmp(c.p[1].s[0].lo, "3."));
}

int main(void) {
    test_chain();
    test_c5();
    test_s();
    if (failures) {
        fprintf(stderr, "test_verify: %d failures\n", failures);
        return 1;
    }
    puts("test_verify: ok");
    return 0;
}
