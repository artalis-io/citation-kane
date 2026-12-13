#!/usr/bin/env python3
"""The Magyar Közlöny archive manifest: what is expected, acquired and usable (Q1).

Usage: mk_manifest.py [--data DIR] [--out FILE]

Writes DIR/mk/archive-manifest.json (or FILE) and prints a summary. Per
issue (<year>-<serial>):
- acquired: the PDF is in DIR/mk/pdf, with its size and SHA-256 (computed,
  and compared with mk_fetch.py's manifest.json where it has one);
- date: the publication date (mk_instruments.py's index);
- extracted: DIR/mk/text-raw holds its text;
- split: whether mk_instruments.py used it, how many instruments it gave,
  and their garbled pages; skipped issues are listed;
- missing: an issue number absent within a year whose serials run 1..N.
  Serials run without gaps within a year, so a gap is a missing issue. The
  last issue of a year is known only once the next year's first issue
  exists, so the final year's completeness is reported up to its last
  acquired issue.

A year with a missing issue is not complete: no replay over it is
qualified (design § 6). Python standard library only.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--out")
    a = ap.parse_args()
    mk = Path(a.data) / "mk"
    fetched = {}
    if (mk / "manifest.json").exists():
        m = json.load(open(mk / "manifest.json", encoding="utf-8"))
        if isinstance(m, dict):  # keyed by issue, as mk_fetch.py writes it
            fetched = {k: v for k, v in m.items() if isinstance(v, dict)}
    idx = collections.defaultdict(list)
    ipath = mk / "instruments" / "index.jsonl"
    if ipath.exists():
        for r in map(json.loads, open(ipath, encoding="utf-8")):
            idx[r["issue"]].append(r)
    issues = {}
    for pdf in sorted((mk / "pdf").glob("*.pdf")):
        key = pdf.stem
        h = hashlib.sha256(pdf.read_bytes()).hexdigest()
        recs = idx.get(key, [])
        e = {"acquired": True, "bytes": pdf.stat().st_size, "sha256": h,
             "fetch_sha_matches": (fetched[key].get("sha256") == h) if key in fetched and fetched[key].get("sha256") else None,
             "date": recs[0]["date"] if recs else None,
             "extracted": (mk / "text-raw" / f"{key}.txt").exists(),
             "instruments": len(recs),
             "garbled_pages": sum(r.get("garbled_pages", 0) for r in recs),
             "split": bool(recs)}
        issues[key] = e
    by_year = collections.defaultdict(set)
    for k in issues:
        y, n = k.split("-")
        by_year[int(y)].add(int(n))
    years = {}
    for y, ns in sorted(by_year.items()):
        missing = sorted(set(range(1, max(ns) + 1)) - ns)
        for n in missing:
            issues[f"{y}-{n:03d}"] = {"acquired": False, "missing": True}
        years[y] = {"acquired": len(ns), "last_serial": max(ns), "missing": missing,
                    "complete": not missing, "final_issue_known": (y + 1) in by_year}
    unsplit = sorted(k for k, e in issues.items() if e.get("acquired") and e["extracted"] and not e["split"])
    unextracted = sorted(k for k, e in issues.items() if e.get("acquired") and not e["extracted"])
    mismatched = sorted(k for k, e in issues.items() if e.get("fetch_sha_matches") is False)
    out = {"years": years, "issues": dict(sorted(issues.items())),
           "unsplit": unsplit, "unextracted": unextracted, "sha_mismatch": mismatched}
    path = Path(a.out) if a.out else mk / "archive-manifest.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"mk_manifest: {sum(1 for e in issues.values() if e.get('acquired'))} issues acquired, "
          f"{sum(len(v['missing']) for v in years.values())} missing; written to {path}")
    for y, v in years.items():
        flag = "complete" if v["complete"] else f"MISSING {v['missing'][:12]}{' …' if len(v['missing']) > 12 else ''}"
        print(f"  {y}: {v['acquired']:4d} issues, serials 1..{v['last_serial']}, {flag}"
              + ("" if v["final_issue_known"] else " (final issue not yet known)"))
    for name, ks in (("no instruments split (consolidated texts, notices, court orders: check)", unsplit),
                     ("not extracted", unextracted), ("SHA-256 differs from the fetch manifest", mismatched)):
        if ks:
            print(f"  {name}: {', '.join(ks[:15])}{' …' if len(ks) > 15 else ''}")


if __name__ == "__main__":
    main()
