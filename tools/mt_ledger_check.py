#!/usr/bin/env python3
"""Experimental A3, Phase 2.1: integrity checker for a consolidated Mt. ledger.

Checks a consolidated ledger against the raw reader answers it came from. These invariants hold
for every ledger built with `mt_ledger_consolidate.py --v3`.

- **I1 provenance.** Every first-order entry has at least one origin, and every origin is a raw
  answer operation: (packet, carrier, unit, operation, old text) occurs in that packet's answer.
- **I2 traceability.** Each per-operation field equals that field of some origin's raw operation:
  unit, scope, old text, new text head and tail, and commencement.
- **I3 target–payload association.** One single origin operation carries the entry's unit, old
  text and payload (head and tail) together. A payload taken from a different operation than the
  target fails, even when both are present somewhere in the group.
- **I4 sibling isolation.** Two entries that share an origin packet, but whose own raw operations
  have different payloads, never carry the same payload.
- **I5 permutation invariance** (`--consolidator` and `--ledger-dir`). Consolidating the raw
  answers in shuffled orders, five seeds, gives the same semantic mapping. That is the multiset
  of entries projected on the I2 fields, the instrument, the carrier, the operation and their
  origins.

For a ledger built without origins (v1, v2), `--derive-origins` matches each entry to raw
operations by (packet in `packets`, carrier, unit, operation, old text). This is how the v2
defect shows up.

  tools/mt_ledger_check.py LEDGER.json --answers DIR [DIR...] [--derive-origins]
      [--consolidator tools/mt_ledger_consolidate.py --ledger-dir DIR --second-order DIR]
Exit status 1 when any invariant fails.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

FIELDS = ("mt_unit", "scope", "old_text", "new_text_head", "new_text_tail", "commences")


def norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("–", "-")).strip()


def nop(op, old):
    return "REENACT" if op == "REPLACE_TEXT" and not norm(old) else op


def raw_index(dirs):
    idx = {}
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, "*.json"))):
            a = json.load(open(f))
            if not isinstance(a, dict) or "packet" not in a:
                continue
            for ins in a.get("instructions", []):
                car = (ins.get("where") or {}).get("carrier")
                for op in ins.get("operations", []):
                    if ins.get("kind") == "second_order" or op.get("amended_amender"):
                        continue
                    k = (a["packet"], car, norm(op.get("mt_unit")), nop(op.get("operation"), op.get("old_text")),
                         norm(op.get("old_text")))
                    idx.setdefault(k, []).append(op)
    return idx


def key(o):
    return (o["packet"], o["carrier"], norm(o["mt_unit"]), nop(o["operation"], o["old_text"]), norm(o["old_text"]))


def check(L, idx, derive):
    fails = {"I1": [], "I2": [], "I3": [], "I4": []}
    own = []
    for n, e in enumerate(L["first_order"]):
        lid = f"ledger:{n:03d}"
        if derive:
            origins = [{"packet": p, "carrier": e["carrier"], "mt_unit": e["mt_unit"],
                        "operation": e["operation"], "old_text": e.get("old_text")} for p in e.get("packets", [])]
            origins = [o for o in origins if key(o) in idx]
        else:
            origins = e.get("origins") or []
        if not origins:
            fails["I1"].append({"ledger": lid, "why": "no origin"})
            own.append([])
            continue
        ops = []
        for o in origins:
            hits = idx.get(key(o), [])
            if not hits:
                fails["I1"].append({"ledger": lid, "origin": o, "why": "origin not in raw answers"})
            ops.extend(hits)
        for f in FIELDS:
            if not any(norm(op.get(f)) == norm(e.get(f)) for op in ops):
                fails["I2"].append({"ledger": lid, "field": f, "value": e.get(f)})
        one = [op for op in ops if all(norm(op.get(f)) == norm(e.get(f))
                                       for f in ("mt_unit", "old_text", "new_text_head", "new_text_tail"))]
        if ops and not one:
            fails["I3"].append({"ledger": lid, "payload": e.get("new_text_head"),
                                "raw_payloads": sorted({norm(op.get("new_text_head")) for op in ops})})
        own.append(ops)
    ents = L["first_order"]
    for i in range(len(ents)):
        for j in range(i + 1, len(ents)):
            a, b = ents[i], ents[j]
            if not set(a.get("packets", [])) & set(b.get("packets", [])):
                continue
            if norm(a.get("new_text_head")) != norm(b.get("new_text_head")) or not a.get("new_text_head"):
                continue
            pa = {norm(op.get("new_text_head")) for op in own[i]}
            pb = {norm(op.get("new_text_head")) for op in own[j]}
            if pa and pb and not (pa & pb):
                fails["I4"].append({"ledger": [f"ledger:{i:03d}", f"ledger:{j:03d}"], "payload": a.get("new_text_head")})
    return fails


def semantic(L):
    out = []
    for e in L["first_order"]:
        out.append(json.dumps({**{f: norm(e.get(f)) for f in FIELDS}, "instrument": e["instrument"],
                               "carrier": e["carrier"], "operation": e["operation"],
                               "origins": sorted(json.dumps(o, sort_keys=True, ensure_ascii=False)
                                                 for o in e.get("origins") or [])},
                              sort_keys=True, ensure_ascii=False))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ledger")
    ap.add_argument("--answers", nargs="+", required=True)
    ap.add_argument("--derive-origins", action="store_true")
    ap.add_argument("--consolidator")
    ap.add_argument("--ledger-dir")
    ap.add_argument("--second-order")
    a = ap.parse_args()
    L = json.load(open(a.ledger))
    fails = check(L, raw_index(a.answers), a.derive_origins)
    if a.consolidator:
        ref = semantic(L)
        bad = []
        with tempfile.TemporaryDirectory() as t:
            for seed in ("1", "2", "3", "4", "5"):
                out = os.path.join(t, f"p{seed}.json")
                cmd = [sys.executable, a.consolidator, a.ledger_dir, out, "--v3", "--permute", seed]
                if a.second_order:
                    cmd += ["--second-order", a.second_order]
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
                if semantic(json.load(open(out))) != ref:
                    bad.append(seed)
        fails["I5"] = [{"seeds_differing": bad}] if bad else []
    res = {k: len(v) for k, v in fails.items()}
    print(json.dumps({"ledger": a.ledger, "failures": res, "detail": {k: v[:5] for k, v in fails.items() if v}},
                     ensure_ascii=False, indent=1))
    sys.exit(1 if any(res.values()) else 0)


if __name__ == "__main__":
    main()
