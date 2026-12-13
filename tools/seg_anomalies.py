#!/usr/bin/env python3
"""Text conservation and structural anomalies over the archive (Q1).

Usage: seg_anomalies.py [--data DIR] [--dump build/segment-dump] [--jobs N]
                        [--out DIR] [--keys KEY ...] [--previous FILE]

For every instrument mk_instruments.py split (treaties and resolutions
excepted, as they are not segmented), runs the segmenter and checks:

Conservation. Every byte belongs to exactly one of:
- a provision: a section or an annex, with everything inside it;
- the head: heading, title and preamble, before the first provision;
- a structure heading: the text a part, chapter, title or subtitle opens
  with, before its first provision;
- a section title: up to four lines before a section, not ending a
  sentence (the Btk.'s unnumbered titles);
- the tail: signatures and notes after the last provision;
- a garbled page ("[[garbled page]]", an extraction failure);
- whitespace.
Anything else is "unclassified": text the segmenter dropped between two
provisions. Nothing disappears silently.

Anomalies:
- numbering: a section number that does not continue the last (gaps,
  repeats), ignoring inserted labels (12/A);
- duplicate addresses;
- long units: a paragraph or point over 20,000 bytes, a section over
  100,000 (a quote the segmenter failed to close swallows what follows);
- quotation marks: a provision whose opening and closing marks do not
  balance, after the multi-paragraph rule (a block quote opens every
  paragraph and closes once);
- unclassified text, as above, over 200 bytes;
- the segmenter's own warnings (quotes closed at the next section);
- changes between segmenter versions: with --previous, the units of every
  instrument are compared with an earlier run's snapshot.

Writes OUT/anomalies.jsonl (one line per instrument with any anomaly),
OUT/conservation.json (totals by class) and OUT/units-snapshot.jsonl.gz
(addresses and spans, for the next --previous). Default OUT:
DIR/mk/anomalies. Python standard library only.
"""
import argparse
import collections
import concurrent.futures as cf
import gzip
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROVISION = {"section", "annex"}
STRUCTURE = {"book", "part", "title", "chapter", "subtitle"}
LONG = {"paragraph": 20000, "point": 20000, "subpoint": 20000, "item": 20000, "section": 100000}
OPEN, CLOSE = "„", "”"
SECTION_NO = re.compile(r"^(\d+)$")


def quote_balance(text):
    """Opening minus closing marks, with a block quote's paragraph openers
    (a mark opening a line inside an open block) and stray marks (followed by
    a space) not counted."""
    depth, block = 0, False
    for line in text.split("\n"):
        for i, ch in enumerate(line):
            if ch == OPEN:
                if line[i + 1:i + 2] == " ":
                    continue
                at_start = line[:i].strip() == ""
                if depth > 0 and block and at_start:
                    continue
                if depth == 0:
                    block = at_start
                depth += 1
            elif ch == CLOSE and depth:
                depth -= 1
    return depth


def classify_gaps(b, units):
    """Partition the instrument's bytes: returns {class: bytes} and the
    unclassified regions."""
    n = len(b)
    prov = sorted((u["start"], u["end"]) for u in units if u["kind"] in PROVISION)
    struct_starts = sorted(u["start"] for u in units if u["kind"] in STRUCTURE)
    counts = collections.Counter()
    unclassified = []
    if not prov:
        counts["head"] += n
        return counts, unclassified
    # merge provision spans (annex lists nest)
    merged = []
    for s, e in prov:
        if merged and s < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    counts["provision"] = sum(e - s for s, e in merged)
    regions = [("head", 0, merged[0][0])]
    regions += [("between", merged[i][1], merged[i + 1][0]) for i in range(len(merged) - 1)]
    regions.append(("tail", merged[-1][1], n))
    for kind, s, e in regions:
        if e <= s:
            continue
        text = b[s:e].decode("utf-8", "replace")
        garbled = text.count("[[garbled page]]") * len("[[garbled page]]")
        counts["garbled"] += garbled
        rest = text.replace("[[garbled page]]", "")
        ws = sum(1 for ch in rest if ch.isspace())
        counts["whitespace"] += len(rest.encode("utf-8")) - len(rest.strip().encode("utf-8")) if rest.strip() else len(rest.encode("utf-8"))
        body = rest.strip()
        if not body:
            continue
        size = len(body.encode("utf-8"))
        if kind in ("head", "tail"):
            counts[kind] += size
            continue
        if any(s <= x < e for x in struct_starts):
            counts["structure heading"] += size
            continue
        lines = [l for l in body.split("\n") if l.strip()]
        if len(lines) <= 4 and not lines[-1].rstrip().endswith((".", ";", ":")):
            counts["section title"] += size
            continue
        counts["unclassified"] += size
        unclassified.append({"at": s, "bytes": size, "text": body[:160]})
        del ws
    return counts, unclassified


def check(job):
    key, path, dump = job
    b = Path(path).read_bytes()
    r = subprocess.run([dump, key, path], capture_output=True)
    units = [json.loads(l) for l in r.stdout.decode("utf-8").splitlines()]
    warnings = [w for w in r.stderr.decode("utf-8", "replace").splitlines() if w.strip()]
    counts, unclassified = classify_gaps(b, units)
    anomalies = []
    # numbering
    last = None
    for u in units:
        if u["kind"] != "section":
            continue
        m = SECTION_NO.match(u["label"])
        if not m:
            continue
        k = int(m.group(1))
        if last is not None and k != last + 1:
            anomalies.append({"kind": "numbering", "address": u["address"], "after": last})
        last = k
    # duplicates
    seen = collections.Counter(u["address"] for u in units)
    for a, c in seen.items():
        if c > 1:
            anomalies.append({"kind": "duplicate", "address": a, "count": c})
    # long units, quotes
    for u in units:
        size = u["end"] - u["start"]
        if size > LONG.get(u["kind"], 10 ** 9):
            anomalies.append({"kind": "long", "address": u["address"], "bytes": size})
        if u["kind"] in PROVISION:
            bal = quote_balance(b[u["start"]:u["end"]].decode("utf-8", "replace"))
            if bal:
                anomalies.append({"kind": "quotes", "address": u["address"], "open": bal})
    for g in unclassified:
        if g["bytes"] > 200:
            anomalies.append({"kind": "unclassified", **g})
    for w in warnings:
        anomalies.append({"kind": "segmenter", "message": w[:200]})
    snap = [(u["kind"], u["address"], u["start"], u["end"]) for u in units]
    return key, path, counts, anomalies, snap, hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--dump", default=str(ROOT / "build" / "segment-dump"))
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out")
    ap.add_argument("--keys", nargs="*")
    ap.add_argument("--previous", help="an earlier units-snapshot.jsonl.gz to diff against")
    a = ap.parse_args()
    d = Path(a.data) / "mk" / "instruments"
    out = Path(a.out) if a.out else Path(a.data) / "mk" / "anomalies"
    out.mkdir(parents=True, exist_ok=True)
    recs = [r for r in map(json.loads, open(d / "index.jsonl", encoding="utf-8"))
            if r["key"] and r["key"].startswith(("TV/", "R/")) and not r.get("treaty")]
    if a.keys:
        recs = [r for r in recs if r["key"] in set(a.keys)]
    prev = {}
    if a.previous:
        with gzip.open(a.previous, "rt", encoding="utf-8") as f:
            for l in f:
                x = json.loads(l)
                prev[(x["key"], x["file"])] = (x["sha256"], [tuple(u) for u in x["units"]])
    jobs = [(r["key"], str(d / r["file"]), a.dump) for r in recs]
    totals = collections.Counter()
    kinds = collections.Counter()
    affected = 0
    changed = []
    with cf.ThreadPoolExecutor(a.jobs) as ex, open(out / "anomalies.jsonl", "w", encoding="utf-8") as fa, \
            gzip.open(out / "units-snapshot.jsonl.gz", "wt", encoding="utf-8") as fs:
        for key, path, counts, anomalies, snap, sha in ex.map(check, jobs):
            file = str(Path(path).relative_to(d))
            totals.update(counts)
            if (key, file) in prev:
                psha, punits = prev[(key, file)]
                if psha == sha and punits != snap:
                    gone, new = set(punits) - set(snap), set(snap) - set(punits)
                    anomalies.append({"kind": "changed", "removed": len(gone), "added": len(new)})
                    changed.append(key)
            fs.write(json.dumps({"key": key, "file": file, "sha256": sha, "units": snap}, ensure_ascii=False) + "\n")
            if anomalies:
                affected += 1
                kinds.update(x["kind"] for x in anomalies)
                fa.write(json.dumps({"key": key, "file": file, "anomalies": anomalies}, ensure_ascii=False) + "\n")
    allb = sum(totals.values())
    summary = {"instruments": len(jobs), "bytes": allb, "by_class": dict(totals),
               "share": {k: round(v / allb, 6) for k, v in totals.items()} if allb else {},
               "instruments_with_anomalies": affected, "anomalies": dict(kinds),
               "changed_since_previous": len(changed)}
    (out / "conservation.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
