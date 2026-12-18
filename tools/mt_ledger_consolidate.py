#!/usr/bin/env python3
"""Experimental A3, Phase 1: consolidate the sealed ledger answers into one Mt. ledger.

**Input.** The sealed reader answers of round 1 (`ledger/answers`) and round 2
(`ledger/answers-r2`). Nothing from the parser's records, inventory or account is read.

**Instrument identity.** A packet's candidate names the instrument, except for unsegmented
regions and correction sections. There, the instrument is taken from the act or decision
the reader names in the carrier, or else from the printed heading.

**Deduplication.** The same instruction can reach the ledger twice, for example through an
instrument packet and an unsegmented issue packet. Operations are merged on (instrument,
carrier section, Mt. unit, operation). Every merged operation keeps the packets it came from.

**Second-order instructions** (an instruction that amends an act which amends the Mt.). They
are resolved against the ledger's own first-order carriers of the amended act:
- `mt_carrier`: the amended section of that act carries an Mt. change;
- `other_unit`: it does not, so the instruction does not reach the Mt.;
- `unresolved`: the amended act or unit cannot be read from the answer, or the amended act
  has no first-order carriers in the ledger. These need a reader.

**Second-order adjudication** (`--second-order DIR`). When the adjudicators' answers are given,
each second-order instruction carries their decision, and those decided `reaches_mt` are
listed under `second_order_reaching` with the Mt. units they affect.

**Rules v2** (`--v2`, added 2026-12-17 after the count reconciliation; v1 stays the default so
the sealed `mt-ledger.json` reproduces):
- *Label normalisation.* A REPLACE_TEXT with no old text replaces a whole unit, so it is the same
  operation as REENACT. It is keyed as REENACT, and the reader's label is kept as `ledger_label`.
- *Copies.* Operations on the same (instrument, carrier section, Mt. unit, operation) are grouped.
  A group holds as many distinct operations as the largest number any single packet recorded for
  it, so an instrument read twice (segmented and unsegmented) is not counted twice. Within one
  packet, operations that differ in old text (two substitutions in one paragraph) stay distinct.
  Decisions (no § carrier) are grouped without the carrier.
- Scope wording no longer splits a group: readers describe the same scope in different words.

**Rules v3** (`--v3`, 2026-12-18): v2's grouping, but a split operation's fields come from its
own raw answer operation (the v2 defect copied them from the group's first member; ledger v3
receipt). Every entry carries `origins`. `--permute SEED` shuffles the inputs (permutation
control); `--mutant-first-payload` reproduces the v2 defect (mutation control). The integrity
checker is `tools/mt_ledger_check.py`.

  tools/mt_ledger_consolidate.py LEDGER_DIR OUT_JSON [--second-order SECOND_ORDER_DIR] [--v2 | --v3]
"""
import glob
import json
import os
import re
import sys

ACT = re.compile(r"(\d{4})\.\s*évi\s+([IVXLCDM]+)\.\s*törvény")
AB = re.compile(r"(\d+)/(\d{4})\.\s*\([^)]*\)\s*([A-Z]{2,5})\s+határozat")
SEC = re.compile(r"(\d+/?[A-Z]?)\s*\.?\s*§|§\s*(\d+/?[A-Z]?)")


def roman_to_int(s):
    v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    t = 0
    for i, ch in enumerate(s):
        n = v[ch]
        t += -n if i + 1 < len(s) and v[s[i + 1]] > n else n
    return t


def act_key(text):
    m = AB.search(text or "")
    if m and (text or "").lstrip().startswith(m.group(0)[:3]):
        return f"H/{m.group(2)}/{m.group(3)}/{m.group(1)}"
    m = ACT.search(text or "")
    if m and not (m.group(1) == "2012" and m.group(2) == "I"):
        return f"TV/{m.group(1)}/{roman_to_int(m.group(2))}"
    m = AB.search(text or "")
    if m:
        return f"H/{m.group(2)}/{m.group(3)}/{m.group(1)}"
    return None


def section(text):
    m = SEC.search(text or "")
    if not m:
        return None
    return (m.group(1) or m.group(2)).replace("/", "/")


def norm_unit(u):
    return re.sub(r"\s+", " ", (u or "").replace("–", "-")).strip()


def norm_op(op, old):
    return "REENACT" if op == "REPLACE_TEXT" and not (old or "").strip() else op


def regroup_v2(first_v1, answers):
    """Rebuild the first-order list under rules v2 from the raw answers (see the docstring)."""
    per = {}
    order = []
    meta = {(e["instrument"], e["carrier"], norm_unit(e["mt_unit"]), e["operation"]): e for e in first_v1}
    for e in first_v1:
        inst = e["instrument"]
        sec = e["section"] or ("" if inst.startswith("H/") else e["carrier"])
        g = (inst, sec, norm_unit(e["mt_unit"]), norm_op(e["operation"], e["old_text"]))
        if g not in per:
            per[g] = {}
            order.append(g)
        # one slot per (packet, old text): distinct substitutions within a packet stay distinct
        for p in e["packets"]:
            per[g].setdefault(p, [])
    # count each packet's distinct operations in the group from the raw answers
    for a in answers:
        p = a["packet"]
        for ins in a.get("instructions", []):
            for op in ins.get("operations", []):
                if ins.get("kind") == "second_order" or op.get("amended_amender"):
                    continue
                for g in order:
                    if p in per[g] and norm_unit(op.get("mt_unit")) == g[2] \
                            and norm_op(op.get("operation"), op.get("old_text")) == g[3]:
                        key = ((ins.get("where") or {}).get("carrier"), (op.get("old_text") or "").strip())
                        if key not in per[g][p]:
                            per[g][p].append(key)
    out = []
    for g in order:
        members = [e for e in first_v1
                   if (e["instrument"], e["section"] or ("" if e["instrument"].startswith("H/") else e["carrier"]),
                       norm_unit(e["mt_unit"]), norm_op(e["operation"], e["old_text"])) == g]
        n = max((len(v) for v in per[g].values()), default=1) or 1
        best = max(per[g], key=lambda p: len(per[g][p]))
        base = members[0]
        for i in range(n):
            e = dict(base)
            e["operation"] = g[3]
            if base["operation"] != g[3]:
                e["ledger_label"] = base["operation"]
            e["packets"] = sorted({p for m in members for p in m["packets"]})
            e["copies"] = len(members)
            if n > 1:
                e["carrier"], e["old_text"] = per[g][best][i]
                e["split_from_packet"] = best
            e["count"] = 1
            out.append(e)
    return out


PER_OP = ("mt_unit", "scope", "old_text", "new_text_head", "new_text_tail", "commences")


def regroup_v3(first_v1, answers, mutant=False):
    """Rules v3 (2026-12-18): rules v2's grouping, with every split operation's fields taken from
    its own raw answer operation, never from a sibling (the v2 defect, corrected in ledger v3).

    Each entry carries `origins`: the raw answer operations it consolidates (packet, carrier,
    unit, operation, old text). `--mutant-first-payload` reproduces the v2 defect for the
    integrity checker's mutation control."""
    raw = {}
    for a in answers:
        for ins in a.get("instructions", []):
            car = (ins.get("where") or {}).get("carrier")
            for op in ins.get("operations", []):
                k = (a["packet"], car, norm_unit(op.get("mt_unit")), norm_op(op.get("operation"), op.get("old_text")),
                     (op.get("old_text") or "").strip())
                raw.setdefault(k, []).append((ins, op))
    out = regroup_v2(first_v1, answers)
    members = {}
    for e in first_v1:
        inst = e["instrument"]
        sec = e["section"] or ("" if inst.startswith("H/") else e["carrier"])
        members.setdefault((inst, sec, norm_unit(e["mt_unit"]), norm_op(e["operation"], e["old_text"])), []).append(e)
    for e in out:
        inst = e["instrument"]
        sec = e["section"] or ("" if inst.startswith("H/") else e["carrier"])
        g = (inst, sec, norm_unit(e["mt_unit"]), e["operation"])
        origins = [o for m in members.get(g, []) for o in m.get("origins", [])]
        if e.get("split_from_packet"):
            k = (e["split_from_packet"], e["carrier"], norm_unit(e["mt_unit"]), e["operation"], (e["old_text"] or "").strip())
            hits = raw.get(k, [])
            if len(hits) != 1:
                e["v3_unresolved_split"] = len(hits)
            elif not mutant:
                ins, op = hits[0]
                for f in PER_OP:
                    e[f] = op.get(f)
                e["where"], e["evidence"] = ins.get("where"), ins.get("evidence")
            origins = [o for o in origins if (o["packet"], o["carrier"], (o["old_text"] or "").strip())
                       == (e["split_from_packet"], e["carrier"], (e["old_text"] or "").strip())] or origins
        e["origins"] = sorted(origins, key=lambda o: json.dumps(o, sort_keys=True, ensure_ascii=False))
        if not e.get("split_from_packet") and not mutant:
            # Order independence: the representative fields come from the canonical origin (the
            # least by packet, carrier, operation), never from whichever answer was read first.
            # Copies that disagree on a field are listed, so the disagreement stays visible.
            cands = []
            for o in e["origins"]:
                k = (o["packet"], o["carrier"], norm_unit(o["mt_unit"]), norm_op(o["operation"], o["old_text"]),
                     (o["old_text"] or "").strip())
                for ins, op in raw.get(k, []):
                    cands.append((json.dumps([o["packet"], o["carrier"], op], sort_keys=True, ensure_ascii=False), o, ins, op))
            if cands:
                cands.sort(key=lambda c: c[0])
                _, o, ins, op = cands[0]
                for f in PER_OP:
                    e[f] = op.get(f)
                e["carrier"], e["where"], e["evidence"] = o["carrier"], ins.get("where"), ins.get("evidence")
                dis = {f: sorted({json.dumps(c[3].get(f), ensure_ascii=False) for c in cands})
                       for f in PER_OP if len({json.dumps(c[3].get(f), ensure_ascii=False) for c in cands}) > 1}
                if len({c[1]["carrier"] for c in cands}) > 1:
                    dis["carrier"] = sorted({c[1]["carrier"] for c in cands})
                if dis:
                    e["copy_disagreement"] = {f: [json.loads(x) if x.startswith(("\"", "{", "[", "n")) else x for x in v]
                                              if f != "carrier" else v for f, v in dis.items()}
    return out


def load(d):
    out = []
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        out.append(json.load(open(f)))
    return out


def main():
    led, out = sys.argv[1], sys.argv[2]
    so_dir = sys.argv[sys.argv.index("--second-order") + 1] if "--second-order" in sys.argv else None
    root = os.path.dirname(os.path.abspath(led))
    issue_of = {}
    for f in glob.glob(os.path.join(root, "packets-r1", "L-*.json")) + glob.glob(os.path.join(root, "packets-r2", "L2-*.json")):
        p = json.load(open(f))
        issue_of[p["packet"]] = p["issue_text"]
    answers = load(os.path.join(led, "answers")) + load(os.path.join(led, "answers-r2"))
    if "--permute" in sys.argv:
        # permutation-invariance control: shuffle the answers and their instructions
        import random
        rng = random.Random(sys.argv[sys.argv.index("--permute") + 1])
        rng.shuffle(answers)
        for a_ in answers:
            rng.shuffle(a_.get("instructions", []))
    v3 = "--v3" in sys.argv
    ops = {}
    second = []
    relations = {}
    for a in answers:
        cand = a["candidate"]
        relations.setdefault(a["relation"], []).append(a["packet"])
        if a["relation"] not in ("amends_mt", "amends_mt_amender", "lifecycle"):
            continue
        base = cand if re.match(r"^(TV|H)/", cand) else act_key(a.get("instrument_heading"))
        for ii, ins in enumerate(a.get("instructions", [])):
            carrier = ins.get("where", {}).get("carrier") or ""
            # A segmented packet's candidate is the instrument. Only regions without one
            # (unsegmented issues, correction sections) take it from the carrier.
            inst = cand if re.match(r"^(TV|H|R)/", cand) else (act_key(carrier) or base or cand)
            sec = section(carrier)
            for oi, op in enumerate(ins.get("operations", [])):
                origin = {"packet": a["packet"], "carrier": carrier, "mt_unit": op.get("mt_unit"),
                          "operation": op.get("operation"), "old_text": op.get("old_text")}
                try:
                    count = int(op.get("count") or 1)
                except (TypeError, ValueError):
                    count = 1
                if ins.get("kind") == "second_order" or op.get("amended_amender"):
                    second.append({"packet": a["packet"], "instrument": inst, "carrier": carrier,
                                   "operation": op.get("operation"), "amended": op.get("amended_amender"),
                                   "mt_unit": op.get("mt_unit"), "commences": op.get("commences"),
                                   "count": count, "evidence": ins.get("evidence")})
                    continue
                key = (inst, sec or carrier, norm_unit(op.get("mt_unit")), op.get("operation"),
                       norm_unit(op.get("scope")))
                e = ops.get(key)
                if e is None:
                    e = ops[key] = {"instrument": inst, "carrier": carrier, "section": sec,
                                    "kind": ins.get("kind"), "operation": op.get("operation"),
                                    "mt_unit": op.get("mt_unit"), "scope": op.get("scope"),
                                    "old_text": op.get("old_text"), "new_text_head": op.get("new_text_head"),
                                    "new_text_tail": op.get("new_text_tail"), "commences": op.get("commences"),
                                    "count": count, "packets": [], "evidence": ins.get("evidence"),
                                    "where": ins.get("where"), "issue_text": issue_of.get(a["packet"])}
                else:
                    e["count"] = max(e["count"], count)
                e["packets"].append(a["packet"])
                if v3:
                    e.setdefault("origins", []).append(origin)
    first = sorted(ops.values(), key=lambda e: (e["instrument"], str(e["section"]), str(e["mt_unit"])))
    if v3:
        first = regroup_v3(first, answers, mutant="--mutant-first-payload" in sys.argv)
        for e in first:
            e["packets"] = sorted(set(e["packets"]))
    elif "--v2" in sys.argv:
        first = regroup_v2(first, answers)
    carriers = {}
    for e in first:
        if e["section"]:
            carriers.setdefault(e["instrument"], set()).add(e["section"])
    # Second order: dedupe, then resolve.
    seen = {}
    for s in second:
        amended = s["amended"] or ""
        s["amended_act"] = act_key(amended)
        s["amended_section"] = section(re.sub(ACT, "", amended))
        k = (s["instrument"], section(s["carrier"]) or s["carrier"], s["amended_act"], s["amended_section"],
             s["operation"], norm_unit(amended))
        if k in seen:
            seen[k]["packets"].append(s["packet"])
            continue
        s["packets"] = [s.pop("packet")]
        if not s["amended_act"] or not s["amended_section"]:
            s["resolution"] = "unresolved"
        elif s["amended_act"] not in carriers:
            s["resolution"] = "unresolved"
        elif s["amended_section"] in carriers[s["amended_act"]]:
            s["resolution"] = "mt_carrier"
        else:
            s["resolution"] = "other_unit"
        seen[k] = s
    second_l = list(seen.values())
    reaching = []
    if so_dir:
        items = {}
        for f in sorted(glob.glob(os.path.join(so_dir, "SO-*.json"))):
            pk = json.load(open(f))
            for it in pk["items"]:
                items.setdefault((pk["amended_act"] or "UNKNOWN", it["carrier"], it["operation"], it["amended"]), it["item"])
        answers = {}
        for f in sorted(glob.glob(os.path.join(so_dir, "answers", "SO-*.json"))):
            for it in json.load(open(f)).get("items", []):
                answers[it["item"]] = it
        for s_ in second_l:
            k = (s_["amended_act"] or "UNKNOWN", s_["carrier"], s_["operation"], s_["amended"])
            iid = items.get(k)
            d_ = answers.get(iid) if iid else None
            s_["item"] = iid
            s_["decision"] = d_ and d_.get("decision")
            s_["effect"] = d_ and d_.get("effect")
            s_["mt_units"] = d_ and d_.get("mt_units")
            s_["item_commences"] = d_ and d_.get("item_commences")
            s_["why"] = d_ and d_.get("why")
            if s_["decision"] == "reaches_mt":
                rk = (s_["instrument"], s_["amended_act"], tuple(s_["mt_units"] or []))
                if rk not in {(x["instrument"], x["amended_act"], tuple(x["mt_units"] or [])) for x in reaching}:
                    reaching.append(s_)
    res = {"first_order": first, "second_order": second_l, "second_order_reaching": reaching,
           "instruments": sorted({e["instrument"] for e in first}),
           "carriers": {k: sorted(v) for k, v in carriers.items()},
           "relations": {k: len(v) for k, v in relations.items()},
           "counts": {"first_order_operations": sum(e["count"] for e in first),
                      "first_order_entries": len(first),
                      "second_order": {r: sum(1 for s in second_l if s["resolution"] == r)
                                       for r in ("mt_carrier", "other_unit", "unresolved")},
                      "second_order_decisions": dict(__import__("collections").Counter(
                          str(s_.get("decision")) for s_ in second_l))}}
    json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res["counts"], ensure_ascii=False), len(res["instruments"]), "instruments")


if __name__ == "__main__":
    main()
