#!/usr/bin/env python3
"""A first probe of a source-derived inventory for phrase replacements (A2c.6 impact
assessment: group completeness, mechanism G1).

Usage: replacement_inventory_probe.py --run RUN_DIR --views DIR [--labels FILE ...] [--out FILE]

Independently of the parser's records, reads each carrier's text (its span in the view;
the records of one carrier are compared together, since one carrier's replacements can fall
in several groups) and lists the phrase replacements it states: every
"„X” szövegrész helyébe a(z) „Y” szöveg" (also "szövegrészek", "szó", "szavak", "kifejezés",
and the reversed order "a(z) „Y” szöveg lép"), as pairs (X, Y), whitespace collapsed.
The group's records state the pairs (old_text, new_text) of their REPLACE_TEXT records. A
carrier that states a pair none of its records carries is flagged: the instruction makes a
replacement the parser did not record.

This is a probe, not the inventory: it covers one construction and ignores locations (the
same pair at several places, mechanism G2). Reports, for application-qualified groups, how
many are flagged (the collateral of refusing them) and, against the adjudicated groups
(--labels: verdict files with case, group_complete, mechanism, joined to records through the
audits' manifests given as LABEL=MANIFEST), the probe's agreement: flagged incomplete,
flagged complete, unflagged incomplete. Python standard library only.
"""
import argparse
import collections
import glob
import json
import re
from pathlib import Path

APP = "qualified_for_application"
PAIR = re.compile(
    r"„([^”]{1,400})”\s*(?:szövegrész(?:ek)?|szavak|szó|kifejezés(?:ek)?|számok?|betűjel)\s+helyébe\s+"
    r"(?:a|az)?\s*„([^”]{0,400})”")
WS = re.compile(r"\s+")


def norm(s):
    return WS.sub(" ", (s or "").replace("­", "")).strip()


def loose(s):
    # line-break joins and spaces around quotation marks vary between the record and the
    # source: compare without whitespace
    return WS.sub("", (s or "").replace("­", ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--views", required=True)
    ap.add_argument("--labels", nargs="*", default=[])
    ap.add_argument("--out")
    a = ap.parse_args()
    inst = Path(a.views) / "mk" / "instruments"
    groups = collections.defaultdict(list)
    for line in open(Path(a.run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" in x and x.get("carrier_span"):
            groups[(x["file"], tuple(x["carrier_span"]))].append(x)
    byfile = collections.defaultdict(list)
    for (f, _), rs in groups.items():
        byfile[f].extend(rs)
    texts = {}
    flag = {}
    stats = collections.Counter()
    for (f, g), rs in groups.items():
        if f not in texts:
            if len(texts) > 2000:
                texts.clear()
            texts[f] = (inst / f).read_bytes()  # spans are byte offsets
        b, e = g
        stated = {(loose(m.group(1)), loose(m.group(2))) for m in PAIR.finditer(norm(texts[f][b:e].decode("utf-8", "replace")))}
        # carrier spans nest (a section's span holds its paragraphs' spans): every record of
        # the file whose carrier overlaps this one counts
        have = {(loose(r.get("old_text")), loose(r.get("new_text"))) for r in byfile[f]
                if r["operation"] in ("REPLACE_TEXT", "REPLACE_TITLE")
                and r["carrier_span"][0] < e and b < r["carrier_span"][1]}
        miss = stated - have
        app = any((r.get("qualification") or {}).get("level") == APP for r in rs)
        flag[(f, g)] = bool(miss)
        if app:
            stats["app_groups"] += 1
            stats["app_records"] += len(rs)
            if stated:
                stats["app_groups_stating_pairs"] += 1
            if miss:
                stats["app_groups_flagged"] += 1
                stats["app_records_flagged"] += sum(1 for r in rs if (r.get("qualification") or {}).get("level") == APP)
                stats["app_pairs_missing"] += len(miss)
    agree = collections.Counter()
    for spec in a.labels:
        lab, man = spec.split("=", 1)
        m = json.load(open(man, encoding="utf-8"))
        rec = {s["case"]: s["record"] for s in m["sample"]}
        for vf in sorted(glob.glob(lab)):
            for v in json.load(open(vf, encoding="utf-8")):
                r = rec.get(v["case"])
                if r is None:
                    continue
                inc = not v.get("group_complete", (v.get("group") or {}).get("complete_and_correct", True))
                g1 = "G1" in str(v.get("mechanism") or (v.get("group") or {}).get("cause") or "")
                fl = flag.get((r["file"], tuple(r["carrier_span"])))
                if fl is None:
                    agree["not in run"] += 1
                    continue
                agree[("incomplete" if inc else "complete") + (" (G1)" if g1 else "") +
                      (" / flagged" if fl else " / not flagged")] += 1
    rep = {"version": "cik-replacement-probe/1", "application": dict(stats), "against_labels": dict(agree)}
    out = Path(a.out) if a.out else Path(a.run) / "replacement-probe.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
