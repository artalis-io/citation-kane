#!/usr/bin/env python3
"""Draws the A2c comprehensive qualification audit (step 4 review): the sampling manifest and
blind packets, fixed before adjudication.

Usage: qualification_audit_sample.py --run QUALIFIED_RUN --base STEP3_RUN --out DIR
                                     --exclude-instruments FILE [--data DIR] [--seed S]

Strata (a record may belong to several; every membership is kept):
  estimate        1,000 qualified_for_application records: PPS systematic sampling of
                  instruments (size = their application-qualified records), then one
                  record uniformly within each, so that every record's inclusion probability
                  is n * size_i / N * 1 / size_i = n / N (self-weighting; an instrument
                  larger than N / n is a certainty unit, its record probability recorded);
                  guard-development instruments excluded (--exclude-instruments)
  corrected_dates 300, one per instrument, records accepted after a date correction
  rebound         200, one per instrument, records whose instrument was rebound
  newly_accepted  all records refused at step 3 (BASE) and accepted now
  carrier_other   all other records accepted after carrier correction
  groups          150 incomplete amendment groups, every record of each
  collateral      200, one per instrument, records accepted at step 3 and refused now
Targeted strata exclude the same instruments where they can and say so when they cannot.
Packets are blind: the instrument's text file, its promulgation date, and the carrier's
byte offset and opening words; never the candidate's address, target, texts or time.
Writes DIR/manifest.json (strata, record identities, inclusion probabilities, seed),
DIR/packets.json and DIR/manifest.sha256. Python standard library only.
"""
import argparse
import collections
import hashlib
import json
import os
import random
from pathlib import Path


def rid(x):
    return x["ids"]["record"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--exclude-instruments", required=True)
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--seed", type=int, default=20261216)
    a = ap.parse_args()
    excl = {l.strip() for l in open(a.exclude_instruments, encoding="utf-8") if l.strip()}
    rnd = random.Random(a.seed)
    idx = {}
    for line in open(Path(a.data) / "mk/instruments/index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        idx[r["file"]] = r
    recs, base = [], []
    with open(Path(a.base) / "records.jsonl", encoding="utf-8") as fb, \
            open(Path(a.run) / "records.jsonl", encoding="utf-8") as fr:
        for lb, lr in zip(fb, fr):
            o, x = json.loads(lb), json.loads(lr)
            if "operation" in x:
                recs.append(x)
                base.append(o)
    lvl = lambda x: (x.get("qualification") or {}).get("level")
    members = collections.defaultdict(set)
    probs = {}

    def one_per_instrument(pool, n, name):
        by = collections.defaultdict(list)
        for i in pool:
            by[recs[i]["instrument"]].append(i)
        ins = sorted(k for k in by if k not in excl) or sorted(by)
        rnd.shuffle(ins)
        for k in ins[:n]:
            members[rnd.choice(by[k])].add(name)

    # the estimate: PPS systematic over non-excluded instruments
    app = [i for i, x in enumerate(recs) if lvl(x) == "qualified_for_application" and x["instrument"] not in excl]
    by = collections.defaultdict(list)
    for i in app:
        by[recs[i]["instrument"]].append(i)
    N, n = len(app), 1000
    order = sorted(by)
    rnd.shuffle(order)
    step = N / n
    start = rnd.random() * step
    cum, j, picks = 0.0, 0, collections.Counter()
    targets = [start + k * step for k in range(n)]
    for k in order:
        size = len(by[k])
        while j < n and targets[j] < cum + size:
            picks[k] += 1
            j += 1
        cum += size
    for k, hits in picks.items():
        chosen = rnd.sample(by[k], min(hits, len(by[k])))
        for i in chosen:
            members[i].add("estimate")
            probs[i] = min(1.0, n * len(by[k]) / N) / len(by[k]) * min(hits, len(by[k]))
    one_per_instrument([i for i, x in enumerate(recs) if x.get("support") == "supported" and x.get("proposed_commences")],
                       300, "corrected_dates")
    one_per_instrument([i for i, x in enumerate(recs) if x.get("support") == "supported" and x.get("proposed_instrument")],
                       200, "rebound")
    for i, x in enumerate(recs):
        if x.get("support") == "supported" and base[i].get("support") != "supported":
            members[i].add("newly_accepted")
        elif x.get("support") == "supported" and x.get("proposed_carrier"):
            members[i].add("carrier_other")
    groups = collections.defaultdict(list)
    for i, x in enumerate(recs):
        if x.get("group_incomplete"):
            groups[(x["file"], x["ids"]["group"])].append(i)
    gk = sorted(groups)
    gk_ok = [g for g in gk if recs[groups[g][0]]["instrument"] not in excl] or gk
    rnd.shuffle(gk_ok)
    seen_inst = set()
    taken = 0
    for g in gk_ok:
        inst = recs[groups[g][0]]["instrument"]
        if inst in seen_inst:
            continue
        seen_inst.add(inst)
        for i in groups[g]:
            members[i].add("groups")
        taken += 1
        if taken >= 150:
            break
    one_per_instrument([i for i, x in enumerate(recs) if base[i].get("support") == "supported" and x.get("support") != "supported"],
                       200, "collateral")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sample, packets = [], []
    for c, i in enumerate(sorted(members, key=lambda i: (recs[i]["file"], recs[i]["carrier_span"][0]))):
        x = recs[i]
        case = f"qa-{c + 1:04d}"
        sample.append({"case": case, "strata": sorted(members[i]), "inclusion_probability": probs.get(i),
                       "record": x, "step3_record": base[i]})
        f = x["file"]
        t = open(Path(a.data) / "mk/instruments" / f, "rb").read()
        b = x["carrier_span"][0]
        packets.append({"case": case, "instrument": x["instrument"], "file": str(Path(a.data) / "mk/instruments" / f),
                        "promulgated": idx[f]["date"], "carrier_offset": b,
                        "opening_words": t[b:b + 90].decode("utf-8", errors="replace").split("\n")[0]})
    manifest = {"seed": a.seed, "run": str(a.run), "base": str(a.base), "excluded_instruments": len(excl),
                "population": {"qualified_for_application": N, "instruments": len(by)},
                "strata": dict(collections.Counter(s for v in members.values() for s in v)),
                "records": len(sample), "instruments": len({s["record"]["instrument"] for s in sample}),
                "sample": sample}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "packets.json").write_text(json.dumps(packets, ensure_ascii=False, indent=1), encoding="utf-8")
    h = hashlib.sha256((out / "manifest.json").read_bytes()).hexdigest()
    (out / "manifest.sha256").write_text(h + "\n")
    print(json.dumps({k: v for k, v in manifest.items() if k != "sample"}), h)


if __name__ == "__main__":
    main()
