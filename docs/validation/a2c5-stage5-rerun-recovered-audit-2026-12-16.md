# A2c.5 stage 5: the re-run and the audit of the recovered population, 2026-12-16

Stage 5 of [the A2c.5 design](../design/a2c5-source-integrity.md), as revised on stage 3's
acceptance:
- a re-run of the corpus at the stage-4 commit;
- an audit of at least 500 recovered records, stratified by recovery mechanism and by
  qualification, covering all 123 instruments;
- three outcomes, kept apart, with inclusion probabilities and population-weighted
  estimates;
- the complete qualification assessment and the remaining failure distribution.

The audit is supplementary to the representative audit. It measures the recovered
population only.

**Correction, 2026-12-17.** The group outcomes below judged only the sampled record's
group (`ids.group`). One carrier's edits can fall into several groups, one per replacement
pair for example. A carrier-wide recheck found the "missing" edits of 12 of the 17
application-qualified cases recorded in sibling groups.
- **Corrected figures:**
  - carrier complete: 370/375, 98.9% (97.5–100);
  - record and carrier: 360/375, 95.5% (93.4–97.8).
- **The 5 remaining records** are in 4 carriers and 3 instruments, with 23 missing operations.
  Two of them (rc-0025, rc-0262) are wrong records themselves.
- **The original report is unchanged.** The correction, with its evidence, is in
  [a2c6-audit-statistics-2026-12-17.md](a2c6-audit-statistics-2026-12-17.md).

## The re-run (67220f2)

`tools/ingest_corpus.py`, `view_run.py`, `corpus_run.py` without witnesses,
`identity_witness.py --v2`, then `corpus_run.py` with witnesses, into `eval/a2c5/stage5`.

| Check | Result |
| --- | --- |
| Partition digests against stage 3 | 3,206 issues, 0 differ; every ingest gate passes |
| Views | 42,215; texts as stage 2's |
| Records | 378,018; accepted 299,612; 0 failures |
| Verdicts against stage 3, record by record | 0 differ (`reconciliation-stage3-stage5.json`) |
| The stage-2 gate | wrong commencements fixed 5/5; positive controls unchanged 268/268 |
| Witness invalidation | 0 violations |

**The record file's digest differs from stage 3's**, because each record's `issue_span`
follows `cik-view/2`'s map. No verdict and no record digest changed.

## The qualification assessment

| Tier (cumulative) | Records remaining | Lost at this tier |
| --- | ---: | ---: |
| Records read | 378,018 | |
| Structural acceptance | 299,612 | 78,406 |
| Source integrity | 297,906 | 1,706 |
| Confirmed identity | 145,589 | 152,317 |
| Commencement | 143,842 | 1,747 |
| Group completeness | 140,986 | 2,856 |
| Other preconditions | **140,975** | 11 |

**The remaining failure distribution**, among the 158,637 accepted records not qualified
for application, by their full reason sets (overlaps counted apart):

| Failing | Records |
| --- | ---: |
| Confirmed identity alone | 147,399 |
| Confirmed identity and group completeness | 4,693 |
| Group completeness alone | 2,856 |
| Commencement alone | 1,580 |
| Source integrity and confirmed identity | 1,031 |
| Source integrity alone | 610 |
| Confirmed identity and commencement | 218 |
| Commencement and other preconditions | 167 |
| Source integrity, confirmed identity and group completeness | 50 |
| Source integrity and group completeness | 14 |
| Other preconditions alone | 11 |
| Other combinations | 8 |

**Identity reasons:**

| Reason | Records |
| --- | ---: |
| A target known by its designation only | 152,978 |
| A target unestablished (boundary or provenance open) | 264 |
| The own key not index-confirmed, with a designation-only target | 87 |
| A target missing from the index | 64 |
| The own key not index-confirmed | 3 |
| The own date disagreeing, with a designation-only target | 2 |

### The designation-only gap

`tools/identity_gap_profile.py` (`run/identity-gap.json`) profiles the gap.
- **The cause:** every designation-only target lies before the index's coverage. The
  corpus holds 2009 issues 179–184, 2010 issues 178–182, 2011 from issue 128, and every
  issue from 2012. None of these targets is an instrument the index should hold.

| Target period | Keys | Records |
| --- | ---: | ---: |
| 2000–2009 | 2,338 | 78,534 |
| 1990–1999 | 716 | 48,955 |
| 2010–2011 (issues the corpus does not hold) | 623 | 23,308 |
| Before 1990 | 190 | 2,270 |

**What a catalogue would recover.** Of the 153,067 records with a designation-only
target, 147,077 fail on nothing else. Confirming targets in greedy order would qualify:

| Targets confirmed | Records qualified for application |
| ---: | ---: |
| 10 | 12,694 |
| 50 | 41,470 |
| 100 | 61,899 |
| 500 | 115,955 |
| 1,000 | 134,790 |
| all 3,829 | 147,077 |

**The 2010–2011 band:** its 623 keys need no external catalogue. The gazette issues of
those years, once acquired, give their targets ordinary index confirmation.

### Reconciliation with stage 3's reduction

As in the stage-4 receipt: the net reduction of 147,331 is 147,077 records lost through
designation-only and 254 through unestablished targets, with none gained.

**The 5,647 gap to the count of 152,978:**
- 5,990 designation-only records were already held at stage 2;
- 89 carry more than one identity reason;
- 254 losses are not designation-only.

## The audit of the recovered population

### Design

`tools/recovered_audit_sample.py`, seed 20261217, `audit/manifest.json` (SHA-256
`4fea423b…`), fixed before any reading.

| Stratum (mechanism / qualified now) | Population | Instruments | Sampled |
| --- | ---: | ---: | ---: |
| Target now indexed / qualified | 839 | 68 | 200 |
| Previously concatenated / qualified | 178 | 17 | 100 |
| Previously concatenated / unqualified | 199 | 17 | 50 |
| Recovered instrument / qualified | 75 | 19 | 75 (all) |
| Recovered instrument / unqualified | 356 | 11 | 75 |
| **Total** | **1,647** | **123** | **500** |

**Allocation:**
- **Per stratum:** one record per instrument, the rest in proportion to the instrument's
  remaining records (largest remainder).
- **Within an instrument:** records drawn uniformly. Every one of the 123 instruments is
  audited, and no quota had to be expanded.
- **Weights:** each record's inclusion probability is n/N of its (stratum, instrument)
  cell, and its weight is N/n.
- **Estimates:** a Hajek ratio, with a bootstrap 95% interval that resamples instruments
  within strata (2,000 resamples).

**Blindness:**
- **Record auditors** (nine batches) read only the instrument's view, its promulgation
  date and the carrier's line and opening words.
- **Boundary auditors** (three batches) located each of the 123 instruments in its issue
  without seeing the partition's region.
- **Adjudicators** saw both readings, judged each dispute, and judged every held record's
  hold. 258 records and 5 boundaries went to them.
- **Scoring:** as fixed in advance (`tools/recovered_audit_score.py`).

### Outcomes

| Outcome | Records | Count | Weighted estimate (95%) |
| --- | --- | ---: | ---: |
| 1. Extraction correctness | all 500 | 484 (96.8%) | **96.4%** (94.7–98.0) |
| 2. Complete transformation correctness | 375 application-qualified | 363 (96.8%) | **96.1%** (93.9–98.2) |
| 2a. The instruction's group complete | 375 application-qualified | 358 (95.5%) | 96.9% (94.5–99.0) |
| 2b. Record and group both right | 375 application-qualified | 348 (92.8%) | **93.6%** (90.7–96.8) |
| 3. Withheld qualification justified | 125 unqualified | 125 (100%) | **100%** |
| Source ownership: no record's evidence outside its owner | all 500 | 500 | 100% |
| Instrument boundaries confirmed | 123 instruments | 119 | |

**By stratum (extraction correctness):**

| Stratum | Count | Weighted |
| --- | ---: | ---: |
| Target now indexed / qualified | 193/200 | 95.7% |
| Previously concatenated / qualified | 98/100 | 97.9% |
| Previously concatenated / unqualified | 49/50 | 99.0% |
| Recovered instrument / qualified | 72/75 | 96.0% |
| Recovered instrument / unqualified | 72/75 | 95.8% |

**Auditor quality:** the adjudicators found the blind auditor wrong in none of the 258
adjudicated cases. Every dispute that was not a pipeline error was notation (Arabic
against Roman act numbers, carrier forms) or granularity (one range record against one per
unit).

### What is wrong: 16 records, all critical

**Twelve are application-qualified (reconstruction-critical):**

| Class | Records | Cases |
| --- | ---: | --- |
| A line break joined with a space inside a token: an account number ("10032000-01220191- 51200002"), a hyphenated compound ("víziközmű- szolgáltató") | 6 | rc-0040, 0100, 0159, 0257, 0359, 0460 |
| A new point recorded at its section (§ 2 for § 2 4a.) | 2 | rc-0011, 0465 |
| A sentence insertion recorded as a new paragraph | 1 | rc-0472 |
| A phrase's commencement cancellation recorded for the whole paragraph | 1 | rc-0090 |
| The repeal of text parts recorded as repealing units | 1 | rc-0025 |
| A subtitle heading inside the new text | 1 | rc-0262 |

**Four more are held at identity** (designation-only targets), all with a subtitle
heading inside the new text: rc-0206, 0252, 0272, 0363. The hold kept them from
application.

**None of the 16 is a segmentation or ownership fault.** Every one is the kernel's reading
of text its own instrument holds. These classes are not specific to recovered records: the
representative audit's res-0263 is the subtitle class.

### Instructions with missing records: 17 application-qualified records

Each record is right, but its instruction makes further edits that no record carries.
- **The flag misses this.** The group is not flagged incomplete because the parser never
  recognised the missing edits, so `group_incomplete` cannot see them.
- **Typical cases:**
  - a second replacement in the same point;
  - the renumbering of a section's existing text as paragraph (1) when a paragraph is
    added;
  - a date or amount replaced elsewhere in the same provision (rc-0275, rc-0356).
- **Effect:** applying such a group applies the instruction in part.
- **Cases:** rc-0016, 0025, 0056, 0156, 0175, 0234, 0262, 0271, 0275, 0311, 0331, 0350,
  0356, 0385, 0422, 0428, 0482.
- **Held records too:** 10 held records sit in such groups. The worst case is a long repeal
  list of which one item was read (rc-0335, rc-0483: § 76 (7) repeals about 20 units and
  text parts).

### Withheld qualification

All 125 held records are held for a designation-only target, and every hold is justified.
- **Mechanical check:** every target key of every held record (129 keys) is absent from
  both the splitter's index and the verified views' index, even with case and punctuation
  normalised, and every one dates from before 2012. That is, before the index's coverage.
- **Adjudicators:** they judged each hold against the same facts.
- **Collateral:** 121 of the 125 held records are correct and wait on their targets'
  identity alone.

### Boundaries: 4 of 123 regions not exactly their instrument

| Instrument | Fault | Effect |
| --- | --- | --- |
| R/2020/PTNM/1 | Its own annex (its caption names this decree) is located as an `other` region, owned by no instrument | The decree's annex replacement (§ 2) is refused; no wrong record |
| R/2023/IM/18 | A part heading in the 2023 form ("fővárosi és **vár**megyei kormányhivatal vezetőjének …") is not recognised; its two lines end the decree's region | The lines follow the signature; no record uses them |
| TV/2009/140, TV/2009/141 | The first act's adoption footnote is printed inside the second act's first page | Each region starts and ends right; a line range cannot place the footnote |

**These are grammar gaps of the verifier.** The fixes are small: an annex caption naming
the instrument itself belongs to it, and the "vármegyei" part heading is added. Each will
go with a regression case. They are not made in this stage, so that the measured stage
stays as run.

## Obligations carried forward

- **Defects found by the audit, for the next phase** ("eliminate incorrect acceptances
  before recovering coverage"):
  - line-break joins inside tokens;
  - insertion targets recorded at the container;
  - sentence and phrase scope;
  - subtitle headings in new text;
  - instructions with unrecognised edits. Group completeness has to be measured against
    the source, not against the parser's own output.
- **The verifier's two grammar gaps.**
- **Unchanged and still reported:** the carriage-return differential and the
  comprehensive baseline audit.
- **Still held:** no merge, A2c.2b, qualification freeze or fresh reserve.

## Provenance

| File (data directory, `eval/a2c5/stage5/`) | SHA-256 |
| --- | --- |
| `ingest/partitions.jsonl` | `420678eb035c0ae9a91a050e66710f78ba4d5785d9f865bc2f10db63b753089d` |
| `run/records.jsonl` | `0fc0d8f7a3e1f18e8c1adf89d31fddd6a85335af62f04cc642ef2ee68f9d9042` |
| `run/waterfall.json` | `e0a50d48c193dc4fb9689d76ac902a2b8447e1e686659d2ce91434602bf6e3b0` |
| `run/identity-gap.json` | `c28afaad3a76b858344811cfda115b04942534bb97aa5699bc96efc1ac94e029` |
| `reconciliation.json` (stage 2 against stage 5) | `ba49331a81388550c113629b5c79839fbd458d295341582ac9f768b592644a8d` |
| `witness-invalidation.json` | `1931c8d0b4bd6e0af9fc43ca55e368ed873a80cd844a1d37994cc63f294637c6` |
| `audit/manifest.json` | `4fea423bd9824eee2848071cbdef7cd95c94deeb9d55e0f12318e7034eb55b5e` |
| `audit/report.json` | `0b0f42ae84849fdfa82edcadc15388ae6da2e02ee88d51074e0afa81aa28d499` |

**Produced at 67220f2:**

```
tools/ingest_corpus.py --out eval/a2c5/stage5/ingest
tools/view_run.py --out …/views
tools/corpus_run.py --dump build/amend-dump --regions --data …/views --out …/run-nowit
tools/identity_witness.py --run …/run-nowit --data …/views --out …/witness --v2 …/ingest/partitions.jsonl
tools/corpus_run.py --dump build/amend-dump --regions --data …/views --witnesses …/witness --out …/run
tools/qualification_waterfall.py --run …/run --inventory eval/a2c5/stage2/run/coverage-inventory.json
tools/qualification_reconcile.py --before eval/a2c5/stage2/run --after …/run
tools/identity_gap_profile.py --run …/run
tools/witness_invalidation.py --views …/views --witness …/witness --v1 eval/a2c5/stage2/witness
tools/recovered_audit_sample.py --inventory eval/a2c5/stage2/run/coverage-inventory.json \
    --run …/run --views …/views --out …/audit
tools/recovered_audit_score.py prepare …/audit      # after the blind answers
tools/recovered_audit_score.py report …/audit       # after the verdicts
```
