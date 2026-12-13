#!/usr/bin/env python3
"""Build the abbreviation table (design § 6) from harvested candidates and hand entries.

Usage: build_abbrev_table.py --candidates FILE --hand FILE --out FILE

Review rules, applied mechanically so the table is reproducible:

- A harvested candidate becomes a `sourced` entry: an act or decree defines
  the abbreviation for that instrument in Magyar Közlöny text, at the
  recorded issue and line.
- Document-local short titles are excluded: generic words and numbered or
  modifier forms (`R`, `R.`, `R2.`, `Tv.`, `Vhr.`, `Korm.r.`, `Rend.`, `Vr.`,
  `Kr.`, `Törvény`, `Rendelet`, amending acts `Módtv.`, `Szktmód.`,
  `Korm. rendelet`, `272/2023. Korm. rendelet`), and phrases starting in
  lower case (`számviteli törvény`). The excluded names are listed in the
  output, so the review can be checked.
- An abbreviation defined for several instruments keeps every entry; the
  resolver reports such a citation as ambiguous unless the document defines
  it.
- Hand entries come from the hand file. Without a primary source they are
  `unverified`, and the resolver must never report a citation resolved
  through them.
- Year-bound abbreviations (`Kvtv.`, the budget act of the document's year)
  take validity dates from the hand file.
- Successive acts sharing an abbreviation (`Art.`: 2003, then 2017) get
  validity inferred from when each definition is attested (infer_succession);
  such dates are marked "inferred". Sourced hand dates take precedence.
Python standard library only.
"""

import argparse
import json
import re
from pathlib import Path

LOCAL = re.compile(
    r"^(?:[A-ZÁÉÍÓÖŐÚÜŰ]\d*\.?|Tv\.|Vhr\.|Korm\. ?r\.|Rend\.|Vr\.|Kr\.|Törvény|Rendelet|.*[Mm]ód\S*(?: \S+)*|.*\brendelet|.*\d.*|Megállapodás\S*(?: \S+)*)$")


def is_local(abbr):
    return bool(LOCAL.match(abbr)) or abbr[:1].islower()


BUDGET = {"Kvtv."}   # the central budget act of the document's year


def seen_years(e):
    return e.get("attested", [])


def inst_year(e):
    return int(e["instrument"].split("/")[1])


def infer_succession(entries):
    """Infer validity for successive acts sharing an abbreviation (marked dates: inferred).

    An entry cannot apply before its instrument's year. For two instruments
    with the same abbreviation, when every attestation of the older one comes
    before the first attestation of the newer one, the older ends on 31
    December of the year before the newer is first attested (never before its
    own last attestation). Interleaved attestations stay a collision. Dates
    from the hand file are kept as they are.
    """
    for e in entries.values():
        if e["abbr"] in BUDGET and "dates_source" not in e:   # a budget act covers the next year
            y = inst_year(e) + 1
            e["valid_from"], e["valid_to"], e["dates"] = f"{y}-01-01", f"{y}-12-31", "budget year"
    groups = {}
    for e in entries.values():
        if e["abbr"] in BUDGET:
            continue
        if e["status"] == "sourced" and e["instrument"].startswith(("TV/", "R/", "H/")):
            groups.setdefault(e["abbr"], []).append(e)
    for es in groups.values():
        for e in es:
            if e["valid_from"] is None and "dates_source" not in e:
                e["valid_from"] = f"{inst_year(e)}-01-01"
                e["dates"] = "inferred"
        es.sort(key=inst_year)
        for older, newer in zip(es, es[1:]):
            a, b = seen_years(older), seen_years(newer)
            if not a or not b or inst_year(older) == inst_year(newer) or a[-1] >= b[0]:
                continue
            if older["valid_to"] is None and "dates_source" not in older:
                older["valid_to"] = f"{max(a[-1], b[0] - 1)}-12-31"
                older["dates"] = "inferred"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--hand", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cand = json.loads(Path(a.candidates).read_text(encoding="utf-8"))["candidates"]
    hand = json.loads(Path(a.hand).read_text(encoding="utf-8"))
    entries, excluded = {}, []
    for c in cand:
        if is_local(c["abbr"]):
            excluded.append(f"{c['abbr']} -> {c['instrument']}")
            continue
        entries[(c["abbr"], c["instrument"])] = {
            "abbr": c["abbr"], "instrument": c["instrument"], "valid_from": None, "valid_to": None,
            "status": "sourced", "sources": c["sources"][:3], "seen": c["count"],
            "attested": sorted({int(x.split(":")[1].split("/")[0]) for x in c["sources"]})}
    for h in hand["entries"]:
        key = (h["abbr"], h["instrument"])
        e = entries.get(key)
        if e:   # a hand entry may only add validity dates and a note to a sourced one
            e.update({k: h[k] for k in ("valid_from", "valid_to", "dates_source", "note") if k in h})
            continue
        entries[key] = {"abbr": h["abbr"], "instrument": h["instrument"],
                        "valid_from": h.get("valid_from"), "valid_to": h.get("valid_to"),
                        "status": "sourced" if h.get("sources") else "unverified",
                        "sources": h.get("sources", []), "seen": 0, "note": h.get("note", ""),
                        **({"dates_source": h["dates_source"]} if "dates_source" in h else {})}
    infer_succession(entries)
    rows = sorted(entries.values(), key=lambda e: (e["abbr"].casefold(), e["instrument"]))
    def overlaps(x, y):
        lo = max(x["valid_from"] or "0000", y["valid_from"] or "0000")
        hi = min(x["valid_to"] or "9999", y["valid_to"] or "9999")
        return lo <= hi

    names = {}
    for i, e in enumerate(rows):
        for f in rows[i + 1:]:
            if e["abbr"] == f["abbr"] and overlaps(e, f):
                group = names.setdefault(e["abbr"], [])
                for inst in (e["instrument"], f["instrument"]):
                    if inst not in group:
                        group.append(inst)
    out = {
        "format": "citation-kane-abbreviations/1",
        "rules": "tools/build_abbrev_table.py",
        "entries": rows,
        "collisions": names,   # same abbreviation, overlapping validity
        "excluded_as_document_local": sorted(set(excluded)),
    }
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    sourced = sum(e["status"] == "sourced" for e in rows)
    print(f"{len(rows)} entries ({sourced} sourced, {len(rows) - sourced} unverified), "
          f"{len(out['collisions'])} collisions, {len(out['excluded_as_document_local'])} excluded")


if __name__ == "__main__":
    main()
