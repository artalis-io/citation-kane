#!/usr/bin/env python3
"""The segmentation gold set (version 2, A1): freeze it, or check against it.

Usage: seg_gold.py --build KEY ...  [--data DIR] [--dump build/segment-dump] [--out FILE]
       seg_gold.py --check          [--data DIR] [--dump build/segment-dump] [--gold FILE]

The gold (test/gold/segments.jsonl) holds, per instrument, its key, issue,
the SHA-256 of its text as mk_instruments.py writes it, and every unit the
reviewed segmenter gave: [kind, address, start, end]. The text itself stays
in the data directory (Magyar Közlöny, fetched by mk_fetch.py), so the gold
is reproducible without copying law into the repository.

--build freezes the current output for the listed keys, after review
(docs/validation: the review procedure and its findings). Records may carry
a "known" note: regions where the gold is known to be incomplete because of
the source (a dropped quotation mark, a block pdftotext moved).

--check segments each gold instrument again and compares units exactly,
reporting precision and recall over (kind, address, start, end) and the
differences. An instrument whose text is missing or has changed is reported
and skipped; the check then fails, since it no longer covers the set.
Python standard library only.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def units(dump, key, path):
    out = subprocess.run([dump, key, str(path)], capture_output=True, text=True, encoding="utf-8", check=True)
    return [[u["kind"], u["address"], u["start"], u["end"]] for u in map(json.loads, out.stdout.splitlines())]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", nargs="+", metavar="KEY")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--dump", default=str(ROOT / "build" / "segment-dump"))
    ap.add_argument("--gold", default=str(ROOT / "test" / "gold" / "segments.jsonl"))
    ap.add_argument("--known", action="append", default=[], metavar="KEY=NOTE")
    a = ap.parse_args()
    d = Path(a.data) / "mk" / "instruments"
    if a.build:
        idx = {r["key"]: r for r in map(json.loads, open(d / "index.jsonl", encoding="utf-8")) if r["key"]}
        notes = dict(k.split("=", 1) for k in a.known)
        with open(a.gold, "w", encoding="utf-8") as f:
            for key in a.build:
                r = idx[key]
                p = d / r["file"]
                rec = {"key": key, "issue": r["issue"], "file": r["file"],
                       "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                       "units": units(a.dump, key, p)}
                if key in notes:
                    rec["known"] = notes[key]
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"seg_gold: {len(a.build)} instruments frozen in {a.gold}")
        return
    if not a.check:
        sys.exit(__doc__)
    tp = fp = fn = 0
    skipped = []
    for rec in map(json.loads, open(a.gold, encoding="utf-8")):
        p = d / rec["file"]
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != rec["sha256"]:
            skipped.append(rec["key"])
            continue
        got = {tuple(u) for u in units(a.dump, rec["key"], p)}
        want = {tuple(u) for u in rec["units"]}
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        for u in sorted(want - got, key=lambda u: u[2])[:5]:
            print(f"  {rec['key']}: missing {u}")
        for u in sorted(got - want, key=lambda u: u[2])[:5]:
            print(f"  {rec['key']}: extra {u}")
    prec = tp / (tp + fp) if tp + fp else 1.0
    rec_ = tp / (tp + fn) if tp + fn else 1.0
    print(f"seg_gold: {tp} units match, {fp} extra, {fn} missing; precision {prec:.4f}, recall {rec_:.4f}")
    if skipped:
        print(f"seg_gold: skipped (text missing or changed): {', '.join(skipped)}")
    sys.exit(1 if fp or fn or skipped else 0)


if __name__ == "__main__":
    main()
