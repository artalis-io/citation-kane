#!/usr/bin/env python3
"""The A2c regression check over previously observed critical errors.

Usage: a2c_regress.py CASES.json PREDICTIONS.jsonl --gold LABELS.jsonl [--json] [--require]

CASES.json lists incorrect results a frozen pipeline accepted (by gold record
id, or "spurious:CARRIER|OPERATION|TARGET" for an accepted record with no gold
edit), each with its failure class, the checks predicted to prevent it and the
predicted outcome. This tool measures the predictions file with the frozen
tools/a2b_measure.py (schema 3) and reports, per case, whether the error is
still accepted and, if not, how it was prevented: exact, grouping (content
right, records grouped differently), refused, or omitted. A case is
"demonstrated" only by this executable check, never by the matrix's
prediction. --require fails unless every critical case is prevented.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a2b_measure as am  # noqa: E402


def spur_key(p):
    t = p.get("targets") or []
    t0 = t[0] if t and isinstance(t[0], str) else (t[0]["from"] if t else "")
    return f"spurious:{p['carrier']}|{p['operation']}|{t0}"


def run(cases, pred, gold):
    am.SCHEMA = 3
    m = am.measure(gold, pred)
    byid = {p["id"]: p for p in pred}
    bad_gold, bad_spur = {}, set()
    for sev, lst in m["incorrect_accepted_cases"].items():
        for c in lst:
            if "gold" in c:
                bad_gold[c["gold"]] = (sev, c["fields"])
            else:
                bad_spur.add(spur_key(byid[c["pred"]]))
    why = {g: k for k, ids in m["supported_not_exact_cases"].items() for g in ids}
    gsup = {g["id"]: g.get("support") for g in gold}
    out = []
    for c in cases:
        cid = c["case"]
        if cid.startswith("spurious:"):
            st = "still_accepted" if cid in bad_spur else "prevented"
            how = None if cid in bad_spur else "not_accepted_or_grouping"
        elif cid in bad_gold:
            st, how = "still_accepted", ",".join(bad_gold[cid][1])
        elif gsup.get(cid) != "supported":
            st, how = "prevented", "not_accepted (gold " + str(gsup.get(cid)) + ")"
        else:
            st, how = "prevented", why.get(cid, "exact")
        out.append({**c, "status": st, "how": how})
    return out, m


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cases")
    ap.add_argument("predictions")
    ap.add_argument("--gold", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--require", action="store_true")
    a = ap.parse_args()
    cases = json.load(open(a.cases, encoding="utf-8"))["cases"]
    pred = [json.loads(l) for l in open(a.predictions, encoding="utf-8")]
    gold = [json.loads(l) for l in open(a.gold, encoding="utf-8")]
    rows, m = run(cases, pred, gold)
    if a.json:
        print(json.dumps({"rows": rows, "records": m["records"]}, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            print(f"{r['status']:15} {r['how'] or '':28} {r['severity']:8} {r['class']:13} {r['case']}")
    by = collections.Counter((r["severity"], r["status"]) for r in rows)
    cls = collections.Counter((r["class"], r["status"]) for r in rows)
    print("by severity:", dict(sorted(by.items())))
    print("by class:", dict(sorted(cls.items())))
    if a.require and any(r["status"] != "prevented" and r["severity"] == "critical" for r in rows):
        sys.exit(1)


if __name__ == "__main__":
    main()
