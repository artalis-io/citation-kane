# Citation Kane — Claude Code

Read and follow [AGENTS.md](AGENTS.md). It is the shared engineering contract
for architecture, naming, ownership, resolution rules and testing.

Start by checking the working tree and current branch. Preserve existing work.
Inspect the actual header and build rules before editing. Keep changes focused
and report the behaviour, validation and remaining limits.

## Where the project stands (2026-12-13)

- Milestones C0–C5 are done and 0.1.0 is the first release: the scanner
  (instruments, units, abbreviations, short titles, self-references,
  carrying) and the check API. C6 (Hull integration) happens in Hull;
  version 2 is the amending-provision parser (design § 12, decision 4).
- Renamed from Cite Swayze on 2026-12-13: prefix `cik_`/`CIK_`, header
  `cik.h`, `libcik`, `cik-scan`. Dated receipts keep the old name and are
  never rewritten.
- The gold sets pass every 0.1.0 gate with no wrong confident answers
  (`make gates`). Any change that makes `wrong_confident` non-zero is a
  regression, whatever else it improves.
- There are no verdicts against real law yet: no clean dated source of
  consolidated texts exists. The check API is tested on a synthetic fixture.

## Rules

- Public namespace `cik_` / `CIK_`; project Citation Kane / `citation-kane`.
- Use the injected allocator, checked arithmetic and recoverable errors; C11
  library functions only in `src/`.
- Run the relevant checks in AGENTS.md. On macOS use Homebrew LLVM for ASan,
  TSan and libFuzzer (Apple clang's ASan hangs). Distinguish what ran here
  from what only CI runs (Linux GCC, Windows).
- Run formal jobs (CBMC, Lean) one at a time through `make formal-check`
  (memory-capped; `CIK_LEAN` points at Lean 4.19.0).
- Never fetch from the Nemzeti Jogszabálytár. Corpora and downloaded issues
  stay outside Git (`~/artalis.io/data/citation-kane`).
- Pushes to `main`, `feat/**` and `fix/**` start CI. Merge only with the
  user's approval.
- No credentials, corpora or build outputs in Git.
- Commits and pull requests carry no AI co-author trailers or "Generated with"
  lines.
