/*
 * Qualification policy 3 (A2c.6, docs/design/a2c6-transformation-integrity.md): policy 2
 * (qualify.h) and the transformation-integrity preconditions.
 *
 *   Q_PRE_INSTRUCTION     the atomicity unit is the source instruction, not the kernel's group:
 *                         another record of the record's instruction is not qualified for
 *                         application, so applying this one would apply the instruction in part
 *   Q_PRE_PAYLOAD_JOIN    a text field is AMBIGUOUS_PAYLOAD (src/payload): a line break the
 *                         characters and the lexicon do not decide
 *   Q_PRE_SEMANTICS       the independent operation reading (src/integrity) disagrees with the
 *                         kernel's on operation, granularity, scope or payload boundaries
 *   Q_PRE_INV_MISSING     the independent inventory of the instruction has an obligation no
 *                         record target meets
 *   Q_PRE_INV_SURPLUS     a record target of the instruction meets no obligation
 *   Q_PRE_INV_UNRESOLVED  the inventory cannot read the instruction: it is refused, not guessed
 *
 * A record's identity under policy 3 is cik-record/3: the policy-1 record digest, its
 * instruction, and the evidence its payload rests on (every join, and the lexicon's digest
 * when an entry decided one), so a witness issued for the record stops qualifying when any of
 * it changes. Policy 2's records and digests are untouched: the stage-5 evidence replays.
 *
 * Internal. Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_QUALIFY3_H
#define CIK_QUALIFY3_H

#include "../payload/payload.h"
#include "qualify.h"

#define CIK_Q_POLICY3 "cik-qualify/3"

enum {
    Q_PRE_INSTRUCTION = 1u << 23,
    Q_PRE_PAYLOAD_JOIN = 1u << 24,
    Q_PRE_SEMANTICS = 1u << 25,
    Q_PRE_INV_MISSING = 1u << 26,
    Q_PRE_INV_SURPLUS = 1u << 27,
    Q_PRE_INV_UNRESOLVED = 1u << 28
};

#define Q_PRE_INTEGRITY                                                                            \
    (Q_PRE_INSTRUCTION | Q_PRE_PAYLOAD_JOIN | Q_PRE_SEMANTICS | Q_PRE_INV_MISSING |                \
     Q_PRE_INV_SURPLUS | Q_PRE_INV_UNRESOLVED)

/* The payload evidence of a record: its four text fields (old, new, opening, closing). */
typedef struct {
    pl_payload field[4];
} q_payloads;

void cik_q_payloads(const unsigned char *t, size_t n, const am_edit *e, const pl_lexicon *lx,
                    q_payloads *out);
/* Q_PRE_PAYLOAD_JOIN when a field is ambiguous */
uint32_t cik_q_payload_pre(const q_payloads *p);
/* some join of the record rests on the lexicon */
bool cik_q_payload_lexicon(const q_payloads *p);

/* The instruction of every record: inst[i] is the index of the first record of record i's
 * instruction, the records sharing its carrier's span. */
void cik_q_instructions(const am_edits *edits, uint32_t *inst);

/* cik-record/3: ids->record (policy 1's digest, from cik_q_ids) bound to the instruction's
 * first record's carrier span, the payload joins and, when a lexicon entry decided a join,
 * the lexicon's digest. Replaces ids->record. */
void cik_q_ids3(const am_edits *edits, size_t i, const uint32_t *inst, const q_payloads *p,
                const pl_lexicon *lx, q_ids *ids);

/* Policy 3 for one record: policy 2 (cik_q_qualify2), then the integrity preconditions
 * `integrity` (Q_PRE_PAYLOAD_JOIN, Q_PRE_SEMANTICS, Q_PRE_INV_*), which hold an
 * identity-qualified record at identity. */
q_verdict cik_q_qualify3(const am_edit *e, const char *own, const q_ids *ids, const q_witness *w,
                         const q_expect *x, uint32_t source, uint32_t integrity);

/* Instruction atomicity over an instrument's verdicts v[0..n) (inst from cik_q_instructions):
 * a record qualified for application whose instruction has a record that is not (refused,
 * structural or identity) is held at identity with Q_PRE_INSTRUCTION. Afterwards the
 * records qualified for application are a union of whole instructions. */
void cik_q_atomic(q_verdict *v, const uint32_t *inst, size_t n);

/* Cross-carrier dependencies: dep[i] is the first record of the instruction record i depends on
 * (src/integrity cik_inv_depends: a renumbering elsewhere in the instrument), or UINT32_MAX.
 * A record qualified for application whose dependency instruction has a record below
 * application is held at identity with Q_PRE_INSTRUCTION, as if both were one instruction. Call
 * after cik_q_atomic. */
void cik_q_dependent(q_verdict *v, const uint32_t *inst, const uint32_t *dep, size_t n);

#endif
