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

**The run validator** (A3 Phase 2.3, docs/a3/mt-p23-guard.md): every tool that reads reconstruction
output (a run's states, events, manifest or other files) reads it through this module, and only
through it (tools/a3_run_guard_check.py --lint):

  G = guard(TOOL, args)          one per invocation; args holds --legacy-run (add_legacy_argument)
  run = G.open(DIR[, engine=])   a sealed run (DIR/run-manifest.json): a validated Run, or exit
                                 3 (lines without the date context), 4 (a missing or inconsistent
                                 configuration) or 5 (a stale one); see _validate_run
  run = G.open_events(DIR/events.jsonl)   the same, for a run named by its events
  run = G.open_states(STATES, EVENTS[, engine=, expect=])
                                 a producer's own engine output before its driver seals it: the
                                 witness check (a record that exists, is current and valid, of the
                                 events and of the consuming engine)
  G.ready()                      every run is open (the controls' probe stops here)
  G.dump / G.dumps / G.text      a report, labelled in legacy mode

A Run is made only by the validator and is immutable; readers take states, events and files from
it (run.state(date), run.applied(date), run.events(), run.file(name), ...). Legacy mode
(--legacy-run REASON, historical reproduction only) admits refused runs unqualified: every report
line and JSON report the tool emits is labelled "legacy, not qualified". Nothing falls back to it.

  a3_engine_config.py engine ENG
  a3_engine_config.py mechanisms lines,date,...
  a3_engine_config.py check-run DIR [--engine ENG]    validates a sealed run (exit 0, 3, 4 or 5)
  a3_engine_config.py --self-test [--engine ENG]
  a3_engine_config.py --scratch-control [--cc CC]     scratch builds and planted mutants

Python standard library only.
"""
import argparse
import hashlib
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
MANIFEST = "run-manifest.json"
STATES = "states"
EVENTS = "events.jsonl"
LEGACY_MARK = "legacy-run.json"  # a producer's output made under legacy mode
LEGACY_LABEL = "legacy, not qualified"
EXIT_INVALID = 3  # line evidence without the date context
EXIT_WITNESS = 4  # a missing, foreign or mismatched configuration record
EXIT_STALE = 5  # a configuration, engine, ledger or output that no longer matches the run's record


class RunRefused(Exception):
    """A run (or states) the validator refuses. kind: lines-without-date, missing, inconsistent,
    stale."""
    code = EXIT_WITNESS
    kind = "inconsistent"

    def __init__(self, msg, kind=None):
        super().__init__(msg)
        if kind is not None:
            self.kind = kind


class ConfigRefused(RunRefused):
    code = EXIT_INVALID
    kind = "lines-without-date"


class WitnessRefused(RunRefused):
    code = EXIT_WITNESS
    kind = "inconsistent"


class StaleRun(RunRefused):
    code = EXIT_STALE
    kind = "stale"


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
    r = subprocess.run([str(engine), "--engine-config"], capture_output=True, text=True, encoding="utf-8")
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


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def _events_lines(path):
    """(any event carries line evidence, how many do)"""
    n = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip() and json.loads(line).get("payload_lines") is not None:
                n += 1
    return n > 0, n


def _schema(v, current=VERSION):
    """'current', 'older' (the same schema family, an earlier version) or 'unknown'."""
    if v == current:
        return "current"
    fam, _, n = current.rpartition("/")
    if isinstance(v, str) and v.startswith(fam + "/") and v[len(fam) + 1:].isdigit() and int(v[len(fam) + 1:]) < int(n):
        return "older"
    return "unknown"


def _record_fields(rec, where):
    """A configuration record (amend-apply's DIR/engine-config.json, or the manifest's copy)."""
    if not isinstance(rec, dict):
        raise WitnessRefused(f"{where}: the configuration record is not an object", "inconsistent")
    s = _schema(rec.get("version"))
    if s == "older":
        raise StaleRun(f"{where}: configuration schema {rec.get('version')} is older than the current {VERSION}")
    if s != "current" or not isinstance(rec.get("date_context"), bool) \
            or not isinstance(rec.get("line_evidence"), bool):
        raise WitnessRefused(f"{where}: an unknown configuration record {rec}", "inconsistent")
    check(rec["line_evidence"], rec["date_context"])
    if rec.get("status") not in (None, "ok"):
        raise ConfigRefused(f"{where}: configuration record status {rec.get('status')}")
    return rec


def _read_record(states):
    p = os.path.join(states, RECORD)
    if not os.path.exists(p):
        return None
    try:
        rec = json.load(open(p, encoding="utf-8"))
    except ValueError as e:
        raise WitnessRefused(f"{p}: not JSON ({e})", "inconsistent") from None
    return _record_fields(rec, p)


def _check_witness(states, events=None, engine=None, expect=None):
    """States as a configuration witness: their record must exist, be current and valid, be of their
    events (line evidence and the count of events carrying it), and agree with the consuming engine's
    configuration (engine, from engine_config) and the caller's expectations (expect). Returns the
    record."""
    if not os.path.isdir(states):
        raise WitnessRefused(f"{states}: no states directory", "missing")
    rec = _read_record(states)
    if rec is None:
        raise WitnessRefused(f"{states}: no configuration record ({RECORD})", "missing")
    if events is not None:
        if not os.path.exists(events):
            raise WitnessRefused(f"{events}: no events", "missing")
        lines, n = _events_lines(events)
        if rec["line_evidence"] != lines:
            raise WitnessRefused(f"{states}: the record says line_evidence={rec['line_evidence']}, its events "
                                 f"{'carry' if lines else 'do not carry'} line evidence")
        if "events_with_lines" in rec and rec["events_with_lines"] != n:
            raise WitnessRefused(f"{states}: the record counts {rec['events_with_lines']} events with line "
                                 f"evidence, its events hold {n}")
    if engine is not None and rec["date_context"] != engine["date_context"]:
        raise WitnessRefused(f"{states}: produced with date_context={rec['date_context']}, consumed with an "
                             f"engine whose date_context={engine['date_context']}")
    for k, v in (expect or {}).items():
        if rec.get(k) != v:
            raise WitnessRefused(f"{states}: produced with {k}={rec.get(k)}, expected {k}={v}")
    return rec


def _pairs(o, key=""):
    """every {path, sha256} the manifest records (inputs, outputs, ledger, census, ...)"""
    if isinstance(o, dict):
        if isinstance(o.get("path"), str) and isinstance(o.get("sha256"), str):
            yield key, o["path"], o["sha256"]
        for k, v in o.items():
            yield from _pairs(v, f"{key}.{k}" if key else k)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from _pairs(v, f"{key}[{i}]")


# run outputs the manifest records by digest only (top-level key -> file in the run directory)
DIGEST_FILES = {"payloads_sha256": "payloads.jsonl", "layout_sha256": "layout.jsonl",
                "fidelity-log_sha256": "fidelity-log.json"}


def _validate_run(run, engine=None, _depth=0):
    """A sealed run directory (DIR/run-manifest.json, DIR/states/, DIR/events.jsonl). Refuses (raises
    RunRefused) a run whose configuration is
    - missing: no manifest, no `configuration` in it, no record beside the states, no events;
    - inconsistent: declared, engine and record disagree, the record beside the states is not the
      manifest's, its digest is not the one the manifest records (the witness hash), the record is
      not of the events, a consensus run's plain run has another record;
    - lines-without-date (exit 3);
    - stale: a configuration schema older than the current one; events, states or a recorded output
      or input (ledger, base, dates, ...) whose digest no longer matches the manifest; a consensus
      run whose plain run's manifest or engine digest is not the one recorded; a consuming engine
      (engine=) whose binary is not the run's.
    Returns (manifest, record)."""
    if not os.path.isdir(run):
        raise WitnessRefused(f"{run}: not a run directory", "missing")
    if os.path.exists(os.path.join(run, LEGACY_MARK)):
        raise WitnessRefused(f"{run}: produced under legacy mode ({LEGACY_MARK})", "inconsistent")
    mp = os.path.join(run, MANIFEST)
    if not os.path.exists(mp):
        raise WitnessRefused(f"{run}: no run manifest ({MANIFEST})", "missing")
    try:
        m = json.load(open(mp, encoding="utf-8"))
    except ValueError as e:
        raise WitnessRefused(f"{mp}: not JSON ({e})", "inconsistent") from None
    c = m.get("configuration") if isinstance(m, dict) else None
    if not isinstance(c, dict):
        raise WitnessRefused(f"{run}: the manifest records no configuration", "missing")
    for k in ("declared", "engine", "record"):
        if not isinstance(c.get(k), dict):
            raise WitnessRefused(f"{run}: the manifest's configuration has no `{k}`", "missing")
    decl, eng, rec = c["declared"], c["engine"], c["record"]
    if not isinstance(decl.get("line_evidence"), bool) or not isinstance(decl.get("date_context"), bool):
        raise WitnessRefused(f"{run}: the declared configuration is not of the current schema", "inconsistent")
    check(decl["line_evidence"], decl["date_context"])
    _record_fields(rec, f"{mp} (configuration.record)")
    if _schema(eng.get("version")) == "older":
        raise StaleRun(f"{run}: the engine reports configuration schema {eng.get('version')}, older than {VERSION}")
    if _schema(eng.get("version")) != "current" or not isinstance(eng.get("date_context"), bool):
        raise WitnessRefused(f"{run}: an unknown engine configuration {eng}", "inconsistent")
    if {k: decl[k] for k in ("line_evidence", "date_context")} != \
            {k: rec[k] for k in ("line_evidence", "date_context")}:
        raise WitnessRefused(f"{run}: declared {decl} is not the record {rec}", "inconsistent")
    if eng["date_context"] != rec["date_context"]:
        raise WitnessRefused(f"{run}: the engine reports date_context={eng['date_context']}, the record "
                             f"{rec['date_context']}", "inconsistent")
    me = m.get("engine")
    if not isinstance(me, dict) or not isinstance(me.get("binary_sha256"), str):
        raise WitnessRefused(f"{run}: the manifest records no engine digest", "missing")
    if "configuration" in me and me["configuration"] != eng:
        raise WitnessRefused(f"{run}: the manifest's engine configuration differs from configuration.engine",
                             "inconsistent")
    states = os.path.join(run, STATES)
    srec_path = os.path.join(states, RECORD)
    if not os.path.exists(srec_path):
        raise WitnessRefused(f"{run}: no configuration record beside the states ({RECORD})", "missing")
    srec = _read_record(states)
    if srec != rec:
        raise WitnessRefused(f"{run}: the states' record {srec} is not the manifest's {rec}", "inconsistent")
    ms = m.get("states")
    if not isinstance(ms, dict) or ms.get(RECORD) != _sha(srec_path):
        raise WitnessRefused(f"{run}: the record's digest is not the one the manifest records (witness hash)",
                             "inconsistent")
    ev = os.path.join(run, EVENTS)
    if not os.path.exists(ev):
        raise WitnessRefused(f"{run}: no events ({EVENTS})", "missing")
    me_ev = m.get("events")
    if not isinstance(me_ev, dict) or me_ev.get("sha256") != _sha(ev):
        raise StaleRun(f"{run}: the events are not the ones the manifest records")
    _check_witness(states, events=ev)
    have = sorted(os.listdir(states))
    if have != sorted(ms):
        extra, lost = sorted(set(have) - set(ms)), sorted(set(ms) - set(have))
        raise StaleRun(f"{run}: the states are not the ones the manifest records (extra {extra[:3]}, "
                       f"missing {lost[:3]})")
    for f in have:
        if _sha(os.path.join(states, f)) != ms[f]:
            raise StaleRun(f"{run}: states/{f} is not the file the manifest records")
    for key, f in DIGEST_FILES.items():
        if key in m and os.path.exists(os.path.join(run, f)) and _sha(os.path.join(run, f)) != m[key]:
            raise StaleRun(f"{run}: {f} is not the file the manifest records")
    led = [(k, s) for k, _, s in _pairs(m) if k.split(".")[-1] == "ledger"]
    if len({s for _, s in led}) > 1:
        raise StaleRun(f"{run}: the manifest records different ledger digests {led}")
    for key, p, s in _pairs(m):
        if not os.path.exists(p):
            raise StaleRun(f"{run}: the recorded {key} ({p}) is no longer available")
        if _sha(p) != s:
            raise StaleRun(f"{run}: the recorded {key} ({p}) has changed since the run (digest)")
    plain = m.get("plain")
    if plain is not None:
        if _depth:
            raise WitnessRefused(f"{run}: a plain run that names a plain run", "inconsistent")
        pp = plain.get("path") if isinstance(plain, dict) else None
        if not isinstance(pp, str):
            raise WitnessRefused(f"{run}: the manifest names no plain run path", "inconsistent")
        pmp = os.path.join(pp, MANIFEST)
        if not os.path.exists(pmp) or _sha(pmp) != plain.get("run_manifest_sha256"):
            raise StaleRun(f"{run}: the plain run's manifest is not the one recorded")
        pm, prec = _validate_run(pp, _depth=1)
        if pm["engine"]["binary_sha256"] != me["binary_sha256"]:
            raise StaleRun(f"{run}: the plain run's engine digest is not this run's")
        if prec != rec:
            raise WitnessRefused(f"{run}: the plain run's record {prec} is not this run's {rec}", "inconsistent")
    if engine is not None:
        cfg = engine_config(engine)
        if cfg["date_context"] != rec["date_context"]:
            raise WitnessRefused(f"{run}: produced with date_context={rec['date_context']}, consumed with an "
                                 f"engine whose date_context={cfg['date_context']}")
        if _sha(engine) != me["binary_sha256"]:
            raise StaleRun(f"{run}: the consuming engine {engine} is not the run's engine (binary digest)")
    return m, rec


# ---- the validated run --------------------------------------------------------------------------

_KEY = object()


class Run:
    """A run the validator has accepted, or (legacy mode only) admitted unqualified. Only the
    validator makes one (Guard.open, Guard.open_events, Guard.open_states); readers take run output
    from it, never from a path."""
    __slots__ = ("_path", "_states", "_events", "_manifest", "_record", "_sealed", "_refusal")

    def __init__(self, key, path, states, events, manifest, record, sealed, refusal):
        if key is not _KEY:
            raise TypeError("a Run is made only by the validator (a3_engine_config.guard)")
        for k, v in (("_path", path), ("_states", states), ("_events", events), ("_manifest", manifest),
                     ("_record", record), ("_sealed", sealed), ("_refusal", refusal)):
            object.__setattr__(self, k, v)

    def __setattr__(self, k, v):
        raise AttributeError("a Run is immutable")

    path = property(lambda s: s._path)
    states_dir = property(lambda s: s._states)
    events_path = property(lambda s: s._events)
    record = property(lambda s: dict(s._record) if s._record else None)
    manifest = property(lambda s: json.loads(json.dumps(s._manifest)) if s._manifest is not None else None)
    sealed = property(lambda s: s._sealed)
    refusal = property(lambda s: s._refusal)
    # a run is qualified only when it was validated (sealed, nothing refused)
    qualified = property(lambda s: s._sealed and s._refusal is None)

    def __repr__(self):
        return f"Run({self._path!r}, {'qualified' if self.qualified else LEGACY_LABEL})"

    def describe(self):
        return {"path": self._path, "qualified": self.qualified, "sealed": self._sealed,
                "refusal": self._refusal}

    @property
    def record_path(self):
        """the states' configuration record (a producer copies it to states it derives)"""
        return os.path.join(self._states, RECORD)

    def state_path(self, date, kind="state"):
        suffix = {"state": ".jsonl", "applied": ".applied.json", "changes": ".changes.jsonl"}[kind]
        return os.path.join(self._states, date + suffix)

    def dates(self):
        return sorted(f[:-len(".applied.json")] for f in os.listdir(self._states) if f.endswith(".applied.json"))

    def state_dates(self):
        return sorted(f[:-len(".jsonl")] for f in os.listdir(self._states)
                      if f.endswith(".jsonl") and not f.endswith(".changes.jsonl"))

    def state_files(self):
        return sorted(f for f in os.listdir(self._states) if f != RECORD)

    def has_state(self, date, kind="state"):
        return os.path.exists(self.state_path(date, kind))

    def units(self, date):
        return _jsonl(self.state_path(date))

    def state(self, date):
        return {u["address"]: u for u in self.units(date)}

    def applied(self, date):
        with open(self.state_path(date, "applied"), encoding="utf-8") as f:
            return json.load(f)

    def changes(self, date):
        p = self.state_path(date, "changes")
        return _jsonl(p) if os.path.exists(p) else []

    def events(self):
        return _jsonl(self._events)

    def file(self, name):
        """another file of the run (base.json, payloads.jsonl, census.json, ...)"""
        if os.path.isabs(name) or ".." in name.split("/") or name.split("/")[0] in (STATES, MANIFEST):
            raise ValueError(f"{name}: not a run file (states and the manifest are read through the Run)")
        return os.path.join(self._path, name)

    def glob(self, pattern):
        """the run's files (not states, not the manifest) matching pattern, sorted"""
        import fnmatch
        return [self.file(f) for f in sorted(os.listdir(self._path))
                if fnmatch.fnmatch(f, pattern) and f not in (STATES, MANIFEST)]

    def has_file(self, name):
        return os.path.exists(self.file(name))

    def json(self, name):
        with open(self.file(name), encoding="utf-8") as f:
            return json.load(f)

    def jsonl(self, name):
        return _jsonl(self.file(name))


class RunLayout:
    """Where a producer writes a run's engine input and output (its events, its states). Not a
    reader: what is written there is read back through Guard.open_states(..., unsealed=True) or,
    once sealed by its driver's manifest, Guard.open."""
    __slots__ = ("dir", "states", "events", "manifest", "record")

    def __init__(self, d):
        self.dir = d
        self.states = os.path.join(d, STATES)
        self.events = os.path.join(d, EVENTS)
        self.manifest = os.path.join(d, MANIFEST)
        self.record = os.path.join(d, STATES, RECORD)

    def state_path(self, date, kind="state"):
        suffix = {"state": ".jsonl", "applied": ".applied.json", "changes": ".changes.jsonl"}[kind]
        return os.path.join(self.states, date + suffix)


def layout(d):
    return RunLayout(d)


# ---- the guard: one per tool invocation ---------------------------------------------------------

class _Labelled:
    """A text stream whose every line starts with the legacy label."""

    def __init__(self, stream, prefix):
        self._s, self._p, self._bol = stream, prefix, True

    def write(self, s):
        out = []
        for part in s.splitlines(keepends=True):
            if self._bol:
                out.append(self._p)
            out.append(part)
            self._bol = part.endswith("\n")
        self._s.write("".join(out))
        return len(s)

    def __getattr__(self, k):
        return getattr(self._s, k)


def add_legacy_argument(ap):
    ap.add_argument("--legacy-run", metavar="REASON", default=None,
                    help="historical reproduction only: admit runs the configuration validator refuses; "
                         f"every output is labelled \"{LEGACY_LABEL}\" (docs/a3/mt-p23-guard.md)")
    return ap


class Guard:
    """The validator's session for one tool invocation. Every run the tool reads is opened here."""

    def __init__(self, key, tool, legacy):
        if key is not _KEY:
            raise TypeError("a Guard is made by a3_engine_config.guard")
        self.tool, self.legacy, self.runs, self._ready = tool, legacy, [], False

    @property
    def qualified(self):
        return self.legacy is None and all(r.qualified for r in self.runs)

    @property
    def label(self):
        return "qualified" if self.qualified else LEGACY_LABEL

    def _admit(self, e, path, states, events, sealed):
        if self.legacy is None:
            sys.stderr.write(f"{self.tool}: run refused ({e.kind}): {e}\n")
            sys.exit(e.code)
        msg = f"{e.kind}: {e}"
        sys.stderr.write(f"{self.tool}: {LEGACY_LABEL}: admitted a refused run ({msg})\n")
        r = Run(_KEY, path, states, events, None, None, sealed, msg)
        self.runs.append(r)
        return r

    def open(self, path, engine=None):
        """A sealed run directory, validated (see _validate_run). Refused: exit 3, 4 or 5."""
        path = os.path.realpath(path)
        try:
            m, rec = _validate_run(path, engine=engine)
        except RunRefused as e:
            return self._admit(e, path, os.path.join(path, STATES), os.path.join(path, EVENTS), True)
        r = Run(_KEY, path, os.path.join(path, STATES), os.path.join(path, EVENTS), m, rec, True, None)
        self.runs.append(r)
        return r

    def open_events(self, events_path):
        """A run's events, named by their file: they must be DIR/events.jsonl of a run open() accepts."""
        p = os.path.realpath(events_path)
        if os.path.basename(p) != EVENTS:
            e = WitnessRefused(f"{events_path}: not a run's events ({EVENTS} of a run directory)", "missing")
            return self._admit(e, os.path.dirname(p), os.path.join(os.path.dirname(p), STATES), p, True)
        return self.open(os.path.dirname(p))

    def open_states(self, states, events, engine=None, expect=None, binary=None, unsealed=False):
        """States. Inside a sealed run (DIR/states beside DIR/run-manifest.json) they are opened as
        the run (binary: the consuming engine's path, for its digest). Anywhere else they are refused
        (missing) unless the caller declares them unsealed: a producer's own engine output, read back
        before its driver seals the run, or an auxiliary state directory beside a validated run. Then
        the record must exist, be current and valid, be of the events and of the consuming engine
        (engine: an engine_config) and of the caller's expectations (expect)."""
        states = os.path.realpath(states)
        parent = os.path.dirname(states)
        if os.path.basename(states) == STATES and os.path.exists(os.path.join(parent, MANIFEST)):
            r = self.open(parent, engine=binary)
            if r.qualified and events is not None and os.path.realpath(events) != r.events_path:
                return self._admit(WitnessRefused(f"{events}: not the events of the run {parent}"),
                                   parent, states, events, True)
            return r
        # an unsealed run's directory: DIR for DIR/states (its other files: driver.json, ...)
        home = parent if os.path.basename(states) == STATES else states
        if not unsealed:
            return self._admit(WitnessRefused(f"{states}: no run manifest ({MANIFEST}): states outside a sealed "
                                              "run", "missing"), home, states, events, False)
        try:
            rec = _check_witness(states, events=events, engine=engine, expect=expect)
        except RunRefused as e:
            return self._admit(e, home, states, events, False)
        return Run(_KEY, home, states, events, None, rec, False, None)

    def qualification(self):
        return {"qualified": self.qualified, "label": self.label, "legacy_reason": self.legacy,
                "runs": [r.describe() for r in self.runs]}

    def labelled(self, obj):
        """obj as the tool emits it: in legacy mode a dict carries `qualification` (first), anything
        else is wrapped."""
        if self.legacy is None:
            return obj
        if isinstance(obj, dict):
            return {"qualification": self.qualification(), **{k: v for k, v in obj.items() if k != "qualification"}}
        return {"qualification": self.qualification(), "data": obj}

    def dump(self, obj, dest, **kw):
        """json.dump of a report (dest: a path or a text file)"""
        if isinstance(dest, (str, os.PathLike)):
            with open(dest, "w", encoding="utf-8") as f:
                json.dump(self.labelled(obj), f, **kw)
        else:
            json.dump(self.labelled(obj), dest, **kw)

    def dumps(self, obj, **kw):
        return json.dumps(self.labelled(obj), **kw)

    def text(self, s):
        """a text report (markdown, plain lines): every line labelled in legacy mode"""
        if self.legacy is None:
            return s
        return "".join(f"[{LEGACY_LABEL}] " + x for x in s.splitlines(keepends=True))

    def ready(self):
        """Every run is open. With CIK_RUN_GUARD_PROBE=1 (the negative controls) the tool stops here
        and reports what the validator decided."""
        self._ready = True
        if os.environ.get("CIK_RUN_GUARD_PROBE") == "1":
            out = getattr(sys.stdout, "_s", sys.stdout)
            out.write(json.dumps({"probe": self.tool, **self.qualification()}, ensure_ascii=False) + "\n")
            out.flush()
            sys.exit(0)
        return self


def guard(tool, args):
    """The validator for a tool invocation. args: the parsed arguments, which must hold legacy_run
    (add_legacy_argument). Legacy mode is only ever explicit: --legacy-run REASON, with a reason."""
    if not hasattr(args, "legacy_run"):
        raise TypeError(f"{tool}: the tool must add --legacy-run (a3_engine_config.add_legacy_argument)")
    legacy = args.legacy_run
    if legacy is not None:
        if not legacy.strip():
            sys.stderr.write(f"{tool}: --legacy-run needs a stated reason\n")
            sys.exit(2)
        if not isinstance(sys.stdout, _Labelled):
            sys.stdout = _Labelled(sys.stdout, f"[{LEGACY_LABEL}] ")
            sys.stderr = _Labelled(sys.stderr, f"[{LEGACY_LABEL}] ")
        sys.stderr.write(f"{tool}: legacy mode ({legacy}): output is {LEGACY_LABEL}\n")
    return Guard(_KEY, tool, legacy)


def refuse(e, tool="a3_engine_config"):
    """Exits with the refusal's distinct status."""
    sys.stderr.write(f"{tool}: run refused ({e.kind}): {e}\n")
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
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


# ---- fixture runs (the self-test and the consumer controls, tools/a3_run_guard_check.py) ----------

FIXTURE_DATES = ("2020-01-01", "2026-12-31")
# what each fixture variant breaks, and the exit status the validator must refuse it with
VARIANTS = {
    "valid": 0,
    "no-manifest": EXIT_WITNESS,          # missing
    "no-configuration": EXIT_WITNESS,     # missing: a manifest from before the configuration record
    "no-record": EXIT_WITNESS,            # missing: no record beside the states
    "declared-differs": EXIT_WITNESS,     # inconsistent: declared != record
    "engine-differs": EXIT_WITNESS,       # inconsistent: engine != record
    "record-differs": EXIT_WITNESS,       # inconsistent: the states' record is not the manifest's
    "witness-hash": EXIT_WITNESS,         # inconsistent: the record's digest is not the manifest's
    "events-lines-differ": EXIT_WITNESS,  # inconsistent: the record is not of the events
    "events-changed": EXIT_STALE,         # stale: events changed after the run
    "states-changed": EXIT_STALE,         # stale: a state file changed after the run
    "ledger-changed": EXIT_STALE,         # stale: the recorded ledger is no longer the run's
    "ledger-digests-differ": EXIT_STALE,  # stale: two ledger digests in one manifest
    "schema-older": EXIT_STALE,           # stale: an older configuration schema
    "plain-engine-differs": EXIT_STALE,   # stale: a consensus run whose plain run had another engine
    "lines-without-date": EXIT_INVALID,   # line evidence without the date context
    "legacy-output": EXIT_WITNESS,        # a producer's output made in legacy mode
}


def _write_json(p, o):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


def make_run(d, variant="valid", lines=True, plain=None, units=None, changes=None, applied=None, events=None,
             files=None, no_changes=False, binary=None):
    """A synthetic sealed run at d (a directory to create) as a run driver writes it, broken as the
    variant says. plain: a plain run directory (makes d a consensus run). units, changes, applied:
    {date: [...]} (the states; default one unit at FIXTURE_DATES); events: the events (default one
    commencement); files: {name: object} written as JSON into the run; no_changes: no change logs;
    binary: the engine binary the manifest records (its digest; default a placeholder). Returns d."""
    if variant not in VARIANTS:
        raise ValueError(variant)
    date = variant != "lines-without-date"
    st = os.path.join(d, STATES)
    os.makedirs(st)
    unit = {"address": "§ 1", "kind": "section", "state": "in_force", "determined": True, "own_determined": True,
            "existence_determined": True, "text": "1. § Egy.", "own_text": "1. § Egy.", "title": None,
            "blockers": [], "in_force_determined": True, "in_force": True}
    units = units if units is not None else {dt: [unit] for dt in FIXTURE_DATES}
    for dt, us in units.items():
        with open(os.path.join(st, dt + ".jsonl"), "w", encoding="utf-8") as f:
            for u in us:
                f.write(json.dumps(u, ensure_ascii=False) + "\n")
        _write_json(os.path.join(st, dt + ".applied.json"), (applied or {}).get(dt, ["c"]))
        if no_changes:
            continue
        with open(os.path.join(st, dt + ".changes.jsonl"), "w", encoding="utf-8") as f:
            for c in (changes or {}).get(dt, []):
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
    ev = os.path.join(d, EVENTS)
    events = events if events is not None else [{"id": "c", "op": "COMMENCE", "target": "",
                                                 "effective": "2020-01-01"}]
    n_lines = 0
    with open(ev, "w", encoding="utf-8") as f:
        for i, e in enumerate(events):
            e = dict(e)
            if "payload_lines" not in e:
                e["payload_lines"] = {"bytes": 1, "starts": [0]} if lines and i == 0 else None
            n_lines += e["payload_lines"] is not None
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    lines = n_lines > 0
    _write_json(os.path.join(d, "base.json"), {"format": "cik-a3-mt-base/1", "units": []})
    for k, v in (files or {}).items():
        _write_json(os.path.join(d, k), v)
    ledger = os.path.join(d + ".ledger.json")
    _write_json(ledger, {"fixture": os.path.basename(d)})
    rec = {"version": VERSION, "date_context": date, "line_evidence": lines, "events_with_lines": n_lines,
           "status": "ok"}
    _write_json(os.path.join(st, RECORD), rec)
    eng = {"version": VERSION, "date_context": date, "line_evidence_requires": "date_context"}
    binary = _sha(binary) if binary else "f" * 64
    if plain is not None:
        binary = json.load(open(os.path.join(plain, MANIFEST), encoding="utf-8"))["engine"]["binary_sha256"]
        if variant == "plain-engine-differs":
            binary = "e" * 64
    m = {"version": "cik-a3-fixture-run/1", "config": os.path.basename(d),
         "ledger": {"version": "fixture", "path": ledger, "sha256": _sha(ledger)},
         "inputs": {"ledger": {"path": ledger, "sha256": _sha(ledger)}},
         "configuration": {"declared": {"line_evidence": lines, "date_context": date}, "engine": eng,
                           "record": dict(rec)},
         "engine": {"binary_sha256": binary, "configuration": eng},
         "events": {"path": ev, "sha256": _sha(ev), "events": 1}}
    if plain is not None:
        m["plain"] = {"path": plain, "run_manifest_sha256": _sha(os.path.join(plain, MANIFEST))}
    if variant == "no-configuration":
        del m["configuration"]
    elif variant == "declared-differs":
        m["configuration"]["declared"]["line_evidence"] = not lines
    elif variant == "engine-differs":
        m["configuration"]["engine"] = dict(eng, date_context=not date)
        m["engine"]["configuration"] = m["configuration"]["engine"]
    elif variant == "schema-older":
        for r in (rec, m["configuration"]["record"]):
            r["version"] = "cik-ap-config/0"
        _write_json(os.path.join(st, RECORD), rec)
    elif variant == "ledger-digests-differ":
        m["inputs"]["ledger"]["sha256"] = "0" * 64
    elif variant == "no-record":
        os.remove(os.path.join(st, RECORD))
    elif variant == "events-lines-differ":
        rec2 = dict(rec, line_evidence=False, events_with_lines=0)
        _write_json(os.path.join(st, RECORD), rec2)
        m["configuration"]["record"] = dict(rec2)
        m["configuration"]["declared"]["line_evidence"] = False
    m["states"] = {f: _sha(os.path.join(st, f)) for f in sorted(os.listdir(st))}
    if variant == "record-differs":
        _write_json(os.path.join(st, RECORD), dict(rec, events_with_lines=7))
        m["states"][RECORD] = _sha(os.path.join(st, RECORD))
    elif variant == "witness-hash":
        m["states"][RECORD] = "0" * 64
    if variant != "no-manifest":
        _write_json(os.path.join(d, MANIFEST), m)
    if variant == "events-changed":
        with open(ev, "a", encoding="utf-8") as f:
            f.write(json.dumps({"id": "c2", "op": "COMMENCE", "target": "", "effective": "2021-01-01",
                                "payload_lines": None}) + "\n")
    elif variant == "states-changed":
        with open(os.path.join(st, FIXTURE_DATES[0] + ".applied.json"), "w") as f:
            f.write("[]")
    elif variant == "ledger-changed":
        _write_json(ledger, {"fixture": "edited"})
    elif variant == "legacy-output":
        _write_json(os.path.join(d, LEGACY_MARK), {"label": LEGACY_LABEL})
    return d


class _Args:
    def __init__(self, legacy=None):
        self.legacy_run = legacy


def fixture_args(legacy=None):
    """arguments for guard() in a self-test (legacy: a reason, or None)"""
    return _Args(legacy)


def _exit(f, *a, **k):
    """the exit status f (a guard call) ends with, or None"""
    import io
    err, sys.stderr = sys.stderr, io.StringIO()
    try:
        f(*a, **k)
    except SystemExit as x:
        return x.code
    finally:
        sys.stderr = err
    return None


def self_test(engine=None):
    assert mechanisms(["lines", "date"]) == {"line_evidence": True, "date_context": True}
    assert mechanisms([]) == {"line_evidence": False, "date_context": False}
    assert mechanisms(["date"])["date_context"] and not mechanisms(["date"])["line_evidence"]
    assert _raises(ConfigRefused, mechanisms, ["lines", "geom", "act"])  # an increment without date
    assert _raises(ConfigRefused, mechanisms, {"lines", "ws", "gap", "memb"})  # leave-one-out `date`
    assert ConfigRefused.code == 3 and WitnessRefused.code == 4 and StaleRun.code == 5
    assert _schema("cik-ap-config/0") == "older" and _schema("cik-ap-config/2") == "unknown"
    tmp = tempfile.mkdtemp(prefix="cik-cfg-")
    try:
        # unsealed states (a producer's own engine output): the witness check
        def states(rec, lines):
            d = tempfile.mkdtemp(dir=tmp)
            os.makedirs(os.path.join(d, STATES))
            if rec is not None:
                json.dump(rec, open(os.path.join(d, STATES, RECORD), "w"))
            with open(os.path.join(d, EVENTS), "w") as f:
                f.write(json.dumps({"id": "x", "payload_lines": {"bytes": 1, "starts": [0]} if lines else None}) + "\n")
            return os.path.join(d, STATES), os.path.join(d, EVENTS)
        R = lambda date, lines: {"version": VERSION, "date_context": date, "line_evidence": lines,
                                 "events_with_lines": int(lines), "status": "ok"}
        on, off = {"date_context": True}, {"date_context": False}
        s, e = states(R(True, True), True)
        assert _check_witness(s, e, on)["line_evidence"]
        s, e = states(R(False, True), True)  # produced lines-without-date
        assert _raises(ConfigRefused, _check_witness, s, e)
        s, e = states(R(False, False), False)  # a date-off run without lines, replayed with date on
        assert _check_witness(s, e) and _raises(WitnessRefused, _check_witness, s, e, on)
        assert _check_witness(s, e, off)
        s, e = states(R(True, False), True)  # a record not of these events
        assert _raises(WitnessRefused, _check_witness, s, e)
        s, e = states(None, True)  # unrecorded, with line evidence
        assert _raises(WitnessRefused, _check_witness, s, e)
        s, e = states(None, False)  # unrecorded without line evidence: refused too (a missing configuration)
        assert _raises(WitnessRefused, _check_witness, s, e)
        s, e = states(R(True, True), True)
        assert _raises(WitnessRefused, _check_witness, s, e, None, {"line_evidence": False})
        s, e = states(dict(R(True, True), version="cik-ap-config/0"), True)
        assert _raises(StaleRun, _check_witness, s, e)
        s, e = states(dict(R(True, True), events_with_lines=2), True)
        assert _raises(WitnessRefused, _check_witness, s, e)
        # sealed runs: every variant
        for v, code in VARIANTS.items():
            if v == "plain-engine-differs":  # below, with a plain run
                continue
            d = make_run(os.path.join(tmp, "run-" + v), v)
            G = guard("self-test", _Args())
            got = _exit(G.open, d)
            assert got == (code or None), (v, got, code)
            if code:
                try:
                    _validate_run(d)
                    raise AssertionError(f"{v}: validated")
                except RunRefused as x:
                    assert x.code == code, (v, x.code)
                    kind = x.kind
                # legacy mode admits it, unqualified, and every output says so
                out, err = sys.stdout, sys.stderr
                import io
                buf = io.StringIO()
                sys.stdout, sys.stderr = buf, io.StringIO()
                try:
                    L = guard("self-test", _Args("historical reproduction (self-test)"))
                    r = L.open(d)
                    print("a report line")
                    print(L.dumps({"x": 1}))
                finally:
                    sys.stdout, sys.stderr = out, err
                assert not r.qualified and not L.qualified and r.refusal.startswith(kind), r.describe()
                assert all(x.startswith(f"[{LEGACY_LABEL}] ") for x in buf.getvalue().splitlines()), buf.getvalue()
                assert json.loads(buf.getvalue().splitlines()[1].split("] ", 1)[1])["qualification"]["label"] \
                    == LEGACY_LABEL
            else:
                r = G.runs[0]
                assert r.qualified and G.qualified and G.label == "qualified" and G.labelled({"a": 1}) == {"a": 1}
                assert r.state(FIXTURE_DATES[1])["§ 1"]["determined"] and r.applied(FIXTURE_DATES[0]) == ["c"]
                assert r.dates() == list(FIXTURE_DATES) and r.changes(FIXTURE_DATES[0]) == []
                assert len(r.events()) == 1 and r.json("base.json")["units"] == []
                assert _raises(ValueError, r.file, "states/x") and _raises(ValueError, r.file, MANIFEST)
                assert _raises(AttributeError, setattr, r, "_sealed", False)
        # a consensus run: its plain run must validate, have this run's engine and record
        p = make_run(os.path.join(tmp, "plain"), "valid")
        c = make_run(os.path.join(tmp, "cons"), "valid", plain=p)
        assert guard("self-test", _Args()).open(c).qualified
        c2 = make_run(os.path.join(tmp, "cons-eng"), "plain-engine-differs", plain=p)
        assert _exit(guard("self-test", _Args()).open, c2) == EXIT_STALE
        bad = make_run(os.path.join(tmp, "plain-bad"), "valid")
        c3 = make_run(os.path.join(tmp, "cons-bad"), "valid", plain=bad)
        with open(os.path.join(bad, STATES, FIXTURE_DATES[1] + ".changes.jsonl"), "w") as f:
            f.write("{}\n")
        assert _exit(guard("self-test", _Args()).open, c3) == EXIT_STALE
        # nothing makes a Run or a Guard but the validator; legacy mode needs a reason
        assert _raises(TypeError, Run, object(), *([None] * 7))
        assert _raises(TypeError, Guard, object(), "t", None)
        assert _raises(TypeError, guard, "t", object())
        assert _exit(guard, "t", _Args("  ")) == 2
        # events named by file must be a run's
        G = guard("self-test", _Args())
        assert G.open_events(os.path.join(p, EVENTS)).qualified
        assert _exit(G.open_events, os.path.join(tmp, "plain.ledger.json")) == EXIT_WITNESS
        # states of a sealed run are opened as the run (open_states cannot bypass the manifest)
        s = make_run(os.path.join(tmp, "stale-states"), "events-changed")
        assert _exit(guard("self-test", _Args()).open_states, os.path.join(s, STATES), os.path.join(s, EVENTS)) \
            == EXIT_STALE
        if engine:
            c = engine_config(engine)
            assert c["date_context"] is True, c
            assert check_build(c, True) and _raises(WitnessRefused, check_build, c, False)
            bp, ep = _fixture(tmp, True)
            out = os.path.join(tmp, "out")
            r = _apply(engine, bp, ep, out)
            assert r.returncode == 0, r.stderr
            rec = _check_witness(out, ep, c)
            assert rec["date_context"] and rec["line_evidence"] and rec["events_with_lines"] == 1, rec
            assert guard("self-test", _Args()).open_states(out, ep, engine=c, unsealed=True).record == rec
            assert _exit(guard("self-test", _Args()).open_states, out, ep, engine=c) == EXIT_WITNESS
            # a run whose recorded engine is another binary: stale for a consumer that replays
            assert _exit(guard("self-test", _Args()).open, p, engine=engine) == EXIT_STALE
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"a3_engine_config: self-test passed ({len(VARIANTS)} run variants)")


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
                        *[str(tree / s) for s in SOURCES], "-o", str(exe)], capture_output=True, text=True, encoding="utf-8", errors="replace")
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
            rec = _check_witness(out, ep, {"date_context": date_on})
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
            m, rec = _validate_run(os.path.realpath(a.arg), engine=a.engine)
            print(json.dumps({"run": os.path.realpath(a.arg), "qualified": True, "record": rec}))
        else:
            ap.error("a command, --self-test or --scratch-control")
    except RunRefused as e:
        refuse(e)


if __name__ == "__main__":
    main(sys.argv[1:])
