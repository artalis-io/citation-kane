#!/usr/bin/env python3
"""Development check (A3 Phase 2.1 integration, design § 13): the containers the reconstruction
engine places each base unit in (amend-apply --members, by the base's document order) against a
reference hierarchy built independently from the gazette: every section's part, chapter and
subtitle, every subtitle's chapter and part, every chapter's part.

Usage: a3_members_check.py --base BASE.json --reference REF.json [--engine build/amend-apply]

Prints the counts and every mismatch; exits 1 on any mismatch. Needs data outside the
repository, so it is not part of make check. Python standard library only.
"""
import argparse
import json
import subprocess
import sys


def lab(a, prefix):
    return a[len(prefix):] if a and a.startswith(prefix) else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--engine", default="build/amend-apply")
    a = ap.parse_args()
    out = subprocess.run([a.engine, "--members", a.base], capture_output=True, text=True, encoding="utf-8", check=True)
    got = {}
    for line in out.stdout.splitlines():
        j = json.loads(line)
        got[j["unit"]] = {"part": lab(j["part"], "rész:"), "chapter": lab(j["chapter"], "fejezet:"),
                          "subtitle": lab(j["subtitle"], "alcím:")}
    ref = json.load(open(a.reference, encoding="utf-8"))
    want = {}
    for s in ref["sections"]:
        want["§ " + s["section"]] = {"part": s["part"], "chapter": s["chapter"], "subtitle": s["subtitle"]}
    for s in ref["subtitles"]:
        want["alcím:" + s["number"]] = {"part": s["part"], "chapter": s["chapter"], "subtitle": None}
    for c in ref["chapters"]:
        want["fejezet:" + c["number"]] = {"part": c["part"], "chapter": None, "subtitle": None}
    for p in ref["parts"]:
        want["rész:" + p["number"]] = {"part": None, "chapter": None, "subtitle": None}
    bad, counts = 0, {}
    for u, w in want.items():
        kind = u.split(":")[0] if ":" in u else "section"
        counts[kind] = counts.get(kind, 0) + 1
        g = got.pop(u, None)
        if g != w:
            bad += 1
            print(f"{u}: engine {g}, reference {w}")
    for u in got:
        bad += 1
        print(f"{u}: in the base, not in the reference")
    print(f"a3_members_check: {sum(counts.values())} units ({counts}), {bad} mismatches")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
