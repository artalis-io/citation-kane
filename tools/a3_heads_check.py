#!/usr/bin/env python3
"""Development check (A3 Phase 2.1): the sections each subtitle heads, as the reconstruction
engine reads them from a base tree (amend-apply --heads), against a reference hierarchy built
independently from the gazette (subtitles with first_section, last_section, section_count).

Usage: a3_heads_check.py --base BASE.json --reference REF.json [--engine build/amend-apply]

Exits 1 on any mismatch. Needs data outside the repository, so it is not part of make check.
Python standard library only.
"""
import argparse
import json
import subprocess
import sys


def label_key(s):
    n = ""
    while s and s[0].isdigit():
        n, s = n + s[0], s[1:]
    return (int(n) if n else -1, s)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--reference", required=True)
    ap.add_argument("--engine", default="build/amend-apply")
    a = ap.parse_args()
    out = subprocess.run([a.engine, "--heads", a.base], capture_output=True, text=True, encoding="utf-8", check=True)
    got = {}
    for line in out.stdout.splitlines():
        j = json.loads(line)
        got[j["subtitle"]] = j["sections"]
    ref = json.load(open(a.reference, encoding="utf-8"))
    sections = sorted({s["section"] for s in ref["sections"]}, key=label_key)
    bad = 0
    for sub in ref["subtitles"]:
        lo, hi = label_key(sub["first_section"]), label_key(sub["last_section"])
        want = [s for s in sections if lo <= label_key(s) <= hi]
        if len(want) != sub["section_count"]:
            sys.exit(f"a3_heads_check: reference subtitle {sub['number']}: count mismatch")
        have = got.pop(sub["number"], "missing")
        if have != want:
            bad += 1
            print(f"subtitle {sub['number']}: engine {have}, reference {want}")
    for extra in got:
        bad += 1
        print(f"subtitle {extra}: in the base, not in the reference")
    n = len(ref["subtitles"])
    print(f"a3_heads_check: {n - bad if bad <= n else 0}/{n} subtitles agree, {bad} mismatches")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
