#!/usr/bin/env python3
"""Extract text from fetched Magyar Közlöny PDFs with pdftotext (Poppler).

Usage: mk_text.py [--data DIR] [--raw] [--respace] [--verify]

Writes DIR/mk/text/<key>.txt for every DIR/mk/pdf/<key>.pdf that has no text
yet, in reading order (no -layout). With --raw, writes DIR/mk/text-raw/ in
content-stream order (pdftotext -raw), which keeps a list item's label on
the line of its text; version 2's segmentation reads that (mk_instruments).
With --respace, repairs DIR/mk/text-raw in place: on some tightly
justified pages (mostly 2012-2013) the raw mode drops the spaces between
words ("munkabérösszegére,azegyébjuttatásokra"), which the printed gazette
has. Each raw line with a long space-free run is located on the same page
of the default-mode text (spaces ignored, a unique match only), and the
word boundaries that text has between the same characters are put back. Nothing else changes: no character is added except
a space, none removed, none reordered, and a line break in the default
text (a hyphenation point) never becomes a space. Every repair is logged
in DIR/mk/text-raw-respace.json.

Three text representations are kept apart (design § 6):
- source_text: DIR/mk/text-source, the untouched pdftotext -raw output,
  read-only;
- repaired_text: DIR/mk/text-raw, source_text plus the deterministic
  repairs above;
- match_text: not stored; the amendment applier's narrowly permitted
  normalisation (design § 5), computed when matching.
DIR/mk/text-repair/<issue>.json records, per repaired issue, both hashes
and every inserted space as a source offset, so offsets map both ways.
--verify checks that every repaired text equals its source plus exactly
those spaces.

pdftotext is a development tool only, never a runtime dependency of the
library.
Default DIR: ~/artalis.io/data/citation-kane.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


RUN = re.compile(r"[^\s]{20,}")
# a line worth aligning: a letter run of 12 or more, or two words joined at a case change
RUN_ANY = re.compile(r"[^\s]{12,}|[a-záéíóöőúüű][A-ZÁÉÍÓÖŐÚÜŰ]")


def respace_page(raw, default):
    """Put back the word spaces the default-mode page has inside each raw
    line. A raw line is located on the default page by its characters,
    spaces ignored, and only where it occurs once. Between two characters
    the default separates by a space, or by a line break not after a hyphen,
    the raw line gets one space. Nothing else changes. Returns (page, repairs)."""
    dchars = [(i, c) for i, c in enumerate(default) if not c.isspace()]
    dflat = "".join(c for _, c in dchars)
    repairs = 0
    out_lines = []
    for line in raw.split("\n"):
        flat = "".join(c for c in line if not c.isspace())
        if len(flat) < 12 or not RUN_ANY.search(line):
            out_lines.append(line)
            continue
        k = dflat.find(flat)
        if k < 0 or dflat.find(flat, k + 1) >= 0:
            out_lines.append(line)
            continue
        # which gaps between consecutive characters the default separates
        sep = set()
        for j in range(len(flat) - 1):
            a, b = dchars[k + j][0], dchars[k + j + 1][0]
            gap = default[a + 1:b]
            if " " in gap or ("\n" in gap and default[a] not in "-–"):
                sep.add(j)
        # rebuild the raw line: every character of it kept, whitespace
        # included; a space added only between two non-space characters the
        # default separates, and never
        # - before closing punctuation or after an opening bracket ("f )"
        #   would break a list label),
        # - between a lone letter and a lowercase continuation ("F orintosított",
        #   a kerned capital), though "A Világörökségi" is split
        out, j, prev_nonspace = [], -1, False
        for i, c in enumerate(line):
            if c.isspace():
                out.append(c)
                prev_nonspace = False
                continue
            if j >= 0 and j in sep and prev_nonspace:
                left = "".join(out).split()[-1] if "".join(out).split() else ""
                lone = len(left) == 1 and left.isalpha() and c.islower()
                if c not in ")]].,;:!?" and out[-1] not in "([" and not lone:
                    out.append(" ")
            out.append(c)
            prev_nonspace = True
            j += 1
        fixed = "".join(out)
        if fixed != line and fixed.replace(" ", "") == line.replace(" ", ""):
            repairs += 1
            out_lines.append(fixed)
        else:
            out_lines.append(line)
    return "\n".join(out_lines), repairs


def respace(root):
    """Repair DIR/mk/text-raw from DIR/mk/text-source (kept untouched; created
    from the current raw text the first time), writing a repair map per issue."""
    import hashlib
    log_path = root / "text-raw-respace.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {}
    (root / "text-source").mkdir(exist_ok=True)
    (root / "text-repair").mkdir(exist_ok=True)
    for txt in sorted((root / "text-raw").glob("*.txt")):
        src_path = root / "text-source" / txt.name
        if not src_path.exists():
            src_path.write_text(txt.read_text(encoding="utf-8"), encoding="utf-8")
        raw = src_path.read_text(encoding="utf-8")
        if not any(re.search(r"[a-záéíóöőúüű]", m.group(0)) for m in RUN.finditer(raw)):
            continue
        pdf = root / "pdf" / (txt.stem + ".pdf")
        default = subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), "-"], capture_output=True,
                                 check=True).stdout.decode("utf-8", "replace")
        rpages, dpages = raw.split("\f"), default.split("\f")
        if len(rpages) != len(dpages):
            log[txt.stem] = {"skipped": f"page counts differ ({len(rpages)} raw, {len(dpages)} default)"}
            continue
        total = 0
        new = []
        for rp, dp in zip(rpages, dpages):
            fixed, n = respace_page(rp, dp)
            new.append(fixed)
            total += n
        if total:
            repaired = "\f".join(new)
            txt.write_text(repaired, encoding="utf-8")
            ins, i, j = [], 0, 0
            while j < len(repaired):
                if i < len(raw) and raw[i] == repaired[j]:
                    i += 1
                else:
                    ins.append(i)
                j += 1
            (root / "text-repair" / (txt.stem + ".json")).write_text(json.dumps({
                "source_sha256": hashlib.sha256(raw.encode()).hexdigest(),
                "repaired_sha256": hashlib.sha256(repaired.encode()).hexdigest(),
                "tool": "mk_text.py --respace", "inserted_spaces_at": ins}))
            log[txt.stem] = {"repairs": total}
            print(f"{txt.stem}: {total} lines respaced")
    log_path.write_text(json.dumps(log, indent=1, sort_keys=True))


def verify(root):
    """repaired_text == source_text + the recorded spaces, for every issue."""
    import hashlib
    bad = 0
    n = 0
    for r in sorted((root / "text-raw").glob("*.txt")):
        src = (root / "text-source" / r.name).read_text(encoding="utf-8")
        rep_ = r.read_text(encoding="utf-8")
        m = root / "text-repair" / (r.stem + ".json")
        if not m.exists():
            if src != rep_:
                bad += 1
                print(f"{r.stem}: repaired text differs from source without a repair map")
            continue
        rec = json.loads(m.read_text())
        if hashlib.sha256(src.encode()).hexdigest() != rec["source_sha256"]:
            bad += 1
            print(f"{r.stem}: source text changed")
            continue
        out, last = [], 0
        for i in rec["inserted_spaces_at"]:
            out.append(src[last:i])
            out.append(" ")
            last = i
        out.append(src[last:])
        if "".join(out) != rep_:
            bad += 1
            print(f"{r.stem}: repaired text is not source plus the recorded spaces")
        n += 1
    print(f"mk_text --verify: {n} repair maps checked, {bad} failures")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--raw", action="store_true", help="content-stream order, into mk/text-raw")
    ap.add_argument("--respace", action="store_true", help="repair lost word spaces in mk/text-raw")
    ap.add_argument("--verify", action="store_true", help="check repaired text against source and repair maps")
    a = ap.parse_args()
    if not shutil.which("pdftotext"):
        sys.exit("pdftotext not found (install Poppler)")
    root = Path(a.data) / "mk"
    if a.respace:
        respace(root)
        return
    if a.verify:
        sys.exit(1 if verify(Path(a.data) / "mk") else 0)
    out = root / ("text-raw" if a.raw else "text")
    out.mkdir(parents=True, exist_ok=True)
    for pdf in sorted((root / "pdf").glob("*.pdf")):
        txt = out / (pdf.stem + ".txt")
        if txt.exists():
            continue
        mode = ["-raw"] if a.raw else []
        subprocess.run(["pdftotext", "-enc", "UTF-8", *mode, str(pdf), str(txt)], check=True)
        print(f"{pdf.stem}: {txt.stat().st_size} bytes of text")


if __name__ == "__main__":
    main()
