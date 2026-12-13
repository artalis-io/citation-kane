# C5 receipt: hardening and 0.1.0

Date: 2026-12-13. Host: macOS 26.6.2 (M1 Max), Apple clang 17.0.0, Homebrew
LLVM 22.1.8, MinGW-w64 GCC (cross), CBMC 6.11.0, Python 3. Branch
`feat/c0-gold-sets`, on top of `62b0d89`.

## What exists

- **Version:** `VERSION` (0.1.0). `cik_version()` and `cik_api_version()`
  are new public functions; `make check` compares both with `VERSION`.
- **Shared library:**
  - `libcik.so.1` (soname, version script), `libcik.1.dylib` (exported
    symbols list) and `libcik-1.dll` (with import library `libcik.dll.a`);
  - all three export exactly the 14 functions in `config/cik.exports`;
  - the static archive defines nothing outside `cik_`.
- **ABI fixture:**
  - `test/abi_contract.c` prints every public layout and value (94);
  - `test/fixtures/abi-1.json` pins them;
  - `tools/check_abi.py` also fails when the header declares a member or
    constant that the probe misses.
- **Install:**
  - `make install` and `uninstall` cover the header, both libraries,
    `cik-scan` and `cik.pc`;
  - `make install-check` builds a consumer of the staged install as C11 and
    as C++, links it statically, dynamically and through pkg-config, and runs
    each. The consumer scans, resolves through the built-in table, and checks
    with a quote.
- **Gates:** `make gates` (`tools/score.py --gates`) fails when a gold set
  misses its design § 10 gate.
- **Lint** (`make lint`):
  - `tools/lint.py` keeps stdio, exit, the environment and direct allocation
    out of `src/`. It also rejects non-C11 library calls, the class of the
    `strnlen` bug below. Its self-test plants 15 violations;
  - `tools/format.sh` pins clang-format 22.1.8; all sources were formatted
    once (whitespace only).
- **Sanitizers:**
  - `make sanitize` runs ASan + UBSan, or UBSan alone with Apple clang,
    whose ASan hangs;
  - `make thread-sanitize` runs the tests under TSan;
  - the new `test/test_threads.c` runs eight threads on one context, each
    scanning and checking 200 times. Every thread must reproduce the
    single-threaded digests.
- **Fuzzing:** `make fuzz` runs both targets under libFuzzer, seeded from
  the gold sets and the fixture (`tools/fuzz_seeds.py`). `fuzz/lsan.supp`
  suppresses only libFuzzer's own RSS thread.
- **Formal** (`make formal-check`, `tools/formal.py`): CBMC checks in
  `formal/text`, `formal/table` and `formal/quote`, with a source-map review
  gate, one job at a time with RSS and time caps. Results below.
- **CI** (`.github/workflows/ci.yml`):
  - host jobs on Linux x86-64 (GCC, clang), Linux arm64 (GCC) and macOS:
    check, gates, ABI, install;
  - ASan + UBSan, fuzz-smoke and libFuzzer;
  - TSan on ubuntu-22.04;
  - lint;
  - CBMC;
  - Windows MinGW-w64 (GCC, clang).
  It runs from the first push; this receipt records only local runs.
- **Hardening of the programs:** `-fstack-protector-strong`; on Linux also
  `_FORTIFY_SOURCE=2`, PIE and `relro,now,noexecstack`.
- **`AGENTS.md`, `CLAUDE.md` and a rewritten `README.md`.**

## Audit

An independent audit ran on a clone of `62b0d89`. It reported no
memory-safety defects; it did report a portability bug, a contract gap and
performance findings. It confirmed each finding with a driver:

| # | Finding | Resolution |
| --- | --- | --- |
| 1 | `strnlen` in `check.c` is POSIX, not C11; glibc hides it under `-std=c11`, so Linux builds would fail | replaced by a bounded loop; lint now rejects such calls |
| 2 | Some inputs scan 30–65 times slower than prose (list labels such as `1.-2., ` repeated: about 2.3 µs a byte), still linear; the view takes about 9 bytes per input byte | documented in `cik.h` beside `cik_scan`, with the advice to bound untrusted input; not changed before the release |
| 3 | `cik_date_parse` accepted `2023-02-31` (any day up to 31) | dates are checked against the calendar, leap years included; tests and the CBMC harness cover it |
| 4 | Caller abbreviations the scanner can never match were accepted silently (a no-break space, `õ`, a lower-case start, four words, a trailing `:`) | entries are folded as the text is (no-break space, `õ`/`û`, quotation marks), and entries that still cannot match fail with `CIK_ERROR_INVALID_ARGUMENT`; documented and tested |
| 5 | Two error cases of the check API were undocumented: a quote with nothing to compare, a source text over the limit | documented in `cik.h` |
| 6 | `cik_last_error()` kept a stale message after a later success | every entry point clears it; documented and tested |

The audit also checked, and found clean:
- failure of every allocation in turn (116 call sites reached), with no leaks
  and `*out` cleared each time;
- TSan with six threads;
- the scanner's fixed-size arrays and limits;
- the hash map;
- check.c's buffer sizing, KMP and offset location;
- integer arithmetic.

Found during C5 itself:
- **Quotation marks around a quote:** the installed consumer passed
  `„kárt okoz, köteles”` with its marks and got a mismatch. A caller cutting
  a quote from a document will often include them, so one pair of marks
  around the whole quote is now ignored; marks inside still count. This is
  documented and tested.
- **Portability:** the MinGW cross-build found a signed/unsigned comparison
  (GCC's `-Wsign-compare`) and an LLP64 narrowing in the thread test. Both
  are fixed.
- **libFuzzer leak report:** libFuzzer reported a leak in its own RSS
  thread; it is suppressed by name.

## Checks run

| Check | Result |
| --- | --- |
| `make check` (Apple clang): `test_scan`, `test_check`, `test_threads`, gold validation, table current | pass |
| `make gates` | pass on all three sets: 1.000 / 1.000 / 1.000, 1.000 / 1.000 / 1.000, 1.000 / 1.000 / 0.991; no wrong confident answers |
| `make abi-check` | 94 layouts and values match; 14 exports; static archive in `cik_` |
| `make install-check` | static C, C++, shared and pkg-config consumers pass |
| `make lint` | pass, self-test 15 / 15 |
| `make sanitize` with Homebrew clang 22: ASan + UBSan, tests and scores | pass; all three tests and a corpus pass (32,839 citations) also clean under LeakSanitizer |
| `make thread-sanitize` with Homebrew clang 22 | pass, no reports |
| `make fuzz-smoke` | 200,000 inputs per target, pass |
| `make fuzz`, libFuzzer with ASan + UBSan + LeakSanitizer, 120 s per target (Homebrew clang 22) | scan: 1,124,503 runs (1,558 edges), then 715,573 more on the grown corpus (1,571 edges); check: 7,049,322 runs (328 edges); no findings |
| MinGW-w64 GCC cross-build (`x86_64-w64-mingw32`) | library, DLL, programs and tests build with `-Werror`; the DLL exports exactly the list. Not run: no Windows host here |
| `make formal-check` | 6 CBMC checks pass (see below) |

Not run here:
- Linux GCC and clang, and Windows natively. CI runs these from the first
  push.
- MSVC, which is not supported yet.

## CBMC

`make formal-check` (CBMC 6.11.0 on the M1 Max; one job at a time, capped
at 6 GB and 30 minutes), in the layout of the other Artalis libraries
(`formal/<area>/harness.c`, `checks.json`, `source-map.json`;
`formal/README.md`):

| Area | Check | Bound | Result |
| --- | --- | --- | --- |
| text | `check_utf8_valid` | every input of 1–4 bytes | pass, 5,499 properties, 0.8 s |
| text | `check_view_build` | every input of 0–6 bytes | pass, 5,556 properties, 55 s, 2.1 GB |
| table | `check_date_parse` | every 11-byte string | pass, 1,624 properties, 0.4 s |
| table | `check_abbrev_find` | sorted tables of up to 3 entries of up to 2 bytes, keys of up to 2 | pass, 1,657 properties, 3.6 s |
| quote | `check_quote_normalise` | every valid UTF-8 quote of 0–3 bytes | pass, 3,385 properties, 19.6 min, 2.8 GB |
| quote | `check_kmp` | quotes of 1–3 bytes in one or two parts, texts of 0–5 bytes | pass, 3,400 properties, 4.5 min, 4.1 GB |

Every check runs with bounds, pointer, overflow, shift, division and
pointer-primitive checks and with unwinding assertions. The property counts
include those checks.

Getting there took five changes:
- **A runner bug.** The first runner read CBMC's output through a pipe only
  after the process exited. Large outputs blocked it, which looked like slow
  proofs. The runner now writes to a file.
- **Concrete lengths.** A symbolic input length made the offset map an array
  term that passed 6 GB. Each harness now checks every length in turn.
- **Stubs.**
  - `vsnprintf` is stubbed in `formal/common.h`: its CBMC model loops over the
    whole message buffer.
  - The built-in table is left out under `CIK_CBMC_NO_BUILTIN`: its hundreds
    of objects slowed every pointer check.
- **Smaller assertions.** The date harness's first assertions compared the
  year arithmetic of two multiplier circuits. They were restated on the input
  characters, and the leap rule moved to the unit tests.
- **A split quote check.** Normalisation, matching and offset location
  together passed 6 GB. They became two checks.

A static name clash surfaced only in the harnesses: `probe` existed in both
`abbrev.c` and `check.c`, and the one in `check.c` is now `ask_source`.

Lean models of the Roman-numeral reader, the calendar check and the
quote matcher follow in their own commit.

## Not done

- MSVC support, and verdicts against real law (see the C4 receipt).
- Speed on adversarial input (audit finding 2) is documented, not improved.
- CBMC covers the lexing and matching layers on small bounds, not the whole
  scanner.
