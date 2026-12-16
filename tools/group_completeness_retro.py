#!/usr/bin/env python3
"""Silent group incompleteness in the baseline's representative sample (A2c.6 impact
assessment), measured on the comprehensive audit's preserved blind answers.

Usage: group_completeness_retro.py prepare --audit DIR --out DIR [--batch N]
       group_completeness_retro.py report  --audit DIR --out DIR --current RUN_DIR
                                           [--full FILE] [--stage5 DIR]

The comprehensive audit (`--audit`, eval/a2c-audit/qualification) scored each record, never
its instruction's group: a record whose instruction makes further edits that no record
carries counted as correct. Its blind auditors did list every edit of the carrier, so the
group can be judged now without new blind reading.

prepare   for every record of the representative stratum ("estimate"), the group is the
          baseline run's records with the same file and group id. A case goes to adjudication
          when the auditor's edit count differs from the group's record count, the rule
          stage 5 used (tools/recovered_audit_score.py). Writes OUT/candidates.json, its
          SHA-256 (registered before any adjudication), and OUT/adj-NN.json batches.
report    reads OUT/verdict-*.json. A record is group-complete unless a verdict says
          otherwise. Reports silent incompleteness, and record-and-group correctness (with
          the audit's final record judgements, --full: eval/a2c5/audit-full/cases.json), for:
          - the representative population (191,745 baseline application-qualified records);
          - its domain still application-qualified under policy 2 (the current run
            --current, matched by instrument, carrier, operation and targets).
          PPS systematic sampling is self-weighting, so the proportions are the estimates.
          Intervals: Wilson, and a bootstrap that resamples instruments (2,000).
          With --recheck (the carrier-wide recheck directory), a rechecked case's verdict is
          its carrier's: every group of the carrier counted.
          With --stage5 (the stage-5 audit directory), also combines the domain estimate
          with stage 5's application-qualified recovered strata into one estimate for the
          current application population, each part weighted by its population size.

Python standard library only.
"""
import argparse
import collections
import glob
import hashlib
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualification_audit_score import wilson  # noqa: E402

APP = "qualified_for_application"


def slim(x):
    keep = ("carrier", "operation", "targets", "old_text", "new_text", "commences", "group_incomplete",
            "within")
    return {k: x.get(k) for k in keep if k in x}


def answers(d):
    out = {}
    for f in sorted(glob.glob(str(d / "answers-*.json"))):
        for x in json.load(open(f, encoding="utf-8")):
            out[x["case"]] = x
    return out


def rkey(x):
    return (x["instrument"], x["carrier"], x["operation"],
            json.dumps(x.get("targets") or [], ensure_ascii=False, sort_keys=True))


def prepare(a):
    d, out = Path(a.audit), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    man = json.load(open(d / "manifest.json", encoding="utf-8"))
    ans = answers(d)
    pk = {p["case"]: p for p in json.load(open(d / "packets.json", encoding="utf-8"))}
    est = [s for s in man["sample"] if "estimate" in s["strata"]]
    keys = {(s["record"]["file"], s["record"]["ids"]["group"]) for s in est}
    files = {k[0] for k in keys}
    grp = collections.defaultdict(list)
    for line in open(Path(man["run"]) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" in x and x.get("file") in files and (x["file"], x["ids"]["group"]) in keys:
            grp[(x["file"], x["ids"]["group"])].append(x)
    cases = []
    for s in est:
        rec, an = s["record"], ans[s["case"]]
        g = grp[(rec["file"], rec["ids"]["group"])]
        n = len([e for e in an.get("edits") or [] if e.get("operation") != "NONE"])
        if n == len(g):
            continue
        p = pk[s["case"]]
        cases.append({"case": s["case"], "file": p["file"], "line": p["line"], "promulgated": p["promulgated"],
                      "instrument": rec["instrument"], "pipeline_record": slim(rec),
                      "group_records": [dict(slim(x), level=(x.get("qualification") or {}).get("level"))
                                        for x in g],
                      "auditor": an, "auditor_edits": n})
    c = {"version": "cik-group-retro/1", "audit": str(d), "run": man["run"], "estimate_records": len(est),
         "rule": "auditor edit count != group record count", "candidates": cases}
    (out / "candidates.json").write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    h = hashlib.sha256((out / "candidates.json").read_bytes()).hexdigest()
    (out / "candidates.sha256").write_text(f"{h}  candidates.json\n")
    for i in range(0, len(cases), a.batch):
        (out / f"adj-{i // a.batch + 1:02d}.json").write_text(
            json.dumps(cases[i:i + a.batch], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"estimate_records": len(est), "candidates": len(cases), "sha256": h}, indent=1))


def outcome(rows, y, rnd):
    n, k = len(rows), sum(1 for r in rows if y(r))
    lo, hi = wilson(k, n) if n else (None, None)
    by = collections.defaultdict(list)
    for r in rows:
        by[r["instrument"]].append(r)
    ins = sorted(by)
    bs = []
    for _ in range(2000):
        pick = [by[rnd.choice(ins)] for _ in ins]
        nn = sum(len(p) for p in pick)
        bs.append(sum(1 for p in pick for r in p if y(r)) / nn)
    bs.sort()
    return {"n": n, "k": k, "proportion": round(k / n, 4) if n else None,
            "wilson_95": [round(lo, 4), round(hi, 4)] if n else None,
            "cluster_bootstrap_95": [round(bs[49], 4), round(bs[1949], 4)]}


def report(a):
    d, out = Path(a.audit), Path(a.out)
    man = json.load(open(d / "manifest.json", encoding="utf-8"))
    cand = json.load(open(out / "candidates.json", encoding="utf-8"))
    v = {}
    for f in sorted(glob.glob(str(out / "verdict-*.json"))):
        for x in json.load(open(f, encoding="utf-8")):
            v[x["case"]] = x
    # the carrier-wide recheck (--recheck): adjudication saw only the sampled record's group,
    # but one carrier's edits can fall in several groups; a recheck verdict replaces the
    # group verdict by the carrier's (carrier_complete, still_missing_operations)
    for f in sorted(glob.glob(str(Path(a.recheck) / "verdict-*.json"))) if a.recheck else []:
        for x in json.load(open(f, encoding="utf-8")):
            if x.get("audit") == "retro" and x["case"] in v:
                v[x["case"]] = dict(v[x["case"]], group_complete=x["carrier_complete"],
                                    missing_operations=x["still_missing_operations"],
                                    mechanism=x.get("mechanism") if not x["carrier_complete"] else None,
                                    rechecked=True)
    missing = [c["case"] for c in cand["candidates"] if c["case"] not in v]
    if missing:
        raise SystemExit(f"group_completeness_retro: no verdict for {missing}")
    full = {}
    if a.full:
        for x in json.load(open(a.full, encoding="utf-8")):
            full[x["case"]] = x
    cur = collections.Counter()
    for line in open(Path(a.current) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" in x and (x.get("qualification") or {}).get("level") == APP:
            cur[rkey(x)] += 1
    rows = []
    for s in man["sample"]:
        if "estimate" not in s["strata"]:
            continue
        vv = v.get(s["case"])
        g_ok = True if vv is None else bool(vv["group_complete"])
        r_ok = full[s["case"]]["ok"] if full else None
        rows.append({"case": s["case"], "instrument": s["record"]["instrument"], "group_ok": g_ok,
                     "record_ok": r_ok, "policy2": cur[rkey(s["record"])] > 0,
                     "missing_operations": 0 if vv is None else int(vv.get("missing_operations") or 0),
                     "mechanism": None if vv is None else vv.get("mechanism")})
    rnd = random.Random(20261217)
    dom = [r for r in rows if r["policy2"]]
    rep = {"version": "cik-group-retro-report/1", "estimate_records": len(rows),
           "adjudicated": len(v), "classes": dict(collections.Counter(x["class"] for x in v.values())),
           "representative": {"group_complete": outcome(rows, lambda r: r["group_ok"], rnd)},
           "policy2_domain": {"records": len(dom),
                              "group_complete": outcome(dom, lambda r: r["group_ok"], rnd)}}
    if full:
        rep["representative"]["record_correct"] = outcome(rows, lambda r: r["record_ok"], rnd)
        rep["representative"]["record_and_group"] = outcome(rows, lambda r: r["record_ok"] and r["group_ok"], rnd)
        rep["policy2_domain"]["record_correct"] = outcome(dom, lambda r: r["record_ok"], rnd)
        rep["policy2_domain"]["record_and_group"] = outcome(dom, lambda r: r["record_ok"] and r["group_ok"], rnd)
    inc = [r for r in rows if not r["group_ok"]]
    rep["incomplete"] = {"records": len(inc), "in_policy2_domain": sum(1 for r in inc if r["policy2"]),
                         "instruments": len({r["instrument"] for r in inc}),
                         "missing_operations": sum(r["missing_operations"] for r in inc),
                         "by_mechanism": dict(collections.Counter(r["mechanism"] for r in inc).most_common()),
                         "cases": [r["case"] for r in inc]}
    if a.stage5 and full:
        # the current application population in three parts: recovered (stage 5's
        # population, by the stage-2 inventory), in a guard-development instrument (excluded
        # from the representative frame, so unaudited), and the representative frame
        s5 = json.load(open(a.stage5_report or Path(a.stage5) / "report.json", encoding="utf-8"))
        m5 = json.load(open(Path(a.stage5) / "manifest.json", encoding="utf-8"))
        excl = {l.strip() for l in open(d / "excluded-instruments.txt", encoding="utf-8") if l.strip()}
        recov = collections.Counter(rkey(r) for r in json.load(open(m5["inventory"], encoding="utf-8"))
                                    ["recovered"]["records_list"])
        parts = collections.Counter()
        for k_, n_ in cur.items():
            r_ = min(n_, recov.get(k_, 0))
            parts["recovered"] += r_
            parts["development" if k_[0] in excl else "frame"] += n_ - r_
        n_cur = sum(cur.values())
        comb = {}
        for name, y5 in (("record_correct", "application_complete_correctness"),
                         ("record_and_group", "application_record_and_group")):
            p_dom = rep["policy2_domain"][name]["proportion"]
            p_rec = s5[y5]["weighted"]["estimate"]
            comb[name] = round((parts["frame"] * p_dom + parts["recovered"] * p_rec)
                               / (parts["frame"] + parts["recovered"]), 4)
        rep["current_application_population"] = {
            "records": n_cur, "representative_frame": parts["frame"], "recovered": parts["recovered"],
            "guard_development_instruments_unaudited": parts["development"],
            "note": "estimates cover the frame (from the representative sample's policy-2 domain) and the "
                    "recovered records (stage 5), combined by population size; the guard-development "
                    "instruments' records were excluded from the representative frame and have no "
                    "unbiased estimate",
            "estimates_audited_part": comb}
    (out / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--audit", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--batch", type=int, default=20)
    r = sub.add_parser("report")
    r.add_argument("--audit", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--current", required=True)
    r.add_argument("--full")
    r.add_argument("--stage5")
    r.add_argument("--recheck")
    r.add_argument("--stage5-report", help="stage 5's report to combine with (default STAGE5/report.json)")
    a = ap.parse_args()
    prepare(a) if a.cmd == "prepare" else report(a)


if __name__ == "__main__":
    main()
