#!/usr/bin/env python3
"""Experimental A3, Phase 2.1: the blocker dependency graph of an automatic mode, and the
marginal downstream recovery of each blocker, by counterfactual engine runs.

**Isolation.** Reads only a mode's event file (modes A and B: `tools/mt_reconstruct_auto.py`'s
output), the base tree and the engine. Refuses any input or output under the reference ledger
(`mt-ledger`), the Phase 2 readers or scores, or the Phase 2.1 evaluation (`p21/eval`): this is
the automatic path, and reader answers are evaluation truth.

**Roots.** A root blocker is an uncertain event of the event file (a record held below
application, or an unresolved time). Events of one instruction are one root (the engine applies
an instruction all or nothing, so making one record certain while a sibling stays held changes
nothing). Each root carries the blocker classes its evidence names:

| Class | Evidence |
| --- | --- |
| `time` | `pre_target_commencement`, `pre_time`, the verifier's time not confirmed, no effective date |
| `instruction` | the inventory (`pre_inv_*`), `pre_instruction`, `pre_group` |
| `payload` | `pre_payload_repair`, `pre_payload_join`, `pre_semantics` |
| `identity` | no identity witness, a refused record (`held:refused`), the verifier's address not confirmed |
| `source` | `pre_source` |

**Counterfactual.** "Resolving" a root makes its events `certain: true` with no blockers and
nothing else; an event with no effective date cannot be resolved (no date is invented). The
engine is run on the base and the modified events at the dates given (`--dates`), and compared
with the unmodified run: unit-dates newly determined and newly undetermined, events newly
applied, `uncertain_input` events released. A class is resolved alone by resolving exactly the
roots whose classes are a subset of it; a root with any other class stays held.

**Dependency graph.** Nodes: roots, events held as `uncertain_input`, and unit-dates. Edges:
- static, from the states: a unit-date names a root (`held`, `time_unresolved`) or an event
  (`uncertain_input`, `refused`, `same_date_conflict`) among its blockers;
- counterfactual: resolving root R alone releases event X (X applied) or determines unit-date
  (u, d). An event that no single root releases, but a set does, is listed with the set.

**Greedy (lazy).** From the unmodified run, repeatedly resolve the root with the largest marginal
gain in determined unit-dates net of losses (ties: the root's id). A root's bound is its last
measured gain; the top bounds are re-measured against the current set by engine runs, and a root
is taken only on a fresh measurement at least every other bound. When no root gains, every
remaining root is re-measured once against the current set (a root may gain only together with
another) before stopping. The cumulative curve is the measured gain after each step.

  tools/mt_p21_mth_blockers.py --engine build/amend-apply --base BASE.json --events EVENTS.jsonl
      --dates DATES.txt --out DIR [--jobs N] [--focus INSTRUMENT] [--greedy-rounds N] [--legacy-run REASON]

EVENTS.jsonl is a run's events, read through the run validator (tools/a3_engine_config.py,
docs/a3/mt-p23-guard.md); every counterfactual engine run is read back through it too.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

TIME = {"pre_target_commencement", "pre_time"}
INSTRUCTION = {"pre_inv_unresolved", "pre_inv_missing", "pre_inv_surplus", "pre_instruction",
               "pre_group"}
PAYLOAD = {"pre_payload_repair", "pre_payload_join", "pre_semantics"}
SOURCE = {"pre_source"}
FORBIDDEN = ("/mt-ledger", "/phase2/readers", "/phase2/score", "/p21/eval")


def guard(path):
    p = os.path.realpath(path)
    for f in FORBIDDEN:
        if f in p:
            sys.exit(f"refused: {path} is outside the automatic path ({f})")
    return p


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def classes(e):
    """the blocker classes an uncertain event's evidence names"""
    out = set()
    if e.get("effective") is None:
        out.add("time")
    for b in e.get("blockers") or []:
        ev = b.get("evidence") or {}
        if b["code"] == "time_unresolved":
            out.add("time")
        if b["code"] == "held:refused":
            out.add("identity")
        if b["code"] == "uncovered_formula":
            out.add("instruction")
        bits = set(ev.get("all") or []) | set(ev.get("reasons") or [])
        if "no_witness" in bits or "target_unestablished" in bits:
            out.add("identity")
        if bits & TIME:
            out.add("time")
        if bits & INSTRUCTION:
            out.add("instruction")
        if bits & PAYLOAD:
            out.add("payload")
        if bits & SOURCE:
            out.add("source")
        v = ev.get("verify") or {}
        if v.get("time") not in (None, "confirmed"):
            out.add("time")
        if v.get("address") not in (None, "confirmed"):
            out.add("identity")
    return out


def run_engine(G, cfg, engine, base, events, dates, keep=None):
    """run the engine on the events; return the summary of its states (read back through the
    validator: the record of these events and this engine)"""
    d = tempfile.mkdtemp(prefix="cik-mth-")
    try:
        ef = a3_engine_config.layout(d).events
        with open(ef, "w", encoding="utf-8") as f:
            for e in events:
                f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
        args = [engine, "--base", base, "--events", ef, "--out", os.path.join(d, "s")]
        for x in dates:
            args += ["--date", x]
        r = subprocess.run(args, capture_output=True)
        if r.returncode:
            raise RuntimeError(r.stderr.decode("utf-8", "replace"))
        out = G.open_states(os.path.join(d, "s"), ef, engine=cfg, unsealed=True)
        s = {"det": {}, "exists": {}, "applied": {}, "uinput": {}, "static": {}}
        for x in dates:
            det, ex, ui, st = [], [], set(), {}
            for u in out.units(x):
                ex.append(u["address"])
                if u["determined"]:
                    det.append(u["address"])
                bl = []
                for b in u["blockers"]:
                    if b["code"] == "uncertain_input":
                        ui.add(b["event"])
                    bl.append([b["code"], b.get("event")])
                if bl:
                    st[u["address"]] = bl
            s["det"][x] = det
            s["exists"][x] = ex
            s["uinput"][x] = sorted(ui)
            s["static"][x] = st
            s["applied"][x] = out.applied(x)
        if keep:
            if os.path.exists(keep):
                shutil.rmtree(keep)
            shutil.copytree(os.path.join(d, "s"), keep)
        return s
    finally:
        shutil.rmtree(d)


def resolve(events, ids):
    out = []
    for e in events:
        if e["id"] in ids and e.get("effective") is not None:
            e = dict(e, certain=True, blockers=[])
        out.append(e)
    return out


def delta(base, s, dates):
    gain = sorted([a, x] for x in dates for a in set(s["det"][x]) - set(base["det"][x]))
    loss = sorted([a, x] for x in dates for a in set(base["det"][x]) - set(s["det"][x]))
    last = dates[-1]
    app = sorted(set(s["applied"][last]) - set(base["applied"][last]))
    unapp = sorted(set(base["applied"][last]) - set(s["applied"][last]))
    released = sorted(set().union(*[set(base["uinput"][x]) for x in dates])
                      - set().union(*[set(s["uinput"][x]) for x in dates]))
    units = {x: len(set(s["det"][x]) - set(base["det"][x])) for x in dates}
    return {"gain": gain, "loss": loss, "n_gain": len(gain), "n_loss": len(loss),
            "net": len(gain) - len(loss), "units_by_date": units,
            "newly_applied": app, "newly_unapplied": unapp, "released_uncertain_input": released}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--events", required=True)
    ap.add_argument("--dates", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--focus", default="TV/2012/86")
    ap.add_argument("--greedy-rounds", type=int, default=100)
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    for p in (a.engine, a.base, a.events, a.dates, a.out):
        guard(p)
    G = a3_engine_config.guard("mt_p21_mth_blockers", a)
    run = G.open_events(a.events)
    G.ready()
    cfg = a3_engine_config.engine_config(a.engine)
    os.makedirs(a.out, exist_ok=True)
    dates = [x.strip() for x in open(a.dates) if x.strip()]
    events = run.events()
    roots = {}
    for e in events:
        if not e["certain"]:
            roots.setdefault(e["instruction"], []).append(e)
    rinfo = {}
    for k, es in sorted(roots.items()):
        cl = set()
        for e in es:
            cl |= classes(e)
        rinfo[k] = {"events": [e["id"] for e in es], "instrument": es[0]["instrument"],
                    "carrier": (es[0].get("provenance") or {}).get("carrier"),
                    "targets": [t for e in es for t in (e.get("targets") or [e.get("target")])],
                    "pre_commencement": any(e.get("pre_commencement") for e in es),
                    "effective": sorted({str(e.get("effective")) for e in es}),
                    "resolvable": all(e.get("effective") is not None for e in es),
                    "classes": sorted(cl),
                    "reasons": sorted({r for e in es for b in e["blockers"]
                                       for r in ((b.get("evidence") or {}).get("all") or [])}),
                    "verify": [(b.get("evidence") or {}).get("verify") for e in es
                               for b in e["blockers"] if (b.get("evidence") or {}).get("verify")][:1]}
    ex = cf.ThreadPoolExecutor(a.jobs)
    base = run_engine(G, cfg, a.engine, a.base, events, dates, keep=os.path.join(a.out, "baseline-states"))

    def cf_run(ids):
        return delta(base, run_engine(G, cfg, a.engine, a.base, resolve(events, ids), dates), dates)

    # single roots
    keys = sorted(rinfo)
    single = dict(zip(keys, ex.map(lambda k: cf_run(set(rinfo[k]["events"])), keys)))
    # classes alone, and the focus instrument's pre-commencement changes by class sets
    allc = sorted({c for r in rinfo.values() for c in r["classes"]})
    scen = {}
    for c in allc:
        scen["class:" + c] = {k for k, r in rinfo.items() if set(r["classes"]) <= {c}}
    focus_pre = {k for k, r in rinfo.items() if r["instrument"] == a.focus and r["pre_commencement"]}
    for name, cs in (("time", {"time"}), ("time+instruction", {"time", "instruction"}),
                     ("time+instruction+payload", {"time", "instruction", "payload"})):
        scen[f"focus_pre:{name}"] = {k for k in focus_pre if set(rinfo[k]["classes"]) <= cs}
    scen["focus_pre:all"] = set(focus_pre)
    scen["all_resolvable"] = {k for k, r in rinfo.items() if r["resolvable"]}
    names = sorted(scen)
    sres = dict(zip(names, ex.map(
        lambda n: cf_run({i for k in scen[n] for i in rinfo[k]["events"]}), names)))
    print(json.dumps({"singles": len(keys), "scenarios": len(names)}), flush=True)
    # lazy greedy: each candidate's bound is its last measured marginal gain (alone, at first);
    # the top bounds are re-measured against the current set, and the best is taken when its
    # fresh gain is at least every other bound. When nothing gains, every remaining root is
    # measured once more (a root may gain only together with another) before stopping.
    chosen, cur, curve = [], set(), []
    prev = 0
    resolvable = [k for k in keys if rinfo[k]["resolvable"]]
    bound = {k: single[k]["net"] for k in resolvable}
    fresh = {}
    swept = False
    while len(chosen) < a.greedy_rounds and bound:
        order = sorted(bound, key=lambda k: (-bound[k], k))
        top = [k for k in order if k not in fresh][:a.jobs]
        if top:
            res = dict(zip(top, ex.map(
                lambda k: cf_run({i for j in cur | {k} for i in rinfo[j]["events"]}), top)))
            for k in top:
                fresh[k] = res[k]
                bound[k] = res[k]["net"] - prev
        order = sorted(bound, key=lambda k: (-bound[k], k))
        best = order[0]
        if best not in fresh:
            continue  # its bound is stale: measure it
        if bound[best] <= 0:
            if swept:
                break
            swept = True
            stale = [k for k in bound if k not in fresh]
            res = dict(zip(stale, ex.map(
                lambda k: cf_run({i for j in cur | {k} for i in rinfo[j]["events"]}), stale)))
            for k in stale:
                fresh[k] = res[k]
                bound[k] = res[k]["net"] - prev
            if max(bound.values()) <= 0:
                break
            continue
        r = fresh[best]
        g = r["net"] - prev
        chosen.append(best)
        cur.add(best)
        del bound[best]
        fresh = {}
        swept = False
        curve.append({"step": len(chosen), "root": best, "carrier": rinfo[best]["carrier"],
                      "targets": rinfo[best]["targets"], "classes": rinfo[best]["classes"],
                      "marginal": g, "cumulative": r["net"], "cumulative_gain": r["n_gain"],
                      "cumulative_loss": r["n_loss"],
                      "cumulative_units_last": r["units_by_date"][dates[-1]],
                      "released": len(r["released_uncertain_input"])})
        print(json.dumps(curve[-1], ensure_ascii=False), flush=True)
        prev = r["net"]
    # dependency graph
    base_ui = sorted(set().union(*[set(base["uinput"][x]) for x in dates]))
    by_event = {e["id"]: e for e in events}
    released_by = {x: [k for k in keys if x in single[k]["released_uncertain_input"]] for x in base_ui}
    multi = {}
    for x, ks in released_by.items():
        if not ks:
            multi[x] = [n for n in names if x in sres[n]["released_uncertain_input"]]
    graph = {"roots": rinfo,
             "uncertain_input_events": {x: {"instrument": by_event[x]["instrument"],
                                            "carrier": (by_event[x].get("provenance") or {}).get("carrier"),
                                            "targets": by_event[x].get("targets") or [by_event[x].get("target")],
                                            "op": by_event[x]["op"], "effective": by_event[x]["effective"],
                                            "released_by_single_root": released_by[x],
                                            "released_only_by_scenarios": multi.get(x)}
                                        for x in base_ui},
             "static_edges": base["static"]}
    with open(os.path.join(a.out, "graph.json"), "w") as f:
        G.dump(graph, f, ensure_ascii=False, indent=1, sort_keys=True)
    report = {"version": "cik-a3-p21-mth-blockers/1", "dates": dates,
              "inputs": {k: {"path": os.path.realpath(p), "sha256": sha(p)}
                         for k, p in (("engine", a.engine), ("base", a.base), ("events", a.events),
                                      ("dates", a.dates))},
              "baseline": {"determined_by_date": {x: len(base["det"][x]) for x in dates},
                           "exists_by_date": {x: len(base["exists"][x]) for x in dates},
                           "applied_last": len(base["applied"][dates[-1]]),
                           "uncertain_input_events": len(base_ui)},
              "single": {k: dict(single[k], gain=None, loss=single[k]["loss"]) for k in keys},
              "single_gain_unit_dates": {k: single[k]["gain"] for k in keys if single[k]["gain"]},
              "scenarios": {n: dict(sres[n], roots=sorted(scen[n])) for n in names},
              "greedy": curve}
    with open(os.path.join(a.out, "report.json"), "w") as f:
        G.dump(report, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(json.dumps({"roots": len(keys), "uncertain_input": len(base_ui), "greedy_steps": len(curve),
                      "greedy_total": prev}))


if __name__ == "__main__":
    main()
