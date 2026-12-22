#!/usr/bin/env python3
"""Census of multi-part instructions (A3 Phase 2.3, workstream `grp`, docs/a3/mt-p23-grp.md).

For one run's events, every instruction with more than one operation or more than one designated
part (carrier), and what the grouping rule decided for it:
- mode C (`--driver` the run's driver manifest, `grouping`): each group of carrier provisions of one
  amending section, its components, and for every component of several carriers the criteria that
  joined them (correction 6, 8 or 9, as the driver ran);
- modes A and B (no driver grouping: the scanner's record is the instruction): each instruction's
  designated parts. A record names one designated part, so no A or B instruction has several and
  nothing is split. The census also lists the A and B instructions that are points of one paragraph
  given as separate instructions (`points_apart`): their points share the paragraph's opening and
  closing words, so the rule's C5 and C9 would not have separated them.

  mt_p23_grp.py census --mode A|B|C --events EVENTS.jsonl [--driver DRIVER.json] --out OUT.json
                      [--legacy-run REASON]
  mt_p23_grp.py --self-test

EVENTS.jsonl is a run's events, opened through the run validator (tools/a3_engine_config.py,
docs/a3/mt-p23-guard.md) before anything is read.
"""
import argparse
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

POINT = re.compile(r"^(.*?§\s*\d+(?:/[A-Z])?(?:\s*\(\d+[a-z]?\))?)\s+([a-z]{1,2})\)(?:\s+[a-z]{2}\))?$")


def carrier_of(e):
    return (e.get("provenance") or {}).get("carrier")


def census_ab(events):
    by = collections.OrderedDict()
    for e in events:
        if e.get("op") == "COMMENCE" and str(e.get("instruction", "")).startswith("base"):
            continue
        by.setdefault(e["instruction"], []).append(e)
    rows, para = [], collections.defaultdict(list)
    for ins, evs in by.items():
        cs = sorted({carrier_of(e) or "?" for e in evs})
        for c in cs:
            m = POINT.match(c)
            if m:
                para[m.group(1)].append({"instruction": ins, "carrier": c, "point": m.group(2)})
        if len(evs) > 1 or len(cs) > 1:
            rows.append({"instruction": ins, "operations": len(evs), "designated_parts": cs,
                         "targets": [e.get("target") or e.get("targets") for e in evs],
                         "decision": "one designated part: kept" if len(cs) == 1 else "several parts: not split",
                         "why": ("the operations share one designation and its formula; the rule splits only "
                                 "separately designated parts") if len(cs) == 1 else
                                "A and B have no independence evidence for parts of one record"})
    apart = [{"paragraph": p, "instructions": v} for p, v in sorted(para.items())
             if len({x["instruction"] for x in v}) > 1]
    return {"instructions": len(by), "multi": rows, "points_apart": apart,
            "split": 0, "kept": len(rows)}


def census_c(events, driver):
    ops = collections.Counter(e["instruction"] for e in events if not str(e["instruction"]).startswith("base"))
    rows, single = [], []
    for g in driver.get("grouping") or []:
        if g["decision"] == "single candidate":
            n = sum(ops.get(i, 0) for i in g["instructions"])
            if n > 1:
                single.append({"group": g["group"], "carrier": g["candidates"][0]["carrier"], "operations": n,
                               "decision": "one designated part: kept",
                               "why": "one carrier provision; its operations share its formula"})
            continue
        joins = []
        for comp in g["components"]:
            if len(comp) < 2:
                continue
            crit = collections.Counter()
            for f in g.get("pairs_failing", []):
                if f["pair"][0] in comp and f["pair"][1] in comp:
                    crit.update(f["failing"].keys())
            joins.append({"component": comp, "failing_criteria": dict(sorted(crit.items()))})
        rows.append({"group": g["group"], "carriers": len(g["candidates"]), "decision": g["decision"],
                     "components": len(g["components"]), "joined": joins,
                     "operations": sum(ops.get(i, 0) for i in g["instructions"]),
                     "pairs": g.get("pairs"), "pairs_independent": g.get("pairs_independent"),
                     "failing_by_criterion": {k: v for k, v in (g.get("failing_by_criterion") or {}).items() if v}})
    return {"instruction_mode": driver.get("instruction"), "groups": rows, "single_carrier_multi": single,
            "split": sum(r["decision"] == "split" for r in rows), "kept": sum(r["decision"] == "kept" for r in rows),
            "instructions": len(ops)}


def self_test():
    ev = [{"instruction": "x#1", "op": "REPLACE_TEXT", "target": "§ 9 (2)",
           "provenance": {"carrier": "TV/2013/252 § 175 (34) a)"}},
          {"instruction": "x#1", "op": "REPLACE_TEXT", "target": "§ 9 (2)",
           "provenance": {"carrier": "TV/2013/252 § 175 (34) a)"}},
          {"instruction": "x#2", "op": "REPLACE_TEXT", "target": "§ 9 (3)",
           "provenance": {"carrier": "TV/2013/252 § 175 (34) b)"}},
          {"instruction": "x#3", "op": "REPEAL", "target": "§ 1", "provenance": {"carrier": "TV/2013/1 § 2"}}]
    r = census_ab(ev)
    assert r["kept"] == 1 and r["multi"][0]["designated_parts"] == ["TV/2013/252 § 175 (34) a)"], r
    assert [x["paragraph"] for x in r["points_apart"]] == ["TV/2013/252 § 175 (34)"], r["points_apart"]
    assert POINT.match("TV/2020/135 § 40 c) ca)").group(2) == "c"
    drv = {"instruction": "parts", "grouping": [
        {"group": "T#1", "decision": "single candidate", "candidates": [{"carrier": "§ 1"}], "instructions": ["T#1"]},
        {"group": "T#2", "decision": "kept", "candidates": [{"carrier": "a"}, {"carrier": "b"}],
         "components": [["a", "b"]], "instructions": ["T#2"], "pairs": 1, "pairs_independent": 0,
         "pairs_failing": [{"pair": ["a", "b"], "failing": {"C5_complete_instructions": {}}}],
         "failing_by_criterion": {"C5_complete_instructions": 1, "C1_disjoint_effects": 0}},
        {"group": "T#3", "decision": "split", "candidates": [{"carrier": "(1)"}, {"carrier": "(2)"}],
         "components": [["(1)"], ["(2)"]], "instructions": ["T#(1)", "T#(2)"], "pairs": 1,
         "pairs_independent": 1, "pairs_failing": [], "failing_by_criterion": {}}]}
    evc = [{"instruction": i} for i in ("T#1", "T#1", "T#2", "T#2", "T#(1)", "T#(2)")]
    r = census_c(evc, drv)
    assert r["split"] == 1 and r["kept"] == 1 and r["single_carrier_multi"][0]["operations"] == 2, r
    assert r["groups"][0]["joined"] == [{"component": ["a", "b"], "failing_criteria": {"C5_complete_instructions": 1}}]
    print("mt_p23_grp: self-test passed")


def main():
    if "--self-test" in sys.argv[1:]:
        self_test()
        return
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("census")
    c.add_argument("--mode", choices=("A", "B", "C"), required=True)
    c.add_argument("--events", required=True)
    c.add_argument("--driver")
    c.add_argument("--out", required=True)
    a3_engine_config.add_legacy_argument(c)
    a = ap.parse_args()
    G = a3_engine_config.guard("mt_p23_grp", a)
    run = G.open_events(a.events)
    G.ready()
    ev = run.events()
    if a.mode == "C":
        if not a.driver:
            ap.error("mode C needs --driver")
        r = census_c(ev, json.load(open(a.driver, encoding="utf-8")))
    else:
        r = census_ab(ev)
    r = {"version": "cik-a3-p23-grp-census/1", "mode": a.mode, "events": a.events, **r}
    G.dump(r, a.out, ensure_ascii=False, indent=1)
    print(G.dumps({k: r[k] for k in ("mode", "instructions", "split", "kept")}))


if __name__ == "__main__":
    main()
