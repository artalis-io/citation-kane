# Experimental A3, Phase 2: pre-registration

Status: **registered before any reconstruction run.** This file is committed and signed before
modes A, B or C are run. After that commit:
- the ledger does not change;
- these rules do not change;
- any deviation is reported as a deviation, beside the registered result.

Design: [mt-phase2-design.md](../design/mt-phase2-design.md). Proposal:
[mt-phase2-proposal.md](../design/mt-phase2-proposal.md). Reconciliation:
[mt-reconciliation.md](mt-reconciliation.md).

## 1. Fixed inputs

| Input | Identity |
| --- | --- |
| Reference ledger | `eval/a3/mt-ledger/consolidated/mt-ledger.v2.json`, SHA-256 `1a669e19153427dd8d0c27bd828391f5cee825768cfd39bf2fdffefee90d96ee` (384 operations) |
| Ledger v1, for sensitivity | `mt-ledger.json`, `27f74b2442837a3d24d005047213d88034527105c4bbc4cb1ffc3ef2e5804dbd` |
| Mode A records | `eval/a2c6/final/run/records.jsonl` (frozen A2c.6) |
| Mode B records | `eval/a3/phase0/run/records.jsonl`, `77215a850ae3e606d71d8077e155ae6ac415dc3546f05d58a9c6315d14e6e2d6` (fix/a2c6-phase0 a006b4a) |
| Base view | `eval/a2c6/devq/views/mk/instruments/2012-002/01.txt` |
| Views index and lexicon | `eval/a2c6/devq/views/mk/instruments/index.jsonl`, `eval/a2c6/devq/lexicon.txt` |
| Engine | `build/amend-apply` at the signed head whose `formal/lifecycle` check and CI are green. Its commit is recorded in each run manifest |
| Drivers | `tools/mt_reconstruct_auto.py` (A, B) and `tools/mt_ledger_records.py` (C), at the registration commit |

**Digests.** Each run manifest records the SHA-256 of every input and output. The mode A records
digest is computed when the file is opened and recorded in the manifest.

**Phase 0b is not a mode.** If it is qualified, it is run afterwards as a separately reported
variant, with these same rules.

## 2. Semantics of a state

**The state at date D is the law in force on D.**
- Every event with effective date ≤ D is applied, in the order of design §3.
- The phases on one date are: pre-commencement changes, then commencement, then the rest.

**Retroactive determinations.** A determination published after the date it fixes is applied
at the date it fixes. 30/2022. ME határozat was published 2022-06-07 and fixes 2022-06-01. The
state is "as in force", not "as known on D".

## 3. Evaluation dates

**Main dates (12):** 2012-01-06 (promulgation), 2012-07-01, 2013-08-01, 2014-01-01, 2014-03-15,
2019-01-01, 2020-01-01, 2022-06-01, 2023-01-01, 2024-07-01, 2025-01-01, 2026-12-31.

**Event pairs.** The four largest events by ledger v2 operation count are evaluated on the day
before and the day of:

| Event date | Operations | Pair |
| --- | ---: | --- |
| 2023-01-01 | 89 | 2022-12-31 / 2023-01-01 |
| 2012-07-01 | 50 | 2012-06-30 / 2012-07-01 |
| 2014-03-15 | 44 | 2014-03-14 / 2014-03-15 |
| 2013-08-01 | 34 | 2013-07-31 / 2013-08-01 |

**Coverage dates.** Every distinct calendar commencement date in ledger v2 (40), plus 2022-06-01.
These are scored on the deterministic measures only.

**Changes from the proposal.**
- 2022-08-01 is replaced by 2025-01-01. Ledger v2 dates 2022/74's operations to 2023-01-01, not
  2022-08-01.
- 2025-01-01 is the date with the next most operations (14) that is not already listed.

## 4. Units and strata

**Unit.** A scored unit is a leaf: a subpoint, a point, or a paragraph without points, or a
section without paragraphs. Each subtitle title and section title is also a unit. Scores are
also reported by section.

**Universe.**
- every unit of the promulgated act;
- every unit a ledger v2 operation inserts;
- every unit that a mode reports which is in neither, as surplus.

**Strata of a unit-date**, by the number of ledger v2 operations effective on or before the date
that touch the unit or an ancestor:

| Stratum | Operations |
| --- | --- |
| S0 | 0 (never amended by then) |
| S1 | 1 |
| S2 | 2 or more |

**Changed-provision** means S1 ∪ S2.

## 5. Blind samples

Every sample is drawn from the universe × main dates by the seeds below, with `random.Random(seed)`,
before any mode's output is opened.

**Readers.**
- Each reader is fresh and works from the gazette PDFs and the ledger v2 entry list for the unit.
- No reader sees any mode's output.
- Each reader rebuilds the unit's text at the date by hand.

| Sample | Size | Frame and allocation | Seed |
| --- | ---: | --- | --- |
| U: unflagged incorrect | 300 | unit-dates where the unit exists in the reader's reconstruction; S0 60, S1 120, S2 120 | `20261217/mt-phase2/U` |
| T: full new text | 80 | ledger v2 operations with a payload, stratified by operation: REENACT 40, INSERT 20, REPLACE_TEXT 15, other 5 | `20261217/mt-phase2/T` |
| F: base fidelity | 60 | units of the promulgated act, by characters: 20 short, 20 medium, 20 long (terciles) | `20261217/mt-phase2/F` |
| P: uncertainty precision | 60 per mode | unit-dates that mode reports uncertain, stratified by blocker family (time, held record, refusal, inherited) | `20261217/mt-phase2/P/<mode>` |

**One U sample for all modes.** It is drawn once, for every mode. A unit-date that a mode reports
uncertain is excluded from that mode's unflagged-error denominator, and enters its P frame.

**Disagreements.** Whenever any mode disagrees with a reader on an applied operation's result,
a third reader decides before scoring.

## 6. Comparison and normalisation

Text equality is character for character, after only these steps:
1. Unicode NFC;
2. whitespace runs to one space, trimmed;
3. soft hyphens removed.

**Not normalised:**
- dashes and hyphens;
- quotation marks;
- superscripts and subscripts (m², CO₂);
- section signs;
- case.

The base view's known extraction defects (for example "anyolc" for "a nyolc" at 296. §) are
*not* corrected. They count against base fidelity (sample F) and against every mode alike.

## 7. Measures and thresholds

As in the proposal's §5, with these definitions.

**Original text accounted for: 100%.** Every byte of the base view is assigned exactly once by the
splitter. Fail otherwise.

**Ledger instructions classified: 100%.**
- Modes A and B: the v2 differential classes.
- Mode C: applied, refused (with code), uncertain (with blocker) or annotation.

**Final-date determination: ≥ 95%.**
- The share of units that exist on 2026-12-31 and are determined.
- Reported over all units, and over changed-provision units (the headline).
- Each is reported by count and by characters.

**Unflagged incorrect: ≤ 1%, with the upper 95% bound ≤ 2%.**
- Over the U sample: a determined unit-date whose text differs from the reader's.
- Estimated with Hajek weights from the strata, a cluster bootstrap over sections (2,000
  replicates, seed `20261217/mt-phase2/boot`) and Wilson intervals.
- Reported over all units and over changed-provision units.

**Precision with surplus.**
- An application-qualified operation without a ledger operation counts in the denominator.
- Each unit-date where its effect is visible counts as unflagged incorrect, whether or not it
  falls in the U sample. It is reported as a census, not estimated.

**Uncertainty precision (P sample).** The share of uncertain unit-dates whose withheld text would
have been correct. Reported only, with no threshold.

**Uncertainty recall.** Every ledger operation not applied by a mode leaves its unit uncertain at
every date after its effective date, until it is resolved. A breach is a **silent omission**.

**Silent omissions: 0 for any completeness claim.** A census over ledger v2 at the main and pair
dates.

**Provenance: 100%.** Every determined unit's chain resolves to base spans and to record or
ledger ids.

**Deterministic replay: 100%.**
- Each mode's engine run is repeated from the same base tree and event file: once on macOS
  (arm64, Apple clang) and once in a local Linux container (Docker, `ubuntu:24.04`, gcc).
- The outputs must be byte-identical.
- The driver step is repeated on both hosts too.

**Temporal ordering.** For every unit with two or more applied operations, the order of
application agrees with ledger v2's dates and printed order.

**Uncertainty over time.** Intervals opened and resolved, and the event that resolved each.
Reported only.

**Available corpus.** Unit-dates after a missing issue are labelled conditional
([reconciliation §7](mt-reconciliation.md)). The labels are 2019/100 from 2020-01-01, 2022/1 from
2022-06-01, and 2026/120 and 2026/142 at 2026-12-31. No unconditional completeness claim is made.

**Ledger sensitivity.** Final-date determination, silent omissions and changed-provision
determination are also reported against ledger v1.

## 8. Fixed rules in the drivers

**Uncovered formulas (A, B).**
- Inside an instrument's Mt. region, an uncovered formula becomes an uncertain event on that
  instrument's Mt. units.
- Outside the region, it is an act-level open item.

The rule was set after inspecting the frozen run's positions:
- 64 formulas, all outside;
- the four nearest (within 102–5,566 bytes) are other laws' amendments.

Open items are scored as possible silent omissions, never assumed away.

**Base commencement.** The single date in 298. § (1), "E törvény 2012. július 1. napján lép
hatályba", read mechanically. It is shared by all modes.

**Mode C payloads.**
- Re-extracted from the instrument's view between the ledger's head and tail.
- Duplicated heads are resolved only when exactly one is preceded, within 400 characters, by the
  Mt. section designation and a reference to the Mt.
- Line joins follow the F2 rule against the frozen lexicon.
- Anything else is uncertain with its evidence. The registration trial on ledger v2 has 5:
  3 payloads with duplicated heads and 2 with an undecided join.

**Annotations, not events (C):**
- the 8/2023 AB application ban;
- 2024/29 § 3 (3), a commencement clause.

## 9. What would count against the system

These are registered so the report cannot redefine them:
- **A wrong determined text on a changed provision** is the decisive failure.
- **The two known surplus repeals** (Mth. 15. § (1)) are expected in modes A and B. They count.
- **A mode C error** that a third reader attributes to the ledger is reported as a ledger
  error, not an engine error, with the ledger entry and the evidence. Such errors are not
  corrected in v2.
