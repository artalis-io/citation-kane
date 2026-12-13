#!/usr/bin/env python3
"""Draw the general slice of the amending-provision gold set (version 2, A0).

Usage: gold_sample.py [--data DIR] [--seed N] [--years 2012-2026] [--n 800] [--out FILE]

Sections drawn uniformly at random from every act and decree the segmenter
covers (the units snapshot of tools/seg_anomalies.py), in a fixed shuffled
order. The labeller reads them in that order and stops when 100 contain an
amendment (docs/gold-amendments.md): the stopping rule is fixed before
reading, and every section read without an amendment is kept as a
labelled negative. No finder or formula selects anything.

Writes one JSON line per drawn section: rank, key, address, file, span,
and the issue and date. Python standard library only.
"""
import argparse
import gzip
import json
import os
import random
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--seed", type=int, default=20261214)
    ap.add_argument("--years", default="2012-2026")
    ap.add_argument("--n", type=int, default=800)
    ap.add_argument("--out")
    a = ap.parse_args()
    y0, y1 = map(int, a.years.split("-"))
    d = Path(a.data) / "mk"
    idx = {(r["key"], r["file"]): r for r in map(json.loads, open(d / "instruments" / "index.jsonl", encoding="utf-8"))
           if r["key"]}
    population = []
    with gzip.open(d / "anomalies" / "units-snapshot.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            x = json.loads(line)
            r = idx.get((x["key"], x["file"]))
            if not r or not r["date"] or not (y0 <= int(r["date"][:4]) <= y1):
                continue
            for kind, addr, s, e in x["units"]:
                if kind == "section":
                    population.append((x["key"], addr, x["file"], s, e, r["issue"], r["date"]))
    population.sort()
    rng = random.Random(a.seed)
    order = rng.sample(range(len(population)), min(a.n, len(population)))
    out = Path(a.out) if a.out else Path(a.data) / "eval" / "gen-sample" / f"sample-{a.seed}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for rank, i in enumerate(order, 1):
            k, addr, file, s, e, issue, date = population[i]
            f.write(json.dumps({"rank": rank, "key": k, "address": addr, "file": file, "start": s, "end": e,
                                "issue": issue, "date": date}, ensure_ascii=False) + "\n")
    print(f"gold_sample: {len(order)} of {len(population)} sections, seed {a.seed}, written to {out}")


if __name__ == "__main__":
    main()
