#!/usr/bin/env python3
"""Scores the A2c blind field audit: operation, target and text of each sampled record.

Usage: field_audit.py SAMPLE_DIR FIELDS_DIR

SAMPLE_DIR holds sample.json (tools/correction_sample.py) and the commencement
answers (answers-*.json, tools/correction_audit.py); FIELDS_DIR holds the field
auditors' answers-*.json (INSTRUCTIONS.md there). A record matches an auditor
edit when the operation is equal, the target address is equal after whitespace
normalisation (a range's two ends, and each of several targets, among the
auditor's edits of that operation), the old text is equal (REPLACE_TEXT, REPEAL_TEXT) and the new
text begins and ends with the auditor's first and last words (normalised
whitespace and quotation marks). Each field is scored on its own; a record is
complete-correct when one auditor edit matches every field and its commencement
answer agrees. Reports per mechanism and overall, with Wilson 95% intervals on
the error rate. Python standard library only.
"""
import argparse
import collections
import glob
import json
import math
import os
import re


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0.0, c - h), 4), round(min(1.0, c + h), 4))


def norm(s):
    s = (s or "").replace("„", "").replace("”", "").replace("“", "").replace('"', "")
    return re.sub(r"\s+", " ", s).strip()


def words(s):
    return norm(s).split(" ") if norm(s) else []


FOLD = str.maketrans({"ü": "U", "Ü": "U", "ö": "O", "Ö": "O", "ő": "O", "ű": "U", "é": "E", "á": "A", "í": "I", "ó": "O", "ú": "U"})


def addr(s):
    """Notation only: the canonical grammar's annex form, issuer case and accents."""
    s = re.sub(r"\s+", " ", (s or "").strip())
    s = re.sub(r"(\d+)\. (?:számú )?melléklet", r"melleklet:\1", s)
    s = re.sub(r"(\d+(?:/[A-Z])?)\. alcím", r"alcim:\1", s)
    head, sp, rest = s.partition(" ")
    return head.translate(FOLD).upper().replace("-", "") + sp + rest


def fields(rec, ed, edits):
    op = rec["operation"] == ed.get("operation")
    same_op = {addr(e.get("target")) for e in edits if e.get("operation") == rec["operation"]
               and isinstance(e.get("target"), str)}
    tg = len(rec["targets"]) >= 1
    for t in rec["targets"]:
        if isinstance(t, dict):  # a range: the auditor names (at least) both ends
            tg = tg and addr(t["from"]) in same_op and addr(t["to"]) in same_op
        else:
            tg = tg and isinstance(ed.get("target"), str) and addr(ed.get("target")) == addr(t) \
                if len(rec["targets"]) == 1 else tg and addr(t) in same_op
    if rec["operation"] in ("REPLACE_TEXT", "REPEAL_TEXT"):
        old = norm(rec.get("old_text")) == norm(ed.get("old_text"))
    else:
        old = True
    if rec["operation"] in ("REPLACE_TEXT", "REENACT", "INSERT"):
        nw = words(rec.get("new_text"))
        h, t = words(ed.get("new_text_head")), words(ed.get("new_text_tail"))
        many = len(rec["targets"]) > 1 or any(isinstance(x, dict) for x in rec["targets"])
        quoted = [e for e in edits if e.get("new_text_head")]
        if many and quoted:  # one quotation over several units: the first unit's head, the last's tail
            h, t = words(quoted[0].get("new_text_head")), words(quoted[-1].get("new_text_tail"))
        new = bool(nw) and nw[: len(h)] == h and (not t or nw[-len(t):] == t)
    else:
        new = True
    return {"operation": op, "target": tg, "old_text": old, "new_text": new}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sample_dir")
    ap.add_argument("fields_dir")
    a = ap.parse_args()
    sample = json.load(open(os.path.join(a.sample_dir, "sample.json")))["sample"]
    cases = [s["case"] for s in sample]
    date_ans = {}
    for f in glob.glob(os.path.join(a.sample_dir, "answers-*.json")):
        for x in json.load(open(f)):
            date_ans[x["case"]] = x["answer"]
    fans = {}
    for f in glob.glob(os.path.join(a.fields_dir, "answers-*.json")):
        for x in json.load(open(f)):
            fans[x["case"]] = x
    tally = collections.defaultdict(collections.Counter)
    rows = []
    for case, s in zip(cases, sample):
        rec = s["record"]
        if case not in fans:
            tally[s["mechanism"]]["missing"] += 1
            continue
        best, bestn = None, -1
        for ed in fans[case].get("edits", []):
            f = fields(rec, ed, fans[case].get("edits", []))
            n = sum(f.values())
            if n > bestn:
                best, bestn = f, n
        if best is None:
            best = {"operation": False, "target": False, "old_text": False, "new_text": False}
        da = date_ans.get(case)
        c = rec.get("commences") or {}
        date_ok = da not in (None, "event", "split", "unclear") and c.get("date") == da[:10]
        best["commences"] = date_ok
        complete = all(best.values())
        for m in (s["mechanism"], "_all"):
            t = tally[m]
            t["judged"] += 1
            for k, v in best.items():
                t[k + "_ok"] += v
            t["complete_ok"] += complete
        if not complete:
            rows.append({"case": case, "mechanism": s["mechanism"], "carrier": rec["carrier"],
                         "operation": rec["operation"], "targets": rec["targets"],
                         "failed": [k for k, v in best.items() if not v],
                         "auditor": fans[case].get("edits"), "note": fans[case].get("note")})
    for m in sorted(tally):
        t = tally[m]
        n = t["judged"]
        out = {"judged": n}
        for k in ("operation", "target", "old_text", "new_text", "commences", "complete"):
            out[k] = f'{t[k + "_ok"]}/{n} wrong95={wilson(n - t[k + "_ok"], n)}'
        if t["missing"]:
            out["missing"] = t["missing"]
        print(m, json.dumps(out))
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
