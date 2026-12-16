/*
 * Qualification (A2c step 4): the SHA-256 vectors; the three identities of a record (one
 * source span, one group, several records); identity witnesses bound to the exact record
 * (a reused, mismatched or stale witness qualifies nothing, a sibling's witness never
 * qualifies its sibling); identity kept apart from application preconditions.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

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

static const char *hex(const char *msg, size_t n) {
    static char out[65];
    uint8_t d[32];
    cik_sha256 s;
    cik_sha256_init(&s);
    /* in two parts, to cover the streaming */
    cik_sha256_update(&s, msg, n / 2);
    cik_sha256_update(&s, msg + n / 2, n - n / 2);
    cik_sha256_final(&s, d);
    cik_sha256_hex(d, out);
    return out;
}

static void test_sha256(void) {
    EXPECT(!strcmp(hex("", 0), "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
           "empty");
    EXPECT(
        !strcmp(hex("abc", 3), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"),
        "abc");
    const char *m = "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
    EXPECT(!strcmp(hex(m, strlen(m)),
                   "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"),
           "448 bits");
    static char mil[1000000];
    memset(mil, 'a', sizeof mil);
    EXPECT(!strcmp(hex(mil, sizeof mil),
                   "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0"),
           "a million a");
}

/* ---- records ------------------------------------------------------------------------------ */

typedef struct {
    const char *text;
    seg_units s;
    cik_context *ctx;
    cik_result *res;
    am_edits e;
    cik_alloc a;
    uint8_t digest[32];
} parse_t;

#define CLOSING "\n9. § Ez a törvény a kihirdetését követő napon lép hatályba.\n"

static int parse(parse_t *p, const char *text, const char *key) {
    memset(p, 0, sizeof *p);
    p->text = text;
    cik_alloc_init(&p->a, NULL);
    cik_options o = CIK_OPTIONS_INIT;
    cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
    so.instrument = key;
    so.date = "2020-01-10";
    size_t n = strlen(text);
    if (cik_seg_build(&p->a, (const unsigned char *)text, n, key, &p->s) ||
        cik_context_create(&o, &p->ctx) || cik_scan(p->ctx, text, n, &so, &p->res))
        return 0;
    if (cik_amend_build(&p->a, (const unsigned char *)text, n, key, "2020-01-10", &p->s, p->res,
                        &p->e))
        return 0;
    cik_q_text_digest((const unsigned char *)text, n, p->digest);
    return 1;
}

static void done(parse_t *p) {
    cik_amend_free(&p->a, &p->e);
    cik_result_free(p->res);
    cik_context_free(p->ctx);
    cik_seg_free(&p->a, &p->s);
}

static void ids_of(const parse_t *p, size_t i, q_ids *out) {
    cik_q_ids((const unsigned char *)p->text, strlen(p->text), &p->e, i, "TV/2099/1", p->digest,
              out);
}

/* the witness a faithful provider issues for record i: unique keys, an agreeing date */
static q_witness witness_for(const parse_t *p, size_t i, const q_ids *id, const uint8_t index[32]) {
    q_witness w;
    memset(&w, 0, sizeof w);
    memcpy(w.text, id->text, 32);
    w.span_begin = id->span_begin;
    w.span_end = id->span_end;
    w.group = id->group;
    w.member = id->member;
    snprintf(w.instrument, sizeof w.instrument, "TV/2099/1");
    w.own = Q_ID_UNIQUE;
    w.own_date_agrees = true;
    memcpy(w.index, index, 32);
    const am_edit *e = &p->e.e[i];
    w.ntargets = e->target_count;
    for (uint32_t k = 0; k < e->target_count && k < Q_TARGETS_MAX; k++) {
        size_t m = 0;
        while (e->targets[k].from[m] && e->targets[k].from[m] != ' ' && m + 1 < Q_KEY_MAX)
            m++;
        memcpy(w.targets[k].key, e->targets[k].from, m);
        w.targets[k].status = Q_ID_UNIQUE;
    }
    memcpy(w.record, id->record, 32);
    return w;
}

static void test_identities_and_witnesses(void) {
    parse_t p;
    /* one span, two records (sn-122 / sn-144): "3. § (1) és (2) bekezdésében" */
    int ok = parse(
        &p,
        "1. § A munka törvénykönyvéről szóló 2012. évi I. törvény 3. § (1) és (2) bekezdésében "
        "az „x” szövegrész helyébe az „y” szöveg lép." CLOSING,
        "TV/2099/1");
    EXPECT(ok && p.e.n == 2, "one-to-many: %zu records", p.e.n);
    if (!ok || p.e.n != 2) {
        done(&p);
        return;
    }
    q_ids a, b;
    ids_of(&p, 0, &a);
    ids_of(&p, 1, &b);
    /* the same occurrence and group, distinct records */
    EXPECT(!memcmp(a.text, b.text, 32) && a.span_begin == b.span_begin && a.span_end == b.span_end,
           "occurrence");
    EXPECT(a.group == b.group, "group %u %u", a.group, b.group);
    EXPECT(a.member == 0 && b.member == 1, "members %u %u", a.member, b.member);
    EXPECT(memcmp(a.record, b.record, 32) != 0, "the siblings' record digests are equal");
    /* deterministic */
    q_ids a2;
    ids_of(&p, 0, &a2);
    EXPECT(!memcmp(a.record, a2.record, 32), "record digest not deterministic");

    uint8_t index[32], other_index[32];
    cik_q_text_digest((const unsigned char *)"index v1", 8, index);
    cik_q_text_digest((const unsigned char *)"index v2", 8, other_index);
    const am_edit *e0 = &p.e.e[0], *e1 = &p.e.e[1];
    EXPECT(e0->support == AM_SUPPORTED && e1->support == AM_SUPPORTED, "both supported: %d %d",
           (int)e0->support, (int)e1->support);
    q_witness wa = witness_for(&p, 0, &a, index), wb = witness_for(&p, 1, &b, index);

    /* no witness: structural only */
    q_verdict v = cik_q_qualify(e0, "TV/2099/1", &a, NULL, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_NO_WITNESS), "no witness: %d", (int)v.level);
    /* the record's own witness: identity, and application (nothing open) */
    v = cik_q_qualify(e0, "TV/2099/1", &a, &wa, index, 0);
    EXPECT(v.level == Q_APPLICATION, "own witness: %d reasons %x", (int)v.level, v.reasons);
    /* every source condition holds it at identity, with Q_PRE_SOURCE (A2c.5 stage 2); a
     * refused or unwitnessed record is not lifted by a clean source */
    for (uint32_t bit = Q_SRC_UNVERIFIED; bit <= Q_SRC_OWNER; bit <<= 1) {
        v = cik_q_qualify(e0, "TV/2099/1", &a, &wa, index, bit);
        EXPECT(v.level == Q_IDENTITY && v.reasons == Q_PRE_SOURCE, "source %x: %d %x", bit,
               (int)v.level, v.reasons);
    }
    v = cik_q_qualify(e0, "TV/2099/1", &a, NULL, index, Q_SRC_GARBLED);
    EXPECT(v.level == Q_STRUCTURAL && !(v.reasons & Q_PRE_SOURCE), "no witness, garbled: %d %x",
           (int)v.level, v.reasons);
    /* a sibling's witness never qualifies its sibling */
    v = cik_q_qualify(e0, "TV/2099/1", &a, &wb, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_WITNESS_RECORD) &&
               (v.reasons & Q_WITNESS_PLACE),
           "sibling's witness: %d %x", (int)v.level, v.reasons);
    v = cik_q_qualify(e1, "TV/2099/1", &b, &wb, index, 0);
    EXPECT(v.level == Q_APPLICATION, "sibling's own witness: %d %x", (int)v.level, v.reasons);
    /* a stale witness: issued against another index */
    v = cik_q_qualify(e0, "TV/2099/1", &a, &wa, other_index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_WITNESS_STALE), "stale: %x", v.reasons);
    /* each bound field, mismatched */
    q_witness w = wa;
    w.text[0] ^= 1;
    v = cik_q_qualify(e0, "TV/2099/1", &a, &w, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_WITNESS_TEXT), "text: %x", v.reasons);
    w = wa;
    snprintf(w.instrument, sizeof w.instrument, "TV/2099/2");
    v = cik_q_qualify(e0, "TV/2099/1", &a, &w, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_WITNESS_INSTRUMENT), "instrument: %x",
           v.reasons);
    w = wa;
    w.own = Q_ID_AMBIGUOUS;
    v = cik_q_qualify(e0, "TV/2099/1", &a, &w, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_OWN_NOT_UNIQUE), "own ambiguous: %x",
           v.reasons);
    w = wa;
    w.own_date_agrees = false;
    v = cik_q_qualify(e0, "TV/2099/1", &a, &w, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_OWN_DATE), "date: %x", v.reasons);
    w = wa;
    w.targets[0].status = Q_ID_AMBIGUOUS;
    v = cik_q_qualify(e0, "TV/2099/1", &a, &w, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_TARGET_AMBIGUOUS), "target ambiguous: %x",
           v.reasons);
    w = wa;
    w.targets[0].status = Q_ID_OUTSIDE; /* an instrument before the index's coverage */
    v = cik_q_qualify(e0, "TV/2099/1", &a, &w, index, 0);
    EXPECT(v.level == Q_APPLICATION, "target outside: %d %x", (int)v.level, v.reasons);
    w = wa;
    snprintf(w.targets[0].key, sizeof w.targets[0].key, "TV/2012/2");
    v = cik_q_qualify(e0, "TV/2099/1", &a, &w, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_TARGETS_DIFFER), "target key: %x", v.reasons);
    w = wa;
    w.member = 1;
    v = cik_q_qualify(e0, "TV/2099/1", &a, &w, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_WITNESS_PLACE), "member: %x", v.reasons);
    /* a record changed after the witness was issued (a new build's reading): its digest differs */
    am_edit changed = *e0;
    changed.verify[2] = 2;
    am_edits one = p.e;
    one.e = &changed;
    one.n = 1;
    q_ids c;
    cik_q_ids((const unsigned char *)p.text, strlen(p.text), &one, 0, "TV/2099/1", p.digest, &c);
    v = cik_q_qualify(&changed, "TV/2099/1", &c, &wa, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_WITNESS_RECORD), "changed record: %x",
           v.reasons);
    /* two records alike in every field but their place in the group: distinct digests */
    am_edit twins[2] = {*e0, *e0};
    am_edits pair = p.e;
    pair.e = twins;
    pair.n = 2;
    q_ids t0, t1;
    cik_q_ids((const unsigned char *)p.text, strlen(p.text), &pair, 0, "TV/2099/1", p.digest, &t0);
    cik_q_ids((const unsigned char *)p.text, strlen(p.text), &pair, 1, "TV/2099/1", p.digest, &t1);
    EXPECT(t0.member == 0 && t1.member == 1 && memcmp(t0.record, t1.record, 32) != 0,
           "twins share a record identity");
    /* a target changed after the witness was issued: the witness no longer fits */
    changed = *e0;
    snprintf(changed.targets[0].from, sizeof changed.targets[0].from, "TV/2012/1 § 4 (1)");
    one.e = &changed;
    cik_q_ids((const unsigned char *)p.text, strlen(p.text), &one, 0, "TV/2099/1", p.digest, &c);
    v = cik_q_qualify(&changed, "TV/2099/1", &c, &wa, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_WITNESS_RECORD), "changed target: %x",
           v.reasons);
    /* a refused record is refused whatever the witness */
    changed = *e0;
    changed.support = AM_UNSUPPORTED_TARGET;
    v = cik_q_qualify(&changed, "TV/2099/1", &a, &wa, index, 0);
    EXPECT(v.level == Q_REFUSED, "refused: %d", (int)v.level);
    /* identity is not application: a second-order record waits */
    changed = *e0;
    snprintf(changed.instruction_acts_on, sizeof changed.instruction_acts_on,
             "TV/2009/1 § 218 (3)");
    one.e = &changed;
    cik_q_ids((const unsigned char *)p.text, strlen(p.text), &one, 0, "TV/2099/1", p.digest, &c);
    w = wa;
    memcpy(w.record, c.record, 32);
    v = cik_q_qualify(&changed, "TV/2099/1", &c, &w, index, 0);
    EXPECT(v.level == Q_IDENTITY && (v.reasons & Q_PRE_SECOND_ORDER), "second order: %d %x",
           (int)v.level, v.reasons);
    changed = *e0;
    changed.commences.kind = AM_TIME_TARGET_COMMENCEMENT;
    cik_q_ids((const unsigned char *)p.text, strlen(p.text), &one, 0, "TV/2099/1", p.digest, &c);
    w = wa;
    memcpy(w.record, c.record, 32);
    v = cik_q_qualify(&changed, "TV/2099/1", &c, &w, index, 0);
    EXPECT(v.level == Q_IDENTITY && (v.reasons & Q_PRE_TARGET_COMMENCEMENT),
           "target commencement: %d %x", (int)v.level, v.reasons);
    /* an incomplete group: identity holds, application waits */
    changed = *e0;
    changed.group_incomplete = true;
    one.e = &changed;
    cik_q_ids((const unsigned char *)p.text, strlen(p.text), &one, 0, "TV/2099/1", p.digest, &c);
    w = wa;
    memcpy(w.record, c.record, 32);
    v = cik_q_qualify(&changed, "TV/2099/1", &c, &w, index, 0);
    EXPECT(v.level == Q_IDENTITY && (v.reasons & Q_PRE_GROUP), "incomplete group: %d %x",
           (int)v.level, v.reasons);
    /* the witness issued while the group was complete does not fit it now */
    v = cik_q_qualify(&changed, "TV/2099/1", &c, &wa, index, 0);
    EXPECT(v.level == Q_STRUCTURAL && (v.reasons & Q_WITNESS_RECORD), "group changed: %x",
           v.reasons);
    done(&p);
}

int main(void) {
    test_sha256();
    test_identities_and_witnesses();
    if (failures) {
        fprintf(stderr, "test_qualify: %d failures\n", failures);
        return 1;
    }
    puts("test_qualify: ok");
    return 0;
}
