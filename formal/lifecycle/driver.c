/* Exports the reconstruction engine (src/apply/apply.c) for formal/lifecycle/Lifecycle.lean.
 *
 *   driver           LifecycleData.lean: the real C on small acts, as Lean rows (universe, base,
 *                    events, date, then the C's report); LifecycleDefs.lean's `check` runs the
 *                    model's `run` on each and must agree (`decide`)
 *   driver random N  N random cases as number lines, for LifecycleRun.lean
 *
 * The domain: the act (the empty address), sections 1-3 (kind 4), paragraphs (1)-(3) of
 * section 1 (kind 5); texts are tokens 1-9, written to the C as the bytes 'A'-'I'; dates are
 * day numbers 1-9 of January 2020. Every case starts from an awaiting act commenced on day 1
 * (event 0) unless the random generator drops it. The universe is the C's after
 * cik_ap_prepare, printed with the case, so both sides run on the same one. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../src/apply/apply.h"

/* ---- the Lean-side description ----------------------------------------------------------- */

typedef struct {
    unsigned n, lv[4], lb[4];
} L_addr;

typedef struct {
    L_addr rel;
    unsigned nt, t[4];
    int has_title;
    unsigned ntl, tl[4];
} L_pe;

typedef struct {
    unsigned id, instr, op, lbl, npe;
    L_pe pe[3];
    int has_anchor;
    L_addr anchor;
    unsigned nold, old[3], nnew, nw[3];
    int all;
    L_addr target;
    int pre, has_eff;
    unsigned eff, prom, inst, pos;
    int certain;
} L_ev;

typedef struct {
    L_addr a;
    unsigned life, nt, t[4];
    int has_title;
    unsigned ntl, tl[4];
} L_unit;

static L_addr A0(void) {
    L_addr a = {0, {0}, {0}};
    return a;
}

static L_addr A1(unsigned s) {
    L_addr a = {1, {AP_K_SECTION}, {s}};
    return a;
}

static L_addr A2(unsigned s, unsigned p) {
    L_addr a = {2, {AP_K_SECTION, AP_K_PARAGRAPH}, {s, p}};
    return a;
}

static void label_str(unsigned kind, unsigned lb, char *out) {
    if (kind == AP_K_POINT || kind == AP_K_SUBPOINT)
        snprintf(out, AP_LABEL_MAX, "%c", 'a' + lb - 1);
    else
        snprintf(out, AP_LABEL_MAX, "%u", lb);
}

static unsigned label_num(unsigned kind, const char *s) {
    if (kind == AP_K_POINT || kind == AP_K_SUBPOINT)
        return (unsigned)(s[0] - 'a' + 1);
    return (unsigned)atoi(s);
}

static ap_addr to_c(const L_addr *a) {
    ap_addr x;
    memset(&x, 0, sizeof x);
    x.n = (uint8_t)a->n;
    for (unsigned k = 0; k < a->n; k++) {
        x.s[k].kind = (uint8_t)a->lv[k];
        label_str(a->lv[k], a->lb[k], x.s[k].label);
    }
    return x;
}

static void toks(const unsigned *t, unsigned n, char *out) {
    for (unsigned k = 0; k < n; k++)
        out[k] = (char)('A' + t[k] - 1);
    out[n] = '\0';
}

static uint32_t cdate(unsigned d) {
    return 20200100u + d;
}

/* ---- the events -------------------------------------------------------------------------- */

#define NT 25

static void set_list(unsigned *dst, unsigned *n, const unsigned *src, unsigned k) {
    *n = k;
    memcpy(dst, src, k * sizeof *src);
}

/* A template: operation, target, payload. */
static void tmpl(unsigned k, L_ev *e) {
    static const unsigned t2[] = {2}, t3[] = {3}, t7[] = {7}, t9[] = {9};
    e->op = 0;
    e->npe = 0;
    e->has_anchor = 0;
    e->nold = e->nnew = 0;
    e->all = 0;
    L_pe *p = e->pe;
    memset(p, 0, 3 * sizeof *p);
    switch (k) {
    case 0: /* (1): "B" → "G" */
    case 1: /* (1): "I" → "G": no occurrence */
        e->op = 2;
        e->target = A2(1, 1);
        set_list(e->old, &e->nold, k ? t9 : t2, 1);
        set_list(e->nw, &e->nnew, t7, 1);
        break;
    case 2:
        e->op = 3;
        e->target = A2(1, 1);
        set_list(e->old, &e->nold, t3, 1);
        break;
    case 3: /* 1. § re-enacted with (1) */
        e->op = 0;
        e->lbl = 1;
        e->target = A1(1);
        e->npe = 2;
        p[0].rel = A0();
        p[0].nt = 1;
        p[0].t[0] = 9;
        p[1].rel.n = 1;
        p[1].rel.lv[0] = AP_K_PARAGRAPH;
        p[1].rel.lb[0] = 1;
        p[1].nt = 1;
        p[1].t[0] = 8;
        break;
    case 4:
    case 5: /* (1) re-enacted; 5 with the label (2): refused */
        e->op = 0;
        e->lbl = k == 4 ? 1 : 2;
        e->target = A2(1, 1);
        e->npe = 1;
        p[0].rel = A0();
        p[0].nt = 1;
        p[0].t[0] = 8;
        break;
    case 6: /* (2) inserted */
        e->op = 1;
        e->lbl = 2;
        e->target = A2(1, 2);
        e->npe = 1;
        p[0].rel = A0();
        p[0].nt = 1;
        p[0].t[0] = 6;
        break;
    case 7: /* (1) inserted: exists */
        e->op = 1;
        e->lbl = 1;
        e->target = A2(1, 1);
        e->npe = 1;
        p[0].rel = A0();
        p[0].nt = 1;
        p[0].t[0] = 6;
        break;
    case 8:
        e->op = 5;
        e->target = A2(1, 1);
        break;
    case 9:
        e->op = 5;
        e->target = A1(2);
        break;
    case 10:
        e->op = 6;
        e->target = A1(1);
        break;
    case 11:
        e->op = 4;
        e->target = A1(2);
        set_list(e->nw, &e->nnew, t7, 1);
        break;
    case 12:
        e->op = 7;
        e->target = A1(2);
        break;
    case 13: /* 1. § whole: "B" → "G", exactly once in the subtree */
    case 15: /* every occurrence */
        e->op = 2;
        e->target = A1(1);
        e->all = k == 15;
        set_list(e->old, &e->nold, t2, 1);
        set_list(e->nw, &e->nnew, t7, 1);
        break;
    case 14: /* (3) after a missing (7) */
        e->op = 1;
        e->lbl = 3;
        e->target = A2(1, 3);
        e->npe = 1;
        p[0].rel = A0();
        p[0].nt = 1;
        p[0].t[0] = 5;
        e->has_anchor = 1;
        e->anchor = A2(1, 7);
        break;
    case 16: /* 1. § has no title */
        e->op = 4;
        e->target = A1(1);
        set_list(e->nw, &e->nnew, t7, 1);
        break;
    case 17: /* 3. § inserted with its (1) */
        e->op = 1;
        e->lbl = 3;
        e->target = A1(3);
        e->npe = 2;
        p[0].rel = A0();
        p[0].nt = 1;
        p[0].t[0] = 6;
        p[1].rel.n = 1;
        p[1].rel.lv[0] = AP_K_PARAGRAPH;
        p[1].rel.lb[0] = 1;
        p[1].nt = 1;
        p[1].t[0] = 7;
        break;
    case 18: /* 2. § re-enacted with a title */
        e->op = 0;
        e->lbl = 2;
        e->target = A1(2);
        e->npe = 1;
        p[0].rel = A0();
        p[0].nt = 1;
        p[0].t[0] = 3;
        p[0].has_title = 1;
        p[0].ntl = 1;
        p[0].tl[0] = 6;
        break;
    case 20: /* (1): AnnulText "C", exactly once: (1) stays in force with "B" */
    case 21: /* (1): AnnulText "I": no occurrence */
        e->op = 8;
        e->target = A2(1, 1);
        set_list(e->old, &e->nold, k == 20 ? t3 : t9, 1);
        break;
    case 22: /* (1): AnnulText without words: refused `scope` */
        e->op = 8;
        e->target = A2(1, 1);
        break;
    case 23: /* (1): DeleteText without words: refused `scope` */
        e->op = 3;
        e->target = A2(1, 1);
        break;
    case 24: /* (1): an ANNUL carrying old words (untyped): refused `scope`, never a unit end */
        e->op = 9;
        e->lbl = 1;
        e->target = A2(1, 1);
        set_list(e->old, &e->nold, t3, 1);
        break;
    default:
        e->op = 5;
        e->target = A2(1, 2);
        break;
    }
}

static L_ev commence0(void) {
    L_ev e;
    memset(&e, 0, sizeof e);
    e.op = 7;
    e.target = A0();
    e.has_eff = 1;
    e.eff = 1;
    e.prom = 0;
    e.certain = 1;
    return e;
}

/* ---- the bases --------------------------------------------------------------------------- */

static size_t base_of(unsigned v, L_unit *u) {
    size_t n = 0;
    memset(u, 0, 5 * sizeof *u);
    u[n].a = A0();
    u[n++].life = 1;
    u[n].a = A1(1);
    u[n].life = 1;
    u[n].nt = 1;
    u[n++].t[0] = 1;
    u[n].a = A2(1, 1);
    u[n].life = 1;
    u[n].nt = 2;
    u[n].t[0] = 2;
    u[n++].t[1] = 3;
    u[n].a = A1(2);
    u[n].life = 1;
    u[n].nt = 1;
    u[n].t[0] = 4;
    u[n].has_title = 1;
    u[n].ntl = 1;
    u[n++].tl[0] = 5;
    if (v == 1) {
        u[n].a = A2(1, 2);
        u[n].life = 1;
        u[n].nt = 1;
        u[n++].t[0] = 2;
    }
    return n;
}

/* ---- output ------------------------------------------------------------------------------ */

static char sep = ' ';
static int at_start = 1;

static void N(unsigned long v) {
    if (at_start)
        printf("%lu", v);
    else
        printf("%c%lu", sep, v);
    at_start = 0;
}

static void n_addr(const L_addr *a) {
    N(a->n);
    for (unsigned k = 0; k < a->n; k++) {
        N(a->lv[k]);
        N(a->lb[k]);
    }
}

static void n_caddr(const ap_addr *a) {
    N(a->n);
    for (unsigned k = 0; k < a->n; k++) {
        N(a->s[k].kind);
        N(label_num(a->s[k].kind, a->s[k].label));
    }
}

static void n_list(const unsigned *t, unsigned n) {
    N(n);
    for (unsigned k = 0; k < n; k++)
        N(t[k]);
}

static void n_bytes(const ap_buf *b) {
    N(b->n);
    for (size_t k = 0; k < b->n; k++)
        N((unsigned long)(b->p[k] - 'A' + 1));
}

static void n_opt(int has, const unsigned *t, unsigned n) {
    N(has ? 1 : 0);
    if (has)
        n_list(t, n);
}

static void n_ev(const L_ev *e) {
    N(e->id);
    N(e->instr);
    N(e->op);
    switch (e->op) {
    case 0:
    case 1:
        N(e->lbl);
        N(e->npe);
        for (unsigned k = 0; k < e->npe; k++) {
            n_addr(&e->pe[k].rel);
            n_list(e->pe[k].t, e->pe[k].nt);
            n_opt(e->pe[k].has_title, e->pe[k].tl, e->pe[k].ntl);
        }
        if (e->op == 1) {
            N(e->has_anchor ? 1 : 0);
            if (e->has_anchor)
                n_addr(&e->anchor);
        }
        break;
    case 2:
        n_list(e->old, e->nold);
        n_list(e->nw, e->nnew);
        N(e->all ? 1 : 0);
        break;
    case 3:
    case 8:
        n_list(e->old, e->nold);
        N(e->all ? 1 : 0);
        break;
    case 9:
        N(e->lbl);
        n_list(e->old, e->nold);
        break;
    case 4:
        n_list(e->nw, e->nnew);
        break;
    default:
        break;
    }
    n_addr(&e->target);
    N(e->pre ? 1 : 0);
    N(e->has_eff ? 1 : 0);
    N(e->has_eff ? e->eff : 0);
    N(e->prom);
    N(e->inst);
    N(e->pos);
    N(e->certain ? 1 : 0);
}

static unsigned ldate(uint32_t d) {
    return d ? (unsigned)(d - 20200100u) : 0;
}

static void n_blk(const ap_blk *b) {
    static const unsigned tag[] = {0, 1, 2, 3, 4};
    N(tag[b->kind]);
    N(b->ev);
    N(b->kind == AP_B_REFUSED ? b->code : 0);
}

static void set_buf(ap_buf *b, const unsigned *t, unsigned n) {
    b->n = n;
    b->p = NULL;
    if (n) {
        b->p = malloc(n);
        for (unsigned k = 0; k < n; k++)
            b->p[k] = (char)('A' + t[k] - 1);
    }
}

/* Runs the C on a case and prints it with the C's report. */
static void run_case(const L_unit *base, size_t nb, L_ev *ev, size_t ne, unsigned t) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    ap_state st;
    cik_ap_state_init(&a, &st);
    for (size_t i = 0; i < nb; i++) {
        char tx[8], ti[8];
        toks(base[i].t, base[i].nt, tx);
        toks(base[i].tl, base[i].ntl, ti);
        ap_addr x = to_c(&base[i].a);
        if (cik_ap_state_add(&st, &x, (uint8_t)base[i].life, tx, base[i].nt, NULL, 0, ti,
                             base[i].ntl, base[i].has_title) != CIK_OK) {
            fprintf(stderr, "driver: %s\n", cik_last_error());
            exit(1);
        }
    }
    ap_event *ce = calloc(ne + 1, sizeof *ce);
    for (size_t i = 0; i < ne; i++) {
        L_ev *e = &ev[i];
        e->id = (unsigned)i;
        ap_event *c = &ce[i];
        c->id = (uint32_t)i;
        c->group = e->instr;
        c->op = (uint8_t)(e->op == 0   ? AP_OP_REENACT
                          : e->op == 1 ? AP_OP_INSERT
                          : e->op == 2 ? AP_OP_REPLACE_TEXT
                          : e->op == 3 ? AP_OP_REPEAL_TEXT
                          : e->op == 4 ? AP_OP_REPLACE_TITLE
                          : e->op == 5 ? AP_OP_REPEAL
                          : e->op == 6 ? AP_OP_ANNUL
                          : e->op == 8 ? AP_OP_ANNUL_TEXT
                          : e->op == 9 ? (e->lbl ? AP_OP_ANNUL : AP_OP_REPEAL)
                                       : AP_OP_COMMENCE);
        c->pre = e->pre;
        c->eff = e->has_eff ? cdate(e->eff) : 0;
        c->prom = cdate(e->prom);
        c->inst = e->inst;
        c->pos[0] = e->pos;
        c->certain = e->certain;
        c->nt = 1;
        c->t = calloc(1, sizeof *c->t);
        c->t[0].from = c->t[0].to = to_c(&e->target);
        c->all = e->all;
        set_buf(&c->old, e->old, e->nold);
        set_buf(&c->new_, e->nw, e->nnew);
        if (e->has_anchor) {
            c->has_anchor = true;
            c->anchor = to_c(&e->anchor);
        }
        if (e->op <= 1) {
            c->npay = e->npe;
            c->pay = calloc(e->npe, sizeof *c->pay);
            c->top = calloc(2, sizeof *c->top);
            c->ntop = 1;
            c->top[1] = e->npe;
            for (unsigned k = 0; k < e->npe; k++) {
                c->pay[k].rel = to_c(&e->pe[k].rel);
                set_buf(&c->pay[k].text, e->pe[k].t, e->pe[k].nt);
                c->pay[k].has_title = e->pe[k].has_title;
                set_buf(&c->pay[k].title, e->pe[k].tl, e->pe[k].ntl);
            }
            label_str(e->target.n ? e->target.lv[e->target.n - 1] : AP_K_SECTION, e->lbl,
                      c->pay[0].label);
        }
    }
    if (cik_ap_prepare(&st, ce, ne) != CIK_OK) {
        fprintf(stderr, "driver: %s\n", cik_last_error());
        exit(1);
    }
    size_t nu = st.n;
    ap_addr *U = calloc(nu + 1, sizeof *U);
    for (size_t i = 0; i < nu; i++)
        U[i] = st.node[i].addr;
    if (cik_ap_run(&st, ce, ne, cdate(t)) != CIK_OK) {
        fprintf(stderr, "driver: %s\n", cik_last_error());
        exit(1);
    }
    at_start = 1;
    N(nu);
    for (size_t i = 0; i < nu; i++)
        n_caddr(&U[i]);
    N(nb);
    for (size_t i = 0; i < nb; i++) {
        n_addr(&base[i].a);
        N(base[i].life);
        n_list(base[i].t, base[i].nt);
        n_opt(base[i].has_title, base[i].tl, base[i].ntl);
    }
    N(ne);
    for (size_t i = 0; i < ne; i++)
        n_ev(&ev[i]);
    N(t);
    /* the report */
    N(st.napplied);
    for (size_t i = 0; i < st.napplied; i++)
        N(st.applied[i]);
    for (size_t i = 0; i < nu; i++) {
        const ap_node *u = cik_ap_find(&st, &U[i]);
        N(u->life);
        n_bytes(&u->text);
        N(u->has_title ? 1 : 0);
        if (u->has_title)
            n_bytes(&u->title);
        N(u->det ? 1 : 0);
        N(u->nblk);
        for (uint32_t k = 0; k < u->nblk; k++)
            n_blk(&u->blk[k]);
        N(u->nhist);
        for (uint32_t k = 0; k < u->nhist; k++) {
            N(ldate(u->hist[k].from));
            N(ldate(u->hist[k].to));
            N(u->hist[k].by);
            N(u->hist[k].nblk);
            for (uint32_t q = 0; q < u->hist[k].nblk; q++)
                n_blk(&u->hist[k].blk[q]);
        }
    }
    for (size_t i = 0; i < ne; i++) {
        free(ce[i].old.p);
        free(ce[i].new_.p);
        for (uint32_t k = 0; k < ce[i].npay; k++) {
            free(ce[i].pay[k].text.p);
            free(ce[i].pay[k].title.p);
        }
        free(ce[i].pay);
        free(ce[i].top);
        free(ce[i].t);
    }
    free(ce);
    free(U);
    cik_ap_state_free(&st);
}

/* ---- the tables -------------------------------------------------------------------------- */

static int first = 1;

static void row(const L_unit *base, size_t nb, L_ev *ev, size_t ne, unsigned t) {
    printf("%s\n  \"", first ? "" : ",");
    first = 0;
    run_case(base, nb, ev, ne, t);
    putchar('"');
}

/* One event's variant: certain on day 2; held; unresolved time; pre-commencement on day 1
 * (before the act commences) and on day 2 (after). */
static void variant(L_ev *e, unsigned v) {
    e->certain = v != 1;
    e->has_eff = v != 2;
    e->eff = v == 3 ? 1 : 2;
    e->prom = 1;
    e->pre = v >= 3;
}

static void table(void) {
    sep = ' ';
    printf("-- Generated by formal/lifecycle/driver.c from src/apply/apply.c. Do not edit.\n"
           "import LifecycleDefs\nset_option maxHeartbeats 0\nnamespace CikLifecycle\n");
    /* every template and variant, on both bases */
    for (unsigned b = 0; b < 2; b++) {
        printf("\ndef oneRows%u : List String := [", b);
        first = 1;
        L_unit base[5];
        size_t nb = base_of(b, base);
        for (unsigned k = 0; k < NT; k++)
            for (unsigned v = 0; v < 5; v++) {
                L_ev ev[2];
                ev[0] = commence0();
                memset(&ev[1], 0, sizeof ev[1]);
                tmpl(k, &ev[1]);
                variant(&ev[1], v);
                ev[1].instr = 1;
                ev[1].inst = 1;
                ev[1].pos = 1;
                row(base, nb, ev, 2, 3);
            }
        printf("]\n");
    }
    /* every pair of templates: on one day from two instruments, the later-positioned one
     * first in instrument order (the order key, the conflict check); on consecutive days; as one
     * instruction (atomicity); the first held, then the second a day later (input, resolution);
     * the first of unresolved time (never resolved) */
    for (unsigned c = 0; c < 5; c++) {
        printf("\ndef twoRows%u : List String := [", c);
        first = 1;
        L_unit base[5];
        size_t nb = base_of(0, base);
        /* the pairs use 15 of the templates (the other refusals are single events' rows) */
        static const unsigned pt[] = {0, 1, 3, 4, 5, 6, 8, 9, 11, 12, 13, 15, 17, 18, 20};
        const unsigned np = sizeof pt / sizeof pt[0];
        for (unsigned i1 = 0; i1 < np; i1++)
            for (unsigned i2 = 0; i2 < np; i2++) {
                unsigned k1 = pt[i1], k2 = pt[i2];
                L_ev ev[3];
                ev[0] = commence0();
                memset(&ev[1], 0, 2 * sizeof ev[1]);
                tmpl(k1, &ev[1]);
                tmpl(k2, &ev[2]);
                for (unsigned j = 1; j < 3; j++) {
                    ev[j].certain = !(c == 3 && j == 1);
                    ev[j].has_eff = !(c == 4 && j == 1);
                    ev[j].eff = c == 0 || c == 2 ? 2 : j + 1;
                    ev[j].prom = 1;
                    ev[j].pos = j;
                    ev[j].inst = c == 0 ? 3 - j : 1;
                    ev[j].instr = c == 2 ? 1 : j;
                }
                row(base, nb, ev, 3, 3);
            }
        printf("]\n");
    }
    printf("\nend CikLifecycle\n");
}

/* ---- random cases ------------------------------------------------------------------------ */

static unsigned long long rng = 88172645463325252ull;

static unsigned rnd(unsigned n) {
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return (unsigned)(rng % n);
}

static void random_cases(unsigned n) {
    for (unsigned i = 0; i < n; i++) {
        L_unit base[5];
        size_t nb = base_of(rnd(2), base);
        L_ev ev[8];
        size_t ne = 0;
        if (rnd(10) != 0)
            ev[ne++] = commence0();
        size_t k = 1 + rnd(6);
        for (size_t j = 0; j < k; j++) {
            L_ev *e = &ev[ne];
            memset(e, 0, sizeof *e);
            tmpl(rnd(NT), e);
            e->certain = rnd(5) != 0;
            e->has_eff = rnd(8) != 0;
            e->prom = rnd(3);
            e->eff = e->prom + rnd(3);
            e->pre = rnd(7) == 0;
            e->inst = 1 + rnd(3);
            e->pos = (unsigned)ne;
            /* sometimes the same instruction as the previous event, same date and instrument */
            if (ne > 0 && rnd(4) == 0) {
                e->instr = ev[ne - 1].instr;
                e->has_eff = ev[ne - 1].has_eff;
                e->eff = ev[ne - 1].eff;
                e->prom = ev[ne - 1].prom;
                e->inst = ev[ne - 1].inst;
                e->pre = ev[ne - 1].pre;
            } else
                e->instr = 10 + (unsigned)ne;
            ne++;
        }
        run_case(base, nb, ev, ne, 1 + rnd(6));
        putchar('\n');
    }
}

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "random")) {
        random_cases((unsigned)atoi(argv[2]));
        return 0;
    }
    table();
    return 0;
}
