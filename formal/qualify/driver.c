/* Exports qualification policy 2 (cik_q_qualify2, src/qualify/qualify.c) and policy 3
 * (cik_q_qualify3, cik_q_atomic, cik_q_dependent, cik_q_close, cik_q_instructions,
 * cik_q_ids3, cik_q_payload_pre, cik_q_payload_lexicon and cik_q_payload_repaired,
 * src/qualify/qualify3.c) for formal/qualify/Qualify.lean.
 *
 *   driver           QualifyData.lean: the real C over a bounded domain, as Lean rows;
 *                    QualifyDefs.lean's `qualify2` must give the C's verdict on every row of
 *                    `rows`, and its policy-3 functions the C's results on every row of
 *                    `rows3`, `atomicRows`, `depRows`, `closeRows`, `instRows`, `idsRows`
 *                    and `payloadRows` (`decide`)
 *   driver random N  N random cases of policy 2 as number lines (as before), then N of
 *                    policy 3, N of atomicity, N of the dependency pass, N of closure and N / 5
 *                    identity pairs, each line tagged (7, 8, 10, 11, 9), for QualifyRun.lean
 *
 * The abstract inputs map onto the C's: a digest d onto 32 bytes (d in the first two, the
 * rest zero, so 0 is the zero digest); a key k onto "K<k>" (a target, read from its address
 * "K<k> § 1"), the own key o onto "O<o>", an issue i onto "I<i>" (0: ""); a place p onto the
 * span's start; the expected partitions of target issues onto the issue_partition callback.
 *
 * A row (QualifyDefs.parseRow): supported, n, keys[n], time, preOp, second, division, group,
 * ids (record, text, place), own, has-witness [version, record, text, place, instrument,
 * index, date agrees, own evidence, own ref, partition, region start, end, n,
 * (key, evidence, issue, partition, ref)[n]], expectation (index present, index, partition
 * present, partition, region start, end, callback present, n, (issue, partition)[n],
 * catalogue, corrections), source; then the C's level, reasons and all. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../src/qualify/qualify3.h"

typedef struct {
    unsigned sup, n, keys[9], time, pre, so, dv, gp;
    unsigned ir, it, ip, own;
    unsigned hw;
    unsigned v, wr, wt, wp, wi, wx, da, oe, orf, pt, rs, re, nt;
    unsigned tk[9], tev[9], tis[9], tpt[9], tref[9];
    unsigned hx, xi, hp, xp, xs, xe, hc, np, pi[4], pp[4], ca, co;
    unsigned src;
} qcase;

static void dig(unsigned d, uint8_t out[32]) {
    memset(out, 0, 32);
    out[0] = (uint8_t)(d & 0xFF);
    out[1] = (uint8_t)(d >> 8);
}

static bool issue_partition(void *ctx, const char *issue, uint8_t out[32]) {
    const qcase *c = ctx;
    for (unsigned k = 0; k < c->np; k++) {
        char name[16];
        snprintf(name, sizeof name, "I%u", c->pi[k]);
        if (c->pi[k] && !strcmp(name, issue)) {
            dig(c->pp[k], out);
            return true;
        }
    }
    return false;
}

static q_verdict run_with(const qcase *c, bool three, uint32_t integrity) {
    static am_edit e;
    memset(&e, 0, sizeof e);
    e.support = c->sup ? AM_SUPPORTED : AM_REFUSED;
    e.target_count = c->n;
    for (unsigned k = 0; k < c->n && k < AM_TARGETS_MAX; k++)
        snprintf(e.targets[k].from, sizeof e.targets[k].from, "K%u § 1", c->keys[k]);
    e.commences.kind = (am_time_kind)c->time;
    e.operation = c->pre ? AM_PRE_COMMENCEMENT_CHANGE : AM_REPLACE_TEXT;
    if (c->so)
        snprintf(e.instruction_acts_on, sizeof e.instruction_acts_on, "X");
    if (c->dv)
        snprintf(e.within, sizeof e.within, "Y");
    e.group_incomplete = c->gp != 0;
    q_ids ids;
    memset(&ids, 0, sizeof ids);
    dig(c->ir, ids.record);
    dig(c->it, ids.text);
    ids.span_begin = c->ip;
    char own[Q_KEY_MAX];
    snprintf(own, sizeof own, "O%u", c->own);
    static q_witness w;
    memset(&w, 0, sizeof w);
    w.version = (uint8_t)c->v;
    dig(c->wr, w.record);
    dig(c->wt, w.text);
    w.span_begin = c->wp;
    snprintf(w.instrument, sizeof w.instrument, "O%u", c->wi);
    dig(c->wx, w.index);
    w.own_date_agrees = c->da != 0;
    w.own_evidence = (uint8_t)c->oe;
    dig(c->orf, w.own_ref);
    dig(c->pt, w.partition);
    w.region_start = c->rs;
    w.region_end = c->re;
    w.ntargets = c->nt;
    for (unsigned k = 0; k < c->nt && k < Q_TARGETS_MAX; k++) {
        snprintf(w.targets[k].key, sizeof w.targets[k].key, "K%u", c->tk[k]);
        w.targets[k].evidence = (uint8_t)c->tev[k];
        if (c->tis[k])
            snprintf(w.targets[k].issue, sizeof w.targets[k].issue, "I%u", c->tis[k]);
        dig(c->tpt[k], w.targets[k].partition);
        dig(c->tref[k], w.targets[k].ref);
    }
    uint8_t xi[32], xp[32], cat[32], cor[32];
    dig(c->xi, xi);
    dig(c->xp, xp);
    dig(1, cat);
    dig(1, cor);
    q_expect x;
    memset(&x, 0, sizeof x);
    x.index = c->hx ? xi : NULL;
    x.partition = c->hp ? xp : NULL;
    x.region_start = c->xs;
    x.region_end = c->xe;
    x.issue_partition = c->hc ? issue_partition : NULL;
    x.ctx = (void *)c;
    x.catalogue = c->ca ? cat : NULL;
    x.corrections = c->co ? cor : NULL;
    return three ? cik_q_qualify3(&e, own, &ids, c->hw ? &w : NULL, &x, c->src, integrity)
                 : cik_q_qualify2(&e, own, &ids, c->hw ? &w : NULL, &x, c->src);
}

static q_verdict run(const qcase *c) {
    return run_with(c, false, 0);
}

static char sep = ' ';
static int at_start = 1;

static void N(unsigned long v) {
    if (at_start)
        printf("%lu", v);
    else
        printf("%c%lu", sep, v);
    at_start = 0;
}

static void row_body(const qcase *c) {
    q_verdict v = run(c);
    N(c->sup);
    N(c->n);
    for (unsigned k = 0; k < c->n; k++)
        N(c->keys[k]);
    N(c->time);
    N(c->pre);
    N(c->so);
    N(c->dv);
    N(c->gp);
    N(c->ir);
    N(c->it);
    N(c->ip);
    N(c->own);
    N(c->hw);
    if (c->hw) {
        N(c->v);
        N(c->wr);
        N(c->wt);
        N(c->wp);
        N(c->wi);
        N(c->wx);
        N(c->da);
        N(c->oe);
        N(c->orf);
        N(c->pt);
        N(c->rs);
        N(c->re);
        N(c->nt);
        for (unsigned k = 0; k < c->nt; k++) {
            N(c->tk[k]);
            N(c->tev[k]);
            N(c->tis[k]);
            N(c->tpt[k]);
            N(c->tref[k]);
        }
    }
    N(c->hx);
    N(c->xi);
    N(c->hp);
    N(c->xp);
    N(c->xs);
    N(c->xe);
    N(c->hc);
    N(c->np);
    for (unsigned k = 0; k < c->np; k++) {
        N(c->pi[k]);
        N(c->pp[k]);
    }
    N(c->ca);
    N(c->co);
    N(c->src);
    N(v.level);
    N(v.reasons);
    N(v.all);
}

static void row(const qcase *c) {
    at_start = 1;
    row_body(c);
}

/* A policy-3 row: the integrity preconditions and the C's policy-3 verdict, then the
 * policy-2 row (QualifyDefs.check3). */
static void row3(const qcase *c, uint32_t integrity) {
    q_verdict v = run_with(c, true, integrity);
    at_start = 1;
    N(integrity);
    N(v.level);
    N(v.reasons);
    N(v.all);
    row_body(c);
}

/* A record qualified for application: two targets confirmed by the index in their issues'
 * expected partitions, the own key confirmed, every binding matching, nothing pending. */
static qcase base(void) {
    qcase c;
    memset(&c, 0, sizeof c);
    c.sup = 1;
    c.n = 2;
    c.keys[0] = 1;
    c.keys[1] = 2;
    c.time = 1;
    c.ir = 11;
    c.it = 12;
    c.ip = 0;
    c.own = 7;
    c.hw = 1;
    c.v = 2;
    c.wr = 11;
    c.wt = 12;
    c.wp = 0;
    c.wi = 7;
    c.wx = 3;
    c.da = 1;
    c.oe = 1;
    c.orf = 9;
    c.pt = 4;
    c.rs = 10;
    c.re = 20;
    c.nt = 2;
    for (unsigned k = 0; k < 2; k++) {
        c.tk[k] = k + 1;
        c.tev[k] = 1;
        c.tis[k] = k + 1;
        c.tpt[k] = 5 + k;
        c.tref[k] = 8;
    }
    c.hx = 1;
    c.xi = 3;
    c.hp = 1;
    c.xp = 4;
    c.xs = 10;
    c.xe = 20;
    c.hc = 1;
    c.np = 2;
    c.pi[0] = 1;
    c.pp[0] = 5;
    c.pi[1] = 2;
    c.pp[1] = 6;
    return c;
}

static int first = 1;

static void trow(const qcase *c) {
    printf("%s\n  [", first ? "" : ",");
    first = 0;
    row(c);
    putchar(']');
}

/* ---- policy 3 ------------------------------------------------------------------------------ */

static const uint32_t INTEGRITY_BITS[7] = {
    Q_PRE_INSTRUCTION, Q_PRE_PAYLOAD_JOIN,   Q_PRE_SEMANTICS,     Q_PRE_INV_MISSING,
    Q_PRE_INV_SURPLUS, Q_PRE_INV_UNRESOLVED, Q_PRE_PAYLOAD_REPAIR};

/* the policy-2 situations policy 3 starts from: qualified, structural (a target known by its
 * designation only), identity (an incomplete group), refused */
static qcase situation(unsigned k) {
    qcase c = base();
    if (k == 1)
        c.tev[0] = 4;
    else if (k == 2)
        c.gp = 1;
    else if (k == 3)
        c.sup = 0;
    return c;
}

static void trow3(const qcase *c, uint32_t integrity) {
    printf("%s\n  [", first ? "" : ",");
    first = 0;
    row3(c, integrity);
    putchar(']');
}

/* an input verdict for atomicity, by level: what policy 3 gives at each */
static q_verdict verdict_of(unsigned level) {
    q_verdict v = {Q_REFUSED, 0, Q_PRE_TIME};
    if (level == 1)
        v = (q_verdict){Q_STRUCTURAL, Q_NO_WITNESS, Q_NO_WITNESS | Q_PRE_TIME};
    else if (level == 2)
        v = (q_verdict){Q_IDENTITY, Q_PRE_PAYLOAD_JOIN, Q_PRE_PAYLOAD_JOIN};
    else if (level == 3)
        v = (q_verdict){Q_APPLICATION, 0, 0};
    return v;
}

/* [n, inst[n], (level, reasons, all)[n] in, (level, reasons, all)[n] out] */
static void atomic_row(unsigned n, const uint32_t *inst, const q_verdict *in) {
    q_verdict v[16];
    memcpy(v, in, n * sizeof *v);
    cik_q_atomic(v, inst, n);
    N(n);
    for (unsigned i = 0; i < n; i++)
        N(inst[i]);
    for (unsigned i = 0; i < n; i++) {
        N(in[i].level);
        N(in[i].reasons);
        N(in[i].all);
    }
    for (unsigned i = 0; i < n; i++) {
        N(v[i].level);
        N(v[i].reasons);
        N(v[i].all);
    }
}

/* [n, inst[n], dep[n] (UINT32_MAX: none), (level, reasons, all)[n] in, the same out]: the
 * dependency pass after atomicity */
static void dep_row(unsigned n, const uint32_t *inst, const uint32_t *dep, const q_verdict *in) {
    q_verdict v[16];
    memcpy(v, in, n * sizeof *v);
    cik_q_dependent(v, inst, dep, n);
    N(n);
    for (unsigned i = 0; i < n; i++)
        N(inst[i]);
    for (unsigned i = 0; i < n; i++)
        N(dep[i]);
    for (unsigned i = 0; i < n; i++) {
        N(in[i].level);
        N(in[i].reasons);
        N(in[i].all);
    }
    for (unsigned i = 0; i < n; i++) {
        N(v[i].level);
        N(v[i].reasons);
        N(v[i].all);
    }
}

/* [has dep, n, inst[n], dep[n] (when it has), (level, reasons, all)[n] in, the same out]:
 * both passes to their fixpoint */
static void close_row(unsigned n, const uint32_t *inst, const uint32_t *dep, const q_verdict *in) {
    q_verdict v[16];
    memcpy(v, in, n * sizeof *v);
    cik_q_close(v, inst, dep, n);
    N(dep != NULL);
    N(n);
    for (unsigned i = 0; i < n; i++)
        N(inst[i]);
    for (unsigned i = 0; dep && i < n; i++)
        N(dep[i]);
    for (unsigned i = 0; i < n; i++) {
        N(in[i].level);
        N(in[i].reasons);
        N(in[i].all);
    }
    for (unsigned i = 0; i < n; i++) {
        N(v[i].level);
        N(v[i].reasons);
        N(v[i].all);
    }
}

/* the record-3 identity's inputs: the policy-1 record digest, the first record's carrier, the
 * lexicon's digest (0: none), the four fields' class, overflow and joins (left, right, reason,
 * by), the repair map's digest (0: none) and the four fields' insertions (at most three each:
 * view offset, class, safe) with the provenance's overflow flag */
typedef struct {
    unsigned r, cb, ce, d;
    unsigned cls[4], ovf[4], n[4];
    unsigned jl[4][4], jr[4][4], jre[4][4], jb[4][4];
    unsigned rd;
    unsigned pn[4], po[4];
    unsigned pat[4][3], pcl[4][3], psf[4][3];
} icase;

static void ids_run(const icase *c, uint8_t out[32]) {
    static am_edit e;
    memset(&e, 0, sizeof e);
    e.carrier_span.begin = c->cb;
    e.carrier_span.end = c->ce;
    am_edits ed;
    memset(&ed, 0, sizeof ed);
    ed.e = &e;
    ed.n = ed.cap = 1;
    uint32_t inst = 0;
    static q_payloads p;
    memset(&p, 0, sizeof p);
    for (unsigned k = 0; k < 4; k++) {
        pl_payload *f = &p.field[k];
        f->cls = (uint8_t)c->cls[k];
        f->overflow = c->ovf[k] != 0;
        f->n = c->n[k];
        for (unsigned m = 0; m < c->n[k]; m++) {
            f->j[m].left = c->jl[k][m];
            f->j[m].right = c->jr[k][m];
            f->j[m].reason = (uint8_t)c->jre[k][m];
            f->j[m].by = (uint8_t)c->jb[k][m];
            f->lexicon |= c->jb[k][m] == PL_BY_LEXICON; /* as cik_pl_read sets it */
        }
    }
    for (unsigned k = 0; k < 4; k++) {
        pl_provenance *v = &p.prov[k];
        v->n = c->pn[k];
        v->overflow = c->po[k] != 0;
        for (unsigned m = 0; m < c->pn[k]; m++) {
            v->i[m].at = c->pat[k][m];
            v->i[m].cls = (uint8_t)c->pcl[k][m];
            v->i[m].safe = (uint8_t)c->psf[k][m];
            v->unsafe |= !c->psf[k][m];
        }
    }
    dig(c->rd, p.repair_digest);
    static pl_lexicon lx;
    memset(&lx, 0, sizeof lx);
    dig(c->d, lx.digest);
    q_ids ids;
    memset(&ids, 0, sizeof ids);
    dig(c->r, ids.record);
    cik_q_ids3(&ed, 0, &inst, &p, c->d ? &lx : NULL, &ids);
    memcpy(out, ids.record, 32);
}

static void ids_enc(const icase *c) {
    N(c->r);
    N(c->cb);
    N(c->ce);
    N(c->d);
    for (unsigned k = 0; k < 4; k++) {
        N(c->cls[k]);
        N(c->ovf[k]);
        N(c->n[k]);
        for (unsigned m = 0; m < c->n[k]; m++) {
            N(c->jl[k][m]);
            N(c->jr[k][m]);
            N(c->jre[k][m]);
            N(c->jb[k][m]);
        }
    }
    N(c->rd);
    for (unsigned k = 0; k < 4; k++) {
        N(c->pn[k]);
        N(c->po[k]);
        for (unsigned m = 0; m < c->pn[k]; m++) {
            N(c->pat[k][m]);
            N(c->pcl[k][m]);
            N(c->psf[k][m]);
        }
    }
}

/* [equal digests, a, b] */
static void ids_row(const icase *a, const icase *b) {
    uint8_t da[32], db[32];
    ids_run(a, da);
    ids_run(b, db);
    N(memcmp(da, db, 32) == 0);
    ids_enc(a);
    ids_enc(b);
}

/* a record whose new text has a join the lexicon decided, and an old text with a join the
 * characters decided */
static icase ids_base(int lexicon, int repaired) {
    icase c;
    memset(&c, 0, sizeof c);
    c.rd = 9;
    if (repaired) { /* the new text rests on a glued pair split, and a mark separated outside */
        c.pn[1] = 2;
        c.pat[1][0] = 24;
        c.pcl[1][0] = PL_INS_WORD;
        c.pat[1][1] = 33;
        c.pcl[1][1] = PL_INS_OUTSIDE;
        c.psf[1][1] = 1;
    }
    c.r = 11;
    c.cb = 10;
    c.ce = 50;
    c.d = 7;
    c.cls[0] = PL_VERIFIED_NORMALISATION;
    c.n[0] = 1;
    c.jl[0][0] = 5;
    c.jr[0][0] = 6;
    c.jre[0][0] = PL_KEEP_HYPHEN;
    c.cls[1] = PL_VERIFIED_NORMALISATION;
    c.n[1] = 2;
    c.jl[1][0] = 20;
    c.jr[1][0] = 21;
    c.jre[1][0] = lexicon ? PL_DROP_HYPHEN : PL_NONE;
    c.jb[1][0] = lexicon ? PL_BY_LEXICON : PL_BY_CHARACTERS;
    c.jl[1][1] = 30;
    c.jr[1][1] = 31;
    c.jre[1][1] = PL_NONE;
    return c;
}

static int at_row_start(void) {
    printf("%s\n  [", first ? "" : ",");
    first = 0;
    at_start = 1;
    return 0;
}

static void policy3_tables(void) {
    /* every integrity precondition set, in each policy-2 situation; stray bits outside them */
    printf("def rows3 : List (List Nat) := [");
    first = 1;
    for (unsigned k = 0; k < 4; k++) {
        qcase c = situation(k);
        for (unsigned set = 0; set < 128; set++) {
            uint32_t integ = 0;
            for (unsigned b = 0; b < 7; b++)
                if (set >> b & 1)
                    integ |= INTEGRITY_BITS[b];
            trow3(&c, integ);
        }
        trow3(&c, 1u);
        trow3(&c, 1u << 22);
        trow3(&c, (1u << 30) | Q_PRE_SEMANTICS);
    }
    printf("\n]\n\n");
    /* every grouping of up to two records (any instruction index below n), and of three
     * records every partition and two indexes naming another record, at every level */
    printf("def atomicRows : List (List Nat) := [");
    first = 1;
    static const uint32_t THREE[7][3] = {{0, 0, 0}, {0, 0, 2}, {0, 1, 0}, {0, 1, 1},
                                         {0, 1, 2}, {2, 2, 0}, {1, 1, 1}};
    for (unsigned n = 0; n <= 3; n++) {
        unsigned ninst = n == 3 ? 7 : 1, nlev = 1;
        for (unsigned i = 0; i < n; i++) {
            if (n < 3)
                ninst *= n;
            nlev *= 4;
        }
        for (unsigned a = 0; a < ninst; a++)
            for (unsigned l = 0; l < nlev; l++) {
                uint32_t inst[3];
                q_verdict in[3];
                unsigned x = a, y = l;
                for (unsigned i = 0; i < n; i++) {
                    inst[i] = n == 3 ? THREE[a][i] : x % n;
                    x /= n;
                    in[i] = verdict_of(y % 4);
                    y /= 4;
                }
                at_row_start();
                atomic_row(n, inst, in);
                putchar(']');
            }
    }
    printf("\n]\n\n");
    /* the dependency pass: up to two records at every level (structural, identity,
     * application) and every dependency or none; three records at identity or application,
     * every dependency or none of the first two, the third without */
    printf("def depRows : List (List Nat) := [");
    first = 1;
    static const uint32_t DEPINST[2][3] = {{0, 1, 2}, {0, 0, 2}};
    for (unsigned n = 0; n <= 3; n++) {
        unsigned ninst = n == 3 ? 2 : 1, ndep = 1, nlev = 1, levels = n == 3 ? 2 : 3;
        for (unsigned i = 0; i < n; i++) {
            ndep *= n == 3 && i == 2 ? 1 : n + 1;
            nlev *= levels;
        }
        for (unsigned a = 0; a < ninst; a++)
            for (unsigned d = 0; d < ndep; d++)
                for (unsigned l = 0; l < nlev; l++) {
                    uint32_t inst[3], dep[3];
                    q_verdict in[3];
                    unsigned x = d, y = l;
                    for (unsigned i = 0; i < n; i++) {
                        inst[i] = n == 3 ? DEPINST[a][i] : i;
                        dep[i] = x % (n + 1) == n || (n == 3 && i == 2) ? UINT32_MAX : x % (n + 1);
                        x /= n + 1;
                        in[i] = verdict_of(3 - levels + 1 + y % levels);
                        y /= levels;
                    }
                    at_row_start();
                    dep_row(n, inst, dep, in);
                    putchar(']');
                }
    }
    printf("\n]\n\n");
    /* closure: three records (two instruction patterns) at identity or application, every
     * dependency or none of the first two (the third without), and without dependencies; a
     * chain of four */
    printf("def closeRows : List (List Nat) := [");
    first = 1;
    for (unsigned a = 0; a < 2; a++)
        for (unsigned d = 0; d < 17; d++)
            for (unsigned l = 0; l < 8; l++) {
                uint32_t inst[3], dep[3];
                q_verdict in[3];
                unsigned x = d, y = l;
                for (unsigned i = 0; i < 3; i++) {
                    inst[i] = DEPINST[a][i];
                    dep[i] = x % 4 == 3 || i == 2 ? UINT32_MAX : x % 4;
                    x /= 4;
                    in[i] = verdict_of(2 + y % 2);
                    y /= 2;
                }
                at_row_start();
                close_row(3, inst, d == 16 ? NULL : dep, in);
                putchar(']');
            }
    {
        uint32_t inst[4] = {0, 1, 2, 3}, dep[4] = {1, 2, 3, UINT32_MAX};
        q_verdict in[4] = {verdict_of(3), verdict_of(3), verdict_of(3), verdict_of(1)};
        at_row_start();
        close_row(4, inst, dep, in);
        putchar(']');
    }
    printf("\n]\n\n");
    /* the instructions of up to four records: carriers from three spans */
    printf("def instRows : List (List Nat) := [");
    first = 1;
    static const uint64_t SPANS[3][2] = {{10, 50}, {60, 70}, {10, 51}};
    for (unsigned n = 0; n <= 4; n++) {
        unsigned count = 1;
        for (unsigned i = 0; i < n; i++)
            count *= 3;
        for (unsigned a = 0; a < count; a++) {
            static am_edit e[4];
            memset(e, 0, sizeof e);
            unsigned x = a;
            for (unsigned i = 0; i < n; i++) {
                e[i].carrier_span.begin = SPANS[x % 3][0];
                e[i].carrier_span.end = SPANS[x % 3][1];
                x /= 3;
            }
            am_edits ed;
            memset(&ed, 0, sizeof ed);
            ed.e = e;
            ed.n = ed.cap = n;
            uint32_t inst[4];
            cik_q_instructions(&ed, inst);
            at_row_start();
            N(n);
            for (unsigned i = 0; i < n; i++) {
                N(e[i].carrier_span.begin);
                N(e[i].carrier_span.end);
            }
            for (unsigned i = 0; i < n; i++)
                N(inst[i]);
            putchar(']');
        }
    }
    printf("\n]\n\n");
    /* the record-3 identity: pairs differing in one bound field, or in none */
    printf("def idsRows : List (List Nat) := [");
    first = 1;
    for (int kind = 3; kind >= 0; kind--) {
        icase a = ids_base(kind & 1, kind >> 1);
        for (unsigned v = 0; v < 28; v++) {
            icase b = a;
            switch (v) {
            case 0:
                break;
            case 1:
                b.r = 12;
                break;
            case 2:
                b.cb = 11;
                break;
            case 3:
                b.ce = 51;
                break;
            case 4:
                b.d = 8; /* a new lexicon */
                break;
            case 5:
                b.d = 0; /* none */
                break;
            case 6:
                b.jl[1][0] = 19;
                break;
            case 7:
                b.jr[1][0] = 22;
                break;
            case 8:
                b.jre[1][0] = PL_UNDECIDED;
                break;
            case 9:
                b.jb[1][0] ^= 1;
                break;
            case 10:
                b.jl[0][0] = 4;
                break;
            case 11:
                b.jre[0][0] = PL_SUSPENDED;
                break;
            case 12:
                b.cls[1] = PL_AMBIGUOUS_PAYLOAD;
                break;
            case 13:
                b.ovf[2] = 1;
                break;
            case 14:
                b.n[1] = 1; /* a join removed */
                break;
            case 15:
                b.n[3] = 1; /* a join added */
                b.jl[3][0] = 40;
                b.jr[3][0] = 41;
                b.jre[3][0] = PL_SUSPENDED;
                break;
            case 16: /* the same join in another field */
                b.n[0] = 0;
                b.n[2] = 1;
                b.jl[2][0] = 5;
                b.jr[2][0] = 6;
                b.jre[2][0] = PL_KEEP_HYPHEN;
                break;
            case 17:
                b.jb[1][1] = 1; /* a second join now by the lexicon */
                break;
            case 18:
                b.d = 8;
                b.r = 12;
                break;
            case 19:
                b.jre[1][1] = PL_KEEP_HYPHEN;
                break;
            case 20:
                b.cls[0] = PL_EXACT_SOURCE;
                break;
            case 22:
                b.rd = 10; /* a new repair map */
                break;
            case 23:
                b.rd = 0; /* none */
                break;
            case 24: /* an insertion moved, or its class or safety changed */
                b.pat[1][0] = 25;
                break;
            case 25:
                b.psf[1][0] ^= 1;
                break;
            case 26:
                b.po[2] = 1;
                break;
            case 27: /* an insertion added to the old text */
                b.pn[0] = 1;
                b.pat[0][0] = 3;
                b.pcl[0][0] = PL_INS_BOUNDARY;
                break;
            default:
                b.jl[1][1] = 29;
                break;
            }
            at_row_start();
            ids_row(&a, &b);
            putchar(']');
        }
    }
    printf("\n]\n\n");
    /* the payload preconditions, the lexicon and repair dependence: the four fields' classes
     * with every unsafe-repair pattern, and every lexicon and insertion pattern */
    printf("def payloadRows : List (List Nat) := [");
    first = 1;
    for (unsigned a = 0; a < 81 * 4 + 16 * 16; a++) {
        q_payloads p;
        memset(&p, 0, sizeof p);
        unsigned x = a;
        for (unsigned k = 0; k < 4; k++) {
            if (a < 81 * 4) {
                p.field[k].cls = (uint8_t)(x % 3);
                p.field[k].lexicon = ((x % 3) + k) & 1;
                x /= 3;
                p.prov[k].unsafe = (((a / 81) * 5) >> k) & 1; /* none, 0101, 1010, all */
                p.prov[k].n = p.prov[k].unsafe ? 1 + k : (k & 1);
            } else {
                p.field[k].lexicon = ((a - 81 * 4) >> k) & 1;
                p.prov[k].n = ((a - 81 * 4) >> (4 + k)) & 1;
            }
        }
        at_row_start();
        for (unsigned k = 0; k < 4; k++)
            N(p.field[k].cls);
        for (unsigned k = 0; k < 4; k++)
            N(p.field[k].lexicon);
        for (unsigned k = 0; k < 4; k++)
            N(p.prov[k].unsafe);
        for (unsigned k = 0; k < 4; k++)
            N(p.prov[k].n);
        N(cik_q_payload_pre(&p));
        N(cik_q_payload_lexicon(&p));
        N(cik_q_payload_repaired(&p));
        putchar(']');
    }
    printf("\n]\n\n");
}

static void table(void) {
    sep = ',';
    printf("-- Generated by formal/qualify/driver.c from src/qualify/qualify.c. Do not edit.\n"
           "import QualifyDefs\nset_option maxHeartbeats 0\nnamespace CikQualify\n\n"
           "def rows : List (List Nat) := [");
    qcase c = base();
    trow(&c);
    /* the first target's evidence: every kind, with and without a reference, its issue
     * none, its own or another's, its partition expected or not, catalogue and corrections
     * trusted or not */
    for (unsigned ev = 0; ev <= 8; ev++)
        for (unsigned ref = 0; ref < 2; ref++)
            for (unsigned is = 0; is < 3; is++)
                for (unsigned pt = 0; pt < 2; pt++)
                    for (unsigned tr = 0; tr < 4; tr++) {
                        c = base();
                        c.tev[0] = ev;
                        c.tref[0] = ref ? 8 : 0;
                        c.tis[0] = is == 0 ? 0 : is == 1 ? 1 : 9;
                        c.tpt[0] = pt ? 5 : 6;
                        c.ca = tr & 1;
                        c.co = tr >> 1;
                        trow(&c);
                    }
    /* each binding of the witness, one at a time */
    for (unsigned f = 0; f < 16; f++) {
        c = base();
        switch (f) {
        case 0:
            c.hw = 0;
            break;
        case 1:
            c.v = 1;
            break;
        case 2:
            c.v = 3;
            break;
        case 3:
            c.wr = 99;
            break;
        case 4:
            c.wt = 99;
            break;
        case 5:
            c.wp = 1;
            break;
        case 6:
            c.wi = 8;
            break;
        case 7:
            c.wx = 99;
            break;
        case 8:
            c.da = 0;
            break;
        case 9:
            c.orf = 0;
            break;
        case 10:
            c.pt = 99;
            break;
        case 11:
            c.rs = 11;
            break;
        case 12:
            c.re = 21;
            break;
        case 13:
            c.nt = 1;
            break;
        case 14:
            c.tk[1] = 5;
            break;
        default:
            c.v = 0;
            break;
        }
        trow(&c);
    }
    for (unsigned oe = 0; oe <= 8; oe++) {
        c = base();
        c.oe = oe;
        trow(&c);
    }
    /* what the consumer trusts */
    for (unsigned f = 0; f < 6; f++) {
        c = base();
        switch (f) {
        case 0:
            c.hx = 0;
            break;
        case 1:
            c.hp = 0;
            break;
        case 2:
            c.xs = 0;
            break;
        case 3:
            c.hc = 0;
            break;
        case 4:
            c.np = 1;
            break;
        default:
            c.pp[1] = 7;
            break;
        }
        trow(&c);
    }
    /* the record: support, time, preconditions, target counts */
    for (unsigned f = 0; f < 18; f++) {
        c = base();
        if (f == 0)
            c.sup = 0;
        else if (f <= 6)
            c.time = f - 1 == 1 ? 6 : f - 1; /* 0, 6, 2, 3, 4, 5 */
        else if (f == 7)
            c.pre = 1;
        else if (f == 8)
            c.so = 1;
        else if (f == 9)
            c.dv = 1;
        else if (f == 10)
            c.gp = 1;
        else if (f == 11) {
            c.n = c.nt = 0;
        } else if (f == 12) {
            c.n = c.nt = 1;
        } else if (f == 13) { /* eight targets, every one confirmed */
            c.n = c.nt = 8;
            for (unsigned k = 0; k < 8; k++) {
                c.keys[k] = c.tk[k] = 1;
                c.tev[k] = 1;
                c.tis[k] = 1;
                c.tpt[k] = 5;
                c.tref[k] = 8;
            }
        } else if (f == 14) {
            c.sup = 0;
            c.tev[0] = 4;
            c.gp = 1;
        } else if (f == 15) {
            c.tev[1] = 4;
            c.time = 3;
        } else if (f == 16) {
            c.tev[0] = 2;
            c.ca = 1;
            c.dv = 1;
        } else {
            c.tev[0] = 3;
            c.co = 1;
        }
        trow(&c);
    }
    /* each source condition */
    for (unsigned s = 0; s < 6; s++) {
        c = base();
        c.src = 1u << s;
        trow(&c);
    }
    printf("\n]\n\n");
    policy3_tables();
    printf("end CikQualify\n");
}

static unsigned long long rng = 88172645463325252ull;

static unsigned rnd(unsigned n) {
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return (unsigned)(rng % n);
}

static unsigned pick(unsigned good, unsigned n) {
    return rnd(4) ? good : rnd(n);
}

static void random_cases(unsigned count) {
    for (unsigned i = 0; i < count; i++) {
        qcase c = base();
        c.sup = rnd(10) != 0;
        c.n = rnd(10) < 8 ? 1 + rnd(3) : rnd(9);
        for (unsigned k = 0; k < c.n; k++)
            c.keys[k] = 1 + rnd(3);
        c.time = pick(1, 7);
        c.pre = rnd(10) == 0;
        c.so = rnd(10) == 0;
        c.dv = rnd(10) == 0;
        c.gp = rnd(10) == 0;
        c.hw = rnd(20) != 0;
        c.v = pick(2, 4);
        c.wr = pick(11, 13);
        c.wt = pick(12, 14);
        c.wp = pick(0, 2);
        c.wi = pick(7, 9);
        c.wx = pick(3, 5);
        c.da = rnd(10) != 0;
        c.oe = pick(1, 9);
        c.orf = pick(9, 10);
        c.pt = pick(4, 6);
        c.rs = pick(10, 12);
        c.re = pick(20, 22);
        c.nt = rnd(10) ? c.n : rnd(9);
        c.np = rnd(4);
        for (unsigned k = 0; k < c.np; k++) {
            c.pi[k] = rnd(4);
            c.pp[k] = 4 + rnd(4);
        }
        for (unsigned k = 0; k < c.nt; k++) {
            c.tk[k] = k < c.n && rnd(8) ? c.keys[k] : 1 + rnd(3);
            c.tev[k] = rnd(3) ? 1 + rnd(3) : rnd(9);
            c.tis[k] = rnd(4);
            c.tpt[k] = 4 + rnd(4);
            c.tref[k] = rnd(8) ? 8 : 0;
        }
        c.hx = rnd(10) != 0;
        c.hp = rnd(10) != 0;
        c.xs = pick(10, 12);
        c.xe = pick(20, 22);
        c.hc = rnd(10) != 0;
        c.ca = rnd(2);
        c.co = rnd(2);
        c.src = rnd(4) ? 0 : rnd(64);
        row(&c);
        putchar('\n');
    }
    /* policy 3: a random policy-2 case under random integrity bits */
    for (unsigned i = 0; i < count; i++) {
        qcase c = situation(rnd(4));
        c.n = rnd(4) ? c.n : rnd(3);
        c.nt = rnd(4) ? c.n : rnd(3);
        c.src = rnd(6) ? 0 : 1u << rnd(6);
        c.time = rnd(5) ? c.time : rnd(7);
        uint32_t integ = 0;
        for (unsigned b = 0; b < 7; b++)
            if (rnd(4) == 0)
                integ |= INTEGRITY_BITS[b];
        if (rnd(20) == 0)
            integ |= 1u << rnd(32);
        printf("7 ");
        sep = ' ';
        row3(&c, integ);
        putchar('\n');
    }
    /* atomicity: up to eight records, instructions in order of their first record (as
     * cik_q_instructions gives) or any index below n */
    for (unsigned i = 0; i < count; i++) {
        unsigned n = 1 + rnd(8);
        uint32_t inst[8];
        q_verdict in[8];
        bool any = rnd(3) == 0;
        for (unsigned k = 0; k < n; k++) {
            if (any)
                inst[k] = rnd(n);
            else {
                unsigned j = rnd(k + 1);
                inst[k] = inst[j < k ? j : k];
                if (j == k)
                    inst[k] = k;
            }
            in[k] = verdict_of(rnd(4) ? 3 : rnd(4));
        }
        printf("8 ");
        at_start = 1;
        atomic_row(n, inst, in);
        putchar('\n');
    }
    /* the dependency pass: up to eight records, after atomicity */
    for (unsigned i = 0; i < count; i++) {
        unsigned n = 1 + rnd(8);
        uint32_t inst[8], dep[8];
        q_verdict in[8];
        for (unsigned k = 0; k < n; k++) {
            unsigned j = rnd(k + 1);
            inst[k] = j < k ? inst[j] : k;
            dep[k] = rnd(3) ? UINT32_MAX : rnd(n + 1) == n ? n + rnd(3) : rnd(n);
            in[k] = verdict_of(rnd(3) ? 3 : rnd(4));
        }
        cik_q_atomic(in, inst, n);
        printf("10 ");
        at_start = 1;
        dep_row(n, inst, dep, in);
        putchar('\n');
    }
    /* closure: up to eight records, any verdicts, dependencies or none */
    for (unsigned i = 0; i < count; i++) {
        unsigned n = 1 + rnd(8);
        uint32_t inst[8], dep[8];
        q_verdict in[8];
        for (unsigned k = 0; k < n; k++) {
            unsigned j = rnd(k + 1);
            inst[k] = j < k ? inst[j] : k;
            dep[k] = rnd(2) ? UINT32_MAX : rnd(n + 1) == n ? n + rnd(3) : rnd(n);
            in[k] = verdict_of(rnd(3) ? 3 : rnd(4));
        }
        printf("11 ");
        at_start = 1;
        close_row(n, inst, rnd(8) ? dep : NULL, in);
        putchar('\n');
    }
    /* the record-3 identity: random pairs, mostly one field apart */
    for (unsigned i = 0; i < count / 5; i++) {
        icase a = ids_base(rnd(2), rnd(2));
        for (unsigned k = 0; k < 4; k++)
            if (rnd(3) == 0) {
                a.n[k] = rnd(5);
                a.cls[k] = rnd(3);
                for (unsigned m = 0; m < a.n[k]; m++) {
                    a.jl[k][m] = 10 * m + rnd(3);
                    a.jr[k][m] = 10 * m + 3 + rnd(3);
                    a.jre[k][m] = 2 + rnd(5);
                    a.jb[k][m] = rnd(3) == 0;
                }
            }
        icase b = a;
        unsigned what = rnd(9);
        unsigned k = rnd(4);
        if (what == 0)
            b.d = rnd(3);
        else if (what == 1)
            b.r = 11 + rnd(2);
        else if (what == 2 && b.n[k])
            b.jl[k][rnd(b.n[k])] += rnd(2);
        else if (what == 3 && b.n[k])
            b.jb[k][rnd(b.n[k])] = rnd(2);
        else if (what == 4 && b.n[k])
            b.jre[k][rnd(b.n[k])] = 2 + rnd(5);
        else if (what == 5)
            b.ovf[k] = rnd(2);
        else if (what == 6)
            b.cb += rnd(2);
        else if (what == 7)
            b.n[k] = b.n[k] ? b.n[k] - 1 : 0;
        if (rnd(3) == 0) /* the repair evidence */
            b.rd = rnd(3);
        if (rnd(4) == 0) {
            b.pn[k] = rnd(4);
            for (unsigned m = 0; m < b.pn[k]; m++) {
                b.pat[k][m] = 5 * m + rnd(4);
                b.pcl[k][m] = 1 + rnd(6);
                b.psf[k][m] = rnd(2);
            }
        }
        printf("9 ");
        at_start = 1;
        ids_row(&a, &b);
        putchar('\n');
    }
}

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "random"))
        random_cases((unsigned)atoi(argv[2]));
    else
        table();
    return 0;
}
