#!/usr/bin/env python3
"""The qualification waterfall (A2c.5 stage 3): where each record stops, and why.

Usage: qualification_waterfall.py --run RUN_DIR [--inventory FILE] [--out FILE]

RUN_DIR is a corpus run under policy 2 (amend-dump --region, version-2 witnesses), whose
records carry every failing reason ("qualification": {"all": …}). The tiers, in order:

  1 structural acceptance   the kernel accepted the record (support: supported)
  2 source integrity        no source condition (Q_PRE_SOURCE)
  3 confirmed identity      a version-2 witness binds the record, and the own key and every
                            target are identity-qualifying (no identity reason)
  4 commencement            a calendar time (no Q_PRE_TIME), not its target's commencement
  5 group completeness      the record's amendment group is complete (no Q_PRE_GROUP)
  6 other preconditions     not second-order, no division the grammar cannot hold:
                            qualified for application

Reported: the cumulative waterfall (records remaining after each tier in this order); each
tier on its own (records failing it, whatever else they fail); every combination of failing
tiers among accepted records (the overlaps); the identity tier by reason. With --inventory
(tools/coverage_inventory.py), the baseline records no longer read are added, so coverage
that disappeared stays in the accounting. Python standard library only.
"""
import argparse
import collections
import json
from pathlib import Path

Q_IDENTITY_REASONS = 0xFFFF | (1 << 22)
TIERS = [
    ("source integrity", 1 << 21),
    ("confirmed identity", Q_IDENTITY_REASONS),
    ("commencement", (1 << 19) | (1 << 16)),
    ("group completeness", 1 << 20),
    ("other preconditions", (1 << 17) | (1 << 18)),
]
IDENTITY = {1 << 0: "no witness", 1 << 1: "witness for another record", 1 << 2: "witness for another text",
            1 << 3: "witness for another place", 1 << 4: "witness for another instrument",
            1 << 5: "witness against another index", 1 << 6: "own key not index-confirmed",
            1 << 7: "own date disagrees", 1 << 8: "targets differ", 1 << 9: "target ambiguous",
            1 << 10: "target missing", 1 << 11: "witness version 1", 1 << 12: "partition changed",
            1 << 13: "interval changed", 1 << 14: "target designation only",
            1 << 15: "target unestablished", 1 << 22: "evidence untrusted"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--inventory", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    total = accepted = 0
    remaining = [0] * len(TIERS)
    alone = collections.Counter()
    overlap = collections.Counter()
    ident = collections.Counter()
    ident_alone = collections.Counter()
    levels = collections.Counter()
    for line in open(Path(a.run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" not in x:
            continue
        q = x.get("qualification") or {}
        if "all" not in q:
            raise SystemExit("qualification_waterfall: a record without 'all' (not a policy-2 run)")
        total += 1
        levels[q["level"]] += 1
        if x.get("support") != "supported":
            continue
        accepted += 1
        r = q["all"]
        failing = [name for name, mask in TIERS if r & mask]
        for i, (name, mask) in enumerate(TIERS):
            if not any(r & m for _, m in TIERS[:i + 1]):
                remaining[i] += 1
        for name in failing:
            alone[name] += 1
        overlap[" + ".join(failing) or "(none: qualified for application)"] += 1
        bits = r & Q_IDENTITY_REASONS
        for b, n in IDENTITY.items():
            if bits & b:
                ident[n] += 1
        if bits:
            ident_alone[" + ".join(n for b, n in IDENTITY.items() if bits & b)] += 1
    rep = {"version": "cik-qualification-waterfall/1", "run": str(a.run), "records": total,
           "levels": dict(levels),
           "waterfall": [{"tier": "records read", "remaining": total},
                         {"tier": "structural acceptance", "remaining": accepted}] +
                        [{"tier": name, "remaining": remaining[i]} for i, (name, _) in enumerate(TIERS)],
           "failing_each_tier": {name: alone[name] for name, _ in TIERS},
           "overlaps": dict(overlap.most_common()),
           "identity_reasons": dict(ident.most_common()),
           "identity_reason_sets": dict(ident_alone.most_common(30))}
    if a.inventory:
        inv = json.loads(Path(a.inventory).read_text(encoding="utf-8"))
        rep["not_read"] = {"baseline_records": inv["unread"]["records"],
                           "baseline_application_qualified": inv["unread"]["application_qualified"],
                           "by_reason": inv["unread"]["by_reason"]}
    out = Path(a.out) if a.out else Path(a.run) / "waterfall.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    w = rep["waterfall"]
    prev = None
    for step in w:
        drop = "" if prev is None else f"  (-{prev - step['remaining']:,})"
        print(f"{step['tier']:<24}{step['remaining']:>10,}{drop}")
        prev = step["remaining"]
    print("failing each tier:", json.dumps(rep["failing_each_tier"]))
    print("identity reasons:", json.dumps(dict(list(rep["identity_reasons"].items())[:8]), ensure_ascii=False))
    if "not_read" in rep:
        print("not read (baseline):", json.dumps(rep["not_read"], ensure_ascii=False))


if __name__ == "__main__":
    main()
