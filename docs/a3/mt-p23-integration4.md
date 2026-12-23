# A3 Phase 2.3 integration 4 (int3 + `prov` + `perm` + `isol`): receipt

Status: **experimental, development.** Dated 2026-12-23. Local branch `int4` from f2f707a (integration 3:
guard + grp + simul). Not pushed by this workstream. Data (not in Git):
`~/artalis.io/data/citation-kane/eval/a3/p23/int4/`.

What was and was not touched:
- No evaluation truth was opened, and nothing was scored. The held-out sample and `njt/` were not opened.
- No ledger reached a mode A or B input.
- No registered output, ledger, threshold, earlier run directory or receipt was changed. The int3, int2,
  isol, prov, p23int and p22int runs were only read.

**A determination is not a correctness claim.**

## 1. In brief

- **Merged** (signed, `--no-ff`, in the brief's order): `prov` 29112c3 → d2941dd (clean); `perm` c5758a9 →
  b22ae6d (four add/add conflicts, resolved to prov's versions, § 2); `isol` f9a5f2d → 3c82e63 (textually
  clean; one semantic conflict with guard resolved in the merge, § 2). Then one tools commit, 16aecf7:
  the Windows decode fix (§ 3). This receipt is the only other commit.
- **Results at 2026-12-31** (fixed denominators 510 A / 513 C; registered population in brackets), by this
  cumulative engine (16aecf7), fresh runs through the guard:

  | Run | Determined | int3 | isol (isolf) |
  | --- | --- | --- | --- |
  | A (= B) | **405/510 = 79.4%** (397/502) | 405/510 | 405/510 |
  | C, ledger v3.2 + `--primary` | **439/513 = 85.6%** (420/494) | 433/513 | 435/513 |
  | C, ledger v3.1 + `--primary` | **437/513 = 85.2%** (418/494) | 431/513 | – |
  | Before consensus (plain) | A 399/510, C 433/513, C-v31 431/513 | A 399, C 427, C-v31 425 | A 399, C 429 |

- **C is 439/513, not the 435/513 the brief expected.** 435 is isol's own result, measured on grp's engine
  without simul. The two fixes add up: simul's four (§ 9 (3), § 56 (2), § 59, § 234 (3); int3 433) plus
  isol's six (§ 130, § 188, § 295 (6), § 297, § 297 (4), § 66 (6)). The sets are disjoint and no value
  changes (§ 6). No determined value changed and no unsafe flag appeared, so this is not a stop condition.
- **Collateral against int3: 0 newly undetermined, 0 changed determined values, 0 unsafe flags,** in A, B,
  C and C-v31. Newly determined: A and B none; C (and C-v31) exactly isol's **145 unit-dates in 6 units**
  (plain: 153, with § 209 (2) a)).
- **Which files differ from int3, and why.** These are the two expected causes and nothing else (§ 5):
  - A and B: the 40 `DATE.changes.jsonl` from 2014-03-15 on. Each holds the same multiset of lines, with
    § 9 (2)'s two `REPLACE_TEXT` records swapped (prov). Every unit state and `applied.json` is identical.
  - C: 34 dates from 2016-01-01, in `DATE.jsonl`, `applied.json` and `changes.jsonl`. These are isol's
    145 unit-dates. The 11 ledger events that isol isolates are applied.
- **Increments** (A / C at the cutoff, by replays of each partial merge): int3 405/433 → +prov 405/433 →
  +perm 405/433 → +isol **405/439**. The +isol stage's states are byte-identical to the head's (§ 8).
- **Four-population census** (union of 520 provisions, 48 dates; § 9): **0 value disagreements at every
  date.** At 2026-12-31: both 404, A only 11, C only 41, neither 64 (int3: 399, 16, 40, 65).
- **Controls**: conservation 0 unaccounted; pre-commencement, held force and commencement boundary 0
  violations; silent-omission substitute 437 present, 8 superseded, 0 absent; permutation 0 differences in
  every seed (1–8) for A, B, C and C-v31; p23int's 24 historical § 128 unsafe unit-dates preserved and not
  reproduced (§ 7).
- **Harness** (iorder-perm, every instruction k ≤ 8, every permutation): **0 raw, 0 class and 0 normalised
  differences** in A (16), B (16) and C (44 ≤ 8, including § 175 (34) at k = 8 in all three variants).
  The composition of § 175 (34) and § 150 is unchanged under isol's grouping, so § 150 was not rerun at
  k = 10 (§ 10).
- **Checks**: `make -j8 check` pass, `make lint` pass, `make sanitize` (Homebrew clang, ASan + UBSan) pass.
  Guard: static check 152 tools, controls 540/540 over 32 consumers, bypass mutants 80/80. Formal, local,
  through the shared lock: lifecycle, match and structure pass, each 100,000-case differential with 0
  disagreements (`Lifecycle.lean` 5,852 s, peak 2,914 MB) (§ 4).

## 2. Merges and conflicts

| Merge | Commit | Conflicts and resolution |
| --- | --- | --- |
| `prov` 29112c3 | d2941dd | none (f2f707a is its base) |
| `perm` c5758a9 | b22ae6d | add/add in `Makefile`, `test/iorder_perm.c`, `test/fixtures/iorder-perm/base.json`, `tools/iorder_perm.py`. perm's harness files at c5758a9 equal prov's cherry-pick 9cae89e byte for byte. The conflicts are prov's later edits (guard routing, UTF-8 IO, fixture cases I10, I11, the guard check lines in `Makefile`), so all four were resolved to prov's versions. perm's fixture `events.jsonl` is prov's `fixture-events.jsonl` (renamed because the run-output name is reserved to the validator) and was dropped. The merge adds only `docs/a3/mt-p23-perm.md` |
| `isol` f9a5f2d | 3c82e63 | Textually none (`Makefile`, `tools/mt_ledger_records.py` merged automatically). **One semantic conflict with guard,** as int3 had for grp: `tools/mt_p23_isol.py` read a run's events (`inject --events`, `--alt`) and wrote and read the engine's states by name, and guard's static check refuses that (4 violations). Resolved in the merge: `inject` opens `--events` and `--alt` through the validator (`open_events`, `--legacy-run`, labelled output), with `--base` and `--driver` defaulting to that run's files. Each injection's engine output is written through `a3_engine_config.layout` and read back through the witness check (`open_states(..., unsealed=True)`, the tool's own output). `regroup` is a run driver's step (the pre-engine records of the run it builds), so it calls the guard and `ready()` without opening a run, as `mt_p23_order edges` does. There are two `CONSUMERS` entries (`inject`, `inject --alt`): controls 16/16 and 17/17, bypass mutants 5/5. `regroup`'s code is unchanged |

- **C and formal trees.** isol and perm change no C, formal or CI file, so `src/`, `include/`, `formal/`,
  `test/` and `.github/` equal prov's tip byte for byte at 3c82e63 and 16aecf7.
- **Mutants.** All **169** C mutants declared in the 15 `formal/<area>/checks.json` occur exactly once in the
  merged C: lifecycle 81, qualify 18, structure 13, match 12, ingest 8, payload 8, completeness 7,
  destructive 7, accept 5, commence 3, scope 3, and civil, quote, table and text 1 each. Since the trees
  equal prov's tip, each mutated table is identical by construction to the one on its registering branch
  (prov for lifecycle, earlier integrations for the rest). No mutant was run in Lean here.
- **Tables and source maps.** The formal jobs (§ 4) rebuild each driver from the merged C and require its
  export to equal the committed `*Data.lean`. They pass, so the driver output has not changed and nothing
  needed regenerating. `tools/formal.py --review` records no change.
- **CI.** prov's 41 lifecycle shards of at most two mutants, match 4, structure 2 (`test_formal_shards`
  passes).
- **Interaction review.**
  - prov changes only the order of a substitution's change records and its name, by content.
  - isol changes the instruction names of A and B (§ 40 c) ca)+cb) joined) and the grouping of C (points
    apart, with the `formula_incomplete` hold).
  - In C, § 175 (34), where simul acts, is still one instruction with the same eight events (the ledger
    records one carrier). The four simul recoveries therefore stand, and isol's six are elsewhere
    (TV/2015/223 § 86, TV/2017/197 § 321, TV/2019/126 § 89, TV/2020/135 § 40 and others).
  - No carrier is held by `formula_incomplete` on the real inputs.

## 3. The Windows decode fix (16aecf7) and its vacuity check

**Cause.** perm's Windows CI log has non-fatal `UnicodeDecodeError: 'charmap' codec can't decode byte 0x9d`
tracebacks from subprocess reader threads, under `tools/verify_mutants.py` (6) and `tools/amend_mutants.py`
(4). With `text=True` and no encoding, the test programs' UTF-8 output is decoded with the locale codec
(cp1252). On Windows, `communicate` reads in threads, so a decode error there leaves that stream `None` and
is printed but not raised.

**Fix.** Every subprocess text capture in `tools/` that decodes output of our programs, compilers, git or
Lean now names its encoding: 52 calls in 34 tools.
- `encoding="utf-8", errors="replace"` where the output is only diagnostic or comes from a Python child, and
  the verdict is the exit status: the verify, subject, accept, qualify, amend, apply, grp, ledger_primary,
  payload_geometry and scope mutants; `a3_guarded_exec`; `a3_run_guard_check`; `cr_differential`; the
  validator's fixture builds; `formal.py`'s driver build.
- strict `encoding="utf-8"` where the output is data that is parsed or compared: dumps, the engine's
  `--heads`, `--members` and `--engine-config`, the formal table and case generators, `lean --run`, git.
- Left on the locale codec: `nm`, `ps`, `pdfinfo`, `cc -v` and `lean --version` (external tools whose
  output is in the locale's encoding), and `formal.py`'s `Popen` into a log file (no decoding).
- The five mutant tools' file IO already named UTF-8. Other `open()` calls without an encoding remain in
  some of the 34 tools (not changed; not output decoding).

**Vacuity check** (`int4/windec/vacuity.py`, `vacuity.json`).
- *Code.* In all five tools the verdict is the child's exit status alone. The unmutated baseline must exit
  0, or the tool stops ("unmutated … fails"). A mutant is "rejected" when its test exits non-zero.
  Decoded text is used only in messages. A reader-thread decode failure therefore cannot make a mutant
  look caught: the exit status comes from the process, not from the stream. Its only effect was lost
  diagnostics, and a `TypeError` on a build failure's message.
- *Emulation.* A host whose locale cannot decode the output: `LC_ALL=C`, `python3 -I -X utf8=0` (locale
  codec US-ASCII). The tools were run before the fix (3c82e63) and after it (the fix's tree), in three
  modes: **full** (as `make check`); **baseline**, where the unmutated test program is made to fail
  (`main` returns 1 first) and the tool must refuse; **identity**, where one mutant is replaced by an
  identity edit (from = to), the test passes, and the tool must report it survived.

| Tool | full, before | full, after | baseline (both) | identity (both) |
| --- | --- | --- | --- | --- |
| verify_mutants | exit 1, `UnicodeDecodeError` | **110/110 rejected**, 0 tracebacks | refused: "the unmutated copy fails" | "survived: C1: exceptions dropped (identity)" |
| subject_mutants | exit 1, `UnicodeDecodeError` | **23/23**, 0 | refused | survived |
| accept_mutants | 52/52 (no non-ASCII output) | **52/52**, 0 | refused: "the unmutated validator fails its tests" | 1 of 1 survived |
| qualify_mutants | 34/34 (no non-ASCII output) | **34/34**, 0 | refused | 1 of 1 survived |
| amend_mutants | exit 1, `UnicodeDecodeError` | **41/41 + 4/4 overflow**, 0 | refused: "the unmutated parser fails its tests" | 1 of 1 survived |

On POSIX, `communicate` decodes in the main thread, so the failure is fatal in the emulation (exit 1)
rather than silent as on Windows. Either way, after the fix the baseline is recognised and every mutant is
judged on its real exit status, in a locale that cannot decode the output. Windows itself was not run here;
it runs only in CI.

## 4. Checks run here

macOS arm64, Apple clang 17 for `make check`, Homebrew LLVM clang for the sanitizers, Python 3.15. The host
was shared (load 4 at the start, 30 to 37 during the runs).

| Check | Result |
| --- | --- |
| `make -j8 check` (16aecf7) | **pass**, 21:15 wall. verify 110/110, subject 23/23, accept 52/52, qualify 34/34, amend 41/41 (+ 4/4 overflow), `apply_mutants` 102/102, `grp_mutants` 23/23, `ledger_primary_mutants` 10/10, consensus 4/4, `mt_p23_isol` self-test, `iorder_perm` self-test (11 instructions, 40,366 permutations), `test_formal_shards` (lifecycle 41, match 4, structure 2) |
| guard (in `make check`) | static check `--lint-self-test` 14/14 and `--lint` 152 tools (22 exemptions); `--controls` **32 consumers, 540/540** (int3: 29, 491; + `iorder_perm` 16, `mt_p23_isol inject` 16, `inject --alt` 17); `--mutants` **80/80 caught**; `a3_guarded_exec --self-test`; `a3_engine_config` self-test (17 variants), scratch control 6/6 |
| `make lint` | **pass** (`tools/lint.py`, guard `--lint`, clang-format check) |
| `make sanitize CC=/opt/homebrew/opt/llvm/bin/clang` (16aecf7) | **pass** (rc 0, 33:16 wall; no ASan or UBSan report; every suite as in `make check`; score `wrong_confident` 0 on synthetic, edge_cases and mk_sample) |

**Formal** (Lean 4.19.0, the pinned copy; `tools/formal.py --area X --no-mutants --timeout 18000`, one job
at a time through the shared lock, `int4/formal/formal.sh`). The jobs ran in a `git archive` of 3c82e63,
whose `src/`, `include/` and `formal/` equal 16aecf7's.

| Area | Result | Lean main file | Job (wall) | Peak RSS (`time -l`) |
| --- | --- | --- | --- | --- |
| lifecycle | **pass**: Defs 6.9 s, Data 1.5 s, axioms; `lean --run` 100,000 cases, **0 disagreements** | 5,852 s, peak 2,914 MB | 6,022 s (3,525 s CPU) | 3,056 MB |
| match | **pass**; 100,000 cases, **0 disagreements** | 278 s, peak 1,483 MB | 323 s | 1,555 MB |
| structure | **pass** (axioms pass) | 65 s, peak 2,201 MB | 73 s | 2,319 MB |

The times are wall-clock under contention (load about 35) and are not comparable with earlier receipts.

**Not run here:** the 81 + 12 + 13 lifecycle, match and structure mutants in Lean (CI only); Linux GCC and
clang, and Windows (CI only); `make thread-sanitize`, `make fuzz`; isol's fault matrices through the
guarded `inject` on real runs (only its self-test and the guard controls ran); the A/B fault matrix at point
scope.

## 5. Runs (`int4/runs/`, runner `int4_runs.py`)

**The runner** is a copy of prov's `prov_runs.py`. What changed:
- the stages are signed commits of `int4`: `prov` d2941dd, `perm` b22ae6d, `isol` 3c82e63, `int4` 16aecf7.
  Each stage's engine and tools come from `git archive` (`int4/engines/src-<commit>/`), never from a
  worktree;
- isol from the stage `isol` on: C runs `--instruction points`; A and B run `mt_p23_isol.py regroup` (point
  scope) after the payload line evidence and before the ordering step, as `isolf_runs.py` does;
- the primary evidence of C is the same stage's `-A-plain` and `-B-plain` events.

Inputs are p23int's (read only), ledger v3.2 (v3.1 for C-v31). **Every run is fresh and validated through
the guard.** On the first launch, the parallel plains raced building the same stage archive. They were
stopped by their recorded PIDs, the three stage archives were rebuilt serially, and every run was started
again from scratch.

| Run | Stage | Events (sha256) | Equal to | Consensus seconds |
| --- | --- | --- | --- | ---: |
| int4-A | int4 | 695493ef… | isolf-A | 2,736 |
| int4-B | int4 | 7932f6d7… | isolf-B | 2,668 |
| int4-C (v3.2 + `--primary`) | int4 | 17c319fd… | isolf-C | 2,533 |
| int4-C-v31 (v3.1 + `--primary`) | int4 | 7498bf19… | – (int3-C-v31 with isol's grouping) | 2,443 |
| int4-isol-A, -C | isol | 695493ef…, 17c319fd… | int4-A, -C | 2,632, 2,296 |
| int4-perm-A, -C | perm | 2d3d1dc1…, 6530b161… | int3-A, int3-C | 2,272, 1,310 |
| int4-prov-A, -C | prov | 2d3d1dc1…, 6530b161… | int3-A, int3-C | 2,331, 2,208 |

- Plain runs took 156 to 186 s. B was run at the stages prov, perm and isol only as a plain run (C's primary
  evidence).
- **Primary-evidence check** (driver of C), at every stage: v3.2 has 359 payload events, all consistent, 0
  contradicted, pairs 318 `agree` + 1 `agree_layout` per stream. v3.1: ledger:203 is contradicted
  (`ledger_contained` against A and B) and refused, as in int3.
- **Engines.** Binary sha256: int4 161bfee7…, isol 3c63e180…, perm 304ae7cb…, prov 3629df7f…. The `src/`
  trees are identical; the binaries differ by build directory.

**State identity** (144 state files each; the record excluded):

| Pair | Differing files |
| --- | --- |
| int4-A, -B (and plain) vs int3's | 40 `changes.jsonl` (2014-03-15 … 2026-12-31): the same multiset of lines, § 9 (2)'s two records in canonical order (prov) |
| int4-A, -B (and plain) vs prov's | **0** |
| int4-C, -C-v31 (and plain) vs int3's | 102: `jsonl`, `applied.json`, `changes.jsonl` at 34 dates from 2016-01-01 (isol: ledger:147, 178, 228–230, 242–244, 253, 330, 379 applied) |
| int4-C (and plain) vs isolf-C | 40 `DATE.jsonl` (simul's recovery from 2014-03-15, absent from isol's grp-based engine); `applied.json` and `changes.jsonl` identical |
| int4-A vs isolf-A | 120 (simul's § 9 (2) × 15 and prov's order; isolf predates both) |
| int4-prov-A, -C vs prov's runs | **0** |
| int4-perm-A, -C vs int4-prov-A, -C | **0** |
| int4-isol-A, -C vs int4-A, -C | **0** |

## 6. Collateral (`int4/controls/`, `controls-legacy/`; script `int4_controls.py`)

`int4_controls.py` is a copy of int3's, with int4 paths and references. It runs under
`tools/a3_guarded_exec.py`: `--part qualified` reads int4, int3, isol, prov and int2, all strict;
`--part legacy` reads p22int and p23int under `--legacy-run`, labelled.

| Against | Mode | Newly determined | Newly undetermined | Changed value | Appeared / disappeared |
| --- | --- | --- | ---: | ---: | --- |
| **int3** | A, B (consensus and plain) | 0 | **0** | **0** | 0 / 0 |
| **int3** | C, C-v31 | **145 unit-dates, 6 units** (§ 130, § 188, § 295 (6), § 297, § 297 (4), § 66 (6)) | **0** | **0** | 0 / 0 |
| **int3** | C plain | 153, 7 units (+ § 209 (2) a)) | 0 | 0 | 0 / 0 |
| isolf | A, B | § 9 (2) × 15 (simul) | 0 | 0 | 0 / 0 |
| isolf | C | 325 unit-dates, 10 units (simul's: § 9, § 9 (2), § 9 (3), § 10, § 10 (1), § 56, § 56 (2), § 59, § 234, § 234 (3)) | 0 | 0 | 0 / 0 |
| prov | A, B | 0 | 0 | 0 | 0 / 0 |
| prov | C | the 145 | 0 | 0 | 0 / 0 |
| int2 | C | 1,365 (iorder's 1,220 + isol's 145) | 0 | 0 | 0 / 210 (iorder's possible units, as int3) |
| p22int (legacy) | A, B / C | 5,242 / 6,752 | 0 | 0 | – |
| p23int (legacy) | C | 145 | 0 | 48 (§ 128, § 128 (1) × 24: l128, as int3) | 24 appeared (§ 128 (2)) / 0 |

- **Status changes at the cutoff:** C vs int3: 6 undetermined → determined (isol's six); C vs isolf: 4
  (§ 9 (3), § 56 (2), § 59, § 234 (3): simul). A and B: none. None the other way. C-v31 vs C: § 128 and
  § 128 (3) undetermined, as in int3.
- **Unsafe recovery** (destructive before the date while determined in force; the other mode determining
  another value): **0 rows in all 27 checks**. These are A, B and C against int3, isol, prov and int2;
  C-v31 against int3; each stage increment in A and C; and the legacy checks A, B and C against p22int and
  p23int, C-v31 against p22int, and A against p22int with C-v31 as the other mode.
- **A/C common census (W5):** 386 common units, 16,914 unit-dates, **0 value disagreements**; history only:
  167 unit-dates in 8 units. Exclusive sets at the cutoff: A only 11, C only 34, both 386, neither 63, dead
  in one mode only 7 (int3: 16, 33, 381, 64, 7).
- **§ 227 (1) b)** at 2026-12-31: repealed and determined, in A and B.

## 7. Controls (`int4/controls/rechecks/`, `rechecks-plain/`, `permute/`)

`int4_rechecks.sh` and `int4_permute.sh` are int3's scripts with int4 paths. Each run uses its own engine,
and the commencement check runs under `--legacy-run` because its reference p22int-noconsensus predates the
record.

| Control | A (= B) | C (v3.2) | C-v31 |
| --- | --- | --- | --- |
| conservation | **0 unaccounted**: applied 292, held 47, inert 2, supplement 1, superseded 1; 324 covered + 1 inert (= int3; plain 285, 54) | – | – |
| pre-commencement | 275 changes, 4 resurrections, **0 violations** (= int3) | 277, 4, **0** | 277, 4, **0** |
| held force | 10 held, 1,765 unit-dates, all undetermined, **0 violations** (= int3) | 2, 43, **0** | 3, 115, **0** |
| commencement boundary (41 boundary dates, against p22int-noconsensus) | **0 violations** (exit 1 by design: unit-dates changed; 1,659 lifecycle / 7,207 wording = int3) | **0**; 3,092 / 8,171 (int3 8,018: isol's 153) | **0**; 3,116 / 8,075 (int3 7,922) |
| silent-omission substitute | **437 present, 8 superseded, 0 absent** (consensus and plain) | – | – |
| permutation (`mt_p23_order permute`, seeds 1–8, plain runs) | **0 in every seed** | **0** | **0** |
| historical § 128 regression (p23int `controls.json` 79f6c520…, unchanged) | – | 24 unsafe unit-dates (§ 128, `other_mode_differs`, 2020-01-01 … 2026-12-31) preserved, **none reproduced**; p23int-C's states match its manifest, events 6a832b93…; § 128's text in C equals A's wherever both determine it (0 differences) | – |

## 8. Increments and decision-table row

**Row "Combined correctness fixes"** (2026-12-31, by this cumulative engine, 16aecf7; not by adding deltas):

| Mode | Fixed denominator | Registered | Plain |
| --- | --- | --- | --- |
| A (= B) | **405/510 = 79.4%** | 397/502 = 79.1% | 399/510 |
| C (v3.2 + `--primary`) | **439/513 = 85.6%** | 420/494 = 85.0% | 433/513 |
| C-v31 (comparison) | 437/513 = 85.2% | 418/494 = 84.6% | 431/513 |

**Cumulative increments** (each stage's own engine and tools, fresh runs):

| Stage | Commit | A | C | Change in C |
| --- | --- | --- | --- | --- |
| int3 (reference runs) | f2f707a | 405/510 | 433/513 | – |
| + prov | d2941dd | 405/510 | 433/513 | 0; C states byte-identical to int3's, A's differ only in record order; = prov's runs byte for byte |
| + perm | b22ae6d | 405/510 | 433/513 | 0; states byte-identical to the prov stage (the merge adds only a receipt) |
| + isol | 3c82e63 | 405/510 | **439/513** | +6 provisions / +145 unit-dates; A unchanged (§ 40 c)'s join costs nothing) |
| head (+ Windows fix) | 16aecf7 | 405/510 | 439/513 | 0; states byte-identical to the isol stage |

## 9. Four-population census (`int4/census4/`, script `p23/int3/int3_census4.py`, reused unchanged)

The script was run with this tree's validator (`--tools` of the 16aecf7 archive). The common denominator is
the union of the fixed denominators (`p23/dep/population-{A,C}.json`): A 510, C 513, intersection 503,
union **520**, as in int3. The same 7 provisions are in A's only and the same 10 in C's only. Every date is
covered (48). The rule is int3's: determined = det or dead; for "both", values are compared and history is
counted apart.

**At 2026-12-31:**

| Pair | Both | A only | C only | Neither | Value disagreements (both) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **int4** | **404** | **11** | **41** | **64** (63 undet/undet, 1 undet/absent) | **0** |
| int4-v31 | 402 | 13 | 41 | 64 | 0 |
| int3 (recomputed; = int3's receipt) | 399 | 16 | 40 | 65 | 0 |
| isolf | 401 | 14 | 40 | 65 | 0 |

**Unit-dates** (520 × 48 = 24,960):

| Pair | Both | A only | C only | Neither | Value disagreements |
| --- | ---: | ---: | ---: | ---: | ---: |
| **int4** | **19,469** | **119** | **997** | **4,375** (2,374 undet/undet, 38 undet/absent, 1,963 absent/absent) | **0** |
| int3 | 19,329 | 259 | 992 | 4,380 | 0 |

- **0 value disagreements at every date** in every pair. The per-date series ("both" from 390 to 416 in
  int4, 384 to 416 in int3) is in `census4.md` and `census4.json`. History-only differences in int4: 11
  provisions, 206 unit-dates.
- A only at the cutoff (11, all undetermined in C): § 118 (4), § 121 (1), § 127 (2), § 135 (7), § 143 (5),
  § 146 (1), § 146 (1) b), § 195 (5), § 295 (9), § 77 (2) a), § 98 (2). These are int3's 16 less isol's
  § 130, § 295 (6), § 297, § 297 (4) and § 66 (6), each now determined in C with A's value.

## 10. iorder-perm harness on the int4 runs (`int4/perm/`)

The harness is at engine 16aecf7 (`perm/engine/`), run on the plain runs at 2026-12-31: every instruction
with k ≤ 8, every permutation, variants array, file and combined, raw (byte for byte after relabelling),
class and normalised.

| Run | Instructions (k) | raw / cls / norm, every variant | Semantic check |
| --- | --- | --- | --- |
| A | 16 (all k = 2) | **0 / 0 / 0** (32 orders per variant) | unsound 0 |
| B | 16 (all k = 2) | **0 / 0 / 0** | unsound 0 |
| C | 44 with k ≤ 8 (k = 2: 30, 3: 6, 4: 4, 5: 1, 7: 2, 8: 1) | **0 / 0 / 0** (10,392 orders per variant for k ≤ 7) | unsound 0 |
| C § 175 (34) | k = 8, 40,320 permutations × 3 variants (separate run, `C-175-34.jsonl`) | **0 / 0 / 0** | its 6 items in all 720 orders: 0 unsound, 0 inexact; 244 CPU s |

- **What isol's grouping changed.**
  - A and B have one new instruction, TV/2020/135 § 40 c) ca)+cb) (2020-275/07.txt #70+71, k = 2), 16
    against prov's 15.
  - In C, eight of prov's instructions are gone: TV/2015/223 § 86, TV/2016/49 § 10, TV/2017/197 § 321,
    TV/2019/126 § 89, TV/2019/34 § 102, TV/2020/135 § 40, TV/2020/65 § 18 and TV/2023/70 § 72, each split
    into points, mostly of k = 1. Two are new: TV/2019/34 § 102 a) and TV/2020/135 § 40 c) ca)+cb).
- **§ 175 and § 150.** In C, TV/2013/252 § 175 (34) (k = 8) and TV/2022/74 § 150 (k = 10) consist of the
  same event sets in int3 and int4 (the ledger records one carrier for each).
  - § 175 (34) was run in full, as above.
  - § 150 is reported "above kmax", by design, and **was not rerun at k = 10**. perm ran its full 10! at
    simul's engine with 0 raw differences, and prov's change cannot reach it (no substitution).
  - The harness's exit 1 on C is that report, not a difference.
- C took 4,842 s wall (2,683 s CPU); A and B took 37 s and 42 s.

## 11. Assurance boundary

There are four levels:
- **abstract semantics:** Lean theorems over modelled inputs;
- **C correspondence:** differential, mutation and exhaustive tests linking the C to the model;
- **legal interpretation:** the documented statutory reading the semantics encodes;
- **source extraction:** empirical validation of the inputs against the gazette.

| Fix | Abstract semantics | C correspondence | Legal interpretation | Source extraction |
| --- | --- | --- | --- | --- |
| **prov** (canonical provenance order) | `simEv` names a substitution by `ckey` (content order, id last); `simEv_perm`, `items_perm` unchanged and proved here (`Lifecycle.lean` at 3c82e63, § 4). **Missing:** the model has no change records, so the record order is outside it | `iordTable` (8 rows changed by prov) and the 100,000-case differential, 0 disagreements here. Lifecycle mutant `simul-named-by-smallest-id` was pre-checked on prov's branch; it is **not run in Lean here** (CI). `test_prov`; `apply_mutants` 102/102. The harness rejects both "restore id order" mutants (on prov's branch) and finds 0 raw differences on every int4 instruction k ≤ 8 (§ 10). **Missing:** content-identical operations are distinguished only by id (fixture I7) | none needed: an output-order convention, no legal content | not applicable |
| **perm** (exhaustive ordering harness) | not applicable (a test tool) | Self-test (11 instructions, 40,366 permutations) in `make check` and under sanitizers. Run here on every int4 instruction k ≤ 8 (§ 10). **Missing:** § 150 at k = 10 not rerun; the harness's own mutants not rerun here | not applicable | not applicable |
| **isol** (one point criterion, correction 10; `formula_incomplete` hold) | **none**: the driver rule and the A/B regrouping are not modelled; grp's independence theorem is still open | `mt_ledger_records`, `mt_p23_isol` self-tests, `grp_mutants` 23/23, guard controls for the guarded `inject`. isol's C fault matrices (0 mismatches) were on isol's branch, not rerun here. The stage replay equals isolf's events byte for byte. **Missing:** a differential against a model; the A/B fault matrix at point scope; the guarded `inject` on real runs | the criterion (a point's own complete formula with the shared words distributed; disjoint footprints, no order, commencement or payload dependency) is isol's reading of the instrument's text structure; 13 provisions were read by hand in isol's receipt. **Not independently reviewed** | the 13 A/B provisions were read in the Magyar Közlöny issue texts (isol § 4); C works only on the ledger's recorded carrier lines (no point attribution: ledger v3.3 deferred) |
| **Windows decode fix** | not applicable | the vacuity check (§ 3) under an undecodable locale; `make check` and sanitize pass. **Missing:** Windows itself (CI only) | not applicable | not applicable |
| int3's fixes carried (simul, grp, guard; l128, cfg, iorder) | as int3 (proofs re-run here) | as int3; simul's 4 recoveries unchanged in int4 | simul rests on 2009-182 § 100 (2) a), § 101 (2): **a documented semantic assumption until independently reviewed for its full scope** | as int3 |

Across all four levels: **a determination is not a correctness claim.** No scoring was run and no truth
opened, so this integration does not measure `wrong_confident`.

## 12. Open gaps (listed, not decided)

1. **Nested targets** are not joined in the simultaneous-substitution model or engine (scoped, layout and
   context-checked replacements are outside the model).
2. **Ledger v3.3 point attribution** (isol addendum § 1.3) is deferred. C cannot split TV/2013/252
   § 175 (34), TV/2022/74 § 150 and § 151 into points, though A and B do.
3. **Mode C scoped and layout replacements** (sentence, opening, closing, title; layout-equivalent) are
   outside the model; they are tested only in C and by the harness.
4. **The A/B fault matrix was not rerun at point scope** (isol addendum § 6). Neither here nor on isol's
   branch.
5. **grp's independence theorem** (a title change against an operation inside its unit) is not proved in
   Lean.
6. Simultaneous substitution remains an assumption until an independent legal review.
7. Lifecycle, match and structure mutants in Lean run only in CI, as do Linux GCC and Windows.
8. The guarded `mt_p23_isol.py inject` was not rerun on real runs against isol's fault matrices (its
   self-test and the guard controls pass).
9. Host contention makes every time here incomparable with earlier receipts.

## 13. Data (`eval/a3/p23/int4/`)

- `runs/`: `int4_runs.py`, `batch.sh`, `batch.log`, 23 run directories with manifests.
- `engines/src-<commit>/`: the four stage archives and their builds.
- `controls/` (`controls.json`, `brief.json`, `census/`, `rechecks/`, `rechecks-plain/`, `permute/`,
  `rechecks-summary.json`), `controls-legacy/` (labelled), `census4/` (`census4.json`, `census4.md`).
- `perm/`: the harness (`batch.sh`, `{A,B,C}.json`, shards, `C-175-34.jsonl`, `engine/`).
- `formal/`: `formal.sh`, `formal.log`, the job logs, `tree/` (the archive the jobs ran in).
- `windec/`: `vacuity.py`, `vacuity.json`, `vacuity.log`, the `pre/` and `post/` trees.
- Scripts and logs: `int4_controls.py`, `int4_rechecks.sh`, `int4_permute.sh`, `rechecks_summary.py`,
  `status.sh`; `make-check.log`, `make-sanitize.log`, `controls.log`, `controls-legacy.log`,
  `rechecks.log`, `rechecks-plain.log`.
