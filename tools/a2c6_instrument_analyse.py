#!/usr/bin/env python3
"""A2c.6 independent audit, instrument level: the pre-registered measures.

The measures (pre-registration section 7, instrument level):
- instruction discovery: instructions the source holds that have at least one record (any level);
- operation recall: operations the source requires that have a record;
- zero-output instructions: per view and per 1,000 instructions. Of these, the *silent* ones
  have no record and no uncovered formula, so nothing downstream would see them;
- inventory faithfulness (C4, gate >= 95%): the pipeline's obligation count equals the true
  count. Measured over instructions that have records;
- account precision: of the uncovered formulas in the sampled views, the share inside an
  amendment instruction.

**Ground truth.** The auditor's enumeration, corrected by the third reader:
- a `not_recorded` operation judged `not_real` is removed;
- a `pipeline_only` record judged `real` is added, as a discovered instruction with a recorded
  operation;
- inventory disagreements are settled by the third reader;
- `uncovered_outside` items judged `instruction` count as precise.

**Weights.** A sampled third-reader item (1 in 10) carries weight 10. An unread visible
`not_recorded` operation is real at the sample's estimated rate.

**Estimation.** Representative sample: Hajek ratio estimators with view weights. A cluster
bootstrap over views within the U and D strata, 2,000 replicates, seed 20261221. The targeted
sample is reported per construction, unweighted, with Wilson intervals.

  tools/a2c6_instrument_analyse.py AUDIT_DIR OUT_JSON
"""
import glob
import json
import math
import os
import random
import sys

SEED = 20261221
REPS = 2000


def wilson(k, n, z=1.959963984540054):
    if n <= 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def main():
    audit, out = sys.argv[1], sys.argv[2]
    worst_held = "--worst-held" in sys.argv          # held recorded_wrong do not count as discovery
    vis_override = None
    for a_ in sys.argv:
        if a_.startswith("--vis-rate="):
            vis_override = float(a_.split("=", 1)[1])
    man = json.load(open(os.path.join(audit, "manifest-2.json")))
    sample = {s["case"].split("-")[1]: s for s in man["instrument_sample"]}
    decisions = {}
    for f in glob.glob(os.path.join(audit, "thirdreader", "answers", "T-*.json")):
        for it in json.load(open(f)).get("items", []):
            decisions[it.get("id")] = it
    items = {}
    for f in glob.glob(os.path.join(audit, "thirdreader", "T-*.json")):
        for it in json.load(open(f))["items"]:
            items[it["id"]] = it
    missing_decisions = sorted(set(items) - set(decisions))

    # Rate at which a sampled visible not_recorded operation is real.
    vis = [decisions[i]["decision"] for i, it in items.items()
           if it["kind"] == "not_recorded" and it.get("visible") and i in decisions]
    vis_real_rate = (sum(1 for d in vis if d in ("real", "partly")) / len(vis)) if vis else 1.0
    if vis_override is not None:
        vis_real_rate = vis_override

    views = {}
    for num, s in sample.items():
        m = json.load(open(os.path.join(audit, "matching", "answers", f"M-{num}.json")))
        by = {}  # third-reader items of this view, by kind
        for i, it in items.items():
            if i.startswith(num + "-"):
                by.setdefault(it["kind"], []).append((it, decisions.get(i)))
        v = {"num": num, "kind": s["kind"], "stratum": s["stratum"], "weight": s["weight"],
             "constructions": s.get("uncovered_constructions") or {}, "instrument": s["instrument"]}
        ins_total = ins_disc = ins_zero = ins_silent = 0.0
        ops_total = ops_rec = 0.0
        unc_by_i = {}
        for u in m.get("uncovered", []):
            if u.get("instruction") is not None:
                unc_by_i.setdefault(u["instruction"], 0)
                unc_by_i[u["instruction"]] += 1
        silent_not_real = {}  # silent not_recorded judged not_real, by matcher note
        for it, d in by.get("not_recorded", []):
            if not it.get("visible") and d and d["decision"] == "not_real":
                key = (str(it.get("matcher_where")), json.dumps(it.get("auditor_operation"), sort_keys=True))
                silent_not_real[key] = silent_not_real.get(key, 0) + 1
        for ii in m.get("instructions", []):
            ops = ii.get("operations", [])
            visible = bool(ii.get("record_idx")) or bool(unc_by_i.get(ii.get("i")))
            real_ops = rec_ops = 0.0
            for op in ops:
                c = op.get("count") or 1
                try:
                    c = float(c)
                except (TypeError, ValueError):
                    c = 1.0
                oc = op.get("outcome")
                if oc == "recorded" or (oc == "recorded_wrong" and not worst_held):
                    real_ops += c
                    rec_ops += c
                elif oc == "recorded_wrong":
                    real_ops += c
                elif oc == "not_recorded":
                    if visible:
                        real_ops += c * vis_real_rate
                    else:
                        real_ops += c  # corrected below by silent not_real decisions
            ins_real = real_ops > 0
            if ins_real:
                ins_total += 1
                held_only = worst_held and all(op.get("outcome") != "recorded" for op in ops)
                if (ii.get("record_idx") or ii.get("status") == "discovered") and not held_only:
                    ins_disc += 1
                else:
                    ins_zero += 1
                    if not visible:
                        ins_silent += 1
            ops_total += real_ops
            ops_rec += rec_ops
        # Silent not_recorded operations judged not real: remove them; an instruction
        # all of whose operations are removed is removed too (approximated per item).
        nr = sum(silent_not_real.values())
        ops_total -= nr
        zero_removed = 0
        for it, d in by.get("not_recorded", []):
            if not it.get("visible") and d and d["decision"] == "not_real":
                zero_removed += 1
        # An instruction removed only if all its ops are not real: bounded by the count of
        # silent zero-output instructions; count conservatively per distinct matcher_where.
        wheres = {}
        for it, d in by.get("not_recorded", []):
            if not it.get("visible"):
                w = str(it.get("matcher_where"))
                wheres.setdefault(w, []).append(d["decision"] if d else None)
        removed_ins = sum(1 for w, ds in wheres.items() if ds and all(x == "not_real" for x in ds))
        ins_total -= removed_ins
        ins_zero -= removed_ins
        ins_silent -= removed_ins
        # Pipeline-only records judged real: instructions the auditor missed; discovered.
        po_real = sum(1 for it, d in by.get("pipeline_only", []) if d and d["decision"] == "real")
        ins_total += po_real
        ins_disc += po_real
        ops_total += po_real
        ops_rec += po_real
        # Inventory faithfulness over instructions with records.
        inv_n = inv_ok = 0.0
        disagree_items = {it.get("auditor_instruction", {}).get("where") and json.dumps(it["auditor_instruction"]["where"], sort_keys=True): (it, d) for it, d in by.get("inventory", [])}
        for ii in m.get("instructions", []):
            r = (ii.get("inventory") or {}).get("result")
            if r == "agree":
                inv_n += 1
                inv_ok += 1
        for it, d in by.get("inventory", []):
            w = 10.0 if it.get("sampled") else 1.0
            inv_n += w
            if d and d["decision"] == "pipeline":
                inv_ok += w
        # Held-only inventory disagreements that were not sampled still count in n.
        held_dis = sum(1 for ii in m.get("instructions", [])
                       if (ii.get("inventory") or {}).get("result") == "disagree")
        read_dis = len(by.get("inventory", []))
        sampled_read = sum(1 for it, _ in by.get("inventory", []) if it.get("sampled"))
        qual_read = read_dis - sampled_read
        unread = held_dis - qual_read - sampled_read
        inv_n += max(0.0, unread - 9.0 * sampled_read)
        # Account precision.
        unc = m.get("uncovered", [])
        acc_n = float(len(unc))
        acc_ok = float(sum(1 for u in unc if u.get("instruction") is not None))
        acc_ok += sum(1 for it, d in by.get("uncovered_outside", []) if d and d["decision"] == "instruction")
        v.update(ins_total=ins_total, ins_disc=ins_disc, ins_zero=ins_zero, ins_silent=ins_silent,
                 ops_total=ops_total, ops_rec=ops_rec, inv_n=inv_n, inv_ok=inv_ok,
                 acc_n=acc_n, acc_ok=acc_ok, po_real=po_real,
                 recorded_wrong_qualified=[(it, d) for it, d in by.get("recorded_wrong", [])])
        views[num] = v

    def ratio(vs, a, b):
        den = sum(x["weight"] * x[b] for x in vs)
        return sum(x["weight"] * x[a] for x in vs) / den if den else None

    measures = {"discovery": ("ins_disc", "ins_total"), "operation_recall": ("ops_rec", "ops_total"),
                "zero_output_rate": ("ins_zero", "ins_total"), "silent_zero_rate": ("ins_silent", "ins_total"),
                "inventory_faithfulness": ("inv_ok", "inv_n"), "account_precision": ("acc_ok", "acc_n")}
    rep = [v for v in views.values() if v["kind"] == "representative"]
    strata = {}
    for v in rep:
        strata.setdefault(v["stratum"], []).append(v)
    rng = random.Random(SEED)
    result = {"vis_real_rate": vis_real_rate, "visible_read": len(vis), "missing_decisions": missing_decisions,
              "representative": {}, "targeted": {}, "views": {}}
    boots = {k: [] for k in measures}
    for _ in range(REPS):
        pick = []
        for st, vs in strata.items():
            pick += [vs[rng.randrange(len(vs))] for _ in vs]
        for k, (a, b) in measures.items():
            boots[k].append(ratio(pick, a, b))
    for k, (a, b) in measures.items():
        bs = sorted(x for x in boots[k] if x is not None)
        result["representative"][k] = {
            "estimate": ratio(rep, a, b),
            "bootstrap95": (bs[int(0.025 * len(bs))], bs[int(0.975 * len(bs)) - 1]) if bs else None,
            "by_stratum": {st: ratio(vs, a, b) for st, vs in strata.items()},
            "unweighted": (sum(x[a] for x in rep), sum(x[b] for x in rep))}
    result["representative"]["zero_output_per_view"] = ratio(rep, "ins_zero", "weight") if False else \
        sum(x["weight"] * x["ins_zero"] for x in rep) / sum(x["weight"] for x in rep)
    result["representative"]["silent_zero_per_view"] = \
        sum(x["weight"] * x["ins_silent"] for x in rep) / sum(x["weight"] for x in rep)
    # Targeted: per construction (the manifest's assigned construction), unweighted.
    tg = {}
    for s in man["instrument_sample"]:
        if s["kind"] != "targeted":
            continue
        c = s.get("construction") or s.get("stratum")
        tg.setdefault(c, []).append(views[s["case"].split("-")[1]])
    for c, vs in sorted(tg.items()):
        r = {}
        for k, (a, b) in measures.items():
            num_ = sum(x[a] for x in vs)
            den = sum(x[b] for x in vs)
            r[k] = {"k": num_, "n": den, "rate": num_ / den if den else None,
                    "wilson95": wilson(round(num_), round(den)) if den else None}
        r["views"] = len(vs)
        result["targeted"][c] = r
    for num, v in views.items():
        result["views"][num] = {k: v[k] for k in ("kind", "stratum", "instrument", "weight", "ins_total", "ins_disc",
                                                  "ins_zero", "ins_silent", "ops_total", "ops_rec",
                                                  "inv_n", "inv_ok", "acc_n", "acc_ok", "po_real")}
    rwq = []
    for v in views.values():
        for it, d in v["recorded_wrong_qualified"]:
            rwq.append({"view": v["num"], "decision": d and d["decision"], "evidence": d and d.get("evidence")})
    result["recorded_wrong_qualified"] = rwq
    json.dump(result, open(out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: result["representative"][k] for k in result["representative"]}, indent=1, default=str))
    print("targeted constructions:", {c: (r["views"], r["discovery"]["rate"], r["silent_zero_rate"]["rate"]) for c, r in result["targeted"].items()})
    print("vis_real_rate", vis_real_rate, "missing decisions", len(missing_decisions))


if __name__ == "__main__":
    main()
