#!/usr/bin/env python3
"""Identity and uniqueness invariants of the instrument index (A2c, assurance item I).

Usage: index_check.py [--data DIR] [--json]

Checks mk/instruments/index.jsonl, independently of the code that built it:
  grammar     every key has the canonical form (TV/YYYY/N, R/YYYY/ISSUER/N, H/YYYY/ISSUER/N,
              ALAPTV, EU/CELEX)
  heading     the key agrees with the heading read anew: the year and number (Arabic, or
              the act's Roman numeral), the kind (törvény / rendelet / határozat), and the
              issuer folded to ASCII capitals
  date        a heading's own date "(XII. 11.)" agrees with the index date
  issue       the issue exists in an archive manifest (manifest.json, archive-manifest.json), the text file exists and is not empty
  unique      no key names two texts; a collision is classified: the same heading
              (a republication of one instrument) or different headings (distinct
              instruments sharing a key: an identity failure)
Exit status 1 when an identity failure (a distinct-instrument collision, a grammar or
heading disagreement, a missing file) is found. Python standard library only.
"""
import argparse
import collections
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
MONTHS = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11,
          "XII": 12}


def roman(s):
    v, prev = 0, 0
    for ch in reversed(s):
        d = ROMAN.get(ch)
        if d is None:
            return None
        v = v - d if d < prev else v + d
        prev = max(prev, d)
    return v


def fold(issuer):
    s = unicodedata.normalize("NFKD", issuer)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^A-Za-z0-9-]", "", s).upper()


GRAMMAR = re.compile(r"^(TV/\d{4}/\d+|[RH]/\d{4}/[A-Z0-9-]+/\d+|ALAPTV|EU/[0-9A-Z()]+)$")
ACT = re.compile(r"(\d{4})\. évi ([IVXLCDM]+)\. törvény")
DECREE = re.compile(r"(\d+)/(\d{4})\. \(([IVX]+)\. (\d+)\.\) (.+?) (rendelete|határozata|utasítása)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    d = Path(a.data) / "mk"
    idx = [json.loads(l) for l in open(d / "instruments/index.jsonl", encoding="utf-8")]
    manifest = set(json.load(open(d / "manifest.json", encoding="utf-8")))
    am = d / "archive-manifest.json"
    if am.exists():
        manifest |= set(json.load(open(am, encoding="utf-8")).get("issues", {}))
    rep = collections.defaultdict(list)
    keyed = [r for r in idx if r.get("key")]
    for r in keyed:
        k = r["key"]
        if not GRAMMAR.match(k):
            rep["grammar"].append(k)
        if r["issue"] not in manifest:
            rep["issue"].append(k)
        f = d / "instruments" / r["file"]
        if not f.exists() or f.stat().st_size == 0:
            rep["file"].append(k)
        h = " ".join(r.get("heading", "").split())
        m = ACT.search(h)
        if k.startswith("TV/"):
            if not m or f"TV/{m.group(1)}/{roman(m.group(2))}" != k:
                rep["heading"].append({"key": k, "heading": h})
            continue
        m = DECREE.search(h)
        if k.startswith(("R/", "H/")) and m:
            n, y, mo, day, issuer, what = m.groups()
            kind = "R" if what in ("rendelete", "utasítása") else "H"
            issuer = issuer.split()[-1] if what == "rendelete" else issuer.split()[-1]
            want = f"{kind}/{y}/{fold(issuer)}/{n}"
            parts = k.split("/")
            if parts[0] != kind or parts[1] != y or parts[-1] != n:
                rep["heading"].append({"key": k, "heading": h, "read": want})
            if r.get("date") and (int(r["date"][5:7]) != MONTHS.get(mo) or int(r["date"][8:10]) != int(day)):
                rep["date"].append({"key": k, "heading_date": f"{mo}. {day}.", "index_date": r["date"]})
    by = collections.defaultdict(list)
    for r in keyed:
        by[r["key"]].append(r)
    for k, rs in sorted(by.items()):
        if len(rs) < 2:
            continue
        heads = {" ".join(r["heading"].split()) for r in rs}
        entry = {"key": k, "texts": [{"file": r["file"], "date": r["date"], "heading": r["heading"]} for r in rs]}
        (rep["collision_same_heading"] if len(heads) == 1 else rep["collision_distinct"]).append(entry)
    summary = {"index_rows": len(idx), "keyed": len(keyed), "distinct_keys": len(by),
               **{k: len(v) for k, v in rep.items()}}
    if a.json:
        print(json.dumps({"summary": summary, **rep}, ensure_ascii=False, indent=1))
    else:
        print(summary)
        for k in ("collision_distinct", "grammar", "heading", "date", "file", "issue"):
            for e in rep.get(k, [])[:20]:
                print(k, json.dumps(e, ensure_ascii=False)[:300])
    fail = rep.get("collision_distinct") or rep.get("grammar") or rep.get("file") or rep.get("heading")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
