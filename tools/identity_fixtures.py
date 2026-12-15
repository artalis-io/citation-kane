#!/usr/bin/env python3
"""Checks the A2c step-4 identity fixtures (test/regress/step4-identity.json) against a corpus
run made with identities (tools/corpus_run.py; with --witnesses for the levels).

Usage: identity_fixtures.py FIXTURES.json RECORDS.jsonl

  chained       the record keeps its immediate target and the ultimate provision
                (instruction_acts_on), and is never qualified_for_application
  one_to_many   the records of one span share the source occurrence and the group, and
                have distinct members and record digests
Exits 1 on any failure. Python standard library only.
"""
import json
import sys


def main():
    fx = json.load(open(sys.argv[1], encoding="utf-8"))
    recs = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8") if '"operation"' in l]
    bad = 0
    for c in fx["chained"]:
        xs = [x for x in recs if x.get("instrument") == c["instrument"] and x["carrier"].startswith(c["carrier_prefix"])
              and c["immediate_target"] in [t if isinstance(t, str) else t["from"] for t in x.get("targets") or []]]
        ok = bool(xs) and all(x.get("instruction_acts_on") == c["ultimate"] and
                              (x.get("qualification") or {}).get("level") != "qualified_for_application" for x in xs)
        print(f"{'ok' if ok else 'FAIL':5} chained {c['case']}: {len(xs)} records")
        bad += not ok
    for c in fx["one_to_many"]:
        xs = [x for x in recs if x.get("instrument") == c["instrument"] and x["carrier"] == c["carrier"]
              and (x.get("targets") or []) in c["targets"]]
        ids = [x.get("ids") or {} for x in xs]
        ok = (len(xs) == len(c["targets"]) and len({(i.get("text"), tuple(i.get("span") or []), i.get("group")) for i in ids}) == 1
              and len({i.get("member") for i in ids}) == len(ids) and len({i.get("record") for i in ids}) == len(ids))
        print(f"{'ok' if ok else 'FAIL':5} one-to-many {c['case']}: {len(xs)} records")
        bad += not ok
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
