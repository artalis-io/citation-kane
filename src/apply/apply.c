/*
 * The experimental reconstruction engine (apply.h): the C of formal/lifecycle's `run`.
 *
 * A step of the model works on whole functions; here the state is the universe of units
 * (every address the base and the events can read or create), changed in place. An
 * instruction is tried operation by operation with a journal of the units it changed, and
 * rolled back when an operation is refused or its input is uncertain (atomicity, design § 5).
 *
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include <string.h>

#include "apply.h"

/* ---- buffers and units ------------------------------------------------------------------- */

static bool buf_set(const cik_alloc *a, ap_buf *b, const char *p, size_t n) {
    b->p = NULL;
    b->n = 0;
    if (n == 0)
        return true;
    if (n > AP_TEXT_MAX)
        return false;
    b->p = cik_malloc(a, n);
    if (!b->p)
        return false;
    memcpy(b->p, p, n);
    b->n = n;
    return true;
}

static void buf_free(const cik_alloc *a, ap_buf *b) {
    cik_free(a, b->p);
    b->p = NULL;
    b->n = 0;
}

static bool buf_eq(const ap_buf *x, const ap_buf *y) {
    return x->n == y->n && (x->n == 0 || memcmp(x->p, y->p, x->n) == 0);
}

static void node_free(const cik_alloc *a, ap_node *u) {
    buf_free(a, &u->text);
    buf_free(a, &u->close);
    buf_free(a, &u->title);
    cik_free(a, u->blk);
    for (uint32_t k = 0; k < u->nhist; k++)
        cik_free(a, u->hist[k].blk);
    cik_free(a, u->hist);
    cik_free(a, u->note);
    cik_free(a, u->chg);
    memset(u, 0, sizeof *u);
}

static bool blk_copy(const cik_alloc *a, ap_blk **out, const ap_blk *in, uint32_t n) {
    *out = NULL;
    if (n == 0)
        return true;
    *out = cik_calloc(a, n, sizeof **out);
    if (!*out)
        return false;
    memcpy(*out, in, n * sizeof *in);
    return true;
}

static bool node_copy(const cik_alloc *a, ap_node *dst, const ap_node *src) {
    memset(dst, 0, sizeof *dst);
    dst->addr = src->addr;
    dst->doc = src->doc;
    memcpy(dst->cont, src->cont, sizeof dst->cont);
    dst->life = src->life;
    dst->det = src->det;
    dst->ex = src->ex;
    dst->wd = src->wd;
    dst->has_title = src->has_title;
    dst->since = src->since;
    dst->made = src->made;
    if (!buf_set(a, &dst->text, src->text.p, src->text.n) ||
        !buf_set(a, &dst->close, src->close.p, src->close.n) ||
        !buf_set(a, &dst->title, src->title.p, src->title.n) ||
        !blk_copy(a, &dst->blk, src->blk, src->nblk))
        goto bad;
    dst->nblk = src->nblk;
    if (src->nhist) {
        dst->hist = cik_calloc(a, src->nhist, sizeof *dst->hist);
        if (!dst->hist)
            goto bad;
        for (uint32_t k = 0; k < src->nhist; k++) {
            dst->hist[k] = src->hist[k];
            dst->hist[k].blk = NULL;
            if (!blk_copy(a, &dst->hist[k].blk, src->hist[k].blk, src->hist[k].nblk))
                goto bad;
            dst->nhist = k + 1;
        }
    }
    if (src->nnote) {
        dst->note = cik_calloc(a, src->nnote, sizeof *dst->note);
        if (!dst->note)
            goto bad;
        memcpy(dst->note, src->note, src->nnote * sizeof *src->note);
        dst->nnote = src->nnote;
    }
    if (src->nchg) {
        dst->chg = cik_calloc(a, src->nchg, sizeof *dst->chg);
        if (!dst->chg)
            goto bad;
        memcpy(dst->chg, src->chg, src->nchg * sizeof *src->chg);
        dst->nchg = src->nchg;
    }
    return true;
bad:
    node_free(a, dst);
    return false;
}

/* ---- the state --------------------------------------------------------------------------- */

cik_status cik_ap_state_init(const cik_alloc *a, ap_state *st) {
    memset(st, 0, sizeof *st);
    if (!a)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: no allocator");
    st->a = a;
    st->cfg.struct_size = sizeof st->cfg;
    return CIK_OK;
}

void cik_ap_state_free(ap_state *st) {
    if (!st || !st->a)
        return;
    for (size_t i = 0; i < st->n; i++)
        node_free(st->a, &st->node[i]);
    cik_free(st->a, st->node);
    cik_free(st->a, st->sticky);
    for (size_t k = 0; k < st->nfsticky; k++)
        cik_free(st->a, st->fsticky[k].ex);
    cik_free(st->a, st->fsticky);
    cik_free(st->a, st->applied);
    const cik_alloc *a = st->a;
    memset(st, 0, sizeof *st);
    st->a = a;
}

static ap_node *find_mut(ap_state *st, const ap_addr *a) {
    for (size_t i = 0; i < st->n; i++)
        if (cik_ap_addr_eq(&st->node[i].addr, a))
            return &st->node[i];
    return NULL;
}

const ap_node *cik_ap_find(const ap_state *st, const ap_addr *a) {
    for (size_t i = 0; i < st->n; i++)
        if (cik_ap_addr_eq(&st->node[i].addr, a))
            return &st->node[i];
    return NULL;
}

static bool grow(const cik_alloc *a, void **p, size_t *cap, size_t need, size_t elem, size_t max) {
    if (need <= *cap)
        return true;
    size_t c = *cap ? *cap : 16;
    while (c < need)
        c *= 2;
    size_t bytes;
    if (c > max || cik_mul_overflow(c, elem, &bytes))
        return false;
    void *q = cik_realloc(a, *p, bytes);
    if (!q)
        return false;
    *p = q;
    *cap = c;
    return true;
}

cik_status cik_ap_state_add(ap_state *st, const ap_addr *addr, uint8_t life, const char *text,
                            size_t tn, const char *close, size_t cn, const char *title, size_t ttn,
                            bool has_title) {
    if (!st || !st->a || !addr || life > AP_NEVER)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: bad unit");
    if (find_mut(st, addr))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: a unit twice in the base");
    if (!grow(st->a, (void **)&st->node, &st->cap, st->n + 1, sizeof *st->node, AP_NODES_MAX))
        return cik_fail(CIK_ERROR_LIMIT, "apply: too many units");
    ap_node *u = &st->node[st->n];
    memset(u, 0, sizeof *u);
    u->addr = *addr;
    u->doc = st->n; /* document order: the base's order unless set (cik_ap_state_set_doc) */
    u->life = life;
    u->det = true;
    u->ex = true;
    u->wd = true;
    u->has_title = has_title;
    u->made = UINT32_MAX;
    if (!buf_set(st->a, &u->text, text, tn) || !buf_set(st->a, &u->close, close, cn) ||
        !buf_set(st->a, &u->title, title, ttn)) {
        node_free(st->a, u);
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
    }
    st->n++;
    return CIK_OK;
}

void cik_ap_state_set_doc(ap_state *st, size_t doc) {
    if (st && st->n)
        st->node[st->n - 1].doc = doc;
}

static bool add_blk(const cik_alloc *a, ap_node *u, ap_blk b);

cik_status cik_ap_state_own(ap_state *st, const ap_addr *addr, const ap_addr *top, uint32_t n) {
    if (!st || !st->a || !addr || !top || n < 2)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: bad ownership");
    ap_node *u = find_mut(st, addr);
    ap_node *t = find_mut(st, top);
    if (!u || !t || !cik_ap_prefix(top, addr))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT,
                        "apply: ownership names a unit not in the base");
    u->det = false;
    u->ex = true;
    u->wd = false;
    if (!add_blk(st->a, u, (ap_blk){AP_B_OWNER, 0, (uint32_t)(t - st->node), n}))
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
    return CIK_OK;
}

/* An absent unit of the universe (every address an event can read or create). */
static cik_status ensure(ap_state *st, const ap_addr *a) {
    for (uint8_t k = 0; k <= a->n; k++) {
        ap_addr p = *a;
        p.n = k;
        if (!find_mut(st, &p)) {
            cik_status s = cik_ap_state_add(st, &p, AP_ABSENT, NULL, 0, NULL, 0, NULL, 0, false);
            if (s != CIK_OK)
                return s;
        }
    }
    return CIK_OK;
}

cik_status cik_ap_state_clone(const ap_state *st, ap_state *out) {
    memset(out, 0, sizeof *out);
    out->a = st->a;
    out->nbase = st->nbase;
    out->cfg = st->cfg;
    if (st->n) {
        out->node = cik_calloc(st->a, st->n, sizeof *out->node);
        if (!out->node)
            goto bad;
        out->cap = st->n;
        for (size_t i = 0; i < st->n; i++) {
            if (!node_copy(st->a, &out->node[i], &st->node[i]))
                goto bad;
            out->n = i + 1;
        }
    }
    if (st->nsticky) {
        out->sticky = cik_calloc(st->a, st->nsticky, sizeof *out->sticky);
        if (!out->sticky)
            goto bad;
        memcpy(out->sticky, st->sticky, st->nsticky * sizeof *st->sticky);
        out->nsticky = out->capsticky = st->nsticky;
    }
    if (st->nfsticky) {
        out->fsticky = cik_calloc(st->a, st->nfsticky, sizeof *out->fsticky);
        if (!out->fsticky)
            goto bad;
        out->capfsticky = st->nfsticky;
        for (size_t k = 0; k < st->nfsticky; k++) {
            out->fsticky[k].t = st->fsticky[k].t;
            if (st->fsticky[k].nex) {
                out->fsticky[k].ex = cik_calloc(st->a, st->fsticky[k].nex, sizeof(ap_addr));
                if (!out->fsticky[k].ex)
                    goto bad;
                memcpy(out->fsticky[k].ex, st->fsticky[k].ex, st->fsticky[k].nex * sizeof(ap_addr));
                out->fsticky[k].nex = st->fsticky[k].nex;
            }
            out->nfsticky = k + 1;
        }
    }
    if (st->napplied) {
        out->applied = cik_calloc(st->a, st->napplied, sizeof *out->applied);
        if (!out->applied)
            goto bad;
        memcpy(out->applied, st->applied, st->napplied * sizeof *st->applied);
        out->napplied = out->capapplied = st->napplied;
    }
    return CIK_OK;
bad:
    cik_ap_state_free(out);
    return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
}

/* ---- names ------------------------------------------------------------------------------- */

const char *cik_ap_life_name(uint8_t life) {
    static const char *const n[] = {"absent", "awaiting", "in_force", "repealed",
                                    "never_commenced"};
    return life <= AP_NEVER ? n[life] : "?";
}

const char *cik_ap_refusal_name(uint8_t r) {
    static const char *const n[] = {
        "absent",  "exists", "occurrence", "label",    "state",      "anchor", "uncertain_input",
        "context", "scope",  "boundary",   "compound", "membership", "order"};
    return r <= AP_R_ORDER ? n[r] : "?";
}

/* ---- operation types (apply.h): one table, no conversions -------------------------------- */

static const struct {
    const char *name, *type;
    uint8_t cls;
} op_table[AP_OP_KINDS] = {
    [AP_OP_REENACT] = {"REENACT", "ReEnactUnit", AP_CL_STRUCTURE},
    [AP_OP_INSERT] = {"INSERT", "Insert", AP_CL_STRUCTURE},
    [AP_OP_REPLACE_TEXT] = {"REPLACE_TEXT", "ReplaceText", AP_CL_TEXT},
    [AP_OP_REPEAL_TEXT] = {"REPEAL_TEXT", "DeleteText", AP_CL_TEXT},
    [AP_OP_REPLACE_TITLE] = {"REPLACE_TITLE", "ReplaceTitle", AP_CL_TITLE},
    [AP_OP_REPEAL] = {"REPEAL", "RepealUnit", AP_CL_END},
    [AP_OP_ANNUL] = {"ANNUL", "AnnulUnit", AP_CL_END},
    [AP_OP_COMMENCE] = {"COMMENCE", "Commence", AP_CL_COMMENCE},
    [AP_OP_ANNUL_TEXT] = {"ANNUL_TEXT", "AnnulText", AP_CL_TEXT},
    [AP_OP_UNKNOWN] = {"UNKNOWN", "Unknown", AP_CL_NONE},
};

uint8_t cik_ap_op_class(uint8_t op) {
    if (op == AP_OP_SIM)
        return AP_CL_TEXT;
    return op < AP_OP_KINDS ? op_table[op].cls : AP_CL_NONE;
}

const char *cik_ap_op_name(uint8_t op) {
    return op < AP_OP_KINDS ? op_table[op].name : "?";
}

const char *cik_ap_op_type(uint8_t op) {
    return op < AP_OP_KINDS ? op_table[op].type : "?";
}

bool cik_ap_scope_typed(const ap_event *e) {
    switch (cik_ap_op_class(e->op)) {
    case AP_CL_TEXT:
        return e->old.n != 0; /* the words it acts on */
    case AP_CL_END:
        if (e->old.n != 0) /* a unit-level end never carries words */
            return false;
        return e->scope == AP_SCOPE_WHOLE;
    case AP_CL_COMMENCE:
        return e->old.n == 0 && e->scope == AP_SCOPE_WHOLE;
    case AP_CL_STRUCTURE:
    case AP_CL_TITLE:
        return e->old.n == 0;
    default:
        return false; /* UNKNOWN: held only */
    }
}

const char *cik_ap_blk_name(uint8_t k) {
    static const char *const n[] = {
        "held",      "time_unresolved",  "refused", "uncertain_input", "same_date_conflict",
        "ownership", "instruction_order"};
    return k <= AP_B_IORDER ? n[k] : "?";
}

/* ---- texts ------------------------------------------------------------------------------- */

static bool live(uint8_t life) {
    return life == AP_AWAITING || life == AP_IN_FORCE;
}

/* Non-overlapping occurrences, left to right (the model's `count`). */
static size_t count_in(const char *t, size_t n, const char *old, size_t on) {
    size_t c = 0;
    if (on == 0)
        return 0;
    for (size_t p = 0; p + on <= n;) {
        if (memcmp(t + p, old, on) == 0) {
            c++;
            p += on;
        } else
            p++;
    }
    return c;
}

/* Replaces every occurrence in [b, e) of buf (the model's `replAll`). */
static bool replace_in(const cik_alloc *a, ap_buf *buf, size_t b, size_t e, const ap_buf *old,
                       const ap_buf *new_) {
    size_t c = count_in(buf->p ? buf->p + b : "", e - b, old->p, old->n);
    if (c == 0)
        return true;
    size_t grow_by = new_->n > old->n ? (new_->n - old->n) : 0, extra;
    if (cik_mul_overflow(c, grow_by, &extra) || buf->n + extra > AP_TEXT_MAX)
        return false;
    size_t cap = buf->n + extra;
    char *out = cap ? cik_malloc(a, cap) : NULL;
    if (cap && !out)
        return false;
    size_t o = 0;
    memcpy(out, buf->p, b);
    o = b;
    for (size_t p = b; p < e;) {
        if (p + old->n <= e && memcmp(buf->p + p, old->p, old->n) == 0) {
            if (new_->n)
                memcpy(out + o, new_->p, new_->n);
            o += new_->n;
            p += old->n;
        } else
            out[o++] = buf->p[p++];
    }
    if (buf->n > e)
        memcpy(out + o, buf->p + e, buf->n - e);
    o += buf->n - e;
    cik_free(a, buf->p);
    buf->p = o ? out : NULL;
    if (!o)
        cik_free(a, out);
    buf->n = o;
    return true;
}

static bool is_ws(char c) {
    return c == ' ' || c == '\n' || c == '\t' || c == '\r';
}

/* ---- layout-equivalent occurrences (formal/match/MatchDefs.lean) ------------------------- */

static bool ascii_letter(unsigned b) {
    return (b >= 65 && b <= 90) || (b >= 97 && b <= 122);
}

static bool digit_b(unsigned b) {
    return b >= 48 && b <= 57;
}

static bool cont_b(unsigned b) {
    return b >= 0x80 && b < 0xC0;
}

static bool latin_lead(unsigned b) {
    return b == 0xC3 || b == 0xC4 || b == 0xC5;
}

/* The character ending w[0, k) is a letter (the model's letterL on the reversed prefix). */
static bool letter_l(const unsigned char *w, size_t k) {
    if (!k)
        return false;
    unsigned b = w[k - 1];
    if (b < 0x80)
        return ascii_letter(b);
    return cont_b(b) && k >= 2 && latin_lead(w[k - 2]);
}

/* ... a character after which a line break stands for an inter-word space (safeL). */
static bool safe_l(const unsigned char *w, size_t k) {
    if (!k)
        return false;
    unsigned b = w[k - 1];
    if (letter_l(w, k) || digit_b(b))
        return true;
    if (b < 0x80)
        return b == '.' || b == ',' || b == ';' || b == ':' || b == ')' || b == ']' || b == '?' ||
               b == '!' || b == '%';
    return (b == 0xA7 && k >= 2 && w[k - 2] == 0xC2) ||
           ((b == 0x9D || b == 0x99) && k >= 3 && w[k - 2] == 0x80 && w[k - 3] == 0xE2);
}

/* The character starting w[0, n) is a letter (letterR). */
static bool letter_r(const unsigned char *w, size_t n) {
    if (!n)
        return false;
    if (w[0] < 0x80)
        return ascii_letter(w[0]);
    return latin_lead(w[0]) && n >= 2 && cont_b(w[1]);
}

/* ... a character before which a line break stands for an inter-word space (safeR). */
static bool safe_r(const unsigned char *w, size_t n) {
    if (!n)
        return false;
    unsigned b = w[0];
    if (letter_r(w, n) || digit_b(b) || b == '(' || b == '[')
        return true;
    return (b == 0xC2 && n >= 2 && w[1] == 0xA7) ||
           (b == 0xE2 && n >= 3 && w[1] == 0x80 && (w[2] == 0x9E || w[2] == 0x9C));
}

/* Byte k of w[0, n) in the canonical form: a rule-1 line break is a space (canonAt). */
static unsigned char lay_byte(const unsigned char *w, size_t n, size_t k) {
    unsigned char c = w[k];
    if (c == '\n' && safe_l(w, k) && safe_r(w + k + 1, n - k - 1))
        return ' ';
    return c;
}

/* t[p, p + on) is layout-equivalent to old (layAt; the caller has p + on <= n). */
static bool lay_at(const char *t, size_t p, const char *old, size_t on) {
    const unsigned char *w = (const unsigned char *)t + p, *o = (const unsigned char *)old;
    for (size_t k = 0; k < on; k++)
        if (lay_byte(w, on, k) != lay_byte(o, on, k))
            return false;
    return true;
}

void cik_ap_occ(const char *t, size_t n, const char *old, size_t on, ap_occ *r) {
    memset(r, 0, sizeof *r);
    if (!on || !t)
        return;
    size_t last = SIZE_MAX;
    for (size_t p = 0; p + on <= n; p++) {
        if (memcmp(t + p, old, on) == 0)
            r->ex_pos++;
        if (lay_at(t, p, old, on)) {
            if (last != SIZE_MAX && p < last + on)
                r->overlap = true;
            last = p;
            r->eq_pos++;
        }
    }
    r->ex = count_in(t, n, old, on);
}

bool cik_ap_occ_layout(const ap_occ *r) {
    return r->eq_pos != r->ex_pos;
}

bool cik_ap_occ_ok(const ap_occ *r, bool all) {
    if (cik_ap_occ_layout(r))
        return all ? r->eq_pos >= 1 && !r->overlap : r->eq_pos == 1;
    return all ? r->ex >= 1 : r->ex == 1;
}

size_t cik_ap_occ_starts(const char *t, size_t n, const char *old, size_t on, bool layout,
                         size_t *out, size_t cap) {
    size_t c = 0;
    if (!on || !t)
        return 0;
    for (size_t p = 0; p + on <= n;) {
        bool m = layout ? lay_at(t, p, old, on) : memcmp(t + p, old, on) == 0;
        if (m) {
            if (c < cap)
                out[c] = p;
            c++;
        }
        p += m && !layout ? on : 1;
    }
    return c;
}

/* A hyphen at p, a line break after it, letters on both sides (softAt). */
static bool soft_at(const unsigned char *s, size_t n, size_t p) {
    return p + 1 < n && s[p] == '-' && s[p + 1] == '\n' && letter_l(s, p) &&
           letter_r(s + p + 2, n - p - 2);
}

static bool in_ev(const size_t *ev, size_t nev, size_t p) {
    for (size_t k = 0; k < nev; k++)
        if (ev[k] == p)
            return true;
    return false;
}

size_t cik_ap_unwrap(const char *t, size_t n, const size_t *ev, size_t nev, char *out,
                     size_t *map) {
    const unsigned char *s = (const unsigned char *)t;
    size_t o = 0;
    for (size_t i = 0; i < n; i++) {
        bool rm = (in_ev(ev, nev, i) && soft_at(s, n, i)) ||
                  (i > 0 && in_ev(ev, nev, i - 1) && soft_at(s, n, i - 1));
        if (rm)
            continue;
        out[o] = t[i];
        map[o++] = i;
    }
    return o;
}

/* Replaces every layout-equivalent occurrence in [b, e) of buf (non-overlapping: the
 * precondition refused overlaps), as replace_in does the byte-exact ones. */
static bool replace_lay(const cik_alloc *a, ap_buf *buf, size_t b, size_t e, const ap_buf *old,
                        const ap_buf *new_) {
    size_t c = cik_ap_occ_starts(buf->p ? buf->p + b : "", e - b, old->p, old->n, true, NULL, 0);
    if (c == 0)
        return true;
    size_t grow_by = new_->n > old->n ? (new_->n - old->n) : 0, extra;
    if (cik_mul_overflow(c, grow_by, &extra) || buf->n + extra > AP_TEXT_MAX)
        return false;
    size_t cap = buf->n + extra;
    char *out = cap ? cik_malloc(a, cap) : NULL;
    if (cap && !out)
        return false;
    memcpy(out, buf->p, b);
    size_t o = b;
    for (size_t p = b; p < e;) {
        if (p + old->n <= e && lay_at(buf->p, p, old->p, old->n)) {
            if (new_->n)
                memcpy(out + o, new_->p, new_->n);
            o += new_->n;
            p += old->n;
        } else
            out[o++] = buf->p[p++];
    }
    if (buf->n > e)
        memcpy(out + o, buf->p + e, buf->n - e);
    o += buf->n - e;
    cik_free(a, buf->p);
    buf->p = o ? out : NULL;
    if (!o)
        cik_free(a, out);
    buf->n = o;
    return true;
}

/* The n-th sentence (1-based) of t[b, e): ends at ". " or ".\n" before an upper-case letter,
 * unless the word before the full stop is a number or a short capitalised abbreviation
 * ("Mt.", "Ptk."). */
static bool sentence_span(const char *t, size_t b, size_t e, uint32_t nth, size_t *sb, size_t *se) {
    size_t start = b;
    uint32_t k = 1;
    for (size_t p = b; p < e; p++) {
        if (t[p] != '.' || p + 2 > e)
            continue;
        if (p + 1 < e && !is_ws(t[p + 1]))
            continue;
        size_t q = p + 1;
        while (q < e && is_ws(t[q]))
            q++;
        bool upper =
            q < e &&
            ((t[q] >= 'A' && t[q] <= 'Z') ||
             ((unsigned char)t[q] == 0xC3 && q + 1 < e && (unsigned char)t[q + 1] < 0xA0) ||
             ((unsigned char)t[q] == 0xC5 && q + 1 < e &&
              ((unsigned char)t[q + 1] == 0x90 || (unsigned char)t[q + 1] == 0xB0)));
        if (!upper && q < e)
            continue;
        size_t w = p;
        while (w > start && !is_ws(t[w - 1]))
            w--;
        bool number = w < p && t[w] >= '0' && t[w] <= '9';
        bool abbrev = w < p && p - w <= 5 && t[w] >= 'A' && t[w] <= 'Z';
        if (number || abbrev)
            continue;
        if (k == nth) {
            *sb = start;
            *se = p + 1;
            return true;
        }
        k++;
        start = q;
    }
    if (k == nth && start < e) {
        *sb = start;
        *se = e;
        return true;
    }
    return false;
}

/* ---- events, as the model's single-target operations ------------------------------------- */

typedef struct {
    const ap_event *e;
    ap_addr target;
    const ap_part *pay; /* parts relative to target (REENACT, INSERT) */
    uint32_t npay;
    char lbl[AP_LABEL_MAX];
    /* a member a subtitle's replacement omits (A3 Phase 2.3): the REENACT ends the target's
     * subtree (the model's effOp on a nested member outside the payload) */
    bool end;
} ap_uop;

static ap_addr parent_of(const ap_addr *a) {
    ap_addr p = *a;
    if (p.n)
        p.n--;
    return p;
}

static const char *last_label(const ap_addr *a) {
    return a->n ? a->s[a->n - 1].label : NULL;
}

/* Is a sibling of the range [from, to] (same parent, kind, label between)? */
static bool in_range(const ap_target *t, const ap_addr *a) {
    if (!t->range)
        return cik_ap_addr_eq(&t->from, a);
    if (a->n != t->from.n || a->n == 0)
        return false;
    ap_addr pa = parent_of(a), pf = parent_of(&t->from);
    if (!cik_ap_addr_eq(&pa, &pf))
        return false;
    const ap_step *s = &a->s[a->n - 1];
    if (s->kind != t->from.s[t->from.n - 1].kind)
        return false;
    return cik_ap_label_cmp(s->label, last_label(&t->from)) >= 0 &&
           cik_ap_label_cmp(s->label, last_label(&t->to)) <= 0;
}

/* ---- compounds: a subtitle with its sections (C only; design § 10) ---------------------- */

#define PRE_OK (-1)

static bool is_container(uint8_t kind) {
    return kind == AP_K_PART || kind == AP_K_CHAPTER || kind == AP_K_SUBTITLE;
}

/* Is the address under one of a compound payload's sections ("§ 196" in "87. A … 196. § …")? */
static bool compound_covers(const ap_event *e, const ap_addr *a) {
    if (!e->nsec || !e->top || e->label_bad || a->n == 0 || a->s[0].kind != AP_K_SECTION)
        return false;
    for (uint32_t j = 1; j < e->ntop; j++)
        if (!strcmp(a->s[0].label, e->pay[e->top[j]].label))
            return true;
    return false;
}

/* A base unit's place in the act's document order (its doc, the byte where its text starts in
 * the act's text, or its index when the base gives none); never the base's list order, which
 * is nested (a part's containers come before its sections). */
static size_t doc_of(const ap_state *st, size_t i) {
    return st->node[i].doc;
}

/* ---- container membership (A3 Phase 2.1 integration; design § 13) ------------------------ */

static size_t base_count(const ap_state *st) {
    return st->nbase && st->nbase <= st->n ? st->nbase : st->n;
}

static size_t node_index(const ap_state *st, const ap_addr *a) {
    const ap_node *u = cik_ap_find(st, a);
    return u ? (size_t)(u - st->node) : SIZE_MAX;
}

static bool top_unit(const ap_addr *a, ap_addr *out) {
    if (a->n == 0)
        return false;
    *out = *a;
    out->n = 1;
    return true;
}

/* The base container of kind k (AP_K_PART, AP_K_CHAPTER, AP_K_SUBTITLE) of base top-level unit
 * i, by document order: the last container of kind k before it, with no container of a higher
 * level between them. SIZE_MAX when none. Quadratic; cik_ap_prepare caches it (cont). */
static size_t base_cont_scan(const ap_state *st, size_t i, uint8_t k) {
    size_t nb = base_count(st), best = SIZE_MAX, di = doc_of(st, i);
    if (st->node[i].addr.n != 1 || k >= st->node[i].addr.s[0].kind)
        return SIZE_MAX;
    for (size_t j = 0; j < nb; j++) {
        const ap_addr *x = &st->node[j].addr;
        if (x->n == 1 && x->s[0].kind == k && doc_of(st, j) < di &&
            (best == SIZE_MAX || doc_of(st, j) > doc_of(st, best)))
            best = j;
    }
    if (best == SIZE_MAX)
        return SIZE_MAX;
    for (size_t j = 0; j < nb; j++) {
        const ap_addr *x = &st->node[j].addr;
        if (x->n == 1 && is_container(x->s[0].kind) && x->s[0].kind < k &&
            doc_of(st, j) > doc_of(st, best) && doc_of(st, j) < di)
            return SIZE_MAX;
    }
    return best;
}

static void cache_containers(ap_state *st) {
    size_t nb = base_count(st);
    for (size_t i = 0; i < st->n; i++)
        for (uint8_t k = 0; k < 3; k++) {
            size_t c = i < nb ? base_cont_scan(st, i, (uint8_t)(AP_K_PART + k)) : SIZE_MAX;
            st->node[i].cont[k] = c == SIZE_MAX ? UINT32_MAX : (uint32_t)c;
        }
}

static size_t base_cont(const ap_state *st, size_t i, uint8_t k) {
    if (i >= base_count(st) || k < AP_K_PART || k > AP_K_SUBTITLE)
        return SIZE_MAX;
    uint32_t c = st->node[i].cont[k - AP_K_PART];
    return c == UINT32_MAX ? SIZE_MAX : c;
}

/* Chapters are numbered in Roman numerals ("XVII", "XVII/A"): their order by value. */
static unsigned long roman(const char **p) {
    unsigned long v = 0, prev = 0;
    for (;; (*p)++) {
        unsigned long d = **p == 'I'   ? 1
                          : **p == 'V' ? 5
                          : **p == 'X' ? 10
                          : **p == 'L' ? 50
                          : **p == 'C' ? 100
                          : **p == 'D' ? 500
                          : **p == 'M' ? 1000
                                       : 0;
        if (!d || v > 100000ul)
            break;
        v += d;
        if (d > prev && prev)
            v -= 2 * prev;
        prev = d;
    }
    return v;
}

static int cont_label_cmp(uint8_t kind, const char *a, const char *b) {
    if (kind != AP_K_CHAPTER)
        return cik_ap_label_cmp(a, b);
    unsigned long va = roman(&a), vb = roman(&b);
    if (va != vb)
        return va < vb ? -1 : 1;
    int c = strcmp(a, b);
    return c < 0 ? -1 : c > 0 ? 1 : 0;
}

/* A container added after the base, not absent, of c's level or higher, whose heading may
 * follow c's: its label predecessor of its kind in the base is c, or contains c. */
static bool added_heading_in(const ap_state *st, size_t ci) {
    size_t nb = base_count(st);
    uint8_t kc = st->node[ci].addr.s[0].kind;
    for (size_t j = nb; j < st->n; j++) {
        const ap_node *v = &st->node[j];
        if (v->addr.n != 1 || !is_container(v->addr.s[0].kind) || v->addr.s[0].kind > kc ||
            (v->life == AP_ABSENT && v->det))
            continue;
        size_t p = SIZE_MAX;
        for (size_t q = 0; q < nb; q++) {
            const ap_addr *y = &st->node[q].addr;
            uint8_t kv = v->addr.s[0].kind;
            if (y->n == 1 && y->s[0].kind == kv &&
                cont_label_cmp(kv, y->s[0].label, v->addr.s[0].label) < 0 &&
                (p == SIZE_MAX ||
                 cont_label_cmp(kv, y->s[0].label, st->node[p].addr.s[0].label) > 0))
                p = q;
        }
        if (p != SIZE_MAX && (p == ci || base_cont(st, ci, v->addr.s[0].kind) == p))
            return true;
    }
    return false;
}

/* 1, 0 or -1 (cik_ap_member) for node indices. */
static int member_ix(const ap_state *st, size_t ci, size_t xi) {
    size_t nb = base_count(st);
    const ap_addr *c = &st->node[ci].addr, *x = &st->node[xi].addr;
    if (c->n != 1 || x->n != 1 || !is_container(c->s[0].kind) || xi == ci ||
        x->s[0].kind <= c->s[0].kind)
        return 0;
    if (ci >= nb)
        return xi < nb ? 0 : -1; /* an added container: no base unit, no established member */
    if (xi < nb) {
        if (base_cont(st, xi, c->s[0].kind) != ci)
            return 0;
        return added_heading_in(st, ci) ? -1 : 1;
    }
    /* added after the base: its label neighbours of its kind in the base */
    size_t p = SIZE_MAX, q = SIZE_MAX;
    for (size_t j = 0; j < nb; j++) {
        const ap_addr *y = &st->node[j].addr;
        if (y->n != 1 || y->s[0].kind != x->s[0].kind)
            continue;
        uint8_t kx = x->s[0].kind;
        int cmp = cont_label_cmp(kx, y->s[0].label, x->s[0].label);
        if (cmp < 0 &&
            (p == SIZE_MAX || cont_label_cmp(kx, y->s[0].label, st->node[p].addr.s[0].label) > 0))
            p = j;
        if (cmp > 0 &&
            (q == SIZE_MAX || cont_label_cmp(kx, y->s[0].label, st->node[q].addr.s[0].label) < 0))
            q = j;
    }
    int mp = p == SIZE_MAX ? 0 : member_ix(st, ci, p),
        mq = q == SIZE_MAX ? 0 : member_ix(st, ci, q);
    if (mp < 0 || mq < 0)
        return -1;
    return mp && mq ? 1 : !mp && !mq ? 0 : -1;
}

int cik_ap_member(const ap_state *st, const ap_addr *c, const ap_addr *x) {
    size_t ci = node_index(st, c), xi = node_index(st, x);
    return ci == SIZE_MAX || xi == SIZE_MAX ? 0 : member_ix(st, ci, xi);
}

bool cik_ap_base_container(const ap_state *st, const ap_addr *x, uint8_t kind, ap_addr *out) {
    size_t xi = node_index(st, x);
    size_t c = xi == SIZE_MAX ? SIZE_MAX : base_cont(st, xi, kind);
    if (c == SIZE_MAX)
        return false;
    *out = st->node[c].addr;
    return true;
}

/* A unit-level end (RepealUnit, AnnulUnit) of one container: its node index, else SIZE_MAX.
 * Its scope is the container's own subtree and every established member's; a held or refused
 * one, typed or not (an ANNUL carrying words is refused `scope`), covers its members too. */
static size_t container_end(const ap_state *st, const ap_event *e) {
    if (cik_ap_op_class(e->op) != AP_CL_END || e->nt != 1 || e->t[0].range || e->t[0].from.n != 1 ||
        !is_container(e->t[0].from.s[0].kind))
        return SIZE_MAX;
    return node_index(st, &e->t[0].from);
}

/* The model's `date`: the effective date, or the promulgation when the time is unresolved. */
static uint32_t ev_date(const ap_event *e) {
    return e->eff ? e->eff : e->prom;
}

/* May the unit at node index xi exist at date d (cik_ap_may_exist)? */
static bool may_exist_ix(const ap_state *st, size_t xi, uint32_t d) {
    return xi < base_count(st) || st->node[xi].made <= d;
}

bool cik_ap_may_exist(const ap_state *st, const ap_addr *x, uint32_t d) {
    size_t xi = node_index(st, x);
    return xi != SIZE_MAX && may_exist_ix(st, xi, d);
}

/* The date an end's membership is read at: its effective date; an unresolved time may take
 * effect at any later step, so every date (UINT32_MAX). */
static uint32_t end_when(const ap_event *e) {
    return e->eff ? e->eff : UINT32_MAX;
}

/* Membership of node xi in container ci for an end read at date d: 1, 0, or -1 for a possible
 * member that may exist at d. A unit of unestablished membership that cannot exist by d is no
 * member of the container at d (historical membership, design § 15). */
static int member_hist(const ap_state *st, size_t ci, size_t xi, uint32_t d) {
    int m = member_ix(st, ci, xi);
    return m < 0 && !may_exist_ix(st, xi, d) ? 0 : m;
}

/* The membership of the unit at a (its top-level unit) in container ci at date d: 1, 0, -1. */
static int member_at(const ap_state *st, size_t ci, const ap_addr *a, uint32_t d) {
    ap_addr x;
    if (!top_unit(a, &x))
        return 0;
    size_t xi = node_index(st, &x);
    return xi == SIZE_MAX ? 0 : member_hist(st, ci, xi, d);
}

/* An event of any type on one container: its node index, else SIZE_MAX. */
static size_t container_target(const ap_state *st, const ap_event *e) {
    if (e->nt != 1 || e->t[0].range || e->t[0].from.n != 1 || !is_container(e->t[0].from.s[0].kind))
        return SIZE_MAX;
    return node_index(st, &e->t[0].from);
}

/* Does an event on a container cover a (marking: a held, refused or unresolved event leaves
 * them uncertain)? Any event covers the container's subtree and its established members'
 * (the model nests them under it: a completion of a held change of a container may end
 * them, A3 Phase 2.2); an end also every possible member's at its date. */
static bool cont_covers(const ap_state *st, const ap_event *e, const ap_addr *a) {
    size_t ci = container_target(st, e);
    if (ci == SIZE_MAX)
        return false;
    int m = member_at(st, ci, a, end_when(e));
    return container_end(st, e) != SIZE_MAX ? m != 0 : m == 1;
}

/* The first top-level base unit after document position d of the kind (AP_K_SECTION), or of
 * any container kind (AP_K_ROOT), or of the subtitle kind (AP_K_SUBTITLE); SIZE_MAX if none. */
static size_t next_top(const ap_state *st, size_t nb, size_t d, uint8_t kind) {
    size_t best = SIZE_MAX;
    for (size_t j = 0; j < nb; j++) {
        const ap_addr *x = &st->node[j].addr;
        if (x->n != 1 || doc_of(st, j) <= d)
            continue;
        uint8_t k = x->s[0].kind;
        bool want = kind == AP_K_ROOT ? is_container(k) : k == kind;
        if (want && (best == SIZE_MAX || doc_of(st, j) < doc_of(st, best)))
            best = j;
    }
    return best;
}

/* The sections a base subtitle heads, in the base's document order: section labels in
 * [*lo, *hi), from the first section after it to the first after the next container (*hi
 * NULL: to the act's end). False when that cannot be read: the subtitle is not a base unit, a
 * container follows it at once, or a container added after the base (live or uncertain) could
 * lie inside the range (a subtitle numbered between this one and the next base subtitle, or
 * any part or chapter). */
static bool sub_range(const ap_state *st, const ap_addr *s, const char **lo, const char **hi) {
    size_t i = 0, nb = st->nbase <= st->n ? st->nbase : st->n;
    *lo = *hi = NULL;
    while (i < nb && !cik_ap_addr_eq(&st->node[i].addr, s))
        i++;
    if (i >= nb || s->n != 1 || s->s[0].kind != AP_K_SUBTITLE)
        return false;
    size_t d = doc_of(st, i);
    size_t sec = next_top(st, nb, d, AP_K_SECTION), cont = next_top(st, nb, d, AP_K_ROOT);
    if (sec == SIZE_MAX || (cont != SIZE_MAX && doc_of(st, cont) < doc_of(st, sec)))
        return false; /* heads no section */
    *lo = st->node[sec].addr.s[0].label;
    if (cont != SIZE_MAX) {
        size_t h = next_top(st, nb, doc_of(st, cont), AP_K_SECTION);
        if (h != SIZE_MAX)
            *hi = st->node[h].addr.s[0].label;
    }
    size_t ns = next_top(st, nb, d, AP_K_SUBTITLE);
    const char *next_sub = ns != SIZE_MAX ? st->node[ns].addr.s[0].label : NULL;
    for (size_t j = nb; j < st->n; j++) {
        const ap_node *u = &st->node[j];
        if (u->addr.n != 1 || !is_container(u->addr.s[0].kind) || (u->life == AP_ABSENT && u->det))
            continue;
        if (u->addr.s[0].kind != AP_K_SUBTITLE)
            return false;
        if (cik_ap_label_cmp(u->addr.s[0].label, s->s[0].label) > 0 &&
            (!next_sub || cik_ap_label_cmp(u->addr.s[0].label, next_sub) < 0))
            return false;
    }
    return true;
}

bool cik_ap_subtitle_heads(const ap_state *st, const ap_addr *s, const char **lo, const char **hi) {
    return sub_range(st, s, lo, hi);
}

static bool label_in(const char *l, const char *lo, const char *hi) {
    return cik_ap_label_cmp(l, lo) >= 0 && (!hi || cik_ap_label_cmp(l, hi) < 0);
}

/* A compound with one target (the subtitle): may its sections be read from the state? Every
 * section of the payload must be a live section the subtitle heads (sub_range), each head with
 * its existence determined (a re-enactment reads only lifecycles, the model's `lifeOp`: a
 * section that only may own disputed closing words still has a known lifecycle). The live heads
 * the payload omits are the replacement's membership change (A3 Phase 2.3, the model's REENACT
 * of a container that nests its members): each must be an established member (cik_ap_member;
 * else AP_R_MEMBERSHIP, never guessed); they are written to omit[0..*nomit) (at most cap, else
 * AP_R_COMPOUND) and ended with the instruction. PRE_OK, or the refusal (AP_R_COMPOUND when the
 * sections cannot be read or the payload names a section the subtitle does not head). */
static int compound_heads(const ap_state *st, const ap_event *e, ap_addr *omit, uint32_t *nomit,
                          uint32_t cap) {
    *nomit = 0;
    if (e->op != AP_OP_REENACT)
        return AP_R_COMPOUND; /* a new subtitle heads nothing yet: its sections must be named */
    const ap_node *u = cik_ap_find(st, &e->t[0].from);
    if (!u || u->life == AP_ABSENT)
        return u && !u->ex ? AP_R_UNCERTAIN_INPUT : AP_R_ABSENT;
    if (!u->ex)
        return AP_R_UNCERTAIN_INPUT;
    if (!live(u->life))
        return AP_R_STATE;
    const char *lo, *hi;
    if (!sub_range(st, &u->addr, &lo, &hi))
        return AP_R_COMPOUND;
    uint32_t cnt = 0;
    for (size_t i = 0; i < st->n; i++) {
        const ap_node *v = &st->node[i];
        if (v->addr.n != 1 || v->addr.s[0].kind != AP_K_SECTION ||
            !label_in(v->addr.s[0].label, lo, hi))
            continue;
        if (!v->ex)
            return AP_R_UNCERTAIN_INPUT;
        if (live(v->life))
            cnt++;
    }
    if (cnt < e->nsec)
        return AP_R_COMPOUND;
    for (uint32_t j = 1; j < e->ntop; j++) {
        const char *l = e->pay[e->top[j]].label;
        ap_addr x;
        memset(&x, 0, sizeof x);
        x.n = 1;
        x.s[0].kind = AP_K_SECTION;
        memcpy(x.s[0].label, l, AP_LABEL_MAX);
        const ap_node *v = cik_ap_find(st, &x);
        if (!v || !live(v->life) || !label_in(l, lo, hi))
            return AP_R_COMPOUND;
    }
    if (cnt == e->nsec)
        return PRE_OK;
    /* the membership change: the live heads the payload omits, each an established member */
    size_t ci = (size_t)(u - st->node);
    for (size_t i = 0; i < st->n; i++) {
        const ap_node *v = &st->node[i];
        if (v->addr.n != 1 || v->addr.s[0].kind != AP_K_SECTION ||
            !label_in(v->addr.s[0].label, lo, hi) || !live(v->life))
            continue;
        bool named = false;
        for (uint32_t j = 1; j < e->ntop && !named; j++)
            named = !strcmp(v->addr.s[0].label, e->pay[e->top[j]].label);
        if (named)
            continue;
        if (member_ix(st, ci, i) != 1)
            return AP_R_MEMBERSHIP;
        if (*nomit >= cap)
            return AP_R_COMPOUND;
        omit[(*nomit)++] = v->addr;
    }
    return *nomit + e->nsec == cnt ? PRE_OK : AP_R_COMPOUND;
}

/* A one-target compound also covers the sections its subtitle heads in the base layout: a
 * blocked compound leaves each of them uncertain (applied as read, it would replace them). */
static bool heads_cover(const ap_state *st, const ap_event *e, const ap_addr *a) {
    if (!e->nsec || e->nt != 1 || e->label_bad || a->n == 0 || a->s[0].kind != AP_K_SECTION)
        return false;
    const char *lo, *hi;
    return sub_range(st, &e->t[0].from, &lo, &hi) && label_in(a->s[0].label, lo, hi);
}

/* The model's `covers (targets g)`: under a target, or under a sibling a range can name. */
static bool ev_covers(const ap_event *e, const ap_addr *a) {
    for (uint32_t k = 0; k < e->nt; k++) {
        const ap_target *t = &e->t[k];
        if (!t->range) {
            if (cik_ap_prefix(&t->from, a))
                return true;
            continue;
        }
        if (cik_ap_prefix(&t->from, a) || cik_ap_prefix(&t->to, a))
            return true;
        if (a->n < t->from.n)
            continue;
        ap_addr cut = *a;
        cut.n = t->from.n;
        if (in_range(t, &cut))
            return true;
    }
    return compound_covers(e, a);
}

/* ev_covers, with the sections a one-target compound's subtitle heads, and a container end's
 * established and possible members. */
static bool st_covers(const ap_state *st, const ap_event *e, const ap_addr *a) {
    return ev_covers(e, a) || heads_cover(st, e, a) || cont_covers(st, e, a);
}

static bool sticky_covers(const ap_state *st, const ap_addr *a) {
    for (size_t k = 0; k < st->nsticky; k++)
        if (cik_ap_prefix(&st->sticky[k], a))
            return true;
    return false;
}

static bool in_list(const ap_addr *l, uint32_t n, const ap_addr *a) {
    for (uint32_t k = 0; k < n; k++)
        if (cik_ap_prefix(&l[k], a))
            return true;
    return false;
}

/* The model's fcov: an unresolved commencement covers the unit (its target's subtree outside
 * its exceptions). */
static bool force_covers(const ap_state *st, const ap_addr *a) {
    for (size_t k = 0; k < st->nfsticky; k++)
        if (cik_ap_prefix(&st->fsticky[k].t, a) &&
            !in_list(st->fsticky[k].ex, st->fsticky[k].nex, a))
            return true;
    return false;
}

bool cik_ap_commence_reaches(const ap_event *e, const ap_addr *a) {
    return e && ev_covers(e, a) && !in_list(e->except, e->nexcept, a);
}

/* ---- certainty: markU -------------------------------------------------------------------- */

static bool add_blk(const cik_alloc *a, ap_node *u, ap_blk b) {
    for (uint32_t k = 0; k < u->nblk; k++)
        if (u->blk[k].kind == b.kind && u->blk[k].code == b.code && u->blk[k].ev == b.ev &&
            u->blk[k].n == b.n)
            return true;
    size_t bytes;
    if (cik_mul_overflow((size_t)u->nblk + 1, sizeof *u->blk, &bytes))
        return false;
    ap_blk *q = cik_realloc(a, u->blk, bytes);
    if (!q)
        return false;
    u->blk = q;
    u->blk[u->nblk++] = b;
    return true;
}

/* The model's markK: the value undetermined; the existence kept only when `keep` (the doubt
 * cannot reach it). markU is keep == false. */
static bool mark_node(const cik_alloc *a, ap_node *u, const ap_blk *bs, size_t nb, uint32_t d,
                      bool keep) {
    if (u->det)
        u->since = d;
    u->det = false;
    u->ex = u->ex && keep;
    u->wd = false;
    for (size_t k = 0; k < nb; k++)
        if (!add_blk(a, u, bs[k]))
            return false;
    return true;
}

/* ---- typed uncertainty (correction 7): which units keep their existence ------------------ */

bool cik_ap_content_only(const ap_doubt *d) {
    if (!d)
        return false;
    if (d->payload_blocker)
        return true;
    return d->record && d->verify_confirmed && !d->refusal && d->reasons != 0 &&
           (d->reasons & ~AP_PAYLOAD_REASONS) == 0;
}

/* The model's wordOp: an operation on words (ReplaceText, DeleteText, AnnulText) that cannot
 * touch a title. */
static bool text_op(const ap_event *e) {
    return cik_ap_op_class(e->op) == AP_CL_TEXT && e->scope != AP_SCOPE_TITLE;
}

/* The model's coEv: held, content-only, dated, and an operation that cannot change existence:
 * a text operation, or a re-enactment of one unit (no range, no list) whose payload is one
 * readable unit that keeps the target's title. */
static bool co_ev(const ap_event *e) {
    if (e->certain || !e->content_only || e->eff == 0)
        return false;
    if (text_op(e))
        return true;
    if (e->op != AP_OP_REENACT || e->nt != 1 || e->t[0].range || e->label_bad || e->ntop != 1)
        return false;
    for (uint32_t k = e->top[0]; k < e->top[1]; k++)
        if (e->pay[k].rel.n == 0 && e->pay[k].has_title)
            return false;
    return true;
}

/* The model's coKeep: a text operation keeps its whole subtree's lifecycles and titles; a
 * re-enactment only its target's. */
static bool co_keep(const ap_event *e, const ap_addr *a) {
    return text_op(e) || cik_ap_addr_eq(&e->t[0].from, a);
}

/* The model's keepG: no unresolved time in the group, and every event over the unit is
 * content-only and keeps it. */
static bool keep_held(const ap_state *st, const ap_event *const *g, size_t ng, const ap_addr *a) {
    for (size_t j = 0; j < ng; j++)
        if (g[j]->eff == 0)
            return false;
    for (size_t j = 0; j < ng; j++)
        if (st_covers(st, g[j], a) && !(co_ev(g[j]) && co_keep(g[j], a)))
            return false;
    return true;
}

/* The model's refKeep: an occurrence (or, beyond the model, a context) refusal of a group
 * whose every event over the unit is a text operation. */
static bool keep_refused(const ap_state *st, const ap_event *const *g, size_t ng, uint8_t code,
                         const ap_addr *a) {
    if (code != AP_R_OCCURRENCE && code != AP_R_CONTEXT)
        return false;
    for (size_t j = 0; j < ng; j++)
        if (st_covers(st, g[j], a) && !text_op(g[j]))
            return false;
    return true;
}

enum { KEEP_NONE = 0, KEEP_HELD, KEEP_REFUSED };

/* Every unit under one of the group's targets: uncertain, with the blockers; its existence
 * kept as the mode says (the model's markK with keepG or refKeep, or markU). */
static bool mark_group(ap_state *st, const ap_event *const *g, size_t ng, const ap_blk *bs,
                       size_t nb, uint32_t d, int mode) {
    for (size_t i = 0; i < st->n; i++) {
        const ap_addr *a = &st->node[i].addr;
        bool cov = false;
        for (size_t j = 0; j < ng && !cov; j++)
            cov = st_covers(st, g[j], a);
        if (!cov)
            continue;
        bool keep = mode == KEEP_HELD      ? keep_held(st, g, ng, a)
                    : mode == KEEP_REFUSED ? keep_refused(st, g, ng, bs[0].code, a)
                                           : false;
        if (keep && sticky_covers(st, a))
            keep = false;
        if (!mark_node(st->a, &st->node[i], bs, nb, d, keep))
            return false;
    }
    return true;
}

/* ---- the journal: atomicity -------------------------------------------------------------- */

typedef struct {
    size_t idx;
    ap_node saved;
} ap_jent;

typedef struct {
    ap_jent *e;
    size_t n, cap;
} ap_journal;

static bool journal_save(ap_state *st, ap_journal *j, size_t idx) {
    for (size_t k = 0; k < j->n; k++)
        if (j->e[k].idx == idx)
            return true;
    if (!grow(st->a, (void **)&j->e, &j->cap, j->n + 1, sizeof *j->e, AP_NODES_MAX))
        return false;
    j->e[j->n].idx = idx;
    if (!node_copy(st->a, &j->e[j->n].saved, &st->node[idx]))
        return false;
    j->n++;
    return true;
}

static void journal_rollback(ap_state *st, ap_journal *j) {
    for (size_t k = j->n; k-- > 0;) {
        node_free(st->a, &st->node[j->e[k].idx]);
        st->node[j->e[k].idx] = j->e[k].saved;
        memset(&j->e[k].saved, 0, sizeof j->e[k].saved);
    }
    j->n = 0;
}

static void journal_free(ap_state *st, ap_journal *j) {
    for (size_t k = 0; k < j->n; k++)
        node_free(st->a, &j->e[k].saved);
    cik_free(st->a, j->e);
    memset(j, 0, sizeof *j);
}

/* ---- preconditions: the model's preOp, with scopes and context --------------------------- */

static void occ_add(ap_occ *s, const char *t, size_t n, const ap_buf *old) {
    ap_occ x;
    cik_ap_occ(t, n, old->p, old->n, &x);
    s->ex += x.ex;
    s->ex_pos += x.ex_pos;
    s->eq_pos += x.eq_pos;
    s->overlap |= x.overlap;
}

/* The occurrences in the live units of t's subtree, own texts and closing words (an occurrence
 * never spans two of them). */
static void total_whole(const ap_state *st, const ap_addr *t, const ap_buf *old, ap_occ *r) {
    memset(r, 0, sizeof *r);
    for (size_t i = 0; i < st->n; i++) {
        const ap_node *u = &st->node[i];
        if (cik_ap_prefix(t, &u->addr) && live(u->life)) {
            occ_add(r, u->text.p, u->text.n, old);
            occ_add(r, u->close.p, u->close.n, old);
        }
    }
}

/* The region a scoped text operation searches in the target (not the whole subtree). */
static bool scope_region(const ap_node *u, const ap_event *e, const ap_buf **buf, size_t *b,
                         size_t *en) {
    switch (e->scope) {
    case AP_SCOPE_OPENING:
        *buf = &u->text;
        *b = 0;
        *en = u->text.n;
        return true;
    case AP_SCOPE_CLOSING:
        *buf = &u->close;
        *b = 0;
        *en = u->close.n;
        return true;
    case AP_SCOPE_TITLE:
        if (!u->has_title)
            return false;
        *buf = &u->title;
        *b = 0;
        *en = u->title.n;
        return true;
    case AP_SCOPE_SENTENCE: {
        /* sentences of the own text after the unit's label */
        size_t start = 0;
        char lab[AP_LABEL_MAX];
        size_t used = 0;
        uint8_t kind = u->addr.n ? u->addr.s[u->addr.n - 1].kind : AP_K_ROOT;
        if (u->text.n && cik_ap_leading_label(kind, u->text.p, u->text.n, lab, &used))
            start = used;
        while (start < u->text.n && is_ws(u->text.p[start]))
            start++;
        *buf = &u->text;
        return u->text.n && sentence_span(u->text.p, start, u->text.n, e->sentence, b, en);
    }
    default:
        return false;
    }
}

/* The event's occurrences in its target u: the subtree, or the scope's region (false when the
 * scope has no region). */
static bool occ_of(const ap_state *st, const ap_node *u, const ap_event *e, ap_occ *r) {
    if (e->scope == AP_SCOPE_WHOLE) {
        total_whole(st, &u->addr, &e->old, r);
        return true;
    }
    const ap_buf *buf;
    size_t b, en;
    if (!scope_region(u, e, &buf, &b, &en))
        return false;
    cik_ap_occ(buf->p ? buf->p + b : "", en - b, e->old.p, e->old.n, r);
    return true;
}

static void laylog_push(const cik_alloc *a, ap_laylog *lg, const ap_event *e, const ap_addr *t,
                        const ap_occ *r, bool ok) {
    if (!grow(a, (void **)&lg->r, &lg->cap, lg->n + 1, sizeof *lg->r, SIZE_MAX / sizeof *lg->r)) {
        lg->oom = true;
        return;
    }
    lg->r[lg->n++] = (ap_layrec){e->id, *t, *r, e->all, ok};
}

void cik_ap_laylog_free(const cik_alloc *a, ap_laylog *lg) {
    if (!lg)
        return;
    cik_free(a, lg->r);
    memset(lg, 0, sizeof *lg);
}

static bool occ_ok(const ap_state *st, const ap_node *u, const ap_event *e) {
    if (e->old.n == 0)
        return false;
    ap_occ r;
    if (!occ_of(st, u, e, &r))
        return false;
    bool ok = cik_ap_occ_ok(&r, e->all);
    if (st->laylog && r.eq_pos != r.ex_pos)
        laylog_push(st->a, st->laylog, e, &u->addr, &r, ok);
    return ok;
}

static int pre_uop(const ap_state *st, const ap_uop *o) {
    const ap_event *e = o->e;
    const ap_node *u = cik_ap_find(st, &o->target);
    uint8_t life = u ? u->life : AP_ABSENT;
    if (!cik_ap_scope_typed(e))
        return AP_R_SCOPE;
    if (e->op == AP_OP_INSERT) {
        ap_addr pa = parent_of(&o->target);
        const ap_node *p = cik_ap_find(st, &pa);
        uint8_t pl = p ? p->life : AP_ABSENT;
        if (life != AP_ABSENT)
            return AP_R_EXISTS;
        if (!live(pl))
            return AP_R_ABSENT;
        if (e->pre && pl != AP_AWAITING)
            return AP_R_STATE;
        if (!last_label(&o->target) || strcmp(last_label(&o->target), o->lbl) != 0)
            return AP_R_LABEL;
        if (e->has_anchor) {
            const ap_node *an = cik_ap_find(st, &e->anchor);
            if (!an || an->life == AP_ABSENT)
                return AP_R_ANCHOR;
        }
        return PRE_OK;
    }
    if (e->op == AP_OP_COMMENCE) {
        if (life == AP_ABSENT)
            return AP_R_ABSENT;
        /* a unit repealed before it commenced (never commenced) is no refusal: its
         * commencement changes nothing (A3 Phase 2.2) */
        if (life != AP_AWAITING && life != AP_NEVER)
            return AP_R_STATE;
        return PRE_OK;
    }
    if (life == AP_ABSENT)
        return AP_R_ABSENT;
    if (!live(life))
        return AP_R_STATE;
    if (e->pre && life != AP_AWAITING)
        return AP_R_STATE;
    switch (e->op) {
    case AP_OP_REENACT:
        if (!last_label(&o->target) || strcmp(last_label(&o->target), o->lbl) != 0)
            return AP_R_LABEL;
        return PRE_OK;
    case AP_OP_REPLACE_TEXT:
    case AP_OP_REPEAL_TEXT:
    case AP_OP_ANNUL_TEXT:
        return occ_ok(st, u, e) ? PRE_OK : AP_R_OCCURRENCE;
    case AP_OP_REPLACE_TITLE:
        return u->has_title ? PRE_OK : AP_R_ABSENT;
    default:
        return PRE_OK;
    }
}

/* The model's `lifeOp`: preconditions and effect read only the target's lifecycle and title. */
static bool life_op(uint8_t op) {
    return op == AP_OP_REENACT || op == AP_OP_REPEAL || op == AP_OP_ANNUL || op == AP_OP_COMMENCE ||
           op == AP_OP_REPLACE_TITLE;
}

/* The model's `ready`: a `lifeOp` needs its target's existence determined; any other
 * operation needs what it reads (`reads`) determined. */
static bool reads_det(const ap_state *st, const ap_uop *o) {
    const ap_event *e = o->e;
    const ap_node *u = cik_ap_find(st, &o->target);
    if (life_op(e->op))
        return !u || u->ex;
    if (u && !u->det)
        return false;
    if (e->op == AP_OP_INSERT) {
        ap_addr pa = parent_of(&o->target);
        const ap_node *p = cik_ap_find(st, &pa);
        if (p && !p->det)
            return false;
        if (e->has_anchor) {
            const ap_node *an = cik_ap_find(st, &e->anchor);
            if (an && !an->det)
                return false;
        }
    }
    if (cik_ap_op_class(e->op) == AP_CL_TEXT && e->scope == AP_SCOPE_WHOLE)
        for (size_t i = 0; i < st->n; i++)
            if (cik_ap_prefix(&o->target, &st->node[i].addr) && !st->node[i].det)
                return false;
    return true;
}

/* The context check's comparison (A3 Phase 2.3 cgran; it replaces an unrestricted white-space
 * normalisation): the words match the start (closing: the end) of the parent's text after its
 * label up to the layout equivalence of formal/match (`lay_at`) and nothing else. The only white
 * space outside the comparison is the rendering's trailing terminator, the white space after the
 * parent's last word; no other white space is removed, collapsed or skipped, on either side. */
bool cik_ap_ctx_match(const char *t, size_t n, const char *w, size_t wn, bool closing) {
    if (closing)
        while (n && is_ws(t[n - 1]))
            n--;
    return wn <= n && lay_at(t, closing ? n - wn : 0, w, wn);
}

/* The context check (C only): the parent's text, after its label, starts with the opening
 * words and ends with the closing words (cik_ap_ctx_match). 1 holds, 0 fails, -1 the parent is
 * uncertain (skipped), -2 out of memory. */
static int context_check(const ap_state *st, const ap_uop *o) {
    const ap_event *e = o->e;
    if (!e->has_ctx_open && !e->has_ctx_close)
        return 1;
    ap_addr pa = parent_of(&o->target);
    const ap_node *p = cik_ap_find(st, &pa);
    if (!p)
        return 0;
    if (!cik_ap_full_det(st, p))
        return -1;
    size_t n = cik_ap_render(st, p, NULL, 0);
    char *buf = cik_malloc(st->a, n + 1);
    if (!buf)
        return -2;
    cik_ap_render(st, p, buf, n);
    char lab[AP_LABEL_MAX];
    size_t used = 0;
    uint8_t kind = pa.n ? pa.s[pa.n - 1].kind : AP_K_ROOT;
    if (!cik_ap_leading_label(kind, buf, n, lab, &used))
        used = 0;
    int ok = 1;
    if (e->has_ctx_open &&
        !cik_ap_ctx_match(buf + used, n - used, e->ctx_open.p, e->ctx_open.n, false))
        ok = 0;
    if (ok == 1 && e->has_ctx_close &&
        !cik_ap_ctx_match(buf + used, n - used, e->ctx_close.p, e->ctx_close.n, true))
        ok = 0;
    cik_free(st->a, buf);
    return ok;
}

/* ---- effects: the model's effOp and aApply ----------------------------------------------- */

static const ap_part *part_at(const ap_uop *o, const ap_addr *a) {
    for (uint32_t k = 0; k < o->npay; k++) {
        const ap_addr *r = &o->pay[k].rel;
        if (a->n != o->target.n + r->n)
            continue;
        bool eq = true;
        for (uint8_t j = 0; j < r->n && eq; j++)
            eq = a->s[o->target.n + j].kind == r->s[j].kind &&
                 !strcmp(a->s[o->target.n + j].label, r->s[j].label);
        if (eq)
            return &o->pay[k];
    }
    return NULL;
}

static uint8_t end_life(uint8_t l) {
    return l == AP_AWAITING ? AP_NEVER : l == AP_IN_FORCE ? AP_REPEALED : l;
}

static bool set_value(const cik_alloc *a, ap_node *u, uint8_t life, const ap_buf *t,
                      const ap_buf *c, const ap_buf *ti, bool has_title) {
    ap_buf nt, nc, nti;
    if (!buf_set(a, &nt, t ? t->p : NULL, t ? t->n : 0) ||
        !buf_set(a, &nc, c ? c->p : NULL, c ? c->n : 0)) {
        buf_free(a, &nt);
        return false;
    }
    if (!buf_set(a, &nti, has_title && ti ? ti->p : NULL, has_title && ti ? ti->n : 0)) {
        buf_free(a, &nt);
        buf_free(a, &nc);
        return false;
    }
    buf_free(a, &u->text);
    buf_free(a, &u->close);
    buf_free(a, &u->title);
    u->text = nt;
    u->close = nc;
    u->title = nti;
    u->has_title = has_title;
    u->life = life;
    return true;
}

static bool push_hist(const cik_alloc *a, ap_node *u, uint32_t d, uint32_t by) {
    size_t bytes;
    if (cik_mul_overflow((size_t)u->nhist + 1, sizeof *u->hist, &bytes))
        return false;
    ap_iv *q = cik_realloc(a, u->hist, bytes);
    if (!q)
        return false;
    u->hist = q;
    ap_iv *iv = &u->hist[u->nhist++];
    iv->from = u->since;
    iv->to = d;
    iv->by = by;
    iv->blk = u->blk; /* the blockers move into the interval */
    iv->nblk = u->nblk;
    u->blk = NULL;
    u->nblk = 0;
    return true;
}

static bool push_chg(const cik_alloc *a, ap_node *u, ap_chg c) {
    size_t bytes;
    if (cik_mul_overflow((size_t)u->nchg + 1, sizeof *u->chg, &bytes))
        return false;
    ap_chg *q = cik_realloc(a, u->chg, bytes);
    if (!q)
        return false;
    u->chg = q;
    u->chg[u->nchg++] = c;
    return true;
}

/* One operation applied: values by the effect, certainty and resolution as aApply. */
static bool apply_uop(ap_state *st, ap_journal *j, const ap_uop *o, uint32_t d) {
    const ap_event *e = o->e;
    const cik_alloc *a = st->a;
    const ap_node *tn = cik_ap_find(st, &o->target);
    ap_addr pa = parent_of(&o->target);
    const ap_node *pn = cik_ap_find(st, &pa);
    uint8_t tlife = tn ? tn->life : AP_ABSENT, plife = pn ? pn->life : AP_ABSENT;
    ap_buf ttitle = {NULL, 0};
    bool thas = tn && tn->has_title;
    if (thas && !buf_set(a, &ttitle, tn->title.p, tn->title.n))
        return false;
    bool ok = true;
    /* a text operation matches up to the layout equivalence when some occurrence exists only so
     * (decided once, on the state the precondition read) */
    bool layout = false;
    if (cik_ap_op_class(e->op) == AP_CL_TEXT && tn && e->old.n) {
        ap_occ r;
        layout = occ_of(st, tn, e, &r) && cik_ap_occ_layout(&r);
    }
    /* a container's end reaches its established members (design § 13) */
    size_t cend = container_end(st, e);
    for (size_t i = 0; i < st->n && ok; i++) {
        ap_node *u = &st->node[i];
        if (!cik_ap_prefix(&o->target, &u->addr) &&
            (cend == SIZE_MAX || member_at(st, cend, &u->addr, end_when(e)) != 1))
            continue;
        bool is_target = cik_ap_addr_eq(&u->addr, &o->target);
        bool ow = false, text_chg = false, title_chg = false;
        uint8_t life0 = u->life;
        const ap_part *own = NULL; /* a disputed payload unit: its chain's top part */
        uint32_t own_n = 0;
        if (!journal_save(st, j, i)) {
            ok = false;
            break;
        }
        switch (cik_ap_op_class(e->op)) {
        case AP_CL_STRUCTURE: {
            const ap_part *pt = o->end ? NULL : part_at(o, &u->addr);
            if (o->end)
                u->life = end_life(u->life); /* a member the replacement omits */
            else if (pt || is_target) {
                ow = true;
                if (pt && pt->own_n >= 2 && pt->own >= 0 && (uint32_t)pt->own < e->npay) {
                    own = &e->pay[pt->own];
                    own_n = pt->own_n;
                }
                uint8_t nl = e->op == AP_OP_REENACT ? tlife : plife;
                static const ap_buf empty = {NULL, 0};
                const ap_buf *t = pt ? &pt->text : &empty, *c = pt ? &pt->close : &empty;
                bool ht = pt && pt->has_title;
                const ap_buf *ti = pt ? &pt->title : NULL;
                if (e->op == AP_OP_REENACT && is_target && !ht) {
                    ht = thas;
                    ti = &ttitle;
                }
                ok = set_value(a, u, nl, t, c, ti, ht);
                text_chg = true;
                title_chg = ht;
            } else if (e->op == AP_OP_REENACT)
                u->life = end_life(u->life);
            break;
        }
        case AP_CL_TEXT: {
            /* ReplaceText puts the new words; DeleteText and AnnulText remove the old ones (the
             * same textual effect, distinct types). The unit's lifecycle never changes. */
            static const ap_buf none = {NULL, 0};
            const ap_buf *nw = e->op == AP_OP_REPLACE_TEXT ? &e->new_ : &none;
            if (e->scope == AP_SCOPE_WHOLE) {
                if (live(u->life)) {
                    text_chg = cik_ap_occ_starts(u->text.p, u->text.n, e->old.p, e->old.n, layout,
                                                 NULL, 0) +
                                   cik_ap_occ_starts(u->close.p, u->close.n, e->old.p, e->old.n,
                                                     layout, NULL, 0) >
                               0;
                    ok = layout ? replace_lay(a, &u->text, 0, u->text.n, &e->old, nw) &&
                                      replace_lay(a, &u->close, 0, u->close.n, &e->old, nw)
                                : replace_in(a, &u->text, 0, u->text.n, &e->old, nw) &&
                                      replace_in(a, &u->close, 0, u->close.n, &e->old, nw);
                }
            } else if (is_target) {
                const ap_buf *rb;
                size_t b, en;
                if (scope_region(u, e, &rb, &b, &en)) {
                    text_chg = cik_ap_occ_starts(rb->p ? rb->p + b : "", en - b, e->old.p, e->old.n,
                                                 layout, NULL, 0) > 0;
                    title_chg = text_chg && rb == &u->title;
                    text_chg = text_chg && !title_chg;
                    ok = layout ? replace_lay(a, (ap_buf *)rb, b, en, &e->old, nw)
                                : replace_in(a, (ap_buf *)rb, b, en, &e->old, nw);
                }
            }
            break;
        }
        case AP_CL_TITLE:
            if (is_target) {
                buf_free(a, &u->title);
                ok = buf_set(a, &u->title, e->new_.p, e->new_.n);
                u->has_title = true;
                title_chg = true;
            }
            break;
        case AP_CL_END:
            u->life = end_life(u->life);
            break;
        case AP_CL_COMMENCE:
            if (u->life == AP_AWAITING && !in_list(e->except, e->nexcept, &u->addr))
                u->life = AP_IN_FORCE;
            break;
        default:
            break;
        }
        if (ok && (u->life != life0 || text_chg || title_chg))
            ok = push_chg(a, u,
                          (ap_chg){e->id, d, e->op, life0, u->life, text_chg, title_chg,
                                   layout && (text_chg || title_chg)});
        if (!ok)
            break;
        /* aApply: an overwrite determines the unit when the payload establishes its own
         * text; a disputed one leaves its existence determined and its text not */
        bool sk = sticky_covers(st, &u->addr);
        bool fk = force_covers(st, &u->addr);
        bool nd = (ow ? own == NULL : u->det) && !sk && !fk;
        bool ne = (ow || u->ex) && !sk && !fk;
        bool nw = (ow ? own == NULL : u->wd) && !sk;
        if (nd && !u->det)
            ok = push_hist(a, u, d, e->id);
        else if (nd) {
            cik_free(a, u->blk);
            u->blk = NULL;
            u->nblk = 0;
        } else {
            if (u->det)
                u->since = d;
            if (ow) { /* an overwritten unit drops its earlier owner blockers */
                uint32_t m = 0;
                for (uint32_t k = 0; k < u->nblk; k++)
                    if (u->blk[k].kind != AP_B_OWNER)
                        u->blk[m++] = u->blk[k];
                u->nblk = m;
            }
            if (own) {
                ap_addr top = o->target;
                for (uint8_t k = 0; k < own->rel.n && top.n < AP_DEPTH_MAX; k++)
                    top.s[top.n++] = own->rel.s[k];
                ap_node *tn2 = find_mut(st, &top);
                ok = tn2 &&
                     add_blk(a, u, (ap_blk){AP_B_OWNER, 0, (uint32_t)(tn2 - st->node), own_n});
            }
        }
        u->det = nd;
        u->ex = ne;
        u->wd = nw;
    }
    buf_free(a, &ttitle);
    return ok;
}

/* ---- target expansion -------------------------------------------------------------------- */

typedef struct {
    ap_uop *o;
    size_t n, cap;
} ap_uops;

static int cmp_addr_label(const ap_addr *x, const ap_addr *y) {
    return cik_ap_label_cmp(last_label(x), last_label(y));
}

/* Expands one event against the state: its operations, one per target unit, each with its
 * payload unit. Returns PRE_OK, a refusal, or AP_R_UNCERTAIN_INPUT when the expansion reads
 * an uncertain unit; -2 out of memory. */
static int expand(const ap_state *st, const ap_event *e, ap_uops *out) {
    out->n = 0;
    uint32_t used = 0;
    if ((e->op == AP_OP_REENACT || e->op == AP_OP_INSERT) && e->label_bad)
        return e->bad_code ? e->bad_code : AP_R_LABEL;
    size_t cend = cik_ap_scope_typed(e) ? container_end(st, e) : SIZE_MAX;
    if (cend != SIZE_MAX)
        for (size_t i = 0; i < st->n; i++)
            if (member_hist(st, cend, i, end_when(e)) < 0) /* a possible member: never guessed */
                return st->node[cend].ex ? AP_R_MEMBERSHIP : AP_R_UNCERTAIN_INPUT;
    for (uint32_t k = 0; k < e->nt; k++) {
        const ap_target *t = &e->t[k];
        ap_addr list[512];
        size_t m = 0;
        if (!t->range)
            list[m++] = t->from;
        else if (e->op == AP_OP_INSERT) {
            /* the units to be created: the payload's, from `from` to `to` */
            ap_addr pa = parent_of(&t->from);
            for (uint32_t j = used; j < e->ntop && m < 512; j++) {
                ap_addr x = pa;
                x.s[x.n].kind = t->from.s[t->from.n - 1].kind;
                memcpy(x.s[x.n].label, e->pay[e->top[j]].label, AP_LABEL_MAX);
                x.n++;
                list[m++] = x;
                if (!strcmp(e->pay[e->top[j]].label, last_label(&t->to)))
                    break;
            }
            if (m == 0 || strcmp(last_label(&list[0]), last_label(&t->from)) != 0 ||
                strcmp(last_label(&list[m - 1]), last_label(&t->to)) != 0)
                return AP_R_LABEL;
        } else {
            ap_addr pf = parent_of(&t->from), pt = parent_of(&t->to);
            if (!cik_ap_addr_eq(&pf, &pt) || t->from.n != t->to.n)
                return AP_R_ABSENT;
            const ap_node *f = cik_ap_find(st, &t->from), *l = cik_ap_find(st, &t->to);
            if ((f && !f->det) || (l && !l->det))
                return AP_R_UNCERTAIN_INPUT;
            if (!f || !live(f->life) || !l || !live(l->life))
                return AP_R_ABSENT;
            for (size_t i = 0; i < st->n && m < 512; i++) {
                const ap_node *u = &st->node[i];
                if (!in_range(t, &u->addr))
                    continue;
                if (!u->det)
                    return AP_R_UNCERTAIN_INPUT;
                if (live(u->life)) {
                    size_t q = m++;
                    while (q > 0 && cmp_addr_label(&list[q - 1], &u->addr) > 0) {
                        list[q] = list[q - 1];
                        q--;
                    }
                    list[q] = u->addr;
                }
            }
        }
        for (size_t i = 0; i < m; i++) {
            if (!grow(st->a, (void **)&out->o, &out->cap, out->n + 1, sizeof *out->o, AP_NODES_MAX))
                return -2;
            ap_uop *o = &out->o[out->n++];
            memset(o, 0, sizeof *o);
            o->e = e;
            o->target = list[i];
            if (e->op == AP_OP_REENACT || e->op == AP_OP_INSERT) {
                if (used >= e->ntop)
                    return AP_R_LABEL; /* fewer payload units than targets */
                o->pay = &e->pay[e->top[used]];
                o->npay = e->top[used + 1] - e->top[used];
                memcpy(o->lbl, e->pay[e->top[used]].label, AP_LABEL_MAX);
                used++;
            }
        }
    }
    if ((e->op == AP_OP_REENACT || e->op == AP_OP_INSERT) && e->nsec && e->nt == 1 && used == 1) {
        /* a compound with one target: its sections, each to its own address, when each is
         * one the subtitle heads; the heads it omits end with it (A3 Phase 2.3) */
        ap_addr omit[64];
        uint32_t nomit = 0;
        int r = compound_heads(st, e, omit, &nomit, 64);
        if (r != PRE_OK)
            return r;
        for (uint32_t j = 0; j < nomit; j++) {
            if (!grow(st->a, (void **)&out->o, &out->cap, out->n + 1, sizeof *out->o, AP_NODES_MAX))
                return -2;
            ap_uop *o = &out->o[out->n++];
            memset(o, 0, sizeof *o);
            o->e = e;
            o->target = omit[j];
            o->end = true;
            memcpy(o->lbl, omit[j].s[0].label, AP_LABEL_MAX);
        }
        for (uint32_t j = 1; j < e->ntop; j++) {
            if (!grow(st->a, (void **)&out->o, &out->cap, out->n + 1, sizeof *out->o, AP_NODES_MAX))
                return -2;
            ap_uop *o = &out->o[out->n++];
            memset(o, 0, sizeof *o);
            o->e = e;
            o->target.n = 1;
            o->target.s[0].kind = AP_K_SECTION;
            memcpy(o->target.s[0].label, e->pay[e->top[j]].label, AP_LABEL_MAX);
            o->pay = &e->pay[e->top[j]];
            o->npay = e->top[j + 1] - e->top[j];
            memcpy(o->lbl, e->pay[e->top[j]].label, AP_LABEL_MAX);
            used++;
        }
    }
    if ((e->op == AP_OP_REENACT || e->op == AP_OP_INSERT) && used != e->ntop)
        return AP_R_LABEL; /* more payload units than targets */
    return PRE_OK;
}

/* ---- one instruction: tryG and estepG ---------------------------------------------------- */

static bool push_applied(ap_state *st, uint32_t id) {
    if (!grow(st->a, (void **)&st->applied, &st->capapplied, st->napplied + 1, sizeof *st->applied,
              AP_EVENTS_MAX * 8))
        return false;
    st->applied[st->napplied++] = id;
    return true;
}

static bool add_note(const cik_alloc *a, ap_node *u, uint32_t ev) {
    for (uint32_t k = 0; k < u->nnote; k++)
        if (u->note[k] == ev)
            return true;
    size_t bytes;
    if (cik_mul_overflow((size_t)u->nnote + 1, sizeof *u->note, &bytes))
        return false;
    uint32_t *q = cik_realloc(a, u->note, bytes);
    if (!q)
        return false;
    u->note = q;
    u->note[u->nnote++] = ev;
    return true;
}

static bool uncertain_event(const ap_event *e) {
    return !e->certain || e->eff == 0;
}

/* The model's foEv: an unresolved commencement whose doubt is its date only. */
static bool fo_ev(const ap_event *e) {
    return e->force_only && e->op == AP_OP_COMMENCE && e->eff == 0;
}

/* The model's markF: every unit an unresolved commencement of the group reaches has its value
 * and lifecycle undetermined, its wording kept; the scopes stay covered (fsticky). */
static bool mark_force(ap_state *st, const ap_event *const *g, size_t ng, const ap_blk *bs,
                       size_t nb, uint32_t d) {
    for (size_t i = 0; i < st->n; i++) {
        ap_node *u = &st->node[i];
        bool cov = false;
        for (size_t j = 0; j < ng && !cov; j++)
            cov = cik_ap_commence_reaches(g[j], &u->addr);
        if (!cov)
            continue;
        if (u->det)
            u->since = d;
        u->det = false;
        u->ex = false;
        for (size_t k = 0; k < nb; k++)
            if (!add_blk(st->a, u, bs[k]))
                return false;
    }
    for (size_t j = 0; j < ng; j++)
        for (uint32_t t = 0; t < g[j]->nt; t++) {
            if (!grow(st->a, (void **)&st->fsticky, &st->capfsticky, st->nfsticky + 1,
                      sizeof *st->fsticky, AP_NODES_MAX))
                return false;
            ap_fstk *f = &st->fsticky[st->nfsticky];
            memset(f, 0, sizeof *f);
            f->t = g[j]->t[t].range ? parent_of(&g[j]->t[t].from) : g[j]->t[t].from;
            if (g[j]->nexcept) {
                f->ex = cik_calloc(st->a, g[j]->nexcept, sizeof(ap_addr));
                if (!f->ex)
                    return false;
                memcpy(f->ex, g[j]->except, g[j]->nexcept * sizeof(ap_addr));
                f->nex = g[j]->nexcept;
            }
            st->nfsticky++;
        }
    return true;
}

/* The model's estepG for one group. Returns false on memory. */
/* One instruction in the order given (the model's estepG): held, refused or applied whole. */
/* ---- one instruction's text replacements of one target, at once (A3 Phase 2.3, simul) ------
 *
 * R/2009/IRM/61 § 100 (2) a): a text replacement is the text that takes the place of a part of
 * the unit's text in force. One instruction's replacements of one target are therefore matched
 * against the text before the instruction and applied together (the model's Op.simText, simEff):
 * a site is one occurrence of a replacement's old words (every position, overlapping ones
 * included; layout-equivalent ones when the replacement matches up to the layout); an
 * assignment chooses sites with pairwise disjoint spans, leaves no site unchosen unless it
 * overlaps a chosen one, and gives each replacement exactly one site (at least one for every
 * occurrence). A replacement whose own occurrences overlap is refused (where its words begin is
 * not established). A site overlapping no other is in every assignment; the contested ones are
 * enumerated, at most AP_SIM_MAX (else refused AP_R_ORDER). The substitution applies only when
 * an assignment exists and every one gives the same texts; otherwise it is refused
 * AP_R_OCCURRENCE. No assignment is ever picked among several that differ. */

#define AP_SIM_MAX 12u /* the model's SMAX */

typedef struct {
    uint32_t m;  /* the replacement (index in the substitution) */
    size_t node; /* the unit */
    uint8_t buf; /* 0 text, 1 closing words, 2 title */
    size_t p, len;
    bool contested;
} ap_site;

typedef struct {
    ap_site *s;
    size_t n, cap;
} ap_sites;

static ap_buf *site_buf(ap_node *u, uint8_t b) {
    return b == 0 ? &u->text : b == 1 ? &u->close : &u->title;
}

static bool site_ovl(const ap_site *x, const ap_site *y) {
    return x->node == y->node && x->buf == y->buf && x->p < y->p + y->len && y->p < x->p + x->len;
}

static int site_cmp(const ap_site *x, const ap_site *y) {
    if (x->node != y->node)
        return x->node < y->node ? -1 : 1;
    if (x->buf != y->buf)
        return x->buf < y->buf ? -1 : 1;
    if (x->p != y->p)
        return x->p < y->p ? -1 : 1;
    return x->m < y->m ? -1 : x->m > y->m;
}

/* Every occurrence of old in b[from, to) as a site of replacement m. */
static bool sim_region(const cik_alloc *a, ap_sites *ss, uint32_t m, size_t node, uint8_t buf,
                       const ap_buf *b, size_t from, size_t to, const ap_buf *old, bool layout) {
    for (size_t p = from; old->n && p + old->n <= to; p++) {
        bool hit = layout ? lay_at(b->p, p, old->p, old->n) : memcmp(b->p + p, old->p, old->n) == 0;
        if (!hit)
            continue;
        if (!grow(a, (void **)&ss->s, &ss->cap, ss->n + 1, sizeof *ss->s, AP_TEXT_MAX))
            return false;
        ss->s[ss->n++] = (ap_site){m, node, buf, p, old->n, false};
    }
    return true;
}

/* The texts of the sites' (node, buffer) group [lo, hi) with the sites ch[] chosen; *out holds
 * the result (NULL when empty), *on its length. */
static bool sim_splice(const ap_state *st, const ap_event *e, const ap_sites *ss, size_t lo,
                       size_t hi, const bool *ch, char **out, size_t *on) {
    const ap_buf *b = site_buf(&st->node[ss->s[lo].node], ss->s[lo].buf);
    size_t n = b->n;
    for (size_t k = lo; k < hi; k++)
        if (ch[k]) {
            const ap_buf *nw = &e->sim[ss->s[k].m]->new_;
            if (n - ss->s[k].len > AP_TEXT_MAX - nw->n)
                return false;
            n = n - ss->s[k].len + nw->n;
        }
    *on = n;
    *out = NULL;
    if (!n)
        return true;
    char *o = cik_malloc(st->a, n);
    if (!o)
        return false;
    size_t w = 0, at = 0;
    for (size_t k = lo; k < hi; k++) {
        if (!ch[k])
            continue;
        const ap_buf *nw = &e->sim[ss->s[k].m]->new_;
        memcpy(o + w, b->p + at, ss->s[k].p - at);
        w += ss->s[k].p - at;
        if (nw->n)
            memcpy(o + w, nw->p, nw->n);
        w += nw->n;
        at = ss->s[k].p + ss->s[k].len;
    }
    if (b->n > at)
        memcpy(o + w, b->p + at, b->n - at);
    *out = o;
    return true;
}

/* Assignment ch (every site) admissible? (the model's admB over the candidates) */
static bool sim_adm(const ap_event *e, const ap_sites *ss, const bool *ch, uint32_t *cnt) {
    for (uint32_t m = 0; m < e->nsim; m++)
        cnt[m] = 0;
    for (size_t i = 0; i < ss->n; i++) {
        if (!ch[i]) { /* left alone: inside a chosen site's words */
            bool dom = false;
            for (size_t j = 0; j < ss->n && !dom; j++)
                dom = ch[j] && site_ovl(&ss->s[i], &ss->s[j]);
            if (!dom)
                return false;
            continue;
        }
        cnt[ss->s[i].m]++;
        for (size_t j = i + 1; j < ss->n; j++)
            if (ch[j] && site_ovl(&ss->s[i], &ss->s[j]))
                return false;
    }
    for (uint32_t m = 0; m < e->nsim; m++)
        if (e->sim[m]->all ? cnt[m] < 1 : cnt[m] != 1)
            return false;
    return true;
}

/* Do assignments x and y give the same texts? */
static int sim_same(const ap_state *st, const ap_event *e, const ap_sites *ss, const bool *x,
                    const bool *y) {
    for (size_t lo = 0; lo < ss->n;) {
        size_t hi = lo + 1;
        while (hi < ss->n && ss->s[hi].node == ss->s[lo].node && ss->s[hi].buf == ss->s[lo].buf)
            hi++;
        char *a = NULL, *b = NULL;
        size_t an = 0, bn = 0;
        if (!sim_splice(st, e, ss, lo, hi, x, &a, &an) ||
            !sim_splice(st, e, ss, lo, hi, y, &b, &bn)) {
            cik_free(st->a, a);
            cik_free(st->a, b);
            return -2;
        }
        bool eq = an == bn && (!an || memcmp(a, b, an) == 0);
        cik_free(st->a, a);
        cik_free(st->a, b);
        if (!eq)
            return 0;
        lo = hi;
    }
    return 1;
}

/* The substitution e (AP_OP_SIM) applied to st (the model's tryG on its item): PRE_OK,
 * AP_R_UNCERTAIN_INPUT, a refusal, or -2 (out of memory). Context skips are noted in skipped. */
static int iop_cmp(const ap_event *x, const ap_event *y);

/* A3 Phase 2.3 (prov): the members of a substitution in the canonical order of the original
 * events (iop_cmp, then the event id among content-identical ones), into ord[0, e->nsim). The
 * provenance a substitution writes (its change records, its skipped context checks) follows this
 * order, never the event ids alone: ids are event-file line indices, and the listing order of an
 * instruction's operations is no evidence (docs/a3/mt-p23-prov.md). */
static void sim_canon(const ap_event *e, uint32_t *ord) {
    for (uint32_t m = 0; m < e->nsim; m++) {
        uint32_t q = m;
        while (q > 0) {
            const ap_event *x = e->sim[ord[q - 1]], *y = e->sim[m];
            int c = iop_cmp(x, y);
            if (c < 0 || (c == 0 && x->id < y->id))
                break;
            ord[q] = ord[q - 1];
            q--;
        }
        ord[q] = m;
    }
}

static int sim_step(ap_state *st, ap_journal *j, const ap_event *e, uint32_t d, uint32_t *skipped,
                    ap_addr *skipped_at, size_t *nskip) {
    const ap_addr *t = &e->t[0].from;
    const ap_node *tn = cik_ap_find(st, t);
    /* ready: what it reads is determined */
    if (tn && !tn->det)
        return AP_R_UNCERTAIN_INPUT;
    if (e->scope == AP_SCOPE_WHOLE)
        for (size_t i = 0; i < st->n; i++)
            if (cik_ap_prefix(t, &st->node[i].addr) && !st->node[i].det)
                return AP_R_UNCERTAIN_INPUT;
    /* preconditions, as for each replacement */
    for (uint32_t m = 0; m < e->nsim; m++)
        if (!cik_ap_scope_typed(e->sim[m]))
            return AP_R_SCOPE;
    uint8_t life = tn ? tn->life : AP_ABSENT;
    if (life == AP_ABSENT)
        return AP_R_ABSENT;
    if (!live(life))
        return AP_R_STATE;
    for (uint32_t m = 0; m < e->nsim; m++)
        if (e->sim[m]->pre && life != AP_AWAITING)
            return AP_R_STATE;
    uint32_t *ord = cik_calloc(st->a, e->nsim ? e->nsim : 1, sizeof *ord);
    if (!ord)
        return -2;
    sim_canon(e, ord);
    for (uint32_t q = 0; q < e->nsim; q++) { /* the context check (C only), canonical order */
        uint32_t m = ord[q];
        ap_uop o;
        memset(&o, 0, sizeof o);
        o.e = e->sim[m];
        o.target = *t;
        int cx = context_check(st, &o);
        if (cx == -2 || cx == 0) {
            cik_free(st->a, ord);
            return cx == 0 ? AP_R_CONTEXT : -2;
        }
        if (cx == -1 && *nskip < 256) {
            skipped[*nskip] = e->sim[m]->id;
            skipped_at[(*nskip)++] = *t;
        }
    }
    /* the sites, in the original texts */
    ap_sites ss = {NULL, 0, 0};
    bool *lay = cik_calloc(st->a, e->nsim, sizeof *lay);
    uint32_t *cnt = cik_calloc(st->a, e->nsim, sizeof *cnt);
    bool ok = lay && cnt;
    for (uint32_t m = 0; ok && m < e->nsim; m++) {
        const ap_event *x = e->sim[m];
        ap_occ r;
        lay[m] = occ_of(st, tn, x, &r) && cik_ap_occ_layout(&r);
        if (st->laylog && r.eq_pos != r.ex_pos)
            laylog_push(st->a, st->laylog, x, t, &r, true);
        if (x->scope == AP_SCOPE_WHOLE) {
            for (size_t i = 0; ok && i < st->n; i++) {
                const ap_node *u = &st->node[i];
                if (!cik_ap_prefix(t, &u->addr) || !live(u->life))
                    continue;
                ok = sim_region(st->a, &ss, m, i, 0, &u->text, 0, u->text.n, &x->old, lay[m]) &&
                     sim_region(st->a, &ss, m, i, 1, &u->close, 0, u->close.n, &x->old, lay[m]);
            }
        } else {
            const ap_buf *rb;
            size_t b, en;
            if (scope_region(tn, x, &rb, &b, &en))
                ok = sim_region(st->a, &ss, m, (size_t)(tn - st->node),
                                rb == &tn->text    ? 0
                                : rb == &tn->close ? 1
                                                   : 2,
                                rb, b, en, &x->old, lay[m]);
        }
    }
    for (size_t i = 1; ok && i < ss.n; i++) { /* by unit, buffer, position, replacement */
        ap_site x = ss.s[i];
        size_t q = i;
        while (q > 0 && site_cmp(&ss.s[q - 1], &x) > 0) {
            ss.s[q] = ss.s[q - 1];
            q--;
        }
        ss.s[q] = x;
    }
    size_t nc = 0, ci[AP_SIM_MAX];
    for (size_t i = 0; ok && i < ss.n; i++) {
        for (size_t k = 0; k < ss.n && !ss.s[i].contested; k++)
            ss.s[i].contested = k != i && site_ovl(&ss.s[i], &ss.s[k]);
        if (ss.s[i].contested && nc++ < AP_SIM_MAX)
            ci[nc - 1] = i;
    }
    int res = ok ? AP_R_OCCURRENCE : -2;
    bool *ch = NULL, *first = NULL, self = false;
    for (size_t i = 0; ok && i < ss.n; i++) /* a replacement's own occurrences overlap */
        for (size_t k = i + 1; k < ss.n && !self; k++)
            self = ss.s[k].m == ss.s[i].m && site_ovl(&ss.s[i], &ss.s[k]);
    if (ok && nc > AP_SIM_MAX)
        res = AP_R_ORDER;
    else if (ok && !self) {
        ch = cik_calloc(st->a, ss.n + 1, sizeof *ch);
        first = cik_calloc(st->a, ss.n + 1, sizeof *first);
        bool found = false;
        ok = ch && first;
        for (uint32_t mask = 0; ok && mask < (1u << nc) && res != AP_R_UNCERTAIN_INPUT; mask++) {
            for (size_t i = 0; i < ss.n; i++)
                ch[i] = !ss.s[i].contested;
            for (size_t k = 0; k < nc; k++)
                ch[ci[k]] = (mask >> k) & 1u;
            if (!sim_adm(e, &ss, ch, cnt))
                continue;
            if (!found) {
                memcpy(first, ch, ss.n * sizeof *ch);
                found = true;
                res = PRE_OK;
                continue;
            }
            int same = sim_same(st, e, &ss, first, ch);
            if (same == -2)
                ok = false;
            else if (!same) {
                res = AP_R_OCCURRENCE;
                break;
            }
        }
        if (!ok)
            res = -2;
    }
    /* the effect: every unit under the target (the model's aApply, nothing overwritten) */
    for (size_t i = 0; res == PRE_OK && i < st->n; i++) {
        ap_node *u = &st->node[i];
        if (!cik_ap_prefix(t, &u->addr))
            continue;
        if (!journal_save(st, j, i)) {
            res = -2;
            break;
        }
        bool text_chg = false, title_chg = false;
        for (size_t lo = 0; res == PRE_OK && lo < ss.n;) {
            size_t hi = lo + 1;
            while (hi < ss.n && ss.s[hi].node == ss.s[lo].node && ss.s[hi].buf == ss.s[lo].buf)
                hi++;
            bool any = false;
            for (size_t k = lo; k < hi; k++)
                any |= first[k];
            if (ss.s[lo].node == i && any) {
                char *o = NULL;
                size_t on = 0;
                if (!sim_splice(st, e, &ss, lo, hi, first, &o, &on)) {
                    res = -2;
                    break;
                }
                ap_buf *b = site_buf(u, ss.s[lo].buf);
                cik_free(st->a, b->p);
                b->p = o;
                b->n = on;
                if (ss.s[lo].buf == 2)
                    title_chg = true;
                else
                    text_chg = true;
            }
            lo = hi;
        }
        for (uint32_t q = 0; res == PRE_OK && q < e->nsim; q++) { /* canonical order (prov) */
            uint32_t m = ord[q];
            bool tc = false, ti = false;
            for (size_t k = 0; k < ss.n; k++)
                if (first[k] && ss.s[k].m == m && ss.s[k].node == i) {
                    tc |= ss.s[k].buf != 2;
                    ti |= ss.s[k].buf == 2;
                }
            if ((tc || ti) && !push_chg(st->a, u,
                                        (ap_chg){e->sim[m]->id, d, e->sim[m]->op, u->life, u->life,
                                                 tc, ti, lay[m]}))
                res = -2;
        }
        (void)text_chg;
        (void)title_chg;
        if (res != PRE_OK)
            break;
        bool sk = sticky_covers(st, &u->addr), fk = force_covers(st, &u->addr);
        bool nd = u->det && !sk && !fk, ne = u->ex && !sk && !fk, nw = u->wd && !sk;
        if (nd) {
            cik_free(st->a, u->blk);
            u->blk = NULL;
            u->nblk = 0;
        } else if (u->det)
            u->since = d;
        u->det = nd;
        u->ex = ne;
        u->wd = nw;
    }
    cik_free(st->a, ss.s);
    cik_free(st->a, lay);
    cik_free(st->a, cnt);
    cik_free(st->a, ch);
    cik_free(st->a, first);
    cik_free(st->a, ord);
    return res;
}

static bool apply_group(ap_state *st, const ap_event *const *g, size_t ng, uint32_t d) {
    bool unc = false, unresolved = false;
    for (size_t k = 0; k < ng; k++) {
        unc |= uncertain_event(g[k]);
        unresolved |= g[k]->eff == 0;
    }
    if (unc) {
        ap_blk bs[64];
        size_t nb = 0;
        for (size_t k = 0; k < ng && nb + 2 <= 64; k++) {
            if (!g[k]->certain)
                bs[nb++] = (ap_blk){AP_B_HELD, 0, g[k]->id, 0};
            if (g[k]->eff == 0)
                bs[nb++] = (ap_blk){AP_B_TIME, 0, g[k]->id, 0};
        }
        bool fo = ng > 0;
        for (size_t k = 0; k < ng; k++)
            fo &= fo_ev(g[k]);
        if (fo)
            return mark_force(st, g, ng, bs, nb, d);
        if (!mark_group(st, g, ng, bs, nb, d, KEEP_HELD))
            return false;
        if (unresolved)
            for (size_t k = 0; k < ng; k++)
                for (uint32_t t = 0; t < g[k]->nt; t++) {
                    if (!grow(st->a, (void **)&st->sticky, &st->capsticky, st->nsticky + 1,
                              sizeof *st->sticky, AP_NODES_MAX))
                        return false;
                    /* a range's unresolved time covers its parent's subtree (any sibling) */
                    st->sticky[st->nsticky++] =
                        g[k]->t[t].range ? parent_of(&g[k]->t[t].from) : g[k]->t[t].from;
                }
        /* an unresolved time on a container covers its established members, an end's also its
         * possible members */
        for (size_t k = 0; k < ng && unresolved; k++)
            for (size_t i = 0; i < st->n && container_target(st, g[k]) != SIZE_MAX; i++) {
                int m = member_hist(st, container_target(st, g[k]), i, end_when(g[k]));
                if (container_end(st, g[k]) != SIZE_MAX ? m == 0 : m != 1)
                    continue;
                if (!grow(st->a, (void **)&st->sticky, &st->capsticky, st->nsticky + 1,
                          sizeof *st->sticky, AP_NODES_MAX))
                    return false;
                st->sticky[st->nsticky++] = st->node[i].addr;
            }
        /* a compound's unresolved time covers its sections and those its subtitle heads */
        for (size_t k = 0; k < ng && unresolved; k++)
            for (size_t i = 0; i < st->n && g[k]->nsec; i++) {
                const ap_addr *a = &st->node[i].addr;
                if (a->n != 1 || !(compound_covers(g[k], a) || heads_cover(st, g[k], a)))
                    continue;
                if (!grow(st->a, (void **)&st->sticky, &st->capsticky, st->nsticky + 1,
                          sizeof *st->sticky, AP_NODES_MAX))
                    return false;
                st->sticky[st->nsticky++] = *a;
            }
        return true;
    }
    ap_journal j = {NULL, 0, 0};
    ap_uops ops = {NULL, 0, 0};
    ap_blk fail = {0, 0, 0, 0};
    bool failed = false, ok = true;
    /* context skips to note once the group applies */
    uint32_t skipped[256];
    ap_addr skipped_at[256];
    size_t nskip = 0;
    for (size_t k = 0; k < ng && !failed && ok; k++) {
        if (g[k]->op == AP_OP_SIM) { /* the replacements of one target, at once */
            int r = sim_step(st, &j, g[k], d, skipped, skipped_at, &nskip);
            if (r == -2)
                ok = false;
            else if (r != PRE_OK) {
                fail = r == AP_R_UNCERTAIN_INPUT ? (ap_blk){AP_B_INPUT, 0, g[k]->id, 0}
                                                 : (ap_blk){AP_B_REFUSED, (uint8_t)r, g[k]->id, 0};
                failed = true;
            }
            continue;
        }
        int r = expand(st, g[k], &ops);
        if (r == -2) {
            ok = false;
            break;
        }
        if (r == AP_R_UNCERTAIN_INPUT) {
            fail = (ap_blk){AP_B_INPUT, 0, g[k]->id, 0};
            failed = true;
            break;
        }
        if (r != PRE_OK) {
            fail = (ap_blk){AP_B_REFUSED, (uint8_t)r, g[k]->id, 0};
            failed = true;
            break;
        }
        for (size_t q = 0; q < ops.n && !failed && ok; q++) {
            const ap_uop *o = &ops.o[q];
            if (!reads_det(st, o)) {
                fail = (ap_blk){AP_B_INPUT, 0, g[k]->id, 0};
                failed = true;
                break;
            }
            int pr = pre_uop(st, o);
            if (pr != PRE_OK) {
                fail = (ap_blk){AP_B_REFUSED, (uint8_t)pr, g[k]->id, 0};
                failed = true;
                break;
            }
            int cx = context_check(st, o);
            if (cx == -2) {
                ok = false;
                break;
            }
            if (cx == 0) {
                fail = (ap_blk){AP_B_REFUSED, AP_R_CONTEXT, g[k]->id, 0};
                failed = true;
                break;
            }
            if (cx == -1 && nskip < 256) {
                skipped[nskip] = g[k]->id;
                skipped_at[nskip++] = o->target;
            }
            ok = apply_uop(st, &j, o, d);
        }
    }
    cik_free(st->a, ops.o);
    if (!ok) {
        journal_rollback(st, &j);
        journal_free(st, &j);
        return false;
    }
    if (failed) {
        journal_rollback(st, &j);
        journal_free(st, &j);
        return mark_group(st, g, ng, &fail, 1, d,
                          fail.kind == AP_B_REFUSED ? KEEP_REFUSED : KEEP_NONE);
    }
    journal_free(st, &j);
    for (size_t k = 0; k < nskip; k++) {
        ap_node *u = find_mut(st, &skipped_at[k]);
        if (u && !add_note(st->a, u, skipped[k]))
            return false;
    }
    for (size_t k = 0; k < ng; k++)
        if (!push_applied(st, g[k]->id))
            return false;
    return true;
}

/* ---- blocks, conflicts, the run ---------------------------------------------------------- */

static uint32_t ev_phase(const ap_event *e) {
    return e->pre ? 0 : e->op == AP_OP_COMMENCE ? 1 : 2;
}

static int key_cmp(const ap_event *x, const ap_event *y) {
    uint32_t a[8] = {ev_date(x), ev_phase(x), x->prom,   x->inst,
                     x->pos[0],  x->pos[1],   x->pos[2], x->id};
    uint32_t b[8] = {ev_date(y), ev_phase(y), y->prom,   y->inst,
                     y->pos[0],  y->pos[1],   y->pos[2], y->id};
    for (int k = 0; k < 8; k++)
        if (a[k] != b[k])
            return a[k] < b[k] ? -1 : 1;
    return 0;
}

/* Does a unit the event touches (its targets, an insertion's parent and anchor, a whole-scope
 * text operation's subtree) lie under one of h's targets? (The model's `interact`, one way.) */
static bool touches_under(const ap_state *st, const ap_event *e, const ap_event *h) {
    for (uint32_t k = 0; k < e->nt; k++) {
        const ap_target *t = &e->t[k];
        if (ev_covers(h, &t->from) || ev_covers(h, &t->to))
            return true;
        if (e->op == AP_OP_INSERT) {
            ap_addr pa = parent_of(&t->from);
            if (ev_covers(h, &pa))
                return true;
        }
        if (t->range || (cik_ap_op_class(e->op) == AP_CL_TEXT && e->scope == AP_SCOPE_WHOLE))
            for (size_t i = 0; i < st->n; i++) {
                const ap_addr *a = &st->node[i].addr;
                bool in = t->range ? in_range(t, a) : cik_ap_prefix(&t->from, a);
                if (in && ev_covers(h, a))
                    return true;
            }
    }
    if (e->has_anchor && ev_covers(h, &e->anchor))
        return true;
    /* an operation on a container (an end, a title, held or not) covers its members, or h's:
     * the units both cover (A3 Phase 2.3: not only ends; a held title change of a subtitle makes
     * its members uncertain and so interacts with any operation on them) */
    if (container_target(st, e) != SIZE_MAX || container_target(st, h) != SIZE_MAX)
        for (size_t i = 0; i < st->n; i++)
            if (st_covers(st, e, &st->node[i].addr) && st_covers(st, h, &st->node[i].addr))
                return true;
    /* a compound's sections, and those its subtitle heads */
    for (size_t i = 0; i < st->n && e->nsec; i++) {
        const ap_addr *a = &st->node[i].addr;
        if (a->n == 1 && (compound_covers(e, a) || heads_cover(st, e, a)) && st_covers(st, h, a))
            return true;
    }
    return false;
}

static bool interact(const ap_state *st, const ap_event *const *g, size_t ng,
                     const ap_event *const *h, size_t nh) {
    for (size_t i = 0; i < ng; i++)
        for (size_t k = 0; k < nh; k++)
            if (touches_under(st, g[i], h[k]) || touches_under(st, h[k], g[i]))
                return true;
    return false;
}

typedef struct {
    const ap_event **ev; /* the schedule, in order */
    size_t n;
    size_t *gstart; /* group starts in ev; gstart[ng] == n */
    size_t ng;
} ap_sched;

/* ---- the admissible orders of one day's instructions (A3 Phase 2.3) ----------------------
 *
 * The instructions of a block (one date and phase) carry no order of their own: the order key
 * (promulgation, instrument rank, position, input index) is never evidence. An order is
 * admissible when it respects every precedence the events state ("after": an instruction this
 * one must follow, established with its provenance by the driver); when none respects them all
 * (contradictory precedence) every order is admissible. The block applies one admissible order,
 * the canonical one (the model's `canon`: the first instruction in key order that follows no
 * remaining one, repeatedly), and a unit keeps a determined value, lifecycle or wording only
 * when every admissible order gives it the same (the model's `mergeU`). Instructions that do
 * not interact commute (`frame`), so the C enumerates the orders of each component of the
 * interaction relation on its own, from the state before the block; a component of more than
 * AP_ORDER_MAX instructions is not enumerated and every unit its instructions cover becomes
 * uncertain. */

#define AP_ORDER_MAX 7

/* Does group i name group j's (other) instruction as one it must follow (the model's `req`)? */
static bool grp_req(const ap_sched *sc, size_t i, size_t j) {
    uint32_t gj = sc->ev[sc->gstart[j]]->group;
    if (sc->ev[sc->gstart[i]]->group == gj)
        return false; /* an instruction never follows itself */
    for (size_t k = sc->gstart[i]; k < sc->gstart[i + 1]; k++)
        for (uint32_t q = 0; q < sc->ev[k]->nafter; q++)
            if (sc->ev[k]->after[q] == gj)
                return true;
    return false;
}

/* The block's groups g0.. in the order ord (n of them) respect every precedence (`resp`)? */
static bool ord_resp(const ap_sched *sc, const size_t *ord, size_t n) {
    for (size_t p = 0; p < n; p++)
        for (size_t q = p + 1; q < n; q++)
            if (grp_req(sc, ord[p], ord[q]))
                return false;
    return true;
}

/* The model's `topo`: repeatedly the first remaining group (in key order) that follows no other
 * remaining one; when none, the rest in key order. */
static void ord_topo(const ap_sched *sc, size_t g0, size_t n, size_t *ord, bool *used) {
    size_t k = 0;
    for (size_t i = 0; i < n; i++)
        used[i] = false;
    for (; k < n; k++) {
        size_t pick = SIZE_MAX;
        for (size_t i = 0; i < n && pick == SIZE_MAX; i++) {
            if (used[i])
                continue;
            bool free = true;
            for (size_t j = 0; j < n && free; j++)
                if (!used[j] && j != i && grp_req(sc, g0 + i, g0 + j))
                    free = false;
            if (free)
                pick = i;
        }
        if (pick == SIZE_MAX)
            break;
        used[pick] = true;
        ord[k] = g0 + pick;
    }
    for (size_t i = 0; i < n && k < n; i++)
        if (!used[i])
            ord[k++] = g0 + i;
}

static bool node_val_eq(const ap_node *u, const ap_node *v) {
    return u->life == v->life && buf_eq(&u->text, &v->text) && buf_eq(&u->close, &v->close) &&
           u->has_title == v->has_title && (!u->has_title || buf_eq(&u->title, &v->title));
}

static bool node_title_eq(const ap_node *u, const ap_node *v) {
    return u->has_title == v->has_title && (!u->has_title || buf_eq(&u->title, &v->title));
}

/* The disagreement of an order's unit r with the canonical unit x, by dimension (`mergeU`):
 * D its value determined, X its lifecycle and title, W its wording; B any difference at all
 * (the unit then names the block's groups as blockers, even where nothing determined is lost). */
#define AP_DIS_D 1u
#define AP_DIS_X 2u
#define AP_DIS_W 4u
#define AP_DIS_B 8u /* any difference in determination or value: the blockers are added */
static bool node_same(const ap_node *u, const ap_node *v);

static unsigned node_dis(const ap_node *r, const ap_node *x) {
    unsigned f = node_same(r, x) ? 0 : AP_DIS_B;
    if (x->det && !(r->det && node_val_eq(r, x)))
        f |= AP_DIS_D;
    if (x->ex && !(r->ex && r->life == x->life && node_title_eq(r, x)))
        f |= AP_DIS_X;
    if (x->wd && !(r->wd && buf_eq(&r->text, &x->text) && buf_eq(&r->close, &x->close) &&
                   node_title_eq(r, x) && live(r->life) == live(x->life)))
        f |= AP_DIS_W;
    return f;
}

static bool node_same(const ap_node *u, const ap_node *v) {
    return u->det == v->det && u->ex == v->ex && u->wd == v->wd && node_val_eq(u, v);
}

/* ---- the orders of one instruction's operations (A3 Phase 2.3, iorder) -------------------
 *
 * The operations of one instruction carry no execution order of their own. Under the engine's
 * semantics (each operation applied in turn to the text the earlier ones left, a text operation
 * checking its occurrences there) the order can matter, but an amending provision takes effect
 * at one time and its text lists its changes without sequencing them, so neither the textual
 * position nor the input order is evidence of an order. Every order of the operations is
 * admissible (the model's `iadm`, perms). The engine applies one representative, the canonical
 * order (iop_cmp: position, then content; never the input index), and a unit keeps its
 * determined value, lifecycle and wording only when every admissible order gives the same (the
 * model's `mergeI`); any disagreement adds the blocker AP_B_IORDER naming the instruction (its
 * canonical first event). Operations that do not interact commute (`frame`), so the C runs
 * every combination of the orders of each interaction component (their product; the other
 * operations keep their canonical places). When that product exceeds AP_IORDER_MAX orders the
 * admissible set is not established and the instruction is refused AP_R_ORDER (fail closed). A
 * held instruction applies nothing and an instruction of one operation has one order. */

#define AP_IORDER_MAX 5040u /* 7!: the orders enumerated for one instruction, at most */

static int u32_cmp(uint32_t a, uint32_t b) {
    return a < b ? -1 : a > b;
}

/* Length first, then bytes (the model's length-prefixed token lists). */
static int ibuf_cmp(const ap_buf *x, const ap_buf *y) {
    if (x->n != y->n)
        return x->n < y->n ? -1 : 1;
    if (x->n == 0)
        return 0;
    int c = memcmp(x->p, y->p, x->n);
    return c < 0 ? -1 : c > 0;
}

static int iaddr_cmp(const ap_addr *x, const ap_addr *y) {
    if (x->n != y->n)
        return x->n < y->n ? -1 : 1;
    for (uint8_t k = 0; k < x->n; k++) {
        int c = u32_cmp(x->s[k].kind, y->s[k].kind);
        if (c)
            return c;
        c = strcmp(x->s[k].label, y->s[k].label);
        if (c)
            return c < 0 ? -1 : 1;
    }
    return 0;
}

/* The canonical order of one instruction's operations (the model's `ekey`): position, type,
 * targets, old words, new words (text and title operations), all, payload units (relative
 * address, text, title), anchor; then what the model does not hold (scope, sentence, the flat
 * payload, context, exceptions). Content-identical operations are interchangeable. */
static int iop_cmp(const ap_event *x, const ap_event *y) {
    int c;
    for (int k = 0; k < 3; k++)
        if ((c = u32_cmp(x->pos[k], y->pos[k])))
            return c;
    if ((c = u32_cmp(x->op, y->op)))
        return c;
    if ((c = u32_cmp(x->nt, y->nt)))
        return c;
    for (uint32_t k = 0; k < x->nt; k++) {
        if ((c = iaddr_cmp(&x->t[k].from, &y->t[k].from)) ||
            (c = u32_cmp(x->t[k].range, y->t[k].range)) ||
            (c = iaddr_cmp(&x->t[k].to, &y->t[k].to)))
            return c;
    }
    bool unit = x->op == AP_OP_REENACT || x->op == AP_OP_INSERT;
    if ((c = ibuf_cmp(&x->old, &y->old)))
        return c;
    if (!unit && (c = ibuf_cmp(&x->new_, &y->new_)))
        return c;
    if ((c = u32_cmp(x->all, y->all)) || (c = u32_cmp(x->npay, y->npay)))
        return c;
    for (uint32_t k = 0; k < x->npay; k++) {
        const ap_part *p = &x->pay[k], *q = &y->pay[k];
        if ((c = iaddr_cmp(&p->rel, &q->rel)) || (c = ibuf_cmp(&p->text, &q->text)) ||
            (c = u32_cmp(p->has_title, q->has_title)) ||
            (p->has_title && (c = ibuf_cmp(&p->title, &q->title))))
            return c;
    }
    if ((c = u32_cmp(x->has_anchor, y->has_anchor)) ||
        (x->has_anchor && (c = iaddr_cmp(&x->anchor, &y->anchor))))
        return c;
    if ((c = u32_cmp(x->scope, y->scope)) || (c = u32_cmp(x->sentence, y->sentence)) ||
        (unit && (c = ibuf_cmp(&x->new_, &y->new_))) ||
        (c = u32_cmp(x->has_ctx_open, y->has_ctx_open)) ||
        (c = ibuf_cmp(&x->ctx_open, &y->ctx_open)) ||
        (c = u32_cmp(x->has_ctx_close, y->has_ctx_close)) ||
        (c = ibuf_cmp(&x->ctx_close, &y->ctx_close)) || (c = u32_cmp(x->nexcept, y->nexcept)))
        return c;
    for (uint32_t k = 0; k < x->nexcept; k++)
        if ((c = iaddr_cmp(&x->except[k], &y->except[k])))
            return c;
    return 0;
}

/* The next permutation of p[0..m) in lexicographic order; false after the last. */
static bool next_perm(uint8_t *p, size_t m) {
    if (m < 2)
        return false;
    size_t i = m - 1;
    while (i > 0 && p[i - 1] >= p[i])
        i--;
    if (i == 0)
        return false;
    size_t j = m - 1;
    while (p[j] <= p[i - 1])
        j--;
    uint8_t t = p[i - 1];
    p[i - 1] = p[j];
    p[j] = t;
    for (size_t a = i, b = m - 1; a < b; a++, b--) {
        t = p[a];
        p[a] = p[b];
        p[b] = t;
    }
    return true;
}

static bool title_apart(const ap_event *x, const ap_event *y);

/* Runs the operations in the order o from s0 and folds the disagreements with st into dis; *fail
 * is set when the instruction is refused (or held) in that order. */
static bool iorder_run(const ap_state *st, const ap_state *s0, const ap_event *const *o, size_t ng,
                       uint32_t d, unsigned *dis, bool *any, bool *fail) {
    ap_state r;
    if (cik_ap_state_clone(s0, &r) != CIK_OK)
        return false;
    bool ok = apply_group(&r, o, ng, d);
    if (ok && r.napplied == s0->napplied)
        *fail = true;
    for (size_t u = 0; ok && u < r.n && u < st->n; u++)
        if (!node_same(&r.node[u], &st->node[u])) {
            dis[u] |= node_dis(&r.node[u], &st->node[u]);
            *any = true;
        }
    cik_ap_state_free(&r);
    return ok;
}

/* The canonical order c (applied to st already) against the other orders, each run from s0; the
 * units they disagree on lose what they disagree in and name the instruction (the model's
 * mergeI over every order). Operations of different components do not interact, so an order's
 * success and values depend only on each component's own order: every combination of the
 * components' orders (their product, the canonical places kept) gives every success. Which
 * operation is refused first, and so the refusal, also depends on how the components
 * interleave; when an order is refused, every order of each component is also run first (the
 * rest canonical), which reaches every first refusal. */
static bool iorder_merge(ap_state *st, const ap_state *s0, const ap_event *const *c, size_t ng,
                         const size_t *comp, const size_t *csz, uint32_t d) {
    size_t ncomp = 0, nperm = 0;
    for (size_t k = 0; k < ng; k++)
        if (csz[k] > 0)
            ncomp++;
    size_t *slot = cik_calloc(st->a, ng, sizeof *slot);          /* per component, ascending */
    size_t *cbeg = cik_calloc(st->a, ncomp + 1, sizeof *cbeg);   /* its slots [cbeg, cbeg+1) */
    size_t *pbeg = cik_calloc(st->a, ncomp + 1, sizeof *pbeg);   /* its orders in perm */
    size_t *digit = cik_calloc(st->a, ncomp + 1, sizeof *digit); /* the order chosen */
    const ap_event **o = cik_calloc(st->a, ng, sizeof *o);
    unsigned *dis = cik_calloc(st->a, st->n ? st->n : 1, sizeof *dis);
    bool *in = cik_calloc(st->a, ng, sizeof *in);
    uint8_t *perm = NULL;
    bool ok = slot && cbeg && pbeg && digit && o && dis && in;
    for (size_t k = 0, q = 0, w = 0; ok && k < ng; k++) {
        if (csz[k] == 0)
            continue;
        size_t f = 1;
        for (size_t i = 2; i <= csz[k]; i++)
            f *= i; /* at most AP_IORDER_MAX (iorder_step) */
        pbeg[q] = nperm;
        nperm += f * csz[k];
        cbeg[q] = w;
        for (size_t i = 0; i < ng; i++)
            if (comp[i] == k)
                slot[w++] = i;
        cbeg[++q] = w;
    }
    if (ok) {
        pbeg[ncomp] = nperm;
        perm = cik_calloc(st->a, nperm + 1, 1);
        ok = perm != NULL;
    }
    for (size_t q = 0; ok && q < ncomp; q++) { /* every order of component q, lexicographic */
        size_t m = cbeg[q + 1] - cbeg[q];
        uint8_t p[8];
        for (size_t i = 0; i < m; i++)
            p[i] = (uint8_t)i;
        size_t at = pbeg[q];
        do {
            memcpy(perm + at, p, m);
            at += m;
        } while (next_perm(p, m));
    }
    bool any = false, fail = ok && st->napplied == s0->napplied;
    while (ok) {
        /* the next combination (odometer); the first, all canonical, is the applied one */
        size_t q = 0;
        for (; q < ncomp; q++) {
            size_t m = cbeg[q + 1] - cbeg[q];
            if ((digit[q] + 1) * m < pbeg[q + 1] - pbeg[q]) {
                digit[q]++;
                break;
            }
            digit[q] = 0;
        }
        if (q == ncomp)
            break;
        for (size_t r = 0; r < ncomp; r++) {
            size_t m = cbeg[r + 1] - cbeg[r];
            const uint8_t *p = perm + pbeg[r] + digit[r] * m;
            for (size_t j = 0; j < m; j++)
                o[slot[cbeg[r] + j]] = c[slot[cbeg[r] + p[j]]];
        }
        ok = iorder_run(st, s0, o, ng, d, dis, &any, &fail);
    }
    /* a refusal: every order of each component first, the rest canonical */
    for (size_t q = 0; ok && fail && q < ncomp; q++) {
        size_t m = cbeg[q + 1] - cbeg[q];
        for (size_t i = 0; i < ng; i++)
            in[i] = false;
        for (size_t j = 0; j < m; j++)
            in[slot[cbeg[q] + j]] = true;
        for (size_t t = pbeg[q]; ok && t < pbeg[q + 1]; t += m) {
            size_t w = 0;
            for (size_t j = 0; j < m; j++)
                o[w++] = c[slot[cbeg[q] + perm[t + j]]];
            for (size_t i = 0; i < ng; i++)
                if (!in[i])
                    o[w++] = c[i];
            bool f2 = false;
            ok = iorder_run(st, s0, o, ng, d, dis, &any, &f2);
        }
    }
    /* the units the orders disagree on: uncertain where they differ, naming the instruction */
    for (size_t u = 0; ok && any && u < st->n; u++) {
        if (!dis[u])
            continue;
        ap_node *x = &st->node[u];
        ok = add_blk(st->a, x, (ap_blk){AP_B_IORDER, 0, c[0]->id, 0});
        if (x->det && (dis[u] & AP_DIS_D))
            x->since = d;
        x->det = x->det && !(dis[u] & AP_DIS_D);
        x->ex = x->ex && !(dis[u] & AP_DIS_X);
        x->wd = x->wd && !(dis[u] & AP_DIS_W);
    }
    cik_free(st->a, slot);
    cik_free(st->a, cbeg);
    cik_free(st->a, pbeg);
    cik_free(st->a, digit);
    cik_free(st->a, perm);
    cik_free(st->a, o);
    cik_free(st->a, dis);
    cik_free(st->a, in);
    return ok;
}

/* The instruction's items in canonical order c (its operations ev, ne of them, in canonical
 * order), their interaction components and orders: refused above the bound, else applied with
 * every order compared. The applied events of the canonical run are recorded as the
 * instruction's own events in canonical order (the model's fixA). */
static bool iorder_step(ap_state *st, const ap_event *const *c, size_t ng,
                        const ap_event *const *ev, size_t ne, size_t *comp, size_t *csz,
                        uint32_t d) {
    bool unc = false;
    for (size_t k = 0; k < ng; k++)
        unc |= uncertain_event(c[k]);
    if (unc) /* held: nothing is applied, in any order */
        return apply_group(st, c, ng, d);
    for (size_t i = 0; i < ng; i++)
        comp[i] = i;
    for (size_t i = 0; i < ng; i++)
        for (size_t j = i + 1; j < ng; j++) {
            if (comp[i] == comp[j] || title_apart(c[i], c[j]) || title_apart(c[j], c[i]) ||
                !interact(st, c + i, 1, c + j, 1))
                continue;
            size_t from = comp[j], to = comp[i];
            for (size_t k = 0; k < ng; k++)
                if (comp[k] == from)
                    comp[k] = to;
        }
    uint64_t prod = 1;
    for (size_t k = 0; k < ng; k++)
        csz[comp[k]]++;
    for (size_t k = 0; k < ng && prod <= AP_IORDER_MAX; k++)
        for (size_t f = 2; f <= csz[k] && prod <= AP_IORDER_MAX; f++)
            prod *= f;
    if (prod > AP_IORDER_MAX) { /* the admissible orders are not enumerated: refused */
        ap_blk fail = {AP_B_REFUSED, AP_R_ORDER, c[0]->id, 0};
        return mark_group(st, c, ng, &fail, 1, d, KEEP_REFUSED);
    }
    ap_state s0;
    if (cik_ap_state_clone(st, &s0) != CIK_OK)
        return false;
    bool ok = apply_group(st, c, ng, d);
    if (ok && st->napplied > s0.napplied) {
        st->napplied = s0.napplied;
        for (size_t k = 0; ok && k < ne; k++)
            ok = push_applied(st, ev[k]->id);
    }
    ok = ok && iorder_merge(st, &s0, c, ng, comp, csz, d);
    cik_ap_state_free(&s0);
    return ok;
}

/* A title change and an operation strictly inside its target (the model's `titleApart`): the
 * title change alters the title only, which the other neither reads nor writes, so they commute.
 * Inside a container (part, chapter, subtitle) is any section-level address; inside a section
 * or below, an address it prefixes. The block's `interact` covers a container's members for a
 * held title change; within one instruction every operation is certain. */
static bool title_apart(const ap_event *x, const ap_event *y) {
    if (x->op != AP_OP_REPLACE_TITLE || x->nt != 1 || x->t[0].range || y->nsec)
        return false;
    const ap_addr *t = &x->t[0].from;
    bool cont = t->n == 1 && t->s[0].kind != AP_K_ROOT && t->s[0].kind < AP_K_SECTION;
    for (uint32_t k = 0; k < y->nt + (y->has_anchor ? 1u : 0u); k++) {
        for (int e = 0; e < 2; e++) {
            const ap_addr *a = k < y->nt ? (e ? &y->t[k].to : &y->t[k].from) : &y->anchor;
            bool in = cont ? a->n >= 1 && a->s[0].kind >= AP_K_SECTION
                           : a->n > t->n && cik_ap_prefix(t, a);
            if (!in)
                return false;
        }
    }
    return true;
}

/* A replacement that can take part in a simultaneous substitution: one target, no range. */
static bool sim_rep(const ap_event *e) {
    return e->op == AP_OP_REPLACE_TEXT && e->nt == 1 && !e->t[0].range;
}

static bool sim_peer(const ap_event *x, const ap_event *y) {
    return sim_rep(x) && sim_rep(y) && cik_ap_addr_eq(&x->t[0].from, &y->t[0].from);
}

static int pos_cmp(const ap_event *x, const ap_event *y) {
    for (int k = 0; k < 3; k++)
        if (x->pos[k] != y->pos[k])
            return x->pos[k] < y->pos[k] ? -1 : 1;
    return 0;
}

/* One instruction (the model's estepI): its items (the model's `items`: the replacements of
 * one target as one simultaneous substitution, every other operation alone) in the canonical
 * order, every admissible order compared; a held instruction its operations. */
static bool step_group(ap_state *st, const ap_event *const *g, size_t ng, uint32_t d) {
    if (ng <= 1)
        return apply_group(st, g, ng, d);
    const ap_event **c = cik_calloc(st->a, ng, sizeof *c);
    const ap_event **it = cik_calloc(st->a, ng, sizeof *it);
    const ap_event **mem = cik_calloc(st->a, ng, sizeof *mem); /* the substitutions' members */
    ap_event *syn = cik_calloc(st->a, ng, sizeof *syn);        /* the substitutions */
    size_t *comp = cik_calloc(st->a, ng, sizeof *comp);
    size_t *csz = cik_calloc(st->a, ng, sizeof *csz);
    bool *used = cik_calloc(st->a, ng, sizeof *used);
    bool ok = c && it && mem && syn && comp && csz && used;
    for (size_t i = 0; ok && i < ng; i++) { /* the canonical order: by iop_cmp, stable */
        size_t q = i;
        while (q > 0 && iop_cmp(c[q - 1], g[i]) > 0) {
            c[q] = c[q - 1];
            q--;
        }
        c[q] = g[i];
    }
    bool unc = false;
    for (size_t k = 0; k < ng; k++)
        unc |= uncertain_event(c[k]);
    size_t ni = 0, nm = 0, ns = 0;
    for (size_t i = 0; ok && !unc && i < ng; i++) { /* operations outside every substitution */
        bool peer = false;
        for (size_t k = 0; k < ng && !peer; k++)
            peer = k != i && sim_peer(c[i], c[k]);
        if (!peer)
            it[ni++] = c[i];
    }
    for (size_t i = 0; ok && !unc && i < ng; i++) { /* a substitution per target */
        if (used[i] || !sim_rep(c[i]))
            continue;
        size_t m0 = nm;
        for (size_t k = i; k < ng; k++)
            if (!used[k] && (k == i || sim_peer(c[i], c[k]))) {
                used[k] = true;
                /* by event, as the model's rkey (its id first) */
                size_t q = nm++;
                while (q > m0 && mem[q - 1]->id > c[k]->id) {
                    mem[q] = mem[q - 1];
                    q--;
                }
                mem[q] = c[k];
            }
        if (nm - m0 < 2) { /* one replacement of its target: an item of its own */
            nm = m0;
            continue;
        }
        /* named by its first member in the canonical order (iop_cmp, then the event id among
         * content-identical ones; the model's simEv, `ckey`), never by the smallest id alone (A3
         * Phase 2.3, prov): ids are event-file line indices */
        size_t f0 = m0;
        for (size_t k = m0 + 1; k < nm; k++) {
            int cf = iop_cmp(mem[k], mem[f0]);
            if (cf < 0 || (cf == 0 && mem[k]->id < mem[f0]->id))
                f0 = k;
        }
        ap_event *x = &syn[ns++];
        *x = *mem[f0];
        x->op = AP_OP_SIM;
        x->sim = mem + m0;
        x->nsim = (uint32_t)(nm - m0);
        x->certain = true;
        x->old = (ap_buf){NULL, 0};
        x->new_ = (ap_buf){NULL, 0};
        x->all = false;
        x->sentence = 0;
        x->has_ctx_open = x->has_ctx_close = false;
        x->ctx_open = x->ctx_close = (ap_buf){NULL, 0};
        x->scope = mem[m0]->scope;
        for (size_t k = m0; k < nm; k++) {
            if (mem[k]->scope == AP_SCOPE_WHOLE)
                x->scope = AP_SCOPE_WHOLE;
            else if (mem[k]->scope == AP_SCOPE_TITLE && x->scope != AP_SCOPE_WHOLE)
                x->scope = AP_SCOPE_TITLE;
            if (pos_cmp(mem[k], x) < 0)
                memcpy(x->pos, mem[k]->pos, sizeof x->pos);
        }
        it[ni++] = x;
    }
    if (ok && !unc && ns) /* the items in canonical order, stable */
        for (size_t i = 1; i < ni; i++) {
            const ap_event *x = it[i];
            size_t q = i;
            while (q > 0 && iop_cmp(it[q - 1], x) > 0) {
                it[q] = it[q - 1];
                q--;
            }
            it[q] = x;
        }
    if (ok && (unc || !ns))
        ok = iorder_step(st, c, ng, c, ng, comp, csz, d);
    else if (ok)
        ok = iorder_step(st, it, ni, c, ng, comp, csz, d);
    cik_free(st->a, c);
    cik_free(st->a, it);
    cik_free(st->a, mem);
    cik_free(st->a, syn);
    cik_free(st->a, comp);
    cik_free(st->a, csz);
    cik_free(st->a, used);
    return ok;
}

/* Runs the groups ord[0..n) on a copy of s0 into *out. */
static bool run_order(const ap_state *s0, const ap_sched *sc, const size_t *ord, size_t n,
                      uint32_t d, ap_state *out) {
    if (cik_ap_state_clone(s0, out) != CIK_OK)
        return false;
    for (size_t k = 0; k < n; k++)
        if (!step_group(out, sc->ev + sc->gstart[ord[k]],
                        sc->gstart[ord[k] + 1] - sc->gstart[ord[k]], d))
            return false;
    return true;
}

/* The component's orders: every permutation of its m groups (in canonical order cm) that
 * respects the block's precedence (its transitive closure `before`, ng x ng over block
 * indices; NULL: contradictory precedence, every order) is run from s0 and compared with the
 * component's canonical run; dis[q] collects the dimensions in which node q disagrees with the
 * canonical state st. */
static bool comp_orders(const ap_state *s0, const ap_state *st, const ap_sched *sc, size_t g0,
                        const size_t *cm, size_t m, const bool *before, size_t ng, uint32_t d,
                        unsigned *dis) {
    ap_state kc;
    if (!run_order(s0, sc, cm, m, d, &kc)) {
        cik_ap_state_free(&kc);
        return false;
    }
    size_t perm[AP_ORDER_MAX], idx[AP_ORDER_MAX], c[AP_ORDER_MAX];
    for (size_t i = 0; i < m; i++) {
        idx[i] = i;
        c[i] = 0;
    }
    bool ok = true;
    /* Heap's algorithm over idx; the identity (the canonical order) is skipped */
    size_t i = 1;
    while (ok && i < m) {
        if (c[i] < i) {
            size_t a = i % 2 ? c[i] : 0, t = idx[a];
            idx[a] = idx[i];
            idx[i] = t;
            c[i]++;
            i = 1;
            bool adm = true;
            for (size_t p = 0; p < m && adm && before; p++)
                for (size_t q = p + 1; q < m && adm; q++)
                    if (before[(cm[idx[p]] - g0) * ng + (cm[idx[q]] - g0)])
                        adm = false; /* the earlier one must follow the later one */
            if (!adm)
                continue;
            for (size_t p = 0; p < m; p++)
                perm[p] = cm[idx[p]];
            ap_state r;
            ok = run_order(s0, sc, perm, m, d, &r);
            for (size_t q = 0; ok && q < r.n && q < kc.n && q < st->n; q++)
                if (!node_same(&r.node[q], &kc.node[q]))
                    dis[q] |= node_dis(&r.node[q], &st->node[q]);
            cik_ap_state_free(&r);
        } else {
            c[i] = 0;
            i++;
        }
    }
    cik_ap_state_free(&kc);
    return ok;
}

static bool step_block(ap_state *st, const ap_sched *sc, size_t g0, size_t g1) {
    uint32_t d = ev_date(sc->ev[sc->gstart[g0]]);
    size_t ng = g1 - g0;
    if (ng == 1)
        return step_group(st, sc->ev + sc->gstart[g0], sc->gstart[g0 + 1] - sc->gstart[g0], d);
    size_t *ord = cik_calloc(st->a, ng, sizeof *ord);
    size_t *comp = cik_calloc(st->a, ng, sizeof *comp);
    size_t *cm = cik_calloc(st->a, ng, sizeof *cm);
    bool *used = cik_calloc(st->a, ng, sizeof *used);
    bool *before = cik_calloc(st->a, ng * ng, sizeof *before);
    unsigned *dis = NULL;
    ap_state s0;
    bool have0 = false, ok = ord && comp && cm && used && before;
    if (ok) {
        /* the canonical order: topo when it respects the precedence, else key order */
        ord_topo(sc, g0, ng, ord, used);
        bool cyc = !ord_resp(sc, ord, ng);
        if (cyc)
            for (size_t i = 0; i < ng; i++)
                ord[i] = g0 + i;
        /* the precedence's transitive closure: before[i][j], i must follow j */
        for (size_t i = 0; i < ng; i++)
            for (size_t j = 0; j < ng; j++)
                before[i * ng + j] = !cyc && i != j && grp_req(sc, g0 + i, g0 + j);
        for (size_t k = 0; k < ng; k++)
            for (size_t i = 0; i < ng; i++)
                for (size_t j = 0; j < ng; j++)
                    if (before[i * ng + k] && before[k * ng + j])
                        before[i * ng + j] = true;
        ok = cik_ap_state_clone(st, &s0) == CIK_OK;
        have0 = ok;
        /* the interaction components (union by component label) */
        for (size_t i = 0; i < ng && ok; i++)
            comp[i] = i;
        for (size_t i = 0; i < ng && ok; i++)
            for (size_t j = i + 1; j < ng; j++) {
                const ap_event *const *g = sc->ev + sc->gstart[g0 + i];
                const ap_event *const *h = sc->ev + sc->gstart[g0 + j];
                if (comp[i] == comp[j] ||
                    !interact(&s0, g, sc->gstart[g0 + i + 1] - sc->gstart[g0 + i], h,
                              sc->gstart[g0 + j + 1] - sc->gstart[g0 + j]))
                    continue;
                size_t from = comp[j], to = comp[i];
                for (size_t k = 0; k < ng; k++)
                    if (comp[k] == from)
                        comp[k] = to;
            }
    }
    for (size_t k = 0; k < ng && ok; k++)
        ok = step_group(st, sc->ev + sc->gstart[ord[k]],
                        sc->gstart[ord[k] + 1] - sc->gstart[ord[k]], d);
    if (ok) {
        dis = cik_calloc(st->a, st->n ? st->n : 1, sizeof *dis);
        ok = dis != NULL;
    }
    bool any = false;
    for (size_t lab = 0; lab < ng && ok; lab++) {
        size_t m = 0;
        for (size_t k = 0; k < ng; k++) /* the component, in canonical order */
            if (comp[ord[k] - g0] == lab)
                cm[m++] = ord[k];
        if (m < 2)
            continue;
        if (m <= AP_ORDER_MAX) {
            ok = comp_orders(&s0, st, sc, g0, cm, m, before, ng, d, dis);
        } else {
            /* not enumerated: every unit the component covers is uncertain */
            for (size_t q = 0; q < st->n; q++)
                for (size_t k = 0; k < m; k++) {
                    const ap_event *const *g = sc->ev + sc->gstart[cm[k]];
                    size_t gn = sc->gstart[cm[k] + 1] - sc->gstart[cm[k]];
                    for (size_t e = 0; e < gn; e++)
                        if (st_covers(&s0, g[e], &st->node[q].addr))
                            dis[q] |= AP_DIS_B | (st->node[q].det ? AP_DIS_D : 0) |
                                      (st->node[q].ex ? AP_DIS_X : 0) |
                                      (st->node[q].wd ? AP_DIS_W : 0);
                }
        }
    }
    for (size_t q = 0; q < st->n && ok; q++)
        any |= dis[q] != 0;
    /* the units an order changes: their blockers name the groups that cover them (their
     * targets' subtrees, with a container's members: the model's nested layout), all of the
     * block's when none does, in canonical order */
    for (size_t q = 0; q < st->n && ok && any; q++) {
        if (!dis[q])
            continue;
        ap_node *u = &st->node[q];
        bool cov = false;
        for (size_t k = 0; k < ng && !cov; k++)
            for (size_t e = sc->gstart[ord[k]]; e < sc->gstart[ord[k] + 1] && !cov; e++)
                cov = st_covers(&s0, sc->ev[e], &u->addr);
        for (size_t k = 0; k < ng && ok; k++) {
            bool c = !cov;
            for (size_t e = sc->gstart[ord[k]]; e < sc->gstart[ord[k] + 1] && !c; e++)
                c = st_covers(&s0, sc->ev[e], &u->addr);
            if (c)
                ok = add_blk(st->a, u,
                             (ap_blk){AP_B_CONFLICT, 0, sc->ev[sc->gstart[ord[k]]]->id, 0});
        }
        if (u->det && (dis[q] & AP_DIS_D))
            u->since = d;
        u->det = u->det && !(dis[q] & AP_DIS_D);
        u->ex = u->ex && !(dis[q] & AP_DIS_X);
        u->wd = u->wd && !(dis[q] & AP_DIS_W);
    }
    if (have0)
        cik_ap_state_free(&s0);
    cik_free(st->a, dis);
    cik_free(st->a, ord);
    cik_free(st->a, comp);
    cik_free(st->a, cm);
    cik_free(st->a, used);
    cik_free(st->a, before);
    return ok;
}

/* Two events of one instruction, date and phase (one group). */
static bool same_ins(const ap_event *x, const ap_event *y) {
    return x->group == y->group && ev_date(x) == ev_date(y) && ev_phase(x) == ev_phase(y);
}

cik_status cik_ap_run(ap_state *st, const ap_event *ev, size_t n, uint32_t date) {
    if (!st || !st->a || (!ev && n))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: run: bad arguments");
    if (n > AP_EVENTS_MAX)
        return cik_fail(CIK_ERROR_LIMIT, "apply: more than %u events", AP_EVENTS_MAX);
    ap_sched sc = {NULL, 0, NULL, 0};
    sc.ev = cik_calloc(st->a, n + 1, sizeof *sc.ev);
    sc.gstart = cik_calloc(st->a, n + 1, sizeof *sc.gstart);
    if (!sc.ev || !sc.gstart) {
        cik_free(st->a, sc.ev);
        cik_free(st->a, sc.gstart);
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
    }
    for (size_t i = 0; i < n; i++)
        if (!ev[i].inert && ev_date(&ev[i]) <= date) {
            /* insertion by the key, stable */
            size_t q = sc.n++;
            while (q > 0 && key_cmp(sc.ev[q - 1], &ev[i]) > 0) {
                sc.ev[q] = sc.ev[q - 1];
                q--;
            }
            sc.ev[q] = &ev[i];
        }
    /* one instruction is one group per date and phase (A3 Phase 2.3, iorder; the model's
     * `gatherGo`): its later events join its first, whatever other instructions' events lie
     * between them in the key order (their carrier positions) */
    for (size_t i = 0; i < sc.n; i++) {
        size_t w = i + 1;
        while (w < sc.n && same_ins(sc.ev[w], sc.ev[i]))
            w++;
        for (size_t j = w; j < sc.n; j++)
            if (same_ins(sc.ev[j], sc.ev[i])) {
                const ap_event *x = sc.ev[j];
                for (size_t q = j; q > w; q--)
                    sc.ev[q] = sc.ev[q - 1];
                sc.ev[w++] = x;
            }
        i = w - 1;
    }
    for (size_t i = 0; i < sc.n; i++)
        if (i == 0 || !same_ins(sc.ev[i], sc.ev[i - 1]))
            sc.gstart[sc.ng++] = i;
    sc.gstart[sc.ng] = sc.n;
    bool ok = true;
    for (size_t b = 0; b < sc.ng && ok;) {
        const ap_event *f = sc.ev[sc.gstart[b]];
        size_t e = b + 1;
        while (e < sc.ng && ev_date(sc.ev[sc.gstart[e]]) == ev_date(f) &&
               ev_phase(sc.ev[sc.gstart[e]]) == ev_phase(f))
            e++;
        ok = step_block(st, &sc, b, e);
        b = e;
    }
    cik_free(st->a, sc.ev);
    cik_free(st->a, sc.gstart);
    return ok ? CIK_OK : cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
}

/* ---- preparation ------------------------------------------------------------------------- */

void cik_ap_event_free(const cik_alloc *a, ap_event *e) {
    if (!e)
        return;
    cik_free(a, e->t);
    cik_free(a, e->except);
    cik_free(a, e->after);
    buf_free(a, &e->old);
    buf_free(a, &e->new_);
    buf_free(a, &e->ctx_open);
    buf_free(a, &e->ctx_close);
    for (uint32_t k = 0; k < e->npay; k++) {
        buf_free(a, &e->pay[k].text);
        buf_free(a, &e->pay[k].close);
        buf_free(a, &e->pay[k].title);
    }
    cik_free(a, e->pay);
    cik_free(a, e->top);
    cik_free(a, e->lines);
    memset(e, 0, sizeof *e);
}

/* Appends one payload unit [b, en) of the kind, split into its subtree, as top unit k (ls: the
 * payload's line starts, or NULL). */
static cik_status add_unit(const cik_alloc *a, ap_event *e, const char *t, const uint8_t *ls,
                           size_t b, size_t en, uint8_t kind, const char label[AP_LABEL_MAX],
                           uint32_t k) {
    while (en > b && is_ws(t[en - 1]))
        en--;
    ap_split sp;
    cik_status s = cik_ap_split_lines(a, kind, t + b, en - b, ls ? ls + b : NULL, &sp);
    if (s != CIK_OK)
        return s;
    if (sp.status != AP_SPLIT_OK) {
        e->label_bad = true;
        e->bad_code = AP_R_LABEL;
        cik_ap_split_free(a, &sp);
        return CIK_OK;
    }
    e->top[k] = e->npay;
    size_t bytes;
    if (cik_mul_overflow((size_t)e->npay + sp.n, sizeof *e->pay, &bytes) ||
        (size_t)e->npay + sp.n > AP_NODES_MAX) {
        cik_ap_split_free(a, &sp);
        return cik_fail(CIK_ERROR_LIMIT, "apply: payload too large");
    }
    ap_part *q = cik_realloc(a, e->pay, bytes);
    if (!q) {
        cik_ap_split_free(a, &sp);
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
    }
    e->pay = q;
    for (size_t i = 0; i < sp.n; i++) {
        ap_part *pt = &e->pay[e->npay];
        memset(pt, 0, sizeof *pt);
        /* the relative address: the path of labels from the unit down to piece i */
        size_t chain[AP_DEPTH_MAX];
        size_t depth = 0;
        for (size_t c = i; c != 0 && c != UINT32_MAX && depth < AP_DEPTH_MAX; c = sp.p[c].parent)
            chain[depth++] = c;
        pt->rel.n = (uint8_t)depth;
        for (size_t d = 0; d < depth; d++) {
            const ap_piece *pc = &sp.p[chain[depth - 1 - d]];
            pt->rel.s[d].kind = pc->kind;
            memcpy(pt->rel.s[d].label, pc->label, AP_LABEL_MAX);
        }
        memcpy(pt->label, sp.p[i].label, AP_LABEL_MAX);
        const ap_piece *pc = &sp.p[i];
        pt->kind = i == 0 ? kind : pc->kind;
        if (!buf_set(a, &pt->text, t + b + pc->text.b, pc->text.e - pc->text.b) ||
            !buf_set(a, &pt->close, t + b + pc->close.b, pc->close.e - pc->close.b) ||
            !buf_set(a, &pt->title, t + b + pc->title.b,
                     pc->has_title ? pc->title.e - pc->title.b : 0)) {
            cik_ap_split_free(a, &sp);
            return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
        }
        pt->has_title = pc->has_title;
        pt->own = -1;
        if (pc->own_top != UINT32_MAX && pc->own_n >= 2) {
            pt->own = (int32_t)(e->top[k] + pc->own_top);
            pt->own_n = pc->own_n;
        }
        e->npay++;
    }
    memcpy(e->pay[e->top[k]].label, label, AP_LABEL_MAX);
    cik_ap_split_free(a, &sp);
    return CIK_OK;
}

static void bad_payload(ap_event *e, uint8_t code) {
    e->label_bad = true;
    e->bad_code = code;
}

static uint8_t pb_code(ap_pb_status s) {
    return s == AP_PB_AMBIGUOUS ? AP_R_BOUNDARY : AP_R_LABEL;
}

/* Splits the payload into units of the kind: [unit, its subtree] each, at the boundaries
 * cik_ap_payload_bounds finds (design § 10). A container's payload is its title, unless it
 * holds sections: then a subtitle's is a compound (the subtitle's title, then each section;
 * nsec), any other container's is refused AP_R_COMPOUND. */
static cik_status split_payload(const cik_alloc *a, ap_event *e, uint8_t kind, const uint8_t *ls) {
    const char *t = e->new_.p ? e->new_.p : "";
    size_t n = e->new_.n;
    bool range = e->t[0].range;
    ap_bounds *bd = cik_calloc(a, 1, sizeof *bd);
    if (!bd)
        return cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
    cik_status s = CIK_OK;
    if (is_container(kind)) {
        char lab[AP_LABEL_MAX];
        size_t used = 0, p0 = 0;
        while (p0 < n && is_ws(t[p0]))
            p0++;
        if (!cik_ap_leading_label(kind, t + p0, n - p0, lab, &used)) {
            bad_payload(e, AP_R_LABEL);
            goto done;
        }
        s = cik_ap_payload_bounds_lines(a, AP_K_SECTION, t, n, ls, AP_PB_CHAIN, NULL, 0, NULL,
                                        p0 + used, bd);
        if (s != CIK_OK)
            goto done;
        if (bd->status != AP_PB_OK) {
            bad_payload(e, pb_code(bd->status));
            goto done;
        }
        uint32_t nsec = (uint32_t)bd->n;
        if (nsec == 0 && (e->nt > 1 || range)) {
            bad_payload(e, AP_R_COMPOUND); /* a list or range of containers */
            goto done;
        }
        if (nsec > 0) {
            /* a compound: a subtitle with its sections, one target or the sections named */
            bool named = e->nt == 1 + nsec;
            for (uint32_t j = 1; j < e->nt && named; j++) {
                const ap_addr *x = &e->t[j].from;
                named = !e->t[j].range && x->n == 1 && x->s[0].kind == AP_K_SECTION &&
                        !strcmp(x->s[0].label, bd->label[j - 1]);
            }
            if (kind != AP_K_SUBTITLE || range || (e->nt != 1 && !named) ||
                nsec + 1 > AP_PAY_UNITS_MAX) {
                bad_payload(e, AP_R_COMPOUND);
                goto done;
            }
        }
        e->top = cik_calloc(a, (size_t)nsec + 2, sizeof *e->top);
        if (!e->top) {
            s = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
            goto done;
        }
        s = add_unit(a, e, t, ls, p0, nsec ? bd->at[0] : n, kind, lab, 0);
        for (uint32_t j = 0; j < nsec && s == CIK_OK && !e->label_bad; j++)
            s = add_unit(a, e, t, ls, bd->at[j], j + 1 < nsec ? bd->at[j + 1] : n, AP_K_SECTION,
                         bd->label[j], j + 1);
        if (s == CIK_OK && !e->label_bad) {
            e->ntop = 1 + nsec;
            e->nsec = nsec;
            e->top[e->ntop] = e->npay;
        }
        goto done;
    }
    /* the expected labels: the targets' (a list), or a range's end */
    const char *expect[AP_PAY_UNITS_MAX];
    size_t k = 0;
    for (uint32_t j = 0; j < e->nt && k < AP_PAY_UNITS_MAX; j++)
        expect[k++] = e->t[j].from.n ? e->t[j].from.s[e->t[j].from.n - 1].label : "";
    const ap_addr *to = &e->t[0].to;
    s = cik_ap_payload_bounds_lines(a, kind, t, n, ls, range ? AP_PB_RANGE : AP_PB_LIST, expect, k,
                                    to->n ? to->s[to->n - 1].label : "", 0, bd);
    if (s != CIK_OK)
        goto done;
    if (bd->status != AP_PB_OK) {
        bad_payload(e, pb_code(bd->status));
        goto done;
    }
    e->top = cik_calloc(a, bd->n + 1, sizeof *e->top);
    if (!e->top) {
        s = cik_fail(CIK_ERROR_OUT_OF_MEMORY, "apply: out of memory");
        goto done;
    }
    for (size_t j = 0; j < bd->n && s == CIK_OK && !e->label_bad; j++)
        s = add_unit(a, e, t, ls, bd->at[j], j + 1 < bd->n ? bd->at[j + 1] : n, kind, bd->label[j],
                     (uint32_t)j);
    if (s == CIK_OK && !e->label_bad) {
        e->ntop = (uint32_t)bd->n;
        e->top[e->ntop] = e->npay;
    }
done:
    cik_free(a, bd);
    return s;
}

ap_lines_choice cik_ap_lines_combine(bool have_lines, bool flat_ok, bool lines_ok, bool same) {
    if (!have_lines)
        return AP_LC_FLAT;
    if (flat_ok && lines_ok)
        return same ? AP_LC_FLAT : AP_LC_REFUSE;
    if (flat_ok)
        return AP_LC_REFUSE; /* the layout contradicts the flat reading */
    return lines_ok ? AP_LC_LINES : AP_LC_FLAT;
}

ap_cfg_status cik_ap_config_check(bool line_evidence, bool date_context) {
    return line_evidence && !date_context ? AP_CFG_LINES_WITHOUT_DATE : AP_CFG_OK;
}

cik_status cik_ap_config_of(const cik_alloc *a, const ap_event *ev, size_t n, ap_config *out) {
    if (!a || (!ev && n) || !out || out->struct_size < sizeof *out)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: configuration: bad arguments");
    bool date = false, lines = false;
    for (size_t i = 0; i < n; i++)
        lines |= ev[i].lines != NULL;
    cik_status s = cik_ap_date_context_effective(a, &date);
    if (s != CIK_OK)
        return s;
    out->date_context = date;
    out->line_evidence = lines;
    out->status = (uint8_t)cik_ap_config_check(lines, date);
    return CIK_OK;
}

/* Frees an event's payload split (its units and tops), leaving the event unsplit. */
static void pay_free(const cik_alloc *a, ap_event *e) {
    for (uint32_t k = 0; k < e->npay; k++) {
        buf_free(a, &e->pay[k].text);
        buf_free(a, &e->pay[k].close);
        buf_free(a, &e->pay[k].title);
    }
    cik_free(a, e->pay);
    cik_free(a, e->top);
    e->pay = NULL;
    e->top = NULL;
    e->npay = e->ntop = e->nsec = 0;
}

/* Two splits of one payload read the same units: tops, addresses, kinds, labels, texts, titles
 * and ownership. */
static bool same_split(const ap_event *x, const ap_event *y) {
    if (x->ntop != y->ntop || x->nsec != y->nsec || x->npay != y->npay)
        return false;
    for (uint32_t j = 0; j <= x->ntop; j++)
        if (x->top[j] != y->top[j])
            return false;
    for (uint32_t k = 0; k < x->npay; k++) {
        const ap_part *p = &x->pay[k], *q = &y->pay[k];
        if (!cik_ap_addr_eq(&p->rel, &q->rel) || p->kind != q->kind ||
            strcmp(p->label, q->label) != 0 || !buf_eq(&p->text, &q->text) ||
            !buf_eq(&p->close, &q->close) || p->has_title != q->has_title ||
            !buf_eq(&p->title, &q->title) || p->own != q->own || p->own_n != q->own_n)
            return false;
    }
    return true;
}

/* The payload read flat and, when the event carries its gazette line starts, read with them;
 * the two combined by cik_ap_lines_combine (A3 Phase 2.3). */
static cik_status read_payload(const cik_alloc *a, ap_event *e, uint8_t kind) {
    cik_status s = split_payload(a, e, kind, NULL);
    e->lines_choice = AP_LC_FLAT;
    if (s != CIK_OK || !e->lines)
        return s;
    ap_event y;
    memset(&y, 0, sizeof y);
    y.t = e->t;
    y.nt = e->nt;
    y.new_ = e->new_;
    s = split_payload(a, &y, kind, e->lines);
    if (s != CIK_OK) {
        pay_free(a, &y);
        return s;
    }
    bool fok = !e->label_bad, lok = !y.label_bad;
    ap_lines_choice c = cik_ap_lines_combine(true, fok, lok, fok && lok && same_split(e, &y));
    e->lines_choice = (uint8_t)c;
    if (c == AP_LC_LINES) {
        pay_free(a, e);
        e->pay = y.pay;
        e->top = y.top;
        e->npay = y.npay;
        e->ntop = y.ntop;
        e->nsec = y.nsec;
        e->label_bad = false;
        e->bad_code = 0;
        return CIK_OK;
    }
    pay_free(a, &y);
    if (c == AP_LC_REFUSE) {
        pay_free(a, e);
        bad_payload(e, AP_R_BOUNDARY);
    }
    return CIK_OK;
}

/* ---- the instruction inventory (A3 Phase 2.2) -------------------------------------------- */

bool cik_ap_op_destructive(uint8_t op) {
    return op == AP_OP_REPEAL || op == AP_OP_ANNUL || op == AP_OP_REPEAL_TEXT ||
           op == AP_OP_ANNUL_TEXT;
}

uint8_t cik_ap_inv_gate(uint8_t cls, uint8_t ev, uint8_t op) {
    bool all = (ev & AP_EV_ALL) == AP_EV_ALL;
    switch (cls) {
    case AP_INV_NONE:
        return AP_GATE_APPLY;
    case AP_INV_TRANSIT:
    case AP_INV_REF:
        return AP_GATE_INERT;
    case AP_INV_AMEND:
    case AP_INV_COMMENCE:
        return all && !cik_ap_op_destructive(op) ? AP_GATE_APPLY : AP_GATE_HOLD;
    case AP_INV_REPEAL:
        return all && cik_ap_op_destructive(op) ? AP_GATE_APPLY : AP_GATE_HOLD;
    default:
        return AP_GATE_HOLD;
    }
}

void cik_ap_inv_apply(ap_event *e) {
    uint8_t g = cik_ap_inv_gate(e->inv, e->inv_ev, e->op);
    e->inert = g == AP_GATE_INERT;
    if (g == AP_GATE_HOLD) {
        /* held: operation-level doubt. A held COMMENCE loses force_only too (the model's
         * prepI clears co): its doubt is no longer the date only, since the inventory did not
         * establish its operation, target or payload (A3 Phase 2.2 integration) */
        e->certain = false;
        e->content_only = false;
        e->force_only = false;
        if (!(e->inv_ev & AP_EV_TIME))
            e->eff = 0;
    }
}

/* An INSERT or REENACT at date d reaches the address a: the top-level unit it lies in (every
 * top-level unit when a is the act) can exist from d (the model's `creates`). */
static void made_at(ap_state *st, const ap_addr *a, uint32_t d) {
    for (size_t i = 0; i < st->n; i++) {
        ap_node *u = &st->node[i];
        if (u->addr.n == 1 && (a->n == 0 || cik_ap_prefix(&u->addr, a)) && d < u->made)
            u->made = d;
    }
}

cik_status cik_ap_prepare(ap_state *st, ap_event *ev, size_t n) {
    if (!st || !st->a || (!ev && n))
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: prepare: bad arguments");
    if (n > AP_EVENTS_MAX)
        return cik_fail(CIK_ERROR_LIMIT, "apply: more than %u events", AP_EVENTS_MAX);
    /* the configuration first: line evidence requires the date context (docs/a3/mt-p23-cfg.md) */
    ap_config cfg = {sizeof cfg, false, false, AP_CFG_OK};
    cik_status s = cik_ap_config_of(st->a, ev, n, &cfg);
    if (s != CIK_OK)
        return s;
    cfg.line_evidence |= st->cfg.line_evidence;
    cfg.status = (uint8_t)cik_ap_config_check(cfg.line_evidence, cfg.date_context);
    st->cfg = cfg;
    if (cfg.status != AP_CFG_OK)
        return cik_fail(CIK_ERROR_INVALID_ARGUMENT,
                        "apply: configuration refused (lines-without-date): line evidence requires "
                        "the date context, which this build's splitter does not apply");
    if (st->nbase == 0) {
        st->nbase = st->n; /* the base's units, before any the events add */
        cache_containers(st);
    }
    ap_addr root;
    memset(&root, 0, sizeof root);
    s = ensure(st, &root);
    for (size_t i = 0; i < n && s == CIK_OK; i++) {
        ap_event *e = &ev[i];
        if (e->id != i || e->nt == 0)
            return cik_fail(CIK_ERROR_INVALID_ARGUMENT, "apply: event %zu: bad id or no target", i);
        cik_ap_inv_apply(e);
        /* a commencement's exceptions are units of sections or below: an exception of a
         * container would read its members (the model nests them), which the flat exception
         * list does not, so it is refused rather than guessed (A3 Phase 2.2 integration) */
        for (uint32_t k = 0; k < e->nexcept; k++)
            if (e->except[k].n == 1 && is_container(e->except[k].s[0].kind))
                return cik_fail(CIK_ERROR_INVALID_ARGUMENT,
                                "apply: event %zu: a commencement exception names a container", i);
        for (uint32_t k = 0; k < e->nt && s == CIK_OK; k++) {
            s = ensure(st, &e->t[k].from);
            if (s == CIK_OK && e->t[k].range)
                s = ensure(st, &e->t[k].to);
        }
        if (s == CIK_OK && e->has_anchor)
            s = ensure(st, &e->anchor);
        if (s != CIK_OK || (e->op != AP_OP_REENACT && e->op != AP_OP_INSERT))
            continue;
        /* an inert event (the inventory's gate, above) is never scheduled, so it creates
         * nothing: no unit may exist by it (the model's mayExist reads the gated events) */
        for (uint32_t k = 0; k < e->nt && !e->inert; k++) {
            made_at(st, &e->t[k].from, ev_date(e));
            if (e->t[k].range)
                made_at(st, &e->t[k].to, ev_date(e));
        }
        const ap_addr *t0 = &e->t[0].from;
        uint8_t kind = t0->n ? t0->s[t0->n - 1].kind : AP_K_ROOT;
        if (!e->top) /* a caller may give the payload's units itself */
            s = read_payload(st->a, e, kind);
        /* the payload's units, under their targets */
        for (uint32_t j = 0; j < e->ntop && s == CIK_OK && !e->label_bad; j++) {
            ap_addr base;
            if (j < e->nt && !e->t[0].range)
                base = e->t[j].from;
            else {
                base = parent_of(t0);
                if (base.n >= AP_DEPTH_MAX)
                    continue;
                /* a compound's sections are the act's: the subtitle's parent is the act */
                base.s[base.n].kind = e->nsec && j > 0 ? AP_K_SECTION : kind;
                memcpy(base.s[base.n].label, e->pay[e->top[j]].label, AP_LABEL_MAX);
                base.n++;
            }
            for (uint32_t q = e->top[j]; q < e->top[j + 1] && s == CIK_OK; q++) {
                ap_addr x = base;
                const ap_addr *r = &e->pay[q].rel;
                if (x.n + r->n > AP_DEPTH_MAX)
                    continue;
                for (uint8_t d = 0; d < r->n; d++)
                    x.s[x.n++] = r->s[d];
                s = ensure(st, &x);
                if (!e->inert)
                    made_at(st, &x, ev_date(e));
            }
        }
    }
    return s;
}

/* ---- rendering --------------------------------------------------------------------------- */

static bool child_of(const ap_node *p, const ap_node *c) {
    return c->addr.n == p->addr.n + 1 && cik_ap_prefix(&p->addr, &c->addr);
}

static size_t put(char *buf, size_t cap, size_t at, const ap_buf *b, char *last) {
    if (buf && b->n && at < cap)
        memcpy(buf + at, b->p, b->n <= cap - at ? b->n : cap - at);
    if (b->n)
        *last = b->p[b->n - 1];
    return at + b->n;
}

static int sib_cmp(const ap_node *x, const ap_node *y) {
    const ap_step *a = &x->addr.s[x->addr.n - 1], *b = &y->addr.s[y->addr.n - 1];
    if (a->kind != b->kind)
        return a->kind < b->kind ? -1 : 1;
    return cik_ap_label_cmp(a->label, b->label);
}

static size_t render_at(const ap_state *st, const ap_node *u, char *buf, size_t cap, size_t at,
                        int depth, char *last) {
    at = put(buf, cap, at, &u->text, last);
    if (depth < (int)AP_DEPTH_MAX) {
        /* children in label order */
        const ap_node *prev = NULL;
        for (;;) {
            const ap_node *next = NULL;
            for (size_t i = 0; i < st->n; i++) {
                const ap_node *c = &st->node[i];
                if (!child_of(u, c) || !live(c->life))
                    continue;
                if (prev && sib_cmp(c, prev) <= 0)
                    continue;
                if (next && sib_cmp(c, next) >= 0)
                    continue;
                next = c;
            }
            if (!next)
                break;
            /* units read from different payloads: one space where neither side has one */
            if (at > 0 && next->text.n && !is_ws(next->text.p[0]) && !is_ws(*last)) {
                static const ap_buf sp = {(char *)" ", 1};
                at = put(buf, cap, at, &sp, last);
            }
            at = render_at(st, next, buf, cap, at, depth + 1, last);
            prev = next;
        }
    }
    return put(buf, cap, at, &u->close, last);
}

size_t cik_ap_render(const ap_state *st, const ap_node *u, char *buf, size_t cap) {
    char last = ' ';
    return render_at(st, u, buf, cap, 0, 0, &last);
}

bool cik_ap_subtree_det(const ap_state *st, const ap_node *u) {
    if (!u->det)
        return false;
    for (size_t i = 0; i < st->n; i++)
        if (cik_ap_prefix(&u->addr, &st->node[i].addr) && !st->node[i].det)
            return false;
    return true;
}

static bool has_blk(const ap_node *u, const ap_blk *b) {
    for (uint32_t k = 0; k < u->nblk; k++)
        if (u->blk[k].kind == b->kind && u->blk[k].code == b->code && u->blk[k].ev == b->ev &&
            u->blk[k].n == b->n)
            return true;
    return false;
}

/* The model's chainIn: the chain of an owner blocker is intact and inside a. */
static bool chain_in(const ap_state *st, const ap_addr *a, uint8_t life, const ap_blk *b) {
    if (b->kind != AP_B_OWNER || b->ev >= st->n || !cik_ap_prefix(a, &st->node[b->ev].addr))
        return false;
    uint32_t carriers = 0;
    for (size_t i = 0; i < st->n; i++)
        if (has_blk(&st->node[i], b)) {
            if (st->node[i].life != life)
                return false;
            carriers++;
        }
    return carriers == b->n;
}

bool cik_ap_full_det(const ap_state *st, const ap_node *u) {
    for (size_t i = 0; i < st->n; i++) {
        const ap_node *v = &st->node[i];
        if (!cik_ap_prefix(&u->addr, &v->addr) || v->det)
            continue;
        if (!v->ex || v->nblk == 0)
            return false;
        for (uint32_t k = 0; k < v->nblk; k++)
            if (!chain_in(st, &u->addr, v->life, &v->blk[k]))
                return false;
    }
    return true;
}

/* ---- the typed status (the model's tstatus and kOf) -------------------------------------- */

bool cik_ap_blk_structural(const ap_blk *b) {
    return b->kind == AP_B_OWNER || (b->kind == AP_B_REFUSED && b->code == AP_R_LABEL);
}

bool cik_ap_time_open(const ap_state *st, const ap_node *u) {
    return sticky_covers(st, &u->addr) || force_covers(st, &u->addr);
}

bool cik_ap_force_open(const ap_state *st, const ap_node *u) {
    return force_covers(st, &u->addr);
}

void cik_ap_status(const ap_state *st, const ap_node *u, const ap_kitem *k, size_t nk,
                   uint32_t date, ap_status *out) {
    bool all_s = true, any_s = false;
    for (uint32_t q = 0; q < u->nblk; q++) {
        bool s = cik_ap_blk_structural(&u->blk[q]);
        all_s &= s;
        any_s |= s;
    }
    out->e = u->ex;
    out->c = u->det || (u->ex && u->nblk > 0 && all_s);
    out->s = !any_s;
    out->t = !sticky_covers(st, &u->addr) && !force_covers(st, &u->addr);
    out->k = 0;
    for (size_t q = 0; q < nk; q++)
        if (k[q].from <= date)
            out->k++;
}
