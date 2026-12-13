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
import re
import unicodedata
from pathlib import Path

# The running footer: "14616 M A G Y A R K Ö Z L Ö N Y • 2013. évi 56. szám" on
# even pages, the page number last on odd ones. Pages run on through the year.
MKF = r"M\s*A\s*G\s*Y\s*A\s*R\s+K\s*[ÖO]\s*Z\s*L\s*[ÖO]\s*N\s*Y\s*•\s*(\d{4})\.\s*évi\s*(\d+)\.\s*szám"
FOOTER = re.compile(r"(?m)^\s*(\d{1,6})\s+" + MKF + r"\s*$|^\s*" + MKF + r"\s+(\d{1,6})\s*$")


# An issue announcing annexes published as separate files, in three
# phrasings: "… az MK_17_191_28MNBr_1_15mell.pdf fájlnév alatt található. …
# jelen Magyar Közlöny 30667-től 31383-ig oldalait képezik", "… fájlnevek
# alatt található. … 67506-tól 67677-ig oldalait képezi", and (2012-2013)
# "… a Magyar Közlöny honlap Melléklet szekciójában … hivatkozás alatt
# található. … a jelen közlöny 1476–1765. oldalait képezi".
ANNOUNCED = re.compile(r"(\d{1,6})(?:-t[óő]l\s+|\s*[–-]\s*)(\d{1,6})(?:-ig|\.)\s+oldalait\s+képez")
ANNEX_FILE = re.compile(r"(MK_[\w.-]+?\.pdf)\s+fájlnév")


def same_file(a, b):
    """Announced and published annex names differ in Unicode normalisation,
    underscores and a "_1_" suffix: compare letters and digits only, NFC."""
    def key(x):
        x = unicodedata.normalize("NFC", x).lower().removesuffix(".pdf")
        return re.sub(r"[^0-9a-záéíóöőúüű]", "", x)
    ka, kb = key(a), key(b)
    return ka == kb or kb.startswith(ka) or ka.startswith(kb)


def announced_annexes(text):
    """Annexes the issue says it publishes as separate files: pages, and the
    file name where given."""
    out = []
    for m in ANNOUNCED.finditer(text):
        f = ANNEX_FILE.search(text, max(0, m.start() - 600), m.start())
        out.append({"file": f.group(1) if f else None, "pages": [int(m.group(1)), int(m.group(2))]})
    return out


NO_INSTRUMENTS = [  # (class, test on the table of contents), first match wins
    ("FAILURE: lists acts or decrees", re.compile(r"\d{4}\. évi [IVXLCDM]+\. törvény|\d+/\d{4}\. \([IVX]+\. \d+\.\) [\w.]+ rendelet")),
    ("FAILURE: a Fundamental Law amendment, not split (no address form yet)",
     re.compile(r"Alapt\S*rv\S*ny\S*nek\s+\S+\s+m\S*dos\S*t\S*sa")),
    ("consolidated Fundamental Law", re.compile(r"Alapt\S*rv\S*nye.{0,12}\(egys\S*ges szerkezetben\)")),
    ("election results notice", re.compile(r"NVB közlemény")),
    ("court decision", re.compile(r"végzés|ítélet|Kúria")),
    ("resolutions or declarations only", re.compile(r"határozat|nyilatkozat")),
]
CORRECTED = re.compile(r"technikai hiba folytán hibásan jelent meg|[Hh]elyesbítés")


def toc_of(text):
    """The cover page's table of contents (the first page only: the body
    cites acts too)."""
    i = text.find("Tartalomjegyzék")
    if i < 0:
        return ""
    j = text.find("\f", i)
    return " ".join(text[i:j if j > 0 else i + 3000].split())


def classify_empty(text):
    """Why an issue yielded no instruments, from its table of contents."""
    toc = toc_of(text)
    return next((c for c, rx in NO_INSTRUMENTS if rx.search(toc)), "unclassified")


def page_range(path, year, serial):
    """The first and last running page numbers of an issue's text, or None.
    Only footers naming this issue count (a correction quotes another
    issue's footer), and not a separately paginated supplement restarting at
    1 (numbers under a tenth of the median). Pages without a readable footer
    (treaty annexes, tables) do not matter: the extremes still bound the
    issue."""
    nums = sorted({int(m.group(1) or m.group(6))
                   for m in FOOTER.finditer(path.read_text(encoding="utf-8", errors="replace"))
                   if (m.group(2) or m.group(4)) == str(year) and int(m.group(3) or m.group(5)) == serial})
    if not nums:
        return None
    median = nums[len(nums) // 2]
    # stray numbers: a supplement's own pagination, or a lone number that
    # matched the footer pattern without a neighbouring page
    nums = [n for n in nums if n * 10 >= median and (len(nums) < 3 or {n - 2, n - 1, n + 1, n + 2} & set(nums))]
    if not nums:
        return None
    return (nums[0], nums[-1])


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
    apath = mk / "annex-manifest.json"
    annex_files = json.loads(apath.read_text(encoding="utf-8")) if apath.exists() else {}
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
        tpath = mk / "text-raw" / f"{key}.txt"
        ann = announced_annexes(tpath.read_text(encoding="utf-8", errors="replace")) if tpath.exists() else []
        have = set(annex_files.get(key, {}).get("files", {}))
        raw = tpath.read_text(encoding="utf-8", errors="replace") if tpath.exists() else ""
        e = {"acquired": True, "bytes": pdf.stat().st_size, "sha256": h,
             "fetch_sha_matches": (fetched[key].get("sha256") == h) if key in fetched and fetched[key].get("sha256") else None,
             "date": recs[0]["date"] if recs else None,
             "extracted": (mk / "text-raw" / f"{key}.txt").exists(),
             "pages": page_range(mk / "text-raw" / f"{key}.txt", int(key[:4]), int(key[5:])) if (mk / "text-raw" / f"{key}.txt").exists() else None,
             "instruments": len(recs),
             "garbled_pages": sum(r.get("garbled_pages", 0) for r in recs),
             "split": bool(recs),
             "no_instruments": classify_empty(raw) if raw and not recs else None,
             "corrects_earlier": bool(CORRECTED.search(toc_of(raw))),
             "annexes": [dict(x, acquired=any(same_file(x["file"], h) for h in have) if x["file"] else bool(have))
                         for x in ann]}
        if e["pages"] and ann:  # the separate annexes' pages belong to the issue
            e["pages"] = (min([e["pages"][0]] + [x["pages"][0] for x in ann]),
                          max([e["pages"][1]] + [x["pages"][1] for x in ann]))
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
        # independent evidence: the running page numbers continue from one
        # issue to the next (the first page is the cover, often unnumbered,
        # and blank pages are unnumbered, so a step of up to 4 is continuous)
        breaks = []
        prev = None
        for n in sorted(ns):
            pr = issues[f"{y}-{n:03d}"].get("pages")
            if pr and prev and not (0 < pr[0] - prev[1] <= 4):
                breaks.append({"after": prev[2], "at": n, "last_page": prev[1], "first_page": pr[0]})
            if pr:
                prev = (pr[0], pr[1], n)
        last = issues[f"{y}-{max(ns):03d}"]
        years[y] = {"acquired": len(ns), "last_serial": max(ns), "missing": missing,
                    "page_breaks": breaks,
                    "complete": not missing and not breaks,
                    "last_date": last.get("date"),
                    "final_issue_known": (y + 1) in by_year}
    unsplit = {k: e["no_instruments"] for k, e in sorted(issues.items())
               if e.get("acquired") and e["extracted"] and not e["split"]}
    corrections = sorted(k for k, e in issues.items() if e.get("corrects_earlier"))
    unextracted = sorted(k for k, e in issues.items() if e.get("acquired") and not e["extracted"])
    annex_missing = sorted(k for k, e in issues.items() if any(not x["acquired"] for x in e.get("annexes", [])))
    mismatched = sorted(k for k, e in issues.items() if e.get("fetch_sha_matches") is False)
    out = {"years": years, "issues": dict(sorted(issues.items())),
           "unsplit": unsplit, "unextracted": unextracted, "annexes_missing": annex_missing, "corrections": corrections, "sha_mismatch": mismatched}
    path = Path(a.out) if a.out else mk / "archive-manifest.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"mk_manifest: {sum(1 for e in issues.values() if e.get('acquired'))} issues acquired, "
          f"{sum(len(v['missing']) for v in years.values())} missing; written to {path}")
    for y, v in years.items():
        flag = "complete" if v["complete"] else (f"MISSING {v['missing'][:12]}{' …' if len(v['missing']) > 12 else ''}"
                                                if v["missing"] else f"PAGE BREAKS {v['page_breaks'][:3]}")
        print(f"  {y}: {v['acquired']:4d} issues, serials 1..{v['last_serial']}, {flag}"
              + ("" if v["final_issue_known"] else " (final issue not yet known)"))
    classes = collections.Counter(unsplit.values())
    if unsplit:
        print(f"  issues yielding no instruments: {dict(classes)}")
        for k, c in unsplit.items():
            if c.startswith("FAILURE") or c == "unclassified":
                print(f"    {k}: {c}")
    for name, ks in (("issues correcting an earlier publication", corrections),
                     ("not extracted", unextracted),
                     ("separately published annexes not acquired", annex_missing), ("SHA-256 differs from the fetch manifest", mismatched)):
        if ks:
            print(f"  {name}: {', '.join(ks[:15])}{' …' if len(ks) > 15 else ''}")


if __name__ == "__main__":
    main()
