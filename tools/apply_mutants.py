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
    ("payload labels unmatched", "src/apply/apply.c",
     "            else if (ns < e->nt)\n                expected = !strcmp(l2, last_label(&e->t[ns].from));",
     "            else if (ns < e->nt)\n                expected = true;"),
    ("context ignored", "src/apply/apply.c",
     "            if (cx == 0) {", "            if (0) {"),
    ("context checked when uncertain", "src/apply/apply.c",
     "    if (!cik_ap_subtree_det(st, p))\n        return -1;", ""),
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
]


def build_and_run(cc, tree):
    exe = tree / "t"
    srcs = [str(tree / s) for s in LIB] + [str(tree / "test" / "test_apply.c")]
    r = subprocess.run([cc, "-std=c11", "-O1", "-I", str(tree / "include"), '-DCIK_VERSION_STRING="0"',
                        *srcs, "-o", str(exe)], capture_output=True, text=True)
    if r.returncode:
        return "build failed: " + r.stderr[:400]
    return subprocess.run([str(exe)], capture_output=True, text=True).returncode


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
