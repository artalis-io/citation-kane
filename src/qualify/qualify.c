/*
 * Qualification (qualify.h).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "qualify.h"

#include <string.h>

void cik_q_text_digest(const unsigned char *t, size_t n, uint8_t out[32]) {
    cik_sha256 s;
    cik_sha256_init(&s);
    cik_sha256_update(&s, t, n);
    cik_sha256_final(&s, out);
}

/* a field into the digest, length-prefixed so that no two field sequences collide */
static void put(cik_sha256 *s, const void *p, size_t n) {
    uint8_t len[8];
    for (unsigned i = 0; i < 8; i++)
        len[i] = (uint8_t)((uint64_t)n >> (56 - 8 * i));
    cik_sha256_update(s, len, 8);
    cik_sha256_update(s, p, n);
}

static void put_u64(cik_sha256 *s, uint64_t v) {
    uint8_t b[8];
    for (unsigned i = 0; i < 8; i++)
        b[i] = (uint8_t)(v >> (56 - 8 * i));
    put(s, b, 8);
}

static void put_str(cik_sha256 *s, const char *z) {
    put(s, z, strlen(z));
}

/* a text field: its spans' bytes, and the spans excluded from it with their reasons */
static void put_text(cik_sha256 *s, const unsigned char *t, size_t n, const am_text_ref *r) {
    put_u64(s, r->count);
    for (uint32_t k = 0; k < r->count && k < AM_SPANS_MAX; k++) {
        const am_span *sp = &r->spans[k];
        put_u64(s, sp->begin);
        if (sp->end > sp->begin && sp->end <= n)
            put(s, t + sp->begin, (size_t)(sp->end - sp->begin));
        else
            put(s, "", 0);
    }
    put_u64(s, r->excluded_count);
    for (uint32_t k = 0; k < r->excluded_count && k < AM_SPANS_MAX; k++) {
        put_u64(s, r->excluded[k].begin);
        put_u64(s, r->excluded[k].end);
        put_u64(s, r->excluded_reason[k]);
    }
}

static void put_time(cik_sha256 *s, const am_time *x) {
    size_t n = 0; /* the date's bytes, bounded (strnlen is not C11) */
    while (n < sizeof x->date && x->date[n])
        n++;
    put_u64(s, (uint64_t)x->kind);
    put(s, x->date, n);
    put_u64(s, x->hour);
}

void cik_q_ids(const unsigned char *t, size_t n, const am_edits *edits, size_t i, const char *own,
               const uint8_t text[32], q_ids *out) {
    memset(out, 0, sizeof *out);
    const am_edit *e = &edits->e[i];
    memcpy(out->text, text, 32);
    out->span_begin = e->carrier_span.begin;
    out->span_end = e->carrier_span.end;
    out->group = e->source_operation;
    for (size_t k = 0; k < i; k++)
        if (edits->e[k].source_operation == e->source_operation)
            out->member++;
    cik_sha256 s;
    cik_sha256_init(&s);
    put_str(&s, "cik-record/1");
    put_str(&s, own);
    put(&s, text, 32);
    put_u64(&s, out->span_begin);
    put_u64(&s, out->span_end);
    put_u64(&s, out->group);
    put_u64(&s, out->member);
    put_str(&s, e->carrier);
    put_u64(&s, (uint64_t)e->operation);
    put_u64(&s, e->target_count);
    for (uint32_t k = 0; k < e->target_count && k < AM_TARGETS_MAX; k++) {
        put_str(&s, e->targets[k].from);
        put_str(&s, e->targets[k].to);
        put_u64(&s, e->targets[k].scope);
    }
    put_str(&s, e->within);
    put_str(&s, e->instruction_acts_on);
    put_u64(&s, e->sentences);
    put_text(&s, t, n, &e->old_text);
    put_text(&s, t, n, &e->new_text);
    put_text(&s, t, n, &e->opening);
    put_text(&s, t, n, &e->closing);
    put_time(&s, &e->commences);
    put_time(&s, &e->executes);
    put_u64(&s, (uint64_t)e->support);
    put_u64(&s, e->refusal);
    put(&s, e->verify, sizeof e->verify);
    put_u64(&s, e->corrected);
    put_time(&s, &e->proposed_commences);
    put_str(&s, e->proposed_instrument);
    put_str(&s, e->proposed_carrier);
    put_u64(&s, e->group_incomplete);
    cik_sha256_final(&s, out->record);
}

/* "TV/2011/85 § 2 (2)" -> "TV/2011/85" */
static void inst_of(const char *addr, char out[Q_KEY_MAX]) {
    size_t n = 0;
    while (addr[n] && addr[n] != ' ' && n + 1 < Q_KEY_MAX)
        n++;
    memcpy(out, addr, n);
    out[n] = '\0';
}

/* the application preconditions (identity holds, application waits) */
static uint32_t preconditions(const am_edit *e, uint32_t source) {
    uint32_t r = 0;
    if (e->commences.kind == AM_TIME_TARGET_COMMENCEMENT ||
        e->operation == AM_PRE_COMMENCEMENT_CHANGE)
        r |= Q_PRE_TARGET_COMMENCEMENT;
    if (e->instruction_acts_on[0])
        r |= Q_PRE_SECOND_ORDER;
    if (e->within[0])
        r |= Q_PRE_DIVISION;
    if (e->group_incomplete)
        r |= Q_PRE_GROUP;
    if (e->commences.kind != AM_TIME_ABSOLUTE && e->commences.kind != AM_TIME_RELATIVE &&
        e->commences.kind != AM_TIME_TARGET_COMMENCEMENT &&
        e->commences.kind != AM_TIME_STATUTORY_DEFAULT)
        r |= Q_PRE_TIME;
    if (source)
        r |= Q_PRE_SOURCE;
    return r;
}

/* the bindings both versions share: record, text, place, instrument, index */
static uint32_t bindings(const q_witness *w, const char *own, const q_ids *ids,
                         const uint8_t *expected_index) {
    uint32_t r = 0;
    if (memcmp(w->record, ids->record, 32) != 0)
        r |= Q_WITNESS_RECORD;
    if (memcmp(w->text, ids->text, 32) != 0)
        r |= Q_WITNESS_TEXT;
    if (w->span_begin != ids->span_begin || w->span_end != ids->span_end ||
        w->group != ids->group || w->member != ids->member)
        r |= Q_WITNESS_PLACE;
    if (strncmp(w->instrument, own, Q_KEY_MAX) != 0)
        r |= Q_WITNESS_INSTRUMENT;
    if (!expected_index || memcmp(w->index, expected_index, 32) != 0)
        r |= Q_WITNESS_STALE;
    if (!w->own_date_agrees)
        r |= Q_OWN_DATE;
    return r;
}

static q_verdict decide(const am_edit *e, uint32_t idr, uint32_t pre) {
    q_verdict v = {Q_REFUSED, 0, idr | pre};
    if (e->support != AM_SUPPORTED)
        return v;
    if (idr) {
        v.level = Q_STRUCTURAL;
        v.reasons = idr;
    } else if (pre) {
        v.level = Q_IDENTITY;
        v.reasons = pre;
    } else
        v.level = Q_APPLICATION;
    return v;
}

q_verdict cik_q_qualify(const am_edit *e, const char *own, const q_ids *ids, const q_witness *w,
                        const uint8_t expected_index[32], uint32_t source) {
    uint32_t r = 0;
    if (!w)
        r |= Q_NO_WITNESS;
    else {
        r |= bindings(w, own, ids, expected_index);
        if (w->own != Q_ID_UNIQUE)
            r |= Q_OWN_NOT_UNIQUE;
        if (w->ntargets != e->target_count || e->target_count > Q_TARGETS_MAX)
            r |= Q_TARGETS_DIFFER;
        else
            for (uint32_t k = 0; k < e->target_count; k++) {
                char key[Q_KEY_MAX];
                inst_of(e->targets[k].from, key);
                if (strncmp(w->targets[k].key, key, Q_KEY_MAX) != 0)
                    r |= Q_TARGETS_DIFFER;
                else if (w->targets[k].status == Q_ID_AMBIGUOUS)
                    r |= Q_TARGET_AMBIGUOUS;
                else if (w->targets[k].status != Q_ID_UNIQUE &&
                         w->targets[k].status != Q_ID_OUTSIDE)
                    r |= Q_TARGET_UNKNOWN;
            }
    }
    return decide(e, r, preconditions(e, source));
}

static bool zero32(const uint8_t d[32]) {
    for (unsigned i = 0; i < 32; i++)
        if (d[i])
            return false;
    return true;
}

/* why evidence of this kind does not qualify (0: it does, given its own checks) */
static uint32_t evidence_reason(uint8_t ev) {
    switch (ev) {
    case Q_EV_INDEX_CONFIRMED:
    case Q_EV_EXTERNAL_CONFIRMED:
    case Q_EV_CORRECTION_CONFIRMED:
        return 0;
    case Q_EV_DESIGNATION_ONLY:
        return Q_ID_DESIGNATION_ONLY;
    case Q_EV_AMBIGUOUS:
        return Q_TARGET_AMBIGUOUS;
    case Q_EV_UNESTABLISHED:
        return Q_TARGET_UNESTABLISHED;
    default:
        return Q_TARGET_UNKNOWN;
    }
}

/* a confirmed evidence's own checks: an index row in the expected partition of its issue, or
 * catalogue and correction evidence the consumer trusts; always a reference digest */
static uint32_t confirmed(const q_witness_target *t, const q_expect *x) {
    uint32_t r = 0;
    if (zero32(t->ref))
        r |= Q_TARGET_UNKNOWN;
    if (t->evidence == Q_EV_INDEX_CONFIRMED) {
        uint8_t want[32];
        if (!x->issue_partition || !t->issue[0] || !x->issue_partition(x->ctx, t->issue, want) ||
            memcmp(want, t->partition, 32) != 0)
            r |= Q_WITNESS_PARTITION;
    } else if (t->evidence == Q_EV_EXTERNAL_CONFIRMED) {
        if (!x->catalogue)
            r |= Q_EVIDENCE_UNTRUSTED;
    } else if (t->evidence == Q_EV_CORRECTION_CONFIRMED) {
        if (!x->corrections)
            r |= Q_EVIDENCE_UNTRUSTED;
    }
    return r;
}

q_verdict cik_q_qualify2(const am_edit *e, const char *own, const q_ids *ids, const q_witness *w,
                         const q_expect *x, uint32_t source) {
    static const q_expect none = {0};
    if (!x)
        x = &none;
    if (!x->partition)
        source |= Q_SRC_UNVERIFIED;
    uint32_t r = 0;
    if (!w)
        r |= Q_NO_WITNESS;
    else if (w->version != 2)
        r |= Q_WITNESS_VERSION; /* a version-1 witness qualifies nothing under policy 2 */
    else {
        r |= bindings(w, own, ids, x->index);
        if (!x->partition || memcmp(w->partition, x->partition, 32) != 0)
            r |= Q_WITNESS_PARTITION;
        if (w->region_start != x->region_start || w->region_end != x->region_end)
            r |= Q_WITNESS_INTERVAL;
        /* the own key: confirmed by the index alone (its boundary is this view's) */
        if (w->own_evidence != Q_EV_INDEX_CONFIRMED || zero32(w->own_ref))
            r |= Q_OWN_NOT_UNIQUE;
        if (w->ntargets != e->target_count || e->target_count > Q_TARGETS_MAX)
            r |= Q_TARGETS_DIFFER;
        else
            for (uint32_t k = 0; k < e->target_count; k++) {
                char key[Q_KEY_MAX];
                inst_of(e->targets[k].from, key);
                const q_witness_target *t = &w->targets[k];
                if (strncmp(t->key, key, Q_KEY_MAX) != 0) {
                    r |= Q_TARGETS_DIFFER;
                    continue;
                }
                uint32_t why = evidence_reason(t->evidence);
                r |= why ? why : confirmed(t, x);
            }
    }
    return decide(e, r, preconditions(e, source));
}

const char *cik_q_level_string(q_level l) {
    switch (l) {
    case Q_STRUCTURAL:
        return "structurally_verified";
    case Q_IDENTITY:
        return "identity_verified";
    case Q_APPLICATION:
        return "qualified_for_application";
    default:
        return "refused";
    }
}
