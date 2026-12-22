#!/usr/bin/env python3
"""Experimental A3, Phase 2: the measures that need readers (U, T, F, P), and the disagreements a
third reader decides (docs/a3/mt-phase2-preregistration.md §§5–7).

**Truth.** The reader's answer, replaced by the third reader's decision where one exists
(`readers/third/*.json`: {"item", "exists", "text"}).

**Comparison** (§6): Unicode NFC, whitespace runs to one space and trimmed, soft hyphens
removed. Nothing else.

**U, per run.** Each stratum's permutation is taken in order. An item whose reader answer is not
`exists: true` is replaced by the next, until the allocation is met. Each item is then:
- **correct:** the run's unit is determined and its text equals the reader's;
- **incorrect:** determined with another text, or absent while its nearest present ancestor is
  determined (a silent loss);
- **uncertain:** otherwise. These are excluded from the run's denominator.

The unflagged-incorrect rate uses Hajek weights (stratum frame size over the number used), a
cluster bootstrap over sections (2,000 replicates, seed `20261217/mt-phase2/boot`) and an
unweighted Wilson interval. It is reported over all items and over S1 ∪ S2.

**T.** The reader's full new text against mode C's event payload for the operation, and against
the new text of mode A's (and B's) record matched by the v2 differential, when that row is
`applied`.

**F.** The reader's promulgated text against the base view's unit text.

**P, per mode.** The counterfactual run `opt-<mode>`'s text (C5) against the reader's, as one of:
correct, incorrect, or no candidate.

**Disagreements.** Every U, P or T item where a run's determined text, or a payload, differs from
the reader's. They are written out for third readers, without saying which text came from where.

  tools/mt_phase2_readscore.py --phase2 DIR --ledger V2 --differential-dir DIFF --out REPORT.json
      [--disagreements OUT.json]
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

RUNS = {"A": "modes/A", "B": "modes/B", "C": "modes/C", "B-phase0b": "variants/B-phase0b",
        "C-carrier": "variants/C-carrier", "C-v3": "variants/C-v3"}


def norm(s):
    s = unicodedata.normalize("NFC", s or "").replace("­", "")
    return re.sub(r"\s+", " ", s).strip()


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - r) / d, 4), round((c + r) / d, 4)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase2", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--differential-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--disagreements")
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    P = a.phase2
    G = a3_engine_config.guard("mt_phase2_readscore", a)
    opened = {d: G.open(os.path.join(P, d)) for d in list(RUNS.values()) + [f"variants/opt-{m}" for m in "ABC"]}
    G.ready()
    key = json.load(open(os.path.join(P, "readers", "key.json")))
    S = json.load(open(os.path.join(P, "samples", "samples.json")))
    base = json.load(open(os.path.join(P, "base", "mt-base.json")))
    base_addr = {u["address"]: u for u in base["units"]}
    cont = containers(base["units"])
    ans = {}
    for f in glob.glob(os.path.join(P, "readers", "answers", "*.json")):
        for it in json.load(open(f))["items"]:
            ans[it["item"]] = it
    third = {}
    for f in glob.glob(os.path.join(P, "readers", "third", "*.json")):
        for it in json.load(open(f))["items"]:
            third[it["item"]] = it
    truth = {}
    for k in key["items"]:
        x = third.get(k["item"]) or ans.get(k["item"])
        if x is not None:
            truth[k["item"]] = {"exists": x.get("exists"), "text": norm(x.get("text")) if x.get("exists") is True else None,
                                "third": k["item"] in third}
    by_sample = collections.defaultdict(list)
    for k in key["items"]:
        for s in k["samples"]:
            by_sample[(s["sample"], s["stratum"])].append((s["rank"], k))
    for v in by_sample.values():
        v.sort(key=lambda x: x[0])

    states = {}

    def state(run, d):
        if (run, d) not in states:
            states[(run, d)] = opened[RUNS.get(run, run)].state(d)
        return states[(run, d)]

    def judge(run, unit, d, t):
        st = state(run, d)
        ad = unit.split("#")[0]
        u = st.get(ad)
        if u is not None and not (u["own_determined"] if unit.endswith("#title") else u["determined"]):
            return "uncertain", None
        if u is None or u["state"] in ("repealed", "absent", "never_commenced"):
            near = next((x for x in ancestry(ad, cont)[1:] if x in st), None)
            if near is not None and st[near]["determined"]:
                return "incorrect", None
            return "uncertain", None
        if unit.endswith("#title"):
            if not u["own_determined"]:
                return "uncertain", None
            txt = norm(u["title"])
        else:
            if not u["determined"]:
                return "uncertain", None
            txt = norm(u["text"])
        return ("correct" if txt == t else "incorrect"), txt

    rep = {"version": "cik-a3-mt-phase2-readscore/1", "answers": len(ans), "third": len(third), "U": {}, "P": {},
           "missing_answers": sorted(k["item"] for k in key["items"] if k["item"] not in truth)}
    dis = {}
    # U
    used = {}
    for s in U_ALLOC:
        lst = []
        for rank, k in by_sample[("U", s)]:
            t = truth.get(k["item"])
            if t is None:
                continue
            if t["exists"] is True:
                lst.append(k)
            if len(lst) == U_ALLOC[s]:
                break
        used[s] = lst
    frame = {s: S["U"][s]["frame_size"] for s in U_ALLOC}
    for run in RUNS:
        rows = []
        for s, lst in used.items():
            for k in lst:
                t = truth[k["item"]]
                v, txt = judge(run, k["unit"], k["date"], t["text"])
                rows.append({"item": k["item"], "stratum": s, "unit": k["unit"], "date": k["date"], "verdict": v,
                             "section": re.match(r"(§ \d+(?:/[A-Z])?|\S+)", k["unit"]).group(1)})
                if v == "incorrect":
                    dis.setdefault(k["item"], {"item": k["item"], "task": k["task"], "unit": k["unit"], "date": k["date"],
                                               "reader": t["text"], "others": set()})
                    if txt:
                        dis[k["item"]]["others"].add(txt)
        out = {}
        for grp, strata in (("all", ("S0", "S1", "S2")), ("changed", ("S1", "S2"))):
            rs = [r for r in rows if r["stratum"] in strata]
            w = {s: frame[s] / max(1, len(used[s])) for s in strata}

            def est(rr):
                num = sum(w[r["stratum"]] for r in rr if r["verdict"] == "incorrect")
                den = sum(w[r["stratum"]] for r in rr if r["verdict"] != "uncertain")
                return num / den if den else 0.0
            secs = sorted({r["section"] for r in rs})
            bys = collections.defaultdict(list)
            for r in rs:
                bys[r["section"]].append(r)
            rng = random.Random(SEED + "boot")
            boots = []
            for _ in range(2000):
                samp = [r for sct in (rng.choice(secs) for _ in secs) for r in bys[sct]]
                boots.append(est(samp))
            boots.sort()
            inc = sum(r["verdict"] == "incorrect" for r in rs)
            det = sum(r["verdict"] != "uncertain" for r in rs)
            out[grp] = {"items": len(rs), "determined": det, "incorrect": inc,
                        "uncertain": sum(r["verdict"] == "uncertain" for r in rs),
                        "hajek_rate": round(est(rs), 4), "bootstrap_upper95": round(boots[int(0.95 * len(boots))], 4),
                        "wilson": wilson(inc, det), "incorrect_items": [r["item"] for r in rs if r["verdict"] == "incorrect"]}
        rep["U"][run] = out
    rep["U_used"] = {s: len(v) for s, v in used.items()}
    # F
    f = collections.Counter()
    fbad = []
    for (smp, strat), lst in by_sample.items():
        if smp != "F":
            continue
        for _, k in lst:
            t = truth.get(k["item"])
            if t is None or t["exists"] is not True:
                continue
            b = base_addr.get(k["unit"].split("#")[0])
            bt = norm(b["title"] if k["unit"].endswith("#title") else b["text"]) if b else None
            ok = bt == t["text"]
            f[(strat, ok)] += 1
            if not ok:
                fbad.append({"item": k["item"], "unit": k["unit"], "base": bt, "reader": t["text"]})
    rep["F"] = {s: {"equal": f[(s, True)], "differ": f[(s, False)]} for s in ("short", "medium", "long")}
    rep["F_differences"] = fbad
    # T
    L = json.load(open(a.ledger))["first_order"]
    evC = {}
    for e in opened["modes/C"].events():
        evC.setdefault(e["id"].split(":s")[0], e)
    recs = {}
    for e in opened["modes/A"].events():
        recs.setdefault(e["id"].split(":s")[0], e)
    diffA = json.load(open(os.path.join(a.differential_dir, "frozen-a2c6.json")))["rows"]
    T = collections.Counter()
    tbad = []
    for (smp, strat), lst in by_sample.items():
        if smp != "T":
            continue
        for _, k in lst:
            t = truth.get(k["item"])
            if t is None or t["exists"] is not True:
                continue
            n = int(k["entry"].split(":")[1])
            c = evC.get(k["entry"])
            cv = norm(c["new"]) if c and c.get("new") else None
            T[("C", strat, "none" if cv is None else cv == t["text"])] += 1
            row = diffA[n]
            av = None
            if row["class"] == "applied" and row.get("record"):
                e = recs.get(row["record"]["id"])
                av = norm(e["new"]) if e and e.get("new") else None
                T[("A", strat, "none" if av is None else av == t["text"])] += 1
            for who, v in (("C", cv), ("A", av)):
                if v is not None and v != t["text"]:
                    tbad.append({"item": k["item"], "entry": k["entry"], "run": who})
                    dis.setdefault(k["item"], {"item": k["item"], "task": k["task"], "unit": k["unit"], "entry": k["entry"],
                                               "date": None, "reader": t["text"], "others": set()})
                    dis[k["item"]]["others"].add(v)
    rep["T"] = {f"{r}/{s}/{v}": n for (r, s, v), n in sorted(T.items(), key=str)}
    rep["T_differences"] = tbad
    # P
    for m in "ABC":
        c = collections.Counter()
        for f_ in ("time", "held_record", "refusal", "inherited"):
            for _, k in by_sample.get((f"P/{m}", f_), []):
                t = truth.get(k["item"])
                if t is None:
                    continue
                if t["exists"] is not True:
                    c[(f_, "reader_absent")] += 1
                    continue
                v, txt = judge(f"variants/opt-{m}", k["unit"], k["date"], t["text"])
                c[(f_, {"correct": "would_be_correct", "incorrect": "would_be_incorrect", "uncertain": "no_candidate"}[v])] += 1
        rep["P"][m] = {f"{a_}/{b_}": n for (a_, b_), n in sorted(c.items())}
    G.dump(rep, a.out, ensure_ascii=False, indent=1)
    if a.disagreements:
        rng = random.Random(SEED + "third")
        out = []
        for d in dis.values():
            cands = [d["reader"]] + sorted(d["others"])
            rng.shuffle(cands)
            out.append({"item": d["item"], "task": d["task"], "unit": d["unit"], "date": d["date"],
                        "entry": d.get("entry"), "candidates": cands})
        G.dump(out, a.disagreements, ensure_ascii=False, indent=1)
    print(json.dumps({"answers": len(ans), "U_used": rep["U_used"], "disagreements": len(dis),
                      "U": {r: {g: {k: v for k, v in x.items() if k != "incorrect_items"} for g, x in o.items()} for r, o in rep["U"].items()},
                      "F": rep["F"], "T": rep["T"], "P": rep["P"], "missing": len(rep["missing_answers"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
