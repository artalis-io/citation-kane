#!/usr/bin/env python3
"""Mutation tests of the reconstruction engine's structural splitter and engine rules: each
one-line mutant of src/apply/split.c or src/apply/apply.c that disables a rule must make
test/test_apply.c fail (A3 Phase 2; the engine's model-checked rules also have the C mutants of
formal/lifecycle/checks.json).

Usage: apply_mutants.py [--cc cc]

The library pieces are compiled from a temporary copy of src/ and include/ with the mutant
applied; the unmutated copy must pass first. Python standard library only.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ["src/core/foundation.c", "src/apply/split.c", "src/apply/apply.c"]

MUTANTS = [  # (name, file, text, replacement)
    ("references split", "src/apply/split.c",
     "    return !reference_after(x->t, x->n, *te, kind, numbered);", "    return true;"),
    ("labels after a label continue a reference", "src/apply/split.c",
     "        if (joined && ((kind == AP_K_PARAGRAPH", "        if (((kind == AP_K_PARAGRAPH"),
    ("quotes split", "src/apply/split.c",
     "    if (x->quoted[p])\n        return false;\n    if (p == first)", "    if (p == first)"),
    ("labels anywhere in a line", "src/apply/split.c",
     "        return q == 0 || x->t[q - 1] == '\\n';", "        return true;"),
    ("out of sequence accepted", "src/apply/split.c",
     "            if (m > 0) {\n                refuse(x, AP_SPLIT_AMBIGUOUS", "            if (0) {\n                refuse(x, AP_SPLIT_AMBIGUOUS"),
    ("any letter follows", "src/apply/split.c",
     "    return la == 1 && lb == 1 && b[0] == a[0] + 1 && is_lower(b[0]);", "    return true;"),
    ("no digraphs", "src/apply/split.c",
     "        if (!strcmp(a, hu_next[k][0]))", "        if (0)"),
    ("subpoints as points", "src/apply/split.c",
     "        } else if (m > 0 && !is_digit(lab[0]) && strlen(lab) > strlen(prev) &&",
     "        } else if (0 && m > 0 && !is_digit(lab[0]) && strlen(lab) > strlen(prev) &&"),
    ("subtitle continuing a point list", "src/apply/split.c",
     "                            if (successor(prevn, lab, 0))", "                            if (0)"),
    ("gaps accounted", "src/apply/split.c",
     "        if (v[i].b != at || v[i].e > n) {", "        if (v[i].e > n) {"),
    ("inflected section", "src/apply/split.c",
     "    if (q < n && !is_ws(t[q]))\n        return false; /* \"5. §-a\" */", ""),
    ("no footnote markers", "src/apply/split.c",
     "        if (x->t[q] == '*' && (q + 1 >= e", "        if (0 && (q + 1 >= e"),
    ("no signature", "src/apply/split.c",
     "            if (!memcmp(t + q, \"s. k.\", 5) && !x->quoted[q]) {", "            if (0) {"),
    ("range endpoints unchecked", "src/apply/apply.c",
     "            if (!cik_ap_addr_eq(&pf, &pt) || t->from.n != t->to.n)\n                return AP_R_ABSENT;", ""),
    ("payload labels unmatched", "src/apply/split.c",
     "            next = out->n < k && !strcmp(lab, expect[out->n]);", "            next = out->n < k;"),
    # payload boundaries (cik_ap_payload_bounds): labels vs references
    ("payload references read as unit starts", "src/apply/split.c",
     "        if (ref && !unit_end_before(t, p))\n            continue; /* a reference */", ""),
    ("payload ambiguity accepted", "src/apply/split.c",
     "        if (ref) {\n            pb_refuse(out, AP_PB_AMBIGUOUS", "        if (0) {\n            pb_refuse(out, AP_PB_AMBIGUOUS"),
    ("payload label at two places accepted", "src/apply/split.c",
     "            if (!strcmp(out->label[j], lab)) {\n                pb_refuse(out, AP_PB_AMBIGUOUS",
     "            if (0) {\n                pb_refuse(out, AP_PB_AMBIGUOUS"),
    ("payload range sequence unchecked", "src/apply/split.c",
     "            next = successor_gap(prev, lab, keep, lines) && cik_ap_label_cmp(lab, range_to) <= 0;",
     "            next = cik_ap_label_cmp(lab, range_to) <= 0;"),
    ("payload unexpected label skipped", "src/apply/split.c",
     "        pb_refuse(out, AP_PB_LABEL, p, \"a unit start whose label is not the next expected\");\n        goto done;",
     "        continue;"),
    ("word before not a reference", "src/apply/split.c",
     "        bool ref = reference_before(t, p, kind) || reference_after(t, n, te, kind, numbered) ||",
     "        bool ref = reference_after(t, n, te, kind, numbered) ||"),
    ("lower-case words after not a reference", "src/apply/split.c",
     "        if (!moved)\n            return lower_at(t, n, q);", "        if (!moved)\n            return false;"),
    ("abbreviation ends a sentence", "src/apply/split.c",
     "    return !(upper_at(t, e, b) && e - b <= 12);", "    return true;"),
    ("payload units at any position", "src/apply/split.c",
     "        if (quoted[p] || !pb_position(t, lines, ls, p) ||", "        if (quoted[p] ||"),
    # subtitle compounds
    ("subtitle split removed", "src/apply/apply.c",
     "        uint32_t nsec = (uint32_t)bd->n;", "        uint32_t nsec = 0;"),
    # A3 Phase 2.3: the membership-changing replacement (formal/lifecycle `nested_replace_*`)
    ("omitted heads not ended", "src/apply/apply.c",
     "                u->life = end_life(u->life); /* a member the replacement omits */", "                ;"),
    ("omitted heads kept as members", "src/apply/apply.c",
     "    if (cnt == e->nsec)\n        return PRE_OK;", "    if (cnt >= e->nsec)\n        return PRE_OK;"),
    ("omitted head membership unchecked", "src/apply/apply.c",
     "        if (member_ix(st, ci, i) != 1)\n            return AP_R_MEMBERSHIP;", ""),
    # A3 Phase 2.3: payload line evidence and the label-sequence gap (formal/structure)
    ("gap without line evidence", "src/apply/split.c",
     "            take = successor_gap(prev, lab, keep, x->lines);", "            take = successor_gap(prev, lab, keep, true);"),
    ("gap for any letter", "src/apply/split.c",
     "           ((a[0] == 'p' && b[0] == 'r') || (a[0] == 'v' && b[0] == 'x'));",
     "           b[0] == a[0] + 2;"),
    ("given line starts ignored", "src/apply/split.c",
     "    if (x->ls)\n        return x->ls[p] != 0;\n", ""),
    ("ownership reads given line starts", "src/apply/split.c",
     "    x.own_lines = memchr(x.t, '\\n', n) != NULL;", "    x.own_lines = memchr(x.t, '\\n', n) != NULL || ls != NULL;"),
    ("month context dropped", "src/apply/split.c",
     "    if (!t || !word_before(t, p, &b, &e) || !month_word(t, b, e))\n        return AP_DATE_NONE;",
     "    if (!t || !word_before(t, p, &b, &e))\n        return AP_DATE_NONE;"),
    ("date at a line start not abstaining", "src/apply/split.c",
     "    return line_start ? AP_DATE_AMBIGUOUS : AP_DATE_DAY;", "    return AP_DATE_DAY;"),
    ("readings that disagree accepted", "src/apply/apply.c",
     "        return same ? AP_LC_FLAT : AP_LC_REFUSE;", "        return AP_LC_FLAT;"),
    ("layout contradicting the flat reading ignored", "src/apply/apply.c",
     "        return AP_LC_REFUSE; /* the layout contradicts the flat reading */", "        return AP_LC_FLAT;"),
    ("payload sections outside the heads", "src/apply/apply.c",
     "        if (!v || !live(v->life) || !label_in(l, lo, hi))\n            return AP_R_COMPOUND;", ""),
    ("new subtitle's sections unnamed", "src/apply/apply.c",
     "    if (e->op != AP_OP_REENACT)\n        return AP_R_COMPOUND; /* a new subtitle", "    if (0)\n        return AP_R_COMPOUND; /* a new subtitle"),
    ("compound of another container", "src/apply/apply.c",
     "            if (kind != AP_K_SUBTITLE || range ||", "            if (range ||"),
    ("heads read from list order", "src/apply/apply.c",
     "    return st->node[i].doc;", "    (void)st;\n    return i;"),
    ("compound sections not covered", "src/apply/apply.c",
     "    return compound_covers(e, a);\n}", "    return false;\n}"),
    # since A3 Phase 2.2 a held event on a subtitle also covers its established members through
    # the container marking, so the heads and that marking are removed together
    ("heads not covered", "src/apply/apply.c",
     "    return ev_covers(e, a) || heads_cover(st, e, a) || cont_covers(st, e, a);",
     "    return ev_covers(e, a) || (container_end(st, e) != SIZE_MAX && cont_covers(st, e, a));"),
    ("context ignored", "src/apply/apply.c",
     "            if (cx == 0) {", "            if (0) {"),
    ("context checked when uncertain", "src/apply/apply.c",
     "    if (!cik_ap_full_det(st, p))\n        return -1;", ""),
    ("closing scope as opening", "src/apply/apply.c",
     "    case AP_SCOPE_CLOSING:\n        *buf = &u->close;", "    case AP_SCOPE_CLOSING:\n        *buf = &u->text;"),
    # A3 Phase 2.1: destructive scope (docs/validation/a3-p21-scope-2026-12-18.md)
    ("scope check removed", "src/apply/apply.c",
     "    if (!cik_ap_scope_typed(e))\n        return AP_R_SCOPE;\n", ""),
    ("end type with words accepted", "src/apply/apply.c",
     "        if (e->old.n != 0) /* a unit-level end never carries words */\n            return false;\n", ""),
    ("text type without words accepted", "src/apply/apply.c",
     "        return e->old.n != 0; /* the words it acts on */", "        return true;"),
    ("annul text executed as annul unit", "src/apply/apply.c",
     "        switch (cik_ap_op_class(e->op)) {\n        case AP_CL_STRUCTURE: {",
     "        switch (e->op == AP_OP_ANNUL_TEXT ? AP_CL_END : cik_ap_op_class(e->op)) {\n        case AP_CL_STRUCTURE: {"),
    ("annul text old words ignored", "src/apply/apply.c",
     "    case AP_OP_REPEAL_TEXT:\n    case AP_OP_ANNUL_TEXT:\n        return occ_ok", "    case AP_OP_REPEAL_TEXT:\n        return occ_ok"),
    ("text types conflated in provenance", "src/apply/apply.c",
     "(ap_chg){e->id, d, e->op,",
     "(ap_chg){e->id, d, cik_ap_op_class(e->op) == AP_CL_TEXT ? (uint8_t)AP_OP_REPEAL_TEXT : e->op,"),
    ("annul text class as end", "src/apply/apply.c",
     '[AP_OP_ANNUL_TEXT] = {"ANNUL_TEXT", "AnnulText", AP_CL_TEXT}',
     '[AP_OP_ANNUL_TEXT] = {"ANNUL_TEXT", "AnnulText", AP_CL_END}'),
    ("sentences unsplit", "src/apply/apply.c",
     "        if (k == nth) {\n            *sb = start;", "        if (0) {\n            *sb = start;"),
    # ownership of a list's closing words (notes of 2026-12-18); the engine's rules also have
    # the C mutants of formal/lifecycle/checks.json (the own tables)
    ("closing words after an upper-case line", "src/apply/split.c",
     "            block = !label && lower_at(x->t, x->n, wb) &&", "            block = !label &&"),
    ("closing words after a long line", "src/apply/split.c",
     "code_points(x->t, wb, we) <= AP_BLOCK_WIDTH;", "code_points(x->t, wb, we) <= 1000u;"),
    ("closing words on a label-like line", "src/apply/split.c",
     "            block = !label && lower_at", "            block = lower_at"),
    ("closing words without opening words", "src/apply/split.c",
     "            if (opening_words(x, &s->p[path[k]]))\n                ti = k;",
     "            ti = k;"),
    ("one-line payloads by their first word", "src/apply/split.c",
     "    while (q < e && !is_ws(x->t[q]))\n        q++;\n    while (q < e && is_ws(x->t[q]))\n        q++;\n    return q < e ? q : e;",
     "    return e;"),
    ("payload ownership dropped", "src/apply/apply.c",
     "        pt->own = -1;\n        if (pc->own_top != UINT32_MAX && pc->own_n >= 2) {",
     "        pt->own = -1;\n        if (0) {"),
    ("disputed existence undetermined", "src/apply/apply.c",
     "    u->det = false;\n    u->ex = true;\n    u->wd = false;\n    if (!add_blk(st->a, u, (ap_blk){AP_B_OWNER",
     "    u->det = false;\n    u->ex = false;\n    u->wd = false;\n    if (!add_blk(st->a, u, (ap_blk){AP_B_OWNER"),
    ("a chain repealed in part", "src/apply/apply.c",
     "            if (st->node[i].life != life)\n                return false;", ""),
    ("owner blockers in the full text ignored", "src/apply/apply.c",
     "        for (uint32_t k = 0; k < v->nblk; k++)\n            if (!chain_in(st, &u->addr, v->life, &v->blk[k]))\n                return false;",
     ""),
    # integration (2026-12-18): a compound reads its sections' existence, as a re-enactment
    ("compound reads section values", "src/apply/apply.c",
     "        if (!v->ex)\n            return AP_R_UNCERTAIN_INPUT;\n        if (live(v->life))",
     "        if (!v->det)\n            return AP_R_UNCERTAIN_INPUT;\n        if (live(v->life))"),
    # container membership (design § 13)
    ("container end not propagated", "src/apply/apply.c",
     "            (cend == SIZE_MAX || member_at(st, cend, &u->addr, end_when(e)) != 1))",
     "            (1))"),
    ("membership from list order", "src/apply/apply.c",
     "    return st->node[i].doc;", "    return i;"),
    ("inserted section assigned without evidence", "src/apply/apply.c",
     "    return mp && mq ? 1 : !mp && !mq ? 0 : -1;", "    return mp || mq ? 1 : 0;"),
    ("possible members not covered", "src/apply/apply.c",
     "    return container_end(st, e) != SIZE_MAX ? m != 0 : m == 1;",
     "    return container_end(st, e) != SIZE_MAX ? m == 1 : m == 1;"),
    ("added heading ignored", "src/apply/apply.c",
     "        return added_heading_in(st, ci) ? -1 : 1;", "        return 1;"),
    ("membership refusal skipped", "src/apply/apply.c",
     "            if (member_hist(st, cend, i, end_when(e)) < 0) /* a possible member: never guessed */",
     "            if (0)"),

    # typed uncertainty (correction 7); the engine's typed rules also have the C mutants of
    # formal/lifecycle/checks.json (the typ tables)
    ("content-only without every verdict confirmed", "src/apply/apply.c",
     "    return d->record && d->verify_confirmed && !d->refusal && d->reasons != 0 &&",
     "    return d->record && !d->refusal && d->reasons != 0 &&"),
    ("content-only with any reason", "src/apply/apply.c",
     "           (d->reasons & ~AP_PAYLOAD_REASONS) == 0;", "           true;"),
    ("content-only despite a refusal", "src/apply/apply.c",
     "    return d->record && d->verify_confirmed && !d->refusal && d->reasons != 0 &&",
     "    return d->record && d->verify_confirmed && d->reasons != 0 &&"),
    ("content-only for a title change", "src/apply/apply.c",
     "    return cik_ap_op_class(e->op) == AP_CL_TEXT && e->scope != AP_SCOPE_TITLE;",
     "    return cik_ap_op_class(e->op) == AP_CL_TEXT;"),
    ("ownership ambiguity reaching a sibling", "src/apply/split.c",
     "            if (P == UINT32_MAX || P >= n || s->p[P].kind == AP_K_ROOT || last[P] != cur)",
     "            if (P == UINT32_MAX || P >= n || s->p[P].kind == AP_K_ROOT)"),
    ("context refusal raising existence", "src/apply/apply.c",
     "    if (code != AP_R_OCCURRENCE && code != AP_R_CONTEXT)", "    if (code != AP_R_OCCURRENCE)"),
    # per-section commencement (A3 Phase 2.2)
    ("commencement exception ignored", "src/apply/apply.c",
     "            if (u->life == AP_AWAITING && !in_list(e->except, e->nexcept, &u->addr))",
     "            if (u->life == AP_AWAITING)"),
    ("commencement exception holds the whole act", "src/apply/apply.c",
     "            if (u->life == AP_AWAITING && !in_list(e->except, e->nexcept, &u->addr))",
     "            if (u->life == AP_AWAITING && !e->nexcept)"),
    ("commencement date exclusive", "src/apply/apply.c",
     "        if (!ev[i].inert && ev_date(&ev[i]) <= date) {", "        if (!ev[i].inert && ev_date(&ev[i]) < date) {"),
    ("repealed before commencement still commences", "src/apply/apply.c",
     "            if (u->life == AP_AWAITING && !in_list(e->except, e->nexcept, &u->addr))",
     "            if ((u->life == AP_AWAITING || u->life == AP_NEVER) && !in_list(e->except, e->nexcept, &u->addr))"),
    ("never-commenced commencement refused", "src/apply/apply.c",
     "        if (life != AP_AWAITING && life != AP_NEVER)\n            return AP_R_STATE;",
     "        if (life != AP_AWAITING)\n            return AP_R_STATE;"),
    ("unresolved commencement drops wording", "src/apply/apply.c",
     "        u->ex = false;\n        for (size_t k = 0; k < nb; k++)\n            if (!add_blk(st->a, u, bs[k]))\n                return false;\n    }\n    for (size_t j = 0; j < ng; j++)",
     "        u->ex = false;\n        u->wd = false;\n        for (size_t k = 0; k < nb; k++)\n            if (!add_blk(st->a, u, bs[k]))\n                return false;\n    }\n    for (size_t j = 0; j < ng; j++)"),
    ("unresolved commencement ignores exceptions", "src/apply/apply.c",
     "            cov = cik_ap_commence_reaches(g[j], &u->addr);",
     "            cov = g[j]->nt && cik_ap_prefix(&g[j]->t[0].from, &u->addr);"),
    ("unresolved commencement not kept", "src/apply/apply.c",
     "            st->nfsticky++;", "            (void)f;"),
    ("unresolved commencement as operation-level", "src/apply/apply.c",
     "        if (fo)\n            return mark_force(st, g, ng, bs, nb, d);", ""),
    # the instruction inventory's gate (A3 Phase 2.2)
    ("reference treated as repeal", "src/apply/apply.c",
     "    case AP_INV_TRANSIT:\n    case AP_INV_REF:\n        return AP_GATE_INERT;",
     "    case AP_INV_TRANSIT:\n        return AP_GATE_INERT;\n    case AP_INV_REF:\n        return AP_GATE_APPLY;"),
    ("transitional treated as repeal", "src/apply/apply.c",
     "    case AP_INV_TRANSIT:\n    case AP_INV_REF:\n        return AP_GATE_INERT;",
     "    case AP_INV_TRANSIT:\n        return AP_GATE_APPLY;\n    case AP_INV_REF:\n        return AP_GATE_INERT;"),
    ("missing timing treated as immediate", "src/apply/apply.c",
     "        if (!(e->inv_ev & AP_EV_TIME))\n            e->eff = 0;", ""),
    ("destructive with three components", "src/apply/apply.c",
     "    bool all = (ev & AP_EV_ALL) == AP_EV_ALL;", "    bool all = (ev & AP_EV_ALL) != 0;"),
    ("amendment class admits a repeal", "src/apply/apply.c",
     "        return all && !cik_ap_op_destructive(op) ? AP_GATE_APPLY : AP_GATE_HOLD;",
     "        return all ? AP_GATE_APPLY : AP_GATE_HOLD;"),
    ("unclassified applied", "src/apply/apply.c",
     "    default:\n        return AP_GATE_HOLD;\n    }\n}", "    default:\n        return AP_GATE_APPLY;\n    }\n}"),
    ("inventory hold kept certain", "src/apply/apply.c",
     "        e->certain = false;\n        e->content_only = false;", "        e->content_only = false;"),
    ("inert event scheduled", "src/apply/apply.c",
     "        if (!ev[i].inert && ev_date(&ev[i]) <= date) {", "        if (ev_date(&ev[i]) <= date) {"),
    # commencement and the inventory (A3 Phase 2.2 integration)
    ("held commencement keeps its date-only doubt", "src/apply/apply.c",
     "        e->content_only = false;\n        e->force_only = false;", "        e->content_only = false;"),
    ("an inert insertion creates a possible member", "src/apply/apply.c",
     "        for (uint32_t k = 0; k < e->nt && !e->inert; k++) {", "        for (uint32_t k = 0; k < e->nt; k++) {"),
    ("a held commencement with a content-only claim keeps its lifecycle", "src/apply/apply.c",
     "    if (text_op(e))\n        return true;\n    if (e->op != AP_OP_REENACT",
     "    if (text_op(e) || e->op == AP_OP_COMMENCE)\n        return true;\n    if (e->op != AP_OP_REENACT"),
    ("a commencement exception naming a container accepted", "src/apply/apply.c",
     "            if (e->except[k].n == 1 && is_container(e->except[k].s[0].kind))",
     "            if (0 && e->except[k].n == 1 && is_container(e->except[k].s[0].kind))"),
    ("membership current, not historical (A3 Phase 2.2)", "src/apply/apply.c",
     "    return m < 0 && !may_exist_ix(st, xi, d) ? 0 : m;", "    return m;"),
    ("a held change of a container does not cover its members", "src/apply/apply.c",
     "    return container_end(st, e) != SIZE_MAX ? m != 0 : m == 1;",
     "    return container_end(st, e) != SIZE_MAX ? m != 0 : false;"),
    # configuration: line evidence requires the date context (A3 Phase 2.3, docs/a3/mt-p23-cfg.md;
    # the scratch-build boundary is tools/a3_engine_config.py --scratch-control)
    ("line evidence without the date context accepted", "src/apply/apply.c",
     "    return line_evidence && !date_context ? AP_CFG_LINES_WITHOUT_DATE : AP_CFG_OK;",
     "    return AP_CFG_OK;"),
    ("configuration not recorded by prepare", "src/apply/apply.c",
     "    st->cfg = cfg;\n", ""),
    # A3 Phase 2.3 (prov): a substitution's provenance by event id instead of canonical order
    ("substitution changes by event id", "src/apply/apply.c",
     "            uint32_t m = ord[q];\n            bool tc = false, ti = false;",
     "            uint32_t m = q;\n            bool tc = false, ti = false;"),
    ("substitution named by its smallest id", "src/apply/apply.c",
     "        *x = *mem[f0];", "        *x = *mem[m0];"),
]


def build_and_run(cc, tree):
    exe = tree / "t"
    srcs = [str(tree / s) for s in LIB] + [str(tree / "test" / "test_apply.c")]
    r = subprocess.run([cc, "-std=c11", "-O1", "-I", str(tree / "include"), '-DCIK_VERSION_STRING="0"',
                        *srcs, "-o", str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return "build failed: " + r.stderr[:400]
    return subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace").returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cc", default=os.environ.get("CC", "cc"))
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as d:
        tree = Path(d)
        for sub in ("src", "include", "test"):
            shutil.copytree(ROOT / sub, tree / sub)
        if build_and_run(a.cc, tree) != 0:
            sys.exit("apply_mutants: the unmutated engine fails its tests")
        survived = []
        for name, path, old, new in MUTANTS:
            target = tree / path
            orig = target.read_text(encoding="utf-8")
            if orig.count(old) != 1:
                sys.exit(f"apply_mutants: mutant '{name}': its text occurs {orig.count(old)} times")
            target.write_text(orig.replace(old, new), encoding="utf-8")
            res = build_and_run(a.cc, tree)
            target.write_text(orig, encoding="utf-8")
            if isinstance(res, str):
                sys.exit(f"apply_mutants: mutant '{name}': {res}")
            if res == 0:
                survived.append(name)
    if survived:
        sys.exit(f"apply_mutants: {len(survived)} of {len(MUTANTS)} mutants survived: {survived}")
    print(f"apply_mutants: {len(MUTANTS)}/{len(MUTANTS)} mutants rejected")


if __name__ == "__main__":
    main()
