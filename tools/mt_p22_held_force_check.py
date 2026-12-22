#!/usr/bin/env python3
"""A3 Phase 2.2: a held operation that controls entry into force leaves it undetermined.

For a run directory (events.jsonl, states/DATE.jsonl): every held event (not certain, or of
unresolved time) whose type can make or unmake entry into force — COMMENCE, UNKNOWN (which may
be anything, a commencement included), REPEAL, ANNUL, and REENACT or INSERT of a whole unit
(which may replace it) — reaches its target's subtree (outside a COMMENCE's exceptions; the act
for an empty target) from the earliest date it could take effect (its effective date, else its
promulgation). For every grid date on or after that date and every unit in the reach, the state
line's `in_force_determined` must be false, unless a certain event of a lifecycle type applied
to the unit or an ancestor on or after the held event's date (a later certain operation may
settle it; listed with the event). A unit-date with `in_force_determined` true and no such later
certain event is a violation (exit 1).

  mt_p22_held_force_check.py --run DIR [--run DIR ...] --out OUT.json
  mt_p22_held_force_check.py --self-test
"""
import argparse
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (docs/a3/mt-p23-cfg.md)

LIFE_OPS = ("COMMENCE", "UNKNOWN", "REPEAL", "ANNUL", "REENACT", "INSERT")


def targets(e):
    out = []
    for t in e.get("targets") if "targets" in e else [e.get("target")]:
        if isinstance(t, dict):
            out.append(t["from"])
            out.append(t["to"])
        else:
            out.append(t or "")
    return out


def under(t, a):
    if t in ("", "*"):
        return True
    return a == t or a.startswith(t + " ")


def reach(e, a):
    if not any(under(t, a) for t in targets(e)):
        return False
    return not any(under(x, a) for x in e.get("except") or [])


def date_of(e):
    return e.get("effective") or e.get("promulgated")


def check(run):
    evs = [json.loads(x) for x in open(os.path.join(run, "events.jsonl"), encoding="utf-8")]
    held = [e for e in evs if e["op"] in LIFE_OPS and (not e.get("certain") or not e.get("effective"))
            and (e.get("inventory") or {}).get("class") not in ("transitional", "reference")]
    certain = [e for e in evs if e["op"] in LIFE_OPS and e.get("certain") and e.get("effective")]
    sd = os.path.join(run, "states")
    dates = sorted(f[:-6] for f in os.listdir(sd) if f.endswith(".jsonl") and not f.endswith(".changes.jsonl"))
    applied = {d: set(json.load(open(os.path.join(sd, d + ".applied.json")))) if
               os.path.exists(os.path.join(sd, d + ".applied.json")) else set() for d in dates}
    res = {"run": run, "held_events": len(held), "unit_dates": 0, "undetermined": 0, "settled_later": 0,
           "violations": []}
    states = {}
    for d in dates:
        states[d] = {u["address"]: u for u in map(json.loads, open(os.path.join(sd, d + ".jsonl"), encoding="utf-8"))}
    for e in held:
        d0 = date_of(e)
        if not d0:
            continue
        for d in dates:
            if d < d0:
                continue
            for a, u in states[d].items():
                if not reach(e, a):
                    continue
                res["unit_dates"] += 1
                if not u.get("in_force_determined"):
                    res["undetermined"] += 1
                    continue
                later = [c["id"] for c in certain if d0 <= c["effective"] <= d and c["id"] in applied[d]
                         and any(under(t, a) or under(a, t) for t in targets(c))]
                if later:
                    res["settled_later"] += 1
                else:
                    res["violations"].append({"event": e["id"], "op": e["op"], "date": d, "address": a})
    return res


def self_test():
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "states"))
        evs = [{"id": "h", "op": "COMMENCE", "target": "§ 2", "certain": False, "effective": "2020-01-02"},
               {"id": "x", "op": "COMMENCE", "target": "§ 3", "certain": True, "effective": "2020-01-02"}]
        open(os.path.join(d, "events.jsonl"), "w").write("".join(json.dumps(e) + "\n" for e in evs))

        def write(day, lines):
            open(os.path.join(d, "states", day + ".jsonl"), "w").write("".join(json.dumps(x) + "\n" for x in lines))
            json.dump(["x"], open(os.path.join(d, "states", day + ".applied.json"), "w"))
        good = [{"address": "§ 2", "in_force_determined": False}, {"address": "§ 2 (1)", "in_force_determined": False},
                {"address": "§ 3", "in_force_determined": True}]
        write("2020-01-01", [dict(x, in_force_determined=True) for x in good])
        write("2020-01-02", good)
        ok = check(d)["violations"] == [] and check(d)["undetermined"] == 2
        write("2020-01-02", [good[0], dict(good[1], in_force_determined=True), good[2]])
        r = check(d)
        ok &= len(r["violations"]) == 1 and r["violations"][0]["address"] == "§ 2 (1)"
    print("mt_p22_held_force_check self-test:", "passed" if ok else "FAILED")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", default=[])
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    a3_engine_config.guard_runs("mt_p22_held_force_check", *a.run)
    out = [check(r) for r in a.run]
    for r in out:
        print(os.path.basename(r["run"].rstrip("/")), json.dumps({k: (len(v) if isinstance(v, list) else v)
                                                                 for k, v in r.items() if k != "run"}))
    if a.out:
        json.dump(out, open(a.out, "w"), indent=1)
    sys.exit(1 if any(r["violations"] for r in out) else 0)


if __name__ == "__main__":
    main()
