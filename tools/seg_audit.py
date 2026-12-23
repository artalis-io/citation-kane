#!/usr/bin/env python3
"""Audit the segmenter over the split instruments (version 2, A1).

Usage: seg_audit.py [--data DIR] [--dump build/segment-dump] [--sample N] [--seed S]
                    [--all] [--key KEY]

Runs build/segment-dump on every instrument in DIR/mk/instruments/index.jsonl
(mk_instruments.py) and reports two kinds of suspects:
- missed: a line outside quoted new wording that starts like a label (a
  paragraph "(2) A…", a point "b) …" not followed by "pont", a strong section
  heading, a numbered line "3. A…" that is no year) but starts no unit;
- odd: a non-first paragraph or point whose previous line does not end the
  way a unit ends (punctuation, a list conjunction).
Neither is necessarily wrong: wrapped text can look like a label. The counts
are the measure; the samples are for review.

By default, treaty promulgations ("…kihirdetéséről", whose treaty text has
its own numbering), resolutions and instruments with garbled pages are left
out; --all keeps them. Python standard library only.
"""
import argparse
import collections
import json
import os
import random
import re
import subprocess
from pathlib import Path

PAT = re.compile(rb"^[ \t]*(\(\d+[a-z]?\) (?=[A-Z\xc3\xc5\xe2])|[a-z]{1,2}\) (?!pont|alpont)"
                 rb"|\d+(?::\d+)?(?:/[A-Z])?\. \xc2\xa7(?=[ \t]*$|[ \t]+[A-Z\[\xc3\xc5(])"
                 rb"|\d+\. (?!\xc3\xa9vi)(?=[A-Z\xc3\xc5]))", re.M)
UNIT_END = (b".", b":", b";", b",", b" \xc3\xa9s", b" vagy", b" valamint", b" illetve", b")",
            b"\xe2\x80\x9d", b"tov\xc3\xa1bb\xc3\xa1", b" ha", b" mint")
OPEN, CLOSE = "„".encode(), "”".encode()


def quoted_line_starts(t):
    depth, q = 0, set()
    block = False
    for m in re.finditer(OPEN + b"|" + CLOSE + b"|\n", t):
        if m.group(0) == OPEN:
            at_line_start = t[t.rfind(b"\n", 0, m.start()) + 1:m.start()].strip() == b""
            if depth > 0 and block and at_line_start:  # a multi-paragraph quote's next paragraph
                continue
            if t[m.end():m.end() + 1] == b" ":  # "„ XII. FEJEZET": a stray mark
                continue
            if depth == 0:
                block = at_line_start
            depth += 1
        elif m.group(0) == CLOSE:
            depth = max(0, depth - 1)
        elif depth > 0:
            q.add(m.end())
    return q


def audit(t, units):
    starts = {x["start"] for x in units}
    body_end = min([x["start"] for x in units if x["kind"] == "annex"] or [len(t)])
    q = quoted_line_starts(t)
    missed, odd = [], []
    for m in PAT.finditer(t):
        s = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
        if s >= body_end:
            break
        ls = t.rfind(b"\n", 0, s) + 1
        if ls in q or s in starts or s == 0:
            continue
        prev = t[t.rfind(b"\n", 0, ls - 1) + 1:ls - 1]
        missed.append((s, prev, t[s:t.find(b"\n", s)]))
    for x in units:
        if x["kind"] not in ("paragraph", "point", "subpoint", "item") or x["label"] in ("1", "a", "aa"):
            continue
        if x["start"] >= body_end:  # annex items: numbered rows and lists, no sentence ends
            continue
        ls = t.rfind(b"\n", 0, x["start"]) + 1
        if ls != x["start"]:
            continue
        prev = t[t.rfind(b"\n", 0, ls - 1) + 1:ls - 1].rstrip()
        if prev and not prev.endswith(UNIT_END):
            odd.append((x["start"], prev, t[x["start"]:t.find(b"\n", x["start"])]))
    return missed, odd


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--dump", default=str(Path(__file__).resolve().parents[1] / "build" / "segment-dump"))
    ap.add_argument("--sample", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--key")
    a = ap.parse_args()
    d = Path(a.data) / "mk" / "instruments"
    tot = collections.Counter()
    misses, odds, worst = [], [], []
    for r in (json.loads(l) for l in open(d / "index.jsonl", encoding="utf-8")):
        if a.key and r["key"] != a.key:
            continue
        if not r["key"]:
            continue
        if not a.all and not a.key and (r["garbled_pages"] or r["kind"] == "resolution"
                                       or "kihirdetés" in r["title"]):
            continue
        p = d / r["file"]
        t = p.read_bytes()
        out = subprocess.run([a.dump, r["key"], str(p)], capture_output=True, text=True, encoding="utf-8")
        if out.returncode:
            tot["errors"] += 1
            continue
        units = [json.loads(l) for l in out.stdout.splitlines()]
        missed, odd = audit(t, units)
        tot["instruments"] += 1
        tot["units"] += len(units)
        tot["sections"] += sum(1 for u in units if u["kind"] == "section")
        tot["missed"] += len(missed)
        tot["odd"] += len(odd)
        misses += [(r["key"], r["file"]) + m for m in missed]
        odds += [(r["key"], r["file"]) + o for o in odd]
        worst.append((len(missed) + len(odd), len(missed), len(odd), r["key"], r["file"], r["title"][:50]))
    print(json.dumps(dict(tot)))
    worst.sort(reverse=True)
    print("worst:")
    for w in worst[:10]:
        print("  ", w)
    rnd = random.Random(a.seed)
    for name, items in (("missed", misses), ("odd", odds)):
        print(f"{name} (sample of {min(a.sample, len(items))} of {len(items)}):")
        for key, f, s, prev, line in rnd.sample(items, min(a.sample, len(items))):
            print(f"   {key} {f}@{s}: …{prev.decode(errors='replace')[-50:]!r} | "
                  f"{line.decode(errors='replace')[:70]!r}")


if __name__ == "__main__":
    main()
