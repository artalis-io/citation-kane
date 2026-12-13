#!/usr/bin/env python3
"""Harvest short-title definitions of laws from Magyar Közlöny text.

Usage: harvest_short_titles.py [--data DIR] [--out FILE]

Finds every "(a továbbiakban: X)" whose parenthesis directly follows an act
or decree citation (`2009. évi LXXVI. törvény`, `14/2025. (XI.15.)
önkormányzati rendeletét`), and writes candidate abbreviation entries:
abbreviation, instrument key, how often each pairing was seen, and where
(issue and line). Definitions naming bodies or other things are counted but
not proposed. The candidates feed the abbreviation table (design § 6); a
candidate becomes an entry only after review, with its source recorded.
Default DIR: ~/artalis.io/data/citation-kane. Python standard library only.
"""

import argparse
import collections
import json
import os
import re
from pathlib import Path

ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
WS = r"[\s ]+"
ACT = re.compile(rf"(\d{{4}})\.{WS}évi{WS}([IVXLCDM]+)\.{WS}törvény\w*{WS}?$")
DECREE = re.compile(rf"(\d+)/(\d{{4}})\.{WS}?\(([IVX]+)\.{WS}?(\d+)\.\){WS}"
                    rf"([A-ZÁÉÍÓÖŐÚÜŰ][\wÁÉÍÓÖŐÚÜŰáéíóöőúüű]*\.?){WS}rendelet\w*{WS}?$")
LOCAL = re.compile(rf"(\d+)/(\d{{4}})\.{WS}?\(([IVX]+)\.{WS}?(\d+)\.\){WS}önkormányzati{WS}rendelet\w*{WS}?$")
DEF = re.compile(r"\(a továbbiakban:\s*([^()]{1,60}?)\)")
ISSUERS = {"Korm.": "KORM"}


def roman(s):
    total = 0
    for a, b in zip(s, s[1:] + " "):
        v = ROMAN_VALUES[a]
        total += -v if b != " " and ROMAN_VALUES.get(b, 0) > v else v
    return total


def instrument_before(prefix):
    tail = prefix[-200:]
    m = ACT.search(tail)
    if m:
        return f"TV/{m.group(1)}/{roman(m.group(2))}"
    m = DECREE.search(tail)
    if m:
        issuer = ISSUERS.get(m.group(5), m.group(5).rstrip(".").upper())
        return f"R/{m.group(2)}/{issuer}/{int(m.group(1))}"
    if LOCAL.search(tail):
        return "LOCAL"   # needs the issuing municipality; not proposed
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--out")
    a = ap.parse_args()
    seen = collections.defaultdict(list)
    other = 0
    for txt in sorted((Path(a.data) / "mk" / "text").glob("*.txt")):
        text = txt.read_text(encoding="utf-8")
        flat = text.replace("\n", " ")   # same length, so offsets map to lines exactly
        for m in DEF.finditer(flat):
            abbr = re.sub(r"\s+", " ", m.group(1)).strip()
            key = instrument_before(flat[:m.start()])
            if key is None or key == "LOCAL":
                other += 1
                continue
            line = text.count("\n", 0, m.start()) + 1
            seen[(abbr, key)].append(f"mk:{txt.stem.replace('-', '/')}#L{line}")
    rows = [{"abbr": abbr, "instrument": key, "count": len(src), "sources": src}
            for (abbr, key), src in sorted(seen.items(), key=lambda kv: (-len(kv[1]), kv[0]))]
    out = json.dumps({"candidates": rows, "definitions_not_naming_an_instrument": other},
                     ensure_ascii=False, indent=1)
    if a.out:
        Path(a.out).write_text(out + "\n", encoding="utf-8")
    else:
        print(out)


if __name__ == "__main__":
    main()
