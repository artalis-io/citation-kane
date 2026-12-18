/*
 * Tests of the experimental reconstruction engine (src/apply): the structural splitter and
 * its accounting, every refusal code, atomicity, uncertainty and its resolution, unresolved
 * times, pre-commencement, ranges and target lists, scopes, the context check, same-date
 * conflicts, and allocation failure. Every text is invented.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/apply/apply.h"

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

static cik_alloc A;

static ap_addr AD(const char *s) {
    ap_addr a;
    if (!cik_ap_addr_parse(s, strlen(s), &a)) {
        fprintf(stderr, "bad test address %s\n", s);
        exit(1);
    }
    return a;
}

/* ---- addresses --------------------------------------------------------------------------- */

static void test_addresses(void) {
    static const char *const ok[] = {"§ 9",         "§ 9 (2)",  "§ 9 (2) a)", "§ 9 (2) a) aa)",
                                     "§ 44/A (1)",  "§ 299 e)", "§ 9 3.",     "alcím:87",
                                     "fejezet:XII", "rész:2"};
    for (size_t i = 0; i < sizeof ok / sizeof ok[0]; i++) {
        ap_addr a;
        char buf[64];
        EXPECT(cik_ap_addr_parse(ok[i], strlen(ok[i]), &a), "parse %s", ok[i]);
        EXPECT(cik_ap_addr_format(&a, buf, sizeof buf) && !strcmp(buf, ok[i]), "format %s: %s",
               ok[i], buf);
    }
    ap_addr a;
    EXPECT(cik_ap_addr_parse("alcim:87", 8, &a) && a.s[0].kind == AP_K_SUBTITLE, "alcim");
    static const char *const bad[] = {"9", "§", "(2)", "§ 9 alcím:3", "§ 9 a) aa) aaa)"};
    for (size_t i = 0; i < sizeof bad / sizeof bad[0]; i++)
        EXPECT(!cik_ap_addr_parse(bad[i], strlen(bad[i]), &a), "parsed %s", bad[i]);
    EXPECT(cik_ap_addr_parse("", 0, &a) && a.n == 0, "the act");
    EXPECT(cik_ap_label_cmp("9", "10") < 0 && cik_ap_label_cmp("2", "2a") < 0 &&
               cik_ap_label_cmp("2a", "3") < 0 && cik_ap_label_cmp("44", "44/A") < 0 &&
               cik_ap_label_cmp("44/A", "45") < 0 && cik_ap_label_cmp("b", "a") > 0,
           "label order");
    ap_addr p = AD("§ 9"), q = AD("§ 92 (1)"), r = AD("§ 9 (1)");
    EXPECT(!cik_ap_prefix(&p, &q) && cik_ap_prefix(&p, &r), "prefix by steps, not bytes");
}

/* ---- the splitter ------------------------------------------------------------------------ */

static ap_split split(uint8_t kind, const char *t) {
    ap_split s;
    if (cik_ap_split(&A, kind, t, strlen(t), &s) != CIK_OK) {
        fprintf(stderr, "split failed: %s\n", cik_last_error());
        exit(1);
    }
    return s;
}

static const ap_piece *piece(const ap_split *s, uint8_t kind, const char *label) {
    for (size_t i = 0; i < s->n; i++)
        if (s->p[i].kind == kind && !strcmp(s->p[i].label, label))
            return &s->p[i];
    return NULL;
}

static bool span_is(const char *t, ap_span sp, const char *want) {
    return sp.e - sp.b == strlen(want) && !memcmp(t + sp.b, want, sp.e - sp.b);
}

static void test_split(void) {
    /* a section in lines: paragraphs, points, a reference that is not a unit */
    const char *t = "3. § (1) A tag köteles.\n(2) A tag\na) írásban,\nb) a 2. § (1) bekezdés\n"
                    "a) pontja szerint\nválaszol.\n";
    ap_split s = split(AP_K_SECTION, t);
    EXPECT(s.status == AP_SPLIT_OK, "section: %s", s.why);
    EXPECT(s.n == 5, "section: %zu pieces", s.n);
    const ap_piece *p2 = piece(&s, AP_K_PARAGRAPH, "2"), *pb = piece(&s, AP_K_POINT, "b");
    EXPECT(p2 && span_is(t, p2->text, "(2) A tag\n"), "own text of (2)");
    EXPECT(pb && span_is(t, pb->text, "b) a 2. § (1) bekezdés\na) pontja szerint\nválaszol.\n"),
           "a reference is not a point");
    EXPECT(p2 && p2->possible_close, "closing words possible after b)");
    EXPECT(span_is(t, s.p[0].text, "3. § "), "the section's own text");
    size_t bad;
    EXPECT(cik_ap_split_accounts(&s, strlen(t), &bad), "accounting");
    /* an overlap and a gap fail the accounting */
    ap_span keep = s.p[1].text;
    s.p[1].text.e += 2;
    EXPECT(!cik_ap_split_accounts(&s, strlen(t), &bad), "an overlap passes");
    s.p[1].text = keep;
    s.p[1].text.e -= 2;
    EXPECT(!cik_ap_split_accounts(&s, strlen(t), &bad) && bad == keep.e - 2, "a gap passes");
    s.p[1].text = keep;
    cik_ap_split_free(&A, &s);

    /* a single-line payload */
    t = "(2) A tag a) írásban, b) szóban, c) a) és b) pontban írt módon felel.";
    s = split(AP_K_PARAGRAPH, t);
    EXPECT(s.status == AP_SPLIT_OK && s.n == 4, "payload: %d %zu", s.status, s.n);
    EXPECT(piece(&s, AP_K_POINT, "c") &&
               span_is(t, piece(&s, AP_K_POINT, "c")->text, "c) a) és b) pontban írt módon felel."),
           "references in a payload");
    cik_ap_split_free(&A, &s);

    /* subpoints, digraph letters */
    t = "(1) A\na) b\nb) c\nc) d\ncs) e\ncsa) f\ncsb) g\nd) h\n";
    s = split(AP_K_PARAGRAPH, t);
    EXPECT(s.status == AP_SPLIT_OK && piece(&s, AP_K_POINT, "cs") &&
               piece(&s, AP_K_SUBPOINT, "csb") && piece(&s, AP_K_POINT, "d"),
           "digraphs and subpoints: %s", s.why);
    cik_ap_split_free(&A, &s);

    /* in lines, a unit starts a line */
    t = "6. § (1) A tag a) írásban, b) szóban felel.\n(2) B\n";
    s = split(AP_K_SECTION, t);
    EXPECT(s.status == AP_SPLIT_OK && s.n == 3, "mid-line labels: %d %zu", s.status, s.n);
    cik_ap_split_free(&A, &s);
    /* out of sequence inside a unit: refused, not guessed */
    t = "(1) A\na) b\ne) d\nb) e\n";
    s = split(AP_K_PARAGRAPH, t);
    EXPECT(s.status == AP_SPLIT_AMBIGUOUS, "out of sequence: %d", s.status);
    cik_ap_split_free(&A, &s);
    t = "4. § (1) A\n(2) B\n(2) C\n";
    s = split(AP_K_SECTION, t);
    EXPECT(s.status == AP_SPLIT_AMBIGUOUS, "a label twice: %d", s.status);
    cik_ap_split_free(&A, &s);
    /* no label */
    s = split(AP_K_PARAGRAPH, "A tag felel.");
    EXPECT(s.status == AP_SPLIT_NO_LABEL, "no label: %d", s.status);
    cik_ap_split_free(&A, &s);
    /* quoted text is not split */
    t = "5. § (1) A Ptv. 2. §-a helyébe a következő rendelkezés lép:\n„2. § (1) X\n(2) Y”\n(2) Z\n";
    s = split(AP_K_SECTION, t);
    EXPECT(s.status == AP_SPLIT_OK && s.n == 3, "quotes: %d %zu", s.status, s.n);
    cik_ap_split_free(&A, &s);

    /* a whole act: front matter, a footnote marker, chapter, subtitles, sections, signature */
    t = "2099. évi IX. törvény\na próbáról*\nAz Országgyűlés a következő törvényt alkotja:\n"
        "I. FEJEZET\nÁLTALÁNOS RENDELKEZÉSEK\n1. A cél\n1. § A cél a próba.\n"
        "2. Fogalmak és\nértelmezés\n2. § (1) Próba a tett.\n(2) Tett a próba.\n"
        "3. § Ez a törvény 2099. július 1-jén lép hatályba.\nNagy Anna s. k.,\nelnök\n";
    s = split(AP_K_ROOT, t);
    EXPECT(s.status == AP_SPLIT_OK, "act: %s at %zu", s.why, s.at);
    EXPECT(cik_ap_split_accounts(&s, strlen(t), &bad), "act accounting at %zu", bad);
    const ap_piece *a2 = piece(&s, AP_K_SUBTITLE, "2"), *ch = piece(&s, AP_K_CHAPTER, "I");
    EXPECT(a2 && a2->has_title && span_is(t, a2->title, "Fogalmak és\nértelmezés\n"),
           "a two-line subtitle");
    EXPECT(ch && span_is(t, ch->title, "ÁLTALÁNOS RENDELKEZÉSEK\n"), "the chapter's title");
    bool marker = false, sig = false;
    for (size_t i = 0; i < s.nnamed; i++) {
        marker |= !strcmp(s.named[i].name, "footnote_marker") && span_is(t, s.named[i].span, "*");
        sig |= !strcmp(s.named[i].name, "signature") &&
               span_is(t, s.named[i].span, "Nagy Anna s. k.,\nelnök\n");
    }
    EXPECT(marker && sig, "named matter");
    EXPECT(piece(&s, AP_K_PARAGRAPH, "2") && piece(&s, AP_K_SECTION, "3"), "sections");
    cik_ap_split_free(&A, &s);

    /* a numbered point list running into the subtitle's number: ambiguous */
    t = "1. Cím\n1. § A tag\n1. írásban,\n2. Szóban\n2. § B\n";
    s = split(AP_K_ROOT, t);
    EXPECT(s.status == AP_SPLIT_AMBIGUOUS, "subtitle or point: %d", s.status);
    cik_ap_split_free(&A, &s);

    char lab[AP_LABEL_MAX];
    size_t used;
    EXPECT(cik_ap_leading_label(AP_K_SECTION, "44/A. § X", 10, lab, &used) && !strcmp(lab, "44/A"),
           "section label");
    EXPECT(cik_ap_leading_label(AP_K_PARAGRAPH, "(2a) X", 6, lab, &used) && !strcmp(lab, "2a"),
           "paragraph label");
    EXPECT(!cik_ap_leading_label(AP_K_SECTION, "5. §-a", 7, lab, &used), "an inflected section");
}

/* ---- the engine -------------------------------------------------------------------------- */

/* The base: an awaiting act (commenced on ACT by the runs below) with
 *   alcím:1 "Alapok"; 1. § (1) two sentences; (2) opening words, points a) b), closing words;
 *   2. §; (with two_subtitles: alcím:2 "Végek";) 3. § */
static bool two_subtitles;

static void base(ap_state *st) {
    cik_ap_state_init(&A, st);

    struct {
        const char *a, *t, *c, *ti;
    } u[] = {{"", "", "", NULL},
             {"alcím:1", "1. ", "", "Alapok\n"},
             {"§ 1", "1. § ", "", NULL},
             {"§ 1 (1)", "(1) Az első szabály szövege. Ez a második mondat.\n", "", NULL},
             {"§ 1 (2)", "(2) A tag\n", "nyilatkozik.\n", NULL},
             {"§ 1 (2) a)", "a) írásban,\n", "", NULL},
             {"§ 1 (2) b)", "b) szóban\n", "", NULL},
             {"§ 2", "2. § A második szakasz.\n", "", NULL},
             {"alcím:2", "2. ", "", "Végek\n"},
             {"§ 3", "3. § A harmadik.\n", "", NULL}};

    for (size_t i = 0; i < sizeof u / sizeof u[0]; i++) {
        if (!two_subtitles && !strcmp(u[i].a, "alcím:2"))
            continue;
        ap_addr a = AD(u[i].a);
        cik_status s =
            cik_ap_state_add(st, &a, AP_AWAITING, u[i].t, strlen(u[i].t), u[i].c, strlen(u[i].c),
                             u[i].ti, u[i].ti ? strlen(u[i].ti) : 0, u[i].ti != NULL);
        if (s != CIK_OK) {
            fprintf(stderr, "base: %s\n", cik_last_error());
            exit(1);
        }
    }
}

static ap_event events[32];
static size_t nev;

static void setb(ap_buf *b, const char *s) {
    b->n = s ? strlen(s) : 0;
    b->p = NULL;
    if (b->n) {
        b->p = cik_malloc(&A, b->n);
        memcpy(b->p, s, b->n);
    }
}

/* An event: operation, target, old, new, effective (yyyymmdd, 0 unresolved), instrument. */
static ap_event *ev(uint8_t op, const char *target, const char *old, const char *new_, uint32_t eff,
                    uint32_t inst) {
    ap_event *e = &events[nev];
    memset(e, 0, sizeof *e);
    e->id = (uint32_t)nev;
    e->group = (uint32_t)nev + 100;
    e->op = op;
    e->eff = eff;
    e->prom = eff ? eff : 20990601;
    e->inst = inst;
    e->pos[0] = (uint32_t)nev;
    e->certain = true;
    e->nt = 1;
    e->t = cik_calloc(&A, 1, sizeof *e->t);
    e->t[0].from = e->t[0].to = AD(target);
    setb(&e->old, old);
    setb(&e->new_, new_);
    nev++;
    return e;
}

static void range(ap_event *e, const char *from, const char *to) {
    e->t[0].from = AD(from);
    e->t[0].to = AD(to);
    e->t[0].range = true;
}

static void targets(ap_event *e, const char *a, const char *b) {
    cik_free(&A, e->t);
    e->nt = 2;
    e->t = cik_calloc(&A, 2, sizeof *e->t);
    e->t[0].from = e->t[0].to = AD(a);
    e->t[1].from = e->t[1].to = AD(b);
}

static void reset(void) {
    for (size_t i = 0; i < nev; i++)
        cik_ap_event_free(&A, &events[i]);
    nev = 0;
}

#define ACT 20990701u

/* Runs the events, and the act's commencement on ACT, on the base by a date. */
static void run(ap_state *st, uint32_t date) {
    base(st);
    ev(AP_OP_COMMENCE, "", NULL, NULL, ACT, 0);
    if (cik_ap_prepare(st, events, nev) != CIK_OK || cik_ap_run(st, events, nev, date) != CIK_OK) {
        fprintf(stderr, "run: %s\n", cik_last_error());
        exit(1);
    }
}

static const ap_node *U(const ap_state *st, const char *a) {
    ap_addr x = AD(a);
    const ap_node *u = cik_ap_find(st, &x);
    if (!u) {
        fprintf(stderr, "no unit %s\n", a);
        exit(1);
    }
    return u;
}

static bool has_blk(const ap_node *u, uint8_t kind, int code) {
    for (uint32_t k = 0; k < u->nblk; k++)
        if (u->blk[k].kind == kind && (code < 0 || u->blk[k].code == code))
            return true;
    return false;
}

static bool text_is(const ap_state *st, const ap_node *u, const char *want) {
    char buf[512];
    size_t n = cik_ap_render(st, u, buf, sizeof buf);
    return n == strlen(want) && !memcmp(buf, want, n);
}

/* The events so far on the base; the unit's refusal. */
static void refusal(const char *unit, int code, const char *what) {
    ap_state st;
    run(&st, 21001231);
    const ap_node *u = U(&st, unit);
    EXPECT(!u->det && has_blk(u, AP_B_REFUSED, code), "refusal %s: det %d nblk %u", what, u->det,
           u->nblk);
    cik_ap_state_free(&st);
    reset();
}

static void test_refusals(void) {
    ev(AP_OP_REPEAL, "§ 4", NULL, NULL, 21000101, 1);
    refusal("§ 4", AP_R_ABSENT, "absent");
    ev(AP_OP_INSERT, "§ 2", NULL, "2. § Új.", 21000101, 1);
    refusal("§ 2", AP_R_EXISTS, "exists");
    ev(AP_OP_REPLACE_TEXT, "§ 1 (1)", "nincs", "x", 21000101, 1);
    refusal("§ 1 (1)", AP_R_OCCURRENCE, "occurrence: none");
    ev(AP_OP_REPLACE_TEXT, "§ 1", "a", "x", 21000101, 1);
    refusal("§ 1", AP_R_OCCURRENCE, "occurrence: several, exactly once required");
    ev(AP_OP_REENACT, "§ 2", NULL, "3. § Más.", 21000101, 1);
    refusal("§ 2", AP_R_LABEL, "label");
    ev(AP_OP_REPEAL, "§ 2", NULL, NULL, 21000101, 1);
    ev(AP_OP_REPEAL, "§ 2", NULL, NULL, 21000201, 2);
    refusal("§ 2", AP_R_STATE, "state");
    ap_event *e = ev(AP_OP_INSERT, "§ 2/A", NULL, "2/A. § Új.", 21000101, 1);
    e->has_anchor = true;
    e->anchor = AD("§ 2/B");
    refusal("§ 2/A", AP_R_ANCHOR, "anchor");
    e = ev(AP_OP_REPLACE_TEXT, "§ 1 (2) a)", "írásban", "levélben", 21000101, 1);
    e->has_ctx_open = true;
    setb(&e->ctx_open, "A  tagság");
    refusal("§ 1 (2) a)", AP_R_CONTEXT, "context");
    ev(AP_OP_REPLACE_TITLE, "§ 2", NULL, "Cím", 21000101, 1);
    refusal("§ 2", AP_R_ABSENT, "no title");
    ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, 21000101, 1);
    refusal("§ 2", AP_R_STATE, "commence in force");
    /* uncertain input: a held change, then a text change on the same unit */
    ev(AP_OP_REPEAL, "§ 2", NULL, NULL, 21000101, 1)->certain = false;
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "2.", 21000201, 2);
    ap_state st;
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 2"), AP_B_INPUT, -1) && has_blk(U(&st, "§ 2"), AP_B_HELD, -1),
           "uncertain input");
    cik_ap_state_free(&st);
    reset();
}

static void test_atomic(void) {
    ap_event *a = ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "kettedik", 21000101, 1);
    ap_event *b = ev(AP_OP_REPEAL, "§ 4", NULL, NULL, 21000101, 1);
    b->group = a->group;
    uint32_t bid = b->id;
    ap_state st;
    run(&st, 21001231);
    const ap_node *u = U(&st, "§ 2");
    EXPECT(!u->det && text_is(&st, u, "2. § A második szakasz.\n"), "atomicity: half applied");
    EXPECT(has_blk(u, AP_B_REFUSED, AP_R_ABSENT) && u->blk[0].ev == bid, "the sibling's refusal");
    EXPECT(st.napplied == 1, "only the commencement applied: %zu", st.napplied);
    cik_ap_state_free(&st);
    reset();
}

static void test_uncertainty(void) {
    /* a held change on (2) a): it uncertain, (2) partly, siblings determined */
    ev(AP_OP_REPLACE_TEXT, "§ 1 (2) a)", "írásban", "levélben", 21000101, 1)->certain = false;
    ap_state st;
    run(&st, 21000101);
    EXPECT(!U(&st, "§ 1 (2) a)")->det && U(&st, "§ 1 (2) b)")->det && U(&st, "§ 1 (1)")->det,
           "locality");
    EXPECT(U(&st, "§ 1 (2)")->det && !cik_ap_subtree_det(&st, U(&st, "§ 1 (2)")), "partly");
    cik_ap_state_free(&st);
    reset();
    /* a re-enactment of (2) resolves a), with the interval in its history */
    ev(AP_OP_REPLACE_TEXT, "§ 1 (2) a)", "írásban", "levélben", 21000101, 1)->certain = false;
    ev(AP_OP_REENACT, "§ 1 (2)", NULL, "(2) A tag a) levélben, b) szóban nyilatkozik.", 21000601,
       2);
    run(&st, 21000601);
    const ap_node *a = U(&st, "§ 1 (2) a)");
    EXPECT(a->det && a->nhist == 1 && a->hist[0].from == 21000101 && a->hist[0].to == 21000601 &&
               a->hist[0].nblk == 1 && a->hist[0].blk[0].kind == AP_B_HELD,
           "resolution: det %d hist %u", a->det, a->nhist);
    EXPECT(text_is(&st, U(&st, "§ 1 (2)"), "(2) A tag a) levélben, b) szóban nyilatkozik."),
           "the re-enacted text");
    cik_ap_state_free(&st);
    reset();
    /* the unit itself: its own re-enactment does not resolve it (model notes 1) */
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "x", 21000101, 1)->certain = false;
    ev(AP_OP_REENACT, "§ 2", NULL, "2. § Új szöveg.", 21000601, 2);
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 2")->det && has_blk(U(&st, "§ 2"), AP_B_INPUT, -1), "no self-resolution");
    cik_ap_state_free(&st);
    reset();
    /* an unresolved time is never resolved */
    ev(AP_OP_REPLACE_TEXT, "§ 1 (2) a)", "írásban", "levélben", 0, 1);
    ev(AP_OP_REENACT, "§ 1 (2)", NULL, "(2) A tag a) levélben, b) szóban nyilatkozik.", 21000601,
       2);
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (2) a)")->det && has_blk(U(&st, "§ 1 (2) a)"), AP_B_TIME, -1) &&
               U(&st, "§ 1 (2)")->det,
           "unresolved time");
    cik_ap_state_free(&st);
    reset();
}

static void test_precommencement(void) {
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "kettedik", ACT, 1)->pre = true;
    ap_state st;
    run(&st, ACT);
    EXPECT(U(&st, "§ 2")->det && U(&st, "§ 2")->life == AP_IN_FORCE &&
               text_is(&st, U(&st, "§ 2"), "2. § A kettedik szakasz.\n"),
           "pre-commencement on the commencement date");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "kettedik", 21000101, 1)->pre = true;
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 2"), AP_B_REFUSED, AP_R_STATE), "pre-commencement after it");
    cik_ap_state_free(&st);
    reset();
}

static void test_ranges(void) {
    range(ev(AP_OP_REPEAL, "§ 2", NULL, NULL, 21000101, 1), "§ 2", "§ 3");
    ap_state st;
    run(&st, 21001231);
    EXPECT(U(&st, "§ 2")->life == AP_REPEALED && U(&st, "§ 3")->life == AP_REPEALED &&
               U(&st, "§ 1")->life == AP_IN_FORCE,
           "a range of sections");
    cik_ap_state_free(&st);
    reset();
    range(ev(AP_OP_REPEAL, "§ 2", NULL, NULL, 21000101, 1), "§ 1 (1)", "§ 2");
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 2"), AP_B_REFUSED, AP_R_ABSENT), "endpoints with other parents");
    cik_ap_state_free(&st);
    reset();
    /* an insertion range: the payload's units are the range's */
    range(ev(AP_OP_INSERT, "§ 1 (2) c)", NULL, "c) jelben, d) képben", 21000101, 1), "§ 1 (2) c)",
          "§ 1 (2) d)");
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (2) d)")->life == AP_IN_FORCE &&
               text_is(&st, U(&st, "§ 1 (2) d)"), "d) képben"),
           "an insertion range");
    cik_ap_state_free(&st);
    reset();
    range(ev(AP_OP_INSERT, "§ 1 (2) c)", NULL, "c) jelben, d) képben", 21000101, 1), "§ 1 (2) c)",
          "§ 1 (2) e)");
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 1 (2) c)"), AP_B_REFUSED, AP_R_LABEL), "a range the payload misses");
    cik_ap_state_free(&st);
    reset();
    /* two targets, one payload */
    targets(ev(AP_OP_REENACT, "§ 1 (2) a)", NULL, "a) levélben, b) jelben", 21000101, 1),
            "§ 1 (2) a)", "§ 1 (2) b)");
    run(&st, 21001231);
    EXPECT(text_is(&st, U(&st, "§ 1 (2) b)"), "b) jelben") && U(&st, "§ 1 (2) b)")->det,
           "targets and payload");
    cik_ap_state_free(&st);
    reset();
    targets(ev(AP_OP_REENACT, "§ 1 (2) a)", NULL, "a) levélben, a c) pont szerint, b) jelben",
               21000101, 1),
            "§ 1 (2) a)", "§ 1 (2) b)");
    run(&st, 21001231);
    EXPECT(text_is(&st, U(&st, "§ 1 (2) a)"), "a) levélben, a c) pont szerint,") &&
               U(&st, "§ 1 (2) b)")->det,
           "a mention of another label in a payload");
    cik_ap_state_free(&st);
    reset();
    targets(ev(AP_OP_REENACT, "§ 1 (2) a)", NULL, "a) levélben, c) jelben", 21000101, 1),
            "§ 1 (2) a)", "§ 1 (2) b)");
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 1 (2) a)"), AP_B_REFUSED, AP_R_LABEL), "labels against targets");
    cik_ap_state_free(&st);
    reset();
}

static void test_scopes(void) {
    ap_event *e = ev(AP_OP_REPLACE_TEXT, "§ 1 (1)", "Ez a", "Az a", 21000101, 1);
    e->scope = AP_SCOPE_SENTENCE;
    e->sentence = 2;
    ap_state st;
    run(&st, 21001231);
    EXPECT(text_is(&st, U(&st, "§ 1 (1)"), "(1) Az első szabály szövege. Az a második mondat.\n"),
           "sentence 2");
    cik_ap_state_free(&st);
    reset();
    e = ev(AP_OP_REPLACE_TEXT, "§ 1 (1)", "Ez a", "Az a", 21000101, 1);
    e->scope = AP_SCOPE_SENTENCE;
    e->sentence = 1;
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 1 (1)"), AP_B_REFUSED, AP_R_OCCURRENCE), "not in sentence 1");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REPLACE_TEXT, "§ 1 (2)", "tag", "tagja", 21000101, 1)->scope = AP_SCOPE_OPENING;
    ev(AP_OP_REPLACE_TEXT, "§ 1 (2)", "nyilatkozik", "felel", 21000102, 1)->scope =
        AP_SCOPE_CLOSING;
    ev(AP_OP_REPLACE_TEXT, "alcím:1", "Alapok", "Alapelvek", 21000101, 1)->scope = AP_SCOPE_TITLE;
    run(&st, 21001231);
    EXPECT(text_is(&st, U(&st, "§ 1 (2)"), "(2) A tagja\na) írásban,\nb) szóban\nfelel.\n"),
           "opening and closing words");
    EXPECT(U(&st, "alcím:1")->title.n == 10 &&
               !memcmp(U(&st, "alcím:1")->title.p, "Alapelvek\n", 10),
           "a title scope");
    cik_ap_state_free(&st);
    reset();
    /* every occurrence */
    ev(AP_OP_REPLACE_TEXT, "§ 1", "ban", "BAN", 21000101, 1)->all = true;
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (2) b)")->det && text_is(&st, U(&st, "§ 1 (2) b)"), "b) szóBAN\n") &&
               text_is(&st, U(&st, "§ 1 (2) a)"), "a) írásBAN,\n"),
           "all occurrences in the subtree");
    cik_ap_state_free(&st);
    reset();
    /* the context check passes, and is skipped (with a note) under an uncertain parent */
    e = ev(AP_OP_REPLACE_TEXT, "§ 1 (2) a)", "írásban", "levélben", 21000101, 1);
    e->has_ctx_open = e->has_ctx_close = true;
    setb(&e->ctx_open, "A   tag");
    setb(&e->ctx_close, "nyilatkozik.");
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (2) a)")->det && U(&st, "§ 1 (2) a)")->nnote == 0, "context holds");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REPLACE_TEXT, "§ 1 (2) b)", "szóban", "x", 20991201, 1)->certain = false;
    e = ev(AP_OP_REPLACE_TEXT, "§ 1 (2) a)", "írásban", "levélben", 21000101, 2);
    e->has_ctx_open = true;
    setb(&e->ctx_open, "Más szöveg");
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (2) a)")->det && U(&st, "§ 1 (2) a)")->nnote == 1, "context skipped");
    cik_ap_state_free(&st);
    reset();
}

static void test_conflict(void) {
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "kettedik", 21000101, 1);
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "másik", 21000101, 2);
    ap_state st;
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 2"), AP_B_CONFLICT, -1), "a same-date conflict");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "kettedik", 21000101, 1);
    ev(AP_OP_REPLACE_TEXT, "§ 2", "szakasz", "cikk", 21000101, 2);
    run(&st, 21001231);
    EXPECT(U(&st, "§ 2")->det && text_is(&st, U(&st, "§ 2"), "2. § A kettedik cikk.\n"),
           "commuting changes");
    cik_ap_state_free(&st);
    reset();
}

/* ---- payload boundaries: unit starts and references (design § 10) ------------------------ */

static ap_bounds BD;

/* The payload's unit starts: a range up to `to`, or the targets e[0..k). */
static ap_pb_status bounds(uint8_t kind, const char *t, const char *to, size_t k, const char *e0,
                           const char *e1, const char *e2) {
    const char *ex[3] = {e0, e1, e2};
    if (cik_ap_payload_bounds(&A, kind, t, strlen(t), to ? AP_PB_RANGE : AP_PB_LIST, ex, k, to, 0,
                              &BD) != CIK_OK) {
        fprintf(stderr, "bounds: %s\n", cik_last_error());
        exit(1);
    }
    return BD.status;
}

/* Unit j starts with the words. */
static bool starts_with(const char *t, size_t j, const char *w) {
    return j < BD.n && !strncmp(t + BD.at[j], w, strlen(w));
}

static void test_payload_bounds(void) {
    /* Mt. § 43 (3)-(4) as inserted in 2013 (2013. évi CCLII. törvény): "(4) bekezdésben" is a
     * reference, single-line and after a line break */
    const char *t = "(3) A felek megállapodására a munkaszerződésre vonatkozó szabályokat a (4) "
                    "bekezdésben foglalt eltéréssel kell alkalmazni. (4) A (3) bekezdés szerinti "
                    "megállapodást írásba kell foglalni.";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "4", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 2 &&
               starts_with(t, 1, "(4) A (3) bekezdés szerinti"),
           "§ 43 (3)-(4): %d %zu %s", BD.status, BD.n, BD.why);
    t = "(3) A felek megállapodására a munkaszerződésre vonatkozó szabályokat a\n(4) bekezdésben "
        "foglalt eltéréssel kell alkalmazni.\n(4) A (3) bekezdés szerinti megállapodást írásba "
        "kell foglalni.\n";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "4", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 2 &&
               starts_with(t, 1, "(4) A (3)"),
           "§ 43 (3)-(4) in lines: %d %zu %s", BD.status, BD.n, BD.why);
    /* Mt. § 64 (3)-(4) as inserted in 2022: "(2) és (4) bekezdése" inside a point */
    t = "(3) A munkáltató megindokolja, ha a megszüntetésre d) a 128. § szerint, vagy e) a 61. § "
        "(2) és (4) bekezdése szerinti kérelme miatt került sor. (4) A munkavállaló az indokolást "
        "kérheti.";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "4", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 2 &&
               starts_with(t, 1, "(4) A munkavállaló"),
           "§ 64 (3)-(4): %d %zu %s", BD.status, BD.n, BD.why);
    /* a legitimate (3)-(5), with references to (2) mid-line and after a line break */
    t = "(3) A (2) bekezdés szerinti kérelmet írásban kell benyújtani. (4) A kérelemre a (2) "
        "bekezdést kell alkalmazni. (5) Az (1)–(2) bekezdés szerinti határidő harminc nap.";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "5", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 3 &&
               starts_with(t, 1, "(4) A kérelemre") && starts_with(t, 2, "(5) Az"),
           "(3)-(5): %d %zu %s", BD.status, BD.n, BD.why);
    EXPECT(bounds(AP_K_PARAGRAPH, t, NULL, 3, "3", "4", "5") == AP_PB_OK && BD.n == 3,
           "(3)-(5) as targets: %d %zu %s", BD.status, BD.n, BD.why);
    /* in lines, units start lines; a line may also start with a reference */
    t = "(3) A (2) bekezdés szerinti kérelmet\nírásban kell benyújtani.\n(4) A kérelemre a\n"
        "(2) bekezdést kell alkalmazni.\n(5) A határidő harminc nap.\n";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "5", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 3 &&
               starts_with(t, 1, "(4) A kérelemre") && starts_with(t, 2, "(5) A"),
           "(3)-(5) in lines: %d %zu %s", BD.status, BD.n, BD.why);
    /* an article alone makes a reference ("a (4) Kormány…" is not paragraph 4) */
    t = "(3) A határidőt a (4) Kormányrendelet szerint kell számítani. (4) B.";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "4", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 2 &&
               starts_with(t, 1, "(4) B."),
           "an article before a label: %d %zu", BD.status, BD.n);
    /* sections: "69. § (1)–(2) bekezdésében" and "53. § szerinti" are references; an
     * abbreviation's full stop ("Btk.") does not end a sentence */
    t = "205. § (1) A felek a felmondási idő 69. § (1)–(2) bekezdésében, a tisztségviselő 53. § "
        "szerinti védelmétől, a Btk. 160. § (2) bekezdés i) pontjától nem térhetnek el. 206. § A "
        "munkáltató felel.";
    EXPECT(bounds(AP_K_SECTION, t, "206", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 2 &&
               starts_with(t, 1, "206. § A"),
           "§ 205-206: %d %zu %s", BD.status, BD.n, BD.why);
    /* points: a conjunction may end a point; subpoints are not points (Mt. § 294 (1) m)-n)) */
    t = "m) apa: a Ptk. szerint ma) apai jogállású férfi, vagy mb) örökbefogadó férfi, n) "
        "gondozó: aki na) súlyos okból, és nb) gondozást nyújt.";
    EXPECT(bounds(AP_K_POINT, t, "n", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 2 &&
               !strcmp(BD.label[1], "n"),
           "m)-n) with subpoints: %d %zu %s", BD.status, BD.n, BD.why);
    t = "c) írásban, és d) az a) pont szerint szóban.";
    EXPECT(bounds(AP_K_POINT, t, "d", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 2,
           "a point after \"és\": %d %zu", BD.status, BD.n);
    /* two readings: after a full stop, but followed by reference words */
    t = "(3) A határidő lejárt. (4) bekezdés szerinti eljárás következik. (4) A kérelem.";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "4", 0, NULL, NULL, NULL) == AP_PB_AMBIGUOUS,
           "a unit start or a reference: %d", BD.status);
    t = "(3) A határidő lejárt. (4) bekezdés szerinti eljárás következik.";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "4", 0, NULL, NULL, NULL) == AP_PB_AMBIGUOUS,
           "the only reading of (4) is two readings: %d", BD.status);
    /* in lines, a label inside a line is not a unit start */
    t = "(3) A tag felel. (4) Második mondat.\n(4) A tag fizet.\n";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "4", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 2 &&
               starts_with(t, 1, "(4) A tag fizet"),
           "a label inside a line: %d %zu", BD.status, BD.n);
    /* an expected label at two places */
    t = "(3) A. (4) B. (4) C.";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "4", 0, NULL, NULL, NULL) == AP_PB_AMBIGUOUS,
           "a label twice: %d", BD.status);
    /* a unit the targets do not name; a single target with a second unit */
    t = "(3) A. (5) C.";
    EXPECT(bounds(AP_K_PARAGRAPH, t, NULL, 2, "3", "4", NULL) == AP_PB_LABEL,
           "an unexpected label: %d", BD.status);
    EXPECT(bounds(AP_K_PARAGRAPH, t, NULL, 1, "3", NULL, NULL) == AP_PB_LABEL,
           "one target, two units: %d", BD.status);
    EXPECT(bounds(AP_K_PARAGRAPH, "A felek.", "4", 0, NULL, NULL, NULL) == AP_PB_NO_LABEL,
           "no label: %d", BD.status);
    /* quoted text is not split */
    t = "(3) A szöveg: „(4) Belső.” (4) Külső.";
    EXPECT(bounds(AP_K_PARAGRAPH, t, "4", 0, NULL, NULL, NULL) == AP_PB_OK && BD.n == 2 &&
               starts_with(t, 1, "(4) Külső"),
           "quotes: %d %zu", BD.status, BD.n);

    /* the engine: the § 43 shape inserted, each unit its own text */
    ap_state st;
    range(ev(AP_OP_INSERT, "§ 1 (3)", NULL,
             "(3) A tag a (4) bekezdésben foglalt eltéréssel felel. (4) A (3) bekezdés szerinti "
             "felelősség írásbeli.",
             21000101, 1),
          "§ 1 (3)", "§ 1 (4)");
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (3)")->det &&
               text_is(&st, U(&st, "§ 1 (3)"),
                       "(3) A tag a (4) bekezdésben foglalt eltéréssel felel.") &&
               text_is(&st, U(&st, "§ 1 (4)"), "(4) A (3) bekezdés szerinti felelősség írásbeli."),
           "an inserted range with an inline reference");
    cik_ap_state_free(&st);
    reset();
    /* the engine refuses an ambiguous boundary (boundary) and an unnamed unit (label) */
    range(ev(AP_OP_INSERT, "§ 1 (3)", NULL, "(3) A. (4) B. (4) C.", 21000101, 1), "§ 1 (3)",
          "§ 1 (4)");
    refusal("§ 1 (3)", AP_R_BOUNDARY, "boundary");
    ev(AP_OP_REENACT, "§ 1 (2)", NULL, "(2) A tag nyilatkozik. (3) A tag felel.", 21000101, 1);
    refusal("§ 1 (2)", AP_R_LABEL, "a second unit in a one-target payload");
}

/* ---- compounds: a subtitle with its sections --------------------------------------------- */

static bool title_is(const ap_node *u, const char *want) {
    return u->has_title && u->title.n == strlen(want) && !memcmp(u->title.p, want, u->title.n);
}

static void test_compound(void) {
    ap_state st;
    two_subtitles = true;
    /* subtitle 2 heads § 3: its title and its section, each to its own address */
    ev(AP_OP_REENACT, "alcím:2", NULL, "2. Új végek 3. § (1) Az új harmadik. (2) A második rész.",
       21000101, 1);
    run(&st, 21001231);
    const ap_node *a2 = U(&st, "alcím:2");
    EXPECT(a2->det && title_is(a2, "Új végek"), "the title alone: %.*s", (int)a2->title.n,
           a2->title.p);
    EXPECT(U(&st, "§ 3")->det &&
               text_is(&st, U(&st, "§ 3"), "3. § (1) Az új harmadik. (2) A második rész.") &&
               U(&st, "§ 3 (2)")->life == AP_IN_FORCE,
           "the contained section");
    cik_ap_state_free(&st);
    reset();
    /* subtitle 1 heads § 1 and § 2: both */
    ev(AP_OP_REENACT, "alcím:1", NULL, "1. Alapelvek 1. § Az első. 2. § A második.", 21000101, 1);
    run(&st, 21001231);
    EXPECT(text_is(&st, U(&st, "§ 1"), "1. § Az első.") &&
               text_is(&st, U(&st, "§ 2"), "2. § A második.") &&
               U(&st, "§ 1 (2)")->life == AP_REPEALED && title_is(U(&st, "alcím:1"), "Alapelvek"),
           "a subtitle with two sections");
    cik_ap_state_free(&st);
    reset();
    /* only one of the sections it heads: refused, and the sections it heads are uncertain */
    ev(AP_OP_REENACT, "alcím:1", NULL, "1. Alapelvek 1. § Az első.", 21000101, 1);
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "alcím:1"), AP_B_REFUSED, AP_R_COMPOUND) && !U(&st, "§ 1")->det &&
               !U(&st, "§ 2")->det && U(&st, "§ 3")->det,
           "a subtitle without one of its sections");
    cik_ap_state_free(&st);
    reset();
    /* a section the subtitle does not head */
    ev(AP_OP_REENACT, "alcím:2", NULL, "2. Új végek 4. § Más.", 21000101, 1);
    refusal("alcím:2", AP_R_COMPOUND, "a section the subtitle does not head");
    /* a new subtitle with a section: only when the instruction names the section */
    targets(
        ev(AP_OP_INSERT, "alcím:2/A", NULL, "2/A. Toldás 3/A. § (1) Új. (2) Újabb.", 21000101, 1),
        "alcím:2/A", "§ 3/A");
    run(&st, 21001231);
    EXPECT(U(&st, "alcím:2/A")->det && title_is(U(&st, "alcím:2/A"), "Toldás") &&
               text_is(&st, U(&st, "§ 3/A"), "3/A. § (1) Új. (2) Újabb.") &&
               U(&st, "§ 3/A (2)")->life == AP_IN_FORCE,
           "a new subtitle with its named section");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_INSERT, "alcím:2/A", NULL, "2/A. Toldás 3/A. § Új.", 21000101, 1);
    refusal("alcím:2/A", AP_R_COMPOUND, "a new subtitle's section unnamed");
    ev(AP_OP_REENACT, "fejezet:I", NULL, "I. Új fejezet 1. § Az első.", 21000101, 1);
    refusal("fejezet:I", AP_R_COMPOUND, "a chapter with a section");
    /* a subtitle's payload without a section is its title, as before */
    ev(AP_OP_REENACT, "alcím:2", NULL, "2. Záró rendelkezések", 21000101, 1);
    run(&st, 21001231);
    EXPECT(U(&st, "alcím:2")->det && title_is(U(&st, "alcím:2"), "Záró rendelkezések") &&
               U(&st, "§ 3")->det && text_is(&st, U(&st, "§ 3"), "3. § A harmadik.\n"),
           "a title alone");
    cik_ap_state_free(&st);
    reset();
    /* a held compound leaves its section uncertain, not only the subtitle */
    ev(AP_OP_REENACT, "alcím:2", NULL, "2. Új végek 3. § Az új harmadik.", 21000101, 1)->certain =
        false;
    run(&st, 21001231);
    EXPECT(!U(&st, "alcím:2")->det && !U(&st, "§ 3")->det &&
               has_blk(U(&st, "§ 3"), AP_B_HELD, -1) && U(&st, "§ 2")->det,
           "a held compound");
    cik_ap_state_free(&st);
    reset();
    /* a held compound with a section its subtitle does not head: that section's existence */
    ev(AP_OP_REENACT, "alcím:1", NULL, "1. Új alapok 4. § Más.", 21000101, 1)->certain = false;
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 4")->det && has_blk(U(&st, "§ 4"), AP_B_HELD, -1),
           "a held compound's own section");
    cik_ap_state_free(&st);
    reset();
    /* an unresolved time on a compound: its section stays uncertain after a later change */
    ev(AP_OP_REENACT, "alcím:2", NULL, "2. Új végek 3. § Az új harmadik.", 0, 1);
    ev(AP_OP_REENACT, "§ 3", NULL, "3. § Egészen új.", 21000601, 2);
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 3")->det && has_blk(U(&st, "§ 3"), AP_B_TIME, -1), "an unresolved compound");
    cik_ap_state_free(&st);
    reset();
    two_subtitles = false;

    /* the heads are read in document order, not the base's list order: a nested list gives the
     * containers first (as --split's tree does) */
    struct {
        const char *a, *t, *ti;
        size_t doc;
    } u[] = {{"", "", NULL, 0},
             {"alcím:1", "1. ", "Alapok\n", 0},
             {"alcím:2", "2. ", "Végek\n", 300},
             {"§ 1", "1. § Az első.\n", NULL, 20},
             {"§ 2", "2. § A második.\n", NULL, 100},
             {"§ 3", "3. § A harmadik.\n", NULL, 320}};

    for (int k = 0; k < 2; k++) {
        cik_ap_state_init(&A, &st);
        for (size_t i = 0; i < sizeof u / sizeof u[0]; i++) {
            ap_addr a = AD(u[i].a);
            if (cik_ap_state_add(&st, &a, AP_AWAITING, u[i].t, strlen(u[i].t), NULL, 0, u[i].ti,
                                 u[i].ti ? strlen(u[i].ti) : 0, u[i].ti != NULL) != CIK_OK)
                exit(1);
            cik_ap_state_set_doc(&st, u[i].doc);
        }
        ev(AP_OP_COMMENCE, "", NULL, NULL, ACT, 0);
        if (k == 0)
            ev(AP_OP_REENACT, "alcím:1", NULL, "1. Új alapok 1. § Az új első. 2. § Az új második.",
               21000101, 1);
        else
            ev(AP_OP_REENACT, "alcím:1", NULL, "1. Új alapok 1. § Az új első.", 21000101, 1);
        if (cik_ap_prepare(&st, events, nev) != CIK_OK ||
            cik_ap_run(&st, events, nev, 21001231) != CIK_OK)
            exit(1);
        const char *lo, *hi;
        ap_addr s1 = AD("alcím:1"), s2 = AD("alcím:2");
        EXPECT(cik_ap_subtitle_heads(&st, &s1, &lo, &hi) && !strcmp(lo, "1") && hi &&
                   !strcmp(hi, "3") && cik_ap_subtitle_heads(&st, &s2, &lo, &hi) &&
                   !strcmp(lo, "3") && !hi,
               "heads in document order");
        if (k == 0)
            EXPECT(U(&st, "§ 2")->det && text_is(&st, U(&st, "§ 2"), "2. § Az új második.") &&
                       U(&st, "§ 3")->det,
                   "a compound over a nested base list");
        else
            EXPECT(has_blk(U(&st, "alcím:1"), AP_B_REFUSED, AP_R_COMPOUND) && !U(&st, "§ 2")->det &&
                       U(&st, "§ 3")->det,
                   "a compound without a headed section, over a nested base list");
        cik_ap_state_free(&st);
        reset();
    }
}

/* ---- allocation failure ------------------------------------------------------------------ */

static long budget;

static void *f_alloc(void *c, size_t n) {
    (void)c;
    return budget-- > 0 ? malloc(n) : NULL;
}

static void *f_realloc(void *c, void *p, size_t n) {
    (void)c;
    return budget-- > 0 ? realloc(p, n) : NULL;
}

static void f_free(void *c, void *p) {
    (void)c;
    free(p);
}

static void test_alloc_failure(void) {
    cik_allocator fa = {sizeof fa, NULL, f_alloc, f_realloc, f_free};
    cik_alloc fail;
    cik_alloc_init(&fail, &fa);
    const char *t = "1. § (1) A\n(2) B\na) c\nb) d\n2. § E\n";
    int failed = 0, ran = 0;
    for (long b = 0; b < 300; b++) {
        budget = b;
        ap_split s;
        if (cik_ap_split(&fail, AP_K_ROOT, t, strlen(t), &s) == CIK_OK)
            cik_ap_split_free(&fail, &s);
        else
            failed++;
        /* a whole run under the same budget */
        budget = 1000000;
        ap_state st;
        cik_ap_state_init(&fail, &st);
        ap_addr root = AD(""), s2 = AD("§ 2");
        cik_ap_state_add(&st, &root, AP_AWAITING, NULL, 0, NULL, 0, NULL, 0, false);
        cik_ap_state_add(&st, &s2, AP_AWAITING, "2. § E\n", strlen("2. § E\n"), NULL, 0, NULL, 0,
                         false);
        ap_event e[3];
        memset(e, 0, sizeof e);
        for (int k = 0; k < 3; k++) {
            e[k].id = (uint32_t)k;
            e[k].group = (uint32_t)k;
            e[k].certain = true;
            e[k].nt = 1;
            e[k].t = cik_calloc(&fail, 1, sizeof *e[k].t);
            e[k].eff = e[k].prom = 21000101 + (uint32_t)k;
            e[k].inst = (uint32_t)k;
        }
        e[0].op = AP_OP_COMMENCE;
        e[1].op = AP_OP_REENACT;
        e[1].t[0].from = e[1].t[0].to = s2;
        const char *nw = "2. § (1) F (2) G";
        e[1].new_.n = strlen(nw);
        e[1].new_.p = cik_malloc(&fail, e[1].new_.n);
        memcpy(e[1].new_.p, nw, e[1].new_.n);
        e[2].op = AP_OP_REPEAL;
        e[2].t[0].from = e[2].t[0].to = s2;
        e[2].eff = e[2].prom = e[1].eff; /* same date, another instrument: the check runs */
        budget = b;
        if (cik_ap_prepare(&st, e, 3) == CIK_OK && cik_ap_run(&st, e, 3, 21001231) == CIK_OK)
            ran++;
        budget = 1000000;
        cik_ap_state_free(&st);
        for (int k = 0; k < 3; k++)
            cik_ap_event_free(&fail, &e[k]);
    }
    EXPECT(failed > 0 && ran > 0, "allocation failures: %d split, %d runs", failed, ran);
}

int main(void) {
    cik_alloc_init(&A, NULL);
    test_addresses();
    test_split();
    test_refusals();
    test_atomic();
    test_uncertainty();
    test_precommencement();
    test_ranges();
    test_scopes();
    test_conflict();
    test_payload_bounds();
    test_compound();
    test_alloc_failure();
    if (failures) {
        fprintf(stderr, "test_apply: %d failures\n", failures);
        return 1;
    }
    printf("test_apply: passed\n");
    return 0;
}
