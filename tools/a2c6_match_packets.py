#!/usr/bin/env python3
"""A2c.6 independent audit, instrument level: build the matching packets.

For each sampled instrument view, collect what the frozen run produced from it, so that
a second reader can match the auditor's source-first enumeration to it (pre-registration
section 3, "Matching"). Python standard library only.

  tools/a2c6_match_packets.py A2C6_DIR

A2C6_DIR is eval/a2c6. Writes audit/matching/M-NNN.json, one per instrument packet.
Every pipeline item is given with its view line. Spans in the run are byte offsets.
"""
import bisect
import json
import os
import sys


def words(s, n, tail=False):
    w = (s or "").split()
    if len(w) <= 2 * n:
        return " ".join(w)
    return " ".join(w[-n:]) if tail else " ".join(w[:n])


def main():
    base = sys.argv[1]
    audit = os.path.join(base, "audit")
    views = os.path.join(base, "devq", "views", "mk", "instruments")
    man = json.load(open(os.path.join(audit, "manifest-2.json")))
    sample = {s["view"]: s for s in man["instrument_sample"]}
    recs = {v: [] for v in sample}
    unc = {v: [] for v in sample}
    acct = {}
    with open(os.path.join(base, "final", "run", "records.jsonl")) as f:
        for line_no, line in enumerate(f, 1):
            d = json.loads(line)
            v = d.get("file")
            if v not in sample:
                continue
            if "ids" in d:
                recs[v].append((line_no, d))
            elif "instrument_account" in d:
                acct[v] = d["instrument_account"]
    with open(os.path.join(base, "uncovered", "reconstruction-dependencies.jsonl")) as f:
        for d in map(json.loads, f):
            if d["file"] in sample:
                unc[d["file"]].append(d)
    out_dir = os.path.join(audit, "matching")
    os.makedirs(out_dir, exist_ok=True)
    for v, s in sorted(sample.items(), key=lambda kv: kv[1]["case"]):
        raw = open(os.path.join(views, v), "rb").read()
        starts = [0] + [i + 1 for i, b in enumerate(raw) if b == 10]
        lineof = lambda off: bisect.bisect_right(starts, off)
        items = []
        for k, (run_line, d) in enumerate(recs[v]):
            q = d.get("qualification") or {}
            inv = d.get("inventory") or {}
            items.append({
                "idx": k, "run_line": run_line, "view_line": lineof(d["carrier_span"][0]),
                "carrier": d.get("carrier"), "operation": d.get("operation"),
                "targets": d.get("targets"), "scope": d.get("scope"),
                "sentences": d.get("sentences"), "level": q.get("level"),
                "inventory": {k2: inv.get(k2) for k2 in ("result", "missing", "surplus", "why", "obligations")},
                "old_text": (d.get("old_text") or "")[:120] or None,
                "new_text_head": words(d.get("new_text"), 8) or None,
                "new_text_tail": words(d.get("new_text"), 8, tail=True) or None,
            })
        uitems = [{"view_line": lineof(u["pos"]), "formula": u["formula"], "class": u["class_name"],
                   "reason": u["reason"], "targets": u["targets"], "in_amending_annex": u["in_amending_annex"],
                   "clause": (u["clause"] or "")[:240]} for u in unc[v]]
        num = s["case"].split("-")[1]
        packet = {
            "packet": s["case"], "instrument": s["instrument"], "kind": s["kind"], "stratum": s["stratum"],
            "view": os.path.join(views, v), "pdf_pages": s["pdf_pages"],
            "instrument_account": acct.get(v), "records": items, "uncovered_formulas": uitems,
            "enumeration": f"answers/instruments/I-{num}.json (or answers/instruments-2/, or .partN files)",
        }
        with open(os.path.join(out_dir, f"M-{num}.json"), "w") as f:
            json.dump(packet, f, ensure_ascii=False, indent=1)
    print(len(sample), "matching packets")


if __name__ == "__main__":
    main()
