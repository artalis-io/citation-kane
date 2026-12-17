/*
 * Qualification policy 3 (qualify3.h).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "qualify3.h"

#include <string.h>

void cik_q_payloads(const unsigned char *t, size_t n, const am_edit *e, const pl_lexicon *lx,
                    const pl_repairs *rp, q_payloads *out) {
    const am_text_ref *f[4] = {&e->old_text, &e->new_text, &e->opening, &e->closing};
    for (unsigned k = 0; k < 4; k++) {
        cik_pl_read(t, n, f[k], lx, &out->field[k]);
        cik_pl_provenance(t, n, f[k], rp, &out->prov[k]);
    }
    memset(out->repair_digest, 0, sizeof out->repair_digest);
    if (rp)
        memcpy(out->repair_digest, rp->digest, sizeof out->repair_digest);
}

uint32_t cik_q_payload_pre(const q_payloads *p) {
    uint32_t pre = 0;
    for (unsigned k = 0; k < 4; k++) {
        if (p->field[k].cls == PL_AMBIGUOUS_PAYLOAD)
            pre |= Q_PRE_PAYLOAD_JOIN;
        if (p->prov[k].unsafe)
            pre |= Q_PRE_PAYLOAD_REPAIR;
    }
    return pre;
}

bool cik_q_payload_repaired(const q_payloads *p) {
    for (unsigned k = 0; k < 4; k++)
        if (p->prov[k].n)
            return true;
    return false;
}

bool cik_q_payload_lexicon(const q_payloads *p) {
    for (unsigned k = 0; k < 4; k++)
        if (p->field[k].lexicon)
            return true;
    return false;
}

/* The instruction is the carrier: the smallest unit holding the instruction's words (design
 * § 5 C1), the unit the audits judged. A list's items are separate instructions under shared
 * opening words; uniting them through those words was measured on the stage-5 corpus
 * (2026-12-18): it held 26,417 records in 2,772 lists against 129 in 72 carriers, by
 * holding independent items for a sibling's refusal. A list item missing from its list is the
 * inventory's finding (instruction and instrument completeness), not atomicity's. */
static bool related(const am_edit *a, const am_edit *b) {
    return a->carrier_span.begin == b->carrier_span.begin &&
           a->carrier_span.end == b->carrier_span.end;
}

void cik_q_instructions(const am_edits *edits, uint32_t *inst) {
    for (size_t i = 0; i < edits->n; i++) {
        inst[i] = (uint32_t)i;
        for (size_t k = 0; k < i; k++)
            if (related(&edits->e[i], &edits->e[k])) {
                inst[i] = inst[k];
                break;
            }
    }
}

/* the length-prefixed field encoding of qualify.c */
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

void cik_q_ids3(const am_edits *edits, size_t i, const uint32_t *inst, const q_payloads *p,
                const pl_lexicon *lx, q_ids *ids) {
    const am_edit *first = &edits->e[inst[i]];
    cik_sha256 s;
    cik_sha256_init(&s);
    put(&s, "cik-record/3", 12);
    put(&s, ids->record, 32);
    put_u64(&s, first->carrier_span.begin);
    put_u64(&s, first->carrier_span.end);
    for (unsigned k = 0; k < 4; k++) {
        const pl_payload *f = &p->field[k];
        put_u64(&s, f->cls);
        put_u64(&s, f->overflow);
        put_u64(&s, f->n);
        for (uint32_t m = 0; m < f->n; m++) {
            put_u64(&s, f->j[m].left);
            put_u64(&s, f->j[m].right);
            put_u64(&s, f->j[m].reason);
            put_u64(&s, f->j[m].by);
        }
    }
    bool lexicon = cik_q_payload_lexicon(p);
    put_u64(&s, lexicon);
    if (lexicon) {
        static const uint8_t none[32] = {0};
        put(&s, lx ? lx->digest : none, 32);
    }
    /* the repair evidence, only for a record that has some: every other record keeps its
     * digest */
    if (cik_q_payload_repaired(p)) {
        put(&s, PL_REPAIR_POLICY, sizeof PL_REPAIR_POLICY - 1);
        put(&s, p->repair_digest, 32);
        for (unsigned k = 0; k < 4; k++) {
            const pl_provenance *v = &p->prov[k];
            put_u64(&s, v->n);
            put_u64(&s, v->overflow);
            for (uint32_t m = 0; m < v->n && m < PL_INS_MAX; m++) {
                put_u64(&s, v->i[m].at);
                put_u64(&s, v->i[m].cls);
                put_u64(&s, v->i[m].safe);
            }
        }
    }
    cik_sha256_final(&s, ids->record);
}

q_verdict cik_q_qualify3(const am_edit *e, const char *own, const q_ids *ids, const q_witness *w,
                         const q_expect *x, uint32_t source, uint32_t integrity) {
    q_verdict v = cik_q_qualify2(e, own, ids, w, x, source);
    integrity &= Q_PRE_INTEGRITY & ~(uint32_t)Q_PRE_INSTRUCTION;
    v.all |= integrity;
    if (!integrity || v.level == Q_REFUSED || v.level == Q_STRUCTURAL)
        return v; /* refused, or held at structural by identity: the reasons stay identity's */
    if (v.level == Q_APPLICATION) {
        v.level = Q_IDENTITY;
        v.reasons = 0;
    }
    v.reasons |= integrity;
    return v;
}

/* scratch bits in an instruction's first record: one, or more than one, of its records is
 * below application (the reasons use bits 0-29) */
#define Q_ATOMIC_ONE (1u << 30)
#define Q_ATOMIC_MORE (1u << 31)

void cik_q_atomic(q_verdict *v, const uint32_t *inst, size_t n) {
    for (size_t j = 0; j < n; j++)
        if (v[j].level != Q_APPLICATION) {
            q_verdict *r = &v[inst[j]];
            r->all |= (r->all & Q_ATOMIC_ONE) ? Q_ATOMIC_MORE : Q_ATOMIC_ONE;
        }
    for (size_t i = 0; i < n; i++) {
        uint32_t m = v[inst[i]].all;
        /* another record of the instruction is below application */
        bool other =
            v[i].level == Q_APPLICATION ? (m & Q_ATOMIC_ONE) != 0 : (m & Q_ATOMIC_MORE) != 0;
        if (!other)
            continue;
        v[i].all |= Q_PRE_INSTRUCTION;
        if (v[i].level == Q_APPLICATION) {
            v[i].level = Q_IDENTITY;
            v[i].reasons = Q_PRE_INSTRUCTION;
        } else if (v[i].level == Q_IDENTITY)
            v[i].reasons |= Q_PRE_INSTRUCTION;
    }
    for (size_t j = 0; j < n; j++)
        v[j].all &= ~(Q_ATOMIC_ONE | Q_ATOMIC_MORE);
}

void cik_q_dependent(q_verdict *v, const uint32_t *inst, const uint32_t *dep, size_t n) {
    for (size_t i = 0; i < n; i++) {
        if (dep[i] >= n || v[i].level != Q_APPLICATION)
            continue;
        bool open = false;
        for (size_t j = 0; j < n && !open; j++)
            open = inst[j] == inst[dep[i]] && v[j].level != Q_APPLICATION;
        if (open) {
            v[i].level = Q_IDENTITY;
            v[i].reasons = Q_PRE_INSTRUCTION;
            v[i].all |= Q_PRE_INSTRUCTION;
        }
    }
}

void cik_q_close(q_verdict *v, const uint32_t *inst, const uint32_t *dep, size_t n) {
    for (size_t round = 0; round <= n; round++) {
        size_t before = 0, after = 0;
        for (size_t i = 0; i < n; i++)
            before += v[i].level == Q_APPLICATION;
        cik_q_atomic(v, inst, n);
        if (dep)
            cik_q_dependent(v, inst, dep, n);
        for (size_t i = 0; i < n; i++)
            after += v[i].level == Q_APPLICATION;
        if (after == before)
            return;
    }
}
