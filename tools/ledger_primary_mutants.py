#!/usr/bin/env python3
"""Mutation tests of the ledger payload check and its refusal (A3 Phase 2.3, docs/a3/mt-p23-l128.md).

Each one-line mutant weakens one link: the check's classes or pairing (tools/mt_ledger_primary.py),
the driver's hook (tools/mt_ledger_records.py), or the engine driver's reading of the refusal as
an operation-level doubt (test/amend_apply.c `blocker_doubt`). Each must make a self-test fail:
`mt_ledger_primary.py --self-test --engine` (built from the mutated copy) or
`mt_ledger_records.py --self-test`. The unmutated copy must pass first.

Usage: ledger_primary_mutants.py [--cc cc] [--exe .exe]. Python standard library only; writes only to a
temporary directory.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIMARY, RECORDS, AMEND = "tools/mt_ledger_primary.py", "tools/mt_ledger_records.py", "test/amend_apply.c"

MUTANTS = [  # (name, file, text, replacement)
    ("an omitting ledger payload is no contradiction", PRIMARY,
     'CONTRADICTIONS = ("ledger_contained", "primary_contained", "differ")',
     'CONTRADICTIONS = ("primary_contained", "differ")'),
    ("a held counterpart is ignored", PRIMARY,
     '            if p["op"] not in PAYLOAD_OPS or p.get("new") is None:',
     '            if p["op"] not in PAYLOAD_OPS or p.get("new") is None or not p.get("certain"):'),
    ("the refusal leaves the event certain", PRIMARY, '        e["certain"] = False\n', ''),
    ("the carrier's section is not compared", PRIMARY,
     '                if es is not None and ps is not None and es != ps:', '                if False:'),
    ("ranges are not expanded", PRIMARY, '            out += inside or [f"{t[0]}–{t[1]}"]',
     '            out += [f"{t[0]}–{t[1]}"]'),
    ("a several-unit payload is compared piece by piece", PRIMARY,
     '            elif len(set(gt)) == len(gt):', '            elif False:'),
    ("containment instead of equality", PRIMARY, '    if kl and kl in kp:\n        return "ledger_contained"',
     '    if kl and kl in kp:\n        return "agree_layout"'),
    ("missing primary evidence accepted", PRIMARY, '        out[k] = G.open_events(p).events()',
     '        out[k] = G.open_events(p).events() if os.path.exists(p) else [{"id": "x", "op": "COMMENCE", "instrument": "x"}]'),
    ("the driver does not refuse", RECORDS, '    refused = lp.refuse(events, res)', '    refused = []'),
    ("a contradicted payload is a content-only doubt", AMEND,
     '    if (code && !strcmp(code, "payload_contradicted"))\n        return;',
     '    if (code && !strcmp(code, "payload_contradicted")) {\n        d->payload_blocker = true;\n'
     '        return;\n    }'),
]


def copy_tree(dst):
    for d in ("src", "include", "test", "tools", "mk", "config", "cli", "data"):
        if (ROOT / d).exists():
            shutil.copytree(ROOT / d, dst / d)
    for f in ("Makefile", "VERSION"):
        shutil.copy(ROOT / f, dst / f)


EXE = ""


def run(dst, cc):
    eng = "build/amend-apply" + EXE
    # the copy's own build directory: a parent make's command-line variables (make sanitize passes
    # BUILD=build/san) reach a child make through MAKEFLAGS and the environment, so MAKEFLAGS is
    # dropped and BUILD is given on the command line (the sanitizer CFLAGS still apply)
    env = {k: v for k, v in os.environ.items() if k not in ("MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES", "MAKELEVEL")}
    b = subprocess.run(["make", "-s", "-C", str(dst), "BUILD=build", eng] + ([f"CC={cc}"] if cc else []),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if b.returncode:
        return "build", b.stderr[-1500:]
    for cmd in ([sys.executable, "-I", str(dst / PRIMARY), "--self-test", "--engine", str(dst / eng)],
                [sys.executable, "-I", str(dst / RECORDS), "--self-test"]):
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            return "fail", (r.stdout + r.stderr)[-1500:]
    return "pass", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cc")
    ap.add_argument("--exe", default="", help="the executable suffix (the Makefile's $(EXE))")
    a = ap.parse_args()
    global EXE
    EXE = a.exe
    tmp = Path(tempfile.mkdtemp(prefix="l128-mutants-"))
    try:
        base = tmp / "base"
        copy_tree(base)
        shutil.rmtree(base / "build", ignore_errors=True)
        st, out = run(base, a.cc)
        if st != "pass":
            sys.exit(f"ledger_primary_mutants: the unmutated copy does not pass ({st}):\n{out}")
        bad = []
        for k, (name, f, frm, to) in enumerate(MUTANTS):
            d = tmp / f"m{k}"
            shutil.copytree(base, d)
            p = d / f
            t = p.read_text(encoding="utf-8")
            if t.count(frm) != 1:
                sys.exit(f"ledger_primary_mutants: mutant '{name}': text not found exactly once in {f}")
            p.write_text(t.replace(frm, to), encoding="utf-8")
            if f.endswith(".c"):
                shutil.rmtree(d / "build", ignore_errors=True)
            st, _ = run(d, a.cc)
            print(f"{'rejected' if st != 'pass' else 'SURVIVED'}: {name}")
            if st == "pass":
                bad.append(name)
            shutil.rmtree(d, ignore_errors=True)
        if bad:
            sys.exit(f"ledger_primary_mutants: {len(bad)} mutant(s) survived")
        print(f"ledger_primary_mutants: all {len(MUTANTS)} mutants rejected")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
