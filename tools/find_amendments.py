#!/usr/bin/env python3
"""Find the instruments that amend a given instrument (version 2, A0).

Usage: find_amendments.py KEY [--data DIR] [--scanner build/cik-scan] [--out FILE]

Scans every instrument in DIR/mk/instruments (mk_instruments.py) with
cik-scan, on its promulgation date, and keeps the sentences where a
citation resolving to KEY (or one of its units) stands next to an amendment
formula of the Jszr. (§§ 105-125): "helyébe … lép", "… egészül ki",
"Hatályát veszti", "Nem lép hatályba", "szövegrész". Short titles the
amending act defines ("(a továbbiakban: Mt.)") resolve through the scanner,
so sentences citing the act by them count too.

Writes one JSON line per amending instrument: its key, issue, date, title
and the matching sentences (offset and text), ordered by date. This is the
candidate list for the amending-provision gold set, reviewed by hand, not a
parser. A sentence counts only when the citation is the formula's subject:
no other instrument cited just before it in the sentence, unless it follows
"Hatályát veszti" or "Nem lép hatályba". Python standard library only.
"""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

# The Jszr. formulas, and the non-canonical ones the gazette also uses
# ("… 204. §-a az alábbiak szerint módosul:", 2013. évi CXCVI. törvény 27. §).
FORMULA = re.compile(r"helyébe|egészül ki|[Hh]atályát veszti|Nem lép hatályba|szövegrész|"
                     r"hatályon kívül|eltérő szöveggel|szerint módosul")
SENTENCE_END = re.compile(r"(?<=[.:;])\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ(„]|\d+\.\s*§)")


def scan(scanner, items):
    frames = []
    for text, date in items:
        b = text.encode("utf-8")
        frames.append(f"{len(b)} {date or '-'} -\n".encode() + b)
    out = subprocess.run([scanner, "--frames"], input=b"".join(frames), capture_output=True, check=True)
    return [json.loads(l)["citations"] for l in out.stdout.decode("utf-8").splitlines()]


def targets_of(c):
    if c["status"] == "resolved":
        return [t.get("addr") or t.get("from") for t in c["targets"]]
    if c["status"] == "ambiguous":
        return [t.get("addr") or t.get("from") for alt in c["alternatives"] for t in alt]
    return []


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("key")
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--scanner", default=str(Path(__file__).resolve().parents[1] / "build" / "cik-scan"))
    ap.add_argument("--out")
    a = ap.parse_args()
    d = Path(a.data) / "mk" / "instruments"
    recs = [json.loads(l) for l in open(d / "index.jsonl", encoding="utf-8")]
    recs = [r for r in recs if r["key"] and r["key"] != a.key]
    hits = []
    batch = 200
    for i in range(0, len(recs), batch):
        chunk = recs[i:i + batch]
        texts = [(d / r["file"]).read_text(encoding="utf-8") for r in chunk]
        # only instruments that mention the act at all are scanned
        keep = [(r, t) for r, t in zip(chunk, texts) if FORMULA.search(t)]
        if not keep:
            continue
        cits = scan(a.scanner, [(t, r["date"]) for r, t in keep])
        for (r, t), cs in zip(keep, cits):
            b = t.encode("utf-8")
            sentences = []
            def instr(c):
                xs = [x for x in targets_of(c) if x]
                return xs[0].split(" ")[0] if xs else None
            for k, c in enumerate(cs):
                if not any(x and (x == a.key or x.startswith(a.key + " ")) for x in targets_of(c)):
                    continue
                # the amended act is the formula's subject: the first instrument
                # the sentence cites, or what follows "Hatályát veszti"
                lead = b[max(0, c["start"] - 220):c["start"]].decode("utf-8", "replace")
                prev = [instr(x) for x in cs[:k] if x["end"] > c["start"] - 400 and instr(x)]
                sent_start = max(lead.rfind(". "), lead.rfind(".\n"), lead.rfind(": "))
                own = lead[sent_start + 1:] if sent_start >= 0 else lead
                if prev and prev[-1] != a.key and "Hatályát veszti" not in own and "Nem lép hatályba" not in own:
                    continue
                # the sentence around the citation, in bytes
                start = max(b.rfind(b". ", 0, c["start"]), b.rfind(b"\n", 0, max(0, c["start"] - 400)))
                end = b.find(b".\n", c["end"])
                end = len(b) if end < 0 else end + 1
                s = b[max(0, start):min(end, c["end"] + 1200)].decode("utf-8", "replace")
                if FORMULA.search(s):
                    sentences.append({"at": c["start"], "text": s.strip()[:1500]})
            if sentences:
                hits.append({"key": r["key"], "issue": r["issue"], "date": r["date"], "title": r["title"],
                             "file": r["file"], "sentences": sentences})
    hits.sort(key=lambda h: (h["date"] or "", h["issue"]))
    out = open(a.out, "w", encoding="utf-8") if a.out else None
    for h in hits:
        line = json.dumps(h, ensure_ascii=False)
        if out:
            out.write(line + "\n")
    if out:
        out.close()
    print(f"find_amendments: {len(hits)} instruments amend {a.key}; "
          f"{sum(len(h['sentences']) for h in hits)} sentences")
    for h in hits[:200]:
        print(f"  {h['date']} {h['key']:<22} {len(h['sentences']):3d}  {h['title'][:70]}")


if __name__ == "__main__":
    main()
