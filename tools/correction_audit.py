#!/usr/bin/env python3
"""Scores the blind corrected-date audit (tools/correction_sample.py).

Usage: correction_audit.py DIR [--json]

DIR holds sample.json (the records, with the verifier's corrected date and the
proposal's) and answers-*.json (the auditors' blind answers: a date, a date and
hour, "event", "split" or "unclear"). For each case: the corrected date is
correct when it equals the auditor's (with the hour when either states one); the
proposal's date is compared the same way. Reported per mechanism and overall:
corrected correct, corrected wrong, auditor event/split/unclear (the record
should have been refused), and whether the proposal was right. Wilson 95%
intervals on the corrected-date error rate. Python standard library only.
"""
import argparse
import collections
import glob
import json
import math
import sys
from pathlib import Path


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round((c - r) / d, 4), round((c + r) / d, 4))


def norm(rec_time):
    if not rec_time or not rec_time.get("date"):
        return None
    h = rec_time.get("hour")
    return rec_time["date"] + (" " + h[:2] + ":00" if h else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dir")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    d = Path(a.dir)
    sample = json.load(open(d / "sample.json", encoding="utf-8"))["sample"]
    ans = {}
    for f in sorted(glob.glob(str(d / "answers-*.json"))):
        for x in json.load(open(f, encoding="utf-8")):
            ans[x["case"]] = x
    per = collections.defaultdict(collections.Counter)
    rows = []
    for s in sample:
        r = s["record"]
        a_ = ans.get(s["case"])
        corr = norm(r["commences"])
        prop = norm(r.get("proposed_commences") or {})
        if a_ is None:
            o = "missing_answer"
        else:
            g = a_["answer"].strip()
            if g in ("event", "split", "unclear"):
                o = "should_refuse:" + g
            else:
                # compare on the date, and the hour when either side states one
                gd = g[:10]
                gh = g[11:13] if len(g) > 10 else None
                ch = corr[11:13] if corr and len(corr) > 10 else None
                o = "correct" if corr and corr[:10] == gd and (gh == ch or (gh is None and ch is None)) else "wrong"
        pr = None
        if a_ and o in ("correct", "wrong") and prop:
            pr = "proposal_right" if prop[:10] == a_["answer"][:10] else "proposal_wrong"
        for k in (s["mechanism"], "_all"):
            per[k][o] += 1
            if pr:
                per[k][pr] += 1
        rows.append({"case": s["case"], "mechanism": s["mechanism"], "instrument": r["instrument"], "carrier": r["carrier"],
                     "corrected": corr, "proposed": prop, "auditor": a_ and a_["answer"], "outcome": o,
                     "clause": a_ and a_.get("clause"), "note": a_ and a_.get("note")})
    rep = {}
    for k, c in sorted(per.items()):
        judged = c["correct"] + c["wrong"] + sum(v for kk, v in c.items() if kk.startswith("should_refuse"))
        bad = judged - c["correct"]
        rep[k] = {**dict(c), "judged": judged, "error_rate": round(bad / judged, 4) if judged else None,
                  "error_95": wilson(bad, judged)}
    if a.json:
        print(json.dumps({"per_mechanism": rep, "rows": rows}, ensure_ascii=False, indent=1))
    else:
        for k, v in rep.items():
            print(k, v)
        for r in rows:
            if r["outcome"] != "correct":
                print(json.dumps(r, ensure_ascii=False)[:600])


if __name__ == "__main__":
    main()
