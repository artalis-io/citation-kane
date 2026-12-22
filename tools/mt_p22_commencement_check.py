#!/usr/bin/env python3
"""A3 Phase 2.2 workstream 1: census comparison and exhaustive commencement boundary check.

No truth is read: only the engine's own runs (states, applied lists, change records, events).

**Census** (`--old`, the Phase 2.1 run of the same mode): for every grid date, the units whose
lifecycle (`state`) changed, and every unit whose registered wording fields changed
("determined", "own_determined", "existence_determined", "partly", "text", "own_text", "title").
The wording fields are expected not to change; each change is listed with its address.

**Boundary** (`--new`'s boundary snapshots, the day before, of and after every date an event of
the run takes effect): for every such date d, with the events of d and their provenance,
- every lifecycle change between d-1 and d is explained by a change record of an operation
  applied on d (DATE.changes.jsonl), and none happens between d and d+1 unless an event takes
  effect on d+1;
- every applied commencement of d brings exactly its reach into force: each unit under one of its
  targets and outside its exceptions that awaited commencement on d-1 is in force on d, every
  excepted unit keeps its lifecycle;
- a unit whose determination changes between d-1 and d is in the scope of an event of d.
Every violation is listed. Exit 1 when there is one (or a registered wording field changed).

  tools/mt_p22_commencement_check.py --new RUN --old RUN --out OUT.json
  tools/mt_p22_commencement_check.py --self-test
"""
import argparse
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (docs/a3/mt-p23-cfg.md)

WORDING = ("determined", "own_determined", "existence_determined", "partly", "text", "own_text", "title")
LIVE = {"awaiting", "in_force"}


def steps(a):
    """An address as its steps: "§ 53 (2) a)" -> ["§ 53", "(2)", "a)"]; containers are one step."""
    if not a:
        return []
    if not a.startswith("§ "):
        return [a]
    p = a.split(" ")
    return [" ".join(p[:2])] + p[2:]


def under(t, a):
    """a lies in t's subtree (t "" or None is the act)."""
    ts, as_ = steps(t or ""), steps(a)
    return as_[:len(ts)] == ts


def load_states(p):
    if not os.path.exists(p):
        return None
    return {u["address"]: u for u in map(json.loads, open(p, encoding="utf-8"))}


def load_changes(p):
    if not os.path.exists(p):
        return []
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def targets(e):
    """An event's targets; a range is taken as its parent (every sibling it may reach)."""
    ts = e.get("targets") or [e.get("target")]
    return [t if (t is None or isinstance(t, str)) else " ".join(steps(t["from"])[:-1]) for t in ts]


def census(new, old):
    dates = sorted(f[:-6] for f in os.listdir(os.path.join(new, "states")) if f.endswith(".jsonl")
                   and not f.endswith(".changes.jsonl"))
    out = []
    for d in dates:
        a = load_states(os.path.join(old, "states", d + ".jsonl"))
        b = load_states(os.path.join(new, "states", d + ".jsonl"))
        if a is None:
            continue
        life, words = [], []
        for k in sorted(set(a) | set(b)):
            x, y = a.get(k) or {}, b.get(k) or {}
            if x.get("state", "absent") != y.get("state", "absent"):
                life.append({"address": k, "from": x.get("state", "absent"), "to": y.get("state", "absent"),
                             "in_force_determined": y.get("in_force_determined")})
            diff = [f for f in WORDING if x.get(f) != y.get(f)]
            if diff:
                words.append({"address": k, "fields": diff})
        nb = list(b.values())
        out.append({"date": d, "units": len(b), "lifecycle_changed": len(life), "lifecycle": life,
                    "wording_changed": len(words), "wording": words,
                    "in_force": {v: sum(1 for u in nb if u.get("in_force") == v)
                                 for v in ("not_yet", "in_force", "no_longer", "never", "not_enacted")},
                    "in_force_undetermined": sum(1 for u in nb if not u.get("in_force_determined")),
                    "wording_determined_not_own": sum(1 for u in nb if u.get("wording_determined")
                                                      and not u.get("own_determined"))})
    return out


def prov(e):
    """The source of an event's date: a commencement clause, or the record's (or ledger's)
    commencement kind."""
    p = e.get("provenance") or {}
    if p.get("clause"):
        return p["clause"]
    c = p.get("commences")
    if isinstance(c, dict):
        return c.get("kind") or ""
    return str(c or p.get("time") or "")


def day(d, k):
    return (datetime.date.fromisoformat(d) + datetime.timedelta(days=k)).isoformat()


def boundary(new):
    ev = [json.loads(l) for l in open(os.path.join(new, "events.jsonl"), encoding="utf-8")]
    bdir = os.path.join(new, "boundary")
    bydate = {}
    for e in ev:
        d = e.get("effective") or e.get("promulgated")
        bydate.setdefault(d, []).append(e)
    rows, violations = [], []
    for d in sorted(bydate):
        es = bydate[d]
        s0 = load_states(os.path.join(bdir, day(d, -1) + ".jsonl"))
        s1 = load_states(os.path.join(bdir, d + ".jsonl"))
        s2 = load_states(os.path.join(bdir, day(d, 1) + ".jsonl"))
        if s0 is None or s1 is None or s2 is None:
            violations.append({"date": d, "what": "boundary snapshot missing"})
            continue
        applied = set(json.load(open(os.path.join(bdir, d + ".applied.json"))))
        applied0 = set(json.load(open(os.path.join(bdir, day(d, -1) + ".applied.json"))))
        chg = [c for c in load_changes(os.path.join(bdir, d + ".changes.jsonl")) if c["date"] == d]
        chg_at = {}
        for c in chg:
            chg_at.setdefault(c["address"], []).append(c)
        scope = [t for e in es for t in targets(e)]
        row = {"date": d, "events": len(es), "applied": sorted(applied - applied0),
               "provenance": sorted({(e["instrument"], e["op"], prov(e)) for e in es}),
               "held": sum(1 for e in es if not e["certain"]),
               "lifecycle_changed": 0, "lifecycle_explained": 0, "after_changed": 0,
               "determination_changed": 0, "determination_in_scope": 0, "commence": []}
        for k in sorted(set(s0) | set(s1)):
            x, y = s0.get(k) or {}, s1.get(k) or {}
            l0, l1 = x.get("state", "absent"), y.get("state", "absent")
            if l0 != l1:
                row["lifecycle_changed"] += 1
                ok = any(c["from"] == l0 and c["to"] == l1 for c in chg_at.get(k, [])) or \
                    (l0 == "absent" and any(c["to"] == l1 for c in chg_at.get(k, [])))
                # an inserted or re-enacted unit may pass through intermediate lifecycles in one day
                ok = ok or (chg_at.get(k) and chg_at[k][-1]["to"] == l1)
                row["lifecycle_explained"] += bool(ok)
                if not ok:
                    violations.append({"date": d, "address": k, "what": "lifecycle change without a change record",
                                       "from": l0, "to": l1})
            if x.get("own_determined", True) != y.get("own_determined", True) or \
                    x.get("in_force_determined", True) != y.get("in_force_determined", True):
                row["determination_changed"] += 1
                # in scope: under a target, or an ancestor of one whose payload's disputed words it
                # may own (design § 11: the owner blockers of a chain reach the chain's top)
                ins = any(under(t, k) for t in scope) or any(t and under(k, t) and any(
                    b.get("code") == "ownership" for b in y.get("blockers") or []) for t in scope) or \
                    any(b.get("event") and any(
                    b.get("event") == e["id"] for e in es) for b in y.get("blockers") or [])
                ins = ins or not k.startswith("§")  # a container's end reaches its members (design § 13)
                row["determination_in_scope"] += bool(ins)
                if not ins:
                    # a container end of d reaches sections, which are not under its address
                    cont = [t for t in scope if t and not t.startswith("§")]
                    if not cont:
                        violations.append({"date": d, "address": k, "what": "determination changed outside the "
                                           "scope of the day's events"})
        if not bydate.get(day(d, 1)):
            for k in sorted(set(s1) | set(s2)):
                if (s1.get(k) or {}).get("state", "absent") != (s2.get(k) or {}).get("state", "absent"):
                    row["after_changed"] += 1
                    violations.append({"date": d, "address": k, "what": "lifecycle changed on the day after "
                                       "with no event on it"})
        for e in es:
            if e["op"] != "COMMENCE":
                continue
            exc = e.get("except") or []
            reach = [k for k in s1 if any(under(t, k) for t in targets(e)) and not any(under(x, k) for x in exc)]
            aw = [k for k in reach if (s0.get(k) or {}).get("state") == "awaiting"]
            # reached and awaiting the day before: in force on the day, unless an operation of the
            # same day ended it first (a pre-commencement re-enactment dropping it: never)
            ok_in = [k for k in aw if s1[k]["state"] == "in_force" or
                     (s1[k]["state"] == "never_commenced" and any(c["to"] == "never_commenced"
                                                                  for c in chg_at.get(k, [])))]
            kept = [k for k in s1 if any(under(x, k) for x in exc)]
            kept_ok = [k for k in kept if (s0.get(k) or {}).get("state", "absent") == s1[k]["state"]]
            c = {"event": e["id"], "certain": e["certain"], "effective": e.get("effective"),
                 "applied": e["id"] in applied, "targets": targets(e), "exceptions": len(exc),
                 "reach_awaiting_before": len(aw), "in_force_on_day": len(ok_in),
                 "excepted_units": len(kept), "excepted_unchanged": len(kept_ok),
                 "in_force_undetermined_on_day": sum(1 for k in reach if not s1[k].get("in_force_determined"))}
            row["commence"].append(c)
            if e["id"] in applied and len(ok_in) != len(aw):
                violations.append({"date": d, "event": e["id"], "what": "a reached awaiting unit is not in force",
                                   "units": sorted(set(aw) - set(ok_in))[:20]})
            if len(kept_ok) != len(kept) and not any(t != e["id"] and x["op"] != "COMMENCE" for x in es
                                                     for t in [x["id"]]):
                violations.append({"date": d, "event": e["id"], "what": "an excepted unit changed lifecycle",
                                   "units": sorted(set(kept) - set(kept_ok))[:20]})
        rows.append(row)
    return rows, violations


def self_test():
    assert steps("§ 53 (2) a)") == ["§ 53", "(2)", "a)"] and steps("") == []
    assert under(None, "§ 1") and under("§ 53", "§ 53 (2)") and not under("§ 5", "§ 53")
    assert not under("§ 53 (2)", "§ 53") and under("fejezet:XVII", "fejezet:XVII")
    print("mt_p22_commencement_check self-test: ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--new")
    ap.add_argument("--old")
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if not (a.new and a.old and a.out):
        ap.error("--new, --old and --out are required")
    a3_engine_config.guard_runs("mt_p22_commencement_check", a.new, a.old)
    cen = census(a.new, a.old)
    rows, viol = boundary(a.new)
    res = {"version": "cik-a3-p22-comm-check/1", "new": a.new, "old": a.old,
           "census": cen, "boundary": rows, "violations": viol,
           "summary": {"grid_dates": len(cen), "lifecycle_changed_unit_dates": sum(c["lifecycle_changed"] for c in cen),
                       "wording_changed_unit_dates": sum(c["wording_changed"] for c in cen),
                       "boundary_dates": len(rows), "violations": len(viol)}}
    json.dump(res, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(res["summary"]))
    sys.exit(1 if viol or res["summary"]["wording_changed_unit_dates"] else 0)


if __name__ == "__main__":
    main()
