#!/usr/bin/env python3
"""Experimental A3, Phase 2.1: apply independent source adjudications to a consolidated ledger.

**Inputs.** The ledger, and an adjudication file:

    {"adjudications": [{"ledger": "ledger:002", "field": "old_text", "value": null,
      "decision": "confirmed" | "corrected",
      "evidence": {"pdf": ..., "page": ..., "quote": ...},
      "adjudicators": ["J3", "J4"], "answers": {"J3": sha256, "J4": sha256}}]}

**What it does.**
- An entry is applied only when the adjudicators all agree.
- `corrected` replaces the field. `confirmed` keeps it.
- Either way, the field leaves `copy_disagreement`, and the entry gains `adjudicated`: the field,
  the decision and the evidence.
- A disagreement still unresolved after this step stays in `copy_disagreement` and is listed as
  disputed.

  tools/mt_ledger_adjudicate.py LEDGER.json ADJ.json OUT.json
"""
import hashlib
import json
import sys


def main():
    led, adj, out = sys.argv[1:4]
    L = json.load(open(led))
    A = json.load(open(adj))
    log = []
    for a in A["adjudications"]:
        n = int(a["ledger"].split(":")[1])
        e = L["first_order"][n]
        if len(set(json.dumps(v, sort_keys=True) for v in a.get("agreeing_values", [a["value"]]))) != 1:
            sys.exit(f"{a['ledger']}: adjudicators disagree; not applied")
        before = e.get(a["field"])
        if a["decision"] == "corrected":
            e[a["field"]] = a["value"]
        elif e.get(a["field"]) != a["value"]:
            sys.exit(f"{a['ledger']}: 'confirmed' but the ledger value differs")
        d = e.get("copy_disagreement") or {}
        d.pop(a["field"], None)
        if d:
            e["copy_disagreement"] = d
        else:
            e.pop("copy_disagreement", None)
        e.setdefault("adjudicated", []).append({k: a[k] for k in ("field", "decision", "evidence", "adjudicators")})
        log.append({"ledger": a["ledger"], "field": a["field"], "decision": a["decision"], "before": before,
                    "after": e.get(a["field"])})
    disputed = [{"ledger": f"ledger:{i:03d}", "fields": sorted(e["copy_disagreement"])}
                for i, e in enumerate(L["first_order"]) if e.get("copy_disagreement")]
    L["version_note"] = (L.get("version_note", "") + "; v3.1: independent adjudications applied").lstrip("; ")
    json.dump(L, open(out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"applied": log, "still_disputed": disputed,
                      "sha256": hashlib.sha256(open(out, "rb").read()).hexdigest()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
