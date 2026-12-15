#!/usr/bin/env python3
"""Adjudicated results of the A2c qualification audit.

Usage: qualification_audit_adjudicated.py AUDIT_DIR [--cases]

Joins the first-round scoring (records the auditor agreed with in every field are correct)
with the adjudication verdicts (AUDIT_DIR/adjudication/verdict-*.json) for every other case.
Per stratum: records correct, wrong (critical, major), with Wilson 95% intervals; for the
estimate a cluster bootstrap by instrument and the instrument count; reconstruction-critical:
application-qualified records judged wrong; collateral: refused records whose step-3 version
was correct (collateral) against those it was wrong (prevented); groups: holds justified and
causes. Rule A1: a verdict faulting only proposed_* fields (the parser's proposal,
corrected and never applied) counts the record correct. Auditor error rate on the adjudicated cases. Python standard library only.
"""
import collections
import glob
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualification_audit_score import wilson  # noqa: E402


def main():
    d = Path(sys.argv[1])
    man = {s["case"]: s for s in json.load(open(d / "manifest.json", encoding="utf-8"))["sample"]}
    ver = {}
    for f in sorted(glob.glob(str(d / "adjudication/verdict-*.json"))):
        for v in json.load(open(f, encoding="utf-8")):
            ver[v["case"]] = v
    tally = collections.defaultdict(collections.Counter)
    crit, est, causes, classes = [], [], collections.Counter(), collections.Counter()
    for k, s in sorted(man.items()):
        v = ver.get(k)
        ok = True if v is None else bool(v.get("record_correct"))
        wf = (v or {}).get("wrong_fields") or []
        if v and not ok and wf and all(x.startswith("proposed") for x in wf):
            ok = True  # rule A1: a proposal the verifier corrected is never applied
        sev = "none" if ok else (v.get("severity") or "critical")
        if v:
            classes[v.get("class")] += 1
        lvl = (s["record"].get("qualification") or {}).get("level")
        coll = "collateral" in s["strata"]
        for st in s["strata"]:
            t = tally[st]
            t["n"] += 1
            t["correct"] += ok
            if not ok:
                t["wrong_" + ("critical" if sev == "critical" else "major" if sev == "major" else "other")] += 1
            if coll:
                t["collateral" if ok else "prevented"] += 1
            if st == "groups" and v and v.get("group"):
                g = v["group"]
                t["hold_justified"] += bool(g.get("hold_justified"))
                causes[g.get("cause", "?")[:60]] += 1
        if "estimate" in s["strata"]:
            est.append((s["record"]["instrument"], ok))
        if lvl == "qualified_for_application" and not ok and not coll:
            crit.append({"case": k, "strata": s["strata"], "carrier": s["record"]["carrier"],
                         "wrong": v.get("wrong_fields"), "severity": sev, "evidence": (v.get("evidence") or "")[:300]})
    rep = {"adjudicated_cases": len(ver), "classes": dict(classes)}
    for st, t in sorted(tally.items()):
        rep[st] = {**t, "correct_95": wilson(t["correct"], t["n"])}
    by = collections.defaultdict(list)
    for inst, ok in est:
        by[inst].append(ok)
    rnd, insts, boots = random.Random(1), list(by), []
    for _ in range(2000):
        flat = [o for g in (by[rnd.choice(insts)] for _ in insts) for o in g]
        boots.append(sum(flat) / len(flat))
    boots.sort()
    rep["estimate_cluster_bootstrap_95"] = [round(boots[49], 4), round(boots[1949], 4)]
    rep["estimate_instruments_with_error"] = sum(1 for v in by.values() if not all(v))
    rep["estimate_instruments"] = len(by)
    rep["reconstruction_critical"] = len(crit)
    rep["reconstruction_critical_by_severity"] = dict(collections.Counter(c["severity"] for c in crit))
    rep["group_hold_causes"] = dict(causes.most_common(12))
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    if "--cases" in sys.argv:
        for c in crit:
            print(json.dumps(c, ensure_ascii=False))


if __name__ == "__main__":
    main()
