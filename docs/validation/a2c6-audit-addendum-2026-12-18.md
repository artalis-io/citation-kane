# A2c.6 independent audit: addendum on the denominator and reduced adjudication

This addendum answers the review of the receipt
([a2c6-independent-audit-2026-12-18.md](a2c6-independent-audit-2026-12-18.md)).

**The registered results stand unchanged.**
- The generalisation verdict remains **Inconclusive**: upper bound 2.02% against 2%.
- The operational verdict remains **Green**.
- Both instrument-level completeness gates remain **failed**.

The receipts, the first results and all sealed digests are preserved. This addendum only adds
to them.

**CI.** The receipt's head, 9b45c4a, is green on all 13 jobs (run 50094213413).

## 1. 1,400 approved records against 1,600 audited

**The approved design** had 1,400 records:

| Stratum | Records |
| --- | ---: |
| U | 600 |
| D | 400 |
| C1 | 100 |
| C2 | 100 |
| R | 200 |

**The 200 added records.**
- **What.** Stratum **E**: records in instruments covered by an earlier audit sample, outside
  the guard set, not in C, and not themselves earlier audit cases.
- **When.** Added by the lead at a second registration, before any packet was read.
- **Why.** Without E, 36,799 application-qualified records (29.6%) had no estimate.

**Registrations.** Both are kept:

| Registration | Manifest | Registration file |
| --- | --- | --- |
| 1 | `47d46ff9…` | `0be2addac4…` |
| 2, in force | `80483586…` | `a84a69b4…` |

The second changed no file of the first.

**E's design.**

| Item | Value |
| --- | --- |
| Population | 36,104 records in 1,098 instruments |
| Sample | 200 records, PPS over instruments, one record per hit |
| Inclusion probability per record | π = 0.005540, weight 180.52 |
| Instrument inclusion probabilities | 0.033 to 1 |
| Random streams | own: `20261220/E/E`, reserves `…/reserve`, case order `20261220/records/order/E` |
| Reserves | 20, none used |

**Where E counts.**
- **Not in the independent generalisation estimate.** That estimate is U alone.
- **In the operational estimate.** E enters by its population.
- **The 695 excluded cases.** Records that were themselves earlier audit cases (X) remain
  unestimated.

**Effect of E on the operational verdict:**

| Operational estimate | Point | Bootstrap 95% |
| --- | ---: | --- |
| With E (registered) | 0.94% | 0.46–1.51% |
| Without E: U, D, C1, C2 only, 87,318 records | 1.13% | 0.54–1.81% |

Both are Green, so E does not decide the operational verdict.

## 2. Sensitivity to reduced adjudication

The third reader settled 1,608 of the matchers' disputed items. The rest were triaged under
the rule committed in 4209918 before any reader was briefed:

| Not fully read | Count | How handled |
| --- | ---: | --- |
| `recorded_wrong` items where every matched record is held | 2,875 | counted, not read |
| Visible `not_recorded` operations | 2,283 | 1-in-10 sample read (226), weight 10 |
| Inventory disagreements where every record is held | 2,612 | 1-in-10 sample read (268), weight 10 |

**What this cannot affect.** No record-level measure, and no measure of
application-qualified records: every item above concerns held records or the absence of a
record.

**What it can affect.**

| Measure | Primary | Worst case for the unread items | Effect |
| --- | ---: | ---: | --- |
| Instruction discovery | 80.2% | 69.5% | If no held `recorded_wrong` record counts as discovering its instruction |
| Operation recall | 77.1% | 64.4% | Same assumption |
| Zero-output instructions | 19.8% | 30.5% | Same assumption; the added instructions stay *visible* (a held record exists) |
| Silent zero-output instructions | 7.3% | 7.3% | Unaffected: every silent item was read |
| Inventory faithfulness | 75.8% | ≤ 76.3% at most | The pipeline was right in 14 of 268 sampled held-only disputes (Wilson upper 8.6%) |
| Visible-miss reality | 226 of 226 real | Wilson lower 98.3% | Using the lower bound moves operation recall by 0.2 points |

**How the worst case was computed.** `tools/a2c6_instrument_analyse.py` with `--worst-held`
(a held `recorded_wrong` record does not count as discovering its instruction) and
`--vis-rate=X` (the rate at which an unread visible miss is real). Neither flag changes the
default run, which reproduces `instruments-primary.json`.

**Conclusions.**
- **What holds.** The failed completeness gates and the silent-omission rate rest only on
  adjudicated items.
- **What is bounded.** Discovery and recall are bounded by what was adjudicated: discovery
  lies between 69.5% (worst case) and 80.2% (primary).
- **What does not follow.** No conclusion of the receipt depends on an unread item being
  favourable to the pipeline.
