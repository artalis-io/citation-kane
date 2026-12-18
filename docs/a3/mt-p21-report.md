# A3 Phase 2.1: cumulative development evaluation (report)

Status: **experimental, development evaluation.** Dated 2026-12-18.

What this report is and is not:
- It reports the corrections authorised in the three Phase 2 reviews, alone and together.
- The truth is the Phase 2 readers' adjudicated answers. **These are development data now.** Every
  correction was designed after their findings were known. A good result here is evidence that the
  corrections do what they were meant to; it is **not** a qualification result.
- The registered Phase 2 outputs, ledger v2, the original metrics, the variants and the deviations
  are unchanged. The thresholds are unchanged. Nothing is merged to main; no freeze, no reserve, no
  publication.

## 1. Inputs

**Runs.** 35 configurations, listed in `eval/a3/p21/runs/INDEX.json`, each with its engine commit,
events digest, base and census.
- **Baseline.** `baseline-{A,B,C}` re-run the f5254f8 engine on the registered events. They
  reproduce the sealed Phase 2 states **byte for byte**: 47 of 47 dates in each mode. They also add
  the corpus cutoff, 2026-12-12.
- **Each correction alone,** on its own branch's engine: `own`, `pay`, `scope`, `scope-engine`,
  `base`, `base-fidelity-C`, `modec-{labels,independent,annul}-C`, `ledger-v3.1-C`.
- **Cumulative:**
  - `int-merged-default`: the merged engine, before the container correction, with the registered
    events;
  - `int-default`: the integration engine with the registered events;
  - `int-all`: the integration engine with every input correction (typed events, corrected base;
    in C also ledger v3.1, view labels and independent instructions);
  - `int-all-*-typed`: `int-all` with typed uncertainty.

**Engine.** `feat/a3-p21-integration`. It merges all eight correction branches plus the container
correction. The merge decisions are in `docs/design/mt-p21-integration.md`; the formal results are
in `docs/validation/a3-p21-integration-2026-12-18.md`.

**Scorers.**
- `tools/mt_phase2_score.py`: the registered deterministic measures, run once with ledger v2 and
  once with v3.1.
- `tools/mt_p21_eval.py`: development transitions, the U rates and determination at the cutoff.
- Outputs are in `eval/a3/p21/eval-dev/`.

## 2. Cumulative result

| Measure | Threshold | A Phase 2 | A cumulative | B cumulative | C Phase 2 | C cumulative |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| U changed: determined / wrong | – | 83 / 4 | 74 / 0 | 74 / 0 | 158 / 8 | 141 / 0 |
| U changed: unflagged incorrect (Hajek) | ≤ 1% | 6.6% | **0.0%** | 0.0% | 6.5% | **0.0%** |
| U changed: upper 95% bound, cluster bootstrap | ≤ 2% | 12.6% | 0.0% (degenerate) | 0.0% | 11.0% | 0.0% (degenerate) |
| U changed: upper 95% bound, Wilson | – | 11.7% | **4.9%** | 4.9% | 9.7% | **2.7%** |
| Final-date determination, changed provisions | ≥ 95% | 49.9% | **44.8%** | 44.8% | 69.0% | **60.3%** |
| Final-date determination, all units | ≥ 95% | 81.8% | 78.2% | 78.2% | 88.9% | 84.6% |
| Reading items wrong, of 546 (U, P, F) | – | 15 | **3** | 3 | 25 | **0** |
| Silent omissions (ledger v2 and v3.1) | 0 | 1 op | **1 op** | 1 op | 0 | 0 |
| Census: silent unit-dates from destructive scope | – | 0 | 0 | 0 | 25 | **0** |
| Census: container end with live members | – | 0 | 0 | 0 | 155 | **0** |

Notes on the table:
- **Upper bounds.** With zero errors the cluster bootstrap is degenerate: every resample is 0. The
  Wilson bound is the informative one. At 74 or 141 determined items, zero observed errors cannot
  prove a rate below 2%; at least 188 determined items with no error are needed.
- **Determination** at the corpus cutoff (2026-12-12) equals determination at 2026-12-31 in every
  run: no corpus event falls in between. The four missing issues remain explicit corpus limitations
  (2019/100 from 2020-01-01, 2022/1 from 2022-06-01, 2026/120 and 2026/142 at 2026-12-31). They do
  not enter local determination.
- **Ledger v2 versus v3.1.** Every registered measure is identical under both ledgers, for every
  run.
- **B is identical to A** in every cumulative measure.

**Verdict on qualification.** The cumulative engine is **not** qualified, even on development data:
- **Silent errors.** Mode A and B still contain one silent omission (§4.1).
- **Determination.** It fell in every mode. Changed-provision determination is 44.8% in A and 60.3%
  in C, far from the 95% threshold and below the 80% intermediate target.
- **Error bound.** No run yet has enough determined items to show an upper bound of 2%.

## 3. Transitions

All reading items, against the frozen baseline of the same mode:

| Run | repair | containment | coverage recovery | collateral loss | regression | unsafe recovery |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| own-A | 1 | 6 | 0 | 10 | 0 | 0 |
| pay-A | 2 | 0 | 0 | 0 | 0 | 0 |
| scope-A | 0 | 0 | 0 | 0 | 0 | 0 |
| base-A | 3 | 0 | 0 | 0 | 0 | 0 |
| int-default-A | 3 | 6 | 0 | 10 | 0 | 0 |
| **int-all-A** (= B) | **6** | **6** | **0** | **10** | **0** | **0** |
| own-C | 1 | 14 | 0 | 36 | 0 | 0 |
| pay-C | 0 | 5 | 0 | 0 | 0 | 0 |
| scope-C | 0 | 0 | 0 | 0 | 0 | 0 |
| base-C | 3 | 0 | 0 | 0 | 0 | 0 |
| modec-labels-C | 0 | 0 | 6 | 0 | 0 | 0 |
| modec-independent-C | 0 | 0 | 10 | 0 | 0 | **3** |
| modec-annul-C | 0 | 0 | 0 | 0 | 0 | 0 |
| ledger-v3.1-C | 0 | 0 | 0 | 0 | 0 | 0 |
| int-default-C | 3 | 19 | 0 | 36 | 0 | 0 |
| **int-all-C** | **6** | **19** | **22** | **22** | **0** | **0** |
| int-all-*-typed | same as int-all | | | | | |

- **No regression in any run.** No correction, alone or combined, turned a correct reading wrong.
- **The 3 unsafe recoveries** occur only in `modec-independent-C`, at § 295 (1) i) on 2023-01-01,
  2024-07-01 and 2025-01-01.
  - Splitting the ledger's instruction lets ledger:329 determine point i), and the point then
    carries the paragraph's closing words. Those are exactly the ownership defect.
  - In the cumulative run, ownership marks the words as disputed between two owners, and the point
    stays uncertain.
  - So splitting into independent instructions is **safe only together with ownership**. That is
    the ownership × atomicity interaction the review asked to check, now confirmed on corpus data.
- **Where the corrections act on readings and where they act only through the census:**

| Correction | Effect on readings | Effect on the census |
| --- | --- | --- |
| Typed destructive operations (scope) | none | removes C's 25 silent scope unit-dates |
| Ledger v3.1 | none | – |
| `--annul-words text` (modec-annul) | none | reduces C's silent scope unit-dates to 6 |
| Container membership | none | removes C's 155 live members of ended containers |

  None of these reached any unit in the reader samples.
- **Typed uncertainty changes nothing.** It recovers no unit-date in any mode (§5.3).

## 4. Remaining independent defects

### 4.1 Mode A and B: the chapter XVII repeal is never extracted (silent)

- The automatic path yields no event for TV/2016/49's repeal of chapter XVII. Only one TV/2016/49
  event reaches the run.
- So `fejezet:XVII` and §§ 223–226 stay in force and determined after 2016-09-01.
- The 3 remaining wrong readings in A and B are this defect: R20-09, R20-12 and R27-07. They are
  U items whose truth is "does not exist", so the registered U rate, which counts existing units
  only, does not see them.
- The cause is upstream of the engine: record extraction (A2c.6). **No Phase 2.1 correction
  addresses it.** Mode C has the ledger's repeal and, with the container correction, ends
  §§ 223–227 correctly.

### 4.2 Every mode: postponed commencement (lifecycle, silent)

- Mth. 85. § (47) postpones §§ 53, 115–131, 133 and 148–152 to 2013-01-01. Every cumulative run
  still has them in force from 2012-07-01: 117 to 126 units on the grid date 2012-07-01, and in
  reality every day up to 2012-12-31.
- The text is right; only the status is wrong. The reader measure compares texts, so it cannot see
  this.
- Fixing it needs per-section commencement, which requires its own authorisation (plan §7).

### 4.3 Determination lost to ownership disputes (flagged, not silent)

- Ownership is the largest single effect on readings: 36 collateral losses in C and 10 in A.
- The closing words of 40 disputed list chains are held under both possible owners. That is sound
  but costly.
- `int-all-C` wins back 22 readings through view labels and independent instructions, but
  changed-provision determination stays 8.7 points below Phase 2.

### 4.4 Mth. inventory holds (flagged)

- 47 of the 60 held re-enactments in A and B sit behind Mth. 85. § changes. Their operation
  inventory is held: the pre-commencement formula has no inventory mapping, and their time was
  never read.
- Timing alone recovers nothing. Timing plus an inventory rule would recover 2,912 unit-dates, but
  that also needs Phase 0b's correction of the Mth. 15. § (1) repeals. All three need separate
  authorisation.

### 4.5 Smaller items, recorded in the integration receipt

- A range re-enactment over a possible owner is held.
- A container's full text is its heading only.
- The added-heading container rule is tested in C only, not in the Lean tables.

## 5. The corrections, one by one

### 5.1 Effects on the registered measures

Each correction alone, on the registered measures. "–" means the correction does not apply to that
mode.

| Correction | A: changed det. | A: U wrong | C: changed det. | C: U wrong |
| --- | ---: | ---: | ---: | ---: |
| Phase 2 (frozen) | 49.9% | 4 | 69.0% | 8 |
| 1 ownership | 46.8% | 2 | 58.0% | 1 |
| 2–3 payload boundaries and subtitles | 47.9% | 2 | 66.7% | 7 |
| 4 base fidelity | 49.9% | 4 | 69.0% | 8 |
| 5 view labels | – | – | 70.7% | 8 |
| 6 independent instructions | – | – | 71.8% | 11 |
| Mode C `--annul-words text` | – | – | 69.1% | 8 |
| Typed destructive operations (scope) | 49.9% | 4 | 69.1% | 8 |
| Ledger v3.1 | – | – | 69.0% | 8 |
| 7 typed uncertainty (on top of `int-all`) | 44.8% | 0 | 60.3% | 0 |

Base fidelity repairs 3 readings in every mode, all in unchanged provisions: § 17 (2) and § 229 (7)
in stratum S0, and § 296 (2) in F. So the changed-provision columns do not show it.

### 5.2 Interactions checked

The integration receipt has the details.
- **Ownership × payload splitting.** Test `test_payload_ownership`; on the corpus, every change is
  explained by a single correction except § 64 (3) in A and B, which became disputed and so
  flagged.
- **Atomicity × uncertainty recovery.** 16 clearings, 0 unqualified. Separately, the corpus shows
  atomicity is unsafe without ownership (§3).
- **Base corrections × provenance.** All 37 recovered labels and 1,851 split units map back to the
  original byte spans.
- **Typed destructive operations × ownership.** A destructive operation on disputed words is held,
  never applied to a guessed owner.

### 5.3 Typed uncertainty

- None of the held re-enactments meets the six prerequisites: A and B have 60 sealed plus 1 new;
  C has 17 sealed plus 10 new.
- Every A and B event fails "existence at the effective instant" and "independence".
- The two content-only events clear existence only: § 11 in A and B (25 unit-dates) and § 188 in
  C (22 unit-dates).
- The Lean properties asked for in review 2 are proved. 22 Lean and 34 C mutants are rejected.
  Nothing was relaxed.

## 6. Proposed fresh blind evaluation (proposal only; nothing drawn)

The development numbers cannot qualify anything. A fresh blind evaluation would need the following.

1. **Freeze first.** Pre-register the engine commit, drivers, inputs (ledger v3.1 for C), scorer
   and this protocol in a signed commit **before** any sample is drawn. No engine change after the
   freeze; an engine change starts a new evaluation.
2. **Unexamined histories.** Draw only from sections no Phase 2 reader, ledger adjudication or
   Phase 2.1 investigation has examined. The exclusion list is fixed in the pre-registration.
3. **New seed.** Commit the hash of a fresh seed in the pre-registration and reveal it afterwards.
4. **New readers.** Blind to the engine's outputs, with the Phase 2 reader protocol, two readers
   plus a third on disagreement.
5. **Size.** Enough changed-provision items that the **Wilson** upper bound can reach 2% at the
   expected determination.
   - At about 60% determination, about 400 changed items give about 240 determined.
   - 240 determined items reach the bound with 0 errors; one error needs about 280.
   - Both bootstrap and Wilson bounds are reported, with the bootstrap no longer the sole bound.
6. **Existence and status items in the error measure.** Add a stratum of non-existence items
   (repealed or not-yet-commenced units), and score lifecycle status as well as text. That makes
   §4.1 and §4.2 measurable instead of census-only.
7. **Thresholds unchanged.** Unflagged incorrect ≤ 1% with upper bound ≤ 2%, determination
   ≥ 95%, silent omissions 0.

**Expected outcome.** Given §4.1, §4.2 and the determination in §2, the cumulative engine would
still fail. The evaluation is worth running only once the remaining defects have their own
authorised corrections, or if its purpose is only to measure the unflagged-error rate on unseen
histories.
