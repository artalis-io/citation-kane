#!/usr/bin/env python3
"""A2c.6 independent audit, instrument level: build the third-reader packets.

The triage rule, fixed before any third-reader packet is built (execution log):

Sent to a third reader, all of them:
- recorded_wrong, when a matched record is application-qualified;
- inventory, when the instruction's records include an application-qualified one;
- pipeline_only;
- uncovered_outside;
- not_recorded, when the instruction is *silent*: the pipeline has no record of any level
  for the instruction, and no uncovered formula inside it.

Sent as a seeded 1-in-10 sample (seed "20261220/third"), weight 10 in the estimates:
- not_recorded, when the instruction is *visible*: the pipeline has a record of the
  instruction at some level, or an uncovered formula inside it;
- inventory, when every record of the instruction is held (not application-qualified).

Counted, not read:
- recorded_wrong when every matched record is held. A held record is never applied, so it
  does not change the applied law. Holds are measured at record level (stratum R).

The reason for the sample: the pipeline's own output already signals a visible instruction,
so its existence is not in dispute between the two sides. The sample measures how often the
auditor's operation is not real.

  tools/a2c6_third_packets.py AUDIT_DIR
"""
import glob
import json
import os
import random
import sys

CAP = 40


def enumeration(audit, num, files):
    """The primary enumeration as the matcher read it: instruments-2 first, else parts in order."""
    two = os.path.join(audit, "answers", "instruments-2", f"I-{num}.json")
    parts = sorted(glob.glob(os.path.join(audit, "answers", "instruments-2", f"I-{num}.part*.json")))
    if not os.path.exists(two) and not parts:
        one = os.path.join(audit, "answers", "instruments", f"I-{num}.json")
        parts = sorted(glob.glob(os.path.join(audit, "answers", "instruments", f"I-{num}.part*.json")))
        src = [one] if os.path.exists(one) else parts
    else:
        src = [two] if os.path.exists(two) else parts
    ins = []
    for p in src:
        ins.extend(json.load(open(p)).get("instructions", []))
    return ins, [os.path.relpath(p, audit) for p in src]


def main():
    audit = sys.argv[1]
    rng = random.Random("20261220/third")
    out = os.path.join(audit, "thirdreader")
    os.makedirs(out, exist_ok=True)
    summary = {"packets": 0, "items": 0, "visible_not_recorded": 0, "visible_sampled": 0,
               "silent_not_recorded": 0, "by_kind": {}}
    for mf in sorted(glob.glob(os.path.join(audit, "matching", "answers", "M-*.json"))):
        num = os.path.basename(mf)[2:5]
        m = json.load(open(mf))
        mp = json.load(open(os.path.join(audit, "matching", f"M-{num}.json")))
        ins, src = enumeration(audit, num, m.get("enumeration_files"))
        recs = mp["records"]
        unc_by_i = {}
        for u in m.get("uncovered", []):
            if u.get("instruction") is not None:
                unc_by_i.setdefault(u["instruction"], []).append(u)
        items = []

        def add(kind, **kw):
            items.append(dict(id=f"{num}-{len(items):03d}", kind=kind, **kw))
            summary["by_kind"][kind] = summary["by_kind"].get(kind, 0) + 1

        for ii in m.get("instructions", []):
            i = ii.get("i")
            aud = ins[i] if isinstance(i, int) and i < len(ins) else None
            visible = bool(ii.get("record_idx")) or bool(unc_by_i.get(i))
            for op in ii.get("operations", []):
                oc = op.get("outcome")
                j = op.get("j")
                aop = (aud or {}).get("operations", [])
                aop = aop[j] if isinstance(j, int) and j < len(aop) else None
                ctx = {"auditor_instruction": {k: (aud or {}).get(k) for k in ("where", "construction", "note")},
                       "auditor_operation": aop, "matcher_where": ii.get("where"), "matcher_note": op.get("note"),
                       "records": [recs[r] for r in op.get("record_idx", []) if isinstance(r, int) and r < len(recs)]}
                if oc == "not_recorded":
                    if visible:
                        summary["visible_not_recorded"] += 1
                        if rng.random() < 0.1:
                            summary["visible_sampled"] += 1
                            add("not_recorded", visible=True, **ctx)
                    else:
                        summary["silent_not_recorded"] += 1
                        add("not_recorded", visible=False, **ctx)
                elif oc == "recorded_wrong":
                    if any(r.get("level") == "qualified_for_application" for r in ctx["records"]):
                        add("recorded_wrong", **ctx)
                    else:
                        summary["held_recorded_wrong"] = summary.get("held_recorded_wrong", 0) + 1
            inv = ii.get("inventory") or {}
            irecs = [recs[r] for r in ii.get("record_idx", []) if isinstance(r, int) and r < len(recs)]
            qual = any(r.get("level") == "qualified_for_application" for r in irecs)
            if inv.get("result") == "disagree":
                summary["inventory_disagree_" + ("qualified" if qual else "held")] = \
                    summary.get("inventory_disagree_" + ("qualified" if qual else "held"), 0) + 1
            if inv.get("result") == "disagree" and (qual or rng.random() < 0.1):
                add("inventory", sampled=not qual, auditor_count=inv.get("auditor"), pipeline_count=inv.get("pipeline"),
                    auditor_instruction={k: (aud or {}).get(k) for k in ("where", "operations")},
                    records=[recs[r] for r in ii.get("record_idx", []) if isinstance(r, int) and r < len(recs)])
        for po in m.get("pipeline_only", []):
            r = po.get("record_idx")
            add("pipeline_only", record=recs[r] if isinstance(r, int) and r < len(recs) else None,
                matcher_note=po.get("note"))
        for d in m.get("disagreements", []):
            if d.get("kind") == "uncovered_outside":
                add("uncovered_outside", lines=d.get("lines"), matcher_note=d.get("note"))
        if not items:
            continue
        for k in range(0, len(items), CAP):
            chunk = items[k:k + CAP]
            name = f"T-{num}" + (f"-{k // CAP + 1}" if len(items) > CAP else "")
            json.dump({"packet": name, "instrument": mp["instrument"], "view": mp["view"],
                       "pdf_pages": mp["pdf_pages"], "enumeration_files": src, "items": chunk},
                      open(os.path.join(out, name + ".json"), "w"), ensure_ascii=False, indent=1)
            summary["packets"] += 1
        summary["items"] += len(items)
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
