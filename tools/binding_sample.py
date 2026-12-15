#!/usr/bin/env python3
"""Draws the A2c step-3 governing-instrument audit sample (C2).

Usage: binding_sample.py --run RUN_DIR --base BASE_RUN_DIR --out DIR [--data DIR]
                         [--per-stratum N] [--seed S] [--exclude SAMPLE.json ...]

Strata, by the verifier's reading against the proposal (RUN_DIR, the guarded build;
BASE_RUN_DIR, the build before C2, matched by record position):
  rebound_accepted   accepted after the instrument was corrected (proposed_instrument)
  confirmed_nested   accepted as proposed, the instrument confirmed, and the carrier's
                     words before the units hold two or more designations (a nested title:
                     the class the correction addresses, where a confirmation matters most)
  confirmed_other    accepted, the instrument confirmed, any other carrier
  unread_refused     accepted before C2, now refused with the instrument unread (the cost)
At most one record per instrument within a stratum. The blind packet gives the auditor
the instrument's text file and promulgation date, the carrier's address and the unit
designation as printed (the evidence's words), never a key; the auditor names the
instrument the unit belongs to. Python standard library only.
"""
import argparse
import collections
import json
import os
import random
import re
from pathlib import Path

DESIG = re.compile(r"(\d{4}\. évi [IVXLCDM\d]+\. törvény|\d+/\d{4}\. \([IVXL]+\. \d+\.\))")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--per-stratum", type=int, default=40)
    ap.add_argument("--seed", type=int, default=20261217)
    ap.add_argument("--exclude", action="append", default=[])
    a = ap.parse_args()
    d = Path(a.data)
    idx = {}
    for line in open(d / "mk/instruments/index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        idx[r["file"]] = r
    excluded = set()
    for e in a.exclude:
        excluded |= {s["record"]["instrument"] for s in json.load(open(e, encoding="utf-8"))["sample"]}
    texts = {}
    strata = collections.defaultdict(list)
    with open(Path(a.base) / "records.jsonl", encoding="utf-8") as fb, \
            open(Path(a.run) / "records.jsonl", encoding="utf-8") as fr:
        for lb, lr in zip(fb, fr):
            o, x = json.loads(lb), json.loads(lr)
            if "operation" not in x or not x.get("targets") or x["instrument"] in excluded:
                continue
            inst = (x.get("verify") or {}).get("instrument")
            if x.get("proposed_instrument") and x.get("support") == "supported":
                strata["rebound_accepted"].append(x)
            elif x.get("support") == "supported" and inst == "confirmed":
                f = x["file"]
                if f not in texts:
                    texts[f] = open(d / "mk/instruments" / f, encoding="utf-8", errors="replace").read().encode()
                cb, eb = x["carrier_span"][0], x["target_evidence"][0]["span"][0]
                pre = texts[f][min(cb, eb) - 400 if min(cb, eb) > 400 else 0:eb].decode(errors="replace")
                pre = " ".join(pre.split())
                strata["confirmed_nested" if len(DESIG.findall(pre)) >= 2 else "confirmed_other"].append(x)
            elif o.get("support") == "supported" and x.get("support") != "supported" and inst == "unread":
                strata["unread_refused"].append(x)
    rnd = random.Random(a.seed)
    sample = []
    for m in sorted(strata):
        recs = strata[m]
        rnd.shuffle(recs)
        seen, take = set(), []
        for x in recs:
            if x["file"] not in seen and len(take) < a.per_stratum:
                take.append(x)
                seen.add(x["file"])
        sample += [{"stratum": m, "record": x} for x in take]
    rnd.shuffle(sample)
    packets = []
    for i, s in enumerate(sample):
        s["case"] = f"bind-{i + 1:03d}"
        x = s["record"]
        f = x["file"]
        if f not in texts:
            texts[f] = open(d / "mk/instruments" / f, encoding="utf-8", errors="replace").read().encode()
        b, e = x["target_evidence"][0]["span"]
        words = texts[f][b:max(e, b + 40)].decode(errors="replace").split("\n")[0][:80]
        packets.append({"case": s["case"], "instrument": x["instrument"], "file": str(d / "mk/instruments" / f),
                        "promulgated": idx[f]["date"], "carrier": x["carrier"], "unit_as_printed": words})
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    json.dump({"population": {m: len(v) for m, v in strata.items()},
               "instruments": {m: len({x["file"] for x in v}) for m, v in strata.items()},
               "sample": sample}, open(out / "sample.json", "w"), ensure_ascii=False, indent=1)
    json.dump(packets, open(out / "packets.json", "w"), ensure_ascii=False, indent=1)
    print({m: len(v) for m, v in strata.items()}, "sample", collections.Counter(s["stratum"] for s in sample))


if __name__ == "__main__":
    main()
