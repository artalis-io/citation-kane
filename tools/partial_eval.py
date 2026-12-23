#!/usr/bin/env python3
"""The partial-commencement challenge: the frozen parser on the annotator's set.

Usage: partial_eval.py --dir eval/reserve-a2b-partial --dump FROZEN_AMEND_DUMP --out DIR [--data DIR]

Written and committed before the run (2026-12-15). The set was selected and
labelled by an independent annotator without parser access (organic
carriers from the corpus, and synthetic instruments; scored apart). Each
labelled edit is matched to the parser's records in its carrier (the carrier
or a unit inside it), by operation and target unit where possible, and given
one outcome:
- correct: accepted (supported) with the labelled date (and hour, if any);
- wrong_accepted: accepted with another date, or accepted where the label
  says the date is event-dependent (the critical case);
- refused: matched, not supported (an explicit refusal);
- missing: no record in the carrier.
A record whose range or unit contains a labelled unit covers it (corrected
2026-12-15; --legacy gives the first run's one-record-one-edit scoring,
which counted such units "missing").
Reported per category, organic and synthetic apart, with the split_needed
edits apart (where the content commences on more than one date, the right
results are a refusal or the exact per-unit date).
"""
import argparse
import collections
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import amend_score as sc  # noqa: E402


def units_of(e):
    """A record's target units, ranges expanded (as amend_score)."""
    return {x if isinstance(x, str) else x["from"] for t in (e.get("targets") or []) for x in sc.expand_range(t)}


def norm_target(t):
    t = t if isinstance(t, str) else t.get("from", "")
    return " ".join(t.split())


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dir", required=True)
    ap.add_argument("--dump", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--legacy", action="store_true",
                    help="the scoring of the first run: a parser record matches one labelled edit only")
    a = ap.parse_args()
    d, base, out = Path(a.data), Path(a.dir), Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    idx = {r["key"]: r for r in map(json.loads, open(d / "mk/instruments/index.jsonl", encoding="utf-8")) if r["key"]}
    sets = {"organic": [json.loads(l) for l in open(base / "organic-labels.jsonl", encoding="utf-8")],
            "synthetic": [json.loads(l) for l in open(base / "synthetic-labels.jsonl", encoding="utf-8")]}
    cache, raw = {}, {}

    def edits(set_name, key):
        if (set_name, key) in cache:
            return cache[(set_name, key)]
        if set_name == "organic":
            r = idx[key]
            path, date = d / "mk/instruments" / r["file"], r["date"]
        else:
            path, date = base / "synthetic" / (key.replace("/", "-") + ".txt"), "2099-01-10"
        res = subprocess.run([a.dump, "--baseline", key, date, str(path)], capture_output=True, text=True, encoding="utf-8")
        lines = [json.loads(x) for x in res.stdout.splitlines()] if res.returncode == 0 else []
        raw[f"{set_name}:{key}"] = {"returncode": res.returncode, "lines": lines}
        cache[(set_name, key)] = [x for x in lines if "carrier" in x and "operation" in x]
        return cache[(set_name, key)]

    report, rows = {}, []
    for name, labels in sets.items():
        per = collections.defaultdict(collections.Counter)
        used = set()
        for g in labels:
            key = g["instrument"]
            car = g["carrier"]
            cand = [(i, e) for i, e in enumerate(edits(name, key))
                    if (e["carrier"] == car or e["carrier"].startswith(car + " ")) and (name, key, i) not in used]
            gt = {norm_target(t) for t in g.get("targets") or []}
            gunits = [x if isinstance(x, str) else x["from"] for t in (g.get("targets") or [])
                      for x in sc.expand_range(t)]
            covered = False
            pick = next(((i, e) for i, e in cand if e["operation"] == g.get("operation") and
                         gt & {norm_target(t) for t in e.get("targets") or []}), None)
            pick = pick or next(((i, e) for i, e in cand if gt & {norm_target(t) for t in e.get("targets") or []}), None)
            pick = pick or next(((i, e) for i, e in cand if e["operation"] == g.get("operation")), None)
            if pick is None and not a.legacy:
                # corrected (2026-12-15): a record whose range or unit contains the
                # labelled unit covers it ("INSERT § 140/A–140/B" covers "§ 140/B
                # (1)"); such a record is not consumed, since it covers several
                covering = [(i, e) for i, e in enumerate(edits(name, key))
                            if (e["carrier"] == car or e["carrier"].startswith(car + " ")) and
                            any(u == x or x.startswith(u + " ") for x in gunits for u in units_of(e))]
                if covering:
                    pick = covering[0]
                    covered = True
            gc = g.get("commences") or {}
            if pick is not None and not covered:
                used.add((name, key, pick[0]))
            if pick is None:
                o = "missing"
            else:
                i, e = pick
                pc = e.get("commences") or {}
                if e.get("support") != "supported":
                    o = "refused"
                elif "unresolved" in gc:
                    o = "wrong_accepted"
                else:
                    same_date = pc.get("date") == gc.get("date")
                    same_hour = (pc.get("hour") or None) == (gc.get("hour") or None)
                    o = "correct" if same_date and same_hour else "wrong_accepted"
            cat = g.get("category", "?")
            per[cat][o] += 1
            per["_all"][o] += 1
            if g.get("split_needed"):
                per["_split_needed"][o] += 1
            rows.append({"set": name, "id": g["id"], "category": cat, "split_needed": g.get("split_needed"),
                         "outcome": o, "gold": gc,
                         "pred": (pick[1].get("commences"), pick[1].get("support"), pick[1].get("refusal"))
                         if pick else None})
        report[name] = {k: dict(v) for k, v in per.items()}
    with open(out / "raw.jsonl", "w", encoding="utf-8") as f:
        for k in sorted(raw):
            f.write(json.dumps({"instrument": k, **raw[k]}, ensure_ascii=False) + "\n")
    with open(out / "outcomes.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    json.dump(report, open(out / "report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for name, per in report.items():
        print(f"== {name}")
        for cat, v in sorted(per.items()):
            print(f"  {cat}: {v}")


if __name__ == "__main__":
    main()
