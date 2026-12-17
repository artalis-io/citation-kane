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
    snprintf(e.carrier, sizeof e.carrier, "R/2026/IM/4 § 1");
    snprintf(e.instruction_acts_on, sizeof e.instruction_acts_on, "%s", acts_on);
    vf_result r;
    cik_vf_edit(&c, NULL, "R/2026/IM/4", &e, &r);
    cik_vf_free(&A, &c);
    return r.status[0];
}

#define T "R/2004/FVM/150"
#define S "§"

static void test_c5(void) {
    const char *list = "c) 11. " S " (4), (5), 14. " S " (1) bekezdésé"
                       "ben, 17. " S " (13) és (16) bekezdésé"
                       "ben az „"
                       "az MVH"
                       "” szövegrész";
    /* positive controls: each unit the list names */
    CHECK(c5(list, "11. " S, AC_EV_CITED, T " " S " 11 (4)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(list, "11. " S, AC_EV_CITED, T " " S " 11 (5)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(list, "14. " S, AC_EV_CITED, T " " S " 14 (1)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(list, "17. " S, AC_EV_CITED, T " " S " 17 (16)", NULL, NULL) == VF_CONFIRMED);
    /* negative control, res-0016-e: the paragraphs dropped, the parser's span cut at "11. §" */
    CHECK(c5(list, "11. " S, AC_EV_CITED, T " " S " 11", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(list, "14. " S, AC_EV_CITED, T " " S " 14 (4)", NULL, NULL) == VF_CONTRADICTED);

    /* an establishing reference is no target: "159. § (22) bekezdésével megállapított 20. §"
     * (bind-057) */
    const char *estab = "b) 159. § (22) bekezdésével megállapított 20. § (1) bekezdés e) pontja.";
    CHECK(c5(estab, "159. " S " (22)", AC_EV_CITED, T " " S " 159 (22)", NULL, NULL) == VF_UNREAD);
    CHECK(c5(estab, "20. " S " (1)", AC_EV_CITED, T " " S " 20 (1) e)", NULL, NULL) ==
          VF_CONFIRMED);
    /* a designation the chain stops short of (cor-306, cor-264): unread, not confirmed */
    const char *g36 = "2. 2. " S " (1) bekezdés 36g. pontjában a „résztevékenységet” szövegrész "
                      "helyébe a „tevékenységet” szöveg,";
    CHECK(c5(g36, "2. " S " (1) bekezdés", AC_EV_CITED, T " " S " 2 (1)", NULL, NULL) == VF_UNREAD);
    const char *anx = "az 1. számú melléklet „A változat” rész F. pont III/1. sorában az „x” "
                      "szövegrész helyébe az „y” szöveg";
    CHECK(c5(anx, "1. számú melléklet", AC_EV_CITED, T " melleklet:1", NULL, NULL) == VF_UNREAD);
    /* a named part mid-chain ("1. melléklet „A változat” részében, a 2. mellékletben"):
     * annex 1 is designated only in part, unread; annex 2 is exact */
    const char *np2 = "az 1. melléklet „A változat” részében, a 2. mellékletben az „x” szövegrész "
                      "helyébe az „y” szöveg";
    CHECK(c5(np2, "1. melléklet", AC_EV_CITED, T " melleklet:1", NULL, NULL) == VF_UNREAD);
    /* … but not a list going on after the item ends */
    const char *li = "a) 92. " S " (1) bekezdés b) pontja,\nb) 2. melléklet 38. pontja";
    CHECK(c5(li, "92. " S " (1) bekezdés b) pontja", AC_EV_CITED, T " " S " 92 (1) b)", NULL,
             NULL) == VF_CONFIRMED);
    const char *pt = "a 92. " S " c) pontja 2022. november 30-án";
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 92 c)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 92 a)", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 9 c)", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 92", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(pt, "92. " S, AC_EV_CITED, T " " S " 92 c) ca)", NULL, NULL) == VF_CONTRADICTED);

    const char *deep = "11. " S " (1) bekezdés a) pontjá"
                       "ban és 11. " S " (8) bekezdésé"
                       "ben";
    CHECK(c5(deep, "11. " S, AC_EV_CITED, T " " S " 11 (1) a)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(deep, "11. " S, AC_EV_CITED, T " " S " 11 (8)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(deep, "11. " S, AC_EV_CITED, T " " S " 11 (1)", NULL, NULL) == VF_CONTRADICTED);

    /* "(1) és (2) bekezdés b) pontjában": b) of each paragraph, or of the last only */
    const char *dist = "31/D. " S " (1) és (2) bekezdés b) pontjá"
                       "ban";
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (1) b)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (2) b)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (1)", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (2)", NULL, NULL) == VF_CONTRADICTED);
    CHECK(c5(dist, "31/D", AC_EV_CITED, T " " S " 31/D (3) b)", NULL, NULL) == VF_CONTRADICTED);

    const char *minus = "4. " S " 1−"
                        "4. pontjá"
                        "ban";
    CHECK(c5(minus, "4. " S, AC_EV_CITED, T " " S " 4 2.", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(minus, "4. " S, AC_EV_CITED, T " " S " 4 5.", NULL, NULL) == VF_CONTRADICTED);

    const char *range = "f) 84. " S " (3)–(5) bekezdése.";
    CHECK(c5(range, "84. " S, AC_EV_CITED, "TV/2005/183 " S " 84 (3)", "TV/2005/183 " S " 84 (5)",
             NULL) == VF_CONFIRMED);
    CHECK(c5(range, "84. " S, AC_EV_CITED, "TV/2005/183 " S " 84 (4)", NULL, NULL) ==
          VF_CONFIRMED); /* inside the named range */
    CHECK(c5(range, "84. " S, AC_EV_CITED, "TV/2005/183 " S " 84 (6)", NULL, NULL) ==
          VF_CONTRADICTED);

    const char *annex = "a 8. számú mellékletének 2. pontjá"
                        "ban";
    CHECK(c5(annex, "8. sz", AC_EV_CITED, T " melleklet:8 2.", NULL, NULL) == VF_CONFIRMED);
    CHECK(c5(annex, "8. sz", AC_EV_CITED, T " melleklet:8", NULL, NULL) == VF_CONTRADICTED);

    /* res-0257: a new annex point "3.7." given as "3." */
    const char *ins = "a következő 3.7. ponttal egészül ki: „"
                      "3.7. az a tevékenység”";
    CHECK(c5(ins, "3.7. az", AC_EV_LABEL, "TV/1995/117 melleklet:1 3.7.", NULL, NULL) ==
          VF_CONFIRMED);
    CHECK(c5(ins, "3.7. az", AC_EV_LABEL, "TV/1995/117 melleklet:1 3.", NULL, NULL) ==
          VF_CONTRADICTED);

    /* res-0131: an item naming a subtitle by its title, under the parent's annex */
    const char *par = "Hatályát veszti az R. 2. melléklet\n"
                      "a) „"
                      "9. KATONAI SZAK” alcím 8. pont 8.2. "
                      "alpontjá"
                      "ban a „"
                      "szerinti”;\n"
                      "b) 8. pont 8.3. alpontjá"
                      "ban a „"
                      "x”.";
    CHECK(c5(par, "R. 2. mell", AC_EV_PARENT, "R/2019/KORM/222 melleklet:2", NULL,
             "a) „"
             "9.") == VF_CONTRADICTED);
    CHECK(c5(par, "R. 2. mell", AC_EV_PARENT, "R/2019/KORM/222 melleklet:2 8. 8.3.", NULL,
             "b) 8. pont") == VF_CONFIRMED);
    CHECK(c5(par, "R. 2. mell", AC_EV_PARENT, "R/2019/KORM/222 melleklet:2", NULL, "b) 8. pont") ==
          VF_CONTRADICTED);

    /* a pending instruction's provision: the parent names it, the item what it acts on */
    const char *pend = "Nem lép hatályba az Étv. mó"
                       "d. 62. " S " (2) bekezdésével megállapított\n"
                       "d) 67. " S " (3) bekezdése.";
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
    /* the carrier ends at the end of its line, as the proposer's does at the next unit */
    const char *nl = strchr(p, '\n');
    e.carrier_span.end = nl ? (uint64_t)(nl - text) : n;
    snprintf(e.carrier, sizeof e.carrier, "%s", carrier);
    vf_result r;
    cik_vf_edit(&c, NULL, "R/2026/IM/4", &e, &r);
    cik_vf_free(&A, &c);
    return r.status[1];
}

#define K "R/2026/IM/4 " S

static void test_s(void) {
    const char *txt = "1. " S " (1) Az R. 2. " S "-a hatályát veszti.\n"
                      "(2) Az R. 3. " S "-a helyébe a következő rendelkezés lép:\n"
                      "„"
                      "3. " S " (1) A quoted section.\n(2) Its paragraph.”\n"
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
    const char *cont = "8. " S " (2) Az R.\na) 4. " S " (1) bekezdés\n"
                       "f) pontjá"
                       "ban, 15. számú melléklet 2.\n"
                       "8. számú melléklet I. fejezet 3. pontjá"
                       "ban a „x” szöveg,\n"
                       "b) 5. " S "-a\n";
    CHECK(s_check(cont, "b) 5.", K " 8 (2) b)") == VF_CONFIRMED);
    CHECK(s_check(cont, "f) pontj", K " 8 (2) f)") == VF_CONTRADICTED);
    const char *anx = "9. " S " Ez a rendelet.\n1. melléklet a 4/2026. (I. 5.) IM rendelethez\n"
                      "1. Az első pont.\n";
    CHECK(s_check(anx, "1. Az", "R/2026/IM/4 melleklet:1 1.") == VF_CONFIRMED);
    CHECK(s_check(anx, "1. Az", K " 9 1.") == VF_CONTRADICTED); /* the annex, not § 9 */
    /* a court's decision: the carrier is the decision itself */
    CHECK(s_check(anx, "9. " S, "R/2026/IM/4") == VF_CONFIRMED);
    CHECK(s_check(anx, "9. " S, "R/2026/IM/5") == VF_CONTRADICTED);

    /* a runaway quotation (its close missing) ends at the next own section */
    const char *run = "5. " S " (1) Az R. 7. " S "-a helyébe a következő rendelkezés lép:\n"
                      "„"
                      "7. " S " A quoted section, its close missing.\n"
                      "(2) Az R. 8. " S "-a hatályát veszti.\n"
                      "6. " S " (1) Az R. 9. " S "-a hatályát veszti.\n";
    CHECK(s_check(run, "(1) Az R. 9.", K " 6 (1)") == VF_CONFIRMED);
    /* item Q: the own next paragraph, itself an own instruction, closes the runaway
     * quotation (a recorded recovery); the operation whose quotation never closed is unread */
    CHECK(s_check(run, "(2) Az R. 8.", K " 5 (2)") == VF_CONFIRMED);
    const char *run1 =
        "5. " S " (1) Az R. 7. " S "-a helyébe a következő rendelkezés lép: „7. " S " A quoted "
        "section, its close missing.\n"
        "(2) Az R. 8. " S "-a hatályát veszti.\n"
        "6. " S " (1) Az R. 9. " S "-a hatályát veszti.\n";
    CHECK(s_check(run1, "5. " S " (1) Az R. 7.", K " 5 (1)") == VF_UNREAD);
    CHECK(s_check(run1, "(2) Az R. 8.", K " 5 (2)") == VF_CONFIRMED);
    /* a doubtful recovery: a closing mark at depth 0 follows it before the next own
     * section (the quotation went on): the region is unread */
    const char *dbt = "5. " S " (1) Az R. 7. " S "-a helyébe a következő rendelkezés lép:\n"
                      "„7. " S " (1) A quoted section.\n"
                      "(2) Az R. 8. " S "-a hatályát veszti.\n"
                      "(3) Quoted on.”\n"
                      "6. " S " (1) Az R. 9. " S "-a hatályát veszti.\n";
    CHECK(s_check(dbt, "(2) Az R. 8.", K " 5 (2)") == VF_UNREAD);
    CHECK(s_check(dbt, "(1) Az R. 9.", K " 6 (1)") == VF_CONFIRMED);
    /* ... or at the own list's next item, after a line ending an instruction */
    const char *run2 = "7. " S " Az R.\na) 5. " S "-á"
                       "ban az „"
                       "x” "
                       "szövegrész helyé"
                       "be az „"
                       "y szöveg,\n"
                       "b) 6. " S "-á"
                       "ban az „"
                       "z” szövegrész,\n"
                       "d) 8. " S "-a\n";
    CHECK(s_check(run2, "b) 6.", K " 7 b)") == VF_CONFIRMED);
    /* ... or at the own section's next paragraph, after a line closing a quotation */
    const char *run4 = "8. " S " (1) Az R. 3. " S "-a helyébe a következő rendelkezés lép:\n"
                       "„"
                       "3. " S " A „"
                       "x szöveg.”\n"
                       "(2) Az R. 4. " S "-a hatályát veszti.\n";
    CHECK(s_check(run4, "(2) Az R. 4.", K " 8 (2)") == VF_CONFIRMED);
    /* ... an item whose new text omits "szöveg" ("helyébe „y”,") */
    const char *run5 = "9. " S " Az R.\na) 5. " S "-á"
                       "ban az „"
                       "x” "
                       "helyé"
                       "be „"
                       "y „"
                       "z”,\n"
                       "b) 6. " S "-a\n";
    CHECK(s_check(run5, "b) 6.", K " 9 b)") == VF_CONFIRMED);
    /* a typewriter mark closing „ */
    const char *run6 = "9. " S " Az R.\na) 5. " S "-á"
                       "ban „"
                       "x\",\nb) 6. " S "-a\n";
    CHECK(s_check(run6, "b) 6.", K " 9 b)") == VF_CONFIRMED);
    /* "14. – az …": an item, not a range */
    const char *item = "9. " S " Hatályát veszti\n13. az R.,\n14. – az R2.\n";
    CHECK(s_check(item, "14. –", K " 9 14.") == VF_CONFIRMED);
    /* not the next label: no resync ("d)" after "b)") */
    const char *run3 = "7. " S " Az R.\na) 5. " S "-á"
                       "ban az „"
                       "y szöveg,\n"
                       "c) 6. " S "-a\n";
    CHECK(s_check(run3, "c) 6.", K " 7 c)") == VF_CONTRADICTED);
}

/* ---- the chain grammar on its own ---------------------------------------------------------- */

static void test_chain(void) {
    vf_chain c;
    const char *t1 = "az 5. " S " (1) bekezdés c) pont cb) alpontjá"
                     "ban";
    CHECK(cik_vf_chain((const unsigned char *)t1, strlen(t1), 0, strlen(t1), &c) == 1);
    CHECK(c.p[0].n == 4 && c.p[0].s[3].level == 3 && !strcmp(c.p[0].s[3].lo, "cb)"));
    const char *t2 = "a 3–"
                     "6. " S "-a";
    CHECK(cik_vf_chain((const unsigned char *)t2, strlen(t2), 0, strlen(t2), &c) == 1);
    CHECK(!strcmp(c.p[0].s[0].lo, "3") && !strcmp(c.p[0].s[0].hi, "6"));
    const char *t3 = "a 2011. évi CXII. törvény"; /* no designator */
    CHECK(cik_vf_chain((const unsigned char *)t3, strlen(t3), 0, strlen(t3), &c) == 0);
    const char *t4 = "a 36–"
                     "46. alcím";
    CHECK(cik_vf_chain((const unsigned char *)t4, strlen(t4), 0, strlen(t4), &c) == 1);
    CHECK(c.p[0].s[0].kind == CA_SUBTITLE && !strcmp(c.p[0].s[0].hi, "46"));
    const char *t5 = "2. és 3. pontjá"
                     "ban";
    CHECK(cik_vf_chain((const unsigned char *)t5, strlen(t5), 0, strlen(t5), &c) == 2);
    CHECK(!strcmp(c.p[1].s[0].lo, "3."));
}

/* ---- C1: commencement, read by the verifier itself ---------------------------------------- */

/* The instrument's carriers and its own commencement section (promulgated 2026-03-17). */
static const char *const CT_BODY = "1. § Az R. 5. §-a hatályát veszti.\n"
                                   "2. § Az R. 6. §-a\n"
                                   "a) (1) bekezdésében a „x” szövegrész helyé"
                                   "be a „y” szöveg,\n"
                                   "b) (2) bekezdésében a „z” szövegrész helyé"
                                   "be a „w” szöveg\n"
                                   "lép.\n"
                                   "3. § Az R. 7. §-a hatályát veszti.\n";

/* the time the verifier establishes for carrier `carrier` (at `at`) in body + tail, against
 * a proposed date; returns the check status and the resolution */
static uint8_t c1(const char *tail, const char *at, const char *carrier, const char *proposed,
                  vf_resolved *res) {
    char text[4096];
    snprintf(text, sizeof text, "%s%s", CT_BODY, tail);
    size_t n = strlen(text);
    vf_context c;
    CHECK(cik_vf_prepare(&A, (const unsigned char *)text, n, &c) == CIK_OK);
    vf_clauses cl;
    CHECK(cik_vf_clauses(&A, &c, "2026-03-17", &cl) == CIK_OK);
    am_edit e;
    memset(&e, 0, sizeof e);
    e.operation = AM_REPEAL;
    const char *p = strstr(text, at);
    CHECK(p != NULL);
    e.carrier_span.begin = (uint64_t)(p - text);
    /* the carrier ends at the end of its line, as the proposer's does at the next unit */
    const char *nl = strchr(p, '\n');
    e.carrier_span.end = nl ? (uint64_t)(nl - text) : n;
    snprintf(e.carrier, sizeof e.carrier, "R/2026/IM/4 § %s", carrier);
    e.commences.kind = AM_TIME_ABSOLUTE;
    snprintf(e.commences.date, sizeof e.commences.date, "%s", proposed);
    e.commences.hour = 255;
    vf_result r;
    cik_vf_edit(&c, &cl, "R/2026/IM/4", &e, &r);
    if (res)
        *res = r.time;
    cik_vf_clauses_free(&A, &cl);
    cik_vf_free(&A, &c);
    return r.status[2];
}

#define GEN                                                                                        \
    "4. § (1) Ez a rendelet – a (2) és (3) bekezdésben foglalt kivétellel – a kihirdetését "       \
    "követő napon lép hatályba.\n"
#define P2A "(2) A 2. § a) pontja 2026. július 1-jén lép hatályba.\n"
#define P3 "(3) A 3. § 2027. január 1-jén lép hatályba.\n"

static void test_c1(void) {
    vf_resolved r;
    const char *all = GEN P2A P3;
    /* positive controls: every carrier's own date */
    CHECK(c1(all, "1. § Az", "1", "2026-03-18", NULL) == VF_CONFIRMED);
    CHECK(c1(all, "a) (1)", "2 a)", "2026-07-01", NULL) == VF_CONFIRMED);
    CHECK(c1(all, "b) (2)", "2 b)", "2026-03-18", NULL) == VF_CONFIRMED);
    CHECK(c1(all, "3. § Az", "3", "2027-01-01", NULL) == VF_CONFIRMED);

    /* the proposal's mutations, each refused or corrected by the clauses read */
    /* a sibling point substituted: b) dated by the clause naming a) (res-0303, res-0041) */
    CHECK(c1(all, "b) (2)", "2 b)", "2026-07-01", &r) == VF_CONTRADICTED);
    CHECK(r.status == VR_TIME && !strcmp(r.time.date, "2026-03-18")); /* corrected */
    /* a selector truncated to its section ("A 2. §"): both points would take July */
    CHECK(c1(all, "b) (2)", "2 b)", "2026-07-01", NULL) != VF_CONFIRMED);
    /* a point broadened to its section: § 2 commences in parts, refused */
    CHECK(c1(all, "2. § Az", "2", "2026-03-18", &r) != VF_CONFIRMED);
    CHECK(r.status == VR_SPLIT);
    /* a competing clause omitted by the proposer: § 3 dated by the general clause */
    CHECK(c1(all, "3. § Az", "3", "2026-03-18", &r) == VF_CONTRADICTED);
    CHECK(r.status == VR_TIME && !strcmp(r.time.date, "2027-01-01"));

    /* the text's mutations: the verifier reads what the text says */
    /* an exception by name the proposer ignored: "– a 3. § kivételével –" with no clause
     * for § 3: the general date is not § 3's */
    const char *exc =
        "4. § Ez a rendelet – a 3. § kivételével – a kihirdetését követő napon lép hatályba.\n";
    CHECK(c1(exc, "3. § Az", "3", "2026-03-18", &r) != VF_CONFIRMED);
    CHECK(r.status == VR_NONE_COVERS);
    CHECK(c1(exc, "1. § Az", "1", "2026-03-18", NULL) == VF_CONFIRMED);
    /* the exception removed from the text: the general date is § 3's */
    const char *noexc = "4. § Ez a rendelet a kihirdetését követő napon lép hatályba.\n";
    CHECK(c1(noexc, "3. § Az", "3", "2026-03-18", NULL) == VF_CONFIRMED);
    /* a selector truncated in the text ("A 2. §"): § 2 b) is July's */
    const char *trunc = GEN "(2) A 2. § 2026. július 1-jén lép hatályba.\n" P3;
    CHECK(c1(trunc, "b) (2)", "2 b)", "2026-07-01", NULL) == VF_CONFIRMED);
    /* a competing clause omitted from the text: § 3 takes the general date */
    const char *nocomp = GEN P2A "(3) Ez a bekezdés üres.\n";
    CHECK(c1(nocomp, "3. § Az", "3", "2026-03-18", &r) != VF_CONFIRMED); /* (3) holds no clause */
    /* a clause whose verb is broken over a line is still found */
    const char *split = GEN P2A "(3) A 3. § 2027. január 1-jén lép\nhatályba.\n";
    CHECK(c1(split, "3. § Az", "3", "2027-01-01", NULL) == VF_CONFIRMED);
    /* a "hatályba" it cannot place: nothing is confirmed */
    const char *odd = GEN P2A P3 "(4) A rendeletet hatályba helyezik.\n";
    CHECK(c1(odd, "1. § Az", "1", "2026-03-18", NULL) == VF_UNREAD);
    /* a designator the grammar leaves unread in a subject: nothing is confirmed */
    const char *gap = GEN P2A "(3) A 3. §, a 4 pontja 2027. január 1-jén lép hatályba.\n";
    CHECK(c1(gap, "1. § Az", "1", "2026-03-18", NULL) == VF_UNREAD);
    /* a number or a point's label no chain read: "a 26 és 27. §", "a 2. § c–f) pontja" */
    const char *nodot = GEN P2A "(3) A 26 és 3. § 2027. január 1-jén lép hatályba.\n";
    CHECK(c1(nodot, "1. § Az", "1", "2026-03-18", NULL) == VF_UNREAD);
    const char *nobr = GEN P2A "(3) A 2. § c–f) pontja 2027. január 1-jén lép hatályba.\n";
    CHECK(c1(nobr, "1. § Az", "1", "2026-03-18", NULL) == VF_UNREAD);
    /* the subject ends at another word: the rest describes another document's event */
    const char *evd = GEN P2A "(3) A 3. § az egyes törvények módosításáról szóló 2024. évi LXXX. "
                              "törvény 127. §-ának hatálybalépésével egyidejűleg lép hatályba.\n";
    CHECK(c1(evd, "3. § Az", "3", "2026-03-18", &r) != VF_CONFIRMED);
    CHECK(r.status == VR_EVENT);
    CHECK(c1(evd, "1. § Az", "1", "2026-03-18", NULL) == VF_CONFIRMED);
    /* ... but this instrument's own units after it are units unread */
    const char *own =
        GEN P2A "(3) A 3. §, továbbá e rendelet 1. §-a 2027. január 1-jén lép hatályba.\n";
    CHECK(c1(own, "1. § Az", "1", "2026-03-18", NULL) == VF_UNREAD);
    /* items listed after the verb, with their labels */
    const char *lst = GEN P2A "(3) 2027. január 1-jén lép hatályba\na) a 3. §,\nb) az 1. §.\n";
    CHECK(c1(lst, "3. § Az", "3", "2027-01-01", NULL) == VF_CONFIRMED);
    /* two printing slips read as written: a space after a range's dash, a dot after "§" */
    const char *slip =
        GEN P2A "(3) Az 1– 3. §., valamint a 3. § 2027. január 1-jén lép hatályba.\n";
    CHECK(c1(slip, "1. § Az", "1", "2027-01-01", NULL) == VF_CONFIRMED);
    /* an event ("de legkorábban"), and another document's publication */
    const char *ev = GEN P2A "(3) A 3. § a határozat jogerőre emelkedését követő napon, de legkorá"
                             "bban 2027. január 1-jén lép hatályba.\n";
    CHECK(c1(ev, "3. § Az", "3", "2027-01-01", &r) != VF_CONFIRMED);
    CHECK(r.status == VR_EVENT);
    const char *pub =
        GEN P2A "(3) A 3. § a kormányhatározat közzétételét követő napon lép hatályba.\n";
    CHECK(c1(pub, "3. § Az", "3", "2026-03-18", &r) != VF_CONFIRMED);
    CHECK(r.status == VR_EVENT);
    /* an exception without dashes before the time */
    const char *nd = "4. § (1) Ez a rendelet a (2) bekezdésben foglalt kivétellel a kihirdetését "
                     "követő napon lép hatályba.\n" P2A;
    CHECK(c1(nd, "1. § Az", "1", "2026-03-18", NULL) == VF_CONFIRMED);
    /* a clause's list wrapped so that a line opens "3. § 1–4. pontja": no section heading */
    const char *wrap =
        GEN P2A "(3) A 2. §, 3. §\n3. § 1. pontja 2027. január 1-jén lép hatályba.\n";
    CHECK(c1(wrap, "1. § Az", "1", "2026-03-18", NULL) == VF_CONFIRMED);
    /* relative days, across a line break; a month's first day */
    const char *rel =
        GEN P2A "(3) A 3. § az e rendelet kihirdetését követő\n8. napon lép hatályba.\n";
    CHECK(c1(rel, "3. § Az", "3", "2026-03-25", NULL) == VF_CONFIRMED);
    const char *mon =
        GEN P2A "(3) A 3. § a kihirdetését követő harmadik hónap első napján lép hatályba.\n";
    CHECK(c1(mon, "3. § Az", "3", "2026-06-01", NULL) == VF_CONFIRMED);
    /* a partial dating of a carrier's content ("a 3. §-sal megállapított …") */
    const char *part = GEN P2A "(3) Az R.-nek a 3. §-sal megállapított 7. § (2) bekezdése 2027. "
                               "január 1-jén lép hatályba.\n";
    CHECK(c1(part, "3. § Az", "3", "2026-03-18", &r) != VF_CONFIRMED);
    CHECK(r.status == VR_PARTIAL);
    /* a section range written with both designators ("az 1. §–3. §") */
    const char *rng = GEN P2A "(3) Az 1. §–"
                              "3. § 2027. január 1-jén lép hatályba.\n";
    CHECK(c1(rng, "2. § Az", "2", "2027-01-01", NULL) != VF_CONFIRMED); /* § 2 a) in parts */
    CHECK(c1(rng, "1. § Az", "1", "2027-01-01", NULL) == VF_CONFIRMED);
    CHECK(c1(rng, "b) (2)", "2 b)", "2027-01-01", NULL) == VF_CONFIRMED); /* inside the range */
    /* a sentence set aside as another act's that names the carrier's unit: not trusted */
    /* a sentence set aside on weak evidence (no other instrument designated) that names the
     * carrier's unit: not trusted; one whose other instrument is designated: set aside */
    const char *weak =
        GEN P2A P3 "(4) Az 1. § az „x” szövegrész helyett az „y” szöveggel lép hatályba.\n";
    CHECK(c1(weak, "1. § Az", "1", "2026-03-18", NULL) == VF_UNREAD);
    const char *fgn = GEN P2A P3 "(4) Az Mt. 1. §-a 2028. január 1-jén lép hatályba.\n";
    CHECK(c1(fgn, "1. § Az", "1", "2026-03-18", NULL) == VF_CONFIRMED);
    /* a short name with a digit designates another act ("Az R7. 1. melléklete …") */
    const char *r7 = GEN P2A P3 "(4) Az R7. 1. §-a 2028. január 1-jén lép hatályba.\n";
    CHECK(c1(r7, "1. § Az", "1", "2026-03-18", NULL) == VF_CONFIRMED);
    /* the narrative past tense is not a clause */
    const char *past = GEN P2A P3 "(4) Az R. 2025-ben lépett hatályba.\n";
    CHECK(c1(past, "1. § Az", "1", "2026-03-18", NULL) == VF_CONFIRMED);
    /* a chapter named by its number: the verifier places the carrier in it */
    {
        const char *ch =
            "I. FEJEZET\n1. § Az R. 5. §-a hatályát veszti.\nII. FEJEZET\n"
            "2. § Az R. 6. §-a hatályát veszti.\n"
            "3. § (1) Ez a rendelet – a (2) bekezdésben foglalt kivétellel – a kihirdetését "
            "követő napon lép hatályba.\n(2) A II. Fejezet 2027. január 1-jén lép hatályba.\n";
        size_t n = strlen(ch);
        vf_context cc;
        CHECK(cik_vf_prepare(&A, (const unsigned char *)ch, n, &cc) == CIK_OK);
        vf_clauses cl;
        CHECK(cik_vf_clauses(&A, &cc, "2026-03-17", &cl) == CIK_OK);
        const char *at[2] = {"1. § Az", "2. § Az"}, *lab[2] = {"1", "2"},
                   *want[2] = {"2026-03-18", "2027-01-01"};
        for (int q = 0; q < 2; q++) {
            am_edit e;
            memset(&e, 0, sizeof e);
            e.operation = AM_REPEAL;
            e.carrier_span.begin = (uint64_t)(strstr(ch, at[q]) - ch);
            e.carrier_span.end = (uint64_t)(strchr(ch + e.carrier_span.begin, '\n') - ch);
            snprintf(e.carrier, sizeof e.carrier, "R/2026/IM/4 § %s", lab[q]);
            e.commences.kind = AM_TIME_ABSOLUTE;
            snprintf(e.commences.date, sizeof e.commences.date, "%s", want[q]);
            e.commences.hour = 255;
            vf_result rr;
            cik_vf_edit(&cc, &cl, "R/2026/IM/4", &e, &rr);
            CHECK(rr.status[2] == VF_CONFIRMED);
        }
        cik_vf_clauses_free(&A, &cl);
        cik_vf_free(&A, &cc);
    }
    /* a subtitle heading hidden by a misread quotation: the placement is unknown, refused
     * (cor-059, TV/2018/97: a reversed „ ” pair hid the heading "4. …") */
    {
        const char *hid =
            "1. Első\n1. § Az R. 5. §-a hatályát veszti.\n2. Második\n2. § Az R. 6. §-ában "
            "a ”x„ szövegrész helyébe az „y” szöveg lép.\n3. Harmadik\n3. § Az R. 7. §-a "
            "hatályát veszti.\n4. Záró\n4. § (1) Ez a rendelet – a (2) bekezdésben foglalt "
            "kivétellel – a kihirdetését követő napon lép hatályba.\n(2) A 2. alcím 2027. "
            "január 1-jén lép hatályba.\n";
        size_t n = strlen(hid);
        vf_context hc;
        CHECK(cik_vf_prepare(&A, (const unsigned char *)hid, n, &hc) == CIK_OK);
        vf_clauses hcl;
        CHECK(cik_vf_clauses(&A, &hc, "2026-03-17", &hcl) == CIK_OK);
        am_edit e;
        memset(&e, 0, sizeof e);
        e.operation = AM_REPEAL;
        e.carrier_span.begin = (uint64_t)(strstr(hid, "3. § Az") - hid);
        e.carrier_span.end = (uint64_t)(strchr(hid + e.carrier_span.begin, '\n') - hid);
        snprintf(e.carrier, sizeof e.carrier, "R/2026/IM/4 § 3");
        e.commences.kind = AM_TIME_ABSOLUTE;
        snprintf(e.commences.date, sizeof e.commences.date, "2026-03-18");
        e.commences.hour = 255;
        vf_result hr;
        cik_vf_edit(&hc, &hcl, "R/2026/IM/4", &e, &hr);
        CHECK(hr.status[2] != VF_CONFIRMED && hr.status[2] != VF_CONTRADICTED); /* unread */
        cik_vf_clauses_free(&A, &hcl);
        cik_vf_free(&A, &hc);
    }
    /* a carrier running into the instrument's own commencement (cor-203: "9.§" printed
     * without its space) */
    {
        const char *ru =
            "8. § Az R. 13. §-a a következő (4) bekezdéssel egészül ki:\n„(4) Szöveg.”\n9.§ Ez a "
            "rendelet a kihirdetését követő napon lép hatályba, és a hatályba lépését követő napon "
            "hatályát veszti.\n";
        size_t n = strlen(ru);
        vf_context rx;
        CHECK(cik_vf_prepare(&A, (const unsigned char *)ru, n, &rx) == CIK_OK);
        vf_clauses rcl;
        CHECK(cik_vf_clauses(&A, &rx, "2026-03-17", &rcl) == CIK_OK);
        am_edit e;
        memset(&e, 0, sizeof e);
        e.operation = AM_REPEAL;
        e.carrier_span.begin = 0;
        e.carrier_span.end = n;
        snprintf(e.carrier, sizeof e.carrier, "R/2026/VM/1 § 8");
        e.commences.kind = AM_TIME_ABSOLUTE;
        snprintf(e.commences.date, sizeof e.commences.date, "2026-03-18");
        e.commences.hour = 255;
        vf_result rr2;
        cik_vf_edit(&rx, &rcl, "R/2026/VM/1", &e, &rr2);
        CHECK(rr2.status[2] == VF_UNREAD);
        e.carrier_span.end = (uint64_t)(strstr(ru, "9.§") - ru); /* the carrier alone */
        cik_vf_edit(&rx, &rcl, "R/2026/VM/1", &e, &rr2);
        CHECK(rr2.status[2] == VF_CONFIRMED);
        cik_vf_clauses_free(&A, &rcl);
        cik_vf_free(&A, &rx);
    }
    /* a second instrument in the extracted text (cor-194): every date unconfirmed */
    const char *two = GEN P2A P3 "Áder János s. k.\n\n2015. évi CXXIX. törvény\na valamiről\n1. § "
                                 "Szöveg.\n2. § Ez a törvény 2015. október 1-jén lép hatályba.\n";
    CHECK(c1(two, "1. § Az", "1", "2026-03-18", NULL) == VF_UNREAD);
    /* the audit's faults (cor-049, -126, -179, -181, -317, -368), each now refused or read */
    /* partial dating of the last unit of a list: the others keep the clause's time */
    const char *pl = GEN P2A "(3) Az 1. §, a 3. §-sal megállapított R. 7. § (2) bekezdése 2027. "
                             "január 1-jén lép hatályba.\n";
    CHECK(c1(pl, "1. § Az", "1", "2027-01-01", NULL) == VF_CONFIRMED);
    CHECK(c1(pl, "3. § Az", "3", "2027-01-01", &r) != VF_CONFIRMED);
    CHECK(r.status == VR_PARTIAL);
    /* the list going on after a partial phrase (cor-126): unreadable */
    const char *pm = GEN P2A "(3) Az 1. §-sal megállapított R. 7. § (2) bekezdése, a 3. § 2027. "
                             "január 1-jén lép hatályba.\n";
    CHECK(c1(pm, "3. § Az", "3", "2026-03-18", NULL) == VF_UNREAD);
    /* an exception embedded in a specific clause's list: unreadable */
    const char *emb = GEN P2A "(3) Az 1. § és a (4) bekezdésben meghatározott kivétellel a 3. § "
                              "2027. január 1-jén lép hatályba.\n";
    CHECK(c1(emb, "1. § Az", "1", "2027-01-01", NULL) == VF_UNREAD);
    const char *emb2 = GEN P2A "(3) Az 1. §, a (4) bekezdésben meghatározott kivétellel a 3. § "
                               "2027. január 1-jén lép hatályba.\n";
    CHECK(c1(emb2, "3. § Az", "3", "2026-03-18", NULL) == VF_UNREAD);
    /* points named without their paragraph where the carrier has one */
    {
        const char *sk =
            "5. § (1) Az R.\na) 5. §-a,\nb) 6. §-a hatályát veszti.\n(2) Az R. 7. §-a hatályát "
            "veszti.\n"
            "6. § (1) Ez a rendelet – a (2) bekezdésben foglalt kivétellel – a kihirdetését "
            "követő napon lép hatályba.\n(2) Az 5. § b) pontja 2027. január 1-jén lép hatályba.\n";
        size_t n = strlen(sk);
        vf_context kc;
        CHECK(cik_vf_prepare(&A, (const unsigned char *)sk, n, &kc) == CIK_OK);
        vf_clauses kcl;
        CHECK(cik_vf_clauses(&A, &kc, "2026-03-17", &kcl) == CIK_OK);
        am_edit e;
        memset(&e, 0, sizeof e);
        e.operation = AM_REPEAL;
        e.carrier_span.begin = (uint64_t)(strstr(sk, "b) 6.") - sk);
        e.carrier_span.end = (uint64_t)(strchr(sk + e.carrier_span.begin, '\n') - sk);
        snprintf(e.carrier, sizeof e.carrier, "R/2026/IM/4 § 5 (1) b)");
        e.commences.kind = AM_TIME_ABSOLUTE;
        snprintf(e.commences.date, sizeof e.commences.date, "2026-03-18");
        e.commences.hour = 255;
        vf_result kr;
        cik_vf_edit(&kc, &kcl, "R/2026/IM/4", &e, &kr);
        CHECK(kr.status[2] == VF_UNREAD); /* which paragraph "5. § b)" means is not stated */
        cik_vf_clauses_free(&A, &kcl);
        cik_vf_free(&A, &kc);
        /* a bare point selector ("A 2. pont", the TV/2016/125 omnibus) names no section:
         * it does not make every carrier's time unread */
        const char *bp =
            "5. § (1) Az R.\na) 5. §-a,\nb) 6. §-a hatályát veszti.\n(2) Az R. 7. §-a hatályát "
            "veszti.\n6. § (1) Ez a rendelet – a (2) bekezdésben foglalt kivétellel – a "
            "kihirdetését "
            "követő napon lép hatályba.\n(2) A 2. pont 2027. január 1-jén lép hatályba.\n";
        n = strlen(bp);
        CHECK(cik_vf_prepare(&A, (const unsigned char *)bp, n, &kc) == CIK_OK);
        CHECK(cik_vf_clauses(&A, &kc, "2026-03-17", &kcl) == CIK_OK);
        e.carrier_span.begin = (uint64_t)(strstr(bp, "(2) Az R. 7.") - bp);
        e.carrier_span.end = (uint64_t)(strchr(bp + e.carrier_span.begin, '\n') - bp);
        snprintf(e.carrier, sizeof e.carrier, "R/2026/IM/4 § 5 (2)");
        cik_vf_edit(&kc, &kcl, "R/2026/IM/4", &e, &kr);
        CHECK(kr.status[2] == VF_CONFIRMED);
        cik_vf_clauses_free(&A, &kcl);
        cik_vf_free(&A, &kc);
    }
    /* a list sharing a closing "… szöveggel lép hatályba" (cor-196): a change before
     * the target commences, whose time no clause here gives */
    {
        const char *pc =
            "1. § A Szabs. tv.\n1. 5. §-ában a „x” szövegrész helyett az „y”,\n2. 6. §-ában a „z” "
            "szövegrész helyett a „w”\nszöveggel lép hatályba.\n2. § Ez a törvény a kihirdetését "
            "követő napon lép hatályba.\n";
        size_t n = strlen(pc);
        vf_context pcx;
        CHECK(cik_vf_prepare(&A, (const unsigned char *)pc, n, &pcx) == CIK_OK);
        vf_clauses pcl;
        CHECK(cik_vf_clauses(&A, &pcx, "2026-03-17", &pcl) == CIK_OK);
        am_edit e;
        memset(&e, 0, sizeof e);
        e.operation = AM_REPLACE_TEXT;
        e.carrier_span.begin = (uint64_t)(strstr(pc, "1. 5.") - pc);
        e.carrier_span.end = (uint64_t)(strstr(pc, "2. 6.") - pc);
        snprintf(e.carrier, sizeof e.carrier, "TV/2026/1 § 1 1.");
        e.commences.kind = AM_TIME_ABSOLUTE;
        snprintf(e.commences.date, sizeof e.commences.date, "2026-03-18");
        e.commences.hour = 255;
        vf_result pr;
        cik_vf_edit(&pcx, &pcl, "TV/2026/1", &e, &pr);
        CHECK(pr.status[2] == VF_UNREAD);
        cik_vf_clauses_free(&A, &pcl);
        cik_vf_free(&A, &pcx);
        /* a "helyébe" item of a mixed list is an ordinary replacement (TV/2017/45) */
        const char *mx =
            "1. § A Szabs. tv.\n1. 5. §-ában az „a” szövegrész helyébe a „b”,\n2. 6. §-ában a „z” "
            "szövegrész helyett a „w”\nszöveggel lép hatályba.\n2. § Ez a törvény a kihirdetését "
            "követő napon lép hatályba.\n";
        n = strlen(mx);
        CHECK(cik_vf_prepare(&A, (const unsigned char *)mx, n, &pcx) == CIK_OK);
        CHECK(cik_vf_clauses(&A, &pcx, "2026-03-17", &pcl) == CIK_OK);
        e.carrier_span.begin = (uint64_t)(strstr(mx, "1. 5.") - mx);
        e.carrier_span.end = (uint64_t)(strstr(mx, "2. 6.") - mx);
        cik_vf_edit(&pcx, &pcl, "TV/2026/1", &e, &pr);
        CHECK(pr.status[2] == VF_CONFIRMED);
        cik_vf_clauses_free(&A, &pcl);
        cik_vf_free(&A, &pcx);
    }
    /* an adjectival date ("23-i") is not a commencement */
    const char *adj = GEN P2A "(3) A 3. § a 2008. június 23-i határozat alkalmazásának kezdetét "
                              "követő napon lép hatályba.\n";
    CHECK(c1(adj, "3. § Az", "3", "2026-03-18", &r) != VF_CONFIRMED);
    CHECK(r.status == VR_EVENT);
    /* the civil calendar: round trip and leap years */
    for (long d = -1000; d < 60000; d += 7) {
        int y;
        unsigned m, dd;
        cik_vf_civil(d, &y, &m, &dd);
        CHECK(cik_vf_days(y, m, dd) == d);
    }
    CHECK(cik_vf_days(2024, 3, 1) - cik_vf_days(2024, 2, 28) == 2);
    CHECK(cik_vf_days(2100, 3, 1) - cik_vf_days(2100, 2, 28) == 1);
    CHECK(cik_vf_days(2000, 3, 1) - cik_vf_days(2000, 2, 28) == 2);
}

/* ---- C2: the governing instrument ----------------------------------------------------------- */

static const char *des(const char *t) {
    static vf_inst d;
    return cik_vf_designation((const unsigned char *)t, strlen(t), 0, &d) ? d.key : "";
}

/* the governing instrument of the units at `ev` in a carrier starting at `carrier` */
static uint8_t gov(const char *text, const char *carrier, const char *ev, char key[VF_KEY_MAX]) {
    vf_context c;
    CHECK(cik_vf_prepare(&A, (const unsigned char *)text, strlen(text), &c) == CIK_OK);
    const char *cb = strstr(text, carrier), *at = strstr(text, ev);
    CHECK(cb != NULL && at != NULL);
    uint8_t st = cik_vf_governing(&c, "R/2026/IM/4", (size_t)(cb - text), (size_t)(at - text), key);
    cik_vf_free(&A, &c);
    return st;
}

static void test_c2(void) {
    /* designations */
    CHECK(!strcmp(des("2011. évi LXXXV. törvény"), "TV/2011/85"));
    CHECK(!strcmp(des("1988. évi 1. törvény"), "TV/1988/1"));
    CHECK(!strcmp(des("2012. évi I. törvénnyel"), "TV/2012/1"));
    CHECK(!strcmp(des("343/2011. (XII. 29.) Korm. rendelet"), "R/2011/KORM/343"));
    CHECK(!strcmp(des("43/2009. (XII. 11.) EüM rendelete"), "R/2009/EUM/43"));
    CHECK(!strcmp(des("57/2009. (X. 30.) IRM–ÖM–PTNM együttes rendelet"), "R/2009/IRM-OM-PTNM/57"));
    CHECK(!strcmp(des("97/2009. (XII. 15.) OGY határozat"), "H/2009/OGY/97"));
    CHECK(!strcmp(des("1982. évi 17. törvényerejű rendelet"), "")); /* not keyed */
    CHECK(!strcmp(des("57/2009. (X. 30.) IRM–ÖM rendelet"), ""));   /* joint without "együttes" */
    char k[VF_KEY_MAX];
    /* a nested title: the decree governs, the act is part of its title (res-0249) */
    const char *nest =
        "4. § A környezetvédelmi termékdíjról szóló 2011. évi LXXXV. törvény végrehajtásáról "
        "szóló 343/2011. (XII. 29.)\nKorm. rendelet\na) 2. § (2) bekezdésében az „x” szövegrész "
        "helyébe az „y” szöveg,\nb) 2/A. § (1) bekezdésében az „x” szövegrész helyébe az „y” "
        "szöveg\nlép.\n";
    CHECK(gov(nest, "b) 2/A.", "2/A. §", k) == VF_CONFIRMED && !strcmp(k, "R/2011/KORM/343"));
    /* a short name, declared after a designation; with and without the article; another case */
    const char *nm =
        "1. § A választási eljárásról szóló 2013. évi XXXVI. törvény (a továbbiakban: Ve.) 2. §-a "
        "hatályát veszti.\n2. § Az Országos Tűzvédelmi Szabályzatról szóló 54/2014. (XII. 5.) BM "
        "rendelet (továbbiakban: R.) 3. §-a hatályát veszti.\n3. § (1) A Ve. 173. §-a hatályát "
        "veszti.\n(2) Az r. 4. §-a hatályát veszti.\n";
    CHECK(gov(nm, "3. § (1)", "Ve. 173.", k) == VF_CONFIRMED && !strcmp(k, "TV/2013/36"));
    CHECK(gov(nm, "(2) Az r.", "4. §-a", k) == VF_CONFIRMED && !strcmp(k, "R/2014/BM/54"));
    /* the evidence opens inside a designation ("Korm. rendelet 7. §") */
    const char *mid = "3. § A 178/2010. (VIII. 5.) Korm. rendelet 7. §-a hatályát veszti.\n";
    CHECK(gov(mid, "3. §", "Korm. rendelet 7.", k) == VF_CONFIRMED &&
          !strcmp(k, "R/2010/KORM/178"));
    /* "e törvény" only before units */
    const char *self =
        "5. § Az Mt. hatálybalépésekor hatályos szöveg helyett az e törvény hatálybalépésekor "
        "hatályos 4. §-a hatályát veszti.\n";
    CHECK(gov(self, "5. §", "4. §-a", k) == VF_UNREAD);
    const char *self2 = "5. § Hatályát veszti e rendelet 4. §-a.\n";
    CHECK(gov(self2, "5. §", "4. §-a", k) == VF_CONFIRMED && !strcmp(k, "R/2026/IM/4"));
    /* an undeclared abbreviation before the units; nothing named; a quoted designation */
    CHECK(gov("2. § A Pp. 212. §-a hatályát veszti.\n", "2. §", "212. §", k) == VF_UNREAD);
    CHECK(gov("2. § A 9. § (4) bekezdése hatályát veszti.\n", "2. §", "9. §", k) == VF_UNREAD);
    CHECK(gov("2. § Az „1990. évi XCIII. törvény” szövegrész helyett a 3. §-ban hatályát veszti.\n",
              "2. §", "3. §", k) == VF_UNREAD);
    /* an undeclared abbreviation after a declared name: unread, not the earlier name */
    const char *ab = "1. § A választási eljárásról szóló 2013. évi XXXVI. törvény (a továbbiakban: "
                     "Ve.) 2. §-a és "
                     "a Pp. 212. §-a hatályát veszti.\n";
    CHECK(gov(ab, "1. §", "212. §", k) == VF_UNREAD);
    /* the evidence opens with its designation, after another one in the carrier */
    const char *two =
        "3. § A 2010. évi I. törvény 2. §-a és a 2011. évi II. törvény 5. §-a hatályát veszti.\n";
    CHECK(gov(two, "3. §", "2011. évi II. törvény 5.", k) == VF_CONFIRMED &&
          !strcmp(k, "TV/2011/2"));
    /* a designation inside a quotation names nothing */
    CHECK(
        gov("2. § Az R. 3. §-ában az „a 1990. évi XCIII. törvény” szövegrész helyébe a 4. § lép.\n",
            "2. §", "4. §", k) == VF_UNREAD);
    /* a name is not matched inside a longer one ("6/2013. Korm. r." in "246/2013. Korm. r."),
     * a declaration's own words name nothing new, and a name may be printed across a line */
    const char *sfx =
        "1. § A 6/2013. (I. 9.) Korm. rendelet (a továbbiakban: 6/2013. Korm. r.) 2. §-a hatályát "
        "veszti.\n2. § A kozmetikai termékekről szóló 246/2013. (VII. 2.) Korm. rendelet (a "
        "továbbiakban: 246/2013. Korm. r.)\na) 2. §-ában az „x” szövegrész helyébe az „y” szöveg "
        "lép.\n"
        "3. § A 221/2004. (VII. 21.) Korm. rendelet (a továbbiakban: 221/2004.\nKorm. rendelet) 1. "
        "§-a "
        "hatályát veszti.\n4. § A 221/2004.\nKorm. rendelet 5. §-a hatályát veszti.\n";
    CHECK(gov(sfx, "a) 2. §", "2. §-ában az", k) == VF_CONFIRMED && !strcmp(k, "R/2013/KORM/246"));
    CHECK(gov(sfx, "4. §", "5. §-a", k) == VF_CONFIRMED && !strcmp(k, "R/2004/KORM/221"));
    /* an undeclared longer name whose tail is a declared one: unread, not the shorter */
    const char *tail =
        "1. § A 6/2013. (I. 9.) Korm. rendelet (a továbbiakban: 6/2013. Korm. r.) 2. §-a hatályát "
        "veszti.\n2. § A 246/2013. Korm. r. 5. §-a hatályát veszti.\n";
    CHECK(gov(tail, "2. § A 246", "5. §-a", k) == VF_UNREAD);
    /* a list parent re-declaring a name: its new instrument, not the name's old one */
    const char *redecl = "1. § Az a) szóló 2010. évi I. törvény (a továbbiakban: R.) 1. §-a "
                         "hatályát veszti.\n2. § A b) "
                         "szóló 2011. évi II. törvény (a továbbiakban: R.)\na) 2. §-a,\nb) 3. "
                         "§-a\nhatályát veszti.\n";
    CHECK(gov(redecl, "b) 3.", "3. §-a", k) == VF_CONFIRMED && !strcmp(k, "TV/2011/2"));
    /* an establishing reference between the instrument found and the units: unread
     * (bind-025, bind-054, bind-057) */
    const char *est =
        "264. § (12) Hatályát veszti a Tftv.\n3. a … szóló 2011. évi CXCVIII. törvény 16. §-ával "
        "megállapított 17. § (2) bekezdése.\n35. § Hatályát veszti a … szóló 2013. évi LXXVI. "
        "törvénnyel megállapított\na) 4. § (3) bekezdése,\nc) 48. § (4) bekezdése.\n12. § Hatályát "
        "veszti a … szóló 360/2019. (XII. 30.) Korm. rendelet\na) 159. § (17) bekezdésével "
        "megállapított 18. § (3a) bekezdése.\n";
    CHECK(gov(est, "3. a", "17. § (2)", k) == VF_UNREAD);
    CHECK(gov(est, "c) 48.", "48. § (4)", k) == VF_UNREAD);
    CHECK(gov(est, "a) 159.", "18. § (3a)", k) == VF_UNREAD);
    /* a short name re-declared inside quoted inserted text shadows nothing: the operative
     * declaration stands (step 4; MNB 18/2018, HM 9/2017 …) */
    const char *shadow = "1. § A … szóló 2010. évi I. törvény (a továbbiakban: R.) 2. §-a a "
                         "következő 3. §-sal egészül "
                         "ki:\n„3. § E rendelet szerinti a … szóló 2026. évi IX. törvény (a "
                         "továbbiakban: R.) …”\n2. § Az "
                         "R. 5. §-a hatályát veszti.\n";
    CHECK(gov(shadow, "2. § Az R.", "R. 5.", k) == VF_CONFIRMED && !strcmp(k, "TV/2010/1"));
    /* a list parent's opening words name it */
    const char *lst = "208. § (3) Hatályát veszti az egyes eljárásokról szóló 1952. évi III. "
                      "törvény\na) 10. § (4) "
                      "bekezdése,\nb) 212. § (2) bekezdése.\n";
    CHECK(gov(lst, "b) 212.", "212. §", k) == VF_CONFIRMED && !strcmp(k, "TV/1952/3"));
    /* a later declaration of the same name governs after it */
    const char *re = "1. § Az a) szóló 2010. évi I. törvény (a továbbiakban: R.) 1. §-a hatályát "
                     "veszti.\n2. § A b) "
                     "szóló 2011. évi II. törvény (a továbbiakban: R.) 2. §-a hatályát veszti.\n3. "
                     "§ Az R. 5. §-a "
                     "hatályát veszti.\n";
    CHECK(gov(re, "3. §", "R. 5.", k) == VF_CONFIRMED && !strcmp(k, "TV/2011/2"));
    /* the instrument check on an edit: the verifier's reading against the proposal's */
    {
        const char *tx = "1. § A választási eljárásról szóló 2013. évi XXXVI. törvény 173. §-a "
                         "hatályát veszti.\n";
        size_t n = strlen(tx);
        vf_context cx;
        CHECK(cik_vf_prepare(&A, (const unsigned char *)tx, n, &cx) == CIK_OK);
        am_edit e;
        memset(&e, 0, sizeof e);
        e.operation = AM_REPEAL;
        e.target_count = 1;
        e.targets[0].ev_kind = AC_EV_CITED;
        e.targets[0].ev.begin = (uint64_t)(strstr(tx, "173.") - tx);
        e.targets[0].ev.end = e.targets[0].ev.begin + 4;
        e.carrier_span.begin = 0;
        e.carrier_span.end = n;
        snprintf(e.carrier, sizeof e.carrier, "R/2026/IM/4 § 1");
        snprintf(e.targets[0].from, sizeof e.targets[0].from, "TV/2013/36 § 173");
        vf_result r1;
        cik_vf_edit(&cx, NULL, "R/2026/IM/4", &e, &r1);
        CHECK(r1.status[3] == VF_CONFIRMED);
        snprintf(e.targets[0].from, sizeof e.targets[0].from, "TV/2013/37 § 173");
        cik_vf_edit(&cx, NULL, "R/2026/IM/4", &e, &r1);
        CHECK(r1.status[3] == VF_CONTRADICTED && !strcmp(r1.inst[0], "TV/2013/36"));
        cik_vf_free(&A, &cx);
    }
    /* item I: the own heading's date against the index's: relative times not counted */
    {
        const char *h = "A Kormány 633/2022. (XII. 28.) Korm. rendelete\n1. § Az R. 5. §-a "
                        "hatályát veszti.\n2. § Ez "
                        "a rendelet a kihirdetését követő napon lép hatályba.\n";
        vf_context hc;
        vf_clauses hcl;
        CHECK(cik_vf_prepare(&A, (const unsigned char *)h, strlen(h), &hc) == CIK_OK);
        CHECK(cik_vf_clauses(&A, &hc, "2022-12-28", &hcl) == CIK_OK);
        CHECK(!hcl.own_date_mismatch && hcl.n == 1 && hcl.c[0].time.kind == VT_DATE &&
              !strcmp(hcl.c[0].time.date, "2022-12-29"));
        cik_vf_clauses_free(&A, &hcl);
        CHECK(cik_vf_clauses(&A, &hc, "2022-12-29", &hcl) == CIK_OK);
        CHECK(hcl.own_date_mismatch && hcl.n == 1 && hcl.c[0].time.kind != VT_DATE);
        cik_vf_clauses_free(&A, &hcl);
        CHECK(cik_vf_clauses(&A, &hc, "2023-12-28", &hcl) == CIK_OK);
        CHECK(hcl.own_date_mismatch); /* another year */
        cik_vf_clauses_free(&A, &hcl);
        cik_vf_free(&A, &hc);
        /* a first line citing another instrument is no heading */
        const char *pre = "Az Országgyűlés a munka törvénykönyvéről szóló 2012. évi I. törvény (a "
                          "továbbiakban: Mt.) "
                          "módosítására a következő törvényt alkotja:\n1. § Hatályát veszti az Mt. "
                          "5. §-a.\n2. § Ez a "
                          "törvény a kihirdetését követő napon lép hatályba.\n";
        CHECK(cik_vf_prepare(&A, (const unsigned char *)pre, strlen(pre), &hc) == CIK_OK);
        CHECK(cik_vf_clauses(&A, &hc, "2020-01-10", &hcl) == CIK_OK);
        CHECK(!hcl.own_date_mismatch);
        cik_vf_clauses_free(&A, &hcl);
        cik_vf_free(&A, &hc);
    }
    /* the kernel's address confirmation requires the instrument's */
    vf_result vr;
    memset(&vr, 0, sizeof vr);
    vr.status[0] = vr.status[1] = vr.status[2] = vr.status[4] = VF_CONFIRMED;
    CHECK(cik_vf_confirmed(&vr) == (VF_CARRIER | VF_TIME));
    vr.status[3] = VF_CONFIRMED;
    CHECK(cik_vf_confirmed(&vr) == (VF_ADDRESS | VF_CARRIER | VF_TIME));
    /* and the carrier's requires the operation's (step 4) */
    vr.status[4] = VF_UNREAD;
    CHECK(cik_vf_confirmed(&vr) == (VF_ADDRESS | VF_TIME));
}

/* ---- step 4: the operation (item Q's semantic layer) and quotation recovery --------------- */

/* the operation status of an edit whose one target is cited at `ev`, in a carrier starting at
 * `carrier` and running to its line's end (or to `carrier_end`) */
static uint8_t op_check(const char *text, const char *key, const char *carrier,
                        const char *carrier_end, const char *ev, am_operation op, const char *old,
                        const char *neu) {
    size_t n = strlen(text);
    vf_context c;
    CHECK(cik_vf_prepare(&A, (const unsigned char *)text, n, &c) == CIK_OK);
    am_edit e;
    memset(&e, 0, sizeof e);
    e.operation = op;
    const char *cb = strstr(text, carrier);
    CHECK(cb != NULL);
    e.carrier_span.begin = (uint64_t)(cb - text);
    const char *ce = carrier_end ? strstr(cb, carrier_end) : strchr(cb, '\n');
    e.carrier_span.end = ce ? (uint64_t)(ce - text) : n;
    snprintf(e.carrier, sizeof e.carrier, "%s \xC2\xA7 1", key);
    e.target_count = 1;
    e.targets[0].ev_kind = AC_EV_CITED;
    const char *p = strstr(cb, ev);
    CHECK(p != NULL);
    e.targets[0].ev.begin = (uint64_t)(p - text);
    e.targets[0].ev.end = e.targets[0].ev.begin + strlen(ev);
    snprintf(e.targets[0].from, sizeof e.targets[0].from, "TV/2012/1 \xC2\xA7 1");
    if (old) {
        const char *o = strstr(cb, old);
        CHECK(o != NULL);
        e.old_text.count = 1;
        e.old_text.spans[0].begin = (uint64_t)(o - text);
        e.old_text.spans[0].end = e.old_text.spans[0].begin + strlen(old);
    }
    if (neu) {
        const char *w = strstr(cb, neu);
        CHECK(w != NULL);
        e.new_text.count = 1;
        e.new_text.spans[0].begin = (uint64_t)(w - text);
        e.new_text.spans[0].end = e.new_text.spans[0].begin + strlen(neu);
    }
    vf_result r;
    cik_vf_edit(&c, NULL, key, &e, &r);
    cik_vf_free(&A, &c);
    return r.status[4];
}

static void test_step4(void) {
    const char *K4 = "R/2026/IM/4";
    /* a quoted deletion payload is no unit repeal (cor-290, the space missing: "a„honvéd”") */
    const char *del = "1. § Hatályát veszti az Mt.\nd) 21/A. § (1) bekezdés b) pontjában "
                      "a„honvéd”;\ne) 22. § (2) "
                      "bekezdése.\n";
    CHECK(op_check(del, K4, "d) 21/A.", NULL, "21/A. § (1) bekezdés b)", AM_REPEAL, NULL, NULL) ==
          VF_CONTRADICTED);
    CHECK(op_check(del, K4, "d) 21/A.", NULL, "21/A. § (1) bekezdés b)", AM_REPEAL_TEXT, "honvéd",
                   NULL) == VF_CONFIRMED);
    CHECK(op_check(del, K4, "e) 22.", NULL, "22. § (2)", AM_REPEAL, NULL, NULL) == VF_CONFIRMED);
    /* a quotation naming a subtitle is no payload: "100. §-a és az azt megelőző „60. …” alcím címe"
     */
    const char *nm =
        "1. § Hatályát veszti az Mt.\nc) 100. §-a és az azt megelőző „60. Agrártudományi centrum” "
        "alcím címe,\nd) 101. §-a.\n";
    CHECK(op_check(nm, K4, "c) 100.", NULL, "100. §-a", AM_REPEAL, NULL, NULL) == VF_CONFIRMED);
    /* pairing: one designation, two pairs; another designation's pair is not its (cor-287) */
    const char *pr =
        "23. 114/D. § (1) bekezdés a) pontjában a „119 000” szövegrész helyébe a „128 520” szöveg, "
        "a „B” szövegrész helyébe a „C” szöveg, e) pontjában a „60 000” szövegrész helyébe a „67 "
        "200” "
        "szöveg lép.";
    CHECK(op_check(pr, K4, "23. 114", "lép.", "114/D. § (1) bekezdés a)", AM_REPLACE_TEXT,
                   "119 000", "128 520") == VF_CONFIRMED);
    CHECK(op_check(pr, K4, "23. 114", "lép.", "114/D. § (1) bekezdés a)", AM_REPLACE_TEXT, "B",
                   "C") == VF_CONFIRMED);
    CHECK(op_check(pr, K4, "23. 114", "lép.", "114/D. § (1) bekezdés a)", AM_REPLACE_TEXT, "60 000",
                   "67 200") == VF_CONTRADICTED);
    CHECK(op_check(pr, K4, "23. 114", "lép.", "114/D. § (1) bekezdés a)", AM_REPLACE_TEXT,
                   "119 000", "C") == VF_CONTRADICTED);
    /* the verb decides: a re-enactment is no insertion (bind-130) */
    const char *re =
        "1. § Az R. 2. § (1) bekezdése helyébe a következő rendelkezés lép:\n„(1) a) x, b) y.”\n";
    CHECK(op_check(re, K4, "1. §", "”", "2. § (1)", AM_INSERT, NULL, NULL) == VF_CONTRADICTED);
    CHECK(op_check(re, K4, "1. §", "”", "2. § (1)", AM_REENACT, NULL, NULL) == VF_CONFIRMED);
    const char *ins = "1. § Az R. 2. §-a a következő (3) bekezdéssel egészül ki:\n„(3) Új.”\n";
    CHECK(op_check(ins, K4, "1. §", "”", "2. §-a", AM_REENACT, NULL, NULL) == VF_CONTRADICTED);
    CHECK(op_check(ins, K4, "1. §", "”", "2. §-a", AM_INSERT, NULL, NULL) == VF_CONFIRMED);
    /* an embedded (historical) amendment inside new wording is no current instruction */
    const char *emb =
        "1. § Az R. 2. §-a helyébe a következő rendelkezés lép:\n„2. § A Ptk. 5. §-a hatályát "
        "veszti.”\n";
    CHECK(op_check(emb, K4, "1. §", "”", "5. §-a", AM_REPEAL, NULL, NULL) == VF_CONTRADICTED);
    /* nested quotations: the inner pair is part of the outer text; pairing uses the outer */
    const char *nest =
        "1. § Az R. 3. §-ában az „a „Megjegyzés” rovat” szövegrész helyébe a „Rovat” szöveg lép.";
    CHECK(op_check(nest, K4, "1. §", NULL, "3. §-ában", AM_REPLACE_TEXT, "a „Megjegyzés” rovat",
                   "Rovat") == VF_CONFIRMED);
    /* a stray closing mark: the boundary is not established (cor-265) */
    const char *stray =
        "1. § Az R. 250/A. § (3) bekezdés a) pontjában a „3–5. és 18–19. pontjában” szövegrész "
        "helyébe a „3–5., 18–19. és 24.” pontjában” szöveg lép.";
    CHECK(op_check(stray, K4, "1. §", NULL, "250/A. § (3)", AM_REPLACE_TEXT,
                   "3–5. és 18–19. pontjában", "3–5., 18–19. és 24.") == VF_UNREAD);
    /* only a court annuls (R/2025/IM/12: "megsemmisíti" the documents) */
    const char *ann = "18. megsemmisíti a Ve. 267/A. §-a szerinti jegyzéket.\n";
    CHECK(op_check(ann, K4, "18.", NULL, "267/A.", AM_ANNUL, NULL, NULL) == VF_CONTRADICTED);
    /* … and even a court's "megsemmisíti … 267/A. §-a szerinti jegyzéket" has the list as its
     * object, the section only as its criterion (A3 phase 0b; a court's annulment of the unit
     * itself is confirmed in test_phase0b, H/2015/AB/32) */
    CHECK(op_check(ann, "H/2026/AB/1", "18.", NULL, "267/A.", AM_ANNUL, NULL, NULL) ==
          VF_CONTRADICTED);
    const char *ann2 = "18. megsemmisíti a Ve. 267/A. §-át.\n";
    CHECK(op_check(ann2, "H/2026/AB/1", "18.", NULL, "267/A.", AM_ANNUL, NULL, NULL) ==
          VF_CONFIRMED);
    /* the court gate on its own: the unit as the object, by an instrument that is no court */
    CHECK(op_check(ann2, K4, "18.", NULL, "267/A.", AM_ANNUL, NULL, NULL) == VF_CONTRADICTED);

    /* quotation recovery: an inline quotation never swallows the own next paragraph
     * (R/2012/KORM/23); the operation whose quotation never closed is unread */
    const char *inl =
        "58. § (1) Az R40. 2. §-ában az „x” szövegrész helyébe a „Nemzeti Hivatal szöveg lép.\n"
        "(2) Az R40. 3. §-a hatályát veszti.\n59. § Ez a rendelet a kihirdetését követő napon lép "
        "hatályba.\n";
    CHECK(s_check(inl, "(2) Az R40.", K " 58 (2)") == VF_CONFIRMED);
    CHECK(s_check(inl, "58. " S " (1)", K " 58 (1)") == VF_UNREAD);
    /* ... a missing opening mark: the quotation runs from the instruction line's ":" to the
     * orphan close (TV/2020/160) */
    const char *mis =
        "14. § (1) Az Ehat. Tv. a következő 15/B. §-sal egészül ki:\n15/B. § (1) Új szabály.\n"
        "(2) Másik szabály.”\n(2) Az Ehat. Tv. 12. §-a hatályát veszti.\n";
    CHECK(s_check(mis, "(2) Az Ehat.", K " 14 (2)") == VF_CONFIRMED);
    CHECK(s_check(mis, "14. " S " (1)", K " 14 (1)") == VF_UNREAD);
    /* ... a block quotation closed too early on an inner mark (no own instruction in the gap) */
    const char *early =
        "14. § (1) Az Ehat. Tv. 15/B. §-a helyébe a következő rendelkezés lép:\n„15/B. § (1) A "
        "„x” és y” szabály.\n(2) Másik.\n(3) Harmadik.”\n(2) Az Ehat. Tv. 12. §-a hatályát "
        "veszti.\n";
    CHECK(s_check(early, "(2) Az Ehat.", K " 14 (2)") == VF_CONFIRMED);

    /* each recovery rule on a control only it can recover: block quotations (no inline rule)
     * and lines that are no own instructions (no instruction-line rule) */
    const char *sec_only =
        "5. " S " (1) Az R. 7. " S "-a helyébe a következő rendelkezés lép:\n„7. " S " Quoted, "
        "close missing.\n6. " S " Ez a rendelet a kihirdetését követő napon lép hatályba.\n";
    CHECK(s_check(sec_only, "6. " S " Ez", K " 6") == VF_CONFIRMED);
    const char *item_only = "7. " S " Az R.\na) 5. " S "-ában az\n„x szöveg,\nb) 6. " S "-a\n";
    CHECK(s_check(item_only, "b) 6.", K " 7 b)") == VF_CONFIRMED);
    const char *qitem_only = "7. " S " Az R.\na) 5. " S "-ában az\n„y „z”,\nb) 6. " S "-a\n";
    CHECK(s_check(qitem_only, "b) 6.", K " 7 b)") == VF_CONFIRMED);
    const char *para_only =
        "8. " S " (1) Az R. 3. " S "-a helyébe a következő rendelkezés lép:\n„3. " S " A „x "
        "szöveg.”\n(2) Ez a rendelet a kihirdetését követő napon lép hatályba.\n";
    CHECK(s_check(para_only, "(2) Ez", K " 8 (2)") == VF_CONFIRMED);
    const char *tw_only = "9. " S " Az R.\na) 5. " S "-ában\n„x\",\nb) 6. " S "-a\n";
    CHECK(s_check(tw_only, "b) 6.", K " 9 b)") == VF_CONFIRMED);
    const char *inl_only =
        "58. " S " (1) Az R40. 2. " S "-ában az „x” szövegrész helyébe a „Nemzeti Hivatal szöveg "
        "lép.\n(2) Az R40. 3. " S "-ában az „a” szövegrész helyébe a „b” szöveg lép.\n";
    CHECK(s_check(inl_only, "(2) Az R40.", K " 58 (2)") == VF_CONFIRMED);
    /* a premature close extended: the quoted (3) is no own paragraph */
    CHECK(s_check(early, "(3) Harmadik", K " 14 (3)") == VF_CONTRADICTED);

    /* the carrier's address from the verifier's own lines (a carrier correction's candidate):
     * a quoted § 21 (6) before the own (3) */
    const char *car =
        "1. § (1) Az R1. 21. §-a helyébe a következő rendelkezés lép:\n„21. § (1) Egy.\n(6) Hat.”\n"
        "(3) Az R1.\na) 9. §-ában az „x” szövegrész helyébe az „y”,\ne) 23. §-ában a „z” "
        "szövegrész "
        "helyébe a „w”\nszöveg lép.\n";
    {
        vf_context cc;
        CHECK(cik_vf_prepare(&A, (const unsigned char *)car, strlen(car), &cc) == CIK_OK);
        char out[128];
        CHECK(cik_vf_carrier_of(&cc, K4, (size_t)(strstr(car, "e) 23.") - car), out, sizeof out) &&
              !strcmp(out, "R/2026/IM/4 \xC2\xA7 1 (3) e)"));
        cik_vf_free(&A, &cc);
    }
}

/* ---- A3 phase 0b: the destructive predicate's subject ---------------------------------------- */

/* The operation status of a destructive edit of `key` whose carrier is the whole of `text` and
 * whose one target from[–to] is evidenced at `ev` (of kind `kind`); *subject: what the verifier
 * read the target to be to the destructive predicate (vf_subject). */
static uint8_t subj_check(const char *key, const char *text, const char *ev, uint8_t kind,
                          const char *from, const char *to, am_operation op, uint8_t *subject) {
    size_t n = strlen(text);
    vf_context c;
    CHECK(cik_vf_prepare(&A, (const unsigned char *)text, n, &c) == CIK_OK);
    am_edit e;
    memset(&e, 0, sizeof e);
    e.operation = op;
    e.carrier_span.begin = 0;
    e.carrier_span.end = n;
    snprintf(e.carrier, sizeof e.carrier, "%s \xC2\xA7 1", key);
    e.target_count = 1;
    e.targets[0].ev_kind = kind;
    const char *p = strstr(text, ev);
    CHECK(p != NULL);
    e.targets[0].ev.begin = p ? (uint64_t)(p - text) : 0;
    e.targets[0].ev.end = e.targets[0].ev.begin + strlen(ev);
    snprintf(e.targets[0].from, sizeof e.targets[0].from, "%s", from);
    snprintf(e.targets[0].to, sizeof e.targets[0].to, "%s", to);
    vf_result r;
    cik_vf_edit(&c, NULL, key, &e, &r);
    cik_vf_free(&A, &c);
    *subject = r.subject;
    return r.status[4];
}

/* As subj_check, with the carrier starting at `carrier` (NULL: the whole text) and a second
 * target from2 evidenced at ev2 (NULL: none). */
static uint8_t subj_check2(const char *key, const char *text, const char *carrier, const char *ev,
                           const char *from, const char *ev2, const char *from2, am_operation op,
                           uint8_t *subject) {
    size_t n = strlen(text);
    vf_context c;
    CHECK(cik_vf_prepare(&A, (const unsigned char *)text, n, &c) == CIK_OK);
    am_edit e;
    memset(&e, 0, sizeof e);
    e.operation = op;
    const char *cb = carrier ? strstr(text, carrier) : text;
    CHECK(cb != NULL);
    e.carrier_span.begin = cb ? (uint64_t)(cb - text) : 0;
    e.carrier_span.end = n;
    snprintf(e.carrier, sizeof e.carrier, "%s \xC2\xA7 1", key);
    const char *evs[2] = {ev, ev2}, *froms[2] = {from, from2};
    for (unsigned k = 0; k < 2 && evs[k]; k++) {
        const char *p = strstr(text, evs[k]);
        CHECK(p != NULL);
        e.targets[k].ev_kind = AC_EV_CITED;
        e.targets[k].ev.begin = p ? (uint64_t)(p - text) : 0;
        e.targets[k].ev.end = e.targets[k].ev.begin + strlen(evs[k]);
        snprintf(e.targets[k].from, sizeof e.targets[k].from, "%s", froms[k]);
        e.target_count = k + 1;
    }
    vf_result r;
    cik_vf_edit(&c, NULL, key, &e, &r);
    cik_vf_free(&A, &c);
    *subject = r.subject;
    return r.status[4];
}

typedef struct {
    const char *key, *text, *ev;
    uint8_t kind;
    const char *from, *to;
    am_operation op;
    uint8_t status, subject;
} subj_case;

/* Real gazette text: each carrier as the view of its issue holds it (eval/a2c6/devq/views),
 * with the issue and the carrier's bytes in the issue text (mk/text-raw). Positive controls
 * first (genuine repeals, text deletions, cancelled commencements and annulments, some with
 * transitional language), then the negative controls (a provision cited as a criterion, a
 * locator or a time, never the predicate's subject). The corpus cases are
 * test/regress/a3-phase0b-destructive.json. */
static const subj_case subj_cases[] = {
    /* 2009-184 TV/2009/141 § 77 (2) (issue bytes 87279–87355): subject first, a date before the
       predicate */
    {"TV/2009/141", "(2) A Hszt. 325. § (2) bekezdése 2010. április 30-án hatályát veszti.\n",
     "Hszt. 325. § (2) bekezdése", AC_EV_CITED, "TV/1996/43 § 325 (2)", "", AM_REPEAL, VF_CONFIRMED,
     VD_UNIT},
    /* 2011-165 TV/2011/202 § 33 (3) (issue bytes 690590–690925): nem lép hatályba, a second-order
       provision ("…-t megállapító rendelkezésében") */
    {"TV/2011/202",
     "(3) Nem lép hatályba a sportról szóló 2004. évi I. törvény módosításáról szóló 2011. évi "
     "CLXXII. törvény 35. §-ának\n"
     "a sportról szóló 2004. évi I. törvény 38. § (1) bekezdését megállapító rendelkezésében az „A "
     "MOB jogosult\n"
     "Magyarország címerének és zászlajának használatára.” szövegrész.\n",
     "2011. évi CLXXII. törvény 35. §-ának", AC_EV_CITED, "TV/2011/172 § 35", "",
     AM_CANCEL_COMMENCEMENT, VF_CONFIRMED, VD_UNIT},
    /* 2012-024 R/2012/KORM/22 § 32 (4) (issue bytes 180332–180558): a repeal with transitional
       language ("azzal, hogy … alkalmazni kell") */
    {"R/2012/KORM/22",
     "(4) E rendelet 4. § (5) bekezdése 2012. augusztus 1. napjával hatályát veszti azzal, hogy az "
     "abban foglaltakat a 2012. július\n"
     "31. napjáig megállapított igazgatási szolgáltatási díjra vonatkozóan alkalmazni kell.\n",
     "E rendelet 4. § (5) bekezdése", AC_EV_CITED, "R/2012/KORM/22 § 4 (5)", "", AM_REPEAL,
     VF_CONFIRMED, VD_UNIT},
    /* 2012-036 TV/2012/18 § 46 (3) (issue bytes 84393–84679): a list repeal with a proviso ("azzal,
       hogy") */
    {"TV/2012/18",
     "(3) Hatályát veszti a bortörvény 24/A. § (3)–(9) bekezdése, a 44. § (1) bekezdés i) pontja, "
     "valamint az 57. § (1) bekezdés\n"
     "l) pontja azzal, hogy a 2011. november 30. után forgalomba hozott bor vonatkozásában a bor "
     "forgalombahozatali\n"
     "járulékot már nem kell megfizetni.\n",
     "24/A. § (3)–(9) bekezdése, a 44. § (1) bekezdés i) pontja, valamint az 57. § (1) bekezdés\n"
     "l) pontja",
     AC_EV_CONTEXT, "TV/2004/18 § 57 (1) l)", "", AM_REPEAL, VF_CONFIRMED, VD_UNIT},
    /* 2012-036 TV/2012/18 § 46 (3) (issue bytes 84393–84679): the list's first conjunct inherits
       the last one's reading */
    {"TV/2012/18",
     "(3) Hatályát veszti a bortörvény 24/A. § (3)–(9) bekezdése, a 44. § (1) bekezdés i) pontja, "
     "valamint az 57. § (1) bekezdés\n"
     "l) pontja azzal, hogy a 2011. november 30. után forgalomba hozott bor vonatkozásában a bor "
     "forgalombahozatali\n"
     "járulékot már nem kell megfizetni.\n",
     "24/A. § (3)–(9) bekezdése, a 44. § (1) bekezdés i) pontja, valamint az 57. § (1) bekezdés\n"
     "l) pontja",
     AC_EV_CONTEXT, "TV/2004/18 § 24/A (3)", "", AM_REPEAL, VF_CONFIRMED, VD_UNIT},
    /* 2012-118 R/2012/NFM/52 § 11 (2) (issue bytes 134197–134281): coordinated labels, a date
       before the predicate */
    {"R/2012/NFM/52",
     "(2) Az R2. 2. melléklet 19. és 20. pontja 2013. január 1-jén hatályát veszti.\n",
     "R2. 2. melléklet 19. és 20. pontja", AC_EV_CITED, "R/2006/GKM/72 melleklet:2 19.", "",
     AM_REPEAL, VF_CONFIRMED, VD_UNIT},
    /* 2012-182 R/2012/BM/81 § 26 (3) (issue bytes 191022–191099): a range beside a locator ("a 47.
       §-t megelőző alcím") */
    {"R/2012/BM/81", "(3) Hatályát veszti az R5. 47–50. §-a és a 47. §-t megelőző alcím.\n",
     "R5. 47–50. §-a és a 47. §-t", AC_EV_CITED, "R/2011/BM/64 § 47", "R/2011/BM/64 § 50",
     AM_REPEAL, VF_CONFIRMED, VD_UNIT},
    /* 2012-182 R/2012/BM/81 § 26 (3) (issue bytes 191022–191099): a unit named both in the range
       and as a locator */
    {"R/2012/BM/81", "(3) Hatályát veszti az R5. 47–50. §-a és a 47. §-t megelőző alcím.\n",
     "R5. 47–50. §-a és a 47. §-t", AC_EV_CITED, "R/2011/BM/64 § 47", "", AM_REPEAL, VF_CONFIRMED,
     VD_UNIT},
    /* 2013-120 TV/2013/132 § 2 (issue bytes 40581–40974): words in an annex, other words before the
       quotation */
    {"TV/2013/132",
     "2. §		\n"
     "Hatályát veszti a Vjt. 2. számú mellékletében a Budapest 08. számú országgyűlési egyéni "
     "választókerületének\n"
     "területét meghatározó leírásban az „a rákosszentmihályi körvasút sor vonalát követve, a "
     "Vezseny utcán, a Rákospalotai\n"
     "határúton a XIV.–XV.–XVI. kerületek hármas határpontjáig, ezután a rákospalotai körvasút "
     "sorig,” szövegrész.\n",
     "Vjt. 2. számú mellékletében", AC_EV_CITED, "TV/2011/203 melleklet:2", "", AM_REPEAL_TEXT,
     VF_CONFIRMED, VD_UNIT},
    /* 2015-060 R/2015/EMMI/24 § 18 (issue bytes 115094–115453): a long locative list sharing one
       quotation */
    {"R/2015/EMMI/24",
     "18. §		\n"
     "Hatályát veszti az R2. 17. § (1) bekezdés b) és c) pontjában, 17. § (4) és (5) bekezdésében, "
     "21. § (1) bekezdésében,\n"
     "36. § (1) és (2) bekezdésében, 38. § (3) és (4) bekezdésében, 40. § (2) bekezdésében, 46. § "
     "(5) bekezdésében, 48. §\n"
     "(3) bekezdés a) és b) pontjában a „járási (fővárosi kerületi)” szövegrész.\n",
     "R2. 17. § (1) bekezdés b) és c) pontjában, 17. § (4) és (5) bekezdésében, 21. § (1) "
     "bekezdésében,\n"
     "36. § (1) és (2) bekezdésében, 38. § (3) és (4) bekezdésében, 40. § (2) bekezdésében, 46. § "
     "(5) bekezdésében, 48. §\n"
     "(3) bekezdés a) és b) pontjában",
     AC_EV_CITED, "R/2015/EMMI/1 § 38 (3)", "", AM_REPEAL_TEXT, VF_CONFIRMED, VD_UNIT},
    /* 2015-177 H/2015/AB/32 2. (issue bytes 117766–118623): a court: "alaptörvény- ellenesek, ezért
       azokat megsemmisíti" */
    {"H/2015/AB/32",
     "2. Az Alkotmánybíróság megállapítja, hogy a Quaestor károsultak kárrendezését biztosító "
     "követeléskezelő alap\n"
     "létrehozásáról szóló 2015. évi XXXIX. törvény 4. § (5)–(9) bekezdése, a 6. § d) pontja és a "
     "13. §-a alaptörvény-\n"
     "ellenesek, ezért azokat megsemmisíti.\n"
     "3. Az Alkotmánybíróság a Quaestor károsultak kárrendezését biztosító követeléskezelő alap "
     "létrehozásáról\n"
     "szóló 2015. évi XXXIX. törvény egésze, 4. § (1)–(4) és (10) bekezdései, a 10. § (6)–(7) "
     "bekezdései és a 11. §\n"
     "(1)–(3) bekezdései alaptörvény-ellenességének megállapítására és megsemmisítésére irányuló "
     "alkotmányjogi\n"
     "panaszokat elutasítja.\n"
     "4. Az Alkotmánybíróság az alkotmányjogi panaszokat egyebekben visszautasítja.\n"
     "Az Alkotmánybíróság e határozatát a Magyar Közlönyben közzé kell tenni.\n",
     "2015. évi XXXIX. törvény 4. § (5)–(9) bekezdése, a 6. § d) pontja és a 13. §-a", AC_EV_CITED,
     "TV/2015/39 § 6 d)", "", AM_ANNUL, VF_CONFIRMED, VD_UNIT},
    /* 2026-080 TV/2026/18 § 142 (issue bytes 209190–209354): a whole act, a dash in its title ("MOL
       – Új Európa Alapítvány") */
    {"TV/2026/18",
     "142. §		\n"
     "Hatályát veszti a MOL – Új Európa Alapítvány létrehozásáról és a részére történő "
     "vagyonjuttatásról szóló 2021. évi\n"
     "XIX. törvény.\n",
     "2021. évi\n"
     "XIX. törvény",
     AC_EV_INSTRUMENT, "TV/2021/19", "", AM_REPEAL, VF_CONFIRMED, VD_UNIT},
    /* 2009-181 TV/2009/134 § 22 (6) (issue bytes 124811–125019): a list, subject first, "nem lép
       hatályba" */
    {"TV/2009/134",
     "(6) A közteherviselés rendszerének átalakítását célzó törvénymódosításokról szóló 2009. évi "
     "LXXVII. törvény 125. §-a,\n"
     "129. §-a, valamint 225. §-ának (1) bekezdése nem lép hatályba.\n",
     "2009. évi LXXVII. törvény 125. §-a,\n"
     "129. §-a, valamint 225. §-ának (1) bekezdése",
     AC_EV_CITED, "TV/2009/77 § 225 (1)", "", AM_CANCEL_COMMENCEMENT, VF_CONFIRMED, VD_UNIT},
    /* 2011-141 R/2011/NFM/66 § 5 (4) (issue bytes 321736–321783): "Nem lép hatályba az
       Árrendelet 7. §-a." */
    {"R/2011/NFM/66", "(4) Nem lép hatályba az Árrendelet 7. §-a.\n", "Árrendelet 7. §-a",
     AC_EV_CITED, "R/2011/NFM/50 § 7", "", AM_CANCEL_COMMENCEMENT, VF_CONFIRMED, VD_UNIT},
    /* 2012-182 R/2012/NFM/82 § 19 b) (issue bytes 808791–808834): "az R. 15. §-a és a § előtti
       alcím": the next conjunct only locates the subtitle */
    {"R/2012/NFM/82", "b) az R. 15. §-a és a § előtti alcím,\n", "R. 15. §-a", AC_EV_CITED,
     "R/2010/KHEM/10 § 15", "", AM_REPEAL, VF_CONFIRMED, VD_UNIT},
    /* 2013-190 TV/2013/186 § 86 (issue bytes 85961–86319): a criterion word after the list has
       ended ("… 207. §-ával megállapított „…” szövegrész") */
    {"TV/2013/186",
     "86. §		\n"
     "Hatályát veszti a Bnytv. 44. § (1) bekezdésében a Büntető Törvénykönyvről szóló 2012. évi C. "
     "törvény hatályba\n"
     "lépéséhez kapcsolódó átmeneti rendelkezésekről és egyes törvények módosításáról szóló 2012. "
     "évi CCXXIII. törvény\n"
     "207. §-ával megállapított „miatt büntetőeljárás alá vontak.” szövegrész.\n",
     "Bnytv. 44. § (1) bekezdésében", AC_EV_CITED, "TV/2009/47 § 44 (1)", "", AM_REPEAL_TEXT,
     VF_CONFIRMED, VD_UNIT},
    /* 2014-093 TV/2014/30 § 9 (4) (issue bytes 12389–12646): designations continued by labels ("b)
       pont bd) alpontjában") */
    {"TV/2014/30",
     "(4) Hatályát veszti az Atv. 73/A. § (2) bekezdés d) pontjában, 73/A. § (3) bekezdés b) pont "
     "bd) alpontjában, 73/A. §\n"
     "(4) bekezdés b) pont bd) alpontjában és 73/A. § (5) bekezdés a) pont af) pontjában a "
     "„megszerzését vagy”\n"
     "szövegrész.\n",
     "Atv. 73/A. § (2) bekezdés d) pontjában, 73/A. § (3) bekezdés b) pont bd) alpontjában, 73/A. "
     "§\n"
     "(4) bekezdés b) pont bd) alpontjában és 73/A. § (5) bekezdés a) pont",
     AC_EV_CITED, "TV/2010/1 § 73/A (4) b) bd)", "", AM_REPEAL_TEXT, VF_CONFIRMED, VD_UNIT},
    /* 2015-043 R/2015/KORM/70 § 140 (2) b) (issue bytes 443267–443546): "11. §-a és az azt megelőző
       alcím megjelölése": a noun without a label is no designation */
    {"R/2015/KORM/70",
     "b) 11. §-a és az azt megelőző alcím megjelölése.\n"
     "141. Az igazságügyi szakértői névjegyzékbe való felvételi eljárás során szükséges "
     "szakhatósági\n"
     "állásfoglalás kiadásának eljárási szabályairól szóló 208/2009. (IX. 29.) Korm. rendelet "
     "módosítása\n",
     "11. §-a", AC_EV_CITED, "R/2009/KORM/194 § 11", "", AM_REPEAL, VF_CONFIRMED, VD_UNIT},
    /* 2019-109 R/2019/KORM/152 § 21 (issue bytes 44845–45302): a title's words ("… vásárlásához
       kapcsolódó …") govern no designation */
    {"R/2019/KORM/152",
     "21. §		\n"
     "Nem lép hatályba az egyes otthonteremtési tárgyú kormányrendeletek módosításáról szóló "
     "46/2019. (III. 12.)\n"
     "Korm. rendelet 1. §-ában az új lakások építéséhez, vásárlásához kapcsolódó lakáscélú "
     "támogatásról szóló\n"
     "16/2016. (II. 10.) Korm. rendelet 3. § (1) bekezdés 9. pont a) alpontját módosító "
     "rendelkezésében az „a meglévő\n"
     "épület vagy épületrész átalakításának kivételével” szövegrész.\n",
     "46/2019. (III. 12.)\n"
     "Korm. rendelet 1. §-ában",
     AC_EV_CITED, "R/2019/KORM/46 § 1", "", AM_CANCEL_COMMENCEMENT, VF_CONFIRMED, VD_UNIT},
    /* 2012-080 TV/2012/86 § 15 (1) (issue bytes 10684–11041): Mth. 15. § (1): a collective
       agreement loses effect; Mt. 276. § (2)–(3) is its criterion */
    {"TV/2012/86",
     "(1) A kollektív szerződés – ha a kollektív szerződést kötő szakszervezet vagy a "
     "szakszervezeti szövetség az Mt. 276. §\n"
     "(2)–(3) bekezdése alapján nem jogosult kollektív szerződés kötésére – 2013. január 1. napján "
     "hatályát veszti.\n"
     "A szerződéskötési jogosultság tekintetében a 2012. január 1-jei taglétszám az irányadó.\n",
     "Mt. 276. §\n"
     "(2)–(3) bekezdése",
     AC_EV_CITED, "TV/2012/1 § 276 (2)", "", AM_REPEAL, VF_CONTRADICTED, VD_CRITERION},
    /* 2012-080 TV/2012/86 § 15 (1) (issue bytes 10684–11041): Mth. 15. § (1), the range's second
       paragraph */
    {"TV/2012/86",
     "(1) A kollektív szerződés – ha a kollektív szerződést kötő szakszervezet vagy a "
     "szakszervezeti szövetség az Mt. 276. §\n"
     "(2)–(3) bekezdése alapján nem jogosult kollektív szerződés kötésére – 2013. január 1. napján "
     "hatályát veszti.\n"
     "A szerződéskötési jogosultság tekintetében a 2012. január 1-jei taglétszám az irányadó.\n",
     "Mt. 276. §\n"
     "(2)–(3) bekezdése",
     AC_EV_CITED, "TV/2012/1 § 276 (3)", "", AM_REPEAL, VF_CONTRADICTED, VD_CRITERION},
    /* 2019-119 TV/2019/61 § 2 (issue bytes 3771–3916): declarations made under three provisions
       lose effect: coordinated criteria */
    {"TV/2019/61",
     "2. §		\n"
     "Az Átmtv. 2. § (1) bekezdése, 6. § (1) bekezdése, valamint 7. § (1) bekezdése alapján "
     "megtett nyilatkozatok\n"
     "hatályukat vesztik.\n",
     "Átmtv. 2. § (1) bekezdése, 6. § (1) bekezdése, valamint 7. § (1) bekezdése", AC_EV_CITED,
     "TV/2018/131 § 2 (1)", "", AM_REPEAL, VF_CONTRADICTED, VD_CRITERION},
    /* 2020-263 R/2020/KORM/530 § 6 (issue bytes 102007–102125): "… bekezdése szerinti kollektív
       szerződések … hatályukat vesztik" */
    {"R/2020/KORM/530",
     "6. §		\n"
     "Az Eszjtv. 19. § (17) bekezdése szerinti kollektív szerződések 2021. január 1-jén hatályukat "
     "vesztik.\n",
     "Eszjtv. 19. § (17) bekezdése", AC_EV_CITED, "TV/2020/100 § 19 (17)", "", AM_REPEAL,
     VF_CONTRADICTED, VD_CRITERION},
    /* 2024-069 R/2024/KORM/137 § 32 (10) (issue bytes 143315–143564): "A Hjt. 44/A. §-a alapján
       megkötött … megállapodás hatályát veszti" */
    {"R/2024/KORM/137",
     "(10) A Hjt. 44/A. §-a alapján megkötött, a szolgálati viszony fenntartására vonatkozó "
     "megállapodás hatályát veszti,\n"
     "a megállapodásból adódóan jogok és kötelezettségek e rendelet hatálybalépését követően nem "
     "származhatnak.\n",
     "Hjt. 44/A. §-a", AC_EV_CITED, "TV/2012/205 § 44/A", "", AM_REPEAL, VF_CONTRADICTED,
     VD_CRITERION},
    /* 2016-060 R/2016/NGM/12 § 10 (1) (issue bytes 307835–308052): "2. §-a alapján megadottnak
       tekintett engedélyek … hatályukat vesztik" */
    {"R/2016/NGM/12",
     "(1) A vámmentes vámkezelésre jogosultak köréről szóló 18/2011. (IV. 19.) NGM rendelet 2. §-a "
     "alapján megadottnak\n"
     "tekintett engedélyek e rendelet hatálybalépését követő 181. napon hatályukat vesztik.\n",
     "18/2011. (IV. 19.) NGM rendelet 2. §-a", AC_EV_CITED, "R/2011/NGM/18 § 2", "", AM_REPEAL,
     VF_CONTRADICTED, VD_CRITERION},
    /* 2026-135 TV/2026/51 § 18 (1) (issue bytes 47053–47373): "6. §-a alapján tett … nyilatkozatok
       … hatályukat vesztik" */
    {"TV/2026/51",
     "(1) Az elmúlt rendszer titkosszolgálati tevékenységének feltárásáról és az Állambiztonsági "
     "Szolgálatok Történeti\n"
     "Levéltára létrehozásáról szóló 2003. évi III. törvény 6. §-a alapján tett, az adatok "
     "kutathatóságára vonatkozó tiltó\n"
     "nyilatkozatok 2026. október 20-án hatályukat vesztik.\n",
     "2003. évi III. törvény 6. §-a", AC_EV_CITED, "TV/2003/3 § 6", "", AM_REPEAL, VF_CONTRADICTED,
     VD_CRITERION},
    /* 2023-123 R/2023/MK/22 § 11 (2) (issue bytes 607970–608494): "6. §-a és … 2. § (7) bekezdése
       alapján kiállított igazolványok": coordinated across an instrument title */
    {"R/2023/MK/22",
     "(2) Az Információs Hivatal járműveinek üzemben tartásával és használatával kapcsolatos egyes "
     "szabályokról szóló\n"
     "131/2013. (V. 2.) Korm. rendelet 6. §-a és a belügyminiszter irányítása alá tartozó "
     "rendvédelmi szervek által üzemben\n"
     "tartott szolgálati járművekre, azok forgalomba helyezésére, időszakos vizsgálatára vonatkozó "
     "különös szabályokról\n"
     "szóló 58/2015. (X. 27.) BM rendelet 2. § (7) bekezdése alapján kiállított igazolványok 2024. "
     "január 1. napján\n"
     "hatályukat vesztik.\n",
     "131/2013. (V. 2.) Korm. rendelet 6. §-a", AC_EV_CITED, "R/2013/KORM/131 § 6", "", AM_REPEAL,
     VF_CONTRADICTED, VD_CRITERION},
    /* 2014-077 R/2014/MNB/18 § 14 (4) (issue bytes 44632–44761): "a Kbftv. 122. § (2) bekezdésével
       egyidejűleg hatályát veszti": a time */
    {"R/2014/MNB/18",
     "(4) A 8. § (1) bekezdés i) pontja és az 50. melléklet a Kbftv. 122. § (2) bekezdésével "
     "egyidejűleg hatályát veszti.\n"
     "		 ",
     "Kbftv. 122. § (2) bekezdésével", AC_EV_CITED, "TV/2014/16 § 122 (2)", "", AM_REPEAL,
     VF_CONTRADICTED, VD_CRITERION},
    /* 2023-090 R/2023/KORM/245 § 3 (9) (issue bytes 514789–515560): "… bekezdésében foglaltaktól
       eltérően": applicability */
    {"R/2023/KORM/245",
     "(9) A Fémtv. 3. § (7b) bekezdésében foglaltaktól eltérően, a fémkereskedelmi hatóság a (7) "
     "és (8) bekezdésben\n"
     "foglaltaknak megfelelő bejelentés alapján a visszaigazolást megadja, ha nem merül fel adat a "
     "(4) bekezdésben\n"
     "meghatározott fémkereskedelmi engedélyköteles anyag jogellenes származására. A "
     "visszaigazolás kizárólag\n"
     "egyszer, a visszaigazolás kiállításától számított 45 napon belül használható fel. A 45 nap "
     "elteltével a visszaigazolás\n"
     "hatályát veszti. A visszaigazolás felhasználása során nem értékesített vagy át nem adott, "
     "visszaigazolással érintett\n"
     "fémkereskedelmi engedélyköteles anyag későbbi értékesítéséhez vagy átadásához újabb, a (7) "
     "bekezdés szerinti\n"
     "előzetes bejelentést kell tenni.\n",
     "Fémtv. 3. § (7b) bekezdésében", AC_EV_CITED, "TV/2013/140 § 3 (7b)", "", AM_REPEAL,
     VF_CONTRADICTED, VD_CRITERION},
    /* 2016-130 R/2016/KORM/257 § 17 (issue bytes 23906–24237): a contract "nem lép hatályba"; "… e)
       pontjára tekintettel" */
    {"R/2016/KORM/257",
     "17. §		\n"
     "Ha a szerződés a csatlakozási határidőig a helyi önkormányzat mulasztása miatt nem lép "
     "hatályba, a Kincstár\n"
     "a mulasztásról a törvényességi felügyeleti eljárás lefolytatása érdekében – az Mötv. 132. § "
     "(1) bekezdés e) pontjára\n"
     "tekintettel – értesíti a fővárosi és megyei kormányhivatalt.\n",
     "Mötv. 132. § (1) bekezdés e) pontjára", AC_EV_CITED, "TV/2011/189 § 132 (1) e)", "",
     AM_CANCEL_COMMENCEMENT, VF_CONTRADICTED, VD_CRITERION},
    /* 2012-182 R/2012/VM/150 § 29 a) (issue bytes 934903–935471): transitional applicability: "…
       rendelkezéseit 2013. június 30-ig alkalmazni kell" */
    {"R/2012/VM/150",
     "a) a zöldség-gyümölcs termeli csoportok és termelői szervezetek nemzeti szabályozásáról "
     "szóló 67/2009. (VI. 9.)\n"
     "FVM rendelet azzal, hogy e rendelet hatálybalépésekor már elismert termelői szervezet, "
     "termelői szervezet\n"
     "társulása vagy zöldség-gyümölcs termelői csoport vonatkozásában a zöldség-gyümölcs termeli "
     "csoportok és\n"
     "termelői szervezetek nemzeti szabályozásáról szóló 67/2009. (VI. 9.) FVM rendelet 4–6. "
     "§-ának, 7. § (1) és\n"
     "(3) bekezdésének, valamint 9. §-ának rendelkezéseit 2013. június 30-ig alkalmazni kell;\n",
     "67/2009. (VI. 9.) FVM rendelet 4–6. §-ának, 7. § (1) és\n"
     "(3) bekezdésének, valamint 9. §-ának",
     AC_EV_CITED, "R/2009/FVM/67 § 7 (1)", "", AM_REPEAL, VF_CONTRADICTED, VD_CRITERION},
    /* 2024-117 R/2024/KKM/15 § 1 (issue bytes 91471–91706): a decree repealed by its title, which
       cites "5. § (7) bekezdése szerinti országok" */
    {"R/2024/KKM/15",
     "1. §		\n"
     "Hatályát veszti a veszélyhelyzet megszűnésével összefüggő szabályozási kérdésekről szóló "
     "2022. évi V. törvény\n"
     "5. § (7) bekezdése szerinti országok megjelöléséről szóló 9/2022. (VI. 7.) KKM rendelet.\n",
     "2022. évi V. törvény\n"
     "5. § (7) bekezdése",
     AC_EV_CITED, "TV/2022/5 § 5 (7)", "", AM_REPEAL, VF_CONTRADICTED, VD_CRITERION},
    /* 2020-282 TV/2020/150 § 23 1. (issue bytes 374475–374511): a locator: "10/A. §-át megelőző
       alcíme" */
    {"TV/2020/150", "1. 10/A. §-át megelőző alcíme,\n", "10/A. §-át", AC_EV_CITED,
     "TV/2013/240 § 10/A", "", AM_REPEAL, VF_CONTRADICTED, VD_CRITERION},
    /* 2022-122 R/2022/KORM/260 § 7 (2) (issue bytes 12647–13205): "a 6. § szerinti rendeletben dönt
       …": the decree itself loses effect */
    {"R/2022/KORM/260",
     "(2) A miniszter az (1) bekezdésben meghatározott eseten kívül a 6. § szerinti rendeletben "
     "dönt a teljes különleges\n"
     "földgázkészlet értékesítéséről és annak feltételeiről, amennyiben a szomszédos országban "
     "fennálló fegyveres\n"
     "konfliktus, illetve humanitárius katasztrófa magyarországi következményeinek elhárításáról "
     "szóló 2022. évi\n"
     "VI. törvény hatályvesztésére tekintettel e rendelet is hatályát veszti, azzal, hogy az "
     "igénybevételre jogosult a Get.\n"
     "szerinti egyetemes szolgáltatót ellátó földgázkereskedő.\n",
     "6. §", AC_EV_CONTEXT, "TV/2022/6 § 6", "", AM_REPEAL, VF_CONTRADICTED, VD_CRITERION},
    /* 2011-155 H/2011/AB/165 5. (issue bytes 344780–346800): a court: the ground of the decision
       ("az Alkotmány 61. § (2) bekezdésére tekintettel") */
    {"H/2011/AB/165",
     "5. Az Alkotmánybíróság megállapítja, hogy a médiaszolgáltatásokról és a tömegkommunikációról "
     "szóló 2010. évi\n"
     "CLXXXV. törvény 175. §-a az Alkotmány 61. § (2) bekezdésére tekintettel alkotmányellenes, "
     "ezért azt megsemmisíti.\n"
     "A megsemmisített rendelkezés e határozat közzétételét követő napon veszti hatályát.\n"
     "6. Az Alkotmánybíróság megállapítja, hogy a médiaszolgáltatásokról és a tömegkommunikációról "
     "szóló 2010. évi\n"
     "CLXXXV. törvény Negyedik Rész III. Fejezetének 139–143. §-a az Alkotmány 61. § (2) bekezdése "
     "alapján\n"
     "alkotmányellenes, ezért azokat 2012. május 31. napjával megsemmisíti.\n"
     "7. Az Alkotmánybíróság a médiaszolgáltatásokról és a tömegkommunikációról szóló 2010. évi "
     "CLXXXV. törvény\n"
     "155. §-ának az Alkotmány 59. § (1) bekezdése szerinti alkotmányellenességének "
     "megállapítására irányuló indítványt\n"
     "elutasítja.\n"
     "8. Az Alkotmánybíróság a médiaszolgáltatásokról és a tömegkommunikációról szóló 2010. évi "
     "CLXXXV. törvény\n"
     "egészének, valamint a 204. § (1) bekezdésének az Alkotmány 2. § (1) bekezdése szerinti "
     "alkotmányellenességének\n"
     "megállapítására irányuló indítványokat elutasítja.\n"
     "9. Az Alkotmánybíróság a sajtószabadságról és a médiatartalmak alapvető szabályairól szóló "
     "2010. évi CIV. törvény 5. §\n"
     "(1) bekezdésének, valamint a médiaszolgáltatásokról és a tömegkommunikációról szóló 2010. "
     "évi CLXXXV. törvény\n"
     "41. § (4) bekezdésének és 46. §-ának az Alkotmány 61. § (2) bekezdése szerinti "
     "alkotmányellenességének\n"
     "megállapítására irányuló indítványokat elutasítja.\n"
     "10. Az Alkotmánybíróság a sajtószabadságról és a médiatartalmak alapvető szabályairól szóló "
     "2010. évi CIV. törvény 6. §\n"
     "(1) és (3) bekezdése alkotmányellenességének megállapítására irányuló indítványokat és "
     "alkotmányjogi panaszt\n"
     "elutasítja.\n"
     "Az Alkotmánybíróság határozatát a Magyar Közlönyben közzéteszi.\n",
     "61. § (2) bekezdésére", AC_EV_CITED, "TV/2010/185 § 61 (2)", "", AM_ANNUL, VF_CONTRADICTED,
     VD_CRITERION},
};

static void test_phase0b(void) {
    for (size_t k = 0; k < sizeof subj_cases / sizeof subj_cases[0]; k++) {
        const subj_case *s = &subj_cases[k];
        uint8_t subject = 255;
        uint8_t st = subj_check(s->key, s->text, s->ev, s->kind, s->from, s->to, s->op, &subject);
        if (st != s->status || subject != s->subject) {
            fprintf(stderr, "phase0b case %zu (%s, %s): status %u subject %u\n", k, s->key, s->from,
                    st, subject);
            failures++;
        }
    }
    uint8_t su;
    /* Mth. 15. § (2) (2012-080): no destructive verb, so the parser proposes no record; were
     * one proposed, the paragraph would be a criterion ("bekezdése alapján") */
    const char *mth2 = "(2) Az (1) bekezdést több szakszervezet által kötött kollektív szerződés "
                       "esetén akkor kell alkalmazni, ha az Mt. 276. §\n(2) bekezdése alapján "
                       "egyik szakszervezet sem jogosult kollektív szerződés kötésére.\n";
    CHECK(subj_check("TV/2012/86", mth2, "Mt. 276. \xC2\xA7\n(2) bekezdése", AC_EV_CITED,
                     "TV/2012/1 \xC2\xA7 276 (2)", "", AM_REPEAL, &su) == VF_CONTRADICTED &&
          su == VD_CRITERION);
    /* a genuine repeal with transitional language, quoted as new wording in 2011-157 (bytes
     * 377997–): Kbt. 181. § (1) as enacted by the Mth.-era amendment */
    const char *kbt =
        "181. \xC2\xA7 (1) A közbeszerzésekrõl szóló 2003. évi CXXIX. törvény 2012. január 1-jén "
        "hatályát veszti, rendelkezéseit a 2012.\njanuár 1. napját megelõzõen megkezdett "
        "beszerzésekre, közbeszerzési eljárások alapján megkötött szerzõdésekre,\ntervpályázati "
        "eljárásokra és az azokkal kapcsolatban kérelmezett, kezdeményezett vagy hivatalból "
        "indított jogorvoslati\neljárásokra és elõzetes vitarendezési eljárásokra alkalmazni "
        "kell.\n";
    CHECK(subj_check("TV/2011/108", kbt, "2003. évi CXXIX. törvény", AC_EV_INSTRUMENT,
                     "TV/2003/129", "", AM_REPEAL, &su) == VF_CONFIRMED &&
          su == VD_UNIT);
    /* a unit repeal read from a list item whose words are the list's quotation (2014-161,
     * R/2014/KORM/292 § 38 (3) 4.: "4. 82. § (2) bekezdésében és 5. … a „szakigazgatási”
     * szövegrész"): the unit is not established as the subject */
    const char *item = "4. 82. \xC2\xA7 (2) bekezdésében és\n";
    CHECK(subj_check("R/2014/KORM/292", item, "82. \xC2\xA7 (2) bekezdésében", AC_EV_CITED,
                     "R/2013/KORM/58 \xC2\xA7 82 (2)", "", AM_REPEAL, &su) == VF_UNREAD &&
          su == VD_UNREAD);
    /* a court's ground among the annulled units (2011-155, H/2011/AB/165 5., issue bytes
     * 344780–): every target is read, the second is the criterion */
    const char *ab5 = "5. Az Alkotmánybíróság megállapítja, hogy a médiaszolgáltatásokról és a "
                      "tömegkommunikációról szóló 2010. évi\nCLXXXV. törvény 175. \xC2\xA7-a az "
                      "Alkotmány 61. \xC2\xA7 (2) bekezdésére tekintettel alkotmányellenes, ezért "
                      "azt megsemmisíti.\n";
    CHECK(subj_check2("H/2011/AB/165", ab5, NULL, "2010. évi\nCLXXXV. törvény 175. \xC2\xA7-a",
                      "TV/2010/185 \xC2\xA7 175", "61. \xC2\xA7 (2) bekezdésére",
                      "TV/2010/185 \xC2\xA7 61 (2)", AM_ANNUL, &su) == VF_CONTRADICTED &&
          su == VD_CRITERION);
    CHECK(subj_check2("H/2011/AB/165", ab5, NULL, "2010. évi\nCLXXXV. törvény 175. \xC2\xA7-a",
                      "TV/2010/185 \xC2\xA7 175", NULL, NULL, AM_ANNUL, &su) == VF_CONFIRMED &&
          su == VD_UNIT);
    /* an oblique case alone (H/2011/AB/165 1., issue bytes 342425–): "a 14. § (1) bekezdésére,
     * a 15. §-ára, …" is the ground, never the object */
    const char *ab1 =
        "1. Az Alkotmánybíróság megállapítja, hogy a sajtószabadságról és a médiatartalmak "
        "alapvető szabályairól szóló 2010. évi\nCIV. törvény 2. \xC2\xA7 (1) bekezdésének „és "
        "kiadott sajtótermékre” fordulata – a 14. \xC2\xA7 (1) bekezdésére, a 15. \xC2\xA7-ára, "
        "a 16. \xC2\xA7\nmásodik fordulatára, valamint a 18. \xC2\xA7-ára tekintettel – az "
        "Alkotmány 61. \xC2\xA7 (2) bekezdése alapján alkotmányellenes,\nezért azt 2012. május "
        "31. napjával megsemmisíti.\n";
    CHECK(subj_check2("H/2011/AB/165", ab1, NULL, "14. \xC2\xA7 (1) bekezdésére",
                      "TV/2010/104 \xC2\xA7 14 (1)", NULL, NULL, AM_ANNUL,
                      &su) == VF_CONTRADICTED &&
          su == VD_CRITERION);
    CHECK(subj_check2("H/2011/AB/165", ab1, NULL,
                      "2010. évi\nCIV. törvény 2. \xC2\xA7 (1) bekezdésének",
                      "TV/2010/104 \xC2\xA7 2 (1)", NULL, NULL, AM_ANNUL, &su) == VF_CONFIRMED &&
          su == VD_UNIT);
    /* an unknown continuation: the whole section recorded where its point r), established by
     * another decree, is repealed (2021-085, R/2021/BM/12 § 4, issue bytes 7998–) */
    const char *bm =
        "4. \xC2\xA7\t\t\nHatályát veszti az R1. 2. \xC2\xA7-ának az egyes szervezetek "
        "működéséhez szükséges informatikai támogatás, valamint\negyéb szakrendszerek "
        "tekintetében üzemeltetési és fejlesztési szolgáltatások központi szolgáltató általi "
        "nyújtása\nérdekében a központosított informatikai és elektronikus hírközlési "
        "szolgáltatásokat egyedi szolgáltatási\nmegállapodás útján igénybe vevő szervezetekről, "
        "valamint a központi szolgáltató által üzemeltetett vagy fejlesztett\ninformatikai "
        "rendszerekről szóló 7/2013. (II. 26.) NFM rendelet módosításáról szóló 4/2020. (III. 3.) "
        "BM rendelet 1. \xC2\xA7\n(2) bekezdésével megállapított r) pontja.\n";
    CHECK(subj_check2("R/2021/BM/12", bm, NULL, "R1. 2. \xC2\xA7-ának", "R/2013/NFM/7 \xC2\xA7 2",
                      NULL, NULL, AM_REPEAL, &su) == VF_UNREAD &&
          su == VD_UNREAD);
    /* … and the same for a cancelled commencement (2011-163, TV/2011/193 § 184) */
    const char *szja = "184. \xC2\xA7 Nem lép hatályba az Szja tv. 84/T. \xC2\xA7-ának az egyes "
                       "adótörvények és az azzal összefüggő egyéb törvények\nmódosításáról szóló "
                       "2011. évi CLVI. törvénnyel megállapított (5) és (7) bekezdése.\n";
    CHECK(subj_check2("TV/2011/193", szja, NULL, "Szja tv. 84/T. \xC2\xA7-ának",
                      "TV/1995/117 \xC2\xA7 84/T", NULL, NULL, AM_CANCEL_COMMENCEMENT,
                      &su) == VF_UNREAD &&
          su == VD_UNREAD);
    /* a boundary: the designation outside the carrier's own words is not established (the Mth.
     * text, the carrier set to its second sentence) */
    const char *mth1 =
        "(1) A kollektív szerződés – ha a kollektív szerződést kötő szakszervezet vagy "
        "a szakszervezeti szövetség az Mt. 276. \xC2\xA7\n(2)–(3) bekezdése alapján "
        "nem jogosult kollektív szerződés kötésére – 2013. január 1. napján hatályát "
        "veszti.\nA szerződéskötési jogosultság tekintetében a 2012. január 1-jei "
        "taglétszám az irányadó.\n";
    CHECK(subj_check2("TV/2012/86", mth1, "A szerződéskötési",
                      "Mt. 276. \xC2\xA7\n(2)–(3) bekezdése", "TV/2012/1 \xC2\xA7 276 (2)", NULL,
                      NULL, AM_REPEAL, &su) == VF_UNREAD &&
          su == VD_UNREAD);
    /* the same words as a non-destructive operation are not read for a subject */
    CHECK(subj_check("TV/2012/86", mth2, "Mt. 276. \xC2\xA7\n(2) bekezdése", AC_EV_CITED,
                     "TV/2012/1 \xC2\xA7 276 (2)", "", AM_REPLACE_TEXT, &su) == VF_CONFIRMED &&
          su == VD_UNIT);

    /* the decision (formal/destructive): a criterion contradicts, an unestablished subject
     * leaves the operation unread, for each destructive operation and no other */
    vf_op_facts f;
    memset(&f, 0, sizeof f);
    const uint8_t ops[] = {AM_REPEAL, AM_REPEAL_TEXT, AM_CANCEL_COMMENCEMENT, AM_ANNUL};
    for (size_t k = 0; k < sizeof ops; k++) {
        f.op = ops[k];
        f.court = true;
        f.pairing = VP_OWN;
        f.subject = VD_UNIT;
        CHECK(cik_vf_op_decide(&f) == VF_CONFIRMED);
        f.subject = VD_CRITERION;
        CHECK(cik_vf_op_decide(&f) == VF_CONTRADICTED);
        f.subject = VD_UNREAD;
        CHECK(cik_vf_op_decide(&f) == VF_UNREAD);
    }
    f.op = AM_INSERT;
    f.subject = VD_CRITERION;
    f.verb_insert = true;
    CHECK(cik_vf_op_decide(&f) == VF_CONFIRMED);
}

int main(void) {
    test_phase0b();
    test_step4();
    test_c2();
    test_chain();
    test_c1();
    test_c5();
    test_s();
    if (failures) {
        fprintf(stderr, "test_verify: %d failures\n", failures);
        return 1;
    }
    puts("test_verify: ok");
    return 0;
}
