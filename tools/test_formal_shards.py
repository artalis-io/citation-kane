#!/usr/bin/env python3
"""Every registered C mutant runs exactly once in CI.

For each formal area that CI runs in mutant shards (`--mutant-shard K/N` in
.github/workflows/ci.yml):
- the shards use one N, and K takes each value 1..N exactly once;
- one other job runs the area's proofs with --no-mutants, and no other formal
  job runs the area with its mutants (the catch-all job must --skip it);
- the shards formal.py selects for the area's registered mutants
  (formal/<area>/checks.json) partition them: each index in exactly one shard.

Exits non-zero, naming the problem, otherwise. Run by `make check`.
"""
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from formal import shard_indices  # noqa: E402


def jobs(ci):
    """The formal matrix's argument strings."""
    return re.findall(r'^\s*-\s*\{name:\s*"[^"]*",\s*args:\s*"([^"]*)"\}', ci, re.M)


def check(ci, root=ROOT):
    errs = []
    args = jobs(ci)
    shards = {}
    for a in args:
        m = re.search(r"--mutant-shard (\d+)/(\d+)", a)
        if m:
            for area in re.findall(r"--area (\S+)", a):
                shards.setdefault(area, []).append((int(m.group(1)), int(m.group(2))))
    for area, ks in shards.items():
        ns = {n for _, n in ks}
        if len(ns) != 1:
            errs.append(f"{area}: shards disagree on N: {sorted(ns)}")
            continue
        n = ns.pop()
        c = Counter(k for k, _ in ks)
        if set(c) != set(range(1, n + 1)) or any(v != 1 for v in c.values()):
            errs.append(f"{area}: shard numbers {sorted(c.elements())} are not 1..{n} once each")
        proofs = [a for a in args if f"--area {area}" in a and "--mutant-shard" not in a]
        if len(proofs) != 1 or "--no-mutants" not in proofs[0]:
            errs.append(f"{area}: want exactly one proofs job with --no-mutants, got {proofs}")
        for a in args:
            if "--area" not in a and f"--skip {area}" not in a:
                errs.append(f"{area}: the catch-all job {a!r} does not skip it, so it would run its mutants again")
        spec = json.load(open(os.path.join(root, "formal", area, "checks.json"), encoding="utf-8"))
        count = len(spec.get("lean", {}).get("c_mutants", []))
        runs = Counter(i for k in range(1, n + 1) for i in shard_indices(count, k, n))
        if set(runs) != set(range(count)) or any(v != 1 for v in runs.values()):
            errs.append(f"{area}: the shards do not run each of its {count} mutants exactly once")
    return errs, shards


GOOD = ('- {name: "A", args: "--skip x"}\n- {name: "x", args: "--area x --no-mutants"}\n'
        '- {name: "x1", args: "--area x --mutant-shard 1/2"}\n- {name: "x2", args: "--area x --mutant-shard 2/2"}\n')
BAD = [GOOD.replace("2/2", "1/2"),          # a shard twice, one missing
       GOOD.replace(" --no-mutants", ""),   # the proofs job runs the mutants too
       GOOD.replace("--skip x", "--skip y")]  # the catch-all job runs them again


def main():
    ci = open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8").read()
    errs, shards = check(ci)
    # the checker's own controls: a correct matrix passes, each broken one fails
    for i, b in enumerate(BAD):
        if not _check_text(b):
            errs.append(f"self-test: broken matrix {i} was not rejected")
    if _check_text(GOOD):
        errs.append(f"self-test: the correct matrix was rejected: {_check_text(GOOD)}")
    if not shards:
        errs.append("no formal area runs in mutant shards")
    for e in errs:
        print("test_formal_shards:", e)
    if errs:
        sys.exit(1)
    print("test_formal_shards: pass:", ", ".join(f"{a} {len(k)} shards" for a, k in shards.items()))


def _check_text(text):
    """check() on a synthetic matrix, with a synthetic area x of 3 mutants."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "formal", "x"))
        with open(os.path.join(d, "formal", "x", "checks.json"), "w", encoding="utf-8") as f:
            json.dump({"lean": {"c_mutants": [{}, {}, {}]}}, f)
        return check(text, d)[0]


if __name__ == "__main__":
    main()
