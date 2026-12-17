# A2c.6 independent audit: proposed design and freeze, 2026-12-18

Status: **proposed, for approval.** Nothing in this note has been sampled or read. The audit
is designed before any reading, as the baseline and stage-5 audits were. Its sample is drawn
only after the freeze below is approved and recorded.

**Why a new audit.** Every estimate so far has a blind spot or a bias:
- **The unaudited 31%.** The 1,007 guard-development instruments were excluded from the
  representative frame because the pipeline was developed on them. Their 43,622 records (31%
  of stage 5's application population) have no unbiased estimate.
- **Bias in the A2c.6 rules.** The rules were built from the audited failures. Their
  retrospective score on the audited samples
  ([development qualification](../validation/a2c6-development-qualification-2026-12-18.md)
  § 6) is biased in their favour.
- **Omissions no record sample can see.** Record-based sampling cannot measure an instruction
  that produced no record.

## 1. What is frozen

The audit judges exactly one configuration. The freeze record (`eval/a2c6/freeze/`, data
directory) holds:

| Item | Identity |
| --- | --- |
| Commit | the signed head the development qualification ran on, with green CI on that exact commit |
| Qualification policy | `cik-qualify/3` |
| Partitions | `eval/a2c6/devq/ingest/partitions.jsonl`, SHA-256 |
| Views index | `eval/a2c6/devq/views/mk/instruments/index.jsonl`, SHA-256 |
| Lexicon | `eval/a2c6/devq/lexicon.txt` (`cik-lexicon/1`), SHA-256 and its inputs digest |
| Witnesses | `eval/a2c6/devq/witness/index.sha256` and the partition digests |
| Run | `eval/a2c6/devq/run/records.jsonl`, SHA-256 |
| Sampling manifest | written by the sampler before any reading, with its seed |

After the freeze, nothing changes the frozen run: no rule, no lexicon entry, no witness. A
change needs a new freeze and a new audit.

## 2. Populations and estimates

Three populations, each its own stratum:

| Stratum | What it is | Purpose |
| --- | --- | --- |
| **U, untouched** | Application-qualified records in instruments outside the 1,007 guard-development instruments and outside every earlier audit sample | Generalisation: the rules on text they were not developed on |
| **D, development** | Application-qualified records in the 1,007 guard-development instruments | The deployed corpus's own correctness, never measured until now |
| **C, corrected** | Records whose verdict A2c.5 recovery or A2c.6 changed: recovered, payload repaired (`VERIFIED_NORMALISATION`) and newly qualified | Regression and correction risk |

**Two estimates are reported:**
- the **independent generalisation estimate**, from U alone;
- the **population-weighted operational estimate**, combining U, D and C by their population
  sizes.

Each comes with Hajek point estimates and intervals from a bootstrap over instruments within
strata (2,000 replicates). Wilson intervals are given beside them for reference.

**Design.** Instruments are sampled with PPS within each stratum, then one record uniformly
within each instrument, as in the representative stratum of the baseline audit.

**Proposed sizes:**

| Stratum | Records | Approximate half-width at 2% |
| --- | ---: | --- |
| U | 600 | ±1.2 points |
| D | 400 | ±1.4 points |
| C | 200 (100 payload-repaired, 100 other) | ±2.0 points |

**A fourth stratum, R (refused by A2c.6): 200 records**, drawn from the records that
`Q_PRE_PAYLOAD_JOIN`, `Q_PRE_SEMANTICS` or `Q_PRE_INV_*` held, stratified by reason. Each
asks whether the hold was justified, as stage 5 asked for holds. It measures collateral
precision, not correctness.

## 3. Outcomes scored, record-based

Every sampled record is scored, from the start, on:
1. **Record correctness:** every field, with payload texts compared in full, not by their first
   and last eight words.
2. **Instruction completeness:** the carrier's records, across every group, carry every change
   the provision makes, and nothing else. Adjudication sees all the carrier's records.
3. **Payload provenance:** the rendered payload is the source's wording; every hyphen and
   space decision is checked against the page image or PDF.

**Critical error:** a failure of 1, a failure of 2, or a wrong payload under 3.

## 4. The instrument-level enumeration audit (new)

The audit in § 3 cannot see an instruction the parser missed. This one can.

- **Sample:** 120 instruments, drawn by PPS on size from U and D (60 each), among instruments
  holding at least one amendment formula.
- **Blind, source-first:** the auditor receives the complete source instrument (its view and
  the page images) and **no extracted records**. The auditor enumerates every amendment
  instruction and every operation it requires: operation, location, words.
- **Matched afterwards:** a second step matches the enumeration to the frozen run's records and
  inventory, with multiplicity. Disagreements are adjudicated by a third reader.

**Reported:**

| Quantity | Meaning |
| --- | --- |
| Instruction recall | Instructions the source holds that have a record |
| Operation recall | Operations the source requires that have a record |
| Zero-output instructions | Instructions with no record at all, per instrument and per 1,000 instructions |
| Inventory faithfulness (C4) | Agreement of the independent inventory's obligations with the auditor's enumeration, per construction |
| Instrument-account precision | Of the formulas the account calls uncovered, how many are real instructions |

All are reported with cluster intervals over instruments.

## 5. Gates the audit decides

| Gate | Threshold | Basis |
| --- | --- | --- |
| Critical error rate, U | upper 95% bound ≤ 2% | intermediate engineering gate (review of 2026-12-17) |
| Critical error rate, operational | upper 95% bound ≤ 2% | as above |
| Zero-output instructions, applied instruments | reported; no gate yet | first measurement |
| Inventory faithfulness | ≥ 95% obligation agreement | design § 5 C4 |

**2% is an intermediate engineering gate, not the target.** At 137,000 records, even 1% is
about 1,400 wrong transformations.

**A failed gate** returns the work to engineering. It does not lead to a relaxed rule or a
higher threshold.

## 6. What stays out of scope

- No merge, A2c.2b, qualification freeze or fresh reserve. This freeze fixes an audit target;
  it is not the qualification freeze.
- No A3. The experimental reconstruction of the Mt. follows the audit if approved, with no
  authoritative output.
- The source-acquisition restrictions are unchanged.
