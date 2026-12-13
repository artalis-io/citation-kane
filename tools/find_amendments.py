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
"Hatályát veszti" or "Nem lép hatályba"; not inside quotation marks (new
wording cites acts too); and only from instruments that can amend it under
the hierarchy of norms (an act only by an act or the Constitutional Court). Python standard library only.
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
                     r"hatályon kívül|eltérő szöveggel|szerint módosul|megsemmisít")
# The end of the citation's own sentence: a period before a capital, or a
# colon before quoted wording or a new line ("(a továbbiakban: Mth.)" is not one).
OWN_END = re.compile(r"\.\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ„(])|:\s*(?=„|\n)")
SENTENCE_END = re.compile(r"(?<=[.:;])\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ(„]|\d+\.\s*§)")


def can_amend(amender, target):
    """The hierarchy of norms: an act is amended only by an act (or annulled by
    the Constitutional Court); a decree by a decree of the same issuer or a
    higher norm. Resolutions amend resolutions."""
    t = target.split("/")[0]
    if t == "TV":
        return amender.startswith("TV/") or "/AB/" in amender
    if t == "R":
        return amender.startswith(("TV/", "R/")) or "/AB/" in amender
    return True


def quoted_spans(b):
    """Byte spans inside quotation marks „…” (new wording, old text)."""
    spans, depth, start = [], 0, 0
    o, c = "„".encode(), "”".encode()
    i = 0
    while i < len(b):
        if b.startswith(o, i):
            if depth == 0:
                start = i
            depth += 1
            i += len(o)
            continue
        if b.startswith(c, i) and depth:
            depth -= 1
            if depth == 0:
                spans.append((start, i))
            i += len(c)
            continue
        i += 1
    return spans


AB_ANNULS = re.compile(r"megsemmisíti\b")
TITLE_OF = re.compile(r"szóló\s+(?:\d{4}\. évi [IVXLCDM]+\. törvény|\d+/\d{4}\.)")


def operative(rec, text):
    """A Constitutional Court decision amends only through its operative
    part, before the reasoning ("Indokolás"), and only by annulling."""
    if "/AB/" not in rec["key"]:
        return text
    for mark in ("I n d o k o l á s", "Indokolás"):
        i = text.find(mark)
        if i > 0:
            text = text[:i]
            break
    # only an annulment changes the text: "… alaptörvény-ellenes, ezért azt
    # megsemmisíti". Rejections ("megsemmisítésére irányuló indítványt
    # elutasítja"), omissions and constitutional requirements do not.
    for sentence in re.split(r"(?<=[.!])\s+(?=\d+\.\s|[A-ZÁÉÍÓÖŐÚÜŰ])", text):
        if AB_ANNULS.search(sentence) and "elutasít" not in sentence:
            return text
    return ""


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
    recs = [r for r in recs if r["key"] and r["key"] != a.key and can_amend(r["key"], a.key)]
    hits = []
    batch = 200
    for i in range(0, len(recs), batch):
        chunk = recs[i:i + batch]
        texts = [operative(r, (d / r["file"]).read_text(encoding="utf-8")) for r in chunk]
        # only instruments that mention the act at all are scanned
        keep = [(r, t) for r, t in zip(chunk, texts) if FORMULA.search(t)]
        if not keep:
            continue
        cits = scan(a.scanner, [(t, r["date"]) for r, t in keep])
        for (r, t), cs in zip(keep, cits):
            b = t.encode("utf-8")
            quotes = quoted_spans(b)
            sentences = []
            def instr(c):
                xs = [x for x in targets_of(c) if x]
                return xs[0].split(" ")[0] if xs else None
            for k, c in enumerate(cs):
                if not any(x and (x == a.key or x.startswith(a.key + " ")) for x in targets_of(c)):
                    continue
                if any(qs <= c["start"] < qe for qs, qe in quotes):  # content, not the target
                    continue
                # "a munka törvénykönyvéről szóló 2012. évi I. törvény hatálybalépésével
                # összefüggő … szóló 2012. évi LXXXVI. törvény": part of another
                # act's title, which is the target
                # (only where the formula follows the citation in the same
                # sentence: in "Hatályát veszti a) …, b) … szóló …" it comes first)
                after = b[c["end"]:c["end"] + 1200].decode("utf-8", "replace")
                end = OWN_END.search(after)
                if end and after[end.start()] == ":":  # the formula's colon ends the clause after it
                    after = after[:end.end()]
                elif end:
                    after = after[:end.start()]
                f = FORMULA.search(after)
                lead_own = b[max(0, c["start"] - 220):c["start"]].decode("utf-8", "replace")
                formula_first = re.search(r"Hatályát veszti|Nem lép hatályba", lead_own)
                # the citation counts when its own sentence applies a formula to
                # it: the formula after it with no other act's title between, or
                # "Hatályát veszti" / "Nem lép hatályba" before it
                if not formula_first and (not f or TITLE_OF.search(after[:f.start()])):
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
