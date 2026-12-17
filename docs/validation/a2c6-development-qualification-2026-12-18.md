# A2c.6 development qualification, 2026-12-18

A2c.6 was approved for implementation on 2026-12-17. This receipt reports what the
implementation does to the corpus, measured on the full stage-5 corpus, against the
regression material and against the preserved audits. It is **development qualification,
not an independent estimate**:
- the rules were built and tuned on the audited cases;
- every retrospective figure here is biased in their favour.

The independent audit is proposed separately
([audit proposal](../design/a2c6-independent-audit-proposal.md)) and has not been run.

**Preserved as immutable evidence:**
- signed 151043f;
- the baseline audit;
- the original stage-5 results (`a2c5/stage5/audit/report.json`, `0b0f42ae…`);
- their corrections of 2026-12-17.

**Not done:** no merge, A2c.2b, qualification freeze, fresh reserve or A3 work.

## 1. What was built

**Qualification policy 3** (`cik-qualify/3`, `src/qualify/qualify3.h`) is policy 2 plus the
transformation-integrity preconditions. Policy 2's records and digests are untouched, so
stage 5 replays.

| Item | Implementation | Precondition |
| --- | --- | --- |
| Payload fidelity (A1–A3) | `src/payload`: every line break in a text field is a join with a reason, decided by the characters or by the pinned lexicon. Each payload is EXACT_SOURCE, VERIFIED_NORMALISATION or AMBIGUOUS_PAYLOAD. The rendering is invertible: each join keeps its view bytes and its rendered offset | `Q_PRE_PAYLOAD_JOIN` (ambiguous) |
| Lexicon as versioned evidence | `tools/payload_lexicon.py`, `cik-lexicon/1`: inputs digest, issue counts. A lexicon entry decides only when one form is attested in ≥ 2 issues and the other in none. `cik-record/3` binds the lexicon digest only for records an entry decided, so a new lexicon invalidates exactly the dependent witnesses | — |
| Atomicity (C1) | The unit is the carrier's instruction (`cik_q_instructions`, `cik_q_atomic`) | `Q_PRE_INSTRUCTION` |
| Operation reading (S1–S3, S5) | `src/integrity/semantics.c`: a second reading without the parser. It covers operation verb, insertion granularity, sub-unit scope and a heading in the payload. The decision is a pure function of the facts read (`cik_sem_decide`). Lint confines the module to its own header, the address grammar and the verifier's chains | `Q_PRE_SEMANTICS` |
| Inventory and correspondence (C2, C3) | `src/integrity/inventory.c`: each instruction's obligations, read from its text alone. They are matched to its records' targets with multiplicity by a maximum matching (`cik_inv_bijection`). A range is met by its own range record or by every unit inside it. Phrase texts must be the whole quotation | `Q_PRE_INV_MISSING`, `_SURPLUS`, `_UNRESOLVED` |
| Instrument completeness | Every amendment formula outside quotations is accounted for: covered by a record, the instrument's own lifecycle, or uncovered (`instrument_account`) | reported, see § 5 |
| Boundary defects (D) | Own annex captions; the post-2023 "vármegyei" part heading ([stage-1 receipt](a2c6-stage1-boundary-cr-2026-12-18.md)) | — |
| CR differential (A7) | Run through ingest, views, kernel and policy-2 qualification ([stage-1 receipt](a2c6-stage1-boundary-cr-2026-12-18.md)) | — |

**Formal models F1–F7:** in progress (stage 4). They are reported separately when done.

## 2. One design decision, measured

**The atomicity unit.** The design defines it as the smallest carrier unit holding the
instruction's words. My first implementation also united a list's items through their shared
opening words. On the stage-5 corpus that held:
- **26,417 records in 2,772 lists**, because a sibling item had been refused;
- against **129 records in 72 carriers** with the carrier span alone.

A list's items are separate instructions under shared words. An item missing from its list
is an instruction-completeness and instrument-completeness finding (the inventory, § 5), not
an atomicity one. The carrier span is therefore the unit, as designed and as the audits
judged it.

## 3. Development qualification run

**Configuration:**
- commit `bbfd1ea`, plus the scope and inserted-range corrections of § 6, uncommitted when
  the run was made because signing was unavailable;
- the binary is recorded (`eval/a2c6/devq/run3.dump.sha256`), with its diff
  (`run3.uncommitted.diff`).

**Ingest at the boundary fixes:**
- 3,206 issues;
- 42,298 instruments established;
- unresolved bytes 0.2574% (123 regions);
- regression 46/46.

**Views:** 42,215. **Lexicon:** `eval/a2c6/devq/lexicon.txt`, SHA-256 `9c19f4f1…`, with 19,331
attested forms over 42,215 views.

| Run (same corpus) | Application-qualified | Change from stage 5 |
| --- | ---: | ---: |
| Stage 5 (policy 2) | 140,975 | — |
| Stage 1 (payload, atomicity with the list union of § 2; stage-5 views) | 114,020 | −26,955 (the unit, corrected in § 2) |
| Stage 2 (and the operation reading) | 136,555 | −4,420 (3.1%) |
| Stage 3 (and the inventory, first grammar) | 129,133 | −11,842 (8.4%) |
| **Development qualification** (all, boundary fixes, final grammar) | **128,323** | **−12,652 (9.0%)** |

**The projection is not met.** The design projected 136,000–138,000. The actual figure is
128,323, about 8,000–10,000 records lower. The difference is the inventory (§ 4), as the
design flagged.

**Records leaving application,** by any reason they fail (a record can have several):

| Reason | Records |
| --- | ---: |
| Inventory: missing obligation | 6,123 |
| Inventory: surplus target | 4,487 |
| Inventory: unresolved | 4,061 |
| Atomicity (instruction) | 3,373 |
| Operation reading | 3,311 |
| Payload ambiguous | 628 |

**Operation-reading disagreements:**
- granularity: 2,341 (a point recorded at its section or paragraph: the address grammar has
  no lettered numbered points, "7a.");
- scope: 826 + 27;
- heading in payload: 117.

**Payloads of the 128,323 application-qualified records:**
- EXACT_SOURCE: 112,165;
- VERIFIED_NORMALISATION: 631;
- no text field: 15,527.

**Non-space joins decided:**
- hyphen kept by the lexicon: 624;
- hyphen dropped by the lexicon: 5;
- hyphen kept by the characters (identifiers): 40;
- suspended compound: 163;
- slash continuation: 11.

## 4. The inventory: the 5% gate and what it costs

**The gate.** It concerns instructions holding a stage-5 application-qualified record:
**124,519**.

| Inventory result | Instructions | Their application records |
| --- | ---: | ---: |
| Complete | 115,103 | 129,752 |
| **Unresolved** | **3,972 (3.19%)** | 4,061 |
| Missing | 2,032 | 2,675 |
| Missing and surplus | 2,374 | 3,448 |
| Surplus | 1,038 | 1,039 |

**The unresolved rate is 3.19%, inside the 5% engineering gate.** Its causes:
- a quotation no clause accounts for: 2,474;
- nothing read: 1,059;
- a record operation outside the grammar (title replacements): 257;
- other: the rest.

**Missing and surplus findings hold more than the audits' incompleteness alone would.** The
retrospective (§ 6) shows that some of these holds are true and some are collateral.

**The grammar was corrected during development.** Corrections came only from reading samples
of the stage-3 run's findings, and none relaxed a rule:
- a subtitle inserted with its section is its own obligation;
- an inserted unit is matched by its label;
- a combined re-enactment and insertion;
- bracketed context words;
- whole-quotation text agreement.

**The inventory's faithfulness (C4) is not measured here.** The independent audit's
source-first enumeration measures it.

## 5. Instrument completeness

| Accounting over 42,215 instruments | Count |
| --- | ---: |
| Amendment formulas outside quotations | 258,007 |
| Covered by a record's carrier or opening words | 222,371 |
| The instrument's own lifecycle ("Ez a rendelet … hatályát veszti") | 1,870 |
| **Uncovered: instructions with no parser record** | **33,766** |
| Instruments with at least one uncovered formula | 6,212 |

**What a sample of the uncovered formulas showed:**
- **Real instructions the kernel does not record:**
  - table rows ("a következő 1a. sorral egészül ki");
  - renumbering inside annexes;
  - amendments of Government resolutions;
  - points of annexes.
- **Treaty text** inside promulgation acts.
- **Prose that the narrowed formulas no longer count.**

**These are counted, not refused.** An uncovered instruction marks its instrument
**incomplete for reconstruction**. No downstream claim of complete reconstruction is allowed
for the instruments it may affect until its scope is resolved. The account's precision (how
many uncovered formulas are real instructions) is a measurement for the independent audit
(proposal § 4).

## 6. Retrospective score on the audited samples (development-biased)

**The sample.** The baseline representative sample's records that were application-qualified
in stage 5: n = 499. They are scored on the audited outcome (record correct and its carrier
complete, after the 2026-12-17 group correction), with cluster bootstrap over instruments.

| | n | Critical | Cluster 95% |
| --- | ---: | ---: | --- |
| Stage 5 (policy 2) | 499 | 30 (6.0%) | 3.9–8.3% |
| Policy 3, audited verdicts as they stand | 459 | 12 (2.6%) | 1.3–4.1% |

**The 12:**
- **5 are M4 payloads that policy 3 repairs.** Each join was decided KEEP_HYPHEN by the
  lexicon and gives the source's wording, as the regression material now checks: "építési-
  bontási", "rádióspektrum-használathoz", "építészeti-műszaki" and two others.
- **7 are an audit scoring defect,** not record errors:
  - **The defect.** `tools/qualification_audit_score.py` (`score`) marks a target wrong
    whenever the auditor's scope is finer than a whole unit. It never reads the record's own
    scope.
  - **The records.** qa-1145, 1253, 1328, 1555, 1862, 1924 and 2077 each carry
    `scope: opening` or `closing`, equal to the auditor's.
  - **Status.** The audit and its report are preserved unchanged. The correction needs
    re-adjudication, as the group correction did. In the full M1 list, 8 of the representative
    estimate's 13 M1 errors have this shape, so the baseline's own critical rate is overstated
    as well.

**On the audited verdicts corrected for those two facts:**
- no audited failure remains qualified among the 459;
- Wilson upper bound 0.8%.

**This is not a generalisation estimate.** The rules were built from these very cases.

**Holds:**
- policy 3 holds 40 of the 499;
- 18 are audited failures;
- **22 are correct and complete records (collateral):**

| Reason holding a correct record | Records |
| --- | ---: |
| Inventory unresolved | 11 |
| Inventory surplus | 9 |
| Inventory missing | 8 |
| Operation reading | 5 |
| Atomicity | 5 |

Some records have more than one reason.

## 7. Regression material

Run with `tools/a2c6_regress.py`, on the development-qualification configuration and its
witnesses:

| Class | Cases | Pass |
| --- | ---: | ---: |
| Critical defects (16 audited; 6 repaired, 10 held) | 16 | 16 |
| Incomplete carriers held (1 vacuous: qa-0120's carrier has no record) | 30 | 30 |
| Complete across groups kept (positive controls) | 45 | 45 |
| Payload provenance (R/2016/EMMI/21 § 2: the space repair between two opening marks) | 2 | 2 |
| Retrospective (15 failures policy 3 first left qualified; 7 marked scorer artifacts) | 15 | 15 |
| Known collateral (informational) | 22 | still held |

## 8. Reconciliation of the incomplete-case denominators

**The 54 rechecked cases:**
- 50 were complete across groups.
- 4 remain incomplete:
  - qa-0031 and qa-0120 (representative);
  - rc-0335 and rc-0483, two sampled records of **one** held carrier, TV/2009/141 § 76 (7).

**The 5 incomplete qualified stage-5 records** (rc-0025, 0056, 0156, 0262, 0271) were never in
the recheck. Each carrier has a single kernel group (verified in the stage-5 run), so their
group-only verdict stands. They are 4 carriers in 3 instruments.

**The 30 regression carriers** are:
- the representative sample's 18: 16 single-group, plus qa-0031 and qa-0120;
- stage 5's 12:
  - 4 qualified carriers holding those 5 records;
  - 8 held carriers holding 9 records, rc-0335 and rc-0483 sharing one.

## 9. Open findings

- **The space repair can corrupt a payload.** A7's three records in R/2016/EMMI/21 § 2 are
  held by the inventory. But the repair's inserted spaces are not yet payload provenance: a
  payload containing an inserted space is not marked. That needs the issue's repair map in
  the view.
- **R/2020/PTNM/1 § 2** stays refused. Its annex is now owned, but the kernel cannot address
  an annex target.
- **The 1–1.5% critical-rate hypothesis is untested.** Only the independent audit can test
  it.

## Provenance

| File (data directory, `eval/a2c6/`) | What it is |
| --- | --- |
| `devq/commit.txt`, `devq/run3.dump.sha256`, `devq/run3.uncommitted.diff` | the configuration |
| `devq/ingest/partitions.jsonl`, `devq/views/`, `devq/lexicon.txt` | the corpus at the boundary fixes and the pinned lexicon |
| `devq/witness/` | version-2 witnesses for cik-record/3 |
| `devq/run3/records.jsonl`, `run.json` | the development-qualification run |
| `devq/regress.json` | the regression result |
| `stage1/`, `stage2/`, `stage3/` | the intermediate runs |
| `boundary-differential/`, `cr-differential-views/` | the stage-1 differentials |
