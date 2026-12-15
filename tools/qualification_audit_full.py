#!/usr/bin/env python3
"""Complete results of the A2c qualification audit (all 2,100 records).

Usage: qualification_audit_full.py AUDIT_DIR [--data DIR] [--mechanisms FILE] [--cases OUT]

Final judgement of every sampled record, in this order:
  1. first round: a record the blind auditor agreed with in every field is correct;
  2. adjudication: otherwise the verdict (AUDIT_DIR/adjudication/verdict-*.json);
     rule A1: a verdict faulting only proposed_* fields counts the record correct;
  3. registered corrections after adjudication:
     - the blind agreement rechecks' adjudicated misses (qa-1411, new text);
     - the line-break hyphen census, mechanical, applied to every stratum: a record's
       old or new text has "word- word" where its source has "word-" at a line's end
       and "word" at the next line's start, the second word not "és" or "vagy" (a
       coordinating hyphen). Such a record is wrong in that field, critical.

Reports, per stratum, complete-record correctness with Wilson 95% intervals; for the
representative stratum (estimate) the design-weighted proportion (weights 1/pi from the
manifest), a cluster bootstrap by instrument, and domain estimates (accepted as proposed,
accepted after correction, by identity evidence of the targets). Errors by field
category (date, target, identity, operation, payload) and severity; corrections, per
corrected field, as repairs (the proposal wrong, the correction right), introduced errors
(the proposal right, the correction wrong) or both wrong; concentration of errors by
instrument; with --mechanisms, errors by grammatical mechanism. Python standard library
only.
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualification_audit_score import score  # noqa: E402

RECHECK_MISSES = {"qa-1411": ["new_text"]}  # agreement recheck 1, adjudicated (receipt 2026-12-15)
HYPHEN = re.compile(r"(\w+)- (\w+)")
CATEGORY = {"commences": "date", "target": "target", "targets": "target", "instrument": "identity",
            "carrier": "identity", "operation": "operation", "old_text": "payload", "new_text": "payload"}
TIME_KIND = {0: "unresolved", 1: "absolute", 2: "relative", 3: "target_commencement", 4: "conditional",
             5: "statutory_default"}
STRATA = ["estimate", "corrected_dates", "rebound", "newly_accepted", "carrier_other", "groups", "collateral"]


def wilson(k, n, z=1.96):
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def cluster_boot(pairs, reps=2000, seed=1):
    by = collections.defaultdict(list)
    for inst, ok in pairs:
        by[inst].append(ok)
    insts, rnd, b = list(by), random.Random(seed), []
    for _ in range(reps):
        flat = [o for g in (by[rnd.choice(insts)] for _ in insts) for o in g]
        b.append(sum(flat) / len(flat))
    b.sort()
    return [round(b[int(0.025 * reps) - 1], 4), round(b[int(0.975 * reps) - 1], 4)]


def hyphen_faults(rec, src):
    """'word- word' in the record's texts where the source breaks 'word-' at a line's end"""
    bad = []
    for field in ("old_text", "new_text"):
        for m in HYPHEN.finditer(rec.get(field) or ""):
            a, b = m.group(1), m.group(2)
            if b in ("és", "vagy"):
                continue
            if re.search(re.escape(a) + r"-[ \t]*\n[ \t]*" + re.escape(b), src) and (a + "- " + b) not in src:
                bad.append(field)
                break
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("audit")
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--witnesses", help="witness directory of the audited run (identity evidence domains)")
    ap.add_argument("--mechanisms", help="JSON {case: {primary, secondary, note}} for the wrong records")
    ap.add_argument("--cases", help="write every record's final judgement here")
    a = ap.parse_args()
    d = Path(a.audit)
    inst_dir = Path(a.data) / "mk/instruments"
    man = json.load(open(d / "manifest.json", encoding="utf-8"))
    sample = {s["case"]: s for s in man["sample"]}
    ans = {x["case"]: x for f in sorted(glob.glob(str(d / "answers-*.json"))) for x in json.load(open(f, encoding="utf-8"))}
    ver = {v["case"]: v for f in sorted(glob.glob(str(d / "adjudication/verdict-*.json"))) for v in json.load(open(f, encoding="utf-8"))}
    mech = json.load(open(a.mechanisms, encoding="utf-8")) if a.mechanisms else {}
    wit = {}
    if a.witnesses:
        st = {"0": "missing", "1": "index_confirmed", "2": "ambiguous", "3": "designation_only"}
        for p in glob.glob(str(Path(a.witnesses) / "*.wit")):
            for ln in open(p, encoding="utf-8"):
                f = ln.split()
                n = int(f[10])
                wit[f[-1]] = [st[f[12 + 2 * i]] for i in range(n)]

    cases = {}
    for k, s in sorted(sample.items()):
        coll = "collateral" in s["strata"]
        rec = s["step3_record"] if coll else s["record"]
        v = ver.get(k)
        if v is None:
            ok, wrong, sev, how = True, [], "none", "agreed"
        else:
            wrong = [w for w in (v.get("wrong_fields") or [])]
            ok = bool(v.get("record_correct"))
            if not ok and wrong and all(w.startswith("proposed") for w in wrong):
                ok, wrong = True, []
            sev = "none" if ok else (v.get("severity") if v.get("severity") not in (None, "", "none") else "unrated")
            how = "adjudicated"
        src = (inst_dir / rec["file"]).read_text(encoding="utf-8", errors="replace") if rec.get("file") else ""
        hy = hyphen_faults(rec, src) if "operation" in rec else []
        extra = list(RECHECK_MISSES.get(k, [])) + hy
        if extra and (ok or not set(extra) <= set(wrong)):
            if ok:
                sev = "critical"
                how = "recheck" if k in RECHECK_MISSES else "hyphen census"
            ok = False
            wrong = sorted(set(wrong) | set(extra))
        level = (s["record"].get("qualification") or {}).get("level")
        ids = (s["record"].get("ids") or {}).get("record")
        idev = wit.get(ids, [])
        cases[k] = {"case": k, "strata": s["strata"], "ok": ok, "wrong_fields": wrong, "severity": sev, "how": how,
                    "level": level, "acceptance": s["record"].get("acceptance"), "instrument": s["record"].get("instrument"),
                    "pi": s.get("inclusion_probability"), "class": (v or {}).get("class"),
                    "identity": ("index_confirmed" if idev and all(x == "index_confirmed" for x in idev)
                                 else "designation_only" if "designation_only" in idev else "other" if idev else None),
                    "hyphen": hy, "mechanism": (mech.get(k) or {}).get("primary") if isinstance(mech.get(k), dict) else mech.get(k),
                    "evidence": ((v or {}).get("evidence") or "")[:400]}

    rep = {"records": len(cases)}
    # per stratum
    for st in STRATA:
        cs = [c for c in cases.values() if st in c["strata"]]
        n, k = len(cs), sum(c["ok"] for c in cs)
        r = {"n": n, "correct": k, "correct_95": wilson(k, n),
             "wrong_by_severity": dict(collections.Counter(c["severity"] for c in cs if not c["ok"])),
             "wrong_by_how": dict(collections.Counter(c["how"] for c in cs if not c["ok"]))}
        if st == "collateral":
            r = {"n": n, "step3_record_correct (collateral)": k, "step3_record_wrong (prevented)": n - k,
                 "collateral_share_95": wilson(k, n)}
        rep[st] = r
    # representative
    est = [c for c in cases.values() if "estimate" in c["strata"]]
    w = [1 / c["pi"] for c in est]
    wp = sum(wi * c["ok"] for wi, c in zip(w, est)) / sum(w)
    wc = sum(wi * (c["severity"] == "critical") for wi, c in zip(w, est)) / sum(w)
    pop = (man.get("population") or {}).get("qualified_for_application")
    e = {"n": len(est), "weighted_correct": round(wp, 4), "correct_95_wilson": wilson(sum(c["ok"] for c in est), len(est)),
         "correct_95_cluster": cluster_boot([(c["instrument"], c["ok"]) for c in est]),
         "weighted_critical_error": round(wc, 4),
         "critical_error_95_wilson": wilson(sum(c["severity"] == "critical" for c in est), len(est)),
         "critical_error_95_cluster": cluster_boot([(c["instrument"], c["severity"] == "critical") for c in est]),
         "population_records": pop,
         "population_wrong_estimate": round(pop * (1 - wp)) if pop else None,
         "instruments": len({c["instrument"] for c in est}),
         "instruments_with_error": len({c["instrument"] for c in est if not c["ok"]})}
    for name, sel in (("accepted_as_proposed", lambda c: c["acceptance"] == "accepted_as_proposed"),
                      ("accepted_after_correction", lambda c: c["acceptance"] == "accepted_after_correction"),
                      ("targets_index_confirmed", lambda c: c["identity"] == "index_confirmed"),
                      ("targets_designation_only", lambda c: c["identity"] == "designation_only")):
        sub = [c for c in est if sel(c)]
        if sub:
            k = sum(c["ok"] for c in sub)
            e["domain_" + name] = {"n": len(sub), "correct": k, "correct_95_wilson": wilson(k, len(sub)),
                                   "correct_95_cluster": cluster_boot([(c["instrument"], c["ok"]) for c in sub])}
    rep["representative"] = e
    # corrections: every corrected field of a current record, against the auditor's edit that
    # the final record matched best; the proposal is scored against the same edit
    corr = collections.defaultdict(collections.Counter)
    corr_cases = []
    for k, c in cases.items():
        s = sample[k]
        if "collateral" in c["strata"] or c["acceptance"] != "accepted_after_correction":
            continue
        rec, an, v = s["record"], ans.get(k) or {}, ver.get(k)
        edits = an.get("edits") or []
        best, bn = None, -1
        for ed in edits:
            f = score(rec, ed, an.get("carrier"))
            n = sum(f.values()) + (2 if f["target"] and f["operation"] else 0)
            if n > bn:
                best, bn = ed, n
        reliable = best is not None and (v is None or bool(v.get("auditor_correct")))
        for field, pf in (("commences", "proposed_commences"), ("instrument", "proposed_instrument"), ("carrier", "proposed_carrier")):
            if pf not in rec:
                continue
            final_ok = field not in c["wrong_fields"]
            prop = dict(rec)
            if field == "commences":
                pc = rec[pf]
                prop["commences"] = {"date": pc.get("date"), "kind": TIME_KIND.get(pc.get("kind"), pc.get("kind"))}
            elif field == "instrument":
                ts = []
                for t in rec.get("targets") or []:
                    if isinstance(t, str):
                        ts.append(rec[pf] + t[len(t.split(" ")[0]):])
                    else:
                        ts.append({kk: rec[pf] + vv[len(vv.split(" ")[0]):] for kk, vv in t.items()})
                prop["targets"] = ts
            else:
                prop["carrier"] = rec[pf]
            if final_ok:
                outcome = "repair"  # the final value is right and the proposal differs from it
            elif not reliable:
                outcome = "both wrong or undetermined"
            else:
                pok = score(prop, best, an.get("carrier"))[field]
                outcome = "introduced" if pok else "both wrong"
            corr[field][outcome] += 1
            corr[field]["n"] += 1
            if outcome != "repair":
                corr_cases.append({"case": k, "field": field, "outcome": outcome, "strata": c["strata"]})
    rep["corrections"] = {f: dict(v) for f, v in corr.items()}
    rep["corrections_not_repairs"] = corr_cases
    # errors by category, current records (collateral's step-3 records excluded)
    cur = [c for c in cases.values() if not c["ok"] and "collateral" not in c["strata"]]
    cat = collections.defaultdict(collections.Counter)
    for c in cur:
        cs = {CATEGORY.get(f, f) for f in c["wrong_fields"]} or {"unspecified"}
        for x in cs:
            cat[x][c["severity"]] += 1
            cat[x]["estimate" if "estimate" in c["strata"] else "targeted"] += 1
    rep["errors_by_category"] = {k: dict(v) for k, v in sorted(cat.items())}
    rep["wrong_current_records"] = len(cur)
    rep["reconstruction_critical"] = sum(1 for c in cur if c["level"] == "qualified_for_application")
    # concentration by instrument, estimate
    per = collections.Counter(c["instrument"] for c in est if not c["ok"])
    errs = sorted(per.values(), reverse=True)
    rep["representative"]["errors_per_instrument"] = dict(collections.Counter(errs))
    # mechanisms
    if mech:
        m = collections.defaultdict(collections.Counter)
        for c in cur:
            m[c["mechanism"] or "unclassified"]["estimate" if "estimate" in c["strata"] else "targeted"] += 1
            m[c["mechanism"] or "unclassified"][c["severity"]] += 1
        rep["errors_by_mechanism"] = {k: dict(v) for k, v in sorted(m.items(), key=lambda kv: -sum(kv[1][x] for x in ("estimate", "targeted")))}
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    if a.cases:
        Path(a.cases).write_text(json.dumps(list(cases.values()), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
