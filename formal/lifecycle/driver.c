/* Exports the reconstruction engine (src/apply/apply.c) for formal/lifecycle/Lifecycle.lean.
 *
 *   driver           LifecycleData.lean: the real C on small acts, as Lean rows (universe, base,
 *                    events, date, then the C's report); LifecycleDefs.lean's `check` runs the
 *                    model's `run` on each and must agree (`decide`)
 *   driver random N  N random cases as number lines, for LifecycleRun.lean
 *
 * The `own` rows (notes of 2026-12-18): small acts with a list whose closing words the
 * evidence may or may not give an owner (LifecycleDefs.lean's Shape), composed from numbered
 * words (`vocab`), split by the real splitter (cik_ap_split), loaded with its ownership
 * (cik_ap_state_own) and run; the model derives the base and ownership from the shape alone
 * (`shSplit`), so a splitter that establishes an owner without evidence fails the rows.
 *
 * The `com` rows (A3 Phase 2.2): per-unit commencement, a general commencement with exceptions
 * ("except", op 7's address list), the excepted unit's own commencement, changes before it and
 * commencements of unresolved date whose doubt is the date only (`co` on a COMMENCE: the C's
 * force_only), read on every day around both dates. Every unit's report carries its wording
 * determination (`wd`) after its existence's.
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
    unsigned shtop, pw; /* op 10: a re-enactment with the shape payload (top, pw) */
    L_pe pe[3];
    int has_anchor;
    L_addr anchor;
    unsigned nold, old[3], nnew, nw[3];
    int all;
    L_addr target;
    int pre, has_eff;
    unsigned eff, prom, inst, pos;
    int certain;
    int co;       /* held with a content-only doubt (correction 7); a commencement's doubt
                     on its date only (A3 Phase 2.2) */
    unsigned nex; /* op 7: the exceptions */
    L_addr ex[3];
    unsigned inv, iev;     /* the inventory's class and evidence bits (A3 Phase 2.2; 0: none) */
    unsigned naft, aft[3]; /* the instructions it must follow on its date (A3 Phase 2.3) */
} L_ev;

typedef struct {
    L_addr a;
    unsigned life, nt, t[6];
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

/* A label: numbers; a point's letter; a subpoint's its point's letter and its own. */
static void label_str(unsigned kind, unsigned lb, unsigned prev, char *out) {
    if (kind == AP_K_POINT)
        snprintf(out, AP_LABEL_MAX, "%c", 'a' + lb - 1);
    else if (kind == AP_K_SUBPOINT)
        snprintf(out, AP_LABEL_MAX, "%c%c", 'a' + prev - 1, 'a' + lb - 1);
    else
        snprintf(out, AP_LABEL_MAX, "%u", lb);
}

static unsigned label_num(unsigned kind, const char *s) {
    if (kind == AP_K_POINT || kind == AP_K_SUBPOINT)
        return (unsigned)(s[strlen(s) - 1] - 'a' + 1);
    return (unsigned)atoi(s);
}

static ap_addr to_c(const L_addr *a) {
    ap_addr x;
    memset(&x, 0, sizeof x);
    x.n = (uint8_t)a->n;
    for (unsigned k = 0; k < a->n; k++) {
        x.s[k].kind = (uint8_t)a->lv[k];
        label_str(a->lv[k], a->lb[k], k ? a->lb[k - 1] : 0, x.s[k].label);
    }
    return x;
}

/* ---- the words of the `own` rows (LifecycleDefs.lean's numbering) ----------------------- */

static const char *const vocab[] = {
    "",
    "1.",
    "\xC2\xA7",
    "2.",
    "(1)",
    "(2)",
    "a)",
    "b)",
    "c)",
    "ca)",
    "cb)",
    "d)",
    "Nyito",
    "alma",
    "korte",
    "szilva",
    "Cnyit",
    "barack",
    "zaro",
    "Zaro",
    "szo",
    "masodik",
    "hhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhh",
    "eper",
    "dinnye",
    "cc)",
    "(3)"};
#define NVOCAB (sizeof vocab / sizeof vocab[0])

static const size_t *mem_docs; /* the mem rows' document positions, printed after each base unit */
static int words_mode = 0;     /* texts as numbered words (the own rows) or bytes 'A'-'I' */

static unsigned word_id(const char *w, size_t n) {
    for (unsigned k = 1; k < NVOCAB; k++)
        if (strlen(vocab[k]) == n && !memcmp(vocab[k], w, n))
            return k;
    return 0;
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
static int inv_mode = 0; /* the inv rows: each event also prints its class and evidence */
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

/* A unit's own text (its text, then its closing words), as the model's tokens. */
static void n_own(const ap_buf *t, const ap_buf *c) {
    if (!words_mode) {
        N(t->n + c->n);
        for (size_t k = 0; k < t->n; k++)
            N((unsigned long)(t->p[k] - 'A' + 1));
        for (size_t k = 0; k < c->n; k++)
            N((unsigned long)(c->p[k] - 'A' + 1));
        return;
    }
    unsigned ids[256];
    unsigned m = 0;
    const ap_buf *bs[2] = {t, c};
    for (int j = 0; j < 2; j++)
        for (size_t k = 0; k < bs[j]->n;) {
            const char *p = bs[j]->p;
            if (p[k] == ' ' || p[k] == '\n') {
                k++;
                continue;
            }
            size_t q = k;
            while (q < bs[j]->n && p[q] != ' ' && p[q] != '\n')
                q++;
            if (m < 256)
                ids[m++] = word_id(p + k, q - k);
            k = q;
        }
    N(m);
    for (unsigned k = 0; k < m; k++)
        N(ids[k]);
}

static void n_bytes(const ap_buf *b) {
    static const ap_buf none = {NULL, 0};
    n_own(b, &none);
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
            N(0); /* its ownership: established */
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
    case 10:
        N(e->lbl);
        N(e->shtop);
        N(e->pw);
        break;
    case 7:
        N(e->nex);
        for (unsigned k = 0; k < e->nex; k++)
            n_addr(&e->ex[k]);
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
    N(e->co ? 1 : 0);
    n_list(e->aft, e->naft);
    if (inv_mode) {
        N(e->inv);
        N(e->iev);
    }
}

static unsigned ldate(uint32_t d) {
    return d ? (unsigned)(d - 20200100u) : 0;
}

static void n_blk(const ap_state *st, const ap_blk *b) {
    static const unsigned tag[] = {0, 1, 2, 3, 4, 5, 6};
    N(tag[b->kind]);
    if (b->kind == AP_B_OWNER) {
        N(b->n);
        n_caddr(&st->node[b->ev].addr);
        return;
    }
    N(b->ev);
    N(b->kind == AP_B_REFUSED ? b->code : 0);
}

static void set_buf(ap_buf *b, const unsigned *t, unsigned n) {
    b->n = 0;
    b->p = NULL;
    if (!n)
        return;
    if (!words_mode) {
        b->n = n;
        b->p = malloc(n);
        for (unsigned k = 0; k < n; k++)
            b->p[k] = (char)('A' + t[k] - 1);
        return;
    }
    size_t len = 0;
    for (unsigned k = 0; k < n; k++)
        len += strlen(vocab[t[k]]) + 1;
    b->p = malloc(len);
    for (unsigned k = 0; k < n; k++) {
        size_t l = strlen(vocab[t[k]]);
        memcpy(b->p + b->n, vocab[t[k]], l);
        b->n += l;
        if (k + 1 < n)
            b->p[b->n++] = ' ';
    }
}

/* Prints the shape's text (LifecycleDefs.lean's Shape; one line per unit). */
typedef struct {
    unsigned top, open, nest, copen, line;
} L_shape;

static void put_words(char *out, size_t *n, const unsigned *ids, unsigned k) {
    for (unsigned j = 0; j < k; j++) {
        if (j)
            out[(*n)++] = ' ';
        size_t l = strlen(vocab[ids[j]]);
        memcpy(out + *n, vocab[ids[j]], l);
        *n += l;
    }
}

#define W(...)                                                                                     \
    do {                                                                                           \
        static const unsigned w_[] = {__VA_ARGS__};                                                \
        put_words(out, &n, w_, sizeof w_ / sizeof w_[0]);                                          \
    } while (0)
#define NL() (out[n++] = '\n')
#define SP() (out[n++] = ' ')

static size_t shape_text(const L_shape *sh, char *out) {
    size_t n = 0;
    W(1, 2);
    if (sh->top == 0) {
        SP();
        W(4);
    }
    if (sh->open) {
        SP();
        W(12);
    }
    NL();
    if (sh->top == 2) {
        W(4, 13);
        NL();
        W(5, 15);
    } else {
        W(6, 13);
        NL();
        W(7, 14);
        NL();
        if (sh->nest) {
            W(8);
            if (sh->copen) {
                SP();
                W(16);
            }
            NL();
            W(9, 17);
            NL();
            W(10, 15);
        } else
            W(8, 15);
    }
    if (sh->line == 2) {
        SP();
        W(22);
    }
    if (sh->line == 1 || sh->line == 2) {
        NL();
        W(18, 20);
    } else if (sh->line == 3) {
        NL();
        W(19, 20);
    }
    NL();
    if (sh->top == 0) {
        W(5, 21);
        NL();
    }
    W(3, 2, 21);
    NL();
    out[n] = '\0';
    return n;
}

/* The one-line payload re-enacting the list's unit (LifecycleDefs.lean's shPay). */
static size_t pay_text(unsigned top, unsigned pw, char *out) {
    size_t n = 0;
    if (top == 0)
        W(4, 12);
    else
        W(1, 2, 12);
    SP();
    if (top == 2)
        W(4, 13, 5, 15);
    else
        W(6, 13, 7, 14, 8, 15);
    if (pw == 2) {
        SP();
        W(18, 20);
    }
    out[n] = '\0';
    return n;
}

/* The C's state from a split, as amend-apply loads it: addresses from the pieces, texts,
 * closing words, titles, and every possible owner of disputed words. */
static void state_from_split(ap_state *st, const char *t, const ap_split *sp) {
    ap_addr *addr = calloc(sp->n + 1, sizeof *addr);
    for (size_t i = 0; i < sp->n; i++) {
        const ap_piece *p = &sp->p[i];
        ap_addr x;
        memset(&x, 0, sizeof x);
        if (p->parent != UINT32_MAX && sp->p[p->parent].kind >= AP_K_SECTION)
            x = addr[p->parent];
        if (p->kind != AP_K_ROOT && x.n < AP_DEPTH_MAX) {
            x.s[x.n].kind = p->kind;
            memcpy(x.s[x.n].label, p->label, AP_LABEL_MAX);
            x.n++;
        }
        addr[i] = x;
        if (cik_ap_state_add(st, &x, AP_AWAITING, t + p->text.b, p->text.e - p->text.b,
                             t + p->close.b, p->close.e - p->close.b, t + p->title.b,
                             p->has_title ? p->title.e - p->title.b : 0, p->has_title) != CIK_OK) {
            fprintf(stderr, "driver: %s\n", cik_last_error());
            exit(1);
        }
    }
    for (size_t i = 0; i < sp->n; i++)
        if (sp->p[i].own_top != UINT32_MAX &&
            cik_ap_state_own(st, &addr[i], &addr[sp->p[i].own_top], sp->p[i].own_n) != CIK_OK) {
            fprintf(stderr, "driver: %s\n", cik_last_error());
            exit(1);
        }
    free(addr);
}

/* A subtitle's re-enactment whose payload entries lie in sections (the model's payload
 * relative to the nested subtitle: [(4, l), ...]) is the C's compound (A3 Phase 2.3): unit 0
 * the subtitle's own entry, then one unit per section, in the order the entries give them, each
 * entry relative to its section. */
static void compound_pay(ap_event *c, const L_ev *e) {
    unsigned secs[3], ns = 0;
    for (unsigned k = 0; k < e->npe; k++)
        if (e->pe[k].rel.n >= 1 && e->pe[k].rel.lv[0] == AP_K_SECTION) {
            unsigned j = 0;
            while (j < ns && secs[j] != e->pe[k].rel.lb[0])
                j++;
            if (j == ns)
                secs[ns++] = e->pe[k].rel.lb[0];
        }
    if (!ns)
        return;
    ap_part *pay = calloc(e->npe, sizeof *pay);
    uint32_t *top = calloc(ns + 2, sizeof *top);
    uint32_t np = 0;
    for (unsigned j = 0; j <= ns; j++) {
        top[j] = np;
        for (unsigned k = 0; k < e->npe; k++) {
            const L_pe *q = &e->pe[k];
            bool own = j == 0 ? q->rel.n == 0
                              : q->rel.n >= 1 && q->rel.lv[0] == AP_K_SECTION &&
                                    q->rel.lb[0] == secs[j - 1];
            if (!own)
                continue;
            ap_part *pt = &pay[np++];
            L_addr r = q->rel;
            if (j > 0) { /* relative to its section */
                for (unsigned d = 1; d < r.n; d++) {
                    r.lv[d - 1] = r.lv[d];
                    r.lb[d - 1] = r.lb[d];
                }
                r.n--;
            }
            pt->rel = to_c(&r);
            set_buf(&pt->text, q->t, q->nt);
            pt->has_title = q->has_title;
            set_buf(&pt->title, q->tl, q->ntl);
            pt->own = -1;
        }
        if (j == 0)
            memcpy(pay[0].label, c->pay[0].label, AP_LABEL_MAX);
        else
            label_str(AP_K_SECTION, secs[j - 1], 0, pay[top[j]].label);
    }
    top[ns + 1] = np;
    for (uint32_t k = 0; k < c->npay; k++) {
        free(c->pay[k].text.p);
        free(c->pay[k].title.p);
    }
    free(c->pay);
    free(c->top);
    c->pay = pay;
    c->npay = np;
    c->top = top;
    c->ntop = ns + 1;
    c->nsec = ns;
}

/* The completeness items of the current case (missing issues, open items: id, day). */
static ap_kitem kitems[4];
static size_t nkitems = 0;

/* Runs the C on a case and prints it with the C's report: the base (base, nb) or the shape
 * (sh: the state is already built from its split). */
static void run_case_on(ap_state *st, const L_unit *base, size_t nb, const L_shape *sh, L_ev *ev,
                        size_t ne, unsigned t) {
    ap_event *ce = calloc(ne + 1, sizeof *ce);
    for (size_t i = 0; i < ne; i++) {
        L_ev *e = &ev[i];
        e->id = (unsigned)i;
        ap_event *c = &ce[i];
        c->id = (uint32_t)i;
        c->group = e->instr;
        c->op = (uint8_t)(e->op == 0 || e->op == 10 ? AP_OP_REENACT
                          : e->op == 1              ? AP_OP_INSERT
                          : e->op == 2              ? AP_OP_REPLACE_TEXT
                          : e->op == 3              ? AP_OP_REPEAL_TEXT
                          : e->op == 4              ? AP_OP_REPLACE_TITLE
                          : e->op == 5              ? AP_OP_REPEAL
                          : e->op == 6              ? AP_OP_ANNUL
                          : e->op == 8              ? AP_OP_ANNUL_TEXT
                          : e->op == 9              ? (e->lbl ? AP_OP_ANNUL : AP_OP_REPEAL)
                                                    : AP_OP_COMMENCE);
        c->pre = e->pre;
        c->eff = e->has_eff ? cdate(e->eff) : 0;
        c->prom = cdate(e->prom);
        c->inst = e->inst;
        c->pos[0] = e->pos;
        c->certain = e->certain;
        c->content_only = e->co;
        c->force_only = e->co;
        if (e->op == 7 && e->nex) {
            c->except = calloc(e->nex, sizeof *c->except);
            for (unsigned k = 0; k < e->nex; k++)
                c->except[k] = to_c(&e->ex[k]);
            c->nexcept = e->nex;
        }
        c->inv = (uint8_t)e->inv;
        c->inv_ev = (uint8_t)e->iev;
        if (e->naft) { /* the model's `aft`: instructions are the C's groups */
            c->after = calloc(e->naft, sizeof *c->after);
            for (unsigned k = 0; k < e->naft; k++)
                c->after[k] = e->aft[k];
            c->nafter = e->naft;
        }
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
        if (e->op == 10) {
            char pt[512];
            size_t pn = pay_text(e->shtop, e->pw, pt);
            c->new_.p = malloc(pn);
            memcpy(c->new_.p, pt, pn);
            c->new_.n = pn;
        } else if (e->op <= 1) {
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
                c->pay[k].own = -1;
            }
            unsigned tn = e->target.n;
            label_str(tn ? e->target.lv[tn - 1] : AP_K_SECTION, e->lbl,
                      tn > 1 ? e->target.lb[tn - 2] : 0, c->pay[0].label);
            if (e->op == 0 && tn == 1 && e->target.lv[0] == AP_K_SUBTITLE)
                compound_pay(c, e);
        }
    }
    if (cik_ap_prepare(st, ce, ne) != CIK_OK) {
        fprintf(stderr, "driver: %s\n", cik_last_error());
        exit(1);
    }
    size_t nu = st->n;
    ap_addr *U = calloc(nu + 1, sizeof *U);
    for (size_t i = 0; i < nu; i++)
        U[i] = st->node[i].addr;
    if (cik_ap_run(st, ce, ne, cdate(t)) != CIK_OK) {
        fprintf(stderr, "driver: %s\n", cik_last_error());
        exit(1);
    }
    at_start = 1;
    N(nu);
    for (size_t i = 0; i < nu; i++)
        n_caddr(&U[i]);
    if (sh) {
        N(sh->top);
        N(sh->open);
        N(sh->nest);
        N(sh->copen);
        N(sh->line);
    } else {
        N(nb);
        for (size_t i = 0; i < nb; i++) {
            n_addr(&base[i].a);
            N(base[i].life);
            n_list(base[i].t, base[i].nt);
            n_opt(base[i].has_title, base[i].tl, base[i].ntl);
            if (mem_docs)
                N(mem_docs[i]);
        }
    }
    N(ne);
    for (size_t i = 0; i < ne; i++)
        n_ev(&ev[i]);
    N(t);
    N(nkitems);
    for (size_t i = 0; i < nkitems; i++) {
        N(kitems[i].id);
        N(ldate(kitems[i].from));
    }
    /* the report */
    N(st->napplied);
    for (size_t i = 0; i < st->napplied; i++)
        N(st->applied[i]);
    for (size_t i = 0; i < nu; i++) {
        const ap_node *u = cik_ap_find(st, &U[i]);
        N(u->life);
        n_own(&u->text, &u->close);
        N(u->has_title ? 1 : 0);
        if (u->has_title)
            n_bytes(&u->title);
        N(u->det ? 1 : 0);
        N(u->ex ? 1 : 0);
        N(u->wd ? 1 : 0);
        N(u->nblk);
        for (uint32_t k = 0; k < u->nblk; k++)
            n_blk(st, &u->blk[k]);
        N(u->nhist);
        for (uint32_t k = 0; k < u->nhist; k++) {
            N(ldate(u->hist[k].from));
            N(ldate(u->hist[k].to));
            N(u->hist[k].by);
            N(u->hist[k].nblk);
            for (uint32_t q = 0; q < u->hist[k].nblk; q++)
                n_blk(st, &u->hist[k].blk[q]);
        }
        N(cik_ap_full_det(st, u) ? 1 : 0);
        ap_status ts;
        cik_ap_status(st, u, kitems, nkitems, cdate(t), &ts);
        N(ts.e);
        N(ts.c);
        N(ts.s);
        N(ts.t);
        N(ts.k);
    }
    for (size_t i = 0; i < ne; i++)
        cik_ap_event_free(st->a, &ce[i]);
    free(ce);
    free(U);
}

/* Runs the C on a case from a base. */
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
    run_case_on(&st, base, nb, NULL, ev, ne, t);
    cik_ap_state_free(&st);
}

/* Runs the C on a case from a shape's text, split by the real splitter. */
static void run_shape(const L_shape *sh, L_ev *ev, size_t ne, unsigned t) {
    cik_alloc a;
    cik_alloc_init(&a, NULL);
    char text[1024];
    size_t n = shape_text(sh, text);
    ap_split sp;
    if (cik_ap_split(&a, AP_K_ROOT, text, n, &sp) != CIK_OK || sp.status != AP_SPLIT_OK) {
        fprintf(stderr, "driver: shape %u%u%u%u%u does not split: %s\n", sh->top, sh->open,
                sh->nest, sh->copen, sh->line, sp.why);
        exit(1);
    }
    ap_state st;
    cik_ap_state_init(&a, &st);
    state_from_split(&st, text, &sp);
    cik_ap_split_free(&a, &sp);
    run_case_on(&st, NULL, 0, sh, ev, ne, t);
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

/* ---- the own rows ------------------------------------------------------------------------ */

static L_addr LA(unsigned n, const unsigned *lv, const unsigned *lb) {
    L_addr a;
    memset(&a, 0, sizeof a);
    a.n = n;
    for (unsigned k = 0; k < n; k++) {
        a.lv[k] = lv[k];
        a.lb[k] = lb[k];
    }
    return a;
}

/* The shape's addresses (LifecycleDefs.lean: shList, shPt, shLeaf). */
static L_addr sh_list(const L_shape *sh) {
    static const unsigned lv[] = {AP_K_SECTION, AP_K_PARAGRAPH}, lb[] = {1, 1};
    return LA(sh->top == 0 ? 2 : 1, lv, lb);
}

static L_addr sh_child(L_addr a, unsigned kind, unsigned lb) {
    a.lv[a.n] = kind;
    a.lb[a.n] = lb;
    a.n++;
    return a;
}

static L_addr sh_leaf(const L_shape *sh) {
    if (sh->top == 2)
        return sh_child(A1(1), AP_K_PARAGRAPH, 2);
    L_addr c = sh_child(sh_list(sh), AP_K_POINT, 3);
    return sh->nest ? sh_child(c, AP_K_SUBPOINT, 2) : c;
}

static void set_pe(L_pe *p, L_addr rel, unsigned w0, unsigned w1) {
    memset(p, 0, sizeof *p);
    p->rel = rel;
    p->nt = 2;
    p->t[0] = w0;
    p->t[1] = w1;
}

/* The own rows' events: 0 none; 1 a held and 2 a certain text change of the list's first unit
 * ("alma" -> "eper"); 3 the same on the list's unit (its whole subtree); 4 and 5 a
 * re-enactment of the list's unit with a one-line payload whose last unit has one word
 * (established) or three (disputed); 6 a re-enactment and 7 a repeal of the list's last
 * descendant; 8 an insertion after it; 9 a repeal of section 1. Typed destructive
 * operations on the chain (A3 Phase 2.1 integration): 10 an AnnulText and 11 a DeleteText of
 * the words in question ("szo") on the list's last descendant; 12 an AnnulText of them on the
 * list's unit (its whole subtree); 13 an AnnulUnit of the last descendant; 14 an ANNUL
 * carrying the words (untyped, refused `scope`) on it. */
#define NOWN 15

static void own_tmpl(unsigned k, const L_shape *sh, L_ev *e) {
    static const unsigned alma[] = {13}, eper[] = {23};
    memset(e, 0, sizeof *e);
    L_addr first =
        sh->top == 2 ? sh_child(A1(1), AP_K_PARAGRAPH, 1) : sh_child(sh_list(sh), AP_K_POINT, 1);
    L_addr leaf = sh_leaf(sh);
    switch (k) {
    case 1:
    case 2:
    case 3:
        e->op = 2;
        e->target = k == 3 ? sh_list(sh) : first;
        set_list(e->old, &e->nold, alma, 1);
        set_list(e->nw, &e->nnew, eper, 1);
        break;
    case 4:
    case 5:
        e->op = 10;
        e->lbl = 1;
        e->shtop = sh->top;
        e->pw = k == 4 ? 1 : 2;
        e->target = sh_list(sh);
        break;
    case 6: {
        static const unsigned word[] = {0, 0, 0, 0, 0, 5, 8, 10};
        e->op = 0;
        e->lbl = leaf.lb[leaf.n - 1];
        e->target = leaf;
        e->npe = 1;
        set_pe(&e->pe[0], A0(), word[leaf.lv[leaf.n - 1]], 24);
        break;
    }
    case 7:
        e->op = 5;
        e->target = leaf;
        break;
    case 8: {
        e->op = 1;
        e->npe = 1;
        if (sh->top == 2) {
            e->lbl = 3;
            e->target = sh_child(A1(1), AP_K_PARAGRAPH, 3);
            set_pe(&e->pe[0], A0(), 26, 24);
        } else if (sh->nest) {
            e->lbl = 3;
            e->target = sh_child(sh_child(sh_list(sh), AP_K_POINT, 3), AP_K_SUBPOINT, 3);
            set_pe(&e->pe[0], A0(), 25, 24);
        } else {
            e->lbl = 4;
            e->target = sh_child(sh_list(sh), AP_K_POINT, 4);
            set_pe(&e->pe[0], A0(), 11, 24);
        }
        break;
    }
    case 9:
        e->op = 5;
        e->target = A1(1);
        break;
    case 10:
    case 11:
    case 12: {
        static const unsigned szo[] = {20};
        e->op = k == 11 ? 3 : 8;
        e->target = k == 12 ? sh_list(sh) : leaf;
        set_list(e->old, &e->nold, szo, 1);
        break;
    }
    case 13:
        e->op = 6;
        e->target = leaf;
        break;
    case 14: {
        static const unsigned szo[] = {20};
        e->op = 9;
        e->lbl = 1;
        e->target = leaf;
        set_list(e->old, &e->nold, szo, 1);
        break;
    }
    default:
        e->op = 7;
        e->target = A0();
        break;
    }
    e->certain = k != 1;
    e->has_eff = 1;
    e->eff = 2;
    e->prom = 1;
    e->instr = 1;
    e->inst = 1;
    e->pos = 1;
}

static void own_tables(void) {
    words_mode = 1;
    for (unsigned top = 0; top < 3; top++) {
        printf("\ndef ownRows%u : List String := [", top);
        first = 1;
        for (unsigned open = 0; open < 2; open++)
            for (unsigned nest = 0; nest < (top == 2 ? 1u : 2u); nest++)
                for (unsigned copen = 0; copen < (nest ? 2u : 1u); copen++)
                    for (unsigned line = 0; line < 4; line++)
                        for (unsigned k = 0; k < NOWN; k++) {
                            L_shape sh = {top, open, nest, copen, line};
                            L_ev ev[2];
                            ev[0] = commence0();
                            own_tmpl(k, &sh, &ev[1]);
                            size_t ne = k == 0 ? 1 : 2;
                            printf("%s\n  \"", first ? "" : ",");
                            first = 0;
                            run_shape(&sh, ev, ne, 3);
                            putchar('"');
                        }
        printf("]\n");
    }
    words_mode = 0;
}

/* ---- the mem rows: container membership (A3 Phase 2.1 integration, design § 13) ---------- */

/* A base listed nested, as --split writes it (containers before sections), with document
 * positions (LifecycleDefs.lean's Lay): part 1 (10), chapter 1 (20), subtitle 1 (30), § 1 (40)
 * with (1) (41), § 2 (50), subtitle 2 (60), § 4 (70), chapter 2 (100), § 6 (110). */

static size_t mem_base(L_unit *b, size_t *doc) {
    static const struct {
        unsigned n, lv[2], lb[2], t, ti;
        size_t doc;
    } u[] = {{0, {0, 0}, {0, 0}, 0, 0, 0},
             {1, {AP_K_PART, 0}, {1, 0}, 0, 1, 10},
             {1, {AP_K_CHAPTER, 0}, {1, 0}, 0, 2, 20},
             {1, {AP_K_SUBTITLE, 0}, {1, 0}, 0, 3, 30},
             {1, {AP_K_CHAPTER, 0}, {2, 0}, 0, 4, 100},
             {1, {AP_K_SUBTITLE, 0}, {2, 0}, 0, 5, 60},
             {1, {AP_K_SECTION, 0}, {1, 0}, 1, 0, 40},
             {2, {AP_K_SECTION, AP_K_PARAGRAPH}, {1, 1}, 2, 0, 41},
             {1, {AP_K_SECTION, 0}, {2, 0}, 3, 0, 50},
             {1, {AP_K_SECTION, 0}, {4, 0}, 4, 0, 70},
             {1, {AP_K_SECTION, 0}, {6, 0}, 6, 0, 110}};

    size_t n = sizeof u / sizeof u[0];
    for (size_t i = 0; i < n; i++) {
        memset(&b[i], 0, sizeof b[i]);
        b[i].a = LA(u[i].n, u[i].lv, u[i].lb);
        b[i].life = 1;
        if (u[i].t) {
            b[i].nt = 1;
            b[i].t[0] = u[i].t;
        }
        if (u[i].ti) {
            b[i].has_title = 1;
            b[i].ntl = 1;
            b[i].tl[0] = u[i].ti;
        }
        doc[i] = u[i].doc;
    }
    return n;
}

static L_addr top1(unsigned kind, unsigned lb) {
    unsigned lv[1] = {kind}, l[1] = {lb};
    return LA(1, lv, l);
}

static void mem_ev(L_ev *e, unsigned op, L_addr t, unsigned day) {
    memset(e, 0, sizeof *e);
    e->op = op;
    e->target = t;
    e->certain = 1;
    e->has_eff = 1;
    e->eff = day;
    e->prom = 1;
    e->instr = day;
    e->inst = day;
    e->pos = 1;
}

static void mem_insert(L_ev *e, unsigned sec) {
    mem_ev(e, 1, top1(AP_K_SECTION, sec), 2);
    e->lbl = sec;
    e->npe = 1;
    e->pe[0].rel = A0();
    e->pe[0].nt = 1;
    e->pe[0].t[0] = 5;
}

/* The mem rows' events after the act's commencement (day 1); the run is on day 4. */
#define NMEM 21

static size_t mem_tmpl(unsigned k, L_ev *ev) {
    L_addr ch1 = top1(AP_K_CHAPTER, 1), ch2 = top1(AP_K_CHAPTER, 2), sub1 = top1(AP_K_SUBTITLE, 1),
           sub2 = top1(AP_K_SUBTITLE, 2), part = top1(AP_K_PART, 1), s2 = top1(AP_K_SECTION, 2),
           s4 = top1(AP_K_SECTION, 4);
    static const unsigned w6[] = {6}, w3[] = {3}, w8[] = {8}, w4[] = {4}, w7[] = {7};
    switch (k) {
    case 0:
        return 0;
    case 1: /* a chapter's repeal: its subtitles and sections */
    case 2: /* ... its annulment */
    case 3: /* a subtitle's repeal */
    case 4: /* the part's */
    case 5: /* the other chapter's */
        mem_ev(&ev[0], k == 2 ? 6 : 5, k <= 2 ? ch1 : k == 3 ? sub2 : k == 4 ? part : ch2, 2);
        return 1;
    case 6: /* held */
    case 7: /* of unresolved time */
        mem_ev(&ev[0], 5, ch1, 2);
        ev[0].certain = k != 6;
        ev[0].has_eff = k != 7;
        return 1;
    case 8: /* the chapter's title replaced: the chapter only */
        mem_ev(&ev[0], 4, ch1, 2);
        set_list(ev[0].nw, &ev[0].nnew, w7, 1);
        return 1;
    case 9: /* a section's repeal */
        mem_ev(&ev[0], 5, s2, 2);
        return 1;
    case 10: /* § 3 inserted inside chapter 1 (between §§ 2 and 4), then the chapter repealed */
    case 11: /* ... then subtitle 1 repealed: § 3's subtitle is not established */
    case 17: /* ... then chapter 2 repealed: § 3 is established outside it */
        mem_insert(&ev[0], 3);
        mem_ev(&ev[1], 5, k == 10 ? ch1 : k == 11 ? sub1 : ch2, 3);
        return 2;
    case 12: /* § 5 inserted at chapter 1's end (between §§ 4 and 6), then the chapter repealed */
    case 13: /* ... held */
    case 14: /* ... of unresolved time */
        mem_insert(&ev[0], 5);
        mem_ev(&ev[1], 5, ch1, 3);
        ev[1].certain = k != 13;
        ev[1].has_eff = k != 14;
        return 2;
    case 15: /* an ANNUL of chapter 1 carrying words: untyped, refused `scope` */
    case 16: /* ... with § 5 inserted */
        if (k == 16)
            mem_insert(&ev[0], 5);
        mem_ev(&ev[k == 16], 9, ch1, 3);
        ev[k == 16].lbl = 1;
        set_list(ev[k == 16].old, &ev[k == 16].nold, w6, 1);
        return k == 16 ? 2 : 1;
    case 18: /* subtitle 1 repealed, then a text change of its § 2: `state` */
        mem_ev(&ev[0], 5, sub1, 2);
        mem_ev(&ev[1], 2, s2, 3);
        set_list(ev[1].old, &ev[1].nold, w3, 1);
        set_list(ev[1].nw, &ev[1].nnew, w8, 1);
        return 2;
    case 19: /* a held text change of § 4, then chapter 1 repealed */
        mem_ev(&ev[0], 2, s4, 2);
        ev[0].certain = 0;
        set_list(ev[0].old, &ev[0].nold, w4, 1);
        set_list(ev[0].nw, &ev[0].nnew, w8, 1);
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    default: /* chapter 1 repealed, then its § 2: `state` */
        mem_ev(&ev[0], 5, ch1, 2);
        mem_ev(&ev[1], 5, s2, 3);
        return 2;
    }
}

static void run_mem(const L_unit *base, const size_t *doc, size_t nb, L_ev *ev, size_t ne,
                    unsigned t) {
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
        cik_ap_state_set_doc(&st, doc[i]);
    }
    mem_docs = doc;
    run_case_on(&st, base, nb, NULL, ev, ne, t);
    mem_docs = NULL;
    cik_ap_state_free(&st);
}

static void mem_tables(void) {
    printf("\ndef memRows0 : List String := [");
    first = 1;
    L_unit base[16];
    size_t doc[16];
    size_t nb = mem_base(base, doc);
    for (unsigned k = 0; k < NMEM; k++) {
        L_ev ev[3];
        ev[0] = commence0();
        size_t ne = 1 + mem_tmpl(k, &ev[1]);
        printf("%s\n  \"", first ? "" : ",");
        first = 0;
        run_mem(base, doc, nb, ev, ne, 4);
        putchar('"');
    }
    printf("]\n");
}

/* ---- the hist rows: historical membership of structural repeals (A3 Phase 2.2) ---------- */

/* The mem rows' base. Events: an insertion of § `sec` on `day` (promulgated on `prom`; time
 * unresolved when !dated, held when !certain), ends and other changes; the run is on day 6.
 * § 3 lies between §§ 2 and 4 (chapter 1, its subtitle not established), § 5 between § 4
 * (chapter 1, subtitle 2) and § 6 (chapter 2): not established in either chapter, nor in
 * subtitle 2, established in the part; § 7 after § 6: not established in chapter 2. */
#define NHIST 24

static void hist_insert(L_ev *e, unsigned sec, unsigned day) {
    mem_insert(e, sec);
    e->eff = day;
    e->instr = 20 + sec;
    e->inst = day;
}

static size_t hist_tmpl(unsigned k, L_ev *ev) {
    L_addr ch1 = top1(AP_K_CHAPTER, 1), ch2 = top1(AP_K_CHAPTER, 2), sub2 = top1(AP_K_SUBTITLE, 2),
           part = top1(AP_K_PART, 1), s2 = top1(AP_K_SECTION, 2), s5 = top1(AP_K_SECTION, 5);
    static const unsigned w7[] = {7};
    switch (k) {
    case 0: /* chapter 1 repealed on day 2, § 5 inserted on day 3: never a member, applied */
        mem_ev(&ev[0], 5, ch1, 2);
        hist_insert(&ev[1], 5, 3);
        return 2;
    case 1: /* § 5 inserted on day 2, chapter 1 repealed on day 3: a possible member, refused */
        hist_insert(&ev[0], 5, 2);
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    case 2: /* both on day 3: § 5 may exist at the end, refused */
        hist_insert(&ev[0], 5, 3);
        mem_ev(&ev[1], 5, ch1, 3);
        ev[1].pos = 2;
        return 2;
    case 3: /* the insertion held: § 5 may exist, refused */
        hist_insert(&ev[0], 5, 2);
        ev[0].certain = 0;
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    case 4: /* the insertion of unresolved time, promulgated on day 2: may exist, refused */
    case 5: /* ... promulgated on day 4: cannot exist on day 3, applied */
        hist_insert(&ev[0], 5, 0);
        ev[0].has_eff = 0;
        ev[0].prom = k == 4 ? 2 : 4;
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    case 6: /* the end of unresolved time: may take effect after the insertion on day 3 */
        mem_ev(&ev[0], 5, ch1, 2);
        ev[0].has_eff = 0;
        hist_insert(&ev[1], 5, 3);
        return 2;
    case 7: /* § 3 inserted on day 2, chapter 1 repealed on day 3: an established member, ended */
        hist_insert(&ev[0], 3, 2);
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    case 8: /* § 2 repealed on day 2, chapter 1 on day 3: § 2 stays repealed */
        mem_ev(&ev[0], 5, s2, 2);
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    case 9: /* chapter 1 repealed twice: the second is refused (`state`), nothing comes back */
        mem_ev(&ev[0], 5, ch1, 2);
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    case 10: /* chapter 2 repealed on day 2, § 5 inserted on day 3: chapter 1 untouched */
    case 11: /* ... § 5 inserted on day 2: refused, chapter 1's established members untouched */
        mem_ev(&ev[0], 5, ch2, k == 10 ? 2 : 3);
        hist_insert(&ev[1], 5, k == 10 ? 3 : 2);
        return 2;
    case 12: /* § 7 inserted on day 2 (after chapter 2's last section), chapter 1 repealed */
    case 13: /* ... chapter 2 repealed: § 7 a possible member, refused */
        hist_insert(&ev[0], 7, 2);
        mem_ev(&ev[1], 5, k == 12 ? ch1 : ch2, 3);
        return 2;
    case 14: /* § 5 inserted on day 2, the part repealed on day 3: § 5 an established member */
        hist_insert(&ev[0], 5, 2);
        mem_ev(&ev[1], 5, part, 3);
        return 2;
    case 15: /* subtitle 2 repealed on day 3, § 5 inserted on day 2: refused */
    case 16: /* ... § 5 inserted on day 4: applied */
        hist_insert(&ev[0], 5, k == 15 ? 2 : 4);
        mem_ev(&ev[1], 5, sub2, 3);
        return 2;
    case 17: /* chapter 1's heading changed by a held instruction (a renumbering the automatic
                path cannot type), then the chapter repealed: its members uncertain */
        mem_ev(&ev[0], 4, ch1, 2);
        ev[0].certain = 0;
        set_list(ev[0].nw, &ev[0].nnew, w7, 1);
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    case 18: /* § 5 inserted on day 2 and repealed on day 3, chapter 1 repealed on day 4: it
                exists (repealed) at the end, a possible member, refused */
        hist_insert(&ev[0], 5, 2);
        mem_ev(&ev[1], 5, s5, 3);
        mem_ev(&ev[2], 5, ch1, 4);
        return 3;
    case 19: /* the chapter's annulment, § 5 inserted after it */
        mem_ev(&ev[0], 6, ch1, 2);
        hist_insert(&ev[1], 5, 3);
        return 2;
    case 20: /* a held repeal of chapter 1 on day 2, § 5 inserted on day 3: § 5 not covered */
    case 21: /* ... § 5 inserted on day 2: § 5 covered */
        mem_ev(&ev[0], 5, ch1, k == 20 ? 2 : 3);
        ev[0].certain = 0;
        hist_insert(&ev[1], 5, k == 20 ? 3 : 2);
        return 2;
    case 22: /* chapter 1 repealed on day 3, read on day 2: not yet */
        hist_insert(&ev[0], 3, 2);
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    default: /* § 3 and § 5 inserted on day 2, chapter 1 repealed on day 3: § 3 ended with the
                chapter's established members, § 5 refused, so all of them uncertain */
        hist_insert(&ev[0], 3, 2);
        hist_insert(&ev[1], 5, 2);
        mem_ev(&ev[2], 5, ch1, 3);
        return 3;
    }
}

static void hist_tables(void) {
    printf("\ndef memRows1 : List String := [");
    first = 1;
    L_unit base[16];
    size_t doc[16];
    size_t nb = mem_base(base, doc);
    for (unsigned k = 0; k < NHIST; k++) {
        L_ev ev[4];
        ev[0] = commence0();
        size_t ne = 1 + hist_tmpl(k, &ev[1]);
        printf("%s\n  \"", first ? "" : ",");
        first = 0;
        run_mem(base, doc, nb, ev, ne, k == 22 ? 2 : 6);
        putchar('"');
    }
    printf("]\n");
}

/* ---- the invHist rows: historical membership, the inventory and commencement --------------
 * (A3 Phase 2.2 integration). The hist rows' base and run day (6), with events read through the
 * inventory or under per-section commencement:
 *   0  § 5 inserted on day 2 by a transitional provision (inert), chapter 1 repealed on day 3:
 *      the insertion creates nothing, so the end has no possible member and applies
 *   1  ... by an amendment with all four components: a possible member, refused
 *   2  ... by an amendment without its timing, promulgated on day 4: held, of unresolved time
 *      from day 4, so § 5 cannot exist on day 3: applied
 *   3  ... promulgated on day 2: may exist, refused
 *   4  chapter 1 repealed by a repeal provision with all four components: applied
 *   5  ... read as an amendment (a repeal under it is held): its members covered
 *   6  ... transitional: inert, nothing ends
 *   7  ... a repeal provision without its timing: held, unresolved: members covered
 *   8  the act commenced on day 1 except § 2, chapter 1 repealed on day 3: § 2 (awaiting) is
 *      never commenced, the other members repealed
 *   9  ... and § 2's own commencement on day 4: it stays never commenced (no refusal)
 *  10  the act's commencement of unresolved date (doubt on the date only) from day 1, chapter
 *      1 repealed on day 3: members ended, their wording known, entry into force not
 *  11  ... with § 2 excepted
 *  12  the act commenced on day 1 except § 2, a pre-commencement change of § 2 on day 2 held
 *      (amendment without timing), chapter 1 repealed on day 3
 *  13  § 5 inserted on day 2 by an unclassified provision (held, timing kept), chapter 1
 *      repealed on day 3: may exist, refused */
#define NINVHIST 14

static size_t inv_hist_tmpl(unsigned k, L_ev *ev) {
    L_addr ch1 = top1(AP_K_CHAPTER, 1), s2 = top1(AP_K_SECTION, 2);
    static const unsigned w3[] = {3}, w8[] = {8};
    size_t n = 1;
    ev[0] = commence0();
    switch (k) {
    case 0:
    case 1:
    case 2:
    case 3:
    case 13:
        hist_insert(&ev[1], 5, 2);
        ev[1].inv = k == 0 ? 2 : k == 13 ? 6 : 1;
        ev[1].iev = k == 2 || k == 3 ? 7 : 15;
        if (k == 2 || k == 3)
            ev[1].prom = k == 2 ? 4 : 2;
        mem_ev(&ev[2], 5, ch1, 3);
        return 3;
    case 4:
    case 5:
    case 6:
    case 7:
        mem_ev(&ev[1], 5, ch1, 3);
        ev[1].inv = k == 4 || k == 7 ? 5 : k == 5 ? 1 : 2;
        ev[1].iev = k == 7 ? 7 : 15;
        return 2;
    case 8:
    case 9:
    case 12:
        ev[0].ex[ev[0].nex++] = s2;
        if (k == 12) {
            mem_ev(&ev[n], 2, s2, 2);
            set_list(ev[n].old, &ev[n].nold, w3, 1);
            set_list(ev[n].nw, &ev[n].nnew, w8, 1);
            ev[n].pre = 1;
            ev[n].inv = 1;
            ev[n].iev = 7;
            n++;
        }
        mem_ev(&ev[n++], 5, ch1, 3);
        if (k == 9) {
            mem_ev(&ev[n], 7, s2, 4);
            n++;
        }
        return n;
    default: /* 10, 11 */
        ev[0].has_eff = 0;
        ev[0].certain = 0;
        ev[0].co = 1;
        ev[0].prom = 1;
        if (k == 11)
            ev[0].ex[ev[0].nex++] = s2;
        mem_ev(&ev[1], 5, ch1, 3);
        return 2;
    }
}

static void inv_hist_tables(void) {
    printf("\ndef invHistRows : List String := [");
    first = 1;
    L_unit base[16];
    size_t doc[16];
    size_t nb = mem_base(base, doc);
    inv_mode = 1;
    for (unsigned k = 0; k < NINVHIST; k++)
        for (unsigned t = 2; t <= 6; t += 4) {
            L_ev ev[4];
            memset(ev, 0, sizeof ev);
            size_t ne = inv_hist_tmpl(k, ev);
            printf("%s\n  \"", first ? "" : ",");
            first = 0;
            run_mem(base, doc, nb, ev, ne, t);
            putchar('"');
        }
    inv_mode = 0;
    printf("]\n");
}

/* ---- the ord rows: same-day ordering (A3 Phase 2.3) ------------------------------------- */

/* ordRows0: every pair of the pair templates on one day from one instrument, two instructions
 * (an instrument's own provision order is no evidence of the order of application).
 * ordRows1: the same pairs from two instruments promulgated on different days, the first
 * positioned last in the order key, with the precedence "the second follows the first"
 * (the established order is the only admissible one, whatever the key).
 * ordRows2: triples of four templates from three instruments on one day: no precedence (every
 * order), the third following the first, and a contradictory precedence between the first two
 * (every order again). */
static void ord_tables(void) {
    static const unsigned pt[] = {0, 1, 3, 4, 5, 6, 8, 9, 11, 12, 13, 15, 17, 18, 20};
    const unsigned np = sizeof pt / sizeof pt[0];
    L_unit base[5];
    size_t nb = base_of(0, base);
    for (unsigned c = 0; c < 2; c++) {
        printf("\ndef ordRows%u : List String := [", c);
        first = 1;
        for (unsigned i1 = 0; i1 < np; i1++)
            for (unsigned i2 = 0; i2 < np; i2++) {
                L_ev ev[3];
                ev[0] = commence0();
                memset(&ev[1], 0, 2 * sizeof ev[1]);
                tmpl(pt[i1], &ev[1]);
                tmpl(pt[i2], &ev[2]);
                for (unsigned j = 1; j < 3; j++) {
                    ev[j].certain = 1;
                    ev[j].has_eff = 1;
                    ev[j].eff = 2;
                    ev[j].prom = c == 0 ? 1 : j;
                    ev[j].pos = j;
                    ev[j].inst = c == 0 ? 1 : 3 - j;
                    ev[j].instr = j;
                }
                if (c == 1) {
                    ev[1].prom = 2; /* the first promulgated later and ranked later */
                    ev[2].prom = 1;
                    ev[2].naft = 1;
                    ev[2].aft[0] = 1;
                }
                row(base, nb, ev, 3, 3);
            }
        printf("]\n");
    }
    printf("\ndef ordRows2 : List String := [");
    first = 1;
    static const unsigned tt[] = {0, 3, 6, 8};
    for (unsigned v = 0; v < 3; v++)
        for (unsigned i1 = 0; i1 < 4; i1++)
            for (unsigned i2 = 0; i2 < 4; i2++)
                for (unsigned i3 = 0; i3 < 4; i3++) {
                    L_ev ev[4];
                    ev[0] = commence0();
                    memset(&ev[1], 0, 3 * sizeof ev[1]);
                    tmpl(tt[i1], &ev[1]);
                    tmpl(tt[i2], &ev[2]);
                    tmpl(tt[i3], &ev[3]);
                    for (unsigned j = 1; j < 4; j++) {
                        ev[j].certain = 1;
                        ev[j].has_eff = 1;
                        ev[j].eff = 2;
                        ev[j].prom = 1;
                        ev[j].pos = j;
                        ev[j].inst = 4 - j;
                        ev[j].instr = j;
                    }
                    if (v == 1) {
                        ev[3].naft = 1;
                        ev[3].aft[0] = 1;
                    } else if (v == 2) {
                        ev[1].naft = 1;
                        ev[1].aft[0] = 2;
                        ev[2].naft = 1;
                        ev[2].aft[0] = 1;
                    }
                    row(base, nb, ev, 4, 3);
                }
    printf("]\n");
}

/* ---- the typed rows (correction 7) ------------------------------------------------------- */

/* typRows0: every pair of the pair templates, the first held with a content-only doubt, the
 * second certain a day later (content recovery, or its refusal), with completeness items
 * before and after the date. typRows1: two holds with a content-only doubt (days 2 and 3; the
 * second over units the first may have left with unknown existence), a re-enactment of
 * section 1 (day 4), a content-only hold of a text change of (1) (day 5), then a re-enactment
 * of section 1, (1) or section 2 (day 6): a resolution after an earlier one, whose interval the
 * history keeps; read on day 3 or 6, with a completeness item on day 1, 3, 5 or 7. */
static void typ_tables(void) {
    /* the pair templates, with AnnulText (20) since the integration */
    static const unsigned pt[] = {0, 1, 3, 4, 5, 6, 8, 9, 11, 12, 13, 15, 17, 18, 20};
    const unsigned np = sizeof pt / sizeof pt[0];
    L_unit base[5];
    size_t nb = base_of(0, base);
    printf("\ndef typRows0 : List String := [");
    first = 1;
    for (unsigned i1 = 0; i1 < np; i1++)
        for (unsigned i2 = 0; i2 < np; i2++) {
            L_ev ev[3];
            ev[0] = commence0();
            memset(&ev[1], 0, 2 * sizeof ev[1]);
            tmpl(pt[i1], &ev[1]);
            tmpl(pt[i2], &ev[2]);
            for (unsigned j = 1; j < 3; j++) {
                ev[j].certain = j != 1;
                ev[j].co = j == 1;
                ev[j].has_eff = 1;
                ev[j].eff = j + 1;
                ev[j].prom = 1;
                ev[j].pos = j;
                ev[j].inst = 1;
                ev[j].instr = j;
            }
            nkitems = 2;
            kitems[0] = (ap_kitem){7, cdate(2)};
            kitems[1] = (ap_kitem){8, cdate(4)};
            row(base, nb, ev, 3, 3);
        }
    printf("]\n");
    printf("\ndef typRows1 : List String := [");
    first = 1;
    static const unsigned last[] = {3, 3, 4, 18}, upto[] = {3, 6, 6, 6};
    for (unsigned i1 = 0; i1 < np; i1++)
        for (unsigned b = 0; b < 4; b++) {
            L_ev ev[6];
            ev[0] = commence0();
            memset(&ev[1], 0, 5 * sizeof ev[1]);
            tmpl(pt[i1], &ev[1]);
            tmpl(pt[(i1 + 5) % np], &ev[2]);
            tmpl(3, &ev[3]);
            tmpl(0, &ev[4]);
            tmpl(last[b], &ev[5]);
            for (unsigned j = 1; j < 6; j++) {
                ev[j].certain = j == 3 || j == 5;
                ev[j].co = !ev[j].certain;
                ev[j].has_eff = 1;
                ev[j].eff = j + 1;
                ev[j].prom = 1;
                ev[j].pos = j;
                ev[j].inst = 1;
                ev[j].instr = j;
            }
            nkitems = 1;
            kitems[0] = (ap_kitem){9, cdate(1 + b * 2)};
            row(base, nb, ev, 6, upto[b]);
        }
    printf("]\n");
    nkitems = 0;
}

/* ---- the com rows: per-unit commencement (A3 Phase 2.2) ---------------------------------- */

/* comRows0: the act's general commencement on day 2 with exceptions (none; 2. §; 1. § (1); 1. §
 * and 2. §), then a separate commencement of the excepted 2. § (none; certain on day 4; of
 * unresolved date with a doubt on the date only, from day 4; held on day 4 with an
 * operation-level doubt), with an operation on 2. § on day 3 (none; a pre-commencement text
 * change; a repeal; a pre-commencement re-enactment; a new 1. § (2) inserted before
 * commencement), read on every day 1-5: the day before, of and after each commencement. Then
 * (80 rows) the general commencement itself of unresolved date with a doubt on the date only
 * (from day 2), with each exception set and each commencement of 2. §, without the day-3
 * operation. */
static void com_tables(void) {
    static const unsigned t4[] = {4}, t6[] = {6};
    L_unit base[5];
    size_t nb = base_of(0, base);
    printf("\ndef comRows0 : List String := [");
    first = 1;
    for (unsigned gu = 0; gu < 2; gu++)
        for (unsigned x = 0; x < 4; x++)
            for (unsigned c = 0; c < 4; c++)
                for (unsigned p = 0; p < (gu ? 1u : 5u); p++)
                    for (unsigned t = 1; t <= 5; t++) {
                        L_ev ev[3];
                        size_t ne = 0;
                        ev[ne] = commence0();
                        ev[ne].eff = 2;
                        ev[ne].prom = gu ? 2 : 1;
                        if (gu) {
                            ev[ne].has_eff = 0;
                            ev[ne].certain = 0;
                            ev[ne].co = 1;
                        }
                        if (x == 1 || x == 3)
                            ev[ne].ex[ev[ne].nex++] = A1(2);
                        if (x == 2)
                            ev[ne].ex[ev[ne].nex++] = A2(1, 1);
                        if (x == 3)
                            ev[ne].ex[ev[ne].nex++] = A1(1);
                        ne++;
                        if (c) {
                            L_ev *e = &ev[ne++];
                            memset(e, 0, sizeof *e);
                            e->op = 7;
                            e->target = A1(2);
                            e->prom = c == 2 ? 4 : 1;
                            e->has_eff = c != 2;
                            e->eff = 4;
                            e->certain = c == 1;
                            e->co = c == 2 || c == 3;
                            e->inst = 2;
                            e->instr = 2;
                            e->pos = 1;
                        }
                        if (p) {
                            L_ev *e = &ev[ne++];
                            memset(e, 0, sizeof *e);
                            if (p == 1) {
                                e->op = 2;
                                e->target = A1(2);
                                set_list(e->old, &e->nold, t4, 1);
                                set_list(e->nw, &e->nnew, t6, 1);
                                e->pre = 1;
                            } else if (p == 2) {
                                e->op = 5;
                                e->target = A1(2);
                            } else if (p == 3) {
                                tmpl(18, e);
                                e->pre = 1;
                            } else {
                                tmpl(6, e);
                                e->pre = 1;
                            }
                            e->has_eff = 1;
                            e->eff = 3;
                            e->prom = 1;
                            e->certain = 1;
                            e->inst = 3;
                            e->instr = 3;
                            e->pos = 1;
                        }
                        row(base, nb, ev, ne, t);
                    }
    printf("]\n");
}

/* ---- the inventory rows (A3 Phase 2.2) ---------------------------------------------------- */

/* gateRows: cik_ap_inv_gate for every class number 0-7 (7: one the C does not know), evidence
 * pattern 0-15 and type 0-8. invRows: a template on day 2 read through the inventory (every
 * class, six evidence patterns: all four, each one missing, none), then a certain text change
 * of (1) on day 3 (applied after an inert event, `input` after a held one), read on day 3. */
static void inv_tables(void) {
    printf("\ndef gateRows : List Nat := [");
    for (unsigned c = 0; c < 8; c++)
        for (unsigned b = 0; b < 16; b++)
            for (unsigned k = 0; k < 9; k++)
                printf("%s%u", c || b || k ? ", " : "",
                       cik_ap_inv_gate((uint8_t)c, (uint8_t)b, (uint8_t)k));
    printf("]\n");
    static const unsigned it[] = {0, 2, 3, 4, 8, 9, 10, 11, 20};
    static const unsigned bits[] = {15, 14, 13, 11, 7, 0};
    L_unit base[5];
    size_t nb = base_of(0, base);
    inv_mode = 1;
    printf("\ndef invRows : List String := [");
    first = 1;
    for (unsigned i = 0; i < sizeof it / sizeof it[0]; i++)
        for (unsigned c = 0; c < 7; c++)
            for (unsigned b = 0; b < 6; b++) {
                L_ev ev[3];
                ev[0] = commence0();
                memset(&ev[1], 0, 2 * sizeof ev[1]);
                tmpl(it[i], &ev[1]);
                tmpl(0, &ev[2]);
                for (unsigned j = 1; j < 3; j++) {
                    ev[j].certain = 1;
                    ev[j].has_eff = 1;
                    ev[j].eff = j + 1;
                    ev[j].prom = 1;
                    ev[j].pos = j;
                    ev[j].inst = 1;
                    ev[j].instr = j;
                }
                ev[1].inv = c;
                ev[1].iev = bits[b];
                row(base, nb, ev, 3, 3);
            }
    printf("]\n");
    /* invComRows (A3 Phase 2.2 integration): the inventory's gate on commencements and on
     * changes made before commencement. The act's general commencement (dated on day 2, or of
     * unresolved date from day 2 with a doubt on the date only: the C's force_only), with no
     * exception or with 2. § excepted, read through the inventory (no inventory; transitional;
     * commencement instruction; unclassified; all four components or the timing missing); then
     * none, or a pre-commencement text change of 2. § on day 3 of the amendment class with all
     * four components or without its timing (held, of unresolved time); read on days 1, 2, 3 and
     * 5. A held commencement's doubt is operation-level (no force_only), an inert one never
     * commences anything, an applied one keeps its exceptions and its date-only doubt. */
    static const unsigned t4[] = {4}, t6[] = {6};
    static const unsigned ccls[] = {0, 2, 4, 6}, cbits[] = {15, 7}, days[] = {1, 2, 3, 5};
    printf("\ndef invComRows : List String := [");
    first = 1;
    for (unsigned gu = 0; gu < 2; gu++)
        for (unsigned x = 0; x < 2; x++)
            for (unsigned c = 0; c < 4; c++)
                for (unsigned b = 0; b < (ccls[c] ? 2u : 1u); b++)
                    for (unsigned p = 0; p < 3; p++)
                        for (unsigned t = 0; t < 4; t++) {
                            L_ev ev[2];
                            size_t ne = 0;
                            ev[ne] = commence0();
                            ev[ne].eff = 2;
                            ev[ne].prom = gu ? 2 : 1;
                            if (gu) {
                                ev[ne].has_eff = 0;
                                ev[ne].certain = 0;
                                ev[ne].co = 1;
                            }
                            if (x)
                                ev[ne].ex[ev[ne].nex++] = A1(2);
                            ev[ne].inv = ccls[c];
                            ev[ne].iev = cbits[b];
                            ne++;
                            if (p) {
                                L_ev *e = &ev[ne++];
                                memset(e, 0, sizeof *e);
                                e->op = 2;
                                e->target = A1(2);
                                set_list(e->old, &e->nold, t4, 1);
                                set_list(e->nw, &e->nnew, t6, 1);
                                e->pre = 1;
                                e->has_eff = 1;
                                e->eff = 3;
                                e->prom = 1;
                                e->certain = 1;
                                e->inst = 3;
                                e->instr = 3;
                                e->pos = 1;
                                e->inv = 1;
                                e->iev = p == 1 ? 15 : 7;
                            }
                            row(base, nb, ev, ne, days[t]);
                        }
    printf("]\n");
    inv_mode = 0;
}

static void rep_tables(void);
static void iord_tables(void);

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
    ord_tables();
    typ_tables();
    com_tables();
    own_tables();
    mem_tables();
    inv_tables();
    hist_tables();
    inv_hist_tables();
    rep_tables();
    iord_tables();
    printf("\nend CikLifecycle\n");
}

/* ---- the rep rows: a subtitle's membership-changing replacement (A3 Phase 2.3) ------------
 * The mem rows' base (subtitle 1 heads §§ 1 and 2, subtitle 2 § 4, chapter 2 § 6), run on day 4.
 * A re-enactment of a subtitle with sections is the C's compound; the model re-enacts the
 * nested subtitle, whose subtree holds its established members (Lifecycle.lean § "Membership-
 * changing replacement"):
 *   0  subtitle 1 with §§ 1 and 2: both re-enacted
 *   1  ... with § 1 only: § 2 (omitted) ends, § 1's paragraph ends, §§ 4 and 6 untouched
 *   2  ... held: subtitle 1's members uncertain
 *   3  ... of unresolved time
 *   4  § 3 inserted on day 2 (subtitle 1 not established), then 1 on day 3: refused
 *      `membership` (an omitted possible member), never guessed
 *   5  ... the replacement naming §§ 1 and 2: § 3 still omitted, refused
 *   6  § 5 inserted on day 2 (subtitle 2 not established), subtitle 2 with § 4 on day 3: refused
 *   7  1 on day 2, § 3 inserted on day 3: never a member at the replacement's date, applied
 *   8  1 with a text change of § 4 that does not occur, as one instruction: nothing applies
 *   9  1, then a text change of § 2 on day 3: refused `state`
 *  10  § 2 repealed on day 2, then subtitle 1 with § 1 on day 3: § 2 stays repealed */
#define NREP 11

static void rep_ev(L_ev *e, unsigned day, bool both) {
    static const unsigned w9[] = {9}, w10[] = {10}, w11[] = {11};
    mem_ev(e, 0, top1(AP_K_SUBTITLE, 1), day);
    e->lbl = 1;
    e->npe = both ? 3 : 2;
    e->pe[0].rel = A0();
    e->pe[0].has_title = 1;
    set_list(e->pe[0].tl, &e->pe[0].ntl, w9, 1);
    e->pe[1].rel = A1(1);
    set_list(e->pe[1].t, &e->pe[1].nt, w10, 1);
    if (both) {
        e->pe[2].rel = A1(2);
        set_list(e->pe[2].t, &e->pe[2].nt, w11, 1);
    }
}

static size_t rep_tmpl(unsigned k, L_ev *ev) {
    static const unsigned w9[] = {9}, w3[] = {3}, w8[] = {8}, w12[] = {12};
    switch (k) {
    case 0:
    case 1:
    case 2:
    case 3:
        rep_ev(&ev[0], 2, k == 0);
        ev[0].certain = k != 2;
        ev[0].has_eff = k != 3;
        return 1;
    case 4:
    case 5:
        hist_insert(&ev[0], 3, 2);
        rep_ev(&ev[1], 3, k == 5);
        return 2;
    case 6:
        hist_insert(&ev[0], 5, 2);
        mem_ev(&ev[1], 0, top1(AP_K_SUBTITLE, 2), 3);
        ev[1].lbl = 2;
        ev[1].npe = 2;
        ev[1].pe[0].rel = A0();
        ev[1].pe[0].has_title = 1;
        set_list(ev[1].pe[0].tl, &ev[1].pe[0].ntl, w9, 1);
        ev[1].pe[1].rel = A1(4);
        set_list(ev[1].pe[1].t, &ev[1].pe[1].nt, w12, 1);
        return 2;
    case 7:
        rep_ev(&ev[0], 2, false);
        hist_insert(&ev[1], 3, 3);
        return 2;
    case 8:
        rep_ev(&ev[0], 2, false);
        mem_ev(&ev[1], 2, top1(AP_K_SECTION, 4), 2);
        ev[1].instr = ev[0].instr;
        ev[1].pos = 2;
        set_list(ev[1].old, &ev[1].nold, w3, 1);
        set_list(ev[1].nw, &ev[1].nnew, w8, 1);
        return 2;
    case 9:
        rep_ev(&ev[0], 2, false);
        mem_ev(&ev[1], 2, top1(AP_K_SECTION, 2), 3);
        set_list(ev[1].old, &ev[1].nold, w3, 1);
        set_list(ev[1].nw, &ev[1].nnew, w8, 1);
        return 2;
    default:
        mem_ev(&ev[0], 5, top1(AP_K_SECTION, 2), 2);
        rep_ev(&ev[1], 3, false);
        return 2;
    }
}

static void rep_tables(void) {
    printf("\ndef memRows2 : List String := [");
    first = 1;
    L_unit base[16];
    size_t doc[16];
    size_t nb = mem_base(base, doc);
    for (unsigned k = 0; k < NREP; k++) {
        L_ev ev[4];
        ev[0] = commence0();
        size_t ne = 1 + rep_tmpl(k, &ev[1]);
        printf("%s\n  \"", first ? "" : ",");
        first = 0;
        run_mem(base, doc, nb, ev, ne, 4);
        putchar('"');
    }
    printf("]\n");
}

/* ---- the iord rows: the orders of one instruction's operations (A3 Phase 2.3, iorder) ------
 * The base's (1) reads "B C B" and 2. § "D E D". One instruction on day 2, read on day 3:
 *   0, 1  "B C" → "G C" and "B" → "G" in (1), at one position (TV/2013/252 § 175 (34) a), Mt.
 *         § 9 (2)), in both input orders: the longer first applies both, the shorter first finds
 *         "B" twice and is refused; the orders disagree, (1) is undetermined, naming the
 *         instruction
 *   2, 3  the same at two positions, either first: a position is no execution order
 *   4, 5  "C" → "I" and every "B" → "G" in (1): every order agrees, determined
 *   6     "C" → "H", then "H" → "I": a chain, one order only applies
 *   7     two changes whose words do not occur: every order refused alike
 *   8, 9  the shape twice, in (1) and in 2. § ("D E" → "F E", "D" → "F"): the canonical order
 *         refuses, and only an order taking both longer changes first applies (the product of
 *         the components' orders, not one at a time), in both input orders
 *  10     (2) inserted with "F", and "F" → "H" in (2): only the insertion first applies
 *  11     a text change of (1) and a title of 2. §: no interaction, one order
 *  12, 13 the shape held (one operation uncertain): nothing applies, in either input order
 *  14     eight changes of (1): 8! orders, more than the bound: refused `order`
 *  15, 16 the shape with a change of 2. § in the same instruction: atomic, so 2. § is
 *         undetermined too; one position, and three
 *  17     the shape at positions 1 and 3, another instruction's change of 2. § at 2: the
 *         instruction is one group all the same (its events gathered), so (1) is undetermined
 *  18     2. § inserted (it exists: refused `exists`) and "I" → "G" in (1) (no occurrence:
 *         refused `occurrence`, which keeps (1)'s existence): no interaction, but which refusal
 *         comes first depends on the order, so (1) names the instruction
 * A3 Phase 2.3 (simul): the replacements of one target are one simultaneous substitution, matched
 * against the text in force. Rows 0-3, 8, 9, 15-17 above are now determined ("G C G"), 4-7 and 14
 * substitutions (14: sixteen contested sites, refused `order`); and
 *  19     eight deletions of "B" in (1): 8! orders of a component of non-replacements, more than
 *         the bound: refused `order` (the iorder bound)
 *  20     every "B" → "C" and "C" → "G": no replacement reads another's output, "C G C"
 *  21, 22 "B C" → "G" and "C B" → "H": overlapping words, refused `occurrence`, both input orders
 *  23     "B" → "G" (once) and "C" → "H": "B" occurs twice outside the other's words, refused
 *  24, 25 the § 9 (2) shape with the deletion of "C" in the same instruction: the substitution
 *         and the deletion are ordered, and disagree (the deletion first leaves no "B C"):
 *         undetermined, naming the instruction; both input orders
 *  26     the § 9 (2) shape and the insertion of (2): no interaction, determined
 *  27, 28 "B C" → "G C", "B" → "G" and "C" → "I": the third's only "C" lies in the first's
 *         words, refused; both input orders
 *  29     every "B" → "G" and "C" → "H" on § 1 (its subtree): determined
 *  30     "B" → "G" and "B" → "H" (each once): two admissible assignments that differ, refused
 *  31, 32 rows 24, 25 with the deletion at its own position: a position is no execution order
 *  33, 34 the substitution of rows 24, 25 and its deletion in (1), and the same in 2. § ("D E" →
 *         "F E", "D" → "F", "E" deleted): the canonical order (each deletion first) refuses, only
 *         an order taking both substitutions first applies (the product of the components'
 *         orders), in both input orders
 * On a base whose (1) reads "B B C B C":
 *  35     "B" → "G" (once) and every "B C" → "H": only "B" at the start is its own, "G H H";
 *         an assignment leaving "B C" and its "B" both alone is not admissible (dominance)
 * On a base whose (1) reads "B B B B C":
 *  36     "B B" → "G" and "C" → "H": "B B" occurs at three overlapping places, refused (as an
 *         assignment it would be determined, the middle one) */
#define NIORD 35
#define NIORD2 2

static void iord_txt(L_ev *e, L_addr t, unsigned o0, unsigned o1, unsigned no, unsigned n0,
                     unsigned n1, unsigned nn, int all, unsigned pos) {
    memset(e, 0, sizeof *e);
    e->op = 2;
    e->target = t;
    e->nold = no;
    e->old[0] = o0;
    e->old[1] = o1;
    e->nnew = nn;
    e->nw[0] = n0;
    e->nw[1] = n1;
    e->all = all;
    e->pos = pos;
}

static size_t iord_tmpl(unsigned k, L_ev *ev) {
    size_t n = 0;
    switch (k) {
    case 0:
    case 1:
    case 2:
    case 3: {
        unsigned pl = k == 2 ? 1 : k == 3 ? 2 : 1, ps = k == 2 ? 2 : 1;
        L_ev lg, sh;
        iord_txt(&lg, A2(1, 1), 2, 3, 2, 7, 3, 2, 0, pl);
        iord_txt(&sh, A2(1, 1), 2, 0, 1, 7, 0, 1, 0, ps);
        ev[n++] = k == 1 || k == 3 ? sh : lg;
        ev[n++] = k == 1 || k == 3 ? lg : sh;
        break;
    }
    case 4:
    case 5: {
        L_ev a, b;
        iord_txt(&a, A2(1, 1), 3, 0, 1, 9, 0, 1, 0, 1);
        iord_txt(&b, A2(1, 1), 2, 0, 1, 7, 0, 1, 1, 1);
        ev[n++] = k == 4 ? a : b;
        ev[n++] = k == 4 ? b : a;
        break;
    }
    case 6:
        iord_txt(&ev[n++], A2(1, 1), 3, 0, 1, 8, 0, 1, 0, 1);
        iord_txt(&ev[n++], A2(1, 1), 8, 0, 1, 9, 0, 1, 0, 1);
        break;
    case 7:
        iord_txt(&ev[n++], A2(1, 1), 9, 0, 1, 7, 0, 1, 0, 1);
        iord_txt(&ev[n++], A2(1, 1), 6, 0, 1, 7, 0, 1, 0, 1);
        break;
    case 8:
    case 9: {
        L_ev x[4];
        iord_txt(&x[0], A2(1, 1), 2, 3, 2, 7, 3, 2, 0, 1);
        iord_txt(&x[1], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 1);
        iord_txt(&x[2], A1(2), 4, 5, 2, 6, 5, 2, 0, 1);
        iord_txt(&x[3], A1(2), 4, 0, 1, 6, 0, 1, 0, 1);
        for (unsigned j = 0; j < 4; j++)
            ev[n++] = x[k == 8 ? j : 3 - j];
        break;
    }
    case 10:
        memset(&ev[n], 0, sizeof ev[n]);
        tmpl(6, &ev[n]);
        ev[n++].pos = 1;
        iord_txt(&ev[n++], A2(1, 2), 6, 0, 1, 8, 0, 1, 0, 1);
        break;
    case 11:
        iord_txt(&ev[n++], A2(1, 1), 3, 0, 1, 9, 0, 1, 0, 1);
        memset(&ev[n], 0, sizeof ev[n]);
        tmpl(11, &ev[n]);
        ev[n++].pos = 1;
        break;
    case 12:
    case 13: {
        L_ev lg, sh;
        iord_txt(&lg, A2(1, 1), 2, 3, 2, 7, 3, 2, 0, 1);
        iord_txt(&sh, A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 1);
        lg.certain = 0;
        ev[n++] = k == 12 ? lg : sh;
        ev[n++] = k == 12 ? sh : lg;
        break;
    }
    case 14:
        for (unsigned j = 0; j < 8; j++)
            iord_txt(&ev[n++], A2(1, 1), 2, 0, 1, 1 + j, 0, 1, 0, 1);
        break;
    case 18:
        memset(&ev[n], 0, sizeof ev[n]);
        tmpl(7, &ev[n]);
        ev[n].target = A1(2);
        ev[n].lbl = 2;
        ev[n++].pos = 1;
        iord_txt(&ev[n++], A2(1, 1), 9, 0, 1, 7, 0, 1, 0, 1);
        break;
    case 17:
        iord_txt(&ev[n++], A2(1, 1), 2, 3, 2, 7, 3, 2, 0, 1);
        iord_txt(&ev[n++], A1(2), 5, 0, 1, 6, 0, 1, 0, 2);
        iord_txt(&ev[n++], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 3);
        break;
    case 19:
        for (unsigned j = 0; j < 8; j++) {
            iord_txt(&ev[n], A2(1, 1), 2, 0, 1, 0, 0, 0, 0, 1);
            ev[n++].op = 3;
        }
        break;
    case 20:
        iord_txt(&ev[n++], A2(1, 1), 2, 0, 1, 3, 0, 1, 1, 1);
        iord_txt(&ev[n++], A2(1, 1), 3, 0, 1, 7, 0, 1, 0, 1);
        break;
    case 21:
    case 22: {
        L_ev a, b;
        iord_txt(&a, A2(1, 1), 2, 3, 2, 7, 0, 1, 0, 1);
        iord_txt(&b, A2(1, 1), 3, 2, 2, 8, 0, 1, 0, 1);
        ev[n++] = k == 21 ? a : b;
        ev[n++] = k == 21 ? b : a;
        break;
    }
    case 23:
        iord_txt(&ev[n++], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 1);
        iord_txt(&ev[n++], A2(1, 1), 3, 0, 1, 8, 0, 1, 0, 1);
        break;
    case 24:
    case 25: {
        L_ev x[3];
        iord_txt(&x[0], A2(1, 1), 2, 3, 2, 7, 3, 2, 0, 1);
        iord_txt(&x[1], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 1);
        iord_txt(&x[2], A2(1, 1), 3, 0, 1, 0, 0, 0, 0, 1);
        x[2].op = 3;
        for (unsigned j = 0; j < 3; j++)
            ev[n++] = x[k == 24 ? j : 2 - j];
        break;
    }
    case 26:
        iord_txt(&ev[n++], A2(1, 1), 2, 3, 2, 7, 3, 2, 0, 1);
        iord_txt(&ev[n++], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 1);
        memset(&ev[n], 0, sizeof ev[n]);
        tmpl(6, &ev[n]);
        ev[n++].pos = 1;
        break;
    case 27:
    case 28: {
        L_ev x[3];
        iord_txt(&x[0], A2(1, 1), 2, 3, 2, 7, 3, 2, 0, 1);
        iord_txt(&x[1], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 1);
        iord_txt(&x[2], A2(1, 1), 3, 0, 1, 9, 0, 1, 0, 1);
        for (unsigned j = 0; j < 3; j++)
            ev[n++] = x[k == 27 ? j : 2 - j];
        break;
    }
    case 29:
        iord_txt(&ev[n++], A1(1), 2, 0, 1, 7, 0, 1, 1, 1);
        iord_txt(&ev[n++], A1(1), 3, 0, 1, 8, 0, 1, 0, 1);
        break;
    case 30:
        iord_txt(&ev[n++], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 1);
        iord_txt(&ev[n++], A2(1, 1), 2, 0, 1, 8, 0, 1, 0, 1);
        break;
    case 31:
    case 32: {
        L_ev x[3];
        iord_txt(&x[0], A2(1, 1), 2, 3, 2, 7, 3, 2, 0, 2);
        iord_txt(&x[1], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 2);
        iord_txt(&x[2], A2(1, 1), 3, 0, 1, 0, 0, 0, 0, 1);
        x[2].op = 3;
        for (unsigned j = 0; j < 3; j++)
            ev[n++] = x[k == 31 ? j : 2 - j];
        break;
    }
    case 33:
    case 34: {
        L_ev x[6];
        iord_txt(&x[0], A2(1, 1), 2, 3, 2, 7, 3, 2, 0, 1);
        iord_txt(&x[1], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 1);
        iord_txt(&x[2], A2(1, 1), 3, 0, 1, 0, 0, 0, 0, 1);
        iord_txt(&x[3], A1(2), 4, 5, 2, 6, 5, 2, 0, 1);
        iord_txt(&x[4], A1(2), 4, 0, 1, 6, 0, 1, 0, 1);
        iord_txt(&x[5], A1(2), 5, 0, 1, 0, 0, 0, 0, 1);
        x[2].op = 3;
        x[5].op = 3;
        for (unsigned j = 0; j < 6; j++)
            ev[n++] = x[k == 33 ? j : 5 - j];
        break;
    }
    default: /* 15, 16 */
        iord_txt(&ev[n++], A2(1, 1), 2, 3, 2, 7, 3, 2, 0, 1);
        iord_txt(&ev[n++], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, k == 15 ? 1 : 2);
        iord_txt(&ev[n++], A1(2), 5, 0, 1, 6, 0, 1, 0, k == 15 ? 1 : 3);
        break;
    }
    for (size_t j = 0; j < n; j++) {
        if (k != 12 && k != 13)
            ev[j].certain = 1;
        else if (ev[j].nold == 1)
            ev[j].certain = 1;
        ev[j].has_eff = 1;
        ev[j].eff = 2;
        ev[j].prom = 1;
        ev[j].inst = 1;
        ev[j].instr = k == 17 && j == 1 ? 2 : 1;
    }
    return n;
}

static void iord_tables(void) {
    L_unit base[5];
    size_t nb = base_of(0, base);
    base[2].nt = 3; /* (1): "B C B" */
    base[2].t[0] = 2;
    base[2].t[1] = 3;
    base[2].t[2] = 2;
    base[3].nt = 3; /* 2. §: "D E D" */
    base[3].t[0] = 4;
    base[3].t[1] = 5;
    base[3].t[2] = 4;
    printf("\ndef iordRows : List String := [");
    first = 1;
    for (unsigned k = 0; k < NIORD; k++) {
        L_ev ev[10];
        ev[0] = commence0();
        size_t ne = 1 + iord_tmpl(k, &ev[1]);
        row(base, nb, ev, ne, 3);
    }
    for (unsigned k = 0; k < NIORD2; k++) { /* (A3 Phase 2.3, simul) other texts of (1) */
        static const unsigned t35[] = {2, 2, 3, 2, 3}, t36[] = {2, 2, 2, 2, 3};
        const unsigned *tx = k == 0 ? t35 : t36;
        base[2].nt = 5;
        for (unsigned q = 0; q < base[2].nt; q++)
            base[2].t[q] = tx[q];
        L_ev ev[4];
        ev[0] = commence0();
        if (k == 0) {
            iord_txt(&ev[1], A2(1, 1), 2, 0, 1, 7, 0, 1, 0, 1);
            iord_txt(&ev[2], A2(1, 1), 2, 3, 2, 8, 0, 1, 1, 1);
        } else {
            iord_txt(&ev[1], A2(1, 1), 2, 2, 2, 7, 0, 1, 0, 1);
            iord_txt(&ev[2], A2(1, 1), 3, 0, 1, 8, 0, 1, 0, 1);
        }
        for (unsigned j = 1; j < 3; j++) {
            ev[j].certain = 1;
            ev[j].has_eff = 1;
            ev[j].eff = 2;
            ev[j].prom = 1;
            ev[j].inst = 1;
            ev[j].instr = 1;
        }
        row(base, nb, ev, 3, 3);
    }
    printf("]\n");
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
        if (rnd(10) != 0) {
            ev[ne] = commence0();
            if (rnd(3) == 0) /* a general commencement with exceptions (A3 Phase 2.2) */
                ev[ne].ex[ev[ne].nex++] = rnd(2) ? A1(2) : A2(1, 1);
            if (rnd(6) == 0) { /* of unresolved date, the doubt on the date only */
                ev[ne].has_eff = 0;
                ev[ne].co = 1;
            }
            ne++;
        }
        size_t k = 1 + rnd(6);
        for (size_t j = 0; j < k; j++) {
            L_ev *e = &ev[ne];
            memset(e, 0, sizeof *e);
            tmpl(rnd(NT), e);
            e->certain = rnd(5) != 0;
            e->co = !e->certain && rnd(2);
            e->has_eff = rnd(8) != 0;
            e->prom = rnd(3);
            e->eff = e->prom + rnd(3);
            e->pre = rnd(7) == 0;
            if (e->op == 7 && rnd(3) == 0)
                e->ex[e->nex++] = rnd(2) ? A2(1, 1) : A2(1, 2);
            if (e->op == 7 && !e->has_eff && rnd(2))
                e->co = 1;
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
                if (rnd(2) == 0) /* at its position (A3 Phase 2.3, iorder) */
                    e->pos = ev[ne - 1].pos;
            } else
                e->instr = 10 + (unsigned)ne;
            /* sometimes a precedence on an earlier instruction (A3 Phase 2.3) */
            if (ne > 1 && rnd(3) == 0) {
                e->naft = 1;
                e->aft[0] = 10 + rnd((unsigned)ne);
            }
            ne++;
        }
        nkitems = rnd(3);
        for (size_t q = 0; q < nkitems; q++)
            kitems[q] = (ap_kitem){(uint32_t)q, cdate(1 + rnd(6))};
        run_case(base, nb, ev, ne, 1 + rnd(6));
        nkitems = 0;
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
