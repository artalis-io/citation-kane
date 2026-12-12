#!/usr/bin/env python3
"""Build the abbreviation table (design § 6) from harvested candidates and hand entries.

Usage: build_abbrev_table.py --candidates FILE --hand FILE --out FILE

Review rules, applied mechanically so the table is reproducible:

- A harvested candidate becomes a `sourced` entry: an act or decree defines
  the abbreviation for that instrument in Magyar Közlöny text, at the
  recorded issue and line.
- Document-local short titles are excluded: generic words and numbered or
  modifier forms (`R.`, `R2.`, `Vhr.`, `Törvény`, `Rendelet`, `Módtv.`,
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
Python standard library only.
"""

import argparse
import json
import re
from pathlib import Path

LOCAL = re.compile(
    r"^(?:R\d*\.|Vhr\.|Törvény|Rendelet|Mód\S*(?: \S+)*|.*\brendelet|.*\d.*|Megállapodás\S*(?: \S+)*)$")


def is_local(abbr):
    return bool(LOCAL.match(abbr)) or abbr[:1].islower()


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
            "status": "sourced", "sources": c["sources"][:3], "seen": c["count"]}
    for h in hand["entries"]:
        key = (h["abbr"], h["instrument"])
        e = entries.get(key)
        if e:   # a hand entry may only add validity dates and a note to a sourced one
            e.update({k: h[k] for k in ("valid_from", "valid_to", "note") if k in h})
            continue
        entries[key] = {"abbr": h["abbr"], "instrument": h["instrument"],
                        "valid_from": h.get("valid_from"), "valid_to": h.get("valid_to"),
                        "status": "sourced" if h.get("sources") else "unverified",
                        "sources": h.get("sources", []), "seen": 0, "note": h.get("note", "")}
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
        "format": "cite-swayze-abbreviations/1",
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
