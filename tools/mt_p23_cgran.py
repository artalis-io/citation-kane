#!/usr/bin/env python3
"""A3 Phase 2.3 workstream cgran: mode C instruction granularity, the population report.

Compares a pair of new final runs (A, C) with the Phase 2.2 final runs (p22int-A, p22int-C) on the
registered changed population at 2026-12-31 (W5's `population`, the registered rule):
- per-run registered shares (determined / changed and live: a unit determined dead leaves the
  population) and fixed-denominator shares (the units of the reference population determined in
  the new run, over 510 for A and 513 for C);
- the A/C pairs on the units changed and live in A or C, the exclusive sets (popcompare's rule:
  determined or determined dead on one side, undetermined on the other) and the live mismatches;
- for every Phase 2.2 A-only unit: whether the new C determines it and whether C's value equals
  A's (state, existence, text, own text, title, entry into force, children; white space
  compared exactly, a white-space-only difference reported as such). A differing value is a
  finding to report, not to resolve;
- the census of the units both new runs determine, at every main grid date where both determine
  them (W5's `census_ac` fields).

Reads run states, the base and samples of Phase 2 and ledger v2 for the population rule only (no
ledger reaches a run). Never opens evaluation truth.

  mt_p23_cgran.py report --data DATA --a NEW_A --c NEW_C [--ref-a REF_A --ref-c REF_C] --out OUT.json
  mt_p23_cgran.py --self-test
"""
import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

FINAL = "2026-12-31"
DEAD = ("repealed", "absent", "never_commenced")
FORBIDDEN = ("/phase2/readers", "/phase2/score", "/p21/eval", "/eval-dev", "/eval-final", "/p23/heldout",
             "/p23/eval")


def guard(p):
    rp = os.path.realpath(p)
    for f in FORBIDDEN:
        if f in rp:
            sys.exit(f"refused: {p} ({f})")
    return rp


def jlines(path):
    with open(guard(path), encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def state(run, d=FINAL):
    """run: a validated Run (a3_engine_config)"""
    return run.state(d)


def status(unit, s):
    if s is None:
        return "absent"
    if s["state"] in DEAD and s["determined"]:
        return "dead"
    return "det" if (s["own_determined"] if unit.endswith("#title") else s["determined"]) else "undet"


def kids(S, a):
    return sorted(x for x in S if x.startswith(a + " ") and " " not in x[len(a) + 1:].strip()
                  and S[x]["state"] not in DEAD) if a.startswith("§") else None


def value_diff(unit, x, y, SX, SY):
    """The value fields that differ between two determined states of one unit: [(field, a, c)]."""
    title = unit.endswith("#title")
    out = []
    for f in ("state", "existence_determined", "kind"):
        if x.get(f) != y.get(f):
            out.append((f, x.get(f), y.get(f)))
    if not title and x.get("text") != y.get("text"):
        ws = " ".join((x.get("text") or "").split()) == " ".join((y.get("text") or "").split())
        out.append(("text_whitespace_only" if ws else "text", x.get("text"), y.get("text")))
    if x.get("own_determined") and y.get("own_determined"):
        if x.get("own_text") != y.get("own_text"):
            ws = " ".join((x.get("own_text") or "").split()) == " ".join((y.get("own_text") or "").split())
            out.append(("own_text_whitespace_only" if ws else "own_text", x.get("own_text"), y.get("own_text")))
        if x.get("title") != y.get("title"):
            out.append(("title", x.get("title"), y.get("title")))
    if x.get("in_force_determined") and y.get("in_force_determined") and x.get("in_force") != y.get("in_force"):
        out.append(("in_force", x.get("in_force"), y.get("in_force")))
    if x.get("in_force_determined") != y.get("in_force_determined"):
        out.append(("in_force_determined", x.get("in_force_determined"), y.get("in_force_determined")))
    if not title and kids(SX, unit) != kids(SY, unit):
        out.append(("children", kids(SX, unit), kids(SY, unit)))
    return out


def pairs(stA, stC, changed):
    pop = [u for u in changed if changed[u] and (stA[u] in ("det", "undet") or stC[u] in ("det", "undet"))]
    cnt = collections.Counter(f"{stA[u]}|{stC[u]}" for u in pop)
    onlyA = sorted(u for u in pop if stA[u] in ("det", "dead") and stC[u] == "undet")
    onlyC = sorted(u for u in pop if stC[u] in ("det", "dead") and stA[u] == "undet")
    both = sorted(u for u in pop if stA[u] == "det" and stC[u] == "det")
    neither = sorted(set(pop) - set(onlyA) - set(onlyC) - set(both))   # W5's split: the rest
    mism = sorted(u for u in pop if {stA[u], stC[u]} & {"absent"} or (stA[u] == "dead") != (stC[u] == "dead"))
    return {"population": len(pop), "pairs": dict(sorted(cnt.items())), "both": len(both), "only_A": onlyA,
            "only_C": onlyC, "neither": len(neither), "live_mismatch": mism,
            "union": len(both) + len(onlyA) + len(onlyC), "both_units": both}


def shares(stat, changed, ref_pop, fixed_n):
    pop = [u for u in stat if changed[u] and stat[u] in ("det", "undet")]
    k = sum(stat[u] == "det" for u in pop)
    kf = sum(stat[u] == "det" for u in ref_pop)
    return {"registered": [k, len(pop), round(k / len(pop), 4) if pop else None],
            "fixed": [kf, fixed_n, round(kf / fixed_n, 4)]}


def census_common(data, runA, runC, common):
    from mt_phase2_samples import MAIN
    rows, dates = [], collections.Counter()
    for d in MAIN:
        SA, SC_ = state(runA, d), state(runC, d)
        for unit in common:
            a = unit.split("#")[0]
            x, y = SA.get(a), SC_.get(a)
            if x is None and y is None:
                continue
            if x is None or y is None:
                rows.append({"unit": unit, "date": d, "field": "presence", "A": x is not None, "C": y is not None})
                continue
            title = unit.endswith("#title")
            if not ((x["own_determined"] if title else x["determined"]) and
                    (y["own_determined"] if title else y["determined"])):
                continue
            dates[d] += 1
            diffs = value_diff(a if not title else unit, x, y, SA, SC_)
            if x.get("history") != y.get("history"):
                diffs.append(("history", x.get("history"), y.get("history")))
            for f, va, vc in diffs:
                rows.append({"unit": unit, "date": d, "field": f, "A": va, "C": vc})
    by = collections.Counter(r["field"] for r in rows)
    units = collections.defaultdict(set)
    for r in rows:
        units[r["field"]].add(r["unit"])
    value_fields = {k: v for k, v in by.items() if k not in ("history", "text_whitespace_only",
                                                            "own_text_whitespace_only")}
    return {"common_units": len(common), "unit_dates_compared": sum(dates.values()),
            "disagreements_by_field": dict(by), "value_disagreements": sum(value_fields.values()),
            "units_by_field": {k: sorted(v) for k, v in units.items()}, "rows": rows}


def report(data, newA, newC, refA, refC):
    import mt_p23_dep as W5
    S = {"A": state(newA), "C": state(newC), "refA": state(refA), "refC": state(refC)}
    pops = {k: W5.population(data, v)[0] for k, v in S.items()}
    changed = {u: x["changed"] for u, x in pops["A"].items()}
    st = {k: {u: x["status"] for u, x in v.items()} for k, v in pops.items()}
    refpop = {m: [u for u in st["ref" + m] if changed[u] and st["ref" + m][u] in ("det", "undet")] for m in "AC"}
    out = {"version": "cik-a3-p23-cgran-report/1", "final": FINAL,
           "runs": {"A": newA.path, "C": newC.path, "ref_A": refA.path, "ref_C": refC.path},
           "shares": {m: shares(st[m], changed, refpop[m], len(refpop[m])) for m in "AC"},
           "shares_ref": {m: shares(st["ref" + m], changed, refpop[m], len(refpop[m])) for m in "AC"}}
    new, ref = pairs(st["A"], st["C"], changed), pairs(st["refA"], st["refC"], changed)
    out["AvsC"] = {k: v for k, v in new.items() if k != "both_units"}
    out["AvsC_ref"] = {k: v for k, v in ref.items() if k != "both_units"}
    out["exclusive_delta"] = {
        "only_A_left": sorted(set(ref["only_A"]) - set(new["only_A"])),
        "only_A_new": sorted(set(new["only_A"]) - set(ref["only_A"])),
        "only_C_left": sorted(set(ref["only_C"]) - set(new["only_C"])),
        "only_C_new": sorted(set(new["only_C"]) - set(ref["only_C"]))}
    # the Phase 2.2 A-only units: does the new C determine them, with A's value?
    rows = {}
    for u in ref["only_A"]:
        a = u.split("#")[0]
        x, y = S["A"].get(a), S["C"].get(a)
        r = {"A_status": st["A"][u], "C_status_ref": st["refC"][u], "C_status": st["C"][u]}
        if st["C"][u] in ("det", "dead") and st["A"][u] in ("det", "dead") and x and y:
            d = value_diff(u if u.endswith("#title") else a, x, y, S["A"], S["C"])
            r["value_equal"] = not [f for f in d if not f[0].endswith("_whitespace_only")]
            r["differences"] = [{"field": f, "A": va, "C": vc} for f, va, vc in d]
        elif st["C"][u] in ("det", "dead"):
            r["value_equal"] = None
            r["note"] = "A does not determine it in the new run"
        if y is not None:
            r["C_blockers"] = sorted({(b["code"], b.get("event") or b.get("top") or "") for b in y["blockers"]})
        rows[u] = r
    agg = collections.Counter(
        "C determines, value equal" if r.get("value_equal") is True else
        "C determines, value differs" if r.get("value_equal") is False else
        "C determines, A does not" if r.get("C_status") in ("det", "dead") else "C undetermined"
        for r in rows.values())
    out["ref_only_A"] = {"aggregate": dict(agg), "units": rows}
    out["census_common"] = census_common(data, newA, newC, new["both_units"])
    return out


def self_test():
    stA = {"u1": "det", "u2": "det", "u3": "undet", "u4": "undet", "u5": "dead", "u6": "absent"}
    stC = {"u1": "det", "u2": "undet", "u3": "det", "u4": "undet", "u5": "undet", "u6": "undet"}
    ch = {u: True for u in stA}
    p = pairs(stA, stC, ch)
    assert p["both"] == 1 and p["only_A"] == ["u2", "u5"] and p["only_C"] == ["u3"] and p["neither"] == 2, p
    assert p["live_mismatch"] == ["u5", "u6"], p
    sh = shares({"u1": "det", "u2": "undet", "u3": "dead"}, {"u1": True, "u2": True, "u3": True}, ["u1", "u3"], 2)
    assert sh["registered"][:2] == [1, 2] and sh["fixed"][:2] == [1, 2], sh
    x = {"state": "in_force", "determined": True, "text": "a\nb", "own_determined": True, "own_text": "a",
         "title": None, "in_force_determined": True, "in_force": True}
    y = dict(x, text="a b")
    d = value_diff("§ 1", x, y, {"§ 1": x}, {"§ 1": y})
    assert [f[0] for f in d] == ["text_whitespace_only"], d
    assert [f[0] for f in value_diff("§ 1", x, dict(x, text="c"), {}, {})] == ["text"]
    print("mt_p23_cgran: self-test passed")


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("report",))
    ap.add_argument("--data", required=True)
    ap.add_argument("--a", required=True)
    ap.add_argument("--c", required=True)
    ap.add_argument("--ref-a")
    ap.add_argument("--ref-c")
    ap.add_argument("--out", required=True)
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args(argv)
    rf = os.path.join(a.data, "eval/a3/p22/runs-final")
    G = a3_engine_config.guard("mt_p23_cgran", a)
    runs = [G.open(guard(p)) for p in (a.a, a.c, a.ref_a or rf + "/p22int-A", a.ref_c or rf + "/p22int-C")]
    G.ready()
    out = report(a.data, *runs)
    with open(a.out, "w", encoding="utf-8") as f:
        G.dump(out, f, ensure_ascii=False, indent=1)
    print(G.dumps({"shares": out["shares"], "AvsC": {k: (len(v) if isinstance(v, list) else v)
                                                        for k, v in out["AvsC"].items()},
                      "ref_only_A": out["ref_only_A"]["aggregate"],
                      "census_common": {k: out["census_common"][k] for k in
                                        ("common_units", "unit_dates_compared", "disagreements_by_field",
                                         "value_disagreements")}}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
