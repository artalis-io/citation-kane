# A3 Phase 2.2: cumulative development evaluation (final report)

Status: **experimental development result. Not a qualification.** No merge to main, freeze, fresh
reserve or publication. Every reading used below was seen during development (the Phase 2
readers' answers became development data in Phase 2.1). The held-out audit is proposed in § 8 and
has not been drawn.

Property vocabulary: [properties.md](properties.md). Conservation (nothing discovered disappears
silently), completeness (everything relevant was discovered), correctness (each discovered
operation was interpreted correctly) and sound reconstruction (every determined state is justified
by sufficient evidence) are reported separately throughout.

## 1. Identities

**Engine and branches** (all commits signed, no attribution lines):

| Item | Commit | CI |
| --- | --- | --- |
| Phase 2.2 base (Phase 2.1 snapshot e38e45e + shard check) | db16743 | 50379845631 success |
| Commencement | 4682481 | 50424472792 success |
| Mth. inventory + Phase 0b | d548322 | 50435500574 success |
| Ownership (split correction, consensus) | be0bfba | 50427185663 success |
| Chapter-level (structural) repeals + guard | 7d04ab1 | 50438792956 success |
| Conservation | 9b0f27f | 50501547722 success |
| Integration, engine of every final run | 3d5baf0 | (covered by the final head) |
| Integration head before this report | 007cdd7 | 50525808400 (superseded by this commit's run) |

The final qualification CI is the run on the commit that adds this report; it is recorded in the
memory/receipt trail, not here.

**Configurations** (`eval/a3/p22/runs-final/`, digests in `docs/a3/mt-p22-integration.md` § 11):

| Name | Meaning |
| --- | --- |
| `p22int-{A,B,C}` | **final main**: commencement by section, Mth. inventory + Phase 0b, pre-commencement wording for Mth. 85. § (3), (9) (§ (10) held), split correction, consensus by replay, structural supplement and completeness guard (A, B) |
| `p22int-nopre-{m}` | the same without pre-commencement wording (byte-identical to the earlier `runs/p22int-{m}`) |
| `p22int-noconsensus-{m}` | final main without the consensus replay |
| `p22int-control-{m}` | the merged engine on Phase 2.1 inputs |
| `p22int-noguard-{A,B}`, `-guardonly-{A,B}`, `-guardpartial-plain-{A,B}` | guard isolation, failure path, whole-act partial-extraction uncertainty (separate configuration) |

**Reference runs:** frozen Phase 2 (`p21/runs/baseline-{m}`, byte-identical to the sealed Phase 2
states) and Phase 2.1 cumulative (`p21/runs/int-all-{m}`).

**Scorers.** `tools/mt_phase2_score.py` (registered, unchanged; ledger v2 and v3.1 give identical
measures), `tools/mt_p21_eval.py` (development transitions over the 546 reader-adjudicated
readings), `tools/mt_p22_silent_recheck.py` (direct recheck of registered omission flags).
Outputs: `eval/a3/p22/eval-final/`.

## 2. Headline

| Measure | Automatic (A = B) | Ledger-assisted (C) |
| --- | ---: | ---: |
| Changed-provision determination, 2026-12-31 | **60.4%** (308/510) | **60.6%** (311/513) |
| All-provision determination | 84.7% (1,252/1,478) | 84.7% (1,255/1,481) |
| Reader-adjudicated readings: correct / wrong / uncertain | 320 / **0** / 226 | 331 / **0** / 215 |
| Known silent errors in exhaustive controls | **0** | **0** |
| Unsafe recoveries (vs Phase 2.1 and vs frozen Phase 2) | **0** | **0** |
| Regressions | 0 | 0 |

Zero observed wrong readings is not evidence of zero population error (§ 6).

## 3. Longitudinal comparison

### 3.1 Determination

| | Phase 2 (frozen) | Phase 2.1 | Phase 2.2 |
| --- | ---: | ---: | ---: |
| A changed | 49.9% (276/553) | 44.8% (251/560) | **60.4%** (308/510) |
| A all | 81.8% (1,245/1,522) | 78.2% (1,195/1,529) | **84.7%** (1,252/1,478) |
| C changed | 69.0% (372/539) | 60.3% (310/514) | **60.6%** (311/513) |
| C all | 88.9% (1,341/1,508) | 84.6% (1,253/1,482) | **84.7%** (1,255/1,481) |
| A changed, character share | 47.5% | 42.1% | 52.5% |

Phase 2's higher figures included unflagged errors (§ 3.2); Phase 2.1 traded determination for
soundness; Phase 2.2 recovers coverage without giving soundness back.

### 3.2 Correctness: sampled errors versus exhaustively identified defects

| | Phase 2 (frozen) | Phase 2.1 | Phase 2.2 |
| --- | --- | --- | --- |
| A readings c/w/u (546) | 231 / 15 / 300 | 227 / 3 / 316 | 320 / 0 / 226 |
| C readings c/w/u | 323 / 25 / 198 | 329 / 0 / 217 | 331 / 0 / 215 |
| A changed sample (U): determined / wrong | 83 / 4 | 74 / 0 | 133 / 0 |
| C changed sample: determined / wrong | 158 / 8 | 141 / 0 | 142 / 0 |
| Known systematic defects | closing-words absorption; payload splits; subtitle 87; chapter XVII never repealed (A/B); postponed commencement (all) | chapter XVII (A/B, 3 wrong readings); postponed commencement (all modes, 126 unit-dates) | **none known** |

### 3.3 Transitions (all 546 readings)

| Run vs reference | repair | containment | coverage recovery | collateral loss | regression | unsafe recovery |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A final vs Phase 2.1 | 3 | 0 | 98 | 8 | 0 | 0 |
| A final vs frozen Phase 2 | 11 | 4 | 94 | 16 | 0 | 0 |
| C final vs Phase 2.1 | 0 | 0 | 3 | 1 | 0 | 0 |
| C final vs frozen Phase 2 | 8 | 17 | 22 | 22 | 0 | 0 |

The 8 collateral losses in A are the conservative container rule (a held event on subtitles 5 and
76, 2014-03-15, makes their members uncertain), accepted for soundness.

## 4. The changed-provision population: 560 → 510

The registered population excludes determined dead units. At 2026-12-31, A
(`eval/a3/p22/eval-final/population-decomposition.json`):

| Units | Count |
| --- | ---: |
| In both populations, determined → determined | 203 |
| In both, undetermined → determined (genuine recovery) | 105 |
| In both, determined → undetermined (collateral) | 12 |
| In both, undetermined → undetermined | 190 |
| Left: determined in Phase 2.1 (in force), now determined repealed | 36 |
| Left: undetermined in Phase 2.1, now determined repealed | 14 |

On the common population of 510 units, A rises from **42.2% to 60.4%** (+18.2 pp; net +93 units).
The population change does not inflate the headline: the 36 units that left were chapter XVII
provisions Phase 2.1 counted as determined while wrongly in force. Mode C: 513 common units,
60.4% → 60.6%; one unit left.

## 5. Marginal and cumulative effect of each workstream (A, changed, registered)

| Configuration | Changed | Note |
| --- | ---: | --- |
| Phase 2.1 cumulative | 44.8% | |
| Commencement alone | 44.8% | lifecycle only: 126 unit-dates in force → awaiting on 2012-07-01 |
| Mth. inventory alone | 63.8% | **not admissible**: one unsafe recovery, § 227 (1) b) determined in force on 2026-12-31 although TV/2016/49 repealed chapter XVII from 2016-09-01. The inventory now refuses to run in A/B without structural extraction or the guard; the counterexample is a fixture |
| Chapter XVII alone | 38.7% | determined wrongly-in-force units leave; container rule adds uncertainty |
| Split correction alone | 44.9% | |
| Cumulative without pre-commencement wording | 60.0% | |
| Cumulative without consensus | 59.2% | consensus adds +6 units |
| **Final** | **60.4%** | pre-commencement wording adds +2 units, no new error |

Every individual effect reproduces in the merged runs with no interaction term except the one
above: chapter XVII ends the § 227 units the inventory recovers.

## 6. Statistical statement

**Estimator.** Unflagged-incorrect rate on the changed-provision U sample (strata S1, S2 of the
Phase 2 sample design; 240 items; readings of existing units), Hájek weighting as registered.
Determined items: A 133, C 142; wrong: 0 and 0.

| Bound (one-sided unless stated) | A | C |
| --- | ---: | ---: |
| Wilson 95% two-sided upper, unweighted (the "2.8%" reported in review) | 2.81% | 2.63% |
| Exact (Clopper–Pearson) 95%, readings as independent | 2.23% (n = 133) | 2.09% (n = 142) |
| Exact, distinct provisions | 2.81% (105) | 2.55% (116) |
| Exact, distinct sections | 5.0% (58) | 5.4% (54) |
| Exact, latest amending Act | 17.1% (16) | 15.3% (18) |

Clustering is heavy (A: 33 determined readings from the Mth., 31 from TV/2022/74). The readings
are development data and repeated dates of one provision are not independent, so none of these is
a qualification bound. `eval/a3/p22/eval-dev/cluster-assessment.json`.

## 7. Silent omissions, conservation and completeness

**Registered omission measure (unchanged).** Final A/B: 473 flags; nopre: 445. The registered
scorer recognises an operation only through the v2 differential of the extraction records, so it
cannot see evidence from the Mth. inventory or the structural supplement. Direct recheck
(`tools/mt_p22_silent_recheck.py`, `eval-final` / `runs-final/regress/`): **465 operation effects
present, 8 superseded** (Mth. re-enactment of § 227 (3), ended by chapter XVII), **0 absent**. An
evidence-aware scorer is proposed for Phase 2.3 as a separately versioned measure; the registered
one is not replaced.

**Exhaustive controls on the final runs.**
- Conservation (`a3_conservation.py`): **pass, 0 unaccounted** (applied 230, held 109, inert 2,
  supplementary applied 1, superseded 1); instructions 324 covered + 1 inert of 325. The control
  run fails exactly on the Phase 2.1 defect (TV/2016/49 § 10 b)).
- Pre-commencement: 215 changes, 4 exits from repealed, 0 violations (C: 278, 3, 0).
- Held commencement: 47 held events reaching 7,366 unit-dates; 7,324 undetermined, 42 settled by a
  later certain event; 0 violations.
- Mth. 15. § (1): inert in every corrected configuration; with other holds removed it is stopped
  by Phase 0b (without the inventory) or the inventory gate (without Phase 0b); with both removed
  the false repeals apply (control is not vacuous).
- Completeness guard: zero collateral in the final runs; fails closed (guard-only: determination 0
  from 2016-09-01). Whole-act partial-extraction uncertainty: separate configuration,
  determination 0 from 2012-06-30.

**Historical completeness (kept separate from determination).**
- Four missing gazette issues (2019/100, 2022/1, 2026/120, 2026/142): explicit limits; no blocker
  currently names them.
- **625 records of relevance unresolved** (no named act, 51 instruments): a completeness
  limitation. Blind audit: 0 of 162 sampled records act on the Mt. (bounds 1.83% by record,
  1.93% by unique span, 4.95% by instrument, indicative).
- Known silent risks: partial extraction the pipeline does not flag (16 suspects by the ledger:
  15 range-equivalent after exact expansion, 1 the chapter XVII case); records bound to the wrong
  Mt. unit (not measurable without truth); indirect references (0 found in 593 instruments).

## 8. Remaining uncertainty and the held-out proposal

### 8.1 Blocker distribution, final main, 2026-12-31, changed provisions

202 undetermined in A and 202 in C (`eval/a3/p22/blockers-final/tables.md`). Recoverable if a cause
alone were fully resolved (sole / closure, overlapping; do not add):

| Cause | A | C |
| --- | ---: | ---: |
| Holds from other amending Acts (non-Mth. inventory) | +25 / +39 | 0 |
| Remaining Mth. holds (payload repairs, § (10)) | +17 / +35 | 0 |
| Structural refusals (labels, compounds) | +26 / +30 | +37 / +57 |
| Ownership disputes | +23 / +28 | +26 / +46 |
| Payload text (C) | 0 | +55 / +80 |
| Corpus limitations | 0 | 0 |

The union of the four Phase 2.3 candidate causes covers 159 of A's 202 (static ceiling 91.6%); 36
more need commencement-identity and non-Mth. inventory together; 7 are other.

### 8.2 Held-out correctness audit (proposal; to be registered before any draw)

- **Frame:** provisions never sampled or inspected in Phase 2, 2.1 or 2.2; the engine and protocol
  frozen at a signed commit first.
- **Unit of observation:** one (provision, date) per provision; never two dates of one provision.
- **Size:** 300 provisions (exact one-sided 95% bound 0.99% at 0 errors; 1.99% would need 149
  independent ones). Stratify by changed/unchanged and by mechanism (ordinary records, Mth.
  inventory, structural supplement, pre-commencement wording, consensus); cap any one amending
  Act at 5% of the sample (15), and report bounds by provision, amending Act, shared operation,
  commencement mechanism and extraction/reconstruction mechanism.
- **Readers:** two independent readers plus adjudication, as in Phase 2; nothing from the sample
  reaches development.

## 9. Not done, on purpose

No narrower container-effect semantics (deferred: set of admissible effects), no one-sided
typography rule, no owner input for payload disputes, no evidence-aware scorer replacing the
registered one, no merge, freeze, reserve or publication.
