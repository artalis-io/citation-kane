# A2b qualification for the freeze, 2026-12-15

The review of 2026-12-15 conditionally approved A2b for freezing. This
receipt shows each condition met, on the candidate frozen as
`a2b-frozen-2026-12-15`. The manifest
(`a2b-freeze-manifest-2026-12-15.json`) records:
- the candidate commit;
- the CI run that passed on that exact commit;
- the hashes of the pipeline, schema, scorer, corpus and reserve
  identities.

**Every figure here is a development figure.** The held-out measurement is
the fresh reserve, run after this freeze.

## The decisions

| # | Decision | Done | Where |
| --- | --- | --- | --- |
| 1 | Keep the self-target refusal. Distinguish lifecycle events, genuine internal operations and erroneous resolution. Audit ≥ 200 independently | Own sunset → a lifecycle event, not an edit. An internal provision → recognised, `unsupported_target`. An unbound designator → refused. Audit of 200 self-targets and 100 other refusals | `a2b-self-reference-audit-2026-12-15.md` |
| 2 | Explicit scope beside the canonical address; replay refuses an unestablished region | `ac_scope` (unit, opening, closing, title) per target. Recognition reads it per listed target, never from a sibling. Validator `AC_SCOPE`. Schema 3. The replay obligation is documented | `docs/design/a2b-acceptance.md`, `docs/gold-amendments.md` |
| 3 | Partial commencement refused; an independent challenge category | Refusal kept (`AM_INC_TIME_PARTIAL`). An independent annotator with no parser access selected and labelled 34 organic carriers (84 records) and wrote 12 synthetic instruments (51 records), negative controls included. Sealed, unread by the developer; organic and synthetic scored apart | `eval/reserve-a2b-partial/` (data) |
| 4 | Reserve and stopping rule | approved design; the order is fixed by the drawn identities; the labelling brief is written before the freeze | `docs/design/a2b-reserve.md`, `eval/reserve-a2b-labels/BRIEF-A2B.md` (data) |
| 5 | Formal bounds, assumptions, non-vacuity; validator correctness against evidence correctness | three claims kept apart; bounds, domains, property counts; cover goals all reached | `a2b-formal-2026-12-15.md` |
| 6 | The A2 CI failure recorded; overflow propagation | A2 correction written, A2 freeze untouched. Address construction succeeds in full or fails explicitly (`SEG_ADDRESS_FAILED`, inherited, refused as `address_failed`) | `a2-qualification-correction-2026-12-15.md`, `test/test_overflow.c` |
| 7 | Green CI on the signed candidate; affected checks rerun; freeze | below, and the manifest | |

## Measurements on the candidate

| Set (schema) | Accepted | Exact / supported gold | Incorrect accepted (critical / major) | Selective risk | End-to-end coverage | Atomic precision / recall |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| dev Labour Code (2 and 3) | 337 | 336 / 338 | 1 (0 / 1) | 0.003 | 0.994 | 0.997 / 0.995 |
| dev General (2 and 3) | 230 | 227 / 234 | 1 (0 / 1) | 0.004 | 0.970 | 0.968 / 0.955 |
| regression, 68 disjoint (2) | 45 | 44 / 49 | **0** | 0.000 | 0.898 | 1.000 / 0.961 |
| regression, all 74 (2) | 56 | 55 / 60 | **0** | 0.000 | 0.917 | 1.000 / 0.969 |

- Since the first A2b receipt, the Labour Code gains 2 exact records (an
  act found in an outer provision's opening words).
- On development, schema 3 changes nothing: the scope agrees wherever the
  gold states one.
- Each slice's one major error is a known text fault (mt-0129, 119-b).

## Corpus differential, frozen A2 against the candidate (42,238 instruments)

| | A2 | A2b |
| --- | ---: | ---: |
| edit records | 380,439 | 377,898 |
| accepted | 338,694 | 323,123 |

- **No carrier with a target in another instrument lost every record.**
  The 559 carriers with no A2b record held only targetless (553) or
  self-targeted (6) records.
- **Self-references in the candidate's output:**
  - internal, unsupported: 2,214;
  - unbound, refused: 1,777;
  - unbound and unaddressable for another reason: 92.
- **New acceptances against the previous A2b:** 1,474. A random 150 were
  checked against the text, and the instrument each resolves to is cited
  in its section (by number, or by a declared short name) in **150 of
  150**. That checks the instrument; the self-reference audit checked units
  on its sample (55 of 56 agree).
- **The run found and fixed one fault:** a `within` text cut at 120 bytes
  inside a character. The output is now valid UTF-8 on every instrument,
  and a fixture and a mutant guard it.

## Checks on the candidate

| Check | Result |
| --- | --- |
| `make check` (unit tests; validator mutants 46/46; parser mutants 40/40 and overflow 4/4; the scorer's 12 mutants; measure, finder and score self-tests) | pass |
| `make sanitize` | pass |
| GCC 14 (`make CC=gcc-14 all`), MinGW (library and tests) | pass (`test_overflow.c` builds only with its small buffer, by design) |
| `make lint`, format | pass |
| `make seg-gold-check` | 14,694 units, precision and recall 1.0 |
| `make amend-gold-check` | 663 lines, 0 failures |
| `make amend-regression` | 0 incorrect accepted |
| `make finder-gate` | 273 losses, 0 failing |
| `formal/accept` | Lean: 14,610 table rows (no axioms), 6 general theorems, 3/3 C mutants. CBMC: 0 of 1,016 failed in both checks; cover goals 25/25 and 31/31 |
| `formal/text` | reviewed against `117b162`; pass |
| CI on the candidate | recorded in the manifest (run id, success) |

## Known limits carried into the evaluation

- **Partial commencement** is refused, not split.
- **"5. § (1) bekezdés nyitó szövegrészében és 6. § (2) bekezdésében":**
  the scanner drops the first of two citations joined after a scope phrase.
  That is a missed target, not a wrong one.
- **Title scope:** a change in a title is unsupported, by the format's
  convention. Its marker duplicates the older title marker, so the parser
  mutant that removes it alone survives; it was dropped from the suite and
  recorded.
- **Erroneous self-references** whose designator lies beyond the carrier's
  provision ancestors are classed internal. They are still not accepted.
