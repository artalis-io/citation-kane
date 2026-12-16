#!/usr/bin/env python3
"""Reconciles a reason's failure count with the net change in application qualification
between two runs (A2c.5: the designation-only count against stage 3's reduction).

Usage: qualification_reconcile.py --before RUN_DIR --after RUN_DIR [--reason BIT] [--out FILE]

Records are joined by their record digest (ids.record: the same view gives the same
digest), so every record is followed across the two runs. With REASON (default 14,
Q_ID_DESIGNATION_ONLY) as R:

  net         application-qualified before minus after
  lost        qualified before and not after, split into: failing R after (with the other
              identity reasons each carries), and not failing R (by their reasons after)
  gained      qualified after and not before
  R records   every record failing R after (the `all` bits), split into those qualified
              before (lost through R) and those not qualified before (by their level and
              reasons before: already held, so R cost nothing there); and the waterfall's
              count, the records whose only identity reason is R

The identity holds: net = lost - gained, and R records = lost through R + not qualified
before. Writes OUT (default AFTER/reconciliation.json). Python standard library only.
"""
import argparse
import collections
import json
import sys
from pathlib import Path

APP = "qualified_for_application"
NAMES = {0: "no witness", 1: "witness record", 2: "witness text", 3: "witness place", 4: "witness instrument",
         5: "stale index", 6: "own key not index-confirmed", 7: "own date disagrees", 8: "targets differ",
         9: "target ambiguous", 10: "target missing", 11: "witness version", 12: "partition", 13: "interval",
         14: "target designation only", 15: "target unestablished", 16: "target commencement",
         17: "second order", 18: "division", 19: "time", 20: "group incomplete", 21: "source",
         22: "untrusted evidence"}
IDENTITY = set(range(16)) | {22}


def names(bits, only=None):
    return " + ".join(NAMES[b] for b in sorted(NAMES) if bits >> b & 1 and (only is None or b in only)) or "-"


def load(run):
    out = {}
    for line in open(Path(run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" not in x:
            continue
        q = x.get("qualification") or {}
        k = x["ids"]["record"]
        if k in out:
            sys.exit(f"qualification_reconcile: record digest {k} twice in {run}")
        out[k] = (q.get("level", "refused"), q.get("all", q.get("reasons", 0)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--reason", type=int, default=14)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    b, f = load(a.before), load(a.after)
    if b.keys() != f.keys():
        sys.exit(f"qualification_reconcile: the runs read different records "
                 f"({len(b.keys() - f.keys())} only before, {len(f.keys() - b.keys())} only after)")
    R = 1 << a.reason
    qb = {k for k, v in b.items() if v[0] == APP}
    qa = {k for k, v in f.items() if v[0] == APP}
    lost, gained = qb - qa, qa - qb
    rec = {k for k, v in f.items() if v[1] & R}
    only = {k for k in rec if (f[k][1] & ((1 << 16) - 1 | 1 << 22)) == R}
    held_before = rec - qb
    rep = {
        "version": "cik-qualification-reconcile/1", "before": a.before, "after": a.after,
        "reason": NAMES[a.reason], "records": len(f),
        "application": {"before": len(qb), "after": len(qa), "net_reduction": len(qb) - len(qa),
                        "lost": len(lost), "gained": len(gained)},
        "lost": {"through_reason": len(lost & rec),
                 "through_reason_with": dict(collections.Counter(
                     names(f[k][1] & ~R, IDENTITY) for k in lost & rec).most_common()),
                 "not_through_reason": dict(collections.Counter(
                     names(f[k][1], IDENTITY) for k in lost - rec).most_common())},
        "reason_records": {"all": len(rec), "reason_only_identity_reason": len(only),
                           "with_other_identity_reasons": dict(collections.Counter(
                               names(f[k][1] & ~R, IDENTITY) for k in rec - only).most_common()),
                           "qualified_before": len(rec & qb),
                           "not_qualified_before": len(held_before),
                           "not_qualified_before_by": dict(collections.Counter(
                               f"{b[k][0]}: {names(b[k][1])}" for k in held_before).most_common())},
    }
    ok = (rep["application"]["net_reduction"] == len(lost) - len(gained) and
          len(rec) == len(rec & qb) + len(held_before) and len(lost) == len(lost & rec) + len(lost - rec))
    rep["identities_hold"] = ok
    out = Path(a.out) if a.out else Path(a.after) / "reconciliation.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
