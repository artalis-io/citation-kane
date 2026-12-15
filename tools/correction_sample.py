#!/usr/bin/env python3
"""Draws the A2c corrected-date audit sample, stratified by correction mechanism.

Usage: correction_sample.py --run RUN_DIR --baseline BASE_RUN_DIR --dump VERIFY_DUMP --out DIR
                            [--data DIR] [--per-stratum N] [--newly N] [--seed S]

Population: records accepted after correction in RUN_DIR (tools/corpus_run.py).
Mechanism, from the verifier's own clause list (verify-dump clauses): which clause
gives the corrected date (the whole instrument, a unit, a container) and which
gave the proposal's (if any):
  to_general       a specific clause's date replaced by the general clause's (a sibling,
                   an exception, isolation)
  to_specific      the general date replaced by a specific clause's
  specific_change  one specific clause's date replaced by another's
  container        the corrected clause dates a subtitle or chapter
  unresolved       the proposal had no date (A2b refused it: the newly accepted)
  other            the proposal's date matches no clause read
Within a stratum, at most one record per instrument while instruments last;
seeded. --exclude leaves out the instruments of earlier samples (an
independent re-audit); --strata restricts the draw to named mechanisms. Writes DIR/sample.json (the records, mechanism, candidate dates kept out
of the auditors' packets) and DIR/packets.json (blind: instrument, file,
promulgation date, carrier address and its opening words). Python standard
library only.
"""
import argparse
import collections
import json
import os
import random
import subprocess
from pathlib import Path


def clauses(dump, path, date):
    out = subprocess.run([dump, "clauses", str(path), date], capture_output=True).stdout.decode(errors="replace")
    res = []
    for line in out.splitlines():
        if not line.startswith("["):
            continue
        head, _, text = line.partition(" : ")
        parts = head.split()
        kind = parts[1]
        date_ = parts[2] if kind == "date" else None
        sels = text.split("  | ")[0]
        res.append({"date": date_, "general": sels.startswith("whole("), "container": "container(" in sels})
    return res


def mechanism(rec, cls):
    pc = (rec.get("proposed_commences") or {}).get("date")
    cc = rec["commences"]["date"]
    to = [c for c in cls if c["date"] == cc]
    if not pc:
        return "unresolved"
    fr = [c for c in cls if c["date"] == pc]
    if any(c["container"] for c in to) and not any(c["general"] for c in to):
        return "container"
    if not fr:
        return "other"
    to_gen = any(c["general"] for c in to) and not any(not c["general"] for c in to)
    fr_gen = any(c["general"] for c in fr) and not any(not c["general"] for c in fr)
    if to_gen and not fr_gen:
        return "to_general"
    if fr_gen and not to_gen:
        return "to_specific"
    return "specific_change"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--dump", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--per-stratum", type=int, default=60)
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--exclude", action="append", default=[],
                    help="an earlier sample.json whose instruments are left out (repeatable)")
    ap.add_argument("--strata", default="", help="comma-separated mechanisms to sample (default all)")
    ap.add_argument("--prefix", default="cor", help="case id prefix")
    a = ap.parse_args()
    excluded = set()
    for e in a.exclude:
        excluded |= {s["record"]["instrument"] for s in json.load(open(e, encoding="utf-8"))["sample"]}
    want = set(filter(None, a.strata.split(",")))
    d = Path(a.data)
    idx = {}
    for line in open(d / "mk/instruments/index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        idx[r["file"]] = r
    pop = collections.defaultdict(list)
    for line in open(Path(a.run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if x.get("acceptance") == "accepted_after_correction" and x["instrument"] not in excluded:
            pop[x["file"]].append(x)
    cache = {}
    strata = collections.defaultdict(list)
    for f, recs in pop.items():
        r = idx[f]
        cache[f] = clauses(a.dump, d / "mk/instruments" / f, r["date"])
        for x in recs:
            strata[mechanism(x, cache[f])].append(x)
    rnd = random.Random(a.seed)
    sample = []
    for m in sorted(strata):
        if want and m not in want:
            continue
        recs = strata[m]
        rnd.shuffle(recs)
        seen, take = set(), []
        for x in recs:  # one per instrument first
            if x["file"] not in seen and len(take) < a.per_stratum:
                take.append(x)
                seen.add(x["file"])
        for x in recs:  # then fill
            if len(take) >= a.per_stratum:
                break
            if x not in take:
                take.append(x)
        for x in take:
            sample.append({"mechanism": m, "record": x})
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rnd.shuffle(sample)
    for i, s in enumerate(sample):
        s["case"] = f"{a.prefix}-{i + 1:03d}"
    json.dump({"population": {m: len(v) for m, v in strata.items()},
               "instruments": {m: len({x['file'] for x in v}) for m, v in strata.items()},
               "sample": sample}, open(out / "sample.json", "w"), ensure_ascii=False, indent=1)
    packets = [{"case": s["case"], "instrument": s["record"]["instrument"], "file": str(d / "mk/instruments" / s["record"]["file"]),
                "promulgated": idx[s["record"]["file"]]["date"], "carrier": s["record"]["carrier"]} for s in sample]
    json.dump(packets, open(out / "packets.json", "w"), ensure_ascii=False, indent=1)
    print({m: len(v) for m, v in strata.items()})
    print("sample", collections.Counter(s["mechanism"] for s in sample), "instruments", len({s['record']['file'] for s in sample}))


if __name__ == "__main__":
    main()
