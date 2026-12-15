# A2c qualification audit: adjudicated results, before any fix, 2026-12-15

- **Implementation:** decbefe, unchanged.
- **Previous receipts:** the design (`a2c-qualification-audit-design-2026-12-15.md`)
  and the first results (`…-first-results-…`).
- **Adjudication:**
  - every disagreement, and every collateral and group record: 587 cases in
    40 packets;
  - each case read against the source, with both the record and the auditor's
    reading shown.
- **Data directory:** verdicts in `adjudication/verdict-*.json`
  (SHA-256 prefix `e126b28f2f165757`); results in `adjudicated-results.txt`.
- **Tool:** `tools/qualification_audit_adjudicated.py`.

## Disclosed rules

- **Rule A1.** A verdict that faults only a `proposed_*` field (the parser's
  proposal, which the verifier corrected and which is never applied) counts the
  record as correct. This affects three rebound records: qa-2052, qa-2060 and
  qa-2071.
- **Agreed cases.** A record the auditor agreed with in every field is counted
  correct. The blind recheck below measures how far that holds.

## Adjudication classes, 587 cases

| Class | Cases |
| --- | ---: |
| pipeline error | 348 |
| granularity only | 142 |
| notation only | 83 |
| both wrong | 8 |
| auditor error | 6 |

For a collateral record, a "pipeline error" is the step-3 record's error.
Refusing that record was right.

## Results by stratum

| Stratum | n | Correct | 95% | Wrong (critical / major) |
| --- | ---: | ---: | --- | --- |
| **estimate**: application-qualified, development instruments excluded | 1,000 | **960** | 94.6–97.1% | 38 / 1, and 1 unrated |
| corrected dates | 300 | 290 | 94.0–98.2% | 9 / 1 |
| rebound instruments | 200 | 178 | 83.9–92.6% | 19 / 3 |
| newly accepted | 216 | 206 | 91.7–97.5% | 10 / 0 |
| other carrier corrections | 4 | 0 | 0–49% | 1 / 3 |
| incomplete groups (records) | 181 | 58 | 25.7–39.2% | 102 / 10, and 11 other |
| collateral (accepted at step 3, refused now) | 200 | 55 collateral, 145 prevented | | |

- **Estimate, by instrument:**
  - the cluster bootstrap gives 94.7–97.2%;
  - 38 of 935 instruments contain an error.
- **Reconstruction-critical.** 81 application-qualified records are wrong
  across all strata: 75 critical, 5 major and 1 unrated.
- **Groups.**
  - The hold is justified for 157 of 181 group records: most records in
    incomplete groups are wrong, so atomicity prevents errors.
  - The main causes are missing parser output for long designation lists,
    then unsupported designations (amendment by annex, delegated changes).
  - Two holds come from a spurious carrier refusal of a correct sibling.

## The 40 estimate errors, by mechanism

| Mechanism | Records |
| --- | ---: |
| A change to part of a unit read as acting on the whole unit: the opening or closing words, an annex row, a sentence, part of an annex (scope broadening) | 12 |
| An inserted point or subpoint targeted at its parent unit or at the carrier's own number, or a range ending at a bogus unit | 7 |
| A new subtitle's heading carried in the section's new text, or the subtitle missing as a unit | 7 |
| A word split by a hyphen at a line break kept with a spurious space, in the old or new text | 5 |
| Long designation lists: wrong pairing, or an annex's section read as the body's | 4 |
| An instrument key taken from a quoted title | 1 |
| A whole-decree repeal read as an article | 1 |
| A re-enactment read as a repeal | 1 |
| A carrier | 1 |
| A date: the 31st day after another act's promulgation | 1 |

## Blind recheck of the adjudication

`recheck/` (seed 20261217; outputs SHA-256 prefix `8105adc349d75524`). Fresh reviewers saw
only the record and the source: no auditor reading and no verdict.

**60 adjudicated cases.** The recheck agrees with the first adjudication on 56
(93%):
- 2 records the first adjudication judged wrong, the recheck judged right
  (qa-1914, qa-1496);
- 2 it judged right, the recheck judged wrong (qa-0504, qa-2099).

**30 cases where the auditor fully agreed.** The recheck judged 2 wrong. Both
are adjudicated here:
- **qa-1618 is correct.** It is one record of a per-point split, and the
  recheck saw only that record.
- **qa-1411 is wrong.** Its new text begins with the bracketed heading
  "[A Ptk. 4:181. § (4) bekezdéséhez]", which is the subtitle-heading
  mechanism.

So 1 of 30 auditor-agreed records is wrong. **The estimate of 96.0% is an
upper bound.** At that rate, the 888 agreed records could hide about 30 more
errors, but the 95% interval on the rate, 0.6–17%, is too wide to use. A
larger blind recheck of agreed estimate records follows, registered before it
is run.

## Registered: the agreement recheck (before it is run)

- **Sample.** 150 estimate records the auditor agreed with in every field,
  drawn from 870 (the 888 less the 18 already rechecked). Seed 20261218; plan
  SHA-256 `16331b11ca75d5f1709c040e4696abe19d2e5595c31f062abcc0c359c18ccee0`.
- **Review.** Fresh reviewers see only the record and the source. The
  instructions now say that a record may be one per-target record of several.
- **Disputes.** A record they judge wrong is adjudicated against the source.
- **Use.** The adjudicated miss rate, with the 1 of 18 earlier estimate cases
  added, corrects the estimate:

      corrected = (correct among the disagreements adjudicated)
                + 888 × (1 − miss rate)

  The interval combines both binomial parts.
