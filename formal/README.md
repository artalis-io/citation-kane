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
