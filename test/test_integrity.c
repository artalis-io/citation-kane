/*
 * Transformation integrity (A2c.6): payload joins (src/payload) and policy 3's instruction
 * atomicity and integrity preconditions (src/qualify/qualify3.h).
 *
 * Payload: every join class, each with an adversarial case and a positive control; the
 * rendering against the joins; recovery of the view bytes from the rendering (F1); the lexicon
 * as versioned evidence (malformed files refused, its digest bound into cik-record/3 only for
 * the records an entry decided). Repair provenance (A2c.6 § 3 A7): the repair map mapped to the
 * view, every inserted space a field rests on classified, the unsafe ones refused
 * (Q_PRE_PAYLOAD_REPAIR) and the map bound into cik-record/3 only for the records that have
 * one. Atomicity: instructions across several kernel groups, a
 * refused sibling holding its instruction, singletons, overlapping relations.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/ingest/ingest.h"
#include "../src/integrity/integrity.h"
#include "../src/payload/typography.h"
#include "../src/qualify/qualify3.h"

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

static const char LEXICON[] = "cik-lexicon/1\n"
                              "inputs sha256:00\n"
                              "views 3\n"
                              "rule issues\n"
                              "Duna-Tisza\t5\n"
                              "szakkép-zettséggel\t0\n"
                              "szakképzettséggel\t7\n"
                              "szerződésszegés\t1\n"
                              "víziközmű-szolgáltató\t40\n"
                              "vízmű-szolgáltató\t3\n"
                              "vízműszolgáltató\t3\n";

static pl_lexicon LX;

static am_text_ref one_span(const char *t) {
    am_text_ref r;
    memset(&r, 0, sizeof r);
    r.count = 1;
    r.spans[0].begin = 0;
    r.spans[0].end = strlen(t);
    return r;
}

/* the payload of t as one span: its class, its single join's reason, its rendering */
static void check(const char *t, uint8_t cls, uint8_t reason, const char *rendered) {
    am_text_ref r = one_span(t);
    pl_payload p;
    cik_pl_read((const unsigned char *)t, strlen(t), &r, &LX, &p);
    EXPECT(p.cls == cls, "%s: class %s, expected %s", t, cik_pl_class_name(p.cls),
           cik_pl_class_name(cls));
    if (reason == PL_SPACE)
        EXPECT(p.n == 0, "%s: %u joins, expected none", t, p.n);
    else
        EXPECT(p.n == 1 && p.j[0].reason == reason, "%s: join %s, expected %s", t,
               p.n ? cik_pl_reason_name(p.j[0].reason) : "none", cik_pl_reason_name(reason));
    char buf[256];
    size_t len = cik_pl_render((const unsigned char *)t, strlen(t), &r, &p, buf, sizeof buf - 1);
    buf[len < sizeof buf - 1 ? len : sizeof buf - 1] = '\0';
    EXPECT(!strcmp(buf, rendered), "%s: rendered \"%s\", expected \"%s\"", t, buf, rendered);
}

static void test_joins(void) {
    /* a word break: one space, exact */
    check("a víziközmű\nszolgáltató", PL_EXACT_SOURCE, PL_SPACE, "a víziközmű szolgáltató");
    /* a space inside a line is not a join */
    check("a  b", PL_EXACT_SOURCE, PL_SPACE, "a b");
    /* a hard hyphen the lexicon attests (rc-0040), and its control: the hyphenated form
     * unattested and the joined form attested is a hyphenation point */
    check("A szerződött víziközmű-\nszolgáltató", PL_VERIFIED_NORMALISATION, PL_KEEP_HYPHEN,
          "A szerződött víziközmű-szolgáltató");
    check("a szakkép-\nzettséggel", PL_VERIFIED_NORMALISATION, PL_DROP_HYPHEN,
          "a szakképzettséggel");
    /* both forms attested: corpus frequency does not decide */
    check("a vízmű-\nszolgáltató", PL_AMBIGUOUS_PAYLOAD, PL_UNDECIDED, "a vízmű- szolgáltató");
    /* neither attested (a new legal expression): undecided */
    check("a kvantum-\nhálózat", PL_AMBIGUOUS_PAYLOAD, PL_UNDECIDED, "a kvantum- hálózat");
    /* attested in one issue only: below the threshold */
    check("szerződés-\nszegés", PL_AMBIGUOUS_PAYLOAD, PL_UNDECIDED, "szerződés- szegés");
    /* a proper name: the kept form attested */
    check("a Duna-\nTisza közén", PL_VERIFIED_NORMALISATION, PL_KEEP_HYPHEN, "a Duna-Tisza közén");
    /* an identifier: digits on both sides keep the hyphen without a space */
    check("10032000-\n01220191", PL_VERIFIED_NORMALISATION, PL_KEEP_HYPHEN, "10032000-01220191");
    /* a suspended compound, and with a comma */
    check("hit-\nés vallásügyi", PL_EXACT_SOURCE, PL_SUSPENDED, "hit- és vallásügyi");
    check("víz-\n, csatornadíj", PL_EXACT_SOURCE, PL_SUSPENDED, "víz- , csatornadíj");
    /* an EU act number across a line; its control, a slash at a line end before a quotation */
    check("2007/575/\nEK irányelv", PL_VERIFIED_NORMALISATION, PL_NONE, "2007/575/EK irányelv");
    check("és/\n„x”", PL_EXACT_SOURCE, PL_SPACE, "és/ „x”");
    /* a bare dash between words is a word break */
    check("a\n-\nb", PL_EXACT_SOURCE, PL_SPACE, "a - b");
    /* a hyphen with nothing after the quotation marks: undecided */
    check("„x-\n”", PL_AMBIGUOUS_PAYLOAD, PL_UNDECIDED, "„x- ”");
    /* a dropped hyphen needs a lower-case continuation */
    check("szakkép-\nZettséggel", PL_AMBIGUOUS_PAYLOAD, PL_UNDECIDED, "szakkép- Zettséggel");
}

static void test_no_lexicon(void) {
    const char *t = "A víziközmű-\nszolgáltató";
    am_text_ref r = one_span(t);
    pl_payload p;
    cik_pl_read((const unsigned char *)t, strlen(t), &r, NULL, &p);
    EXPECT(p.cls == PL_AMBIGUOUS_PAYLOAD && p.n == 1 && p.j[0].reason == PL_UNDECIDED,
           "without a lexicon a hyphen join is undecided");
    /* the character rules do not need it */
    const char *u = "10032000-\n01220191";
    am_text_ref s = one_span(u);
    cik_pl_read((const unsigned char *)u, strlen(u), &s, NULL, &p);
    EXPECT(p.cls == PL_VERIFIED_NORMALISATION && !p.lexicon, "identifiers need no lexicon");
}

/* F1: the rendering with its joins undone is the view: its tokens, each stored join's view
 * bytes between them, a single space at every other break */
static void test_recovery(void) {
    const char *t = "  „A szerződött víziközmű-\n  szolgáltató a szakkép-\nzettséggel\n"
                    "és  a 2007/575/\nEK hit-\nés a vízmű-\nszolgáltató”  ";
    size_t tn = strlen(t);
    am_text_ref r = one_span(t);
    pl_payload p;
    cik_pl_read((const unsigned char *)t, tn, &r, &LX, &p);
    EXPECT(p.n == 5 && p.breaks == 6 && p.cls == PL_AMBIGUOUS_PAYLOAD, "%u joins over %u breaks",
           p.n, p.breaks);
    char out[512];
    size_t len = cik_pl_render((const unsigned char *)t, tn, &r, &p, out, sizeof out);
    /* undo */
    char back[512];
    size_t bl = 0, pos = 0;
    for (uint32_t k = 0; k < p.n; k++) {
        const pl_join *j = &p.j[k];
        memcpy(back + bl, out + pos, (size_t)j->at - pos);
        bl += (size_t)j->at - pos;
        size_t from = (size_t)j->left - (j->reason == PL_DROP_HYPHEN);
        memcpy(back + bl, t + from, (size_t)j->right - from);
        bl += (size_t)j->right - from;
        pos = (size_t)j->at + (j->reason == PL_SUSPENDED || j->reason == PL_UNDECIDED);
    }
    memcpy(back + bl, out + pos, len - pos);
    bl += len - pos;
    /* the reference */
    char want[512];
    size_t wl = 0, i = 0;
    uint32_t k = 0;
    while (i < tn && (t[i] == ' ' || t[i] == '\n'))
        i++;
    while (i < tn) {
        if (t[i] != ' ' && t[i] != '\n') {
            want[wl++] = t[i++];
            continue;
        }
        size_t e = i;
        while (e < tn && (t[e] == ' ' || t[e] == '\n'))
            e++;
        if (e == tn)
            break;
        if (k < p.n && p.j[k].left == i) {
            memcpy(want + wl, t + i, e - i);
            wl += e - i;
            k++;
        } else
            want[wl++] = ' ';
        i = e;
    }
    EXPECT(bl == wl && !memcmp(back, want, wl), "recovered \"%.*s\", expected \"%.*s\"", (int)bl,
           back, (int)wl, want);
}

/* joins across spans: an excluded footnote between two spans */
static void test_spans(void) {
    const char *t = "a víziközmű-[1]szolgáltató b";
    am_text_ref r;
    memset(&r, 0, sizeof r);
    r.count = 2;
    r.spans[0].begin = 0;
    r.spans[0].end = 15; /* "a víziközmű-" (í, ö and ű are two bytes each) */
    r.spans[1].begin = 18;
    r.spans[1].end = strlen(t);
    r.excluded_count = 1;
    r.excluded[0].begin = 15;
    r.excluded[0].end = 18;
    r.excluded_reason[0] = AM_EXCLUDED_FOOTNOTE;
    pl_payload p;
    cik_pl_read((const unsigned char *)t, strlen(t), &r, &LX, &p);
    EXPECT(p.n == 1 && p.j[0].reason == PL_KEEP_HYPHEN && p.j[0].left == 15 && p.j[0].right == 18,
           "a span boundary is a join");
    char out[64];
    size_t len = cik_pl_render((const unsigned char *)t, strlen(t), &r, &p, out, sizeof out);
    EXPECT(len == strlen("a víziközmű-szolgáltató b") &&
               !memcmp(out, "a víziközmű-szolgáltató b", len),
           "rendered across the footnote");
}

static void test_lexicon(void) {
    pl_lexicon x;
    const char *bad[] = {
        "",
        "cik-lexicon/2\ninputs sha256:00\nviews 1\nrule issues\n",
        "cik-lexicon/1\ninputs sha256:00\nviews 1\nrule issues\nb\t1\na\t1\n", /* unsorted */
        "cik-lexicon/1\ninputs sha256:00\nviews 1\nrule issues\na\t1\na\t1\n", /* duplicate */
        "cik-lexicon/1\ninputs sha256:00\nviews 1\nrule issues\na\tx\n",
        "cik-lexicon/1\ninputs sha256:00\nviews 1\nrule issues\na\n",
        "cik-lexicon/1\nnope\nviews 1\nrule issues\n",
        "cik-lexicon/1\ninputs sha256:00\nviews 1\nrule issues\na\t1", /* no final newline */
    };
    for (size_t k = 0; k < sizeof bad / sizeof bad[0]; k++) {
        EXPECT(cik_pl_lexicon_load(&A, (const unsigned char *)bad[k], strlen(bad[k]), &x) != CIK_OK,
               "malformed lexicon %zu accepted", k);
        EXPECT(x.n == 0 && !x.bytes, "failed load leaves the lexicon empty");
    }
    EXPECT(LX.n == 7, "%zu entries", LX.n);
    EXPECT(cik_pl_lexicon_issues(&LX, (const unsigned char *)"Duna-Tisza", 10) == 5, "lookup");
    EXPECT(cik_pl_lexicon_issues(&LX, (const unsigned char *)"Duna-Tisz", 9) == 0, "prefix");
    EXPECT(cik_pl_lexicon_issues(NULL, (const unsigned char *)"Duna-Tisza", 10) == 0, "none");
}

/* ---- policy 3 ------------------------------------------------------------------------------ */

static am_edit edit(uint64_t cb, uint64_t ce, uint64_t ob, uint64_t oe) {
    am_edit e;
    memset(&e, 0, sizeof e);
    e.carrier_span.begin = cb;
    e.carrier_span.end = ce;
    e.opening_words.begin = ob;
    e.opening_words.end = oe;
    e.support = AM_SUPPORTED;
    return e;
}

static void test_instructions(void) {
    am_edit e[5];
    /* two groups of one carrier (one per replacement pair); two list items under shared
     * opening words; an unrelated carrier; the first carrier again, later */
    e[0] = edit(10, 50, 0, 0);
    e[1] = edit(10, 50, 0, 0);
    e[2] = edit(60, 70, 55, 59);
    e[3] = edit(71, 80, 55, 59);
    e[4] = edit(10, 50, 0, 0);
    am_edits ed = {e, 5, 5, NULL, 0, 0, NULL, 0, 0};
    uint32_t inst[5];
    cik_q_instructions(&ed, inst);
    EXPECT(inst[0] == 0 && inst[1] == 0 && inst[4] == 0, "one carrier, one instruction");
    EXPECT(inst[2] == 2 && inst[3] == 3, "list items are separate instructions");
}

static void test_atomic(void) {
    q_verdict v[5] = {{Q_APPLICATION, 0, 0},
                      {Q_REFUSED, 0, 0},
                      {Q_APPLICATION, 0, 0},
                      {Q_APPLICATION, 0, 0},
                      {Q_STRUCTURAL, Q_NO_WITNESS, Q_NO_WITNESS}};
    uint32_t inst[5] = {0, 0, 2, 2, 4};
    cik_q_atomic(v, inst, 5);
    EXPECT(v[0].level == Q_IDENTITY && v[0].reasons == Q_PRE_INSTRUCTION &&
               (v[0].all & Q_PRE_INSTRUCTION),
           "a refused sibling in another group holds the instruction");
    EXPECT(v[1].level == Q_REFUSED && !(v[1].all & Q_PRE_INSTRUCTION),
           "the cause is not held by itself");
    EXPECT(v[2].level == Q_APPLICATION && v[3].level == Q_APPLICATION && !v[2].all,
           "a whole instruction qualifies");
    EXPECT(v[4].level == Q_STRUCTURAL && v[4].all == Q_NO_WITNESS, "a singleton is unchanged");
    /* two records below application: each is held by the other */
    q_verdict w[2] = {{Q_IDENTITY, Q_PRE_TIME, Q_PRE_TIME}, {Q_STRUCTURAL, Q_NO_WITNESS, 0}};
    uint32_t in2[2] = {0, 0};
    cik_q_atomic(w, in2, 2);
    EXPECT(w[0].reasons == (Q_PRE_TIME | Q_PRE_INSTRUCTION), "identity gains the reason");
    EXPECT(w[1].level == Q_STRUCTURAL && w[1].reasons == Q_NO_WITNESS &&
               (w[1].all & Q_PRE_INSTRUCTION),
           "structural keeps its identity reasons");
    for (unsigned k = 0; k < 2; k++)
        EXPECT(!(w[k].all & (3u << 30)), "the scratch bits are cleared");
}

static void test_qualify3(void) {
    am_edit e = edit(0, 4, 0, 0);
    e.operation = AM_REPLACE_TEXT;
    e.commences.kind = AM_TIME_ABSOLUTE;
    q_ids ids;
    memset(&ids, 0, sizeof ids);
    /* no witness: structural; the integrity precondition is counted, not a reason */
    q_verdict v = cik_q_qualify3(&e, "TV/2020/1", &ids, NULL, NULL, 0, Q_PRE_PAYLOAD_JOIN);
    EXPECT(v.level == Q_STRUCTURAL && !(v.reasons & Q_PRE_PAYLOAD_JOIN) &&
               (v.all & Q_PRE_PAYLOAD_JOIN),
           "structural keeps identity's reasons");
    e.support = AM_REFUSED;
    v = cik_q_qualify3(&e, "TV/2020/1", &ids, NULL, NULL, 0, Q_PRE_SEMANTICS);
    EXPECT(v.level == Q_REFUSED, "refused stays refused");
    /* the instruction bit is the atomic pass's, never a caller's */
    e.support = AM_SUPPORTED;
    v = cik_q_qualify3(&e, "TV/2020/1", &ids, NULL, NULL, 0, Q_PRE_INSTRUCTION);
    EXPECT(!(v.all & Q_PRE_INSTRUCTION), "Q_PRE_INSTRUCTION is set only by cik_q_atomic");
}

/* cik-record/3 binds the joins, and the lexicon's digest only where an entry decided */
static void test_ids3(void) {
    const char *t = "A víziközmű-\nszolgáltató";
    am_edit e = edit(0, strlen(t), 0, 0);
    e.new_text = one_span(t);
    am_edits ed = {&e, 1, 1, NULL, 0, 0, NULL, 0, 0};
    uint32_t inst = 0;
    pl_lexicon other = LX;
    other.digest[0] ^= 1;
    q_payloads p;
    cik_q_payloads((const unsigned char *)t, strlen(t), &e, &LX, NULL, &p);
    q_ids a, b;
    memset(&a, 0, sizeof a);
    memset(&b, 0, sizeof b);
    cik_q_ids3(&ed, 0, &inst, &p, &LX, &a);
    cik_q_ids3(&ed, 0, &inst, &p, &other, &b);
    EXPECT(memcmp(a.record, b.record, 32), "a new lexicon changes a dependent record");
    const char *u = "A víziközmű\nszolgáltató";
    e.new_text = one_span(u);
    e.carrier_span.end = strlen(u);
    cik_q_payloads((const unsigned char *)u, strlen(u), &e, &LX, NULL, &p);
    memset(&a, 0, sizeof a);
    memset(&b, 0, sizeof b);
    cik_q_ids3(&ed, 0, &inst, &p, &LX, &a);
    cik_q_ids3(&ed, 0, &inst, &p, &other, &b);
    EXPECT(!memcmp(a.record, b.record, 32), "a record no entry decided does not depend on it");
}

/* ---- repair provenance (A2c.6 § 3 A7) ------------------------------------------------------- */

/* the byte offset of the n-th (0-based) occurrence of needle in t */
static uint64_t at_of(const char *t, const char *needle, unsigned nth) {
    const char *p = t;
    for (;;) {
        const char *q = strstr(p, needle);
        if (!q)
            return UINT64_MAX;
        if (!nth--)
            return (uint64_t)(q - t);
        p = q + 1;
    }
}

/* the field [b, e) of t with the inserted spaces ins[0..m): the provenance of the field */
static pl_provenance prov(const char *t, uint64_t b, uint64_t e, const uint64_t *ins, size_t m) {
    am_text_ref r;
    memset(&r, 0, sizeof r);
    r.count = 1;
    r.spans[0].begin = b;
    r.spans[0].end = e;
    pl_repairs rp = {ins, m, {0}};
    pl_provenance v;
    cik_pl_provenance((const unsigned char *)t, strlen(t), &r, &rp, &v);
    return v;
}

static void test_provenance(void) {
    /* R/2016/EMMI/21 § 2 (issue 2016-125): the repair put a space between two opening
     * quotation marks ("az„„A" became "az „ „A"); the kernel read only the inner quotation.
     * The insertion is outside the payload, across its quotation mark: a boundary, refused */
    const char *q = "helyébe az „ „A családi napközi\nműködésének követelményei”című "
                    "módszertani útmutatóban” szöveg lép";
    uint64_t b = at_of(q, "A csal", 0), e = at_of(q,
                                                  "\xe2\x80\x9d"
                                                  "c",
                                                  0);
    uint64_t ins[2] = {at_of(q,
                             " \xe2\x80\x9e"
                             "A",
                             0),
                       at_of(q, "az \xe2\x80\x9e", 0) + 2};
    uint64_t sorted[2] = {ins[1], ins[0]};
    pl_provenance v = prov(q, b, e, sorted, 2);
    EXPECT(v.n == 2 && v.unsafe && v.i[0].cls == PL_INS_BOUNDARY && v.i[1].cls == PL_INS_BOUNDARY &&
               !v.i[0].safe && !v.i[1].safe,
           "a space between quotation marks: %u insertions, unsafe %d, classes %s %s", v.n,
           v.unsafe, cik_pl_ins_class_name(v.i[0].cls), cik_pl_ins_class_name(v.i[1].cls));
    /* the same insertion with the payload the whole outer quotation: next to a quotation
     * mark inside the payload, refused */
    b = at_of(q,
              "\xe2\x80\x9e"
              " \xe2\x80\x9e",
              0);
    e = at_of(q,
              "\xe2\x80\x9d"
              " sz",
              0);
    v = prov(q, b, e, &ins[0], 1);
    EXPECT(v.n == 1 && v.unsafe && v.i[0].cls == PL_INS_QUOTE,
           "a space next to an inner quotation mark: class %s", cik_pl_ins_class_name(v.i[0].cls));
    /* a space inside a payload word ("szakképzettséggel" split): two lower-case letters,
     * and nothing but the extraction says the print has a space there */
    const char *w = "„a szak képzettséggel rendelkező”";
    uint64_t sp = at_of(w, "k k", 0) + 1;
    v = prov(w, at_of(w, "a szak", 0), at_of(w, "\xe2\x80\x9d", 0), &sp, 1);
    EXPECT(v.n == 1 && v.unsafe && v.i[0].cls == PL_INS_WORD && !v.i[0].safe,
           "a space inside a payload word: class %s safe %d", cik_pl_ins_class_name(v.i[0].cls),
           v.i[0].safe);
    /* after punctuation, and between a digit and a letter: refused */
    const char *u = "a 2.pontja, és a 3 b) alpontja";
    uint64_t pu[2] = {at_of(u, ", ", 0) + 1, at_of(u, "3 b", 0) + 1};
    v = prov(u, 0, strlen(u), pu, 2);
    EXPECT(v.n == 2 && v.unsafe && v.i[0].cls == PL_INS_PUNCT && v.i[1].cls == PL_INS_OTHER,
           "punctuation and a digit: classes %s %s", cik_pl_ins_class_name(v.i[0].cls),
           cik_pl_ins_class_name(v.i[1].cls));
    /* at the payload's edge, before its first token: a boundary */
    const char *g = "az „ A szöveg”";
    uint64_t gl = at_of(g, " A", 0);
    v = prov(g, gl, at_of(g, "\xe2\x80\x9d", 0), &gl, 1);
    EXPECT(v.n == 1 && v.unsafe && v.i[0].cls == PL_INS_BOUNDARY, "leading space: %s",
           cik_pl_ins_class_name(v.i[0].cls));
    /* the safe case: outside the payload, beyond an intact run of delimiting marks
     * ("a„P”szöveg" became "a „P” szöveg"); the commonest insertion of the corpus */
    const char *o = "helyébe a „hivatalos honlap” szöveg lép";
    uint64_t oi[2] = {at_of(o, " \xe2\x80\x9e", 0), at_of(o, "\xe2\x80\x9d ", 0) + 3};
    v = prov(o, at_of(o, "hivatalos", 0), at_of(o, "\xe2\x80\x9d", 0), oi, 2);
    EXPECT(v.n == 2 && !v.unsafe && v.i[0].cls == PL_INS_OUTSIDE && v.i[1].cls == PL_INS_OUTSIDE &&
               v.i[0].safe && v.i[1].safe,
           "outside the marks: %u, unsafe %d, %s %s", v.n, v.unsafe,
           cik_pl_ins_class_name(v.i[0].cls), cik_pl_ins_class_name(v.i[1].cls));
    /* outside a run of two marks, the run intact: still outside */
    const char *o2 = "az „„A szöveg”";
    uint64_t o2i = at_of(o2, " \xe2\x80\x9e", 0);
    v = prov(o2, at_of(o2, "A sz", 0), at_of(o2, "\xe2\x80\x9d", 0), &o2i, 1);
    EXPECT(v.n == 1 && !v.unsafe && v.i[0].cls == PL_INS_OUTSIDE, "outside a run of marks: %s",
           cik_pl_ins_class_name(v.i[0].cls));
    /* between two closing marks ("alkalmatlan””" became "alkalmatlan” ”"): a boundary */
    const char *cc = "„a „szolgálatra alkalmatlan” ” szöveg lép";
    uint64_t cci = at_of(cc, "\xe2\x80\x9d \xe2\x80\x9d", 0) + 3;
    v = prov(cc, at_of(cc, "a \xe2\x80\x9e", 0), at_of(cc, "alkalmatlan", 0) + 11, &cci, 1);
    EXPECT(v.n == 1 && v.unsafe && v.i[0].cls == PL_INS_BOUNDARY, "between closing marks: %s",
           cik_pl_ins_class_name(v.i[0].cls));
    /* a mark, whitespace, then the payload ("az„ , illetve" became "az „ , illetve"): the
     * run between the insertion and the payload is not marks alone */
    const char *ws2 = "az „ , illetve” szövegrész";
    uint64_t wsi = at_of(ws2, " \xe2\x80\x9e", 0);
    v = prov(ws2, at_of(ws2, ",", 0), at_of(ws2, "\xe2\x80\x9d", 0), &wsi, 1);
    EXPECT(v.n == 1 && v.unsafe && v.i[0].cls == PL_INS_BOUNDARY, "mark and whitespace: %s",
           cik_pl_ins_class_name(v.i[0].cls));
    /* an insertion far from the field is not the field's */
    const char *f = "a payload here, and far away glued words";
    uint64_t fa = at_of(f, " words", 0);
    v = prov(f, 0, at_of(f, ",", 0), &fa, 1);
    EXPECT(v.n == 0 && !v.unsafe, "a remote insertion: %u", v.n);
    /* positive control: a payload without insertions, and no repair map at all */
    v = prov(w, 0, strlen(w), NULL, 0);
    EXPECT(v.n == 0 && !v.unsafe, "no insertions");
    am_text_ref r = one_span(w);
    cik_pl_provenance((const unsigned char *)w, strlen(w), &r, NULL, &v);
    EXPECT(v.n == 0 && !v.unsafe, "no repair map");
    /* a byte that is not a space: the map does not fit the text */
    uint64_t nb = at_of(w, "szak", 0);
    v = prov(w, 0, strlen(w), &nb, 1);
    EXPECT(v.n == 1 && v.unsafe && v.i[0].cls == PL_INS_OTHER, "not a space: %s",
           cik_pl_ins_class_name(v.i[0].cls));
    /* the bound: more than PL_INS_MAX insertions are unsafe whatever their class */
    char many[512] = "";
    uint64_t mi[PL_INS_MAX + 2];
    for (unsigned k = 0; k < PL_INS_MAX + 2; k++) {
        size_t at = strlen(many);
        strcat(many, k ? " ab" : "ab");
        if (k)
            mi[k - 1] = at;
    }
    v = prov(many, 0, strlen(many), mi, PL_INS_MAX + 1);
    EXPECT(v.n == PL_INS_MAX + 1 && v.overflow && v.unsafe, "the bound: %u overflow %d", v.n,
           v.overflow);
}

/* the repair map through the view's source map */
static void test_repairs_view(void) {
    cik_options o = CIK_OPTIONS_INIT;
    cik_context *ctx = NULL;
    const char *t = "Elso sor ez\nMasodik sor az ott\nHarmadik\n";
    size_t start = at_of(t, "Masodik", 0);
    cik_ing_view *v = NULL;
    if (cik_context_create(&o, &ctx) ||
        cik_ing_view_make(ctx, t, strlen(t), start, strlen(t), 2016, 0, &v)) {
        EXPECT(0, "view: %s", cik_last_error());
        cik_context_free(ctx);
        return;
    }
    /* one before the region (not in the view), two inside */
    uint64_t issue[3] = {at_of(t, " sor ez", 0), at_of(t, " sor az", 0), at_of(t, " ott", 0)};
    uint64_t out[3];
    size_t n = 9;
    EXPECT(cik_pl_repairs_view(v, issue, 3, out, &n) == CIK_OK && n == 2, "mapped %zu", n);
    EXPECT(n == 2 && v->text[out[0]] == ' ' && v->text[out[1]] == ' ' &&
               !memcmp(v->text + out[0], " sor az", 7) && !memcmp(v->text + out[1], " ott", 4),
           "the view offsets");
    /* not ascending, and a byte that is no space: the map is not this text's */
    uint64_t back[2] = {issue[2], issue[1]};
    EXPECT(cik_pl_repairs_view(v, back, 2, out, &n) == CIK_ERROR_INVALID_ARGUMENT, "not ascending");
    uint64_t letter = at_of(t, "sor az", 0);
    EXPECT(cik_pl_repairs_view(v, &letter, 1, out, &n) == CIK_ERROR_INVALID_ARGUMENT,
           "not a space");
    EXPECT(cik_pl_repairs_view(v, NULL, 0, out, &n) == CIK_OK && n == 0, "no insertions");
    cik_ing_view_free(v);
    cik_context_free(ctx);
}

/* Q_PRE_PAYLOAD_REPAIR, and cik-record/3 binding the repair map only where a field has an
 * insertion */
static void test_repair_qualify(void) {
    const char *t = "az „ „A családi napközi”című";
    uint64_t sp = at_of(t, "az \xe2\x80\x9e", 0) + 2;
    am_edit e = edit(0, strlen(t), 0, 0);
    e.new_text.count = 1;
    e.new_text.spans[0].begin = at_of(t, "A csal", 0);
    e.new_text.spans[0].end = at_of(t, "\xe2\x80\x9d", 0);
    am_edits ed = {&e, 1, 1, NULL, 0, 0, NULL, 0, 0};
    uint32_t inst = 0;
    pl_repairs rp = {&sp, 1, {1}}, rq = {&sp, 1, {2}};
    q_payloads p, p0;
    cik_q_payloads((const unsigned char *)t, strlen(t), &e, &LX, &rp, &p);
    EXPECT(cik_q_payload_pre(&p) == Q_PRE_PAYLOAD_REPAIR && cik_q_payload_repaired(&p),
           "the EMMI boundary insertion is refused");
    cik_q_payloads((const unsigned char *)t, strlen(t), &e, &LX, NULL, &p0);
    EXPECT(cik_q_payload_pre(&p0) == 0 && !cik_q_payload_repaired(&p0), "without a map");
    q_ids a, b, c;
    memset(&a, 0, sizeof a);
    memset(&b, 0, sizeof b);
    memset(&c, 0, sizeof c);
    cik_q_ids3(&ed, 0, &inst, &p, &LX, &a);
    cik_q_payloads((const unsigned char *)t, strlen(t), &e, &LX, &rq, &p);
    cik_q_ids3(&ed, 0, &inst, &p, &LX, &b);
    cik_q_ids3(&ed, 0, &inst, &p0, &LX, &c);
    EXPECT(memcmp(a.record, b.record, 32), "a new repair map changes a record that has one");
    EXPECT(memcmp(a.record, c.record, 32), "the insertion is bound");
    /* a record with no insertion keeps its digest under any map */
    const char *u = "az „A családi napközi” című";
    e.new_text.spans[0].begin = at_of(u, "A csal", 0);
    e.new_text.spans[0].end = at_of(u, "\xe2\x80\x9d", 0);
    e.carrier_span.end = strlen(u);
    uint64_t far = at_of(u, " c\xc3\xadm", 0) + 0;
    pl_repairs rf = {&far, 0, {1}};
    cik_q_payloads((const unsigned char *)u, strlen(u), &e, &LX, &rf, &p);
    memset(&a, 0, sizeof a);
    memset(&b, 0, sizeof b);
    cik_q_ids3(&ed, 0, &inst, &p, &LX, &a);
    cik_q_payloads((const unsigned char *)u, strlen(u), &e, &LX, NULL, &p);
    cik_q_ids3(&ed, 0, &inst, &p, &LX, &b);
    EXPECT(!memcmp(a.record, b.record, 32) && cik_q_payload_pre(&p) == 0,
           "a record without insertions does not depend on the map");
    /* an accepted insertion (outside the marks) qualifies, and is still bound */
    const char *w = "az „A családi napközi” című";
    uint64_t ws_ = at_of(w, " \xe2\x80\x9e", 0);
    e.new_text.spans[0].begin = at_of(w, "A csal", 0);
    e.new_text.spans[0].end = at_of(w, "\xe2\x80\x9d", 0);
    e.carrier_span.end = strlen(w);
    pl_repairs ro = {&ws_, 1, {1}}, ro2 = {&ws_, 1, {2}};
    cik_q_payloads((const unsigned char *)w, strlen(w), &e, &LX, &ro, &p);
    EXPECT(cik_q_payload_pre(&p) == 0 && cik_q_payload_repaired(&p), "outside: accepted, recorded");
    memset(&a, 0, sizeof a);
    memset(&b, 0, sizeof b);
    cik_q_ids3(&ed, 0, &inst, &p, &LX, &a);
    cik_q_payloads((const unsigned char *)w, strlen(w), &e, &LX, &ro2, &p);
    cik_q_ids3(&ed, 0, &inst, &p, &LX, &b);
    EXPECT(memcmp(a.record, b.record, 32), "a new map changes a record with an accepted insertion");
    /* the precondition holds an identity-qualified record at identity, like the others */
    e.operation = AM_REPLACE_TEXT;
    e.commences.kind = AM_TIME_ABSOLUTE;
    q_ids ids;
    memset(&ids, 0, sizeof ids);
    q_verdict v = cik_q_qualify3(&e, "TV/2020/1", &ids, NULL, NULL, 0, Q_PRE_PAYLOAD_REPAIR);
    EXPECT((v.all & Q_PRE_PAYLOAD_REPAIR) && v.level != Q_APPLICATION, "counted, not applied");
}

/* ---- the independent operation reading ----------------------------------------------------- */

static void label(const char *t, uint8_t kind, const char *lab, bool heading) {
    sem_label l;
    cik_sem_label((const unsigned char *)t, 0, strlen(t), &l);
    EXPECT(l.kind == kind && !strcmp(l.label, lab) && l.heading == heading,
           "%s: kind %u \"%s\" heading %d, expected %u \"%s\" %d", t, l.kind, l.label, l.heading,
           kind, lab, heading);
}

static void test_labels(void) {
    label("(1a) A kérelem", CA_PARAGRAPH, "(1a)", false);
    label("\xe2\x80\x9e(2) A kérelem", CA_PARAGRAPH, "(2)", false);
    label("7a. fogyatékos gyermek:", CA_POINT, "7a.", false);
    label("3.7. pont", CA_POINT, "3.7.", false);
    label("c) a díj", CA_POINT, "c)", false);
    label("ba) a díj", CA_POINT, "ba)", false);
    label("63/A. \xc2\xa7 (1) A", CA_SECTION, "63/A", false);
    label("12. \xc2\xa7 A", CA_SECTION, "12", false);
    label("IX/A. FEJEZET HONVÉDELMI BÍRSÁG", CA_CHAPTER, "IX/A", false);
    label("2. mell\xc3\xa9klet a 5/2020. rendelethez", CA_ANNEX, "2", false);
    label("2/d. Az ellátásért felelős\n5/F. \xc2\xa7 (1)", CA_NONE, "", true);
    label("Mulasztási bírság\n63/A. \xc2\xa7 (1) A", CA_NONE, "", true);
    label("Ha a kérelem\nalapján", CA_NONE, "", false);
    /* a section sign before the line: a reference inside the text, not a heading */
    label("A 6. \xc2\xa7 szerint\n7. \xc2\xa7 (1)", CA_NONE, "", false);
}

/* one instruction t: the carrier the whole text, the new text from the opening mark of
 * `payload` to its closing mark */
static uint32_t sem(const char *t, uint8_t op, const char *target, const char *payload,
                    uint32_t sentences, uint8_t scope, bool old) {
    static vf_chain chain;
    am_edit e;
    memset(&e, 0, sizeof e);
    e.operation = op;
    e.support = AM_SUPPORTED;
    e.carrier_span.begin = 0;
    e.carrier_span.end = strlen(t);
    e.target_count = 1;
    snprintf(e.targets[0].from, sizeof e.targets[0].from, "%s", target);
    e.targets[0].scope = scope;
    e.sentences = sentences;
    if (payload) { /* from the payload's first words to its closing mark */
        const char *p = strstr(t, payload), *q = strstr(p, "\xe2\x80\x9d");
        e.new_text.count = 1;
        e.new_text.spans[0].begin = (uint64_t)(p - t);
        e.new_text.spans[0].end = (uint64_t)((q ? q : t + strlen(t)) - t);
    }
    if (old) {
        e.old_text.count = 1;
        e.old_text.spans[0].begin = 0;
        e.old_text.spans[0].end = 1;
    }
    sem_reading r;
    cik_sem_check((const unsigned char *)t, strlen(t), &e, &chain, &r);
    return r.bits & SEM_DISAGREE;
}

static void test_semantics(void) {
    /* S2: a point inserted into a paragraph, recorded at the paragraph (rc-0011's mechanism);
     * the control records the point */
    const char *ins = "Az R. 2. \xc2\xa7 (1) bekezd\xc3\xa9se a k\xc3\xb6vetkez\xc5\x91 c) ponttal "
                      "eg\xc3\xa9sz\xc3\xbcl ki:\n\xe2\x80\x9e"
                      "c) elválasztott rendszerű csatornahálózat\xe2\x80\x9d";
    EXPECT(sem(ins, AM_INSERT, "TV/2011/209 \xc2\xa7 2 (1)", "c) elv", 0, 0, false) ==
               SEM_GRANULARITY,
           "a point recorded at its paragraph");
    EXPECT(sem(ins, AM_INSERT, "TV/2011/209 \xc2\xa7 2 (1) c)", "c) elv", 0, 0, false) == 0,
           "the point recorded as the point");
    EXPECT(sem(ins, AM_INSERT, "TV/2011/209 \xc2\xa7 2 (1) d)", "c) elv", 0, 0, false) ==
               SEM_GRANULARITY,
           "another point's label");
    /* a numbered point with a letter ("4a.") has no address in the grammar: at its section it
     * is refused (rc-0011, rc-0465) */
    const char *num =
        "Az R. 2. \xc2\xa7-a a k\xc3\xb6vetkez\xc5\x91 4a. ponttal eg\xc3\xa9sz\xc3\xbcl "
        "ki:\n\xe2\x80\x9e"
        "4a. elválasztott\xe2\x80\x9d";
    EXPECT(sem(num, AM_INSERT, "TV/2011/209 \xc2\xa7 2", "4a. elv", 0, 0, false) == SEM_GRANULARITY,
           "a lettered point recorded at its section");
    /* S5: a heading inside a section's payload (rc-0252); the control opens with its label */
    const char *head =
        "Az \xc3\x89ltv. a k\xc3\xb6vetkez\xc5\x91 63/A. \xc2\xa7-sal \xc3\xa9s az azt "
        "megel\xc5\x91z\xc5\x91 alc\xc3\xadmmel eg\xc3\xa9sz\xc3\xbcl ki:\n\xe2\x80\x9e"
        "Mulasztási bírság\n63/A. \xc2\xa7 (1) A bírság\xe2\x80\x9d";
    EXPECT(sem(head, AM_INSERT, "TV/2008/46 \xc2\xa7 63/A", "Mulasztási", 0, 0, false) ==
               SEM_HEADING,
           "a heading in the section's payload");
    EXPECT(sem(head, AM_INSERT, "TV/2008/46 \xc2\xa7 63/A", "63/A. \xc2\xa7 (1)", 0, 0, false) == 0,
           "the section's payload alone");
    /* S3: a sentence re-enacted as its paragraph; the control records the sentence */
    const char *sent = "Az R. 5. \xc2\xa7 (2) bekezd\xc3\xa9s m\xc3\xa1sodik mondata hely\xc3\xa9"
                       "be a k\xc3\xb6vetkez\xc5\x91 mondat l\xc3\xa9p:\n\xe2\x80\x9e"
                       "A díj tíz.\xe2\x80\x9d";
    EXPECT(sem(sent, AM_REENACT, "TV/2000/1 \xc2\xa7 5 (2)", "A díj", 0, 0, false) & SEM_SCOPE,
           "a sentence recorded as its paragraph");
    EXPECT(sem(sent, AM_REENACT, "TV/2000/1 \xc2\xa7 5 (2)", "A díj", 2, 0, false) == 0,
           "the sentence recorded");
    /* S3: the opening words; the control has the opening scope */
    const char *open =
        "Az R. 5. \xc2\xa7 (2) bekezd\xc3\xa9s nyit\xc3\xb3 sz\xc3\xb6vegr\xc3\xa9sze "
        "hely\xc3\xa9"
        "be a k\xc3\xb6vetkez\xc5\x91 rendelkez\xc3\xa9s l\xc3\xa9p:\n"
        "\xe2\x80\x9e(2) A kérelemben\xe2\x80\x9d";
    EXPECT(sem(open, AM_REENACT, "TV/2000/1 \xc2\xa7 5 (2)", "(2) A k", 0, 0, false) == SEM_SCOPE,
           "the opening words recorded as the paragraph");
    EXPECT(sem(open, AM_REENACT, "TV/2000/1 \xc2\xa7 5 (2)", "(2) A k", 0, AC_SCOPE_OPENING,
               false) == 0,
           "the opening words recorded as such");
    /* S1: a repeal recorded as a re-enactment; the control is the repeal */
    const char *rep = "Hat\xc3\xa1ly\xc3\xa1t veszti az R. 5. \xc2\xa7-a.";
    EXPECT(sem(rep, AM_REENACT, "TV/2000/1 \xc2\xa7 5", NULL, 0, 0, false) == SEM_OPERATION,
           "a repeal read as a re-enactment");
    EXPECT(sem(rep, AM_REPEAL, "TV/2000/1 \xc2\xa7 5", NULL, 0, 0, false) == 0, "the repeal");
    /* S1/S3: a phrase repeal recorded as the whole instrument's repeal (rc-0025); the control
     * repeals the instrument */
    const char *ph = "Hat\xc3\xa1ly\xc3\xa1t veszti az R. 1. \xc2\xa7 (2) bekezd\xc3\xa9s b) "
                     "pontj\xc3\xa1"
                     "ban a \xe2\x80\x9etelephely\xc3\xa9t,\xe2\x80\x9d sz\xc3\xb6vegr\xc3"
                     "\xa9sz.";
    EXPECT(sem(ph, AM_REPEAL, "R/2011/KIM/42", NULL, 0, 0, false) == SEM_SCOPE,
           "a phrase repeal read as the instrument's");
    const char *whole = "Hat\xc3\xa1ly\xc3\xa1t veszti a 42/2011. (XII. 31.) KIM rendelet.";
    EXPECT(sem(whole, AM_REPEAL, "R/2011/KIM/42", NULL, 0, 0, false) == 0,
           "the instrument's repeal");
    /* S3: a commencement cancelled for words, recorded for the unit (rc-0090) */
    const char *cc = "Nem l\xc3\xa9p hat\xc3\xa1lyba az R. 60. \xc2\xa7 (9) bekezd\xc3\xa9s\xc3\xa9"
                     "ben az \xe2\x80\x9e"
                     "az a) pont eset\xc3\xa9n\xe2\x80\x9d sz\xc3\xb6vegr\xc3\xa9sz.";
    EXPECT(sem(cc, AM_CANCEL_COMMENCEMENT, "R/2023/KORM/302 \xc2\xa7 60 (9)", NULL, 0, 0, false) ==
               SEM_SCOPE,
           "words cancelled, recorded for the unit");
    EXPECT(sem(cc, AM_CANCEL_COMMENCEMENT, "R/2023/KORM/302 \xc2\xa7 60 (9)", NULL, 0, 0, true) ==
               0,
           "the words recorded");
}

/* ---- the inventory -------------------------------------------------------------------------- */

static am_edit rec(const char *t, uint8_t op, const char *target, const char *to, const char *old,
                   const char *new_) {
    am_edit e = edit(0, strlen(t), 0, 0);
    e.operation = op;
    e.target_count = 1;
    snprintf(e.targets[0].from, sizeof e.targets[0].from, "%s", target);
    snprintf(e.targets[0].to, sizeof e.targets[0].to, "%s", to ? to : "");
    if (old) {
        const char *p = strstr(t, old);
        e.old_text.count = 1;
        e.old_text.spans[0].begin = (uint64_t)(p - t);
        e.old_text.spans[0].end = (uint64_t)(p - t) + strlen(old);
    }
    if (new_) {
        const char *p = strstr(t, new_);
        e.new_text.count = 1;
        e.new_text.spans[0].begin = (uint64_t)(p - t);
        e.new_text.spans[0].end = (uint64_t)(p - t) + strlen(new_);
    }
    return e;
}

static inv_scratch ISC;
static inv_reading IRD;

/* the inventory of t against records e[0..n) */
static uint32_t inv(const char *t, const am_edit *e, size_t n, uint32_t *obligations) {
    cik_inv_read((const unsigned char *)t, strlen(t), 0, strlen(t), 0, 0, &ISC, &IRD);
    const am_edit *p[8];
    for (size_t k = 0; k < n; k++)
        p[k] = &e[k];
    inv_match m;
    cik_inv_match(&IRD, p, n, &m);
    if (obligations)
        *obligations = IRD.n;
    return m.result;
}

#define SEC "\xc2\xa7"
#define OQ "\xe2\x80\x9e"
#define CQ "\xe2\x80\x9d"
#define SZR                                                                                        \
    " sz\xc3\xb6vegr\xc3\xa9sz hely\xc3\xa9"                                                       \
    "be a "
#define LEP "l\xc3\xa9p"

static void test_inventory(void) {
    uint32_t nob = 0;
    /* G1: two pairs in one point; both recorded (the control), one missing, one duplicated */
    const char *g1 = "Az R. 5. " SEC " (1) bekezd\xc3\xa9s\xc3\xa9"
                     "ben az " OQ "alma" CQ SZR OQ "k\xc3\xb6rte" CQ " sz\xc3\xb6veg, a " OQ
                     "szilva" CQ SZR OQ "barack" CQ " sz\xc3\xb6veg " LEP ".";
    am_edit r1[3] = {
        rec(g1, AM_REPLACE_TEXT, "TV/2000/1 " SEC " 5 (1)", NULL, "alma", "k\xc3\xb6rte"),
        rec(g1, AM_REPLACE_TEXT, "TV/2000/1 " SEC " 5 (1)", NULL, "szilva", "barack"),
        rec(g1, AM_REPLACE_TEXT, "TV/2000/1 " SEC " 5 (1)", NULL, "szilva", "barack")};
    EXPECT(inv(g1, r1, 2, &nob) == 0 && nob == 2, "two pairs, both recorded: %u obligations", nob);
    EXPECT(inv(g1, r1, 1, NULL) == INV_MISSING, "a pair unrecorded");
    EXPECT(inv(g1, r1, 3, NULL) == INV_SURPLUS, "a pair recorded twice");
    /* a record whose words are another pair's */
    am_edit swapped[2] = {
        r1[0], rec(g1, AM_REPLACE_TEXT, "TV/2000/1 " SEC " 5 (1)", NULL, "alma", "barack")};
    EXPECT(inv(g1, swapped, 2, NULL) == (INV_MISSING | INV_SURPLUS), "mispaired words");
    /* one phrase with the plural noun: every occurrence (qa-1460, qa-0992, rc-0233); the
     * control is two phrases sharing the plural */
    const char *pl = "Az R. 5. " SEC " (1) bekezd\xc3\xa9s\xc3\xa9"
                     "ben az " OQ "alma" CQ " sz\xc3\xb6vegr\xc3\xa9szek hely\xc3\xa9"
                     "be a " OQ "k\xc3\xb6rte" CQ " sz\xc3\xb6veg " LEP ".";
    am_edit rp = rec(pl, AM_REPLACE_TEXT, "TV/2000/1 " SEC " 5 (1)", NULL, "alma", "k\xc3\xb6rte");
    EXPECT(inv(pl, &rp, 1, NULL) & INV_MISSING, "every occurrence, one exactly-once record");
    const char *two = "Az R. 5. " SEC " (1) bekezd\xc3\xa9s\xc3\xa9"
                      "ben az " OQ "alma" CQ " \xc3\xa9s a " OQ "szilva" CQ
                      " sz\xc3\xb6vegr\xc3\xa9szek hely\xc3\xa9"
                      "be a " OQ "k\xc3\xb6rte" CQ " sz\xc3\xb6veg " LEP ".";
    am_edit r2p[2] = {
        rec(two, AM_REPLACE_TEXT, "TV/2000/1 " SEC " 5 (1)", NULL, "alma", "k\xc3\xb6rte"),
        rec(two, AM_REPLACE_TEXT, "TV/2000/1 " SEC " 5 (1)", NULL, "szilva", "k\xc3\xb6rte")};
    EXPECT(inv(two, r2p, 2, NULL) == 0, "two phrases sharing the plural noun");
    /* G2: one pair at a list of locations; every location recorded (the control) or not */
    const char *g2 = "Az R. 5. " SEC " (1) \xc3\xa9s (3) bekezd\xc3\xa9s\xc3\xa9"
                     "ben az " OQ "alma" CQ SZR OQ "k\xc3\xb6rte" CQ " sz\xc3\xb6veg " LEP ".";
    am_edit r2[2] = {
        rec(g2, AM_REPLACE_TEXT, "TV/2000/1 " SEC " 5 (1)", NULL, "alma", "k\xc3\xb6rte"),
        rec(g2, AM_REPLACE_TEXT, "TV/2000/1 " SEC " 5 (3)", NULL, "alma", "k\xc3\xb6rte")};
    EXPECT(inv(g2, r2, 2, &nob) == 0 && nob == 2, "every location recorded");
    EXPECT(inv(g2, r2 + 1, 1, NULL) == INV_MISSING, "a location unrecorded");
    /* G5: a repeal list */
    const char *g5 = "Hat\xc3\xa1ly\xc3\xa1t veszti az R. 5. " SEC "-a \xc3\xa9s 7. " SEC
                     " (2) bekezd\xc3\xa9se.";
    am_edit r5[2] = {rec(g5, AM_REPEAL, "TV/2000/1 " SEC " 5", NULL, NULL, NULL),
                     rec(g5, AM_REPEAL, "TV/2000/1 " SEC " 7 (2)", NULL, NULL, NULL)};
    EXPECT(inv(g5, r5, 2, &nob) == 0 && nob == 2, "the whole list recorded");
    EXPECT(inv(g5, r5, 1, NULL) == INV_MISSING, "an item of the list unrecorded");
    am_edit wrong_op = rec(g5, AM_REPEAL_TEXT, "TV/2000/1 " SEC " 5", NULL, NULL, NULL);
    am_edit r5b[2] = {wrong_op, r5[1]};
    EXPECT(inv(g5, r5b, 2, NULL) == INV_UNRESOLVED || inv(g5, r5b, 2, NULL) & INV_MISSING,
           "an item with the wrong operation is not a match");
    /* a range: every unit, or one record of the range (controls); a gap inside it */
    const char *rg = "Hat\xc3\xa1ly\xc3\xa1t veszti az R. 3/A\xe2\x80\x93"
                     "3/C. " SEC "-a.";
    am_edit r6[3] = {rec(rg, AM_REPEAL, "TV/2000/1 " SEC " 3/A", NULL, NULL, NULL),
                     rec(rg, AM_REPEAL, "TV/2000/1 " SEC " 3/B", NULL, NULL, NULL),
                     rec(rg, AM_REPEAL, "TV/2000/1 " SEC " 3/C", NULL, NULL, NULL)};
    EXPECT(inv(rg, r6, 3, NULL) == 0, "every unit of the range");
    am_edit ends[2] = {r6[0], r6[2]};
    EXPECT(inv(rg, ends, 2, NULL) & INV_MISSING, "the range's ends only (qa-0764)");
    am_edit whole =
        rec(rg, AM_REPEAL, "TV/2000/1 " SEC " 3/A", "TV/2000/1 " SEC " 3/C", NULL, NULL);
    EXPECT(inv(rg, &whole, 1, NULL) == 0, "one record of the range");
    /* a whole instrument, and a phrase repeal read as one */
    const char *wi = "Hat\xc3\xa1ly\xc3\xa1t veszti a 42/2011. (XII. 31.) KIM rendelet.";
    am_edit r7 = rec(wi, AM_REPEAL, "R/2011/KIM/42", NULL, NULL, NULL);
    EXPECT(inv(wi, &r7, 1, &nob) == 0 && nob == 1, "the instrument repealed");
    /* insertion by the payload's label, and the subtitle it carries */
    const char *in = "Az R. 2. " SEC " (1) bekezd\xc3\xa9se a k\xc3\xb6vetkez\xc5\x91 c) ponttal "
                     "eg\xc3\xa9sz\xc3\xbcl ki:\n" OQ "c) a d\xc3\xadj" CQ;
    am_edit r8 = rec(in, AM_INSERT, "TV/2000/1 " SEC " 2 (1) c)", NULL, NULL, "c) a d");
    EXPECT(inv(in, &r8, 1, NULL) == 0, "the inserted point");
    am_edit r8b = rec(in, AM_INSERT, "TV/2000/1 " SEC " 2 (1) d)", NULL, NULL, "c) a d");
    EXPECT(inv(in, &r8b, 1, NULL) == (INV_MISSING | INV_SURPLUS), "another point");
    const char *sub =
        "Az R. a k\xc3\xb6vetkez\xc5\x91 63/A. " SEC "-sal \xc3\xa9s az azt "
        "megel\xc5\x91z\xc5\x91 alc\xc3\xadmmel eg\xc3\xa9sz\xc3\xbcl ki:\n" OQ
        "Mulaszt\xc3\xa1si b\xc3\xadrs\xc3\xa1g\n63/A. " SEC " A b\xc3\xadrs\xc3\xa1g" CQ;
    am_edit r9 = rec(sub, AM_INSERT, "TV/2000/1 " SEC " 63/A", NULL, NULL, "63/A");
    EXPECT(inv(sub, &r9, 1, NULL) & INV_MISSING, "the subtitle has no record (G4)");
    /* renumbering has no operation in the kernel: always an obligation unmet (G3) */
    const char *rn = "Az R. 5. " SEC " (1) bekezd\xc3\xa9se sz\xc3\xa1moz\xc3\xa1st kap.";
    am_edit r10 = rec(rn, AM_REENACT, "TV/2000/1 " SEC " 5 (1)", NULL, NULL, NULL);
    EXPECT(inv(rn, &r10, 1, NULL) & INV_MISSING, "a renumbering unrecorded");
    /* fail-closed: unbalanced marks, a quotation no clause accounts for, an operation outside
     * the grammar */
    const char *ub = "Az R. 5. " SEC "-\xc3\xa1"
                     "ban az " OQ "alma" SZR OQ "k" CQ " sz\xc3\xb6veg " LEP;
    EXPECT(inv(ub, r1, 1, NULL) == INV_UNRESOLVED, "unbalanced marks");
    const char *uq = "Az R. 5. " SEC "-\xc3\xa1"
                     "ban az " OQ "alma" CQ " c\xc3\xadm\xc5\xb1 r\xc3\xa9sz.";
    EXPECT(inv(uq, r1, 1, NULL) == INV_UNRESOLVED, "an unaccounted quotation");
    am_edit cc = rec(g5, AM_CANCEL_COMMENCEMENT, "TV/2000/1 " SEC " 5", NULL, NULL, NULL);
    EXPECT(inv(g5, &cc, 1, NULL) == INV_UNRESOLVED, "an operation outside the grammar");
}

static bool cover_first_half(void *ctx, size_t pos) {
    return pos < *(size_t *)ctx;
}

static void test_instrument(void) {
    const char *t =
        "1. " SEC " Az R. 5. " SEC "-a hat\xc3\xa1ly\xc3\xa1t veszti.\n"
        "2. " SEC " Az R. 6. " SEC "-a hat\xc3\xa1ly\xc3\xa1t veszti.\n"
        "3. " SEC " Ez a rendelet 2030. janu\xc3\xa1r 1-j\xc3\xa9n hat\xc3\xa1ly\xc3\xa1t veszti.\n"
        "4. " SEC " " OQ "Az X. hat\xc3\xa1ly\xc3\xa1t veszti." CQ;
    size_t half = (size_t)(strstr(t, "2. ") - t);
    inv_instrument a;
    cik_inv_instrument((const unsigned char *)t, strlen(t), cover_first_half, &half, &a);
    EXPECT(a.formulas == 3 && a.covered == 1 && a.own == 1 && a.uncovered == 1,
           "formulas %u covered %u own %u uncovered %u", a.formulas, a.covered, a.own, a.uncovered);
    EXPECT(a.first_uncovered > half, "the uncovered instruction is the second section's");
}

/* the carrier as the atomicity unit: independent list items qualify alone; a genuine
 * cross-carrier dependency (a renumbering in one point, an insertion under the same parent in
 * another) holds the dependent record */
/* the closure: one pass leaves an instruction applied in part (formal/qualify,
 * dependent_not_closed); cik_q_close does not */
static void test_closure(void) {
    /* records 0, 1: instruction 0; record 2: instruction 2, held; record 0 depends on it */
    q_verdict v[3] = {
        {Q_APPLICATION, 0, 0}, {Q_APPLICATION, 0, 0}, {Q_IDENTITY, Q_PRE_INV_MISSING, 0}};
    uint32_t inst[3] = {0, 0, 2}, dep[3] = {2, UINT32_MAX, UINT32_MAX};
    cik_q_close(v, inst, dep, 3);
    EXPECT(v[0].level != Q_APPLICATION && v[1].level != Q_APPLICATION,
           "the sibling of a dependent record is held with it");
    /* a chain: 0 depends on 1, 1 depends on 2 (held) */
    q_verdict w[3] = {
        {Q_APPLICATION, 0, 0}, {Q_APPLICATION, 0, 0}, {Q_IDENTITY, Q_PRE_INV_MISSING, 0}};
    uint32_t in2[3] = {0, 1, 2}, de2[3] = {1, 2, UINT32_MAX};
    cik_q_close(w, in2, de2, 3);
    EXPECT(w[0].level != Q_APPLICATION && w[1].level != Q_APPLICATION, "a dependency chain");
    /* nothing open: nothing held */
    q_verdict x[2] = {{Q_APPLICATION, 0, 0}, {Q_APPLICATION, 0, 0}};
    uint32_t in3[2] = {0, 1}, de3[2] = {1, UINT32_MAX};
    cik_q_close(x, in3, de3, 2);
    EXPECT(x[0].level == Q_APPLICATION && x[1].level == Q_APPLICATION, "a closed set stays");
}

/* unordered or overlapping spans: the field is not established */
static void test_span_order(void) {
    const char *t = "1-\n2";
    am_text_ref r;
    memset(&r, 0, sizeof r);
    r.count = 2;
    r.spans[0].begin = 1;
    r.spans[0].end = 4;
    r.spans[1].begin = 0;
    r.spans[1].end = 4;
    pl_payload p;
    cik_pl_read((const unsigned char *)t, strlen(t), &r, &LX, &p);
    EXPECT(p.cls == PL_AMBIGUOUS_PAYLOAD, "overlapping spans are ambiguous (overlap_witness)");
}

static void test_dependencies(void) {
    /* independent items: a) refused, b) qualified, each its own carrier */
    am_edit e[2] = {edit(10, 20, 0, 9), edit(21, 30, 0, 9)};
    am_edits ed = {e, 2, 2, NULL, 0, 0, NULL, 0, 0};
    uint32_t inst[2], dep[2] = {UINT32_MAX, UINT32_MAX};
    cik_q_instructions(&ed, inst);
    q_verdict v[2] = {{Q_REFUSED, 0, 0}, {Q_APPLICATION, 0, 0}};
    cik_q_atomic(v, inst, 2);
    cik_q_dependent(v, inst, dep, 2);
    EXPECT(v[1].level == Q_APPLICATION, "an independent list item qualifies alone");
    /* the dependency: item b) inserts under the parent item a) renumbers */
    dep[1] = 0;
    q_verdict w[2] = {{Q_IDENTITY, Q_PRE_INV_MISSING, Q_PRE_INV_MISSING}, {Q_APPLICATION, 0, 0}};
    cik_q_atomic(w, inst, 2);
    cik_q_dependent(w, inst, dep, 2);
    EXPECT(w[1].level == Q_IDENTITY && w[1].reasons == Q_PRE_INSTRUCTION,
           "a record depending on an unqualified renumbering is held");
    q_verdict x[2] = {{Q_APPLICATION, 0, 0}, {Q_APPLICATION, 0, 0}};
    cik_q_dependent(x, inst, dep, 2);
    EXPECT(x[1].level == Q_APPLICATION, "a qualified renumbering holds nothing");
    /* cik_inv_depends: siblings under the renumbered unit's parent, not elsewhere */
    inv_obligation o;
    memset(&o, 0, sizeof o);
    o.op = INV_RENUMBER;
    o.path.n = 2;
    o.path.s[0].kind = CA_SECTION;
    o.path.s[0].level = 0;
    snprintf(o.path.s[0].lo, sizeof o.path.s[0].lo, "5");
    o.path.s[1].kind = CA_PARAGRAPH;
    o.path.s[1].level = 1;
    snprintf(o.path.s[1].lo, sizeof o.path.s[1].lo, "(2)");
    am_target t;
    memset(&t, 0, sizeof t);
    snprintf(t.from, sizeof t.from, "TV/2000/1 \xc2\xa7 5 (2)");
    EXPECT(cik_inv_depends(&o, &t), "a new (2) under the renumbered section depends");
    snprintf(t.from, sizeof t.from, "TV/2000/1 \xc2\xa7 5 (4)");
    EXPECT(cik_inv_depends(&o, &t), "a sibling paragraph depends");
    snprintf(t.from, sizeof t.from, "TV/2000/1 \xc2\xa7 6 (2)");
    EXPECT(!cik_inv_depends(&o, &t), "another section's paragraph does not");
    o.op = INV_REPEAL;
    snprintf(t.from, sizeof t.from, "TV/2000/1 \xc2\xa7 5 (2)");
    EXPECT(!cik_inv_depends(&o, &t), "only a renumbering creates the dependency");
}

/* A3 phase 0: superscripts and subscripts (src/payload/typography.h). Each fixture is a field
 * as one span of the view and the text after it: whether it is ambiguous, and its rendering.
 * Positive controls render the script; negative controls must be ambiguous (refused). */
typedef struct {
    const char *name;
    const char *view; /* the field, then "|" and the view's bytes after the field */
    bool ambiguous;
    const char *rendered;
} typo_case;

static const typo_case TYPO_CASES[] = {
    /* positive controls: established scripts (a6r-0482, 0494, 0659, 0821, 0827, 0903, 1359) */
    {"area ratio", "értéke 4,0 m2\n/m2\n, b) belső|", false, "értéke 4,0 m²/m², b) belső"},
    {"area, spaced slash", "értéke 1,2 m2\n/ m2\n,|", false, "értéke 1,2 m²/ m²,"},
    {"volume per hour", "20 és 100 m3\n/h érték|", false, "20 és 100 m³/h érték"},
    {"subscript before a hyphen", "az új nehézgépjárművek CO2\n-kibocsátásának|", false,
     "az új nehézgépjárművek CO₂-kibocsátásának"},
    {"suffix after a hyphen", "meghaladja a 100 m2\n-t, c) a|", false,
     "meghaladja a 100 m²-t, c) a"},
    {"cubic centimetre, full stop", "legfeljebb 50 cm3\n.|", false, "legfeljebb 50 cm³."},
    {"script at the field's end, closing mark", "legalább 10 km2|\n”", false, "legalább 10 km²"},
    {"sulphur hexafluoride", "az SF6\n, valamint|", false, "az SF₆, valamint"},
    /* unchanged: no site */
    {"plain digit on its line", "150 m2 nettó alapterülete|", false, "150 m2 nettó alapterülete"},
    {"no script, a word after", "az M1\nautópálya|", false, "az M1 autópálya"},
    {"digits only", "2020\n. évi|", false, "2020 . évi"},
    /* negative controls: refused */
    {"table token, a letter after (a6r-0821)", "megkezdett 150 m2\nnettó alapterülete|", true,
     NULL},
    {"table token at the field's end, a word after", "legalább 150 m2|\nnettó", true, NULL},
    {"unknown script, a mark after", "a p1\n, p2 értéke|", true, NULL},
    {"three digits", "az m222\n, x|", false, "az m222 , x"},
    {"letters inside a word", "a CO2-ből és CH4\nmolekula|", true, NULL},
};

static void test_typography(void) {
    size_t failed = 0, n = sizeof TYPO_CASES / sizeof TYPO_CASES[0];
    for (size_t k = 0; k < n; k++) {
        const typo_case *c = &TYPO_CASES[k];
        int before = failures;
        const char *bar = strchr(c->view, '|');
        char view[256];
        size_t fl = (size_t)(bar - c->view), vl = strlen(c->view) - 1;
        memcpy(view, c->view, fl);
        memcpy(view + fl, bar + 1, vl - fl);
        view[vl] = '\0';
        am_text_ref r;
        memset(&r, 0, sizeof r);
        r.count = 1;
        r.spans[0].end = fl;
        pl_payload p;
        ty_payload y;
        cik_pl_read((const unsigned char *)view, vl, &r, &LX, &p);
        cik_ty_read((const unsigned char *)view, vl, &r, &y);
        EXPECT(y.ambiguous == c->ambiguous, "typography %s: ambiguous %d", c->name, y.ambiguous);
        char out[256], plain[256];
        size_t len = cik_ty_render((const unsigned char *)view, vl, &r, &p, &y, out, sizeof out);
        if (c->rendered)
            EXPECT(len == strlen(c->rendered) && !memcmp(out, c->rendered, len),
                   "typography %s: rendered \"%.*s\"", c->name, (int)len, out);
        /* without an established site the rendering is payload.c's, byte for byte */
        bool est = false;
        for (uint32_t m = 0; m < y.n; m++)
            est |= y.s[m].kind != TY_UNDECIDED;
        size_t pn = cik_pl_render((const unsigned char *)view, vl, &r, &p, plain, sizeof plain);
        if (!est)
            EXPECT(pn == len && !memcmp(out, plain, len), "typography %s: differs from payload.c",
                   c->name);
        failed += failures != before;
    }
    if (failed)
        fprintf(stderr, "typography: %zu of %zu fixtures failed\n", failed, n);
    /* a field going on in another span after the break (text removed between): the glued
     * rendering is not established */
    {
        const char *v = "4,0 m2\n,x] /m2";
        am_text_ref r2;
        memset(&r2, 0, sizeof r2);
        r2.count = 2;
        r2.spans[0].end = 6;
        r2.spans[1].begin = 11;
        r2.spans[1].end = strlen(v);
        ty_payload y2;
        cik_ty_read((const unsigned char *)v, strlen(v), &r2, &y2);
        EXPECT(y2.ambiguous && y2.n >= 1 && y2.s[0].kind == TY_UNDECIDED,
               "typography: a span boundary after the script is undecided");
    }
    /* identity: a record without sites keeps its digest; sites change it */
    ty_payload none[4], some[4];
    memset(none, 0, sizeof none);
    memset(some, 0, sizeof some);
    uint8_t d0[32] = {1}, d1[32] = {1};
    cik_ty_bind(none, d0);
    EXPECT(d0[0] == 1 && !d0[1], "no site: the digest is unchanged");
    am_text_ref r = one_span("4,0 m2\n/m2\n,");
    r.spans[0].end -= 1;
    cik_ty_read((const unsigned char *)"4,0 m2\n/m2\n,", 12, &r, &some[1]);
    cik_ty_bind(some, d1);
    EXPECT(memcmp(d0, d1, 32) != 0 && some[1].n == 2, "sites bind the record");
}

int main(void) {
    cik_alloc_init(&A, NULL);
    if (cik_pl_lexicon_load(&A, (const unsigned char *)LEXICON, strlen(LEXICON), &LX) != CIK_OK) {
        fprintf(stderr, "test lexicon: %s\n", cik_last_error());
        return 1;
    }
    test_joins();
    test_no_lexicon();
    test_recovery();
    test_spans();
    test_lexicon();
    test_instructions();
    test_atomic();
    test_qualify3();
    test_ids3();
    test_provenance();
    test_repairs_view();
    test_repair_qualify();
    test_labels();
    test_semantics();
    test_inventory();
    test_instrument();
    test_dependencies();
    test_closure();
    test_span_order();
    test_typography();
    cik_pl_lexicon_free(&A, &LX);
    if (failures) {
        fprintf(stderr, "test_integrity: %d failures\n", failures);
        return 1;
    }
    printf("test_integrity: passed\n");
    return 0;
}
