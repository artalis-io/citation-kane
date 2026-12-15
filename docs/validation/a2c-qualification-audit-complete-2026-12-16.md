# A2c qualification audit: complete baseline results, all 2,100 records, 2026-12-16

The complete results of the comprehensive audit against the baseline (decbefe, tag
`a2c-baseline-2026-12-16`).

## Provenance

- **Tool:** `tools/qualification_audit_full.py`.
- **Output** (data directory, `eval/a2c5/audit-full/`): `results.json` and
  `cases.json`, with every record's final judgement.
- **Mechanisms:** `mechanisms.json`, an independent classification of every wrong
  record against a fixed taxonomy (below).
- **No new judgement.** Every figure comes from data registered and preserved
  earlier:
  - the blind answers;
  - the adjudication verdicts;
  - the two blind rechecks;
  - the line-break hyphen census.

## What every figure measures

**Complete-record correctness** means that every scored field of the record agrees
with an independent reading of the source. The fields are:
- the carrier;
- the target instrument;
- the target address and its scope;
- the operation;
- the old text;
- the new text;
- the commencement.

**A record's final judgement**, in this order:
1. **First round.** A record the blind auditor agreed with in every field is
   correct.
2. **Adjudication.** Otherwise, the verdict against the source decides. Under rule
   A1, a verdict faulting only a `proposed_*` field (a proposal that was corrected
   and never applied) counts as correct.
3. **Registered corrections after adjudication:**
   - the agreement rechecks' adjudicated misses (qa-1411);
   - the line-break hyphen census. It is mechanical, and is now applied to every
     stratum, not only the estimate. It finds a spurious space after a hyphen at a
     line break, a fault inside a text that the scorer, which compares only a
     text's first and last 8 words, cannot see.

**The 95.1% and 95.6% from the previous report** are this measure restricted to the
representative stratum. They split it by the identity evidence of the record's
targets:
- **index-confirmed:** every target unique in the index, 480 of 505;
- **designation-only:** at least one target before the index's coverage, 473 of
  495.

Both include the hyphen-census corrections. **They measure extraction, not
identity.** The auditor scored the instrument as the source designates it. Whether
that designation names exactly one real instrument is the separate identity
question.

## The representative population

**The population** is application-qualified records outside the 1,007
guard-development instruments: 191,745 records in 12,348 instruments.
- **The sample** has 1,000 records from 935 instruments, drawn by PPS systematic
  sampling.
- **The design is self-weighting.** Weights are 1/π from the manifest, so the
  weighted and plain proportions are equal.

| Measure | Value | 95% interval (Wilson) | 95% interval (cluster bootstrap by instrument) |
| --- | ---: | --- | --- |
| Complete-record correctness | **95.28%** (953 / 1,000) | 93.8–96.5% | 93.9–96.6% |
| **Critical error rate** | **4.52%** (45) | 3.4–6.0% | 3.3–5.9% |
| Major | 1 | | |
| Unrated | 1 | | |
| Wrong records in the population (extrapolated) | **≈ 9,040** of 191,745 | ≈ 6,800–11,900 | |

**Conservative bound.** About 92%, if the 881 remaining agreed records hid
non-hyphen misses at the recheck's 95% upper bound of 2.2%. Unchanged from the
receipt of 2026-12-15.

**Against the 2% selective-risk threshold:** not met. The critical error rate's
interval lies wholly above it.

**Domains of the representative sample:**

| Domain | Correct | Wilson | Cluster |
| --- | ---: | --- | --- |
| Accepted as proposed | 938 / 984 (95.3%) | 93.8–96.5% | 93.9–96.7% |
| Accepted after correction | 15 / 16 | 71.7–98.9% | |
| Every target index-confirmed | 480 / 505 (95.1%) | 92.8–96.6% | 93.0–97.0% |
| At least one designation-only target | 473 / 495 (95.6%) | 93.4–97.1% | 93.4–97.5% |

**The accepted-as-proposed records give the independent estimate the brief asks
for.** Nearly all application-qualified records are accepted as proposed, so that
estimate is essentially the same as the overall one.

**Errors are not concentrated by instrument.**
- 45 of 935 instruments contain an error.
- 44 of them contain one, and 1 contains three.

## The targeted strata

Reported apart; never pooled into the estimate.

| Stratum | n | Correct | Wilson | Wrong: critical / major / unrated |
| --- | ---: | ---: | --- | --- |
| Corrected dates | 300 | 289 | 93.6–97.9% | 10 / 1 / 0 |
| Rebound instruments | 200 | 176 | 82.8–91.8% | 21 / 3 / 0 |
| Newly accepted | 216 | 205 | 91.1–97.1% | 11 / 0 / 0 |
| Other carrier corrections | 4 | 0 | 0–49% | 1 / 3 / 0 |
| Incomplete groups (records) | 181 | 58 | 25.7–39.2% | 102 / 10 / 11 |
| Collateral: step-3 record correct / wrong | 200 | 50 collateral, 150 prevented | | |

**Changes from the adjudicated receipt.** The hyphen census, now run on every
stratum, adds wrong records:
- 1 each in corrected dates, rebound and newly accepted;
- 5 among the collateral step-3 records, which move from collateral to prevented.

qa-1411 adds the other rebound error.

**Reconstruction-critical:** 92 application-qualified records are wrong across all
strata (previously 81).

**Of all 219 wrong current records:**
- 122 are already refused or held, all of them in incomplete groups;
- 5 are identity-verified;
- 92 are application-qualified.

## Errors by field

Wrong current records, collateral's step-3 records excluded. A record can be wrong
in several fields, so the rows overlap.

| Category (fields) | Representative | Targeted | Critical | Major | Unrated |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Target** (address, range) | 29 | 110 | 135 | 0 | 4 |
| **Scope** (part of a unit read as the whole: mechanism M1) | 13 | 41 | 54 | 0 | 0 |
| **Payload** (old or new text) | 18 | 57 | 72 | 0 | 3 |
| **Operation** | 1 | 48 | 40 | 0 | 9 |
| **Identity** (target instrument, carrier) | 2 | 32 | 29 | 3 | 2 |
| **Date** (commencement) | 1 | 25 | 8 | 18 | 0 |

**Date errors are rare in the representative population**: 1 of 1,000. They
concentrate where the pipeline corrected a date or rebound a carrier. Most of them
are rated major, not critical.

## Corrections: repairs and introduced errors

Every corrected field of a current record, scored against the auditor's edit that
the final record matched:

| Corrected field | Corrections | Repairs (the proposal wrong, the correction right) | Introduced (the proposal right, the correction wrong) | Both wrong or undetermined |
| --- | ---: | ---: | ---: | ---: |
| Commencement | 318 | 313 | 5 | 0 |
| Target instrument (rebinding) | 207 | 201 | 1 | 5 |
| Carrier | 42 | 38 | 4 | 0 |

**The introduced errors:**
- **The 4 carrier errors, and 4 of the 5 date errors,** are the 4 "other carrier
  corrections". Each rebound a correct carrier to a wrong one, and took a wrong date
  with it.
- **The fifth date error** is qa-0251.
- **The instrument error** is qa-0484.

**Net effect.** Corrections repair 552 fields and introduce 10.

## Systematic failures by grammatical construction

Each wrong record gets one primary mechanism. The classification was independent:
the classifier saw only the taxonomy and the evidence, not the earlier hand counts.
- **Agreement with the hand classification of 2026-12-15:** on the 40 estimate
  errors, the counts per mechanism differ by two reassignments: one list case is
  coded as scope, and one operation case as identity.
- **Case-level agreement cannot be checked:** the hand classification was not
  stored per case.
- **Boundary cases:** the classifier recorded 17 as boundary cases between two
  codes, and they are listed in `mechanisms.json`.

| Mechanism | Representative | Targeted | Reconstruction-critical |
| --- | ---: | ---: | ---: |
| M1 Scope broadening: part of a unit (opening or closing words, a sentence, an annex row or part) read as the whole unit | 13 | 41 | 23 |
| M4 Line-break hyphen kept with a spurious space | 12 | 6 | 18 |
| M3 A subtitle's heading in a section's new text, or a subtitle missing as a unit | 7 | 12 | 18 |
| M2 An insertion targeted at its parent unit, at the carrier's own number, or at a bogus range end | 7 | 2 | 9 |
| M5 Long or compound designation lists | 3 | 10 | 4 |
| M8 Target instrument identity (a quoted title, a short name) | 2 | 14 | 6 |
| M11 Date | 1 | 15 | 2 |
| M10 Carrier | 1 | 4 | 5 |
| M9 Operation misread | 1 | 1 | 1 |
| M7 Unsupported designation (amendment by annex, delegated change, table) | 0 | 51 | 0 |
| M12 Text boundary | 0 | 8 | 6 |
| M6 Missing parser output | 0 | 3 | 0 |
| M13 Other (substantive rule read as an amendment, and others) | 0 | 5 | 0 |

**Four mechanisms account for 39 of the 47 representative errors (83%)**: M1, M4,
M3 and M2. They also account for 68 of the 92 reconstruction-critical records.
- Each has a concrete, testable signature.
- M4 is mechanical: the source's line structure decides it.

M7 and M6 never reach application: atomicity holds every such group.

## What source integrity does and does not address

**None of the 47 representative errors is a segmentation or source-ownership
error.**
- **A2c.5 addresses** the TV/2012/17 class (5 records corpus-wide) and the lost
  instruments, which are a coverage problem.
- **The observed 4.7% error rate** comes from the four extraction mechanisms
  above.

**On fixing them.** Fixing those four would leave about 8 of the 47 representative
errors (0.8%). That figure is only an upper bound on what fixing could achieve, not
a measurement. Any fix must be measured on a fresh independent sample.

## Sensitivity

The recheck of 60 adjudicated cases disagreed on 4:
- qa-1914 and qa-1496 were judged wrong here and right by the recheck;
- qa-0504 and qa-2099 were judged right here and wrong by the recheck.

The first adjudication stands.
- **Reversing all four** changes the targeted strata by at most 2 records each.
- **The estimate is unaffected:** none of the four is an estimate record.
