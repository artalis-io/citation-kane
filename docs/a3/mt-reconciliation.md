# Experimental A3: count reconciliation before Phase 2

Status: **experimental, internal.** This note reconciles the counts reported after Phase 1. It
must be complete before any Phase 2 output is sealed. Every earlier result file is kept,
read-only, beside its successor.

## 1. What changed, and why it is disclosed

Reconciling the counts exposed two defects in the **consolidation** of the ledger and three in
the **differential tool**. The sealed reader answers are unaffected.

**Not blind.** All five were found by inspecting the comparison with pipeline output, so the
corrections were made *after* the pipeline had been seen.
- Each correction is a general rule, applied to every entry. No individual entry was edited.
- The rules are stated below.
- The sealed ledger `mt-ledger.json` (`27f74b24…`) still reproduces byte for byte from the
  sealed answers under the original rules (`tools/mt_ledger_consolidate.py` without `--v2`).

| File | SHA-256 | Status |
| --- | --- | --- |
| `consolidated/mt-ledger.json` | `27f74b2442837a3d24d005047213d88034527105c4bbc4cb1ffc3ef2e5804dbd` | ledger v1, sealed before comparison |
| `consolidated/mt-ledger.v2.json` | `1a669e19153427dd8d0c27bd828391f5cee825768cfd39bf2fdffefee90d96ee` | ledger v2, the reference for Phase 2 |
| `differential/frozen-a2c6.v1.json`, `phase0.v1.json` | kept | matching rules v1, ledger v1 |
| `differential/*.rules2-ledger1.json` | kept | rules v2, ledger v1 |
| `differential/frozen-a2c6.json` | `25fdb5c4d94eb2a4608120c662fe51729902100360c4b6ce407f0c094cc4ec93` | rules v2, ledger v2 |
| `differential/phase0.json` | `fc735f905500209a830095f59965a08f7b15d86523fb43aed8be9b5180fdd441` | rules v2, ledger v2 |

### Ledger consolidation, rules v2

**Label normalisation.**
- Readers labelled the same whole-unit re-enactment either REENACT or REPLACE_TEXT.
- v2 rule: a REPLACE_TEXT with no old text is REENACT. The reader's label is kept as
  `ledger_label`.
- All 69 relabelled operations carry the re-enactment wording ("helyébe a következő
  rendelkezés", "a következő szöveggel lép hatályba"). This was checked.

**Copies.**
- v1 keyed operations by (instrument, carrier section, unit, operation, scope wording). So the
  same instruction read in two packets was counted twice whenever the readers' labels or scope
  wording differed.
- v2 rule: a group holds as many operations as the largest number any single packet recorded
  for it.

**Distinct substitutions in one packet.**
- v1 merged two different word substitutions in the same paragraph into one operation.
- v2 keeps them distinct by old text.

| Change | Operations |
| --- | ---: |
| v1 first-order entries | 390 |
| copies merged (v1 differential already merged 7 of these; v2 also merges 2015/17 §§ 1–2 and 2022/5 § 64) | −10 |
| substitutions split (2013/252 § 175 (34) on Mt. 9. § (2); 2020/135 § 40 c) ca)/cb) on Mt. 297. § (4)) | +2 |
| **v2 first-order operations** | **382** |
| second-order events reaching the Mt. (30/2022. ME határozat, two determinations) | +2 |
| **operations evaluated** | **384** |

The arithmetic in the review, 390 + 2 − 7 = 385, was the v1 differential's count. The v2 count is
390 − 10 + 2 + 2 = 384.

v2 operation mix:

| Operation | Count |
| --- | ---: |
| REENACT | 243 |
| INSERT | 68 |
| REPLACE_TEXT | 45 |
| REPEAL | 15 |
| ANNUL | 4 |
| REPEAL_TEXT | 4 |
| REPLACE_TITLE | 2 |
| OTHER | 1 |

### Differential tool, rules v2

1. **Point matching.** For a unit with no paragraph ("299. § e)"), the unit comparison returned
   "same unit" before it compared the points. So 299. § e) matched a record for 299. § b).
2. **Silent drop.** Two ledger entries with the same key that came from the same packet kept only
   the first.
3. **Evidence choice.** The evidence record was the first matching record, regardless of carrier.
   v2 prefers, in this order:
   - the same carrier section;
   - the same carrier designation;
   - the same old text;
   - the same operation family.

   Every row now records `carrier_match` and `same_carrier_records`.

**Effect on ledger v1.** Defects 1 and 3 changed the evidence record on 3 rows and no class
(`*.rules2-ledger1.json`). Defect 2 had no effect on ledger v1. It matters for v2, whose split
operations share a packet.

**Carrier check.**
- 275 of 276 applied rows have evidence from the same carrier.
- The exception is 2024/29 § 3 (3), a commencement clause the ledger lists as OTHER.
- The three held rows without a § carrier are Constitutional Court decisions.

## 2. Classes (rules v2, ledger v2)

| Class | Frozen A2c.6 | Phase 0 | Share |
| --- | ---: | ---: | ---: |
| applied | 276 | 276 | 71.9% |
| held, with evidence | 104 | 104 | 27.1% |
| visible but unsupported | 1 | 1 | 0.3% |
| silent | 3 | 3 | 0.8% |
| **operations** | **384** | **384** | |
| some visibility (applied + held + visible) | 381 | 381 | 99.2% |

Phase 0 is identical to frozen row for row, including the evidence records.

## 3. 248 application-qualified records against 276 applied operations

The 248 are **records** in the frozen run that are qualified for application and target the Mt.
The 276 are **ledger operations** whose matched evidence is such a record.

| Step | Count |
| --- | ---: |
| application-qualified Mt. records | 248 |
| − surplus: no ledger operation (Mth. 15. § (1), false repeal of 276. § (2) and (3)) | −2 |
| = records serving as evidence for an applied operation | 246 |
| + further operations covered by a record already counted | +30 |
| = applied operations | **276** |

The 30 further operations arise because one record targets several units:

| Record covers | Records |
| --- | ---: |
| 2 units | 16 |
| 3 units | 4 |
| 4 units | 2 |

That gives 16 + 8 + 6 = 30. Examples: 2018/116 § 4 re-enacts Mt. 97. § (2)–(5) as one range record,
and 2022/74 § 112 re-enacts 46. § and 47. §. One of the 16 is 2024/29 § 204/A, where the ledger
lists both the insertion and its commencement clause.

## 4. Precision, with surplus operations

| Measure | Value |
| --- | ---: |
| applied ledger operations (true matches at unit level) | 276 |
| surplus application-qualified operations (no ledger operation) | 2 |
| unit-level precision of application-qualified operations | 276 / 278 = 99.3% |
| unit-level precision of application-qualified records | 246 / 248 = 99.2% |
| matched-ledger recall (applied / ledger operations) | 276 / 384 = 71.9% |

**Discovery-level only.** These figures check that an applied record exists on the right unit.
They do not check that its text, scope or date is right; Phase 2 measures that.

**The two surplus records are reported separately** from matched-ledger recall in every Phase 2
table. A destructive surplus operation also counts as an unflagged incorrect application at
every unit-date after 2012-07-01 at which Mt. 276. § (2) or (3) exists.

## 5. Remaining blockers (rules v2, ledger v2, frozen = Phase 0)

| Blocker | Operations |
| --- | ---: |
| Pre-commencement change, waiting on the target's commencement (`pre_target_commencement`, `pre_inv_unresolved`) | 42 |
| … the same, with `pre_payload_repair` | 8 |
| Instruction and inventory hold (`pre_instruction`, `pre_inv_missing`, `pre_inv_surplus`) | 23 |
| Inventory unresolved | 10 |
| Refused, time not verified (`verify_time`) | 6 |
| Inventory missing | 4 |
| Refused, time unresolved (conditional commencement) | 3 |
| Refused, address not verified | 2 |
| Instruction with inventory unresolved | 2 |
| Payload join, payload repair, source not established; inventory missing and surplus | 1 each, 4 in all |
| **held** | **104** |
| Visible but unsupported (2016/49 § 10 b): chapter XVII) | 1 |
| Silent (8/2023 AB decision; two 30/2022 ME determinations) | 3 |

Time unresolved falls from 4 to 3 because the 2022/5 § 64 copy is merged.

## 6. The relevant region in the negative sample

**The region.** *2013. évi CXXXIV. törvény*, one of 100 instrument regions drawn at random (seed
`20261218/mt-ledger/negative`) from regions that no round-1 route hit.
- Its 9. § postpones the commencement of parts of *2013. évi CIII. törvény*, an act that amends
  the Mt.
- It does not name the Mt., which is why round 1 missed it.

**It did not identify an otherwise undiscovered amendment of the Mt.**
- Second-order adjudication read it against the ledger: it postpones only 27., 30. and 36. § of
  2013/103, none of which carries an Mt. change. Decision: `other_unit`.
- Round 2 (R5, citations of established amenders) found 2013/134 independently. It is in
  `discovery-r2/candidates.jsonl`, found by R5 twice, and was read in packet L2-012. So the form the negative sample exposed is covered by a route
  in the protocol.
- The pipeline is not involved: this is a ledger-discovery check.

**What it does show.**
- Round-1 routes alone cannot see second-order instruments.
- The ledger's coverage of them rests on R5, which searches the citations of the 42 established
  amenders.
- A second-order instrument that cites an amender only by a form R5 does not search would be
  missed by both rounds. The negative sample bounds the rate of such misses, but does not exclude
  them.

## 7. Corpus limitations (explicit; not assumed irrelevant)

**Missing issues.** Four gazette issues are absent from the holdings: **2019/100, 2022/1, 2026/120
and 2026/142**.
- Neither the ledger nor the pipeline could see an Mt. change printed only there.
- No claim is made that they contain none.

**Two separate claims.** Phase 2 reports:
- **reconstruction over the available corpus:** correctness relative to the ledger built from the
  holdings;
- **historical completeness:** not claimed. An unconditional claim would need the four issues,
  and an independent check of the shared assumption that every amending instrument names the
  Mt. or an Mt. amender.

**Missing issues and the evaluation dates.** For each evaluation date, Phase 2 records whether a
missing issue was published before that date. When one was, the state at that date is labelled
"conditional on the available corpus". On the pre-registered dates, the missing issues are
published before:

| Missing issue | Evaluation dates after its publication |
| --- | --- |
| 2019/100 | 2020-01-01 and later |
| 2022/1 | 2022-06-01 and later |
| 2026/120 and 2026/142 | 2026-12-31 |

## 8. Consequences for Phase 2

- **Ledger v2 (`1a669e19…`) is the reference** for mode C and for scoring modes A and B. Ledger v1
  stays as the record of what was sealed before comparison.
- **Phase 2's measures use ledger v2's 384 operations.** Results are also reported against v1's
  385, to show the corrections do not drive the conclusions.
- **No further ledger change is allowed** once the Phase 2 pre-registration is committed. Any
  defect found after that is reported, not fixed.
