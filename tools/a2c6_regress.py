#!/usr/bin/env python3
"""The A2c.6 regression material against a build (test/regress/a2c6-transformation-integrity.json).

Usage: a2c6_regress.py --dump AMEND_DUMP --views DIR --lexicon FILE [--witnesses DIR]
                       [--cases FILE] [--phase0b FILE] [--json OUT] [--strict STAGE]

Runs amend-dump --region R --policy 3 on the instrument of every case (the views' index,
tools/view_run.py, gives the region; --witnesses, tools/identity_witness.py --v2 on a policy-3
run, the identity witnesses) and judges the carrier's records:

  critical_defects        each of the 16 audited critical defects must be refused or held below
                          application, or, for a payload case, repaired: the record's new text
                          contains the source's wording (expect_new_text_contains)
  incomplete_carriers     the 30 carriers whose instruction has edits no record carries: no record
                          of the carrier may stay qualified for application (instruction
                          completeness, stage 3)
  complete_across_groups  the 45 positive controls: carriers whose edits are all recorded across
                          several kernel groups; every record qualified for application in
                          stage 5 must stay qualified (no collateral)

  payload_provenance      the records whose payload rests on a space the extraction repair
                          inserted unsafely (R/2016/EMMI/21 § 2): each must fail Q_PRE_PAYLOAD_REPAIR
                          on an unsafe insertion of the class the case names, and stay below
                          application; being held by another reason does not pass

A3 phase 0b (--phase0b, default test/regress/a3-phase0b-destructive.json; "" skips it):

  phase0b_destructive_subject
                          negative cases (a provision cited as a criterion, a locator or a time
                          near destructive wording): no record of the operation and target is
                          accepted, and the verifier does not confirm its operation; positive
                          cases (genuine repeals, text deletions, cancelled commencements and
                          annulments, some with transitional language): the record is present,
                          its operation confirmed, its support the frozen run's and, with
                          --witnesses, its level at least the frozen run's; no_record cases: the
                          carrier yields no destructive record at all

Each issue's repair map (mk/text-repair/ISSUE.json beside the issue text) is passed to amend-dump
(--repair). Without --witnesses no record reaches identity, so the levels are compared through the
integrity reasons (the "all" bits) instead: a record is "held" when an integrity precondition
other than atomicity (Q_PRE_PAYLOAD_JOIN, Q_PRE_SEMANTICS, Q_PRE_INV_*) fails; atomicity needs
the levels, so only a run with witnesses judges it.

--strict STAGE fails (exit 1) when a class the stage gates is not met: 1 the payload cases and
the controls, 2 every critical defect and the controls, 3 everything. Python standard library
only; the views and witnesses are data outside Git.
"""
import argparse
import collections
import json
import subprocess
import sys
from pathlib import Path

APP = "qualified_for_application"
Q_PRE_INSTRUCTION = 1 << 23
Q_PRE_PAYLOAD_JOIN = 1 << 24
Q_PRE_SEMANTICS = 1 << 25
Q_PRE_INV = (1 << 26) | (1 << 27) | (1 << 28)
Q_PRE_PAYLOAD_REPAIR = 1 << 29
INTEGRITY = Q_PRE_INSTRUCTION | Q_PRE_PAYLOAD_JOIN | Q_PRE_SEMANTICS | Q_PRE_INV | Q_PRE_PAYLOAD_REPAIR
NAMES = {Q_PRE_INSTRUCTION: "instruction", Q_PRE_PAYLOAD_JOIN: "payload_join", Q_PRE_SEMANTICS: "semantics",
         1 << 26: "inv_missing", 1 << 27: "inv_surplus", 1 << 28: "inv_unresolved",
         Q_PRE_PAYLOAD_REPAIR: "payload_repair"}


def repair_map(issue_text):
    """the issue's repair map (tools/mk_text.py --respace) beside its text, or None"""
    p = Path(issue_text)
    m = p.parent.parent / "text-repair" / (p.stem + ".json")
    return m if m.exists() else None


def bits(all_):
    return [n for b, n in NAMES.items() if all_ & b]


def targets_key(ts):
    return json.dumps(ts, ensure_ascii=False, sort_keys=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dump", required=True)
    ap.add_argument("--views", required=True)
    ap.add_argument("--lexicon", required=True)
    ap.add_argument("--witnesses")
    ap.add_argument("--cases", default=str(Path(__file__).resolve().parents[1]
                                           / "test/regress/a2c6-transformation-integrity.json"))
    ap.add_argument("--phase0b", default=str(Path(__file__).resolve().parents[1]
                                             / "test/regress/a3-phase0b-destructive.json"))
    ap.add_argument("--json")
    ap.add_argument("--strict", type=int, default=0)
    a = ap.parse_args()
    cases = json.load(open(a.cases, encoding="utf-8"))
    rows = collections.defaultdict(list)
    for line in open(Path(a.views) / "mk/instruments/index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r.get("key") and r.get("file"):
            rows[r["key"]].append(r)
    wit = None
    if a.witnesses:
        wd = Path(a.witnesses)
        wit = (wd, (wd / "index.sha256").read_text().strip())
    cache = {}

    def records(inst, issue):
        k = (inst, issue)
        if k in cache:
            return cache[k]
        out = []
        for r in rows.get(inst, []):
            if r["issue"] != issue:
                continue
            args = [a.dump, "--region", str(r["region"]), "--policy", "3", "--lexicon", a.lexicon,
                    "--source", str(r.get("source_receipt", 0))]
            if repair_map(r["issue_text"]):  # the payloads know their inserted spaces (§ 3 A7)
                args += ["--repair", str(repair_map(r["issue_text"]))]
            if wit and (wit[0] / "partitions.txt").exists():
                args += ["--partitions", str(wit[0] / "partitions.txt")]
            args += [r["key"], r["date"], r["issue_text"]]
            if wit:
                args += [str(wit[0] / (r["file"].replace("/", "__") + ".wit")), wit[1]]
            p = subprocess.run(args, capture_output=True)
            for line in p.stdout.decode("utf-8", "replace").splitlines():
                x = json.loads(line)
                if "operation" in x:
                    out.append(x)
        cache[k] = out
        return out

    def summary(x):
        q = x["qualification"]
        return {"level": q["level"], "integrity": bits(q.get("all", 0)), "operation": x["operation"],
                "targets": x["targets"], "semantics": x.get("semantics", {}).get("bits"),
                "payload": {f: v["class"] for f, v in x.get("payload", {}).items()},
                "inserted": {f: v["inserted"] for f, v in x.get("payload", {}).items() if v.get("inserted")}}

    def held(x):
        q = x["qualification"]
        # without witnesses nothing is qualified, so atomicity (which needs the levels) is not judged
        return q["level"] != APP if wit else bool(q.get("all", 0) & (INTEGRITY & ~Q_PRE_INSTRUCTION))

    report = {"critical_defects": [], "incomplete_carriers": [], "complete_across_groups": []}
    fails = collections.Counter()
    for c in cases["critical_defects"]:
        recs = [x for x in records(c["instrument"], c["issue"]) if x["carrier"] == c["carrier"]]
        same = [x for x in recs if x["operation"] == c["operation"]
                and targets_key(x["targets"]) == targets_key(c["targets"])]
        want = c.get("expect_new_text_contains")
        if want:
            ok = bool(same) and all(held(x) or want in (x.get("new_text") or "") for x in same)
            how = "repaired" if same and all(want in (x.get("new_text") or "") for x in same) else "held"
        else:
            # the faulty record is held, or no longer produced
            ok = all(held(x) for x in same)
            how = "absent" if not same else "held"
        if not ok:
            fails["critical_payload" if want else "critical"] += 1
        report["critical_defects"].append({"case": c["case"], "class": c["class"], "pass": ok,
                                           "outcome": how if ok else "still_qualified",
                                           "records": [summary(x) for x in same]})
    report["payload_provenance"] = []
    for c in cases.get("payload_provenance", []):
        recs = [x for x in records(c["instrument"], c["issue"]) if x["carrier"] == c["carrier"]]
        # held by the provenance rule itself, not by coincidence (another integrity reason, or no
        # witness): every record fails Q_PRE_PAYLOAD_REPAIR on an unsafe insertion of the class
        # the case names, and is below application
        want = set(c.get("expect_insertion_classes", []))

        def by_rule(x):
            ins = [i for v in x.get("payload", {}).values() for i in v.get("inserted", [])]
            return (bool(x["qualification"].get("all", 0) & Q_PRE_PAYLOAD_REPAIR)
                    and x["qualification"]["level"] != APP
                    and any(not i[2] and (not want or i[1] in want) for i in ins))
        ok = bool(recs) and all(by_rule(x) for x in recs)
        if not ok:
            fails["critical_payload"] += 1
        report["payload_provenance"].append({"case": c["case"], "pass": ok, "rule": "payload_repair",
                                             "records": [summary(x) for x in recs]})
    report["retrospective_policy3"] = []
    for c in cases.get("retrospective_policy3", {}).get("cases", []):
        recs = [x for x in records(c["instrument"], c["issue"]) if x["carrier"] == c["carrier"]]
        same = [x for x in recs if x["operation"] == c["operation"]
                and targets_key(x["targets"]) == targets_key(c["targets"])]
        if c.get("scorer_artifact"):  # a correct record the audit scorer misjudged: it stays qualified
            ok = bool(same) and not any(held(x) for x in same)
        elif c.get("expect_repaired"):
            want = c.get("expect_text_contains")
            ok = bool(same) and all(held(x) or (all(v["class"] != "AMBIGUOUS_PAYLOAD"
                                                    for v in x.get("payload", {}).values())
                                                and (not want or want in (x.get("old_text") or "")
                                                     + (x.get("new_text") or "")))
                                    for x in same)
        else:
            ok = all(held(x) for x in same)
        if not ok:
            fails["retrospective"] += 1
        report["retrospective_policy3"].append({"case": c["case"], "mechanism": c.get("mechanism"),
                                                "pass": ok, "records": [summary(x) for x in same]})
    report["known_collateral_policy3"] = []
    for c in cases.get("known_collateral_policy3", {}).get("cases", []):
        recs = [x for x in records(c["instrument"], c["issue"]) if x["carrier"] == c["carrier"]]
        same = [x for x in recs if x["operation"] == c["operation"]
                and targets_key(x["targets"]) == targets_key(c["targets"])]
        # informational: "pass" means the correct record is qualified again
        report["known_collateral_policy3"].append({"case": c["case"], "pass": bool(same) and not any(
            held(x) for x in same), "records": [summary(x) for x in same]})
    p0b = json.load(open(a.phase0b, encoding="utf-8")) if a.phase0b else {}
    rank = {"refused": 0, "structurally_verified": 1, "identity_verified": 2, APP: 3}
    report["phase0b_destructive_subject"] = []
    for pol in ("negative", "positive"):
        for c in p0b.get(pol, []):
            same = [x for x in records(c["instrument"], c["issue"]) if x["carrier"] == c["carrier"]
                    and x["operation"] == c["operation"] and any(t in x["targets"] for t in c["targets"])]
            if pol == "negative":
                ok = all(x["support"] != "supported" and x["verify"]["operation"] != "confirmed"
                         for x in same)
                how = "absent" if not same else "refused" if ok else "accepted"
            else:
                fz = c["frozen"]
                ok = bool(same) and all(
                    x["support"] == fz["support"] and x["verify"]["operation"] == "confirmed"
                    and (not wit or rank[x["qualification"]["level"]] >= rank[fz["level"]])
                    for x in same)
                how = "kept" if ok else "absent" if not same else "lost"
            if not ok:
                fails["phase0b"] += 1
            report["phase0b_destructive_subject"].append({
                "case": c["case"], "class": pol, "carrier": c["carrier"], "target": c["targets"][0],
                "pass": ok, "outcome": how, "subject": [x.get("destructive_subject") for x in same],
                "levels": [x["qualification"]["level"] for x in same],
                "frozen": c.get("frozen", {}).get("level")})
    for c in p0b.get("no_record", []):
        same = [x for x in records(c["instrument"], c["issue"]) if x["carrier"] == c["carrier"]
                and x["operation"] in c["operations"]]
        if same:
            fails["phase0b"] += 1
        report["phase0b_destructive_subject"].append({"case": c["case"], "class": "no_record",
                                                      "carrier": c["carrier"], "pass": not same,
                                                      "outcome": "absent" if not same else "present",
                                                      "records": [summary(x) for x in same]})
    for c in cases["incomplete_carriers"]:
        recs = [x for x in records(c["instrument"], c["issue"]) if x["carrier"] == c["carrier"]]
        ok = all(held(x) for x in recs)
        if not ok:
            fails["incomplete"] += 1
        # no record under the carrier: nothing to hold, so the case tests nothing here (vacuous)
        report["incomplete_carriers"].append({"case": c["case"], "pass": ok, "records": len(recs),
                                              "vacuous": not recs,
                                              "qualified": sum(not held(x) for x in recs)})
    for c in cases["complete_across_groups"]:
        if c.get("level") != APP:
            continue
        recs = [x for x in records(c["instrument"], c["issue"]) if x["carrier"] == c["carrier"]]
        # lost: held by an integrity reason; a record below application for identity (the baseline
        # sample's designation-only targets) is not this milestone's collateral
        lost = [summary(x) for x in recs
                if (x["qualification"]["reasons"] if wit else x["qualification"].get("all", 0))
                & (INTEGRITY if wit else INTEGRITY & ~Q_PRE_INSTRUCTION)]
        ok = bool(recs) and not lost
        if not ok:
            fails["control"] += 1
        report["complete_across_groups"].append({"case": c["case"], "pass": ok, "records": len(recs),
                                                 "lost": lost})
    totals = {k: {"cases": len(v), "pass": sum(x["pass"] for x in v),
                  "vacuous": sum(bool(x.get("vacuous")) for x in v)} for k, v in report.items()}
    out = {"version": "cik-a2c6-regress/1", "witnesses": bool(wit), "totals": totals, "cases": report}
    if a.json:
        Path(a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(totals))
    for k, v in report.items():
        for x in v:
            if not x["pass"] and k != "known_collateral_policy3":
                print(f"FAIL {k} {x['case']}: {json.dumps(x, ensure_ascii=False)[:400]}")
    gate = {1: ["critical_payload", "control"], 2: ["critical_payload", "critical", "control"],
            3: ["critical_payload", "critical", "control", "incomplete", "retrospective", "phase0b"]}.get(a.strict, [])
    if any(fails[g] for g in gate):
        sys.exit(1)


if __name__ == "__main__":
    main()
