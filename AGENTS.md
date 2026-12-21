# Citation Kane — agent engineering guide

Citation Kane is a correctness-first C11 library that finds citations of
Hungarian law in text, resolves them to canonical provision addresses, and
checks them against a dated legislation source that the caller supplies. It
follows the engineering approach of its siblings, Xlm Rose, Inkleberry Finn
and Jev Bush: explicit ownership, narrow typed interfaces, recoverable
errors and evidence before claims. A wrong confident answer is worse than a
cautious one: when the text does not settle a question, the library says
`partial` or `ambiguous`, never a guess.

## Read first

- `README.md` and [scope and design](docs/design/scope-and-design.md)
  (scope, data model, check API, engineering contract, gates, decisions).
- The [gold format](docs/gold-format.md): what counts as a citation, its span,
  its address and its status.
- The latest receipts in `docs/validation/` before changing anything they
  measured.
- `PROVENANCE.md` before touching code copied from Xlm Rose.

`main` is the integration branch. Use focused feature branches and require CI
before merging.

## Recovering the project state

Development runs on long-lived branches, often with several sessions at
once, so no single branch's documents describe the project. Before any work:

1. `git fetch --all --prune`.
2. Read `docs/STATUS.md` from `origin/main` (`git show origin/main:docs/STATUS.md`),
   whatever branch you are on. It names the active milestone, the canonical
   integration branch, the qualification status and the pending decisions.
3. Inspect the integration branch's current head (not the head the status
   recorded) and its latest receipt, then `git worktree list` and every
   workstream branch.
4. Check outstanding work: commits not yet pushed (`git status -sb` in each
   worktree), signatures (`git log --format='%h %G? %s'`) and CI
   (`gh run list`).
5. Identify concurrent sessions before touching a worktree: recent commits,
   recently modified files in the worktree and its data directory, and
   running sessions. Never take over another session's worktree or
   unpushed commits; preserve them.
6. Resume from the latest verified state. Never open sealed evaluation
   material (the status names it) to do so.

Where the status and the branches disagree, the branches and CI win: report
the difference and update `docs/STATUS.md` by pull request.

## Architecture and naming

| Path | Responsibility |
| --- | --- |
| `include/cik.h` | The only public header: versioned (`CIK_API_VERSION`, `struct_size`), no private types |
| `src/core/` | Errors, injected allocator, strict UTF-8, version |
| `src/scan/` | The scanner (`scan.c`), the dated abbreviation table and short-title map (`abbrev.c`), the generated built-in table (`abbrev_builtin.h`) |
| `src/check/` | The check API: verdicts, source-result validation, quote normalisation and matching |
| `cli/` | `cik-scan` and the tab-separated fixture source; public header only |
| `test/`, `fuzz/` | Behavioural and boundary tests, the ABI probe, installed consumers, fuzz targets |
| `formal//` | CBMC bounds proofs (`make formal-check`) |
| `data/` | The abbreviation table (`abbreviations.json`) and its hand-made sources |
| `tools/` | Python standard-library development tools; never a runtime dependency |
| `mk/toolchain.mk` | Compiler, warning and hardening policy |

Public functions and types use `cik_`, macros and constants `CIK_`.
Project-owned internal symbols use the same prefix (`ck_` belongs to
Concurrency Kit, `cs_` to Capstone). The library's sources are `LIB_SRC` in
the `Makefile`; update it when membership changes.

## Library contract

- Opaque owned handles, `struct_size`-versioned options, explicit status
  returns, thread-local error text through `cik_fail` (cleared on success).
  Document borrowed spans, ownership, limits and thread safety in
  `include/cik.h`; its comments are the contract.
- No process termination, assertions on external input, environment reads,
  stdio or shell commands in `src/`, and only C11 library functions (no
  POSIX-only calls such as `strnlen`). `make lint` enforces this.
- Allocate through the injected allocator (`cik_malloc`, `cik_calloc`,
  `cik_free`). Only `src/core/foundation.c` calls the C library allocator.
  Check every size, offset and narrowing; keep work linear and bounded
  (`CIK_MAX_TEXT_BYTES`, `CIK_MAX_QUOTE_BYTES`, the fixed list and reading
  limits).
- A context is immutable after creation and shareable across threads; no
  global mutable state.
- The library holds no law texts. Storing, fetching and consolidating
  legislation belong to the caller's source (Hull). Do not add them here.
- No new dependencies for routine changes.

## Resolution rules

- Never guess silently. A unit whose instrument the text does not settle is
  `partial`; several defensible readings are `ambiguous` with all of them.
- Carrying an instrument to a later bare unit follows design § 12, decision
  7, which came from corpus review: sections only across list material,
  articles across free text, with the listed blockers. Widen it only with a
  new corpus review recorded in a receipt.
- Abbreviation entries need a primary source (decision 3). Unverified
  entries never resolve. Edit `data/`, then `make abbrev-table`; never edit
  `src/scan/abbrev_builtin.h` by hand.
- Never change a gold set or a gate to make a test pass. A gold correction
  needs a recorded reason (design § 10).

## Validation

```sh
make -j8 check                     # unit, thread and boundary tests; gold validation; table current
make gates                         # the 0.1.0 gates on every gold set (design § 10)
make lint                          # tools/lint.py and clang-format 22.1.8 (CLANG_FORMAT=...)
make sanitize                      # ASan + UBSan (with Apple clang: UBSan only; use Homebrew LLVM)
make thread-sanitize               # one context shared by eight threads
make fuzz-smoke                    # both fuzz targets, standalone mutation driver
make fuzz                          # both targets under libFuzzer (clang)
make abi-check install-check       # ABI fixture, exports, installed C/C++ consumers
make formal-check                          # CBMC bounds proofs, one at a time, memory-capped
```

On macOS, Apple clang's AddressSanitizer hangs at start-up; run the
sanitizer and fuzz targets with Homebrew LLVM
(`CC=$(brew --prefix llvm)/bin/clang`).

Scanner changes also run `make score` and compare with the last receipt,
plus a corpus pass (`cik-scan` over the fetched Magyar Közlöny issues) with a
hand review of what changed. Report wrong confident answers first.

Public API changes also update `test/abi_contract.c`,
`test/fixtures/abi-1.json` and `config/cik.exports`: appending a field to a
`struct_size`-versioned struct is compatible; any other layout, value or
symbol change is a new ABI version.

Tests exercise behaviour and failure boundaries: allocation faults,
malformed input, misbehaving sources, limits, threads. Add a focused
regression for every real bug. Report executed and pending checks
separately, with host and toolchain.

## Data and sources of law

- Develop on clean sources only: Magyar Közlöny (official, no terms of use)
  and EUR-Lex. The Nemzeti Jogszabálytár forbids automated access and
  derived databases without permission; do not fetch from it.
- Downloaded issues and derived corpora live outside the repository
  (`~/artalis.io/data/citation-kane`). The repository holds only the gold
  sets, the abbreviation table and synthetic fixtures, with their sources.

## Formal work

`formal/` follows the other Artalis libraries: one directory per area, with
its CBMC harness, its Lean model and table, `checks.json` and
`source-map.json` (`formal/README.md`). Run jobs one at a time;
`tools/formal.py` caps memory and time. Lean 4.19.0 comes from `CIK_LEAN`
or `tools/formal.py --fetch DIR`.
- A change to a C file in an area's `source-map.json` needs the area
  reviewed against it, the tables regenerated if the driver's output
  changed, and `tools/formal.py --review`.
- Raise a loop bound only with its unwinding assertion still on.
- Table theorems are proved by `decide` and stay axiom-free. Keep each
  `decide` under a few GB by splitting large tables.
- Every model keeps at least one C mutant that its proof must reject.

## Style and repository hygiene

C11, four-space indentation, snake_case, explicit bounds and error handling,
clang-format 22.1.8 (`make format`). Do not format the generated table. Keep
patches focused. Never commit downloaded issues, corpora, credentials or
build products. Documentation states only what was measured; keep open gaps
visible. Dated receipts are never rewritten (those before 2026-12-13 use the
old name, Cite Swayze, and the prefix `csw_`).
