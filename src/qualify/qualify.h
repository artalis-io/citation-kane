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

/* Identity evidence (A2c.5 stage 3, design § 4D): what establishes that a key names one
 * instrument. Only the first three are identity-qualifying. */
typedef enum {
    Q_EV_NONE = 0,
    Q_EV_INDEX_CONFIRMED = 1,      /* a unique index instrument whose boundary is established,
                                      in an issue whose extraction provenance is established */
    Q_EV_EXTERNAL_CONFIRMED = 2,   /* an independent catalogue's entry (design § 4F) */
    Q_EV_CORRECTION_CONFIRMED = 3, /* a verified correction notice (design § 4F) */
    Q_EV_DESIGNATION_ONLY = 4,     /* a well-formed designation; nothing confirms it */
    Q_EV_AMBIGUOUS = 5,            /* several plausible instruments */
    Q_EV_MISSING = 6,              /* it should be in the index and is not */
    Q_EV_UNESTABLISHED = 7         /* indexed, but its boundary is unresolved, or its issue's
                                      extraction provenance is not established */
} q_evidence;

#define Q_ISSUE_MAX 16u

typedef struct {
    char key[Q_KEY_MAX];
    uint8_t status; /* version 1: q_id_status: UNIQUE, OUTSIDE the index's coverage, AMBIGUOUS */
    /* version 2 */
    uint8_t evidence;        /* q_evidence */
    char issue[Q_ISSUE_MAX]; /* INDEX_CONFIRMED: the target's issue ("2012-036") */
    uint8_t partition[32];   /* INDEX_CONFIRMED: that issue's partition digest */
    uint8_t ref[32];         /* the evidence reference's digest (the index row, the
                                catalogue entry, the correction notice) */
} q_witness_target;

/* An identity witness, issued for one record. Version 1 is the baseline's (step 4); version 2
 * (policy CIK_Q_POLICY) also binds the instrument's partition and interval, and each
 * target's evidence. */
typedef struct {
    uint8_t version;  /* 1 or 2 */
    uint8_t text[32]; /* the source occurrence's text digest */
    uint64_t span_begin, span_end;
    uint32_t group, member;
    char instrument[Q_KEY_MAX]; /* the canonical key the index gives that text */
    uint8_t own;                /* version 1: q_id_status of that key in the index */
    bool own_date_agrees;       /* the index's date agrees with the text's heading */
    uint8_t index[32];          /* the digest of the index the provider used */
    uint32_t ntargets;
    q_witness_target targets[Q_TARGETS_MAX]; /* per target, its instrument key's status */
    uint8_t record[32];                      /* the record digest it was issued for */
    /* version 2 */
    uint8_t own_evidence;              /* q_evidence of the instrument's own key */
    uint8_t own_ref[32];               /* its index row's digest */
    char issue[Q_ISSUE_MAX];           /* the instrument's issue */
    uint8_t partition[32];             /* that issue's partition digest */
    uint64_t region_start, region_end; /* the instrument's interval in the issue's text */
} q_witness;

/* The qualification policy of witness version 2. */
#define CIK_Q_POLICY "cik-qualify/2"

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
    Q_TARGET_UNKNOWN = 1u << 10,    /* a target's key status not established (MISSING) */
    /* version 2 (A2c.5 stage 3) */
    Q_WITNESS_VERSION = 1u << 11,      /* not a version-2 witness: qualifies nothing */
    Q_WITNESS_PARTITION = 1u << 12,    /* against another partition (the instrument's issue, or
                                          a confirmed target's) than the one expected */
    Q_WITNESS_INTERVAL = 1u << 13,     /* for another interval of the issue */
    Q_ID_DESIGNATION_ONLY = 1u << 14,  /* a target named by its designation alone */
    Q_TARGET_UNESTABLISHED = 1u << 15, /* a target indexed, its boundary or provenance open */
    Q_EVIDENCE_UNTRUSTED = 1u << 22,   /* catalogue or correction evidence the consumer has
                                          not chosen to trust */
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

/* the identity reasons (a record failing any is structural at most) */
#define Q_IDENTITY_REASONS (0xFFFFu | Q_EVIDENCE_UNTRUSTED)

typedef struct {
    q_level level;
    uint32_t reasons; /* why not higher */
    uint32_t all;     /* every failing reason, identity and application alike, so that the
                         qualification waterfall can count each tier and their overlaps */
} q_verdict;

/* Policy 1, the baseline's (step 4): a version-1 witness. expected_index: the digest of the
 * index the consumer trusts; a witness against another is stale. w may be NULL (no witness:
 * at most structural). source: Q_SRC_*; any bit is Q_PRE_SOURCE. */
q_verdict cik_q_qualify(const am_edit *e, const char *own, const q_ids *ids, const q_witness *w,
                        const uint8_t expected_index[32], uint32_t source);

/* What the consumer trusts under policy 2. */
typedef struct {
    const uint8_t *index;     /* the index digest */
    const uint8_t *partition; /* the instrument's issue's partition digest; NULL: the text is
                                 not a view of a verified partition (Q_SRC_UNVERIFIED) */
    uint64_t region_start, region_end; /* the instrument's interval */
    /* the expected partition digest of a target's issue; false when the consumer has none
       (the witness is then stale for that target) */
    bool (*issue_partition)(void *ctx, const char *issue, uint8_t out[32]);
    void *ctx;
    const uint8_t *catalogue;   /* a trusted catalogue's digest, or NULL: none trusted */
    const uint8_t *corrections; /* a trusted set of correction notices, or NULL */
} q_expect;

/* Policy 2 (CIK_Q_POLICY, design § 4D, § 4E, § 9): a version-2 witness, every target and
 * the own key identity-qualifying, and every dependency closed (source, identity,
 * commencement, group, the operation's prerequisites). A version-1 witness qualifies
 * nothing. */
q_verdict cik_q_qualify2(const am_edit *e, const char *own, const q_ids *ids, const q_witness *w,
                         const q_expect *x, uint32_t source);
const char *cik_q_level_string(q_level l);

#endif
