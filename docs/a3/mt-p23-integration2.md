# A3 Phase 2.3 integration 2 (`l128` + `cfg` + `iorder`): receipt

Status: **experimental, development.** Dated 2026-12-22. Branch `feat/a3-p23-int` from 5796684 (619193d
plus the docs-only W5 receipt-correction merge). Data (not in Git):
`~/artalis.io/data/citation-kane/eval/a3/p23/int2/`.

What was and was not touched:
- No evaluation truth was opened, and nothing was scored. The held-out sample and `njt/` were not opened.
- No ledger reached a mode A or B input.
- No registered output, ledger, threshold or earlier run directory was changed. The earlier runs
  (`int/`, `l128/`, `cfg/`, `iorder/`) were only read.
- No earlier receipt was changed.

**A determination is not a correctness claim.**

## 1. In brief

- **Merged** (signed, `--no-ff`, in this order):
  - `l128` c4a6ae5 → 570a7e4: clean;
  - `cfg` c5ac47f → 9ed051c: clean;
  - `iorder` 308f3d2 → 32614f5: conflicts in the three `source-map.json` files only (§ 2).
- **Two further commits:**
  - 325721e: the CI comments give the merged mutant counts. The shard count is unchanged (§ 3).
  - fcfa511: a defect fix that `make sanitize` exposed in `l128`'s `tools/ledger_primary_mutants.py`
    (§ 4).
- **Formal** (local, at 325721e, whose C is identical to 32614f5's), all pass:

  | Area | Proof | 100,000-case differential |
  | --- | --- | --- |
  | lifecycle | `Lifecycle.lean` **4,017 s**, peak **2,884 MB**; job 4,167 s | 0 disagreements |
  | match | 138 s, peak 1,486 MB | 0 disagreements |
  | structure | 45 s, peak 2,263 MB | – |

  The pre-check of all 98 mutants of these areas passes (§ 3).
- **Main results at 2026-12-31** (fixed denominators 510 A / 513 C; registered population in
  brackets):

  | Run | Determined | Expected |
  | --- | --- | --- |
  | A (= B) | **405/510 = 79.4%** (397/502) | 405/510 |
  | C, ledger v3.2 + `--primary` | **416/513 = 81.1%** (397/494) | about 416/513 |
  | C, ledger v3.1 + `--primary` | **414/513 = 80.7%** (395/494) | – |

- **The § 128 defect is fixed:**
  - In C with v3.2, § 128 has (1), (2) and (3), and its text equals A's at every date.
  - With v3.1 + `--primary`, ledger:203 is refused (`payload_contradicted`, `ledger_contained`
    against A and B), and § 128 is held.
- **The § 9 (2) defect is fixed** in the sense of `iorder`:
  - In A and B, § 9 (2) is undetermined from 2014-03-15 to 2019-01-01 (15 unit-dates) with the
    blocker `instruction_order`. That is no longer an input-order artefact.
  - The permutation test gives **0 differences in all 8 seeds** in A, B, C and C-v31.
- **Collateral against p23int: none outside what the branches' own receipts report.**
  - 0 newly determined unit-dates.
  - 0 changed determined values outside the § 128 subtree.
  - Every newly undetermined unit-date is in `iorder`'s own census list, unit-date for unit-date:
    A and B 15, C 1,220.
- **Controls.** For conservation, pre-commencement, held force and the commencement boundary,
  every check has 0 unaccounted events or 0 violations. The silent-omission substitute gives
  437 present, 8 superseded, 0 absent.
- **Unsafe flags.** There are **0**, in every mode and against p22int and p23int. In the A/C
  common census, 367 units and 16,135 unit-dates have **0 value disagreements** (p23int: 24, all
  § 128).

## 2. Merges and conflicts

| Merge | Conflicts and resolution |
| --- | --- |
| `l128` | none |
| `cfg` | none (Makefile, `test/amend_apply.c` and the conservation and consensus tools merged automatically) |
| `iorder` | `formal/{lifecycle,match,structure}/source-map.json`, the `apply.c` hash only. Resolved by review and `tools/formal.py --review`, not by choosing a side's hash: apply.c d0fa3e3a…, split.c eedeab60… (`cfg`'s; `iorder` did not change split.c). The structure source map keeps `cfg`'s scope text |

**Semantic review of `src/apply/apply.c`, `apply.h` and `test/test_apply.c`**, which both `cfg` and
`iorder` change. They merged textually clean.
- **The hunks are disjoint:**
  - `cfg`:
    - the configuration record and refusal at the start of `cik_ap_prepare`, where
      `cik_status s = ensure(...)` became `s = ensure(...)`;
    - `cfg` in `cik_ap_state_init` and `cik_ap_state_clone`;
    - `cik_ap_config_check` and `cik_ap_config_of`.
  - `iorder`:
    - `step_group`, `iorder_step` and `iorder_merge` after `node_same`;
    - `same_ins` gathering in `cik_ap_run`;
    - `step_block`;
    - the refusal and blocker names;
    - two appended enum values.
- **One interaction.** `iorder` enumerates orders on cloned states, and the clone now carries
  `cfg`'s record. That record is read only by `cik_ap_prepare`, which `iorder` never calls, so the
  enumeration is unaffected.
- **Tables.** Each area's driver, rebuilt from the merged C, exports a table byte-identical to the
  committed `LifecycleData.lean`, `MatchData.lean` and `StructureData.lean`.
- **Formal files.** The merged `formal/lifecycle` equals `iorder`'s, and the merged
  `formal/structure` equals `cfg`'s (source maps aside).
- **Tests.** `test_config` and `test_iorder` both run in `make check`.

## 3. Mutants and CI

**Every declared C mutant applies.** All 161 C mutants in every `formal/<area>/checks.json` occur
exactly once in the merged C:

| Area | Mutants |
| --- | ---: |
| lifecycle | 73 |
| qualify | 18 |
| structure | 13 |
| match | 12 |
| ingest | 8 |
| payload | 8 |
| completeness | 7 |
| destructive | 7 |
| accept | 5 |
| commence | 3 |
| scope | 3 |
| civil, quote, table, text | 1 each |

This includes `cfg`'s anchor on `cik_ap_prepare`, where no formal mutant names the changed line, and
`iorder`'s 8 mutants in apply.c.

**Pre-check of the 98 lifecycle, match and structure mutants.** For each mutant, the driver was built
from the merged C and from the branch tip that registered the mutant (lifecycle: `iorder`;
structure: `cfg`; match: both).
- **Every mutated table differs from the committed table**, and it is **byte-identical to the
  mutated table on that branch tip**.
- The Lean model the table meets is that branch's.
- So each mutant fails exactly as on its branch.
- No mutant was elaborated by Lean here; CI runs all of them.

**`make check` mutant suites:**

| Suite | Rejected |
| --- | --- |
| `apply_mutants` | 100/100 |
| `amend_mutants` | 41/41 |
| `ledger_primary_mutants` | 10/10 |
| consensus | 4/4 |
| `verify` | 110/110 |
| `accept` | 52/52 |
| `qualify` | 34/34 |
| `subject` | 23/23 |

**CI** (`.github/workflows/ci.yml`):
- **Lifecycle.** The union has **73** mutants: the integration's 65 and `iorder`'s 8; `cfg` added
  none to lifecycle.
  - `iorder`'s **37 shards of at most two** stand, so no shard holds more than two lifecycle
    mutants.
  - Two of the slowest mutant seen (3,874 s) take 7,748 s, within the 9,000 s job. That matches the
    slowest 619193d shard, 7,750 s. Each Lean step stays under its 5,400 s limit.
  - The provisional limits are unchanged: lifecycle steps `--timeout 5400`.
- **Structure.** 13 mutants (10 plus `cfg`'s 3) in 2 shards.
- **Match.** 12 mutants in 4 shards.
- **Total.** 43 mutant shards. The comments now give these counts.
- `tools/test_formal_shards.py` passes: lifecycle 37, match 4, structure 2.

## 4. Checks run here

macOS arm64. Apple clang 17 for `make check`; Homebrew LLVM clang 22.1.8 for the sanitizers.

| Check | Result |
| --- | --- |
| `make -j8 check` (at 325721e) | **pass**, 12:37 |
| `make lint` (`tools/lint.py`, clang-format 22.1.8 check) | **pass** |
| `make sanitize CC=/opt/homebrew/opt/llvm/bin/clang` (ASan + UBSan) | at 325721e: **rc 2**, no sanitizer report. At fcfa511: **pass** (rc 0, 13:55; no sanitizer report; `ledger_primary_mutants` 10/10; score `wrong_confident` 0 on every gold set) |
| formal | § 1. Logs in `int2/formal/` |

**The `make sanitize` failure** was an integration-time defect of `l128`'s mutant runner.
- `make sanitize` runs `check` with `BUILD=build/san` on its command line.
- The runner's child `make … build/amend-apply` inherited that through `MAKEFLAGS` and found no rule.
  So the unmutated copy "did not build", and the target stopped. No sanitizer report was involved.
- GNU make passes command-line variables to a child make through `MAKEFLAGS` *and* the environment,
  and the Makefile's `BUILD ?= build` takes the environment's value.
- A first fix that only dropped `MAKEFLAGS` was not enough: the second `make sanitize` failed in the
  same way (`make-sanitize-8caee29.log`). That commit was amended before anything was pushed.
- fcfa511 runs the child make without `MAKEFLAGS`, `MFLAGS`, `MAKEOVERRIDES` and `MAKELEVEL`, and with
  `BUILD=build` on its command line. The sanitizer `CFLAGS` from the environment still apply.
- With `BUILD=build/san` in both `MAKEFLAGS` and the environment, it rejects 10/10, as it does
  without them.
- `l128`'s receipt ran only `make check`.

**Not run here:**
- all 73 + 12 + 13 lifecycle, match and structure mutants in Lean (CI);
- Linux GCC and clang, Windows;
- `make thread-sanitize`, `make fuzz`.

## 5. Runs (`int2/runs/`, runner `p23int2_runs.py`)

**The runner.**
- It is a copy of `cfg`'s `p23cfg_runs.py`, with the configuration rule, the build check and the
  witness record. To it are added `l128`'s mechanism `primary` (C) and a ledger per configuration.
- **All runs are fresh.** The `cfg` guards refuse the p23int runs (line evidence, no record).
- **Engine.** This tree at 325721e, every Phase 2.3 mechanism on, consensus as in p23int.
- **Inputs.** p23int's (`p23/int/inputs`, read only).
- **Primary evidence of C.** This tree's own `p23int2-A-plain` and `p23int2-B-plain` events.

| Run | Events (sha256) | Equal to | Seconds (plain / consensus) |
| --- | --- | --- | --- |
| p23int2-A | 2d3d1dc1… | p23int-A | 123 / 2,245 |
| p23int2-B | 1a41a5d0… | p23int-B | 121 / 2,246 |
| p23int2-C (v3.2 + `--primary`) | 00869ad3… | l128-C-v32 | 151 / 1,959 |
| p23int2-C-v31 (v3.1 + `--primary`) | c5117038… | l128-C | 148 / 1,959 |

- **Configuration record.** Every run's `states/engine-config.json` and manifest `configuration`
  record `{date_context: true, line_evidence: true, status: ok}`, with `events_with_lines` 270 in A
  and B and 308 in C.
- **Primary-evidence check:**

  | Ledger | Payload events | Consistent | Contradicted | Pairs per stream (A and B alike) |
  | --- | ---: | ---: | --- | --- |
  | v3.2 | 359 | 359 | 0 | 318 `agree`, 1 `agree_layout` |
  | v3.1 | 359 | 358 | **ledger:203** | `ledger_contained`, 228 against 577 bytes |

  Ledger v3.1 is unchanged (27ebc227…); v3.2 is 96964227….

**State identity with the branches' runs** (all 144 state files):
- p23int2-A, -B and their plain runs are **byte-identical** to `p23iorder-A`, `-B` and their plain
  runs.
- p23int2-C differs from `p23iorder-C` in **48 files**, the 24 dates from 2020-01-01: the § 128
  family.
- p23int2-C differs from `l128-C-v32` in **105 files**: `iorder`'s delta.

## 6. Collateral and census (`int2/controls/controls.json`, `brief.json`, `census/`)

**Against p23int (619193d), all 48 dates:**

| Mode | Newly undetermined | Newly determined | Changed determined value | Appeared |
| --- | --- | ---: | --- | --- |
| A, B | § 9 (2), **15** unit-dates = `iorder`'s list exactly | **0** | **0** | – |
| C (v3.2) | 38 units, **1,220** unit-dates = `iorder`'s list exactly (0 not in it, 0 of it missing) | **0** | **0** outside § 128; inside, § 128 and § 128 (1) at 24 dates: (2) added and (1)'s trailing white space, as in `l128` | § 128 (2) × 24; `iorder`'s 14 possible units (§ 10 (5), § 11 points) at some dates, none at the cutoff |
| C-v31 | the same 38 units, and § 128, § 128 (1), § 128 (3) | 0 | 0 | as C, without § 128 (2) |

**Against the branches:**

| Run against | Differences |
| --- | --- |
| C vs `p23iorder-C` | only § 128, § 128 (1) (value changed) and § 128 (2) (appeared) |
| C vs `l128-C-v32` | only `iorder`'s 38 units, undetermined, and its 14 appearances |
| C-v31 vs `p23iorder-C` | only § 128, § 128 (1), § 128 (3) undetermined |
| C-v31 vs `l128-C` | only `iorder`'s delta |

**Against p22int:**

| Mode | Newly determined units (at the cutoff) | Undetermined | Changed values |
| --- | --- | ---: | ---: |
| A (= B) | 152 (134) | 0 | 0 |
| C | 173 (164) | 0 | 0 |
| C-v31 | 170 (161) | 0 | 0 |

**Provisions whose status changes at 2026-12-31** (changed population):
- **A, B:** none against p23int (§ 9 (2) is determined at the cutoff).
- **C against p23int:** 17, det → undet:
  - subtitle 5 title, subtitle 5/A;
  - § 9 (1)–(3);
  - § 10 (1)–(4);
  - § 11 (1), (2), § 11/A;
  - § 22 (2) b);
  - § 56 (2), § 59;
  - § 234 (3), § 300.

  These are `iorder`'s 17. Against `p23iorder-C`: none.
- **C-v31 against C:** § 128 and § 128 (3) (det → undet).

## 7. Controls (`int2/controls/rechecks/`; `int2_rechecks.sh`)

| Control | A | B | C (v3.2) | C-v31 |
| --- | --- | --- | --- | --- |
| conservation (`a3_conservation.py check`) | **0 unaccounted**: applied 290, held 49, inert 2, supplement 1, superseded 1; instructions 324 covered + 1 inert | the same | – | – |
| pre-commencement | 275 changes, 4 resurrections, **0 violations** | the same | 277, 4, **0** | 277, 4, **0** |
| held force | 10 held events, 1,765 unit-dates, all undetermined, **0 violations** | the same | 2, 43, **0** | 3 (+ ledger:203), 115, **0** |
| commencement boundary (d−1, d, d+1 of every event date, own engine, against p22int-noconsensus; 41 boundary dates) | **0 violations**. Exit 1 by design on 1,659 lifecycle and 7,207 wording changed unit-dates (= p23int) | the same | **0**. 2,542 and 6,633 (`iorder`: 2,518 and 6,609; +24 each from § 128 (2)) | **0**. 2,566 and 6,537 |
| silent-omission substitute (p22int's 445 items; score file not opened) | **437 present, 8 superseded, 0 absent** | the same | no items | no items |
| permutation test (`mt_p23_order.py permute`, seeds 1–8, plain runs) | **0 in every seed** | **0** | **0** | **0** |
| unsafe recovery against p22int and p23int (destructive before the date while determined in force; the other mode determining another value) | **0** | **0** | **0** | **0** (with A as the other mode, and A against C-v31) |
| § 227 (1) b) at 2026-12-31 | repealed, determined | repealed, determined | | |

**Notes on the controls:**
- **Conservation.** p23int had applied 292 and held 47. The difference is § 9 (2)'s two operations,
  now held by `instruction_order`.
- **Boundary reference.** It is p22int-noconsensus again, as in the first integration. The `cfg`
  guard of `mt_p22_commencement_check.py` refuses p23int-M-plain, which `l128` used.
- **A/C common census** (W5's rule):

  | Pair | Common units | Unit-dates | Value disagreements | History-only rows (units) |
  | --- | ---: | ---: | ---: | --- |
  | A vs C | 367 | 16,135 | **0** | 156 (8) |
  | A vs C-v31 | 365 | 16,063 | **0** | 156 (8) |
  | p23int | 381 | 16,715 | 24 (§ 128) | 181 (9) |

- **Exclusive sets** (A vs C at the cutoff):
  - A only 30, C only 30, both 367, neither 67, dead in one mode only 7 (§ 135 (2) m), n),
    § 197 (1)–(5)).
  - The A-only set grows from p23int's 16 by `iorder`'s 14 C provisions (§ 175). With C-v31, A only
    is 32 (+ § 128, § 128 (3)).

**The original evidence is preserved.**
- p23int's 24 unsafe unit-dates stay recorded in `p23/int/controls/controls.json` (sha256 79f6c520…,
  unchanged), under `unsafe` → `main-C`. They are 24 rows of § 128 with `other_mode_differs`, from
  2020-01-01 to 2026-12-31.
- Every p23int-C state file still matches its run manifest, and p23int-C's events are still
  6a832b93….
- They are the historical evidence of defect 1. The fresh runs no longer reproduce it.

## 8. Results

| 2026-12-31 | Registered | Fixed denominator |
| --- | --- | --- |
| p22int A (= B) / C | 308/510 / 311/513 | 60.4% / 60.6% |
| p23int A (= B) | 397/502 | 405/510 = 79.4% |
| p23int C | 414/494 | 433/513 = 84.4% (incl. § 128 without (2)) |
| **p23int2 A (= B)** | **397/502 = 79.1%** | **405/510 = 79.4%** |
| **p23int2 C (v3.2 + `--primary`)** | **397/494 = 80.4%** | **416/513 = 81.1%** |
| p23int2 C-v31 (+ `--primary`) | 395/494 = 80.0% | 414/513 = 80.7% |
| Before consensus (plain) | A 391/502, C 391/494, C-v31 389/494 | A 399/510, C 410/513, C-v31 408/513 |

**Against the expectations:**
- **A: 405/510, as expected.**
  - `iorder` changes A only at § 9 (2) before 2019.
  - `cfg` changes no state; `l128` does not touch A.
- **C: 416/513, as expected.** It is the same count as `p23iorder-C`, not `l128`'s 433 less 17
  plus anything:
  - `l128`'s v3.2 does not add a provision to the fixed denominator. § 128 and § 128 (3) were
    already determined in p23int and in `p23iorder-C`, with the incomplete text. § 128 (2) is not in
    the registered population.
  - So v3.2 corrects a value and changes no count, and `iorder`'s 17 are the whole difference from
    433.
- **C-v31 + `--primary`: 414/513.** Holding ledger:203 removes § 128 and § 128 (3), as in `l128`
  (433 → 431 there).

## 9. Open decisions (listed, not decided)

1. **C's carrier grouping for TV/2013/252 § 175** (`iorder` § 8 item 1).
   - `gran` makes § 175 (3)+(34)+(4) one atomic instruction of ten operations.
   - In the refusing order of the two § 9 (2) replacements, the whole instruction is refused. That
     costs C the 17 provisions above (38 units, 1,220 unit-dates).
   - Should C's instruction for this carrier be point (34) a)? That would confine the § 9 (2)
     uncertainty to § 9 (2), as in A. Not changed here.
2. **Simultaneous-substitution semantics for replacements** (`iorder` § 8 item 2).
   - R/2009/IRM/61 § 100 (2) a) defines a text replacement against the text *in force*.
   - Read so, with the longer match winning, § 9 (2) would be determined.
   - The engine has no such semantics; adding one is a design decision. Not changed here.
3. **Unguarded readers** (`cfg` § 7). These read states without the configuration-witness check:
   - `mt_p23_ws_census.py`, `mt_p23_cgran.py`, `mt_p23_dep.py`;
   - `mt_p22_own_*` and the `a3_*` helpers;
   - the p21 evaluation tools;
   - the data-side `p23int_controls.py`. This integration's own `int2_controls.py` imports it, and it
     uses `p22_census.py`.

   **Decision needed:** whether to guard them. Here they read only runs that are valid by
   construction (the fresh int2 runs, and p22int, p23int and the branch runs as references).

## 10. Limits

- **Mutants.** No mutant was elaborated by Lean locally. The pre-check shows each mutated table
  equals the one on its registering branch, but the authoritative rejection is CI's.
- **Not re-run:**
  - leave-one-out, increments and `nogeometry`: only the engine's order handling and C's ledger
    changed;
  - W5's static attribution of what remains;
  - `iorder`'s exhaustive input-order check: the 8-seed permutation test was run.
- **`ledger_primary_mutants`** was fixed after the runs. It is a `make check` tool that no run uses,
  so the runs at 325721e are of the same engine and drivers as fcfa511.
- **Host contention.** Two consensus streams, the formal jobs, the permutation tests and
  `make sanitize` ran at once, so the timings are not comparable with p23int's.

## 11. Data (`eval/a3/p23/int2/`)

- `runs/`: `p23int2_runs.py`, `batch.sh`, `batch.log`, and 8 run directories with
  `run-manifest.json`.
- `formal/`: `formal.sh`, `formal.log` and the three job logs.
- `controls/`: `controls.json`, `brief.json`, `census/`, `rechecks/` (`int2_rechecks.sh`), `permute/`
  (`int2_permute.sh`).
- Scripts: `int2_controls.py`, `int2_rechecks.sh`, `int2_permute.sh`.
- Logs: `make-check.log`, `make-sanitize.log` (rc 2, at 325721e), `make-sanitize-8caee29.log`
  (rc 2, the first fix), `make-sanitize3.log` (at fcfa511), `rechecks-AB.log`, `rechecks-C.log`, `permute.log`, `controls.log`.
