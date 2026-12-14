#!/usr/bin/env python3
"""Score amendment-parser output against the amending-provision gold set (A2).

Usage: amend_score.py PREDICTIONS.jsonl [--gold test/gold/amendments.jsonl] [--json]

PREDICTIONS has the gold format (docs/gold-amendments.md): one record per
atomic edit, or a negative (`"amending": false`) per section read, with
`support` set (`unrecognized` where the parser saw nothing it could parse
in a section the gold says amends).

Records are grouped by **packet**: the gold id's packet (`mt-0042`,
`gen-rank-017`), which predictions must carry as the prefix of their own
ids. Within a packet, predicted and gold edits are matched one to one,
greedily by the number of agreeing fields. Reported per slice (`mt`,
`gen`, and any other id prefix), never pooled across slices:

- **classification** (general slice: does a section amend?): precision,
  recall over sections;
- **edits found**: recall (gold edits matched) and precision (predicted
  edits matched), with unsupported, unresolved and ambiguous gold edits
  counted as positives: an edit the parser leaves `unrecognized` or misses
  is a miss, never a negative;
- per field, over matched edits: operation, targets, old text, new text,
  opening, closing, `after`, commencement, execution, and the grouping of
  atomic edits by `source_operation_id`;
- **complete-record exact match**: every field above equal;
- **coverage of unsupported, unresolved and ambiguous gold edits**: how
  many the parser recognised, and how many it marked with the right
  `support` class.

Text fields are compared exactly after collapsing whitespace runs to one
space; no other normalisation. Python standard library only.
"""
import argparse
import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("operation", "targets", "old_text", "new_text", "opening", "closing", "after", "commences", "executes")


def packet(rid):
    m = re.match(r"(mt-\d{4}|gen-rank-\d{3}|[a-z]+-[\w-]*?\d+)", rid)
    return m.group(1) if m else rid


def slice_of(rid):
    return rid.split("-")[0]


def norm(f, v):
    if v is None or v == "" or v == []:
        return None
    if f in ("commences", "executes"):
        return v.get("date") or ("unresolved" if "unresolved" in v else None)
    if f == "targets":
        return tuple(sorted(json.dumps(t, ensure_ascii=False, sort_keys=True) for t in v))
    if isinstance(v, str):
        return re.sub(r"\s+", " ", v).strip()
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


def agree(p, g):
    return {f: norm(f, p.get(f)) == norm(f, g.get(f)) for f in FIELDS}


def groups(recs):
    """Partition of a packet's edits by source_operation_id, as sets of target keys."""
    by = collections.defaultdict(set)
    for r in recs:
        by[r.get("source_operation_id") or r["id"]].add(norm("targets", r.get("targets")))
    return {frozenset(v) for v in by.values()}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("predictions")
    ap.add_argument("--gold", default=str(ROOT / "test/gold/amendments.jsonl"))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    gold = [json.loads(l) for l in open(a.gold, encoding="utf-8")]
    pred = [json.loads(l) for l in open(a.predictions, encoding="utf-8")]
    G, P = collections.defaultdict(list), collections.defaultdict(list)
    for r in gold:
        G[packet(r["id"])].append(r)
    for r in pred:
        P[packet(r["id"])].append(r)
    report = {}
    for sl in sorted({slice_of(k) for k in G}):
        keys = [k for k in G if slice_of(k) == sl]
        s = collections.Counter()
        field_ok = collections.Counter()
        cov = collections.Counter()
        for k in keys:
            ge = [r for r in G[k] if r.get("amending") is not False]
            pe = [r for r in P.get(k, []) if r.get("amending") is not False and r.get("support") != "unrecognized"]
            g_amend, p_amend = bool(ge), bool(pe)
            s["sections"] += 1
            s["tp_sec"] += g_amend and p_amend
            s["fp_sec"] += (not g_amend) and p_amend
            s["fn_sec"] += g_amend and not p_amend
            s["gold_edits"] += len(ge)
            s["pred_edits"] += len(pe)
            # greedy one-to-one matching by agreeing fields
            pairs, used = [], set()
            cand = sorted(((sum(agree(p, g).values()), i, j) for i, g in enumerate(ge) for j, p in enumerate(pe)),
                          reverse=True)
            gi_used = set()
            for score, i, j in cand:
                if i in gi_used or j in used or score == 0:
                    continue
                gi_used.add(i)
                used.add(j)
                pairs.append((ge[i], pe[j]))
            s["matched"] += len(pairs)
            for g, p in pairs:
                ag = agree(p, g)
                for f, ok in ag.items():
                    field_ok[f] += ok
                s["exact_record"] += all(ag.values())
            if ge and pe:
                s["grouping_packets"] += 1
                s["grouping_ok"] += groups(ge) == groups(pe)
            for i, g in enumerate(ge):
                if g.get("support") in ("unsupported_target", "unresolved_temporal", "ambiguous"):
                    cov["gold"] += 1
                    p = next((p for gg, p in pairs if gg is g), None)
                    cov["recognised"] += p is not None
                    cov["same_support"] += p is not None and p.get("support") == g.get("support")
        pr = lambda n, d: round(n / d, 4) if d else None
        report[sl] = {
            "sections": s["sections"],
            "classification": {"precision": pr(s["tp_sec"], s["tp_sec"] + s["fp_sec"]),
                               "recall": pr(s["tp_sec"], s["tp_sec"] + s["fn_sec"])},
            "edits": {"gold": s["gold_edits"], "predicted": s["pred_edits"], "matched": s["matched"],
                      "recall": pr(s["matched"], s["gold_edits"]), "precision": pr(s["matched"], s["pred_edits"])},
            "fields_over_matched": {f: pr(field_ok[f], s["matched"]) for f in FIELDS},
            "grouping": pr(s["grouping_ok"], s["grouping_packets"]),
            "complete_record_exact": {"of_matched": pr(s["exact_record"], s["matched"]),
                                      "of_gold": pr(s["exact_record"], s["gold_edits"])},
            "unsupported_coverage": {"gold": cov["gold"], "recognised": cov["recognised"],
                                     "same_support_class": cov["same_support"]},
        }
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return
    for sl, r in report.items():
        print(f"== {sl}: {r['sections']} packets")
        print(f"  classification  P {r['classification']['precision']}  R {r['classification']['recall']}")
        e = r["edits"]
        print(f"  edits           gold {e['gold']}  predicted {e['predicted']}  matched {e['matched']}  "
              f"R {e['recall']}  P {e['precision']}")
        print("  fields (of matched): " + ", ".join(f"{f} {v}" for f, v in r["fields_over_matched"].items()))
        print(f"  grouping {r['grouping']}  complete-record exact: {r['complete_record_exact']}")
        print(f"  unsupported/unresolved/ambiguous coverage: {r['unsupported_coverage']}")


if __name__ == "__main__":
    main()
