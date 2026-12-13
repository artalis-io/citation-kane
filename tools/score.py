#!/usr/bin/env python3
"""Score the scanner on gold sets (design § 10).

Usage: score.py --scanner build/csw-scan [--level instrument|full] [--show N] GOLD.jsonl ...

Runs every record of each gold file through `csw-scan --frames` (one process
per file) and compares its citations with the gold. A record's
context.abbreviations replace the abbreviation table for that record.

--level full (from C2; the 0.1.0 gates): a reported citation matches a gold one when
  the byte spans are identical. Span precision and recall; resolution
  accuracy over matched citations (status and targets or alternatives equal);
  wrong confident answers: reported `resolved` with a target that differs
  from the gold, or `resolved` where the gold is partial or ambiguous, or a
  resolved report that matches no gold citation.

--level instrument (milestone C1, which found instrument identifiers only):
  a report matches a gold citation when its span lies inside the gold span
  and the instrument of one of its addresses is one of the gold's. Recall over gold
  citations with a known instrument; precision over reports; wrong confident
  answers: reports inside a gold span naming an instrument the gold does not.

Python standard library only.
"""

import argparse
import json
import subprocess
import sys


def instruments(cit):
    keys = set()
    groups = cit.get("alternatives") or [cit.get("targets") or []]
    for group in groups:
        for t in group:
            for v in t.values():
                k = v.split(" ", 1)[0]
                if k != "?":
                    keys.add(k)
    return keys


def report_instruments(r):
    return {t.get("addr", t.get("from")).split(" ", 1)[0] for t in r["targets"]} - {"?"}


def run(scanner, records):
    payload = bytearray()
    for r in records:
        raw = r["text"].encode("utf-8")
        ctx = r["context"]
        abbrs = ctx.get("abbreviations") or {}
        payload += (f"{len(raw)} {ctx.get('date') or '-'} {ctx.get('instrument') or '-'} "
                    f"{len(abbrs)}\n").encode()
        for a, k in abbrs.items():   # replaces the table for this record (gold format)
            payload += f"{a}\t{k}\n".encode()
        payload += raw
    p = subprocess.run([scanner, "--frames"], input=bytes(payload), capture_output=True)
    if p.returncode != 0:
        sys.exit(f"{scanner} failed: {p.stderr.decode(errors='replace')}")
    out = [json.loads(line)["citations"] for line in p.stdout.decode().splitlines()]
    if len(out) != len(records):
        sys.exit(f"{scanner} returned {len(out)} results for {len(records)} records")
    return out


def targets_key(c):
    if c.get("status") == "ambiguous":
        return ("ambiguous", sorted(json.dumps(g, sort_keys=True) for g in c.get("alternatives", [])))
    return (c.get("status"), [json.dumps(t, sort_keys=True) for t in c.get("targets", [])])


def score_full(records, reports, show):
    gold_n = rep_n = matched = accurate = wrong = 0
    notes = []
    for rec, rep in zip(records, reports):
        gold = {(c["start"], c["end"]): c for c in rec["citations"]}
        gold_n += len(gold)
        rep_n += len(rep)
        for c in rep:
            g = gold.get((c["start"], c["end"]))
            if g is None:
                if c["status"] == "resolved":
                    wrong += 1
                    notes.append(f"{rec['id']}: unmatched resolved {c}")
                continue
            matched += 1
            if targets_key(c) == targets_key(g):
                accurate += 1
            elif c["status"] == "resolved":
                wrong += 1
                notes.append(f"{rec['id']}: wrong {c} for gold {g}")
    return {"gold": gold_n, "reported": rep_n, "matched": matched,
            "span_precision": matched / rep_n if rep_n else 1.0,
            "span_recall": matched / gold_n if gold_n else 1.0,
            "resolution_accuracy": accurate / matched if matched else 1.0,
            "wrong_confident": wrong}, notes[:show]


def score_instrument(records, reports, show):
    gold_n = found = rep_n = tp = wrong = 0
    notes = []
    for rec, rep in zip(records, reports):
        golds = [(c, instruments(c)) for c in rec["citations"]]
        for c, keys in golds:
            if not keys:
                continue
            gold_n += 1
            hit = any(c["start"] <= r["start"] and r["end"] <= c["end"] and
                      report_instruments(r) & keys for r in rep)
            if hit:
                found += 1
            elif show:
                b = rec["text"].encode()
                notes.append(f"{rec['id']}: missed {sorted(keys)} in "
                             f"{b[c['start']:c['end']].decode()!r}")
        for r in rep:
            rep_n += 1
            addrs = report_instruments(r)
            inside = [(c, keys) for c, keys in golds
                      if c["start"] <= r["start"] and r["end"] <= c["end"]]
            if any(addrs & keys for _, keys in inside):
                tp += 1
                continue
            b = rec["text"].encode()
            span = b[r["start"]:r["end"]].decode(errors="replace")
            if inside and any(keys for _, keys in inside) and r["status"] == "resolved":
                wrong += 1
                notes.append(f"{rec['id']}: WRONG {sorted(addrs)} for {span!r}")
            else:
                notes.append(f"{rec['id']}: extra {sorted(addrs) or r['status']} for {span!r}")
    return {"gold_with_instrument": gold_n, "found": found,
            "instrument_recall": found / gold_n if gold_n else 1.0,
            "reported": rep_n, "instrument_precision": tp / rep_n if rep_n else 1.0,
            "wrong_confident": wrong}, notes[:show]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scanner", required=True)
    ap.add_argument("--level", choices=["instrument", "full"], default="full")
    ap.add_argument("--show", type=int, default=0, help="print up to N misses and extras per set")
    ap.add_argument("gold", nargs="+")
    a = ap.parse_args()
    wrong_total = 0
    for path in a.gold:
        records = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
        reports = run(a.scanner, records)
        fn = score_full if a.level == "full" else score_instrument
        result, notes = fn(records, reports, a.show)
        wrong_total += result["wrong_confident"]
        print(f"{path}: " + ", ".join(f"{k} {v:.3f}" if isinstance(v, float) else f"{k} {v}"
                                      for k, v in result.items()))
        for n in notes:
            print("   ", n)
    sys.exit(1 if wrong_total else 0)


if __name__ == "__main__":
    main()
