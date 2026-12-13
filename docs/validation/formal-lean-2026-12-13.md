# Receipt: Lean models of the Roman numerals, the calendar check and the quote matcher

Date: 2026-12-13. Host: macOS 26.6.2 (M1 Max), Lean 4.19.0 (the build pinned
in `formal/tools.json`, the same as Xlm Rose), CBMC 6.11.0. Branch
`feat/c0-gold-sets`, on top of `75c1b0b`.

## What exists

The Lean models sit beside the CBMC harnesses in the same areas of
`formal/`, in the layout of the other Artalis libraries:
- `driver.c` exports a table from the real C functions;
- `*Data.lean` is the committed table;
- the model and its theorems;
- `checks.json` lists the theorems, those that must be axiom-free, and the C
  mutants.

`tools/formal.py` does the following for each area:
1. rebuilds the driver;
2. requires its output to equal the committed table;
3. checks the table and the model with Lean;
4. prints the axioms of every table theorem and requires them to be none;
5. runs each C mutant, which must make Lean fail in the named theorem;
6. runs the area's CBMC checks.

| Area | Model | Tables (`decide`, no axioms) | General theorems (any length; `propext`, `Quot.sound`) | C mutant, rejected in |
| --- | --- | --- | --- | --- |
| `text` | `Roman.lean` | `roman_write` for 1–3999; `read_roman` on all 2,800 words of 1–4 numeral letters and on every canonical numeral; the parser reads every canonical spelling back | `parse_canonical`: only canonical spellings are read, for words of any length. `toRoman_length`: at most 15 letters for 1–3999, the bound that `read_roman`'s 15-letter scan and `roman_write`'s 16-byte buffer rely on | no canonical-spelling check: `readTable1` |
| `table` | `Dates.lean` | `cik_date_parse`'s February for every year 1000–9999: exactly 1..28, or 1..29 in Gregorian leap years | `febDays_period`: the rule repeats every 400 years; the century rule | leap rule without the century exception: `febTable` |
| `quote` | `Quote.lean` | `find_parts` on 10,190 cases over {a, b}: match exactly when leftmost greedy matching succeeds; mismatch offsets as specified (longest proper prefix of the failing part, its earliest end) | `greedy_complete`: leftmost greedy matching succeeds exactly when the parts occur in order without overlapping, so the single forward pass is a complete search | KMP fallback restarting at 0: `matchTable2` (parts 2–5 fail) |

## Checks run

`tools/formal.py`, one job at a time, with RSS capped at 6 GB:

| Area | Lean data | Lean model | Axioms | Mutant | CBMC |
| --- | --- | --- | --- | --- | --- |
| text | pass, 23 s, 1.0 GB | pass, 101 s, 5.3 GB | 11 table theorems axiom-free | rejected (72 s) | both pass (C5 receipt) |
| table | pass, 40 s, 0.9 GB | pass, 14 s, 2.1 GB | 3 axiom-free | rejected (8 s) | both pass |
| quote | pass, 58 s, 1.2 GB | pass, 96 s, 4.5 GB | 7 axiom-free | rejected (31 s) | both pass (19 and 5 min) |

## How it got there

- **Packed rows.** The first tables, one number per letter, took Lean over
  its heartbeat limit just to elaborate. Rows are now packed as in Xlm Rose:
  - Roman words in base 8;
  - matcher words as 2^length plus their letters in binary.
  The data files disable the heartbeat limit; elaboration is bounded work.
- **Tables in parts.** One `decide` over a whole table needed up to 6.6 GB
  (`roundTrip` over 3,999 values; the matcher's coverage map over all 10,190
  rows). The tables are split into parts of 1,000–2,000 rows, and the
  matcher's coverage is folded into each part. That brought the peaks to
  5.3 GB and 4.5 GB.
- **The matcher's mutant.** At first it named the wrong theorem: the overlap
  cases that need KMP's fallback come only with the longer quotes, so the
  mutant fails parts 2–5, not part 1. The runner now maps Lean's error lines
  to the enclosing theorems.
- **The axiom check.** It first passed when no `#print axioms` line came
  back at all. It now requires a "does not depend on any axioms" line for
  every table theorem.

## Not covered

- **The tables are bounded.**
  - The matcher's table uses two letters and short inputs. KMP compares
    bytes only for equality, and CBMC covers arbitrary bytes at smaller
    sizes.
  - The Roman reader's table covers every word of up to 4 letters and every
    canonical numeral, not every longer non-canonical word.
  - The date table covers February; CBMC covers the other months.
- **The general theorems are about the specifications.** The tables tie the
  specifications to the C on their domains; nothing extracts Lean from the
  C.
- **The scanner's grammar** (instruments, units, suffixes, lists, ranges) has
  no model yet. Version 2's amendment grammar is the natural point to add
  one.
