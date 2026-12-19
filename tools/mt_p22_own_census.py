#!/usr/bin/env python3
"""Experimental A3, Phase 2.2 workstream 4: every unit-date whose state differs between a run and
its reference (the Phase 2.1 int-all run of the same mode), at every run date.

A unit-date's value is its state line's (state, determined, own_determined,
existence_determined, text, own_text, title). Each difference is classed:
- `undetermined->determined` (full or own text), with the consensus record (components, admissible
  interpretations, constraint evidence) when the run's line carries one, else the cause
  `split correction`;
- `determined->undetermined`;
- `determined, value changed` (text, state or title differ while determined in both);
- `only in run` / `only in reference` (the unit exists in one state only);
- `other` (a change in undetermined lines only).
Reads states only; no truth.

  tools/mt_p22_own_census.py --ref DIR --run NAME=DIR [--run ...] --dates FILE --out FILE
"""
import argparse
import collections
import json
import os
import sys

KEYS = ("state", "determined", "own_determined", "existence_determined", "text", "own_text", "title")
FORBIDDEN = ("/phase2/readers", "/phase2/score", "/p21/eval", "/eval-dev")


def load(d, date):
    return {u["address"]: u for u in map(json.loads, open(os.path.join(d, "states", date + ".jsonl"), encoding="utf-8"))}


def kind(r, u):
    if r is None:
        return "only in run"
    if u is None:
        return "only in reference"
    if (u["determined"] and not r["determined"]) or (u["own_determined"] and not r["own_determined"]):
        return "undetermined->determined"
    if (r["determined"] and not u["determined"]) or (r["own_determined"] and not u["own_determined"]):
        return "determined->undetermined"
    if r["determined"] or r["own_determined"]:
        return "determined, value changed"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", action="append", required=True, help="MODE=DIR")
    ap.add_argument("--run", action="append", required=True, help="NAME=DIR (mode: the name's last letter)")
    ap.add_argument("--dates", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for x in a.ref + a.run + [a.out]:
        for f in FORBIDDEN:
            if f in os.path.realpath(x.split("=")[-1]):
                sys.exit(f"refused: {x}")
    refs = dict(x.split("=", 1) for x in a.ref)
    dates = [x.strip() for x in open(a.dates) if x.strip()]
    rep = {"version": "cik-a3-p22-own-census/1", "refs": refs, "runs": {}}
    for spec in a.run:
        name, d = spec.split("=", 1)
        ref = refs[name[-1]]
        items = []
        for date in dates:
            R, U = load(ref, date), load(d, date)
            for ad in sorted(set(R) | set(U)):
                r, u = R.get(ad), U.get(ad)
                if r is not None and u is not None and all(r.get(k) == u.get(k) for k in KEYS):
                    continue
                k = kind(r, u)
                it = {"date": date, "unit": ad, "kind": k,
                      "before": {x: (r or {}).get(x) for x in ("state", "determined", "own_determined")},
                      "after": {x: (u or {}).get(x) for x in ("state", "determined", "own_determined")}}
                if k == "undetermined->determined":
                    c = (u or {}).get("consensus")
                    it["cause"] = "consensus" if c else "split correction"
                    if c:
                        it["consensus"] = c
                    it["text"] = u.get("text") if u.get("determined") else u.get("own_text")
                if k == "determined, value changed":
                    it["changed"] = [x for x in KEYS if r.get(x) != u.get(x)]
                items.append(it)
        cnt = collections.Counter((i["kind"], i.get("cause")) for i in items)
        rep["runs"][name] = {"dir": d, "ref": ref, "counts": {f"{k}{' / ' + c if c else ''}": v for (k, c), v in sorted(cnt.items(), key=str)},
                             "units": len({i["unit"] for i in items}), "items": items}
        print(name, json.dumps(rep["runs"][name]["counts"], ensure_ascii=False), file=sys.stderr)
    json.dump(rep, open(a.out, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
