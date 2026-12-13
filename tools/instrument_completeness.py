#!/usr/bin/env python3
"""Instrument completeness: are all acts and Government decrees there? (Q1)

Usage: instrument_completeness.py [--data DIR] [--years 2012-2026] [--out FILE]

Acts ("2013. évi CCLII. törvény") and Government decrees ("551/2013.
(XII. 31.) Korm. rendelet") are numbered without gaps within a year, and
every one is promulgated in Magyar Közlöny. So, per year and kind:
- found: the numbers mk_instruments.py identified (index.jsonl);
- numbering gaps: numbers below the highest found but not found;
- cited beyond: numbers the archive's own texts cite above the highest
  found. Next year's texts cite late-December acts and decrees, so this is
  independent evidence that the year's last issues are present.

Citations are read with a plain regular expression, not cik-scan, so the
check does not depend on the code it qualifies. A number cited but absent
is an anomaly to adjudicate (a misprint, a citation of a draft, or a missing
or unsplit instrument), not a verdict. Writes FILE (default
DIR/mk/instrument-completeness.json). Python standard library only.
"""
import argparse
import collections
import json
import os
import re
from pathlib import Path

ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
ACT = re.compile(r"\b(\d{4})\. évi ([IVXLCDM]+)\. törvény")
KORM = re.compile(r"\b(\d{1,4})/(\d{4})\. \([IVX]+\. ?\d{1,2}\.\) Korm\. rendelet")


def roman(s):
    total = 0
    for a, b in zip(s, s[1:] + " "):
        v = ROMAN[a]
        total += -v if b != " " and ROMAN.get(b, 0) > v else v
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--years", default="2012-2026")
    ap.add_argument("--out")
    a = ap.parse_args()
    y0, y1 = map(int, a.years.split("-"))
    d = Path(a.data) / "mk" / "instruments"
    recs = [json.loads(l) for l in open(d / "index.jsonl", encoding="utf-8")]
    found = collections.defaultdict(set)
    for r in recs:
        k = r["key"] or ""
        m = re.match(r"TV/(\d{4})/(\d+)$", k)
        if m:
            found[("act", int(m.group(1)))].add(int(m.group(2)))
        m = re.match(r"R/(\d{4})/KORM/(\d+)$", k)
        if m:
            found[("korm", int(m.group(1)))].add(int(m.group(2)))
    cited = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in recs:
        text = (d / r["file"]).read_text(encoding="utf-8", errors="replace")
        for m in ACT.finditer(text):
            y = int(m.group(1))
            if y0 <= y <= y1:
                cited[("act", y)][roman(m.group(2))].append(r["key"])
        for m in KORM.finditer(text):
            y = int(m.group(2))
            if y0 <= y <= y1:
                cited[("korm", int(m.group(2)))][int(m.group(1))].append(r["key"])
    report = {}
    for kind in ("act", "korm"):
        for y in range(y0, y1 + 1):
            f = found.get((kind, y), set())
            top = max(f) if f else 0
            beyond = {n: sorted(set(ks))[:5] for n, ks in cited[(kind, y)].items() if n > top}
            gaps = sorted(set(range(1, top + 1)) - f)
            report[f"{kind} {y}"] = {"found": len(f), "highest": top, "gaps": gaps,
                                     "gaps_cited": [n for n in gaps if n in cited[(kind, y)]],
                                     "cited_beyond": beyond}
    out = Path(a.out) if a.out else Path(a.data) / "mk" / "instrument-completeness.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in report.items():
        flag = []
        if v["gaps"]:
            flag.append(f"{len(v['gaps'])} gaps ({len(v['gaps_cited'])} cited) {v['gaps'][:8]}")
        if v["cited_beyond"]:
            flag.append(f"cited beyond {v['highest']}: {sorted(v['cited_beyond'])[:8]}")
        print(f"  {k}: {v['found']} found, highest {v['highest']}" + ("; " + "; ".join(flag) if flag else ""))


if __name__ == "__main__":
    main()
