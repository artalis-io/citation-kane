#!/usr/bin/env python3
"""Experimental A3, Phase 1: packets for adjudicating second-order ledger instructions.

A second-order instruction amends an act that amends the Mt. It reaches the Mt. only if it
changes what that act does to the Mt. (its text, its scope or its commencement) before that
change takes effect. Under Jat. 12. § (2) an amending provision is spent the day after it
takes effect, so a later amendment or repeal of it no longer changes the Mt.

**One packet per amended act** (split above 45 items). It holds:
- where the amended act is printed (issue text, PDF, pages), from its round-1 or round-2
  ledger packet;
- the act's first-order Mt. instructions from the consolidated ledger: carrier, Mt. unit,
  operation and the commencement the ledger reader computed;
- every second-order instruction aimed at the act, with where its amending instrument is
  printed.

The input is the consolidated ledger and the ledger packets only.

  tools/mt_ledger_second_order.py LEDGER_ROOT CONSOLIDATED_JSON OUT_DIR
"""
import glob
import json
import os
import sys


def main():
    root, cons, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    d = json.load(open(cons))
    packets = {}
    for f in glob.glob(os.path.join(root, "packets-r1", "L-*.json")) + glob.glob(os.path.join(root, "packets-r2", "L2-*.json")):
        p = json.load(open(f))
        packets[p["packet"]] = p
    by_cand = {}
    for p in packets.values():
        by_cand.setdefault(p["candidate"], []).append(p)

    def where(packet_ids):
        out_ = []
        for pid in packet_ids:
            p = packets[pid]
            out_.append({"packet": pid, "issue_text": p["issue_text"], "pdf": p["pdf"], "view": p.get("view"),
                         "pdf_pages": p.get("pdf_pages")})
        return out_

    groups = {}
    for s in d["second_order"]:
        groups.setdefault(s["amended_act"] or "UNKNOWN", []).append(s)
    n = 0
    manifest = []
    for act in sorted(groups):
        items = groups[act]
        first = [e for e in d["first_order"] if e["instrument"] == act]
        locs = [{"issue_text": p["issue_text"], "pdf": p["pdf"], "view": p.get("view"), "pdf_pages": p.get("pdf_pages")}
                for p in by_cand.get(act, [])]
        if not locs:
            seen = set()
            for e in first:
                for pid in e["packets"]:
                    if pid not in seen:
                        seen.add(pid)
                        locs += [{k: v for k, v in w.items() if k != "packet"} for w in where([pid])]
        # second-order carriers aimed at this act are part of its Mt. relevance too
        so_carriers = [s for s in d["second_order"] if s["instrument"] == act]
        for i in range(0, len(items), 45):
            n += 1
            chunk = items[i:i + 45]
            pk = {"packet": f"SO-{n:02d}", "amended_act": act, "amended_act_printed": locs,
                  "amended_act_mt_instructions": [{k: e.get(k) for k in ("carrier", "operation", "mt_unit", "scope",
                                                                         "commences", "evidence")} for e in first],
                  "amended_act_second_order_instructions": [{k: s.get(k) for k in ("carrier", "operation", "amended",
                                                                                    "commences", "evidence")}
                                                            for s in so_carriers],
                  "items": [{"item": f"SO-{n:02d}-{j + 1:02d}", "instrument": s["instrument"], "carrier": s["carrier"],
                             "operation": s["operation"], "amended": s["amended"], "mt_unit_stated": s["mt_unit"],
                             "commences": s["commences"], "evidence": s["evidence"],
                             "printed": where(s["packets"])} for j, s in enumerate(chunk)]}
            json.dump(pk, open(os.path.join(out, pk["packet"] + ".json"), "w"), ensure_ascii=False, indent=1)
            manifest.append({"packet": pk["packet"], "amended_act": act, "items": len(chunk),
                             "act_located": bool(locs), "mt_instructions": len(first)})
    json.dump(manifest, open(os.path.join(out, "manifest.json"), "w"), ensure_ascii=False, indent=1)
    print(n, "packets,", sum(m["items"] for m in manifest), "items")
    for m in manifest:
        print(m)


if __name__ == "__main__":
    main()
