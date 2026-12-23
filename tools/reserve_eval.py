#!/usr/bin/env python3
"""The A2 held-out evaluation: the frozen parser on the reserve, scored once.

Usage: reserve_eval.py --labels FILE --out DIR [--data DIR] [--dump build/amend-dump]

Written and committed before any reserve result existed (2026-12-15). It
changes no frozen component: packets and predictions follow
tools/amend_predict.py's rule for the general slice (a packet receives every
edit whose carrier lies inside its section, or is a predicted negative), the
parser is the frozen build/amend-dump, and the scoring is the frozen
tools/amend_score.py (score(), agree(), agree_a2()).

Three measurements in the one run: the 68 instrument-disjoint sections
(primary), all 74 (secondary), and the 6 overlapping ones apart.

Writes to DIR: raw.jsonl (amend-dump's lines per instrument, untouched),
predictions.jsonl (gold-format predictions), report.json. Prints the report.

Beyond amend_score.score() it reports, with the same greedy matching:
- per gold edit, one outcome: exact (A2 contract); incorrect_accepted (the
  parser accepted it as supported and a field is wrong); explicit_unresolved
  (matched but the parser refused or flagged it: any support but
  "supported"; or unmatched with an unrecognised edit or a gap in the
  carrier); silent_omission (unmatched, nothing flagged);
- spurious accepted predictions (supported, no gold edit), as incorrect
  accepted results;
- the failing fields of incorrect accepted edits (wrong targets and wrong
  temporal expressions counted apart);
- unsupported recognition: gold edits the library cannot address, matched
  and given the same support class;
- entirely correct packets and source instruments;
- gap incidence: instruments and packets with a gap, and the gold edits
  inside a gapped packet.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import amend_score as sc  # noqa: E402


def inside(carrier, unit):
    return carrier == unit or carrier.startswith(unit + " ")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--labels", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--dump", default=str(ROOT / "build" / "amend-dump"))
    # for testing the runner on development sections only; the evaluation
    # itself uses the frozen reserve files
    ap.add_argument("--identities")
    ap.add_argument("--disjoint")
    a = ap.parse_args()
    d = Path(a.data)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=False)  # a result directory is written once
    idx = {r["key"]: r for r in map(json.loads, open(d / "mk/instruments/index.jsonl", encoding="utf-8")) if r["key"]}
    ident = sorted(json.load(open(a.identities or d / "eval/reserve-a2/identities.json", encoding="utf-8")),
                   key=lambda s: s["rank"])
    disjoint = set(json.load(open(a.disjoint or d / "eval/reserve-a2/disjoint-ranks.json", encoding="utf-8")))
    gold = [json.loads(l) for l in open(a.labels, encoding="utf-8")]

    # predictions, as amend_predict.py makes them for the general slice
    raw, cache, gaps, pred = {}, {}, {}, []
    for s in ident:
        key, pid = s["key"], f"gen-rank-{s['rank']:03d}"
        if key not in cache:
            r = idx[key]
            res = subprocess.run([a.dump, "--baseline", key, r["date"] or "-", str(d / "mk/instruments" / r["file"])],
                                 capture_output=True, text=True, encoding="utf-8")
            lines = [json.loads(x) for x in res.stdout.splitlines()] if res.returncode == 0 else []
            raw[key] = {"returncode": res.returncode, "lines": lines}
            cache[key] = [x for x in lines if "gap" not in x and "event" not in x]
            gaps[key] = [x["gap"] for x in lines if "gap" in x]
        edits = [e for e in cache[key] if inside(e["carrier"], s["address"])]
        if not edits:
            pred.append({"id": pid, "carrier": s["address"], "amending": False, "support": "non_amending"})
        for k, e in enumerate(edits, 1):
            rec = dict(e)
            rec["id"] = f"{pid}-p{k}"
            rec["source_operation_id"] = f"{pid}-op{e['source_operation']}"
            pred.append(rec)
    with open(out / "raw.jsonl", "w", encoding="utf-8") as f:
        for key in sorted(raw):
            f.write(json.dumps({"instrument": key, **raw[key]}, ensure_ascii=False) + "\n")
    with open(out / "predictions.jsonl", "w", encoding="utf-8") as f:
        for r in pred:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    rank_of = {f"gen-rank-{s['rank']:03d}": s["rank"] for s in ident}
    key_of = {f"gen-rank-{s['rank']:03d}": s["key"] for s in ident}
    addr_of = {f"gen-rank-{s['rank']:03d}": s["address"] for s in ident}
    subsets = {"disjoint_68": {p for p, r in rank_of.items() if r in disjoint},
               "all_74": set(rank_of),
               "overlapping_6": {p for p, r in rank_of.items() if r not in disjoint}}
    report = {"labels": a.labels, "sections": {k: len(v) for k, v in subsets.items()}}
    for name, packets in subsets.items():
        g = [r for r in gold if sc.packet(r["id"]) in packets]
        p = [r for r in pred if sc.packet(r["id"]) in packets]
        rep = {"amend_score": sc.score(g, p)}
        G, P = collections.defaultdict(list), collections.defaultdict(list)
        for r in g:
            G[sc.packet(r["id"])].append(r)
        for r in p:
            P[sc.packet(r["id"])].append(r)
        outcome = collections.Counter()
        outcome_sup = collections.Counter()
        failing = collections.Counter()
        unsupported = collections.Counter()
        spurious = 0
        packet_ok, inst_ok = {}, collections.defaultdict(lambda: True)
        gapped_packets, gold_in_gapped = 0, 0
        cases = []
        for k in sorted(packets):
            ge = [r for r in G.get(k, []) if r.get("amending") is not False]
            allp = [r for r in P.get(k, []) if r.get("amending") is not False]
            pe = [r for r in allp if r.get("support") != "unrecognized"]
            unrec = [r for r in allp if r.get("support") == "unrecognized"]
            kgaps = [x for x in gaps.get(key_of[k], []) if x.get("carrier") and inside(x["carrier"], addr_of[k])]
            gapped_packets += bool(kgaps)
            gold_in_gapped += len(ge) if kgaps else 0
            pairs, used, gi_used = [], set(), set()
            for s_, i, j in sorted(((sum(sc.agree(pp, gg).values()), i, j) for i, gg in enumerate(ge)
                                    for j, pp in enumerate(pe)), reverse=True):
                if i in gi_used or j in used or s_ == 0:
                    continue
                gi_used.add(i)
                used.add(j)
                pairs.append((i, j))
            ok = True
            for i, gg in enumerate(ge):
                sup = gg.get("support") == "supported"
                m = next((pe[j] for i2, j in pairs if i2 == i), None)
                if m is None:
                    o = "explicit_unresolved" if (unrec or kgaps) else "silent_omission"
                    bad = []
                else:
                    a2 = sc.agree_a2(m, gg)
                    bad = [f for f, v in a2.items() if not v]
                    if not bad:
                        o = "exact"
                    elif m.get("support") != "supported":
                        o = "explicit_unresolved"
                    else:
                        o = "incorrect_accepted"
                        for f in bad:
                            failing[f] += 1
                    if not sup:
                        unsupported["matched"] += 1
                        unsupported["same_class"] += m.get("support") == gg.get("support")
                if not sup:
                    unsupported["gold"] += 1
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
            inst_ok[key_of[k]] &= ok
        rep["edit_outcomes_all"] = dict(outcome)
        rep["edit_outcomes_supported"] = dict(outcome_sup)
        rep["incorrect_accepted"] = {"edits": outcome["incorrect_accepted"], "spurious": spurious,
                                     "failing_fields": dict(failing),
                                     "wrong_targets": failing["targets"],
                                     "wrong_temporal": failing["commences"]}
        rep["unsupported_recognition"] = dict(unsupported)
        rep["packets"] = {"total": len(packets), "entirely_correct": sum(packet_ok.values())}
        rep["source_instruments"] = {"total": len(inst_ok), "entirely_correct": sum(inst_ok.values())}
        insts = {key_of[k] for k in packets}
        rep["gaps"] = {"instruments_with_gap": sum(1 for i in insts if gaps.get(i)), "instruments": len(insts),
                       "packets_with_gap": gapped_packets, "gold_edits_in_gapped_packets": gold_in_gapped}
        rep["failures"] = cases
        report[name] = rep
    json.dump(report, open(out / "report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for name in subsets:
        r = report[name]
        print(f"== {name}: {report['sections'][name]} sections")
        print("  supported outcomes:", r["edit_outcomes_supported"], "| all:", r["edit_outcomes_all"])
        print("  incorrect accepted:", r["incorrect_accepted"])
        print("  packets:", r["packets"], "| instruments:", r["source_instruments"], "| gaps:", r["gaps"])


if __name__ == "__main__":
    main()
