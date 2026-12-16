#!/usr/bin/env python3
"""Mechanical signatures of the operation-semantics failure classes in a run (A2c.6 impact
assessment). Counts candidates, not errors: each signature is a necessary-looking pattern of
a known failure class, so the counts bound what a rule refusing it would cost.

Usage: semantics_signature_census.py --run RUN_DIR --views DIR [--out FILE] [--examples N]

  subtitle_in_new_text  (M3) an INSERT, REENACT or REPLACE whose new text begins with words
                        before its own unit label: "Mulasztási bírság 63/A. § …"
  insertion_at_container (M2) an INSERT targeted at a section (no paragraph or point in the
                        target) whose new text begins with a paragraph label "(1a)" or a point
                        label "4a." / "c)"
  subunit_scope         (M1) a whole-unit operation (REPLACE, REENACT, REPEAL) whose
                        instruction (the record's carrier span) names a part of a unit:
                        "mondata", "szövegrésze", "nyitó/záró/bevezető szövegrész", "sora",
                        "oszlopa", "táblázat"
  text_repeal_as_unit   a REPEAL whose instruction says "szövegrész" (a phrase repeal)

Counts records qualified for application and accepted records. Python standard library only.
"""
import argparse
import collections
import json
import re
from pathlib import Path

APP = "qualified_for_application"
SEC_LABEL = re.compile(r"\d+(?:/[A-Z]+)?\.\s*§")
# a heading, then its section's own label opening the section's text: "(1)" or a capital
LEAD_HEAD = re.compile(r"^(?P<head>[A-ZÁÉÍÓÖŐÚÜŰ][^§()„”]{2,160}?)(?<!\ba)(?<!\baz)(?<!\be)(?<!\bés)(?<!-a)(?<!-e)"
                       r"\s+(?P<lab>\d+(?:/[A-Z]+)?\.\s*§)\s+(?:\(1\)|[A-ZÁÉÍÓÖŐÚÜŰ])")
SUB_LEAD = re.compile(r"^(?:\(\d+[a-z]?\)|\d+[a-z]?\.(?!\s*§)|[a-z]{1,2}\))\s")
SUBUNIT = re.compile(r"\b(mondat(?:a|ában|ának)?|(?:nyitó|záró|bevezető)\s+szövegrész|szövegrész(?:e|ében)?|"
                     r"sor(?:a|ában)|oszlop(?:a|ában)|táblázat)", re.I)


def is_section_target(t):
    t = t if isinstance(t, str) else t.get("from", "")
    p = t.split(" ")
    return len(p) == 3 and p[1] == "§"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--views", required=True)
    ap.add_argument("--out")
    ap.add_argument("--examples", type=int, default=8)
    a = ap.parse_args()
    inst = Path(a.views) / "mk" / "instruments"
    texts = {}
    cnt = collections.defaultdict(collections.Counter)
    ex = collections.defaultdict(list)
    for line in open(Path(a.run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" not in x:
            continue
        lvl = (x.get("qualification") or {}).get("level")
        if lvl == "refused":
            continue
        scopes = ["accepted"] + (["application"] if lvl == APP else [])
        op, nt, tg = x["operation"], (x.get("new_text") or "").lstrip("„\" "), x.get("targets") or []
        hits = []
        if op in ("INSERT", "REENACT", "REPLACE") and nt:
            m = LEAD_HEAD.match(nt)
            if m and not SEC_LABEL.search(m.group("head")):
                hits.append(("subtitle_in_new_text", m.group("head")[:60]))
        if op == "INSERT" and tg and all(is_section_target(t) for t in tg) and SUB_LEAD.match(nt):
            hits.append(("insertion_at_container", f"{tg[0]} ← {nt[:30]}"))
        if op in ("REPLACE", "REENACT", "REPEAL") and x.get("carrier_span"):
            f = x["file"]
            if f not in texts:
                if len(texts) > 2000:
                    texts.clear()
                texts[f] = (inst / f).read_bytes()
            b, e = x["carrier_span"]
            instr = texts[f][b:e].decode("utf-8", "replace")
            # the instruction only: up to the first quotation mark (a payload follows it)
            head = instr.split("„", 1)[0]
            m = SUBUNIT.search(head)
            if m:
                hits.append(("subunit_scope", f"{op} {tg[:1]} '{m.group(0)}'"))
                if op == "REPEAL" and "szövegrész" in m.group(0).lower():
                    hits.append(("text_repeal_as_unit", f"{tg[:1]}"))
        for k, s in hits:
            for sc in scopes:
                cnt[sc][k] += 1
            if lvl == APP and len(ex[k]) < a.examples:
                ex[k].append(f"{x['carrier']}: {s}")
    rep = {"version": "cik-semantics-signatures/1", "run": a.run,
           "records": {k: dict(v) for k, v in cnt.items()}, "examples": ex}
    out = Path(a.out) if a.out else Path(a.run) / "semantics-signatures.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
