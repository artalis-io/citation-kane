#!/usr/bin/env python3
"""Experimental A3, Phase 2.1: development evaluation of correction runs against their baselines.

**Development truth.** The Phase 2 readers' adjudicated answers. They are development data now:
every correction was designed after their findings were known (plan §2).

**Items.** Every Phase 2 reading of a unit at a date: U, P and F. The U items are those the U
sample used, re-weighted as registered. T compares a run's payloads.

**State of an item in a run:**
- **correct:** the run determines the unit and its text equals the truth;
- **wrong:** determined with another text; or absent while its nearest present ancestor is
  determined; or present and determined although the truth says the unit does not exist;
- **uncertain:** otherwise.

**Transitions** from the baseline run (frozen A, B or C) to the correction run:

| Transition | Meaning |
| --- | --- |
| wrong → correct | repair |
| wrong → uncertain | containment |
| uncertain → correct | coverage recovery |
| correct → uncertain | collateral loss |
| correct → wrong | regression |
| uncertain → wrong | unsafe recovery |

**Reported:**
- the matrix over the U items and over all reading items;
- the U unflagged-incorrect rate (Hajek, cluster bootstrap, Wilson), all and changed;
- determination at the final date and at the corpus cutoff (2026-12-12);
- the census summary, if the run directory has one.

**Kept separate:** local determination, which is relative to the available corpus, and corpus
completeness. The latter is the missing-issue labels, reported unchanged.

  tools/mt_p21_eval.py --phase2 DIR --runs NAME=DIR[=BASELINE] ... --out REPORT.json
"""
import argparse
import collections
import glob
import json
import math
import os
import random
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(__file__))
from mt_phase2_samples import SEED, U_ALLOC  # noqa: E402
from mt_phase2_score import ancestry, containers  # noqa: E402
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

STATES = ("correct", "wrong", "uncertain")
NAMES = {("wrong", "correct"): "repair", ("wrong", "uncertain"): "containment",
         ("uncertain", "correct"): "coverage_recovery", ("correct", "uncertain"): "collateral_loss",
         ("correct", "wrong"): "regression", ("uncertain", "wrong"): "unsafe_recovery"}
CUTOFF, FINAL = "2026-12-12", "2026-12-31"


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s or "").replace("­", "")).strip()


def wilson(k, n, z=1.96):
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - r) / d, 4), round((c + r) / d, 4)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase2", required=True)
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    P = a.phase2
    G = a3_engine_config.guard("mt_p21_eval", a)
    opened = {}
    for r in a.runs:
        d = r.split("=")[1]
        d = d if os.path.isabs(d) else os.path.join(P, d)
        opened[d] = G.open(d)
    G.ready()
    key = json.load(open(os.path.join(P, "readers", "key.json")))
    S = json.load(open(os.path.join(P, "samples", "samples.json")))
    base = json.load(open(os.path.join(P, "base", "mt-base.json")))
    cont = containers(base["units"])
    truth = {}
    for d in ("answers", "third"):
        for f in glob.glob(os.path.join(P, "readers", d, "*.json")):
            for it in json.load(open(f))["items"]:
                truth[it["item"]] = {"exists": it.get("exists"),
                                     "text": norm(it.get("text")) if it.get("exists") is True else None}
    items = [k for k in key["items"] if k["task"] in ("unit_at_date", "promulgated_text") and k["item"] in truth
             and truth[k["item"]]["exists"] in (True, False)]
    used = {}
    for s in U_ALLOC:
        lst = []
        for k in sorted((k for k in key["items"] for x in k["samples"] if x["sample"] == "U" and x["stratum"] == s),
                        key=lambda k: next(x["rank"] for x in k["samples"] if x["sample"] == "U" and x["stratum"] == s)):
            t = truth.get(k["item"])
            if t and t["exists"] is True:
                lst.append(k["item"])
            if len(lst) == U_ALLOC[s]:
                break
        used[s] = lst
    ustr = {i: s for s, l in used.items() for i in l}
    frame = {s: S["U"][s]["frame_size"] for s in U_ALLOC}
    runs = []
    for r in a.runs:
        p = r.split("=")
        runs.append({"name": p[0], "dir": p[1], "baseline": p[2] if len(p) > 2 else None})
    cache = {}

    def state(rdir, d):
        if (rdir, d) not in cache:
            run = opened[rdir]
            cache[(rdir, d)] = run.state(d) if run.has_state(d) else None
        return cache[(rdir, d)]

    def judge(rdir, k):
        d = k["date"] or "2012-01-06"
        st = state(rdir, d)
        if st is None:
            return None
        t = truth[k["item"]]
        ad = k["unit"].split("#")[0]
        title = k["unit"].endswith("#title")
        u = st.get(ad)
        live = u is not None and u["state"] not in ("repealed", "absent", "never_commenced")
        det = u is not None and (u["own_determined"] if title else u["determined"])
        if t["exists"] is False:
            if u is not None and live and det:
                return "wrong"
            return "correct" if (u is None or not live) and (u is None or u["determined"]) else "uncertain"
        if u is not None and not det:
            return "uncertain"
        if u is None or not live:
            near = next((x for x in ancestry(ad, cont)[1:] if x in st), None)
            return "wrong" if near is not None and st[near]["determined"] else "uncertain"
        txt = norm(u["title"] if title else u["text"])
        return "correct" if txt == t["text"] else "wrong"

    rep = {"version": "cik-a3-p21-eval/1", "truth_items": len(items), "U_used": {s: len(v) for s, v in used.items()},
           "runs": {}}
    verdicts = {}
    for r in runs:
        rdir = r["dir"] if os.path.isabs(r["dir"]) else os.path.join(P, r["dir"])
        v = {k["item"]: judge(rdir, k) for k in items}
        verdicts[r["name"]] = v
        R = {"dir": rdir, "all_items": {s: sum(x == s for x in v.values()) for s in STATES},
             "wrong_items_all": sorted(i for i, x in v.items() if x == "wrong")}
        rows = [(i, ustr[i], v.get(i)) for i in ustr if v.get(i)]
        sec = {k["item"]: re.match(r"(§ \d+(?:/[A-Z])?|\S+)", k["unit"]).group(1) for k in key["items"]}
        for grp, strata in (("all", ("S0", "S1", "S2")), ("changed", ("S1", "S2"))):
            rs = [x for x in rows if x[1] in strata]
            w = {s: frame[s] / max(1, len(used[s])) for s in strata}

            def est(rr):
                num = sum(w[s] for _, s, x in rr if x == "wrong")
                den = sum(w[s] for _, s, x in rr if x != "uncertain")
                return num / den if den else 0.0
            by = collections.defaultdict(list)
            for x in rs:
                by[sec[x[0]]].append(x)
            secs = sorted(by)
            rng = random.Random(SEED + "boot")
            boots = sorted(est([x for s_ in (rng.choice(secs) for _ in secs) for x in by[s_]]) for _ in range(2000))
            inc = sum(x == "wrong" for _, _, x in rs)
            det = sum(x != "uncertain" for _, _, x in rs)
            R["U_" + grp] = {"items": len(rs), "determined": det, "wrong": inc, "hajek": round(est(rs), 4),
                             "upper95": round(boots[int(0.95 * len(boots))], 4), "wilson": wilson(inc, det),
                             "wrong_items": sorted(i for i, _, x in rs if x == "wrong")}
        for d in (CUTOFF, FINAL):
            st = state(rdir, d)
            if st:
                n = sum(1 for u in st.values() if u["state"] not in ("repealed", "absent", "never_commenced"))
                dd = sum(1 for u in st.values() if u["state"] not in ("repealed", "absent", "never_commenced")
                         and u["determined"])
                R["determination_" + d] = {"live_units": n, "determined": dd, "share": round(dd / n, 4) if n else None}
        cf = opened[rdir].glob("census*.json")
        if cf:
            c = json.load(open(cf[0]))
            R["census"] = c.get("summary") or {k: v for k, v in c.items() if isinstance(v, (int, float, dict))}
        rep["runs"][r["name"]] = R
    for r in runs:
        if not r["baseline"]:
            continue
        b, v = verdicts[r["baseline"]], verdicts[r["name"]]
        for scope, ids in (("U", list(ustr)), ("all", [k["item"] for k in items])):
            m = collections.Counter((b.get(i), v.get(i)) for i in ids if b.get(i) and v.get(i))
            rep["runs"][r["name"]]["transitions_" + scope] = {
                "baseline": r["baseline"], "matrix": {f"{x}->{y}": m[(x, y)] for x in STATES for y in STATES},
                **{NAMES[k]: m[k] for k in NAMES},
                "unsafe_recovery_items": sorted(i for i in ids if (b.get(i), v.get(i)) == ("uncertain", "wrong")),
                "regression_items": sorted(i for i in ids if (b.get(i), v.get(i)) == ("correct", "wrong"))}
    rep["completeness"] = {"conditional_from": {"2019/100": "2020-01-01", "2022/1": "2022-06-01",
                                                "2026/120": FINAL, "2026/142": FINAL},
                           "note": "local determination is relative to the available corpus; unchanged by any correction"}
    G.dump(rep, a.out, ensure_ascii=False, indent=1)
    for n, R in rep["runs"].items():
        t = R.get("transitions_U", {})
        print(n, "U changed:", {k: R["U_changed"][k] for k in ("determined", "wrong", "hajek", "upper95")},
              "det_final:", (R.get("determination_" + FINAL) or {}).get("share"),
              "| U transitions:", {k: t.get(k) for k in NAMES.values()} if t else "-")


if __name__ == "__main__":
    main()
