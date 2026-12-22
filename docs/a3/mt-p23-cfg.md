# A3 Phase 2.3, workstream `cfg`: line evidence requires the date context

Status: **experimental, development.** Dated 2026-12-22. Branch `fix/a3-p23-cfg` from
`feat/a3-p23-int` at 619193d. Data (not in Git): `~/artalis.io/data/citation-kane/eval/a3/p23/cfg/`.
No evaluation truth was opened, and nothing was scored. No ledger, registered output, threshold or
earlier run directory was changed; the integration's run directories were only read.
**A determination is not a correctness claim.**

## 1. In brief

- **The finding** (integration receipt § 8 item 3, § 7.1). Line evidence (`struct` item 1) without
  the date context refuses the three payloads that hold "július 1." or "május 1.": the flat reading
  takes the ordinal day for a point, the line reading does not, and the disagreement is refused
  (`boundary`). That held § 298 (1)–(3) and § 102 (1) in the increments 2.3b and 2.3c.
- **Decision implemented:** the configuration "line evidence on, date context off" is
  unrepresentable where it can be, and refused with a distinct status everywhere else.
- **Unrepresentable.**
  - The engine has no date-context switch: the splitter always applies it. No caller of the C
    engine can ask for line evidence without it.
  - In the run driver, `date` is not a separate switch while `lines` is on: every configuration
    whose mechanisms hold `lines` without `date` is marked refused when the table is built.
- **Refused, with a distinct status** (§ 3), where an edited build or a stale record can still
  carry the invalid configuration:
  - the engine: `cik_ap_prepare` returns `AP_CFG_LINES_WITHOUT_DATE`;
  - `amend-apply`: exit 3;
  - the run driver and `tools/a3_engine_config.py`: exit 3, or exit 4 for a build or record that
    does not match;
  - every witness reader: exit 3 or 4.
- **Witness invalidation** (§ 4). `amend-apply` writes a configuration record beside its states
  (`states/engine-config.json`, `cik-ap-config/1`), and the run manifest records it. Readers refuse
  states whose record:
  - is invalid;
  - is missing while the events carry line evidence;
  - is not of those events;
  - differs from the consuming engine's configuration.
- **Negative controls** (§ 5): every boundary refuses; every planted mutant is caught:

  | Control | Result |
  | --- | --- |
  | C tests | pass |
  | apply mutants | 100/100 rejected (2 new) |
  | scratch builds | 4 builds as required, 6/6 planted mutants caught |
  | formal/structure | pass, 13/13 C mutants rejected (3 new); lifecycle and match pass |
  | real-data controls (run driver, scratch build, witnesses) | all as required (§ 5.3) |

- **Main runs unchanged** (§ 6). p23cfg-A, -B and -C, and their plain runs, have byte-identical
  states (every DATE.jsonl, .applied.json and .changes.jsonl), events and payloads to p23int's.
  The only new file is `states/engine-config.json`.
- **CI**: the run on this receipt's commit starts with its push; its id and result are in the workstream's final report.

## 2. Boundary inventory

| # | Boundary | Where the configuration enters | Before | Now |
| --- | --- | --- | --- | --- |
| 1 | Public C API (`include/cik.h`) | – | The reconstruction engine is internal (`src/apply/apply.h`, no public header, no ABI) | Unchanged. No public symbol, value or layout changes |
| 2 | Engine API (`src/apply/apply.h`) | date context: none (always on); line evidence: `ap_event.lines` per event | The engine could not tell whether its own splitter applies the date context | **Unrepresentable** through the API. **Refused** for an edited build: `cik_ap_prepare` probes the splitter (`cik_ap_date_context_effective`), records `ap_state.cfg` (`ap_config`, `struct_size`-versioned), and returns `CIK_ERROR_INVALID_ARGUMENT` with `cfg.status = AP_CFG_LINES_WITHOUT_DATE` before anything is split or added |
| 3 | CLI `amend-apply` | events' `"payload_lines"`; no flag for either mechanism | Accepted whatever its build did | **Exit 3**, no output written. `--engine-config` reports the build's date context. Each run writes `states/engine-config.json` |
| 4 | CLI `cik-scan` | – | Does not use the engine | Unchanged |
| 5 | Line-evidence producer `tools/a3_payload_lines.py` | writes `payload_lines` | Knows no engine | Unchanged. Its output is refused by every consumer of an invalid configuration |
| 6 | Run driver mechanism toggles (`p23int_runs.py`: `lines` step; `date` in `ENGINE_OFF`; leave-one-out and increments) | the mechanism set | 2.3b, 2.3c and `loo-date` ran lines without date | The cfg copy (`runs/p23cfg_runs.py`) marks 15 configurations refused (`--list`). Running one **exits 3** before anything is built or written. `tools/a3_engine_config.py mechanisms` holds the rule |
| 7 | Engine-variant scratch builds (`ENGINE_OFF`, and any other edit) | a source edit | Recorded in the manifest only | The build must report, by `--engine-config`, the date context its declared edits leave (**exit 4** otherwise). The built engine itself refuses line evidence (exit 3) |
| 8 | Tools that run the engine (`mt_p23_order.py edges/permute`, `mt_p22_consensus.py`, `mt_p23_dep.py run`, `a3_conservation.py` self-tests) | the engine binary and its events | – | Through boundary 3: the engine refuses |
| 9 | Witness readers | a run's states | No configuration known | § 4 |
| 10 | Formal model (`formal/structure`) | – | Date context and combination modelled; configuration not | `cfgCheck`, `readCfg`, theorems and tables (§ 5.4) |

Earlier workstreams' runners (`p23struct_runs.py` and others) and their run directories were not
changed. If they are run again on this tree, boundaries 3, 8 and 9 apply to them.

## 3. What is refused, and how

| Status | Meaning | Raised by |
| --- | --- | --- |
| `AP_CFG_LINES_WITHOUT_DATE` (`ap_cfg_status` 1); `cik_ap_prepare` returns `CIK_ERROR_INVALID_ARGUMENT` with "configuration refused (lines-without-date)" | events with line evidence on a build whose splitter does not apply the date context | `cik_ap_prepare` |
| exit **3** | the same, or a mechanism set with `lines` without `date`, or a record saying so | `amend-apply`, `p23cfg_runs.py`, `a3_engine_config.py`, every witness reader |
| exit **4** | a build reporting another date context than its edits leave; a record that is missing (events with line evidence), unknown, not of the events, or of another configuration than the engine or caller expects | `p23cfg_runs.py`, `a3_engine_config.py`, witness readers |

**The probe** (`cik_ap_date_context_effective`, src/apply/split.c) runs the build's own splitter
and payload-boundary code on two texts:
- the paragraph "(1) E törvény 2012. július 1. napján lép hatályba.", which must split without a
  point "1." (it is `dateSplitRows`' first case);
- the point payload "1. A határidő 2012. július 1. napján jár le.", which must hold one unit.

It finds each of the three edits that switch the date context off:
- `date-context-never`, the run driver's `ENGINE_OFF["date"]`;
- `date-ignored-by-split`;
- `date-ignored-by-payload-bounds`.

A build that carries no line evidence stays admissible with or without the date context: that is
the p22 engine, and the date-off scratch builds used without `lines` (`cfg_without_lines`).

## 4. Witness invalidation

- **The record.** `amend-apply` writes DIR/engine-config.json with every run:
  `{"version":"cik-ap-config/1","date_context","line_evidence","events_with_lines","status"}`.
  - The date context is the probe's result; line evidence is whether any event carries it.
  - The state readers list only `*.jsonl` and `*.applied.json`, so the record does not enter them.
- **The manifest.** The run driver records `configuration: {declared, engine, record}` in each
  `run-manifest.json`:
  - `declared` comes from the mechanisms;
  - `engine` is `--engine-config`;
  - `record` is the states' record.
  - `declared` must equal the record, and the engine report must agree with it (exit 4).
- **Strict readers** (the states are the witness of one configuration):
  - **`mt_p22_consensus.py`** replays on the plain run. The plain states' record must be valid, of
    the run's events, and have the replaying engine's date context. Each replay's record must
    equal it. The output states carry the plain run's record.
  - **`mt_p23_order.py permute`** applies the same checks to the reference states and to each
    permuted run.
  - **`p23cfg_runs.py`**: a consensus run refuses a plain run whose manifest records another, or
    no, configuration.
- **Comparing readers** (runs of different valid configurations are compared on purpose, as in
  leave-one-out): `mt_scope_census.py`, `mt_p23_order.py census`, `mt_p22_held_force_check.py`,
  `mt_p22_precommence_check.py`, `mt_p22_commencement_check.py`, `mt_p22_silent_recheck.py` and
  `a3_conservation.py check` refuse:
  - a run with an invalid record;
  - a run with a record that is not of its events;
  - a run with no record whose events carry line evidence.
- **Legacy runs.** Runs without line evidence and without a record (p22, p22int) are accepted:
  the configuration cannot change them. Runs with line evidence and without a record (every
  p23int run) are refused. Their configuration cannot be established from the run, and some of
  them (inc-b, inc-c, loo-date) are of the invalid one.

## 5. Negative controls

All on macOS arm64, Apple clang 17 (the library and tools) and Homebrew LLVM 22 (sanitizers).

### 5.1 C (`make check`, rc 0)

- **`test/test_apply.c` `test_config`:**
  - the rule on all four inputs;
  - the probe, true on this build, refuses a NULL output;
  - `cik_ap_config_of` with and without line evidence, and an unknown `struct_size` refused;
  - `cik_ap_prepare` records the configuration;
  - a clone keeps the configuration;
  - line evidence stays recorded across calls.
- **`tools/apply_mutants.py`: 100/100 rejected.** The new mutants:
  - "line evidence without the date context accepted";
  - "configuration not recorded by prepare".

### 5.2 Scratch builds (`tools/a3_engine_config.py --scratch-control`, in `make check`)

Each build is compiled from a copy of the tree. On a fixture with and without line evidence, it
must:
- report its date context;
- refuse line evidence with exit 3, writing nothing, when the date context is off;
- otherwise write a record that passes the witness check.

| Build | Result |
| --- | --- |
| committed | as required |
| `date-context-never` (the run driver's edit) | as required: `date_context=false`, exit 3, no output; without line evidence exit 0, record `{false, false, ok}` |
| `date-ignored-by-split` | as required |
| `date-ignored-by-payload-bounds` | as required |

Planted mutants (each in a date-off build unless stated) re-allow the invalid configuration or lose
its record. Each is caught:

| Mutant | Caught by |
| --- | --- |
| the rule accepts lines without date | exit 0 where 3 is required |
| the probe always reports the date context | `--engine-config` says true |
| prepare does not refuse | exit 0 |
| amend-apply maps the refusal to a generic error | exit 1 |
| no configuration record (committed build) | witness check: no record, line evidence |
| the record says date context on | witness check: date-context mismatch |

### 5.3 Run driver and real data (`controls/runner-refusals.log`, `controls/witness-controls.log`, `controls/p23cfg_witness_controls.sh`)

**The run driver** refuses p23cfg-loo-date-A, -B, -C, inc-b-A, inc-c-A, inc-b-C and
inc-c-C-plain: **exit 3**, and no run directory.

**The scratch boundary on real data.** The driver's own date-off build (engines/off-date-b30f06c9c520):
- reports `date_context=false`;
- on p23cfg-A-plain's events (270 with line evidence): **exit 3**, no output;
- on the same events without `payload_lines`: exit 0, record
  `{date_context: false, line_evidence: false}` (valid).

**Witnesses.**

| Witness | Consumer | Result |
| --- | --- | --- |
| p23int-A-plain (no record, line evidence) | consensus | **4** |
| | permute | **4** |
| | held-force check | **4** |
| p22int-A (no line evidence) | held-force check | 0 (accepted) |
| A forged copy of p23cfg-A-plain recording lines without date | consensus | **3** |
| | `check-run` | **3** |
| A copy recording no line evidence for events that carry it | consensus | **4** |
| The valid date-off run without line evidence | `check-run` with the date-off engine | 0 |
| | `check-run` with the committed engine | **4** |
| | consensus with the committed engine | **4** |
| | permute with the committed engine | **4** |
| p23cfg-A-plain | `check-run` with the committed engine | 0 |

No refused consumer wrote output.

### 5.4 Formal (`formal/structure`)

- **The model** (`StructureDefs.lean`):
  - `cfgCheck`, the rule;
  - `readCfg`, a payload's reading under a configuration: `none` when the configuration is refused,
    else `combine`.
- **Theorems for every input:**
  - `cfg_lines_need_date`: an accepted configuration with line evidence has the date context;
  - `cfg_refuses_iff`;
  - `cfg_without_lines`;
  - `read_lines_only_with_date`: the line reading is used only under the date context;
  - `read_refused_whole`;
  - `read_valid_unchanged`.
- **Tables by `decide`, axiom-free:**
  - `cfgTable`: `cik_ap_config_check` on all four inputs;
  - `probeTable`: the build's probe.
- **C mutants:**
  - `config-lines-without-date-accepted` and `config-date-context-ignored` fail `cfgTable`;
  - `probe-ignores-split` fails `probeTable`.
- The probe's power on edited builds is §&nbsp;5.2's: a model cannot see a build it is not compiled
  from.
- **Review.** The `lifecycle` and `match` source maps were reviewed for the apply.c and split.c
  changes:
  - the new code runs before preparation and changes nothing on a build with the date context;
  - their drivers' tables are byte-identical to the committed ones;
  - `tools/formal.py --review` recorded the hashes.

**Runs** (local, `tools/formal.py`, one job at a time under the shared lock, Lean 4.19.0, all at
b30f06c; logs in `formal/`):

| Area | Result |
| --- | --- |
| structure (with mutants) | **pass**: Structure.lean 51 s, axioms pass; **13/13 C mutants rejected**, among them the new `config-lines-without-date-accepted` and `config-date-context-ignored` (in `cfgTable`) and `probe-ignores-split` (in `probeTable`); `month-context-dropped` is still rejected in `dateTable` |
| match (`--no-mutants`) | **pass**: Match.lean 487 s, axioms pass, 100,000-case differential with 0 disagreements |
| lifecycle (`--no-mutants`) | **pass**: Lifecycle.lean 4,910 s (peak 2.6 GB, beside the main runs), axioms pass, 100,000-case differential with 0 disagreements |

The lifecycle and match mutants were not run here; CI runs them in its shards.

## 6. Main runs (`runs/`, `controls/identity.json`)

`runs/p23cfg_runs.py` was run with the configurations p23cfg-A, -B and -C (consensus, each with its
plain run). Inputs and flags are p23int's; the engine is this branch at b30f06c.

| Run | State files compared with p23int | Differing | Events (sha256) | Payloads, base, payload-lines | Determined units at 2026-12-31 | Seconds |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| p23cfg-A-plain | 144 | **0** | = (2d3d1dc1…) | = | 1,930 | 151 |
| p23cfg-A | 144 | **0** | = | = | 1,936 | 3,303 |
| p23cfg-B-plain | 144 | **0** | = (1a41a5d0…) | = | 1,930 | 152 |
| p23cfg-B | 144 | **0** | = | = | 1,936 | 3,276 |
| p23cfg-C-plain | 144 | **0** | = (6a832b93…) | = | 1,978 | 218 |
| p23cfg-C | 144 | **0** | = | = | 1,984 | 3,059 |

- Every DATE.jsonl, DATE.applied.json and DATE.changes.jsonl is byte-identical to p23int's, so every
  determined value in A, B and C is unchanged.
- The only new file is `states/engine-config.json`. In every run it reads `date_context` true,
  `line_evidence` true, status ok; `events_with_lines` is 270 in A and B and 308 in C.
- `consensus.json` is equal except its run path and input digests (the engine binary differs).
- `census.json` and `order.json` are equal except paths and digests.
- The three runs ran at once, beside the formal jobs, so the seconds are not comparable with
  p23int's.

## 7. Limits

- The probe finds the date context switched off in `cik_ap_date_context` or at either call site. An
  edit elsewhere that changes date reading without changing the probe's two texts is not found by
  the probe. Such a build is still recorded: its run driver declares its edits, and a scratch build
  must report the date context those edits leave.
- Not guarded (they read states, and do not consume them as a configuration witness):
  - `mt_p23_ws_census.py`, `mt_p23_cgran.py`, `mt_p23_dep.py`, `mt_p22_own_*`, `a3_*` helpers;
  - the p21 evaluation tools, which were not touched;
  - the data-side `p23int_controls.py`.
- Every p23int run carries line evidence without a record, so the guarded tools now refuse it.
  Re-running a control on those runs needs a re-run on this tree.
- Run here: `make check`, `make lint` (clang-format 22.1.8), and `make sanitize` with Homebrew
  LLVM (ASan and UBSan; rc 0, including the scratch control). Not run here: the lifecycle and
  match mutant shards, Linux GCC and Windows. CI runs them.
- Other workstreams (`l128`, `iorder`) change the engine at the same time. On integration:
  - their runners need the record (it is written by `amend-apply` itself);
  - mutants anchored on `cik_ap_prepare`'s start need a re-check. One line changed there:
    `cik_status s = ensure(...)` became `s = ensure(...)`.
