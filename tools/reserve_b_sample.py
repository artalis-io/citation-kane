#!/usr/bin/env python3
"""Draw the A2b reserve (blind) and its separate challenge suite: identities only.

Usage: reserve_b_sample.py [--data DIR] [--seed N] [--n 1200] [--challenge 12] [--out DIR]
                           [--exclude-keys FILE]

docs/design/a2b-reserve.md is the design. Nothing here prints or returns any
section text: the output is identities (instrument key, address, file, span)
and SHA-256 hashes, so the reserve stays unread until it is opened.

Random reserve. The population is every section of every act and decree of
2012-2026 in the units snapshot (as tools/gold_sample.py), less every
instrument already read in development: any instrument key named in the
development gold, the A2 reserve, the earlier general sample (all 800
drawn sections), the A0 held-out set, the finder inventories, the gold review
packets, the A2b audit sample, and the keys listed in --exclude-keys (the
instruments whose text was printed while developing A2b). Sections are
shuffled with the seed; the first section of each instrument is kept, at most
one per instrument, so the reserve is instrument-disjoint within itself too.
The stopping rule is fixed here, before reading: labellers take sections in
rank order until at least 300 supported gold edits and 100 negative sections
are labelled, and finish the section in hand.

Challenge suite (reported apart, never pooled). For each pattern the A2
held-out evaluation and the A2b corpus differential showed to be hard, up to
--challenge sections whose own text matches it, from instruments disjoint
from the random reserve's first 1200 and from everything excluded above.
Patterns are matched by the script; no one reads the sections.

Python standard library only.
"""
import argparse
import gzip
import hashlib
import json
import os
import random
import re
from pathlib import Path

KEY = re.compile(r"\b(?:TV/\d{4}/\d+|R/\d{4}/[A-Z][A-Za-z\-]*/\d+|AB/\d{4}/\d+|[A-Z]{1,4}/\d{4}/[A-Z\-]+/\d+)\b")

CHALLENGE = {
    "whole_instrument_repeal": r"Hatályát veszti a[z]? [^„\n]{0,200}?(?:rendelet|törvény)\.(?:\s|$)",
    "title_named_division": r"”\s+(?:alcíme|fejezete|része)\b",
    "bracketed_opening_with_quote": r"\n\s*\[[^\]\n]*„[^\]]*\]",
    "chapter_insertion": r"(?:Fejezettel|fejezettel) egészül ki",
    "title_replacement": r"\bcímének helyébe a következő|\bcíme helyébe a következő",
    "hour": r"\d{1,2}(?:\.00)?\s+órakor lép hatályba",
    "part_of_carrier_commencement": r"-(?:nak|nek) [^\n]{0,160}megállapító rendelkezése",
    "table_column": r"oszlop|címsor",
    "word_level_pre_commencement": r"szövegrész helyett [^.]{0,200}szöveggel lép hatályba",
    "listed_units_with_title": r"(?:bekezdésében|pontjában), [^„\n]{0,80}címében",
    "joint_decree": r"együttes rendelet",
    "annex_carried": r"melléklet szerint módosul|helyébe a[z]? \d+\. melléklet lép",
}


def carriers_in(obj, out):
    """The instruments whose text a record was read from: its "key" or
    "instrument", or the instrument of its "carrier" or "address" (never the
    amended acts it cites)."""
    if isinstance(obj, dict):
        for f in ("key", "instrument"):
            v = obj.get(f)
            if isinstance(v, str) and KEY.fullmatch(v):
                out.add(v)
        for f in ("carrier", "address"):
            v = obj.get(f)
            if isinstance(v, str) and KEY.fullmatch(v.split(" ")[0]):
                out.add(v.split(" ")[0])
        for v in obj.values():
            if isinstance(v, (dict, list)):
                carriers_in(v, out)
    elif isinstance(obj, list):
        for v in obj:
            carriers_in(v, out)


def keys_in(path):
    """Instruments read: JSON and JSONL records' carriers; a plain list of keys
    (--exclude-keys) whole."""
    out = set()
    p = Path(path)
    files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if f.suffix == ".txt":
            out |= set(KEY.findall(text))
            continue
        try:
            carriers_in(json.loads(text), out)
            continue
        except ValueError:
            pass
        for line in text.splitlines():
            try:
                carriers_in(json.loads(line), out)
            except ValueError:
                pass
    return out


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--n", type=int, default=1200)
    ap.add_argument("--challenge", type=int, default=12)
    ap.add_argument("--years", default="2012-2026")
    ap.add_argument("--exclude-keys", help="a file of instrument keys printed while developing A2b")
    ap.add_argument("--audit-sample", help="the A2b corpus-differential audit sample (excluded)")
    ap.add_argument("--out")
    a = ap.parse_args()
    root = Path(__file__).resolve().parents[1]
    d = Path(a.data)
    out = Path(a.out) if a.out else d / "eval" / "reserve-a2b"
    out.mkdir(parents=True, exist_ok=False)  # drawn once

    # every instrument already read
    sources = [root / "test" / "gold", root / "test" / "finder", d / "eval" / "reserve-a2", d / "eval" / "gen-sample",
               d / "eval" / "a0-heldout-2026-12-13" / "mt_amend_heldout.jsonl", d / "eval" / "gold-review",
               d / "eval" / "mt-gold-draft-2026-12-13"]  # (the A0 directory's corpus index was never read)
    if a.exclude_keys:
        sources.append(Path(a.exclude_keys))
    if a.audit_sample:
        sources.append(Path(a.audit_sample))
    excluded = set()
    for s in sources:
        if s.exists():
            excluded |= keys_in(s)

    y0, y1 = map(int, a.years.split("-"))
    idx = {(r["key"], r["file"]): r for r in map(json.loads, open(d / "mk" / "instruments" / "index.jsonl", encoding="utf-8"))
           if r["key"]}
    population = []
    with gzip.open(d / "mk" / "anomalies" / "units-snapshot.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            x = json.loads(line)
            r = idx.get((x["key"], x["file"]))
            if not r or not r["date"] or not (y0 <= int(r["date"][:4]) <= y1) or x["key"] in excluded:
                continue
            for kind, addr, s, e in x["units"]:
                if kind == "section":
                    population.append((x["key"], addr, x["file"], s, e, r["issue"], r["date"]))
    population.sort()
    rng = random.Random(a.seed)
    order = rng.sample(range(len(population)), len(population))
    seen, ident = set(), []
    for i in order:
        k, addr, file, s, e, issue, date = population[i]
        if k in seen:
            continue
        seen.add(k)
        body = (d / "mk" / "instruments" / file).read_bytes()[s:e]
        ident.append({"rank": len(ident) + 1, "key": k, "address": addr, "file": file, "start": s, "end": e,
                      "issue": issue, "date": date, "section_sha256": sha(body)})
        if len(ident) == a.n:
            break

    # the challenge suite: pattern-selected, disjoint from the reserve's instruments
    taken = {x["key"] for x in ident} | excluded
    rng2 = random.Random(a.seed + 1)
    shuffled = population[:]
    rng2.shuffle(shuffled)
    challenge, used = [], set()
    pats = {name: re.compile(p) for name, p in CHALLENGE.items()}
    counts = {name: 0 for name in CHALLENGE}
    for k, addr, file, s, e, issue, date in shuffled:
        if k in taken or k in used or all(c >= a.challenge for c in counts.values()):
            continue
        body = (d / "mk" / "instruments" / file).read_bytes()[s:e]
        text = body.decode("utf-8", "replace")
        for name, p in pats.items():
            if counts[name] < a.challenge and p.search(text):
                counts[name] += 1
                used.add(k)
                challenge.append({"pattern": name, "key": k, "address": addr, "file": file, "start": s, "end": e,
                                  "issue": issue, "date": date, "section_sha256": sha(body)})
                break

    def dump(name, obj):
        b = json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8") + b"\n"
        (out / name).write_bytes(b)
        return sha(b)

    manifest = {
        "drawn": "2026-12-15",
        "seed": a.seed,
        "years": a.years,
        "population_sections": len(population),
        "excluded_instruments": len(excluded),
        "excluded_keys_sha256": sha("\n".join(sorted(excluded)).encode()),
        "reserve_sections": len(ident),
        "identities_sha256": dump("identities.json", ident),
        "challenge_sections": len(challenge),
        "challenge_counts": counts,
        "challenge_sha256": dump("challenge.json", challenge),
        "stopping_rule": "label in rank order until >= 300 supported gold edits and >= 100 negative sections; "
                         "finish the section in hand",
        "note": "A2b reserve: unread. Not to be opened before the review of the A2b development results, "
                "the validator invariants and docs/design/a2b-reserve.md",
    }
    (out / "excluded-keys.txt").write_text("\n".join(sorted(excluded)) + "\n", encoding="utf-8")
    (out / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "note"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
