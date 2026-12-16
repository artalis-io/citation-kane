#!/usr/bin/env python3
"""Scores the A2c.5 stage-5 audit of the recovered population (tools/recovered_audit_sample.py).

Usage: recovered_audit_score.py prepare AUDIT_DIR [--batch N]
       recovered_audit_score.py report AUDIT_DIR [--out FILE]

prepare: the first round. Each record is matched to the blind auditor's best-fitting edit and
scored field by field (carrier, instrument, target with scope, operation, old text, new text,
commencement), as the A2c audit was (tools/qualification_audit_score.py `score`). Writes
AUDIT_DIR/adjudication/adj-NN.json, cases for the adjudicators, batches of N (default 25):
  - every record the auditor disagrees with in any field, or flagged `foreign`;
  - every record held below application (to judge the hold), with its reasons and their
    facts: a designation-only target's key and whether it is an established instrument of
    the views; an unestablished target's region and receipt; the group's records;
  - every application-qualified record whose instruction the auditor read as more or fewer
    edits than its group holds (with the group's records);
and AUDIT_DIR/adjudication/boundary-NN.json: every instrument whose blind boundary (first and
last line) differs from the partition's region in more than page furniture and empty lines.

report: joins the verdicts (adjudication/verdict-*.json, boundary-verdict-*.json); a record the
auditor matched in every field, not foreign and not held, is correct. Three outcomes, each a
count, a Wilson 95% interval and the population-weighted estimate (weights N_cell/n_cell from
the manifest, a Hajek ratio) with a bootstrap 95% interval resampling instruments within each
stratum (2,000 resamples):
  1. extraction correctness across the recovered population (every sampled record);
  2. complete transformation correctness among application-qualified records (and the
     reconstruction-critical ones: qualified and wrong);
  3. withheld qualification justified, among unqualified records;
the instruction's group complete among application-qualified records (every edit of the
instruction has a correct record: the adjudicators' group verdicts); and source ownership:
records owned (no span outside the owner's interval, Q_SRC_OWNER, and
the adjudicators' `owned`), and instruments whose region the boundary audit confirms.
Python standard library only.
"""
import argparse
import collections
import glob
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualification_audit_score import score, wilson  # noqa: E402

NAMES = {0: "no witness", 6: "own key not index-confirmed", 7: "own date disagrees", 9: "target ambiguous",
         10: "target missing", 14: "target designation only", 15: "target unestablished",
         16: "target commencement", 17: "second order", 18: "division", 19: "time", 20: "group incomplete",
         21: "source", 22: "untrusted evidence"}
SRC = {1: "unverified", 2: "unresolved neighbouring region", 4: "garbled page", 8: "no extraction receipt",
       16: "receipt mismatch", 32: "owner"}
FIELDS = ("carrier", "instrument", "target", "operation", "old_text", "new_text", "commences")
FURNITURE = re.compile(r"^\s*(\d{1,6}|.*K\s*Ö\s*Z\s*L\s*Ö\s*N\s*Y\s*•.*)?\s*$")


def load_answers(d, pattern):
    out = {}
    for f in sorted(glob.glob(str(d / pattern))):
        for x in json.load(open(f, encoding="utf-8")):
            out[x["case"]] = x
    return out


def best(rec, ans):
    b, bn = None, -1
    for ed in ans.get("edits") or []:
        f = score(rec, ed, ans.get("carrier"))
        n = sum(f.values()) + (2 if f["target"] and f["operation"] else 0)
        if n > bn:
            b, bn = f, n
    return b or {k: False for k in FIELDS}


def reasons(bits):
    return [n for b, n in NAMES.items() if bits >> b & 1]


def slim(x):
    keep = ("carrier", "operation", "targets", "old_text", "new_text", "commences", "group_incomplete",
            "instruction_acts_on", "within", "source")
    return {k: x.get(k) for k in keep if k in x}


def prepare(d, batch):
    man = json.load(open(d / "manifest.json", encoding="utf-8"))
    ans = load_answers(d, "answers-*.json")
    views = Path(man["views"])
    idx = {}
    for line in open(views / "mk" / "instruments" / "index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        idx[r["key"]] = r
    groups = collections.defaultdict(list)
    run = Path(man["run"])
    files = {s["record"]["file"] for s in man["sample"]}
    for line in open(run / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" in x and x.get("file") in files:
            groups[(x["file"], x["ids"]["group"])].append(x)
    cases, missing = [], []
    for s in man["sample"]:
        rec, a = s["record"], ans.get(s["case"])
        if a is None:
            missing.append(s["case"])
            continue
        f = best(rec, a)
        disputed = [k for k in FIELDS if not f[k]]
        q = rec.get("qualification") or {}
        held = not s["qualified"]
        grp = groups[(rec["file"], rec["ids"]["group"])]
        n_aud = len([e for e in a.get("edits") or [] if e.get("operation") != "NONE"])
        group_diff = s["qualified"] and n_aud != len(grp)
        if not (disputed or a.get("foreign") or held or group_diff):
            continue
        c = {"case": s["case"], "file": str(views / "mk" / "instruments" / rec["file"]),
             "line": None, "promulgated": idx.get(rec["instrument"], {}).get("date"),
             "disputed": disputed, "pipeline_record": slim(rec), "level": q.get("level"),
             "auditor": a}
        if held:
            facts = {}
            hr = reasons(q.get("all", q.get("reasons", 0)))
            if "target designation only" in hr or "target unestablished" in hr:
                facts["targets"] = []
                for t in rec.get("targets") or []:
                    k = (t if isinstance(t, str) else t.get("from", "")).split(" ")[0]
                    r = idx.get(k)
                    facts["targets"].append({"key": k, "target_in_index": bool(r and r.get("file")),
                                             "established": bool(r and r.get("established")),
                                             "source": (r or {}).get("source")})
            if "source" in hr:
                facts["source"] = [n for b, n in SRC.items() if (rec.get("source") or 0) & b]
            c["hold_reasons"] = hr
            c["facts"] = facts
        if held or group_diff or "group incomplete" in c.get("hold_reasons", []):
            c["group_records"] = [dict(slim(x), level=(x.get("qualification") or {}).get("level")) for x in grp]
        cases.append(c)
    # the carrier's line, from the packets
    pk = {p["case"]: p for p in json.load(open(d / "packets.json", encoding="utf-8"))}
    for c in cases:
        c["line"] = pk[c["case"]]["line"]
    out = d / "adjudication"
    out.mkdir(exist_ok=True)
    for i in range(0, len(cases), batch):
        (out / f"adj-{i // batch + 1:02d}.json").write_text(
            json.dumps(cases[i:i + batch], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # boundaries
    bans = load_answers(d, "boundary-answers-*.json")
    bcases = []
    for case, reg in sorted(man["boundary_regions"].items()):
        a = bans.get(case)
        if a is None:
            missing.append(case)
            continue
        t = Path(reg["issue_text"]).read_bytes()
        lines = t.decode("utf-8", "replace").split("\n")
        rs = t.count(b"\n", 0, reg["start"]) + 1
        re_ = t.count(b"\n", 0, max(reg["end"] - 1, reg["start"])) + 1
        diff = set(range(rs, re_ + 1)) ^ set(range(a.get("first_line") or 0, (a.get("last_line") or -1) + 1))
        substantive = sorted(n for n in diff if 1 <= n <= len(lines) and not FURNITURE.match(
            lines[n - 1].replace("\f", "")))
        if substantive or a.get("intruders") or a.get("outside"):
            bcases.append({"case": case, "instrument": reg["instrument"], "issue_text": reg["issue_text"],
                           "region_lines": [rs, re_], "auditor": a,
                           "differing_lines": substantive[:40], "differing_count": len(substantive)})
    for i in range(0, len(bcases), batch):
        (out / f"boundary-{i // batch + 1:02d}.json").write_text(
            json.dumps(bcases[i:i + batch], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"records": len(man["sample"]), "to_adjudicate": len(cases),
                      "boundaries": len(man["boundary_regions"]), "boundaries_to_adjudicate": len(bcases),
                      "missing_answers": missing}, indent=1))


def estimate(rows, strata_of, y, rnd):
    """Hajek estimate of the mean of y over the population, with a bootstrap resampling
    instruments within strata."""
    if not rows:
        return None
    w = sum(r["weight"] for r in rows)
    est = sum(r["weight"] * y(r) for r in rows) / w
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        by[strata_of(r)][r["instrument"]].append(r)
    boots = []
    for _ in range(2000):
        num = den = 0.0
        for st, ins in by.items():
            keys = list(ins)
            for _ in keys:
                for r in ins[rnd.choice(keys)]:
                    num += r["weight"] * y(r)
                    den += r["weight"]
        boots.append(num / den)
    boots.sort()
    return {"estimate": round(est, 4), "bootstrap_95": [round(boots[49], 4), round(boots[1949], 4)]}


def report(d, out, recheck=None):
    man = json.load(open(d / "manifest.json", encoding="utf-8"))
    # the carrier-wide recheck (A2c.6): adjudication saw only the sampled record's group, but
    # one carrier's edits can fall in several groups; a recheck verdict replaces the group
    # judgement by the carrier's
    rechk = {}
    for f in sorted(glob.glob(str(Path(recheck) / "verdict-*.json"))) if recheck else []:
        for x in json.load(open(f, encoding="utf-8")):
            if x.get("audit") == "stage5":
                rechk[x["case"]] = bool(x["carrier_complete"])
    ans = load_answers(d, "answers-*.json")
    ver = load_answers(d, "adjudication/verdict-*.json")
    bver = load_answers(d, "adjudication/boundary-verdict-*.json")
    bans = load_answers(d, "boundary-answers-*.json")
    rows = []
    for s in man["sample"]:
        a = ans.get(s["case"])
        if a is None:
            continue
        f = best(s["record"], a)
        v = ver.get(s["case"])
        agreed = all(f.values()) and not a.get("foreign")
        correct = bool(v["record_correct"]) if v else agreed
        q = s["record"].get("qualification") or {}
        rows.append({"case": s["case"], "stratum": f"{s['mechanism']}/{'qualified' if s['qualified'] else 'unqualified'}",
                     "mechanism": s["mechanism"], "qualified": s["qualified"], "instrument": s["instrument"],
                     "weight": s["weight"], "correct": correct, "adjudicated": v is not None,
                     "severity": (v or {}).get("severity", "none") if not correct else "none",
                     "wrong_fields": (v or {}).get("wrong_fields", [k for k in FIELDS if not f[k]]) if not correct else [],
                     "owned": ((v or {}).get("owned", True)) and not ((s["record"].get("source") or 0) & 32),
                     "hold_justified": (v or {}).get("hold_justified") if not s["qualified"] else None,
                     "hold_reasons": reasons(q.get("all", q.get("reasons", 0))) if not s["qualified"] else [],
                     "auditor_correct": (v or {}).get("auditor_correct", True),
                     # the instruction's records exactly the source's edits: the adjudicator's
                     # judgement where the group was put to them, else the auditor's edit count
                     # agreed with the group's records
                     "group_ok": rechk.get(s["case"], ((v or {}).get("group") or {}).get("complete_and_correct", True))})
    rnd = random.Random(1)
    st = lambda r: r["stratum"]

    def outcome(sub, y):
        k = sum(1 for r in sub if y(r))
        return {"n": len(sub), "k": k, "proportion": round(k / len(sub), 4) if sub else None,
                "wilson_95": wilson(k, len(sub)), "weighted": estimate(sub, st, lambda r: 1.0 if y(r) else 0.0, rnd)}

    qual = [r for r in rows if r["qualified"]]
    unq = [r for r in rows if not r["qualified"]]
    rep = {"version": "cik-recovered-audit-report/1", "records": len(rows), "sample": len(man["sample"]),
           "adjudicated": sum(r["adjudicated"] for r in rows),
           "extraction_correctness": outcome(rows, lambda r: r["correct"]),
           "extraction_by_stratum": {s: outcome([r for r in rows if r["stratum"] == s], lambda r: r["correct"])
                                     for s in sorted({r["stratum"] for r in rows})},
           "application_complete_correctness": outcome(qual, lambda r: r["correct"]),
           "reconstruction_critical": [{"case": r["case"], "stratum": r["stratum"], "severity": r["severity"],
                                        "wrong_fields": r["wrong_fields"]} for r in qual if not r["correct"]],
           "application_group_complete": outcome(qual, lambda r: r["group_ok"]),
           "application_record_and_group": outcome(qual, lambda r: r["correct"] and r["group_ok"]),
           "group_incomplete_cases": [r["case"] for r in qual if not r["group_ok"]],
           "withheld_justified": outcome(unq, lambda r: bool(r["hold_justified"])),
           "withheld_unjustified": [{"case": r["case"], "stratum": r["stratum"], "reasons": r["hold_reasons"],
                                     "correct": r["correct"]} for r in unq if r["hold_justified"] is False],
           "withheld_by_reason": dict(collections.Counter(
               (" + ".join(r["hold_reasons"]), bool(r["hold_justified"])).__repr__() for r in unq)),
           "ownership_records": outcome(rows, lambda r: r["owned"]),
           "wrong_by_severity": dict(collections.Counter(r["severity"] for r in rows if not r["correct"])),
           "wrong_fields": dict(collections.Counter(f for r in rows if not r["correct"] for f in r["wrong_fields"])),
           "auditor_error_rate_on_adjudicated": round(
               sum(1 for r in rows if r["adjudicated"] and not r["auditor_correct"]) /
               max(1, sum(r["adjudicated"] for r in rows)), 4)}
    bound = []
    for case, reg in sorted(man["boundary_regions"].items()):
        if case not in bans:
            continue
        v = bver.get(case)
        bound.append({"case": case, "instrument": reg["instrument"],
                      "region_correct": bool(v["region_correct"]) if v else True, "adjudicated": v is not None,
                      "note": (v or {}).get("evidence")})
    rep["boundaries"] = {"instruments": len(bound), "region_correct": sum(b["region_correct"] for b in bound),
                         "adjudicated": sum(b["adjudicated"] for b in bound),
                         "wrong": [b for b in bound if not b["region_correct"]]}
    o = Path(out) if out else d / "report.json"
    o.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k not in ("reconstruction_critical", "withheld_unjustified")},
                     ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("mode", choices=("prepare", "report"))
    ap.add_argument("dir")
    ap.add_argument("--batch", type=int, default=25)
    ap.add_argument("--out", default=None)
    ap.add_argument("--recheck", default=None, help="carrier-wide recheck directory (report only)")
    a = ap.parse_args()
    if a.mode == "prepare":
        prepare(Path(a.dir), a.batch)
    else:
        report(Path(a.dir), a.out, a.recheck)


if __name__ == "__main__":
    main()
