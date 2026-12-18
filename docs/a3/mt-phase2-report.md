# Experimental A3, Phase 2: Mt. reconstruction report

Status: **experimental, not qualified.**
- No completeness or production claim is made, and none would be supported.
- The registered decisive measure fails in every mode. The causes are identified below.

Rules: [pre-registration](mt-phase2-preregistration.md). Run record, clarifications C1–C7 and
deviations D1–D2: [run record](mt-phase2-run.md). Engine semantics: [design](../design/mt-phase2-design.md)
§§ 9–10.

## 1. Headline

| Measure (registered threshold) | A (frozen) | B (Phase 0) | C (ledger-assisted) |
| --- | --- | --- | --- |
| Original text accounted (100%) | **100%** | **100%** | **100%** |
| Ledger instructions classified (100%) | **100%** (384) | **100%** (384) | **100%** (382) |
| Final-date determination, all units (≥ 95%) | 81.8% (76.6% chars) | 81.8% | 88.9% (83.5% chars) |
| Final-date determination, changed provisions (≥ 95%) | **49.3%** (47.6% chars) | **49.3%** | **68.6%** (61.7% chars) |
| Unflagged incorrect, all (≤ 1%, upper 95% ≤ 2%) | **6.7%** (≤ 11.9%) | **6.7%** | **6.6%** (≤ 11.4%) |
| Unflagged incorrect, changed (headline) | **6.6%** (≤ 12.6%) | **6.6%** | **6.5%** (≤ 11.0%) |
| Silent omissions, ledger v2 (0) | **1 operation** (8 unit-dates) | **1** (8) | **0** |
| Provenance (100%) | 100% | 100% | 100% |
| Deterministic replay (100%) | **100%** | **100%** | **100%** |
| Temporal ordering | 18 pairs, 0 violations | 18, 0 | 25, 0 |

How the rates are computed:
- **Unflagged incorrect:** Hajek-weighted, over the U sample after third readers. The value in
  parentheses is the cluster-bootstrap upper 95% bound.
- **Determination:** over the universe units present at 2026-12-31.
- **Changed provisions:** units with at least one ledger v2 operation on themselves or an
  ancestor.

**No mode meets the completeness criteria.**
- Unflagged errors are about 6.5% on changed provisions, against a 1% threshold.
- Determination of changed provisions is 49–69%, against 95%.

A and B are identical on every measure, at every date: their state files are byte-identical.
Phase 0's corrections do not touch any Mt. record that changes the outcome (reconciliation §5).

## 2. What the unflagged errors are

All 300 U items were read blind, and 36 disagreements went to third readers. After that, every
remaining error is attributed.

| Cause | A/B | C | Kind |
| --- | ---: | ---: | --- |
| **Closing words** stay in the last point: "…bekezdésében foglaltaktól nem térhet el." is read as part of § 85 (1) c) | 4 | 9 | splitter (engine) |
| **Payload split at an inline reference**: a line break before "(4) bekezdésben …" is read as the start of paragraph (4), so § 43 (3)–(4) and § 64 (3)–(4) are both wrong | 2 | – | payload splitter (engine) |
| **Subtitle re-enactment**: the 2021 re-enactment of subtitle 87 puts all of § 196 into the subtitle's title | – | 1 | engine/driver (structural payload) |
| **Base extraction defect** ("ahelyben", a missing space in § 229 (7)) | 2 | 2 | base view (registered to count) |
| **Total** | **8** | **12** | |

**Engine errors.** Every engine error is unflagged by construction.
- The splitter does mark the parent `possible_close`.
- But the engine reports the last point as determined.
- So the engine's uncertainty is not sound with respect to the splitter's own known limitation.

That is the main finding. The closing-words class alone is 4 of A's 8 errors and 9 of C's 12.

The registered decisive failure ("a wrong determined text on a changed provision") occurs in
every mode.

**Silent omission in A and B.** 2016/49 repeals chapter XVII (ledger:151).
- The frozen system saw the instruction but produced no record for it (`visible_unsupported`).
- The chapter stays determined at all 8 census dates from 2019-01-01.
- C applies it.

**Surplus.** A and B application-qualify the two Mth. 15. § (1) repeals of § 276 (2)–(3), for
which there is no ledger operation.
- **Precision by operation:** 276 / 278 = 99.3%.
- **Visible effect: 0 unit-dates.** The engine held both, because § 276 (2)–(3) are already
  uncertain from an unrelated held pre-commencement change.
- This is incidental, not correct, and the surplus counts in the denominator.
- Phase 0b refuses both: the `B-phase0b` variant has 0 surplus and is otherwise identical to B.

## 3. Determination and uncertainty

**Why so much is undetermined:**
- **A and B.** 75 of 276 applied-class operations are not applied by the engine:
  - 59 are `uncertain_input`: their unit's existence is uncertain because of an earlier held
    record, most often a held pre-commencement change of the Mth.;
  - 4 are refused;
  - the rest are held atomically with uncertain events in the same instruction.
- **C.** 129 of 380 operations (382 less 2 annotations) are not applied:
  - 14 are refused (13 `label`, 1 `occurrence`);
  - 5 have an uncertain payload;
  - 110 are held atomically, because the driver's atomic group is the carrier section. One
    refused payload in 2013/252 § 175 holds that section's other 43 operations.

**Resolution rule (C4).** The engine's proved semantics only resolves uncertainty through a
re-enactment of an ancestor whose existence is determined.
- Example: § 140 (1)–(2) are uncertain from 2012-07-01 and 2013-08-01, and are resolved by the
  2015 re-enactment of § 140.
- The interval and the resolving event are in the state's history.

**Uncertainty precision (P), with the counterfactual "withheld" text (C5):**

| Mode | Withheld text correct | Incorrect | No candidate text |
| --- | ---: | ---: | ---: |
| A | 17 | 1 | 38 |
| B | 14 | 2 | 40 |
| C | 0 | 0 | 57 |

A and B's held records would mostly have been right (17 of 18 with a candidate). This is
reported only. It does not license applying them: one in eighteen would have been wrong.

## 4. Payloads (T) and base fidelity (F)

**T, mode C payloads against the readers (78 operations; adjudicated).**
- 68 equal.
- 5 lack the unit's label, because the ledger's head starts after it. These are the `label`
  refusals, so they are flagged, not silent.
- 2 are ledger errors.
- 1 is a view join defect ("amunkáltató").
- 2 have no payload.
- Mode A's record payloads are whole multi-unit quotations, and the engine splits them. The T
  comparison per unit is therefore not like for like for 6 of A's 8 differences. The payload
  split defect in §2 is the real failure there.

**F, base fidelity (60 units).**
- 56 are equal.
- 3 differ by the closing-words absorption (§ 71 (1) c), § 109 (2) b), § 175 (1) c)).
- 1 is the known extraction defect ("anyolc").

## 5. Ledger findings (not corrected in v2; §9 of the registration)

Readers and third readers found these from the PDFs:

| Entry | Finding | Effect |
| --- | --- | --- |
| ledger:136 (2013/252 § 175 (34)) | prints "személyiségi jog", the ledger has "joga" | mode C payload wrong where applied |
| ledger:244 (2020/135 § 40 c) cb)) | "foglalkoztatás-felügyeleti hatóságot", the ledger has "hatósággal" | 3 errors in the post-hoc `C-carrier` variant (held in registered C) |
| possible omission | 2022/74 § 151 f) repeals § 295 (4) from 2023-01-01, which the ledger does not list | not in any U item; to be checked |
| page | 2022/74 § 150 j) is on p.134 of 2022-211, not p.133 | none |

## 6. Ledger v1 sensitivity

| Run | Silent omissions against v1 | Notes |
| --- | --- | --- |
| A and B | 5 operations, 24 unit-dates | chapter XVII, plus 4 entries v1 consolidates differently (2012/86, 2013/103 § 146 (4)–(5), 2014/99) |
| C | 0 | |

Determination does not depend on the ledger version.

## 7. Variants (reported separately)

| Variant | Determination, changed (count) | Unflagged incorrect, changed | Silent omissions (v2) |
| --- | ---: | ---: | ---: |
| `B-phase0b` (pre-registered) | 49.3% | 6.6% | 1 operation |
| `C-carrier` (post hoc) | 79.1% | 7.2% | 0 |

`C-carrier` determines more, and makes more errors:
- 3 more closing-words errors on § 295 (1) i);
- the 3 ledger:244 errors.

Finer atomicity exposes more of the same defects.

## 8. Available corpus, not historical completeness

Every result is for the available corpus.
- Four issues are missing: 2019/100, 2022/1, 2026/120 and 2026/142.
- Unit-dates from 2020-01-01 (2019/100), from 2022-06-01 (2022/1) and at 2026-12-31 (2026/120,
  2026/142) are conditional on those issues holding nothing for the Mt.
- That is not assumed. No unconditional completeness claim is made.

Two 2022/5 operations (§ 214 (1) f), § 298 (5)) depend on an end-of-emergency date fixed by a
decision not in the ledger. They stay uncertain from promulgation in every mode.

## 9. What would have to change

Each item below is a separate corrective step, with its own pre-registration. None is done here.

1. **Closing words.** Split them from the last child, or make the last child of a
   `possible_close` parent uncertain. The second is a one-rule soundness repair and should come
   first. It needs a model change in `formal/lifecycle`, a mutant and new correspondence rows.
2. **Payload splitting.** Never split a payload at a label that a preceding word ("a", "az",
   "bekezdés", "§") makes a reference. Refuse when ambiguous.
3. **Structural payloads.** A subtitle re-enactment with a section inside must split into the
   title and the section, or be refused.
4. **Mode C driver.** Take the payload label from the view when the ledger head starts after
   it. Use carrier-unit atomicity, which is only reported here as a post-hoc variant.

## 10. Reproducibility

| Artefact | Identity |
| --- | --- |
| Engine | a7e2b10 (CI run 50233456816, 14/14) |
| Harness with provenance | c0f506d |
| Samples | `86b383cb…` |
| Reader packets | `readers-SEALED.sha256` digest `250f0df0…` |
| Sealed run manifests | A `323127b0…`, B `f46aaf3f…`, C `da9127be…` |
| Deterministic scores | `score-deterministic.json` `06725a8c…` |
| Read scores | `score-read.json` `f270747b…` |

Data is in `eval/a3/phase2/`, outside Git.

**Readers:**
- 29 packets, with 625 readings for 663 sample items, then 4 third-reader packets (38 items, 2
  overturned as non-existent).
- All readers were fresh. None saw any mode output, and the third readers saw candidates
  without their source.
