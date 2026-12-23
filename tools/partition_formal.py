#!/usr/bin/env python3
"""The corpus's partitions against the Lean model's invariants (A2c.5 stage 4).

Usage: partition_formal.py [--data DIR] [--partitions FILE] [--lean LEAN] [--out FILE]

Every issue's partition (default eval/a2c5/ingest/partitions.jsonl, written by
build/ingest-dump) becomes a row of formal/ingest's kind 3 (the text's length, its line
starts as the view reads them, the regions with class, evidence, why and key), and
formal/ingest/IngestRun.lean checks each with `checkRow`, that is `partWf`: the regions tile
the text, each class carries its evidence, every boundary is a line start. The rows are
streamed to `lean --run` (CIK_LEAN, or --lean); IngestDefs.olean is built in a temporary
directory. Writes OUT (default eval/a2c5/stage4/partition-formal.json): the issues, regions
and the run's verdict. The texts never leave the data directory. Python standard library
only.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLASS = {"instrument": 1, "contents": 2, "part": 3, "furniture": 4, "editorial": 5, "other": 6,
         "unresolved": 7}


def line_starts(b):
    out, i, n = [0], 0, len(b)
    while i < n:
        c = b[i]
        if c == 13 and i + 1 < n and b[i + 1] == 10:
            out.append(i + 2)
            i += 2
            continue
        if c in (10, 13, 12):
            out.append(i + 1)
        i += 1
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--partitions", default=None)
    ap.add_argument("--lean", default=os.environ.get("CIK_LEAN", "lean"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    data = Path(a.data)
    parts = Path(a.partitions) if a.partitions else data / "eval" / "a2c5" / "ingest" / "partitions.jsonl"
    out = Path(a.out) if a.out else data / "eval" / "a2c5" / "stage4" / "partition-formal.json"
    d = ROOT / "formal" / "ingest"
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([a.lean, "-s", "65536", "-o", str(Path(tmp) / "IngestDefs.olean"), "IngestDefs.lean"],
                           cwd=d, capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            sys.exit(f"partition_formal: IngestDefs.lean does not build:\n{r.stdout}{r.stderr}")
        rows = Path(tmp) / "rows.txt"
        issues = regions = 0
        with open(rows, "w") as f:
            for line in open(parts, encoding="utf-8"):
                x = json.loads(line)
                b = Path(x["file"]).read_bytes()
                if len(b) != x["len"]:
                    sys.exit(f"partition_formal: {x['file']} is {len(b)} bytes, the partition {x['len']}")
                st = line_starts(b)
                nums = [3, len(b), len(st), *st, 0, len(x["regions"])]
                for g in x["regions"]:
                    nums += [g[0], g[1], CLASS[g[2]], g[4], g[5], 1 if g[3] else 0]
                f.write(" ".join(map(str, nums)) + "\n")
                issues += 1
                regions += len(x["regions"])
        with open(rows) as fin:
            r = subprocess.run([a.lean, "--run", "IngestRun.lean"], stdin=fin, cwd=d, capture_output=True,
                               text=True, encoding="utf-8", env=dict(os.environ, LEAN_PATH=tmp))
    verdict = r.stdout.strip().splitlines()
    rep = {"version": "cik-partition-formal/1", "partitions": str(parts), "issues": issues, "regions": regions,
           "lean": verdict, "ok": r.returncode == 0}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=1))
    sys.exit(0 if r.returncode == 0 else 1)


if __name__ == "__main__":
    main()
