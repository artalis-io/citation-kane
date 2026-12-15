#!/usr/bin/env python3
"""A2c outcomes, reported apart: accepted as proposed, accepted after correction,
refused; and errors eliminated against errors newly introduced.

Usage: a2c_outcomes.py PREDICTIONS.jsonl --gold GOLD.jsonl [--baseline BASE_PREDICTIONS.jsonl] [--json]

Measures with the frozen tools/a2b_measure.py (schema 3) and splits the
accepted records by their "acceptance" field. For each outcome: records,
incorrect accepted (critical, major), exact, and precision (1 - incorrect /
accepted). With --baseline (a run of an earlier build on the same labels):
the incorrect accepted cases eliminated (in the baseline, not now), newly
introduced (now, not in the baseline), and the supported gold edits that
were exact and are not now (coverage lost) or the reverse (gained), each
case listed. Python standard library only.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2b_measure as am  # noqa: E402


def cases(m):
    out = {}
    for sev, lst in m["incorrect_accepted_cases"].items():
        for c in lst:
            out[c.get("gold") or ("spurious", c["pred"])] = (sev, c)
    return out


def exact_set(m, gold):
    ne = {g for v in m["supported_not_exact_cases"].values() for g in v}
    return {g["id"] for g in gold if g.get("support") == "supported"} - ne


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("predictions")
    ap.add_argument("--gold", required=True)
    ap.add_argument("--baseline")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    am.SCHEMA = 3
    gold = [json.loads(l) for l in open(a.gold, encoding="utf-8")]
    pred = [json.loads(l) for l in open(a.predictions, encoding="utf-8")]
    m = am.measure(gold, pred)
    byid = {p["id"]: p for p in pred}
    inc = cases(m)
    outcome = collections.Counter()
    wrong = collections.Counter()
    for p in pred:
        if p.get("support") == "supported":
            outcome[p.get("acceptance") or "accepted_as_proposed"] += 1
        else:
            outcome["refused"] += 1
    for key, (sev, c) in inc.items():
        p = byid.get(c["pred"])
        wrong[((p or {}).get("acceptance") or "accepted_as_proposed", sev)] += 1
    rep = {"records": m["records"], "outcomes": {}}
    for o in ("accepted_as_proposed", "accepted_after_correction"):
        n = outcome[o]
        w = wrong[(o, "critical")] + wrong[(o, "major")] + wrong[(o, "minor")]
        rep["outcomes"][o] = {"accepted": n, "incorrect_critical": wrong[(o, "critical")],
                              "incorrect_major": wrong[(o, "major")],
                              "precision": round(1 - w / n, 4) if n else None}
    rep["outcomes"]["refused"] = {"records": outcome["refused"]}
    if a.baseline:
        bp = [json.loads(l) for l in open(a.baseline, encoding="utf-8")]
        bm = am.measure(gold, bp)
        binc = cases(bm)
        rep["eliminated"] = sorted(str(k) for k in binc.keys() - inc.keys())
        rep["introduced"] = sorted(str(k) for k in inc.keys() - binc.keys())
        e0, e1 = exact_set(bm, gold), exact_set(m, gold)
        rep["exact_lost"] = sorted(e0 - e1)
        rep["exact_gained"] = sorted(e1 - e0)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        return
    print("records:", rep["records"])
    for o, v in rep["outcomes"].items():
        print(f"{o}: {v}")
    if a.baseline:
        for k in ("eliminated", "introduced", "exact_lost", "exact_gained"):
            print(f"{k} ({len(rep[k])}): {', '.join(rep[k])}")


if __name__ == "__main__":
    main()
