# A2c.6 independent audit: receipt, 2026-12-18

**What was audited.** The frozen snapshot is 66fd684 under policy `cik-qualify/3`, with
124,117 application-qualified records. The binary is byte-identical at the signed head
0d28e0e, whose CI was green on all 13 jobs (run 50044487713). The audit followed the
[pre-registration](../design/a2c6-audit-preregistration.md). The
[execution log](a2c6-audit-execution-log.md) records every seal, digest and deviation.

**The decision rule.**
- **Green:** the weighted critical-error estimate is ≤ 2% and its upper 95% bound is ≤ 2%.
- **Inconclusive:** the point estimate is ≤ 2% but the upper bound is above 2%.
- **Failed:** the point estimate is above 2%.

The 2% threshold is an intermediate engineering objective. **Meeting it does not establish
reliable automatic reconstruction**, and nothing below claims that.

## 1. Results at a glance

| Question | Result |
| --- | --- |
| Record correctness, **independent generalisation** (U, 600 records) | **Inconclusive.** 1.17% critical, cluster-bootstrap 95% (0.33%, **2.02%**), Wilson (0.57%, 2.39%) |
| Record correctness, **operational** (U, D, E, C; 99.4% of the application population) | **Green.** 0.94% critical, 95% (0.46%, 1.51%), Wilson unweighted (0.87%, 2.11%) |
| Instruction discovery (representative 120 views) | 80.2% of instructions have at least one record, 95% (70.7%, 89.1%). U 69.3%, D 96.5% |
| Instructions with no record and no uncovered-formula flag (*silent*) | 7.3% of instructions, 95% (1.2%, 16.5%). U 11.4%, D 1.1% |
| Inventory faithfulness (C4, gate ≥ 95%) | **Failed:** 75.8%, 95% (67.6%, 82.7%) |
| Account precision | 95.8%, 95% (86.8%, 99.9%) |

The audit has passed for applied records operationally. It has **not** shown that the
generalisation stratum meets 2%, and it has **not** shown that the system finds every
instruction or knows which ones it missed.

## 2. Record level (1,600 records, sealed before reading)

**Method.**
- 64 blind auditors each read one batch of 25 records, in seeded random order. The sources
  were the view and the issue PDF.
- Answers were sealed on arrival. `records-first-results.sha256` is `0179f3b5…`, committed in
  19cfcd6 before any answer was read.
- `tools/a2c6_audit_analyse.py` ran once on the sealed files. Its output,
  `analysis/records-primary.json` (`06049df6…`), was sealed before any failure was read.
- All 1,600 answers were usable: none missing, none malformed, none internally inconsistent,
  and no unopenable source. No reserve was used.

**A critical error** is any of these:
- a wrong field that changes the applied law (instrument, target, scope, sentences, operation
  or a text field);
- an incomplete instruction;
- a wrong payload.

`undetermined` counts as an error.

| Stratum | n | Critical | Estimate | Bootstrap 95% |
| --- | ---: | ---: | ---: | --- |
| U untouched | 600 | 7 | 1.17% | 0.33–2.02% |
| D development | 400 | 4 | 1.00% | 0.23–2.09% |
| E earlier-audited instruments | 200 | 1 | 0.50% | 0.00–1.55% |
| C1 payload repaired | 100 | 6 | 6.00% | 2.00–11.00% |
| C2 other changed | 100 | 1 | 1.00% | 0.00–3.09% |
| **Operational, weighted** | 1,400 | 19 | **0.94%** | **0.46–1.51%** |

**Reported separately, operational and weighted:**
- record correctness (the record itself): 0.79%;
- instruction incomplete: 0.94%;
- payload wrong: 0.43%;
- major (commencement only): 0.00%.

**C1 is the weakest stratum.** Records whose payload was normalised are critical at 6%
(3.3% for C without the earlier audit cases).

**Sensitivity.**
- Excluding the 6 undetermined records changes neither decision.
- The manifest flags 36 sampled records as earlier audit cases, against 35 in the
  pre-registration text. C without them is 3.3%.

**What the 19 operational failures are.** These are the first results, read after sealing.

| Mechanism | Cases | Example |
| --- | ---: | --- |
| A superscript or subscript in the payload (m², m³, CO₂) becomes "m2 " with an inserted space at the text layer's line break | 8 (6 in C1) | a6r-0482, 0494, 0659, 0821, 0827, 0903, 1013, 1359 |
| A scope qualifier ("nyitó/záró szövegrész") that belongs only to the last of several listed locations is applied to every location | 5 | a6r-0232, 0608, 0973, 1265, 1486 |
| Target structure: a subpoint loses its intermediate level; (1a)/(1b) is inconsistent in the source; a point is merged with closing words | 3 | a6r-0389, 0553, 0886 |
| Single defects: a leading space dropped; truncation at an inner quotation mark; replace-plus-insert recorded as INSERT | 3 | a6r-0558, 1318, 0057 |

**R, records newly held by policy 3.** A hold is *justified* when the held record really had
a critical error. The rest are collateral holds of correct records.

| Reason held | n | Justified |
| --- | ---: | ---: |
| payload join | 15 | 100% |
| semantics | 31 | 54.8% |
| inventory surplus | 15 | 60.0% |
| inventory missing | 71 | 49.3% |
| instruction | 15 | 26.7% |
| payload repair | 17 | 17.6% |
| inventory unresolved | 36 | 5.6% |
| **All R, weighted** | 200 | **39.1%** (32.3–45.7%) |

So about 61% of what policy 3 newly withholds is correct. The inventory-unresolved hold is
almost entirely collateral.

## 3. Instrument level (180 views, source-first)

**Enumeration.**
- 61 instrument auditors read each view from the source alone. None of them saw a record
  packet.
- The answers were sealed: 189 files, `instruments-first-results.sha256` `9945c3a2…`.

**Two deviations, recorded in the log.**
- **Re-enumeration.** Three packets were re-enumerated under a rule fixed in advance, because
  their first auditor could not have read the whole view: I-130, I-159, I-068.
- **Split views.** Five very long views were split by line range.

**Matching and third reading.**
- 62 fresh matchers set each enumeration against every record and uncovered formula of the
  view, with multiplicity.
- Under a triage rule committed before any reader was briefed (4209918), 1,608 disputed items
  went to 43 fresh third readers. They decided from the PDF, and every item was decided.

**The analysis.**
- `tools/a2c6_instrument_analyse.py`, run once; output `analysis/instruments-primary.json`
  (`787eccdd…`).
- Hajek ratio estimators; cluster bootstrap over views within U and D, 2,000 replicates,
  seed 20261221.

**What the third readers found.**

| Item kind | Read | Real or right |
| --- | ---: | --- |
| Silent misses (auditor lists it; pipeline has no record and no formula flag) | 613 | 605 real, 3 partly, 5 not real |
| Visible misses, 1-in-10 sample | 226 | 226 real |
| Pipeline-only records | 279 | 176 not real, 102 duplicates, 1 real. All are held (refused, plus 1 structurally verified); **no application-qualified surplus record** |
| Wrong-looking application-qualified records | 17 | **13 wrong**, 4 right |
| Inventory disagreements | 432 | auditor's count right in 400, pipeline's in 28, neither in 4 |
| Uncovered formulas outside the enumeration | 41 | all 41 not an instruction |

**The 13 wrong application-qualified records are the operational failures again.**
- Ten are the scope-qualifier mechanism: a6i-052 ×3, 067 ×6, 074, 133.
- One is "bevezető rendelkezés" read as no scope: 170.
- One is a payload defect: 058.

The record level and the instrument level found the same defect independently. It is
systematic, not incidental.

**Representative measures, weighted.**

| Measure | Estimate | 95% | U | D |
| --- | ---: | --- | ---: | ---: |
| Instruction discovery | 80.2% | 70.7–89.1% | 69.3% | 96.5% |
| Operation recall | 77.1% | 67.2–86.6% | 65.6% | 91.9% |
| Zero-output instructions | 19.8% | 10.9–29.3% | 30.7% | 3.5% |
| Silent zero-output instructions | 7.3% | 1.2–16.5% | 11.4% | 1.1% |
| Inventory faithfulness (C4) | **75.8%** | 67.6–82.7% | 68.8% | 84.3% |
| Account precision | 95.8% | 86.8–99.9% | 95.7% | 96.9% |

Per view, that is about 3.1 zero-output instructions, 1.1 of them silent.

**Where the misses are.**
- **By construction:**
  - 371 of the 605 silent misses are annex-carried annex-division changes;
  - 87 are table changes;
  - 94 are ordinary;
  - 20 are resolution points;
  - 12 are second-order.
- **By view.** The misses are concentrated: R/2018/KORM/70 has 124, R/2012/NFM/23 121,
  R/2023/BM/34 49.
- **Instrument-level visibility.** Every silent miss is in an instrument with some record or
  some uncovered formula, so the *instrument* is visible.
- **Instruction-level visibility.** 99 silent misses lie in views whose formula account is
  fully covered. There, nothing marks the missed instruction.

**Targeted 60 views.** These are reported per construction, unweighted, and never pooled
with the figures above.

| Construction | Views | Discovery | Silent zero-output |
| --- | ---: | ---: | ---: |
| renumbering | 9 | 95.0% | 0% |
| annex division | 9 | 92.8% | 0% |
| other | 8 | 85.7% | 14.3% |
| annex carriage | 9 | 76.1% | 0.5% |
| table | 8 | 60.5% | 7.0% |
| second order | 9 | 48.3% | 3.4% |
| resolution | 8 | 0% | 16.7% |

## 4. What this establishes, and what it does not

**Established.**
- **Applied records, operationally.** The application-qualified population meets the
  intermediate 2% objective: 0.94%, upper bound 1.51%.
- **Surplus records.** None of the pipeline's surplus records is application-qualified.
- **The account.** The uncovered-formula account is precise: 95.8%, and none of the 41 extra
  formulas was an instruction.

**Not established.**
1. **Generalisation.** The U stratum's upper bound is 2.02%, so the independent
   generalisation result is **Inconclusive**, not Green.
2. **Completeness of reconstruction.** One instruction in five in a typical sampled view has
   no record. In U it is nearly one in three.
3. **Visibility.** About 7% of instructions (11% in U) leave **no trace at all**: no record,
   no formula flag. This breaks the requirement that "unresolved potentially relevant
   instructions must remain visible to downstream reconstruction" at the instruction level.
   It holds only at the instrument level.
4. **The inventory.** It is not faithful enough to be the completeness oracle: 75.8% against
   a 95% gate. The auditor's count was right in 400 of 432 disputes. The pipeline's
   obligation reading under-counts multi-location and multi-unit instructions.

**Engineering consequences, for review; nothing has been changed.**
- the scope-qualifier distribution rule;
- superscript and subscript joins;
- annex-carried annex-division and table instructions;
- instruction-level visibility of unrecognised amendment wording;
- the inventory's obligation count.

The 2% figure says the records that are applied are rarely wrong. It says nothing about the
instructions that never became records.
