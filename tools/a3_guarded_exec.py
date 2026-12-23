#!/usr/bin/env python3
"""Runs a data-side script (outside Git, which cannot be edited: dated scripts are never rewritten)
under the run validator (A3 Phase 2.3, docs/a3/mt-p23-guard.md; tools/a3_engine_config.py).

  a3_guarded_exec.py [--legacy-run REASON] [--report FILE] SCRIPT [ARGS...]
  a3_guarded_exec.py --self-test

The script runs in this process with an audit hook on every file it opens or lists. The first
time it touches a run directory (a directory holding run-manifest.json, states/ or events.jsonl),
before a byte of it is read, the validator opens that run: a refused run stops the script with the
validator's status (3, 4 or 5), unless --legacy-run REASON admits it. A Python subprocess the
script starts runs under this wrapper too, in the same mode. Writing into a run directory is
refused. Under --legacy-run every line the script prints is labelled "legacy, not qualified", and
when it ends every file it wrote is labelled: a JSON object gains `qualification`, every JSON line
too, and every line of any other text file is prefixed. --report FILE records the runs touched and
the files written.

Python standard library only.
"""
import json
import os
import runpy
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config as V  # noqa: E402

WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND


class _State:
    G = None
    refusal = None
    busy = False
    runs = {}          # run directory -> Run
    notrun = set()     # directories known not to be runs
    written = []
    me = os.path.abspath(__file__)


def run_dir_of(path):
    """the run directory a path lies in, or None"""
    d = os.path.dirname(os.path.realpath(path))
    seen = []
    while d and d != os.path.dirname(d):
        if d in _State.runs:
            return d
        if d in _State.notrun:
            d = os.path.dirname(d)
            continue
        if os.path.exists(os.path.join(d, V.MANIFEST)) or os.path.isdir(os.path.join(d, V.STATES)) \
                or os.path.exists(os.path.join(d, V.EVENTS)):
            return d
        seen.append(d)
        d = os.path.dirname(d)
    _State.notrun.update(seen)
    return None


def _writing(mode, flags):
    if isinstance(mode, str) and any(c in mode for c in "wax+"):
        return True
    return isinstance(flags, int) and bool(flags & WRITE_FLAGS)


def _hook(event, args):
    if _State.busy or event not in ("open", "os.listdir", "os.scandir"):
        return
    path = args[0]
    if not isinstance(path, (str, bytes, os.PathLike)) or isinstance(path, int):
        return
    path = os.fsdecode(path)
    _State.busy = True
    try:
        if event == "open" and _writing(args[1] if len(args) > 1 else None, args[2] if len(args) > 2 else None):
            if run_dir_of(path) is not None:
                sys.stderr.write(f"a3_guarded_exec: refused: the script writes into a run directory ({path})\n")
                os._exit(V.EXIT_WITNESS)
            if os.path.realpath(path) not in _State.written:
                _State.written.append(os.path.realpath(path))
            return
        target = path if event != "open" else path
        r = run_dir_of(target if event == "open" else os.path.join(target, "x"))
        if r is not None and r not in _State.runs:
            try:
                _State.runs[r] = _State.G.open(r)  # exits with the refusal's status unless legacy
            except SystemExit as e:
                _refused(e.code, r)
                raise
    finally:
        _State.busy = False


REFUSAL_ENV = "CIK_GUARDED_EXEC_REFUSAL"


def _refused(code, run):
    """a refusal: recorded for the parent wrapper (a refused child stops its parent with its status)"""
    _State.refusal = code
    p = os.environ.get(REFUSAL_ENV)
    if p:
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"code": code, "run": run}, f)


def _child_refusal():
    p = os.environ.get(REFUSAL_ENV)
    if p and os.path.exists(p) and os.path.getsize(p):
        x = json.load(open(p, encoding="utf-8"))
        sys.stderr.write(f"a3_guarded_exec: a subprocess was refused ({x['run']}): stopping with its status\n")
        sys.stderr.flush()
        os._exit(x["code"])


def _wrap_subprocess():
    """a Python script the script starts runs under this wrapper, in the same mode"""
    orig = subprocess.Popen.__init__

    def init(self, args, *a, **k):
        if isinstance(args, (list, tuple)) and args and os.path.realpath(str(args[0])) == os.path.realpath(sys.executable):
            rest = [x for x in args[1:] if x != "-I"]
            if rest and str(rest[0]).endswith(".py") and os.path.abspath(str(rest[0])) != _State.me:
                extra = ["--legacy-run", _State.G.legacy] if _State.G.legacy is not None else []
                args = [sys.executable, "-I", _State.me, *extra, *rest]
        return orig(self, args, *a, **k)
    subprocess.Popen.__init__ = init
    wait = subprocess.Popen.wait

    def wait_(self, *a, **k):
        r = wait(self, *a, **k)
        _State.busy = True
        try:
            _child_refusal()
        finally:
            _State.busy = False
        return r
    subprocess.Popen.wait = wait_


def _label_outputs(G):
    for p in _State.written:
        if not os.path.isfile(p):
            continue
        _State.busy = True
        try:
            t = open(p, encoding="utf-8").read()
            out = None
            try:
                o = json.loads(t)
                out = json.dumps(G.labelled(o), ensure_ascii=False, indent=1) + "\n"
            except ValueError:
                lines = t.splitlines(keepends=True)
                try:
                    out = "".join(G.dumps(json.loads(x), ensure_ascii=False) + "\n" if x.strip() else x for x in lines)
                except ValueError:
                    out = G.text(t)
            open(p, "w", encoding="utf-8").write(out)
        except UnicodeDecodeError:
            pass
        finally:
            _State.busy = False


SCRIPT = r'''
import json, os, subprocess, sys
run, out = sys.argv[1], sys.argv[2]
units = [json.loads(x) for x in open(os.path.join(run, "states", "2026-12-31.jsonl"), encoding="utf-8")]
json.dump({"units": len(units)}, open(out, "w"), indent=1)
open(out + ".txt", "w").write("units %d\n" % len(units))
print("read", len(units))
if len(sys.argv) > 3 and sys.argv[3] == "sub":
    subprocess.run([sys.executable, "-I", __file__, run, out + ".sub"], check=True)
if len(sys.argv) > 3 and sys.argv[3] == "write-run":
    open(os.path.join(run, "x.json"), "w").write("{}")
'''


def self_test():
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp(prefix="cik-gexec-")
    try:
        sp = os.path.join(tmp, "script.py")
        open(sp, "w", encoding="utf-8").write(SCRIPT)

        def go(variant, *extra, legacy=None, sub=None):
            d = os.path.join(tmp, f"r-{variant}-{len(os.listdir(tmp))}")
            V.make_run(d, variant)
            out = os.path.join(tmp, f"o-{len(os.listdir(tmp))}.json")
            argv = [sys.executable, "-I", _State.me] + (["--legacy-run", legacy] if legacy else []) + \
                [sp, d, out] + ([sub] if sub else [])
            r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace")
            return r, out
        bad = []
        r, out = go("valid")
        if r.returncode or json.load(open(out)) != {"units": 1} or "legacy" in r.stdout:
            bad.append(f"valid: exit {r.returncode} {r.stderr[-200:]}")
        for v, code in V.VARIANTS.items():
            if code == 0 or v == "plain-engine-differs":
                continue
            r, out = go(v)
            if r.returncode != code or os.path.exists(out) or "run refused (" not in r.stderr:
                bad.append(f"{v}: exit {r.returncode}, output {'written' if os.path.exists(out) else 'none'}")
        r, out = go("no-configuration", legacy="historical reproduction (self-test)")
        o = json.load(open(out)) if not r.returncode else {}
        txt = open(out + ".txt").read() if not r.returncode else ""
        if r.returncode or o.get("qualification", {}).get("label") != V.LEGACY_LABEL or \
                not txt.startswith(f"[{V.LEGACY_LABEL}] ") or not r.stdout.startswith(f"[{V.LEGACY_LABEL}] "):
            bad.append(f"legacy: exit {r.returncode}, output {o}, text {txt!r}, stdout {r.stdout!r}")
        r, out = go("no-configuration", sub="sub")
        if r.returncode != V.EXIT_WITNESS:
            bad.append(f"subprocess under a refusal: exit {r.returncode}")
        d = V.make_run(os.path.join(tmp, "sub-valid"), "valid")
        bad_run = V.make_run(os.path.join(tmp, "sub-bad"), "events-changed")
        sub = os.path.join(tmp, "sub.py")
        open(sub, "w").write("import subprocess, sys\nsubprocess.run([sys.executable, '-I', %r, %r, %r], check=True)\n"
                             % (sp, bad_run, os.path.join(tmp, "s.json")))
        r = subprocess.run([sys.executable, "-I", _State.me, sub], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != V.EXIT_STALE:
            bad.append(f"a Python subprocess reading a stale run: exit {r.returncode}")
        r = subprocess.run([sys.executable, "-I", _State.me, sp, d, os.path.join(tmp, "w.json"), "write-run"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != V.EXIT_WITNESS or os.path.exists(os.path.join(d, "x.json")):
            bad.append(f"a write into a run: exit {r.returncode}")
        if bad:
            sys.exit("a3_guarded_exec self-test FAILED: " + "; ".join(bad))
        print("a3_guarded_exec: self-test passed")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    legacy, report = None, None
    while argv and argv[0] in ("--legacy-run", "--report"):
        if len(argv) < 2:
            sys.exit("a3_guarded_exec: " + argv[0] + " needs a value")
        if argv[0] == "--legacy-run":
            legacy = argv[1]
        else:
            report = argv[1]
        argv = argv[2:]
    if not argv:
        sys.exit(__doc__)
    script = os.path.abspath(argv[0])

    class A:
        legacy_run = legacy
    G = _State.G = V.guard("a3_guarded_exec " + os.path.basename(script), A)
    own = None
    if not os.environ.get(REFUSAL_ENV):
        import tempfile
        fd, own = tempfile.mkstemp(prefix="cik-gexec-refusal-")
        os.close(fd)
        os.environ[REFUSAL_ENV] = own
    _wrap_subprocess()
    sys.addaudithook(_hook)
    sys.argv = [script, *argv[1:]]
    code = 0
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
        if not isinstance(e.code, int) and e.code is not None:
            sys.stderr.write(f"{e.code}\n")
    if G.legacy is not None:
        _label_outputs(G)
    if report:
        _State.busy = True
        with open(report, "w", encoding="utf-8") as f:
            json.dump(G.labelled({"script": script, "args": argv[1:], "exit": code,
                                  "runs": [r.describe() for r in _State.runs.values()],
                                  "written": _State.written}), f, ensure_ascii=False, indent=1)
    if own:
        os.remove(own)
    sys.exit(code)


if __name__ == "__main__":
    main(sys.argv[1:])
