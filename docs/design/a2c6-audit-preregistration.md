# A2c.6 independent audit: pre-registration, 2026-12-18

Status: **registered (second registration, stratum E added by the lead); nothing read.** This note fixes the A2c.6 independent audit before any
sampled record or instrument is read. It implements the approved
[proposal](a2c6-independent-audit-proposal.md) with the reviewer's amendments. The sample was
drawn by `tools/a2c6_audit_sample.py` (Python standard library) on 2026-12-17, machine date.
The person who designed and drew it read no sampled record's source text and adjudicates
nothing.

**What this audit can and cannot establish.** The 2% thresholds below are an **intermediate
engineering objective**. Meeting them does not establish reliable automatic reconstruction:
at 124,117 application-qualified records, even 1% is about 1,200 wrong transformations.
A failed or inconclusive result returns the work to engineering. It never leads to a relaxed
rule, a higher threshold or a re-drawn sample.

## 1. The frozen configuration

Everything is in the data directory (`~/artalis.io/data/citation-kane`, `eval/` below).
The freeze record `eval/a2c6/audit/freeze.json` holds each input's path, size and SHA-256.
The sampler re-hashes every input on every run and refuses to draw if any differs.

**Freeze record SHA-256:** `817bfd889ed72a0ca4fe684b93b78ee0682621e8bd9aa9f040a3168c9f810399`

| Item | File | SHA-256 |
| --- | --- | --- |
| Commit | `a2c6/final/commit.txt`: 66fd6842072e789d87632eeef359c47138c1928a (signed, A2c.6 stage 4) | `252d7b5f…` |
| Policy | `cik-qualify/3`, with the issues' repair maps (`run.json`) | — |
| Run | `a2c6/final/run/records.jsonl`: 378,018 records, **124,117 application-qualified** | `147327e9f5128c3996b9471802ea31112824c4b1c8903dcae934c8f152b76ac9` |
| Run summary | `a2c6/final/run/run.json` (amend-dump `3c44736e…`) | `d0ed8df5…` |
| Witnesses | `a2c6/final/witness/index.sha256` (index digest `bb959d8f…`); `partitions.txt`; all 13,365 `.wit` files (aggregate) | `a1885655…`; `9226cda2…`; `e6282669…` |
| Partitions | `a2c6/devq/ingest/partitions.jsonl` | `6f9a263e…` |
| Views index | `a2c6/devq/views/mk/instruments/index.jsonl` | `bb959d8faa64d8d367cc5c7e9570deb503524c189d07c983b5f22964a236de72` |
| Views | all 42,215 view files (aggregate; equals the lexicon's inputs digest) | `e5cf3ab1…` |
| Lexicon | `a2c6/devq/lexicon.txt` (`cik-lexicon/1`) | `9c19f4f17b8a3a026f15d70bb08c356f3917877c6a0838cf6177152fd4910e93` |
| Repair maps | `mk/text-repair/*.json`, 2,775 files (aggregate) | `6dc6300b…` |
| Uncovered-formula accounting | `a2c6/uncovered/reconstruction-dependencies.jsonl`, 33,766 lines (equal, position for position, to the run's `uncovered_formula` lines) | `e60e8c07e3247a783253f8b7edf320a535db3ab782ab890998c1c67023edb73f` |
| Stage-5 run | `a2c5/stage5/run/records.jsonl` (aligned record for record with the run) and `run.json` | `0fc0d8f7…`; `bcaf6229…` |
| A2c.5 recovered records | `a2c5/stage5/run/coverage-inventory.json` (1,092 recovered records) | `77a61523…` |
| Guard-development instruments | `a2c-audit/qualification/excluded-instruments.txt` (1,007) | `24126d0e…` |
| Earlier audit samples | `a2c-audit/qualification/manifest.json`; `a2c5/stage5/audit/manifest.json`; `a2c6/readjudication/packets.json`, `packets-d.json` | `fdd7a34a…`; `4fea423b…`; `69750c4b…`; `bd7bc13b…` |

The full digests are in `freeze.json`. The sampler's own SHA-256 was
`0b9f1f8dc1aee6f2d9e66e1510fe8976f86645c619fcda7c45456a763e621b37` at the first registration
(commit 8066034) and `0c90e9ed9f4861b59d455ab0185294f5d070a481ebd2c6a26c61bdffe8fac199` at the
second; each is recorded in its manifest.
Python 3.15. Seed **20261220**; each stratum draws from its own stream
(`random.Random("20261220/<stratum>")`).

**Two registrations, both kept.** The second is the one the audit runs on (§ 9, stratum E).

| Registration | Manifest (SHA-256) | Registration file (SHA-256) | Covers |
| --- | --- | --- | --- |
| 1 (commit 8066034) | `manifest.json` `47d46ff9ff1e2d72c8fc052781180aab17bb351bda1281e0ddfb6f2f67784847` | `registered.sha256` `0be2addac4b2ad28083289627804efdff69177e6ab684e4b3b5f48fe93a2c66b` | manifest, freeze record, both instruction files, 236 packets (1,400 records, 180 instruments) |
| **2 (in force)** | `manifest-2.json` **`80483586fa158f4705b05cf04aee67a2597ba6d4c0663c9ac2c17ee461db7e1e`** | `registered-2.sha256` **`a84a69b41b3ee878c1e2818f5e251d0b1df17b8003bf192fab0bb92353b46d87`** | manifest-2, freeze record, both instruction files, 244 packets (1,600 records, 180 instruments) |

The second registration changed no file of the first. It added `manifest-2.json`,
`manifest-2.sha256`, `records/batch-57.json` … `batch-64.json` and `registered-2.sha256`.
`manifest-2.json` holds the first registration's 1,400 sampled records, its reserves and its
180 instruments exactly as `manifest.json` does (checked field for field). E is appended.

A rerun of the current sampler reproduces every file of the second registration byte for byte
(checked). The first registration's `manifest.json` is reproduced by the sampler at 8066034.
The sampler refuses to overwrite a file that would differ.

## 2. Record-level audit: populations and strata

Every record belongs to at most one stratum, by the precedence **C > R > D > E > U**, so no
record is counted twice.

| Stratum | Definition | Population | Instruments | Sample | π per record | Weight |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **C1** payload-repaired | application-qualified; a text field `VERIFIED_NORMALISATION` | 613 | 445 | 100 | 0.1631 | 6.13 |
| **C2** other changed | application-qualified, not C1; stage-5 level differed, or recovered by A2c.5 | 931 | 98 | 100 | 0.1074 | 9.31 |
| **R** newly withheld | application-qualified in stage 5; held by policy 3 for an integrity reason (qualification bits 23–29) | 16,860 | — | 200 | by reason, below | |
| **D** development | application-qualified, in the 1,007 guard-development instruments, not C | 38,344 | 684 | 400 | 0.01043 | 95.86 |
| **U** untouched | application-qualified, outside the guard-development instruments and every instrument of an earlier audit sample, not C | 47,430 | 6,983 | 600 | 0.01265 | 79.05 |
| **E** earlier-audited (added, § 9) | application-qualified, in an instrument of an earlier audit sample, outside the guard set, not C, and not itself an earlier audit case | 36,104 | 1,098 | 200 | 0.005540 | 180.52 |
| *X* earlier cases | application-qualified records in E's instruments that were themselves earlier audit cases | 695 | — | **not sampled** | — | — |

**Checks.** U + D + C + E + X = 124,117, the run's application population. Every one of the
16,860 records that left application since stage 5 has an integrity reason, so R is exactly
that set. C2 holds 929 recovered records and 2 whose stage-5 level differed. The 1,092
recovered records joined to the stage-5 run without ambiguity.

**Earlier audit samples.** 1,685 instruments. They are taken from four sources:
- the baseline qualification audit's records, at step 3 and as qualified;
- the stage-5 audit's sampled records;
- the stage-5 audit's boundary instruments;
- the re-adjudication packets, with their current records.

**R by primary reason.** A record held for several reasons is placed by its own evidence
first, in this order:
1. payload repair;
2. payload join;
3. semantics;
4. inventory unresolved;
5. inventory missing;
6. inventory surplus;
7. instruction.

Instruction comes last because the atomicity bit is set when a sibling fails. Allocation is
proportional to population, with a minimum of 15 per reason, largest remainder.

| Reason | Population | Sample | π | Weight |
| --- | ---: | ---: | ---: | ---: |
| payload repair | 1,731 | 17 | 0.00982 | 101.8 |
| payload join | 616 | 15 | 0.02435 | 41.1 |
| semantics | 3,217 | 31 | 0.00964 | 103.8 |
| inventory unresolved | 3,796 | 36 | 0.00948 | 105.4 |
| inventory missing | 7,354 | 71 | 0.00965 | 103.6 |
| inventory surplus | 71 | 15 | 0.2113 | 4.73 |
| instruction | 75 | 15 | 0.2 | 5.0 |

**Design within every stratum (and R reason).**
1. Systematic PPS over the stratum's instruments (views), in a seeded random order, with size
   equal to the instrument's records in the stratum.
2. One record uniformly per hit, without replacement.

So every record's inclusion probability is exactly n/N and its weight N/n. An instrument
larger than N/n receives several hits. Its instrument inclusion probability,
min(1, n·size/N), is recorded per sampled record.

**Concentration.**
- 1,089 distinct instruments carry the first 1,400 records; E's 200 lie in 185 instruments
  (27 of them records from instruments with several hits; instrument π 0.033–1).
- In D, 198 of the 400 records come from instruments with several hits. The development
  instruments are few and large, and the cluster bootstrap accounts for this.

**Records seen before.** 35 sampled records were themselves cases of an earlier audit: 33 in
C2 (stage-5 recovered audit), 1 in C1 and 1 in R. The manifest also flags every record in an
earlier-audited or guard instrument (`earlier_cases`, `earlier_audits`, `guard_instrument`).
They are flagged, not excluded. A sensitivity analysis without them is reported for C.

**Reserves.** Each stratum (and R reason) has a reserve: 10% of its sample, at least 5, drawn
the same way from its own stream and listed in order in the manifest. No reserve was used at
the draw (0 replacements).

## 3. Instrument-level, source-first audit

**Frame.** Instrument views whose amendment-formula account holds at least one formula other
than the instrument's own lifecycle. Size = formulas − own.

**Representative, 120 views.** PPS without replacement (systematic, seeded order), with
certainty units removed iteratively; π = n·size/total.

| Stratum | Views in frame | Formulas | Sample | Certainty units | π range |
| --- | ---: | ---: | ---: | ---: | --- |
| U views (outside the guard set and earlier samples) | 14,983 | 116,237 | 60 | 0 | 0.0005–0.231 |
| D views (guard-development instruments) | 929 | 67,067 | 60 | 3 | 0.0135–1 |

70 of the 120 views also hold uncovered formulas.

**Targeted, 60 views.** Views with at least one uncovered formula, not drawn above.
- **Assignment.** Each view goes to one construction, the rarest it holds, in the order below.
- **Sampling.** Simple random sampling within each construction; π = n_h / N_h.
- **Reporting.** The targeted results are reported per construction and **never combined
  with the representative estimate**.

| Construction (from the accounting's classes) | Views | Sample |
| --- | ---: | ---: |
| renumbering (`renumbering`, `renumber_unclear`) | 29 | 9 |
| second-order: a non-class-1 line whose clause names an instrument "… módosításáról szóló …" (a mechanical flag) | 224 | 9 |
| amending-instrument-annex carriage (class 3, `in_amending_annex`) | 801 | 9 |
| annex divisions | 1,165 | 9 |
| resolutions (`nonnormative_resolution`, `resolution_point`) | 1,571 | 8 |
| tables | 1,759 | 8 |
| other (all lines of the view in none of the above) | 593 | 8 |

**Blind, source-first.** The auditor receives only:
- the instrument key;
- the view file;
- the issue PDF and its pages.

No record, count or account is given. The auditor enumerates every instruction and operation
first (`INSTRUCTIONS-instruments.md`).

**Matching.** A second person matches the enumeration to the frozen run's records,
inventory and uncovered lines, with multiplicity, after all enumerations are in.
Disagreements go to a third reader.

**Auditor separation.** An auditor who has worked any record packet does not take
instrument packets.

## 4. Packets

| Packets | Files | Content |
| --- | --- | --- |
| Records | `records/batch-01.json` … `batch-64.json`, 25 each, 1,600 in all (E: `a6r-1401` … `1600`, batches 57–64) | The record as the frozen run holds it, and every record of the same carrier in the same form. Also the view, the carrier's line and opening words, and the issue PDF with its pages |
| Instruments | `instruments/I-001.json` … `I-180.json`, one per view | Key, view path, PDF path and pages |

**Blinding.**
- Cases are shuffled across strata before numbering (`a6r-NNNN`, `a6i-NNN`). The stratum
  is only in the manifest, which auditors may not read. E's 200 cases were added after the
  first registration, shuffled among themselves, so batches 57–64 hold only E records. They are
  application-qualified records like U's and D's, and nothing in a packet marks them; batches
  are assigned to auditors without regard to number, and auditors are not told this.
- The run's verdict fields are withheld from record packets: `qualification`, `verify`,
  `acceptance`, `support`, `refusal`, `payload`, `semantics`, `inventory` and `proposed_*`.
  Otherwise an R record would reveal its hold. Each record's full line is bound by its
  SHA-256 and run line in the manifest.

**What the manifest holds.** No text beyond what earlier manifests held. Per sampled unit:
- stratum, π and weight;
- run line, record id and SHA-256, the stage-5 record id;
- view and its SHA-256, view line, issue and PDF pages;
- the carrier address and the carrier's record lines;
- for instruments, the account counts and construction counts.

## 5. Exclusion and replacement rules (fixed before reading)

1. **At the draw, mechanically.** A unit is replaced by the next reserve of its stratum, with
   the reason recorded, only if:
   - its view file is missing;
   - its view's SHA-256 differs from the record's `ids.text`;
   - its issue PDF is missing.

   None was.
2. **During the audit.** A packet is replaced, by the next reserve and with the reason
   recorded, only if an auditor cannot open a source file at all. The reason is checked by
   the lead without reading content.
3. **Nothing is excluded after reading.**
   - A hard or garbled view is read against the PDF.
   - A field the source does not settle is `undetermined`. It counts as an **error** in the
     primary analysis and is reported separately, with a sensitivity analysis that excludes
     undetermined records.
4. **Malformed answers.** An answer that is missing or malformed is re-asked of a different
   auditor with the same packet. It is never dropped.
5. **Instrument packets** have no reserve. An unopenable instrument packet is reported as
   missing and counted in the denominator as unaudited.

## 6. Outcomes (proposal § 3)

**Per record:**
- **Record correctness.** Every field is right, scope and sentences included. Payload texts
  are compared in full against the wording the auditor wrote before looking.
- **Instruction completeness.** The carrier's records, across every group, carry every change
  the provision makes and nothing else. The auditor enumerates the changes before seeing the
  carrier's records.
- **Payload provenance.** The rendered payload is the source's wording. Every hyphen and
  space decision at a line break is checked against the PDF page.

**Critical error:** a record wrong in any field that changes the applied law, an incomplete
instruction, or a wrong payload. The fields that change the applied law are:
- instrument;
- target;
- scope;
- sentences;
- operation;
- a text field.

A wrong commencement alone is a **major error**. It is reported, and it is not critical.

**R strata.** A hold is **justified** when the held record has a critical error, or its
instruction is incomplete in the pipeline's records. Otherwise the hold is **collateral**.

## 7. Estimation

**Hajek estimators.**
- **Within a stratum or cell:** p̂_h = Σ w_i y_i / Σ w_i, with w_i = 1/π_i from the manifest.
- **R:** the reason cells combined by their populations.

**Two primary estimates of the critical-error rate:**
- **Independent generalisation estimate:** p̂_U.
- **Population-weighted operational estimate:**
  (N_U p̂_U + N_D p̂_D + N_E p̂_E + N_C1 p̂_C1 + N_C2 p̂_C2) / (N_U + N_D + N_E + N_C1 + N_C2).
  - N_U = 47,430, N_D = 38,344, N_E = 36,104, N_C1 = 613 and N_C2 = 931, so the denominator
    is 123,422.
  - This covers **99.4%** of the 124,117 application-qualified records. The 695 earlier
    audit cases (X) are not estimated by this audit, and the report says so beside the figure.
  - E is **not** part of the independent generalisation estimate, which is U alone.

**Intervals.**
- **Primary: cluster bootstrap.** Instruments (views) are resampled with replacement within
  each cell (U, D, E, C1, C2 and each R reason), carrying all their sampled records, and the
  estimator is recomputed. 2,000 replicates, seed 20261221. The 95% interval is the 2.5th to
  97.5th percentile; the **upper bound is the 97.5th percentile**.
- **Reference: Wilson.** A 95% Wilson interval on the unweighted count, beside the bootstrap.

**Reported separately, each with the same estimators and intervals:**
- record correctness;
- instruction completeness;
- payload provenance;
- major errors;
- per C sub-stratum: C1, C2, and C without the 35 earlier audit cases;
- per R reason: justified holds (collateral precision);
- by stratum, the share of `undetermined`.

**Instrument level (proposal § 4), representative sample, Hajek weights with a bootstrap over
views within U and D:**

| Measure | Definition |
| --- | --- |
| Instruction discovery (recall) | Instructions the source holds that have at least one record |
| Operation recall | Operations the source requires that have a record |
| Zero-output instructions | Instructions with no record, per view and per 1,000 instructions |
| Inventory faithfulness (C4) | Agreement of the policy-3 inventory's obligations with the auditor's enumeration, per construction. Gate: ≥ 95% obligation agreement (design § 5 C4) |
| Account precision | Of the uncovered formulas in the sampled views, the share inside an instruction the auditor enumerated |

The targeted sample reports the same measures per construction, unweighted within the
construction, with Wilson intervals, and never pooled.

**Three questions, reported apart:**
- **instruction discovery** (instrument level);
- **instruction completeness** (record level, within a carrier);
- **record correctness** (record level, the record itself).

None stands in for another.

## 8. Decision rules (pre-registered)

The rules apply separately to **(a) the independent generalisation estimate (U)** and **(b)
the population-weighted operational estimate (U, D, E, C)**, on the critical-error rate:

| Result | Rule |
| --- | --- |
| **Green** | point estimate ≤ 2% **and** bootstrap upper 95% bound ≤ 2% |
| **Inconclusive** | point estimate ≤ 2%, upper bound > 2% |
| **Failed** | point estimate > 2% |

**Other gates:**
- The Wilson bound is reported beside each result, and does not decide it.
- Inventory faithfulness has its own gate: ≥ 95%.
- Zero-output instructions are reported, with no gate: this is their first measurement.
- R has no gate. It measures collateral precision, not correctness.

**2% is an intermediate engineering objective.** It does not establish reliable automatic
reconstruction, and no claim of that is made from this audit, whatever its result.

## 9. Deviations and choices beyond the approved text

| Item | What was done | Why |
| --- | --- | --- |
| A2c.5 recovered records | Taken from the stage-5 run's own coverage inventory (`a2c5/stage5/run/coverage-inventory.json`, 1,092), added to the freeze | The design names "recovered by A2c.5"; this file is the recovery as the stage-5 run realised it |
| Verdict fields withheld from record packets | The record "as qualified" minus its verdict and bookkeeping fields; the full line bound by digest | Otherwise R records reveal their hold to the auditor |
| Stage-5 boundary instruments counted as an earlier sample | Excluded from U | They are part of the stage-5 audit manifest and were adjudicated |
| **Stratum E, added by the lead before any reading (second registration)** | A fifth record stratum: the 36,104 application-qualified records in earlier-audited instruments outside the guard set, not C, excluding the 695 that were themselves earlier audit cases. 200 records, PPS on instruments as for U, one record per hit, 20 reserves; precedence C > R > D > E > U. E enters the operational estimate, not the generalisation estimate | Without it, 36,799 records (29.6% of the application population) had no estimate: U excludes earlier-audited instruments by design, and D and C do not cover them. No packet had been read or adjudicated, so re-registration is legitimate. E draws from its own stream (`20261220/E/E`, reserves `…/reserve`, case order `20261220/records/order/E`), so C, R, D, U and the instrument sample are byte-identical to the first registration. Registration 1: manifest `47d46ff9…`, `registered.sha256` `0be2addac4…`; registration 2: manifest-2 `80483586…`, `registered-2.sha256` `a84a69b4…` (full digests in § 1) |
| Second-order flag | Read mechanically from the accounting line's clause ("módosításáról szóló") | The accounting has no second-order class |
| Instrument frame | Views with at least one formula other than their own lifecycle | An instrument whose instructions no formula detects is invisible to the frame; this is a limit, see § 10 |
| Construction assignment | One construction per view, the rarest it holds | A view holds several constructions; the targeted strata must be disjoint |
| Primary reason order | Own evidence before atomicity (above) | Atomicity is derived from siblings |

## 10. Limits

- **Formula-free instruments.** Instruments with no detected amendment formula are outside
  the instrument frame. An instruction worded without any formula the account recognises is
  not measured.
- **The approximate second-order flag.** It can catch an amending instrument's own annex
  heading. The auditor's own construction labels are what the report uses.
- **One auditor per packet.** Inter-auditor agreement is not designed in. Disagreements arise
  only in the instrument matching step.
- **The 35 earlier cases in the sample.** Rules were tuned on them. C is reported with and
  without them.
- **The 695 earlier audit cases (X)** are outside every estimate. They were adjudicated before,
  and the A2c.6 rules were tuned on some of them.
- **E is clustered in instruments that earlier PPS audits favoured.** They are large: 36,104
  records in 1,098 instruments.
