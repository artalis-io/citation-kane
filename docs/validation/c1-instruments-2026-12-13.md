# C1 receipt: instrument identifiers

Date: 2026-12-13. Host: macOS 26.6.2 (M1 Max), Apple clang 17.0.0,
Python 3. Branch `feat/c0-gold-sets`, on top of `35f77d1`.

## What exists

- `include/csw.h`: the public API at C1: context, scan, results with byte
  spans, statuses and targets, injected allocator, `struct_size`
  versioning, thread-local error text, `CSW_MAX_TEXT_BYTES` (64 MiB).
- `src/scan/scan.c`: a normalised view of the text (spaces, dashes, and the
  `õ`/`û` of older PDFs folded, with a map back to the caller's bytes) and
  matchers for:
  - acts: `2013. évi V. törvény`, with suffixes including `törvénnyel`;
  - decrees and resolutions: `338/2011. (XII. 29.) Korm. rendelet`,
    `14/2014. (V. 13.) AB határozat`, issuer codes folded to ASCII
    (`EüM` → `EUM`); local-government decrees are recognised and reported
    `unresolved`;
  - the Fundamental Law: `Alaptörvény`, `Magyarország Alaptörvénye`, not
    `Alaptörvény-ellenes`;
  - EU acts: `(EU) 2016/679 … rendelet`, `651/2014/EU … rendelet`,
    `2011/83/EU … irányelv`, `EK`/`EGK`, mapped to CELEX numbers.

  Roman numerals must be canonical (`IIII` is rejected); months 1–12; every
  matcher reads at most 400 bytes, so a scan is linear.
- `src/core/foundation.c`: errors, allocator and UTF-8 validation copied
  from Xlm Rose `3ddb521` ([PROVENANCE.md](../../PROVENANCE.md)).
- `cli/csw_scan.c`, `test/test_scan.c`, `fuzz/`, `tools/score.py`.

## Checks run

| Check | Result |
| --- | --- |
| `make check`: `test_scan` (18 positive cases, 9 negatives, original-byte offsets, error paths, an allocation-failure sweep over every budget up to success) and gold validation | pass |
| `make sanitize` (UBSan on macOS): tests and scoring | pass, same scores |
| `make fuzz-smoke`: 200,000 mutated inputs from the gold lines, invariants checked, redzone allocator around every library allocation | pass |
| Fuzz harness check: a planted one-element-short allocation | caught (abort) |
| All 41 fetched issues (16 MB of text) | 12,552 citations in 0.35 s; 40 sampled by hand, all correct |

**AddressSanitizer does not run on this host:** an empty program built with
`-fsanitize=address` hangs in ASan's shadow-memory start-up, also outside
the command sandbox. On Darwin the sanitizer targets therefore use UBSan,
and the fuzz target checks every library allocation with its own redzone
allocator. ASan stays the gate on Linux (CI, C5).

## Scores (`make score`, instrument level)

C1 finds written identifiers only, so the instrument level applies (design
§ 10): recall over gold citations with a known instrument, precision over
reports, wrong confident answers.

| Set | Gold with instrument | Found | Recall | Reported | Precision | Wrong confident |
| --- | --- | --- | --- | --- | --- | --- |
| Synthetic | 1,485 | 824 | 0.555 | 824 | 1.000 | 0 |
| Edge cases | 31 | 13 | 0.419 | 13 | 1.000 | 0 |
| Magyar Közlöny sample | 103 | 79 | 0.767 | 80 | 1.000 | 0 |

Every miss is an abbreviation (`Mt.`, `Kvtv.`), a self-reference
(`e törvény`) or a bare unit (`212. §`, `114–117. §`): C2 and C3 work.
No written identifier in any set is missed. The one extra report in the
Magyar Közlöny sample is the `Alaptörvény` inside
`(a továbbiakban: Alaptörvény)`, which lies within a gold citation and
counts as correct at this level; the full level (C2) will not report short
titles as citations.

## Not done

- Units, ranges, lists and suffixes on units (C2); abbreviations, short
  titles, context and dates (C3); the check API (C4).
- `(EU, Euratom)` and other joint EU forms are not matched yet.
- No ABI fixture, install, lint or CI yet (C5).
