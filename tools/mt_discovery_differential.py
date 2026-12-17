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

**Matching rules (v1).** These were refined after the first run (v0), whose result is kept.
Every rule is mechanical and reads only the unit and operation fields:
- **Subtitles.** Ledger units naming an `alcím` match `alcim:N` targets; they are never read as
  the § they mention in passing.
- **Range targets** (`{from, to}`, e.g. § 97 (2)–(5)) match every unit of the same section
  whose paragraph lies in the range.
- **Units** are compared down to section, paragraph, point and subpoint. A record on the
  same unit, or on a unit that contains it, matches at `unit` level. A record on a part of a
  coarser ledger unit matches at `section` level. A different paragraph or point never
  matches.
- **Copies.** Ledger entries with the same instrument, carrier section, Mt. unit and operation
  that came from different packets (an instrument and its unsegmented copy) are counted
  once. The number merged is reported.
- **Whole-unit replacement.** A ledger REPLACE_TEXT with no old text whose evidence reads
  "helyébe a következő rendelkezés(ek) lép(nek)" is a re-enactment, and is compared as
  REENACT.
- **Operation.** An operation-family mismatch between a matched record and the ledger is
  reported as `op_mismatch` on the row.

  tools/mt_discovery_differential.py LEDGER_JSON RECORDS_JSONL DATA_DIR OUT_JSON [--label NAME]
"""
import collections
import json
import os
import re
import sys

MT = "TV/2012/1"
U = re.compile(r"§\s*(\d+(?:/[A-Z])?)\s*(\(\d+[a-z]?\))?\s*(?:bekezdés\w*\s*)?([a-z]{1,2}(?:/[a-z])?\))?\s*(?:pont\w*\s*)?([a-z]{2}\))?")
A = re.compile(r"(\d+(?:/[A-Z])?)\.\s*alcím")


def unit_of(s):
    """(section, paragraph, point, subpoint); missing levels are None."""
    s = s or ""
    m = A.search(s)
    if m:
        return ("alcim:" + m.group(1), None, None, None)
    m = re.search(r"alcim:(\S+)", s)
    if m:
        return ("alcim:" + m.group(1), None, None, None)
    m = U.search(s)
    if not m:
        return (None, None, None, None)
    return (m.group(1), m.group(2), m.group(3), m.group(4))


def relate(t, mu):
    """How a target unit relates to a ledger unit: 'unit' (equal, or the target is coarser and
    contains it), 'part' (the target is finer, inside the ledger unit), or None."""
    if t[0] != mu[0]:
        return None
    for a, b in zip(t[1:], mu[1:]):
        if a is None and b is None:
            continue           # neither has this level (e.g. a point directly under a section)
        if a is None:
            return "unit"      # target coarser: contains the ledger unit
        if b is None:
            return "part"      # ledger coarser
        if a != b:
            return None
    return "unit"


def tstrs(t):
    """Targets are strings, or {from, to} for a range: both ends."""
    return [t.get("from", ""), t.get("to", "")] if isinstance(t, dict) else [t]


def pkey(p):
    m = re.match(r"\((\d+)([a-z]?)\)", p or "")
    return (int(m.group(1)), m.group(2)) if m else None


def target_units(t):
    """(section, paragraph) pairs a target covers; a range expands to the paragraphs between its
    ends, represented as a predicate."""
    if isinstance(t, dict):
        a, b = unit_of(t.get("from", "")[len(MT):]), unit_of(t.get("to", "")[len(MT):])
        return [("range", a, b)]
    return [("unit", unit_of(t[len(MT):]), None)]


def covers(tu, mu):
    kind, a, b = tu
    if kind == "unit":
        r = relate(a, mu)
        return {"unit": "unit", "part": "section"}.get(r)
    if a[0] != mu[0] or b[0] != mu[0]:
        # a range of whole sections, e.g. § 205–206
        try:
            if a[1] is None and b[1] is None and int(a[0]) <= int(mu[0]) <= int(b[0]):
                return "unit"
        except (TypeError, ValueError):
            pass
        return None
    if mu[1] is None:
        return "section"
    ka, kb, km = pkey(a[1]), pkey(b[1]), pkey(mu[1])
    if ka and kb and km and ka <= km <= kb:
        if a[2] is None and b[2] is None:
            return "unit"
        if a[1] == b[1] == mu[1] and mu[2] and a[2] and b[2] and a[2] <= mu[2] <= b[2]:
            return "unit"
    return None


REASONS = {0: "no_witness", 1: "witness_record", 2: "witness_text", 3: "witness_place",
           4: "witness_instrument", 5: "witness_stale", 6: "own_not_unique", 7: "own_date",
           8: "targets_differ", 9: "target_ambiguous", 10: "target_unknown", 11: "witness_version",
           12: "witness_partition", 13: "witness_interval", 14: "id_designation_only",
           15: "target_unestablished", 16: "pre_target_commencement", 17: "pre_second_order",
           18: "pre_division", 19: "pre_time", 20: "pre_group", 21: "pre_source",
           22: "evidence_untrusted", 23: "pre_instruction", 24: "pre_payload_join",
           25: "pre_semantics", 26: "pre_inv_missing", 27: "pre_inv_surplus",
           28: "pre_inv_unresolved", 29: "pre_payload_repair"}


def reasons(bits):
    return [REASONS.get(i, f"bit{i}") for i in range(32) if (bits or 0) >> i & 1]


def rsec(r):
    """The section of the instrument that carries a record: 'TV/2019/126 § 90 (2)' -> '90'."""
    m = re.search(r"§\s*(\d+(?:/[A-Z])?)", r.get("carrier") or "")
    return m.group(1) if m else None


def cdes(c):
    """A carrier designation without the instrument, in one spelling: 'TV/2020/135 § 40 c) cb)'
    and '§ 40 c) cb)' -> '40c)cb)'; '8. § (11)' -> '8(11)'."""
    c = re.sub(r"^(TV|H|R)/\S+\s*", "", c or "")
    m = re.match(r"\s*(\d+(?:/[A-Z])?)\s*\.?\s*§\s*(.*)$", c) or re.match(r"\s*§\s*(\d+(?:/[A-Z])?)\s*(.*)$", c)
    if not m:
        return None
    return m.group(1) + re.sub(r"\s+|\(\d+\.\s*alcím\)", "", m.group(2))


def fam(op):
    return {"REENACT": "R", "REPLACE_TEXT": "T", "REPEAL_TEXT": "T", "INSERT": "I", "REPEAL": "D",
            "ANNUL": "D", "RENUMBER": "N", "REPLACE_TITLE": "T"}.get(op or "", "O")


def main():
    led_p, rec_p, data, out = sys.argv[1:5]
    label = sys.argv[sys.argv.index("--label") + 1] if "--label" in sys.argv else os.path.basename(os.path.dirname(rec_p))
    led = json.load(open(led_p))
    raw = list(led["first_order"])
    merged, keep, ops = 0, {}, []
    for o in raw:
        # Decisions (no § carrier) are keyed without the carrier: readers describe their
        # operative part in different words. Only a copy from a disjoint set of packets is
        # merged; entries that share a packet are distinct operations and are all kept.
        k = (o["instrument"], o.get("section") or ("" if o["instrument"].startswith("H/") else o.get("carrier")),
             re.sub(r"\s+", " ", o.get("mt_unit") or ""), o.get("operation"))
        if k in keep and not set(keep[k]["packets"]) & set(o["packets"]):
            merged += 1
            continue
        keep.setdefault(k, o)
        ops.append(o)
    ops += [dict(s, second_order=True) for s in led.get("second_order_reaching", [])]
    insts = {o["instrument"] for o in ops}
    recs, unc, seen_inst = [], collections.defaultdict(list), set()
    for line in open(rec_p):
        r = json.loads(line)
        i = r.get("instrument")
        if i in insts:
            seen_inst.add(i)
            if "uncovered_formula" in r:
                unc[i].append(r["uncovered_formula"]["issue_pos"])
        if any(x.startswith(MT + " ") for t in r.get("targets") or [] for x in tstrs(t)):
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
        if (o.get("operation") == "REPLACE_TEXT" and not o.get("old_text")
                and re.search(r"helyébe\s+a\s+következő\s+rendelkezés", o.get("evidence") or "")):
            o = dict(o, operation="REENACT", ledger_label="REPLACE_TEXT")
        mu = unit_of(o.get("mt_unit") if not o.get("second_order") else " ".join(o.get("mt_units") or []))
        cands = [r for r in recs if r.get("instrument") == o["instrument"]]
        unit_hit, sec_hit = [], []
        for r in cands:
            for t0 in r.get("targets") or []:
                if not tstrs(t0)[0].startswith(MT + " ") or not mu[0]:
                    continue
                for tu in target_units(t0):
                    c = covers(tu, mu)
                    if c == "unit":
                        unit_hit.append(r)
                    elif c == "section":
                        sec_hit.append(r)
        unit_hit = list({id(r): r for r in unit_hit}.values())
        sec_hit = list({id(r): r for r in sec_hit}.values())
        hit = unit_hit or sec_hit
        level = "unit" if unit_hit else ("section" if sec_hit else None)
        # Evidence preference (v2): a record from the same carrier section of the instrument
        # first, then the same operation family. The class does not depend on the carrier, but a
        # row whose only evidence comes from another carrier is flagged.
        osec = o.get("section")
        same = lambda r: bool(osec) and rsec(r) == str(osec)
        ocar = cdes(o.get("carrier"))
        oold = (o.get("old_text") or "").strip()
        hit.sort(key=lambda r: (not same(r), not (ocar and cdes(r.get("carrier")) == ocar),
                                not (oold and (r.get("old_text") or "").strip() == oold),
                                fam(r.get("operation")) != fam(o.get("operation"))))
        applied = [r for r in hit if r["qualification"]["level"] == "qualified_for_application"]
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
                     "op_mismatch": bool(ev and fam(ev.get("operation")) != fam(o.get("operation"))),
                     "carrier_match": bool(ev and osec and rsec(ev) == str(osec)),
                     "same_carrier_records": sum(1 for r in hit if same(r)),
                     "record": ev and {"id": ev["ids"]["record"], "level": ev["qualification"]["level"],
                                       "operation": ev.get("operation"), "targets": ev.get("targets"),
                                       "refusal": ev.get("refusal"),
                                       "reasons": reasons(ev["qualification"].get("reasons")),
                                       "all": reasons(ev["qualification"].get("all")),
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
            r_ = x["record"]
            why = r_["reasons"] or r_["refusal"] or [r_["acceptance"] or ""]
            key = (r_["level"] + ("/" + r_["operation"] if r_["operation"] == "PRE_COMMENCEMENT_CHANGE" else ""),
                   ",".join(why))
        elif x["class"] != "applied":
            key = (x["class"], "")
        else:
            continue
        blockers[" | ".join(key)] += x["count"]
    res = {"label": label, "rules": "v2", "ledger_copies_merged": merged,
           "ledger_operations": sum(x["count"] for x in rows), "classes": dict(dist),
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
