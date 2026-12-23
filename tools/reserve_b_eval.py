#!/usr/bin/env python3
"""The A2b held-out evaluation: the frozen parser on the fresh reserve, scored once.

Usage: reserve_b_eval.py --packets packets.json --labels labels-final.jsonl --dump FROZEN_AMEND_DUMP
                         --out DIR [--data DIR] [--prefix res] [--max-rank N]

Written and committed before the run (2026-12-15). It changes no frozen
component: the parser is the frozen build (a2b-frozen-2026-12-15), the scoring
is the frozen tools/amend_score.py and tools/a2b_measure.py (schema 3), and
packets follow tools/reserve_eval.py's rule (a packet receives every edit
whose carrier lies inside its section's address, or is a predicted negative;
the instrument's lifecycle events and gaps are not edits).

Writes to DIR, once: raw.jsonl (the dump's lines per instrument, untouched),
predictions.jsonl, report.json. Reports, for the review's list:
- accepted-error severity, selective risk, acceptance and end-to-end
  coverage, atomic precision and recall (a2b_measure, schema 3);
- semantic omissions (supported gold not exact, by cause: grouping,
  incorrect, refused, omission);
- canonical exact match (the A2 contract, amend_score);
- refusal reasons over the predictions, and over supported gold refused;
- the runner's per-edit outcomes (exact, incorrect accepted, explicit
  unresolved, silent omission), wrong targets and wrong temporal expressions,
  as tools/reserve_eval.py defines them;
- self-references: gold internal provisions against the predictions;
- entirely correct sections and source instruments.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import a2b_measure as am  # noqa: E402
import amend_score as sc  # noqa: E402


def pk(rid):
    """The packet of an id: "res-0042-a" -> "res-0042", "gen-rank-167-b" -> "gen-rank-167"."""
    m = re.match(r"([a-z-]+?\d{3,4})(?=-|$)", rid)
    return m.group(1) if m else rid


def inside(carrier, unit):
    return carrier == unit or carrier.startswith(unit + " ")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--packets", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--dump", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--max-rank", type=int, default=10 ** 9, help="the stopping rank: sections beyond it are not scored")
    a = ap.parse_args()
    d = Path(a.data)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=False)  # a result directory is written once
    idx = {r["key"]: r for r in map(json.loads, open(d / "mk/instruments/index.jsonl", encoding="utf-8")) if r["key"]}
    packets = [p for p in json.load(open(a.packets, encoding="utf-8")) if p.get("rank", 0) <= a.max_rank]
    gold = [json.loads(l) for l in open(a.labels, encoding="utf-8")]
    keep = {p["id"] for p in packets}
    gold = [g for g in gold if pk(g["id"]) in keep]

    raw, cache, pred = {}, {}, []
    for p in packets:
        key = p["address"].split(" ")[0]
        if key not in cache:
            r = idx[key]
            res = subprocess.run([a.dump, "--baseline", key, r["date"] or "-", str(d / "mk/instruments" / r["file"])],
                                 capture_output=True, text=True, encoding="utf-8")
            lines = [json.loads(x) for x in res.stdout.splitlines()] if res.returncode == 0 else []
            raw[key] = {"returncode": res.returncode, "lines": lines}
            cache[key] = [x for x in lines if "carrier" in x and "operation" in x]
        edits = [e for e in cache[key] if inside(e["carrier"], p["address"])]
        if not edits:
            pred.append({"id": p["id"], "carrier": p["address"], "amending": False, "support": "non_amending"})
        for k, e in enumerate(edits, 1):
            rec = dict(e)
            rec["id"] = f"{p['id']}-p{k}"
            rec["source_operation_id"] = f"{p['id']}-op{e['source_operation']}"
            pred.append(rec)
    with open(out / "raw.jsonl", "w", encoding="utf-8") as f:
        for key in sorted(raw):
            f.write(json.dumps({"instrument": key, **raw[key]}, ensure_ascii=False) + "\n")
    with open(out / "predictions.jsonl", "w", encoding="utf-8") as f:
        for r in pred:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    G, P = collections.defaultdict(list), collections.defaultdict(list)
    for r in gold:
        G[pk(r["id"])].append(r)
    for r in pred:
        P[pk(r["id"])].append(r)
    report = {"sections": len(packets), "gold_records": len(gold), "labels": a.labels, "dump": a.dump}

    # canonical exact match and the A2 contract (amend_score), with packets keyed as here
    orig = sc.packet
    sc.packet = pk
    report["amend_score"] = sc.score(gold, pred)
    sc.packet = orig
    # the A2b measures, schema 3
    am.SCHEMA = 3
    am.sc.packet = pk
    report["a2b_measures_schema3"] = am.measure(gold, pred, sorted(keep))
    am.SCHEMA = 2
    report["a2b_measures_schema2"] = am.measure(gold, pred, sorted(keep))
    am.sc.packet = orig

    # the runner's outcomes (tools/reserve_eval.py), and refusal reasons
    outcome, outcome_sup, failing = collections.Counter(), collections.Counter(), collections.Counter()
    refusals_pred, refusals_sup_gold = collections.Counter(), collections.Counter()
    spurious, cases = 0, []
    packet_ok, inst_ok = {}, collections.defaultdict(lambda: True)
    selfref = collections.Counter()
    for k in sorted(keep):
        ge = [r for r in G.get(k, []) if r.get("amending") is not False]
        allp = [r for r in P.get(k, []) if r.get("amending") is not False]
        for r in allp:
            for x in r.get("refusal", []):
                refusals_pred[x] += 1
        pe = [r for r in allp if r.get("support") != "unrecognized"]
        unrec = [r for r in allp if r.get("support") == "unrecognized"]
        pairs, used = am.match(ge, pe)
        ok = True
        for i, gg in enumerate(ge):
            sup = gg.get("support") == "supported"
            m = next((pe[j] for i2, j in pairs if i2 == i), None)
            if gg.get("self_reference") == "internal":
                selfref[(m.get("self_reference", "none") if m else "missing", m.get("support") if m else "-")] += 1
            if m is None:
                o, bad = ("explicit_unresolved" if unrec else "silent_omission"), []
            else:
                bad = [f for f, v in sc.agree_a2(m, gg).items() if not v]
                if not bad:
                    o = "exact"
                elif m.get("support") != "supported":
                    o = "explicit_unresolved"
                    if sup:
                        for x in m.get("refusal", []):
                            refusals_sup_gold[x] += 1
                else:
                    o = "incorrect_accepted"
                    for f in bad:
                        failing[f] += 1
            outcome[o] += 1
            if sup:
                outcome_sup[o] += 1
            ok &= o == "exact"
            if o != "exact":
                cases.append({"id": gg["id"], "outcome": o, "support": gg.get("support"), "fields": bad})
        for j, pp in enumerate(pe):
            if j not in used and pp.get("support") == "supported":
                spurious += 1
                ok = False
                cases.append({"id": pp["id"], "outcome": "incorrect_accepted", "spurious": True})
        packet_ok[k] = ok
        key = next((p["address"].split(" ")[0] for p in packets if p["id"] == k), k)
        inst_ok[key] &= ok
    report["edit_outcomes_all"] = dict(outcome)
    report["edit_outcomes_supported"] = dict(outcome_sup)
    report["incorrect_accepted_runner"] = {"edits": outcome["incorrect_accepted"], "spurious": spurious,
                                           "failing_fields": dict(failing), "wrong_targets": failing["targets"],
                                           "wrong_temporal": failing["commences"]}
    report["refusal_reasons_predictions"] = dict(refusals_pred)
    report["refusal_reasons_supported_gold_refused"] = dict(refusals_sup_gold)
    report["self_reference_internal_gold"] = {f"{a_}/{b_}": v for (a_, b_), v in selfref.items()}
    report["packets"] = {"total": len(keep), "entirely_correct": sum(packet_ok.values())}
    report["source_instruments"] = {"total": len(inst_ok), "entirely_correct": sum(inst_ok.values())}
    report["failures"] = cases
    json.dump(report, open(out / "report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    m3 = report["a2b_measures_schema3"]
    print("records:", json.dumps(m3["records"]))
    print("severity:", json.dumps(m3["incorrect_accepted_by_severity"]))
    print("atoms:", json.dumps(m3["atoms"]))
    print("not exact:", json.dumps(m3["supported_not_exact"]))
    print("runner outcomes (supported):", report["edit_outcomes_supported"], "| incorrect:",
          report["incorrect_accepted_runner"])
    print("packets:", report["packets"], "| instruments:", report["source_instruments"])


if __name__ == "__main__":
    main()
