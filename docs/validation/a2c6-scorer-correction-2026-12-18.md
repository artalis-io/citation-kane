# A2c.6 audit-scorer scope correction, 2026-12-18

This receipt corrects a scoring defect in the audits' first round
([development qualification](a2c6-development-qualification-2026-12-18.md) § 6), re-scores
both audits into new directories, and registers an independent re-adjudication.

**The adjudication has not been run.** Every corrected figure below is **provisional**. The
preserved verdicts, reports and receipts are unchanged.

## 1. The defect and the fix

**The defect.** `tools/qualification_audit_score.py` (`score`) marked a record's target wrong
whenever the auditor's scope was finer than a whole unit. It never read the record's own
`scope` (`opening`, `closing`, `title`) or `sentences`. A record acting on a unit's opening
words, with `scope: "opening"`, was therefore scored as scope broadening when the auditor
said the same thing.

**The baseline adjudication could not catch it.** Its packets (`adjudication/adj-*.json`)
showed the record without `scope` or `sentences`. The stage-5 packets (`slim` in
`tools/recovered_audit_score.py`) left them out as well.

**The fix** (`scope_class`, `scope_ok`):

| Auditor scope | Target right when |
| --- | --- |
| None, or a whole unit ("unit", "whole …") | the address matches (unchanged) |
| Opening words: "opening words/text", nyitó, bevezető or felvezető szövegrész | the address matches and the record's scope is `opening` |
| Closing words: "closing words/text", záró szövegrész | the address matches and the record's scope is `closing` |
| "title" | the address matches and the record's scope is `title` |
| "sentence N", "sentences N and M" | the address matches and the record's `sentences` equal the numbers (the scope is the unit) |
| "words" | the address matches and the record is REPLACE_TEXT or REPEAL_TEXT on the unit, with no scope and no sentences |
| A row, column, cell, part or header | never (no record can hold it) |
| Anything else | never; listed for adjudication |

**How the auditors' scopes were classified.** All 154 distinct scope strings of the baseline
answers and all 17 of stage 5's were read. The classification is conservative. These stay
unclassified, so they still count as target errors:
- "every occurrence" and "all occurrences": the applier requires exactly one occurrence;
- "first phrase";
- the subtitle forms;
- "title (alcím)" and "title of …";
- an unnumbered "sentence".

**Self-test.** `qualification_audit_score.py --self-test` now runs in `make check`. It has 31
cases:
- positive controls for opening words, closing words, sentences, text-part words, the title
  and a whole unit;
- negative controls for a row, a cell and a part;
- mismatches: opening against closing (both ways), against title and against the whole
  unit; another sentence; a missing sentence; a text-part word with a whole-unit operation;
  an unclassified scope; a wrong address.

**Mutants.** 12 source mutants of the fix were each caught:
- the original rule;
- the record's scope ignored;
- closing read as opening, and opening read as closing;
- the title ignored;
- sentences ignored;
- a sentence-level record taken for its unit;
- words read as a target error;
- the text-part operation not checked;
- rows held by the unit;
- unclassified scopes read as right;
- the address ignored.

## 2. Re-scoring

**Tool.** `tools/scorer_correction.py rescore` scores every case with both rules. It writes
to `eval/a2c6/scorer-correction/{baseline,stage5}/`, which are new directories:
- `side-by-side.json`: per case, each field under each rule, whether it changed, and the
  preserved verdict;
- `changed.json`;
- `first-round.json`;
- `scope-for-adjudication.json`.

**Reproduction.** The original rule reproduces every preserved output byte for byte:
- the baseline's `first-results.txt`;
- the group-retro `report.json`;
- stage 5's `report.json` and `stage5-corrected/report.json`.

The corrected scorer reproduces the two stage-5 reports byte for byte as well.

### Cases whose first-round verdict changes

All 18 are in the baseline; **none are in stage 5**. In stage 5's 500 sampled records no
record has a scope, and its scoped auditor edits are all unclassified or a "words" scope on
CANCEL_COMMENCEMENT. In every one of the 18, the target goes from wrong to right and the
record agrees in every field.

| Case | Stratum | Record scope | Preserved final judgement | Provisional |
| --- | --- | --- | --- | --- |
| qa-0032 | newly accepted | opening | wrong: target | correct |
| qa-0421 | estimate | opening | wrong: target | correct |
| qa-0745 | collateral | opening | wrong: target, old text | **still wrong** (old text) |
| qa-1145 | estimate | closing | wrong: target | correct |
| qa-1253 | estimate | opening | wrong: target | correct |
| qa-1315 | groups | title | wrong: target | correct |
| qa-1328 | estimate | opening | wrong: target | correct |
| qa-1350 | estimate | opening | correct (the adjudicator overruled the scorer) | correct |
| qa-1477 | corrected dates | opening | correct (the adjudicator overruled the scorer) | correct |
| qa-1525 | corrected dates | opening | wrong: target | correct |
| qa-1555 | estimate | closing | wrong: target | correct |
| qa-1574 | newly accepted | opening | wrong: target | correct |
| qa-1575 | newly accepted | opening | wrong: target | correct |
| qa-1723 | corrected dates | opening | wrong: target | correct |
| qa-1862 | estimate | opening | wrong: target | correct |
| qa-1924 | estimate | opening | wrong: target | correct |
| qa-1966 | rebound | opening | wrong: target, instrument | **still wrong** (instrument) |
| qa-2077 | estimate | opening | wrong: target | correct |

**The provisional rule.** A changed case counts as correct only when both hold:
- the corrected first round agrees with it in every field;
- its only adjudicated fault is the target.

That gives 14 cases. The preserved judgements stand until the re-adjudication decides
(`cases-provisional.json`).

**Address matches the corrected rule still judges wrong.** Edits whose address the record
matches but whose scope it does not hold go to `scope-for-adjudication.json`:
- baseline: 114 edits in 85 cases:
  - 80 cases with an unclassified scope or a row, cell or part (67 and 42 edits);
  - 5 cases (qa-0045, 0052, 0129, 0209, 1248) whose scope is classified but not held by
    the record;
- stage 5: 10 edits in 10 cases.

They are listed, not re-scored. They are packet set (d), § 4.

## 3. Headline figures, original and provisional

**Baseline first round** (the scorer alone; `first-results.txt` against
`first-results-corrected.txt`):

| Stratum | Target | Complete records | Complete, Wilson 95% |
| --- | --- | --- | --- |
| Estimate | 957 → 966 / 1,000 | 888 → 897 | 86.7–90.6% → 87.7–91.4% |
| Corrected dates | 290 → 293 / 300 | 278 → 281 | |
| Newly accepted | 208 → 211 / 216 | 185 → 188 | |
| Rebound | 173 → 174 / 200 | 162 → 163 | |
| Groups | 87 → 88 / 181 | 46 → 47 | |
| Collateral | 136 → 137 / 200 | 51 → 52 | |

**Baseline final judgements** (`audit-full/cases.json` against `cases-provisional.json`,
through `tools/group_completeness_retro.py report` as on 2026-12-17):

| Outcome | Original | Provisional |
| --- | --- | --- |
| Representative record correct | 953 / 1,000 (Wilson 93.8–96.5%) | 961 / 1,000 (94.7–97.1%) |
| Representative record and carrier | 941 / 1,000 (92.5–95.4%) | 949 / 1,000 (93.4–96.1%) |
| Representative weighted correct | 0.9528 | 0.9609 |
| Representative critical errors | 45 (Wilson 3.4–6.0%) | 37 (2.7–5.1%) |
| Policy-2 domain record correct | 474 / 499 | 481 / 499 |
| **Policy-2 domain record and carrier** | **469 / 499 (critical 6.0%, cluster 4.0–8.2%)** | **476 / 499 (critical 4.6%, cluster 2.8–6.6%)** |
| Audited application population, record and carrier | 94.0% | 95.4% |
| Wrong current records / reconstruction-critical | 219 / 92 | 205 / 79 |

**Which cases move the domain.** The 7 domain changes are exactly the 7 scorer artefacts of
the development qualification. **The representative estimate's critical errors fall by 8**:
those 7 and qa-0421.

**Stage 5:** unchanged, as reported on 2026-12-16 and 2026-12-17. No case changes.

## 4. Registered re-adjudication

**Location.** `eval/a2c6/readjudication/` holds 63 packets: `packets.json`, and
`batch-01` to `batch-03` of 25. They are shuffled with seed 20261218 and blind to every
verdict.

**The packets:**
- **(a) the 12 retrospective failures** of the development qualification:
  - the 7 above;
  - the 5 payloads (qa-0614, qa-0843, qa-1406, qa-1600, qa-1878).

  Each also carries its current policy-3 record from `devq/run3/records.jsonl` (one per
  case), with its view and line. For payloads, the adjudicator writes down the expected
  wording before comparing.
- **(b) all 18 changed cases,** 7 of which are also in (a).
- **(c) 40 random cases** that the original scorer judged right in every field. They are
  drawn with seed 20261218 from 1,940 such cases (32 baseline, 8 stage 5), to detect scorer
  false negatives.

- **(d) the 95 cases of `scope-for-adjudication.json`** (85 baseline, 10 stage 5). They
  were added after registration, at the coordinator's request:
  - packets R-064 to R-158, shuffled with seed 20261219;
  - files `batch-04` to `batch-07` and `packets-d.json`;
  - the key is `internal/key-d.json`; no positive controls.

  The original files were not changed.

**Positive controls.** The 40 sample cases are the positive controls. Their markings and the
set memberships are only in `internal/key.json`.

**Registration.** `registered.sha256` lists:
- `INSTRUCTIONS.md` `7e3e77c5…`;
- `packets.json` `69750c4b…`;
- the three batches;
- `internal/key.json` `509f99c5…`.

The file's own SHA-256 is `2fc2a933…`.

Set (d) is registered separately, in `registered-d.sha256` (`f384327a…`):
- `packets-d.json` `bd7bc13b…`;
- `batch-04` to `batch-07`;
- `internal/key-d.json` `6f58c5c3…`.

## 5. Limits

- **The re-adjudication is pending.** Until it is run, the preserved figures stand and the
  provisional ones are a hypothesis.
- **Set (d) was registered after sets (a)–(c).** Its 95 cases keep the original
  adjudication's verdicts until it is adjudicated.
- **The reverse case is not re-scored.** An auditor who gives no scope while the record has
  one may mean a narrower record. Sample (c) is there to detect that.
- **Packets in set (a) show a current record; the others do not.** Presence of a current
  record therefore reveals membership of (a), though not any verdict.
