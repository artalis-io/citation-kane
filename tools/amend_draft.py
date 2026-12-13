#!/usr/bin/env python3
"""Draft amending-provision gold records for review (version 2, A0).

Usage: amend_draft.py [--data DIR] [--scanner build/cik-scan] [--dump build/segment-dump]
                      [--target KEY] CARRIER ...  > drafts.jsonl

CARRIER is an amending unit's address ("TV/2013/252 § 175 (1)"). For each,
from the Magyar Közlöny text of the amending instrument
(mk_instruments.py), it drafts a record in the format of
docs/gold-amendments.md:
- the carrier's text (from the segmenter's span);
- the operation, from the Jszr. formula it uses;
- the quoted texts;
- the targets: citations in the carrier outside quotation marks, resolved by
  cik-scan over the whole instrument, so its own short titles count; with
  --target, only those of that act;
- the commencement: the act's commencement provision naming the carrier's
  section, else its general one ("a kihirdetését követő napon", a date),
  else unresolved.

These are drafts: every field is reviewed by hand before a record enters
the gold set. Python standard library only.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MONTHS = ["január", "február", "március", "április", "május", "június", "július", "augusztus",
          "szeptember", "október", "november", "december"]
DATE = re.compile(r"(\d{4})\. (" + "|".join(MONTHS) + r") (\d{1,2})-(?:j?[ée]n|án|én)")
OPS = [(re.compile(r"szövegrész(?:ek)? helyébe"), "REPLACE_TEXT"),
       (re.compile(r"szöveggel lép hatályba"), "PRE_COMMENCEMENT_CHANGE"),
       (re.compile(r"Nem lép hatályba"), "CANCEL_COMMENCEMENT"),
       (re.compile(r"Hatályát veszti[^.]*szövegrész"), "REPEAL_TEXT"),
       (re.compile(r"Hatályát veszti"), "REPEAL"),
       (re.compile(r"helyébe a következő rendelkezés|szerint módosul"), "REENACT"),
       (re.compile(r"egészül ki"), "INSERT"),
       (re.compile(r"megsemmisíti"), "ANNUL")]


def units(dump, key, path):
    out = subprocess.run([dump, key, str(path)], capture_output=True, text=True, check=True)
    return [json.loads(l) for l in out.stdout.splitlines()]


def citations(scanner, text, date):
    b = text.encode("utf-8")
    out = subprocess.run([scanner, "--frames"], input=f"{len(b)} {date or '-'} -\n".encode() + b,
                         capture_output=True, check=True)
    return json.loads(out.stdout.decode("utf-8"))["citations"]


def quoted(text):
    return [(m.start(), m.end(), m.group(1)) for m in re.finditer(r"„(.*?)”", text, re.S)]


def commencement(text, section, promulgated):
    """The carrier section's commencement, as the act states it, or None.
    Each "lép hatályba" is read back to the label of its paragraph or
    section, since dates hold periods ("2014. március 15-én")."""
    flat = text.replace("\n", " ")
    clauses = []
    for m in re.finditer(r"lép hatályba", flat):
        start = max(flat.rfind(" (", 0, m.start()), flat.rfind(". § ", 0, m.start()), m.start() - 600, 0)
        clauses.append(flat[start:m.end()])
    general = None
    for s in clauses:
        named = re.search(r"(?<![\d/:])" + re.escape(section) + r"\. §", s)
        if named and "Ez a" not in s:
            m = DATE.search(s)
            if m:
                return {"date": f"{m.group(1)}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(3)):02d}"}
            if re.search(r"kihirdetését követő napon", s):
                d = datetime.date.fromisoformat(promulgated) + datetime.timedelta(days=1)
                return {"date": d.isoformat(), "rule": "the day after promulgation"}
            return {"unresolved": s.strip()[:200]}
        if re.search(r"Ez a (?:törvény|rendelet)", s):
            general = s
    if general is None:
        return {"unresolved": "no commencement provision found"}
    if re.search(r"kihirdetését követő napon", general):
        d = datetime.date.fromisoformat(promulgated) + datetime.timedelta(days=1)
        return {"date": d.isoformat(), "rule": "the day after promulgation"}
    m = DATE.search(general)
    if m:
        return {"date": f"{m.group(1)}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(3)):02d}"}
    return {"unresolved": general.strip()[:200]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("carriers", nargs="+")
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--scanner", default=str(ROOT / "build" / "cik-scan"))
    ap.add_argument("--dump", default=str(ROOT / "build" / "segment-dump"))
    ap.add_argument("--target")
    a = ap.parse_args()
    d = Path(a.data) / "mk" / "instruments"
    idx = {r["key"]: r for r in map(json.loads, open(d / "index.jsonl", encoding="utf-8")) if r["key"]}
    cache = {}
    for carrier in a.carriers:
        key = carrier.split(" ")[0]
        r = idx.get(key)
        if not r:
            print(json.dumps({"carrier": carrier, "error": "instrument not in the archive"}, ensure_ascii=False))
            continue
        if key not in cache:
            p = d / r["file"]
            text = p.read_text(encoding="utf-8")
            cache[key] = (text, units(a.dump, key, p), citations(a.scanner, text, r["date"]))
        text, us, cs = cache[key]
        b = text.encode("utf-8")
        u = next((x for x in us if x["address"] == carrier), None)
        if not u:
            print(json.dumps({"carrier": carrier, "error": "no such unit in the segmentation"}, ensure_ascii=False))
            continue
        body = b[u["start"]:u["end"]].decode("utf-8")
        flat = re.sub(r"\s*\n\s*", " ", body).strip()
        op = next((o for rx, o in OPS if rx.search(flat)), "UNRESOLVED")
        qs = quoted(flat)
        qb = [(m.start(), m.end()) for m in re.finditer("„.*?”".encode(), b[u["start"]:u["end"]], re.S)]
        targets = []
        for c in cs:
            if not (u["start"] <= c["start"] < u["end"]):
                continue
            if any(s <= c["start"] - u["start"] < e for s, e in qb):
                continue
            ts = c.get("targets") or [t for alt in c.get("alternatives", []) for t in alt]
            for t in ts:
                x = t.get("addr") or t.get("from")
                if x and (not a.target or x == a.target or x.startswith(a.target + " ")):
                    targets.append(t)
        section = re.match(r"\S+ § (\S+)", carrier)
        rec = {"id": "", "source": f"mk:{r['issue'].replace('-', '/')}", "carrier": carrier,
               "operation": op, "targets": [t.get("addr") or t for t in targets],
               "old_text": qs[0][2] if op in ("REPLACE_TEXT", "REPEAL_TEXT") and qs else None,
               "new_text": (qs[1][2] if len(qs) > 1 else None) if op == "REPLACE_TEXT"
               else (qs[0][2] if qs and op in ("REENACT", "INSERT", "PRE_COMMENCEMENT_CHANGE") else None),
               "opening": None, "closing": None, "after": None,
               "commences": commencement(text, section.group(1), r["date"]) if section else
               {"unresolved": "no section in the carrier"},
               "selected_by": "", "note": "", "_text": flat[:3000]}
        print(json.dumps(rec, ensure_ascii=False))


if __name__ == "__main__":
    main()
