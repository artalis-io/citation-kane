# Experimental A3, Phase 2: run record

This file records each Phase 2 step in order. The rules are in the
[pre-registration](mt-phase2-preregistration.md). Anything not settled there is listed in §3 as
a clarification or deviation, with the step it was made in.

## 1. Before any mode runs

### 1.1 Base split

`build/amend-apply --split` on the base view gives the tree `eval/a3/phase2/base/mt-base.json`
(format `cik-apply-base/1`). It has no diagnostics.

**Accounting: 100%.**
- A separate check assigns every byte of the 223,722-byte view.
- Every byte falls in exactly one unit's text or close span, or in named matter.
- The named matter is the front matter, one footnote marker and the signature.
- Each unit's text is byte-identical to its span in the view.

**The tree:**

| Units | Count |
| --- | ---: |
| all | 1,851 |
| sections | 299 |
| paragraphs | 836 |
| points | 559 |
| subpoints | 9 |
| subtitles | 118 |
| chapters | 24 |
| parts | 5 |

### 1.2 Samples U, T and F

`tools/mt_phase2_samples.py` read only the base tree and ledger v2. It refuses any mode output.
- **Output:** `eval/a3/phase2/samples/samples.json`, SHA-256
  `86b383cbdbf919540cc1bb378f949958b4a1d0181c94e0c8115948a00805d071`.
- It was drawn before any mode was run.

**The universe: 1,567 units.**
- the base leaves;
- 147 structural titles;
- 100 ledger v2 targets that are not in the promulgated act.

**Frames:**

| Sample | Frame | Allocation | Note |
| --- | --- | --- | --- |
| U | unit-dates: S0 13,795, S1 3,483, S2 881 | as registered | |
| T | REENACT 243, INSERT 68, REPLACE_TEXT 45, other 3 | other 3 of 5 | the frame has only 3 |
| F | three length terciles: 9–64, 64–150, 150–713 characters | 20 each | |

**Two ledger operations have no date.** Both are 2022/5 (§ 214 (1) f) INSERT and § 298 (5)
REENACT). They take effect at the end of an emergency, on a day fixed by a Prime Minister's
decision, and no such decision is in the ledger. They count in no stratum.

## 2. Mode runs

### 2.1 Engine and inputs

**Engine.** `build/amend-apply` at a7e2b10. CI run 50233456816 passed all 14 jobs, including
`formal (A3)` (the lifecycle model and its correspondence) and both Windows jobs.

**Dates (47).** The 12 main dates, the 8 pair dates and the 40 ledger commencement dates plus
2022-06-01, merged.

**Events:**

| Mode | Events | Certain | Uncertain | Events SHA-256 |
| --- | ---: | ---: | ---: | --- |
| A | 343 | 249 | 94 | `4f39f8e7…` |
| B | 343 | 249 | 94 | `54bdcabf…` |
| C | 382 | 377 | 5 | `72540d86…` |

**Sealed.** Every input and output digest is in `modes/<M>/run-manifest.json`, and the
outputs are read-only.

| Manifest | SHA-256 |
| --- | --- |
| A | `323127b0…` |
| B | `f46aaf3f…` |
| C | `da9127be…` |

### 2.2 Deterministic replay: 100%

The driver and engine steps were repeated in Docker `ubuntu:24.04` with gcc 13.3, from
`git archive` of b5ada4a. All 3 event files and all 141 state files (47 per mode) are
byte-identical to the macOS arm64 (Apple clang) run.

### 2.3 Variants (not registered modes; reported separately)

| Variant | What it changes | Status |
| --- | --- | --- |
| `B-phase0b` | Phase 0b records (fix/a3-phase0b 8470539, CI run 50174007806 green) | pre-registered as a separate variant |
| `C-carrier` | mode C with an instruction's atomic group set to its carrier unit (for example 175. § (34)) instead of its carrier section | post hoc, after the registered C run showed that 2013/252 § 175's 43 operations are held together by one refused payload |
| `opt-A`, `opt-B`, `opt-C` | each mode with its held events applied as proposed (counterfactual) | the "withheld text" for P only (C5) |

## 3. Clarifications and deviations

**C1. Titles (§4).**
- The registration names subtitle and section titles. The Mt.'s sections have no titles.
- The universe takes the titles of every titled structural unit: subtitles, chapters and parts.

**C2. Ledger-inserted units (§4).**
- A ledger target that is not in the promulgated act is one unit, with its whole subtree.
- It enters the universe from its earliest ledger effective date.
- Its strata also count operations on its descendants.
- The ledger holds no full payloads, so the children inside a re-enacted payload are not split
  out before reading.

**C3. The U frame (§5).**
- "Unit-dates where the unit exists in the reader's reconstruction" cannot be known before
  reading.
- Each stratum is therefore drawn as a complete seeded permutation (seed
  `20261217/mt-phase2/U/<stratum>`).
- The readers take each permutation in order. A unit-date that does not exist in their
  reconstruction is recorded and replaced by the next one, until the allocation is met.
- The same applies to T, F and P (seeds `…/T/<op>`, `…/F/<tercile>`, `…/P/<mode>/<family>`).

**C4. Resolution (design §6 against §9).**
- The engine's proved semantics is narrower than design §6's wording. Its completions of an
  uncertain event include any operation on the target, so re-enacting the same unit does not
  resolve it.
- Only a re-enactment of a unit whose existence is determined resolves a descendant, for example
  a section re-enacted after an uncertain change to one of its paragraphs.
- This is the engine registered in §1 of the pre-registration. It is reported as it is, and its
  effect on determination is reported in §2.

**C5. The withheld text in P (§7).**
- The registration measures "the share of uncertain unit-dates whose withheld text would have
  been correct", but does not say what that text is.
- It is the text of the counterfactual run `opt-<mode>`: the mode's held events with a date
  and a payload, applied as proposed.
- Events without a date or a payload, and refusals, stay unapplied, so some P items have no
  candidate text. They are reported separately.
- In A and B, 91 events were applied this way. In C, only 1: its other held events have no
  payload.

**C6. P allocation (§5).**
- The 60 are split equally over the non-empty blocker families, and any remainder goes to the
  families with room.
- P is drawn from each mode's states, and the readers never see them.
- A and B have identical states, but their P samples have different seeds.

**D1. Mode C driver: chapter targets (deviation).**
- The registered driver passed the ledger's "XVII. Fejezet" (2016/49 repeal of chapter XVII)
  to the engine unchanged.
- The engine refused the whole event file with `bad address`, and produced no output.
- b5ada4a maps it to `fejezet:XVII`, the only change. It was made before any mode C output
  existed. Modes A and B were not affected.

**D2. Provenance output (deviation).**
- The registered engine's states have no per-unit provenance, so "Provenance: 100%" cannot be
  computed from them.
- c0f506d makes the harness also write `DATE.applied.json`, the applied event ids in
  application order. The engine (`src/apply`, under `formal/lifecycle`) is unchanged.
- Rerun at c0f506d, all 141 sealed state files are byte-identical. The applied lists are kept
  in `phase2/provenance/<M>/`.

**C7. T truth is the operation's own unit (§5).**
- The first readers' instructions asked for "the whole quoted text". When a provision quotes
  several units at once, readers differed: some gave the whole quotation, some only the item's
  unit.
- The third-reader instructions fixed it: the text the provision enacts for the entry's own unit,
  from its label.
- Every T disagreement was decided on that basis.

## 4. Readers

**First reading.**
- 29 packets of fresh blind readers produced 625 readings, covering 663 sample items: U 345
  with its reserve, P 180, T 78, F 60.
- Every answer parsed. U used 60/120/120 items, after skipping those the readers found did not
  exist.

**Third readers.** 38 disagreements went to 4 fresh third readers. They saw unlabelled
candidates and decided from the PDFs:
- 35 matched a candidate;
- 1 was written by the third reader;
- 2 were ruled non-existent (§ 47 b) and c) after the 2023 restructuring; the first reader had
  given the successor's text).

The results are in [mt-phase2-report.md](mt-phase2-report.md).
