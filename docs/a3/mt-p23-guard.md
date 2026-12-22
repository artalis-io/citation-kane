# A3 Phase 2.3, workstream `guard`: one run validator for every consumer of reconstruction output

Status: **experimental, development.** Dated 2026-12-22. Branch `fix/a3-p23-guard` from
`feat/a3-p23-int` at ec3b896. Data (not in Git): `~/artalis.io/data/citation-kane/eval/a3/p23/guard/`.

What was and was not touched:
- Tooling only. No C file, header, formal model or build rule changed; the Makefile gains `check`
  and `lint` lines. The formal rules were therefore not engaged.
- No evaluation truth was opened and nothing was scored. The tools that read truth
  (`mt_p21_eval`, `mt_phase2_score`, `mt_phase2_readscore`) were converted and exercised on
  synthetic fixtures only, where they stop at the validator before reading anything else.
- No ledger, registered output, receipt or earlier run directory was changed. The int2, int, cfg,
  iorder, l128 and p22 runs were only read. Dated data-side scripts were not edited (§ 9).

**A determination is not a correctness claim.**

## 1. In brief

- **The gap** (`cfg` § 7, integration 2 § 9 item 3). The configuration guard of `cfg` covered some
  readers. Others read states, events and manifests directly, and the comparing readers accepted a
  run with no configuration record when its events carried no line evidence.
- **Now.** One validator, `tools/a3_engine_config.py`, is the only code that names a run's states,
  events, manifest or configuration record. Every consumer opens each run through it before it
  reads anything, and reads run output only from the validated-run object it gets back (§ 2).
- **Rejected,** with a distinct status and before anything is read (§ 3):
  - a missing configuration (exit 4);
  - an inconsistent one (exit 4);
  - a stale one (exit 5);
  - lines without the date context (exit 3).
- **Legacy mode** (`--legacy-run REASON`) is the only way to read a refused run. It is explicit,
  needs a reason, and is never a fallback. Everything the tool emits is labelled
  `legacy, not qualified` (§ 4).
- **Controls** (`make check`, § 6): 28 consumer entries in 26 tools, **475/475** controls as
  required; **71/71** planted bypass mutants caught.
- **Static check** (`make lint` and `make check`, § 7): 148 tools pass; 22 exemptions, each with
  its reason; 14/14 planted violations reported.
- **Real runs** (§ 8):
  - every int2 run validates, all eight;
  - the p23int, p23iorder, l128 and p22int runs are refused (missing configuration);
  - they are readable only under legacy mode, and the int2 controls reproduced under legacy mode
    are identical to int2's, apart from the labels.

## 2. The mechanism (`tools/a3_engine_config.py`)

```
G = a3_engine_config.guard(TOOL, args)     # args must hold --legacy-run (add_legacy_argument)
run = G.open(DIR[, engine=ENG])           # a sealed run: a validated Run, or exit 3/4/5
run = G.open_events(DIR/events.jsonl)     # the same, for a run named by its events
run = G.open_states(STATES, EVENTS, ..., unsealed=False)
G.ready()                                 # every run is open (the controls' probe stops here)
G.dump(obj, path) / G.dumps(obj) / G.text(s)   # reports, labelled under legacy mode
```

- **Make invalid states unrepresentable.** Only the validator makes a `Run`: its constructor
  requires a module-private key, so a reader cannot build one from a path. The object is immutable,
  and records whether it is `qualified`.
  - Readers take run output from it: `run.state(date)`, `units`, `applied`, `changes`, `dates`,
    `events()`, `file(name)`, `json`, `jsonl`, `glob`.
  - `run.file()` refuses the states and the manifest, which are read only through the `Run`.
  - A `Guard` is likewise made only by `guard()`. `guard()` refuses an argument object without
    `legacy_run`, so a consumer cannot be guarded without offering the explicit flag.
- **States outside a sealed run.**
  - States inside a sealed run (`DIR/states` beside `DIR/run-manifest.json`) are always opened as
    that run.
  - Any other states are refused (missing), unless the caller declares them `unsealed`. That is
    reserved for two cases:
    - a producer reading back its own engine output: consensus replays, counterfactuals, permuted
      runs, the scratch runs of the self-tests;
    - an auxiliary state directory beside a validated run: the commencement boundary snapshots,
      Phase 2's separate applied lists, typed-diff outputs.
  - Those states still pass the witness check: the record exists, is current and valid, is of
    their events (line evidence and its count) and of the consuming engine.
  - `mt_scope_census` reads unsealed states only with `--unsealed`. That flag declares a run
    driver's census of the run it is building, before the driver writes the manifest.
- **Producers write through `a3_engine_config.layout(DIR)`**: `.states`, `.events`, `.record`,
  `.state_path()`. This writes; it never reads.
- **A producer under legacy mode never makes a run that looks configured.**
  - `mt_p22_consensus` copies no configuration record. It writes `legacy-run.json`, which the
    validator refuses.
  - `mt_ledger_records`, given legacy primary evidence, writes the same marker beside its events
    and labels its driver manifest.

## 3. What the validator refuses

A sealed run (`_validate_run`) is refused when its configuration is:

| Class | Exit | Cases |
| --- | --- | --- |
| missing | 4 | no run manifest; a manifest without `configuration` (or without `declared`, `engine` or `record`); no `states/engine-config.json`; no events; no engine digest in the manifest; states outside a sealed run (unless declared unsealed) |
| inconsistent | 4 | declared ≠ record (line evidence or date context); the engine report's date context ≠ the record's; the manifest's engine configuration ≠ `configuration.engine`; the states' record ≠ the manifest's record; **witness hash**: the record's SHA-256 ≠ `states["engine-config.json"]` in the manifest; the record is not of the events (line evidence, or the count of events with it); a consensus run's plain run has another record; an unknown schema; a `legacy-run.json` marker |
| stale | 5 | a configuration schema older than `cik-ap-config/1`, in the record or the engine report; events, a state file (or the set of state files), `payloads`, `layout` or `fidelity-log` whose digest is not the manifest's; any input the manifest records by `{path, sha256}` (ledger, base text, dates, hierarchy, inventories, primary evidence, census, consensus, ...) that is missing or has changed; two different ledger digests in one manifest; a consensus run whose plain run's manifest digest or engine digest is not the recorded one; a consuming engine (`engine=`: consensus, permute, `a3_p22_regress_15_1`, `mt_p22_own_breakdown --engine`, `mt_p23_dep run`) whose binary digest is not the run's |
| lines-without-date | 3 | line evidence without the date context, declared or recorded (the `cfg` rule) |

- A consensus run's plain run is validated too.
- Runs without line evidence and without a record (p22, p22int) are now refused as **missing**.
  Under `cfg` they were accepted. The task makes any missing configuration a refusal; such runs are
  read only in legacy mode.

## 4. Legacy mode

- `--legacy-run REASON` is added to every consumer by `add_legacy_argument`. An empty or blank
  reason exits 2.
- **No fallback.** Without the flag a refusal always exits. No consumer catches a refusal; the
  static check forbids it (§ 7).
- **Labels.**
  - Under the flag, `sys.stdout` and `sys.stderr` are wrapped, so every line the tool prints starts
    with `[legacy, not qualified] `.
  - Every JSON report gains a first field `qualification`:
    `{qualified: false, label: "legacy, not qualified", legacy_reason, runs: [{path, qualified, sealed, refusal}]}`.
  - Every JSON line the tool writes (`mt_p22_own_breakdown` unit-dates, `mt_p23_dep` cache) gains
    the same field.
  - Every line of a text report (`tables.md`, `summary.md`) is prefixed.
  - A legacy session is unqualified even when every run it opened validated.
- **Labelled outputs are not inputs.** `mt_p23_dep` refuses a labelled stage, analysis or cache
  file as an input without the flag. Its world-run cache would otherwise carry legacy results into
  a qualified run.
- **Qualified output is unchanged.** Outside legacy mode no report gains a field. The guarded
  rechecks on int2 reproduce int2's outputs byte for byte (§ 8).

## 5. The consumers

Found by searching `tools/`, `test/` (no Python there) and the data-side scripts under `eval/a3/`
(heldout excluded, § 9) for anything that reads states, events, manifests or run directories.

| Consumer | Runs it reads | Before |
| --- | --- | --- |
| `mt_p23_ws_census`, `mt_p23_cgran` (and its default p22int references) | `--pair`, `--a/--c/--ref-a/--ref-c` | unguarded |
| `mt_p23_dep` (`run`, `census`, `differential`, `tables`) | the p22 runs-final it names; plain runs replayed with `--engine` | unguarded |
| `mt_p22_own_census`, `mt_p22_own_breakdown` | `--ref/--run`; `--runs/--config` (`--engine` replays) | unguarded |
| `a3_range_expand`, `a3_p22_regress_15_1`, `mt_modec_counts` | `--run` (`--engine` reruns) | unguarded |
| `mt_p21_eval`, `mt_p21_mth_blockers`, `mt_p21_typed_assess`, `mt_p21_typed_diff` | `--runs`; `--events`; Phase 2 modes, sealed modes, registered states | unguarded |
| `mt_phase2_score`, `mt_phase2_readscore`, `mt_phase2_readers` | Phase 2 modes and variants, the applied lists | unguarded |
| `mt_ledger_records --primary`, `mt_ledger_primary census --primary` | the primary evidence: runs' events | unguarded |
| `mt_scope_mutants` | the registered mode C events | unguarded |
| `mt_p22_commencement_check`, `mt_p22_held_force_check`, `mt_p22_precommence_check`, `mt_p22_silent_recheck`, `a3_conservation check` | `--new/--old`, `--run` | `guard_runs` (no manifest checks; a run without record or line evidence accepted) |
| `mt_p22_consensus`, `mt_p23_order` (`permute`, `census`), `mt_scope_census` | the plain run; reference states; `--states/--events` | `check_witness` (no manifest checks) |

- `guard_runs`, `check_witness` and `check_run` are retired. The witness check survives as the
  validator's private `_check_witness`. `check-run DIR` (CLI) now runs the full validation.
- **Self-tests.** Every converted self-test builds sealed fixture runs (`make_run`) and opens them
  through the validator, instead of writing `states/` by hand.
- **Not consumers** (exempt in the static check, each with its reason):
  - the A2c corpus tools whose `--run` is a corpus run (`records.jsonl`);
  - `a3_phase0b_differential` (corpus runs) and `a3_noact_audit --sealed` (an audit file);
  - `mt_p23_heldout --phase2` (the sample universe; this receipt did not run it);
  - `mt_base_fidelity --pair` (a view and its PDF);
  - the three run-driver steps that transform the pre-engine events of the run being built
    (`a3_payload_lines`, `mt_mth_inventory`, `mt_act_inventory`).
- **Also changed:**
  - `a3_partial_regression` and the other producers name their engine input and output through
    `layout()`;
  - `mt_modec_counts` now takes `NAME=RUN_DIR`. The old `NAME=EVENTS:STATES` form is accepted only
    for one run's own events and states.

## 6. Negative controls and mutants (`tools/a3_run_guard_check.py`, in `make check`)

**`--controls`.** Each consumer runs on synthetic sealed runs placed where it reads them: run
directories, Phase 2 trees (`modes/`, `variants/`), `runs-final/`, applied and registered
directories. Engine-replaying consumers get fixtures that record the real engine's digest. With
`CIK_RUN_GUARD_PROBE=1` the tool stops at `G.ready()`, before reading anything else, and prints the
validator's decision. Per consumer:

- **valid** runs in every slot: exit 0, probe `qualified`;
- **12 refusals**, the broken run in the last slot and the others valid:
  - missing: `no-configuration`, `no-manifest`, `no-record`;
  - inconsistent: `declared-differs`, `engine-differs`, `witness-hash`, `events-lines-differ`;
  - stale: `events-changed`, `states-changed`, `ledger-changed`, `schema-older`;
  - `lines-without-date`.

  Each must exit with its status (3, 4 or 5), print `run refused (class)`, and never reach the
  probe;
- **missing** (`no-configuration`) in every other slot, which catches a tool that validates only
  some of its runs;
- **legacy:** a refused run under `--legacy-run REASON` is admitted, exit 0, probe
  `legacy, not qualified`, not qualified; a valid run under the flag is labelled the same;
- `--legacy-run " "` exits 2.

**Result: 28 entries (26 tools; `mt_p23_dep` and `mt_p23_order` twice), 475/475 controls as
required.**

**`--mutants`.** Planted in a copy of `tools/`, each in one consumer, replacing its
`a3_engine_config.guard(` call:

| Mutant | Planted in | Caught |
| --- | --- | --- |
| reads unvalidated runs (the validator bypassed) | all 28 entries | 28/28, by the missing-configuration control |
| falls back to legacy silently on a refusal (admits it, unlabelled) | all 28 | 28/28, the same |
| validates only the first run it reads | the 15 entries that read 2 or more runs | 15/15, by the missing configuration in a later slot |

**71/71 caught.** The first run of each mutant hit a signature mismatch (a `TypeError`, not a
refusal). The mutant classes were corrected to the real signature and every catch above is by a
refusal control.

**Validator self-test** (`a3_engine_config.py --self-test --engine`, in `make check`):
- each of the 17 fixture variants is refused with its status, or accepted;
- legacy admission labels every printed line and JSON;
- a `Run` or `Guard` cannot be made outside the validator, and a `Run` cannot be mutated;
- a consensus run with a stale plain run is refused (5);
- unsealed states are refused unless declared;
- a run replayed by another engine binary is stale.

**`a3_guarded_exec.py --self-test`** (in `make check`): § 9.

## 7. The static check (`a3_run_guard_check.py --lint`; `make lint` and `make check`)

On every `tools/*.py` but the validator and the check itself, by AST, it fails on:

- **A string naming run output:** `states`, `events.jsonl`, `run-manifest.json`,
  `engine-config.json`, `legacy-run.json`, `*.applied.json`, `*.changes.jsonl`, or a path segment
  `/states/`. Docstrings and help texts are excluded. Only the validator spells these.
- **A run-like option without the validator.** A tool that takes one (`--run`, `--runs`,
  `--states`, `--events`, `--plain`, `--ref`, `--a`, `--c`, `--pair`, `--primary`, `--phase2`,
  `--new`, `--old`, `--sealed`, `--applied`, `--registered-states`, ...) must call
  `a3_engine_config.guard`, `add_legacy_argument` and `ready`.
- **An `except` on a refusal class.** That is a silent fallback.
- **The validator's private or retired names.**
- **A stale exemption:** an exempt tool that no longer takes a run-like option, calls the
  validator, or is missing.

Result: **148 tools pass, 22 exemptions.** `--lint-self-test`: **14/14** planted cases as required.
Among them are a states path, an f-string path, events by name, an applied suffix, an unvalidated
`--run`, a missing `--legacy-run`, a missing `ready()`, a caught refusal, a retired witness check,
a private name and a stale exemption. The clean cases (a guarded reader, a help text, a producer
writing through `layout`) are not reported.

## 8. Real runs

**Validation** (`a3_engine_config.py check-run`). The engine is int2's binary, copied to
`guard/engine-int2/`; its SHA-256 1f450781… is the one the int2 manifests record.

| Run | Result |
| --- | --- |
| p23int2-A, -A-plain, -B, -B-plain, -C, -C-plain, -C-v31, -C-v31-plain | **qualified** (exit 0): record `{date_context: true, line_evidence: true}`, 270 (A, B) and 308 (C) events with line evidence; every recorded input and output digest matches |
| p23cfg-A | qualified |
| p23int-A, -A-plain, -C, -C-plain; p23iorder-C; l128-C-v32; p22int-A | **refused, missing** (exit 4): the manifest records no configuration |

**Every consumer on real runs** (`--probe-real`, `guard/real/probe-real.jsonl`). It covers each
consumer whose run arguments are free; the fixed-layout ones were probed on fixtures only. Every run
went in every slot, the other slots holding p23int2-A. 496 invocations of 19 consumers:

- **int2:** 248 invocations with an int2 run, all exit 0 and `qualified`.
- **p23int, p23iorder, l128, p22int:** p23int-A, -A-plain, -C, -C-plain, p23iorder-C, l128-C-v32
  and p22int-A are refused, missing, 31 times each (exit 4, nothing read).
- **p23cfg-A:**
  - qualified in 28 invocations;
  - **stale** (exit 5) in the 3 consumers that replay with an engine (`a3_p22_regress_15_1`,
    `mt_p22_consensus`, `mt_p23_order permute`). cfg's runs record another engine binary than
    int2's, which is the binary given.

**The int2 rechecks with the guarded tools** (`guard/real/rechecks.sh`, `guard/real/rechecks/`):
`rechecks.sh` reruns int2's rechecks with this tree's tools on the four int2 configurations. The
exit statuses are int2's: precommence, held-force, conservation and silent 0; commencement 1, as
in `int2/rechecks-*.log`.

| Output | Against int2's |
| --- | --- |
| held-force ×4, precommence ×4, silent-recheck | **byte-identical** (strict) |
| conservation A, B | equal except `inputs.tool` (this tree's path and digest) (strict) |
| commencement ×4, strict | **refused** (exit 4): the reference p22int-noconsensus-M records no configuration; no output |
| commencement ×4, `--legacy-run` | equal except the `qualification` field (`legacy, not qualified`); every log line labelled |

**The int2 controls** (data-side, § 9) under `tools/a3_guarded_exec.py`:
- **strict:** stopped with exit 4 at the first p23int reference, before writing any output;
- **legacy** (`--legacy-run` "the references predate the configuration record"):
  - 21 runs touched by the main script, 8 qualified and 13 admitted as legacy;
  - `controls.json` and `brief.json` are equal to int2's once `qualification` is removed and the
    output directory is mapped back;
  - the 19 census files, written by `p22_census.py` subprocesses under the same wrapper, are each
    labelled and otherwise equal to int2's.

## 9. Data-side scripts

- **Inventory** (`--lint-data`, `guard/data-side-inventory.jsonl`). It covers every script under
  `eval/a3/{mt-ledger, p21, p22, phase0, phase0b, phase2}` and `eval/a3/p23/*`, except `heldout/`
  (sealed, not opened or listed) and this workstream's own directory.
  - **64 Python scripts, none guarded.** 55 name run output directly.
  - **31 shell scripts.** 19 name run output.
  - They include the int2 runner and controls, `p23int_controls.py` (which `int2_controls.py`
    imports) and `p22/runs/p22_census.py`.
- **Dated scripts are not rewritten.** `tools/a3_guarded_exec.py` runs such a script unchanged
  under the validator instead:
  - an audit hook on every `open`, `os.listdir` and `os.scandir` opens the run directory a path
    lies in through the validator. It does so the first time the script touches the run, before a
    byte is read. A run directory is one holding `run-manifest.json`, `states/` or `events.jsonl`;
  - a refusal stops the script with the validator's status;
  - Python subprocesses run under the same wrapper, and a refused child stops its parent with its
    status;
  - writing into a run directory is refused;
  - under `--legacy-run`, printed lines are labelled, and every file the script wrote is labelled
    when it ends.
- **Self-test.** A valid run is read; each of the 16 refusing variants exits with its status and
  writes nothing; legacy labels JSON, text and stdout; a refused subprocess stops its parent
  (`check=True`); a write into a run is refused (exit 4).
- **The int2 controls.** They ran from `guard/scripts/int2_controls_guard.py`, a copy of
  `int2/int2_controls.py` whose output directory is the only change (`diff` in
  `guard/scripts/`). `p23int_controls.py` and `p22_census.py` were used in place, unchanged. Results
  in § 8.

## 10. Consequences for the next runs

- **A run driver's census of the run it builds** must pass `mt_scope_census --unsealed`. Without
  it, `mt_scope_census` refuses states that have no manifest. The int2 runner
  (`int2/runs/p23int2_runs.py`) does not pass the flag, so its next copy must. It was not run here.
- **Consensus, permute, `a3_p22_regress_15_1`, `mt_p22_own_breakdown --engine` and
  `mt_p23_dep run`** refuse a run made by another engine binary (stale). To replay int2's runs,
  use int2's binary (1f450781…). This tree's build is another binary.
- **Comparisons with p23int, p22int, p23iorder or l128 references** (cgran's default references,
  dep, own census, the commencement check against p22int-noconsensus, the int2 controls) now need
  `--legacy-run`, and their outputs are labelled. Reading them as qualified needs fresh runs of the
  references on a tree that records the configuration.

## 11. Checks

Run here: macOS arm64, Apple clang 17, Python 3.15, on a heavily shared host.

**Executed:**
- `make -j8 check`: rc 0. Log: `guard/make-check2.log`.
  - It includes the new lines:
    - `a3_run_guard_check --lint-self-test --lint`;
    - `a3_guarded_exec --self-test`;
    - `--controls`, 475/475;
    - `--mutants`, 71/71;
    - `mt_p22_commencement_check --self-test`, newly listed.
  - The existing checks still pass:
    - `apply_mutants` 100/100;
    - `ledger_primary_mutants` 10/10;
    - the validator's self-test and its scratch control.
- `make lint`: rc 0. It includes `a3_run_guard_check --lint` and clang-format.
- **One existing mutant was re-anchored.** `ledger_primary_mutants` "missing primary evidence
  accepted" was anchored on the line this workstream changed. It now sits on the validated read and
  is still rejected. The first `make check` failed on it (`guard/make-check.log`).

**Not executed:**
- `make sanitize`: no C changed;
- formal jobs: no C changed;
- Linux GCC and Windows: CI only.

## 12. Limits

- **Assurance.** The static check finds the common forms: names, f-string segments, options and
  suffixes. A tool could still build a path from pieces the check cannot see. The controls catch
  that at run time only for the consumers in the registry, so a new consumer must be added to
  `CONSUMERS` (`a3_run_guard_check.py`). The lint then requires it to call the validator; it does
  not require the controls entry.
- **Legacy labels on files** come from each tool's own `G.dump` / `G.dumps` / `G.text`. They were
  audited by hand (§ 4); no check enforces them. Files outside that set are not labelled:
  - engine inputs and outputs that producers write;
  - the consensus output states, which are marked by `legacy-run.json` instead.
- **Not probed on real data:** the consumers with fixed layouts (the Phase 2 trees, `runs-final`,
  the applied directories). They read only pre-configuration data, so they need legacy mode, and
  they were exercised on fixtures. The p21 and Phase 2 tools that open evaluation truth were not run
  beyond the validator.
- **Not covered by the audit hook:** a data-side script's shell steps (`*.sh`, the engine binary).
  The inventory lists them.
- **Not run here:** Linux GCC and Windows (CI). `make sanitize` was not run, since no C changed.
