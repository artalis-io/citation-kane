#!/usr/bin/env python3
"""The reconstruction engine's configuration: line evidence requires the date context
(A3 Phase 2.3, docs/a3/mt-p23-cfg.md).

Line evidence (`payload_lines`, tools/a3_payload_lines.py) without the date context refuses
payloads the flat reading alone applied (the integration's increments 2.3b and 2.3c). The engine
has no switch for the date context; a build whose splitter does not apply it is found by a probe
and refuses events with line evidence (exit 3). This module holds the same rule for every other
boundary:

  mechanisms(mechs)   a run driver's mechanism set: `lines` without `date` is refused (exit 3)
  engine_config(eng)  a build's configuration (amend-apply --engine-config)
  check_build(cfg, date_expected)
                      a scratch build reports the date context its declared edits leave (exit 4)
  check_witness(states, events=, engine=, expect=)
                      states as a witness: refused when their record (DIR/engine-config.json,
                      written by amend-apply) is invalid (exit 3), missing while their events
                      carry line evidence, not of those events, or of another configuration than
                      the engine or caller expects (exit 4). States without a record and without
                      line evidence are accepted (the configuration cannot matter to them).

  a3_engine_config.py engine ENG
  a3_engine_config.py mechanisms lines,date,...
  a3_engine_config.py check-run DIR [--engine ENG]    (DIR/states, DIR/events.jsonl)
  a3_engine_config.py --self-test [--engine ENG]
  a3_engine_config.py --scratch-control [--cc CC]     scratch builds and planted mutants

Python standard library only.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "cik-ap-config/1"
RECORD = "engine-config.json"
EXIT_INVALID = 3  # line evidence without the date context
EXIT_WITNESS = 4  # a missing, foreign or mismatched configuration record


class ConfigRefused(Exception):
    code = EXIT_INVALID


class WitnessRefused(Exception):
    code = EXIT_WITNESS


def check(line_evidence, date_context):
    """The rule (src/apply cik_ap_config_check, formal/structure cfgCheck)."""
    if line_evidence and not date_context:
        raise ConfigRefused("configuration refused (lines-without-date): line evidence requires the date context")


def mechanisms(mechs):
    """A run driver's mechanism set (p23int_runs.py-style: `lines` the line evidence step,
    `date` the engine's date context, on unless switched off)."""
    mechs = set(mechs)
    try:
        check("lines" in mechs, "date" in mechs)
    except ConfigRefused as e:
        raise ConfigRefused(f"{e} (mechanisms {','.join(sorted(mechs))}: `lines` without `date`)") from None
    return {"line_evidence": "lines" in mechs, "date_context": "date" in mechs}


def engine_config(engine):
    r = subprocess.run([str(engine), "--engine-config"], capture_output=True, text=True)
    if r.returncode:
        raise WitnessRefused(f"{engine}: reports no configuration (--engine-config: exit {r.returncode})")
    c = json.loads(r.stdout)
    if c.get("version") != VERSION or not isinstance(c.get("date_context"), bool):
        raise WitnessRefused(f"{engine}: an unknown configuration report {c}")
    return c


def check_build(cfg, date_expected):
    """A build declared with (date_expected) or without the date context must report it."""
    if cfg["date_context"] != date_expected:
        raise WitnessRefused(f"the build reports date_context={cfg['date_context']}, its declared edits leave "
                             f"date_context={date_expected}")
    return cfg


def events_line_evidence(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip() and json.loads(line).get("payload_lines") is not None:
                return True
    return False


def read_record(states):
    p = os.path.join(states, RECORD)
    if not os.path.exists(p):
        return None
    rec = json.load(open(p, encoding="utf-8"))
    if rec.get("version") != VERSION or not isinstance(rec.get("date_context"), bool) \
            or not isinstance(rec.get("line_evidence"), bool):
        raise WitnessRefused(f"{p}: an unknown configuration record")
    return rec


def check_witness(states, events=None, engine=None, expect=None):
    """States consumed as a witness (see the module's description). engine: a configuration from
    engine_config (the replaying engine must be configured as the witness was); expect: a dict of
    fields the record must have. Returns the record, or None for states without a record and
    without line evidence."""
    rec = read_record(states)
    lines = events_line_evidence(events) if events else None
    if rec is None:
        if lines or lines is None and (engine or expect):
            raise WitnessRefused(f"{states}: no configuration record ({RECORD})"
                                 + (" and its events carry line evidence" if lines else ""))
        return None
    check(rec["line_evidence"], rec["date_context"])
    if rec.get("status") not in (None, "ok"):
        raise ConfigRefused(f"{states}: configuration record status {rec.get('status')}")
    if lines is not None and rec["line_evidence"] != lines:
        raise WitnessRefused(f"{states}: the record says line_evidence={rec['line_evidence']}, its events "
                             f"{'carry' if lines else 'do not carry'} line evidence")
    if engine is not None and rec["date_context"] != engine["date_context"]:
        raise WitnessRefused(f"{states}: produced with date_context={rec['date_context']}, consumed with an "
                             f"engine whose date_context={engine['date_context']}")
    for k, v in (expect or {}).items():
        if rec.get(k) != v:
            raise WitnessRefused(f"{states}: produced with {k}={rec.get(k)}, expected {k}={v}")
    return rec


def check_run(run, engine=None):
    return check_witness(os.path.join(run, "states"), events=os.path.join(run, "events.jsonl"),
                         engine=engine_config(engine) if engine else None)


def guard_runs(tool, *runs):
    """For a tool that reads run directories (DIR/states, DIR/events.jsonl) or states directories:
    refuses (exits 3 or 4) any produced under an invalid configuration or unrecorded while its
    events carry line evidence. Runs of different valid configurations may be compared."""
    for r in runs:
        states = os.path.join(r, "states") if os.path.isdir(os.path.join(r, "states")) else r
        ev = os.path.join(r, "events.jsonl")
        try:
            check_witness(states, events=ev if os.path.exists(ev) else None)
        except (ConfigRefused, WitnessRefused) as e:
            refuse(e, tool)


def refuse(e, tool="a3_engine_config"):
    """Exits with the refusal's distinct status."""
    sys.stderr.write(f"{tool}: {e}\n")
    sys.exit(e.code)


# ---- self-test ----------------------------------------------------------------------------------

def _raises(cls, f, *a, **k):
    try:
        f(*a, **k)
    except cls:
        return True
    return False


def _fixture(tmp, lines):
    """A base, and events (a commencement and a re-enactment of § 1 whose payload holds
    "július 1."), with or without line evidence."""
    base = {"format": "cik-a3-mt-base/1", "bytes": 0, "fragments": [], "named": [], "units": [
        {"address": "", "kind": "act", "state": "awaiting", "text": "", "close": "", "title": None},
        {"address": "§ 1", "kind": "section", "state": "awaiting", "text": "1. § Egy.\n", "close": "",
         "title": None}]}
    bp = os.path.join(tmp, "base.json")
    json.dump(base, open(bp, "w", encoding="utf-8"), ensure_ascii=False)
    new = "1. § (1) Az első 2012. július 1. napján lép hatályba. (2) A második."
    b = new.encode("utf-8")
    re_ = {"id": "x", "instruction": "X#1", "instrument": "TV/2020/1", "op": "REENACT", "target": "§ 1",
           "new": new, "old": None, "effective": "2021-01-01", "promulgated": "2020-01-01", "position": [1, 0],
           "certain": True, "scope": {"kind": "whole", "n": None}, "all_occurrences": False}
    if lines:
        re_["payload_lines"] = {"bytes": len(b), "starts": [0, b.index(b"(1)"), b.index(b"(2)")]}
    com = {"id": "c", "instruction": "c", "instrument": "TV/2019/1", "op": "COMMENCE", "target": "",
           "effective": "2020-01-01", "promulgated": "2019-01-01", "position": [0, 0], "certain": True}
    ep = os.path.join(tmp, "events-lines.jsonl" if lines else "events-flat.jsonl")
    with open(ep, "w", encoding="utf-8") as f:
        for e in (com, re_):
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return bp, ep


def _apply(engine, bp, ep, out):
    shutil.rmtree(out, ignore_errors=True)
    return subprocess.run([str(engine), "--base", bp, "--events", ep, "--out", out, "--date", "2021-12-31"],
                          capture_output=True, text=True)


def self_test(engine=None):
    assert mechanisms(["lines", "date"]) == {"line_evidence": True, "date_context": True}
    assert mechanisms([]) == {"line_evidence": False, "date_context": False}
    assert mechanisms(["date"])["date_context"] and not mechanisms(["date"])["line_evidence"]
    assert _raises(ConfigRefused, mechanisms, ["lines", "geom", "act"])  # an increment without date
    assert _raises(ConfigRefused, mechanisms, {"lines", "ws", "gap", "memb"})  # leave-one-out `date`
    assert ConfigRefused.code == 3 and WitnessRefused.code == 4
    tmp = tempfile.mkdtemp(prefix="cik-cfg-")
    try:
        def states(rec, lines):
            d = tempfile.mkdtemp(dir=tmp)
            os.makedirs(os.path.join(d, "states"))
            if rec is not None:
                json.dump(rec, open(os.path.join(d, "states", RECORD), "w"))
            with open(os.path.join(d, "events.jsonl"), "w") as f:
                f.write(json.dumps({"id": "x", "payload_lines": {"bytes": 1, "starts": [0]} if lines else None}) + "\n")
            return os.path.join(d, "states"), os.path.join(d, "events.jsonl")
        R = lambda date, lines: {"version": VERSION, "date_context": date, "line_evidence": lines,
                                 "events_with_lines": int(lines), "status": "ok"}
        on, off = {"date_context": True}, {"date_context": False}
        s, e = states(R(True, True), True)
        assert check_witness(s, e, on)["line_evidence"]
        s, e = states(R(False, True), True)  # produced lines-without-date
        assert _raises(ConfigRefused, check_witness, s, e)
        s, e = states(R(False, False), False)  # a date-off run without lines, replayed with date on
        assert check_witness(s, e) and _raises(WitnessRefused, check_witness, s, e, on)
        assert check_witness(s, e, off)
        s, e = states(R(True, False), True)  # a record not of these events
        assert _raises(WitnessRefused, check_witness, s, e)
        s, e = states(None, True)  # unrecorded, with line evidence
        assert _raises(WitnessRefused, check_witness, s, e)
        s, e = states(None, False)  # unrecorded, without line evidence: the configuration cannot matter
        assert check_witness(s, e) is None and check_witness(s, e, on) is None
        s, e = states(R(True, True), True)
        assert _raises(WitnessRefused, check_witness, s, e, None, {"line_evidence": False})
        s, e = states({"version": "cik-ap-config/0", "date_context": True, "line_evidence": True}, True)
        assert _raises(WitnessRefused, check_witness, s, e)
        s, e = states(R(False, True), True)
        try:
            guard_runs("self-test", os.path.dirname(s))
            raise AssertionError("guard_runs accepted lines without the date context")
        except SystemExit as x:
            assert x.code == EXIT_INVALID, x.code
        s, e = states(None, True)
        try:
            guard_runs("self-test", os.path.dirname(s))
            raise AssertionError("guard_runs accepted an unrecorded run with line evidence")
        except SystemExit as x:
            assert x.code == EXIT_WITNESS, x.code
        s, e = states(R(True, True), True)
        guard_runs("self-test", os.path.dirname(s), s)
        if engine:
            c = engine_config(engine)
            assert c["date_context"] is True, c
            assert check_build(c, True) and _raises(WitnessRefused, check_build, c, False)
            bp, ep = _fixture(tmp, True)
            out = os.path.join(tmp, "out")
            r = _apply(engine, bp, ep, out)
            assert r.returncode == 0, r.stderr
            rec = check_witness(out, ep, c)
            assert rec["date_context"] and rec["line_evidence"] and rec["events_with_lines"] == 1, rec
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("a3_engine_config: self-test passed")


# ---- scratch builds and planted mutants -----------------------------------------------------------

# the edits that switch the date context off: the run driver's (p23int_runs.py ENGINE_OFF["date"],
# formal/structure month-context-dropped), and either call site's
DATE_OFF = {
    "date-context-never": ("src/apply/split.c",
                           "    if (!t || !word_before(t, p, &b, &e) || !month_word(t, b, e))\n        return AP_DATE_NONE;",
                           "    if (!t || !word_before(t, p, &b, &e) || !month_word(t, b, e) || 1)\n        return AP_DATE_NONE;"),
    "date-ignored-by-split": ("src/apply/split.c",
                              "            if (dc == AP_DATE_DAY)\n                continue; /* an ordinal day after a month name, never a label */\n            if (dc == AP_DATE_AMBIGUOUS) {\n                refuse(",
                              "            if (0)\n                continue;\n            if (dc == AP_DATE_AMBIGUOUS) {\n                refuse("),
    "date-ignored-by-payload-bounds": ("src/apply/split.c",
                                       "            if (dc == AP_DATE_DAY)\n                continue; /* an ordinal day after a month name, never a label */\n            if (dc == AP_DATE_AMBIGUOUS) {\n                pb_refuse(",
                                       "            if (0)\n                continue;\n            if (dc == AP_DATE_AMBIGUOUS) {\n                pb_refuse("),
}
# planted mutants that re-allow the invalid configuration (or lose its record): (name, the build
# they are planted in, file, from, to). Each must make the scratch control's expectation fail.
MUTANTS = [
    ("rule accepts lines without date", "date-context-never", "src/apply/apply.c",
     "    return line_evidence && !date_context ? AP_CFG_LINES_WITHOUT_DATE : AP_CFG_OK;", "    return AP_CFG_OK;"),
    ("probe always reports the date context", "date-context-never", "src/apply/split.c",
     "    *out = split_ok && pb_ok;", "    *out = split_ok || !pb_ok || 1;"),
    ("prepare does not refuse", "date-context-never", "src/apply/apply.c",
     "    if (cfg.status != AP_CFG_OK)\n        return cik_fail(", "    if (0)\n        return cik_fail("),
    ("amend-apply maps the refusal to a generic error", "date-context-never", "test/amend_apply.c",
     "        if (st0.cfg.status != AP_CFG_OK) {", "        if (0) {"),
    ("no configuration record", None, "test/amend_apply.c",
     "    write_config(out, &st0.cfg, ev, n);\n", ""),
    ("record says date context on", "date-ignored-by-split", "test/amend_apply.c",
     "            AP_CONFIG_RECORD, c->date_context ? \"true\" : \"false\",", "            AP_CONFIG_RECORD, \"true\","),
]
SOURCES = ["src/core/foundation.c", "src/apply/split.c", "src/apply/apply.c", "test/amend_apply.c"]


def _edit(tree, f, a, b):
    p = tree / f
    t = p.read_text(encoding="utf-8")
    if t.count(a) != 1:
        raise SystemExit(f"a3_engine_config: an edit of {f} occurs {t.count(a)} times")
    p.write_text(t.replace(a, b), encoding="utf-8")


def _build(cc, edits, d):
    tree = Path(d)
    for sub in ("src", "include", "test"):
        shutil.copytree(ROOT / sub, tree / sub)
    for f, a, b in edits:
        _edit(tree, f, a, b)
    exe = tree / "amend-apply"
    r = subprocess.run([cc, "-std=c11", "-O1", "-I", str(tree / "include"), '-DCIK_VERSION_STRING="0"',
                        *[str(tree / s) for s in SOURCES], "-o", str(exe)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("a3_engine_config: build failed: " + r.stderr[:600])
    return exe


def expect(engine, date_on, tmp):
    """The boundary's behaviour on a build with (date_on) or without the date context; returns the
    failed expectations (empty: as required)."""
    bad = []
    try:
        c = engine_config(engine)
        if c["date_context"] != date_on:
            bad.append(f"--engine-config date_context={c['date_context']}")
    except WitnessRefused as e:
        bad.append(str(e))
    for lines in (True, False):
        bp, ep = _fixture(tmp, lines)
        out = os.path.join(tmp, "out")
        r = _apply(engine, bp, ep, out)
        if lines and not date_on:
            if r.returncode != EXIT_INVALID or "lines-without-date" not in r.stderr:
                bad.append(f"lines on a date-off build: exit {r.returncode}, not refused with {EXIT_INVALID}")
            if os.path.exists(out):
                bad.append("lines on a date-off build: output written")
            continue
        if r.returncode:
            bad.append(f"lines={lines}: exit {r.returncode}: {r.stderr[-300:]}")
            continue
        try:
            rec = check_witness(out, ep, {"date_context": date_on})
            if rec is None or rec["date_context"] != date_on:
                bad.append(f"lines={lines}: record {rec}")
        except (ConfigRefused, WitnessRefused) as e:
            bad.append(f"lines={lines}: {e}")
    return bad


def scratch_control(cc):
    results = {"builds": {}, "mutants": {}}
    with tempfile.TemporaryDirectory(prefix="cik-cfg-scratch-") as tmp:
        builds = {None: []} | {k: [v] for k, v in DATE_OFF.items()}
        os.makedirs(os.path.join(tmp, "w"))
        for name, edits in builds.items():
            exe = _build(cc, edits, os.path.join(tmp, "b-" + (name or "committed")))
            bad = expect(exe, name is None, os.path.join(tmp, "w"))
            results["builds"][name or "committed"] = bad or "as required"
        for i, (name, on, f, a, b) in enumerate(MUTANTS):
            exe = _build(cc, builds[on] + [(f, a, b)], os.path.join(tmp, f"m{i}"))
            bad = expect(exe, on is None, os.path.join(tmp, "w"))
            results["mutants"][name] = "caught: " + bad[0] if bad else "SURVIVED"
    print(json.dumps(results, indent=1, ensure_ascii=False))
    fail = [k for k, v in results["builds"].items() if v != "as required"]
    fail += [k for k, v in results["mutants"].items() if v == "SURVIVED"]
    if fail:
        sys.exit(f"a3_engine_config: scratch control failed: {fail}")
    print(f"a3_engine_config: scratch control: {len(builds)} builds as required, "
          f"{len(MUTANTS)}/{len(MUTANTS)} mutants caught")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", nargs="?", choices=("engine", "mechanisms", "check-run"))
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--engine")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--scratch-control", action="store_true")
    ap.add_argument("--cc", default=os.environ.get("CC", "cc"))
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test(a.engine)
    if a.scratch_control:
        return scratch_control(a.cc)
    try:
        if a.cmd == "engine":
            print(json.dumps(engine_config(a.arg)))
        elif a.cmd == "mechanisms":
            print(json.dumps(mechanisms([x for x in (a.arg or "").split(",") if x])))
        elif a.cmd == "check-run":
            print(json.dumps(check_run(a.arg, a.engine)))
        else:
            ap.error("a command, --self-test or --scratch-control")
    except (ConfigRefused, WitnessRefused) as e:
        refuse(e)


if __name__ == "__main__":
    main(sys.argv[1:])
