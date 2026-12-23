#!/usr/bin/env python3
"""The reproducibility manifest of a frozen pipeline (A2b and after).

Usage: freeze_manifest.py --freeze NAME --ci RUN_ID [--data DIR] --out FILE

Hashes (SHA-256) every component the evaluation depends on, at the current
commit, which must be clean: the library sources and headers, the command
line, the dump and test harnesses, the scorer and measurement tools, the
schema and design documents, the gold, the formal areas, the corpus (index,
and every instrument text, aggregated), and the reserve: its identities,
challenge suite, exclusions, and the partial-commencement challenge files.
The reserve's files are hashed, never read for content. Records the CI run of
the exact commit. Python standard library only.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

COMPONENTS = {
    "library": ["src/core/foundation.c", "src/core/internal.h", "src/scan/abbrev.c", "src/scan/abbrev.h",
                "src/scan/abbrev_builtin.h", "src/scan/scan.c", "src/check/check.c", "src/segment/segment.c",
                "src/segment/segment.h", "src/quote/quote.c", "src/quote/quote.h", "src/accept/accept.c",
                "src/accept/accept.h", "src/amend/amend.c", "src/amend/amend.h", "include/cik.h"],
    "cli": ["cli/cik_scan.c", "cli/file_source.c", "cli/file_source.h"],
    "build": ["Makefile", "VERSION", "mk/toolchain.mk"],
    "harnesses": ["test/amend_dump.c", "test/quote_dump.c", "test/segment_dump.c"],
    "tests": ["test/test_accept.c", "test/test_amend.c", "test/test_overflow.c", "tools/accept_mutants.py",
              "tools/amend_mutants.py"],
    "scorer_and_measures": ["tools/amend_score.py", "tools/a2b_measure.py", "tools/amend_predict.py",
                            "tools/reserve_eval.py", "tools/reserve_b_sample.py", "tools/find_amendments.py",
                            "tools/finder_diff.py"],
    "schema_and_design": ["docs/gold-amendments.md", "docs/gold-format.md", "docs/design/a2b-acceptance.md",
                          "docs/design/a2b-reserve.md", "docs/design/v2-amendments.md"],
    "gold": ["test/gold/amendments.jsonl", "test/gold/corrections.jsonl", "test/gold/court-events.jsonl",
             "test/gold/segments.jsonl", "test/finder/explained-2026-12-15.jsonl"],
    "formal": ["formal/accept/Accept.lean", "formal/accept/AcceptData.lean", "formal/accept/driver.c",
               "formal/accept/harness.c", "formal/accept/checks.json", "formal/accept/source-map.json",
               "formal/text/source-map.json", "formal/quote/source-map.json", "formal/table/source-map.json",
               "formal/tools.json"],
}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--freeze", required=True)
    ap.add_argument("--ci", required=True, help="the CI run id that passed on this exact commit")
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("freeze_manifest: the working tree has changes; freeze a clean commit")
    d = Path(a.data)
    m = {"freeze": a.freeze, "commit": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
         "ci_run": a.ci, "components": {}}
    for group, files in COMPONENTS.items():
        m["components"][group] = {f: sha(ROOT / f) for f in files if (ROOT / f).exists()}
    # the corpus: the index, and every instrument text (aggregated over "file sha" lines, sorted)
    idx = d / "mk/instruments/index.jsonl"
    files = sorted({r["file"] for r in map(json.loads, open(idx, encoding="utf-8")) if r.get("file")})
    agg = hashlib.sha256()
    for f in files:
        agg.update(f"{f} {sha(d / 'mk/instruments' / f)}\n".encode())
    m["corpus"] = {"instruments_index_sha256": sha(idx), "instrument_texts": len(files),
                   "instrument_texts_aggregate_sha256": agg.hexdigest()}
    m["reserve_a2b"] = {p.name: sha(p) for p in sorted((d / "eval/reserve-a2b").iterdir()) if p.is_file()}
    part = d / "eval/reserve-a2b-partial"
    m["challenge_partial_commencement"] = {str(p.relative_to(part)): sha(p) for p in sorted(part.rglob("*"))
                                           if p.is_file()}
    m["regression_suite"] = {p: sha(d / "eval/reserve-a2" / p) for p in
                             ("identities.json", "disjoint-ranks.json", "labels-final.jsonl",
                              "labels-final-alt-old-text.jsonl")}
    Path(a.out).write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"freeze_manifest: {sum(len(v) for v in m['components'].values())} components, "
          f"{len(files)} corpus texts, {len(m['reserve_a2b'])} reserve files, "
          f"{len(m['challenge_partial_commencement'])} challenge files -> {a.out}")


if __name__ == "__main__":
    main()
