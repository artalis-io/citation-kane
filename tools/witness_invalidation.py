#!/usr/bin/env python3
"""Witness invalidation on the corpus (A2c.5 stage 3, design § 4E).

Usage: witness_invalidation.py --views DIR --witness DIR [--v1 DIR] [--sample N] [--out FILE]

For a seeded sample of instruments (views from tools/view_run.py; version-2 witnesses from
tools/identity_witness.py --v2 in --witness), each is qualified under policy 2
(amend-dump --region) five times:

  as issued              the witnesses and the expected partitions as issued
  version-1 witnesses    the baseline's witnesses (--v1, eval/a2c-corpus/witness-step4c):
                         every record must fall to structural with Q_WITNESS_VERSION
  targets re-segmented   every other issue's expected partition digest changed: every record
                         with an index-confirmed target must fall with Q_WITNESS_PARTITION
  own issue re-segmented the witnesses' own partition digest changed: every witnessed record
                         must fall with Q_WITNESS_PARTITION
  interval moved         the witnesses' interval shifted by one byte: Q_WITNESS_INTERVAL

A record that keeps a level above structural after any change is a violation. Exits 1 on a
violation. Python standard library only.
"""
import argparse
import collections
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AMEND = ROOT / "build" / "amend-dump"
WITNESS_VERSION, WITNESS_PARTITION, WITNESS_INTERVAL = 1 << 11, 1 << 12, 1 << 13


def run(row, wit_file, index_digest, partitions):
    args = [str(AMEND), "--region", str(row["region"]), "--source", str(row.get("source_receipt", 0)),
            "--partitions", str(partitions), row["key"], row["date"], row["issue_text"]]
    if wit_file:
        args += [str(wit_file), index_digest]
    out = subprocess.run(args, capture_output=True, check=True).stdout.decode("utf-8", errors="replace")
    return [json.loads(l) for l in out.splitlines() if '"operation"' in l]


def rewrite(path, out, fn):
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    out.write_text("\n".join(fn(l.split(" ")) for l in lines) + "\n", encoding="utf-8")


def flip(h):
    return h if h == "-" else ("0" if h[0] != "0" else "1") + h[1:]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--views", required=True)
    ap.add_argument("--witness", required=True)
    ap.add_argument("--v1", default=os.path.expanduser("~/artalis.io/data/citation-kane/eval/a2c-corpus/witness-step4c"))
    ap.add_argument("--sample", type=int, default=200)
    ap.add_argument("--seed", type=int, default=20261216)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    wd = Path(a.witness)
    index_digest = (wd / "index.sha256").read_text().strip()
    v1_digest = (Path(a.v1) / "index.sha256").read_text().strip()
    rows = [json.loads(l) for l in open(Path(a.views) / "mk/instruments/index.jsonl", encoding="utf-8")]
    rows = [r for r in rows if r.get("file") and (wd / (r["file"].replace("/", "__") + ".wit")).exists()]
    rnd = random.Random(a.seed)
    sample = rnd.sample(rows, min(a.sample, len(rows)))
    # the baseline's witness files are named by the splitter's files: by key
    base_by_key = {}
    for line in open(Path(os.path.expanduser("~/artalis.io/data/citation-kane/mk/instruments/index.jsonl")),
                     encoding="utf-8"):
        r = json.loads(line)
        if r.get("key"):
            base_by_key.setdefault(r["key"], r["file"])
    report, violations = collections.Counter(), []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        parts = wd / "partitions.txt"
        flipped = tmp / "partitions-flipped.txt"
        for r in sample:
            wit = wd / (r["file"].replace("/", "__") + ".wit")
            # targets re-segmented: every issue's digest but this instrument's own changes
            rewrite(parts, flipped, lambda f: f[0] + " sha256:" + flip(f[1][7:]) if f[0] != r["issue"] else " ".join(f))
            own_moved, interval_moved = tmp / "own.wit", tmp / "interval.wit"
            # W2 fields: 12 = partition, 13/14 = region start/end
            rewrite(wit, own_moved, lambda f: " ".join(f[:12] + [flip(f[12])] + f[13:]))
            rewrite(wit, interval_moved, lambda f: " ".join(f[:14] + [str(int(f[14]) + 1)] + f[15:]))
            issued = run(r, wit, index_digest, parts)
            # each witnessed record's target issues, from its witness (fields after the 16th,
            # five per target: key, evidence, issue, partition, reference)
            tissues = {}
            for line in wit.read_text(encoding="utf-8").splitlines():
                f = line.split(" ")
                n = int(f[15])
                tissues[f[-1]] = {f[16 + 5 * k + 2] for k in range(n)} - {"-"}
            v1f = Path(a.v1) / (base_by_key.get(r["key"], "").replace("/", "__") + ".wit")
            cases = {
                "version-1 witnesses": (run(r, v1f if v1f.exists() else None, v1_digest, parts), WITNESS_VERSION, None),
                "targets re-segmented": (run(r, wit, index_digest, flipped), WITNESS_PARTITION, "target"),
                "own issue re-segmented": (run(r, own_moved, index_digest, parts), WITNESS_PARTITION, None),
                "interval moved": (run(r, interval_moved, index_digest, parts), WITNESS_INTERVAL, None),
            }
            for x in issued:
                report["records"] += 1
                report["issued:" + x["qualification"]["level"]] += 1
            for name, (recs, bit, only) in cases.items():
                for x, y in zip(issued, recs):
                    if x["qualification"]["level"] in ("refused", "structurally_verified"):
                        continue  # nothing to lose
                    if only == "target" and not (tissues.get(x["ids"]["record"], set()) - {r["issue"]}):
                        # every confirmed target lies in the instrument's own issue, whose digest
                        # was not changed: the record must keep its level
                        same = y["qualification"]["level"] == x["qualification"]["level"]
                        report[f"{name}: {'kept' if same else 'CHANGED'} (no target in another issue)"] += 1
                        if not same:
                            violations.append({"key": r["key"], "case": name, "carrier": y["carrier"]})
                        continue
                    lv = y["qualification"]["level"]
                    if lv == "structurally_verified" and y["qualification"]["reasons"] & bit:
                        report[f"{name}: invalidated"] += 1
                    elif name == "version-1 witnesses" and lv == "structurally_verified" and \
                            y["qualification"]["reasons"] & 1:
                        report[f"{name}: invalidated (no version-1 witness for it)"] += 1
                    else:
                        report[f"{name}: KEPT {lv}"] += 1
                        violations.append({"key": r["key"], "case": name, "carrier": y["carrier"], "level": lv,
                                           "reasons": y["qualification"]["reasons"]})
    rep = {"version": "cik-witness-invalidation/1", "sample": len(sample), "report": dict(sorted(report.items())),
           "violations": violations[:50], "violation_count": len(violations)}
    out = Path(a.out) if a.out else wd.parent / "witness-invalidation.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep["report"], ensure_ascii=False, indent=1))
    print(f"witness_invalidation: {len(violations)} violations")
    sys.exit(1 if violations else 0)


if __name__ == "__main__":
    main()
