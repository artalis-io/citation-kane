#!/usr/bin/env python3
"""Run the amendment parser over the development packets and write predictions
in the gold format, for tools/amend_score.py (A2).

Usage: amend_predict.py [--data DIR] [--dump build/amend-dump] --out FILE

Packets come from the development set only:
- the Labour Code slice: the 327 carrier units the NJT inventory selected
  (eval/mt-gold-draft-2026-12-13/drafts-v7.jsonl, in order: mt-0001 …);
  a packet receives the parser's edits whose carrier is that unit or lies
  inside it and whose targets are the Labour Code's;
- the general slice: the drawn sections ranked 1-166
  (eval/gen-sample/sample-20261214.jsonl); a packet receives every edit
  whose carrier lies inside the section, or becomes a predicted negative.

The A2 reserve (ranks 167-240, eval/reserve-a2/) is never read here.
Python standard library only.
"""
import argparse
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inside(carrier, unit):
    return carrier == unit or carrier.startswith(unit + " ")


def targets_act(e, act):
    ts = [t if isinstance(t, str) else t["from"] for t in e["targets"]]
    return not ts or all(t == act or t.startswith(act + " ") for t in ts)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--dump", default=str(ROOT / "build" / "amend-dump"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = Path(a.data)
    idx = {r["key"]: r for r in map(json.loads, open(d / "mk/instruments/index.jsonl", encoding="utf-8")) if r["key"]}
    packets = []  # (packet id, instrument key, unit address, act filter or None)
    for n, l in enumerate(open(d / "eval/mt-gold-draft-2026-12-13/drafts-v7.jsonl", encoding="utf-8"), 1):
        r = json.loads(l)
        carrier = r["carrier"].replace(" (0) ", " ")
        packets.append((f"mt-{n:04d}", carrier.split(" ")[0], carrier, "TV/2012/1"))
    for l in open(d / "eval/gen-sample/sample-20261214.jsonl", encoding="utf-8"):
        s = json.loads(l)
        if s["rank"] <= 166:
            packets.append((f"gen-rank-{s['rank']:03d}", s["key"], s["address"], None))
    cache, gaps = {}, {}
    out = []
    for pid, key, unit, act in packets:
        if key not in idx:
            continue
        if key not in cache:
            r = idx[key]
            res = subprocess.run([a.dump, "--baseline", key, r["date"] or "-", str(d / "mk/instruments" / r["file"])],
                                 capture_output=True, text=True, encoding="utf-8")
            lines = [json.loads(x) for x in res.stdout.splitlines()] if res.returncode == 0 else []
            cache[key] = [x for x in lines if "gap" not in x and "event" not in x]
            gaps[key] = [x["gap"] for x in lines if "gap" in x]
        edits = [e for e in cache[key] if inside(e["carrier"], unit) and (act is None or targets_act(e, act))]
        if not edits and pid.startswith("gen-"):
            out.append({"id": pid, "carrier": unit, "amending": False, "support": "non_amending"})
        for k, e in enumerate(edits, 1):
            rec = dict(e)
            rec["id"] = f"{pid}-p{k}"
            rec["source_operation_id"] = f"{pid}-op{e['source_operation']}"
            out.append(rec)
    with open(a.out, "w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    ng = sum(len(v) for v in gaps.values())
    print(f"amend_predict: {len(out)} lines for {len(packets)} packets from {len(cache)} instruments; "
          f"{ng} gaps in {sum(1 for v in gaps.values() if v)} instruments")


if __name__ == "__main__":
    main()
