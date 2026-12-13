#!/usr/bin/env python3
"""Turn hand-marked cases into gold records (docs/gold-format.md).

Usage: mark_gold.py IN.marked.jsonl [--out OUT.jsonl]

Hand cases are written with markers instead of byte offsets, so they stay
readable and the offsets cannot drift:

  {"id": "edge-0001", "date": "2024-05-10", "instrument": null,
   "text": "Az ⟦Mt. 68. § (2) bekezdés b) pontja⟧ szerint ...",
   "cites": [{"status": "resolved", "targets": [{"addr": "TV/2012/1 § 68 (2) b)"}]}],
   "titles": [], "note": "..."}

⟦…⟧ marks a citation, ⟪…⟫ a short title (the abbreviation inside
"(a továbbiakban: …)"); "cites" and "titles" give their labels in order.
A short title may sit inside a citation. Optional keys: "abbreviations"
(becomes context.abbreviations) and "source" (default "hand").
Python standard library only.
"""

import argparse
import json
import sys

MARKS = {"⟦": ("cite", True), "⟧": ("cite", False), "⟪": ("title", True), "⟫": ("title", False)}


def strip_marks(marked):
    """Return (plain text, cite spans, title spans) with UTF-8 byte offsets."""
    out = []
    n = 0
    open_at = {"cite": None, "title": None}
    spans = {"cite": [], "title": []}
    for ch in marked:
        if ch in MARKS:
            kind, opening = MARKS[ch]
            if opening:
                if open_at[kind] is not None:
                    raise ValueError(f"nested {kind} marker")
                open_at[kind] = n
            else:
                if open_at[kind] is None:
                    raise ValueError(f"unmatched closing {kind} marker")
                spans[kind].append((open_at[kind], n))
                open_at[kind] = None
            continue
        out.append(ch)
        n += len(ch.encode("utf-8"))
    if any(v is not None for v in open_at.values()):
        raise ValueError("unclosed marker")
    return "".join(out), spans["cite"], spans["title"]


def convert(case):
    text, cspans, tspans = strip_marks(case["text"])
    cites = case.get("cites", [])
    titles = case.get("titles", [])
    if len(cites) != len(cspans) or len(titles) != len(tspans):
        raise ValueError(f"{len(cspans)} cite and {len(tspans)} title markers, "
                         f"but {len(cites)} cites and {len(titles)} titles")
    raw = text.encode("utf-8")
    citations = [dict({"start": s, "end": e}, **c) for (s, e), c in zip(cspans, cites)]
    short = [{"start": s, "end": e, "abbr": raw[s:e].decode("utf-8"), "instrument": t["instrument"]}
             for (s, e), t in zip(tspans, titles)]
    ctx = {"instrument": case.get("instrument"), "date": case.get("date")}
    if "abbreviations" in case:
        ctx["abbreviations"] = case["abbreviations"]
    rec = {"id": case["id"], "source": case.get("source", "hand"), "text": text, "context": ctx,
           "citations": citations, "short_titles": short}
    if case.get("note"):
        rec["note"] = case["note"]
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input")
    ap.add_argument("--out")
    a = ap.parse_args()
    out = open(a.out, "w", encoding="utf-8") if a.out else sys.stdout
    bad = 0
    with open(a.input, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rec = convert(json.loads(line))
            except (ValueError, KeyError, json.JSONDecodeError) as e:
                print(f"{a.input}:{n}: {e}", file=sys.stderr)
                bad += 1
                continue
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if a.out:
        out.close()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
