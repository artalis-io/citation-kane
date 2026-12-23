/*
 * Tests of the experimental reconstruction engine (src/apply): the structural splitter and
 * its accounting, every refusal code, atomicity, uncertainty and its resolution, unresolved
 * times, pre-commencement, ranges and target lists, scopes, the context check, same-date
 * conflicts, the ownership of a list's closing words (notes of 2026-12-18; the shapes are the
 * Mt.'s, the words invented or taken from its lists), typed uncertainty (correction 7: the
 * content-only evidence rule, content recovery, typed refusals, the status, completeness), and
 * allocation failure.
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
static const char *sec2 = "2. § A második szakasz.\n"; /* the layout tests wrap it */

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
             {"§ 2", sec2, "", NULL},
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
    ev(AP_OP_REENACT, "§ 1 (2)", NULL, "(2) A tag\na) levélben,\nb) szóban\nnyilatkozik.", 21000601,
       2);
    run(&st, 21000601);
    const ap_node *a = U(&st, "§ 1 (2) a)");
    EXPECT(a->det && a->nhist == 1 && a->hist[0].from == 21000101 && a->hist[0].to == 21000601 &&
               a->hist[0].nblk == 1 && a->hist[0].blk[0].kind == AP_B_HELD,
           "resolution: det %d hist %u", a->det, a->nhist);
    EXPECT(text_is(&st, U(&st, "§ 1 (2)"), "(2) A tag\na) levélben,\nb) szóban\nnyilatkozik."),
           "the re-enacted text");
    EXPECT(U(&st, "§ 1 (2)")->det && U(&st, "§ 1 (2) b)")->det &&
               U(&st, "§ 1 (2)")->close.n == strlen("nyilatkozik."),
           "the payload's closing words are its own (a block break)");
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
    ev(AP_OP_REENACT, "§ 1 (2)", NULL, "(2) A tag\na) levélben,\nb) szóban\nnyilatkozik.", 21000601,
       2);
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (2) a)")->det && has_blk(U(&st, "§ 1 (2) a)"), AP_B_TIME, -1) &&
               U(&st, "§ 1 (2)")->det,
           "unresolved time");
    cik_ap_state_free(&st);
    reset();
}

/* ---- ownership of a list's closing words (notes of 2026-12-18) -------------------------- */

static const ap_frag *frag_of(const ap_split *s, uint8_t kind, const char *leaf) {
    for (size_t i = 0; i < s->nfrag; i++)
        if (s->p[s->frag[i].leaf].kind == kind && !strcmp(s->p[s->frag[i].leaf].label, leaf))
            return &s->frag[i];
    return NULL;
}

static void test_ownership_split(void) {
    /* closing words after points (the Mt.'s 85. § (1)): a short line, then a line in lower
     * case: a new block, the paragraph's closing words (established) */
    const char *t =
        "85. § (1) A felek megállapodása vagy kollektív szerződés\n"
        "a) a 63. § (1) bekezdésében,\nb) a 64–67. §-ban,\nc) a 82. § (1) bekezdésében\n"
        "foglaltaktól nem térhet el.\n(2) Kollektív szerződés eltérhet.\n";
    ap_split s = split(AP_K_SECTION, t);
    const ap_piece *p1 = piece(&s, AP_K_PARAGRAPH, "1"), *pc = piece(&s, AP_K_POINT, "c");
    const ap_frag *f = frag_of(&s, AP_K_POINT, "c");
    EXPECT(s.status == AP_SPLIT_OK && p1 && pc && f, "85: %s", s.why);
    EXPECT(pc && span_is(t, pc->text, "c) a 82. § (1) bekezdésében\n") && pc->own_top == UINT32_MAX,
           "85: c) holds its own words only, established");
    EXPECT(p1 && span_is(t, p1->close, "foglaltaktól nem térhet el.\n") && !p1->possible_close &&
               p1->own_top == UINT32_MAX,
           "85: the closing words are (1)'s");
    EXPECT(f && f->evidence == AP_OWN_BLOCK_BREAK && f->n == 1 && &s.p[f->owner] == p1,
           "85: the evidence");
    size_t bad;
    EXPECT(cik_ap_split_accounts(&s, strlen(t), &bad), "85: accounting");
    cik_ap_split_free(&A, &s);

    /* a last point ending in "." with no closing words (109. § (2) a)-b)): one line */
    t = "(2) Az (1) bekezdésben foglaltakat arányosan kell alkalmazni, ha\n"
        "a) a munkaviszony évközben kezdődött,\nb) határozott időre jött létre.\n";
    s = split(AP_K_PARAGRAPH, t);
    f = frag_of(&s, AP_K_POINT, "b");
    EXPECT(f && f->evidence == AP_OWN_ONE_LINE && f->n == 1 &&
               piece(&s, AP_K_POINT, "b")->own_top == UINT32_MAX &&
               !piece(&s, AP_K_PARAGRAPH, "2")->possible_close,
           "a one-line last point owns its words");
    cik_ap_split_free(&A, &s);

    /* a wrapped last point (71. § (1) c)): a long line: the words after it may be c)'s or the
     * paragraph's; both possible owners undetermined */
    t = "(1) Csoportos létszámcsökkentésnek minősül, ha a munkáltató a döntést megelőző félévre\n"
        "a) húsznál több munkavállaló esetén legalább tíz munkavállaló,\n"
        "b) háromszáz vagy annál több munkavállaló foglalkoztatása esetén legalább harminc "
        "munkavállaló\nmunkaviszonyát kívánja megszüntetni.\n";
    s = split(AP_K_PARAGRAPH, t);
    f = frag_of(&s, AP_K_POINT, "b");
    p1 = piece(&s, AP_K_PARAGRAPH, "1");
    const ap_piece *pb = piece(&s, AP_K_POINT, "b");
    EXPECT(f && f->evidence == AP_OWN_UNDECIDED && f->n == 2 && f->owner == UINT32_MAX,
           "71: undecided");
    EXPECT(pb && p1 && pb->own_top != UINT32_MAX && &s.p[pb->own_top] == p1 && pb->own_n == 2 &&
               p1->own_top != UINT32_MAX && p1->possible_close && !pb->possible_close,
           "71: b) and (1) possible owners");
    EXPECT(pb && span_is(t, f->span, "munkaviszonyát kívánja megszüntetni.\n") &&
               pb->text.e == strlen(t),
           "71: the words stay with b) in the split's reading");
    cik_ap_split_free(&A, &s);

    /* nested subpoints: the words after ab) may close a) or (1); ab) does not own them */
    t = "(1) A munkáltató\na) a következő adatokat:\naa) a nevét,\nab) a címét\nközli.\n";
    s = split(AP_K_PARAGRAPH, t);
    f = frag_of(&s, AP_K_SUBPOINT, "ab");
    const ap_piece *pa = piece(&s, AP_K_POINT, "a"), *pab = piece(&s, AP_K_SUBPOINT, "ab");
    p1 = piece(&s, AP_K_PARAGRAPH, "1");
    EXPECT(f && f->evidence == AP_OWN_BLOCK_BREAK && f->n == 2 && f->owner == UINT32_MAX,
           "nested: a block break, two possible closers");
    EXPECT(pab && pa && p1 && pab->own_top == UINT32_MAX &&
               span_is(t, pab->text, "ab) a címét\n") && span_is(t, pa->close, "közli.\n") &&
               &s.p[pa->own_top] == p1 && &s.p[p1->own_top] == p1 && pa->own_n == 2,
           "nested: a) and (1) possible owners, ab) established");
    cik_ap_split_free(&A, &s);

    /* closing words after a paragraph list in a section: a section's paragraphs have no
     * opening words above them, so the last paragraph owns its lines */
    t = "5. § (1) Az első bekezdés.\n(2) A második bekezdés\nfolytatódik.\n";
    s = split(AP_K_SECTION, t);
    f = frag_of(&s, AP_K_PARAGRAPH, "2");
    EXPECT(f && f->evidence == AP_OWN_NO_OPENING && f->n == 1 &&
               piece(&s, AP_K_PARAGRAPH, "2")->own_top == UINT32_MAX,
           "a section's last paragraph owns its words");
    cik_ap_split_free(&A, &s);
    /* ... unless the section has opening words: then a block break gives them to it */
    t = "5. § A szakasz szerint\n(1) az első,\n(2) a második\nalkalmazandó.\n";
    s = split(AP_K_SECTION, t);
    f = frag_of(&s, AP_K_PARAGRAPH, "2");
    EXPECT(f && f->evidence == AP_OWN_BLOCK_BREAK && f->n == 1 && f->owner == 0 &&
               span_is(t, s.p[0].close, "alkalmazandó.\n"),
           "a section's closing words");
    cik_ap_split_free(&A, &s);

    /* a short line, then an upper-case line: not established */
    t = "(1) A tag\na) írásban,\nb) szóban\nA tag felel.\n";
    s = split(AP_K_PARAGRAPH, t);
    f = frag_of(&s, AP_K_POINT, "b");
    EXPECT(f && f->evidence == AP_OWN_UNDECIDED && f->n == 2, "an upper-case line");
    cik_ap_split_free(&A, &s);
    /* split correction (A3 Phase 2.2): "részmunkaidő" is a compound, not the reference word
     * "rész", so 109. § (2) c) is a point and b) has no closing words */
    t = "(2) Arányosan kell alkalmazni, ha\na) évközben kezdődött,\nb) határozott időre vagy\n"
        "c) részmunkaidőre jött létre.\n";
    s = split(AP_K_PARAGRAPH, t);
    EXPECT(piece(&s, AP_K_POINT, "c") &&
               span_is(t, piece(&s, AP_K_POINT, "c")->text, "c) részmunkaidőre jött létre.\n"),
           "a compound after a label");
    f = frag_of(&s, AP_K_POINT, "b");
    EXPECT(!f && piece(&s, AP_K_POINT, "b")->own_top == UINT32_MAX, "b) is not a list end");
    cik_ap_split_free(&A, &s);
    /* the reference word itself, inflected, stays a reference */
    t = "(2) A tag\na) írásban,\nb) a 2. melléklet\nc) részében írt módon felel.\n";
    s = split(AP_K_PARAGRAPH, t);
    EXPECT(!piece(&s, AP_K_POINT, "c"), "\"c) részében\" is a reference");
    cik_ap_split_free(&A, &s);

    /* one-line payloads: no line evidence; a last point of one word has none */
    t = "(2) A tag a) levélben, b) szóban nyilatkozik.";
    s = split(AP_K_PARAGRAPH, t);
    f = frag_of(&s, AP_K_POINT, "b");
    EXPECT(f && f->evidence == AP_OWN_UNDECIDED && f->n == 2 &&
               span_is(t, f->span, "nyilatkozik.") && piece(&s, AP_K_POINT, "b")->own_n == 2 &&
               s.p[0].own_n == 2,
           "a one-line payload's closing words");
    cik_ap_split_free(&A, &s);
    t = "(2) A tag a) levélben, b) szóban.";
    s = split(AP_K_PARAGRAPH, t);
    f = frag_of(&s, AP_K_POINT, "b");
    EXPECT(f && f->evidence == AP_OWN_ONE_WORD && piece(&s, AP_K_POINT, "b")->own_top == UINT32_MAX,
           "a one-word last point");
    cik_ap_split_free(&A, &s);
}

/* A state from a section's split, as amend-apply loads a base, and the act around it. */
static void base_split(ap_state *st, const char *t) {
    cik_ap_state_init(&A, st);
    ap_split s = split(AP_K_ROOT, t);
    if (s.status != AP_SPLIT_OK) {
        fprintf(stderr, "base split: %s\n", s.why);
        exit(1);
    }
    ap_addr addr[64];
    for (size_t i = 0; i < s.n && i < 64; i++) {
        const ap_piece *p = &s.p[i];
        ap_addr x;
        memset(&x, 0, sizeof x);
        if (p->parent != UINT32_MAX && s.p[p->parent].kind >= AP_K_SECTION)
            x = addr[p->parent];
        if (p->kind != AP_K_ROOT) {
            x.s[x.n].kind = p->kind;
            memcpy(x.s[x.n].label, p->label, AP_LABEL_MAX);
            x.n++;
        }
        addr[i] = x;
        cik_ap_state_add(st, &x, AP_AWAITING, t + p->text.b, p->text.e - p->text.b, t + p->close.b,
                         p->close.e - p->close.b, NULL, 0, false);
    }
    for (size_t i = 0; i < s.n && i < 64; i++)
        if (s.p[i].own_top != UINT32_MAX)
            EXPECT(cik_ap_state_own(st, &addr[i], &addr[s.p[i].own_top], s.p[i].own_n) == CIK_OK,
                   "own");
    cik_ap_split_free(&A, &s);
}

/* The 71. § shape: a wrapped last point whose next line may be closing words. */
static const char *const OWN_BASE =
    "1. § (1) A munkáltató csoportos létszámcsökkentésnek minősülő döntést hoz, ha a félévre\n"
    "a) húsznál több munkavállaló esetén legalább tíz munkavállaló,\n"
    "b) háromszáz vagy annál több munkavállaló foglalkoztatása esetén legalább harminc "
    "munkavállaló\nmunkaviszonyát kívánja megszüntetni.\n(2) A második bekezdés.\n"
    "2. § A második szakasz.\n";

static void own_run(ap_state *st, uint32_t date) {
    base_split(st, OWN_BASE);
    ev(AP_OP_COMMENCE, "", NULL, NULL, ACT, 0);
    if (cik_ap_prepare(st, events, nev) != CIK_OK || cik_ap_run(st, events, nev, date) != CIK_OK) {
        fprintf(stderr, "run: %s\n", cik_last_error());
        exit(1);
    }
}

static void test_ownership_engine(void) {
    ap_state st;
    /* the possible owners undetermined, their existence determined; the sibling, the second
     * paragraph and the section's full text determined */
    own_run(&st, 21001231);
    const ap_node *p1 = U(&st, "§ 1 (1)"), *pb = U(&st, "§ 1 (1) b)"), *pa = U(&st, "§ 1 (1) a)");
    EXPECT(!pb->det && pb->ex && has_blk(pb, AP_B_OWNER, -1) && !p1->det && p1->ex &&
               has_blk(p1, AP_B_OWNER, -1),
           "the last point and its paragraph undetermined");
    EXPECT(pa->det && U(&st, "§ 1 (2)")->det && U(&st, "§ 1")->det, "the others determined");
    EXPECT(cik_ap_full_det(&st, p1) && cik_ap_full_det(&st, U(&st, "§ 1")) &&
               !cik_ap_full_det(&st, pb) && !cik_ap_subtree_det(&st, p1),
           "full texts: (1) and § 1 determined, b) not");
    cik_ap_state_free(&st);
    reset();
    /* a text change of a) applies; a text change of the paragraph's subtree is undecided */
    ev(AP_OP_REPLACE_TEXT, "§ 1 (1) a)", "húsznál", "tíznél", 21000101, 1);
    own_run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1) a)")->det && cik_ap_full_det(&st, U(&st, "§ 1 (1)")),
           "a sibling's change keeps the full text");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REPLACE_TEXT, "§ 1 (1)", "húsznál", "tíznél", 21000101, 1);
    own_run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 1 (1) a)"), AP_B_INPUT, -1) && !U(&st, "§ 1 (1) a)")->ex,
           "a whole-subtree change reads a disputed unit");
    cik_ap_state_free(&st);
    reset();
    ap_event *e = ev(AP_OP_REPLACE_TEXT, "§ 1 (1)", "megszüntetni", "x", 21000101, 1);
    e->scope = AP_SCOPE_CLOSING;
    own_run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 1 (1)"), AP_B_INPUT, -1), "closing words of a disputed unit");
    cik_ap_state_free(&st);
    reset();
    /* an insertion after the last point: where the words go depends on their owner */
    ev(AP_OP_INSERT, "§ 1 (1) c)", NULL, "c) új pont", 21000101, 1);
    own_run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 1 (1) c)"), AP_B_INPUT, -1), "an insertion under a disputed unit");
    cik_ap_state_free(&st);
    reset();
    /* a held change of a): the paragraph's full text undetermined */
    ev(AP_OP_REPLACE_TEXT, "§ 1 (1) a)", "húsznál", "tíznél", 21000101, 1)->certain = false;
    own_run(&st, 21001231);
    EXPECT(!cik_ap_full_det(&st, U(&st, "§ 1 (1)")), "a held sibling");
    cik_ap_state_free(&st);
    reset();
    /* the paragraph re-enacted with established closing words: everything resolved */
    ev(AP_OP_REENACT, "§ 1 (1)", NULL,
       "(1) A munkáltató döntést hoz, ha\na) egy,\nb) kettő\nmunkaviszonyát megszünteti.", 21000101,
       1);
    own_run(&st, 21001231);
    p1 = U(&st, "§ 1 (1)");
    pb = U(&st, "§ 1 (1) b)");
    EXPECT(p1->det && pb->det && p1->nhist == 1 && p1->hist[0].blk[0].kind == AP_B_OWNER &&
               text_is(&st, pb, "b) kettő\n"),
           "re-enactment of the parent resolves both");
    cik_ap_state_free(&st);
    reset();
    /* ... with a one-line payload whose closing words are disputed: existence only */
    ev(AP_OP_REENACT, "§ 1 (1)", NULL, "(1) A munkáltató döntést hoz, ha a) egy, b) kettő esetén.",
       21000101, 1);
    own_run(&st, 21001231);
    p1 = U(&st, "§ 1 (1)");
    pb = U(&st, "§ 1 (1) b)");
    EXPECT(!p1->det && p1->ex && !pb->det && pb->ex && U(&st, "§ 1 (1) a)")->det &&
               has_blk(pb, AP_B_OWNER, -1) && cik_ap_full_det(&st, p1),
           "a disputed payload: possible owners undetermined, the full text determined");
    cik_ap_state_free(&st);
    reset();
    /* the last point alone re-enacted: its own text resolved, the parent's not, and the
     * parent's full text no longer determined (the words may have gone with it) */
    ev(AP_OP_REENACT, "§ 1 (1) b)", NULL, "b) kettő", 21000101, 1);
    own_run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1) b)")->det && !U(&st, "§ 1 (1)")->det &&
               !cik_ap_full_det(&st, U(&st, "§ 1 (1)")),
           "the last point re-enacted alone");
    cik_ap_state_free(&st);
    reset();
    /* ... or repealed alone */
    ev(AP_OP_REPEAL, "§ 1 (1) b)", NULL, NULL, 21000101, 1);
    own_run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1) b)")->life == AP_REPEALED && !cik_ap_full_det(&st, U(&st, "§ 1 (1)")),
           "the last point repealed alone");
    cik_ap_state_free(&st);
    reset();
    /* the section repealed: every possible owner ended alike, the full text determined */
    ev(AP_OP_REPEAL, "§ 1", NULL, NULL, 21000101, 1);
    own_run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1) b)")->life == AP_REPEALED && cik_ap_full_det(&st, U(&st, "§ 1")),
           "the section repealed");
    cik_ap_state_free(&st);
    reset();
}

/* Ownership and payload boundaries together (A3 Phase 2.1 integration): a range re-enacted
 * by a one-line payload whose first paragraph has points and possible closing words that hold
 * a reference to the second paragraph. The boundary rule finds the two units (the reference is
 * not a unit start); inside the first, the ownership rule leaves its last point's words
 * disputed between the point and the paragraph; the paragraph's full text stays determined.
 * The targets are a list: a range's expansion reads its members' values, so a range over a
 * possible owner is held (uncertain input), a conservative limit of the C (below). */
static void test_payload_ownership(void) {
    ap_state st;
    targets(ev(AP_OP_REENACT, "§ 1 (1)", NULL,
               "(1) A munkáltató döntést hoz, ha a) egy, b) kettő a (2) bekezdés szerint esetén. "
               "(2) A második bekezdés új.",
               21000101, 1),
            "§ 1 (1)", "§ 1 (2)");
    own_run(&st, 21001231);
    const ap_node *p1 = U(&st, "§ 1 (1)"), *pb = U(&st, "§ 1 (1) b)"), *p2 = U(&st, "§ 1 (2)");
    EXPECT(p2->det && text_is(&st, p2, "(2) A második bekezdés új."),
           "the reference is not a unit boundary");
    EXPECT(!pb->det && pb->ex && has_blk(pb, AP_B_OWNER, -1) && !p1->det && p1->ex &&
               has_blk(p1, AP_B_OWNER, -1) && U(&st, "§ 1 (1) a)")->det,
           "the last point's words disputed inside the payload's first unit");
    EXPECT(cik_ap_full_det(&st, p1) && cik_ap_full_det(&st, U(&st, "§ 1")) &&
               !cik_ap_full_det(&st, pb),
           "the paragraph's and the section's full texts determined");
    cik_ap_state_free(&st);
    reset();
    /* the same as a range: the expansion reads the possible owner § 1 (1): held */
    range(ev(AP_OP_REENACT, "§ 1 (1)", NULL,
             "(1) A munkáltató döntést hoz, ha a) egy, b) kettő a (2) bekezdés szerint esetén. "
             "(2) A második bekezdés új.",
             21000101, 1),
          "§ 1 (1)", "§ 1 (2)");
    own_run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 1 (2)"), AP_B_INPUT, -1) && !U(&st, "§ 1 (2)")->det,
           "a range over a possible owner is held");
    cik_ap_state_free(&st);
    reset();
    /* the same payload with the closing words on their own line after a short line: the
     * paragraph owns them (established), nothing stays undetermined */
    targets(ev(AP_OP_REENACT, "§ 1 (1)", NULL,
               "(1) A munkáltató döntést hoz, ha\na) egy,\nb) kettő\na (2) bekezdés szerint "
               "esetén.\n(2) A második bekezdés új.",
               21000101, 1),
            "§ 1 (1)", "§ 1 (2)");
    own_run(&st, 21001231);
    p1 = U(&st, "§ 1 (1)");
    pb = U(&st, "§ 1 (1) b)");
    EXPECT(p1->det && pb->det && text_is(&st, pb, "b) kettő\n") &&
               text_is(&st, U(&st, "§ 1 (2)"), "(2) A második bekezdés új."),
           "established closing words with a reference in them");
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

/* ---- per-section commencement (A3 Phase 2.2) -------------------------------------------- */

#define ACT2 21000101u

static void set_except(ap_event *e, const char *a, const char *b) {
    e->nexcept = b ? 2 : 1;
    e->except = cik_calloc(&A, e->nexcept, sizeof *e->except);
    e->except[0] = AD(a);
    if (b)
        e->except[1] = AD(b);
}

/* The act's general commencement on ACT with exceptions (exc, exc2), the events so far, by a
 * date. */
static void crun(ap_state *st, uint32_t date, const char *exc, const char *exc2) {
    base(st);
    ap_event *g = ev(AP_OP_COMMENCE, "", NULL, NULL, ACT, 0);
    if (exc)
        set_except(g, exc, exc2);
    if (cik_ap_prepare(st, events, nev) != CIK_OK || cik_ap_run(st, events, nev, date) != CIK_OK) {
        fprintf(stderr, "crun: %s\n", cik_last_error());
        exit(1);
    }
}

static uint8_t life_on(uint32_t date, const char *exc, const char *unit) {
    ap_state st;
    size_t keep = nev;
    crun(&st, date, exc, NULL);
    uint8_t l = U(&st, unit)->life;
    cik_ap_state_free(&st);
    cik_ap_event_free(&A, &events[keep]); /* the general commencement crun added */
    nev = keep;
    return l;
}

/* Permanent controls of the pre-commencement reading (A3 Phase 2.2 integration; Lean
 * precommence_awaiting, precommence_no_resurrection, fcov_keeps_force_open,
 * held_commence_force_open). § 2 is excepted from the act's commencement on ACT and commences
 * on its own on ACT2. */
static void test_precommence_controls(void) {
    static const uint32_t before[] = {20990701u, 20990702u, 20991001u, 20991231u};
    ap_state st;
    /* 1. a pre-commencement wording change never brings the unit into force before its own
     * commencement: awaiting on every day before ACT2, in force from ACT2 */
    for (int k = 0; k < 5; k++) {
        ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, ACT2, 1);
        ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "kettedik", 20990701u, 2)->pre = true;
        crun(&st, k < 4 ? before[k] : ACT2, "§ 2", NULL);
        const ap_node *u = U(&st, "§ 2");
        EXPECT(u->det && u->wd && text_is(&st, u, "2. § A kettedik szakasz.\n") &&
                   u->life == (k < 4 ? AP_AWAITING : AP_IN_FORCE),
               "a pre-commencement change: wording established, in force only from ACT2 (%d)", k);
        cik_ap_state_free(&st);
        reset();
    }
    /* 2. no resurrection: § 2 repealed before it commenced (never commenced); a later
     * pre-commencement change is refused and § 2 never enters into force */
    ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, ACT2, 1);
    ev(AP_OP_REPEAL, "§ 2", NULL, NULL, 20990801u, 2);
    ap_event *c = ev(AP_OP_REENACT, "§ 2", NULL, "2. § Új szöveg.", 20991001u, 3);
    c->pre = true;
    crun(&st, 21001231u, "§ 2", NULL);
    EXPECT(U(&st, "§ 2")->life == AP_NEVER && has_blk(U(&st, "§ 2"), AP_B_REFUSED, AP_R_STATE),
           "a pre-commencement change cannot undo a repeal (never commenced, refused)");
    cik_ap_state_free(&st);
    reset();
    /* 3. under an unresolved commencement (date-only doubt) a pre-commencement change sets the
     * wording, and the entry into force stays undetermined */
    ap_event *f = ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, 0, 1);
    f->prom = 20990801u;
    f->certain = false;
    f->force_only = true;
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "kettedik", 20991001u, 2)->pre = true;
    crun(&st, 21001231u, "§ 2", NULL);
    EXPECT(!U(&st, "§ 2")->ex && !U(&st, "§ 2")->det && cik_ap_force_open(&st, U(&st, "§ 2")) &&
               U(&st, "§ 2")->life != AP_IN_FORCE,
           "a pre-commencement change under an unresolved commencement: entry into force open");
    cik_ap_state_free(&st);
    reset();
    /* 4. operation-level doubt (adversarial): a held commencement, dated, with a content-only
     * claim, never determines the lifecycle of what it reaches */
    ap_event *h = ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, ACT2, 1);
    h->certain = false;
    h->content_only = true;
    crun(&st, 21001231u, "§ 2", NULL);
    EXPECT(!U(&st, "§ 2")->ex && !U(&st, "§ 2")->det && has_blk(U(&st, "§ 2"), AP_B_HELD, -1),
           "a held commencement leaves the lifecycle undetermined");
    cik_ap_state_free(&st);
    reset();
}

static void test_commencement(void) {
    /* a general commencement with an exception, and the excepted unit's own later commencement:
     * the day before, of and after each date (the date itself inclusive) */
    ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, ACT2, 1);
    static const uint32_t days[] = {20990630, ACT, 20990702, 20991231, ACT2, 21000102};
    static const uint8_t s2[] = {AP_AWAITING, AP_AWAITING, AP_AWAITING,
                                 AP_AWAITING, AP_IN_FORCE, AP_IN_FORCE};
    static const uint8_t s1[] = {AP_AWAITING, AP_IN_FORCE, AP_IN_FORCE,
                                 AP_IN_FORCE, AP_IN_FORCE, AP_IN_FORCE};
    for (int k = 0; k < 6; k++) {
        EXPECT(life_on(days[k], "§ 2", "§ 2") == s2[k], "§ 2 on day %d", k);
        EXPECT(life_on(days[k], "§ 2", "§ 1 (2) a)") == s1[k], "§ 1 (2) a) on day %d", k);
        EXPECT(life_on(days[k], "§ 2", "§ 3") == s1[k], "§ 3 on day %d", k);
    }
    reset();
    /* an exception of a paragraph keeps only it (and its points) back */
    ap_state st;
    crun(&st, ACT, "§ 1 (2)", NULL);
    EXPECT(U(&st, "§ 1")->life == AP_IN_FORCE && U(&st, "§ 1 (1)")->life == AP_IN_FORCE &&
               U(&st, "§ 1 (2)")->life == AP_AWAITING &&
               U(&st, "§ 1 (2) b)")->life == AP_AWAITING && U(&st, "§ 1 (2)")->det &&
               U(&st, "§ 1 (2)")->wd,
           "a paragraph's exception");
    cik_ap_state_free(&st);
    reset();
    /* a change before the excepted unit commences: wording changed, not in force; then in force
     * with it. Without the exception the same change is refused (state). */
    ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, ACT2, 1);
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "kettedik", 20991001, 2)->pre = true;
    crun(&st, 20991001, "§ 2", NULL);
    EXPECT(U(&st, "§ 2")->life == AP_AWAITING && U(&st, "§ 2")->det &&
               text_is(&st, U(&st, "§ 2"), "2. § A kettedik szakasz.\n"),
           "a pre-commencement change of an excepted unit");
    cik_ap_state_free(&st);
    nev--;
    cik_ap_event_free(&A, &events[nev]);
    crun(&st, ACT2, "§ 2", NULL);
    EXPECT(U(&st, "§ 2")->life == AP_IN_FORCE && U(&st, "§ 2")->det &&
               text_is(&st, U(&st, "§ 2"), "2. § A kettedik szakasz.\n"),
           "the excepted unit commences with the changed wording");
    cik_ap_state_free(&st);
    nev--;
    cik_ap_event_free(&A, &events[nev]);
    crun(&st, ACT2, NULL, NULL);
    EXPECT(has_blk(U(&st, "§ 2"), AP_B_REFUSED, AP_R_STATE),
           "pre-commencement change of a unit in force");
    cik_ap_state_free(&st);
    reset();
    /* a repeal before commencement: never commenced; its own commencement is no refusal */
    ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, ACT2, 1);
    ev(AP_OP_REPEAL, "§ 2", NULL, NULL, 20991001, 2);
    crun(&st, 21000102, "§ 2", NULL);
    EXPECT(U(&st, "§ 2")->life == AP_NEVER && U(&st, "§ 2")->det && U(&st, "§ 2")->nblk == 0,
           "repealed before commencement: never commenced");
    cik_ap_state_free(&st);
    reset();
    /* a replacement before commencement commences with the replaced unit */
    ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, ACT2, 1);
    ev(AP_OP_REENACT, "§ 2", NULL, "2. § Az új második szakasz.", 20991001, 2)->pre = true;
    crun(&st, 20991231, "§ 2", NULL);
    {
        char tb[256];
        size_t tn = cik_ap_render(&st, U(&st, "§ 2"), tb, sizeof tb);
        EXPECT(U(&st, "§ 2")->life == AP_AWAITING && U(&st, "§ 2")->det &&
                   text_is(&st, U(&st, "§ 2"), "2. § Az új második szakasz."),
               "a replacement before commencement awaits it: life %u det %d nblk %u text %.*s",
               U(&st, "§ 2")->life, U(&st, "§ 2")->det, U(&st, "§ 2")->nblk, (int)tn, tb);
    }
    cik_ap_state_free(&st);
    nev--;
    cik_ap_event_free(&A, &events[nev]);
    crun(&st, ACT2, "§ 2", NULL);
    EXPECT(U(&st, "§ 2")->life == AP_IN_FORCE && U(&st, "§ 2")->det, "the replacement commences");
    cik_ap_state_free(&st);
    reset();
    /* a commencement of unresolved date whose doubt is the date only: from its promulgation the
     * excepted unit's entry into force is unknown (time open), its wording known; nothing else
     * changes. With an operation-level doubt its wording is lost too. */
    for (int fo = 1; fo >= 0; fo--) {
        ap_event *e = ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, 0, 1);
        e->prom = ACT2;
        e->certain = false;
        e->force_only = fo;
        crun(&st, 20991231, "§ 2", NULL);
        EXPECT(U(&st, "§ 2")->det && U(&st, "§ 2")->ex && !cik_ap_force_open(&st, U(&st, "§ 2")),
               "before the earliest date nothing changes (%d)", fo);
        cik_ap_state_free(&st);
        nev--;
        cik_ap_event_free(&A, &events[nev]);
        crun(&st, ACT2, "§ 2", NULL);
        const ap_node *u = U(&st, "§ 2");
        ap_status ts;
        cik_ap_status(&st, u, NULL, 0, ACT2, &ts);
        EXPECT(!u->det && !u->ex && u->wd == (fo == 1) && !ts.t && u->life == AP_AWAITING,
               "an unresolved commencement (force only %d): det %d ex %d wd %d t %d", fo, u->det,
               u->ex, u->wd, ts.t);
        EXPECT(cik_ap_force_open(&st, u) == (fo == 1), "force open (%d)", fo);
        EXPECT(U(&st, "§ 1")->det && U(&st, "§ 3")->det && U(&st, "§ 1")->life == AP_IN_FORCE &&
                   !cik_ap_time_open(&st, U(&st, "§ 3")),
               "an unresolved commencement reaches nothing else (%d)", fo);
        cik_ap_state_free(&st);
        reset();
    }
    /* an unresolved general commencement with an exception: exactly its reach */
    base(&st);
    ap_event *g = ev(AP_OP_COMMENCE, "", NULL, NULL, 0, 0);
    g->prom = ACT;
    g->certain = false;
    g->force_only = true;
    set_except(g, "§ 2", NULL);
    if (cik_ap_prepare(&st, events, nev) != CIK_OK || cik_ap_run(&st, events, nev, ACT) != CIK_OK)
        exit(1);
    EXPECT(U(&st, "§ 2")->det && U(&st, "§ 2")->ex && !cik_ap_time_open(&st, U(&st, "§ 2")),
           "the excepted unit is untouched");
    EXPECT(!U(&st, "§ 1 (1)")->ex && U(&st, "§ 1 (1)")->wd &&
               cik_ap_time_open(&st, U(&st, "§ 1 (1)")) && !U(&st, "")->ex && U(&st, "")->wd,
           "the reach's wording known, its entry into force not");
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
    setb(&e->ctx_open, "A tag");
    setb(&e->ctx_close, "nyilatkozik.");
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (2) a)")->det && U(&st, "§ 1 (2) a)")->nnote == 0, "context holds");
    cik_ap_state_free(&st);
    reset();
    /* no unrestricted white-space normalisation (A3 Phase 2.3 cgran): extra spaces refuse */
    e = ev(AP_OP_REPLACE_TEXT, "§ 1 (2) a)", "írásban", "levélben", 21000101, 1);
    e->has_ctx_open = true;
    setb(&e->ctx_open, "A   tag");
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (2) a)")->det, "collapsed spaces are no context");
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

/* The last change a unit records: its type and lifecycle after. */
static const ap_chg *last_chg(const ap_node *u) {
    return u->nchg ? &u->chg[u->nchg - 1] : NULL;
}

/* Layout-equivalent occurrences (A3 Phase 2.3, formal/match): a line wrap where the words have
 * a space matches; a break next to a hyphen or dash, a blank line, or a deleted space never
 * does; several admissible occurrences of a single-occurrence operation are refused; an
 * every-occurrence operation replaces them all; the byte-exact behaviour is kept otherwise. */
/* The context check's comparison (A3 Phase 2.3 cgran): the layout equivalence and the
 * rendering's trailing terminator, no other white-space tolerance. */
static void test_ctx_match(void) {
    const char *t = "A munkaviszony\nmegsz\xC5\xB1nik\na) a munkav\xC3\xA1llal\xC3\xB3 "
                    "hal\xC3\xA1l\xC3\xA1val.\n";
    size_t n = strlen(t);
    EXPECT(cik_ap_ctx_match(t, n, "A munkaviszony", 14, false), "opening, byte for byte");
    EXPECT(cik_ap_ctx_match(t, n, "A munkaviszony megsz\xC5\xB1nik", 22, false),
           "opening across a wrap");
    EXPECT(cik_ap_ctx_match(t, n, "hal\xC3\xA1l\xC3\xA1val.", 12, true),
           "closing before the terminator");
    EXPECT(!cik_ap_ctx_match(t, n, "A  munkaviszony", 15, false),
           "a doubled space is not collapsed");
    EXPECT(!cik_ap_ctx_match(t, n, " A munkaviszony", 15, false),
           "leading white space is not skipped");
    EXPECT(!cik_ap_ctx_match(t, n, "Amunkaviszony", 13, false), "no white space is deleted");
    EXPECT(!cik_ap_ctx_match(t, n, "hal\xC3\xA1l\xC3\xA1val. ", 13, true),
           "the words' own trailing space counts");
    const char *u = "a\n\nb c";
    EXPECT(!cik_ap_ctx_match(u, strlen(u), "a b", 3, false), "a blank line is no word space");
    const char *v = "munka-\nv\xC3\xA1llal\xC3\xB3";
    EXPECT(!cik_ap_ctx_match(v, strlen(v), "munka- v\xC3\xA1llal\xC3\xB3", 14, false),
           "a hyphen keeps its line break");
    EXPECT(!cik_ap_ctx_match(t, 3, "A munkaviszony", 14, false), "longer than the text");
    EXPECT(cik_ap_ctx_match(t, n, "", 0, true), "empty words");
}

static void test_layout(void) {
    ap_occ r;
    const char *t = "A munkaerő-\nkölcsönzés és a második\nszakasz";
    cik_ap_occ(t, strlen(t), "második szakasz", 16, &r);
    EXPECT(r.ex == 0 && r.ex_pos == 0 && r.eq_pos == 1 && cik_ap_occ_layout(&r) &&
               cik_ap_occ_ok(&r, false),
           "a wrap matches a space");
    cik_ap_occ(t, strlen(t), "munkaerő- kölcsönzés", 21, &r);
    EXPECT(r.eq_pos == 0, "a hyphen keeps its line break");
    cik_ap_occ(t, strlen(t), "munkaerő-kölcsönzés", 20, &r);
    EXPECT(r.eq_pos == 0, "no soft wrap without evidence");
    t = "x \xE2\x80\x93\na";
    cik_ap_occ(t, strlen(t), "x \xE2\x80\x93 a", 7, &r);
    EXPECT(r.eq_pos == 0, "a dash keeps its line break");
    t = "a\n\nb ab";
    cik_ap_occ(t, strlen(t), "a b", 3, &r);
    EXPECT(r.eq_pos == 0, "a blank line is no word space, nor a missing space");
    t = "a b a\nb";
    cik_ap_occ(t, strlen(t), "a b", 3, &r);
    EXPECT(r.ex == 1 && r.ex_pos == 1 && r.eq_pos == 2 && !cik_ap_occ_ok(&r, false) &&
               cik_ap_occ_ok(&r, true),
           "two admissible occurrences: one required, every one allowed");
    size_t st0[4];
    EXPECT(cik_ap_occ_starts(t, strlen(t), "a b", 3, true, st0, 4) == 2 && st0[0] == 0 &&
               st0[1] == 4,
           "the starts are the original offsets");
    t = "aaa";
    cik_ap_occ(t, 3, "aa", 2, &r);
    EXPECT(!cik_ap_occ_layout(&r) && r.ex == 1 && cik_ap_occ_ok(&r, false),
           "byte-exact overlaps as before");
    char u[16];
    size_t map[16], evo[1] = {1};
    size_t un = cik_ap_unwrap("a-\nb x-\ny", 9, evo, 1, u, map);
    EXPECT(un == 7 && !memcmp(u, "ab x-\ny", 7) && map[1] == 3 && map[2] == 4,
           "an evidenced soft wrap is removed, with its offsets kept");

    /* the engine */
    sec2 = "2. § A második\nszakasz és a második szakasz.\n";
    ap_state st;
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második szakasz", "harmadik rész", 21000101, 1);
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "§ 2"), AP_B_REFUSED, AP_R_OCCURRENCE),
           "one byte-exact and one wrapped occurrence: refused");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második szakasz", "harmadik rész", 21000101, 1)->all = true;
    run(&st, 21001231);
    EXPECT(U(&st, "§ 2")->det &&
               text_is(&st, U(&st, "§ 2"), "2. § A harmadik rész és a harmadik rész.\n") &&
               last_chg(U(&st, "§ 2")) && last_chg(U(&st, "§ 2"))->layout,
           "every occurrence: both replaced, the change marked");
    cik_ap_state_free(&st);
    reset();
    sec2 = "2. § A második\nszakasz.\n";
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második szakasz", "harmadik rész", 21000101, 1);
    ap_laylog lg = {NULL, 0, 0, false};
    base(&st);
    st.laylog = &lg;
    ev(AP_OP_COMMENCE, "", NULL, NULL, ACT, 0);
    EXPECT(cik_ap_prepare(&st, events, nev) == CIK_OK &&
               cik_ap_run(&st, events, nev, 21001231) == CIK_OK,
           "layout run");
    EXPECT(U(&st, "§ 2")->det && text_is(&st, U(&st, "§ 2"), "2. § A harmadik rész.\n"),
           "a single wrapped occurrence applies");
    EXPECT(lg.n >= 1 && lg.r[0].occ.ex_pos == 0 && lg.r[0].occ.eq_pos == 1 && lg.r[0].ok,
           "the differing counts are recorded");
    cik_ap_laylog_free(&A, &lg);
    cik_ap_state_free(&st);
    reset();
    sec2 = "2. § A második szakasz.\n";
}

/* Destructive scope (A3 Phase 2.1): text-level types never end a unit; a unit-level type with
 * words, or a text type without them, is refused (`scope`), never executed at another level. */
static void test_types(void) {
    /* the table is total and one to one */
    for (uint8_t k = 0; k < AP_OP_KINDS; k++) {
        EXPECT(strcmp(cik_ap_op_name(k), "?") != 0 && strcmp(cik_ap_op_type(k), "?") != 0,
               "type %u named", k);
        for (uint8_t q = 0; q < k; q++)
            EXPECT(strcmp(cik_ap_op_name(k), cik_ap_op_name(q)) != 0 &&
                       strcmp(cik_ap_op_type(k), cik_ap_op_type(q)) != 0,
                   "types %u and %u distinct", k, q);
    }
    EXPECT(cik_ap_op_class(AP_OP_ANNUL_TEXT) == AP_CL_TEXT &&
               cik_ap_op_class(AP_OP_REPEAL_TEXT) == AP_CL_TEXT &&
               cik_ap_op_class(AP_OP_ANNUL) == AP_CL_END &&
               cik_ap_op_class(AP_OP_REPEAL) == AP_CL_END &&
               cik_ap_op_class(AP_OP_UNKNOWN) == AP_CL_NONE && cik_ap_op_class(200) == AP_CL_NONE,
           "classes");
    EXPECT(!strcmp(cik_ap_refusal_name(AP_R_SCOPE), "scope"), "refusal name");
    /* AnnulText: the words go, exactly once; the unit stays in force; the change names it */
    ev(AP_OP_ANNUL_TEXT, "§ 1 (1)", " Ez a második mondat.", NULL, 21000101, 1);
    ap_state st;
    run(&st, 21001231);
    const ap_node *u = U(&st, "§ 1 (1)");
    EXPECT(u->det && u->life == AP_IN_FORCE && text_is(&st, u, "(1) Az első szabály szövege.\n") &&
               last_chg(u) && last_chg(u)->op == AP_OP_ANNUL_TEXT && last_chg(u)->text &&
               last_chg(u)->life_from == AP_IN_FORCE && last_chg(u)->life_to == AP_IN_FORCE,
           "annul text: words removed, unit in force, type recorded");
    cik_ap_state_free(&st);
    reset();
    /* the same textual effect as DeleteText, a distinct type in the provenance */
    ev(AP_OP_REPEAL_TEXT, "§ 1 (1)", " Ez a második mondat.", NULL, 21000101, 1);
    run(&st, 21001231);
    u = U(&st, "§ 1 (1)");
    EXPECT(u->life == AP_IN_FORCE && text_is(&st, u, "(1) Az első szabály szövege.\n") &&
               last_chg(u) && last_chg(u)->op == AP_OP_REPEAL_TEXT,
           "delete text: same text, its own type");
    cik_ap_state_free(&st);
    reset();
    /* AnnulText in a sentence scope; no occurrence is refused */
    ap_event *e = ev(AP_OP_ANNUL_TEXT, "§ 1 (1)", " második", NULL, 21000101, 1);
    e->scope = AP_SCOPE_SENTENCE;
    e->sentence = 2;
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1)")->life == AP_IN_FORCE &&
               text_is(&st, U(&st, "§ 1 (1)"), "(1) Az első szabály szövege. Ez a mondat.\n"),
           "annul text in sentence 2");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_ANNUL_TEXT, "§ 1 (1)", "nincs ilyen", NULL, 21000101, 1);
    refusal("§ 1 (1)", AP_R_OCCURRENCE, "annul text: no occurrence");
    /* AnnulUnit ends the subtree, each unit's change names it */
    ev(AP_OP_ANNUL, "§ 1 (2)", NULL, NULL, 21000101, 1);
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (2)")->life == AP_REPEALED && U(&st, "§ 1 (2) b)")->life == AP_REPEALED &&
               last_chg(U(&st, "§ 1 (2) b)"))->op == AP_OP_ANNUL &&
               U(&st, "§ 1 (1)")->life == AP_IN_FORCE && U(&st, "§ 1")->life == AP_IN_FORCE,
           "annul unit: the subtree only");
    cik_ap_state_free(&st);
    reset();
    /* ambiguous combinations: refused `scope`, the unit stays in force (uncertain) */
    ev(AP_OP_ANNUL, "§ 1 (1)", "második", NULL, 21000101, 1);
    refusal("§ 1 (1)", AP_R_SCOPE, "annul unit with words");
    ev(AP_OP_REPEAL, "§ 1 (1)", "második", NULL, 21000101, 1);
    refusal("§ 1 (1)", AP_R_SCOPE, "repeal unit with words");
    ev(AP_OP_REPEAL, "§ 1 (1)", NULL, NULL, 21000101, 1)->scope = AP_SCOPE_SENTENCE;
    refusal("§ 1 (1)", AP_R_SCOPE, "repeal unit with a sentence scope");
    ev(AP_OP_ANNUL_TEXT, "§ 1 (1)", NULL, NULL, 21000101, 1);
    refusal("§ 1 (1)", AP_R_SCOPE, "annul text without words");
    ev(AP_OP_REPEAL_TEXT, "§ 1 (1)", NULL, NULL, 21000101, 1);
    refusal("§ 1 (1)", AP_R_SCOPE, "delete text without words");
    ev(AP_OP_UNKNOWN, "§ 1 (1)", NULL, NULL, 21000101, 1);
    refusal("§ 1 (1)", AP_R_SCOPE, "a certain unknown");
    ev(AP_OP_ANNUL, "§ 1 (1)", "második", NULL, 21000101, 1);
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1)")->life == AP_IN_FORCE && U(&st, "§ 1 (1)")->nchg == 1 &&
               U(&st, "§ 1 (1)")->chg[0].op == AP_OP_COMMENCE,
           "a refused annulment changes nothing");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_UNKNOWN, "§ 2", NULL, NULL, 21000101, 1)->certain = false;
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 2")->det && has_blk(U(&st, "§ 2"), AP_B_HELD, -1) &&
               U(&st, "§ 2")->life == AP_IN_FORCE,
           "a held unknown: uncertain, nothing applied");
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

/* Same-day order (A3 Phase 2.3): the order key decides nothing; an established precedence does. */
static void test_order(void) {
    ap_state st;
    /* the shape of Mt. § 128 on 2020-01-01: the undivided § 2 re-enacted with (1) and (2) by one
     * instrument, supplemented with (3) the same day by another, ranked first in the key */
    ev(AP_OP_REENACT, "§ 2", NULL, "2. § (1) Az első. (2) A második.", 21000101, 2);
    ev(AP_OP_INSERT, "§ 2 (3)", NULL, "(3) A harmadik.", 21000101, 1);
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 2 (3)")->det && has_blk(U(&st, "§ 2 (3)"), AP_B_CONFLICT, -1) &&
               U(&st, "§ 2 (1)")->det && U(&st, "§ 2")->det,
           "same day, no precedence: (3) uncertain, § 2 and (1) determined");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REENACT, "§ 2", NULL, "2. § (1) Az első. (2) A második.", 21000101, 2);
    ap_event *s = ev(AP_OP_INSERT, "§ 2 (3)", NULL, "(3) A harmadik.", 21000101, 1);
    s->after = cik_calloc(&A, 1, sizeof *s->after);
    s->after[0] = 100; /* the re-enactment's group */
    s->nafter = 1;
    run(&st, 21001231);
    EXPECT(U(&st, "§ 2 (3)")->det && U(&st, "§ 2 (3)")->life == AP_IN_FORCE &&
               text_is(&st, U(&st, "§ 2 (3)"), "(3) A harmadik."),
           "same day, the supplement follows the division: (3) determined in force");
    cik_ap_state_free(&st);
    reset();
    /* one instrument, two instructions that do not commute: its provision order is no evidence */
    ev(AP_OP_REPLACE_TEXT, "§ 3", "harmadik", "negyedik", 21000101, 1);
    ev(AP_OP_REPLACE_TEXT, "§ 3", "harmadik", "ötödik", 21000101, 1);
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 3")->det && has_blk(U(&st, "§ 3"), AP_B_CONFLICT, -1),
           "one instrument, non-commuting instructions: uncertain");
    cik_ap_state_free(&st);
    reset();
    /* a contradictory precedence admits every order */
    ap_event *x = ev(AP_OP_REPLACE_TEXT, "§ 3", "harmadik", "negyedik", 21000101, 1);
    ap_event *y = ev(AP_OP_REPLACE_TEXT, "§ 3", "harmadik", "ötödik", 21000101, 2);
    x->after = cik_calloc(&A, 1, sizeof *x->after);
    x->after[0] = 101;
    x->nafter = 1;
    y->after = cik_calloc(&A, 1, sizeof *y->after);
    y->after[0] = 100;
    y->nafter = 1;
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 3")->det && has_blk(U(&st, "§ 3"), AP_B_CONFLICT, -1),
           "a contradictory precedence: every order, uncertain");
    cik_ap_state_free(&st);
    reset();
}

/* ---- the orders of one instruction's operations (A3 Phase 2.3, iorder) -------------------- */

static const char *const IORD_BASE =
    "1. § (1) A munkavállaló személyhez fűződő joga akkor korlátozható, ha szükséges. A "
    "személyhez fűződő jog korlátozásáról tájékoztatni kell.\n(2) Második bekezdés.\n"
    "2. § A munkáltató a személyhez fűződő jogát tiszteli.\n";

static void iord_run(ap_state *st, uint32_t date) {
    base_split(st, IORD_BASE);
    ev(AP_OP_COMMENCE, "", NULL, NULL, ACT, 0);
    if (cik_ap_prepare(st, events, nev) != CIK_OK || cik_ap_run(st, events, nev, date) != CIK_OK) {
        fprintf(stderr, "run: %s\n", cik_last_error());
        exit(1);
    }
}

/* One instruction's operation: group 500, every one at position 7 unless pos is given. */
static ap_event *iop(const char *target, const char *old, const char *new_, uint32_t pos) {
    ap_event *e = ev(AP_OP_REPLACE_TEXT, target, old, new_, 21000101, 1);
    e->group = 500;
    e->pos[0] = pos;
    return e;
}

/* The § 9 (2) operations (TV/2013/252 § 175 (34) a)) and a change of 2. §, in the order ord. */
static const char *const IORD_OPS[4][3] = {
    {"§ 1 (1)", "személyhez fűződő joga", "személyiségi joga"},
    {"§ 1 (1)", "személyhez fűződő jog", "személyiségi jog"},
    {"§ 2", "személyhez fűződő jogát", "személyiségi jogát"},
    {"§ 2", "A munkáltató", "A munkáltató mindenkor"}};

/* A node's report with its blockers by kind, code and the named event's old words (ids follow
 * the input order, so they are compared by content). */
static void iord_report(const ap_state *st, char *out, size_t cap) {
    size_t n = 0;
    for (size_t i = 0; i < st->n && n < cap; i++) {
        const ap_node *u = &st->node[i];
        int w = snprintf(out + n, cap - n, "%u%u%u%u|%.*s|%.*s|", u->det, u->ex, u->wd, u->life,
                         (int)u->text.n, u->text.p ? u->text.p : "", (int)u->close.n,
                         u->close.p ? u->close.p : "");
        n += w > 0 ? (size_t)w : 0;
        for (uint32_t k = 0; k < u->nblk && n < cap; k++) {
            const ap_blk *b = &u->blk[k];
            const ap_event *e = b->ev < nev ? &events[b->ev] : NULL;
            w = snprintf(out + n, cap - n, "[%u %u %.*s]", b->kind, b->code, e ? (int)e->old.n : 0,
                         e && e->old.p ? e->old.p : "");
            n += w > 0 ? (size_t)w : 0;
        }
        if (n < cap)
            out[n++] = '\n';
    }
    out[n < cap ? n : cap - 1] = '\0';
}

/* One instruction's deletion of words: group 500, at position 7. */
static ap_event *idel(const char *target, const char *old) {
    ap_event *e = ev(AP_OP_REPEAL_TEXT, target, old, NULL, 21000101, 1);
    e->group = 500;
    e->pos[0] = 7;
    return e;
}

static void test_iorder(void) {
    ap_state st;
    /* the shape of Mt. § 9 (2) with the deletion of "joga " in the same instruction (a deletion
     * keeps the order treatment): the replacements (one simultaneous substitution) first, both
     * apply and "joga " occurs once; the deletion first, "személyhez fűződő joga" is gone and the
     * substitution is refused; the orders disagree */
    for (int r = 0; r < 2; r++) {
        if (r)
            idel("§ 1 (1)", "joga ");
        iop("§ 1 (1)", IORD_OPS[r][1], IORD_OPS[r][2], 7);
        iop("§ 1 (1)", IORD_OPS[1 - r][1], IORD_OPS[1 - r][2], 7);
        if (!r)
            idel("§ 1 (1)", "joga ");
        iord_run(&st, 21001231);
        const ap_node *p = U(&st, "§ 1 (1)");
        EXPECT(!p->det && !p->wd && p->ex && has_blk(p, AP_B_IORDER, -1) && U(&st, "§ 2")->det,
               "a substitution and a deletion disagreeing (input order %d): (1) undetermined, "
               "existence kept, typed; 2. § untouched",
               r);
        cik_ap_state_free(&st);
        reset();
    }
    /* two changes of (1) that commute: every order agrees, determined */
    iop("§ 1 (1)", "A munkavállaló", "A dolgozó", 7);
    iop("§ 1 (1)", "akkor korlátozható", "csak akkor korlátozható", 7);
    iord_run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1)")->det && !has_blk(U(&st, "§ 1 (1)"), AP_B_IORDER, -1) &&
               text_is(&st, U(&st, "§ 1 (1)"),
                       "(1) A dolgozó személyhez fűződő joga csak akkor korlátozható, ha "
                       "szükséges. A személyhez fűződő jog korlátozásáról tájékoztatni kell.\n"),
           "one instruction, commuting changes: a consensus, determined");
    cik_ap_state_free(&st);
    reset();
    /* a refused substitution (overlapping words) and a change of 2. § in one instruction:
     * atomic, so 2. § is uncertain too, in every order */
    iop("§ 1 (1)", "személyhez fűződő joga", "személyiségi joga", 7);
    iop("§ 1 (1)", "fűződő joga akkor", "fűződő joga csak akkor", 7);
    iop("§ 2", IORD_OPS[2][1], IORD_OPS[2][2], 7);
    iord_run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (1)")->det && !U(&st, "§ 2")->det &&
               has_blk(U(&st, "§ 2"), AP_B_REFUSED, AP_R_OCCURRENCE),
           "one atomic instruction: a refused substitution reaches every target");
    cik_ap_state_free(&st);
    reset();
    /* eight deletions in one paragraph: 8! orders, more than the bound: refused, fail closed */
    static const char *const w8[8] = {"A ",     "munkavállaló ",  "személyhez ", "joga ",
                                      "akkor ", "korlátozható, ", "ha ",         "szükséges. "};
    for (int k = 0; k < 8; k++)
        idel("§ 1 (1)", w8[k]);
    iord_run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (1)")->det && !U(&st, "§ 1 (1)")->ex &&
               has_blk(U(&st, "§ 1 (1)"), AP_B_REFUSED, AP_R_ORDER),
           "above the bound: refused `order`, nothing determined");
    cik_ap_state_free(&st);
    reset();
    /* the input order is no evidence: every permutation of the input of four operations (the
     * shape, two changes of 2. §; all at one position, or each at its own) reports the same */
    static const int perm4[24][4] = {
        {0, 1, 2, 3}, {0, 1, 3, 2}, {0, 2, 1, 3}, {0, 2, 3, 1}, {0, 3, 1, 2}, {0, 3, 2, 1},
        {1, 0, 2, 3}, {1, 0, 3, 2}, {1, 2, 0, 3}, {1, 2, 3, 0}, {1, 3, 0, 2}, {1, 3, 2, 0},
        {2, 0, 1, 3}, {2, 0, 3, 1}, {2, 1, 0, 3}, {2, 1, 3, 0}, {2, 3, 0, 1}, {2, 3, 1, 0},
        {3, 0, 1, 2}, {3, 0, 2, 1}, {3, 1, 0, 2}, {3, 1, 2, 0}, {3, 2, 0, 1}, {3, 2, 1, 0}};
    static char first[8192], now[8192];
    for (int tie = 0; tie < 2; tie++)
        for (int q = 0; q < 24; q++) {
            for (int j = 0; j < 4; j++) {
                int o = perm4[q][j];
                iop(IORD_OPS[o][0], IORD_OPS[o][1], IORD_OPS[o][2], tie ? 7u : (uint32_t)(10 + o));
            }
            iord_run(&st, 21001231);
            iord_report(&st, q ? now : first, sizeof first);
            if (q)
                EXPECT(!strcmp(first, now), "input order %d (positions %s): the same report", q,
                       tie ? "tied" : "distinct");
            cik_ap_state_free(&st);
            reset();
        }
}

/* ---- one instruction's replacements of one target, at once (A3 Phase 2.3, simul) -------- */

static bool applied_has(const ap_state *st, uint32_t id) {
    for (size_t k = 0; k < st->napplied; k++)
        if (st->applied[k] == id)
            return true;
    return false;
}

/* A3 Phase 2.3 (prov): a substitution's provenance is in the canonical order of its replacements
 * (iop_cmp: here the shorter old words first), whatever their event ids (the input order): its
 * change records, and the event that names it in a refusal. */
static uint32_t blk_ev(const ap_node *u, uint8_t kind) {
    for (uint32_t k = 0; k < u->nblk; k++)
        if (u->blk[k].kind == kind)
            return u->blk[k].ev;
    return UINT32_MAX;
}

static void test_prov(void) {
    ap_state st;
    for (int a = 0; a < 2; a++) { /* § 9 (2): "…jog" sorts before "…joga" */
        ap_event *x = iop("§ 1 (1)", IORD_OPS[a][1], IORD_OPS[a][2], 7);
        ap_event *y = iop("§ 1 (1)", IORD_OPS[1 - a][1], IORD_OPS[1 - a][2], 7);
        uint32_t first = a ? x->id : y->id, second = a ? y->id : x->id;
        iord_run(&st, 21001231);
        const ap_node *p = U(&st, "§ 1 (1)");
        EXPECT(p->nchg >= 2 && p->chg[p->nchg - 2].ev == first && p->chg[p->nchg - 1].ev == second,
               "a substitution's change records in canonical order (input order %d)", a);
        cik_ap_state_free(&st);
        reset();
    }
    for (int a = 0; a < 2; a++) { /* a refused substitution is named by "joga akkor" (shorter) */
        ap_event *x = iop("§ 1 (1)", a ? "joga akkor" : "fűződő joga",
                          a ? "joga csak akkor" : "fűződő jogai", 7);
        ap_event *y = iop("§ 1 (1)", a ? "fűződő joga" : "joga akkor",
                          a ? "fűződő jogai" : "joga csak akkor", 7);
        uint32_t want = a ? x->id : y->id;
        iord_run(&st, 21001231);
        EXPECT(blk_ev(U(&st, "§ 1 (1)"), AP_B_REFUSED) == want,
               "a refused substitution named by its canonical first replacement (input order %d)",
               a);
        cik_ap_state_free(&st);
        reset();
    }
}

static void test_simul(void) {
    ap_state st;
    static const char *const P1 =
        "(1) A munkavállaló személyiségi joga akkor korlátozható, ha szükséges. A személyiségi jog "
        "korlátozásáról tájékoztatni kell.\n";
    /* Mt. § 9 (2) (TV/2013/252 § 175 (34) a)): both replacements read the text in force; of the
     * two occurrences of "személyhez fűződő jog" one lies inside "személyhez fűződő joga", so
     * the second has exactly one of its own. Determined, in both input orders, at one position
     * and at two; both events applied */
    for (int r = 0; r < 4; r++) {
        int a = r & 1;
        ap_event *x = iop("§ 1 (1)", IORD_OPS[a][1], IORD_OPS[a][2], r < 2 ? 7u : 7u + (uint32_t)a);
        ap_event *y =
            iop("§ 1 (1)", IORD_OPS[1 - a][1], IORD_OPS[1 - a][2], r < 2 ? 7u : 8u - (uint32_t)a);
        uint32_t ix = x->id, iy = y->id;
        iord_run(&st, 21001231);
        const ap_node *p = U(&st, "§ 1 (1)");
        EXPECT(p->det && p->wd && text_is(&st, p, P1) && !has_blk(p, AP_B_IORDER, -1) &&
                   applied_has(&st, ix) && applied_has(&st, iy) && U(&st, "§ 2")->det,
               "§ 9 (2) at once (input order %d, %s): determined", a,
               r < 2 ? "one position" : "two");
        cik_ap_state_free(&st);
        reset();
    }
    /* no replacement reads another's output: "akkor" → "akkor, ha szükséges." and
     * "szükséges." → "indokolt." (the second matches the text in force only; in turn, one order
     * would find "szükséges." twice) */
    iop("§ 1 (1)", "akkor", "akkor, ha szükséges.", 7);
    iop("§ 1 (1)", "szükséges.", "indokolt.", 7);
    iord_run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1)")->det &&
               text_is(&st, U(&st, "§ 1 (1)"),
                       "(1) A munkavállaló személyhez fűződő joga akkor, ha szükséges. "
                       "korlátozható, ha indokolt. A személyhez fűződő jog korlátozásáról "
                       "tájékoztatni kell.\n"),
           "no replacement consumes another's output");
    cik_ap_state_free(&st);
    reset();
    /* a replacement whose words exist only in another's output is refused */
    iop("§ 1 (1)", "A munkavállaló", "A dolgozó", 7);
    iop("§ 1 (1)", "dolgozó", "foglalkoztatott", 7);
    iord_run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (1)")->det && U(&st, "§ 1 (1)")->ex &&
               has_blk(U(&st, "§ 1 (1)"), AP_B_REFUSED, AP_R_OCCURRENCE),
           "a replacement never matches another's new words");
    cik_ap_state_free(&st);
    reset();
    /* overlapping words ("fűződő joga" and "joga akkor"): a conflict, refused, existence kept */
    iop("§ 1 (1)", "fűződő joga", "fűződő jogai", 7);
    iop("§ 1 (1)", "joga akkor", "joga csak akkor", 7);
    iord_run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (1)")->det && U(&st, "§ 1 (1)")->ex &&
               has_blk(U(&st, "§ 1 (1)"), AP_B_REFUSED, AP_R_OCCURRENCE) && U(&st, "§ 2")->det,
           "overlapping replacements: refused");
    cik_ap_state_free(&st);
    reset();
    /* "személyhez fűződő" once, twice outside every other replacement's words: ambiguous */
    iop("§ 1 (1)", "személyhez fűződő", "személyiségi", 7);
    iop("§ 1 (1)", "akkor", "csak akkor", 7);
    iord_run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (1)")->det && has_blk(U(&st, "§ 1 (1)"), AP_B_REFUSED, AP_R_OCCURRENCE),
           "an ambiguous replacement: refused");
    cik_ap_state_free(&st);
    reset();
    /* every occurrence, with another replacement inside one of them: the other takes it */
    ap_event *e1 = iop("§ 1 (1)", "személyhez fűződő", "személyiségi", 7);
    e1->all = true;
    iop("§ 1 (1)", "A személyhez fűződő jog", "A személyhez fűződő jogok", 7);
    iord_run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1)")->det &&
               text_is(&st, U(&st, "§ 1 (1)"),
                       "(1) A munkavállaló személyiségi joga akkor korlátozható, ha szükséges. A "
                       "személyhez fűződő jogok korlátozásáról tájékoztatni kell.\n"),
           "every occurrence but one inside another replacement's words");
    cik_ap_state_free(&st);
    reset();
    /* Mt. § 9 (3)'s shape: one old text in the first and in the second sentence */
    for (int k = 0; k < 2; k++) {
        ap_event *s1 = iop("§ 1 (1)", "személyhez fűződő", "személyiségi", 7);
        s1->scope = AP_SCOPE_SENTENCE;
        s1->sentence = (uint32_t)(1 + k);
        ap_event *s2 = iop("§ 1 (1)", "személyhez fűződő", "személyiségi", 7);
        s2->scope = AP_SCOPE_SENTENCE;
        s2->sentence = (uint32_t)(2 - k);
        iord_run(&st, 21001231);
        EXPECT(U(&st, "§ 1 (1)")->det && text_is(&st, U(&st, "§ 1 (1)"), P1),
               "sentence scopes at once (input order %d)", k);
        cik_ap_state_free(&st);
        reset();
    }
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
    /* only one of the sections it heads: the membership-changing replacement (A3 Phase 2.3,
     * the model's REENACT of a container nesting its members): the title replaced, § 1
     * re-enacted, § 2, which the payload omits, ended; the neighbour § 3 (another subtitle's)
     * keeps its value; the earlier membership stays readable at an earlier date */
    ev(AP_OP_REENACT, "alcím:1", NULL, "1. Alapelvek 1. § Az első.", 21000101, 1);
    run(&st, 21001231);
    EXPECT(U(&st, "alcím:1")->det && title_is(U(&st, "alcím:1"), "Alapelvek") &&
               U(&st, "§ 1")->det && text_is(&st, U(&st, "§ 1"), "1. § Az első.") &&
               U(&st, "§ 2")->det && U(&st, "§ 2")->life == AP_REPEALED && U(&st, "§ 3")->det &&
               U(&st, "§ 3")->life == AP_IN_FORCE &&
               text_is(&st, U(&st, "§ 3"), "3. § A harmadik.\n"),
           "a subtitle replaced without one of its sections");
    {
        bool chg = false;
        const ap_node *s2 = U(&st, "§ 2");
        for (uint32_t k = 0; k < s2->nchg; k++)
            chg |= s2->chg[k].op == AP_OP_REENACT && s2->chg[k].life_to == AP_REPEALED &&
                   s2->chg[k].date == 21000101;
        EXPECT(chg, "the omitted section ended by the replacement (provenance)");
    }
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REENACT, "alcím:1", NULL, "1. Alapelvek 1. § Az első.", 21000101, 1);
    run(&st, 20991231);
    EXPECT(U(&st, "§ 2")->det && U(&st, "§ 2")->life == AP_IN_FORCE &&
               text_is(&st, U(&st, "§ 2"), "2. § A második szakasz.\n"),
           "the earlier membership before the replacement");
    cik_ap_state_free(&st);
    reset();
    /* atomic: a later operation of the same instruction refused, nothing of the replacement
     * applies (§ 2 stays in force, uncertain) */
    {
        ap_event *e1 =
            ev(AP_OP_REENACT, "alcím:1", NULL, "1. Alapelvek 1. § Az első.", 21000101, 1);
        ap_event *e2 = ev(AP_OP_REPLACE_TEXT, "§ 3", "nincs ilyen", "más", 21000101, 1);
        e2->group = e1->group;
        run(&st, 21001231);
        EXPECT(!U(&st, "§ 2")->det && U(&st, "§ 2")->life == AP_IN_FORCE && !U(&st, "§ 1")->det &&
                   U(&st, "§ 1 (2)")->life == AP_IN_FORCE,
               "a membership change applied atomically with its instruction");
        cik_ap_state_free(&st);
        reset();
    }
    /* an omitted head whose membership is not established (a section added after the base
     * between the subtitle's last section and the next subtitle's first): refused
     * `membership`, never guessed; the sections it heads stay uncertain */
    ev(AP_OP_INSERT, "§ 2/A", NULL, "2/A. § Beszúrt.", 21000101, 1);
    ev(AP_OP_REENACT, "alcím:1", NULL, "1. Alapelvek 1. § Az első.", 21000601, 2);
    run(&st, 21001231);
    EXPECT(has_blk(U(&st, "alcím:1"), AP_B_REFUSED, AP_R_MEMBERSHIP) && !U(&st, "§ 2")->det &&
               U(&st, "§ 2")->life == AP_IN_FORCE && U(&st, "§ 3")->det,
           "an omitted head of unestablished membership");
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
            EXPECT(U(&st, "§ 2")->det && U(&st, "§ 2")->life == AP_REPEALED && U(&st, "§ 3")->det &&
                       U(&st, "§ 3")->life == AP_IN_FORCE,
                   "a compound without a headed section ends it, over a nested base list");
        cik_ap_state_free(&st);
        reset();
    }
}

/* ---- payload line evidence and the label-sequence gap (A3 Phase 2.3) --------------------- */

/* The line starts of a flat text: the bytes after which each of the given words starts. */
static uint8_t *line_mask(const char *t, const char *const *at, size_t k) {
    size_t n = strlen(t);
    uint8_t *m = cik_calloc(&A, n, 1);
    if (!m)
        exit(1);
    m[0] = 1;
    for (size_t j = 0; j < k; j++) {
        const char *q = strstr(t, at[j]);
        if (!q)
            exit(1);
        m[q - t] = 1;
    }
    return m;
}

static void test_payload_lines(void) {
    /* the sequence gap: p -> r and v -> x, at line starts only, single letters only */
    EXPECT(cik_ap_successor("p", "r", 0, true) && !cik_ap_successor("p", "r", 0, false) &&
               cik_ap_successor("v", "x", 0, true) && !cik_ap_successor("o", "q", 0, true) &&
               !cik_ap_successor("p", "s", 0, true) && !cik_ap_successor("q", "s", 0, true) &&
               cik_ap_successor("p", "q", 0, true) && cik_ap_successor("c", "cs", 0, true) &&
               !cik_ap_successor("pp", "pr", 0, true) && cik_ap_successor("pp", "pr", 1, true) &&
               !cik_ap_successor("15", "17", 0, true),
           "the label-sequence gap");
    /* a list running p) r) s): read in lines (the gazette's layout), refused on one line */
    const char *g =
        "(2) Kollektív szerződés\na) egy,\nb) kettő,\nc) három,\nd) négy,\ne) öt,\n"
        "f) hat,\ng) hét,\nh) nyolc,\ni) kilenc,\nj) tíz,\nk) tizenegy,\nl) tizenkettő,\n"
        "m) tizenhárom,\nn) tizennégy,\no) tizenöt,\np) tizenhat,\nr) tizenhét\n"
        "s) tizennyolc\nfoglaltaktól csak a javára térhet el.";
    ap_split sp;
    cik_ap_split(&A, AP_K_PARAGRAPH, g, strlen(g), &sp);
    bool r_found = false;
    for (size_t i = 0; i < sp.n; i++)
        r_found |= !strcmp(sp.p[i].label, "r");
    EXPECT(sp.status == AP_SPLIT_OK && r_found && sp.n == 19, "p) r) s) in lines: %d %zu %s",
           sp.status, sp.n, sp.why);
    cik_ap_split_free(&A, &sp);
    char flat[1024];
    size_t fl = strlen(g);
    memcpy(flat, g, fl + 1);
    for (size_t i = 0; i < fl; i++)
        if (flat[i] == '\n')
            flat[i] = ' ';
    cik_ap_split(&A, AP_K_PARAGRAPH, flat, fl, &sp);
    EXPECT(sp.status == AP_SPLIT_AMBIGUOUS, "p) r) on one line refused: %d", sp.status);
    cik_ap_split_free(&A, &sp);
    /* the same flat text with its line starts given: read, the texts the flat bytes */
    {
        const char *at[] = {"a) egy", "b) k", "c) h", "d) n", "e) ö",     "f) h", "g) h",
                            "h) ny",  "i) k", "j) t", "k) t", "l) t",     "m) t", "n) t",
                            "o) t",   "p) t", "r) t", "s) t", "foglaltak"};
        uint8_t *m = line_mask(flat, at, sizeof at / sizeof at[0]);
        cik_ap_split_lines(&A, AP_K_PARAGRAPH, flat, fl, m, &sp);
        EXPECT(sp.status == AP_SPLIT_OK && sp.n == 19 && memchr(flat, '\n', fl) == NULL,
               "p) r) with given line starts: %d %zu", sp.status, sp.n);
        /* the ownership evidence still reads the flat text: the last point's words disputed
         * as on one line, never settled by the given line starts */
        bool undecided = sp.nfrag > 0 && sp.frag[sp.nfrag - 1].evidence == AP_OWN_UNDECIDED;
        EXPECT(undecided, "ownership evidence unchanged by given line starts");
        cik_ap_split_free(&A, &sp);
        cik_free(&A, m);
    }
    /* a skipped letter that also appears: out of sequence, refused */
    const char *g2 = "(2) Lista\na) egy,\nb) kettő,\nc) három,\nd) négy,\ne) öt,\nf) hat,\n"
                     "g) hét,\nh) nyolc,\ni) kilenc,\nj) tíz,\nk) tizenegy,\nl) tizenkettő,\n"
                     "m) tizenhárom,\nn) tizennégy,\no) tizenöt,\np) tizenhat,\nr) tizenhét,\n"
                     "q) tizennyolc.";
    cik_ap_split(&A, AP_K_PARAGRAPH, g2, strlen(g2), &sp);
    EXPECT(sp.status != AP_SPLIT_OK, "a gap whose letter follows: refused");
    cik_ap_split_free(&A, &sp);

    ap_state st;
    /* the engine: a payload refused flat ("(1)" and "(2)" inside a line read as unit starts)
     * reads with its gazette line starts; the units' texts are the flat bytes */
    {
        const char *pay =
            "1. § (1) Az első. (2) A második. (3) Az (1) vagy a (2) bekezdés szerint.";
        ev(AP_OP_REENACT, "§ 1", NULL, pay, 21000101, 1);
        run(&st, 21001231);
        EXPECT(has_blk(U(&st, "§ 1"), AP_B_REFUSED, AP_R_LABEL), "flat: refused label");
        cik_ap_state_free(&st);
        reset();
        ap_event *e = ev(AP_OP_REENACT, "§ 1", NULL, pay, 21000101, 1);
        const char *at[] = {"(1) Az", "(2) A m", "(3) Az"};
        e->lines = line_mask(pay, at, 3);
        run(&st, 21001231);
        EXPECT(U(&st, "§ 1")->det && U(&st, "§ 1 (3)")->det &&
                   text_is(&st, U(&st, "§ 1 (3)"), "(3) Az (1) vagy a (2) bekezdés szerint.") &&
                   U(&st, "§ 1 (2) a)")->life == AP_REPEALED &&
                   events[0].lines_choice == AP_LC_LINES,
               "lines: read");
        cik_ap_state_free(&st);
        reset();
    }
    /* the readings disagree: the flat one takes "1." inside a line for a numbered point, the
     * layout has no unit there: refused `boundary`, never one reading chosen */
    {
        const char *pay = "1. § (1) Az első, lásd 1. Kiadás. (2) A második.";
        ap_event *e = ev(AP_OP_REENACT, "§ 1", NULL, pay, 21000101, 1);
        const char *at[] = {"(1) Az", "(2) A m"};
        e->lines = line_mask(pay, at, 2);
        run(&st, 21001231);
        EXPECT(has_blk(U(&st, "§ 1"), AP_B_REFUSED, AP_R_BOUNDARY) &&
                   events[0].lines_choice == AP_LC_REFUSE,
               "readings disagree: boundary");
        cik_ap_state_free(&st);
        reset();
        /* both agree: the flat reading, unchanged */
        const char *pay2 = "1. § (1) Az első. (2) A második.";
        e = ev(AP_OP_REENACT, "§ 1", NULL, pay2, 21000101, 1);
        e->lines = line_mask(pay2, at, 2);
        run(&st, 21001231);
        EXPECT(U(&st, "§ 1 (2)")->det && events[0].lines_choice == AP_LC_FLAT &&
                   text_is(&st, U(&st, "§ 1"), "1. § (1) Az első. (2) A második."),
               "readings agree");
        cik_ap_state_free(&st);
        reset();
    }
    /* date context: an ordinal day after a month name on the same line is never a label
     * (the p22 phantoms § 298 (1) 1. and § 102 (1) 1.); at a line start after a month that
     * ends the line before, the split abstains */
    {
        const char *d1 = "(1) E törvény 2012. július 1. napján lép hatályba.";
        cik_ap_split(&A, AP_K_PARAGRAPH, d1, strlen(d1), &sp);
        EXPECT(sp.status == AP_SPLIT_OK && sp.n == 1, "a day after a month: no point (%zu)", sp.n);
        cik_ap_split_free(&A, &sp);
        const char *d2 = "(1) Munkaszüneti nap: Április 1., november 1. és december 25.";
        cik_ap_split(&A, AP_K_PARAGRAPH, d2, strlen(d2), &sp);
        EXPECT(sp.status == AP_SPLIT_OK && sp.n == 1, "capitalised months: no point");
        cik_ap_split_free(&A, &sp);
        const char *d3 = "(1) A határidő 2015. május\n1. A kérelmet\n2. A döntést";
        cik_ap_split(&A, AP_K_PARAGRAPH, d3, strlen(d3), &sp);
        EXPECT(sp.status == AP_SPLIT_AMBIGUOUS, "a label at a line start after a month: abstain");
        cik_ap_split_free(&A, &sp);
        const char *d4 = "(1) A határidő a következő\n1. A kérelmet\n2. A döntést";
        cik_ap_split(&A, AP_K_PARAGRAPH, d4, strlen(d4), &sp);
        EXPECT(sp.status == AP_SPLIT_OK && sp.n == 3, "numbered points without a month");
        cik_ap_split_free(&A, &sp);
        const char *d5 = "1. § (1) Az első 2012. július 1. napján. (2) A második.";
        ap_event *e = ev(AP_OP_REENACT, "§ 1", NULL, d5, 21000101, 1);
        const char *at[] = {"(1) Az", "(2) A m"};
        e->lines = line_mask(d5, at, 2);
        run(&st, 21001231);
        EXPECT(U(&st, "§ 1 (2)")->det && events[0].lines_choice == AP_LC_FLAT,
               "a date in the payload: the flat and line readings agree");
        cik_ap_state_free(&st);
        reset();
        EXPECT(cik_ap_date_context("május 1.", 7, false) == AP_DATE_DAY &&
                   cik_ap_date_context("május\n1.", 7, true) == AP_DATE_AMBIGUOUS &&
                   cik_ap_date_context("pont 1.", 5, false) == AP_DATE_NONE &&
                   cik_ap_date_context("május, 1.", 8, false) == AP_DATE_NONE,
               "date context");
    }
    /* the combination itself */
    EXPECT(cik_ap_lines_combine(false, false, true, false) == AP_LC_FLAT &&
               cik_ap_lines_combine(true, true, true, true) == AP_LC_FLAT &&
               cik_ap_lines_combine(true, true, true, false) == AP_LC_REFUSE &&
               cik_ap_lines_combine(true, true, false, false) == AP_LC_REFUSE &&
               cik_ap_lines_combine(true, false, true, false) == AP_LC_LINES &&
               cik_ap_lines_combine(true, false, false, false) == AP_LC_FLAT,
           "lines combination");
}

/* ---- configuration: line evidence requires the date context (docs/a3/mt-p23-cfg.md) ------ */

static void test_config(void) {
    /* the rule (formal/structure cfgTable): refused exactly for lines without the date context */
    EXPECT(cik_ap_config_check(false, false) == AP_CFG_OK &&
               cik_ap_config_check(false, true) == AP_CFG_OK &&
               cik_ap_config_check(true, true) == AP_CFG_OK &&
               cik_ap_config_check(true, false) == AP_CFG_LINES_WITHOUT_DATE,
           "configuration rule");
    /* this build applies the date context: the probe says so */
    bool date = false;
    EXPECT(cik_ap_date_context_effective(&A, &date) == CIK_OK && date, "date-context probe");
    EXPECT(cik_ap_date_context_effective(&A, NULL) == CIK_ERROR_INVALID_ARGUMENT,
           "date-context probe: no output");
    /* the configuration of events; a struct_size this build does not know is refused */
    const char *d5 = "1. § (1) Az első 2012. július 1. napján. (2) A második.";
    ap_event *e = ev(AP_OP_REENACT, "§ 1", NULL, d5, 21000101, 1);
    ap_config c = {sizeof c, false, false, 9};
    EXPECT(cik_ap_config_of(&A, events, nev, &c) == CIK_OK && c.date_context && !c.line_evidence &&
               c.status == AP_CFG_OK,
           "configuration without line evidence");
    const char *at[] = {"(1) Az", "(2) A m"};
    e->lines = line_mask(d5, at, 2);
    EXPECT(cik_ap_config_of(&A, events, nev, &c) == CIK_OK && c.date_context && c.line_evidence &&
               c.status == AP_CFG_OK,
           "configuration with line evidence");
    ap_config small = {sizeof small - 1, false, false, 0};
    EXPECT(cik_ap_config_of(&A, events, nev, &small) == CIK_ERROR_INVALID_ARGUMENT,
           "configuration: unknown struct_size refused");
    /* prepare records it in the state, a clone keeps it, and line evidence stays recorded */
    ap_state st;
    run(&st, 21001231);
    EXPECT(st.cfg.date_context && st.cfg.line_evidence && st.cfg.status == AP_CFG_OK &&
               U(&st, "§ 1 (2)")->det,
           "prepare records the configuration");
    ap_state cl;
    EXPECT(cik_ap_state_clone(&st, &cl) == CIK_OK && cl.cfg.line_evidence && cl.cfg.date_context,
           "a clone keeps the configuration");
    cik_ap_state_free(&cl);
    EXPECT(cik_ap_prepare(&st, NULL, 0) == CIK_OK && st.cfg.line_evidence,
           "line evidence stays recorded");
    cik_ap_state_free(&st);
    reset();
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

/* A compound over a section that may own disputed closing words (integration): the section's
 * existence is determined and only its text is not, so the subtitle's re-enactment, which reads
 * lifecycles only, applies and resolves it. */
static void test_compound_ownership(void) {
    ap_state st;
    two_subtitles = true;
    ev(AP_OP_REENACT, "alcím:2", NULL, "2. Új végek 3. § (1) Az új harmadik. (2) A második rész.",
       21000101, 1);
    base(&st);
    ap_addr s3 = AD("§ 3");
    EXPECT(cik_ap_state_own(&st, &s3, &s3, 2) == CIK_OK, "own");
    ev(AP_OP_COMMENCE, "", NULL, NULL, ACT, 0);
    if (cik_ap_prepare(&st, events, nev) != CIK_OK ||
        cik_ap_run(&st, events, nev, 21001231) != CIK_OK) {
        fprintf(stderr, "run: %s\n", cik_last_error());
        exit(1);
    }
    EXPECT(U(&st, "§ 3")->det && U(&st, "alcím:2")->det &&
               text_is(&st, U(&st, "§ 3"), "3. § (1) Az új harmadik. (2) A második rész."),
           "a compound over a possible owner applies and resolves it");
    cik_ap_state_free(&st);
    reset();
    two_subtitles = false;
}

/* ---- container membership (A3 Phase 2.1 integration, design § 13) ------------------------- */

/* A base listed nested, as --split writes it (containers before sections), with document
 * positions: part 1 (10), chapter I (20), subtitle 1 (30), § 1 (40), § 2 (50), subtitle 2 (60),
 * § 4 (70), chapter II (100), § 6 (110). By document order chapter I holds subtitles 1 and 2
 * and §§ 1, 2, 4; chapter II holds § 6. By list order every section would follow chapter II
 * and subtitle 2. */
static void cont_base(ap_state *st) {
    cik_ap_state_init(&A, st);

    struct {
        const char *a, *t, *ti;
        size_t doc;
    } u[] = {{"", "", NULL, 0},
             {"rész:1", "ELSŐ RÉSZ ", "Általános\n", 10},
             {"fejezet:I", "I. Fejezet ", "Bevezetés\n", 20},
             {"alcím:1", "1. ", "Cél\n", 30},
             {"fejezet:II", "II. Fejezet ", "Záró\n", 100},
             {"alcím:2", "2. ", "Hatály\n", 60},
             {"§ 1", "1. § ", NULL, 40},
             {"§ 1 (1)", "(1) Az első.\n", NULL, 41},
             {"§ 2", "2. § A második.\n", NULL, 50},
             {"§ 4", "4. § A negyedik.\n", NULL, 70},
             {"§ 6", "6. § A hatodik.\n", NULL, 110}};

    for (size_t i = 0; i < sizeof u / sizeof u[0]; i++) {
        ap_addr a = AD(u[i].a);
        if (cik_ap_state_add(st, &a, AP_AWAITING, u[i].t, strlen(u[i].t), NULL, 0, u[i].ti,
                             u[i].ti ? strlen(u[i].ti) : 0, u[i].ti != NULL) != CIK_OK) {
            fprintf(stderr, "base: %s\n", cik_last_error());
            exit(1);
        }
        cik_ap_state_set_doc(st, u[i].doc);
    }
}

static void cont_run(ap_state *st, uint32_t date) {
    cont_base(st);
    ev(AP_OP_COMMENCE, "", NULL, NULL, ACT, 0);
    if (cik_ap_prepare(st, events, nev) != CIK_OK || cik_ap_run(st, events, nev, date) != CIK_OK) {
        fprintf(stderr, "run: %s\n", cik_last_error());
        exit(1);
    }
}

static int member(const ap_state *st, const char *c, const char *x) {
    ap_addr ca = AD(c), xa = AD(x);
    return cik_ap_member(st, &ca, &xa);
}

static void test_containers(void) {
    ap_state st;
    /* membership from document order */
    cont_run(&st, 21001231);
    EXPECT(member(&st, "fejezet:I", "§ 1") == 1 && member(&st, "fejezet:I", "§ 4") == 1 &&
               member(&st, "fejezet:I", "alcím:2") == 1 && member(&st, "fejezet:I", "§ 6") == 0 &&
               member(&st, "fejezet:II", "§ 6") == 1 && member(&st, "alcím:1", "§ 2") == 1 &&
               member(&st, "alcím:2", "§ 2") == 0 && member(&st, "alcím:2", "§ 6") == 0 &&
               member(&st, "rész:1", "§ 6") == 1 && member(&st, "rész:1", "fejezet:II") == 1,
           "membership by document order");
    ap_addr x = AD("§ 4"), c, s2 = AD("alcím:2");
    EXPECT(cik_ap_base_container(&st, &x, AP_K_SUBTITLE, &c) && cik_ap_addr_eq(&c, &s2),
           "base container");
    cik_ap_state_free(&st);
    reset();
    /* a chapter's repeal ends its subtitles and sections, nothing else */
    ev(AP_OP_REPEAL, "fejezet:I", NULL, NULL, 21000101, 1);
    cont_run(&st, 21001231);
    EXPECT(U(&st, "fejezet:I")->life == AP_REPEALED && U(&st, "alcím:1")->life == AP_REPEALED &&
               U(&st, "alcím:2")->life == AP_REPEALED && U(&st, "§ 1")->life == AP_REPEALED &&
               U(&st, "§ 1 (1)")->life == AP_REPEALED && U(&st, "§ 2")->life == AP_REPEALED &&
               U(&st, "§ 4")->life == AP_REPEALED && U(&st, "§ 4")->det,
           "chapter I ended with its members");
    EXPECT(U(&st, "fejezet:II")->life == AP_IN_FORCE && U(&st, "§ 6")->life == AP_IN_FORCE &&
               U(&st, "rész:1")->life == AP_IN_FORCE && U(&st, "§ 6")->det,
           "nothing outside chapter I");
    cik_ap_state_free(&st);
    reset();
    /* a subtitle's repeal: its own section only */
    ev(AP_OP_ANNUL, "alcím:2", NULL, NULL, 21000101, 1);
    cont_run(&st, 21001231);
    EXPECT(U(&st, "§ 4")->life == AP_REPEALED && U(&st, "§ 2")->life == AP_IN_FORCE &&
               U(&st, "§ 6")->life == AP_IN_FORCE,
           "subtitle 2 annulled with § 4 only");
    cik_ap_state_free(&st);
    reset();
    /* a held repeal of the chapter leaves its members uncertain */
    ev(AP_OP_REPEAL, "fejezet:I", NULL, NULL, 21000101, 1)->certain = false;
    cont_run(&st, 21001231);
    EXPECT(!U(&st, "§ 2")->det && has_blk(U(&st, "§ 2"), AP_B_HELD, -1) && U(&st, "§ 6")->det,
           "a held chapter repeal");
    cik_ap_state_free(&st);
    reset();
    /* a container's reported full text is its heading: an uncertain member is reported on the
     * member */
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "kettedik", 21000101, 1)->certain = false;
    cont_run(&st, 21001231);
    EXPECT(cik_ap_full_det(&st, U(&st, "fejezet:I")) && !U(&st, "§ 2")->det,
           "a chapter's heading and an uncertain member");
    cik_ap_state_free(&st);
    reset();
    /* an inserted section between two sections of chapter I: a member of it, not of a
     * subtitle (§ 2 is in subtitle 1, § 4 in subtitle 2) */
    ev(AP_OP_INSERT, "§ 3", NULL, "3. § A beszúrt.", 21000101, 1);
    ev(AP_OP_REPEAL, "fejezet:I", NULL, NULL, 21000201, 2);
    cont_run(&st, 21001231);
    EXPECT(member(&st, "fejezet:I", "§ 3") == 1 && member(&st, "alcím:1", "§ 3") == -1 &&
               U(&st, "§ 3")->life == AP_REPEALED && U(&st, "§ 3")->det,
           "an inserted section inside the chapter is ended with it");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_INSERT, "§ 3", NULL, "3. § A beszúrt.", 21000101, 1);
    ev(AP_OP_REPEAL, "alcím:1", NULL, NULL, 21000201, 2);
    cont_run(&st, 21001231);
    EXPECT(has_blk(U(&st, "alcím:1"), AP_B_REFUSED, AP_R_MEMBERSHIP) &&
               has_blk(U(&st, "§ 3"), AP_B_REFUSED, AP_R_MEMBERSHIP) &&
               U(&st, "§ 3")->life == AP_IN_FORCE && !U(&st, "§ 3")->det && !U(&st, "§ 2")->det &&
               U(&st, "§ 4")->det,
           "subtitle 1's repeal: § 3's membership not established, refused, never guessed");
    cik_ap_state_free(&st);
    reset();
    /* an inserted section after the chapter's last section: not established either way */
    ev(AP_OP_INSERT, "§ 5", NULL, "5. § A határon.", 21000101, 1);
    ev(AP_OP_REPEAL, "fejezet:I", NULL, NULL, 21000201, 2);
    cont_run(&st, 21001231);
    EXPECT(member(&st, "fejezet:I", "§ 5") == -1 &&
               has_blk(U(&st, "§ 5"), AP_B_REFUSED, AP_R_MEMBERSHIP) &&
               U(&st, "§ 4")->life == AP_IN_FORCE && !U(&st, "§ 4")->det && U(&st, "§ 6")->det,
           "a boundary insertion holds the chapter's end");
    cik_ap_state_free(&st);
    reset();
    /* a chapter added after the base, after chapter I: chapter I's members are no longer
     * established (the new heading may have taken some); the added chapter heads no base unit */
    ev(AP_OP_INSERT, "fejezet:I/A", NULL, "I/A. Fejezet Új", 21000101, 1);
    ev(AP_OP_REPEAL, "fejezet:I", NULL, NULL, 21000201, 2);
    cont_run(&st, 21001231);
    EXPECT(member(&st, "fejezet:I", "§ 4") == -1 && member(&st, "fejezet:I/A", "§ 4") == 0 &&
               member(&st, "fejezet:II", "§ 6") == 1 &&
               has_blk(U(&st, "§ 4"), AP_B_REFUSED, AP_R_MEMBERSHIP),
           "an added chapter heading");
    cik_ap_state_free(&st);
    reset();
    /* historical membership (A3 Phase 2.2, design § 15): § 5 inserted after the chapter's
     * repeal was never a member; the repeal applies to the members at its date */
    ev(AP_OP_REPEAL, "fejezet:I", NULL, NULL, 21000101, 1);
    ev(AP_OP_INSERT, "§ 5", NULL, "5. § Később.", 21000201, 2);
    cont_run(&st, 21001231);
    ap_addr s5 = AD("§ 5");
    EXPECT(!cik_ap_may_exist(&st, &s5, 21000101) && cik_ap_may_exist(&st, &s5, 21000201) &&
               U(&st, "§ 4")->life == AP_REPEALED && U(&st, "§ 4")->det &&
               U(&st, "fejezet:I")->life == AP_REPEALED && U(&st, "§ 5")->life == AP_IN_FORCE &&
               U(&st, "§ 5")->det && U(&st, "§ 6")->life == AP_IN_FORCE,
           "a section inserted after the repeal is no member at its date");
    cik_ap_state_free(&st);
    reset();
    /* an already repealed member stays repealed (no resurrection) */
    ev(AP_OP_REPEAL, "§ 2", NULL, NULL, 21000101, 1);
    ev(AP_OP_REPEAL, "fejezet:I", NULL, NULL, 21000201, 2);
    cont_run(&st, 21001231);
    EXPECT(U(&st, "§ 2")->life == AP_REPEALED && U(&st, "§ 2")->det &&
               U(&st, "§ 4")->life == AP_REPEALED && U(&st, "§ 6")->life == AP_IN_FORCE,
           "an already repealed member stays repealed");
    cik_ap_state_free(&st);
    reset();
    /* a held change of the chapter's heading (a renumbering the automatic path cannot type)
     * leaves its members uncertain, and the repeal after it is refused */
    ev(AP_OP_REPLACE_TITLE, "fejezet:I", NULL, "Más\n", 21000101, 1)->certain = false;
    ev(AP_OP_REPEAL, "fejezet:I", NULL, NULL, 21000201, 2);
    cont_run(&st, 21001231);
    EXPECT(!U(&st, "§ 2")->det && !U(&st, "§ 4")->det && has_blk(U(&st, "§ 2"), AP_B_HELD, -1) &&
               U(&st, "§ 6")->det,
           "a held change of a chapter covers its members");
    cik_ap_state_free(&st);
    reset();
    /* an UNKNOWN on the act (the completeness guard) leaves every unit uncertain */
    ev(AP_OP_UNKNOWN, "", NULL, NULL, 21000101, 1)->certain = false;
    cont_run(&st, 21001231);
    EXPECT(!U(&st, "§ 2")->det && !U(&st, "§ 6")->det && !U(&st, "fejezet:II")->det,
           "an unknown instruction on the act");
    cik_ap_state_free(&st);
    reset();
    /* A3 Phase 2.2 integration: an insertion read from a transitional provision is inert, so
     * it creates nothing: § 5 cannot exist at the chapter's repeal, which applies */
    ap_event *ins = ev(AP_OP_INSERT, "§ 5", NULL, "5. § Később.", 21000101, 1);
    ins->inv = AP_INV_TRANSIT;
    ins->inv_ev = AP_EV_ALL;
    ev(AP_OP_REPEAL, "fejezet:I", NULL, NULL, 21000201, 2);
    cont_run(&st, 21001231);
    EXPECT(!cik_ap_may_exist(&st, &s5, 21000201) && U(&st, "§ 4")->life == AP_REPEALED &&
               U(&st, "§ 4")->det && U(&st, "fejezet:I")->life == AP_REPEALED,
           "an inert insertion makes no possible member");
    cik_ap_state_free(&st);
    reset();
    /* a commencement exception naming a container is refused, never guessed */
    cont_base(&st);
    ap_event *g = ev(AP_OP_COMMENCE, "", NULL, NULL, ACT, 0);
    g->nexcept = 1;
    g->except = cik_calloc(&A, 1, sizeof *g->except);
    g->except[0] = AD("fejezet:I");
    EXPECT(cik_ap_prepare(&st, events, nev) != CIK_OK, "a container exception refused");
    cik_ap_state_free(&st);
    reset();
}

/* ---- typed uncertainty (correction 7) ---------------------------------------------------- */

static void test_typed_evidence(void) {
    /* the evidence rule (design § 3): every verdict confirmed, no refusal, only payload reasons */
    ap_doubt d = {true, true, false, 1u << 24, false};
    EXPECT(cik_ap_content_only(&d), "typed evidence: payload join, verified");
    d.reasons = 1u << 29;
    EXPECT(cik_ap_content_only(&d), "typed evidence: payload repair, verified");
    d.reasons = (1u << 24) | (1u << 29);
    EXPECT(cik_ap_content_only(&d), "typed evidence: both payload reasons");
    d.verify_confirmed = false;
    EXPECT(!cik_ap_content_only(&d),
           "typed evidence: content-only without every verdict confirmed");
    d.verify_confirmed = true;
    d.reasons = (1u << 24) | (1u << 27);
    EXPECT(!cik_ap_content_only(&d), "typed evidence: content-only with an inventory reason");
    d.reasons = 1u << 16;
    EXPECT(!cik_ap_content_only(&d), "typed evidence: content-only with a timing reason");
    d.reasons = 0;
    EXPECT(!cik_ap_content_only(&d), "typed evidence: content-only with no reason");
    d.reasons = 1u << 24;
    d.refusal = true;
    EXPECT(!cik_ap_content_only(&d), "typed evidence: content-only despite a refusal");
    d.refusal = false;
    d.record = false;
    EXPECT(!cik_ap_content_only(&d), "typed evidence: content-only without a record");
    ap_doubt c = {false, false, false, 0, true};
    EXPECT(cik_ap_content_only(&c), "typed evidence: mode C payload blocker");
    EXPECT(!cik_ap_content_only(NULL), "typed evidence: none");
}

static ap_event *held_co(uint8_t op, const char *target, const char *old, const char *new_,
                         uint32_t eff) {
    ap_event *h = ev(op, target, old, new_, eff, 1);
    h->certain = false;
    h->content_only = true;
    return h;
}

static void test_typed_engine(void) {
    ap_state st;
    ap_status ts;
    /* content recovery (design § 4, the 140. § shape): a content-only held text change keeps
     * the unit's existence, and a certain re-enactment of the unit itself determines it */
    held_co(AP_OP_REPLACE_TEXT, "§ 2", "második", "x", 21000101);
    run(&st, 21000101);
    EXPECT(!U(&st, "§ 2")->det && U(&st, "§ 2")->ex, "typed: content-only keeps existence");
    cik_ap_status(&st, U(&st, "§ 2"), NULL, 0, 21000101, &ts);
    EXPECT(ts.e && !ts.c && ts.s && ts.t && ts.k == 0, "typed: status of a content-only hold");
    cik_ap_state_free(&st);
    reset();
    held_co(AP_OP_REPLACE_TEXT, "§ 2", "második", "x", 21000101);
    ev(AP_OP_REENACT, "§ 2", NULL, "2. § Új szöveg.", 21000601, 2);
    run(&st, 21001231);
    const ap_node *u = U(&st, "§ 2");
    EXPECT(u->det && u->nhist == 1 && u->hist[0].from == 21000101 && u->hist[0].to == 21000601 &&
               text_is(&st, u, "2. § Új szöveg."),
           "typed: content recovery: det %d hist %u", u->det, u->nhist);
    cik_ap_state_free(&st);
    reset();
    /* the same hold operation-level: no recovery (model notes 1) */
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "x", 21000101, 1)->certain = false;
    ev(AP_OP_REENACT, "§ 2", NULL, "2. § Új szöveg.", 21000601, 2);
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 2")->det && !U(&st, "§ 2")->ex && has_blk(U(&st, "§ 2"), AP_B_INPUT, -1),
           "typed: operation-level hold, no recovery");
    cik_ap_state_free(&st);
    reset();
    /* a text substitution never recovers content: it needs the content */
    held_co(AP_OP_REPLACE_TEXT, "§ 2", "második", "x", 21000101);
    ev(AP_OP_REPLACE_TEXT, "§ 2", "A", "Ez a", 21000601, 2);
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 2")->det && has_blk(U(&st, "§ 2"), AP_B_INPUT, -1),
           "typed: a text substitution on unknown content");
    cik_ap_state_free(&st);
    reset();
    /* a content-only flag on a repeal or a title change is operation-level */
    static const uint8_t ops[] = {AP_OP_REPEAL, AP_OP_REPLACE_TITLE};
    for (size_t k = 0; k < 2; k++) {
        held_co(ops[k], "§ 2", NULL, "Cím", 21000101);
        run(&st, 21000101);
        EXPECT(!U(&st, "§ 2")->ex, "typed: content-only on a structural operation %u", ops[k]);
        cik_ap_state_free(&st);
        reset();
    }
    held_co(AP_OP_REPLACE_TEXT, "alcím:1", "Alapok", "Elvek", 21000101)->scope = AP_SCOPE_TITLE;
    run(&st, 21000101);
    EXPECT(!U(&st, "alcím:1")->ex, "typed: a content-only change of a title keeps existence");
    cik_ap_state_free(&st);
    reset();
    held_co(AP_OP_REPLACE_TEXT, "§ 2", "második", "x", 0);
    run(&st, 21000101);
    cik_ap_status(&st, U(&st, "§ 2"), NULL, 0, 21000101, &ts);
    EXPECT(!U(&st, "§ 2")->ex && !ts.t && !ts.e, "typed: an undated content-only hold");
    cik_ap_state_free(&st);
    reset();
    /* a content-only re-enactment keeps its target's existence, not its descendants' */
    held_co(AP_OP_REENACT, "§ 1 (2)", NULL, "(2) A tag\na) levélben,\nb) szóban\nnyilatkozik.",
            21000101);
    run(&st, 21000101);
    EXPECT(U(&st, "§ 1 (2)")->ex && !U(&st, "§ 1 (2) a)")->ex && U(&st, "§ 1 (1)")->det,
           "typed: content-only re-enactment");
    cik_ap_state_free(&st);
    reset();
    /* typed refusals: an occurrence or context refusal of a text change raises content only;
     * a state refusal existence too; a label refusal structure */
    ev(AP_OP_REPLACE_TEXT, "§ 1 (1)", "nincs", "x", 21000101, 1);
    ev(AP_OP_REENACT, "§ 1 (1)", NULL, "(1) Új.", 21000601, 2);
    run(&st, 21000101);
    EXPECT(U(&st, "§ 1 (1)")->ex && !U(&st, "§ 1 (1)")->det, "typed: occurrence refusal");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REPLACE_TEXT, "§ 1 (1)", "nincs", "x", 21000101, 1);
    ev(AP_OP_REENACT, "§ 1 (1)", NULL, "(1) Új.", 21000601, 2);
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (1)")->det && text_is(&st, U(&st, "§ 1 (1)"), "(1) Új."),
           "typed: occurrence refusal then recovery");
    cik_ap_state_free(&st);
    reset();
    ap_event *h = ev(AP_OP_REPLACE_TEXT, "§ 1 (2) a)", "írásban", "levélben", 21000101, 1);
    h->has_ctx_open = true;
    setb(&h->ctx_open, "A  tagság");
    run(&st, 21000101);
    EXPECT(U(&st, "§ 1 (2) a)")->ex && has_blk(U(&st, "§ 1 (2) a)"), AP_B_REFUSED, AP_R_CONTEXT),
           "typed: context refusal");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REPEAL, "§ 2", NULL, NULL, 21000101, 1);
    ev(AP_OP_REPLACE_TEXT, "§ 2", "második", "x", 21000201, 2);
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 2")->ex && has_blk(U(&st, "§ 2"), AP_B_REFUSED, AP_R_STATE),
           "typed: state refusal raises existence");
    cik_ap_state_free(&st);
    reset();
    ev(AP_OP_REENACT, "§ 2", NULL, "3. § Más.", 21000101, 1);
    run(&st, 21000101);
    cik_ap_status(&st, U(&st, "§ 2"), NULL, 0, 21000101, &ts);
    EXPECT(!ts.e && !ts.c && !ts.s && ts.t, "typed: label refusal raises structure");
    cik_ap_state_free(&st);
    reset();
    /* completeness is a label: counted by date, and nothing else changes */
    ap_kitem k[3] = {{0, 20190613}, {1, 21000101}, {2, 21000102}};
    run(&st, 21000101);
    ap_status t0, t1;
    cik_ap_status(&st, U(&st, "§ 2"), NULL, 0, 21000101, &t0);
    cik_ap_status(&st, U(&st, "§ 2"), k, 3, 21000101, &t1);
    EXPECT(t1.k == 2 && t0.k == 0 && t1.e == t0.e && t1.c == t0.c && t1.s == t0.s && t1.t == t0.t &&
               t1.c,
           "typed: completeness is a label (k %u)", t1.k);
    cik_ap_state_free(&st);
    reset();
}

/* The possible owners of a list's closing words are the chain's units, never a sibling. */
static void test_typed_ownership(void) {
    const char *t = "(1) A tag\na) írásban, ha a\nSzerződés így szól,\nb) szóban, ha a fél "
                    "kéri\nMás esetben is.\n";
    ap_split s = split(AP_K_PARAGRAPH, t);
    EXPECT(s.status == AP_SPLIT_OK, "typed ownership: %s", s.why);
    const ap_piece *a = piece(&s, AP_K_POINT, "a"), *b = piece(&s, AP_K_POINT, "b");
    EXPECT(a && a->own_top == UINT32_MAX, "typed: ownership ambiguity reaches a sibling");
    EXPECT(b && b->own_top != UINT32_MAX, "typed: the last point is a possible owner");
    cik_ap_split_free(&A, &s);
}

/* The instruction inventory's gate (A3 Phase 2.2): a reference or a transitional provision
 * changes no unit whatever its type; a destructive type needs the repeal class and all four
 * components; a missing timing component is an unresolved time, never "immediate". */
static void test_inventory(void) {
    for (uint8_t op = 0; op < AP_OP_KINDS; op++)
        for (uint8_t b = 0; b <= AP_EV_ALL; b++) {
            bool all = b == AP_EV_ALL, d = cik_ap_op_destructive(op);
            EXPECT(cik_ap_inv_gate(AP_INV_NONE, b, op) == AP_GATE_APPLY, "none applies");
            EXPECT(cik_ap_inv_gate(AP_INV_TRANSIT, b, op) == AP_GATE_INERT &&
                       cik_ap_inv_gate(AP_INV_REF, b, op) == AP_GATE_INERT,
                   "transitional and reference inert (op %u)", op);
            EXPECT(cik_ap_inv_gate(AP_INV_UNCLASSIFIED, b, op) == AP_GATE_HOLD &&
                       cik_ap_inv_gate(AP_INV_KINDS, b, op) == AP_GATE_HOLD,
                   "unclassified held");
            EXPECT(cik_ap_inv_gate(AP_INV_REPEAL, b, op) ==
                       (all && d ? AP_GATE_APPLY : AP_GATE_HOLD),
                   "repeal class: all four and a destructive type (op %u, ev %u)", op, b);
            EXPECT(cik_ap_inv_gate(AP_INV_AMEND, b, op) ==
                           (all && !d ? AP_GATE_APPLY : AP_GATE_HOLD) &&
                       cik_ap_inv_gate(AP_INV_COMMENCE, b, op) ==
                           (all && !d ? AP_GATE_APPLY : AP_GATE_HOLD),
                   "amendment and commencement: all four, not destructive (op %u, ev %u)", op, b);
        }
    /* a certain repeal read from a transitional provision: inert, the unit stays in force */
    ap_event *e = ev(AP_OP_REPEAL, "§ 1 (2)", NULL, NULL, 21000101, 1);
    e->inv = AP_INV_TRANSIT;
    e->inv_ev = AP_EV_ALL;
    ap_state st;
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (2)")->det && U(&st, "§ 1 (2)")->life == AP_IN_FORCE && st.napplied == 1,
           "transitional repeal inert");
    cik_ap_state_free(&st);
    reset();
    /* a reference: inert as well */
    e = ev(AP_OP_REPEAL, "§ 1 (2)", NULL, NULL, 21000101, 1);
    e->inv = AP_INV_REF;
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (2)")->det && U(&st, "§ 1 (2)")->life == AP_IN_FORCE, "reference inert");
    cik_ap_state_free(&st);
    reset();
    /* the repeal class with all four: applied */
    e = ev(AP_OP_REPEAL, "§ 1 (2)", NULL, NULL, 21000101, 1);
    e->inv = AP_INV_REPEAL;
    e->inv_ev = AP_EV_ALL;
    run(&st, 21001231);
    EXPECT(U(&st, "§ 1 (2)")->det && U(&st, "§ 1 (2)")->life == AP_REPEALED, "repeal applied");
    cik_ap_state_free(&st);
    reset();
    /* the repeal class without its timing: held with an unresolved time, not applied */
    e = ev(AP_OP_REPEAL, "§ 1 (2)", NULL, NULL, 21000101, 1);
    e->inv = AP_INV_REPEAL;
    e->inv_ev = AP_EV_OP | AP_EV_TARGET | AP_EV_PAYLOAD;
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (2)")->det && has_blk(U(&st, "§ 1 (2)"), AP_B_TIME, 0) && st.napplied == 1,
           "repeal without timing held, time unresolved");
    cik_ap_state_free(&st);
    reset();
    /* an amendment class carrying a destructive type: held */
    e = ev(AP_OP_REPEAL, "§ 1 (2)", NULL, NULL, 21000101, 1);
    e->inv = AP_INV_AMEND;
    e->inv_ev = AP_EV_ALL;
    run(&st, 21001231);
    EXPECT(!U(&st, "§ 1 (2)")->det && has_blk(U(&st, "§ 1 (2)"), AP_B_HELD, 0),
           "amendment class with a repeal held");
    cik_ap_state_free(&st);
    reset();
    /* A3 Phase 2.2 integration: an unresolved commencement whose doubt is the date only
     * (force_only), read through the inventory. As a commencement instruction with all four
     * components it keeps that doubt: § 2's wording stays known, its entry into force not.
     * Unclassified (held) its doubt is operation-level: the wording is lost too. Transitional
     * (inert) it commences nothing and leaves § 2 determined. */
    for (int c = 0; c < 3; c++) {
        static const uint8_t cls[] = {AP_INV_COMMENCE, AP_INV_UNCLASSIFIED, AP_INV_TRANSIT};
        e = ev(AP_OP_COMMENCE, "§ 2", NULL, NULL, 0, 1);
        e->prom = ACT2;
        e->certain = false;
        e->force_only = true;
        e->inv = cls[c];
        e->inv_ev = AP_EV_ALL;
        crun(&st, ACT2, "§ 2", NULL);
        const ap_node *u = U(&st, "§ 2");
        EXPECT(c == 2 ? u->det && u->wd && !cik_ap_force_open(&st, u)
                      : !u->det && !u->ex && u->wd == (c == 0) &&
                            cik_ap_force_open(&st, u) == (c == 0),
               "an inventoried unresolved commencement (class %u): det %d ex %d wd %d", cls[c],
               u->det, u->ex, u->wd);
        EXPECT(u->life == AP_AWAITING && U(&st, "§ 3")->det, "only § 2 (class %u)", cls[c]);
        cik_ap_state_free(&st);
        reset();
    }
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
    test_ownership_split();
    test_ownership_engine();
    test_payload_ownership();
    test_precommencement();
    test_commencement();
    test_precommence_controls();
    test_ranges();
    test_scopes();
    test_layout();
    test_ctx_match();
    test_types();
    test_conflict();
    test_order();
    test_iorder();
    test_simul();
    test_prov();
    test_payload_bounds();
    test_compound();
    test_payload_lines();
    test_config();
    test_compound_ownership();
    test_containers();
    test_typed_evidence();
    test_typed_engine();
    test_typed_ownership();
    test_inventory();
    test_alloc_failure();
    if (failures) {
        fprintf(stderr, "test_apply: %d failures\n", failures);
        return 1;
    }
    printf("test_apply: passed\n");
    return 0;
}
