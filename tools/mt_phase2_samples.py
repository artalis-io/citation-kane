#!/usr/bin/env python3
"""Experimental A3, Phase 2: the sample frames and the blind samples U, T and F
(docs/a3/mt-phase2-preregistration.md §§4–5).

**Blindness.** This tool reads only the split base tree and ledger v2. It refuses any path
under a mode's output directory (`eval/a3/phase2/modes/`), and it is run before any mode is.

**Units** (pre-registration §4):
- every leaf of the promulgated act (a subpoint, a point, a paragraph without points, a section
  without paragraphs);
- every titled structural unit's title (subtitle, chapter, part), as `<address>#title`;
- every ledger v2 target not in the promulgated act, as one unit with its whole subtree.

**Strata of a unit-date.** The number of ledger v2 operations with an effective date on or before
the date that touch the unit, an ancestor or, for a ledger-inserted unit, a descendant. A title's
operations are those on its unit and the unit's ancestors.

**Frame of U.** The pre-registration's frame is "unit-dates where the unit exists in the reader's
reconstruction". The reader's reconstruction is not known before reading, so:
- the frame drawn from is universe × main dates, with ledger-inserted units only from their
  earliest effective date;
- each stratum is drawn as a full seeded permutation;
- the readers take it in order, and a unit-date that does not exist in their reconstruction is
  recorded as such and replaced by the next in the permutation, until the allocation is met.

**Dates of ledger operations** follow the mode C driver's rule (a leading ISO date, else the one in
parentheses, else an adjudicated second-order determination). An operation with no date is
counted in no stratum, and listed.

  tools/mt_phase2_samples.py --base BASE.json --ledger LEDGER.json --out DIR
"""
import argparse
import hashlib
import json
import os
import random
import re
import sys

MAIN = ["2012-01-06", "2012-07-01", "2013-08-01", "2014-01-01", "2014-03-15", "2019-01-01",
        "2020-01-01", "2022-06-01", "2023-01-01", "2024-07-01", "2025-01-01", "2026-12-31"]
SEED = "20261217/mt-phase2/"
U_ALLOC = {"S0": 60, "S1": 120, "S2": 120}
T_ALLOC = {"REENACT": 40, "INSERT": 20, "REPLACE_TEXT": 15, "other": 5}
DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def guard(p):
    if "/eval/a3/phase2/modes" in os.path.realpath(p):
        sys.exit(f"refused: {p} is a mode output; samples are drawn blind")
    return p


def address(u):
    """A ledger unit string as a base-tree address (and, for a section inserted with its
    subtitle, the subtitle's too)."""
    u = re.sub(r"\s+", " ", u).strip()
    m = re.match(r"(§ \d+(?:/[A-Z])?) \(with preceding alcím (\d+(?:/[A-Z])?)\)$", u)
    if m:
        return [m.group(1), "alcím:" + m.group(2)]
    m = re.match(r"(\d+(?:/[A-Z])?)\. alcím\b", u)
    if m:
        return ["alcím:" + m.group(1)]
    m = re.match(r"([IVXLC]+)\. Fejezet$", u, re.I)
    if m:
        return ["fejezet:" + m.group(1)]
    return [u]


def parent(a):
    """The address one level up, or None at a section or structural unit."""
    m = re.match(r"(.*\S)\s+(?:\(\d+[a-z]?\)|[a-z]{1,2}\))$", a)
    return m.group(1) if m and a.startswith("§") else None


def chain(a):
    out = [a]
    while (p := parent(out[-1])) is not None:
        out.append(p)
    return out


def effective(o, det):
    com = o.get("commences") or ""
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", com) or re.search(r"\((\d{4}-\d{2}-\d{2})\)", com)
    if m:
        return m.group(1)
    for u in address(o["mt_unit"]):
        if (o["instrument"], u) in det:
            return det[(o["instrument"], u)]
    return det.get((o["instrument"], "§sec" + str(o.get("section"))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for p in (a.base, a.ledger, a.out):
        guard(p)
    T = json.load(open(a.base))
    L = json.load(open(a.ledger))
    units = T["units"]
    addrs = {u["address"] for u in units}
    has_child = {parent(u["address"]) for u in units if u["address"].startswith("§")}

    det = {}
    for s in L.get("second_order_reaching", []):
        d = DATE.search(s.get("commences") or "")
        if not (d and s.get("amended_act")):
            continue
        for u in s.get("mt_units") or []:
            m = re.match(r"(\d+(?:/[A-Z])?)\. alcím", u)
            if m:
                det[(s["amended_act"], "alcím:" + m.group(1))] = d.group(1)
        sec = re.search(r"(\d+)", s.get("amended") or "")
        if sec:
            det[(s["amended_act"], "§sec" + sec.group(1))] = d.group(1)

    ops, undated = [], []
    for n, o in enumerate(L["first_order"]):
        if o["operation"] == "OTHER" or o["instrument"] == "H/2023/AB/8":
            continue
        eff = effective(o, det)
        rec = {"ledger": f"ledger:{n:03d}", "op": o["operation"], "targets": address(o["mt_unit"]),
               "effective": eff}
        (ops if eff else undated).append(rec)

    universe = []
    for u in units:
        ad = u["address"]
        if u["kind"] in ("section", "paragraph", "point", "subpoint") and ad not in has_child:
            universe.append({"unit": ad, "kind": u["kind"], "origin": "base", "from": None,
                             "chars": len(u["text"])})
        if u.get("title"):
            universe.append({"unit": ad + "#title", "kind": u["kind"] + "_title", "origin": "base",
                             "from": None, "chars": len(u["title"])})
    inserted = {}
    for o in ops:
        for t in o["targets"]:
            if t not in addrs:
                inserted[t] = min(inserted.get(t, o["effective"]), o["effective"])
    for t, d in sorted(inserted.items()):
        universe.append({"unit": t, "kind": "ledger_inserted", "origin": "ledger", "from": d,
                         "chars": None})

    def touching(unit, d):
        base = unit.split("#")[0]
        anc = set(chain(base))
        k = 0
        for o in ops:
            if o["effective"] > d:
                continue
            for t in o["targets"]:
                if t in anc or (unit in inserted and t.startswith(base + " ")):
                    k += 1
                    break
        return k

    frame = {"S0": [], "S1": [], "S2": []}
    for u in universe:
        for d in MAIN:
            if u["from"] and d < u["from"]:
                continue
            k = touching(u["unit"], d)
            frame["S0" if k == 0 else "S1" if k == 1 else "S2"].append({"unit": u["unit"], "date": d, "ops": k})

    os.makedirs(a.out, exist_ok=True)
    U = {}
    for s, items in frame.items():
        order = list(items)
        rng = random.Random(SEED + "U/" + s)
        rng.shuffle(order)
        U[s] = {"allocation": U_ALLOC[s], "frame_size": len(items), "order": order}

    pay = [(n, o) for n, o in enumerate(L["first_order"]) if o.get("new_text_head")]
    Tsamp = {}
    for k, need in T_ALLOC.items():
        grp = [{"ledger": f"ledger:{n:03d}", "op": o["operation"], "unit": o["mt_unit"],
                "instrument": o["instrument"]}
               for n, o in pay if (o["operation"] == k if k != "other" else
                                   o["operation"] not in ("REENACT", "INSERT", "REPLACE_TEXT"))]
        rng = random.Random(SEED + "T/" + k)
        Tsamp[k] = {"allocation": need, "frame_size": len(grp), "sample": rng.sample(grp, min(need, len(grp)))}

    base_units = sorted((u for u in universe if u["origin"] == "base"), key=lambda u: (u["chars"], u["unit"]))
    n = len(base_units)
    terc = {"short": base_units[: n // 3], "medium": base_units[n // 3: 2 * n // 3], "long": base_units[2 * n // 3:]}
    F = {}
    for k, grp in terc.items():
        rng = random.Random(SEED + "F/" + k)
        F[k] = {"allocation": 20, "frame_size": len(grp), "chars": [grp[0]["chars"], grp[-1]["chars"]],
                "sample": [g["unit"] for g in rng.sample(grp, 20)]}

    out = {"version": "cik-a3-mt-phase2-samples/1",
           "inputs": {"base": {"path": os.path.realpath(a.base), "sha256": sha(a.base)},
                      "ledger": {"path": os.path.realpath(a.ledger), "sha256": sha(a.ledger)}},
           "main_dates": MAIN, "universe": universe, "undated_ops": undated,
           "U": U, "T": Tsamp, "F": F}
    p = os.path.join(a.out, "samples.json")
    json.dump(out, open(p, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"universe": len(universe), "inserted": len(inserted), "undated": len(undated),
                      "U_frame": {s: v["frame_size"] for s, v in U.items()},
                      "T_frame": {k: v["frame_size"] for k, v in Tsamp.items()},
                      "F_chars": {k: v["chars"] for k, v in F.items()}, "sha256": sha(p)}))


if __name__ == "__main__":
    main()
