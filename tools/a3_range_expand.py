#!/usr/bin/env python3
"""A3 Phase 2.2: range granularity between records and ledger operations (a report).

For each census instruction where the ledger has more operations than the covering mode-A
records have Mt. target units and a record carries a range target (`{from, to}`), expand both
sides into their constituent historical targets and compare:
- **record side** (never the ledger): the range's members are the units of the reconstruction
  run's state (base plus applied history) that are direct children of the range's parent and lie
  between `from` and `to` in document order, at the last grid date before the operation's time
  (the units it replaces) and at the first grid date on or after it (the units it leaves); an
  endpoint the states do not have (an insertion not applied) is expanded by label sequence and
  marked so;
- **ledger side**: each operation's Mt. unit, a ledger range expanded the same way.
Result per instruction: equivalent, superset (records cover more), subset (records cover less)
or mismatch (each side has units the other lacks). The ledger is read here only through the
reconciliation report; nothing here is an input of modes A or B or the guard.

  a3_range_expand.py --reconcile RECONCILE.json --census CENSUS.json
                    --records R --run RUN_DIR --out OUT.json

Python standard library only.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

MT = "TV/2012/1"


def strip(t):
    return t[len(MT) + 1:] if t.startswith(MT + " ") else t


def parent(a):
    p = a.split(" ")
    return " ".join(p[:-1]) if len(p) > 2 else ""


def label_seq(lo, hi):
    """Labels from lo to hi by sequence: (3a)..(3c), (3)..(5), a)..c), 205..206."""
    m1 = re.fullmatch(r"(\(?)(\d+)([a-z]?)(\)?)", lo)
    m2 = re.fullmatch(r"(\(?)(\d+)([a-z]?)(\)?)", hi)
    if m1 and m2:
        o, c = m1.group(1), m1.group(4)
        if m1.group(2) == m2.group(2) and m1.group(3) and m2.group(3):
            return [f"{o}{m1.group(2)}{chr(x)}{c}" for x in range(ord(m1.group(3)), ord(m2.group(3)) + 1)]
        if not m1.group(3) and not m2.group(3):
            return [f"{o}{x}{c}" for x in range(int(m1.group(2)), int(m2.group(2)) + 1)]
    m1, m2 = re.fullmatch(r"([a-z])\)", lo), re.fullmatch(r"([a-z])\)", hi)
    if m1 and m2:
        return [f"{chr(x)})" for x in range(ord(m1.group(1)), ord(m2.group(1)) + 1)]
    return None


class States:
    def __init__(self, run):
        """run: a validated Run (a3_engine_config)"""
        self.run = run
        self.dates = run.dates()
        self.cache = {}

    def order(self, d):
        if d not in self.cache:
            out = []
            for u in self.run.units(d):
                out.append((u["address"], u["state"]))
            self.cache[d] = out
        return self.cache[d]

    def members(self, d, lo, hi):
        """Direct children of lo's parent between lo and hi in document order at date d."""
        par = parent(lo)
        kids = [a for a, _ in self.order(d) if a != par and parent(a) == par and len(a.split(" ")) == len(lo.split(" "))]
        if lo in kids and hi in kids:
            i, j = kids.index(lo), kids.index(hi)
            return kids[i:j + 1] if i <= j else None
        return None


def seq_units(lo, hi):
    seq = label_seq(lo.split(" ")[-1], hi.split(" ")[-1])
    if seq is None:
        return None
    par = parent(lo)
    return [(par + " " + s).strip() if par else ("§ " + s if lo.startswith("§ ") else s) for s in seq]


def expand(states, t, eff, op):
    """(before members, after members, how) of a target (string or range) at time eff. An
    insertion's constituents are the units it creates (its label sequence); any other operation's
    are the units the state has between the endpoints (membership at its date)."""
    if not isinstance(t, dict):
        a = strip(t)
        return [a], [a], "unit"
    lo, hi = strip(t["from"]), strip(t["to"])
    if op == "INSERT":
        x = seq_units(lo, hi)
        return (x, x, "insertion: label sequence") if x else (None, None, "unexpandable")
    before = [d for d in states.dates if eff and d < eff]
    after = [d for d in states.dates if eff and d >= eff]
    b = states.members(before[-1], lo, hi) if before else None
    a = states.members(after[0], lo, hi) if after else None
    if b is None and a is None:
        x = seq_units(lo, hi)
        return (x, x, "label_sequence (endpoints in no state)") if x else (None, None, "unexpandable")
    return b or [], a or [], "state_membership"


def ledger_units(u):
    m = re.match(r"(.*?)(\(?\d+[a-z]?\)?|[a-z]\))\s*[–-]\s*(\(?\d+[a-z]?\)?|[a-z]\))$", u)
    if m and "§" in u:
        seq = label_seq(m.group(2), m.group(3))
        if seq:
            return [(m.group(1) + s).strip() for s in seq]
    return [u]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reconcile", required=True)
    ap.add_argument("--census", required=True)
    ap.add_argument("--records", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    G = a3_engine_config.guard("a3_range_expand", a)
    run = G.open(a.run)
    G.ready()
    rec = json.load(open(a.reconcile))
    cen = json.load(open(a.census))["instructions"]
    recs = {}
    for line in open(a.records, encoding="utf-8"):
        if '"TV/2012/1 ' not in line:
            continue
        x = json.loads(line)
        if "ids" in x:
            recs[x["ids"]["record"]] = x
    ids = {}
    for k, i in enumerate(cen):
        cov = [recs[c] for c in i["covered"] if c in recs]
        nt = sum(1 for c in cov for t in c["targets"] if (t["from"] if isinstance(t, dict) else t).startswith(MT + " "))
        rng = any(isinstance(t, dict) for c in cov for t in c["targets"])
        if rng and len(rec["instruction_to_ops"][str(k)]) > nt:
            ids[k] = i
    states = States(run)
    rows = []
    for k, i in sorted(ids.items()):
        ops = [rec["ops"][n] for n in rec["instruction_to_ops"][str(k)]]
        lset = []
        for o in ops:
            for u in ledger_units(o["mt_unit"] or ""):
                if u not in lset:
                    lset.append(u)
        rb, ra, hows, rtargets = [], [], [], []
        for c in i["covered"]:
            x = recs[c]
            eff = (x.get("commences") or {}).get("date")
            for t in x["targets"]:
                s = t["from"] if isinstance(t, dict) else t
                if not s.startswith(MT + " "):
                    continue
                b, af, how = expand(states, t, eff, x["operation"])
                rtargets.append({"record": c[:16], "operation": x["operation"], "target": t, "effective": eff, "how": how,
                                 "before": b, "after": af})
                hows.append(how)
                for u in (b or []) + (af or []):
                    if u not in rb:
                        rb.append(u)
        L, R = set(lset), set(rb)
        res = "equivalent" if L == R else "superset" if R > L else "subset" if R < L else "mismatch"
        rows.append({"instrument": i["instrument"], "provision": i["provision"], "item": i["item"],
                     "ledger_ops": [{"operation": o["operation"], "mt_unit": o["mt_unit"]} for o in ops],
                     "ledger_units": lset, "record_units": rb, "record_targets": rtargets, "result": res,
                     "records_only": sorted(R - L), "ledger_only": sorted(L - R)})
    out = {"version": "cik-a3-p22-range-expansion/1", "run": run.path,
           "counts": {r: sum(1 for x in rows if x["result"] == r) for r in ("equivalent", "superset", "subset", "mismatch")},
           "rows": rows}
    G.dump(out, a.out, indent=1, ensure_ascii=False)
    print(json.dumps(out["counts"]))
    for x in rows:
        print(x["result"], x["instrument"], x["provision"], x["item"], "| ledger", x["ledger_units"], "| records", x["record_units"],
              "|", sorted({t["how"] for t in x["record_targets"]}))


if __name__ == "__main__":
    main()
