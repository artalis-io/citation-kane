# A3 Phase 2.3 integration 3 (`guard` + `grp` + `simul`): receipt

Status: **experimental, development.** Dated 2026-12-23. Local branch `int3` from `feat/a3-p23-int` at
ec3b896 (integration 2). Not pushed by this workstream. Data (not in Git):
`~/artalis.io/data/citation-kane/eval/a3/p23/int3/`.

What was and was not touched:
- No evaluation truth was opened, and nothing was scored. The held-out sample and `njt/` were not opened.
- No ledger reached a mode A or B input.
- No registered output, ledger, threshold, earlier run directory or receipt was changed. The int2, simul,
  grp, guard, int, p22 runs were only read.

**A determination is not a correctness claim.**

## 1. In brief

- **Merged** (signed, `--no-ff`, in the brief's order): `guard` d2b805c → 7f9ebad (clean); `grp` bbc6f81 →
  985d6e4 (textually clean; one semantic conflict with guard resolved in the merge, § 2); `simul` 0ba78fe →
  b7ca7e1 (clean). No further code commit; this receipt is the only other commit.
- **Main results at 2026-12-31** (fixed denominators 510 A / 513 C; registered population in brackets), by
  this cumulative engine, fresh runs through the guard:

  | Run | Determined | int2 |
  | --- | --- | --- |
  | A (= B) | **405/510 = 79.4%** (397/502) | 405/510 |
  | C, ledger v3.2 + `--primary` | **433/513 = 84.4%** (414/494) | 416/513 |
  | C, ledger v3.1 + `--primary` | **431/513 = 84.0%** (412/494) | 414/513 |
  | Before consensus (plain) | A 399/510, C 427/513, C-v31 425/513 | A 399, C 410, C-v31 408 |

- **grp's leftover `instruction_order` cases are recovered:** § 9 (3), § 56 (2), § 59 and § 234 (3) are
  determined in C at 2026-12-31 (and from 2014-03-15), by simul, not by grp.
- **What grp adds on top of simul: 0.** int3-C and simul-C differ in no unit-date (census: 0 changes of any
  kind at 48 dates); their state files differ only in the order of 40 `applied.json` event lists (grp's
  instruction names). grp's +13 provisions (int2 → grp) are a subset of simul's +17.
- **Collateral against int2: 0 newly undetermined, 0 changed determined values, 0 unsafe flags,** in A, B, C
  and C-v31. Newly determined: A and B § 9 (2) × 15; C exactly iorder's 1,220 unit-dates (38 units), and
  iorder's 210 possible unit-dates disappear again; both unit-date for unit-date the int2 lists.
- **Four-population census** (union of 520 provisions, 48 dates; § 7): **0 value disagreements** at every
  date, in int3 and in int2. At 2026-12-31: both 399, A only 16, C only 40, neither 65 (int2: 385, 30, 37,
  68).
- **Increments** (A / C at the cutoff, by replays of each partial merge's engine): int2 405/416 → +guard
  405/416 (states byte-identical to int2) → +grp 405/429 → +simul 405/433 (§ 8).
- **Controls**: conservation 0 unaccounted; pre-commencement, held force, commencement boundary 0
  violations; silent-omission substitute 437 present, 8 superseded, 0 absent; permutation 0 differences in
  every seed (1–8) for A, B, C, C-v31; p23int's 24 historical § 128 unsafe unit-dates preserved, not
  reproduced (§ 6).
- **Checks**: `make -j8 check` pass, `make lint` pass; guard's static check 150 tools, controls 491/491,
  bypass mutants 73/73. `make sanitize` (Homebrew clang 22.1.8, ASan + UBSan) pass, no sanitizer report. Formal (local, shared lock): lifecycle, match and structure pass (`Lifecycle.lean` 4,959 s, peak 3,040 MB, on the third attempt; § 4), each 100,000-case differential 0 disagreements.

## 2. Merges and conflicts

Signed `--no-ff` merges, in this order:

| Merge | Commit | Conflicts and resolution |
| --- | --- | --- |
| `guard` d2b805c | 7f9ebad | none (tools only) |
| `grp` bbc6f81 | 985d6e4 | textually none (`Makefile`, `tools/mt_ledger_records.py` merged automatically). **One semantic conflict:** grp's new census tool `tools/mt_p23_grp.py` read a run's events directly (`--events`), which guard's static check refuses (`make lint`: "takes --events but never opens it through the run validator"). Resolved in the merge commit: the tool opens the events through the validator (`open_events`, `--legacy-run`, labelled output), and it is registered in guard's `CONSUMERS` (16/16 controls, 2/2 bypass mutants caught). Its census of the int3 runs equals grp's own census (A and C) except the events path |
| `simul` 0ba78fe | b7ca7e1 | none. guard and grp change no C, formal or CI file, so `src/`, `include/`, `formal/`, `test/` and `.github/workflows/ci.yml` equal simul's tip byte for byte |

- **Source maps.** No conflict. `tools/formal.py --review` records no change; the merged
  `formal/{lifecycle,match,structure}/source-map.json` are simul's.
- **Tables.** The lifecycle, match and structure drivers, rebuilt from the merged C, export tables
  byte-identical to the committed `LifecycleData.lean`, `MatchData.lean`, `StructureData.lean`.
- **Mutants.** All **168** C mutants declared in the 15 `formal/<area>/checks.json` occur exactly once in
  the merged C (lifecycle 80, qualify 18, structure 13, match 12, ingest 8, payload 8, completeness 7,
  destructive 7, accept 5, commence 3, scope 3, civil, quote, table, text 1 each). Because the C and formal
  trees equal simul's tip, each mutated table is identical to the one on its registering branch (simul for
  lifecycle; integration 2's branches for the rest) by construction; no mutant was run in Lean here.
- **CI.** simul's 40 lifecycle shards of at most two mutants, match 4, structure 2
  (`tools/test_formal_shards.py` passes in `make check`).
- **Interaction review.** guard changes how tools *read* runs; grp changes the instruction names that the
  mode C driver writes; simul changes how the engine applies ReplaceText operations sharing a target inside
  one instruction. grp splits TV/2013/252 § 175 (3)+(4)+(34) into three instructions; simul acts inside
  (34). With both, (34) is still one instruction, and its § 9 (2) and § 9 (3) substitutions are each
  determined (§ 5).

## 3. Checks run here

macOS arm64, Apple clang 17 for `make check`; Homebrew LLVM clang for the sanitizers; Python 3.15. The host
was shared with other workstreams throughout (load averages 35 to 240).

| Check | Result |
| --- | --- |
| `make -j8 check` (at b7ca7e1) | **pass**, 27:08. `apply_mutants` 100/100, `amend_mutants` 41/41, `verify` 110/110, `accept` 52/52, `qualify` 34/34, `subject` 23/23, `ledger_primary_mutants` 10/10, `grp_mutants` 13/13, consensus 4/4, `test_formal_shards` (lifecycle 40, match 4, structure 2), `test_apply` (simul's `test_simul`, `test_iorder`) |
| guard after the merge (in `make check`) | static check `--lint-self-test` 14/14 and `--lint` 150 tools (22 exemptions); `--controls` **29 consumers, 491/491** (int2's guard: 28, 475; + `mt_p23_grp`, 16); `--mutants` **73/73 caught** (+ 2 for `mt_p23_grp`); `a3_engine_config --self-test` (17 variants), scratch control 6/6; `a3_guarded_exec --self-test` |
| `make lint` | **pass** (`tools/lint.py`, `a3_run_guard_check --lint`, clang-format check) |
| `make sanitize CC=/opt/homebrew/opt/llvm/bin/clang` | **pass** (rc 0; 5:19:19 wall under contention; no ASan or UBSan report; every mutant suite as in `make check`, guard 491/491 and 73/73; score `wrong_confident` 0 on synthetic, edge_cases and mk_sample) |
| formal | § 4 |

**Not run here:** the 80 + 12 + 13 lifecycle, match and structure mutants in Lean (CI); Linux GCC and clang,
Windows (CI); `make thread-sanitize`, `make fuzz`; leave-one-out, `nogeometry`, simul's exhaustive input
orders (the 8-seed permutation test was run).

## 4. Formal (local, one job at a time through the shared lock; `int3/formal/`)

Lean 4.19.0 (the pinned copy), `tools/formal.py --area X --no-mutants`, at b7ca7e1 (tree 5c9a20c4…):

| Area | Result | Lean main file | Job (wall) | Peak (`time -l`) |
| --- | --- | --- | --- | --- |
| lifecycle | **pass**: Defs, Data, `Lifecycle.lean`, axioms; `lean --run` 100,000 cases, **0 disagreements** | 4,959 s, peak 3,040 MB | 5,102 s | 3,189 MB (3,733 s CPU) |
| match | **pass**; 100,000 cases, **0 disagreements** | 1,416 s, peak 1,443 MB | 1,513 s | 1,513 MB |
| structure | **pass** (axioms pass) | 185 s, peak 2,195 MB | 199 s | 2,313 MB |

- Times are wall-clock under heavy contention and are not comparable with earlier receipts (simul: lifecycle
  4,840 s at load about 45; int2: 4,017 s).
- **The lifecycle job ran three times.** Attempts 1 and 2 were killed by `tools/formal.py`'s wall-clock
  limit, not refused by Lean: attempt 1 at the CI value `--timeout 5400` (5,545 s wall, 1,532 s CPU, load
  about 200), attempt 2 with the local limit raised to `--timeout 10800` (10,800 s wall, 3,413 s CPU, load
  160 to 240). Attempt 3 (`--timeout 10800`, load about 40) passed in 4,959 s for `Lifecycle.lean`, under
  CI's 5,400 s step limit. The logs of all three are kept (`lifecycle-attempt{1,2}-timeout.log`). The memory
  cap was never reached (peaks 2,486, 2,439 and 3,040 MB).

## 5. Runs (`int3/runs/`, runner `int3_runs.py`)

**The runner.** A copy of grp's `grp_runs.py` (itself int2's with `--instruction parts`). Changed:
- every configuration names a **stage**, a signed commit of this branch: `guard` 7f9ebad, `grp` 985d6e4,
  `simul` b7ca7e1 (the integration). Its engine and every tool come from `git archive` of that commit
  (`int3/engines/src-<commit>/`), never from a worktree;
- grp (`--instruction parts`) from the stage `grp` on; the stage `guard` runs C with `--instruction
  provision`, as int2;
- guard's rules (`mt-p23-guard.md` § 10): the run driver's census passes `mt_scope_census --unsealed`; the
  witness check of the engine's states goes through a validator session (`open_states(..., unsealed=True)`),
  not the retired `check_witness`; every replay (consensus) uses the run's own engine binary;
- the primary evidence of C is the same stage's `-A-plain` and `-B-plain` events.

Inputs are p23int's (`p23/int/inputs`, read only), ledger v3.2 (v3.1 for C-v31), as int2. **Every run is fresh
and every run validates** (`a3_engine_config check-run`: qualified, record `{date_context: true,
line_evidence: true}`, 270 events with line evidence in A and B, 308 in C).

| Run | Stage | Events (sha256) | Equal to | Consensus seconds |
| --- | --- | --- | --- | ---: |
| int3-A | simul | 2d3d1dc1… | p23int2-A | 6,938 |
| int3-B | simul | 1a41a5d0… | p23int2-B | 6,870 |
| int3-C (v3.2 + `--primary`) | simul | 6530b161… | grp-C | 6,494 |
| int3-C-v31 (v3.1 + `--primary`) | simul | 79f96f52… | – (int2's c5117038… with grp's instruction names) | 5,359 |
| int3-guard-A, -C | guard | 2d3d1dc1…, 00869ad3… | p23int2-A, -C | 4,440, 6,040 |
| int3-grp-A, -C | grp | 2d3d1dc1…, 6530b161… | grp-A, grp-C | 3,945, 5,199 |

Plain runs: 188 to 215 s each. B was run at the stages guard and grp only as plain runs (C's primary
evidence); the decision row needs A and C.

- **Primary-evidence check** (driver of C): v3.2: 359 payload events, 359 consistent, 0 contradicted, pairs
  318 `agree` + 1 `agree_layout` per stream (= int2). v3.1: ledger:203 contradicted (`ledger_contained`
  against A and B) and refused, as int2.
- **Engines.** Stage binaries: guard d82fb0a6…, grp 54b040d1…, simul 8df49316…. guard and grp have
  byte-identical `src/` and `test/`; their binaries differ in 263 bytes, including the Mach-O `LC_UUID`
  (different build directories). Not investigated further; the states they produce are byte-identical where
  the inputs are (§ 6).
- **The batch shell was killed externally** at about 23:43 by another workstream's `pkill -f batch.sh`. Its
  three in-flight Python runs (int3-A, int3-B, int3-grp-C) survived and completed; the four configurations
  its streams had left (int3-C-v31, int3-guard-A, int3-guard-C, int3-grp-A) were started by `int3_rest.sh`
  after them. No run was interrupted or run twice.

**State identity** (144 state files each, the record excluded):

| Pair | Differing files |
| --- | --- |
| int3-A, -B (and plain) vs simul's | **0** |
| int3-C (and plain) vs simul's | 40: `applied.json` only, the order of the applied events (grp's instruction names); every unit state byte-identical |
| int3-C vs grp-C | 40: the dates from 2014-03-15 (simul's recovery) |
| int3-guard-A, -C (and plain) vs int2's | **0** |
| int3-grp-A, -C (and plain) vs grp's | **0** |

## 6. Collateral, unsafe recovery and controls (`int3/controls/`, `int3/controls-legacy/`)

The controls script `int3_controls.py` (built from `int2_controls.py` and `grp_controls.py`, both unchanged,
with the same `p23int_controls.py` helpers) runs under `tools/a3_guarded_exec.py` in two parts:
`--part qualified` (strict: every run it touched validated: int3, int2, simul, grp) and `--part legacy`
(under `--legacy-run`: p22int and p23int predate the configuration record; output labelled `legacy, not
qualified`).

**Against int2 (48 dates):**

| Mode | Newly determined | Newly undetermined | Changed determined value | Appeared / disappeared |
| --- | --- | ---: | ---: | --- |
| A, B (consensus and plain) | § 9 (2) × **15** = int2's `iorder` list | **0** | **0** | 0 / 0 |
| C (consensus and plain) | **1,220** unit-dates, 38 units = int2's `iorder` list exactly (0 outside, 0 missing) | **0** | **0** | 0 / 210 (`iorder`'s possible units) |
| C-v31 vs int2-C-v31 | 1,220, the same | 0 | 0 | 0 / 210 |

- **Against simul:** A, B, C: 0 changes of any kind. **Against grp:** A, B § 9 (2) × 15; C 325 unit-dates
  (10 units: § 9, § 9 (2), § 10, § 10 (1) to 2019-04-26; § 9 (3), § 56, § 56 (2), § 59, § 234, § 234 (3) to
  the cutoff), 0 undetermined, 0 changed.
- **C-v31 vs C:** § 128, § 128 (1), § 128 (3) undetermined (72 unit-dates), § 128 (2) absent (24), as int2.
- **Against p23int (legacy):** A, B: 0 changes. C: § 128 and § 128 (1) value changed at 24 dates each and
  § 128 (2) appeared × 24 (`l128`), nothing else. **Against p22int (legacy):** A 5,242 and C 6,607
  unit-dates newly determined, 0 undetermined, 0 changed values.
- **Status changes at the cutoff** (changed population): C vs int2, 17 undetermined → determined: subtitle 5
  title, subtitle 5/A, § 9 (1)–(3), § 10 (1)–(4), § 11 (1), (2), § 11/A, § 22 (2) b), § 56 (2), § 59,
  § 234 (3), § 300 (= `iorder`'s 17); vs grp-C: § 9 (3), § 56 (2), § 59, § 234 (3). A, B: none. None the
  other way.
- **Unsafe recovery** (destructive before the date while determined in force; the other mode determining
  another value): **0 rows in all 24 checks**: A, B, C against int2, simul, grp, p22int and p23int; C-v31
  against int2-C-v31 and p22int; A against p22int with C-v31 as the other mode; every stage increment.
- **The historical § 128 regression.** p23int's 24 unsafe unit-dates (`p23/int/controls/controls.json`,
  sha256 79f6c520…, unchanged; `main-C`, § 128, `other_mode_differs`, 2020-01-01 to 2026-12-31) are preserved
  and **none is reproduced** by int3-C. p23int-C's states still match its manifest; its events are still
  6a832b93…. In int3, § 128's text in C equals A's at every date where both determine it (0 differences).
- **§ 227 (1) b)** at 2026-12-31: repealed, determined, in A and B.

**Rechecks** (`int3_rechecks.sh`: int2's with int3 paths, each run's own engine, the commencement check under
`--legacy-run` because its reference p22int-noconsensus-M predates the record):

| Control | A | B | C (v3.2) | C-v31 |
| --- | --- | --- | --- | --- |
| conservation | **0 unaccounted**: applied 292, held 47, inert 2, supplement 1, superseded 1; 324 covered + 1 inert (int2: 290, 49: § 9 (2)'s two operations now applied) | the same | – | – |
| pre-commencement | 275 changes, 4 resurrections, **0 violations** | the same | 277, 4, **0** | 277, 4, **0** |
| held force | 10 held, 1,765 unit-dates, all undetermined, **0 violations** | the same | 2, 43, **0** | 3, 115, **0** |
| commencement boundary (41 dates, own engine, vs p22int-noconsensus) | **0 violations**; 1,659 lifecycle / 7,207 wording changed (= int2) | the same | **0**; 3,092 / 8,018 (= simul) | **0**; 3,116 / 7,922 |
| silent-omission substitute | **437 present, 8 superseded, 0 absent** | the same | – | – |
| permutation (`mt_p23_order permute`, seeds 1–8, plain runs) | **0 in every seed** | **0** | **0** | **0** |

Plain runs give the same rechecks (conservation applied 285, held 54 before consensus).

## 7. Four-population census (`int3/census4/`, script `int3/int3_census4.py`)

**The common denominator.** The fixed denominators are the changed provisions of the registered population
whose registered status is det or undet (`p23/dep/population-{A,C}.json`): A 510, C 513, intersection 503,
**union 520**. They differ because a provision dead (or absent) in one mode's registered run is out of that
mode's denominator:
- in A's, not C's (7): subtitle 24/A (absent in C), § 204 (3), § 294 (1) h) ha)–hc), § 99 (4) a), b)
  (dead in C);
- in C's, not A's (10): § 172 a)–d), § 226 (1), (3), § 83 a)–d) (dead in A).

The census uses the union, so every provision either mode counts is classified in both.

**The rule.** At each of the 48 state dates, each provision is classified by the two runs' states with W5's
status rule (`mt_p23_dep.status`, imported): determined = det or dead. Both / A only / C only / neither
(split into undet/undet, undet/absent, absent/undet, absent/absent). For "both", the values are compared as
the A/C common census does (state, `existence_determined`, kind, text, own text and title when both
own-determined, `in_force` when both in-force-determined; a title unit compares its title); history
differences are counted apart. Every run is opened through the validator (all qualified).

**At 2026-12-31:**

| Pair | Both | A only | C only | Neither | Value disagreements (both) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **int3** (int3-A, int3-C) | **399** | **16** | **40** | **65** (64 undet/undet, 1 undet/absent) | **0** |
| int3-v31 | 397 | 18 | 40 | 65 | 0 |
| stage grp | 396 | 19 | 39 | 66 | 0 |
| stage guard | 385 | 30 | 37 | 68 | 0 |
| int2 | 385 | 30 | 37 | 68 | 0 |
| int2-v31 | 383 | 32 | 37 | 68 | 0 |

**Unit-dates** (520 × 48 = 24,960):

| Pair | Both | A only | C only | Neither | Value disagreements |
| --- | ---: | ---: | ---: | ---: | ---: |
| **int3** | **19,329** | **259** | **992** | **4,380** (2,379 undet/undet, 38 undet/absent, 1,963 absent/absent) | **0** |
| int2 | 18,799 | 774 | 902 | 4,485 | 0 |

- **0 value disagreements at every date** in every pair. History-only differences in int3: 12 provisions,
  220 unit-dates (not values).
- A only at the cutoff (16, all undetermined in C): § 118 (4), § 121 (1), § 127 (2), § 130, § 135 (7),
  § 143 (5), § 146 (1), § 146 (1) b), § 195 (5), § 295 (6), § 295 (9), § 297, § 297 (4), § 66 (6),
  § 77 (2) a), § 98 (2): the 16 that were A only before `iorder` too. `iorder`'s 14 are no longer A only.
- The per-date series (both from 384 to 416 in int3, 370 to 408 in int2) is in `census4.md` and
  `census4.json` (`series`; per date: both, A only, C only, neither and its split, disagreements;
  `final_lists`; `value_disagreements`, empty).
- W5's exclusive sets (det only, dead apart; `controls/brief.json`) at the cutoff: int3 A only 16, C only 33,
  both 381, neither 64, dead in one mode only 7 (int2: 30, 30, 367, 67, 7). W5's common census: 381 common
  units, 16,715 unit-dates, 0 value disagreements, 181 history-only rows (9 units).

## 8. Decision-table row and increments

**Row "Combined correctness fixes"** (2026-12-31, by this cumulative engine, b7ca7e1; not by adding deltas):

| Mode | Fixed denominator | Registered | Plain |
| --- | --- | --- | --- |
| A (= B) | **405/510 = 79.4%** | 397/502 = 79.1% | 399/510 |
| C (v3.2 + `--primary`) | **433/513 = 84.4%** | 414/494 = 83.8% | 427/513 |
| C-v31 (comparison) | 431/513 = 84.0% | 412/494 = 83.4% | 425/513 |

**Cumulative increments** (each stage's own engine and tools, from `git archive` of the partial merge, fresh
runs):

| Stage | Commit | A | C | Change in C (provisions at the cutoff / unit-dates) |
| --- | --- | --- | --- | --- |
| int2 (reference runs) | ec3b896 | 405/510 | 416/513 | – |
| + guard | 7f9ebad | 405/510 | 416/513 | 0; every state file byte-identical to int2's |
| + grp | 985d6e4 | 405/510 | 429/513 | +13 / +895, 210 disappeared; = grp's own runs byte for byte |
| + simul | b7ca7e1 | 405/510 | **433/513** | +4 (§ 9 (3), § 56 (2), § 59, § 234 (3)) / +325 |

A changes at no stage at the cutoff; simul adds § 9 (2) × 15 before 2019. Taken alone, simul gives
433/513 (`p23simul-C`) and grp 429/513; together 433/513, the same unit states as simul alone. **grp's
coverage on top of simul is 0.** The order of the stages matters only for the attribution: grp's 13 are
inside simul's 17.

## 9. Assurance boundary

Four levels: **abstract semantics** (Lean theorems over modelled inputs); **C correspondence** (differential,
mutation and exhaustive tests linking the C to the model); **legal interpretation** (the documented statutory
reading the semantics encodes); **source extraction** (empirical validation of the inputs against the
gazette).

| Fix | Abstract semantics | C correspondence | Legal interpretation | Source extraction |
| --- | --- | --- | --- | --- |
| **simul** (simultaneous substitution) | `formal/lifecycle`: `simul_perm`, `simul_atomic`, `simul_weave`, `simul_disjoint`, `simul_conflict`, `simul_ambiguous`, `simul_self`, `simul_refused`, `simul_determined`, `simul_value`, `iso_forced`, the `iorder` theorems restated over items. Proved here: all of them, `Lifecycle.lean` at b7ca7e1 (attempt 3, § 4), axioms pass. Missing: scoped (sentence, opening, closing, title), layout-equivalent and context-checked replacements are not modelled; nested targets are not joined | `iordTable` 37 rows, 100,000-case differential (0 disagreements here); 80 lifecycle mutants, pre-checked on simul's branch (80/80), **not run in Lean here** (CI); `test_simul`, `test_iorder`; simul's exhaustive input orders (191 variants, 0, on simul's branch, not re-run); 8-seed permutation here (0). Missing: Lean mutant runs (CI), exhaustive orders of the two large C instructions | rests on R/2009/IRM/61 § 100 (2) a) (a replacement takes the place of words of the text **in force**) and § 101 (2) (one provision takes effect at one time), Magyar Közlöny 2009-182, read by hand in simul's receipt. **A documented semantic assumption until independently reviewed for its full scope**: not reviewed by a second reader here; extended by the engine only to ReplaceText of one target inside one instruction | § 9 (2) at 15 dates corroborated by TV/2019/34 § 100 (1)'s re-enactment words (simul § 4). No consolidated text consulted (none admissible); no gazette-wide validation of the substitutions' results |
| **grp** (independent instruction parts, mode C) | none: the driver rule is not modelled. The title/inner independence is the engine's `title_apart`, argued and tested by `iorder`, **not proved** (open theorem, grp § 7) | `mt_ledger_records --self-test` (positive and negative controls), `grp_mutants` 13/13; the stage replay equals grp's runs byte for byte. No differential against a model | the criterion (own complete formula, disjoint footprints, no commencement, order, structural, payload or cross-reference dependency) is grp's reading of the instrument's text structure; C9 is lexical. Not independently reviewed | TV/2013/252 § 175 (1)–(4), (34) read by hand in the Magyar Közlöny view (grp § 3); mode C only, on the ledger's recorded carrier lines |
| **guard** (one run validator) | not applicable (tooling; no engine semantics) | validator self-test (17 variants), 491/491 negative controls over 29 consumers, 73/73 planted bypass mutants, static check 14/14 planted cases; every run here validated. Missing: the static check sees common path forms only; the audit hook does not cover shell steps | not applicable | not applicable |
| int2's fixes carried (l128, cfg, iorder) | as int2 (lifecycle, match, structure proofs) | as int2 | as their receipts | as their receipts |

Across all four: **a determination is not a correctness claim.** No scoring was run and no truth opened, so
`wrong_confident` is not measured by this integration.

## 10. Open gaps and decisions (listed, not decided)

1. **Simultaneous substitution is an assumption** (§ 9) until an independent review of § 100 (2) a) and
   § 101 (2) for its full scope (in particular whether "the text in force" excludes the other replacements'
   output in every case the engine forms, and the self-overlap and dominance refusals).
2. **grp's A/B finding** (grp § 4.2): A and B give each point of one paragraph its own instruction where the
   points share opening and closing words. With simul, the cost of merging them in A would need a new
   measurement; not decided.
3. **grp's independence theorem** (title change vs operation inside its unit) is open.
4. **Lifecycle mutants in Lean** run only in CI; none was elaborated here.
5. **References predate the record**: p22int, p23int and p22int-noconsensus are read only in legacy mode
   (commencement boundary, the legacy controls), labelled.
6. **Host contention** made every time here incomparable; the lifecycle proof needed three attempts for wall-clock reasons only (§ 4).

## 11. Data (`eval/a3/p23/int3/`)

- `runs/`: `int3_runs.py`, `batch.sh`, `int3_rest.sh`, `batch.log`, 18 run directories with manifests.
- `engines/src-<commit>/`: the three stage archives and their builds.
- `controls/` (`controls.json`, `brief.json`, `census/`, `rechecks/`, `rechecks-summary.json`, `permute/`),
  `controls-legacy/` (labelled), `census4/` (`census4.json`, `census4.md`, `census4-int2.json`),
  `grp-census/`.
- `formal/`: `formal.sh`, `formal.log`, the job logs (`lifecycle-attempt1-timeout.log` kept).
- Scripts: `int3_controls.py`, `int3_census4.py`, `int3_rechecks.sh`, `int3_permute.sh`, `quick_shares.py`,
  `rechecks_summary.py`. Logs: `make-check.log`, `make-lint.log`, `make-sanitize.log`, `controls.log`,
  `controls-legacy.log`, `rechecks-*.log`, `permute.log`.

