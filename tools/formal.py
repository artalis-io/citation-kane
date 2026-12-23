#!/usr/bin/env python3
"""Run the formal checks in formal/ (make formal-check).

Usage: formal.py [--area A ...] [--skip A ...] [--only CHECK] [--review]
                 [--no-mutants | --mutant-shard K/N] [--rss-mb MB] [--timeout S]
       formal.py --fetch DIR      download the pinned Lean and print CIK_LEAN=...

Each directory of formal/ is an area (formal/README.md) with:
- source-map.json: the reviewed SHA-256 of every C file the area's models
  and harnesses stand for. A changed file fails the run until someone
  reviews the area against the new code and runs --review;
- checks.json: its CBMC checks (`cbmc`: a function of harness.c and its loop
  bound, optionally a longer time limit `timeout` in seconds), and optionally
  its Lean model (`lean`: the driver that exports
  tables from the real C functions, with the library sources it links (`sources`),
  the data file it writes, the main file,
  the theorems it must prove, those that must use no axioms at all, and C
  mutants: one-line edits of the library that must make a named theorem fail).

CBMC runs every check with bounds, pointer, pointer-overflow, signed-overflow,
shift, division and pointer-primitive checks and unwinding assertions, so a
bound that is too small fails instead of passing silently.
CIK_CBMC_NO_BUILTIN replaces the 347-entry built-in abbreviation table with
one entry: no harness reads it, and its hundreds of objects slow every
pointer check.

Lean: the driver, which includes the library sources it exports, is
compiled and run; its output must
equal the committed data file (so the C cannot drift from the proofs), and
the data and main files must check with the pinned Lean (CIK_LEAN, or
`lean` on PATH) with a 64 MiB stack. Every listed theorem must appear in the
main or data file, and each `axiom_free` theorem (the tables, proved by
`decide`) must depend on no axioms. Each C mutant is applied to a copy of
the sources; the driver is rebuilt from it, the table regenerated, and Lean
must then fail with an error in the named theorem, which shows the proof
depends on that piece of C (--no-mutants skips them; --mutant-shard K/N runs
only the mutants whose index is K-1 modulo N and no other check, so the N
shards together run each mutant exactly once).

Jobs run one at a time. Each is killed when its resident memory passes
--rss-mb (default 6144) or it runs longer than --timeout seconds (default
1800); macOS ignores address-space limits, so the cap is enforced by polling.
Adapted from Xlm Rose tools/formal.py (see PROVENANCE.md). Python standard
library only.
"""
import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORMAL = ROOT / "formal"
CBMC_FLAGS = ["--bounds-check", "--pointer-check", "--pointer-overflow-check",
              "--signed-overflow-check", "--undefined-shift-check", "--div-by-zero-check",
              "--pointer-primitive-check", "--unwinding-assertions", "--object-bits", "12"]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rss_mb(pid):
    out = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout
    return int(out.strip() or 0) // 1024


def capped(cmd, cap, timeout, cwd=None, env=None):
    """Runs cmd under the caps; returns (exit code or None if killed, output, seconds, peak MB)."""
    start = time.time()
    # Output goes to a file: a pipe read only after exit fills up and blocks the job.
    with tempfile.TemporaryFile(mode="w+") as log:
        p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, text=True, cwd=cwd, env=env)
        peak = 0
        while p.poll() is None:
            peak = max(peak, rss_mb(p.pid))
            if peak > cap or time.time() - start > timeout:
                p.kill()
                p.wait()
                return None, f"killed (rss {peak} MB, {time.time() - start:.0f} s)", time.time() - start, peak
            time.sleep(0.2)
        log.seek(0)
        return p.returncode, log.read(), time.time() - start, peak


def areas():
    return sorted(d.name for d in FORMAL.iterdir() if (d / "checks.json").exists())


def source_map(area, review):
    path = FORMAL / area / "source-map.json"
    sm = json.loads(path.read_text(encoding="utf-8"))
    stale = [f for f, h in sm["files"].items() if sha256(ROOT / f) != h]
    if stale and review:
        sm["files"] = {f: sha256(ROOT / f) for f in sm["files"]}
        path.write_text(json.dumps(sm, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"formal {area}: source map updated after review: {', '.join(stale)}")
        return True
    for f in stale:
        print(f"formal {area}: {f} changed since the area was reviewed; review "
              f"formal/{area} against it, then run tools/formal.py --review")
    return not stale


def run_cbmc(area, check, a):
    if a.only and check["function"] != a.only:
        return True
    cmd = ["cbmc", str(FORMAL / area / "harness.c"), "--function", check["function"],
           "-I", str(ROOT / "include"), "-D", 'CIK_VERSION_STRING="formal"',
           "-D", "CIK_CBMC_NO_BUILTIN", "--unwind", str(check["unwind"]), *CBMC_FLAGS]
    # a check may carry its own longer time limit (`timeout`, seconds); never a shorter one
    code, out, secs, peak = capped(cmd, a.rss_mb, max(a.timeout, check.get("timeout", 0)))
    ok = code == 0 and "VERIFICATION SUCCESSFUL" in out
    summary = next((l.strip() for l in out.splitlines() if " of " in l and "failed" in l), "")
    info = out if code is None else f"{secs:.1f} s, peak {peak} MB, {summary}"
    print(f"formal {area}: cbmc {check['function']}: {'pass' if ok else 'FAIL'} ({info})", flush=True)
    if not ok and code is not None:
        print("\n".join(l for l in out.splitlines() if "FAILURE" in l or "error" in l.lower())[:4000])
    return ok


def lean_binary():
    lean = os.environ.get("CIK_LEAN", "lean")
    try:
        v = subprocess.run([lean, "--version"], capture_output=True, text=True).stdout
    except OSError:
        sys.exit(f"formal: Lean not found ({lean}); set CIK_LEAN or run tools/formal.py --fetch DIR")
    want = json.loads((FORMAL / "tools.json").read_text())["lean"]["version"]
    if f"version {want}" not in v:
        sys.exit(f"formal: Lean {want} is required, found: {v.strip()}")
    return lean


def mutant_tree(tmp, edit):
    """A copy of src/, include/ and formal/ under tmp with one edit applied."""
    import shutil
    for d in ("src", "include", "formal"):
        shutil.copytree(ROOT / d, Path(tmp) / d)
    f = Path(tmp) / edit["file"]
    text = f.read_text(encoding="utf-8")
    if text.count(edit["from"]) != 1:
        sys.exit(f"formal: mutant edit not found exactly once in {edit['file']}: {edit['from']!r}")
    f.write_text(text.replace(edit["from"], edit["to"]), encoding="utf-8")
    return Path(tmp)


def failing_theorems(main, log):
    """The theorems enclosing the error lines Lean reported for main."""
    decls = [(i + 1, line.split()[1]) for i, line in enumerate(main.read_text(encoding="utf-8").splitlines())
             if line.startswith("theorem ")]
    names = set()
    for line in log.splitlines():
        parts = line.split(":")
        if len(parts) > 3 and parts[0].endswith(main.name) and parts[1].isdigit() and "error" in parts[3]:
            at = int(parts[1])
            names.update(n for ln, n in decls if ln <= at and not any(ln < l2 <= at for l2, _ in decls))
    return sorted(names)


def build_driver(root, d, spec, exe):
    """Compiles the area's driver, which includes the library sources it exports from (their
    functions are static), with the library sources the spec lists under `sources` (other
    translation units, such as the scanner a partition needs). Returns the compiler's result."""
    cc = os.environ.get("CC", "cc")
    extra = [str(Path(root) / f) for f in spec.get("sources", [])]
    return subprocess.run([cc, "-std=c11", "-O1", "-I", str(Path(root) / "include"),
                           "-DCIK_VERSION_STRING=\"formal\"", str(d / spec["driver"]), *extra, "-o", str(exe)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def run_mutants(area, spec, a, lean):
    """Each C mutant: rebuild the driver from mutated sources, regenerate the
    table, and require Lean to fail in the named theorem."""
    ok = True
    muts = spec.get("c_mutants", [])
    if a.mutant_shard:  # shard K of N: the mutants whose index is K-1 modulo N
        k, n = a.mutant_shard
        muts = [muts[i] for i in shard_indices(len(muts), k, n)]
        print(f"formal {area}: mutant shard {k}/{n}: {len(muts)} of {len(spec.get('c_mutants', []))}", flush=True)
    for m in muts:
        with tempfile.TemporaryDirectory() as tmp:
            root = mutant_tree(tmp, m)
            d = root / "formal" / area
            exe = root / "driver"
            r = build_driver(root, d, spec, exe)
            if r.returncode:
                print(f"formal {area}: mutant {m['name']}: driver does not build:\n{r.stderr[:1000]}")
                ok = False
                continue
            (d / spec["data"]).write_text(subprocess.run([str(exe)], capture_output=True,
                                                         text=True).stdout, encoding="utf-8")
            out = root / "olean"
            out.mkdir()
            stem = spec["data"][: -len(".lean")]
            env = dict(os.environ, LEAN_PATH=str(out))
            if spec.get("defs"):  # definitions the table and the main file import
                dstem = spec["defs"][: -len(".lean")]
                capped([lean, "-s", "65536", "-o", str(out / f"{dstem}.olean"), spec["defs"]],
                       a.rss_mb, a.timeout, cwd=d, env=env)
            code, log, _, _ = capped([lean, "-s", "65536", "-o", str(out / f"{stem}.olean"), spec["data"]],
                                     a.rss_mb, a.timeout, cwd=d, env=env)
            if code is None or code != 0:
                print(f"formal {area}: mutant {m['name']}: its table does not elaborate")
                ok = False
                continue
            code, log, secs, _ = capped([lean, "-s", "65536", spec["main"]], a.rss_mb, a.timeout, cwd=d, env=env)
            failed_in = failing_theorems(d / spec["main"], log)
            caught = code is not None and code != 0 and m["theorem"] in failed_in
            print(f"formal {area}: mutant {m['name']}: {'rejected' if caught else 'NOT REJECTED'} "
                  f"in {m['theorem']} ({secs:.0f} s)", flush=True)
            ok &= caught
    return ok


def run_lean(area, spec, a):
    if a.only and a.only != "lean":
        return True
    if a.mutant_shard:  # a mutant shard runs its share of the C mutants and nothing else
        return run_mutants(area, spec, a, lean_binary())
    d = FORMAL / area
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "driver"
        r = build_driver(ROOT, d, spec, exe)
        if r.returncode:
            print(f"formal {area}: driver does not build:\n{r.stderr[:2000]}")
            return False
        table = subprocess.run([str(exe)], capture_output=True, text=True, encoding="utf-8")
        want = (d / spec["data"]).read_text(encoding="utf-8")
        if table.returncode or table.stdout != want:
            print(f"formal {area}: {spec['data']} differs from what the C exports "
                  f"(regenerate with formal/{area}/{spec['driver']} after review)")
            if table.returncode:
                print(f"formal {area}: the driver exited with {table.returncode}: {table.stderr[:1000]}")
            got_l, want_l = table.stdout.splitlines(), want.splitlines()
            for i, (g, w) in enumerate(zip(got_l, want_l)):
                if g != w:
                    print(f"formal {area}: first difference at line {i + 1}:\n  C:    {g[:400]}\n  file: {w[:400]}")
                    break
            else:
                print(f"formal {area}: the C gives {len(got_l)} lines, the file {len(want_l)}")
            return False
    lean = lean_binary()
    ok = True
    with tempfile.TemporaryDirectory() as out:
        stem = spec["data"][: -len(".lean")]
        env = dict(os.environ, LEAN_PATH=out)
        main = spec["main"][: -len(".lean")]
        probe = Path(out) / "Axioms.lean"
        probe.write_text(f"import {main}\n" + "".join(
            f"#print axioms {spec['namespace']}.{t}\n" for t in spec.get("axiom_free", [])))
        steps = []
        if spec.get("defs"):
            dstem = spec["defs"][: -len(".lean")]
            steps.append((spec["defs"], [lean, "-s", "65536", "-o", str(Path(out) / f"{dstem}.olean"),
                                         spec["defs"]]))
        for f, cmd in (*steps, (spec["data"], [lean, "-s", "65536", "-o", str(Path(out) / f"{stem}.olean"),
                                       spec["data"]]),
                       (spec["main"], [lean, "-s", "65536", "-o", str(Path(out) / f"{main}.olean"),
                                       spec["main"]]),
                       ("axioms", [lean, "-s", "65536", str(probe)])):
            code, log, secs, peak = capped(cmd, a.rss_mb, a.timeout, cwd=d, env=env)
            good = code == 0 and "error" not in log
            print(f"formal {area}: lean {f}: {'pass' if good else 'FAIL'} ({secs:.1f} s, peak {peak} MB)",
                  flush=True)
            if f == "axioms":
                clean = [t for t in spec.get("axiom_free", [])
                         if f"'{spec['namespace']}.{t}' does not depend on any axioms" in log]
                missing = sorted(set(spec.get("axiom_free", [])) - set(clean))
                good = good and not missing
                for t in missing:
                    print(f"formal {area}: not shown axiom-free: {t}")
            if not good:
                print(log[:4000])
                ok = False
                break
        # the executable differential: the driver's random cases against the Lean
        # specification run as a program (`lean --run`), every case compared
        if ok and spec.get("run"):
            run = spec["run"]
            with tempfile.TemporaryDirectory() as tmp2:
                exe = Path(tmp2) / "driver"
                if build_driver(ROOT, d, spec, exe).returncode:
                    sys.exit(f"formal {area}: driver does not build")
                cases = Path(tmp2) / "cases.txt"
                cases.write_text(subprocess.run([str(exe), "random", str(run["cases"])], capture_output=True,
                                                text=True, encoding="utf-8", check=True).stdout)
                with open(cases) as fin:
                    r = subprocess.run([lean, "--run", run["main"]], stdin=fin, capture_output=True, text=True, encoding="utf-8",
                                       cwd=d, env=env, timeout=a.timeout)
                good = r.returncode == 0
                print(f"formal {area}: lean --run {run['main']}: {'pass' if good else 'FAIL'}: "
                      f"{r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[:500]}", flush=True)
                ok &= good
    if ok and not a.no_mutants:
        ok &= run_mutants(area, spec, a, lean)
    text = (d / spec["main"]).read_text(encoding="utf-8") + (d / spec["data"]).read_text(encoding="utf-8")
    missing = [t for t in spec["theorems"] if f"theorem {t}" not in text]
    if missing:
        print(f"formal {area}: theorems missing: {', '.join(missing)}")
    return ok and not missing


def fetch(dest):
    tools = json.loads((FORMAL / "tools.json").read_text())["lean"]
    key = {"Linux": "linux", "Darwin": "darwin_aarch64"}.get(platform.system())
    if not key or key not in tools:
        sys.exit(f"formal: no pinned Lean for {platform.system()}")
    spec = tools[key]
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    archive = dest / Path(spec["url"]).name
    if not archive.exists():
        urllib.request.urlretrieve(spec["url"], archive)
    if sha256(archive) != spec["sha256"]:
        sys.exit(f"formal: {archive} does not match its pinned SHA-256")
    if not (dest / spec["dir"]).exists():
        subprocess.run(["tar", "--zstd", "-xf", str(archive), "-C", str(dest)], check=True)
    print(f"CIK_LEAN={dest / spec['dir'] / 'bin' / 'lean'}")


def shard_indices(count, k, n):
    """The mutant indices shard K of N runs (tools/test_formal_shards.py checks that the
    shards CI runs cover every registered mutant exactly once)."""
    return [i for i in range(count) if i % n == k - 1]


def shard(v):
    k, _, n = v.partition("/")
    if not (k.isdigit() and n.isdigit() and 1 <= int(k) <= int(n)):
        raise argparse.ArgumentTypeError("expected K/N with 1 <= K <= N")
    return int(k), int(n)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--area", action="append")
    ap.add_argument("--skip", action="append", default=[])
    ap.add_argument("--only")
    ap.add_argument("--review", action="store_true",
                    help="after reviewing an area against changed C, record the new hashes and stop")
    ap.add_argument("--fetch")
    ap.add_argument("--no-mutants", action="store_true", help="skip the C mutants (each reruns Lean)")
    ap.add_argument("--mutant-shard", type=shard, metavar="K/N",
                    help="run only the C mutants with index K-1 modulo N, and no other check (CI splits them)")
    ap.add_argument("--rss-mb", type=int, default=6144)
    ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args()
    if a.fetch:
        return fetch(a.fetch)
    if a.review:  # record the reviewed hashes only; the checks run without --review
        for area in a.area or areas():
            source_map(area, True)
        return
    failed = 0
    for area in a.area or areas():
        if area in a.skip:
            continue
        start = time.time()
        spec = json.loads((FORMAL / area / "checks.json").read_text(encoding="utf-8"))
        ok = source_map(area, a.review)
        if "lean" in spec:
            ok &= run_lean(area, spec["lean"], a)
        for check in ([] if a.mutant_shard else spec.get("cbmc", [])):
            ok &= run_cbmc(area, check, a)
        print(f"formal {area}: {'pass' if ok else 'FAIL'} ({time.time() - start:.0f} s)", flush=True)
        failed += not ok
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
