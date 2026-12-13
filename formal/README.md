# Formal checks

`make formal-check` (`tools/formal.py`) runs bounded model checking of the C
code with CBMC and proofs with Lean. It follows the layout of the other
Artalis libraries (Xlm Rose, Inkleberry Finn): one directory per area, each
with:
- `harness.c`: the CBMC checks, one `check_*` function each;
- the Lean model and its `*Data.lean` tables, exported from the real C
  functions by the area's `driver.c` (where the area has one);
- `checks.json`: the checks the runner runs, with their loop bounds;
- `source-map.json`: the reviewed SHA-256 of every C file the area stands
  for.

The tool versions and checksums are pinned in `tools.json`.

| Area | Checks | What is established |
| --- | --- | --- |
| [`text`](text) | `check_utf8_valid`, `check_view_build` (CBMC) | `cik_utf8_valid`, on every input of 1–4 bytes, reads only the bytes available. It accepts exactly well-formed UTF-8: shortest form, no surrogates, nothing above U+10FFFF, every ASCII byte. The scanner's text view (`view_build`, with the folding of `cik_fold_char`), on every input of 0–6 bytes, reads and writes in bounds and never grows the text. Its offset map is in order, points into the input at character starts, and maps the end to the input's length. |
| [`table`](table) | `check_date_parse`, `check_abbrev_find` (CBMC) | `cik_date_parse`, on every 11-byte string, reads within it and accepts only the `YYYY-MM-DD` shape with a year from 1000. It never accepts a day past the month's end, and accepts every calendar date other than 29 February; the leap rule is in the unit tests. `cik_abbrev_find`, over every sorted table of up to 3 entries of up to 2 bytes and every key of up to 2 bytes, returns exactly the run of entries equal to the key, and reads only inside the table. |
| [`quote`](quote) | `check_quote_normalise`, `check_kmp` (CBMC) | Quote normalisation, on every valid UTF-8 quote of 0–3 bytes (`…`, `...`, any 3-byte character): it reads and writes in bounds and never grows the quote. The parts lie in order inside the output, none empty, within the `n/3 + 2` that `cik_check` allocates, and `locate` maps every output offset back into the input. The matcher (`find_parts`), on byte buffers for a quote of 1–3 bytes in one or two parts and a text of 0–5 bytes: it is in bounds, and finds the parts exactly when a naive leftmost search finds them in order. A mismatch lies inside both buffers. |

## How the checks run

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
- **CBMC's bounds.** CBMC holds only on its bounded input sizes. The Lean
  proofs, planned next, are meant to hold for every length where the
  property can be stated over a model.
