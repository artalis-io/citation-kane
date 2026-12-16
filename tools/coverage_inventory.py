#!/usr/bin/env python3
"""The coverage inventory (A2c.5): what stricter source qualification removed, held or recovered.

Usage: coverage_inventory.py --run RUN_DIR [--baseline RUN_DIR] [--views DIR] [--data DIR]
                             [--out FILE]

Every baseline record (default eval/a2c-corpus/run-step4c) is accounted for against a run
over the views (RUN_DIR, tools/corpus_run.py --regions; --views, the tools/view_run.py
directory), matched by instrument, carrier, operation and targets:

  unread      a baseline record no record of the new run matches: its instrument has no
              established region (the region's class and why, from the partition), or its
              text lies outside its instrument's established region
  held        a new record that a source condition holds (Q_PRE_SOURCE), with the
              conditions
  recovered   a record qualified for application now and not in the baseline, by mechanism:
                target_now_indexed       structural in the baseline (a target's key unknown);
                                         the key is now an established instrument
                recovered_instrument     its instrument had no file of its own
                previously_concatenated  refused in the baseline; its file held another
                                         instrument too
                other                    any other change
              listed per instrument, for the audit of the recovered population

Nothing is dropped from the accounting: unread records stay listed, by level, so a precision
gain cannot hide material that disappeared. Writes OUT (default RUN_DIR/coverage-inventory
.json). Python standard library only.
"""
import argparse
import collections
import json
import os
from pathlib import Path

Q_PRE_SOURCE = 1 << 21
SRC = {2: "unresolved_neighbour", 4: "garbled_page", 8: "no_receipt", 16: "receipt_mismatch", 32: "owner"}
WHY = ["no_entry", "no_heading", "no_structure", "ambiguous", "annex", "unclassified", "no_contents"]


def key_of(x):
    return (x["instrument"], x["carrier"], x["operation"],
            json.dumps(x.get("targets") or [], ensure_ascii=False, sort_keys=True))


def level(x):
    return (x.get("qualification") or {}).get("level", "refused")


def load(run):
    recs = collections.defaultdict(list)
    for line in open(Path(run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" in x:
            recs[key_of(x)].append(x)
    return recs


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--baseline", default=None)
    ap.add_argument("--views", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    data = Path(a.data)
    base_dir = Path(a.baseline) if a.baseline else data / "eval" / "a2c-corpus" / "run-step4c"
    views = Path(a.views) if a.views else Path(a.run).parent / "views"
    base, new = load(base_dir), load(a.run)
    base_idx = {}
    for line in open(data / "mk" / "instruments" / "index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r.get("key"):
            base_idx.setdefault(r["key"], r)
    parts = {}
    for line in open(data / "eval" / "a2c5" / "ingest" / "partitions.jsonl", encoding="utf-8"):
        x = json.loads(line)
        parts[Path(x["file"]).stem] = x
    established = set()
    for line in open(views / "mk" / "instruments" / "index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r.get("file"):
            established.add(r["key"])
    new_instruments = {k[0] for k in new}

    def region_reason(key):
        r = base_idx.get(key)
        p = parts.get(r["issue"]) if r else None
        if not p:
            return "issue not partitioned"
        regs = [g for g in p["regions"] if g[3] == key]
        if not regs:
            return "no region carries the key (no heading under the verifier's grammar)"
        g = regs[0]
        if g[2] == "unresolved":
            return "unresolved: " + "+".join(n for b, n in enumerate(WHY) if g[5] & (1 << b))
        return g[2]

    unread = []
    for k, bs in base.items():
        if k in new:
            continue
        inst = k[0]
        why = (region_reason(inst) if inst not in established else
               "outside its instrument's established region (unresolved text)")
        for b in bs:
            unread.append({"instrument": inst, "carrier": k[1], "operation": k[2], "targets": b.get("targets"),
                           "baseline_level": level(b), "why": why, "file": b.get("file")})
    held = []
    for k, xs in new.items():
        for x in xs:
            q = x.get("qualification") or {}
            r = q.get("all", q.get("reasons", 0))  # policy 2 reports every failing reason
            if r & Q_PRE_SOURCE:
                held.append({"instrument": k[0], "carrier": k[1], "operation": k[2],
                             "conditions": [n for b, n in SRC.items() if (x.get("source") or 0) & b],
                             "baseline_level": level(base[k][0]) if k in base else None})
    recovered = []
    for k, xs in new.items():
        nq = sum(level(x) == "qualified_for_application" for x in xs)
        bs = base.get(k, [])
        bq = sum(level(b) == "qualified_for_application" for b in bs)
        if nq <= bq:
            continue
        if not bs:
            mech = "recovered_instrument" if k[0] not in {kk[0] for kk in base} else "other"
        elif level(bs[0]) == "structurally_verified" and (bs[0]["qualification"]["reasons"] & (1 << 10)):
            mech = "target_now_indexed"
        elif level(bs[0]) == "refused":
            mech = "previously_concatenated"
        else:
            mech = "other"
        for x in xs[:nq - bq] if bq == 0 else xs[bq:nq]:
            recovered.append({"instrument": k[0], "carrier": k[1], "operation": k[2], "targets": x.get("targets"),
                              "mechanism": mech, "file": x.get("file"),
                              "baseline_refusal": bs[0].get("refusal") if bs else None})

    def by(items, f):
        return dict(collections.Counter(f(i) for i in items).most_common())

    rep = {"version": "cik-coverage-inventory/1", "run": str(a.run), "baseline": str(base_dir),
           "unread": {"records": len(unread), "by_baseline_level": by(unread, lambda u: u["baseline_level"]),
                      "application_qualified": sum(u["baseline_level"] == "qualified_for_application" for u in unread),
                      "by_reason": by(unread, lambda u: u["why"]),
                      "instruments": by(unread, lambda u: u["instrument"]), "records_list": unread},
           "held": {"records": len(held), "by_condition": by(held, lambda h: "+".join(h["conditions"])),
                    "baseline_application": sum(h["baseline_level"] == "qualified_for_application" for h in held),
                    "instruments": by(held, lambda h: h["instrument"])},
           "recovered": {"records": len(recovered), "by_mechanism": by(recovered, lambda r: r["mechanism"]),
                         "instruments_by_mechanism": {m: by([r for r in recovered if r["mechanism"] == m],
                                                            lambda r: r["instrument"])
                                                      for m in sorted({r["mechanism"] for r in recovered})},
                         "records_list": recovered},
           "new_instruments_read": len(new_instruments - {k[0] for k in base})}
    out = Path(a.out) if a.out else Path(a.run) / "coverage-inventory.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"unread": {k: rep["unread"][k] for k in ("records", "by_baseline_level", "application_qualified",
                                                                "by_reason")},
                      "held": {k: rep["held"][k] for k in ("records", "by_condition", "baseline_application")},
                      "recovered": {"records": len(recovered), "by_mechanism": rep["recovered"]["by_mechanism"],
                                    "instruments": {m: len(v) for m, v in
                                                    rep["recovered"]["instruments_by_mechanism"].items()}}},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
