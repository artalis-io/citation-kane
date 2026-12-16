#!/usr/bin/env python3
"""Every line break inside a record's payload, by how it was joined and what the source
supports (A2c.6 impact assessment: payload fidelity).

Usage: payload_join_census.py --run RUN_DIR --views DIR [--out FILE] [--examples N]

A record's old and new texts are source spans joined by one space (test/amend_dump.c,
text_field). Every line break inside them therefore becomes a space. This finds, for
every record with an operation in RUN_DIR, each line break of its carrier's span (the view
text, --views) whose joined form "L R" occurs in the record's old_text or new_text, and
classifies the break by its left token L and right token R:

  hyphen_identifier   L ends "<digit>-", R starts with a digit: an account, file or
                      registration number. The join must keep the hyphen without a space.
  hyphen_suspended    L ends "-", R is a coordinating word (és, vagy, illetve, valamint,
                      továbbá, ill., avagy, sem, s) or starts with a comma: a suspended
                      compound ("víz- és csatornadíj"). The join "L R" is right.
  hyphen_word         L ends "<letter>-", R starts with a letter: a compound broken at its
                      hyphen ("víziközmű-" / "szolgáltató") or a hyphenation point. The
                      corpus decides only by its own unbroken forms: "L+R" (the hyphen
                      kept) and "L[:-1]+R" (a discretionary hyphen dropped) are counted on
                      single lines across all views. One form attested and the other not:
                      lexicon_kept or lexicon_dropped; both or neither: ambiguous.
  hyphen_other        L ends "-" otherwise (a dash, a bare hyphen).
  slash               L ends "/" (a path, a URL, "víziközmű-/szolgáltató").
  word                anything else: an ordinary word space, right as joined.

Each class is counted by records and by breaks, for records qualified for application and
for every accepted record (level not refused). Writes OUT (default
RUN_DIR/payload-joins.json). Python standard library only.
"""
import argparse
import collections
import json
import re
from pathlib import Path

APP = "qualified_for_application"
COORD = {"és", "vagy", "illetve", "valamint", "továbbá", "ill.", "avagy", "sem", "s", "ill"}
TOKEN = re.compile(r"\S+")


def classify(left, right):
    r0 = right.lstrip("„”\"'(")
    if left.endswith("-"):
        core = left.rstrip("-")
        if core[-1:].isdigit() and r0[:1].isdigit():
            return "hyphen_identifier"
        if r0.rstrip(",;.)”") in COORD or r0.startswith(","):
            return "hyphen_suspended"
        if core[-1:].isalpha() and r0[:1].isalpha():
            return "hyphen_word"
        return "hyphen_other"
    if left.endswith("/"):
        return "slash"
    return "word"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--views", required=True)
    ap.add_argument("--out")
    ap.add_argument("--examples", type=int, default=12)
    a = ap.parse_args()
    run, inst = Path(a.run), Path(a.views) / "mk" / "instruments"
    texts = {}
    found = []  # (level, record id, field, class, left, right)
    words = set()
    for line in open(run / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" not in x:
            continue
        lvl = (x.get("qualification") or {}).get("level")
        fields = {f: x.get(f) for f in ("old_text", "new_text") if x.get(f)}
        if not fields or not x.get("carrier_span"):
            continue
        f = x["file"]
        if f not in texts:
            if len(texts) > 2000:
                texts.clear()
            texts[f] = (inst / f).read_bytes()  # spans are byte offsets
        b, e = x["carrier_span"]
        span = texts[f][b:e].decode("utf-8", "replace")
        for m in re.finditer(r"(\S+)[ \t]*\n[ \t\f]*(\S+)", span):
            left, right = m.group(1), m.group(2)
            joined = left + " " + right
            for fld, s in fields.items():
                if joined in s:
                    c = classify(left, right)
                    found.append((lvl, x["ids"]["record"], fld, c, left, right))
                    if c == "hyphen_word":
                        core = left.rstrip("-").lstrip("„(\"'")
                        r0 = right.rstrip(",;.:)”\"'")
                        words.add(core + "-" + r0)
                        words.add(core + r0)
    # the corpus lexicon: unbroken single-line tokens, only those asked about
    seen = collections.Counter()
    if words:
        for p in sorted(inst.rglob("*.txt")):
            for tok in TOKEN.findall(p.read_bytes().decode("utf-8", "replace")):
                t = tok.strip("„”\"'(),;.:")
                if t in words:
                    seen[t] += 1
    rows = collections.defaultdict(lambda: collections.defaultdict(set))
    breaks = collections.defaultdict(collections.Counter)
    examples = collections.defaultdict(list)
    for lvl, rid, fld, c, left, right in found:
        if c == "hyphen_word":
            core = left.rstrip("-").lstrip("„(\"'")
            r0 = right.rstrip(",;.:)”\"'")
            kept, dropped = seen[core + "-" + r0], seen[core + r0]
            c = ("hyphen_word/lexicon_kept" if kept and not dropped else
                 "hyphen_word/lexicon_dropped" if dropped and not kept else "hyphen_word/ambiguous")
        for scope in (["application"] if lvl == APP else []) + (["accepted"] if lvl != "refused" else []):
            rows[scope][c].add(rid)
            breaks[scope][c] += 1
        if len(examples[c]) < a.examples and lvl == APP:
            examples[c].append(f"{left} | {right}  ({fld})")
    rep = {"version": "cik-payload-joins/1", "run": str(run),
           "records_by_class": {s: {c: len(v) for c, v in sorted(d.items())} for s, d in rows.items()},
           "records_with_any_nonword_break": {s: len(set().union(*[v for c, v in d.items() if c != "word"]))
                                              for s, d in rows.items()},
           "breaks_by_class": {s: dict(sorted(d.items())) for s, d in breaks.items()},
           "examples": examples}
    out = Path(a.out) if a.out else run / "payload-joins.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "examples"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
