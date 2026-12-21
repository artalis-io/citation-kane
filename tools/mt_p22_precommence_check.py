#!/usr/bin/env python3
"""A3 Phase 2.2: real-data controls of pre-commencement wording (the permanent synthetic controls
are test_apply's test_precommence_controls; the Lean statements precommence_awaiting,
precommence_no_resurrection, fcov_keeps_force_open).

On a run directory (events.jsonl, states/), from the engine's own change log (the last date's
DATE.changes.jsonl, which carries every change up to it) and state lines:
1. no pre-commencement change brings a unit into force: every change made by a
   pre-commencement event goes from `awaiting` to `awaiting` (wording changed) or to
   `never_commenced` (a unit the replacing text no longer has), or from `absent` to `awaiting` (a
   unit the replacing text adds): never into `in_force`, never out of `repealed`;
2. no resurrection: every change from `repealed` or `never_commenced` to a live state is made by
   a certain INSERT or REENACT that is not a pre-commencement change;
3. under an unresolved commencement: every unit the engine reports with an open commencement
   (`in_force_determined` false and a time blocker of a COMMENCE) that a pre-commencement change
   reached keeps `in_force_determined` false (counted; none on a resolved regime);
4. a unit whose wording a pre-commencement change established is reported `not_yet` until its
   commencement: on every grid date before the engine's first change of the unit into force (its
   commencement in the change log) a live unit's `in_force` is `not_yet`.
Exits 1 on any violation.

  mt_p22_precommence_check.py --run DIR [--run DIR ...] --out OUT.json
  mt_p22_precommence_check.py --self-test
"""
import argparse
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (docs/a3/mt-p23-cfg.md)

LIVE = ("awaiting", "in_force")


def check(run):
    evs = {}
    for line in open(os.path.join(run, "events.jsonl"), encoding="utf-8"):
        e = json.loads(line)
        evs[e["id"]] = e
    sd = os.path.join(run, "states")
    dates = sorted(f[:-6] for f in os.listdir(sd) if f.endswith(".jsonl") and not f.endswith(".changes.jsonl"))
    changes = [json.loads(x) for x in open(os.path.join(sd, dates[-1] + ".changes.jsonl"), encoding="utf-8")]
    res = {"run": run, "pre_changes": 0, "resurrections_checked": 0, "unresolved_reached": 0,
           "pre_units": {}, "violations": []}
    pre_units = set()
    for c in changes:
        e = evs.get(c.get("event")) or {}
        if e.get("pre_commencement"):
            res["pre_changes"] += 1
            pre_units.add(c["address"])
            if c.get("from") not in ("awaiting", "absent") or c.get("to") not in ("awaiting", "never_commenced"):
                res["violations"].append({"check": 1, **c})
        if c.get("from") in ("repealed", "never_commenced") and c.get("to") in LIVE:
            res["resurrections_checked"] += 1
            if e.get("pre_commencement") or e.get("op") not in ("INSERT", "REENACT") or not e.get("certain"):
                res["violations"].append({"check": 2, **c})
    states = {d: {u["address"]: u for u in map(json.loads, open(os.path.join(sd, d + ".jsonl"), encoding="utf-8"))}
              for d in dates}
    for a in sorted(pre_units):
        lines = [(d, states[d].get(a)) for d in dates]
        # its commencement: the engine's first change of the unit into force
        first = min((c["date"] for c in changes if c["address"] == a and c.get("to") == "in_force"), default=None)
        bad = [d for d, u in lines if u and (first is None or d < first) and u.get("state") in LIVE and
               u.get("in_force") != "not_yet"]
        res["pre_units"][a] = {"in_force_from": first}
        for d in bad:
            res["violations"].append({"check": 4, "address": a, "date": d})
        for d, u in lines:
            if not u:
                continue
            open_c = any(b.get("code") == "time" and (evs.get(b.get("event")) or {}).get("op") == "COMMENCE"
                         for b in u.get("blockers") or [])
            if open_c:
                res["unresolved_reached"] += 1
                if u.get("in_force_determined"):
                    res["violations"].append({"check": 3, "address": a, "date": d})
    return res


def self_test():
    ok = True
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "states"))
        evs = [{"id": "p", "op": "REPLACE_TEXT", "pre_commencement": True, "certain": True, "effective": "2020-01-02"},
               {"id": "c", "op": "COMMENCE", "certain": True, "effective": "2020-01-04"}]
        open(os.path.join(d, "events.jsonl"), "w").write("".join(json.dumps(e) + "\n" for e in evs))
        ch = [{"address": "§ 2", "event": "p", "date": "2020-01-02", "from": "awaiting", "to": "awaiting"},
              {"address": "§ 2", "event": "c", "date": "2020-01-04", "from": "awaiting", "to": "in_force"}]

        def write(chs, mid="not_yet"):
            for day, st, inf in (("2020-01-03", "awaiting", mid), ("2020-01-04", "in_force", "in_force")):
                open(os.path.join(d, "states", day + ".jsonl"), "w").write(json.dumps(
                    {"address": "§ 2", "state": st, "in_force": inf, "in_force_determined": True, "blockers": []}) + "\n")
                open(os.path.join(d, "states", day + ".changes.jsonl"), "w").write("".join(json.dumps(c) + "\n" for c in chs))
        write(ch)
        ok &= check(d)["violations"] == []
        write([dict(ch[0], to="in_force")] + ch[1:])
        ok &= [v["check"] for v in check(d)["violations"]] == [1]
        write(ch + [{"address": "§ 2", "event": "p", "date": "2020-01-05", "from": "repealed", "to": "awaiting"}])
        ok &= 2 in [v["check"] for v in check(d)["violations"]]
        write(ch, mid="in_force")
        ok &= 4 in [v["check"] for v in check(d)["violations"]]
    print("mt_p22_precommence_check self-test:", "passed" if ok else "FAILED")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", default=[])
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    a3_engine_config.guard_runs("mt_p22_precommence_check", *a.run)
    out = [check(r) for r in a.run]
    for r in out:
        print(os.path.basename(r["run"].rstrip("/")), json.dumps({k: (len(v) if isinstance(v, (list, dict)) else v)
                                                                 for k, v in r.items() if k != "run"}))
    if a.out:
        json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    sys.exit(1 if any(r["violations"] for r in out) else 0)


if __name__ == "__main__":
    main()
