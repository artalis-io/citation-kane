# Experimental A3, Phase 2: the Mt. reconstruction experiment, implementation proposal

Status: **proposal, for review.** Nothing in this document has been built. It refines Phase 2 of
the [plan](mt-experimental-reconstruction-plan.md), using what Phase 1
([report](../a3/mt-phase1-report.md)) and Phase 0 found.

**Not in scope:** merge, A2c.2b, a general qualification freeze, a fresh reserve, production
claims, and external publication.

## 1. The question, and three modes reported separately

**The question.** How much of the Mt. can be reconstructed at chosen dates from the gazette, and
does the system name everything it cannot vouch for?

| Mode | Discovery and instruction reading | Transformation | What it isolates |
| --- | --- | --- | --- |
| **A. Frozen A2c.6** | The frozen run's records (66fd684 snapshot), as qualified by `cik-qualify/3` | The engine as frozen | The experimental control |
| **B. Phase-0-corrected** | A corpus run of the signed Phase 0 head | The engine at that head | The effect of the scope-qualifier and typography fixes |
| **C. Ledger-assisted** | The sealed ledger fixes the operations, units, scopes and dates. Payloads are re-extracted from the source span the ledger cites | The engine at the Phase 0 head | Whether the transformation engine is right when its inputs are right |

**Isolation rules.** The driver enforces these; they are not left to convention.
1. **Modes A and B never read the ledger.** Their driver takes only a records file and the
   base view. It refuses any input path under `eval/a3/mt-ledger/` and records the digests of
   every input it opened.
2. **Mode C is a separate driver** with its own output directory. Nothing it writes is an
   input to A or B, or to any qualification run.
3. **The ledger is used to score A and B only after both have run and their outputs are
   sealed.**
4. **No ledger-derived fact enters a fixture, a lexicon or a rule.** Phase 2 changes no
   extraction code. Defects it finds are reported and go to a separately approved corrective
   step, as in Phase 0.

## 2. Components

All of these are experimental and kept off the public API.

**1. Base text and unit tree: `tools/mt_base.py`.**
- Parses the promulgated Mt. (view `2012-002/01.txt`, PDF MK 2012/2) into a unit tree: part,
  chapter, subtitle (alcím), section, paragraph, point, subpoint. Each node has a byte span.
- **Original-text accounting.** Every byte of the view belongs to exactly one unit or to
  named non-normative matter: the heading, the promulgation formula, signatures and page
  furniture. The tool fails if any byte is unassigned or doubly assigned.
- **Fidelity.** Typography is checked against the PDF. The Phase 0 typography guard applies:
  an ambiguous superscript or subscript reading is refused, never guessed.
- **Output.** `base.json`, with the tree, the spans and a digest per unit.

**2. Engine harness: `amend-apply`.** A small C program in `test/`, built like `amend-dump`.
- **Inputs:**
  - a unit tree;
  - an ordered list of operations, in the engine's record format;
  - an evaluation date.
- **Operation.** It applies the operations with the engine's existing exactly-once rules.
- **Output, per unit,** one of:
  - `determined`: the text, plus its provenance chain (base span, then each applied operation's
    record id, carrier and commencement);
  - `uncertain`: with its blockers (§4).
- **Why C.** It reuses the engine's code paths rather than re-implementing them in Python.
  Mode C then measures the engine itself.

**3. Mode A/B driver: `tools/mt_reconstruct_auto.py`.**
- **Selection.** It selects records that target `TV/2012/1`.
- **Classification.** Each record is:
  - applicable, if `qualified_for_application`;
  - blocking, otherwise. Its level and reason bits become the blocker.
- **Uncovered formulas** in any Mt.-targeting instrument become instrument-level blockers.
  They are attached to every unit the instrument's other records touch. If no unit can be
  inferred, they are attached to the instrument as an open item.
- **Timeline:** commencement date, then promulgation date, then position in the instrument.
- **Run.** It drives `amend-apply` once per evaluation date.

**4. Mode C converter: `tools/mt_ledger_records.py`.**
- **Conversion.** It turns each ledger operation into an engine record:
  - **Fixed by the ledger:** operation, Mt. unit, scope, old text and commencement.
  - **Re-extracted from the source:** the new text, from the carrier span at the cited issue
    line, using the engine's payload extractor. It is accepted only if it agrees with the
    ledger's first and last eight words.
- **Disagreement.** If the re-extracted text disagrees with the ledger's head and tail, the
  operation is `uncertain` with that evidence. It is never repaired by hand.
- **The two commencement determinations** (30/2022. (VI. 7.) ME határozat) fix the dates of
  three conditional operations.
- **Constitutional Court annulments** become REPEAL_TEXT or REPEAL at the decision's date.
- **The application ban of 8/2023** is an annotation, not a text change.
- **Pre-commencement changes** (the Mth.) are applied to the base before 2012-07-01, in the
  order the Mth. prints them. The state at commencement is the base plus the Mth.

## 3. Evaluation dates

These are fixed before any run:

| Date | Why |
| --- | --- |
| 2012-01-06 | promulgation: the text as printed, not yet in force |
| 2012-07-01 | commencement, with the Mth. applied |
| 2013-08-01, 2014-01-01, 2014-03-15 | the *2013. évi CIII.* distance-pay reform; the Civil Code transition (*2013. évi CCLII.*) |
| 2019-01-01 | *2018. évi CXVI.* on working-time organisation |
| 2020-01-01 | *2019. évi CXXVI.* family package |
| 2022-06-01 | the conditional commencements fixed by the ME határozat |
| 2022-08-01, 2023-01-01 | *2022. évi LXXIV.*, the EU work–life balance transposition, 61 operations |
| 2024-07-01 | *2024. évi LVII.* |
| 2026-12-31 | the final date |
| the day before and the day of each of the four events above with the most operations | before and after significant amendment events |

**Each date is evaluated in every mode.** The full list of distinct ledger commencement dates
(43) is evaluated for coverage only.

## 4. Uncertainty

**A unit is uncertain at date *t* if any of these holds.** Each carries its specific evidence.

| Blocker | Evidence carried | Modes |
| --- | --- | --- |
| A held or refused record acts on the unit (or a unit containing it) with commencement ≤ *t* | record id, level, reason bits or refusal | A, B |
| An uncovered formula in an instrument that acts on the unit | instrument, issue position | A, B |
| The operation's time is unresolved: conditional commencement with no determination | record or ledger id, the condition as written | A, B, C |
| The engine refuses the operation: exactly-once fails, the anchor is missing, the scope is not found | the engine's refusal code and the operation | A, B, C |
| A dependency is uncertain: an earlier operation on the same unit or an ancestor, or a renumbering that moves its address | the upstream blocker | A, B, C |
| The payload re-extraction disagrees with the ledger | the ledger head and tail against the extracted text | C |
| The holdings lack the issue | the issue number | A, B, C |

**Propagation.**
- **Downward:** an uncertain section makes its paragraphs uncertain.
- **Forward in time:** a unit stays uncertain until a whole-unit re-enactment replaces it.
- **No backward propagation.**

Every uncertain unit lists every blocker reaching it, not just the first.

**Silent omission.** A ledger operation with commencement ≤ *t* whose unit is `determined` with
text that does not reflect it. This is scored, not flagged: modes A and B cannot see the
ledger.

## 5. Measures

**Per mode and per date, from the ledger and blind readers.**

**1. Original text accounted for** (target 100%). Bytes of the promulgated view assigned to a
unit or to named non-normative matter. Fidelity is checked by readers on a stratified sample
of 60 units against the PDF.

**2. Ledger instructions classified** (target 100%).
- Every ledger operation is applied, uncertain-with-evidence, or not-an-amendment.
- In modes A and B the classes come from the Phase 1 differential; in mode C from the
  converter.

**3. Amendment discovery.** The Phase 1 differential classes per mode: applied, held,
visible-unsupported, silent, instrument absent.

**4. Operation correctness.** Each applied operation is checked against the ledger on:
- operation;
- unit;
- scope;
- old text;
- new text: the first and last eight words mechanically. The full text is checked by
  readers on a sample of 80 operations, stratified by operation type.

The pipeline-only records are scored too: the two wrong Mth. 15. § (1) repeals are already
known.

**5. Temporal ordering.** For each applied operation, the commencement date agrees with the
ledger, and the order agrees on every unit with two or more operations at the same date.

**6. Uncertainty propagation.**
- **Recall:** every ledger operation that is not applied leaves its unit uncertain or
  correct. This is the silent-omission count.
- **Precision:** a sample of 60 uncertain unit-dates is read to see whether the withheld text
  would have been right.

**7. Final-date determination** (target ≥95%). The share of units determined at 2026-12-31,
by count and by text length.

**8. Intermediate historical states.** Measures 7 and 9 at every date in §3.

**9. Unflagged incorrect units** (target ≤1%, upper 95% bound ≤2%).
- **Sample:** 300 determined unit-dates, stratified over three strata, with seed fixed at
  registration:
  - never amended;
  - amended once;
  - amended two or more times.

  The amended strata are weighted up: 151 sections are touched and 81 of them more than once.
- **Reading:** blind readers rebuild each unit's text by hand from the ledger and the PDFs,
  without seeing the system's text.
- **Comparison:** character for character, after the declared typography normalisation.
- **Estimation:** Hajek over strata, with a cluster bootstrap over sections (2,000 replicates)
  and Wilson intervals.

**10. Changed-provision-only.** Measures 7–9 restricted to units touched by at least one ledger
operation: 331 distinct unit strings in 151 sections. This is the headline for engine
correctness. Never-amended units are correct by construction once measure 1 passes.

**11. Provision-weighted.** Measures 7 and 9, weighted by unit count and by characters.

**12. Provenance** (target 100%). Every determined unit has a chain back to base spans and
record or ledger ids. Every link resolves to a byte span in a held issue.

**13. Deterministic replay** (target 100%). Two independent runs of each mode, on the macOS and
Linux CI hosts, produce byte-identical outputs. The digests are recorded.

**14. Silent omissions** (target 0 for any completeness claim). Counted per mode. Mode A
already has three silent operations and two wrong applied records from Phase 1. A
completeness claim is impossible for A, and nothing in Phase 2 repairs that.

## 6. What Phase 1 lets us predict

These are hypotheses to test, not results.

**Mode A at 2012-07-01.**
- All 50 Mth. operations are held, so about 47 sections are uncertain at commencement.
- The two false repeals of 276. § (2)–(3) apply. 276. § is also held under the Mth.
  re-enactment, so the unit is uncertain.
- The false repeal is therefore *flagged* at the section level, but the paragraph-level text
  is wrong. The scoring must count this as unflagged at the paragraph level if the paragraph
  is reported as determined.

**Mode A at 2026-12-31.** About 105 ledger operations are held, so their units are uncertain.
Final-date determination will be well under 95% of *changed* provisions. It may still be
above 95% of *all* units, because about 60% of sections are never amended.

**Mode B.** It moves the Mt. only through scope-qualifier binding and typography. The Phase 0
corpus differential says which Mt. records change.

**Mode C** removes discovery and qualification. Whatever is wrong there is the engine,
payload extraction, or the ledger, and each disagreement is read by a third reader.

## 7. Pre-registration and order of work

**Registration, before any run** (a signed commit):
- the dates;
- the sample sizes and seeds;
- the strata;
- the typography normalisation;
- the thresholds of §5;
- the blocker codes;
- the isolation rules.

**Order of work:**
1. `mt_base.py` with original-text accounting. It needs no ledger and no records.
2. `amend-apply`, with unit tests on synthetic trees. Its operation semantics are mutation
   tested like Phase 0.
3. Modes A and B. Outputs are sealed.
4. Mode C. Output is sealed.
5. Scoring against the ledger, then blind reading of the samples, then analysis.

**Scale.**
- About 300 + 80 + 60 + 60 blind reads.
- The rest is deterministic.
- About the size of the Phase 1 ledger work.

## 8. Risks

| Risk | Mitigation |
| --- | --- |
| **Ledger error.** The ledger is the reference, so its mistakes look like system errors | Every A/B/C disagreement with the ledger on an applied operation goes to a third reader before it is scored |
| **Units the engine's grammar does not hold.** A chapter repeal (2016/49); subtitle replacements (87. alcím) | They become uncertain with that evidence. They are not counted as engine errors unless the engine claims a result |
| **Phase 0 is not the last defect.** The Mth. 15. § (1) false repeal is a new mechanism: a cross-reference read as the object of "hatályát veszti" | It is reported here. A fix needs its own approved corrective step and is not part of Phase 2 |
| **Holdings gaps** (2019/100, 2022/1, 2026/120, 2026/142) | The ledger cannot see them. Any date after a missing issue carries that issue as an open item |
