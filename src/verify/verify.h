/*
 * The independent evidence verifier (A2c, docs/design/a2c-evidence.md § 1).
 *
 * The parser (src/amend) proposes an edit and records the byte span behind
 * each material assertion. This module re-reads those spans from the
 * original text with its own small grammars and reports, per check, whether
 * the text confirms the proposal, contradicts it, or cannot be read. It
 * never calls the parser's readers, the segmenter's addresses or the
 * quotation analysis (src/quote): it shares with them only the text, the
 * canonical address type (src/addr) and the written conventions listed in
 * the design (§ 7). The acceptance kernel (src/accept) accepts a record only
 * when every check its operation requires is confirmed.
 *
 * Checks, by design section:
 *   VF_ADDRESS  C5: every designator the target's evidence names is in the
 *               target's address, and nothing the address holds is unnamed
 *   VF_CARRIER  item S: the carrier's address, rebuilt from the labels that
 *               open the enclosing units, equals the segmenter's
 *
 * Internal until the API is fixed in A6.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_VERIFY_H
#define CIK_VERIFY_H

#include "../addr/addr.h"
#include "../amend/amend.h"
#include "../core/internal.h"

/* ---- designator chains (shared by the checks; the grammar of § 2 and § 3) ---------------- */

/* One step of a named path: a unit kind and its label, or a range of labels. */
typedef struct {
    uint8_t kind;          /* ca_kind; a point's level is its position */
    uint8_t level;         /* 0 section, annex, subtitle, chapter; 1 paragraph; 2 point;
                              3 subpoint */
    char lo[CA_LABEL_MAX]; /* the label, in the canonical form ("11", "(5)", "a)", "3.7.") */
    char hi[CA_LABEL_MAX]; /* a range's last label, or "" */
} vf_step;

#define VF_STEPS_MAX 6u

typedef struct {
    uint8_t n;
    vf_step s[VF_STEPS_MAX];
    bool title; /* a unit named by its title ("„9. … SZAK” alcím"): not addressable */
} vf_path;

#define VF_PATHS_MAX 512u

typedef struct {
    size_t n;
    vf_path p[VF_PATHS_MAX];
    size_t begin, end; /* the chain's bytes */
    bool overflow;     /* more paths or steps than the bounds: unread */
} vf_chain;

/* Reads the designator chain that starts at the first designator in
 * [from, limit) and continues as far as the grammar allows (it does not stop
 * at limit, which bounds only where the chain may start: a parser's span is
 * not trusted to end where the chain does). Returns the number of named
 * paths (0: no chain). */
size_t cik_vf_chain(const unsigned char *t, size_t len, size_t from, size_t limit, vf_chain *out);

/* ---- scope: a designation names a target exactly (the model is formal/scope) -------------- */

/* A target address by level: 0 section, annex or container; 1 paragraph; 2, 3 points. */
typedef struct {
    bool has[4];
    uint8_t kind[4];
    const char *label[4];
} vf_levels;

bool cik_vf_levels(const cik_addr *a, vf_levels *lv);
bool cik_vf_step_has(const vf_step *s, uint8_t kind, const char *label);
bool cik_vf_names(const vf_path *p, const vf_levels *lv);
/* VF_CONFIRMED: an exact path names the target; VF_UNREAD: only an inexact one does
 * (the source designates something finer the grammar does not hold); VF_CONTRADICTED:
 * no path names it. exact[k] is path k's exactness. */
uint8_t cik_vf_scope(const vf_path *p, size_t n, const bool *exact, const vf_levels *lv);

/* ---- commencement resolution (C1; the model is formal/commence/Commence.lean) --------------- */

/* A selector: the whole instrument, a unit path (its steps may be ranges), or
 * a range of containers (s[0]: the kind, lo and hi). */
typedef enum { VS_WHOLE = 0, VS_UNITS, VS_CONTAINER } vf_sel_type;

typedef struct {
    uint8_t type;
    uint8_t n;
    vf_step s[VF_STEPS_MAX];
} vf_sel;

typedef enum { VT_DATE = 1, VT_EVENT, VT_UNREAD } vf_time_kind;

typedef struct {
    uint8_t kind;  /* vf_time_kind */
    char date[11]; /* "YYYY-MM-DD" for a date */
    uint8_t hour;  /* 0-23, or 255 */
} vf_time;

#define VF_SELS_MAX 512u
#define VF_EXCEPTS_MAX 32u

typedef struct {
    size_t nsel;
    vf_sel sel[VF_SELS_MAX];
    vf_time time;
    size_t nexs;
    vf_sel exs[VF_EXCEPTS_MAX]; /* units it excepts by name ("– a 3. § kivételével –") */
    size_t nexc;
    uint16_t exc[VF_EXCEPTS_MAX]; /* the clauses this one excepts, by index */
    bool except_unread;           /* it declares an exception it cannot read */
    bool partial;                 /* it dates only part of a unit's content */
    size_t begin, end;            /* the clause's bytes */
} vf_clause;

/* A carrier's location: its containers and its unit path (single labels). */
#define VF_CONTAINERS_MAX 4u

typedef struct {
    size_t ncont;
    vf_step cont[VF_CONTAINERS_MAX]; /* kind and lo used */
    vf_path units;
} vf_loc;

typedef enum {
    VR_TIME = 0,
    VR_NONE_COVERS,
    VR_AMBIGUOUS,
    VR_EVENT,
    VR_UNREAD,
    VR_EXCEPTION_UNREAD,
    VR_PARTIAL,
    VR_SPLIT
} vf_resolution;

typedef struct {
    uint8_t status; /* vf_resolution */
    size_t clause;  /* VR_TIME: the applicable clause */
    vf_time time;   /* VR_TIME: its time */
} vf_resolved;

/* The carrier's time from the instrument's clauses: Commence.lean's
 * `resolve`, clause for clause. Pure and total. */
vf_resolved cik_vf_resolve(const vf_clause *cs, size_t n, const vf_loc *x);

/* ---- commencement clauses, discovered and read by the verifier (C1, item D) ----------------- */

typedef struct {
    vf_clause *c;
    size_t n;
    size_t unreadable; /* commencement sentences it could not read: every date is refused */
    size_t foreign;    /* sentences about another instrument's provisions, set aside */
    size_t *fspan;     /* the [begin, end) pairs of those set aside on weak evidence: one naming
                          the carrier's unit leaves its time unconfirmed (a guard) */
    size_t nfspan;
    size_t unread_at[8][2]; /* the first unreadable sentences, [begin, end) (diagnostic) */
    /* item I: the instrument's own heading prints another date than the index gives
     * ("633/2022. (XII. 28.)" against 2022-12-29): no time is counted from promulgation */
    bool own_date_mismatch;
} vf_clauses;

/* ---- the governing instrument (C2; bind.c) -------------------------------------------------- */

#define VF_KEY_MAX 40u
#define VF_NAME_MAX 96u

/* An instrument's designation as the verifier reads it. */
typedef struct {
    char key[VF_KEY_MAX]; /* "TV/2011/85", "R/2011/KORM/343", "H/2009/OGY/97" */
    size_t begin, end;    /* its bytes */
    uint8_t month, day;   /* a decree's or resolution's printed date (0 for an act) */
} vf_inst;

/* A short name declared "(a továbbiakban: Kkt.)" right after a designation. */
typedef struct {
    char name[VF_NAME_MAX];
    char key[VF_KEY_MAX];
    size_t from; /* in force from this byte */
} vf_name;

/* A designation starting at i; returns its end, 0 if none. */
size_t cik_vf_designation(const unsigned char *t, size_t len, size_t i, vf_inst *out);

/* ---- per-instrument context --------------------------------------------------------------- */

/* A line that opens a unit, outside quotations, as the verifier reads it. */
typedef struct {
    size_t at;                /* the label's first byte */
    uint8_t level;            /* as vf_step */
    uint8_t kind;             /* ca_kind */
    char label[CA_LABEL_MAX]; /* canonical form */
} vf_line;

typedef struct {
    const unsigned char *t;
    size_t len;
    vf_line *lines;
    size_t nlines;
    size_t qdepth_end; /* the quotation depth at the end of the text (0 when balanced) */
    size_t resyncs;    /* runaway quotations closed at the instrument's next own section */
    /* item Q, structural recovery: every runaway quotation the verifier closed without its
     * closing mark, as [the quotation's opening mark, the recovery point], in order; and the
     * closing marks found at depth 0 (orphans). The source bytes are never changed. */
    size_t (*recover)[2];
    size_t nrecover;
    size_t *orphan;
    size_t norphan;
    vf_chain *scratch; /* three chains of working space (a chain is large: kept off the stack) */
    bool *exact;       /* VF_PATHS_MAX flags: each path's exactness (formal/scope) */
    vf_name *names;    /* the short names declared outside quotations, in order */
    size_t nnames;
    size_t *qspan; /* the verifier's own quotations, as [begin, end) pairs, in order */
    size_t nq;     /* pairs in qspan */
} vf_context;

/* Is position i inside one of the verifier's own quotations? */
bool cik_vf_quoted(const vf_context *c, size_t i);

cik_status cik_vf_prepare(const cik_alloc *a, const unsigned char *t, size_t len, vf_context *out);
void cik_vf_free(const cik_alloc *a, vf_context *c);

/* The carrier's address as the verifier reads it from its own unit lines (a carrier
 * correction's candidate); false when it cannot be built. */
bool cik_vf_carrier_of(const vf_context *c, const char *key, size_t begin, char *out, size_t cap);

/* Marks each record whose amendment group is incomplete (a sibling refused, or a unit the
 * instruction designates targeted by no record): no group applies in part (step 4). Defined
 * in src/amend/amend.c, run by cik_amend_build after acceptance; declared here, beside the
 * context it reads, for its tests. */
void cik_amend_complete_groups(const unsigned char *t, size_t n, const vf_context *vc,
                               am_edits *out);

/* ---- the operation's decision (step 4; the model is formal/destructive) -------------------- */

/* What the verifier reads about an edit's instruction, for the operation check. */
typedef enum { VP_NONE = 0, VP_OWN, VP_OTHER_OLD, VP_OTHER_NEW } vf_pairing;

/* What the cited unit is to a destructive predicate ("hatályát veszti", "nem lép hatályba",
 * "megsemmisíti"), read from the words around the target's designation (A3 phase 0b):
 *   VD_UNIT       its subject (or a court's object): the designation's head is unmarked or
 *                 carries the case of the unit's own part, and what follows it is list
 *                 material, the predicate, a time, or the words of the part it names
 *   VD_CRITERION  a criterion or locator: a postposition or participle follows it ("alapján",
 *                 "szerinti", "megelőző", "kivételével" …) or its head is in an oblique case
 *                 ("bekezdésére", "§-ával"): the predicate's subject is something else
 *   VD_UNREAD     neither established (an unknown word follows it, or its evidence is not in
 *                 the carrier's own words): never a destructive target on its own
 * No destructive operation is confirmed from a reference to a provision plus language
 * governing its applicability. */
typedef enum { VD_UNIT = 0, VD_CRITERION, VD_UNREAD } vf_subject;

typedef struct {
    uint8_t op;           /* am_operation */
    bool court;           /* the instrument is a court decision */
    bool orphan;          /* a closing mark at depth 0 in the carrier */
    bool target_quoted;   /* a cited target inside a quotation */
    bool payload_in_item; /* a quotation in the target's own item (a quoted word) */
    uint8_t pairing;      /* vf_pairing: text operations only */
    bool verb_insert;     /* "egészül ki" / "kiegészül" outside quotations */
    bool verb_replace;    /* "helyébe" / "helyett" outside quotations */
    uint8_t subject;      /* vf_subject: destructive operations only, the worst target's */
} vf_op_facts;

/* VF_CONFIRMED, VF_UNREAD (a stray mark, or a destructive operation whose target is not
 * established as the predicate's subject) or VF_CONTRADICTED. Pure. */
uint8_t cik_vf_op_decide(const vf_op_facts *f);

/* Collects the short names (called by cik_vf_prepare). */
cik_status cik_vf_names_collect(const cik_alloc *a, vf_context *c);

/* The instrument governing a unit designation at `at` in a carrier starting at carrier_begin
 * (own: the instrument's own key, for "e törvény"): VF_CONFIRMED with its key, or VF_UNREAD. */
uint8_t cik_vf_governing(const vf_context *c, const char *own, size_t carrier_begin, size_t at,
                         char key[VF_KEY_MAX]);

/* ---- checks ---------------------------------------------------------------------------------- */

typedef enum { VF_UNREAD = 0, VF_CONFIRMED, VF_CONTRADICTED } vf_status;

enum {
    VF_ADDRESS = 1u << 0,
    VF_CARRIER = 1u << 1,
    VF_TIME = 1u << 2,
    VF_INSTRUMENT = 1u << 3,
    VF_OPERATION = 1u << 4,
    VF_CHECKS = 5u
};

typedef struct {
    uint8_t status[VF_CHECKS]; /* vf_status, by bit position */
    vf_resolved time;          /* VF_TIME: the verifier's resolution of the carrier's time */
    /* VF_INSTRUMENT: per target, the governing instrument the verifier read ("" unread) */
    char inst[8][VF_KEY_MAX];
    uint8_t subject; /* VF_OPERATION: vf_subject of a destructive operation (VD_UNIT otherwise) */
} vf_result;

/* Verifies the proposal e (its target addresses, evidence spans and
 * carrier) against the text alone. key is the amending instrument's. */
void cik_vf_edit(const vf_context *c, const vf_clauses *cl, const char *key, const am_edit *e,
                 vf_result *out);

/* Every commencement clause of the instrument, read from its own text
 * outside quotations; promulgated ("YYYY-MM-DD") resolves relative times. */
cik_status cik_vf_clauses(const cik_alloc *a, const vf_context *c, const char *promulgated,
                          vf_clauses *out);
void cik_vf_clauses_free(const cik_alloc *a, vf_clauses *cl);

/* Does a sentence the reader set aside as foreign name a unit covering x? */
bool cik_vf_foreign_names(const vf_context *c, const vf_clauses *cl, const vf_loc *x);

/* The carrier's location (its units, and the subtitles and chapters around it),
 * from its address and the verifier's own reading of the headings. False when
 * the address does not parse. */
bool cik_vf_loc(const vf_context *c, const char *carrier, size_t carrier_begin, vf_loc *out);

/* The verifier's own civil calendar (assurance item D; the reference is
 * formal/dates/Civil.lean): days since 1970-01-01, and back. */
long cik_vf_days(int y, unsigned m, unsigned d);
unsigned cik_vf_month_days(int y, unsigned m); /* 28-31 */
void cik_vf_civil(long days, int *y, unsigned *m, unsigned *d);

/* The confirmed checks of a result, as a bit set of VF_*. */
uint32_t cik_vf_confirmed(const vf_result *r);

#endif /* CIK_VERIFY_H */
