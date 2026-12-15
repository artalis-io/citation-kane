#!/usr/bin/env python3
"""The identity-witness provider for the corpus (A2c step 4; assurance item I).

Usage: identity_witness.py --run RUN_DIR --out DIR [--data DIR]

Reads the instrument index (mk/instruments/index.jsonl) and a corpus run made without
witnesses (tools/corpus_run.py: each record carries its identities, "ids"), and writes,
per text file, the witnesses of its accepted records (DIR/<file>.wit, amend-dump's
witness format) and DIR/index.sha256, the SHA-256 of the index file the witnesses were
issued against. The library re-derives every record's digest and accepts a witness only
for the exact record, text, place, instrument and index it names (src/qualify).

The provider's trusted responsibilities, which the library cannot check:
  own key      the key the index gives the text names exactly one instrument: UNIQUE;
               a key two distinct instruments share (tools/index_check.py,
               collision_distinct) is AMBIGUOUS; a republication of one instrument (the
               same heading twice) is UNIQUE
  own date     the index date agrees with the text's own heading (index_check: date)
  targets      each target's instrument key: UNIQUE in the index; AMBIGUOUS when shared;
               OUTSIDE when the index cannot hold it (an EU act, the Fundamental Law, a
               year before the index's complete coverage, or in the partly covered year
               a number below the lowest the index holds for its kind and issuer);
               UNKNOWN when it should be in the index and is not
Python standard library only.
"""
import argparse
import collections
import hashlib
import json
import os
import re
from pathlib import Path

ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
MONTHS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]


def heading_date(heading):
    """the (month, day) a decree's or resolution's heading prints, or None"""
    m = re.search(r"\d+/\d{4}\.\s*\(([IVX]+)\.\s*(\d{1,2})\.\)", heading or "")
    if not m or m.group(1) not in MONTHS:
        return None
    return MONTHS.index(m.group(1)) + 1, int(m.group(2))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    a = ap.parse_args()
    d = Path(a.data)
    index_path = d / "mk/instruments/index.jsonl"
    digest = hashlib.sha256(index_path.read_bytes()).hexdigest()
    idx = [json.loads(l) for l in open(index_path, encoding="utf-8")]
    idx = [r for r in idx if r.get("key")]
    by_key = collections.defaultdict(list)
    for r in idx:
        by_key[r["key"]].append(r)
    # the index's complete coverage: the first year whose gazette issues run from 1 without a
    # gap; before it, a year covered only from some issue on. A key of an earlier year, or one
    # numbered below the lowest number the index holds for its year, kind and issuer (published
    # before coverage began), is OUTSIDE; a key the index should hold and does not is UNKNOWN.
    issues = collections.defaultdict(set)
    for r in idx:
        m = re.match(r"^(\d{4})-(\d+)$", str(r.get("issue", "")))
        if m:
            issues[int(m.group(1))].add(int(m.group(2)))
    complete = sorted(y for y, s in issues.items() if s and min(s) == 1 and len(s) == max(s))
    first_full = complete[0] if complete else min(issues)
    lowest = {}
    for r in idx:
        p = r["key"].split("/")
        if len(p) >= 3 and p[1].isdigit():
            g = (p[0], p[1], p[2] if len(p) == 4 else "")
            try:
                num = int(p[-1])
            except ValueError:
                continue
            lowest[g] = min(lowest.get(g, num), num)

    def own_status(key):
        rs = by_key.get(key, [])
        if not rs:
            return 0  # UNKNOWN
        heads = {" ".join((r.get("heading") or "").split()) for r in rs}
        return 1 if len(heads) == 1 else 2  # UNIQUE (one, or one republished) / AMBIGUOUS

    def target_status(key):
        if key in by_key:
            return own_status(key)
        m = re.match(r"^(TV|R|H)/(\d{4})/", key)
        if not m or int(m.group(2)) < first_full - 1:
            return 3  # OUTSIDE: EU, ALAPTV, or before the index's coverage
        p = key.split("/")
        g = (p[0], p[1], p[2] if len(p) == 4 else "")
        try:
            num = int(p[-1])
        except ValueError:
            return 0
        if int(p[1]) < first_full and (g not in lowest or num < lowest[g]):
            return 3  # OUTSIDE: published before the partly covered year's coverage began
        return 0  # UNKNOWN: should be in the index and is not

    def date_agrees(r):
        hd = heading_date(r.get("heading"))
        if not hd:
            return 1
        return 1 if (int(r["date"][5:7]), int(r["date"][8:10])) == hd else 0

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.sha256").write_text(digest + "\n")
    by_file = {r["file"]: r for r in idx}
    counts = collections.Counter()
    files = collections.defaultdict(list)
    for line in open(Path(a.run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" not in x or x.get("support") != "supported" or "ids" not in x:
            continue
        r = by_file[x["file"]]
        ids = x["ids"]
        tkeys = [(t if isinstance(t, str) else t["from"]).split(" ")[0] for t in x.get("targets") or []]
        ts = [target_status(k) for k in tkeys]
        own = own_status(r["key"])
        da = date_agrees(r)
        counts["witnesses"] += 1
        counts[f"own:{own}"] += 1
        counts[f"date:{da}"] += 1
        for s in ts:
            counts[f"target:{s}"] += 1
        files[x["file"]].append(" ".join(
            ["W", ids["text"], str(ids["span"][0]), str(ids["span"][1]), str(ids["group"]), str(ids["member"]),
             r["key"], str(own), str(da), digest, str(len(tkeys))] +
            [f"{k} {s}" for k, s in zip(tkeys, ts)] + [ids["record"]]))
    for f, lines in files.items():
        p = out / (f.replace("/", "__") + ".wit")
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"index_sha256": digest, "files": len(files), **counts}))


if __name__ == "__main__":
    main()
