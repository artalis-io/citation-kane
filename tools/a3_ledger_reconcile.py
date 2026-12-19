#!/usr/bin/env python3
"""A3 Phase 2.2: reconciliation of the completeness census with the reference ledger (a report).

**Isolation.** This tool is a report, after the fact. The ledger is read here and nowhere on the
automatic path: modes A and B (`tools/mt_reconstruct_auto.py`), the completeness guard and the
conservation check (`tools/a3_conservation.py`) refuse any ledger input, and neither imports this
file. Its output is never an input to them. It reads no evaluation truth (reader answers, scores).

**What it maps.** Each Mt. instruction the census recognised (`a3_structural.py census`: an item
or provision, with its instrument and byte span) to the ledger's first-order operations, by an
explicit mapping that keeps one-to-many (one instruction, several operations) and many-to-one
(one operation, several instructions):
1. by designation: the instruction's section, paragraph and list item (read from the view at its
   span) against the operation's carrier ("§ 85 (13)", "8. § (5)", "18. § a)", "§ 40 c) ca)");
   a Constitutional Court decision by its point;
2. when the designation leaves several instructions (or none, as in a decision's "rendelkező
   rész"), by the operation's evidence, the gazette words the ledger quotes, located in the view
   (white space normalised; the longest piece between ellipses).
Every instruction with no operation and every operation with no instruction is listed with the
reason the tool can state; the receipt gives the reading of each.

  a3_ledger_reconcile.py --census CENSUS.json --index INDEX --ledger LEDGER.json --out OUT.json

Python standard library only.
"""
import argparse
import bisect
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load_structural():
    import importlib.util
    spec = importlib.util.spec_from_file_location("a3_structural", os.path.join(HERE, "a3_structural.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


st = load_structural()


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def designation(v, ins):
    """(section, paragraph, item) of a census instruction, read from the view."""
    a = ins["chars"][0]
    if ins["provision"].startswith("decision:"):
        return ("point:" + ins["provision"].split(":")[1], None, None)
    secs = [m for m in st.SEC_RE.finditer(v.mask, 0, min(len(v.mask), a + 60)) if m.start() <= a]
    sec = secs[-1].group(1) if secs else None
    s0 = secs[-1].start() if secs else 0
    pars = [m for m in st.PAR_RE.finditer(v.mask, s0, min(len(v.mask), a + 60)) if m.start() <= a]
    par = pars[-1].group(1) if pars else None
    if par is None and secs:
        # "15. § (1) A …": the first paragraph on the section's own line
        m = re.match(r"\d+(?:/[A-Z])?\.\s*§[ \t]*\((\d+[a-z]?)\)", v.mask[s0:s0 + 40])
        par = m.group(1) if m else None
    return (sec, par, ins["item"])


ORDINAL = {"első": 1, "második": 2, "harmadik": 3, "negyedik": 4, "ötödik": 5, "hatodik": 6}


def decision_point(op):
    c = op.get("carrier") or ""
    m = re.search(r"(\d+)\.\s*pont", c)
    if m:
        return "point:" + m.group(1)
    m = re.search(r"(" + "|".join(ORDINAL) + r")\s+bekezdés", c)
    return "point:" + str(ORDINAL[m.group(1)]) if m else None


CARRIER_SEC = re.compile(r"(?:§\s*(\d+(?:/[A-Z])?)|(\d+(?:/[A-Z])?)\.\s*§)")
CARRIER_PAR = re.compile(r"\((\d+[a-z]?)\)")
CARRIER_ITEM = re.compile(r"(?<![\w(])([a-z]{1,3})\)")


def ledger_designation(op):
    c = op.get("carrier") or ""
    m = CARRIER_SEC.search(c)
    sec = (m.group(1) or m.group(2)) if m else (str(op["section"]) if op.get("section") else None)
    rest = c[m.end():] if m else c
    p = CARRIER_PAR.search(rest)
    i = CARRIER_ITEM.search(rest)
    return sec, p.group(1) if p else None, i.group(1) if i else None


def norm_map(text):
    """White space collapsed: (normalised text, normalised offset -> original offset)."""
    out, idx, sp = [], [], False
    for k, ch in enumerate(text):
        if ch.isspace():
            if not sp:
                out.append(" ")
                idx.append(k)
            sp = True
        else:
            out.append(ch)
            idx.append(k)
            sp = False
    return "".join(out), idx


def locate(v, evidence):
    if not evidence:
        return None
    if not hasattr(v, "_norm"):
        v._norm = norm_map(v.text)
    nt, idx = v._norm
    pieces = [p.strip(" .,;:") for p in re.split(r"\.\.\.|…", evidence)]
    pieces = sorted([p for p in pieces if len(p) >= 25], key=len, reverse=True)
    for p in pieces:
        q = re.sub(r"\s+", " ", p)
        k = nt.find(q)
        if k < 0 and len(q) > 60:
            k = nt.find(q[:60])
        if k >= 0:
            return idx[k]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--census", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    census = json.load(open(a.census))
    ledger = json.load(open(a.ledger))
    vdir = os.path.dirname(os.path.realpath(a.index))
    rows = {x["key"]: x for x in st.load_index(a.index)}
    views = {}

    def view(f):
        if f not in views:
            views[f] = st.View(os.path.join(vdir, f))
        return views[f]

    ins = census["instructions"]
    by_inst = {}
    for k, i in enumerate(ins):
        i["id"] = k
        i["designation"] = designation(view(i["file"]), i)
        by_inst.setdefault(i["instrument"], []).append(i)
    ops = ledger["first_order"]
    o2i, i2o = {}, {k: [] for k in range(len(ins))}
    unmapped = []
    for n, op in enumerate(ops):
        inst = op["instrument"]
        cands = by_inst.get(inst, [])
        if not cands:
            x = rows.get(inst)
            why = ("instrument not in the census: " +
                   ("no view" if not x or not x.get("file") or not os.path.exists(os.path.join(vdir, x["file"]))
                    else "its view has no recognised Mt. instruction"))
            unmapped.append({"op": n, "instrument": inst, "carrier": op.get("carrier"), "operation": op["operation"],
                             "mt_unit": op.get("mt_unit"), "why": why})
            continue
        sec, par, item = ledger_designation(op)
        how = "designation"
        if cands[0]["designation"][0] and cands[0]["designation"][0].startswith("point:"):
            pt = decision_point(op)
            hit = [i for i in cands if i["designation"][0] == pt]
        else:
            hit = [i for i in cands if i["designation"][0] == sec and
                   (par is None or i["designation"][1] in (par, None)) and
                   (item is None or i["designation"][2] in (item, None)) and
                   (par is not None or i["designation"][1] is None or True)]
            # a ledger operation naming a paragraph matches only that paragraph's instructions
            if par is not None:
                exact = [i for i in hit if i["designation"][1] == par]
                hit = exact or hit
            if item is not None:
                exact = [i for i in hit if i["designation"][2] == item]
                hit = exact or hit
        if len(hit) > 1 and op.get("mt_unit"):
            # the operation's Mt. unit cited in the instruction's own words (the ledger names the
            # unit, not the list item, when one carrier holds several)
            m = re.match(r"§ (\d+(?:/[A-Z])?)(?: \((\d+[a-z]?)\))?(?: ([a-z]{1,3})\))?", op["mt_unit"])
            if m:
                def cites(i):
                    t = view(i["file"]).text[i["chars"][0]:i["chars"][1]]
                    ok = re.search(r"(?<![\d/])" + re.escape(m.group(1)) + r"\.\s*§", t)
                    return ok and (not m.group(2) or re.search(r"\(" + re.escape(m.group(2)) + r"\)", t[ok.start():])) and \
                        (not m.group(3) or re.search(r"(?<![\w(])" + m.group(3) + r"\)", t[ok.start():]))
                by_unit = [i for i in hit if cites(i)]
                if len(by_unit) == 1:
                    hit, how = by_unit, "designation+unit"
        if len(hit) != 1:
            pos = locate(view(cands[0]["file"]), op.get("evidence"))
            if pos is not None:
                at = [i for i in cands if i["chars"][0] <= pos < i["chars"][1]]
                # the evidence may start in the provision's lead-in: the instruction whose
                # provision holds it and whose designation agrees
                if not at:
                    at = [i for i in (hit or cands) if i["chars"][0] > pos and
                          i["chars"][0] - pos < 400 and (not hit or i in hit)]
                    at = at[:1] if at and not hit else [i for i in at if i in hit][:1] if hit else at
                if at:
                    hit, how = at, "evidence"
        if not hit:
            unmapped.append({"op": n, "instrument": inst, "carrier": op.get("carrier"), "operation": op["operation"],
                             "mt_unit": op.get("mt_unit"), "designation": [sec, par, item],
                             "why": "no census instruction with this designation, evidence not located in one"})
            continue
        o2i[n] = {"instructions": [i["id"] for i in hit], "how": how}
        for i in hit:
            i2o[i["id"]].append(n)
    no_op = [{"id": i["id"], "instrument": i["instrument"], "provision": i["provision"], "item": i["item"],
              "designation": i["designation"], "status": i.get("status"), "text": i["text"][:200]}
             for i in ins if not i2o[i["id"]]]
    many_to_one = {n: m for n, m in o2i.items() if len(m["instructions"]) > 1}
    one_to_many = {k: v for k, v in i2o.items() if len(v) > 1}
    second = ledger.get("second_order_reaching") or []
    out = {"version": "cik-a3-p22-ledger-reconcile/1",
           "note": "report only: the ledger is never an input of modes A or B, the guard or the conservation check",
           "inputs": {"census": {"path": os.path.realpath(a.census), "sha256": sha(a.census)},
                      "ledger": {"path": os.path.realpath(a.ledger), "sha256": sha(a.ledger)},
                      "index": {"path": os.path.realpath(a.index), "sha256": sha(a.index)}},
           "counts": {"instructions": len(ins), "ledger_first_order": len(ops),
                      "ledger_second_order_reaching": len(second),
                      "ops_mapped": len(o2i), "ops_unmapped": len(unmapped),
                      "instructions_with_ops": sum(1 for v in i2o.values() if v),
                      "instructions_without_ops": len(no_op),
                      "one_instruction_several_ops": len(one_to_many),
                      "one_op_several_instructions": len(many_to_one),
                      "mapped_by": {h: sum(1 for m in o2i.values() if m["how"] == h) for h in ("designation", "designation+unit", "evidence")}},
           "instruction_to_ops": {str(k): v for k, v in i2o.items()},
           "op_to_instructions": {str(n): m for n, m in o2i.items()},
           "ops": [{"op": n, "instrument": op["instrument"], "carrier": op.get("carrier"), "operation": op["operation"],
                    "mt_unit": op.get("mt_unit")} for n, op in enumerate(ops)],
           "instructions": [{"id": i["id"], "instrument": i["instrument"], "provision": i["provision"],
                             "item": i["item"], "designation": i["designation"], "span": i["span"]} for i in ins],
           "one_to_many": {str(k): v for k, v in one_to_many.items()},
           "many_to_one": {str(n): m for n, m in many_to_one.items()},
           "instructions_without_ops": no_op, "ops_without_instruction": unmapped,
           "second_order_reaching": [{"instrument": s.get("instrument"), "carrier": s.get("carrier"),
                                      "why": "second-order (a determination of a commencement day by a "
                                             "resolution); not an amending instruction of an act or decision, "
                                             "outside the census by design"} for s in second]}
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out["counts"]))


if __name__ == "__main__":
    main()
