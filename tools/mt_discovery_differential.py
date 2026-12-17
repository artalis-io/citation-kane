#!/usr/bin/env python3
"""Experimental A3, Phase 1: discovery differential of a pipeline run against the sealed Mt. ledger.

Run only after the final ledger digest is committed. The ledger is the reference; the run's
records are what is measured. Nothing flows the other way.

**Ledger side.** Every first-order operation, and every second-order instruction adjudicated as
reaching the Mt.

**Run side.**
- records whose targets name `TV/2012/1`;
- uncovered-formula lines of the instruments the ledger names.

**Each ledger operation ends in exactly one class:**

| Class | Meaning |
| --- | --- |
| `applied` | a `qualified_for_application` record of the same instrument on the same Mt. unit |
| `held` | a record exists on that unit, but it is not application-qualified. Its level and reasons are the blocker |
| `visible_unsupported` | no record on that unit, but the instrument has an uncovered formula within the instruction, or an Mt. record elsewhere |
| `silent` | nothing in the run marks it |
| `instrument_absent` | the run has no record and no account line for the instrument at all |

A record matches at `unit` level when the Mt. section and paragraph agree, and at `section`
level when only the section does. Both levels are reported.

**Also reported.**
- `pipeline_only`: Mt. records that match no ledger operation;
- the blocker distribution: one line per non-applied ledger operation, with its evidence.

  tools/mt_discovery_differential.py LEDGER_JSON RECORDS_JSONL DATA_DIR OUT_JSON [--label NAME]
"""
import collections
import json
import os
import re
import sys

MT = "TV/2012/1"
U = re.compile(r"§\s*(\d+(?:/[A-Z])?)\s*(\(\d+[a-z]?\))?")


def unit_of(s):
    m = U.search(s or "")
    if not m:
        return (None, None)
    return (m.group(1), m.group(2))


def fam(op):
    return {"REENACT": "R", "REPLACE_TEXT": "T", "REPEAL_TEXT": "T", "INSERT": "I", "REPEAL": "D",
            "ANNUL": "D", "RENUMBER": "N", "REPLACE_TITLE": "T"}.get(op or "", "O")


def main():
    led_p, rec_p, data, out = sys.argv[1:5]
    label = sys.argv[sys.argv.index("--label") + 1] if "--label" in sys.argv else os.path.basename(os.path.dirname(rec_p))
    led = json.load(open(led_p))
    ops = list(led["first_order"]) + [dict(s, second_order=True) for s in led.get("second_order_reaching", [])]
    insts = {o["instrument"] for o in ops}
    recs, unc, seen_inst = [], collections.defaultdict(list), set()
    for line in open(rec_p):
        r = json.loads(line)
        i = r.get("instrument")
        if i in insts:
            seen_inst.add(i)
            if "uncovered_formula" in r:
                unc[i].append(r["uncovered_formula"]["issue_pos"])
        if any(t.startswith(MT + " ") for t in r.get("targets") or []):
            recs.append(r)
    line_cache = {}

    def byte_of(issue_text, line):
        if issue_text not in line_cache:
            offs, pos = [0], 0
            for ln in open(issue_text, "rb"):
                pos += len(ln)
                offs.append(pos)
            line_cache[issue_text] = offs
        offs = line_cache[issue_text]
        return offs[min(max(line - 1, 0), len(offs) - 1)]

    used = set()
    rows = []
    for o in ops:
        mu = unit_of(o.get("mt_unit") if not o.get("second_order") else " ".join(o.get("mt_units") or []))
        cands = [r for r in recs if r.get("instrument") == o["instrument"]]
        unit_hit, sec_hit = [], []
        for r in cands:
            for t in r.get("targets") or []:
                if not t.startswith(MT + " "):
                    continue
                tu = unit_of(t[len(MT):])
                if mu[0] and tu[0] == mu[0]:
                    (unit_hit if (mu[1] is None or tu[1] == mu[1]) else sec_hit).append(r)
        hit = unit_hit or sec_hit
        level = "unit" if unit_hit else ("section" if sec_hit else None)
        applied = [r for r in hit if r["qualification"]["level"] == "qualified_for_application"
                   and fam(r.get("operation")) == fam(o.get("operation"))]
        applied = applied or [r for r in hit if r["qualification"]["level"] == "qualified_for_application"]
        if applied:
            cls, ev = "applied", applied[0]
        elif hit:
            cls, ev = "held", hit[0]
        else:
            ev = None
            near = False
            w = o.get("where") or {}
            pk = None
            if w.get("issue_line") and o.get("issue_text"):
                b = byte_of(o["issue_text"], w["issue_line"])
                near = any(abs(p - b) < 4000 for p in unc.get(o["instrument"], []))
            if o["instrument"] not in seen_inst:
                cls = "instrument_absent"
            elif near or cands:
                cls = "visible_unsupported"
            else:
                cls = "silent"
        for r in hit:
            used.add(r["ids"]["record"])
        rows.append({"instrument": o["instrument"], "carrier": o.get("carrier"), "operation": o.get("operation"),
                     "mt_unit": o.get("mt_unit") or o.get("mt_units"), "count": o.get("count", 1),
                     "second_order": bool(o.get("second_order")), "class": cls, "match_level": level,
                     "record": ev and {"id": ev["ids"]["record"], "level": ev["qualification"]["level"],
                                       "operation": ev.get("operation"), "targets": ev.get("targets"),
                                       "refusal": ev.get("refusal"), "reasons": ev["qualification"].get("reasons"),
                                       "acceptance": ev.get("acceptance")}})
    only = [{"id": r["ids"]["record"], "instrument": r["instrument"], "carrier": r.get("carrier"),
             "operation": r.get("operation"), "targets": r.get("targets"), "level": r["qualification"]["level"]}
            for r in recs if r["ids"]["record"] not in used]
    dist = collections.Counter()
    for x in rows:
        dist[x["class"]] += x["count"]
    blockers = collections.Counter()
    for x in rows:
        if x["class"] == "held":
            key = (x["record"]["level"], ",".join(x["record"]["refusal"] or []) or x["record"]["acceptance"] or "")
        elif x["class"] != "applied":
            key = (x["class"], "")
        else:
            continue
        blockers[" | ".join(key)] += x["count"]
    res = {"label": label, "ledger_operations": sum(x["count"] for x in rows), "classes": dict(dist),
           "by_instrument": {}, "blockers": dict(blockers.most_common()),
           "pipeline_only": only, "rows": rows,
           "instruments_in_ledger": sorted(insts), "instruments_absent": sorted(insts - seen_inst),
           "pipeline_mt_instruments": sorted({r["instrument"] for r in recs})}
    for x in rows:
        b = res["by_instrument"].setdefault(x["instrument"], collections.Counter())
        b[x["class"]] += x["count"]
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1, default=dict)
    print(label, res["ledger_operations"], dict(dist), "pipeline_only", len(only))
    print("pipeline Mt instruments not in ledger:", sorted(set(res["pipeline_mt_instruments"]) - insts))


if __name__ == "__main__":
    main()
