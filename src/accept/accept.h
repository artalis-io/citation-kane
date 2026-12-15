/*
 * The acceptance validator (A2b): decides whether a proposed edit may be
 * accepted, from the edit and its evidence alone (docs/design/a2b-acceptance.md).
 *
 * Recognition (src/amend) proposes edits and records, for every claim, the
 * byte span it came from. This module reads no text and parses nothing: it
 * checks operation-specific invariants over a flat, fixed-size input and
 * returns a verdict with a bit for every invariant that fails. It is pure,
 * total and deterministic, allocates nothing and keeps no state, so that it
 * can be modelled in Lean clause by clause.
 *
 * Internal until the API is fixed in A6.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_ACCEPT_H
#define CIK_ACCEPT_H

#include <stdbool.h>
#include <stdint.h>

/* The operations, numbered as am_operation (src/amend/amend.h). */
typedef enum {
    AC_OP_REPLACE_TEXT = 1,
    AC_OP_REENACT,
    AC_OP_INSERT,
    AC_OP_REPLACE_TITLE,
    AC_OP_REPEAL,
    AC_OP_REPEAL_TEXT,
    AC_OP_PRE_COMMENCEMENT_CHANGE,
    AC_OP_CANCEL_COMMENCEMENT,
    AC_OP_CHANGE_COMMENCEMENT,
    AC_OP_ANNUL,
    AC_OP_UNRESOLVED
} ac_operation;

/* What names a target (recorded by recognition). */
typedef enum {
    AC_EV_NONE = 0,   /* nothing: never acceptable */
    AC_EV_CITED,      /* a citation of the unit in the carrier's own text */
    AC_EV_CONTEXT,    /* a bare unit in the carrier, given the instruction's act */
    AC_EV_PARENT,     /* a citation in the list parent's opening words */
    AC_EV_LABEL,      /* the label opening the new wording (an inserted unit) */
    AC_EV_INSTRUMENT, /* the instrument cited alone: a whole-instrument target */
    AC_EV_KINDS
} ac_evidence;

/* The kind of unit a target address ends in. */
typedef enum {
    AC_UNIT_NONE = 0, /* not read */
    AC_UNIT_INSTRUMENT,
    AC_UNIT_PART,     /* "resz:" */
    AC_UNIT_CHAPTER,  /* "fejezet:" */
    AC_UNIT_SUBTITLE, /* "alcim:" */
    AC_UNIT_ANNEX,    /* "melleklet:" */
    AC_UNIT_SECTION,  /* "§ 72/A" */
    AC_UNIT_PARAGRAPH,
    AC_UNIT_POINT, /* "c)", "12.", "cd)" */
    AC_UNIT_KINDS
} ac_unit;

/* The structural region of a target unit an edit acts in (Jszr. § 47: the
 * opening words before enumerated points; their closing words; a unit's
 * title). The unit's canonical address is unchanged; the scope selects inside
 * it, and replay must refuse when it cannot establish the region. */
typedef enum {
    AC_SCOPE_UNIT = 0, /* the whole unit */
    AC_SCOPE_OPENING,  /* "nyitó szövegrészében", "bevezető szövegrészében" */
    AC_SCOPE_CLOSING,  /* "záró szövegrészében" */
    AC_SCOPE_TITLE,    /* "címében", "címéből" */
    AC_SCOPE_KINDS
} ac_scope;

typedef enum {
    AC_TIME_UNRESOLVED = 0,
    AC_TIME_ABSOLUTE,
    AC_TIME_RELATIVE,
    AC_TIME_TARGET_COMMENCEMENT,
    AC_TIME_CONDITIONAL,
    AC_TIME_STATUTORY_DEFAULT
} ac_time_kind; /* numbered as am_time_kind */

typedef struct {
    uint64_t begin, end; /* bytes into the amending text, end exclusive; {0,0}: absent */
} ac_span;

#define AC_TARGETS_MAX 8u
#define AC_KEY_MAX 32u   /* an instrument key ("R/2003/IM-BM-PM/11") */
#define AC_LABEL_MAX 16u /* a unit's own label ("72/A", "5a", "c", "12") */

typedef struct {
    char instrument[AC_KEY_MAX]; /* the target's instrument key; "" if not read */
    uint8_t unit;                /* ac_unit of the address's last unit */
    char label[AC_LABEL_MAX];    /* that unit's own label */
    bool range;                  /* a range "from–to" of units of one kind */
    uint8_t evidence;            /* ac_evidence */
    ac_span ev;                  /* the evidence's span */
    uint8_t scope;               /* ac_scope */
    ac_span scope_ev;            /* the words that select the scope, or {0,0} for a whole unit */
} ac_target;

typedef struct {
    bool present;
    ac_span hull; /* from the first span's begin to the last span's end */
} ac_text;

typedef struct {
    uint8_t kind;  /* ac_time_kind */
    char date[11]; /* "YYYY-MM-DD", or "" */
    uint8_t hour;  /* 0-23, or 255: not given */
    ac_span clause;
} ac_time;

/* Recognition's own markers, carried in: never a way round acceptance. */
enum {
    AC_MARK_UNADDRESSABLE = 1u << 0, /* a table, title, annex division, annex-carried edit */
    AC_MARK_UNRECOGNIZED = 1u << 1,  /* an unknown formula */
    AC_MARK_AMBIGUOUS = 1u << 2,     /* two readings */
    AC_MARK_TIME_CONDITIONAL = 1u << 3,
    AC_MARK_TIME_UNREAD = 1u << 4,
    AC_MARK_ADDRESS = 1u << 5 /* an address could not be built in full (SEG_ADDRESS_FAILED) */
};

typedef struct {
    uint8_t operation;     /* ac_operation */
    uint32_t markers;      /* AC_MARK_* */
    uint64_t text_len;     /* the amending text's length */
    char self[AC_KEY_MAX]; /* the amending instrument's key */
    char promulgated[11];  /* its promulgation date, or "" */
    ac_span carrier;       /* the carrier unit's own text */
    ac_span opening_words; /* a list item's parent opening words, or {0,0} */
    uint32_t target_count; /* may exceed AC_TARGETS_MAX: refused */
    ac_target targets[AC_TARGETS_MAX];
    ac_text old_text, new_text, opening, closing;
    bool helyett;                 /* "a „X” szövegrész helyett a „Y” szöveggel lép hatályba" */
    bool within_title;            /* `within` names a title ("cím") */
    char new_label[AC_LABEL_MAX]; /* the label opening the new text, or "" */
    uint8_t new_label_unit;       /* its ac_unit */
    ac_time commences;
    /* A2c: the independent verifier's confirmed checks (src/verify, AC_VC_*):
     * a check the kernel requires and the verifier did not confirm refuses */
    uint32_t confirmed;
} ac_input;

/* The verifier's checks (numbered as VF_* in src/verify/verify.h). */
enum {
    AC_VC_ADDRESS = 1u << 0, /* C5: the target's designators, read from its evidence */
    AC_VC_CARRIER = 1u << 1, /* item S: the carrier's address, rebuilt from the text */
    AC_VC_TIME = 1u << 2     /* C1: the carrier's time, from the clauses the verifier read */
};

/* The checks every acceptance requires (A2c, grown step by step); the time
 * check also for a calendar time (absolute or relative), except a court's
 * annulment and a pre-commencement change, whose times are not a clause's. */
#define AC_VC_REQUIRED (AC_VC_ADDRESS | AC_VC_CARRIER)

/* Refusal reasons: a bit per invariant. */
enum {
    AC_NO_TARGET = 1u << 0,
    AC_TARGET_SELF = 1u << 1,
    AC_TARGET_EVIDENCE = 1u << 2,
    AC_TARGET_OUTSIDE = 1u << 3,
    AC_TARGET_MIXED = 1u << 4,
    AC_WHOLE_OPERATION = 1u << 5,
    AC_TITLE_TARGET = 1u << 6,
    AC_TOO_MANY_TARGETS = 1u << 7,
    AC_NO_OLD_TEXT = 1u << 8,
    AC_NO_NEW_TEXT = 1u << 9,
    AC_TEXT_NOT_ALLOWED = 1u << 10,
    AC_TEXT_OUTSIDE = 1u << 11,
    AC_TEXT_IN_CONTEXT = 1u << 12,
    AC_LABEL_MISMATCH = 1u << 13,
    AC_ADDRESS_FAILED = 1u << 14, /* a target or carrier address failed to build */
    AC_SCOPE = 1u << 15,          /* a structural scope the unit or operation cannot have */
    AC_TIME_UNRESOLVED_BIT = 1u << 16,
    AC_TIME_KIND = 1u << 17,
    AC_TIME_EVIDENCE = 1u << 18,
    AC_TIME_BEFORE = 1u << 19,
    AC_TIME_HOUR = 1u << 20,
    AC_VF_ADDRESS = 1u << 21, /* A2c: the target's address is not confirmed by its evidence */
    AC_VF_CARRIER = 1u << 22, /* A2c: the carrier's address is not confirmed by the text */
    AC_VF_TIME = 1u << 23,    /* A2c: the carrier's time is not confirmed by the clauses */
    AC_UNADDRESSABLE = 1u << 24,
    AC_UNRECOGNIZED = 1u << 25,
    AC_AMBIGUOUS = 1u << 26,
    AC_BAD_INPUT = 1u << 30 /* an operation or kind out of range */
};

#define AC_TARGET_BITS                                                                             \
    (AC_NO_TARGET | AC_TARGET_SELF | AC_TARGET_EVIDENCE | AC_TARGET_OUTSIDE | AC_TARGET_MIXED |    \
     AC_WHOLE_OPERATION | AC_TITLE_TARGET | AC_TOO_MANY_TARGETS | AC_ADDRESS_FAILED | AC_SCOPE |   \
     AC_VF_ADDRESS | AC_VF_CARRIER)
#define AC_TEXT_BITS                                                                               \
    (AC_NO_OLD_TEXT | AC_NO_NEW_TEXT | AC_TEXT_NOT_ALLOWED | AC_TEXT_OUTSIDE |                     \
     AC_TEXT_IN_CONTEXT | AC_LABEL_MISMATCH)
#define AC_TIME_BITS                                                                               \
    (AC_TIME_UNRESOLVED_BIT | AC_TIME_KIND | AC_TIME_EVIDENCE | AC_TIME_BEFORE | AC_TIME_HOUR |    \
     AC_VF_TIME)

/* The verdict: the support class, numbered as am_support. */
typedef enum {
    AC_SUPPORTED = 1,
    AC_UNSUPPORTED_TARGET,
    AC_UNRESOLVED_TEMPORAL,
    AC_AMBIGUOUS_CLASS,
    AC_UNRECOGNIZED_CLASS,
    AC_REFUSED /* refused for its targets or texts */
} ac_class;

typedef struct {
    uint8_t cls;      /* ac_class */
    uint32_t refusal; /* the failing invariants: 0 exactly when cls is AC_SUPPORTED */
} ac_verdict;

/* The invariant groups, each a pure function of the input (exposed for the
 * tests and the formal model). */
uint32_t cik_accept_targets(const ac_input *in);
uint32_t cik_accept_texts(const ac_input *in);
uint32_t cik_accept_time(const ac_input *in);
uint32_t cik_accept_markers(const ac_input *in);
/* A2c: a refusal bit for every required check the verifier did not confirm. */
uint32_t cik_accept_verified(const ac_input *in);
/* The support class of a refusal set. */
uint8_t cik_accept_class(uint32_t refusal);
/* All of them. in may not be NULL. */
ac_verdict cik_accept(const ac_input *in);

/* A refusal bit's name ("no_target"), or "" for an unknown bit. */
const char *cik_accept_reason_name(uint32_t bit);

#endif /* CIK_ACCEPT_H */
