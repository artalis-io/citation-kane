#!/usr/bin/env python3
"""Mutation tests of the A3 phase 0 typography rule: each mutant of src/payload/typography.c
that disables or inverts a part of the rule must make test/test_integrity.c fail.

Usage: typography_mutants.py [--cc cc]

The library (LIB_SRC of the Makefile) is compiled from a temporary copy of src/ and include/
with the mutant applied; the unmutated copy must pass first. Python standard library only.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = "src/payload/typography.c"

MUTANTS = [
    ("scripts rendered as plain digits", "    for (size_t i = at; i < e; i++)\n        emit_script(c, s->kind, c->t[i]);",
     "    for (size_t i = at; i < e; i++)\n        emit(c, c->t[i]);"),
    ("space kept after a script", "        return; /* the script and the mark after it: no space in the print */",
     "        ; /* the script and the mark after it: no space in the print */"),
    ("a letter after a table token accepted", "    if (entry != TY_NO_ENTRY && mark) {", "    if (entry != TY_NO_ENTRY) {"),
    ("an unknown script before a mark ignored", "    if (entry == TY_NO_ENTRY && !mark)", "    if (entry == TY_NO_ENTRY)"),
    ("superscript and subscript swapped", "        site.kind = TABLE[entry].kind;",
     "        site.kind = TABLE[entry].kind == TY_SUPER ? TY_SUB : TY_SUPER;"),
    ("a span boundary after the script accepted",
     "        if (s->end == le && s->kind != TY_UNDECIDED && s->right != rb) {",
     "        if (0) {"),
    ("sites not bound into the record", "    if (!any)\n        return;", "    return;"),
    ("undecided sites not ambiguous", "    if (site.kind == TY_UNDECIDED)\n        o->ambiguous = true;", ""),
]


def lib_sources():
    mk = (ROOT / "Makefile").read_text(encoding="utf-8")
    m = re.search(r"^LIB_SRC = ((?:.*\\\n)*.*)$", mk, re.M)
    return m.group(1).replace("\\\n", " ").split()


def build_and_run(cc, tree, test="test_integrity.c"):
    exe = tree / "t"
    srcs = [str(tree / s) for s in lib_sources()] + [str(tree / "test" / test)]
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
        target = tree / TARGET
        orig = target.read_text(encoding="utf-8")
        if build_and_run(a.cc, tree) != 0:
            sys.exit("typography_mutants: the unmutated library fails test_integrity")
        survived = []
        for name, old, new in MUTANTS:
            if orig.count(old) != 1:
                sys.exit(f"typography_mutants: mutant '{name}': its text occurs {orig.count(old)} times")
            target.write_text(orig.replace(old, new), encoding="utf-8")
            res = build_and_run(a.cc, tree)
            if isinstance(res, str):
                sys.exit(f"typography_mutants: mutant '{name}': {res}")
            if res == 0:
                survived.append(name)
        target.write_text(orig, encoding="utf-8")
    if survived:
        sys.exit("typography_mutants: surviving mutants: " + "; ".join(survived))
    print(f"typography_mutants: {len(MUTANTS)}/{len(MUTANTS)} mutants caught")


if __name__ == "__main__":
    main()
