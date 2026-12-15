# Formal checks

`make formal-check` (`tools/formal.py`) runs bounded model checking of the C
code with CBMC and proofs with Lean 4.19.0 (`CIK_LEAN`, or
`tools/formal.py --fetch DIR` for the pinned build). It follows the layout of the other
Artalis libraries (Xlm Rose, Inkleberry Finn): one directory per area, each
with:
- `harness.c`: the CBMC checks, one `check_*` function each;
- the Lean model and its `*Data.lean` tables, exported from the real C
  functions by the area's `driver.c` (where the area has one);
- `checks.json`: the checks the runner runs, with their loop bounds;
- `source-map.json`: the reviewed SHA-256 of every C file the area stands
  for.

The tool versions and checksums are pinned in `tools.json`.

| Area | Model | What is established |
| --- | --- | --- |
| [`text`](text) | `Roman.lean` | The scanner's Roman numerals (`roman_write` and `read_roman` in `src/scan/scan.c`), which read article and structure labels. Tables exported by `driver.c` (`decide`, no axioms): `roman_write` spells every value 1–3999 canonically (`writeTable1`, `writeTable2`). On every string of 1–4 numeral letters, `read_roman` accepts exactly what the specification `parse` accepts, with the same value (`readTable1`, `readTable4`, with `readCoverage`). It reads back every canonical numeral (`canonTable`), and `parse` reads every canonical spelling back (`roundTrip1`–`roundTrip4`). Proved for words of any length: `parse` accepts only canonical spellings (`parse_canonical`). Canonical spellings of 1–3999 are at most 15 letters (`toRoman_length`), so `read_roman`'s 15-letter scan and `roman_write`'s 16-byte buffer suffice. C mutant: without the canonical-spelling check, `readTable1` fails. |
| | `harness.c` (CBMC) | `cik_utf8_valid`, on every input of 1–4 bytes, reads only the bytes available. It accepts exactly well-formed UTF-8: shortest form, no surrogates, nothing above U+10FFFF, every ASCII byte. The scanner's text view (`view_build`, with the folding of `cik_fold_char`), on every input of 0–6 bytes, reads and writes in bounds and never grows the text. Its offset map is in order, points into the input at character starts, and maps the end to the input's length. |
| [`table`](table) | `Dates.lean` | The calendar check of `cik_date_parse`: for every year 1000–9999, the days of February it accepts are exactly 1..28, or 1..29 in Gregorian leap years (`febTable`, with `febCoverage`; no axioms). The rule repeats every 400 years (`febDays_period`), and the century rule holds (`centuries`). C mutant: a leap rule without the century exception fails `febTable`. |
| | `harness.c` (CBMC) | `cik_date_parse`, on every 11-byte string, reads within it and accepts only the `YYYY-MM-DD` shape with a year from 1000. It never accepts a day past the month's end, and accepts every calendar date other than 29 February, which `Dates.lean` covers. `cik_abbrev_find`, over every sorted table of up to 3 entries of up to 2 bytes and every key of up to 2 bytes, returns exactly the run of entries equal to the key, and reads only inside the table. |
| [`quote`](quote) | `Quote.lean` | The quote matcher of `cik_check` (`find_parts`). The table exported by `driver.c` covers 10,190 cases over {a, b}: quotes of 1–4 letters as one part against texts of 0–7 letters, and quotes of 2–3 letters split into two parts at every cut against texts of 0–6 letters. On every case (`matchTable`, with `matchCoverage`; no axioms), the C reports a match exactly when leftmost greedy matching succeeds. On a mismatch, its quote offset is the failing part's start plus the longest proper prefix of that part found after the previous match, and its text offset is that prefix's earliest end. Proved for texts and quotes of any length: leftmost greedy matching succeeds exactly when the parts occur in order without overlapping (`greedy_complete`), so `find_parts`'s single forward pass is a complete search. C mutant: a KMP fallback that restarts at 0 fails `matchTable`. |
| | `harness.c` (CBMC) | Quote normalisation, on every valid UTF-8 quote of 0–3 bytes (`…`, `...`, any 3-byte character): it reads and writes in bounds and never grows the quote. The parts lie in order inside the output, none empty, within the `n/3 + 2` that `cik_check` allocates, and `locate` maps every output offset back into the input. The matcher (`find_parts`), on byte buffers for a quote of 1–3 bytes in one or two parts and a text of 0–5 bytes: it is in bounds, and agrees with a naive leftmost search. A mismatch lies inside both buffers. |
| [`accept`](accept) | `Accept.lean` | The acceptance validator (`src/accept/accept.c`, A2b; A2c adds the verifier's confirmations: `verifiedTable`, `verified_required`). The model follows the invariants of `docs/design/a2b-acceptance.md`, not the C. Tables exported by `driver.c` from the real clauses (`decide`, no axioms), over every operation, unit, evidence kind and time kind, past their ranges too: evidence locality (`localTable`), one target (`targetTable`), target count and mixed acts (`countTable`), texts (`textTable`), labels (`labelTable`), time (`timeTable`), recognition's markers (`markerTable`), and the class of every combination of the refusal groups (`classTable`), with `coverage`. Proved for every refusal set: accepted exactly when empty (`class_supported_iff`), and adding any bit never gives acceptance (`refusal_monotone`). Evidence elsewhere is never local, so no target is evidenced by a sibling's text (`no_inheritance`, `local_kinds`); a missing target always refuses (`targets_required`); a time is accepted exactly when it is a well-formed date with its clause and not before promulgation (a court's annulment exempt), or a target's commencement for a pre-commencement change (`time_accepted`). C mutants: parent evidence in the carrier fails `localTable`; a retroactive date accepted fails `timeTable`; a time class over a target refusal fails `classTable`. |
| | `harness.c` (CBMC) | `cik_accept` on every input, every byte free (unterminated strings, any target count): it reads only inside the input; it is supported exactly when no refusal bit is set; the refusal is the union of the groups (`check_accept_total`). Whenever it supports an edit, the design's invariants hold, restated in the harness independently of the C: one to eight targets of one instrument, none the amending instrument, each evidenced inside its own carrier, parent's opening words or new text; the operation's texts inside the carrier; and a time of the right kind and shape, with its clause, not before promulgation (`check_accept_sound`). |
| [`commence`](commence) | `Commence.lean` | Commencement by typed selectors (A2c, C1): the reference semantics, written before the C resolver (`cik_vf_resolve`, `src/verify/commence.c`). `CommenceDefs.lean` holds the definitions; the theorems hold for every clause set and location: an accepted time is a covering clause's date (`sound`), never from a clause that excepts the carrier (`exception_sound`), the same as every covering clause of equal specificity (`unique`); a sibling's selector never covers the carrier (`isolation`, `isolated_never_applies`); an unrelated clause changes nothing (`frame`); a covering clause at least as specific with another time always invalidates the old date (`invalidation`); with non-vacuity examples for every result and two witnesses of non-monotonicity in the evidence. Correspondence: a bounded table of 1,170 rows exported by `driver.c` (`decide`, no axioms; `oneTable`, `twoTable`, `coverage`), and an executable differential: 100,000 random clause sets, the C against `resolve` run as a program (`CommenceRun.lean`, `lean --run`). C mutants: exceptions ignored and the first-wins ambiguity fail `twoTable`; siblings inheriting fail `oneTable`. |
| [`scope`](scope) | `Scope.lean` | The no-broadening invariant (A2c): an accepted operation never acts on a broader unit than the source designates. `cik_vf_scope` (`src/verify/scope.c`) decides whether the verifier's own reading of a designation names a target. The reference semantics is `ScopeDefs.lean`. Proved for every path set and target: a confirmed target is named by an exact path (`sound`). It has a unit, inside the designated range, at every level the path designates (`no_broadening`). It has no level below the designation (`no_narrowing`). If every path naming the target is inexact, because the designation goes on in a form the grammar does not hold (a sentence, "48a. pontja", a named part), it is never confirmed (`inexact_never_confirms`). `confirmed_exact` combines them. Witnesses reach every result (`witness_exact`, `witness_range`, `witness_mixed`). Counterexamples show that a parent, a child, a sibling, an inexact parent ("3. § 48a. pontja") and a title are never confirmed. Correspondence: 2,610 table rows exported by `driver.c` (`decide`, no axioms), and 100,000 random cases run against `scope` (`ScopeRun.lean`). C mutants: an inexact path confirming fails `inexactTable`; a parent named by a deeper path and a range ignored fail `exactTable`. Out of scope, as separate obligations: that the chain reads the source correctly, and that the exactness flag is set wherever the designation goes on (`tools/verify_mutants.py`, the C5 controls, the audits). |
| [`destructive`](destructive) | `Destructive.lean` | Destructive-scope conservation (A2c step 4) for the operation decision. `cik_vf_op_decide` (`src/verify/opdecide.c`) decides from facts the verifier reads about an instruction. The facts are assumed read correctly; their extraction is checked by `tools/verify_mutants.py` and the controls. The reference semantics is `DestructiveDefs.lean`. Proved for every combination: a confirmed destructive operation affects no more than the source authorises (`contained`); a confirmed repeal affects exactly the unit, so a deletion of quoted words is never a repeal (`repeal_exact`); text operations use their designation's own pair (`text_paired`); the verb decides between insertion and re-enactment (`insert_verb`, `reenact_verb`); no target read from quoted text is confirmed, so a historical amendment or a footnote inside new wording is no operation (`no_quoted_target`); only a court annuls (`annul_court`); a stray closing mark leaves the operation unread (`stray_unread`). Each prohibited reading has a witness. Correspondence: all 2,816 fact combinations exported by `driver.c` (`table`, `decide`, no axioms). C mutants: a payload repealed, pairing ignored, a quoted target, and an annulment by anyone each fail `table`. A sentence read as a paragraph, or a point read as a section, is the `scope` area's (`no_broadening`, `inexact_never_confirms`). |

## How the checks run

- **Tables.** Each `*Data.lean` table is exported from the real C functions
  by the area's `driver.c`, which includes the library sources it exports
  from. The runner rebuilds the driver, requires its output to equal the
  committed table, and checks the table and the model with Lean 4.19.0. The
  run has a 64 MiB stack. Every table theorem is proved by `decide` and must
  depend on no axioms at all; the runner prints the axioms to show this. The
  general theorems use only `propext` and `Quot.sound`. The larger tables are
  checked in parts: one `decide` over a whole table needs up to 6.6 GB in the
  kernel.
- **C mutants.** For each area, the runner applies a one-line edit to a copy
  of the library and rebuilds the driver from it. It regenerates the table,
  and Lean must then fail in the named theorem. This shows that the proof
  depends on that piece of C.

- **Bounds.** CBMC runs every check with these checks enabled: bounds,
  pointer, pointer overflow, signed overflow, shift, division and pointer
  primitives. It also runs unwinding assertions, so a loop bound that is too
  small fails instead of passing silently.
- **Concrete lengths.** Each harness checks every input length up to its
  bound one at a time, with nondeterministic bytes. A single symbolic length
  makes the allocations and offset maps array terms, which took the view
  check past 6 GB.
- **Stubs.**
  - `vsnprintf` is stubbed in `common.h`: the error text that `cik_fail`
    formats is C library work, and the error paths are still taken.
  - `CIK_CBMC_NO_BUILTIN` replaces the 347-entry built-in table with one
    entry. No harness reads it, and its objects slow every pointer check.
- **Review gate.** `source-map.json` pins the reviewed hash of every C file
  an area stands for. A change to one of them fails `make formal-check` until
  someone reviews the area against the new code and runs
  `tools/formal.py --review`.
- **Limits.** Jobs run one at a time. `--rss-mb` (6 GB) and `--timeout`
  (30 minutes) cap each one, so it is safe on a laptop.

## Not covered

- **The scanner's grammar.** Instrument, unit, list and range recognition
  are not modelled. Tests, the gold sets and fuzzing cover them.
- **The scanner beyond the text view.** The full scan is not model-checked.
  The adversarial-input timings in the C3 and C5 receipts cover its
  linearity.
- **Bounded tables.** CBMC and the Lean tables hold only on their bounded
  inputs. The general Lean theorems hold for every length, but they are
  about the specifications; the tables tie the specifications to the C on
  their domains.
- **Matching letters.** The matcher's table uses two letters. KMP compares
  bytes only for equality, and two letters give every overlap pattern at
  these lengths. CBMC covers arbitrary bytes at smaller sizes.
