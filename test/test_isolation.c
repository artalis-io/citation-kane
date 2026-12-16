/*
 * Record-level isolation (A2c.5 stage 2, design § 4C): records read from views of an
 * established partition. Every text here is invented in the gazette's layout.
 *
 * Two acts promulgated together, A and B. B's commencement clause names section numbers
 * A also has ("Az 1. § 2012. október 1-jén lép hatályba"), as TV/2012/18 § 45 (2) named
 * TV/2012/17 § 5; B's commencement section is numbered after A's last (4 after 3, as 45
 * after 8), so read as one text it continues A's numbering. The properties:
 *   1. isolation: with the A/B boundary established, A's records read from its view equal
 *      A's records read from A alone, field for field, spans relative to the view;
 *   2. inverse: the same with B before A;
 *   3. uncertainty: when B's boundary cannot be established (its contents entry is gone),
 *      A's region adjoins an unresolved region, so every record of A that a witness would
 *      lift is held at identity with Q_PRE_SOURCE;
 *   and the hazard itself: read as one text, as the splitter's file held it, A's § 1
 *   takes B's date.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/amend/amend.h"
#include "../src/ingest/ingest.h"
#include "../src/qualify/qualify.h"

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

/* ---- the two acts ------------------------------------------------------------------------- */

#define A_HEAD "2012. évi XVII. törvény"
#define A_TITLE "a próbaeljárásról szóló 2011. évi CXCIV. törvény módosításáról"
#define A_BODY                                                                                     \
    "1. § A próbaeljárásról szóló 2011. évi CXCIV. törvény (a továbbiakban: Pet.) 13. § (1) "      \
    "bekezdés a) pontjában a „harminc napon” szövegrész helyébe a „tizenöt napon” szöveg "         \
    "lép.\n"                                                                                       \
    "2. § A Pet. 14. §-a helyébe a következő rendelkezés lép:\n"                                   \
    "„14. § A hatóság a kérelmet nyolc napon belül bírálja el.”\n"                                 \
    "3. § Ez a törvény a kihirdetését követő napon lép hatályba.\n"                                \
    "\t\tPróba Péter s. k.,\t\tPróba Pál s. k.,\n"                                                 \
    "\t\tköztársasági elnök\t\taz Országgyűlés elnöke\n"

#define B_ENTRY "2012. évi XVIII. törvény"
/* with the article, as TV/2012/18 was printed: the heading the splitter missed */
#define B_HEAD "A 2012. évi XVIII. törvény"
#define B_TITLE "a próbanyilvántartásról szóló 2010. évi CL. törvény módosításáról"
#define B_BODY                                                                                     \
    "1. § A próbanyilvántartásról szóló 2010. évi CL. törvény (a továbbiakban: Pny.) 5. §-a "      \
    "helyébe a következő rendelkezés lép:\n"                                                       \
    "„5. § A nyilvántartást a hatóság vezeti.”\n"                                                  \
    "2. § Hatályát veszti a Pny. 7. §-a.\n"                                                        \
    "3. § Hatályát veszti a Pny. 9. §-a.\n"                                                        \
    "4. § (1) Ez a törvény – a (2) bekezdésben foglalt kivétellel – a kihirdetését követő "        \
    "napon lép hatályba.\n"                                                                        \
    "(2) Az 1. § 2012. október 1-jén lép hatályba.\n"                                              \
    "\t\tPróba Péter s. k.,\t\tPróba Pál s. k.,\n"                                                 \
    "\t\tköztársasági elnök\t\taz Országgyűlés elnöke\n"

typedef struct {
    char *s;
    size_t n, cap;
} buf;

static void put(buf *b, const char *t) {
    size_t k = strlen(t);
    if (b->n + k + 1 > b->cap) {
        size_t nc = (b->n + k + 1) * 2;
        char *p = realloc(b->s, nc);
        if (!p)
            exit(1);
        b->s = p;
        b->cap = nc;
    }
    memcpy(b->s + b->n, t, k + 1);
    b->n += k;
}

/* An issue of 30 March 2012 with the acts in the given order, each on its own page;
 * with_b_entry: whether B is in the contents */
static void issue(buf *b, bool b_first, bool with_b_entry) {
    b->n = 0;
    put(b, "MAGYAR KÖZLÖNY 41. szám\n");
    put(b, "M A G YA R O R S Z ÁG H I VATA LO S L A PJ A\n");
    put(b, "2012. március 30., péntek\n");
    put(b, "Tartalomjegyzék\n");
    unsigned pa = b_first ? 4253 : 4252, pb = b_first ? 4252 : 4253;
    char line[512];
    if (b_first && with_b_entry) {
        snprintf(line, sizeof line, "%s %s %u\n", B_ENTRY, B_TITLE, pb);
        put(b, line);
    }
    snprintf(line, sizeof line, "%s %s %u\n", A_HEAD, A_TITLE, pa);
    put(b, line);
    if (!b_first && with_b_entry) {
        snprintf(line, sizeof line, "%s %s %u\n", B_ENTRY, B_TITLE, pb);
        put(b, line);
    }
    put(b, "\f4252 M A G YA R K Ö Z L Ö N Y • 2012. évi 41. szám\n");
    put(b, "II. Törvények\n");
    for (int k = 0; k < 2; k++) {
        bool is_a = (k == 0) != b_first;
        if (k)
            put(b, "\fM A G YA R K Ö Z L Ö N Y • 2012. évi 41. szám 4253\n");
        put(b, is_a ? A_HEAD "\n" A_TITLE "*\n" A_BODY : B_HEAD "\n" B_TITLE "*\n" B_BODY);
    }
    put(b, "A Magyar Közlönyt a Próbaminisztérium szerkeszti.\n");
}

/* ---- records ------------------------------------------------------------------------------ */

typedef struct {
    seg_units s;
    cik_result *res;
    am_edits e;
    cik_alloc a;
    cik_status st;
    const char *text;
    size_t n;
} parsed;

static void parse(parsed *p, const char *text, size_t n, const char *key) {
    memset(p, 0, sizeof *p);
    cik_alloc_init(&p->a, NULL);
    p->text = text;
    p->n = n;
    cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
    so.instrument = key;
    so.date = "2012-03-30";
    if (cik_seg_build(&p->a, (const unsigned char *)text, n, key, &p->s) ||
        cik_scan(ctx, text, n, &so, &p->res)) {
        p->st = CIK_ERROR_INVALID_ARGUMENT;
        return;
    }
    p->st = cik_amend_build(&p->a, (const unsigned char *)text, n, key, "2012-03-30", &p->s, p->res,
                            &p->e);
}

static void done(parsed *p) {
    cik_amend_free(&p->a, &p->e);
    cik_result_free(p->res);
    cik_seg_free(&p->a, &p->s);
}

/* the record digest (src/qualify): every field acceptance decided on, spans relative to the
 * text, so two texts that read the same give the same digests */
static void digests(const parsed *p, const char *key, uint8_t (*out)[32], size_t cap, size_t *n) {
    uint8_t text[32];
    cik_q_text_digest((const unsigned char *)p->text, p->n, text);
    *n = 0;
    for (size_t i = 0; i < p->e.n && *n < cap; i++) {
        q_ids ids;
        cik_q_ids((const unsigned char *)p->text, p->n, &p->e, i, key, text, &ids);
        memcpy(out[(*n)++], ids.record, 32);
    }
}

/* the view of `key`'s region in issue b, or NULL; *adjoins: the region adjoins an unresolved
 * region (Q_SRC_UNRESOLVED) */
static cik_ing_view *view_of(const buf *b, const char *key, bool *adjoins) {
    cik_ing_partition *p = NULL;
    if (cik_ing_verify(ctx, b->s, b->n, 0, &p) != CIK_OK)
        return NULL;
    cik_ing_view *v = NULL;
    *adjoins = false;
    for (size_t r = 0; r < p->count; r++) {
        if (p->regions[r].cls != ING_INSTRUMENT || strcmp(p->regions[r].key, key))
            continue;
        *adjoins = (r > 0 && p->regions[r - 1].cls == ING_UNRESOLVED) ||
                   (r + 1 < p->count && p->regions[r + 1].cls == ING_UNRESOLVED);
        if (cik_ing_view_make(ctx, b->s, b->n, p->regions[r].start, p->regions[r].end, 2012, 0,
                              &v) != CIK_OK)
            v = NULL;
        break;
    }
    cik_ing_free(ctx, p);
    return v;
}

static bool commences_on(const parsed *p, const char *carrier_prefix, const char *date) {
    bool any = false;
    for (size_t i = 0; i < p->e.n; i++)
        if (!strncmp(p->e.e[i].carrier, carrier_prefix, strlen(carrier_prefix))) {
            any = true;
            if (strcmp(p->e.e[i].commences.date, date))
                return false;
        }
    return any;
}

/* A read alone: its own text, as a one-instrument view would hold it */
static const char A_ALONE[] = A_HEAD "\n" A_TITLE "*\n" A_BODY;

static void test_isolation(void) {
    parsed alone;
    parse(&alone, A_ALONE, strlen(A_ALONE), "TV/2012/17");
    EXPECT(alone.st == CIK_OK && alone.e.n >= 2, "A alone: %zu records", alone.e.n);
    EXPECT(commences_on(&alone, "TV/2012/17 § 1", "2012-03-31"),
           "A alone: § 1 commences the day after promulgation");
    uint8_t d0[16][32], d1[16][32];
    size_t n0 = 0, n1 = 0;
    digests(&alone, "TV/2012/17", d0, 16, &n0);

    for (int order = 0; order < 2; order++) {
        buf b = {0};
        issue(&b, order == 1, true);
        bool adjoins = true;
        cik_ing_view *v = view_of(&b, "TV/2012/17", &adjoins);
        EXPECT(v != NULL, "%s: A is established", order ? "B ++ A" : "A ++ B");
        if (v) {
            EXPECT(!adjoins, "%s: no unresolved neighbour", order ? "B ++ A" : "A ++ B");
            EXPECT(!strcmp(v->text, A_ALONE), "%s: A's view is A's text:\n[%s]",
                   order ? "B ++ A" : "A ++ B", v->text);
            parsed in;
            parse(&in, v->text, v->length, "TV/2012/17");
            digests(&in, "TV/2012/17", d1, 16, &n1);
            EXPECT(n1 == n0 && !memcmp(d0, d1, n0 * 32),
                   "%s: A's records equal A alone's (%zu, %zu)", order ? "B ++ A" : "A ++ B", n1,
                   n0);
            EXPECT(commences_on(&in, "TV/2012/17 § 1", "2012-03-31"), "%s: § 1 keeps its date",
                   order ? "B ++ A" : "A ++ B");
            done(&in);
            cik_ing_view_free(ctx, v);
        }
        free(b.s);
    }

    /* the hazard: A and B as one text, as the splitter's file held them */
    {
        buf b = {0};
        put(&b, A_HEAD "\n" A_TITLE "*\n" A_BODY B_HEAD "\n" B_TITLE "*\n" B_BODY);
        parsed one;
        parse(&one, b.s, b.n, "TV/2012/17");
        EXPECT(one.st == CIK_OK && !commences_on(&one, "TV/2012/17 § 1", "2012-03-31"),
               "read as one text, A's § 1 takes B's date (the TV/2012/17 fault)");
        done(&one);
        free(b.s);
    }
    done(&alone);
}

/* B's contents entry gone: B is unresolved, A adjoins it, and a witnessed record of A is held
 * at identity with Q_PRE_SOURCE */
static void test_uncertainty(void) {
    buf b = {0};
    issue(&b, false, false);
    bool adjoins = false;
    cik_ing_view *v = view_of(&b, "TV/2012/17", &adjoins);
    EXPECT(v != NULL && adjoins, "A established beside an unresolved B");
    if (v) {
        parsed in;
        parse(&in, v->text, v->length, "TV/2012/17");
        uint8_t text[32];
        cik_q_text_digest((const unsigned char *)v->text, v->length, text);
        uint8_t index[32];
        cik_q_text_digest((const unsigned char *)"index", 5, index);
        size_t held = 0, supported = 0;
        for (size_t i = 0; i < in.e.n; i++) {
            const am_edit *e = &in.e.e[i];
            if (e->support != AM_SUPPORTED)
                continue;
            supported++;
            q_ids ids;
            cik_q_ids((const unsigned char *)v->text, v->length, &in.e, i, "TV/2012/17", text,
                      &ids);
            q_witness w;
            memset(&w, 0, sizeof w);
            memcpy(w.text, ids.text, 32);
            w.span_begin = ids.span_begin;
            w.span_end = ids.span_end;
            w.group = ids.group;
            w.member = ids.member;
            snprintf(w.instrument, sizeof w.instrument, "TV/2012/17");
            w.own = Q_ID_UNIQUE;
            w.own_date_agrees = true;
            memcpy(w.index, index, 32);
            w.ntargets = e->target_count;
            for (uint32_t k = 0; k < e->target_count && k < Q_TARGETS_MAX; k++) {
                size_t m = 0;
                while (e->targets[k].from[m] && e->targets[k].from[m] != ' ' && m + 1 < Q_KEY_MAX)
                    m++;
                memcpy(w.targets[k].key, e->targets[k].from, m);
                w.targets[k].status = Q_ID_UNIQUE;
            }
            memcpy(w.record, ids.record, 32);
            q_verdict clean = cik_q_qualify(e, "TV/2012/17", &ids, &w, index, 0);
            q_verdict open = cik_q_qualify(e, "TV/2012/17", &ids, &w, index, Q_SRC_UNRESOLVED);
            EXPECT(open.level < Q_APPLICATION && (open.reasons & Q_PRE_SOURCE),
                   "record %zu: held by the unresolved neighbour (%d %x)", i, (int)open.level,
                   open.reasons);
            if (clean.level == Q_APPLICATION && open.level == Q_IDENTITY)
                held++;
        }
        EXPECT(supported > 0 && held > 0, "records held: %zu of %zu supported", held, supported);
        done(&in);
        cik_ing_view_free(ctx, v);
    }
    free(b.s);
}

int main(void) {
    cik_options o = CIK_OPTIONS_INIT;
    if (cik_context_create(&o, &ctx)) {
        fprintf(stderr, "context: %s\n", cik_last_error());
        return 1;
    }
    test_isolation();
    test_uncertainty();
    cik_context_free(ctx);
    if (failures) {
        fprintf(stderr, "test_isolation: %d failures\n", failures);
        return 1;
    }
    printf("test_isolation: ok\n");
    return 0;
}
