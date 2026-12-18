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
 *   2. §; 3. § */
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
             {"§ 3", "3. § A harmadik.\n", "", NULL}};

    for (size_t i = 0; i < sizeof u / sizeof u[0]; i++) {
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
    /* a line that starts like a label the splitter did not take (109. § (2): "c) rész..."
     * read as a reference) is not closing words */
    t = "(2) Arányosan kell alkalmazni, ha\na) évközben kezdődött,\nb) határozott időre vagy\n"
        "c) részmunkaidőre jött létre.\n";
    s = split(AP_K_PARAGRAPH, t);
    f = frag_of(&s, AP_K_POINT, "b");
    EXPECT(f && f->evidence == AP_OWN_UNDECIDED, "a label-like line: %d", f ? f->evidence : -1);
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
    test_precommencement();
    test_ranges();
    test_scopes();
    test_conflict();
    test_typed_evidence();
    test_typed_engine();
    test_typed_ownership();
    test_alloc_failure();
    if (failures) {
        fprintf(stderr, "test_apply: %d failures\n", failures);
        return 1;
    }
    printf("test_apply: passed\n");
    return 0;
}
