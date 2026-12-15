/*
 * Commencement resolution (A2c, C1): the reference semantics of
 * formal/commence/Commence.lean, transcribed function for function. The
 * correspondence is checked by tables the formal area's driver exports from
 * this file (formal/commence), and by differential tests.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "verify.h"

#include <string.h>

/* stepIn: same level and kind, lo <= label <= hi (hi "" for a single label) */
static bool step_in(const vf_step *s, const vf_step *u) {
    if (s->level != u->level || s->kind != u->kind)
        return false;
    const char *hi = s->hi[0] ? s->hi : s->lo;
    int a = cik_label_cmp(s->kind, s->lo, u->lo), b = cik_label_cmp(s->kind, u->lo, hi);
    return (a == -1 || a == 0) && (b == -1 || b == 0);
}

/* prefixCovers */
static bool prefix_covers(const vf_step *p, size_t np, const vf_path *u) {
    if (np > u->n)
        return false;
    for (size_t k = 0; k < np; k++)
        if (!step_in(&p[k], &u->s[k]))
            return false;
    return true;
}

/* covers */
static bool covers(const vf_sel *s, const vf_loc *x) {
    switch (s->type) {
    case VS_WHOLE:
        return true;
    case VS_UNITS:
        return s->n > 0 && prefix_covers(s->s, s->n, &x->units);
    case VS_CONTAINER:
        for (size_t k = 0; k < x->ncont && k < VF_CONTAINERS_MAX; k++) {
            vf_step u = x->cont[k];
            u.level = s->s[0].level;
            if (step_in(&s->s[0], &u))
                return true;
        }
        return false;
    default:
        return false;
    }
}

/* exactly: one label, the unit's own */
static bool exactly(const vf_step *s, const vf_step *u) {
    return s->level == u->level && s->kind == u->kind &&
           cik_label_cmp(s->kind, s->lo, u->lo) == 0 &&
           (s->hi[0] == '\0' || cik_label_cmp(s->kind, s->hi, u->lo) == 0);
}

/* inside: the carrier's path is a proper prefix of the selector's, exactly */
static bool inside(const vf_sel *s, const vf_loc *x) {
    if (s->type != VS_UNITS || x->units.n == 0 || s->n <= x->units.n)
        return false;
    for (size_t k = 0; k < x->units.n; k++)
        if (!exactly(&s->s[k], &x->units.s[k]))
            return false;
    return true;
}

static unsigned spec(const vf_sel *s) {
    return s->type == VS_WHOLE ? 0u : s->type == VS_CONTAINER ? 1u : 2u + s->n;
}

/* coverSpec: the best covering selector's specificity; false when none covers */
static bool cover_spec(const vf_clause *c, const vf_loc *x, unsigned *out) {
    bool any = false;
    unsigned best = 0;
    for (size_t k = 0; k < c->nsel && k < VF_SELS_MAX; k++)
        if (covers(&c->sel[k], x)) {
            unsigned sp = spec(&c->sel[k]);
            best = any ? (sp > best ? sp : best) : sp;
            any = true;
        }
    *out = best;
    return any;
}

static bool excepted(const vf_clause *cs, size_t n, const vf_clause *c, const vf_loc *x) {
    for (size_t k = 0; k < c->nexs && k < VF_EXCEPTS_MAX; k++)
        if (covers(&c->exs[k], x))
            return true;
    unsigned sp;
    for (size_t k = 0; k < c->nexc && k < VF_EXCEPTS_MAX; k++)
        if (c->exc[k] < n && cover_spec(&cs[c->exc[k]], x, &sp))
            return true;
    return false;
}

static bool same_time(const vf_time *a, const vf_time *b) {
    if (a->kind != b->kind)
        return false;
    return a->kind != VT_DATE || (memcmp(a->date, b->date, 10) == 0 && a->hour == b->hour);
}

#define VF_CLAUSES_MAX 256u

vf_resolved cik_vf_resolve(const vf_clause *cs, size_t n, const vf_loc *x) {
    vf_resolved r;
    memset(&r, 0, sizeof r);
    if (n > VF_CLAUSES_MAX) {
        r.status = VR_UNREAD;
        return r;
    }
    for (size_t i = 0; i < n; i++)
        for (size_t k = 0; k < cs[i].nsel && k < VF_SELS_MAX; k++)
            if (inside(&cs[i].sel[k], x)) {
                r.status = VR_SPLIT;
                return r;
            }
    size_t cand[VF_CLAUSES_MAX], nc = 0;
    unsigned sp[VF_CLAUSES_MAX];
    for (size_t i = 0; i < n; i++) {
        unsigned s;
        if (cover_spec(&cs[i], x, &s) && !excepted(cs, n, &cs[i], x)) {
            cand[nc] = i;
            sp[nc++] = s;
        }
    }
    if (nc == 0) {
        r.status = VR_NONE_COVERS;
        return r;
    }
    for (size_t k = 0; k < nc; k++)
        if (cs[cand[k]].except_unread) {
            r.status = VR_EXCEPTION_UNREAD;
            return r;
        }
    unsigned m = 0;
    for (size_t k = 0; k < nc; k++)
        if (sp[k] > m)
            m = sp[k];
    size_t first = SIZE_MAX;
    for (size_t k = 0; k < nc; k++)
        if (sp[k] == m) {
            if (first == SIZE_MAX)
                first = cand[k];
            else if (!same_time(&cs[cand[k]].time, &cs[first].time)) {
                r.status = VR_AMBIGUOUS;
                return r;
            }
        }
    if (cs[first].partial) {
        r.status = VR_PARTIAL;
        return r;
    }
    switch (cs[first].time.kind) {
    case VT_DATE:
        r.status = VR_TIME;
        r.clause = first;
        r.time = cs[first].time;
        return r;
    case VT_EVENT:
        r.status = VR_EVENT;
        return r;
    default:
        r.status = VR_UNREAD;
        return r;
    }
}
