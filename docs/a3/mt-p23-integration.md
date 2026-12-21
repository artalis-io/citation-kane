# A3 Phase 2.3 integration (`int`): receipt

Status: **experimental, development.** Dated 2026-12-21. Branch `feat/a3-p23-int` from `feat/a3-p23`
at 4f4f45f. Data (not in Git): `~/artalis.io/data/citation-kane/eval/a3/p23/int/`. No evaluation
truth was opened, and nothing was scored. No ledger reached a mode A or B input. No registered
output, ledger, threshold or earlier run directory was changed. Hand inspection is in
`inspected.jsonl` (2 lines: § 128 and § 9 (2), event fields only). **A determination is not a
correctness claim.**

## 1. In brief

- **Merged** (signed, `--no-ff`): `mth` 9356485, `inv` 7ddd81c, `ws` 2e8163f, `cgran` 01b6b4a
  (its three `ws` cherry-picks equal the merged `ws` byte for byte, so `ws` appears once), `struct`
  a1ceb05, `order` e11c2bd. `own` is not merged: the run script has a hook for it (§ 4).
- **Formal.** `lifecycle` passes at 124bdcd (proofs, axioms, the 100,000-case differential).
  `match` and `structure` pass; one local mutant shard per area rejects every mutant. One
  integration defect was found and fixed: `struct`'s replacement witness lacked `order`'s new
  `Event.aft` field. The tables of all three areas are regenerated from the merged C and agree.
- **CI time limits** (§ 3). On CI, `Lifecycle.lean` now runs past formal.py's 1,800 s step
  limit, and it was killed once. Lifecycle steps now get `--timeout 5400` and the lifecycle
  mutants run in 33 shards. `check_quote_normalise` gets 3,600 s. `structure` moves to its own
  jobs. `max-parallel` and concurrency are unchanged, and no check is weakened.
- **Main results at 2026-12-31** (changed provisions; registered population, then the fixed
  denominator):

  | Mode | Phase 2.2 final | p23int (main) | Change |
  | --- | --- | --- | --- |
  | A (= B) | 308/510 = 60.4% | **397/502 = 79.1%**; fixed **405/510 = 79.4%** | +89 determined, +8 determined dead |
  | C | 311/513 = 60.6% | **414/494 = 83.8%**; fixed **433/513 = 84.4%** | +103 determined, +19 determined dead |

  - Without the per-issue glyph geometry (`nogeometry`), A and B are at 361/508 = 71.1%, fixed
    363/510 = 71.2%. The geometry carries exactly W5's 42 P3 provisions.
- **Controls on the main runs.**
  - 0 collateral and 0 changed determined values against p22int-A, -B and -C.
  - Conservation: 0 unaccounted. Pre-commencement, held force and commencement boundary:
    0 violations each.
  - Silent-omission substitute: 437 present and 8 superseded, equal to p22int.
  - The § 227 (1) b) counterexample still fails without structural repeals and the guard.
  - The only determined-structure change is the phantom-unit correction (§ 298 (1) 1.,
    § 102 (1) 1.).
- **Two defect findings, reported and not resolved** (§ 8):
  1. **A/C value disagreement on § 128**, from 2020-01-01: 24 unit-dates, the only one in the
     common census.
     - Mode C's ledger:203 payload of TV/2018/117 § 95 holds § 128 (1) only, while mode A's holds
       (1) and (2).
     - The defect was latent in p22int-C, because § 128 was undetermined there. The `order` rule R1
       now determines § 128, so C determines it without (2).
  2. **The permutation test fails in A and B** on § 9 (2), 2014-03-15 to 2019-01-01: 15
     unit-dates in 5 of 8 seeds. C passes.
     - Cause: two REPLACE_TEXT operations of one carrier (TV/2013/252 § 175 (34) a)) share one
       position. Their order falls back to the input order, so applying the shorter old words
       first makes the instruction ambiguous and it is refused.
     - `inv` exposed this by resolving the subtitle 5 hold. The defect is present with or without
       `order`. It is not at the cutoff.
- **Against the user's projection** (A, fixed denominator):

  | Increment | Measured | Projected |
  | --- | --- | --- |
  | 2.3a | **68.6%** | 68.6% |
  | 2.3b | **77.8%** | 79.2% |
  | 2.3c | **77.8%** | 87.8% |
  | Total so far | **79.4%** | up to 94.7% (2.3d) |

  - At 2.3b, without the date context, line evidence holds § 298 (1)–(3) and § 102 (1), which
    were determined in Phase 2.2. That is collateral confined to the increment.
  - The label sequence alone adds nothing in A: its § 135 targets need P4.
- **What remains undetermined** (A, 105 provisions, by W5's own static attribution):
  - ownership (P4): 64;
  - other Acts' identity, commencement and inventory roots (subtitle 87, § 44/A and subtitle
    24/A, § 50, H/2014/AB/17): 36;
  - payload: 2; application: 2; source: 1.

## 2. Merges and conflicts

| Merge | Conflicts and resolution |
| --- | --- |
| `mth` | none |
| `inv` | Makefile (both self-tests kept) |
| `ws` | none |
| `cgran` | Makefile; apply.h, test_apply.c, formal/match/source-map.json, formal/lifecycle/source-map.json. HEAD held exactly `ws`'s version of each file; `cgran` = `ws` + `cgran`, so `cgran`'s version was taken. Afterwards every file equals `cgran`'s except the `mth`/`inv` files |
| `struct` | Makefile; formal/README.md (`struct`'s lifecycle row with a granularity paragraph added for `cgran`, plus the `match` and `structure` rows); formal/lifecycle/checks.json (theorems united); lifecycle source map (re-reviewed). apply.c, apply.h, amend_apply.c and test_apply.c merged automatically with disjoint hunks |
| `order` | formal/lifecycle/checks.json (theorems, axiom-free tables and mutants united: 182 theorems, 65 mutants; a duplicate-key object from the union was split and checked); formal/README.md (three-way merge of the lifecycle row); test/amend_apply.c (the event format documents both `payload_lines` and `after`); lifecycle source map. `LifecycleData.lean` regenerated from the merged driver: `struct`'s `memTable2` rows now carry `order`'s `aft` field |

**Joint source-map review** (`tools/formal.py --review`: lifecycle, match, structure; after the
`struct` merge and again after `order`):
- `ws`/`cgran` occurrence matching and `cik_ap_ctx_match` meet `struct`'s line evidence, gap,
  `end` operations of a membership replacement and the date context in apply.c and split.c in
  disjoint hunks.
- `order` changes `step_block` and `touches_under`. A membership replacement is a REENACT of a
  container, so `order` treats it as covering the container's members.
- Each area's driver exports a table identical to the committed data, and every mutant edit
  occurs exactly once in the merged C.
- `apply_mutants.py` and every other `make check` suite reject all their mutants.

## 3. Formal and CI

**Local** (`tools/formal.py`, one job at a time under the shared lock, memory-capped). Logs are in
`formal/`.

| Area | Result |
| --- | --- |
| lifecycle (`--no-mutants`) | At ea481fa: **FAIL**. `Lifecycle.lean:5636`: `WR.rpl` builds an `Event` with 11 fields, and `order` added `aft`. Fixed in 124bdcd. At 124bdcd: Lifecycle.lean **pass** (3,519 s, peak 2.5 GB), axioms pass, `lean --run` 100,000 cases with 0 disagreements |
| lifecycle mutant shard 9/16 (at 124bdcd) | 4/4 rejected: ownership-established-without-evidence, refusal-keeps-existence-for-any-code, amendment-class-admits-repeal, **replacement-refused-as-before** (memTable2). 49 to 81 min each under contention. Shard 10/16 was stopped: CI runs all 65 mutants |
| match (`--no-mutants`; shard 1/4) | pass; 3/3 rejected |
| structure (`--no-mutants`; shard 1/2) | pass; 5/5 rejected |

**CI changes** (task 2):
- **`tools/formal.py`**: a CBMC check may carry its own longer limit (`timeout`, never shorter
  than `--timeout`).
- **`check_quote_normalise`**: 3,600 s. It took 1,395 s on an 1,800 s cap and was killed in run
  50686562444 (`ws`).
- **`structure`** leaves the A2c catch-all job, which ran up to 112 minutes, for a proofs job and
  two mutant shards.
- **Lifecycle**:
  - `Lifecycle.lean` ran past 1,800 s on a hosted runner and was killed in run 50765641275.
  - Every lifecycle job now passes `--timeout 5400`.
  - The 65 mutants (54 + 3 `struct` + 8 `order`) run two per shard in 33 shards, inside the
    150-minute job limit.
  - `tools/test_formal_shards.py` passes (lifecycle 33, match 4, structure 2).

## 4. Runs

Runner: `runs/p23int_runs.py`. It is p22int's inputs and flags plus a **set of mechanisms**:

| Kind | Mechanisms |
| --- | --- |
| Tool or driver steps | `geom`, `act`, `evd`, `struct` (supplement + guard), `lines`, `order` (R1/R2 edges, last before the engine), `gran`, `carrier` (C) |
| Engine mechanisms, switched off in a scratch copy of the committed tree by a one-line edit | `ws` (`cik_ap_occ_layout` returns false), `gap` (as mutant gap-not-taken), `memb` (as replacement-refused-as-before), `date` (never a date context) |

- `own` is a documented hook: add its step or flag to `do_plain` and to `AB_TOOL`/`C_TOOL`.
- `order`'s admissible-order consensus is the corrected semantics and is always on.
- Engine digests and edits are in each `run-manifest.json`. Geometry, act inventory and evidence
  were regenerated with this tree (`inputs/`): the act inventory and the evidence are identical to
  `inv`'s, and the geometry is identical to `mth`'s except for tool digests.

**Controls on the engine:**
- `p23int-ctl0-M` (every Phase 2.3 mechanism off) is byte-identical to `order`'s
  `order-noedge-noconsensus-M` in all 48 states. It differs from p22int-noconsensus only by the
  ordering engine (A, B: § 128 (1), (2); C: § 128 (1)).
- The events of ctl0-A equal p22int-noconsensus-A (e2d35136…).

**Configurations** (A, B, C unless stated; consensus runs have a `-plain` twin):
- `p23int-M`: main.
- `p23int-loo-X-M`: leave-one-out, plain, compared with `p23int-M-plain`. A: 9 mechanisms;
  C: 10; B: `order`.
- `p23int-nogeometry-{A,B}`: with consensus.
- `p23int-inc-{a,b,c}-A` and `p23int-inc-{b,c}-C`: increments in the user's order, with
  consensus.
  - 2.3a: geometry.
  - 2.3b: + line re-read + act inventory + evidence.
  - 2.3c: + label gap.
  - Layout ownership comes with `own`.
- `p23int-engine-M`: the engine alone on p22 inputs.
- `p23int-nostruct-{A,B}`: **not admissible**.

Events of the main runs: A 2d3d1dc1…, B 1a41a5d0…, C 6a832b93…. Engine: built at ea481fa. The later
commits 124bdcd and 42fbddc change only a Lean file and ci.yml, so the engine is unchanged.

## 5. Census against Phase 2.2 final (all 48 dates; `controls/census/`)

| Run vs p22int | Newly determined units (at 2026-12-31) | Collateral | Changed determined value | Disappeared (determined existence) |
| --- | ---: | ---: | ---: | --- |
| p23int-A | 152 (134) | **0** | **0** | 46 units, of which only the phantoms § 298 (1) 1. (46 dates) and § 102 (1) 1. (29 dates) had determined existence |
| p23int-B | 152 (134), the same units | 0 | 0 | the same |
| p23int-C | 211 (202) | 0 | 0 | 26 units, the same two phantoms |
| p23int-M-plain vs p22int-noconsensus-M | as above (C: 210) | 0 | 0 | |

- The other disappeared units were possible units, with existence undetermined in p22int:
  - A and B: the `mth` and `inv` sets, namely § 294 (1) j)–n), § 295 (1) h), i), (6)–(9), § 99 (3a)–(3c), § 99 (7) a), b), and § 10 (5) with the § 11
    points.
  - C: § 7 (3) a), b), § 135 (1) g), h), § 209 (2) f) and § 83 (1) a) aa)–ad).
- Appeared: § 135 (2) r), s) and § 28 (7)–(9).
  - In A, r) and s) are possible and absent at the cutoff; § 28 (7)–(9) are determined in force.
  - In C, § 28 (7)–(9) and § 135 (2) r) are determined; s) is held by ownership.

**Newly determined at 2026-12-31, A and B (134):**
- subtitles 5, 5/A and 76;
- § 10, (1)–(5);
- § 104, (1), (2), (2) a)–c), e), (3)–(5);
- § 126, (2);
- § 128, (1)–(3);
- § 139, (2), (3);
- § 163, (2), (3);
- § 179, (1)–(5);
- § 204, (1)–(3);
- § 205, (2a), (2a) a);
- § 208, (2);
- § 215, (1), (1) a);
- § 219, (3), (3) a), b);
- § 22 (6), (6) a), b), (7);
- § 228, (3)–(6);
- § 260, (3);
- § 264, (2), (2) o), p);
- § 28, (1)–(6);
- § 294 (1) a)–f), g) ga)–gf), h) ha)–hc);
- § 295 (1) a)–h), (2)–(9), (7) a)–c);
- § 298 (7), (8);
- § 55, (1), (1) j)–n);
- § 56, (2);
- § 9 (1), (2);
- § 99 (1), (2), (2) a), (4), (4) a), b), (5), (5) a), (6), (7), (7) a), (8).

**Newly determined at 2026-12-31, C (202):**
- subtitles 5, 5/A, 76 and 87;
- § 10, (1)–(5);
- § 104 as in A;
- § 11, (1), (1) a), (2), (2) a)–d), (3), (4), (4) a), b), (5);
- § 11/A, (1)–(5);
- § 127 (1);
- § 128, (1), (3);
- § 135 (1), (1) a)–g), (2) a)–k), m)–p), (3);
- § 140 (1), (1) b) ba);
- § 160;
- § 163, (2), (3);
- § 172, (1), (1) a)–c), (2), a)–d);
- § 177;
- § 179, (1)–(5);
- § 196, (1)–(5), (3) a)–c);
- § 197, (1)–(5) (repealed);
- § 209, (1)–(6), (2) a)–e);
- § 21, (4);
- § 212, (1), (4);
- § 213, b);
- § 22 (2) a), b), (6), (6) a), b), (7);
- § 221, (1), (4);
- § 226, (1), (3);
- § 228, (3)–(6);
- § 229, (8);
- § 234, (3);
- § 238, (3);
- § 24, (1);
- § 27, (1);
- § 28, (1)–(6);
- § 286, (2), (2) a);
- § 294 (1) b);
- § 295 (4);
- § 30;
- § 300;
- § 31;
- § 43, (3), (4);
- § 55, (1), (1) b), c);
- § 56, (2);
- § 59;
- § 6, (1), (2);
- § 7, (1)–(3), (3) a);
- § 83 (1) a), a) aa)–ac), b), d), (2)–(4), (4) a), and § 83 a)–d);
- § 9, (1)–(3).

The full unit-date lists are in `controls/census/census-main-*.json`.

## 6. Controls (`controls/rechecks/`, `controls/controls.json`)

| Control | A | B | C |
| --- | --- | --- | --- |
| conservation (`a3_conservation.py check`) | **0 unaccounted**. Applied 292 (p22int 230), held 47 (109), inert 2, supplement 1, superseded 1; instructions 324 covered + 1 inert | the same | – |
| pre-commencement | 275 changes, 4 resurrections, **0 violations** | the same | 277, 4, 0 |
| held force | 10 held events, 1,765 unit-dates, all undetermined, **0 violations** | the same | 2, 43, 43, 0 |
| commencement boundary (snapshots d−1, d, d+1 of every event date, own engine, against p22int-noconsensus) | 41 boundary dates, **0 violations**. Exit 1 by design on the 1,659 lifecycle and 7,207 wording unit-dates that changed: the recoveries | the same | 41, 0. Exit 1 on 3,068 / 7,994 changed unit-dates |
| silent-omission substitute (p22int's items from `p22/runs-final/regress/silent-recheck.json`; score file not opened; the coordinator runs the registered one) | **437 effect present, 8 superseded, 0 absent** (= p22int-A) | the same | no items |
| unsafe recovery (destructive operation before the date while determined in force; or the other mode determining another value) | 0 destructive flags. **24 other-mode flags: § 128 at 24 dates (defect 1, § 8)** | the same | the same 24 (§ 128, as seen from C) |
| § 227 (1) b) at 2026-12-31 | repealed, determined; also in every increment and in `nogeometry`. `nostruct-A` and `-B`: **in force, determined**, so the counterexample reappears without structural repeals and the guard | | |
| structural regression population | `test/fixtures/a3-structural-regression.json` passes in `make check` and is no run input | | |
| permutation test (`mt_p23_order.py permute`, 8 seeds, plain runs) | main and noorder: **15 differences in seeds 2, 3, 4, 6, 8** (§ 9 (2), defect 2) | the same | main and noorder: **0** |

The same rechecks were run on every variant reported (`rechecks-variants1.log`,
`rechecks-final.log`):
- every pre-commencement, held-force and boundary check has 0 violations;
- conservation has 0 unaccounted, except `nostruct` (2 unaccounted, TV/2016/49 § 10 b), as in
  Phase 2.2);
- the silent substitute gives 437/8/0, except `nostruct` (8 effect absent) and `loo-date-A` (2 effect
  absent, the interaction in § 7).

## 7. Measurement

### 7.1 Shares (2026-12-31; registered; fixed denominators 510 A / 513 C)

| Configuration | A (= B) registered | A fixed | C registered | C fixed |
| --- | --- | --- | --- | --- |
| p22int | 308/510 = 60.4% | 60.4% | 311/513 = 60.6% | 60.6% |
| 2.3a (`inc-a`) | 344/504 = 68.3% | **350/510 = 68.6%** (projection 68.6%) | = p22int (geometry is A/B only) | |
| 2.3b (`inc-b`) | 389/502 = 77.5% | **397/510 = 77.8%** (projection 79.2%) | 312/512 = 60.9% | 313/513 = 61.0% |
| 2.3c (`inc-c`) | 389/502 = 77.5% | **397/510 = 77.8%** (projection 87.8%) | 330/509 = 64.8% | 334/513 = 65.1% |
| **total (p23int)** | **397/502 = 79.1%** | **405/510 = 79.4%** (2.3d projection up to 94.7%) | **414/494 = 83.8%** | **433/513 = 84.4%** |
| total without geometry (`nogeometry`) | 361/508 = 71.1% | 363/510 = 71.2% | – | – |
| total before consensus | 391/502 = 77.9% | 399/510 = 78.2% | 408/494 = 82.6% | 427/513 = 83.2% |

The increments are not clean subsets of the total. Two engine mechanisms only arrive with the total:
- **the date context (2.3b and 2.3c are without it).** Line evidence without it refuses the three
  payloads that hold "július 1." or "május 1." (TV/2012/86 § 85 (47), TV/2017/13 § 4,
  TV/2026/72 § 3). So the increments lose § 298 (1)–(3) and § 102 (1), which were determined in
  Phase 2.2. That is collateral in these increment configurations only. C also loses § 298 (7),
  (8).
- **the `order` edges**, which give § 128 and § 128 (3).

### 7.2 Against W5 (classes of `dep/analysis-*.json`; recovered = undetermined in p22int, determined or dead now)

| | W5 projection | Recovered in p23int |
| --- | --- | --- |
| A, P3 (Mth. geometry) | 42 | **42** (2.3a alone: 42) |
| A, P2 (other Acts) | 39 | **39** (2.3b: 37, because of the date-context collateral above) |
| A, P1 (structural) | 33 | **14** (the § 104 and § 28 label refusals). The § 135 roots are P4 in truth, and subtitle 87 is still held by identity |
| A, same-date order | 2 | **2** (§ 128, § 128 (3), W5 "outside P1–P4") |
| A, `ws` | 1 (§ 9 (3)) | 0: § 9 (3) is still held by TV/2013/252 § 175 (34) b)'s own hold |
| C, P1 | 43 | **42** |
| C, granularity, payload heads and § 9 (3) (W5 "outside P1–P4") | 80 roots | **80** |

### 7.3 Leave-one-out and interaction (plain runs; determined or dead at 2026-12-31; `interaction` in controls.json)

| Mode | Mechanisms (provisions lost without each) | Gain vs p22int-noconsensus |
| --- | --- | ---: |
| A | geom 42, act 39, lines 14, date 6, order 2, evd 0, gap 0, memb 0, ws 0 | 97 |
| C | lines 35, gap 21, memb 13, date 6, carrier 5, ws 4, order 2, gran 0, act 0, evd 0 | 122 |

- **A combines additively, with one interaction.**
  - The sum of the leave-one-out losses is 103 against a gain of 97.
  - Without the date context, line evidence loses the 4 p22-determined provisions above and also
    blocks § 298 (7), (8), which need both `act` and `date`.
  - So line evidence is safe only together with the date context.
  - Nothing is recovered only jointly.
- **C has one redundancy.** Granularity (`gran`) and payload-head-by-carrier (`carrier`) each
  establish the same split of TV/2013/252 § 175. Each alone suffices for 63 provisions (the
  `cgran` receipt's head-only variant), so neither is "necessary" for them. § 135 (1), (2) and
  their points need both `lines` and `gap`.
- **Newly exposed blockers.** None beyond the branches' own reports. In A, the 13 subtitle 87
  units are now dated (`inv` evidence) and semantically placeable (`memb`), but they stay held by
  TV/2021/130 § 74's identity refusal.

### 7.4 A/C after integration (changed units live in A or C)

| | p22int | p23int |
| --- | ---: | ---: |
| both determined | 256 | **381** |
| A only | 52 | **16** |
| C only | 55 | **33** |
| neither | 140 | **64** |
| dead in one mode only | 16 | 7 |

- **A only (16):** § 118 (4), § 121 (1), § 127 (2), § 130, § 135 (7), § 143 (5), § 146 (1),
  § 146 (1) b), § 195 (5), § 295 (6), § 295 (9), § 297, § 297 (4), § 66 (6), § 77 (2) a), § 98 (2).
- **C only (33):**
  - subtitle 87;
  - § 11 (1), (2);
  - § 135 (1) a)–c), (2) a)–k), (3);
  - § 146 (2);
  - § 159 (4) b);
  - § 196 (1), (2), (3) a)–c), (4), (5);
  - § 276 (8); § 34 (3); § 51 (4); § 65 (6); § 9 (3); § 94 (4).
- **Dead in one mode only:** § 135 (2) m), n), § 197 (1)–(5).

**Common census (W5's rule, every grid date where both modes determine).**
- 381 units, 16,715 unit-dates. **24 value disagreements, all § 128 `text` from 2020-01-01**
  (defect 1), plus 181 history-only rows (9 units).
- Phase 2.2: 256 units, 11,274 unit-dates, 0 value disagreements.
- Every other newly common unit agrees with the ledger-assisted value, white space exact.

### 7.5 What remains (W5's static attribution re-run on p23int-A and p23int-C; `attribution` in controls.json)

- **A (105 undetermined)**, by cause class:
  - P4 ownership: 64. The largest groups are the § 135 (1)/(2) payloads (18 each), § 294 (1) 7,
    § 99 (3) 4, and § 101 (1), § 115 (2), § 134 (1) 2 each.
  - Other Acts (P2: commencement, identity and inventory): 36. TV/2021/130 § 74 subtitle 87 13;
    TV/2013/245 § 71 (1) (§ 44/A, subtitle 24/A) 10 + § 71 (2) (§ 50) 4; H/2014/AB/17 2; and others.
  - payload: 2 (TV/2019/34 § 100 (4), § 11); application: 2; source: 1.
- **C (80):**
  - P4: 52 (+4 with payload);
  - P1: 15 (TV/2013/245 § 71 (1) label refusal on § 44/A);
  - payload: 9 (TV/2018/116 § 13 and TV/2022/5 § 64 on § 298 (5)).

## 8. Defect findings (not resolved; decisions needed)

1. **§ 128 in mode C: an incomplete certain payload.**
   - ledger:203 (TV/2018/117 § 95, REENACT § 128, certain, 201 bytes) carries § 128 (1) only. The
     mode A event of the same carrier carries (1) and (2) (507 bytes), and the `order` receipt
     states that § 95 re-enacts § 128 with (1) and (2).
   - In p22int-C the payload was latent: § 128 was undetermined by the same-date conflict. The
     `order` rule R1 resolves the conflict, so C now determines § 128 with (1) and (3) and no
     (2). That is a determined value contradicted by A's, at 24 unit-dates from 2020-01-01. It is
     also present in `order`'s own `order-C`.
   - By the common rules this is an unsafe-class finding for mode C: a newly determined value that
     another mode's established operation contradicts.
   - **Decision needed:** hold ledger-assisted payloads that the gazette extraction contradicts, or
     correct the ledger payload in a new ledger version. Mode A and B values are unaffected.
2. **Operations of one carrier with equal positions are ordered by input order (A, B).**
   - TV/2013/252 § 175 (34) a) yields two REPLACE_TEXT events on § 9 (2) at position
     [745517, 0]:
     - "személyhez fűződő joga" → "személyiségi joga";
     - "személyhez fűződő jog" → "személyiségi jog".
   - Longer first, both apply. Shorter first, "személyhez fűződő jog" occurs twice, the
     single-occurrence operation is ambiguous, and the instruction is refused.
   - The engine orders operations inside an instruction by position, then by input index. That is
     file order as an implicit tie-breaker. The `order` receipt lists the within-instruction order
     as unchanged and not enumerated.
   - In p22int the instruction was behind the held subtitle 5 title. `inv`'s inventory resolves
     that hold, so § 9 (2) is now determined at 15 dates (2014-03-15 to 2019-01-01, not at the
     cutoff) on the input order alone. The permutation test catches it in 5 of 8 seeds, with and
     without `order`.
   - **Decision needed:** an established order for a carrier's operations (the instruction's own
     text order), or enumerate in-instruction orders / refuse when they disagree.
3. **Configuration finding (not a main-run defect).** The line evidence (`struct` item 1) must not
   be deployed without the date context: the increments 2.3b and 2.3c show collateral without it
   (§ 7.1).

## 9. Limits

- `own` is not integrated, so 2.3d is not measured. 64 A provisions remain behind ownership.
- B leave-one-out was run for `order` only. B equals A in every main, increment and `nogeometry`
  run.
- Local mutants: one shard per area. The authoritative rejection of all 65 + 12 + 10 mutants is CI.
- The permutation test, the A/C census and the silent substitute are run on this data. The
  registered silent recheck and all scoring are the coordinator's.
- Engine mechanisms are switched off by one-line edits for leave-one-out. They isolate the
  mechanism's decision point, not every line of its code. `order`'s consensus cannot be switched
  off.

## 10. Data (`eval/a3/p23/int/`)

- `runs/`: `p23int_runs.py`, `batch1.sh`, logs, and 48 run directories with `run-manifest.json`.
- `engines/`: variant engine trees and binaries.
- `inputs/`: geometry, act inventory, evidence.
- `controls/`: `p23int_controls.py` output `controls.json` and `brief.json`; `census/`;
  `rechecks/`; `permute/`.
- `p23int_rechecks.sh`, `p23int_permute.sh`.
- `formal/`: logs and run scripts.
- `inspected.jsonl`.
