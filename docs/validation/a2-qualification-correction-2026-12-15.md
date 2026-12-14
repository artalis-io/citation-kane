# Correction to the A2 qualification: continuous integration, 2026-12-15

This records a fact that the A2 qualification receipt
(`a2-qualification-2026-12-15.md`) and the freeze manifest
(`a2-freeze-manifest-2026-12-15.json`) omitted. **The A2 freeze is not
changed:** the tag `a2-frozen-2026-12-15` (`836bc38`), the manifest and every
A2 result stand as made.

## What was omitted

**Continuous integration failed at the frozen commit `836bc38`**, and at every
commit of `feat/v2-design` back to at least 2026-12-14 06:18 (the oldest run
listed, `934cd01`). The qualification ran every check on the Mac (clang),
but never checked CI. It should have.

Two causes, both independent of the parser's output on the Mac:

1. **GCC `-Wformat-truncation` under `-Werror`.** The Linux (x86-64 and
   arm64) and Windows (MinGW) builds failed on 14 `snprintf` calls in
   `src/segment/segment.c` and `src/amend/amend.c`. Each builds an address
   into a 160-byte buffer, and GCC could not prove it fits. Apple clang does
   not warn.
2. **`formal/text` not re-reviewed.** `src/scan/scan.c` changed in
   `117b162` (the scanner workarounds of the review of 2026-12-14). The
   area's `source-map.json` still held the earlier hash, so
   `make formal-check` stopped before running.

## What the frozen A2 results depend on

- **The Mac build.** It is the one the qualification and the held-out
  evaluation used. It was clean and is unaffected:
  - no GCC-only code path exists;
  - addresses of 160 bytes never occur in the corpus. Every address in the
    A2b corpus differential is far shorter. A2b now fails explicitly
    beyond 160 bytes rather than truncating (below).
- **The `formal/text` area.** It stands for `view_build`, `cik_fold_char`,
  `roman_write` and `read_roman`, and `117b162` changed none of them. So the
  A2 formal claims held at the freeze, although CI could not show it.

**No A2 measurement changes.**

## Repaired on `feat/a2b` (not on the frozen tag)

| Commit | Repair |
| --- | --- |
| `e9eaba4` | the 14 address writes go through a helper that writes an address in full or not at all; `formal/text` reviewed against `117b162` (the area passes: Lean, its C mutant, both CBMC checks). CI green on this commit |
| A2b (decision of 2026-12-15, item 6) | an address too long for its buffer becomes an explicit failure (`SEG_ADDRESS_FAILED`), inherited by every address built on it and refused by the acceptance validator (`address_failed`); proved by `test/test_overflow.c` with a 24-byte buffer and four mutants (`tools/amend_mutants.py`) |

**Future qualification receipts record the CI run of the exact signed
candidate.**
