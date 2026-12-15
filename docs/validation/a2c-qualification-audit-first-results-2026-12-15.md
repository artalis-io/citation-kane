# A2c qualification audit: first results, before adjudication, 2026-12-15

Preserved unchanged, before any disagreement was adjudicated and before any fix.

- **Implementation:** decbefe.
- **Design:** `a2c-qualification-audit-design-2026-12-15.md` (manifest SHA-256 `fdd7a34a…`), with amendment 1.
- **Scorer:** `tools/qualification_audit_score.py` at 3a79cc6.
- **Answers:** 2,100 cases in 35 blind batches. The SHA-256 of the concatenated answer files is
  `2f4ae9d1b88875fd2c4741d43aba5d3355eb27e594fd62d9c50bdf0e74233755`.

**These are disagreements between the auditor and the pipeline, not errors.**
Each disagreement is adjudicated against the source next, since either side may be wrong.

## Estimate: application-qualified, development instruments excluded

1,000 records from 935 instruments.

| Field | Agreeing |
| --- | ---: |
| carrier | 999 |
| instrument | 999 |
| target (with scope) | 957 |
| operation | 999 |
| old text | 999 |
| new text | 933 |
| commencement | 997 |
| **complete record** | **888** |

- **Complete-record agreement:** 88.8%.
  - Wilson 95% interval: 86.7–90.6%.
  - Cluster bootstrap by instrument: 86.8–90.7%.
- **Instruments with any disagreement:** 110 of 935.

## Targeted strata (reported apart)

| Stratum | n | Complete agreement | 95% | Main disagreeing fields |
| --- | ---: | ---: | --- | --- |
| corrected dates | 300 | 278 | 89.2–95.1% | target 10, new text 10 |
| rebound | 200 | 162 | 75.0–85.8% | target 27, new text 12 |
| newly accepted | 216 | 185 | 80.4–89.7% | new text 16, target 8, commencement 8 |
| carrier corrections (other) | 4 | 0 | 0–49% | carrier 4, commencement 4 |
| groups (150 groups, 181 records) | 181 | 46 | 19.6–32.2% | target 94, operation 49 |
| collateral (step-3 records now refused) | 200 | 51 | 20.0–32.0% | operation 100, new text 81, target 64 |

- **Groups:** 21 of 150 match the auditor exactly.
- **Collateral:**
  - 51 refused records agree with the auditor in every field: candidate
    collateral refusals.
  - 149 disagree: their refusal plausibly prevented an error.
- **Application-qualified records with any disagreement:** 193, candidate
  reconstruction-critical defects. The per-case list is in the data
  directory's `first-results.txt`.
