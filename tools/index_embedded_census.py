#!/usr/bin/env python3
"""Census of instruments embedded in another instrument's text file (A2c audit).

Usage: index_embedded_census.py --run RUN_DIR [--data DIR] [--out FILE]

The instrument index (mk/instruments/index.jsonl) gives each instrument one text file.
When the splitter misses a heading, the next instrument's text stays in the previous
instrument's file: its provisions are read as the previous instrument's, and the
previous instrument's records may take a commencement from the embedded instrument's
closing provisions.

This tool finds, in every indexed file, a line (or two or three joined lines) after the
start that is an instrument heading:
  * an act: "[A ]YYYY. évi <roman>. törvény";
  * a decree or resolution: "A|Az <issuer> N/YYYY. (<month>. <day>.) <abbr> rendelet[e] /
    határozat[a]" with no "szóló" in it (that is a citation, an annex amendment's title);
followed by a title line beginning "a"/"az", outside any quotation. It is a heuristic and
a lower bound: a heading after an unclosed quotation is not found.

For each file it reports the records of RUN_DIR (a qualified corpus run) before and after
the first embedded heading by qualification level and commencement date, and the
commencement clauses of the two parts, so that a date taken across the boundary shows.
Python standard library only.
"""
import argparse
import collections
import json
import os
import re
from pathlib import Path

LAW = re.compile(r"^(A )?(\d{4})\. évi ([IVXLCDM]+)\. törvény\s*\*?$")
DEC = re.compile(r"^(A|Az)\s(?!.*szóló)(?!Magyar Közlöny)[^„”\"]{0,200}?\b(\d+)/(\d{4})\.?\s*"
                 r"\([IVX]+\.\s*\d+\.?\s*\)\s*([^\s„”]{1,25}(\s[^\s„”]{1,12})?)\s*"
                 r"(rendelete?|határozata?)\s*\*?$")
TITLE = re.compile(r"^(a|az)\s")
COMMENCES = re.compile(rb"[^\n]*l\xc3\xa9p hat\xc3\xa1lyba[^\n]*")


def embedded(text):
    """(line, byte offset, heading) of each embedded heading in one file's text"""
    lines = text.split("\n")
    starts, off = [], 0
    for ln in lines:
        starts.append(off)
        off += len((ln + "\n").encode("utf-8"))
    depth, before = 0, []
    for ln in lines:
        before.append(depth)
        depth = max(depth + ln.count("„") - ln.count("”"), 0)
    out, i = [], 3
    while i < len(lines) - 1:
        for width in (1, 2, 3):
            nxt = i + width
            if nxt >= len(lines):
                continue
            cand = " ".join(lines[j].strip() for j in range(i, nxt))
            if (LAW.match(cand) or DEC.match(cand)) and TITLE.match(lines[nxt].strip()) and before[i] == 0:
                out.append((i + 1, starts[i], cand[:160]))
                i = nxt
                break
        i += 1
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--out")
    a = ap.parse_args()
    inst = Path(a.data) / "mk/instruments"
    idx = [json.loads(l) for l in open(inst / "index.jsonl", encoding="utf-8")]
    found = {}
    for r in idx:
        hs = embedded((inst / r["file"]).read_text(encoding="utf-8", errors="replace"))
        if hs:
            found[r["file"]] = {"key": r.get("key"), "date": r["date"], "headings": hs}
    levels = collections.defaultdict(collections.Counter)
    for line in open(Path(a.run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        f = x.get("file")
        if f not in found or "carrier_span" not in x or "qualification" not in x:
            continue
        cut = found[f]["headings"][0][1]
        side = "after" if x["carrier_span"][0] >= cut else "before"
        date = (x.get("commences") or {}).get("date") or "-"
        levels[f][f"{side} {x['qualification']['level']} {date}"] += 1
    report = []
    for f, v in sorted(found.items()):
        b = (inst / f).read_bytes()
        cut = v["headings"][0][1]
        report.append({
            "file": f, "key": v["key"], "date": v["date"],
            "embedded": [{"line": l, "byte": o, "heading": h} for l, o, h in v["headings"]],
            "records": dict(levels.get(f, {})),
            "commences_own": [m.group(0).decode("utf-8", "replace")[:160] for m in COMMENCES.finditer(b[:cut])],
            "commences_embedded": [m.group(0).decode("utf-8", "replace")[:160] for m in COMMENCES.finditer(b[cut:])],
        })
    summary = collections.Counter()
    for r in report:
        for k, n in r["records"].items():
            side, level = k.split()[:2]
            summary[f"{side} {level}"] += n
    print(json.dumps({"files": len(report), "headings": sum(len(r["embedded"]) for r in report), **summary}))
    if a.out:
        Path(a.out).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
