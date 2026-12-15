# A2c step 1: canonical addresses, address completeness (C5) and the carrier's rebuilt address (item S), 2026-12-15

Development data only. The A2b freeze, its tag, receipts, labels and
predictions are unchanged. Nothing here touches a fresh reserve.

## What was built

| Component | Where | What it does |
| --- | --- | --- |
| Canonical addresses | `src/addr` | the typed path of design § 2: an instrument key, containers (book, part, chapter, subtitle), then the units proper. `cik_addr_parse` and `cik_addr_format` are exact inverses on the gold grammar (`docs/gold-format.md`, unchanged). Label order (numbers, suffixes, dotted points, letters, Roman numerals) and containment are defined on the typed path, never on strings |
| The independent verifier | `src/verify` | re-reads the evidence from the text with its own grammars. It includes only `verify.h`, calls only `src/addr` and `src/core`'s allocation helpers, and never the parser's, segmenter's or quotation analysis's readers; `tools/lint.py` enforces this |
| C5, address completeness | `check_address` | reads the designator chain at each target's evidence, continuing past the parser's span: "11. § (4), (5), 14. § (1) bekezdésében" names § 11 (4), § 11 (5) and § 14 (1). For a list item, the parent's chain is refined by the item's own designators. A label evidence must equal the new unit's label ("3.7.", never "3."). A target address outside the canonical grammar is contradicted |
| Item S, the carrier's address rebuilt | `check_carrier`, `cik_vf_prepare` | rebuilds the carrier's path from the lines that open units, outside quotations, by the verifier's own quotation tracking: the carrier must open with its own label, each ancestor must be the nearest preceding unit of its kind, and no paragraph may lie between a section and a point the address puts directly under it |
| The kernel's requirement | `src/accept` | `ac_input.confirmed` holds the verifier's confirmed checks; `cik_accept_verified` refuses with `verify_address` or `verify_carrier` when a required one (`AC_VC_REQUIRED`) is unconfirmed. Unread and contradicted both refuse |
| Output | `amend-dump` | each record carries `"verify": {"address", "carrier"}` (unread, confirmed, contradicted) and `"acceptance"` |

**The verifier's own quotation tracking** (an early part of assurance item
Q). Gazette texts sometimes lack a closing ”, which would hide every later
line. Three resynchronisations close a runaway quotation. Each is counted
(`vf_context.resyncs`) and each has a control and a mutant:
- at the instrument's own next section, by number;
- at the own list's next item, after a line ending an instruction ("…
  szöveg,");
- at the own section's next paragraph, after a line closing a quotation.

A wrong resync can only make the verifier's structure disagree with the
segmenter's, so it refuses; it cannot make the two agree on a wrong address.

**Grammar points found on the corpus** and settled in the verifier:
- "(1) és (2) bekezdés b) pontjában" names both readings: (1) b) and (2) b),
  and (1) with (2) b);
- the minus sign "−" as a range dash;
- a citation broken over a line ("f) pontjában,", "9.1. és 10.1.
  pontjában", "8. számú melléklet I. fejezet") opens no unit;
- an annex heading ends in "-hoz", "-hez" or "-höz";
- a section is never found past an annex heading;
- a court decision's carrier is the decision itself.

## Controls, mutants, formal

| Check | Result |
| --- | --- |
| `test_addr` | the gold grammar's shapes round-trip; 14 negative controls (the chl-0021 slip "§ 97. § (14)", English "annex 3", two paragraphs, three points, leading zeros, containers out of order and others) rejected; label order; isolation and containment controls |
| `tools/addr_roundtrip.py` over every label set | of 3,570 distinct addresses, 3,544 round-trip byte for byte. The 26 rejects are the 9 chl-0021 slips and the 17 free-form addresses of the partial-commencement annotator ("annex 16 part B", "chapter IV/A"), none canonical |
| `test_verify` | positive and negative controls per rule; the negative controls are the held-out failures' shapes (res-0016-e, res-0257, res-0131) |
| `tools/verify_mutants.py` | 24/24 one-line mutants of `verify.c` rejected. Two guards are documented as second safeguards, not mutants (their removal changes no verdict) |
| `test_accept`, `tools/accept_mutants.py` | verifier controls for every operation; 50/50 kernel mutants rejected (4 new) |
| `tools/amend_mutants.py` | 39/39. "point in an act" is now a second safeguard: the verifier refuses the same malformed address, so the mutant is documented, not run |
| `make check`, `make lint` | pass |
| formal area `accept` | the model, driver, harness and checks extended for the verifier group (`verified`, `verifiedTable`, `verified_required` with a non-vacuity example; CBMC: an accepted edit has every required confirmation; a new C mutant). Reviewed (`--review`). **Not yet run**: another session's long CBMC job was using the machine (load average above 200), and formal jobs run one at a time. It is run before the next step closes |

## Regression: the 47 held-out errors (`tools/a2c_regress.py`)

**Demonstrated prevented: 6 of 47** (all critical), against 0 for the frozen
A2b:
- res-0016-e, res-0257: refused (C5);
- res-0131-a, -b, -c, -d: no longer accepted (C5: the item names a subtitle
  by its title and points the target lacks).

The other 41 belong to later steps (commencement 25, governing instrument
11, quotation and operation 4, extraction 1), as the matrix predicts.

## Development data, against the frozen A2b

| Set | Incorrect accepted (critical / major) | Supported exact | Accepted |
| --- | --- | ---: | ---: |
| A2b reserve (314 sections), A2b | 47 (45 / 2) | 232 / 300 | 284 |
| A2b reserve, step 1 | **41 (39 / 2)** | 232 / 300 | 278 |
| A2 reserve, A2b | 0 | 55 / 60 | 56 |
| A2 reserve, step 1 | 0 | 55 / 60 | 56 |
| challenge (annotation-corrected labels), A2b | 37 (33 / 4) | 315 / 710 | 391 |
| challenge, step 1 | **33 (29 / 4)** | 315 / 710 | 387 |

Partial-commencement set, step 1 against A2b: identical in every category
(organic 70 / 8 / 5 / 1, synthetic 35 / 7 / 9 / 0, corrected scoring).

**No collateral on the labelled sets:** no supported gold edit that A2b
accepted exactly is refused, and no new incorrect acceptance appears.

## Corpus differential (42,238 instruments)

`tools/corpus_run.py`, against the A2b build run over the same corpus
(`eval/a2c-corpus/`, local; 377,901 records in both):

| | A2b | Step 1 |
| --- | ---: | ---: |
| accepted | 323,124 | 321,074 |
| newly refused | | **2,050** (0.63%), in 552 instruments |
| of which `verify_address` / `verify_carrier` | | 1,583 / 470 (3 records carry both) |
| newly accepted, or accepted with any field changed | | 0 |

**Stratified audit of the newly refused** (seeded sample of 80, seed 2;
each read against the text):

| Refused for | Sampled | A real error A2b accepted | Collateral (a correct record refused) |
| --- | ---: | ---: | ---: |
| address (C5) | 61 | **60**: a dropped paragraph, point or subpoint; a parent's address without the item's designators; a non-canonical address ("(6a)" with no section, "25/B."); a unit named by its title; one law named in a decree's title (a C2 error caught by C5) | 1: a pending instruction whose `instruction_acts_on` the parser left empty (the convention, not modelled for that shape) |
| carrier (S) | 19 | **3**: a citation broken over a line taken by the segmenter for a list item ("… 18. § és\n1. számú melléklet …", "\n5. alpontjában", "\n1. alpontja") | **16**: the verifier's own quotation tracking hides the carrier after a gazette text's unbalanced marks |
| **all** | **80** | **63 (79%)** | **17 (21%; Wilson 95%: 14–32%)** |

**Estimated over the 2,050:** about 1,600 incorrect accepted records
removed (target or address errors), and about 430 correct records lost,
nearly all through item S.

**What remains for item S:** the carrier check is conservative, but
84% of its corpus refusals are collateral. It was tightened four times on
the corpus during this step (runaway quotations at the next own section,
list item and paragraph; reference continuations; annex headings), and the
remaining cases are unbalanced quotations in the gazette text. Step 4
(assurance item Q) revisits the verifier's quotation tracking; until then,
these refusals are counted as coverage loss.

**A triage pass before the final run** (seed 1, 40 records) found the four
verifier faults fixed above (the minus-sign range, path overflow on long
lists, a court decision's carrier, reference continuations), and no other
class.

## Commencement (step 2, begun)

- **Lean before C.** The reference semantics (`formal/commence/Commence.lean`)
  was committed first (`0965a59`), its theorems proved for every clause set:
  soundness, exception soundness, uniqueness, isolation, frame and
  invalidation, with non-vacuity examples and the two non-monotonicity
  witnesses. Exceptions by name ("– a 3. § kivételével –") were added to the
  model afterwards and every proof rechecked.
- **The C resolver** (`src/verify/commence.c`, `cik_vf_resolve`) transcribes
  `resolve` function for function.
- **Formal area `commence`** (`make formal-check`), passing in 178 s:
  - a bounded table of 1,170 rows, every selector, time, flag and exception
    form, checked by `decide`;
  - an executable differential, 100,000 random clause sets compared with
    the Lean specification run as a program (`lean --run`): 0
    disagreements;
  - 3 C mutants (exceptions ignored, siblings inherit, the first clause
    wins over an ambiguity), each rejected in its table.

  A planted mutant also showed the differential catches disagreements
  (1,481 of 20,000).
- **Not yet built:** the clause grammar (text to clauses), the verifier's
  own date reading (assurance item D), and the comparison with the
  parser's time, with correction. Until they exist, nothing about dates
  changes in the output.
