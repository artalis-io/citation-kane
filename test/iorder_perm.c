/*
 * Exhaustive ordering qualification of the reconstruction engine (A3 Phase 2.3, perm;
 * docs/a3/mt-p23-perm.md). A development harness, not part of libcik.
 *
 *   iorder-perm --base BASE.json --events EVENTS.jsonl --date YYYY-MM-DD [--list]
 *       [--kmin K] [--kmax K] [--instance I] [--shard S/N] [--mode input|sem|both]
 *       [--variants array,file,combined] [--stride N]
 *
 * It loads the base and the events as amend-apply does (the driver's own loaders: this file
 * includes test/amend_apply.c), replays the run up to the date once, and keeps the state the
 * engine holds just before every instruction of at least K operations (the canonical run: each
 * block's groups in the order step_block applies them). The replay is checked against
 * cik_ap_run: its final state must equal the engine's, field for field.
 *
 * For each such instruction (one group of one date and phase, k operations) it then runs, from
 * that state and through the engine's own code (src/apply/apply.c is included, not copied):
 *
 *   input  every permutation of the k operations as the instruction's input (all k!), each
 *          through step_group, the engine's instruction step (canonical order, simultaneous
 *          substitutions, the iorder enumeration), in up to three variants (run_variant): the
 *          array step_group receives in that order (ids as in the run); the event file listing
 *          the operations in that order (the ids, which are file line indices, permuted among
 *          them; step_group receives them in the schedule's key order); both at once. A result
 *          is relabelled to the original ids, then compared with the run's own
 *          (the input order of the run) on every node (lifecycle, determination, existence,
 *          wording, text, closing text, title, blockers, since, history, notes, changes) and on
 *          the state (sticky scopes, unresolved commencements, applied events). Three levels:
 *            raw   the states byte for byte;
 *            cls   event ids of content-identical operations (iop_cmp 0) mapped to the
 *                  smallest id of their class (the input order alone decides which of them
 *                  is "first");
 *            norm  cls, and the provenance this instruction added (each node's changes, the
 *                  applied events) listed in the canonical order of the original events
 *                  (iop_cmp, then the class id), stable.
 *          The gate is norm; raw and cls are reported. The run's own result is also checked
 *          for the provenance the model's fixA gives (prov_check: when the instruction applies,
 *          the applied events it adds are its own events, in canonical order).
 *   sem    every order of the instruction's items (the operations, a simultaneous substitution
 *          as one item) through apply_group, the engine's one-order application. The merge of
 *          all orders is folded per node (node_dis against the canonical order's result) and
 *          compared with step_group's result: a unit keeps its determined value, lifecycle and
 *          wording exactly when every order agrees, it carries the instruction's
 *          instruction_order blocker exactly when some order differs, and its values are the
 *          canonical order's (iorder_consensus, checked exhaustively instead of through the
 *          interaction components). The items are rebuilt here as step_group builds them (a copy
 *          of its item code); that copy is checked: iorder_step over the rebuilt items must
 *          reproduce step_group's result exactly ("items_check"). A unit determined where the
 *          merge is not is "unsound"; any other disagreement "inexact" (expected only when the
 *          engine refused the instruction AP_R_ORDER, its bound: fail closed).
 *
 *   canon  (--mode canon) every permutation of the input array through the canonical order and
 *          the items alone (run_canon), for an instruction too costly to execute k! times.
 *
 * --stride N evaluates every N-th input permutation only (a sample, reported as such).
 * --shard S/N evaluates the S-th of N contiguous ranges of the permutations (lexicographic,
 * rank 0 the identity); the sem fold is then partial and printed for merging
 * (tools/iorder_perm.py). --list prints the instructions without evaluating; --census also
 * prints every event (scheduled by the date, inert, its instruction's size, the other
 * replacements of its target in its instruction, applied by the date).
 *
 * Output: one JSON line per instruction (and one "replay" line first) on stdout.
 *
 * Uses the library's internal sources; not installed. Not thread-safe by design: one process
 * per shard. Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#define main amend_apply_main
int amend_apply_main(int argc, char **argv);
#include "amend_apply.c"
#undef main

#include <time.h>

#include "../src/apply/apply.c"

#define PERM_KMAX 12u

/* ---- the schedule (as cik_ap_run builds it) --------------------------------------------- */

/* A copy of cik_ap_run's schedule construction (the key order, then one group per
 * instruction, date and phase). The replay's final state is compared with cik_ap_run's, so a
 * drift of this copy is found. */
static bool build_sched(const cik_alloc *a, const ap_event *ev, size_t n, uint32_t date,
                        ap_sched *sc) {
    sc->ev = cik_calloc(a, n + 1, sizeof *sc->ev);
    sc->gstart = cik_calloc(a, n + 1, sizeof *sc->gstart);
    sc->n = sc->ng = 0;
    if (!sc->ev || !sc->gstart)
        return false;
    for (size_t i = 0; i < n; i++)
        if (!ev[i].inert && ev_date(&ev[i]) <= date) {
            size_t q = sc->n++;
            while (q > 0 && key_cmp(sc->ev[q - 1], &ev[i]) > 0) {
                sc->ev[q] = sc->ev[q - 1];
                q--;
            }
            sc->ev[q] = &ev[i];
        }
    for (size_t i = 0; i < sc->n; i++) {
        size_t w = i + 1;
        while (w < sc->n && same_ins(sc->ev[w], sc->ev[i]))
            w++;
        for (size_t j = w; j < sc->n; j++)
            if (same_ins(sc->ev[j], sc->ev[i])) {
                const ap_event *x = sc->ev[j];
                for (size_t q = j; q > w; q--)
                    sc->ev[q] = sc->ev[q - 1];
                sc->ev[w++] = x;
            }
        i = w - 1;
    }
    for (size_t i = 0; i < sc->n; i++)
        if (i == 0 || !same_ins(sc->ev[i], sc->ev[i - 1]))
            sc->gstart[sc->ng++] = i;
    sc->gstart[sc->ng] = sc->n;
    return true;
}

/* ---- instructions ------------------------------------------------------------------------ */

typedef struct {
    size_t g;               /* the group in the schedule */
    uint32_t d;             /* its date */
    size_t k;               /* its operations */
    const ap_event **e;     /* in the run's input order */
    ap_state pre;           /* the state just before it in the canonical run */
    size_t block_groups;    /* the groups of its block */
    uint32_t id[PERM_KMAX]; /* the events' ids */
    uint32_t cls[PERM_KMAX];
    uint32_t rank[PERM_KMAX]; /* canonical rank of the class */
} inst_t;

static void inst_norm(inst_t *x) {
    for (size_t i = 0; i < x->k; i++) {
        x->id[i] = x->e[i]->id;
        x->cls[i] = x->e[i]->id;
        for (size_t j = 0; j < x->k; j++)
            if (iop_cmp(x->e[i], x->e[j]) == 0 && x->e[j]->id < x->cls[i])
                x->cls[i] = x->e[j]->id;
    }
    for (size_t i = 0; i < x->k; i++) {
        uint32_t r = 0;
        for (size_t j = 0; j < x->k; j++) {
            int c = iop_cmp(x->e[j], x->e[i]);
            if (x->cls[j] != x->cls[i] && (c < 0 || (c == 0 && x->cls[j] < x->cls[i])))
                r++;
        }
        x->rank[i] = r; /* the same for every member of a class */
    }
}

static uint32_t map_id(const inst_t *x, uint32_t id, int level) {
    if (level == 0)
        return id;
    for (size_t i = 0; i < x->k; i++)
        if (x->id[i] == id)
            return x->cls[i];
    return id;
}

static uint32_t rank_of(const inst_t *x, uint32_t id) {
    for (size_t i = 0; i < x->k; i++)
        if (x->id[i] == id || x->cls[i] == id)
            return x->rank[i];
    return UINT32_MAX;
}

/* ---- state comparison -------------------------------------------------------------------- */

static void why_set(char *why, size_t cap, const ap_state *st, size_t u, const char *field) {
    char a[256];
    if (u == SIZE_MAX)
        snprintf(why, cap, "state: %s", field);
    else {
        if (!cik_ap_addr_format(&st->node[u].addr, a, sizeof a))
            snprintf(a, sizeof a, "?");
        snprintf(why, cap, "%s%s: %s", a, st->node[u].addr.n ? "" : "(act)", field);
    }
}

static bool blk_eq(const inst_t *x, const ap_blk *p, uint32_t np, const ap_blk *q, uint32_t nq,
                   int level) {
    if (np != nq)
        return false;
    for (uint32_t i = 0; i < np; i++) {
        if (p[i].kind != q[i].kind || p[i].code != q[i].code || p[i].n != q[i].n)
            return false;
        bool evid = p[i].kind != AP_B_OWNER;
        uint32_t a = evid ? map_id(x, p[i].ev, level) : p[i].ev;
        uint32_t b = evid ? map_id(x, q[i].ev, level) : q[i].ev;
        if (a != b)
            return false;
    }
    return true;
}

static bool chg_eq1(const inst_t *x, const ap_chg *p, const ap_chg *q, int level) {
    return map_id(x, p->ev, level) == map_id(x, q->ev, level) && p->date == q->date &&
           p->op == q->op && p->life_from == q->life_from && p->life_to == q->life_to &&
           p->text == q->text && p->title == q->title && p->layout == q->layout;
}

/* The changes from `from` on, mapped and (level 2) stably sorted by canonical rank. */
static void chg_tail(const inst_t *x, const ap_chg *c, uint32_t n, uint32_t from, int level,
                     ap_chg *out) {
    uint32_t m = 0;
    for (uint32_t i = from; i < n; i++) {
        ap_chg v = c[i];
        v.ev = map_id(x, v.ev, level);
        uint32_t q = m++;
        if (level >= 2)
            while (q > 0 && rank_of(x, out[q - 1].ev) > rank_of(x, v.ev)) {
                out[q] = out[q - 1];
                q--;
            }
        out[q] = v;
    }
}

static bool chg_eq(const inst_t *x, const ap_node *p, const ap_node *q, uint32_t pre, int level) {
    if (p->nchg != q->nchg)
        return false;
    if (pre > p->nchg)
        pre = p->nchg;
    for (uint32_t i = 0; i < pre; i++)
        if (!chg_eq1(x, &p->chg[i], &q->chg[i], level))
            return false;
    uint32_t m = p->nchg - pre;
    if (m == 0)
        return true;
    ap_chg *a = malloc(m * sizeof *a), *b = malloc(m * sizeof *b);
    if (!a || !b)
        die("%s", "out of memory");
    chg_tail(x, p->chg, p->nchg, pre, level, a);
    chg_tail(x, q->chg, q->nchg, pre, level, b);
    bool eq = true;
    for (uint32_t i = 0; i < m && eq; i++)
        eq = chg_eq1(x, &a[i], &b[i], 0);
    free(a);
    free(b);
    return eq;
}

/* 0 when s and t agree at the level (0 raw, 1 cls, 2 norm), else 1 with the first difference
 * in why. pre is the state before the instruction (the provenance it added starts there). */
static int state_cmp(const inst_t *x, const ap_state *pre, const ap_state *s, const ap_state *t,
                     int level, char *why, size_t cap) {
    if (s->n != t->n || s->nbase != t->nbase) {
        why_set(why, cap, s, SIZE_MAX, "universe");
        return 1;
    }
    for (size_t u = 0; u < s->n; u++) {
        const ap_node *p = &s->node[u], *q = &t->node[u];
        const char *f = NULL;
        if (!cik_ap_addr_eq(&p->addr, &q->addr) || p->doc != q->doc ||
            memcmp(p->cont, q->cont, sizeof p->cont) || p->made != q->made)
            f = "address";
        else if (p->life != q->life)
            f = "lifecycle";
        else if (p->det != q->det)
            f = "determined";
        else if (p->ex != q->ex)
            f = "existence_determined";
        else if (p->wd != q->wd)
            f = "wording_determined";
        else if (!buf_eq(&p->text, &q->text))
            f = "text";
        else if (!buf_eq(&p->close, &q->close))
            f = "closing text";
        else if (p->has_title != q->has_title || !buf_eq(&p->title, &q->title))
            f = "title";
        else if (!blk_eq(x, p->blk, p->nblk, q->blk, q->nblk, level))
            f = "blockers";
        else if (p->since != q->since)
            f = "since";
        else if (p->nhist != q->nhist)
            f = "history";
        else if (p->nnote != q->nnote)
            f = "notes";
        else if (!chg_eq(x, p, q, u < pre->n ? pre->node[u].nchg : 0, level))
            f = "changes (provenance)";
        for (uint32_t h = 0; !f && h < p->nhist; h++)
            if (p->hist[h].from != q->hist[h].from || p->hist[h].to != q->hist[h].to ||
                map_id(x, p->hist[h].by, level) != map_id(x, q->hist[h].by, level) ||
                !blk_eq(x, p->hist[h].blk, p->hist[h].nblk, q->hist[h].blk, q->hist[h].nblk, level))
                f = "history";
        for (uint32_t h = 0; !f && h < p->nnote; h++)
            if (map_id(x, p->note[h], level) != map_id(x, q->note[h], level))
                f = "notes";
        if (f) {
            why_set(why, cap, s, u, f);
            return 1;
        }
    }
    if (s->nsticky != t->nsticky) {
        why_set(why, cap, s, SIZE_MAX, "sticky scopes");
        return 1;
    }
    for (size_t k = 0; k < s->nsticky; k++)
        if (!cik_ap_addr_eq(&s->sticky[k], &t->sticky[k])) {
            why_set(why, cap, s, SIZE_MAX, "sticky scopes");
            return 1;
        }
    if (s->nfsticky != t->nfsticky) {
        why_set(why, cap, s, SIZE_MAX, "unresolved commencements");
        return 1;
    }
    for (size_t k = 0; k < s->nfsticky; k++) {
        bool eq = cik_ap_addr_eq(&s->fsticky[k].t, &t->fsticky[k].t) &&
                  s->fsticky[k].nex == t->fsticky[k].nex;
        for (uint32_t i = 0; eq && i < s->fsticky[k].nex; i++)
            eq = cik_ap_addr_eq(&s->fsticky[k].ex[i], &t->fsticky[k].ex[i]);
        if (!eq) {
            why_set(why, cap, s, SIZE_MAX, "unresolved commencements");
            return 1;
        }
    }
    if (s->napplied != t->napplied) {
        why_set(why, cap, s, SIZE_MAX, "applied events");
        return 1;
    }
    size_t p0 = pre->napplied < s->napplied ? pre->napplied : s->napplied;
    for (size_t k = 0; k < p0; k++)
        if (s->applied[k] != t->applied[k]) {
            why_set(why, cap, s, SIZE_MAX, "applied events");
            return 1;
        }
    size_t m = s->napplied - p0;
    if (m) {
        uint32_t *a = malloc(m * sizeof *a), *b = malloc(m * sizeof *b);
        if (!a || !b)
            die("%s", "out of memory");
        for (int side = 0; side < 2; side++) {
            const ap_state *z = side ? t : s;
            uint32_t *o = side ? b : a;
            for (size_t k = 0; k < m; k++) {
                uint32_t v = map_id(x, z->applied[p0 + k], level);
                size_t q = k;
                if (level >= 2)
                    while (q > 0 && rank_of(x, o[q - 1]) > rank_of(x, v)) {
                        o[q] = o[q - 1];
                        q--;
                    }
                o[q] = v;
            }
        }
        bool eq = !memcmp(a, b, m * sizeof *a);
        free(a);
        free(b);
        if (!eq) {
            why_set(why, cap, s, SIZE_MAX, "applied events");
            return 1;
        }
    }
    return 0;
}

/* ---- the items (a copy of step_group's item code; checked by items_check) --------------- */

typedef struct {
    const ap_event **c, **it, **mem;
    ap_event *syn;
    size_t ni, ns;
    bool unc;
} items_t;

static void items_build(const ap_event *const *g, size_t ng, items_t *x) {
    x->c = xmalloc(ng * sizeof *x->c);
    x->it = xmalloc(ng * sizeof *x->it);
    x->mem = xmalloc(ng * sizeof *x->mem);
    x->syn = xmalloc(ng * sizeof *x->syn);
    bool *used = xmalloc(ng * sizeof *used);
    for (size_t i = 0; i < ng; i++) {
        used[i] = false;
        size_t q = i;
        while (q > 0 && iop_cmp(x->c[q - 1], g[i]) > 0) {
            x->c[q] = x->c[q - 1];
            q--;
        }
        x->c[q] = g[i];
    }
    x->unc = false;
    for (size_t k = 0; k < ng; k++)
        x->unc |= uncertain_event(x->c[k]);
    size_t ni = 0, nm = 0, ns = 0;
    for (size_t i = 0; !x->unc && i < ng; i++) {
        bool peer = false;
        for (size_t k = 0; k < ng && !peer; k++)
            peer = k != i && sim_peer(x->c[i], x->c[k]);
        if (!peer)
            x->it[ni++] = x->c[i];
    }
    for (size_t i = 0; !x->unc && i < ng; i++) {
        if (used[i] || !sim_rep(x->c[i]))
            continue;
        size_t m0 = nm;
        for (size_t k = i; k < ng; k++)
            if (!used[k] && (k == i || sim_peer(x->c[i], x->c[k]))) {
                used[k] = true;
                size_t q = nm++;
                while (q > m0 && x->mem[q - 1]->id > x->c[k]->id) {
                    x->mem[q] = x->mem[q - 1];
                    q--;
                }
                x->mem[q] = x->c[k];
            }
        if (nm - m0 < 2) {
            nm = m0;
            continue;
        }
        size_t f0 = m0; /* step_group's name: the first member in canonical order (prov) */
        for (size_t k = m0 + 1; k < nm; k++) {
            int cf = iop_cmp(x->mem[k], x->mem[f0]);
            if (cf < 0 || (cf == 0 && x->mem[k]->id < x->mem[f0]->id))
                f0 = k;
        }
        ap_event *s = &x->syn[ns++];
        *s = *x->mem[f0];
        s->op = AP_OP_SIM;
        s->sim = x->mem + m0;
        s->nsim = (uint32_t)(nm - m0);
        s->certain = true;
        s->old = (ap_buf){NULL, 0};
        s->new_ = (ap_buf){NULL, 0};
        s->all = false;
        s->sentence = 0;
        s->has_ctx_open = s->has_ctx_close = false;
        s->ctx_open = s->ctx_close = (ap_buf){NULL, 0};
        s->scope = x->mem[m0]->scope;
        for (size_t k = m0; k < nm; k++) {
            if (x->mem[k]->scope == AP_SCOPE_WHOLE)
                s->scope = AP_SCOPE_WHOLE;
            else if (x->mem[k]->scope == AP_SCOPE_TITLE && s->scope != AP_SCOPE_WHOLE)
                s->scope = AP_SCOPE_TITLE;
            if (pos_cmp(x->mem[k], s) < 0)
                memcpy(s->pos, x->mem[k]->pos, sizeof s->pos);
        }
        x->it[ni++] = s;
    }
    if (!x->unc && ns)
        for (size_t i = 1; i < ni; i++) {
            const ap_event *v = x->it[i];
            size_t q = i;
            while (q > 0 && iop_cmp(x->it[q - 1], v) > 0) {
                x->it[q] = x->it[q - 1];
                q--;
            }
            x->it[q] = v;
        }
    if (x->unc || !ns) {
        memcpy(x->it, x->c, ng * sizeof *x->it);
        ni = ng;
    }
    x->ni = ni;
    x->ns = ns;
    free(used);
}

static void items_free(items_t *x) {
    free(x->c);
    free(x->it);
    free(x->mem);
    free(x->syn);
}

/* ---- permutations ------------------------------------------------------------------------ */

static uint64_t fact(size_t k) {
    uint64_t f = 1;
    for (size_t i = 2; i <= k; i++)
        f *= i;
    return f;
}

/* The permutation of rank r (lexicographic) of 0..k-1. */
static void unrank(uint64_t r, size_t k, uint8_t *p) {
    uint8_t pool[PERM_KMAX];
    for (size_t i = 0; i < k; i++)
        pool[i] = (uint8_t)i;
    size_t left = k;
    for (size_t i = 0; i < k; i++) {
        uint64_t f = fact(k - 1 - i);
        size_t q = (size_t)(r / f);
        r %= f;
        p[i] = pool[q];
        for (size_t j = q; j + 1 < left; j++)
            pool[j] = pool[j + 1];
        left--;
    }
}

static void perm_str(const uint8_t *p, size_t k, const uint32_t *id, char *buf, size_t cap) {
    size_t at = 0;
    buf[0] = '\0';
    for (size_t i = 0; i < k && at + 16 < cap; i++)
        at += (size_t)snprintf(buf + at, cap - at, "%s%u", i ? "," : "", (unsigned)id[p[i]]);
}

static double cpu_now(void) {
    return (double)clock() / CLOCKS_PER_SEC;
}

/* ---- the input-order check --------------------------------------------------------------- */

/* The input variants of one permutation p of the instruction's events (x->e[p[i]] is the i-th):
 *   array     the events passed to step_group in the order p, their ids as in the run;
 *   file      the event file listing them in the order p in their own lines: the i-th gets the
 *             i-th smallest of their ids, and step_group receives them in the schedule's key
 *             order (key_cmp: position, then id), as cik_ap_run would;
 *   combined  both at once: ids as in `file`, passed in the order p.
 * Ids are the event file's line indices: the canonical order never reads them, but substitution
 * members, blockers, changes and the applied list carry them. A result is relabelled to the
 * original ids before it is compared. */
enum { V_ARRAY = 1, V_FILE = 2, V_COMBINED = 4 };

static void relabel_id(uint32_t *v, const uint32_t *from, const uint32_t *to, size_t k) {
    for (size_t i = 0; i < k; i++)
        if (*v == from[i]) {
            *v = to[i];
            return;
        }
}

static void relabel(ap_state *s, const uint32_t *from, const uint32_t *to, size_t k) {
    for (size_t u = 0; u < s->n; u++) {
        ap_node *q = &s->node[u];
        for (uint32_t b = 0; b < q->nblk; b++)
            if (q->blk[b].kind != AP_B_OWNER)
                relabel_id(&q->blk[b].ev, from, to, k);
        for (uint32_t h = 0; h < q->nhist; h++) {
            relabel_id(&q->hist[h].by, from, to, k);
            for (uint32_t b = 0; b < q->hist[h].nblk; b++)
                if (q->hist[h].blk[b].kind != AP_B_OWNER)
                    relabel_id(&q->hist[h].blk[b].ev, from, to, k);
        }
        for (uint32_t h = 0; h < q->nnote; h++)
            relabel_id(&q->note[h], from, to, k);
        for (uint32_t h = 0; h < q->nchg; h++)
            relabel_id(&q->chg[h].ev, from, to, k);
    }
    for (size_t i = 0; i < s->napplied; i++)
        relabel_id(&s->applied[i], from, to, k);
}

typedef struct {
    uint64_t evaluated, diff[3];
    char first[3][512], firstp[3][256];
} vstat;

static void run_variant(const inst_t *x, const ap_state *ref, const uint8_t *p, int v, vstat *vs) {
    const ap_event *g[PERM_KMAX];
    ap_event cp[PERM_KMAX];
    uint32_t sid[PERM_KMAX], from[PERM_KMAX], to[PERM_KMAX];
    size_t k = x->k;
    if (v == V_ARRAY)
        for (size_t i = 0; i < k; i++)
            g[i] = x->e[p[i]];
    else {
        for (size_t i = 0; i < k; i++) { /* the instruction's ids, ascending */
            size_t q = i;
            while (q > 0 && sid[q - 1] > x->id[i]) {
                sid[q] = sid[q - 1];
                q--;
            }
            sid[q] = x->id[i];
        }
        for (size_t i = 0; i < k; i++) {
            cp[i] = *x->e[p[i]];
            cp[i].id = sid[i];
            from[i] = sid[i];
            to[i] = x->e[p[i]]->id;
        }
        for (size_t i = 0; i < k; i++) {
            if (v == V_COMBINED) {
                g[i] = &cp[i];
                continue;
            }
            size_t q = i; /* the schedule's key order, stable */
            while (q > 0 && key_cmp(g[q - 1], &cp[i]) > 0) {
                g[q] = g[q - 1];
                q--;
            }
            g[q] = &cp[i];
        }
    }
    ap_state s;
    if (cik_ap_state_clone(&x->pre, &s) != CIK_OK)
        die("%s", cik_last_error());
    if (!step_group(&s, g, k, x->d))
        die("%s", "step_group failed (memory)");
    if (v != V_ARRAY)
        relabel(&s, from, to, k);
    vs->evaluated++;
    for (int level = 0; level < 3; level++) {
        char why[512];
        if (state_cmp(x, &x->pre, &s, ref, level, why, sizeof why) && !vs->diff[level]++) {
            snprintf(vs->first[level], sizeof vs->first[level], "%s", why);
            perm_str(p, k, x->id, vs->firstp[level], sizeof vs->firstp[level]);
        }
    }
    cik_ap_state_free(&s);
}

static uint64_t g_stride = 1; /* --stride: every g_stride-th rank of the input permutations */

static void run_input(const inst_t *x, const ap_state *ref, uint64_t lo, uint64_t hi, int vars,
                      FILE *o) {
    uint8_t p[PERM_KMAX];
    static const char *const vn[3] = {"array", "file", "combined"};
    vstat vs[3];
    memset(vs, 0, sizeof vs);
    double t0 = cpu_now();
    if (lo < hi)
        unrank(lo, x->k, p);
    for (uint64_t r = lo; r < hi; r += g_stride) {
        if (g_stride > 1)
            unrank(r, x->k, p);
        for (int v = 0; v < 3; v++)
            if (vars & (1 << v))
                run_variant(x, ref, p, 1 << v, &vs[v]);
        if (g_stride == 1 && r + 1 < hi && !next_perm(p, x->k))
            break;
    }
    fprintf(o, ",\"input\":{\"from\":%llu,\"to\":%llu,\"stride\":%llu,\"cpu_s\":%.3f",
            (unsigned long long)lo, (unsigned long long)hi, (unsigned long long)g_stride,
            cpu_now() - t0);
    static const char *const lv[3] = {"raw", "cls", "norm"};
    for (int v = 0; v < 3; v++) {
        if (!(vars & (1 << v)))
            continue;
        fprintf(o, ",\"%s\":{\"evaluated\":%llu,\"raw\":%llu,\"cls\":%llu,\"norm\":%llu", vn[v],
                (unsigned long long)vs[v].evaluated, (unsigned long long)vs[v].diff[0],
                (unsigned long long)vs[v].diff[1], (unsigned long long)vs[v].diff[2]);
        for (int level = 0; level < 3; level++)
            if (vs[v].diff[level]) {
                fprintf(o, ",\"first_%s\":{\"order\":\"%s\",\"what\":", lv[level],
                        vs[v].firstp[level]);
                out_str(o, vs[v].first[level], strlen(vs[v].first[level]));
                fputc('}', o);
            }
        fputc('}', o);
    }
    fputc('}', o);
}

/* The run's own result keeps the provenance the model's fixA gives: when the instruction
 * applies, the applied events it adds are exactly its own events, in the canonical order
 * (iop_cmp; content-identical ones in their input order). */
static bool prov_check(const inst_t *x, const ap_state *ref, char *why, size_t cap) {
    size_t m = ref->napplied - x->pre.napplied;
    if (ref->napplied < x->pre.napplied) {
        snprintf(why, cap, "applied events lost");
        return false;
    }
    if (m == 0)
        return true;
    if (m != x->k) {
        snprintf(why, cap, "%zu applied events for %zu operations", m, x->k);
        return false;
    }
    for (size_t i = 0; i < m; i++) {
        uint32_t v = ref->applied[x->pre.napplied + i];
        size_t j = 0;
        while (j < x->k && x->id[j] != v)
            j++;
        if (j == x->k) {
            snprintf(why, cap, "applied event %u is not the instruction's", (unsigned)v);
            return false;
        }
        if (i > 0) {
            uint32_t w = ref->applied[x->pre.napplied + i - 1];
            size_t h = 0;
            while (h < x->k && x->id[h] != w)
                h++;
            if (iop_cmp(x->e[h], x->e[j]) > 0) {
                snprintf(why, cap, "applied events not in canonical order");
                return false;
            }
        }
    }
    return true;
}

/* ---- the semantic check ------------------------------------------------------------------ */

static bool has_iorder(const inst_t *x, const ap_node *u) {
    for (uint32_t b = 0; b < u->nblk; b++)
        if (u->blk[b].kind == AP_B_IORDER)
            for (size_t i = 0; i < x->k; i++)
                if (u->blk[b].ev == x->id[i])
                    return true;
    return false;
}

static void run_sem(const inst_t *x, const ap_state *ref, uint64_t lo, uint64_t hi, bool whole,
                    FILE *o) {
    double t0 = cpu_now();
    items_t it;
    items_build(x->e, x->k, &it);
    /* the copy of the item code reproduces step_group exactly */
    size_t *comp = xmalloc(it.ni * sizeof *comp), *csz = xmalloc(it.ni * sizeof *csz);
    for (size_t i = 0; i < it.ni; i++)
        comp[i] = csz[i] = 0;
    ap_state chk;
    if (cik_ap_state_clone(&x->pre, &chk) != CIK_OK)
        die("%s", cik_last_error());
    if (!iorder_step(&chk, it.it, it.ni, it.c, x->k, comp, csz, x->d))
        die("%s", "iorder_step failed (memory)");
    char why[512];
    int items_ok = !state_cmp(x, &x->pre, &chk, ref, 0, why, sizeof why);
    bool bound = false; /* refused AP_R_ORDER: not enumerated, fail closed */
    for (size_t u = 0; u < ref->n && !bound; u++)
        for (uint32_t b = 0; b < ref->node[u].nblk && !bound; b++)
            bound = ref->node[u].blk[b].kind == AP_B_REFUSED &&
                    ref->node[u].blk[b].code == AP_R_ORDER &&
                    map_id(x, ref->node[u].blk[b].ev, 1) == map_id(x, it.c[0]->id, 1);
    cik_ap_state_free(&chk);
    free(comp);
    free(csz);
    /* the canonical order's result, and every order of the items against it */
    ap_state cx;
    if (cik_ap_state_clone(&x->pre, &cx) != CIK_OK)
        die("%s", cik_last_error());
    if (!apply_group(&cx, it.it, it.ni, x->d))
        die("%s", "apply_group failed (memory)");
    size_t n = cx.n;
    unsigned *dis = calloc(n ? n : 1, sizeof *dis);
    if (!dis)
        die("%s", "out of memory");
    uint8_t p[PERM_KMAX];
    const ap_event *g[PERM_KMAX];
    uint64_t evaluated = 0, refused = 0;
    if (lo < hi)
        unrank(lo, it.ni, p);
    for (uint64_t r = lo; r < hi; r++) {
        for (size_t i = 0; i < it.ni; i++)
            g[i] = it.it[p[i]];
        ap_state s;
        if (cik_ap_state_clone(&x->pre, &s) != CIK_OK)
            die("%s", cik_last_error());
        if (!apply_group(&s, g, it.ni, x->d))
            die("%s", "apply_group failed (memory)");
        evaluated++;
        refused += s.napplied == x->pre.napplied;
        for (size_t u = 0; u < n && u < s.n; u++)
            if (!node_same(&s.node[u], &cx.node[u]))
                dis[u] |= node_dis(&s.node[u], &cx.node[u]);
        cik_ap_state_free(&s);
        if (r + 1 < hi && !next_perm(p, it.ni))
            break;
    }
    /* per node: the fold (partial when sharded) and the engine's result against the canonical
     * order's; nodes where either says something */
    fprintf(o,
            ",\"sem\":{\"items\":%zu,\"substitutions\":%zu,\"held\":%s,\"bound\":%s,"
            "\"items_check\":%s%s%s%s,"
            "\"from\":%llu,\"to\":%llu,\"evaluated\":%llu,\"refused_orders\":%llu,\"nodes\":[",
            it.ni, it.ns, it.unc ? "true" : "false", bound ? "true" : "false",
            items_ok ? "true" : "false", items_ok ? "" : ",\"items_why\":\"", items_ok ? "" : why,
            items_ok ? "" : "\"", (unsigned long long)lo, (unsigned long long)hi,
            (unsigned long long)evaluated, (unsigned long long)refused);
    bool firstn = true;
    uint64_t unsound = 0, inexact = 0;
    for (size_t u = 0; u < n; u++) {
        const ap_node *c = &cx.node[u], *r = &ref->node[u];
        bool io = has_iorder(x, r) && !has_iorder(x, &x->pre.node[u]);
        bool same = node_same(r, c);
        if (!dis[u] && !io && same)
            continue;
        char a[256];
        if (!cik_ap_addr_format(&c->addr, a, sizeof a))
            snprintf(a, sizeof a, "?");
        fprintf(o,
                "%s{\"i\":%zu,\"address\":\"%s\",\"dis\":%u,\"c\":[%d,%d,%d],\"r\":[%d,%d,%d],"
                "\"iorder\":%s,\"values_equal\":%s}",
                firstn ? "" : ",", u, a, dis[u], c->det, c->ex, c->wd, r->det, r->ex, r->wd,
                io ? "true" : "false", node_val_eq(r, c) ? "true" : "false");
        firstn = false;
        if (whole) { /* the whole fold: decide here */
            bool ed = c->det && !(dis[u] & AP_DIS_D), ee = c->ex && !(dis[u] & AP_DIS_X),
                 ew = c->wd && !(dis[u] & AP_DIS_W);
            bool sound = (!r->det || (ed && node_val_eq(r, c))) && (!r->ex || ee) && (!r->wd || ew);
            bool exact = r->det == ed && r->ex == ee && r->wd == ew && io == (dis[u] != 0) &&
                         node_val_eq(r, c);
            unsound += !sound;
            inexact += !exact;
        }
    }
    fprintf(o, "]");
    if (whole)
        fprintf(o, ",\"unsound\":%llu,\"inexact\":%llu", (unsigned long long)unsound,
                (unsigned long long)inexact);
    fprintf(o, ",\"cpu_s\":%.3f}", cpu_now() - t0);
    free(dis);
    cik_ap_state_free(&cx);
    items_free(&it);
}

/* ---- the canonical order alone -------------------------------------------------------------
 *
 * step_group reads its input only through the canonical order it sorts it into (c) and the items
 * built from c; every later step reads c and the items. For every permutation of the input
 * array, the items (the copy checked by items_check) must be the identity's: the same events in
 * the same order, each substitution with the same members. Microseconds per permutation, so it
 * covers every input of an instruction whose full execution is too costly to enumerate. */
static bool items_same(const items_t *a, const items_t *b, size_t k) {
    if (a->ni != b->ni || a->ns != b->ns || a->unc != b->unc)
        return false;
    for (size_t i = 0; i < k; i++)
        if (a->c[i] != b->c[i])
            return false;
    for (size_t i = 0; i < a->ni; i++) {
        const ap_event *x = a->it[i], *y = b->it[i];
        if (x->op != y->op)
            return false;
        if (x->op != AP_OP_SIM) {
            if (x != y)
                return false;
            continue;
        }
        if (x->nsim != y->nsim)
            return false;
        for (uint32_t m = 0; m < x->nsim; m++)
            if (x->sim[m] != y->sim[m])
                return false;
    }
    return true;
}

static void run_canon(const inst_t *x, uint64_t lo, uint64_t hi, FILE *o) {
    double t0 = cpu_now();
    items_t ref;
    items_build(x->e, x->k, &ref);
    uint8_t p[PERM_KMAX];
    const ap_event *g[PERM_KMAX];
    uint64_t evaluated = 0, diff = 0;
    char firstp[256] = "";
    if (lo < hi)
        unrank(lo, x->k, p);
    for (uint64_t r = lo; r < hi; r++) {
        for (size_t i = 0; i < x->k; i++)
            g[i] = x->e[p[i]];
        items_t it;
        items_build(g, x->k, &it);
        evaluated++;
        if (!items_same(&it, &ref, x->k) && !diff++)
            perm_str(p, x->k, x->id, firstp, sizeof firstp);
        items_free(&it);
        if (r + 1 < hi && !next_perm(p, x->k))
            break;
    }
    fprintf(o,
            ",\"canon\":{\"from\":%llu,\"to\":%llu,\"evaluated\":%llu,\"differences\":%llu,"
            "\"first\":\"%s\",\"cpu_s\":%.3f}",
            (unsigned long long)lo, (unsigned long long)hi, (unsigned long long)evaluated,
            (unsigned long long)diff, firstp, cpu_now() - t0);
    items_free(&ref);
}

/* ---- main -------------------------------------------------------------------------------- */

static const char *const op_names_short[] = {
    "REENACT", "INSERT", "REPLACE_TEXT", "REPEAL_TEXT", "REPLACE_TITLE",
    "REPEAL",  "ANNUL",  "COMMENCE",     "ANNUL_TEXT",  "UNKNOWN"};

int main(int argc, char **argv) {
    const char *base = NULL, *events = NULL, *mode = "both";
    uint32_t date = 0;
    size_t kmin = 2, kmax = 10, only = SIZE_MAX, shard = 0, nshard = 1;
    bool list = false, census = false;
    int vars = V_COMBINED;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--base") && i + 1 < argc)
            base = argv[++i];
        else if (!strcmp(argv[i], "--events") && i + 1 < argc)
            events = argv[++i];
        else if (!strcmp(argv[i], "--date") && i + 1 < argc)
            date = parse_date(argv[++i]);
        else if (!strcmp(argv[i], "--kmin") && i + 1 < argc)
            kmin = (size_t)strtoul(argv[++i], NULL, 10);
        else if (!strcmp(argv[i], "--kmax") && i + 1 < argc)
            kmax = (size_t)strtoul(argv[++i], NULL, 10);
        else if (!strcmp(argv[i], "--instance") && i + 1 < argc)
            only = (size_t)strtoul(argv[++i], NULL, 10);
        else if (!strcmp(argv[i], "--stride") && i + 1 < argc)
            g_stride = strtoull(argv[++i], NULL, 10) ? strtoull(argv[i], NULL, 10) : 1;
        else if (!strcmp(argv[i], "--mode") && i + 1 < argc)
            mode = argv[++i];
        else if (!strcmp(argv[i], "--variants") && i + 1 < argc) {
            const char *v = argv[++i];
            vars = (strstr(v, "array") ? V_ARRAY : 0) | (strstr(v, "file") ? V_FILE : 0) |
                   (strstr(v, "combined") ? V_COMBINED : 0);
            if (!vars)
                die("%s", "--variants array,file,combined");
        } else if (!strcmp(argv[i], "--census"))
            census = true;
        else if (!strcmp(argv[i], "--list"))
            list = true;
        else if (!strcmp(argv[i], "--shard") && i + 1 < argc) {
            const char *s = argv[++i], *sl = strchr(s, '/');
            if (!sl)
                die("%s", "--shard S/N");
            shard = (size_t)strtoul(s, NULL, 10);
            nshard = (size_t)strtoul(sl + 1, NULL, 10);
        } else {
            fprintf(stderr,
                    "usage: iorder-perm --base BASE.json --events EVENTS.jsonl --date "
                    "YYYY-MM-DD [--list] [--kmin K] [--kmax K] [--instance I] "
                    "[--shard S/N] [--mode input|sem|both|canon] [--variants array,file,combined] "
                    "[--stride N]\n");
            return 2;
        }
    }
    if (!base || !events || !date)
        die("%s", "--base, --events and --date are required");
    if (nshard == 0 || shard >= nshard || kmax > PERM_KMAX || kmin < 2)
        die("%s", "bad --shard, --kmin or --kmax");
    bool do_in = !strcmp(mode, "input") || !strcmp(mode, "both");
    bool do_sem = !strcmp(mode, "sem") || !strcmp(mode, "both");
    bool do_canon = !strcmp(mode, "canon");
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    ap_state st0;
    cik_ap_state_init(&a, &st0);
    load_base(base, &st0);
    size_t n;
    ev_meta *mt;
    ap_event *ev = load_events(&a, events, &n, &mt);
    if (cik_ap_prepare(&st0, ev, n) != CIK_OK)
        die("%s", cik_last_error());
    ap_sched sc;
    if (!build_sched(&a, ev, n, date, &sc))
        die("%s", "out of memory");
    /* the replay: every block through step_block; the instructions' states captured first */
    double t0 = cpu_now();
    ap_state st;
    if (cik_ap_state_clone(&st0, &st) != CIK_OK)
        die("%s", cik_last_error());
    inst_t *ins = xmalloc((sc.ng + 1) * sizeof *ins);
    size_t nins = 0, over = 0;
    size_t *ord = xmalloc((sc.ng + 1) * sizeof *ord);
    bool *used = xmalloc((sc.ng + 1) * sizeof *used);
    for (size_t b = 0; b < sc.ng;) {
        const ap_event *f = sc.ev[sc.gstart[b]];
        size_t e = b + 1;
        while (e < sc.ng && ev_date(sc.ev[sc.gstart[e]]) == ev_date(f) &&
               ev_phase(sc.ev[sc.gstart[e]]) == ev_phase(f))
            e++;
        size_t ng = e - b;
        bool any = false;
        for (size_t g = b; g < e; g++) {
            size_t k = sc.gstart[g + 1] - sc.gstart[g];
            any |= k >= kmin;
            over += k > kmax;
        }
        if (any) {
            /* the canonical order of the block's groups, as step_block applies them */
            if (ng == 1)
                ord[0] = b;
            else {
                ord_topo(&sc, b, ng, ord, used);
                if (!ord_resp(&sc, ord, ng))
                    for (size_t i = 0; i < ng; i++)
                        ord[i] = b + i;
            }
            ap_state tmp;
            if (cik_ap_state_clone(&st, &tmp) != CIK_OK)
                die("%s", cik_last_error());
            for (size_t q = 0; q < ng; q++) {
                size_t g = ord[q], k = sc.gstart[g + 1] - sc.gstart[g];
                if (k >= kmin) {
                    inst_t *x = &ins[nins++];
                    x->g = g;
                    x->d = ev_date(f);
                    x->k = k;
                    x->e = sc.ev + sc.gstart[g];
                    x->block_groups = ng;
                    memset(&x->pre, 0, sizeof x->pre);
                    if ((only == SIZE_MAX || only == nins - 1) && !list &&
                        cik_ap_state_clone(&tmp, &x->pre) != CIK_OK)
                        die("%s", cik_last_error());
                    if (k <= PERM_KMAX)
                        inst_norm(x);
                }
                if (!step_group(&tmp, sc.ev + sc.gstart[g], k, ev_date(f)))
                    die("%s", "step_group failed (memory)");
            }
            cik_ap_state_free(&tmp);
        }
        if (!step_block(&st, &sc, b, e))
            die("%s", "step_block failed (memory)");
        b = e;
    }
    /* the replay against the engine's own run */
    ap_state run;
    if (cik_ap_state_clone(&st0, &run) != CIK_OK || cik_ap_run(&run, ev, n, date) != CIK_OK)
        die("%s", cik_last_error());
    inst_t none = {0};
    char why[512] = "";
    int replay_bad = state_cmp(&none, &st0, &st, &run, 0, why, sizeof why);
    printf("{\"replay\":%s,\"why\":", replay_bad ? "false" : "true");
    out_str(stdout, why, strlen(why));
    printf(",\"events\":%zu,\"scheduled\":%zu,\"groups\":%zu,\"instructions\":%zu,"
           "\"above_kmax\":%zu,\"nodes\":%zu,\"cpu_s\":%.3f}\n",
           n, sc.n, sc.ng, nins, over, st.n, cpu_now() - t0);
    fflush(stdout);
    cik_ap_state_free(&run);
    if (replay_bad)
        return 1;
    if (census) /* every event: scheduled by the date, inert, its instruction's size, applied */
        for (size_t i = 0; i < n; i++) {
            const ap_event *y = &ev[i];
            size_t k = 0, peers = 0;
            bool sched = false, applied = false;
            for (size_t g = 0; g < sc.ng; g++)
                for (size_t j = sc.gstart[g]; j < sc.gstart[g + 1]; j++)
                    if (sc.ev[j] == y) {
                        sched = true;
                        k = sc.gstart[g + 1] - sc.gstart[g];
                        for (size_t q = sc.gstart[g]; q < sc.gstart[g + 1]; q++)
                            peers += sc.ev[q] != y && sim_peer(sc.ev[q], y);
                    }
            for (size_t j = 0; j < st.napplied; j++)
                applied |= st.applied[j] == y->id;
            printf("{\"event\":%zu,\"id\":", i);
            out_str(stdout, mt[i].id, strlen(mt[i].id));
            printf(",\"op\":\"%s\",\"inert\":%s,\"certain\":%s,\"scheduled\":%s,\"k\":%zu,"
                   "\"sim_peers\":%zu,\"applied\":%s}\n",
                   y->op < AP_OP_KINDS ? op_names_short[y->op] : "?", y->inert ? "true" : "false",
                   y->certain && y->eff ? "true" : "false", sched ? "true" : "false", k, peers,
                   applied ? "true" : "false");
        }
    for (size_t i = 0; i < nins; i++) {
        inst_t *x = &ins[i];
        if (only != SIZE_MAX && only != i)
            continue;
        char ds[16];
        date_str(x->d, ds);
        printf("{\"instance\":%zu,\"instruction\":", i);
        const char *key = interned[x->e[0]->group];
        const char *us = strchr(key, '\x1f');
        out_str(stdout, key, us ? (size_t)(us - key) : strlen(key));
        printf(",\"date\":\"%s\",\"phase\":%u,\"k\":%zu,\"block_groups\":%zu,\"events\":[", ds,
               (unsigned)ev_phase(x->e[0]), x->k, x->block_groups);
        for (size_t j = 0; j < x->k; j++) {
            const ap_event *y = x->e[j];
            char t[256] = "";
            if (y->nt)
                cik_ap_addr_format(&y->t[0].from, t, sizeof t);
            printf("%s{\"id\":", j ? "," : "");
            out_str(stdout, mt[y->id].id, strlen(mt[y->id].id));
            printf(",\"ix\":%u,\"op\":\"%s\",\"target\":", (unsigned)y->id,
                   y->op < AP_OP_KINDS ? op_names_short[y->op] : "?");
            out_str(stdout, t, strlen(t));
            printf(",\"targets\":%u,\"range\":%s,\"scope\":%u,\"certain\":%s,\"eff\":%u}",
                   (unsigned)y->nt, y->nt && y->t[0].range ? "true" : "false", (unsigned)y->scope,
                   y->certain ? "true" : "false", (unsigned)y->eff);
        }
        printf("]");
        size_t cls = 0;
        for (size_t j = 0; j < x->k && x->k <= PERM_KMAX; j++)
            cls += x->cls[j] == x->id[j];
        printf(",\"classes\":%zu", x->k <= PERM_KMAX ? cls : 0);
        if (list || x->k > kmax) {
            printf(",\"evaluated\":%s}\n", list ? "\"listed\"" : "\"above_kmax\"");
            continue;
        }
        double ti = cpu_now();
        ap_state ref;
        if (cik_ap_state_clone(&x->pre, &ref) != CIK_OK)
            die("%s", cik_last_error());
        if (!step_group(&ref, x->e, x->k, x->d))
            die("%s", "step_group failed (memory)");
        uint64_t tot = fact(x->k);
        uint64_t lo = tot / nshard * shard + (shard < tot % nshard ? shard : tot % nshard);
        uint64_t hi = lo + tot / nshard + (shard < tot % nshard ? 1 : 0);
        char pw[256] = "";
        bool pok = prov_check(x, &ref, pw, sizeof pw);
        printf(",\"permutations\":%llu,\"shard\":\"%zu/%zu\",\"provenance_check\":%s",
               (unsigned long long)tot, shard, nshard, pok ? "true" : "false");
        if (!pok) {
            printf(",\"provenance_why\":");
            out_str(stdout, pw, strlen(pw));
        }
        if (do_in)
            run_input(x, &ref, lo, hi, vars, stdout);
        if (do_canon)
            run_canon(x, lo, hi, stdout);
        if (do_sem) {
            items_t it;
            items_build(x->e, x->k, &it);
            uint64_t ts = fact(it.ni);
            items_free(&it);
            uint64_t sl = ts / nshard * shard + (shard < ts % nshard ? shard : ts % nshard);
            uint64_t sh = sl + ts / nshard + (shard < ts % nshard ? 1 : 0);
            run_sem(x, &ref, sl, sh, nshard == 1, stdout);
        }
        printf(",\"cpu_s\":%.3f}\n", cpu_now() - ti);
        fflush(stdout);
        cik_ap_state_free(&ref);
    }
    for (size_t i = 0; i < nins; i++)
        cik_ap_state_free(&ins[i].pre);
    free(ins);
    free(ord);
    free(used);
    cik_free(&a, sc.ev);
    cik_free(&a, sc.gstart);
    cik_ap_state_free(&st);
    for (size_t i = 0; i < n; i++) {
        cik_ap_event_free(&a, &ev[i]);
        free(mt[i].id);
        free(mt[i].blockers);
    }
    free(ev);
    free(mt);
    cik_ap_state_free(&st0);
    return 0;
}
