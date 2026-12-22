#!/usr/bin/env python3
"""A3 Phase 2.3 workstream ws: the unit-level census of an engine change against reference runs.

For each pair NEW=OLD of run directories (the same configuration and inputs, two engines) and
each grid date both have, it compares every unit's state line and classifies each unit whose
line differs:
- `newly_determined`: undetermined in OLD, determined in NEW;
- `newly_undetermined`: determined in OLD, undetermined in NEW (collateral);
- `changed_value`: determined in both with a different value (state, text, own text, title or
  entry into force): must be explained;
- `other`: the same determination and value, other fields differ (blockers, history, status).
It also lists, from NEW's change logs, every change made through a layout-equivalent match
(`"layout": true`, amend-apply A3 Phase 2.3) with the operation's event, and for every text
operation applied in both runs whether it changed the same units at the same dates (a target
span change shows as a text value difference on an applied operation's unit, `changed_value`).
Whether a newly determined value contradicts a destructive or later operation is checked by the
caller against the operations that touch the unit (docs/a3/mt-p23-ws.md).

Reads only run directories (states, change logs, applied lists). No ledger, no evaluation truth.
Python standard library only.

  mt_p23_ws_census.py --pair NEW=OLD [--pair ...] --out OUT.json
  mt_p23_ws_census.py --self-test
"""
import argparse
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

FORBIDDEN = ("/phase2/readers", "/phase2/score", "/p21/eval", "/eval-dev", "/eval-final", "/p23/heldout",
             "/p23/eval", "/mt-ledger/")
VALUE = ("state", "text", "own_text", "title", "in_force")


def guard(p):
    rp = os.path.realpath(p)
    for f in FORBIDDEN:
        if f in rp:
            sys.exit(f"refused: {p} ({f})")
    return rp


def lines(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def dates(run):
    """run: a validated Run (a3_engine_config)"""
    guard(run.path)
    return sorted(d for d in run.state_dates() if len(d) == 10)


def det(u):
    return bool(u and u.get("determined"))


def compare(new, old):
    out = {"dates": [], "units": {}, "layout_changes": [], "counts": {}}
    common = sorted(set(dates(new)) & set(dates(old)))
    out["dates"] = common
    for d in common:
        a = old.state(d)
        b = new.state(d)
        for k in sorted(set(a) | set(b)):
            x, y = a.get(k), b.get(k)
            if x == y:
                continue
            if not det(x) and det(y):
                c = "newly_determined"
            elif det(x) and not det(y):
                c = "newly_undetermined"
            elif det(x) and det(y) and any((x or {}).get(f) != (y or {}).get(f) for f in VALUE):
                c = "changed_value"
            else:
                c = "other"
            fields = sorted(f for f in set(x or {}) | set(y or {}) if (x or {}).get(f) != (y or {}).get(f))
            out["units"].setdefault(k, []).append({"date": d, "class": c, "fields": fields})
        if new.has_state(d, "changes"):
            for ch in new.changes(d):
                if ch.get("layout"):
                    out["layout_changes"].append(dict(ch, run_date=d))
    seen, lay = set(), []
    for ch in out["layout_changes"]:
        key = (ch["address"], ch["event"], ch["date"])
        if key not in seen:
            seen.add(key)
            lay.append({k: ch[k] for k in ("address", "event", "op", "date", "text", "title")})
    out["layout_changes"] = lay
    cnt = {}
    for k, v in out["units"].items():
        for c in {x["class"] for x in v}:
            cnt.setdefault(c, []).append(k)
    out["counts"] = {c: len(v) for c, v in sorted(cnt.items())}
    out["by_class"] = {c: sorted(v) for c, v in sorted(cnt.items())}
    last = common[-1] if common else None
    out["final_date"] = last
    out["final"] = {k: [x for x in v if x["date"] == last] for k, v in out["units"].items()
                    if any(x["date"] == last for x in v)}
    return out


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", action="append", required=True)
    ap.add_argument("--out", required=True)
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args(argv)
    G = a3_engine_config.guard("mt_p23_ws_census", a)
    pairs = [(p.split("=", 1)[0], p.split("=", 1)[1]) for p in a.pair]
    runs = [(new, old, G.open(guard(new)), G.open(guard(old))) for new, old in pairs]
    G.ready()
    res = {}
    for new, old, rn, ro in runs:
        res[os.path.basename(new.rstrip("/")) + "=" + os.path.basename(old.rstrip("/"))] = compare(rn, ro)
    with open(a.out, "w", encoding="utf-8") as f:
        G.dump(res, f, ensure_ascii=False, indent=1)
    for k, v in res.items():
        print(k, json.dumps(v["counts"]), "layout changes", len(v["layout_changes"]))


def self_test():
    with tempfile.TemporaryDirectory() as t:
        G = a3_engine_config.guard("mt_p23_ws_census self-test", a3_engine_config.fixture_args())

        def mk(name, units, changes):
            return G.open(a3_engine_config.make_run(os.path.join(t, name), units={"2020-01-01": units},
                                                    changes={"2020-01-01": changes}))
        old = mk("old", [{"address": "§ 1", "determined": False, "text": None},
                         {"address": "§ 2", "determined": True, "text": "a"},
                         {"address": "§ 3", "determined": True, "text": "b"},
                         {"address": "§ 4", "determined": True, "text": "c", "blockers": []}], [])
        new = mk("new", [{"address": "§ 1", "determined": True, "text": "x"},
                         {"address": "§ 2", "determined": False, "text": None},
                         {"address": "§ 3", "determined": True, "text": "B"},
                         {"address": "§ 4", "determined": True, "text": "c", "blockers": [1]}],
                 [{"address": "§ 1", "event": "e", "op": "REPLACE_TEXT", "date": "2020-01-01", "text": True,
                   "title": False, "layout": True}])
        r = compare(new, old)
        want = {"newly_determined": 1, "newly_undetermined": 1, "changed_value": 1, "other": 1}
        ok = r["counts"] == want and len(r["layout_changes"]) == 1
        print("mt_p23_ws_census self-test:", "pass" if ok else f"FAIL {r['counts']}")
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
