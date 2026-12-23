#!/usr/bin/env python3
"""A3 Phase 2.2 integration: end-to-end regression for TV/2012/86 (Mth.) § 15 (1).

§ 15 (1) is a transitional rule ("A kollektív szerződés – ha … az Mt. 276. § (2)–(3) bekezdése
alapján nem jogosult … – … hatályát veszti"); the frozen pipeline read it as two REPEALs of Mt.
§ 276 (2) and § 276 (3). In the corrected cumulative runs two mechanisms keep them out, each on
its own: Phase 0b (the destructive verb's subject is not the Mt. unit: the records are refused,
the events held) and the Mth. inventory's gate (the provision is transitional: the events are
inert, never scheduled; cik_ap_inv_gate, Lean nondestructive_class_inert).

For each run directory (base.json, events.jsonl, states/ with *.applied.json):
- `as run`: no § 15 (1) event is in any applied list at any date (mode C: there is none);
- counterfactuals, rerun with the run's engine on its base and dates:
    others-certain  every other event on § 276 made certain (its holds removed: the 85. § (39)
                    re-enactment, the H/2023/AB/22 text annulment, ...); § 15 (1) as run
    no-phase0b      as others-certain, and the § 15 (1) events made certain too (Phase 0b
                    removed): the inventory gate alone must stop them
    no-inventory    as others-certain, and the § 15 (1) events' inventory removed: Phase 0b
                    alone must stop them (held, never applied)
    neither         both removed: the events must apply (the regression is not vacuous)
Exits 1 if any expectation fails. Reads no truth, no ledger.

  a3_p22_regress_15_1.py --engine AMEND_APPLY --dates FILE --run DIR [--run DIR ...] --out OUT.json
                         [--legacy-run REASON]

Runs are read through the run validator (tools/a3_engine_config.py, docs/a3/mt-p23-guard.md), with
the engine: a run made by another engine binary is refused as stale. The reruns are read back
through the same validator (their configuration record against their events and the engine).
"""
import argparse
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

MTH = "TV/2012/86"


def targets(e):
    out = []
    for t in e.get("targets") or [e.get("target")]:
        out.append(t["from"] if isinstance(t, dict) else t)
    return [t for t in out if t is not None]


def is_15_1(e):
    if e.get("instrument") != MTH:
        return False
    carrier = (e.get("provenance") or {}).get("carrier") or ""
    return carrier.endswith("§ 15 (1)") or (e.get("inventory") or {}).get("provision") == "15 (1)"


def on_276(e):
    return any(t == "§ 276" or t.startswith("§ 276 ") for t in targets(e))


def applied_ids(run):
    """run: a validated Run (a3_engine_config)"""
    ids = set()
    for d in run.dates():
        ids |= set(run.applied(d))
    return ids


def rerun(G, engine, cfg, base, events, dates):
    d = tempfile.mkdtemp(prefix="cik-15-1-")
    L = a3_engine_config.layout(d)
    ev = L.events
    with open(ev, "w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    os.makedirs(L.states)
    r = subprocess.run([engine, "--base", base, "--events", ev, "--out", L.states,
                        "--dates", dates], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"a3_p22_regress_15_1: engine failed: {r.stderr[-1000:]}")
    out = G.open_states(L.states, ev, engine=cfg, unsealed=True)
    ids = applied_ids(out)
    units = out.state(out.state_dates()[-1])
    shutil.rmtree(d)
    return ids, {a: (units[a]["state"], units[a]["determined"]) for a in ("§ 276 (2)", "§ 276 (3)") if a in units}


def certain(e):
    e = copy.deepcopy(e)
    e["certain"] = True
    e["blockers"] = []
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--dates", required=True)
    ap.add_argument("--run", action="append", required=True)
    ap.add_argument("--out", required=True)
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    for p in a.run:
        if "/mt-ledger" in os.path.realpath(p) or "/readers" in os.path.realpath(p):
            sys.exit(f"refused: {p}")
    G = a3_engine_config.guard("a3_p22_regress_15_1", a)
    runs = [(run, G.open(run, engine=a.engine)) for run in a.run]
    G.ready()
    cfg = a3_engine_config.engine_config(a.engine)
    rep, ok = {"version": "cik-a3-p22-regress-15-1/1", "runs": {}}, True
    for run, R_ in runs:
        evs = R_.events()
        mine = [e for e in evs if is_15_1(e)]
        others = [e for e in evs if on_276(e) and not is_15_1(e)]
        R = {"events_15_1": [{"id": e["id"], "op": e["op"], "targets": targets(e), "certain": e["certain"],
                              "blockers": [b["code"] for b in e.get("blockers") or []],
                              "refusal": [r for b in e.get("blockers") or [] for r in (b.get("evidence") or {}).get("refusal") or []],
                              "inventory": (e.get("inventory") or {}).get("class")} for e in mine],
             "other_events_on_276": [{"id": e["id"], "op": e["op"], "targets": targets(e), "certain": e["certain"],
                                      "inventory": (e.get("inventory") or {}).get("provision")} for e in others]}
        ids = {e["id"] for e in mine}
        as_run = applied_ids(R_)
        R["as_run_applied"] = sorted(ids & as_run)
        ok &= not (ids & as_run)
        if mine:
            base = R_.file("base.json")

            def variant(cert15, inv15):
                out = []
                for e in evs:
                    if e["id"] in ids:
                        e = certain(e) if cert15 else copy.deepcopy(e)
                        if not inv15:
                            e.pop("inventory", None)
                    elif on_276(e):
                        e = certain(e)
                    out.append(e)
                return out

            cases = {"others-certain": (False, True, False), "no-phase0b": (True, True, False),
                     "no-inventory": (False, False, False), "neither": (True, False, True)}
            for name, (c15, i15, expect_applied) in cases.items():
                got, units = rerun(G, a.engine, cfg, base, variant(c15, i15), a.dates)
                hit = sorted(ids & got)
                good = bool(hit) == expect_applied and (not expect_applied or len(hit) == len(ids))
                stopped_by = None if expect_applied else \
                    ("Phase 0b and the inventory gate" if name == "others-certain" else
                     "the inventory gate (inert)" if name == "no-phase0b" else "Phase 0b (held, refused)")
                R[name] = {"applied_15_1": hit, "expect_applied": expect_applied, "ok": good,
                           "stopped_by": stopped_by, "units_at_last_date": units}
                ok &= good
        rep["runs"][os.path.basename(run.rstrip("/"))] = R
        print(os.path.basename(run.rstrip("/")), json.dumps({k: (v.get("ok"), v.get("applied_15_1")) if isinstance(v, dict) else v
                                                              for k, v in R.items() if k not in ("events_15_1", "other_events_on_276")}))
    rep["ok"] = ok
    G.dump(rep, a.out, indent=1, ensure_ascii=False)
    print("a3_p22_regress_15_1:", "pass" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
