/* Exports qualification policy 2 (cik_q_qualify2, src/qualify/qualify.c) for
 * formal/qualify/Qualify.lean.
 *
 *   driver           QualifyData.lean: the real C over a bounded domain, as Lean rows;
 *                    QualifyDefs.lean's `qualify2` must give the C's verdict on every row
 *                    (`decide`)
 *   driver random N  N random cases as number lines, for QualifyRun.lean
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

#include "../../src/qualify/qualify.h"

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

static q_verdict run(const qcase *c) {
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
    return cik_q_qualify2(&e, own, &ids, c->hw ? &w : NULL, &x, c->src);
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

static void row(const qcase *c) {
    q_verdict v = run(c);
    at_start = 1;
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
    printf("\n]\n\nend CikQualify\n");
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
}

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "random"))
        random_cases((unsigned)atoi(argv[2]));
    else
        table();
    return 0;
}
