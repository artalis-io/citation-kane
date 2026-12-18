#!/usr/bin/env python3
"""Experimental A3, Phase 2.1: ledger v3, correcting a consolidation defect in ledger v2.

**The defect.** `mt_ledger_consolidate.py --v2` (`regroup_v2`) splits a group of substitutions
by (carrier, old text) when one packet records several. It reset `carrier` and `old_text` per
split entry, but copied every other per-operation field from the group's first member.
- The copied fields are `new_text_head`, `new_text_tail`, `scope`, `commences`, `count`, `where`
  and `evidence`.
- So the second substitution of a pair carried the first one's new text.
- The raw reader answers are correct.
- Two independent adjudicators (`eval/a3/p21/ledger-adjudication`, answers-J1 and answers-J2)
  confirmed the gazette's text for both affected pairs.

**The correction.**
- For every v2 entry with `split_from_packet`, the per-operation fields are re-derived from the
  raw answer operation in that packet with the same carrier and old text.
- An entry whose raw operation is not found exactly once is left unchanged and reported.
- Nothing else changes. Ledger v2 is not modified, and v3 is written beside it with the list of
  corrections.

  tools/mt_ledger_v3.py --v2 V2.json --answers DIR [DIR...] --out V3.json --receipt R.json
"""
import argparse
import glob
import hashlib
import json
import os
import re

FIELDS = ("new_text_head", "new_text_tail", "scope", "commences", "count")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--v2", required=True)
    ap.add_argument("--answers", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--receipt", required=True)
    a = ap.parse_args()
    L = json.load(open(a.v2))
    raw = {}
    for d in a.answers:
        for f in sorted(glob.glob(os.path.join(d, "*.json"))):
            x = json.load(open(f))
            if isinstance(x, dict) and "packet" in x:
                raw.setdefault(x["packet"], []).append(x)
    corrections, unresolved = [], []
    for n, e in enumerate(L["first_order"]):
        p = e.get("split_from_packet")
        if not p:
            continue
        hits = []
        for ans in raw.get(p, []):
            for ins in ans.get("instructions", []):
                car = (ins.get("where") or {}).get("carrier")
                for op in ins.get("operations", []):
                    if car == e["carrier"] and norm(op.get("old_text")) == norm(e["old_text"]) \
                            and norm(op.get("mt_unit")) == norm(e["mt_unit"]):
                        hits.append((ins, op))
        if len(hits) != 1:
            unresolved.append({"ledger": f"ledger:{n:03d}", "packet": p, "matches": len(hits)})
            continue
        ins, op = hits[0]
        diff = {}
        for k in FIELDS:
            if k in op and op[k] != e.get(k):
                diff[k] = {"v2": e.get(k), "v3": op[k]}
                e[k] = op[k]
        if ins.get("where") and ins["where"] != e.get("where"):
            diff["where"] = {"v2": e.get("where"), "v3": ins["where"]}
            e["where"] = ins["where"]
        if ins.get("evidence") and ins["evidence"] != e.get("evidence"):
            diff["evidence"] = {"changed": True}
            e["evidence"] = ins["evidence"]
        if diff:
            e["v3_corrected"] = sorted(diff)
            corrections.append({"ledger": f"ledger:{n:03d}", "instrument": e["instrument"], "carrier": e["carrier"],
                                "mt_unit": e["mt_unit"], "old_text": e["old_text"], "fields": diff})
    L["version_note"] = ("v3: ledger v2 with the regroup_v2 split-entry field defect corrected from the raw "
                         "answers; see the receipt")
    json.dump(L, open(a.out, "w"), ensure_ascii=False, indent=1)
    rec = {"version": "cik-a3-mt-ledger-v3/1", "v2": {"path": os.path.realpath(a.v2), "sha256": sha(a.v2)},
           "v3": {"path": os.path.realpath(a.out), "sha256": sha(a.out)},
           "split_entries": sum(1 for e in L["first_order"] if e.get("split_from_packet")),
           "corrections": corrections, "unresolved": unresolved}
    json.dump(rec, open(a.receipt, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"split_entries": rec["split_entries"], "corrected": len(corrections),
                      "unresolved": len(unresolved), "v3_sha256": rec["v3"]["sha256"]}))


if __name__ == "__main__":
    main()
