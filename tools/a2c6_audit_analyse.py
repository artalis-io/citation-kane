#!/usr/bin/env python3
"""A2c.6 independent audit, record level: the pre-registered analysis.

Implements docs/design/a2c6-audit-preregistration.md sections 6 to 8 on the sealed
first results. Python standard library only. Reads, never writes, the answers.

  tools/a2c6_audit_analyse.py AUDIT_DIR OUT_JSON

AUDIT_DIR is eval/a2c6/audit (manifest-2.json, answers/records/batch-NN.json,
answers/records-first-results.sha256). Every answer file is re-hashed against the
sealed digest before it is read; any mismatch stops the analysis.
"""
import hashlib
import json
import math
import os
import random
import sys

FIELDS_LAW = ("carrier", "instrument", "target", "scope", "sentences", "operation",
              "old_text", "new_text", "opening", "closing")
TEXT = ("old_text", "new_text", "opening", "closing")
OPERATIONAL = ("U", "D", "E", "C1", "C2")
SEED = 20261221
REPS = 2000


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load(audit):
    man = json.load(open(os.path.join(audit, "manifest-2.json")))
    sealed = {}
    for line in open(os.path.join(audit, "answers", "records-first-results.sha256")):
        digest, path = line.split()
        sealed[path] = digest
    answers = {}
    for path, digest in sorted(sealed.items()):
        full = os.path.join(audit, "answers", path)
        if sha(full) != digest:
            sys.exit(f"sealed digest mismatch: {path}")
        for a in json.load(open(full)):
            if a.get("packet") in answers:
                sys.exit(f"packet answered twice: {a.get('packet')}")
            answers[a.get("packet")] = dict(a, _file=path)
    return man, answers


def classify(a):
    """Facts of one answer. Conservative: any of the auditor's own signals of a
    critical error counts (severity, field verdicts, completeness, provenance)."""
    f = a.get("fields") or {}
    prov = a.get("payload_provenance") or {}
    problems = []
    law_bad = [k for k in FIELDS_LAW if f.get(k) in ("wrong", "undetermined")]
    law_undet = [k for k in FIELDS_LAW if f.get(k) == "undetermined"]
    com = f.get("commences")
    prov_wrong = [k for k in TEXT if prov.get(k) == "wrong"]
    sev = a.get("severity")
    complete = a.get("instruction_complete")
    if sev not in ("critical", "major", "none"):
        problems.append("severity")
    if complete not in (True, False):
        problems.append("instruction_complete")
    if a.get("record_correct") not in (True, False):
        problems.append("record_correct")
    record_bad = bool(law_bad) or sev == "critical" or prov_wrong != []
    incomplete = complete is False
    critical = record_bad or incomplete
    major = (not record_bad) and com in ("wrong", "undetermined")
    undet = bool(law_undet) or com == "undetermined"
    inconsistent = []
    if a.get("record_correct") is True and (record_bad or com == "wrong"):
        inconsistent.append("record_correct=true with a wrong field")
    if a.get("record_correct") is False and not record_bad and com not in ("wrong", "undetermined"):
        inconsistent.append("record_correct=false with every field right")
    if sev == "none" and record_bad:
        inconsistent.append("severity=none with a critical field")
    if sev == "critical" and not law_bad and not prov_wrong:
        inconsistent.append("severity=critical with no critical field")
    comp = a.get("completeness") or {}
    if complete is True and any(comp.get(k) for k in ("missing", "surplus", "wrong")):
        inconsistent.append("complete=true with completeness entries")
    if complete is False and not any(comp.get(k) for k in ("missing", "surplus", "wrong")):
        inconsistent.append("complete=false with no completeness entry")
    return {
        "critical": critical, "record_bad": record_bad, "incomplete": incomplete,
        "payload_wrong": bool(prov_wrong), "major": major, "undetermined": undet,
        "law_fields_bad": law_bad, "commences": com, "severity": sev,
        "problems": problems, "inconsistent": inconsistent,
    }


def cell_of(s):
    if s["stratum"] == "C":
        return s["substratum"]
    if s["stratum"] == "R":
        return "R/" + s["substratum"]
    return s["stratum"]


def hajek(rows, key):
    w = sum(r["weight"] for r in rows)
    return sum(r["weight"] * (1 if r[key] else 0) for r in rows) / w if w else float("nan")


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def combine(est, pops, cells):
    tot = sum(pops[c] for c in cells)
    return sum(pops[c] * est[c] for c in cells) / tot


def bootstrap(cells_rows, pops, key, groups, rng):
    """Cluster bootstrap: instruments resampled with replacement within each cell."""
    clusters = {}
    for c, rows in cells_rows.items():
        by = {}
        for r in rows:
            by.setdefault(r["instrument"], []).append(r)
        clusters[c] = list(by.values())
    out = {g: [] for g in groups}
    cell_reps = {c: [] for c in cells_rows}
    for _ in range(REPS):
        est = {}
        for c, cl in clusters.items():
            pick = [r for _i in range(len(cl)) for r in cl[rng.randrange(len(cl))]]
            est[c] = hajek(pick, key)
            cell_reps[c].append(est[c])
        for g, cells in groups.items():
            out[g].append(combine(est, pops, cells))
    def ci(v):
        v = sorted(v)
        return (v[int(0.025 * REPS)], v[min(REPS - 1, int(math.ceil(0.975 * REPS)) - 1)])
    return {g: ci(v) for g, v in out.items()}, {c: ci(v) for c, v in cell_reps.items()}


def decide(point, upper):
    if point > 0.02:
        return "Failed"
    if upper > 0.02:
        return "Inconclusive"
    return "Green"


def main():
    audit, out_path = sys.argv[1], sys.argv[2]
    man, answers = load(audit)
    sample = {s["case"]: s for s in man["sample"]}
    missing = sorted(set(sample) - set(answers))
    extra = sorted(set(answers) - set(sample))
    rows, malformed, inconsistent = [], [], []
    for case, s in sorted(sample.items()):
        a = answers.get(case)
        if a is None:
            continue
        k = classify(a)
        if k["problems"]:
            malformed.append({"case": case, "problems": k["problems"], "file": a["_file"]})
        if k["inconsistent"]:
            inconsistent.append({"case": case, "notes": k["inconsistent"]})
        rows.append(dict(k, case=case, cell=cell_of(s), stratum=s["stratum"],
                         instrument=s["instrument"], weight=s["weight"],
                         earlier_case=bool(s.get("earlier_cases")),
                         confidence=a.get("confidence")))
    strata = man["record_strata"]
    pops = {"U": strata["U/U"]["population"], "D": strata["D/D"]["population"],
            "E": strata["E/E"]["population"], "C1": strata["C/C1"]["population"],
            "C2": strata["C/C2"]["population"]}
    rcells = sorted(k for k in strata if k.startswith("R/"))
    for k in rcells:
        pops[k] = strata[k]["population"]
    cells_rows = {}
    for r in rows:
        cells_rows.setdefault(r["cell"], []).append(r)
    groups = {"generalisation_U": ("U",), "operational": OPERATIONAL,
              "R_all": tuple(rcells), "C": ("C1", "C2")}
    measures = ("critical", "record_bad", "incomplete", "payload_wrong", "major", "undetermined")
    result = {"answers": len(rows), "missing": missing, "extra": extra,
              "malformed": malformed, "inconsistent": inconsistent,
              "populations": pops, "measures": {}}
    for i, key in enumerate(measures):
        rng = random.Random(SEED + i)
        est = {c: hajek(rr, key) for c, rr in cells_rows.items()}
        grp_ci, cell_ci = bootstrap(cells_rows, pops, key, groups, rng)
        m = {"cells": {}, "groups": {}}
        for c, rr in sorted(cells_rows.items()):
            k_ = sum(1 for r in rr if r[key])
            m["cells"][c] = {"n": len(rr), "k": k_, "estimate": est[c],
                             "bootstrap95": cell_ci[c], "wilson95": wilson(k_, len(rr)),
                             "instruments": len({r["instrument"] for r in rr})}
        for g, cells in groups.items():
            rr = [r for c in cells for r in cells_rows.get(c, [])]
            k_ = sum(1 for r in rr if r[key])
            m["groups"][g] = {"n": len(rr), "k": k_, "estimate": combine(est, pops, cells),
                              "bootstrap95": grp_ci[g], "wilson95_unweighted": wilson(k_, len(rr))}
        result["measures"][key] = m
    crit = result["measures"]["critical"]["groups"]
    result["decision"] = {g: {"point": crit[g]["estimate"], "upper": crit[g]["bootstrap95"][1],
                              "result": decide(crit[g]["estimate"], crit[g]["bootstrap95"][1])}
                          for g in ("generalisation_U", "operational")}
    # Sensitivity analyses (registered): without undetermined records; C without earlier cases.
    sens = {}
    det = {c: [r for r in rr if not r["undetermined"]] for c, rr in cells_rows.items()}
    est = {c: hajek(rr, "critical") for c, rr in det.items() if rr}
    sens["excluding_undetermined"] = {
        "generalisation_U": est.get("U"),
        "operational": combine(est, pops, OPERATIONAL),
        "excluded": sum(1 for r in rows if r["undetermined"])}
    cne = {c: [r for r in cells_rows[c] if not r["earlier_case"]] for c in ("C1", "C2")}
    sens["C_without_earlier_cases"] = {
        c: {"n": len(rr), "k": sum(1 for r in rr if r["critical"]),
            "estimate": hajek(rr, "critical") if rr else None} for c, rr in cne.items()}
    sens["C_without_earlier_cases"]["C"] = combine(
        {c: v["estimate"] for c, v in sens["C_without_earlier_cases"].items()}, pops, ("C1", "C2"))
    result["sensitivity"] = sens
    result["rows"] = rows
    with open(out_path, "w") as f:
        json.dump(result, f, indent=1, ensure_ascii=False)
    print(json.dumps({"answers": len(rows), "missing": len(missing), "malformed": len(malformed),
                      "inconsistent": len(inconsistent), "decision": result["decision"]}, indent=1))


if __name__ == "__main__":
    main()
