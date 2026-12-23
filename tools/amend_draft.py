#!/usr/bin/env python3
"""Draft amending-provision gold records for review (version 2, A0).

Usage: amend_draft.py [--data DIR] [--scanner build/cik-scan] [--dump build/segment-dump]
                      [--target KEY] CARRIER ...  > drafts.jsonl

CARRIER is an amending unit's address ("TV/2013/252 § 175 (1)"). For each,
from the Magyar Közlöny text of the amending instrument
(mk_instruments.py), it drafts a record in the format of
docs/gold-amendments.md:
- the carrier's text (from the segmenter's span);
- the operation, from the Jszr. formula it uses (for a list item, with its
  parent's opening and closing words, which hold the act and the verb);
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
DATE = re.compile(r"(\d{4})\. (" + "|".join(MONTHS) + r") (\d{1,2})(?:-(?:j?[ée]n|án|én)|\. napján)")
# a section the clause names, alone or in a range ("a 196–210. §"); not one
# qualified by another act ("Az Mt. 85. §", "… törvény 12. §")
SECTION_REF = re.compile(r"(?<![\w.])(\d+)(?:/[A-Z])?(?:\s*[–-]\s*(\d+)(?:/[A-Z])?)?\. §")
QUALIFIED = re.compile(r"(?:[A-ZÁÉÍÓÖŐÚÜŰ][\w.]*\.|(?<![Ee] )(?<!Ez a )(?:törvény|rendelet))\s*$")  # "E törvény" is this act
CONDITIONAL = re.compile(r"\w+(?:kor|esetén|napját követő)[^.]{0,60}lép hatályba|megszűnésekor|hatálybalépésével egyidejűleg")
OPS = [(re.compile(r"cím(?:e|ének címe)? helyébe a következő cím lép"), "REPLACE_TITLE"),
       (re.compile(r"szövegrész(?:ek)? helyébe"), "REPLACE_TEXT"),
       (re.compile(r"szöveggel lép hatályba"), "PRE_COMMENCEMENT_CHANGE"),
       (re.compile(r"Nem lép hatályba"), "CANCEL_COMMENCEMENT"),
       (re.compile(r"Hatályát veszti[^.]*szövegrész"), "REPEAL_TEXT"),
       (re.compile(r"Hatályát veszti"), "REPEAL"),
       (re.compile(r"helyébe a következő rendelkezés|szerint módosul"), "REENACT"),
       (re.compile(r"egészül ki"), "INSERT"),
       (re.compile(r"megsemmisíti"), "ANNUL")]


def units(dump, key, path):
    out = subprocess.run([dump, key, str(path)], capture_output=True, text=True, encoding="utf-8", check=True)
    return [json.loads(l) for l in out.stdout.splitlines()]


def citations(scanner, text, date):
    b = text.encode("utf-8")
    out = subprocess.run([scanner, "--frames"], input=f"{len(b)} {date or '-'} -\n".encode() + b,
                         capture_output=True, check=True)
    return json.loads(out.stdout.decode("utf-8"))["citations"]


def quoted(text):
    return [(m.start(), m.end(), m.group(1)) for m in re.finditer(r"„(.*?)”", text, re.S)]


ORDINALS = {"második": 2, "harmadik": 3, "negyedik": 4, "ötödik": 5, "hatodik": 6, "hetedik": 7,
            "nyolcadik": 8, "kilencedik": 9, "tizedik": 10, "tizenötödik": 15, "huszadik": 20,
            "harmincadik": 30, "negyvenötödik": 45, "hatvanadik": 60, "kilencvenedik": 90}


def relative(s, promulgated):
    """A date relative to promulgation, as the commencement provision gives it."""
    day = datetime.date.fromisoformat(promulgated)
    s = s.replace("kihirdetést ", "kihirdetését ")
    m = re.search(r"kihirdetését követő (\d+)\. napon", s)
    n = int(m.group(1)) if m else None
    if n is None:
        m = re.search(r"kihirdetését követő (\w+) napon", s)
        n = ORDINALS.get(m.group(1)) if m else None
    if n is None and re.search(r"kihirdetését követő napon", s):
        n = 1
    if n is not None:
        return {"date": (day + datetime.timedelta(days=n)).isoformat(),
                "rule": f"{n} day(s) after promulgation"}
    m = re.search(r"kihirdetését követő (?:(\d+)\. |(\w+) )?hónap első napján", s)
    if m:
        k = int(m.group(1)) if m.group(1) else ORDINALS.get(m.group(2), 1) if m.group(2) else 1
        y, mo = day.year + (day.month - 1 + k) // 12, (day.month - 1 + k) % 12 + 1
        return {"date": f"{y}-{mo:02d}-01", "rule": f"first day of the {k}. month after promulgation"}
    if re.search(r"kihirdetése napján", s):
        return {"date": promulgated, "rule": "the day of promulgation"}
    return None


SUBTITLE_REF = re.compile(r"(?<![\w.])(\d+)(?:\s*[–-]\s*(\d+))?\. alcím")
EXCEPTION = re.compile(r"–[^–]*kivétel[^–]*–")


def commencement(text, section, promulgated, subtitle=None):
    """The carrier section's commencement, as the act states it, or None.
    Each "lép hatályba" is read back to the label of its paragraph or
    section, since dates hold periods ("2014. március 15-én")."""
    flat = text.replace("\n", " ")
    clauses = []
    label = re.compile(r"(?:\(\d+[a-z]?\)|\d+(?:/[A-Z])?\. §)\s+(?=[A-ZÁÉÍÓÖŐÚÜŰ])")
    for m in re.finditer(r"lép hatályba", flat):
        # a clause inside quoted new wording is the amended act's, not this
        # act's ("„298. § (1) E törvény … lép hatályba"): skip it
        before = flat[max(0, m.start() - 3000):m.start()]
        if before.rfind("„") > before.rfind("”"):
            continue
        window = flat[max(0, m.start() - 800):m.end()]
        # back to the last real label ("(2) A …", "31. § (1) Ez …"), not a
        # citation inside the sentence ("a (2) bekezdésben")
        starts = [x.start() for x in label.finditer(window)]
        clauses.append(window[starts[-1]:] if starts else window)
    general = None
    for s in clauses:
        try:
            num = int(re.match(r"\d+", section).group(0))
        except AttributeError:
            num = None
        named = False
        # the clause's own label ("14. § (1)") names nothing; nor do its exceptions
        refs = EXCEPTION.sub(" ", re.sub(r"^\s*(?:\d+(?:/[A-Z])?\. §\s*)?(?:\(\d+[a-z]?\)\s*)?", "", s))
        if subtitle is not None:
            for m in SUBTITLE_REF.finditer(refs):
                if not QUALIFIED.search(refs[:m.start()]) and int(m.group(1)) <= subtitle <= int(m.group(2) or m.group(1)):
                    named = True
        for m in SECTION_REF.finditer(refs):
            if QUALIFIED.search(refs[:m.start()]):
                continue
            lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
            if num is not None and lo <= num <= hi:
                named = True
        if named:
            m = DATE.search(s)
            if m:
                return {"date": f"{m.group(1)}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(3)):02d}"}
            if CONDITIONAL.search(s):
                return {"unresolved": "conditional: " + s.strip()[:200]}
            return relative(s, promulgated) or {"unresolved": s.strip()[:200]}
        # the general clause names no section or subtitle of its own (its
        # exceptions, "– a (2) bekezdésben foglalt kivétellel –", aside)
        if (re.search(r"\bE(?:z a)? (?:törvény|rendelet)", s) and not SECTION_REF.search(refs)
                and not SUBTITLE_REF.search(refs)):
            general = s
    if general is None:
        return {"unresolved": "no commencement provision found"}
    if CONDITIONAL.search(general):
        return {"unresolved": "conditional: " + general.strip()[:200]}
    rel = relative(general, promulgated)
    if rel:
        return rel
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
        # a list item carries neither the act nor the verb: "(34) Az Mt. /
        # a) 9. § (3) bekezdésében a „…” szövegrész helyébe a „…”, / … szöveg
        # lép." Its parent's opening (before the first item) and closing
        # (after the last) complete it
        opening = closing = ""
        if u["kind"] in ("point", "subpoint", "item") and u.get("parent", -1) >= 0:
            par = us[u["parent"]]
            kids = [x for x in us if x.get("parent") == u["parent"]]
            first = min(x["start"] for x in kids)
            last = max(x["end"] for x in kids)
            opening = b[par["start"]:first].decode("utf-8")
            closing = b[last:par["end"]].decode("utf-8")
        context = re.sub(r"\s*\n\s*", " ", " ".join((opening, body, closing))).strip()
        op = next((o for rx, o in OPS if rx.search(context)), "UNRESOLVED")
        qs = quoted(flat)
        qb = [(m.start(), m.end()) for m in re.finditer("„.*?”".encode(), b[u["start"]:u["end"]], re.S)]
        targets = []
        # the act the parent's opening names, for the item's bare units
        inherited = None
        if opening:
            ps = u["parent"]
            for c in cs:
                if us[ps]["start"] <= c["start"] < us[ps]["start"] + len(opening.encode("utf-8")):
                    ts = c.get("targets") or []
                    if ts and (ts[0].get("addr") or "").count(" ") == 0:
                        inherited = ts[0]["addr"]
        for c in cs:
            if not (u["start"] <= c["start"] < u["end"]):
                continue
            if any(s <= c["start"] - u["start"] < e for s, e in qb):
                continue
            ts = c.get("targets") or [t for alt in c.get("alternatives", []) for t in alt]
            if c["status"] == "partial" and inherited:
                ts = [{"addr": inherited + x["addr"][1:]} for x in (c.get("targets") or [])
                      if (x.get("addr") or "").startswith("? ")]
            for t in ts:
                x = t.get("addr") or t.get("from")
                if x and (not a.target or x == a.target or x.startswith(a.target + " ")):
                    targets.append(t)
        section = re.match(r"\S+ § (\S+)", carrier)
        # the subtitle holding the carrier: commencement clauses list subtitles too
        sub = [x for x in us if x["kind"] == "subtitle" and x["start"] <= u["start"] < x["end"]]
        subtitle = int(sub[-1]["label"]) if sub and sub[-1]["label"].isdigit() else None
        rec = {"id": "", "source": f"mk:{r['issue'].replace('-', '/')}", "carrier": carrier,
               "operation": op, "targets": [t.get("addr") or t for t in targets],
               "old_text": qs[0][2] if op in ("REPLACE_TEXT", "REPEAL_TEXT") and qs else None,
               "new_text": (qs[1][2] if len(qs) > 1 else None) if op == "REPLACE_TEXT"
               else (qs[0][2] if qs and op in ("REENACT", "INSERT", "PRE_COMMENCEMENT_CHANGE", "REPLACE_TITLE") else None),
               "opening": None, "closing": None, "after": None,
               "commences": commencement(text, section.group(1), r["date"], subtitle) if section else
               {"unresolved": "no section in the carrier"},
               "selected_by": "", "note": "", "_text": flat[:3000],
               "_context": context[:3000] if opening or closing else None}
        print(json.dumps(rec, ensure_ascii=False))


if __name__ == "__main__":
    main()
