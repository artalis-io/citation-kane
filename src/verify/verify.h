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

#define VF_PATHS_MAX 128u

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

#define VF_SELS_MAX 48u
#define VF_EXCEPTS_MAX 8u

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
} vf_context;

cik_status cik_vf_prepare(const cik_alloc *a, const unsigned char *t, size_t len, vf_context *out);
void cik_vf_free(const cik_alloc *a, vf_context *c);

/* ---- checks ---------------------------------------------------------------------------------- */

typedef enum { VF_UNREAD = 0, VF_CONFIRMED, VF_CONTRADICTED } vf_status;

enum { VF_ADDRESS = 1u << 0, VF_CARRIER = 1u << 1, VF_CHECKS = 2u };

typedef struct {
    uint8_t status[VF_CHECKS]; /* vf_status, by bit position */
} vf_result;

/* Verifies the proposal e (its target addresses, evidence spans and
 * carrier) against the text alone. key is the amending instrument's. */
void cik_vf_edit(const vf_context *c, const char *key, const am_edit *e, vf_result *out);

/* The confirmed checks of a result, as a bit set of VF_*. */
uint32_t cik_vf_confirmed(const vf_result *r);

#endif /* CIK_VERIFY_H */
