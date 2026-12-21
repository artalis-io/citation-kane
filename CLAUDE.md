# Citation Kane — Claude Code

Read and follow [AGENTS.md](AGENTS.md). It is the shared engineering contract
for architecture, naming, ownership, resolution rules and testing.

Start by checking the working tree and current branch. Preserve existing work.
Inspect the actual header and build rules before editing. Keep changes focused
and report the behaviour, validation and remaining limits.

## Where the project stands

Not here: this file is read on whatever branch a session starts on, and a
dated summary goes stale. Before any work, follow "Recovering the project
state" in [AGENTS.md](AGENTS.md#recovering-the-project-state). It starts from
`docs/STATUS.md` on `origin/main`.

Standing rules: any change that makes `wrong_confident` non-zero is a
regression, whatever else it improves; never open sealed evaluation material.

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
