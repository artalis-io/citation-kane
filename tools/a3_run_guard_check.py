#!/usr/bin/env python3
"""Every consumer of reconstruction output goes through the run validator (A3 Phase 2.3,
docs/a3/mt-p23-guard.md; the validator is tools/a3_engine_config.py).

  a3_run_guard_check.py --lint [--root DIR]
      the static check (make lint): fails if a tool reads run output (a run's states, events,
      manifest or configuration record, or a run directory named on its command line) without the
      validator, catches a refusal, or reaches into the validator's private names. Exemptions are
      listed below, each with its reason, and must still apply.
  a3_run_guard_check.py --lint-self-test
      plants each violation in a scratch tool and requires the check to report it.
  a3_run_guard_check.py --controls [--engine ENG] [--only TOOL] [--jobs N]
      the negative controls (make check): every consumer, on synthetic sealed runs, refuses a
      missing, an inconsistent, a stale and a lines-without-date configuration with its distinct
      status (in every run slot it reads, for the missing one), accepts a valid run as qualified,
      admits a refused run under --legacy-run REASON only, labelled "legacy, not qualified", and
      refuses --legacy-run without a reason. The tool stops at the validator's probe
      (CIK_RUN_GUARD_PROBE=1), before it reads anything else.
  a3_run_guard_check.py --mutants [--engine ENG] [--only TOOL] [--jobs N]
      plants, in a copy of the tree, mutants that bypass the validator in each consumer (it reads
      unvalidated runs; it falls back to legacy silently; it validates only the first run it
      reads) and requires the controls to catch each.
  a3_run_guard_check.py --lint-data FILE...
      the static check on data-side scripts (outside Git): one line per script, guarded or with its
      violations (report only).
  a3_run_guard_check.py --probe-real [--engine ENG] RUN...
      the probe of every consumer on real runs (each in every run slot): what the validator decides.

Python standard library only.
"""
import argparse
import ast
import concurrent.futures as cf
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import a3_engine_config as V  # noqa: E402

VALIDATOR = "a3_engine_config.py"
SELF = "a3_run_guard_check.py"

# ---- the static check ---------------------------------------------------------------------------

# string constants naming run output: only the validator spells them
TOKENS = {V.STATES, V.MANIFEST, V.RECORD, V.EVENTS, V.LEGACY_MARK}
SUFFIXES = (".applied.json", ".changes.jsonl")
SUBSTRINGS = ("/states/", "/" + V.EVENTS, "/" + V.MANIFEST, "/" + V.RECORD)
# command-line options that name runs (or their states, events or directories of runs)
RUN_ARGS = {"--run", "--runs", "--states", "--plain", "--ref", "--a", "--c", "--ref-a", "--ref-c", "--pair",
            "--sealed", "--phase2", "--primary", "--new", "--old", "--registered-states", "--applied",
            "--events"}
REFUSALS = {"RunRefused", "ConfigRefused", "WitnessRefused", "StaleRun"}
RETIRED = {"check_witness", "guard_runs", "check_run", "read_record", "events_line_evidence"}

# Tools that name a run-like option but read no reconstruction output, each with its reason.
EXEMPT = {
    "binding_sample.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "correction_sample.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "coverage_inventory.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "garbled_exposure.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "identity_gap_profile.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "identity_witness.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "index_embedded_census.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "payload_join_census.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "qualification_audit_sample.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "qualification_metrics.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "qualification_waterfall.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "recovered_audit_sample.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "replacement_inventory_probe.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "semantics_signature_census.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "stage2_gate.py": "A2c corpus runs (records.jsonl), not reconstruction output",
    "a3_phase0b_differential.py": "--old/--new are corpus runs (records), not reconstruction output",
    "a3_noact_audit.py": "--sealed is a sealed classification file of the audit, not a run",
    "mt_p23_heldout.py": "--phase2 gives the sample universe and reader packets; it reads no run",
    "a3_payload_lines.py": "a run driver's step: --events are the pre-engine events of the run it builds",
    "mt_mth_inventory.py": "a run driver's step: --events are the pre-engine events of the run it builds",
    "mt_act_inventory.py": "a run driver's step: --events are the pre-engine events of the run it builds",
    "mt_base_fidelity.py": "--pair names a gazette view and its PDF, not runs",
}


def _code_strings(tree):
    """string constants (and f-string parts) that are not docstrings or help texts"""
    skip = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            skip.add(id(n.body[0].value))
        if isinstance(n, ast.Call):
            for k in n.keywords:
                if k.arg in ("help", "description", "metavar"):
                    for m in ast.walk(k.value):
                        skip.add(id(m))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip:
            yield n


def _is_token(s):
    return s in TOKENS or s.endswith(SUFFIXES) or any(x in s for x in SUBSTRINGS) or s.startswith(V.STATES + "/")


def lint_source(name, text):
    """the violations of one tool's source: [(line, message)]"""
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        return [(e.lineno or 0, f"does not parse: {e}")]
    bad = []
    tokens = [(n.lineno, n.value) for n in _code_strings(tree) if _is_token(n.value)]
    for line, s in tokens:
        bad.append((line, f"names run output ({s!r}): read it through the run validator "
                          "(a3_engine_config.guard / Run), write it through a3_engine_config.layout"))
    run_args, calls, attrs = [], set(), []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            nm = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
            if nm:
                calls.add(nm)
            if nm == "guard" and isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) \
                    and f.value.id in ("a3_engine_config", "V"):
                calls.add("<validator guard>")
            if nm == "add_argument" and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value in RUN_ARGS:
                run_args.append((n.lineno, n.args[0].value))
        if isinstance(n, ast.ExceptHandler) and n.type is not None:
            for m in ast.walk(n.type):
                nm = m.attr if isinstance(m, ast.Attribute) else m.id if isinstance(m, ast.Name) else None
                if nm in REFUSALS:
                    bad.append((n.lineno, f"catches the validator's refusal ({nm}): a refused run is never read, "
                                          "and nothing falls back to legacy mode"))
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in ("a3_engine_config", "V"):
            if n.attr.startswith("_") or n.attr in RETIRED:
                attrs.append((n.lineno, n.attr))
        if isinstance(n, ast.ImportFrom) and n.module == "a3_engine_config":
            for a in n.names:
                if a.name.startswith("_") or a.name in RETIRED:
                    attrs.append((n.lineno, a.name))
    for line, a in attrs:
        bad.append((line, f"uses the validator's private or retired name {a}"))
    guarded = "<validator guard>" in calls
    if run_args and name not in EXEMPT:
        if not guarded:
            bad.append((run_args[0][0], f"takes {run_args[0][1]} but never opens it through the run validator "
                                        "(a3_engine_config.guard)"))
        for need, why in (("add_legacy_argument", "legacy mode must be an explicit --legacy-run REASON"),
                          ("ready", "every run must be open before anything is read (G.ready())")):
            if guarded and need not in calls:
                bad.append((run_args[0][0], f"opens runs but never calls {need}: {why}"))
    if name in EXEMPT and not run_args:
        bad.append((0, f"exempt ({EXEMPT[name]}) but takes no run-like option: remove the exemption"))
    if name in EXEMPT and guarded:
        bad.append((0, "exempt but calls the validator: remove the exemption"))
    return bad


def lint(root):
    tools = sorted(p for p in (Path(root) / "tools").glob("*.py") if p.name not in (VALIDATOR, SELF))
    errors = []
    for p in tools:
        for line, msg in lint_source(p.name, p.read_text(encoding="utf-8")):
            errors.append(f"tools/{p.name}:{line}: {msg}")
    for name in EXEMPT:
        if not (Path(root) / "tools" / name).exists():
            errors.append(f"tools/{name}: exempt but missing: remove the exemption")
    return errors, len(tools)


LINT_CASES = [  # (what, source, must be reported)
    ("a reader of states without the validator",
     'import os, json\ndef f(r):\n    return open(os.path.join(r, "states", "2020-01-01.jsonl"))\n', True),
    ("an f-string path into a run's states",
     'def f(r, d):\n    return open(f"{r}/states/{d}.jsonl")\n', True),
    ("a run's events by name",
     'import os\ndef f(r):\n    return open(os.path.join(r, "events.jsonl"))\n', True),
    ("an applied list by suffix",
     'def f(p, d):\n    return open(p + "/" + d + ".applied.json")\n', True),
    ("a --run option never validated",
     'import argparse\nap = argparse.ArgumentParser()\nap.add_argument("--run")\na = ap.parse_args()\n', True),
    ("a validated --run without --legacy-run",
     'import argparse, a3_engine_config\nap = argparse.ArgumentParser()\nap.add_argument("--run")\n'
     'a = ap.parse_args()\nG = a3_engine_config.guard("t", a)\nr = G.open(a.run)\nG.ready()\n', True),
    ("a validated --run without ready()",
     'import argparse, a3_engine_config\nap = argparse.ArgumentParser()\nap.add_argument("--run")\n'
     'a3_engine_config.add_legacy_argument(ap)\na = ap.parse_args()\nG = a3_engine_config.guard("t", a)\n'
     'r = G.open(a.run)\n', True),
    ("a caught refusal (a silent fallback)",
     'import a3_engine_config\ntry:\n    pass\nexcept a3_engine_config.RunRefused:\n    pass\n', True),
    ("a retired witness check",
     'import a3_engine_config\na3_engine_config.check_witness("s")\n', True),
    ("a private validator name",
     'import a3_engine_config\na3_engine_config._validate_run("r")\n', True),
    ("a guarded reader",
     'import argparse, a3_engine_config\nap = argparse.ArgumentParser()\nap.add_argument("--run")\n'
     'a3_engine_config.add_legacy_argument(ap)\na = ap.parse_args()\nG = a3_engine_config.guard("t", a)\n'
     'r = G.open(a.run)\nG.ready()\nx = r.state("2020-01-01")\n', False),
    ("a help text naming states/", 'import argparse\nap = argparse.ArgumentParser()\n'
     'ap.add_argument("--x", help="the run: base.json, events.jsonl, states/")\n', False),
    ("a producer writing through the layout",
     'import a3_engine_config\nL = a3_engine_config.layout("d")\nopen(L.events, "w")\n', False),
]


def lint_self_test():
    bad = []
    for what, src, must in LINT_CASES:
        got = bool(lint_source("scratch.py", src))
        if got != must:
            bad.append(f"{what}: {'not reported' if must else 'reported'}")
    got = lint_source("a3_payload_lines.py", "x = 1\n")
    if not got:
        bad.append("a stale exemption is not reported")
    if bad:
        sys.exit("a3_run_guard_check lint self-test FAILED: " + "; ".join(bad))
    print(f"a3_run_guard_check: lint self-test passed ({len(LINT_CASES) + 1} cases)")


# ---- the consumers and their controls ------------------------------------------------------------

# Each consumer: its invocation with {R0}.. (run directories, placed at "at" when given), {E0} and
# {S0} (R0's events and states), {T} (a scratch directory), {X} (an unused input path), {ENG} (the
# engine); "engine": the fixture runs record this engine's digest (the tool replays them with it);
# "copy": unsealed states the tool reads beside its runs (a copy of R0's states).
CONSUMERS = [
    {"tool": "mt_p22_own_census.py", "argv": ["--ref", "A={R0}", "--run", "XA={R1}", "--dates", "{X}", "--out", "{T}/o"]},
    {"tool": "mt_p23_cgran.py", "argv": ["report", "--data", "{T}", "--a", "{R0}", "--c", "{R1}", "--ref-a", "{R2}",
                                         "--ref-c", "{R3}", "--out", "{T}/o"]},
    {"tool": "mt_p23_ws_census.py", "argv": ["--pair", "{R0}={R1}", "--out", "{T}/o"]},
    {"tool": "mt_modec_counts.py", "argv": ["--base", "{X}", "--date", "2020-01-01", "--run", "X={R0}"]},
    {"tool": "a3_range_expand.py", "argv": ["--reconcile", "{X}", "--census", "{X}", "--records", "{X}",
                                            "--run", "{R0}", "--out", "{T}/o"]},
    {"tool": "a3_p22_regress_15_1.py", "engine": True,
     "argv": ["--engine", "{ENG}", "--dates", "{X}", "--run", "{R0}", "--out", "{T}/o"]},
    {"tool": "mt_p21_eval.py", "argv": ["--phase2", "{T}", "--runs", "X={R0}", "--out", "{T}/o"]},
    {"tool": "mt_p21_mth_blockers.py", "argv": ["--engine", "{ENG}", "--base", "{X}", "--events", "{E0}",
                                                "--dates", "{X}", "--out", "{T}/out"]},
    {"tool": "mt_p21_typed_assess.py", "at": ["{T}/p2/modes/A"], "copy": {"{T}/reg/A/after": 0},
     "argv": ["--engine", "{ENG}", "--phase2", "{T}/p2", "--registered-states", "{T}/reg", "--out", "{T}/o",
              "--modes", "A"]},
    {"tool": "mt_p21_typed_diff.py", "at": ["{T}/p2/modes/A"],
     "argv": ["--before", "{ENG}", "--after", "{ENG}", "--phase2", "{T}/p2", "--index", "{X}", "--out", "{T}/o",
              "--modes", "A"]},
    {"tool": "mt_phase2_score.py", "at": ["{T}/p2/modes/A", "{T}/p2/modes/B", "{T}/p2/modes/C"],
     "copy": {"{T}/ap/A": 0, "{T}/ap/B": 1, "{T}/ap/C": 2},
     "argv": ["--phase2", "{T}/p2", "--ledger", "{X}", "--ledger-v1", "{X}", "--differential-dir", "{X}",
              "--index", "{X}", "--applied", "{T}/ap", "--out", "{T}/o"]},
    {"tool": "mt_phase2_readscore.py",
     "at": ["{T}/p2/modes/A", "{T}/p2/modes/B", "{T}/p2/modes/C", "{T}/p2/variants/B-phase0b",
            "{T}/p2/variants/C-carrier", "{T}/p2/variants/C-v3", "{T}/p2/variants/opt-A", "{T}/p2/variants/opt-B",
            "{T}/p2/variants/opt-C"],
     "argv": ["--phase2", "{T}/p2", "--ledger", "{X}", "--differential-dir", "{X}", "--out", "{T}/o"]},
    {"tool": "mt_phase2_readers.py", "at": ["{T}/p2/modes/A", "{T}/p2/modes/B", "{T}/p2/modes/C"],
     "argv": ["--phase2", "{T}/p2", "--ledger", "{X}", "--index", "{X}", "--pdf-dir", "{X}", "--out", "{T}/o"]},
    {"tool": "mt_p22_own_breakdown.py", "at": ["{T}/runs/X"],
     "argv": ["--runs", "{T}/runs", "--config", "X", "--phase2", "{X}", "--ledger", "{X}", "--index", "{X}",
              "--out", "{T}/out"]},
    {"tool": "mt_p23_dep.py", "engine": True,
     "at": ["{T}/d/eval/a3/p22/runs-final/p22int-A", "{T}/d/eval/a3/p22/runs-final/p22int-C",
            "{T}/d/eval/a3/p22/runs-final/p22int-noconsensus-A"],
     "argv": ["run", "--data", "{T}/d", "--engine", "{ENG}", "--out", "{T}/o", "--mode", "A"]},
    {"tool": "mt_p23_dep.py", "name": "mt_p23_dep.py census",
     "at": ["{T}/d/eval/a3/p22/runs-final/p22int-A", "{T}/d/eval/a3/p22/runs-final/p22int-C"],
     "argv": ["census", "{T}/d"]},
    {"tool": "mt_p22_commencement_check.py", "argv": ["--new", "{R0}", "--old", "{R1}", "--out", "{T}/o"]},
    {"tool": "mt_p22_held_force_check.py", "argv": ["--run", "{R0}", "--run", "{R1}", "--out", "{T}/o"]},
    {"tool": "mt_p22_precommence_check.py", "argv": ["--run", "{R0}", "--run", "{R1}", "--out", "{T}/o"]},
    {"tool": "mt_p22_silent_recheck.py", "argv": ["--score", "{X}", "--ledger", "{X}", "--run", "A={R0}",
                                                  "--run", "B={R1}", "--out", "{T}/o"]},
    {"tool": "mt_p22_consensus.py", "engine": True,
     "argv": ["--run", "{R0}", "--engine", "{ENG}", "--dates", "{X}", "--out", "{T}/o"]},
    {"tool": "mt_p23_order.py", "name": "mt_p23_order.py permute", "engine": True,
     "argv": ["permute", "--base", "{X}", "--events", "{E0}", "--engine", "{ENG}", "--dates", "{X}",
              "--states", "{S0}", "--seed", "1"]},
    {"tool": "mt_p23_order.py", "name": "mt_p23_order.py census",
     "argv": ["census", "--run", "{R0}", "--ref", "{S1}", "--out", "{T}/o"]},
    {"tool": "mt_scope_census.py", "argv": ["--events", "{E0}", "--states", "{S0}", "--out", "{T}/o"]},
    {"tool": "a3_conservation.py", "argv": ["check", "--records", "{X}", "--index", "{X}", "--run", "{R0}",
                                            "--mode", "A", "--out", "{T}/o"]},
    {"tool": "mt_ledger_records.py", "argv": ["--ledger", "{X}", "--index", "{X}", "--lexicon", "{X}", "--out",
                                              "{T}/ev.jsonl", "--manifest", "{T}/m.json", "--primary", "A={E0}",
                                              "--primary", "B={E1}"]},
    {"tool": "mt_ledger_primary.py", "argv": ["census", "--ledger-events", "{X}", "--primary", "A={E0}",
                                              "--primary", "B={E1}", "--out", "{T}/o"]},
    {"tool": "mt_scope_mutants.py", "at": ["{T}/ev/a3/phase2/modes/C"], "argv": ["--eval", "{T}/ev"]},
    {"tool": "mt_p23_grp.py", "argv": ["census", "--mode", "A", "--events", "{E0}", "--out", "{T}/o"]},
    {"tool": "iorder_perm.py", "argv": ["run", "--engine", "{X}", "--events", "{E0}", "--label", "X",
                                        "--out", "{T}/o"]},
    {"tool": "mt_p23_isol.py", "name": "mt_p23_isol.py inject",
     "argv": ["inject", "--engine", "{X}", "--events", "{E0}", "--mode", "A", "--out", "{T}/o"]},
    {"tool": "mt_p23_residual.py", "name": "mt_p23_residual.py build",
     "argv": ["build", "--data", "{X}", "--profile", "{X}", "--a", "{R0}", "--c", "{R1}", "--registry", "{X}",
              "--out", "{T}/o"]},
    {"tool": "mt_p23_isol.py", "name": "mt_p23_isol.py inject --alt",
     "argv": ["inject", "--engine", "{X}", "--events", "{E0}", "--alt", "{E1}", "--mode", "A", "--out", "{T}/o"]},
]

# what each refusal class is checked with (variant, the status the validator must exit with)
REFUSALS_CHECKED = [
    ("missing", "no-configuration"), ("missing", "no-manifest"), ("missing", "no-record"),
    ("inconsistent", "declared-differs"), ("inconsistent", "engine-differs"), ("inconsistent", "witness-hash"),
    ("inconsistent", "events-lines-differ"),
    ("stale", "events-changed"), ("stale", "states-changed"), ("stale", "ledger-changed"),
    ("stale", "schema-older"),
    ("lines-without-date", "lines-without-date"),
]


def _slots(c):
    import re
    n = 0
    for x in c["argv"]:
        for m in re.findall(r"\{[RES](\d)\}", x):
            n = max(n, int(m) + 1)
    return max(n, len(c.get("at", [])))


def _fill(c, tmp, runs, engine):
    out = []
    for x in c["argv"]:
        x = x.replace("{T}", tmp).replace("{X}", os.path.join(tmp, "unused")).replace("{ENG}", engine or "")
        for i, r in enumerate(runs):
            L = V.layout(r)
            x = x.replace(f"{{R{i}}}", r).replace(f"{{E{i}}}", L.events).replace(f"{{S{i}}}", L.states)
        out.append(x)
    return out


def invoke(root, c, variants, engine, legacy=None, env_probe=True):
    """runs the consumer on fixture runs (variants: one per slot); returns (exit, probe or None, stderr)"""
    tmp = tempfile.mkdtemp(prefix="cik-guard-")
    try:
        runs = []
        for i, v in enumerate(variants):
            at = c.get("at", [])
            d = at[i].replace("{T}", tmp) if i < len(at) else os.path.join(tmp, f"run{i}")
            os.makedirs(os.path.dirname(d), exist_ok=True)
            V.make_run(d, v, binary=engine if c.get("engine") else None)
            runs.append(d)
        for dst, i in c.get("copy", {}).items():
            dst = dst.replace("{T}", tmp)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copytree(V.layout(runs[i]).states, dst)
        argv = _fill(c, tmp, runs, engine)
        if legacy is not None:
            argv += ["--legacy-run", legacy]
        env = dict(os.environ, CIK_RUN_GUARD_PROBE="1" if env_probe else "0")
        r = subprocess.run([sys.executable, "-I", str(Path(root) / "tools" / c["tool"]), *argv],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300)
        probe = None
        for line in r.stdout.splitlines():
            if line.startswith('{"probe"'):
                probe = json.loads(line)
        return r.returncode, probe, r.stderr
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def controls_of(root, c, engine, first_failure=False):
    """the consumer's controls: [(case, passed, detail)]"""
    n = _slots(c)
    res = []

    def case(name, variants, want_exit, legacy=None, want_label=None):
        code, probe, err = invoke(root, c, variants, engine, legacy)
        ok = code == want_exit
        if want_exit in (V.EXIT_INVALID, V.EXIT_WITNESS, V.EXIT_STALE):
            ok = ok and "run refused (" in err and probe is None
        if want_label is not None:
            ok = ok and probe is not None and probe["label"] == want_label and \
                probe["qualified"] == (want_label == "qualified")
        res.append((name, ok, f"exit {code}" + (f", label {probe['label']}" if probe else "") +
                    ("" if ok else f"; {err.strip().splitlines()[-1] if err.strip() else ''}")))
        return ok

    valid = ["valid"] * n
    if not case("valid: qualified", valid, 0, want_label="qualified") and first_failure:
        return res
    for cls, v in REFUSALS_CHECKED:
        want = V.VARIANTS[v]
        if not case(f"{cls} ({v}) in slot {n - 1}", valid[:-1] + [v], want) and first_failure:
            return res
    for i in range(n - 1):  # the missing configuration in every slot
        vs = list(valid)
        vs[i] = "no-configuration"
        if not case(f"missing (no-configuration) in slot {i}", vs, V.EXIT_WITNESS) and first_failure:
            return res
    vs = valid[:-1] + ["no-configuration"]
    if not case("legacy: a refused run admitted, labelled", vs, 0, legacy="historical reproduction (control)",
                want_label=V.LEGACY_LABEL) and first_failure:
        return res
    if not case("legacy: a valid run, still labelled", valid, 0, legacy="historical reproduction (control)",
                want_label=V.LEGACY_LABEL) and first_failure:
        return res
    code, probe, err = invoke(root, c, vs, engine, legacy=" ")
    res.append(("legacy without a reason: refused", code == 2 and probe is None, f"exit {code}"))
    return res


def _name(c):
    return c.get("name", c["tool"])


def controls(root, engine, only, jobs):
    sel = [c for c in CONSUMERS if not only or only in _name(c)]
    with cf.ThreadPoolExecutor(jobs) as ex:
        results = dict(zip([_name(c) for c in sel], ex.map(lambda c: controls_of(root, c, engine), sel)))
    fail = 0
    for name, rs in results.items():
        bad = [r for r in rs if not r[1]]
        fail += len(bad)
        print(f"{name}: {len(rs) - len(bad)}/{len(rs)} controls as required ({_slots(next(c for c in sel if _name(c) == name))} run slots)")
        for case_, ok, det in rs:
            if not ok:
                print(f"  FAILED {case_}: {det}")
    total = sum(len(v) for v in results.values())
    print(f"a3_run_guard_check: controls: {len(results)} consumers, {total - fail}/{total} controls as required")
    return results, fail


# ---- planted mutants -----------------------------------------------------------------------------

# injected into the copy's validator: Guards a mutated consumer calls instead of guard()
MUTANT_GUARDS = '''

# ---- planted by a3_run_guard_check --mutants ----
class _MutantUnvalidated(Guard):
    def open(self, path, engine=None):
        path = os.path.realpath(path)
        r = Run(_KEY, path, os.path.join(path, STATES), os.path.join(path, EVENTS), None, None, True, None)
        self.runs.append(r)
        return r

    def open_states(self, states, events, engine=None, expect=None, binary=None, unsealed=False):
        states = os.path.realpath(states)
        r = Run(_KEY, os.path.dirname(states), states, events, None, None, True, None)
        self.runs.append(r)
        return r


class _MutantFallback(Guard):
    def _admit(self, e, path, states, events, sealed):
        r = Run(_KEY, path, states, events, None, None, sealed, None)
        self.runs.append(r)
        return r


class _MutantFirstOnly(Guard):
    def open(self, path, engine=None):
        if self.runs:
            return _MutantUnvalidated.open(self, path, engine)
        return Guard.open(self, path, engine)

    def open_states(self, states, events, engine=None, expect=None, binary=None, unsealed=False):
        if self.runs:
            return _MutantUnvalidated.open_states(self, states, events)
        return Guard.open_states(self, states, events, engine, expect, binary, unsealed)


def _mutant(cls):
    def g(tool, args):
        return cls(_KEY, tool, guard(tool, args).legacy)
    return g


_mutant_unvalidated = _mutant(_MutantUnvalidated)
_mutant_fallback = _mutant(_MutantFallback)
_mutant_first_only = _mutant(_MutantFirstOnly)
'''

MUTANTS = [
    ("reads unvalidated runs (the validator bypassed)", "_mutant_unvalidated", 1),
    ("falls back to legacy silently on a refusal", "_mutant_fallback", 1),
    ("validates only the first run it reads", "_mutant_first_only", 2),
]


def _tree(d):
    for sub in ("tools",):
        shutil.copytree(ROOT / sub, Path(d) / sub, ignore=shutil.ignore_patterns("__pycache__"))
    v = Path(d) / "tools" / VALIDATOR
    v.write_text(v.read_text(encoding="utf-8") + MUTANT_GUARDS, encoding="utf-8")


def mutants(engine, only, jobs):
    sel = [c for c in CONSUMERS if not only or only in _name(c)]
    plan = [(c, m) for c in sel for m in MUTANTS if _slots(c) >= m[2]]
    tmp = tempfile.mkdtemp(prefix="cik-guard-mut-")

    def one(k):
        c, (what, fn, _) = plan[k]
        d = os.path.join(tmp, f"m{k}")
        _tree(d)
        p = Path(d) / "tools" / c["tool"]
        t = p.read_text(encoding="utf-8")
        n = t.count("a3_engine_config.guard(")
        if not n:
            return c, what, "NOT PLANTED (no guard call)"
        p.write_text(t.replace("a3_engine_config.guard(", f"a3_engine_config.{fn}("), encoding="utf-8")
        rs = controls_of(d, c, engine, first_failure=True)
        bad = [r for r in rs if not r[1]]
        return c, what, (f"caught by {bad[0][0]} ({bad[0][2]})" if bad else "SURVIVED")

    try:
        with cf.ThreadPoolExecutor(jobs) as ex:
            res = list(ex.map(one, range(len(plan))))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    survived = 0
    for c, what, v in res:
        caught = v.startswith("caught")
        survived += not caught
        print(f"{_name(c)}: {what}: {v}")
    print(f"a3_run_guard_check: mutants: {len(res) - survived}/{len(res)} caught "
          f"({len(sel)} consumers)")
    return res, survived


# ---- real runs -----------------------------------------------------------------------------------

def probe_real(engine, runs, legacy=None):
    """every consumer's validator decision on real runs (each run in every slot, the others the
    first run)"""
    out = []
    for c in CONSUMERS:
        if c.get("at") or c.get("copy"):
            continue  # fixed layouts (Phase 2 trees, runs-final): probed on fixtures only
        n = _slots(c)
        for r in runs:
            for slot in range(n):
                rs = [runs[0]] * n
                rs[slot] = r
                argv = _fill(c, tempfile.gettempdir(), rs, engine)
                if legacy:
                    argv += ["--legacy-run", legacy]
                p = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / c["tool"]), *argv], capture_output=True,
                                   text=True, encoding="utf-8", errors="replace", env=dict(os.environ, CIK_RUN_GUARD_PROBE="1"), timeout=600)
                probe = next((json.loads(x) for x in p.stdout.splitlines() if x.startswith('{"probe"')), None)
                err = next((x for x in p.stderr.splitlines() if "run refused (" in x), "")
                out.append({"consumer": _name(c), "run": r, "slot": slot, "exit": p.returncode,
                            "label": probe and probe["label"], "refusal": err[err.find("run refused"):][:200]})
                print(json.dumps(out[-1], ensure_ascii=False), flush=True)
    return out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lint", action="store_true")
    ap.add_argument("--lint-self-test", action="store_true")
    ap.add_argument("--controls", action="store_true")
    ap.add_argument("--mutants", action="store_true")
    ap.add_argument("--probe-real", nargs="+", metavar="RUN")
    ap.add_argument("--lint-data", nargs="+", metavar="FILE")
    ap.add_argument("--legacy", help="with --probe-real: the --legacy-run reason")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--engine", default=str(ROOT / "build" / "amend-apply"))
    ap.add_argument("--only")
    ap.add_argument("--jobs", type=int, default=8)
    a = ap.parse_args(argv)
    if a.lint_self_test:
        lint_self_test()
    if a.lint:
        errors, n = lint(a.root)
        for e in errors:
            print(e)
        if errors:
            sys.exit(f"a3_run_guard_check: {len(errors)} run-guard violation(s)")
        print(f"a3_run_guard_check: lint: {n} tools, every reader of run output through the validator "
              f"({len(EXEMPT)} exemptions, each with its reason)")
    if a.controls:
        if not os.path.exists(a.engine):
            sys.exit(f"a3_run_guard_check: no engine at {a.engine}")
        _, fail = controls(a.root, a.engine, a.only, a.jobs)
        if fail:
            sys.exit(f"a3_run_guard_check: {fail} control(s) failed")
    if a.mutants:
        _, survived = mutants(a.engine, a.only, a.jobs)
        if survived:
            sys.exit(f"a3_run_guard_check: {survived} mutant(s) survived")
    if a.lint_data:
        for f in a.lint_data:
            src = Path(f).read_text(encoding="utf-8") if f.endswith(".py") else None
            if src is None:  # a shell script: whether it names run output
                txt = Path(f).read_text(encoding="utf-8")
                hits = sorted({x for x in ("/states", V.EVENTS, V.MANIFEST, ".applied.json") if x in txt})
                print(json.dumps({"script": f, "kind": "sh", "names_run_output": hits}, ensure_ascii=False))
                continue
            bad = lint_source(os.path.basename(f), src)
            print(json.dumps({"script": f, "kind": "py", "guarded": "a3_engine_config.guard(" in src,
                              "violations": len(bad), "first": [f"{ln}: {m[:90]}" for ln, m in bad[:3]]},
                             ensure_ascii=False))
    if a.probe_real:
        probe_real(a.engine, [os.path.realpath(r) for r in a.probe_real], a.legacy)


if __name__ == "__main__":
    main(sys.argv[1:])
