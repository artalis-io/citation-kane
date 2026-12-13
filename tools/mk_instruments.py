#!/usr/bin/env python3
"""Split Magyar Közlöny issues into their instruments, cleaned (v2, A0).

Usage: mk_instruments.py [--data DIR] [--scanner build/cik-scan] [ISSUE ...]

Reads DIR/mk/text-raw/<year>-<serial>.txt (mk_text.py --raw) and writes, for each
issue, every act, decree and resolution it promulgates as one text file:
DIR/mk/instruments/<year>-<serial>/<nn>.txt, with one line per instrument in
DIR/mk/instruments/index.jsonl:

  {"key": "TV/2012/1", "kind": "act", "issue": "2012-002",
   "date": "2012-01-06", "heading": "2012. évi I. törvény",
   "title": "a munka törvénykönyvéről", "file": "2012-002/01.txt"}

The date is the issue's: the instrument's promulgation date. The key comes
from cik-scan on the heading, so it is the same address key the scanner
gives citations. Cleaning:
- the fonts' substitutes are folded: õ/û (all years), and in 2011 Ę, ŋ for ő
  and Ħ, ť for ű;
- page furniture goes: the running header line ("286 M A G Y A R K Ö Z L Ö N Y
  • 2012. évi 2. szám", with its page number) and bare page numbers at a
  page's edges (pages are the form feeds pdftotext writes), and footnotes
  ("* A törvényt az Országgyűlés …") at a page's foot;
- a page whose text is more than 5% control characters (a font without a
  usable encoding) becomes the line "[[garbled page]]", counted per
  instrument as garbled_pages; an issue with mostly such pages is skipped
  and listed.

Line breaks are kept: the segmenter reads unit labels at line starts.
Without ISSUE arguments, every issue in DIR/mk/text. Python standard library
only.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

FOLD = str.maketrans({"õ": "ő", "Õ": "Ő", "û": "ű", "Û": "Ű", " ": " "})
FOLD_2011 = str.maketrans({"Ę": "ő", "ŋ": "ő", "Ħ": "ű", "ť": "ű"})
MONTHS = ["január", "február", "március", "április", "május", "június", "július", "augusztus",
          "szeptember", "október", "november", "december"]
ISSUE_DATE = re.compile(r"^(\d{4})\. (" + "|".join(MONTHS) + r") (\d{1,2})\., \w+$")
HEADER = re.compile(r"K\s*Ö\s*Z\s*L\s*Ö\s*N\s*Y\s*•")
PAGE_NO = re.compile(r"^\d{1,6}$")
ACT = re.compile(r"^(\d{4})\. évi ([IVXLCDM]+)\. törvény$")
# "A Kormány 717/2026. (XII. 9.) Korm. rendelete", "Az igazságügyi és
# rendészeti miniszter 61/2009. (XII. 14.) IRM rendelete", "Az
# Alkotmánybíróság 3/2026. (I. 5.) AB határozata"
LABEL = re.compile(r"^[a-z]{1,2}\) ")
WRAPPED = re.compile(r"(?:szóló|\ba|\baz|,)$")
TITLE_END = re.compile(r"r[óő]l\**$")  # footnote markers: "*", "**", …
DECREE = re.compile(r"^Az? .{2,160}? (\d+/\d{4}\. \([IVX]+\. \d{1,2}\.\) .{1,40}?) (rendelete|határozata)$")


GARBLED = "[[garbled page]]"


def ctrl_share(text):
    return sum(1 for ch in text if ord(ch) < 32 and ch not in "\n\f\t") / max(len(text), 1)


def clean_pages(text, year):
    text = text.translate(FOLD)
    if year == "2011":
        text = text.translate(FOLD_2011)
    out = []
    for page in text.split("\f"):
        if ctrl_share(page) > 0.05:  # a font without a usable encoding
            out.append(GARBLED)
            continue
        lines = page.split("\n")
        idx = [i for i, l in enumerate(lines) if l.strip()]
        drop = set()
        edge = idx[:3] + idx[-3:]
        for i in edge:
            s = lines[i].strip()
            if HEADER.search(s) or PAGE_NO.match(s):
                drop.add(i)
        # footnotes: a block at the foot of the page starting with "*"
        tail = [i for i in idx if i not in drop]
        for k in range(len(tail) - 1, -1, -1):
            if lines[tail[k]].lstrip().startswith("*"):
                drop.update(i for i in tail[k:])
                break
            if len(tail) - k > 4:
                break
        out.extend(l for i, l in enumerate(lines) if i not in drop)
    return "\n".join(out)


def garbled(text):
    """Most pages unreadable: the issue is skipped."""
    pages = text.split("\f")
    return sum(1 for p in pages if ctrl_share(p) > 0.05) > len(pages) / 2


def keys_for(scanner, headings):
    """Address keys for the headings, through cik-scan --frames."""
    frames = []
    for h in headings:
        b = h.encode("utf-8")
        frames.append(f"{len(b)} - -\n".encode() + b)
    r = subprocess.run([scanner, "--frames"], input=b"".join(frames), capture_output=True, check=True)
    keys = []
    for line in r.stdout.decode("utf-8").splitlines():
        cits = json.loads(line)["citations"]
        t = cits[0].get("targets") if cits and cits[0]["status"] == "resolved" else None
        keys.append(t[0]["addr"] if t else None)
    return keys


def split_issue(path, scanner):
    issue = path.stem
    year = issue[:4]
    raw = path.read_text(encoding="utf-8", errors="replace")
    if garbled(raw):
        return issue, None, []
    text = clean_pages(raw, year)
    lines = text.split("\n")
    date = None
    for l in lines[:40]:
        m = ISSUE_DATE.match(l.strip())
        if m:
            date = f"{m.group(1)}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(3)):02d}"
            break
    starts = []  # (line index, kind, heading, title)
    for i, l in enumerate(lines):
        s = l.strip()
        m = ACT.match(s)
        if m:
            following = [x.strip() for x in lines[i + 1:i + 9] if x.strip()]
            nxt = following[0] if following else ""
            # the body heading stands alone on its line (pdftotext -raw puts a
            # table-of-contents entry's title on the same line), its title ends
            # "-ról/-ről" within a few lines, and it does not continue a
            # sentence ("… szóló\n2011. évi … törvény") or start a list item
            prev = next((x.strip() for x in reversed(lines[max(0, i - 3):i]) if x.strip()), "")
            if (not LABEL.match(nxt) and not WRAPPED.search(prev)
                    and any(TITLE_END.search(x) for x in following[:6])):
                starts.append((i, "act", s, nxt.rstrip("*")))
            continue
        m = DECREE.match(s)
        if m:
            nxt = next((x.strip() for x in lines[i + 1:i + 4] if x.strip()), "")
            kind = "decree" if m.group(2) == "rendelete" else "resolution"
            starts.append((i, kind, s, nxt.rstrip("*")))
    if not starts:
        return issue, date, []
    keys = keys_for(scanner, [h for _, _, h, _ in starts])
    out = []
    for n, ((i, kind, heading, title), key) in enumerate(zip(starts, keys)):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        body = "\n".join(lines[i:end]).strip("\n") + "\n"
        out.append({"key": key, "kind": kind, "issue": issue, "date": date, "heading": heading,
                    "title": title, "file": f"{issue}/{n + 1:02d}.txt",
                    "garbled_pages": body.count(GARBLED), "body": body})
    return issue, date, out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--scanner", default=str(Path(__file__).resolve().parents[1] / "build" / "cik-scan"))
    ap.add_argument("issues", nargs="*")
    a = ap.parse_args()
    text_dir = Path(a.data) / "mk" / "text-raw"
    out_dir = Path(a.data) / "mk" / "instruments"
    paths = [text_dir / f"{i}.txt" for i in a.issues] if a.issues else sorted(text_dir.glob("*.txt"))
    index = out_dir / "index.jsonl"
    old = {}
    if index.exists():
        for l in index.read_text(encoding="utf-8").splitlines():
            r = json.loads(l)
            old.setdefault(r["issue"], []).append(r)
    skipped, total = [], 0
    for p in paths:
        issue, date, recs = split_issue(p, a.scanner)
        if date is None and not recs:
            skipped.append(issue)
            continue
        (out_dir / issue).mkdir(parents=True, exist_ok=True)
        for r in recs:
            (out_dir / r["file"]).write_text(r.pop("body"), encoding="utf-8")
        old[issue] = recs
        total += len(recs)
    out_dir.mkdir(parents=True, exist_ok=True)
    with index.open("w", encoding="utf-8") as f:
        for issue in sorted(old):
            for r in old[issue]:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"mk_instruments: {total} instruments from {len(paths) - len(skipped)} issues"
          + (f"; skipped (garbled or no date): {', '.join(skipped)}" if skipped else ""))
    missing = sum(1 for rs in old.values() for r in rs if not r["key"])
    if missing:
        print(f"mk_instruments: {missing} headings without a key", file=sys.stderr)


if __name__ == "__main__":
    main()
