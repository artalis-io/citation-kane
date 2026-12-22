#!/usr/bin/env python3
"""Experimental A3, Phase 2: the deterministic measures (docs/a3/mt-phase2-preregistration.md §7).

Reads the sealed mode outputs (`modes/<M>/states/DATE.jsonl`), the applied-event lists the
harness writes beside them (`DATE.applied.json`, the provenance input), the base tree, the
samples' universe and ledger v2 (and v1, for sensitivity). Writes one JSON report.

**Ledger operation applied by a mode at D.**
- Mode C: every event of the operation (`ledger:NNN`, `ledger:NNN:sK`) is in D's applied list.
- Modes A and B: the v2 differential row is `applied`, and every event of its record is in D's
  applied list.

**Silent omission at D.** A dated ledger operation with an effective date on or before D that
the mode has not applied, and:
- it is not superseded: no applied ledger operation on the same unit or an ancestor, later by
  date or by printed order on the same date, re-enacts or removes it;
- the nearest unit of its target's chain present in the mode's state at D is determined.

The two undated operations count from their instrument's promulgation.

**Changed-provision (strata).** As the samples: ledger v2 operations effective by the date on
the unit, an ancestor or (for a ledger-inserted unit) a descendant.

**Structural ancestry.** A section's containers (subtitle, chapter, part) come from the base's
document order. An inserted section "N/A" takes N's containers.

  tools/mt_phase2_score.py --phase2 DIR --ledger V2 --ledger-v1 V1 --differential-dir DIFF
      --index INDEX --applied DIR2 --out REPORT.json
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from mt_phase2_samples import MAIN, address, effective  # noqa: E402
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

PAIRS = ["2022-12-31", "2023-01-01", "2012-06-30", "2012-07-01", "2014-03-14", "2014-03-15",
         "2013-07-31", "2013-08-01"]
REMOVE = ("REENACT", "REPEAL", "ANNUL")
RUNS = {}
MISSING = [("2019/100", "2020-01-01"), ("2022/1", "2022-06-01"), ("2026/120", "2026-12-31"),
           ("2026/142", "2026-12-31")]


def load_state(d, mode, date):
    """RUNS[mode]["run"]: a validated Run (a3_engine_config); d is kept for the callers"""
    return RUNS[mode]["run"].state(date)


def containers(base_units):
    """section address -> [subtitle, chapter, part] containing it, by document order.

    Document order is byte order (`spans.text[0]`): the base tree's unit list is nested, not in
    document order (erratum 2026-12-18; alcím:2 at byte 400 is listed before § 1 at byte 152)."""
    cur = {"part": None, "chapter": None, "subtitle": None}
    out = {}
    for u in sorted(base_units, key=lambda u: (u.get("spans") or {}).get("text", [0])[0]):
        k = u["kind"]
        if k == "part":
            cur = {"part": u["address"], "chapter": None, "subtitle": None}
        elif k == "chapter":
            cur["chapter"], cur["subtitle"] = u["address"], None
        elif k == "subtitle":
            cur["subtitle"] = u["address"]
        elif k == "section":
            out[u["address"]] = [x for x in (cur["subtitle"], cur["chapter"], cur["part"]) if x]
    return out


def up(a):
    """The address one level up (paragraph, point, subpoint or numbered point), or None."""
    m = re.match(r"(.*\S)\s+(?:\(\d+[a-z]?\)|[a-z]{1,2}\)|\d+[a-z]?\.)$", a)
    return m.group(1) if m and a.startswith("§") else None


def label_key(a):
    """Sort key of an address's last label: (number, suffix)."""
    m = re.search(r"(?:\((\d+)([a-z]?)\)|(\d+)([a-z]?)\.|([a-z]{1,2})\))$", a)
    if not m:
        return None
    if m.group(1):
        return (int(m.group(1)), m.group(2))
    if m.group(3):
        return (int(m.group(3)), m.group(4))
    w = m.group(5)
    return (sum((ord(c) - 96) * 27 ** (len(w) - 1 - i) for i, c in enumerate(w)), "")


def expand(t, addrs):
    """A target ({"from","to"} ranges expanded over the given addresses with the same parent)."""
    if not isinstance(t, dict):
        return [t]
    f, to = t["from"], t["to"]
    pf = up(f)
    kf, kt = label_key(f), label_key(to)
    if pf is None or kf is None or kt is None:
        return [f, to]
    out = [x for x in addrs if up(x) == pf and label_key(x) is not None and kf <= label_key(x) <= kt]
    return sorted(set(out) | {f, to})


def ancestry(addr, cont):
    a = addr.split("#")[0]
    ch = [a]
    while a.startswith("§") and (p := up(ch[-1])) is not None:
        ch.append(p)
    sec = ch[-1]
    if sec.startswith("§"):
        c = cont.get(sec)
        if c is None:
            m = re.match(r"(§ \d+)/[A-Z]$", sec)
            c = cont.get(m.group(1), []) if m else []
        ch = ch + c
    return ch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase2", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--ledger-v1", required=True)
    ap.add_argument("--differential-dir", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--applied", required=True,
                    help="directory with <run>/DATE.applied.json for the sealed modes")
    ap.add_argument("--run", action="append", default=[],
                    help="an extra run NAME=DIR=KIND (KIND C or a differential name); its "
                         "applied lists are in DIR/states")
    ap.add_argument("--out", required=True)
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    P = a.phase2
    G = a3_engine_config.guard("mt_phase2_score", a)
    RUNS.update({m: {"dir": f"modes/{m}", "kind": k, "applied": os.path.join(a.applied, m)}
                 for m, k in (("A", "frozen-a2c6"), ("B", "phase0"), ("C", "C"))})
    for r in a.run:
        name, d, k = r.split("=")
        RUNS[name] = {"dir": d, "kind": k, "applied": None}
    for m, r in RUNS.items():
        r["run"] = G.open(os.path.join(P, r["dir"]))
        # the sealed modes' applied lists are beside, not in, their runs: read as the run's states
        r["applied_run"] = r["run"] if r["applied"] is None else G.open_states(r["applied"], r["run"].events_path,
                                                                                     unsealed=True)
    G.ready()
    base = json.load(open(os.path.join(P, "base", "mt-base.json")))
    base_addr = {u["address"]: u for u in base["units"]}
    cont = containers(base["units"])
    samples = json.load(open(os.path.join(P, "samples", "samples.json")))
    universe = samples["universe"]
    prom = {}
    for line in open(a.index, encoding="utf-8"):
        x = json.loads(line)
        prom[x["key"]] = x["date"]

    def ledger_ops(path):
        L = json.load(open(path))
        det = {}
        for s in L.get("second_order_reaching", []):
            dm = re.search(r"(\d{4}-\d{2}-\d{2})", s.get("commences") or "")
            if not (dm and s.get("amended_act")):
                continue
            for u in s.get("mt_units") or []:
                m = re.match(r"(\d+(?:/[A-Z])?)\. alcím", u)
                if m:
                    det[(s["amended_act"], "alcím:" + m.group(1))] = dm.group(1)
            sec = re.search(r"(\d+)", s.get("amended") or "")
            if sec:
                det[(s["amended_act"], "§sec" + sec.group(1))] = dm.group(1)
        ops = []
        for n, o in enumerate(L["first_order"]):
            if o["operation"] == "OTHER" or o["instrument"] == "H/2023/AB/8":
                continue
            eff = effective(o, det)
            ops.append({"n": n, "ledger": f"ledger:{n:03d}", "op": o["operation"], "instrument": o["instrument"],
                        "targets": address(o["mt_unit"]), "effective": eff or prom[o["instrument"]],
                        "dated": eff is not None, "key": (o["instrument"], o["mt_unit"],
                                                                  "REENACT" if o["operation"] == "REPLACE_TEXT" and not o.get("old_text") else o["operation"])})
        return ops

    ops2 = ledger_ops(a.ledger)
    ops1 = ledger_ops(a.ledger_v1)

    def strata(unit, d, ops):
        anc = set(ancestry(unit, cont))
        b = unit.split("#")[0]
        ins = unit not in base_addr and not unit.endswith("#title")
        k = 0
        for o in ops:
            if o["dated"] and o["effective"] <= d and any(t in anc or (ins and t.startswith(b + " ")) for t in o["targets"]):
                k += 1
        return k

    events = {}
    for m in RUNS:
        events[m] = {}
        for e in RUNS[m]["run"].events():
            events[m][e["id"]] = e
    diff, diff1 = {}, {}
    for m, r in RUNS.items():
        if r["kind"] != "C":
            diff[m] = json.load(open(os.path.join(a.differential_dir, r["kind"] + ".json")))
            p1 = os.path.join(a.differential_dir, r["kind"] + ".rules2-ledger1.json")
            diff1[m] = json.load(open(p1)) if os.path.exists(p1) else None

    def rec_events(m, rid):
        return [k for k in events[m] if k == rid or k.startswith(rid + ":s")]

    def op_events(m, op, ver):
        """The mode's events that realise a ledger operation, or None if the mode has none
        qualified for it."""
        if RUNS[m]["kind"] == "C":
            if ver == 1:
                cands = [o for o in ops2 if o["key"] == op["key"]]
                if not cands:
                    return None
                op = cands[0]
            return [k for k in events[m] if k == op["ledger"] or k.startswith(op["ledger"] + ":s")]
        if ver == 2:
            r = diff[m]["rows"][op["n"]]
        else:
            rs = [x for x in diff1[m]["rows"] if not x["second_order"] and
                  (x["instrument"], x["mt_unit"]) == op["key"][:2] and
                  (x["operation"] == op["key"][2] or {x["operation"], op["key"][2]} == {"REPLACE_TEXT", "REENACT"})]
            r = next((x for x in rs if x["class"] == "applied"), rs[0] if rs else {"class": None})
        if r["class"] != "applied" or not r.get("record"):
            return None
        return rec_events(m, r["record"]["id"])

    applied_at = {}

    def applied(m, d):
        if (m, d) not in applied_at:
            ids = RUNS[m]["applied_run"].applied(d)
            applied_at[(m, d)] = {k: i for i, k in enumerate(ids)}
        return applied_at[(m, d)]

    def is_applied(m, op, d, ver=2):
        ev = op_events(m, op, ver)
        if not ev:
            return False
        A = applied(m, d)
        return all(k in A for k in ev)

    states = {}

    def state(m, d):
        if (m, d) not in states:
            states[(m, d)] = load_state(P, m, d)
        return states[(m, d)]

    report = {"version": "cik-a3-mt-phase2-score/1", "modes": {}}
    census_dates = sorted(set(MAIN) | set(PAIRS))
    final = "2026-12-31"
    for m in RUNS:
        R = {}
        # 1. Ledger instructions classified.
        if RUNS[m]["kind"] == "C":
            S = state(m, final)
            refused, held = {}, {}
            for u in S.values():
                for b in u["blockers"]:
                    if b["code"] == "refused":
                        refused[b["event"]] = b["refusal"]
            cls = collections.Counter()
            per = {}
            for o in ops2:
                ev = op_events("C", o, 2)
                if all(k in applied(m, final) for k in ev):
                    c = "applied"
                elif any(k in refused for k in ev):
                    c = "refused:" + next(refused[k] for k in ev if k in refused)
                else:
                    blk = [b["code"] for k in ev for b in events[m][k]["blockers"]]
                    c = "uncertain:" + (blk[0] if blk else "inherited")
                cls[c] += 1
                per[o["ledger"]] = c
            ann = RUNS[m]["run"].json("driver.json")["annotations"]
            cls["annotation"] = len(ann)
            R["ledger_classified"] = {"classes": dict(cls), "total": sum(cls.values())}
        else:
            rows = diff[m]["rows"]
            c2 = collections.Counter(r["class"] for r in rows)
            eng = collections.Counter()
            for o in ops2:
                r = rows[o["n"]]
                if r["class"] == "applied":
                    eng["engine_applied" if is_applied(m, o, final) else "engine_not_applied"] += 1
            R["ledger_classified"] = {"classes": dict(c2), "total": sum(c2.values()), "of_applied_class": dict(eng)}
        # 2. Final-date determination.
        S = state(m, final)
        tot = collections.Counter()
        missing_units = []
        for u in universe:
            ad = u["unit"].split("#")[0]
            title = u["unit"].endswith("#title")
            s = S.get(ad)
            if s is None:
                continue
            if s["state"] in ("repealed", "absent", "never_commenced") and s["determined"]:
                continue
            det = s["own_determined"] if title else s["determined"]
            ch = u["chars"] if u["chars"] is not None else len((events["C"].get(next(
                (o["ledger"] for o in ops2 if ad in o["targets"]), ""), {}) or {}).get("new") or "")
            changed = strata(u["unit"], final, ops2) > 0
            for grp in ("all", "changed") if changed else ("all",):
                tot[(grp, "n")] += 1
                tot[(grp, "det")] += det
                tot[(grp, "chars")] += ch
                tot[(grp, "det_chars")] += ch if det else 0
        R["final_determination"] = {g: {"units": tot[(g, "n")], "determined": tot[(g, "det")],
                                        "share": round(tot[(g, "det")] / tot[(g, "n")], 4) if tot[(g, "n")] else None,
                                        "chars": tot[(g, "chars")], "determined_chars": tot[(g, "det_chars")],
                                        "share_chars": round(tot[(g, "det_chars")] / tot[(g, "chars")], 4) if tot[(g, "chars")] else None}
                                    for g in ("all", "changed")}
        # 3. Silent omissions (v2, and v1 for sensitivity).
        for ver, ops in ((2, ops2), (1, ops1)):
            if ver == 1 and RUNS[m]["kind"] != "C" and diff1.get(m) is None:
                R["silent_omissions_v1"] = None
                continue
            breaches = []
            for d in census_dates:
                S = state(m, d)
                A = applied(m, d)
                for o in ops:
                    if o["effective"] > d or is_applied(m, o, d, ver):
                        continue
                    sup = None
                    for o2 in ops:
                        if o2 is o or o2["op"] not in REMOVE or o2["effective"] > d:
                            continue
                        later = (o2["effective"], o2["n"]) > (o["effective"], o["n"]) if o2["effective"] == o["effective"] and o2["instrument"] == o["instrument"] else o2["effective"] > o["effective"]
                        if not later:
                            continue
                        if any(t2 in ancestry(t, cont) for t2 in o2["targets"] for t in o["targets"]) and is_applied(m, o2, d, ver):
                            sup = o2["ledger"]
                            break
                    if sup:
                        continue
                    for t in o["targets"]:
                        near = next((x for x in ancestry(t, cont) if x in S), None)
                        if near is not None and S[near]["determined"]:
                            breaches.append({"date": d, "ledger": o["ledger"], "op": o["op"], "target": t,
                                             "instrument": o["instrument"], "determined_unit": near,
                                             "dated": o["dated"]})
            R[f"silent_omissions_v{ver}"] = {"count": len(breaches),
                                             "operations": len({b["ledger"] for b in breaches}),
                                             "by_date": dict(collections.Counter(b["date"] for b in breaches)),
                                             "items": breaches}
        # 4. Provenance: every applied id resolves to a record or ledger id; every determined
        # unit not in the base was created by an applied event; every determined base unit
        # untouched by applied events keeps its base text.
        prov_fail = []
        for d in MAIN:
            S = state(m, d)
            A = applied(m, d)
            touched = collections.defaultdict(list)
            for k in A:
                e = events[m].get(k)
                if e is None:
                    prov_fail.append({"date": d, "event": k, "why": "unknown_event"})
                    continue
                pv = e.get("provenance") or {}
                if not (pv.get("record") or pv.get("ledger") or pv.get("clause")):
                    prov_fail.append({"date": d, "event": k, "why": "no_source_id"})
                ts = e.get("targets") or ([e["target"]] if e.get("target") is not None else [])
                for t0 in ts:
                    for t in expand(t0, S):
                        touched[re.sub(r"^alcim:", "alcím:", t)].append(k)
            for ad, u in S.items():
                if not u["determined"] or ad == "":
                    continue
                anc = ancestry(ad, cont)
                hit = [k for x in anc for k in touched.get(x, [])] + \
                      [k for x, ks in touched.items() if x.startswith(ad + " ") for k in ks]
                if ad not in base_addr:
                    if not hit:
                        prov_fail.append({"date": d, "unit": ad, "why": "no_creating_event"})
                elif not hit and u["own_text"] is not None and \
                        re.sub(r"\s+", " ", u["own_text"]).strip() != re.sub(r"\s+", " ", base_addr[ad]["text"]).strip():
                    prov_fail.append({"date": d, "unit": ad, "why": "text_without_event"})
        R["provenance"] = {"failures": len(prov_fail), "items": prov_fail[:50]}
        # 5. Temporal ordering.
        A = applied(m, final)
        lid = {}
        for o in ops2:
            for k in (op_events(m, o, 2) or []):
                lid.setdefault(k, o)
        per_unit = collections.defaultdict(list)
        for k, i in A.items():
            o = lid.get(k)
            if o is None:
                continue
            for t in o["targets"]:
                per_unit[t].append((i, o))
        viol = []
        pairs = 0
        for t, lst in per_unit.items():
            lst = sorted(lst, key=lambda x: x[0])
            for x in range(len(lst)):
                for y in range(x + 1, len(lst)):
                    o1, o2 = lst[x][1], lst[y][1]
                    if o1 is o2:
                        continue
                    if o1["effective"] != o2["effective"]:
                        pairs += 1
                        if o1["effective"] > o2["effective"]:
                            viol.append({"unit": t, "first": o1["ledger"], "then": o2["ledger"]})
                    elif o1["instrument"] == o2["instrument"]:
                        pairs += 1
                        if o1["n"] > o2["n"]:
                            viol.append({"unit": t, "first": o1["ledger"], "then": o2["ledger"], "same_date": True})
        R["temporal_ordering"] = {"pairs": pairs, "violations": len(viol), "items": viol}
        # 6. Uncertainty over time.
        ut = {}
        for d in sorted(MAIN + PAIRS):
            S = state(m, d)
            ut[d] = sum(1 for u in S.values() if not u["own_determined"])
        S = state(m, final)
        ivs = [iv for u in S.values() for iv in u["history"]]
        R["uncertainty_over_time"] = {"own_undetermined_by_date": ut, "resolved_intervals": len(ivs),
                                      "resolved_by": dict(collections.Counter(iv["resolved_by"] for iv in ivs).most_common(10))}
        # 7. Surplus (A, B): application-qualified records with no ledger operation.
        if RUNS[m]["kind"] != "C":
            sur = []
            for p in diff[m].get("pipeline_only", []):
                if p.get("level") != "qualified_for_application":
                    continue
                ev = rec_events(m, p["id"])
                vis = []
                for d in census_dates:
                    if all(k in applied(m, d) for k in ev) and ev:
                        vis.append(d)
                sur.append({"record": p["id"], "targets": p["targets"], "operation": p["operation"],
                            "carrier": p["carrier"], "applied_events": ev, "visible_at": vis,
                            "unit_dates": len(vis) * len(p["targets"])})
            R["surplus"] = sur
        # 8. Available corpus labels.
        R["available_corpus"] = [{"missing_issue": i, "conditional_from": d} for i, d in MISSING]
        report["modes"][m] = R
    G.dump(report, a.out, indent=1, ensure_ascii=False)
    for m, R in report["modes"].items():
        print(m, json.dumps({k: (v if k in ("ledger_classified", "final_determination") else
                                 {kk: vv for kk, vv in v.items() if kk != "items"} if isinstance(v, dict) else
                                 [{kk: vv for kk, vv in x.items() if kk in ("operation", "visible_at", "unit_dates")} for x in v] if k == "surplus" else None)
                             for k, v in R.items() if k not in ("available_corpus", "uncertainty_over_time")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
