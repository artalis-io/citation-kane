/*
 * Qualification (A2c step 4): what an accepted record is qualified for, and the identity
 * witness that lifts it from structural verification to identity verification.
 *
 *   refused       the kernel refused it
 *   structural    accepted by the kernel on the verifier's confirmations: the text was
 *                 read right, as far as the text alone can tell
 *   identity      and an identity witness bound to this exact record establishes that the
 *                 instrument keys it uses name one instrument each in the index the
 *                 consumer trusts (assurance item I)
 *   application   and nothing it depends on is still open (a target's commencement, a
 *                 second-order amendment, a division the grammar cannot hold): eligible
 *                 for reconstruction (A3 adds its own preconditions)
 *
 * The library keeps no index. A witness is issued outside it (tools/identity_witness.py,
 * or Hull's provider) and is bound to the source text's digest, the instrument's key, the
 * index's digest and the record's digest; a witness that differs in any of these, or is
 * issued against another index than the one expected, qualifies nothing. No consumer may
 * treat a structural record as identity-qualified or application-qualified.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_QUALIFY_H
#define CIK_QUALIFY_H

#include "../amend/amend.h"
#include "../core/sha256.h"

#define Q_KEY_MAX 40u
#define Q_TARGETS_MAX 8u

/* The three identities of a record: its source occurrence (the text's digest and the
 * carrier's span), its amendment group (the instruction it was expanded from), and the
 * record itself (its position in the group and the digest of every field acceptance
 * decided on). Sibling records share the first two, never the third. */
typedef struct {
    uint8_t text[32];
    uint64_t span_begin, span_end;
    uint32_t group;  /* the instruction (am_edit.source_operation) */
    uint32_t member; /* 0-based position among the group's records, in output order */
    uint8_t record[32];
} q_ids;

void cik_q_text_digest(const unsigned char *t, size_t n, uint8_t out[32]);
/* The identities of record i of `edits`, from the instrument's own key and text. */
void cik_q_ids(const unsigned char *t, size_t n, const am_edits *edits, size_t i, const char *own,
               const uint8_t text[32], q_ids *out);

typedef enum { Q_ID_UNKNOWN = 0, Q_ID_UNIQUE, Q_ID_AMBIGUOUS, Q_ID_OUTSIDE } q_id_status;

typedef struct {
    char key[Q_KEY_MAX];
    uint8_t status; /* q_id_status: UNIQUE, OUTSIDE the index's coverage, or AMBIGUOUS */
} q_witness_target;

/* An identity witness, issued for one record. */
typedef struct {
    uint8_t text[32]; /* the source occurrence's text digest */
    uint64_t span_begin, span_end;
    uint32_t group, member;
    char instrument[Q_KEY_MAX]; /* the canonical key the index gives that text */
    uint8_t own;                /* q_id_status of that key in the index */
    bool own_date_agrees;       /* the index's date agrees with the text's heading */
    uint8_t index[32];          /* the digest of the index the provider used */
    uint32_t ntargets;
    q_witness_target targets[Q_TARGETS_MAX]; /* per target, its instrument key's status */
    uint8_t record[32];                      /* the record digest it was issued for */
} q_witness;

typedef enum { Q_REFUSED = 0, Q_STRUCTURAL, Q_IDENTITY, Q_APPLICATION } q_level;

enum {
    Q_NO_WITNESS = 1u << 0,
    Q_WITNESS_RECORD = 1u << 1,     /* issued for another record (a reused witness) */
    Q_WITNESS_TEXT = 1u << 2,       /* for another text */
    Q_WITNESS_PLACE = 1u << 3,      /* for another span, group or member */
    Q_WITNESS_INSTRUMENT = 1u << 4, /* for another instrument key */
    Q_WITNESS_STALE = 1u << 5,      /* against another index than the one expected */
    Q_OWN_NOT_UNIQUE = 1u << 6,     /* the instrument's key names none or several */
    Q_OWN_DATE = 1u << 7,           /* the index's date disagrees with the heading */
    Q_TARGETS_DIFFER = 1u << 8,     /* the witness's target keys are not the record's */
    Q_TARGET_AMBIGUOUS = 1u << 9,   /* a target's key names several instruments */
    Q_TARGET_UNKNOWN = 1u << 10,    /* a target's key status not established */
    /* application preconditions (identity holds, application waits) */
    Q_PRE_TARGET_COMMENCEMENT = 1u << 16, /* takes effect with its target's commencement */
    Q_PRE_SECOND_ORDER = 1u << 17,        /* amends an amending provision */
    Q_PRE_DIVISION = 1u << 18,            /* a division the grammar cannot hold */
    Q_PRE_TIME = 1u << 19,                /* no calendar time */
    Q_PRE_GROUP = 1u << 20,               /* its group is incomplete: never applied in part */
    Q_PRE_SOURCE = 1u << 21               /* its source is not established (Q_SRC_*) */
};

/* Source conditions (A2c.5 stage 2): what is known of the text a record was read from. Any
 * of them holds the record below application, whatever its identity: the boundary, the
 * extraction or the page it depends on is not established. */
enum {
    Q_SRC_UNVERIFIED = 1u << 0, /* not read from a view of an established partition region
                                   (the splitter's files: the baseline) */
    Q_SRC_UNRESOLVED = 1u << 1, /* the instrument's region adjoins an unresolved region */
    Q_SRC_GARBLED = 1u << 2,    /* a garbled page overlaps the instrument's region */
    Q_SRC_NO_RECEIPT = 1u << 3, /* the issue has no extraction receipt */
    Q_SRC_RECEIPT = 1u << 4,    /* the receipt does not replay, or binds another text */
    Q_SRC_OWNER = 1u << 5       /* evidence maps outside the owner's interval */
};

typedef struct {
    q_level level;
    uint32_t reasons; /* why not higher */
} q_verdict;

/* expected_index: the digest of the index the consumer trusts; a witness against
 * another is stale. w may be NULL (no witness: at most structural). source: Q_SRC_*; any
 * bit is Q_PRE_SOURCE. */
q_verdict cik_q_qualify(const am_edit *e, const char *own, const q_ids *ids, const q_witness *w,
                        const uint8_t expected_index[32], uint32_t source);
const char *cik_q_level_string(q_level l);

#endif
