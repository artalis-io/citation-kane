#!/usr/bin/env python3
"""Qualification-level metrics on a labelled set (A2c step 4).

Usage: qualification_metrics.py PREDICTIONS.jsonl --gold GOLD.jsonl --run QUALIFIED_RUN_DIR [--json]

Each accepted prediction is joined to the same record in a corpus run made with identity
witnesses (tools/corpus_run.py --witnesses), on instrument, carrier, operation, targets
and texts, which gives its qualification level. The frozen measure (a2b_measure, schema 3)
gives the incorrect accepted records. Per level: accepted, incorrect (critical, major,
minor), precision. An incorrect record that reaches qualified_for_application is listed:
a reconstruction-critical defect. Python standard library only.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2b_measure as am  # noqa: E402


def key(x):
    t = json.dumps(x.get("targets") or [], sort_keys=True, ensure_ascii=False)
    return (x["carrier"], x["operation"], t, x.get("old_text") or "", x.get("new_text") or "")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("predictions")
    ap.add_argument("--gold", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    am.SCHEMA = 3
    gold = [json.loads(l) for l in open(a.gold, encoding="utf-8")]
    pred = [json.loads(l) for l in open(a.predictions, encoding="utf-8")]
    insts = {p["carrier"].split(" ")[0] for p in pred if p.get("carrier")}
    level = {}
    for line in open(Path(a.run) / "records.jsonl", encoding="utf-8"):
        if '"operation"' not in line:
            continue
        x = json.loads(line)
        if x.get("instrument") in insts:
            level.setdefault(key(x), (x.get("qualification") or {}).get("level", "?"))
    m = am.measure(gold, pred)
    wrong = {}
    for sev, lst in m["incorrect_accepted_cases"].items():
        for c in lst:
            wrong[c["pred"]] = (sev, c.get("gold"))
    tally = collections.defaultdict(collections.Counter)
    critical = []
    for p in pred:
        if p.get("support") != "supported":
            continue
        lv = level.get(key(p), "unmatched")
        t = tally[lv]
        t["accepted"] += 1
        if p["id"] in wrong:
            sev, g = wrong[p["id"]]
            t["incorrect_" + sev] += 1
            if lv == "qualified_for_application":
                critical.append({"pred": p["id"], "gold": g, "severity": sev, "carrier": p["carrier"]})
    rep = {}
    for lv, t in sorted(tally.items()):
        w = t["incorrect_critical"] + t["incorrect_major"] + t["incorrect_minor"]
        rep[lv] = {**t, "precision": round(1 - w / t["accepted"], 4) if t["accepted"] else None}
    rep["reconstruction_critical"] = critical
    print(json.dumps(rep, ensure_ascii=False, indent=None if not a.json else 1))


if __name__ == "__main__":
    main()
