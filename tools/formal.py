#!/usr/bin/env python3
"""Run the formal checks in formal/ (make formal-check).

Usage: formal.py [--area A ...] [--skip A ...] [--only CHECK] [--review]
                 [--rss-mb MB] [--timeout S]
       formal.py --fetch DIR      download the pinned Lean and print CIK_LEAN=...

Each directory of formal/ is an area (formal/README.md) with:
- source-map.json: the reviewed SHA-256 of every C file the area's models
  and harnesses stand for. A changed file fails the run until someone
  reviews the area against the new code and runs --review;
- checks.json: its CBMC checks (`cbmc`: a function of harness.c and its loop
  bound), and optionally its Lean model (`lean`: the driver that exports
  tables from the real C functions, the data file it writes, the main file,
  the theorems it must prove).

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
main or data file.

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
    code, out, secs, peak = capped(cmd, a.rss_mb, a.timeout)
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


def run_lean(area, spec, a):
    if a.only and a.only != "lean":
        return True
    d = FORMAL / area
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "driver"
        cc = os.environ.get("CC", "cc")
        # The driver includes the library sources it exports from (their
        # functions are static), so it is compiled on its own.
        build = [cc, "-std=c11", "-O1", "-I", str(ROOT / "include"), "-DCIK_VERSION_STRING=\"formal\"",
                 str(d / spec["driver"]), "-o", str(exe)]
        r = subprocess.run(build, capture_output=True, text=True)
        if r.returncode:
            print(f"formal {area}: driver does not build:\n{r.stderr[:2000]}")
            return False
        table = subprocess.run([str(exe)], capture_output=True, text=True)
        if table.returncode or table.stdout != (d / spec["data"]).read_text(encoding="utf-8"):
            print(f"formal {area}: {spec['data']} differs from what the C exports "
                  f"(regenerate with formal/{area}/{spec['driver']} after review)")
            return False
    lean = lean_binary()
    ok = True
    with tempfile.TemporaryDirectory() as out:
        stem = spec["data"][: -len(".lean")]
        env = dict(os.environ, LEAN_PATH=out)
        for f, cmd in ((spec["data"], [lean, "-s", "65536", "-o", str(Path(out) / f"{stem}.olean"),
                                       spec["data"]]),
                       (spec["main"], [lean, "-s", "65536", spec["main"]])):
            code, log, secs, peak = capped(cmd, a.rss_mb, a.timeout, cwd=d, env=env)
            good = code == 0 and "error" not in log
            print(f"formal {area}: lean {f}: {'pass' if good else 'FAIL'} ({secs:.1f} s, peak {peak} MB)",
                  flush=True)
            if not good:
                print(log[:4000])
                ok = False
                break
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


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--area", action="append")
    ap.add_argument("--skip", action="append", default=[])
    ap.add_argument("--only")
    ap.add_argument("--review", action="store_true",
                    help="after reviewing an area against changed C, record the new hashes and stop")
    ap.add_argument("--fetch")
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
        for check in spec.get("cbmc", []):
            ok &= run_cbmc(area, check, a)
        print(f"formal {area}: {'pass' if ok else 'FAIL'} ({time.time() - start:.0f} s)", flush=True)
        failed += not ok
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
