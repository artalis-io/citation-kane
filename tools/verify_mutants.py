#!/usr/bin/env python3
"""Mutation tests of the independent verifier (src/verify, A2c): each one-line
mutant of src/verify/verify.c that disables a rule must make test/test_verify.c
fail.

Usage: verify_mutants.py [--cc cc]

The library is compiled from a temporary copy of src/ and include/ with the
mutant applied; the unmutated copy must pass first. Not mutants, being
second safeguards whose removal changes no verdict: the title flag in
path_names (a title-named unit has no label, so the label comparison refuses
it as well), and the "named unit without the target's level" test there (the
label comparison against an absent level refuses it). Python standard
library only.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ["src/core/foundation.c", "src/scan/abbrev.c", "src/scan/scan.c", "src/check/check.c",
       "src/segment/segment.c", "src/quote/quote.c", "src/accept/accept.c", "src/addr/addr.c",
       "src/verify/verify.c", "src/verify/commence.c", "src/amend/amend.c"]
F = "src/verify/verify.c"

MUTANTS = [
    ("no refinement (siblings merge)", "        if (!g->sep_before && g->level > p->level && p->n) {", "        if (0) {"),
    ("label evidence unchecked", "            if (cik_label_cmp(kind, got, want) != 0)\n                return VF_CONTRADICTED;", "            ;"),
    ("a range names anything", "    if (s->hi[0] == '\\0')\n        return cik_label_cmp(kind, s->lo, label) == 0;", "    if (s->hi[0] == '\\0')\n        return true;"),
    ("a target below the named unit", "            if (l < minl)\n                continue;\n            return false;", "            continue;"),
    ("labels unchecked", "        if (at_l[l] && !step_has(at_l[l], lv->kind[l], lv->label[l]))\n            return false;", "        ;"),
    ("non-canonical target read", "        if (!cik_addr_parse(tg->from, strlen(tg->from), &from))\n            return VF_CONTRADICTED; /* not a canonical address */", "        cik_addr_parse(tg->from, strlen(tg->from), &from);"),
    ("parent alone for an item", "                if (to_levels(&from, &lf) && path_names(&p, &lf))", "                if (to_levels(&from, &lf))"),
    ("unread as confirmed", "    return unread ? VF_UNREAD : VF_CONFIRMED;", "    return VF_CONFIRMED;"),
    ("carrier's own label unchecked", "    if (li == SIZE_MAX || c->lines[li].at != b)", "    if (li == SIZE_MAX)"),
    ("quotations ignored", "            depth++;\n            i = f;", "            i = f;"),
    ("no resync", "section_number(l.label) == last_section + 1 && last_section) {\n                depth = 0;", "section_number(l.label) == last_section + 1 && last_section) {\n                (void)0;"),
    ("lower case opens a unit", "    if (upper(c) || digit(c) || c == '[')\n        return true;", "    if (1)\n        return true;"),
    ("paragraph between unchecked", "            if (c->lines[k].kind == CA_PARAGRAPH && c->lines[k].at < b)\n                return VF_CONTRADICTED;", "            ;"),
    ("no distributive reading", "            b->nalt[p->level] = p->n - 1;", "            b->nalt[p->level] = 0;"),
    ("no item resync", "next_label(last_point, want) && strcmp(l.label, want) == 0 && ends_item(t, i)) {\n                depth = 0;", "next_label(last_point, want) && strcmp(l.label, want) == 0 && ends_item(t, i)) {\n                (void)0;"),
    ("item resync at any label", "next_label(last_point, want) && strcmp(l.label, want) == 0 && ends_item(t, i)) {", "next_label(last_point, want) && ends_item(t, i)) {"),
    ("reference continuation opens a point", "        if (tk.e < len && ws(t[tk.e]) && !continues_reference(t, len, tk.e)) {\n            l->kind = CA_POINT;", "        if (tk.e < len && ws(t[tk.e])) {\n            l->kind = CA_POINT;"),
    ("any annex mention is a heading", "        if (n2.type == K_N_ANNEX && annex_heading(t, len, n2.e)) {", "        if (n2.type == K_N_ANNEX) {"),
    ("no minus-sign range", "    if ((e = at(t, len, i, \"\\xE2\\x88\\x92\")))\n        return e;", "    ;"),
    ("a decision's carrier unread", "        return VF_CONFIRMED; /* the instrument itself (a court's decision): the key matched */", "        return VF_UNREAD;"),
    ("a section found past an annex", "            if (!own && l->kind == CA_ANNEX && want->kind == CA_SECTION)\n                break;", "            ;"),
    ("no paragraph resync", "strcmp(l.label, want) == 0 && ends_quote(t, i)) {\n                depth = 0;", "strcmp(l.label, want) == 0 && ends_quote(t, i)) {\n                (void)0;"),
    ("no quote-closed item", "    if (k >= 3 && (memcmp(t + k - 3, QCLOSE, 3) == 0))\n        return true;", "    ;"),
    ("typewriter close ignored", "        if (t[i] == '\"' && depth) {", "        if (0) {"),
    ("spaced dash continues", "    if (dash(t, len, e)) /* \"1–4.\": attached; \"14. – az …\" is an item's text */", "    if (dash(t, len, w))"),
    ("pending instruction read as an item", "            if (e->instruction_acts_on[0])\n                ni = 0;", "            ;"),
    ("other instrument's carrier", "        strncmp(a.instrument, key, CA_KEY_MAX) != 0)", "        0)"),
    ("wrong ancestor label passes", "                if (cik_label_cmp(want->kind, l->label, want->label) == 0) {", "                if (1) {"),
]


def build_and_test(tmp, cc):
    objs = []
    for s in LIB:
        o = Path(tmp) / (Path(s).stem + ".o")
        r = subprocess.run([cc, "-std=c11", "-I", str(Path(tmp) / "include"), "-c", str(Path(tmp) / s),
                            "-o", str(o)], capture_output=True, text=True)
        if r.returncode:
            return None, r.stderr
        objs.append(str(o))
    exe = Path(tmp) / "test_verify"
    r = subprocess.run([cc, "-std=c11", "-I", str(Path(tmp) / "include"), str(Path(tmp) / "test/test_verify.c"),
                        *objs, "-o", str(exe)], capture_output=True, text=True)
    if r.returncode:
        return None, r.stderr
    r = subprocess.run([str(exe)], capture_output=True, text=True)
    return r.returncode, r.stderr


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cc", default=os.environ.get("CC", "cc"))
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for d in ("src", "include", "test"):
            shutil.copytree(ROOT / d, Path(tmp) / d)
        rc, err = build_and_test(tmp, a.cc)
        if rc != 0:
            print("verify_mutants: the unmutated copy fails:", err)
            sys.exit(1)
        orig = (ROOT / F).read_text(encoding="utf-8")
        survived = []
        for name, frm, to in MUTANTS:
            if orig.count(frm) != 1:
                print(f"verify_mutants: {name}: the anchor occurs {orig.count(frm)} times")
                sys.exit(1)
            (Path(tmp) / F).write_text(orig.replace(frm, to), encoding="utf-8")
            rc, err = build_and_test(tmp, a.cc)
            if rc is None:
                print(f"verify_mutants: {name}: does not compile: {err[:300]}")
                sys.exit(1)
            if rc == 0:
                survived.append(name)
        (Path(tmp) / F).write_text(orig, encoding="utf-8")
    if survived:
        print("verify_mutants: survived:", ", ".join(survived))
        sys.exit(1)
    print(f"verify_mutants: {len(MUTANTS)}/{len(MUTANTS)} mutants rejected")


if __name__ == "__main__":
    main()
