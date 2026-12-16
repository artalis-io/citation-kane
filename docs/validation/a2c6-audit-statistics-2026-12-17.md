# A2c audits: denominators, weights, critical error rates and carrier completeness, 2026-12-17

This receipt publishes the figures behind both audits in one place, on the current
qualification policy:
- the comprehensive baseline audit;
- the stage-5 audit of the recovered population.

It adds two measurements made on preserved evidence:
- **Carrier completeness of the representative sample.** The baseline audit never judged it.
- **A carrier-wide recheck.** It corrects the stage-5 group outcome.

**Preserved.** Signed 151043f, the baseline (`a2c-baseline-2026-12-16`) and the stage-5
audit directory are unchanged. Stage 5's `audit/report.json` keeps its digest `0b0f42ae…`,
and the corrected outcome is written beside it, not over it.

## 1. What is measured

| Outcome | Meaning |
| --- | --- |
| **Record correct** (extraction) | Every scored field of the record agrees with an independent reading of the source: carrier, target instrument, target address and scope, operation, old text, new text, commencement |
| **Carrier complete** | The records of the record's carrier, **across all its groups**, carry every change the provision makes, and nothing it does not |
| **Record and carrier** | Both. This is what application needs: applying a correct record whose instruction is half-recorded applies the instruction in part |
| **Critical error rate** | 1 − record-and-carrier, among application-qualified records. Every wrong record in the application population is critical (target, scope, operation or text) except one major (date) and one unrated |

**Why "carrier" and not "group".** The kernel's group (`ids.group`) is narrower than an
instruction: one carrier's edits can fall into several groups, one per replacement pair for
example.

**This changes the stage-5 finding.** The stage-5 adjudication judged only the sampled
record's group. Of the 27 groups it found incomplete:
- 14 had sibling groups;
- the recheck (§ 4) found every missing edit of 12 of them in a sibling group;
- 2 stayed incomplete (rc-0335, rc-0483), both held.

**The design issue behind it.** `group_incomplete` sees only its own group, so the atomicity
unit is too small. In every rechecked carrier the sibling groups were all at the same level,
so no partial application was observed, but nothing prevents one. See design § 5.

## 2. Populations

| Population | Records | Instruments | Audited by | Sample |
| --- | ---: | ---: | --- | ---: |
| Baseline application-qualified, outside the 1,007 guard-development instruments ("the frame") | 191,745 | 12,348 | comprehensive audit, representative stratum | 1,000 records, 935 instruments |
| …of which still application-qualified under policy 2 (stage 5) | **96,261** | | domain of the same sample | 499 |
| Recovered by A2c.5 (stage 2 inventory) | 1,647 (1,092 application-qualified, 555 not) | 123 | stage-5 audit | 500 (375 / 125) |
| **Current application population (stage 5)** | **140,975** | | | |
| …in the frame | 96,261 (68.3%) | | representative domain | 499 |
| …recovered | 1,092 (0.8%) | | stage 5 | 375 |
| …in the guard-development instruments | **43,622 (30.9%)** | 1,007 | **none** | 0 |

**Nearly a third of the current application population has no unbiased estimate.** The
guard-development instruments were excluded from the representative frame because the
pipeline was developed on them. Their error rate is plausibly lower than the frame's, but it
is unmeasured. A fresh representative audit must include them (design § 10).

## 3. Designs and weights

**Representative stratum** (`tools/qualification_audit_sample.py`, manifest digest
`fdd7a34a…`):
- PPS systematic sampling of instruments, then one record uniformly within each sampled
  instrument.
- Inclusion probabilities range from 0.00310 to 0.00939 (median 0.00522), so the weights 1/π
  range from 106.5 to 323.0.
- The weighted (Hajek) and plain proportions agree to within 0.0004 on every outcome below.
  The plain ones are reported.
- Intervals: Wilson, and a bootstrap that resamples instruments (2,000 replicates).

**Stage 5** (`tools/recovered_audit_sample.py`, manifest digest `4fea423b…`):
- Stratified by recovery mechanism × qualified, and every instrument is sampled.
- Within a (stratum, instrument) cell, records are drawn uniformly. π = n/N for the cell, and
  the weight is N/n.

| Stratum | Population | Sample | Weights (min–max) | Sum of weights |
| --- | ---: | ---: | --- | ---: |
| Target now indexed / qualified | 839 | 200 | 1.00–5.62 | 839 |
| Previously concatenated / qualified | 178 | 100 | 1.00–2.00 | 178 |
| Previously concatenated / unqualified | 199 | 50 | 1.00–5.00 | 199 |
| Recovered instrument / qualified | 75 | 75 | 1.00 | 75 |
| Recovered instrument / unqualified | 356 | 75 | 2.00–5.20 | 356 |

Stage-5 estimates are Hajek ratios. The bootstrap resamples instruments within strata (2,000
replicates).

## 4. The carrier-wide group recheck

**The representative sample (new).** A record went to adjudication when the blind auditor's
edit count for its carrier differed from the record's group size, the rule stage 5 used.
- **Candidates:** 120 of 1,000. They were registered before adjudication: `candidates.json`
  `61eca1b3…`, `INSTRUCTIONS.md` `c109f76a…`.
- **First adjudication, group only:** 64 granularity differences, 52 with missing edits,
  3 with missing and spurious records, 1 spurious only.

**The recheck.** It covers every carrier that had several groups and was found incomplete:
54 cases, 40 from the representative sample and 14 from stage 5. Its inputs were registered
first: `cases.json` `a65165a1…`. The adjudicators saw all the carrier's records, with their
groups and levels.
- Complete across groups: 50.
- Still incomplete: 4. These are qa-0031 and qa-0120, and the held rc-0335 and rc-0483.
- Partial application risk: none.

| Representative sample | Count | Proportion | Wilson 95% | Cluster 95% |
| --- | ---: | ---: | --- | --- |
| Record correct | 953 / 1,000 | 95.3% | 93.8–96.5% | 93.8–96.6% |
| Carrier complete | 982 / 1,000 | 98.2% | 97.2–98.9% | 97.4–99.0% |
| **Record and carrier** | **941 / 1,000** | **94.1%** | 92.5–95.4% | 92.5–95.6% |

| Domain still application-qualified under policy 2 (96,261 records) | Count | Proportion | Wilson 95% | Cluster 95% |
| --- | ---: | ---: | --- | --- |
| Record correct | 474 / 499 | 95.0% | 92.7–96.6% | 93.1–96.8% |
| Carrier complete | 492 / 499 | 98.6% | 97.1–99.3% | 97.6–99.6% |
| **Record and carrier** | **469 / 499** | **94.0%** | 91.6–95.8% | 91.8–96.0% |

**Policy 2 did not raise correctness in the frame.** Stage 3's strict identity removed
records for identity, not for extraction errors: 95.3% before, 95.0% after.

**Incomplete carriers in the representative sample:** 18 records, in 18 instruments, with 68
missing operations.

| Mechanism | Records |
| --- | ---: |
| G2: one edit at a list of locations, not every location recorded | 6 |
| G4: a subtitle inserted with its section, not recorded as its own unit | 4 |
| G5: a repeal list, items not recorded or mis-recorded | 3 |
| G1: several edits in one point, not all recorded (including qa-0120, where extraction stops after the eighth of 21 pairs) | 3 |
| G6: other (whole-instrument repeals misparsed; a record over a whole annex beside the two located ones) | 2 |

## 5. Stage 5, corrected

| Outcome | Records | Count | Weighted estimate (95%) | As reported 2026-12-16 |
| --- | --- | ---: | --- | --- |
| Extraction correctness | all 500 | 484 | 96.4% (94.7–98.0) | unchanged |
| Application record correct | 375 | 363 | 96.1% (93.9–98.2) | unchanged |
| Carrier complete | 375 | **370** | **98.9% (97.5–100)** | group: 358, 96.9% |
| **Record and carrier** | 375 | **360** | **95.5% (93.4–97.8)** | 348, 93.6% |
| Withheld justified | 125 | 125 | 100% | unchanged |

**A correction to the stage-5 receipt and my report of it.** They said 17
application-qualified records were correct records in instructions with unrecorded edits.
That is wrong on two counts:
- **12 of the 17 are complete:** their carrier's other edits are recorded in sibling groups.
- **Of the 5 that remain** (rc-0025, rc-0056, rc-0156, rc-0262, rc-0271), 2 are themselves
  wrong records: rc-0025 (a phrase repeal recorded as a whole-instrument repeal) and rc-0262
  (a subtitle in the new text).

The 5 are in 4 carriers and 3 instruments, with **23 missing operations**. Held records:
- 8 more carriers, in 4 instruments (9 records), have 23 missing operations.
- rc-0227 is not incomplete: it is a payload fault in a complete carrier.

The stage-5 receipt carries a correction note pointing here.

## 6. The current application population

| Part | Records | Record correct | Record and carrier | Source |
| --- | ---: | --- | --- | --- |
| Frame, still qualified | 96,261 | 95.0% (93.1–96.8) | 94.0% (91.8–96.0) | representative domain |
| Recovered | 1,092 | 96.1% (93.9–98.2) | 95.5% (93.4–97.8) | stage 5, corrected |
| **Audited part** | **97,353** | **95.0%** | **94.0%** | combined by population size |
| Guard-development instruments | 43,622 | — | — | not audited |

**The critical error rate of the audited application population is about 6.0%** (cluster
interval of the dominant part, 4.0–8.2%), against the 2% threshold. Roughly:

| Source of error | Share of records |
| --- | ---: |
| Wrong records | 5.0% |
| Correct records in incomplete carriers | 1.0% |

## 7. Representative errors by mechanism (unchanged, for reference)

These are the 47 wrong representative records of the comprehensive audit, by primary
mechanism.

| Mechanism | Records |
| --- | ---: |
| M1: scope broadening | 13 |
| M4: line-break hyphen with a spurious space | 12 |
| M2: insertion at its container | 7 |
| M3: subtitle heading in new text | 7 |
| M5: long or compound lists | 3 |
| M8: target identity | 2 |
| M10: carrier | 1 |
| M11: date | 1 |
| M9: operation misread | 1 |

The four leading mechanisms account for 39 of the 47. None of the 47 is a segmentation or
ownership fault.

## Provenance

| File (data directory, `eval/`) | SHA-256 |
| --- | --- |
| `a2c6/group-retro/candidates.json` | `61eca1b3601d0746a1a49112dd6717dac14aacaf08ace40f3ebe1a17ce223784` |
| `a2c6/group-retro/report.json` | `2c3cd4c7d7beef59be8fd32cc26e8c1bdefacf96b5cf97aabf6c11375e837c9e` |
| `a2c6/group-recheck/cases.json` | `a65165a16e5e3e360f081999e67e07cfedb5211152e3ed6efeff9fe58e52b4f4` |
| `a2c6/group-recheck/verdict-01.json` | `2d4c3a218fb1dea6634854503eb3e25975bbfe0e231a0cf1650544a33ad9837b` |
| `a2c6/group-recheck/verdict-02.json` | `cb6ba493b7d71e80c543c80591e508a82a76a139a31d64e42574527e844de41c` |
| `a2c6/group-recheck/verdict-03.json` | `026c5f281464ccd08cbbf1ea1ac4a433bf77af21c31b2866d8d635a95badd72d` |
| `a2c6/stage5-corrected/report.json` | `8cf586457808324276d8e27cd692611c16203ac14d9c61b00a48ff592cb14df6` |
| `a2c5/stage5/audit/report.json` (unchanged) | `0b0f42ae84849fdfa82edcadc15388ae6da2e02ee88d51074e0afa81aa28d499` |

**Produced by:**

```
tools/group_completeness_retro.py prepare --audit eval/a2c-audit/qualification --out eval/a2c6/group-retro
tools/group_completeness_retro.py report --audit … --out … --current eval/a2c5/stage5/run \
    --full eval/a2c5/audit-full/cases.json --stage5 eval/a2c5/stage5/audit \
    --stage5-report eval/a2c6/stage5-corrected/report.json --recheck eval/a2c6/group-recheck
tools/recovered_audit_score.py report eval/a2c5/stage5/audit --recheck eval/a2c6/group-recheck \
    --out eval/a2c6/stage5-corrected/report.json
```

The group adjudication and recheck verdicts are in `eval/a2c6/group-retro/verdict-*.json` and
`eval/a2c6/group-recheck/verdict-*.json`.
