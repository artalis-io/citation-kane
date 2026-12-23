#!/usr/bin/env python3
"""Mutation tests of the destructive-subject rule (A3 phase 0b): each one-line mutant of
src/verify/verify.c or src/verify/opdecide.c that weakens the rule (no destructive operation is
confirmed from a reference to a provision used as a criterion, a locator or a time) must make
test/test_verify.c fail. Mutants that only make the reader stricter (a refusal more) are not
listed: they cannot let a destructive record through.

Usage: subject_mutants.py [--cc cc]

The library is compiled from a temporary copy of src/, include/ and test/ with the mutant
applied; the unmutated copy must pass first. The fixtures are real gazette text
(test_verify.c, test_phase0b). Python standard library only.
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
       "src/verify/verify.c", "src/verify/commence.c", "src/verify/scope.c", "src/verify/opdecide.c",
       "src/verify/bind.c", "src/verify/clauses.c", "src/verify/civil.c", "src/amend/amend.c",
       "src/core/sha256.c", "src/qualify/qualify.c"]
F = "src/verify/verify.c"
OP = "src/verify/opdecide.c"

# (name, from, to) mutate verify.c; (name, from, to, file) another file
MUTANTS = [
    # the decision (formal/destructive models it as well)
    ("a criterion confirmed", "    if (destructive && f->subject == VD_CRITERION)\n        return VF_CONTRADICTED;",
     "    if (0)\n        return VF_CONTRADICTED;", OP),
    ("an unestablished subject confirmed", "    if (destructive && f->subject != VD_UNIT)\n        return VF_UNREAD;",
     "    if (0)\n        return VF_UNREAD;", OP),
    ("a cancelled commencement not destructive",
     "                       f->op == AM_CANCEL_COMMENCEMENT || f->op == AM_ANNUL;",
     "                       f->op == AM_ANNUL;", OP),
    ("annulment not destructive", "                       f->op == AM_CANCEL_COMMENCEMENT || f->op == AM_ANNUL;",
     "                       f->op == AM_CANCEL_COMMENCEMENT;", OP),
    ("the subject not read",
     "            uint8_t s = target_subject(c, e, &e->targets[k], cb, ce);",
     "            uint8_t s = VD_UNIT;"),
    ("only the first target read",
     "            if (s == VD_CRITERION || (s == VD_UNREAD && f.subject == VD_UNIT))\n                f.subject = s;",
     "            if (k == 0)\n                f.subject = s;"),
    # the reader
    ("criterion words ignored", "    if (any && word_of(t, b, e, subj_criterion, NOF(subj_criterion)))\n        return VD_CRITERION;",
     "    if (0)\n        return VD_CRITERION;"),
    ("an oblique case read as the subject", "    if (hc == HC_OBLIQUE)\n        return VD_CRITERION;",
     "    if (0)\n        return VD_CRITERION;"),
    ("coordinated criteria not shared", "        if (r != VD_HOP)\n            return r;",
     "        if (r != VD_HOP)\n            return r;\n        return VD_UNIT;"),
    ("a locator's conjunct inherited", "        if (!stop && next_word(c->t, ce, nx, &b, &e) &&",
     "        if (0 && next_word(c->t, ce, nx, &b, &e) &&"),
    ("the designation not matched to its target", "            if (names) {", "            if (0) {"),
    ("any designation in the span suffices", "                if (s == VD_UNIT)\n                    return VD_UNIT;",
     "                if (s == VD_UNIT || 1)\n                    return VD_UNIT;"),
    ("no fallback refusal: an unnamed target is the subject", "    if (!named)\n        return subject_of(c, op, ce, eb, xe);",
     "    if (!named)\n        return VD_UNIT;"),
    ("an unknown continuation accepted", "    return VD_UNREAD;\n}\n\n/* What target tg of edit e",
     "    return VD_UNIT;\n}\n\n/* What target tg of edit e"),
    ("a locative's look-ahead off", "        return subject_ahead(t, ce, de);\n    default:",
     "        break;\n    default:"),
    ("a criterion after the list counted", "        if (!left && word_of(t, b, e, subj_criterion, NOF(subj_criterion)))",
     "        if (word_of(t, b, e, subj_criterion, NOF(subj_criterion)))"),
    ("the possessor's second-order provision not read",
     "                    next_word(t, ce, e2, &b3, &e3) && at(t, ce, b3, \"rendelkez\"))",
     "                    0)"),
    ("a court's declaration unread", "                if (at(t, ce, b2, \"alapt\\xC3\\xB6rv\\xC3\\xA9ny-\") ||",
     "                if (0 ||"),
    ("an unlabelled noun read as a designation", "        if (!labelled && !(sect && pe > pb))\n            continue;",
     "        if (0)\n            continue;"),
    ("a lower-case word after a full stop ends the clause",
     "    return k >= lim || upper(t[k]) ||", "    return 1 ||"),
    ("labels do not continue a designation", "        if (label || c->t[q] == '(' || dash(c->t, ce, q) || at(c->t, ce, q, SECT) ||",
     "        if (0 ||"),
    ("the head noun after a span not read", "            prefix_of(c->t, hb, he2, subj_head, NOF(subj_head)))\n            xe = he2;",
     "            0)\n            xe = he2;"),
    ("evidence outside the carrier read as the subject",
     "        return VD_UNREAD; /* the designation is not in the carrier's own words */",
     "        return VD_UNIT;"),
]


def build_and_test(tmp, cc):
    objs = []
    for s in LIB:
        o = Path(tmp) / (Path(s).stem + ".o")
        r = subprocess.run([cc, "-std=c11", "-I", str(Path(tmp) / "include"), "-c", str(Path(tmp) / s),
                            "-o", str(o)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            return None, r.stderr
        objs.append(str(o))
    exe = Path(tmp) / "test_verify"
    r = subprocess.run([cc, "-std=c11", "-I", str(Path(tmp) / "include"), str(Path(tmp) / "test/test_verify.c"),
                        *objs, "-o", str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return None, r.stderr
    r = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace")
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
            print("subject_mutants: the unmutated copy fails:", err)
            sys.exit(1)
        survived = []
        for m in MUTANTS:
            name, frm, to = m[:3]
            f = m[3] if len(m) > 3 else F
            orig = (ROOT / f).read_text(encoding="utf-8")
            if orig.count(frm) != 1:
                print(f"subject_mutants: {name}: the anchor occurs {orig.count(frm)} times")
                sys.exit(1)
            (Path(tmp) / f).write_text(orig.replace(frm, to), encoding="utf-8")
            rc, err = build_and_test(tmp, a.cc)
            (Path(tmp) / f).write_text(orig, encoding="utf-8")
            if rc is None:
                print(f"subject_mutants: {name}: does not compile: {err[:300]}")
                sys.exit(1)
            if rc == 0:
                survived.append(name)
    if survived:
        print("subject_mutants: survived:", ", ".join(survived))
        sys.exit(1)
    print(f"subject_mutants: {len(MUTANTS)}/{len(MUTANTS)} mutants rejected")


if __name__ == "__main__":
    main()
