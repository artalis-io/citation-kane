#!/usr/bin/env python3
"""Mutation tests of the A2b recognition rules: each one-line mutant of
src/amend/amend.c that disables a rule must make test/test_amend.c fail.

Usage: amend_mutants.py [--cc cc]

The library is compiled from a temporary copy of src/ and include/ with the
mutant applied; the unmutated copy must pass first. Python standard library
only.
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
       "src/segment/segment.c", "src/quote/quote.c", "src/accept/accept.c", "src/amend/amend.c"]

MUTANTS = [
    ("own sunset kept", "            if (op == AM_REPEAL && own_instrument(x, &qs, c.body_start, c.body_end))\n                continue;", ""),
    ("no whole instrument", "        if (!whole_target && ts.n == 0 && (op == AM_REPEAL || op == AM_CANCEL_COMMENCEMENT) &&", "        if (0 && (op == AM_REPEAL || op == AM_CANCEL_COMMENCEMENT) &&"),
    ("whole before a unit", "              match_at(x.t, to, k, \"nem lép\")))\n            continue;", "              1))\n            continue;"),
    ("no title-named division", "                size_t te = title_name(x, tq);", "                size_t te = 0;"),
    ("title quote as new text", "            if (!in_words(&e, q[k]->open) && !title_name(x, q[k]))", "            if (!in_words(&e, q[k]->open))"),
    ("bracket quote as new text", "            if (!in_words(&e, q[k]->open) && !title_name(x, q[k]))", "            if (!title_name(x, q[k]))"),
    ("brackets bounded by their own quotes", "        if (inside)\n            continue;\n        if (first_q == SIZE_MAX)", "        if (0)\n            continue;\n        if (first_q == SIZE_MAX)"),
    ("no címének", "        HAS(\" címének helyébe a következő\"))", "        0)"),
    ("címe without a space", "HAS(\" címe helyébe a következő\")", "HAS(\"címe helyébe a következő\")"),
    ("no hour", "                out->kind = AM_TIME_ABSOLUTE;\n                out->hour = hour_before(x, b, k);", "                out->kind = AM_TIME_ABSOLUTE;"),
    ("no hour on a relative date", "                out->kind = AM_TIME_RELATIVE; /* \"… a kihirdetése napján 14 órakor\" */\n                out->hour = hour_before(x, b, k);", "                out->kind = AM_TIME_RELATIVE;"),
    ("no general hour", "        out->kind = AM_TIME_ABSOLUTE;\n        out->hour = hour_before(x, general_b, general_e - strlen(\"lép hatályba\"));", "        out->kind = AM_TIME_ABSOLUTE;"),
    ("hour as an event", "            hour_before(x, from, k) == 255) ||", "            1) ||"),
    ("partial time dated", "            if (find(x, r, e, \"megállapító rendelkezés\") != SIZE_MAX) {", "            if (0) {"),
    ("pairs inherit every unit", "                    prev = *use;", "                    prev = ts;"),
    ("division over all units", "                        if (use->n > 1)\n                            own_division(", "                        if (0)\n                            own_division("),
    ("no chapter target", "    size_t ce = chapter_heading(x, b, to, chap);", "    size_t ce = 0;"),
    ("no acceptance", "        out->e[i].support = (am_support)v.cls;", "        out->e[i].support = AM_SUPPORTED;"),
    ("title chain as whole", "                return false;\n        }\n        memset(out, 0, sizeof *out);", "                ;\n        }\n        memset(out, 0, sizeof *out);"),
    ("own instrument by any mention", "        if (match_at(x.t, to, w, \"hatálybalépés\") || match_at(x.t, to, w, \"kihirdetés\"))\n            continue;", ""),
    ("renumbering split", "        if (j <= first)\n            continue;", ""),
    ("title object only for repeals", "        if (op != AM_INSERT && op != AM_ANNUL && strcmp(act, key) != 0) {", "        if ((op == AM_REPEAL || op == AM_CANCEL_COMMENCEMENT) && ts.n == 0 && strcmp(act, key) != 0) {"),
    ("point in an act", "        if (memchr(addr, ' ', (size_t)(sp - addr)) == NULL)\n            return AC_UNIT_NONE;", ""),
    ("title place as object", "                if (te && te <= c.body_end && !title_place(x, te)) {", "                if (te && te <= c.body_end) {"),
    ("point in a titled division", "            if (ts.n && unit_of(ts.t[0].from, lab0) == AC_UNIT_POINT)", "            if (0)"),
    ("split at a sub-point", "            (kind != L_LETTER || strlen(lab) == strlen(maxlab)))\n            return j;", "            1)\n            return j;"),
    ("sub-point as the label", "            if (!(in->target_count && in->targets[0].unit == AC_UNIT_POINT &&", "            if (1 || !(in->target_count && in->targets[0].unit == AC_UNIT_POINT &&"),
    ("title holding a section", "                        op = AM_REENACT;\n                        e.operation = op;", "                        ;"),
    ("no label evidence", "    t->ev_kind = AC_EV_LABEL; /* the new wording's own label names the unit */", "    t->ev_kind = AC_EV_NONE;"),
]


def build_and_run(cc, tree):
    exe = tree / "t"
    srcs = [str(tree / s) for s in LIB] + [str(tree / "test" / "test_amend.c")]
    r = subprocess.run([cc, "-std=c11", "-O1", "-I", str(tree / "include"), '-DCIK_VERSION_STRING="0"', *srcs,
                        "-o", str(exe)], capture_output=True, text=True)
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
        target = tree / "src" / "amend" / "amend.c"
        orig = target.read_text(encoding="utf-8")
        if build_and_run(a.cc, tree) != 0:
            sys.exit("amend_mutants: the unmutated parser fails its tests")
        survived = []
        for name, old, new in MUTANTS:
            if orig.count(old) != 1:
                sys.exit(f"amend_mutants: mutant '{name}': its text occurs {orig.count(old)} times")
            target.write_text(orig.replace(old, new), encoding="utf-8")
            res = build_and_run(a.cc, tree)
            if isinstance(res, str):
                sys.exit(f"amend_mutants: mutant '{name}': {res}")
            if res == 0:
                survived.append(name)
        target.write_text(orig, encoding="utf-8")
    if survived:
        sys.exit(f"amend_mutants: {len(survived)} of {len(MUTANTS)} mutants survived: {survived}")
    print(f"amend_mutants: {len(MUTANTS)}/{len(MUTANTS)} mutants rejected")


if __name__ == "__main__":
    main()
