#!/usr/bin/env python3
"""What the designation-only identity gap consists of, and what a catalogue would recover
(A2c.5 stage 5).

Usage: identity_gap_profile.py --run RUN_DIR [--views DIR] [--out FILE] [--top N]

Over a policy-2 run (records with `qualification.all`), takes every record that fails on a
designation-only target (Q_ID_DESIGNATION_ONLY). Its designation-only target keys are the
instruments a catalogue would have to confirm. Reports:

  records           by whether designation-only is their only failing reason (they would be
                    qualified for application once every such target is confirmed), or they
                    also fail another identity reason or a precondition
  targets           the distinct designation-only keys, by kind (act, decree, resolution,
                    other) and by period (before the index's first year, within it but not
                    held, an EU act or other non-gazette designation)
  catalogue curve   greedy: rank the keys by how many more records each would make
                    qualified, given those already ranked (a record needs all its
                    designation-only targets); the cumulative records at the top 10, 50, 100,
                    500, 1,000 and all keys; the first TOP keys listed

The index's coverage is decided as tools/identity_witness.py decides it, from the views'
index (--views; default the run's sibling `views`). Writes OUT (default RUN_DIR/identity-gap.json). Python standard library only.
"""
import argparse
import collections
import heapq
import json
import re
from pathlib import Path

DO = 1 << 14
IDENTITY = (1 << 16) - 1 | 1 << 22


def kind(key):
    head = key.split("/")[0]
    return {"TV": "act", "R": "decree", "H": "resolution"}.get(head, "other")


def year(key):
    p = key.split("/")
    return int(p[1]) if len(p) > 1 and p[1].isdigit() else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--views", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--top", type=int, default=100)
    a = ap.parse_args()
    run = Path(a.run)
    views = Path(a.views) if a.views else run.parent / "views"
    # the index's coverage, as tools/identity_witness.py decides it: the first year whose
    # issues run from 1 without a gap; before it, a year held only from some issue on
    rows = [json.loads(l) for l in open(views / "mk" / "instruments" / "index.jsonl", encoding="utf-8")]
    issues = collections.defaultdict(set)
    for r in rows:
        m = re.match(r"^(\d{4})-(\d+)$", str(r.get("issue", "")))
        if m:
            issues[int(m.group(1))].add(int(m.group(2)))
    complete = sorted(y for y, v in issues.items() if v and min(v) == 1 and len(v) == max(v))
    first_full = complete[0] if complete else min(issues)
    lowest = {}
    for r in rows:
        p = r["key"].split("/")
        if len(p) >= 3 and p[1].isdigit() and p[-1].isdigit():
            g = (p[0], p[1], p[2] if len(p) == 4 else "")
            lowest[g] = min(lowest.get(g, int(p[-1])), int(p[-1]))
    held = {y: f"{min(v)}-{max(v)}" for y, v in sorted(issues.items()) if y < first_full}
    recs = []
    for line in open(run / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" not in x:
            continue
        q = x.get("qualification") or {}
        al = q.get("all", 0)
        if not al & DO or q.get("level") == "refused":
            continue
        keys = sorted({(t if isinstance(t, str) else t.get("from", "")).split(" ")[0]
                       for t in x.get("targets") or []})
        recs.append((al, keys))
    # which targets are designation-only: the run keeps only the bit, so the keys not
    # established in the views' index; exact for a record failing on designation-only alone
    # (an unestablished or missing key would set its own bit), an upper bound otherwise
    est = set()
    for line in open(views / "mk" / "instruments" / "index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r.get("file") and r.get("established", True):
            est.add(r["key"])
    only = [(al, [k for k in keys if k not in est]) for al, keys in recs if al == DO]
    other = [(al, keys) for al, keys in recs if al != DO]
    dkeys = collections.Counter(k for _, keys in recs for k in keys if k not in est)

    def period(k):
        y = year(k)
        if kind(k) == "other" or y is None:
            return "other designation (EU act, Fundamental Law, …)"
        p = k.split("/")
        g = (p[0], p[1], p[2] if len(p) == 4 else "")
        before = y < first_full - 1 or (y < first_full and (g not in lowest or not p[-1].isdigit() or
                                                             int(p[-1]) < lowest[g]))
        if not before:
            return "within the index's coverage, not established (not designation-only)"
        return ("before 1990" if y < 1990 else "1990-1999" if y < 2000 else "2000-2009" if y < 2010
                else f"2010-{first_full - 1}, before the index's coverage")

    # greedy catalogue curve over the records failing on designation-only alone
    need = [set(ks) for _, ks in only if ks]
    by_key = collections.defaultdict(list)
    for i, s in enumerate(need):
        for k in s:
            by_key[k].append(i)
    left = [len(s) for s in need]
    gain = collections.Counter()
    for i, s in enumerate(need):
        if len(s) == 1:
            gain[next(iter(s))] += 1
    chosen, done, curve = set(), 0, []
    heap = [(-g, k) for k, g in gain.items()]
    heapq.heapify(heap)
    # lazy greedy on the immediate gain (records completed by this key)
    remaining = set(by_key)
    while remaining:
        best, bg = None, -1
        while heap:
            g, k = heapq.heappop(heap)
            if k in chosen:
                continue
            real = sum(1 for i in by_key[k] if left[i] == 1)
            if real == -g:
                best, bg = k, real
                break
            heapq.heappush(heap, (-real, k))
        if best is None or bg == 0:
            # no key completes a record alone: take the key in the most open records
            best = max(remaining, key=lambda k: (sum(1 for i in by_key[k] if left[i] > 0), k))
            bg = sum(1 for i in by_key[best] if left[i] == 1)
        chosen.add(best)
        remaining.discard(best)
        for i in by_key[best]:
            left[i] -= 1
            if left[i] == 0:
                done += 1
        # refresh the gains of keys sharing records with `best`
        for i in by_key[best]:
            if left[i] == 1:
                for k2 in need[i]:
                    if k2 not in chosen:
                        heapq.heappush(heap, (-sum(1 for j in by_key[k2] if left[j] == 1), k2))
        curve.append((best, bg, done))
    marks = {}
    for n in (10, 50, 100, 500, 1000):
        if len(curve) >= n:
            marks[str(n)] = curve[n - 1][2]
    marks["all"] = curve[-1][2] if curve else 0
    rep = {"version": "cik-identity-gap/1", "run": str(run), "index_complete_from": first_full,
           "issues_held_before": held,
           "records": {"designation_only_any": len(recs), "designation_only_alone": len(only),
                       "with_other_reasons": len(other)},
           "targets": {"distinct": len(dkeys),
                       "by_kind": dict(collections.Counter(kind(k) for k in dkeys).most_common()),
                       "by_period": dict(collections.Counter(period(k) for k in dkeys).most_common()),
                       "records_by_period": dict(collections.Counter(
                           period(k) for _, keys in recs for k in set(keys) if k not in est).most_common())},
           "catalogue_curve": {"keys_needed": len(curve), "records_qualified_at": marks,
                               "top": [{"rank": r + 1, "key": k, "newly_qualified": g, "cumulative": c}
                                       for r, (k, g, c) in enumerate(curve[:a.top])]}}
    out = Path(a.out) if a.out else run / "identity-gap.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "catalogue_curve"}, ensure_ascii=False, indent=1))
    print(json.dumps({"keys_needed": len(curve), "records_qualified_at": marks}, indent=1))


if __name__ == "__main__":
    main()
