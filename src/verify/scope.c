/*
 * Scope: does a designation name a target, and exactly (A2c, the
 * no-broadening invariant)? Pure, so that formal/scope can include it alone.
 * The reference semantics is formal/scope/ScopeDefs.lean.
 *
 * An accepted operation must never act on a broader unit than the source
 * designates. A path of the verifier's own chain names a target when the
 * target is the unit it designates, or one unit of a range it designates,
 * level by level; a path that designates deeper than the target never names
 * it. A path whose designation goes on in a form the grammar does not hold
 * (a sentence, "48a. pontja", a named part of an annex) is inexact: it names
 * nothing confirmable. A target is confirmed only by an exact path.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#include "verify.h"

#include <string.h>

bool cik_vf_levels(const cik_addr *a, vf_levels *lv) {
    memset(lv, 0, sizeof *lv);
    size_t u = cik_addr_first_unit(a);
    if (u == a->n) { /* a container alone: its last container at level 0 */
        if (a->n == 0)
            return false;
        lv->has[0] = true;
        lv->kind[0] = a->e[a->n - 1].kind;
        lv->label[0] = a->e[a->n - 1].label;
        return true;
    }
    unsigned points = 0;
    for (size_t j = u; j < a->n; j++) {
        uint8_t k = a->e[j].kind;
        unsigned l = k == CA_PARAGRAPH ? 1 : k == CA_POINT ? 2 + points++ : 0;
        if (l > 3)
            return false;
        if (k == CA_POINT && j == u) /* a resolution's point: level 2 under nothing */
            l = 2;
        lv->has[l] = true;
        lv->kind[l] = k;
        lv->label[l] = a->e[j].label;
    }
    return true;
}

bool cik_vf_step_has(const vf_step *s, uint8_t kind, const char *label) {
    if (s->kind != kind)
        return false;
    if (s->hi[0] == '\0')
        return cik_label_cmp(kind, s->lo, label) == 0;
    int a = cik_label_cmp(kind, s->lo, label), b = cik_label_cmp(kind, label, s->hi);
    return (a == -1 || a == 0) && (b == -1 || b == 0);
}

/* Does path p name exactly the unit at lv (one unit, or a unit inside a named range)?
 * Levels the path lacks above its first are the context's. */
bool cik_vf_names(const vf_path *p, const vf_levels *lv) {
    if (p->title || p->n == 0)
        return false;
    unsigned minl = p->s[0].level;
    const vf_step *at_l[4] = {0};
    for (unsigned k = 0; k < p->n; k++)
        if (p->s[k].level < 4)
            at_l[p->s[k].level] = &p->s[k];
    for (unsigned l = 0; l < 4; l++) {
        if (at_l[l] && !lv->has[l])
            return false; /* the path designates deeper than the target: broadening */
        if (!at_l[l] && lv->has[l]) {
            if (l < minl)
                continue;
            return false;
        }
        if (at_l[l] && !cik_vf_step_has(at_l[l], lv->kind[l], lv->label[l]))
            return false;
    }
    return true;
}

uint8_t cik_vf_scope(const vf_path *p, size_t n, const bool *exact, const vf_levels *lv) {
    bool inexact_names = false;
    for (size_t k = 0; k < n; k++)
        if (cik_vf_names(&p[k], lv)) {
            if (exact[k])
                return VF_CONFIRMED;
            inexact_names = true;
        }
    return inexact_names ? VF_UNREAD : VF_CONTRADICTED;
}
