#!/usr/bin/env python3
"""Regression fixtures: correct records that must be accepted, wrong ones that must not.

Usage: fixture_check.py FIXTURES.json RECORDS.jsonl [--require | --forbid]

FIXTURES.json lists records (instrument, carrier, operation, targets) known
correct from an audit and refused by a conservative check; RECORDS.jsonl is a
corpus run (tools/corpus_run.py). Reports, per fixture, whether the run
accepts it. --require fails unless every fixture is accepted (for the step
that resolves them). --forbid takes negative fixtures (records an audit found
wrong): each must be refused, or accepted only with its audited
truth_commences (a corrected date); any other acceptance fails. Python
standard library only.
"""
import argparse
import json
import sys


def key(x, with_old=False):
    k = (x["instrument"], x["carrier"], x["operation"], json.dumps(x.get("targets") or [], sort_keys=True,
                                                                  ensure_ascii=False))
    return k + ((x.get("old_text") or "",) if with_old else ())


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("fixtures")
    ap.add_argument("records")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--require", action="store_true")
    g.add_argument("--forbid", action="store_true")
    a = ap.parse_args()
    cases = json.load(open(a.fixtures, encoding="utf-8"))["cases"]
    # a fixture naming its old text is matched on it too: sibling records share the rest
    # (one designation, several pairs: cor-287)
    want = {key(c, "old_text" in c): c for c in cases}
    got = {}
    for line in open(a.records, encoding="utf-8"):
        x = json.loads(line)
        if "operation" not in x:
            continue
        for k in (key(x), key(x, True)):
            if k in want and k not in got:
                got[k] = x
    if a.forbid:
        bad = 0
        for k, c in want.items():
            x = got.get(k)
            if x is None:
                st = "absent"
            elif x.get("support") != "supported":
                st = "refused " + ",".join(x.get("refusal") or [])
            elif c.get("truth_commences") and (x.get("commences") or {}).get("date") == c["truth_commences"]:
                st = "accepted with the audited date"
            else:
                st = "WRONGLY ACCEPTED"
                bad += 1
            print(f"{st:40} {c.get('case', '')} {c['carrier']} {c['operation']}")
        print(f"negative fixtures wrongly accepted: {bad} of {len(want)}")
        sys.exit(1 if bad else 0)
    accepted = 0
    for k, c in want.items():
        x = got.get(k)
        st = "absent" if x is None else ("accepted" if x.get("support") == "supported" else
                                         "refused " + ",".join(x.get("refusal") or []))
        accepted += st == "accepted"
        print(f"{st:40} {c['carrier']} {c['operation']}")
    print(f"fixtures accepted: {accepted} of {len(want)}")
    if a.require and accepted != len(want):
        sys.exit(1)


if __name__ == "__main__":
    main()
