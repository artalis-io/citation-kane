# A2b challenge suite (pattern-selected), first result, 2026-12-15

**Written from the frozen aggregate report, before any individual failure
was read.** A challenge set, selected for difficulty: these figures
estimate nothing about the population, and are not pooled with the
reserve.

- **Pipeline:** `a2b-frozen-2026-12-15`, built from the tag.
- **Runner:** `tools/reserve_b_eval.py` (`7a90701`).
- **Sections:** the 132 of `eval/reserve-a2b/challenge.json`: up to 12
  per pattern, from instruments outside the reserve and every exclusion.
- **Labels:** labelled blind by three labellers under the A2b brief and the
  conventions settled during the reserve's adjudication. There was no
  second pass.
  - 876 records, 710 supported;
  - `labels-final.jsonl` SHA-256 `6312c8af…13d7`;
  - packets `1c8b80b5…6513`.
- **Doubts:** 7 records carry a labeller's doubt (chl-0008-d, 0015-a, 0029,
  0062-q, 0081-a, 0092-a, 0114). They are kept as labelled and reported.
- **Irregularity:** one labeller found another's check script in a shared
  working folder and read its code, not its labels.
- **Results** (read-only): `eval/reserve-a2b-results/2026-12-15-challenge/`.

## Overall

| Measure | Result |
| --- | ---: |
| supported gold edits | 710 (856 gold edits in all) |
| accepted | 391 |
| **incorrect accepted** (critical / major) | **44 (40 / 4)** |
| **selective risk** | **0.113** |
| canonical exact, supported | 308 / 710 = 0.434 |
| acceptance coverage | 0.551 |
| atomic precision / recall | 0.919 / 0.478 |
| entirely correct sections | 67 / 132 |

**Per-edit outcomes, supported gold:**
- exact: 308;
- incorrect accepted: 66;
- explicit unresolved: 52;
- silent omission: 284.

Wrong targets accepted: 62. Wrong temporal expressions accepted: 7. (Both
are runner counts over all support classes.)

**The edits are concentrated.** Five sections hold 397 of the 710
supported gold edits:

| Section | Supported gold edits |
| --- | ---: |
| chl-0105 | 192 |
| chl-0117 | 59 |
| chl-0108 | 53 |
| chl-0073 | 52 |
| chl-0115 | 41 |

## By pattern (12 sections each, or fewer)

| Pattern | Supported gold | Incorrect accepted (supported / other) | Explicit unresolved (supported / other) | Silent omission (supported / other) | Spurious |
| --- | ---: | --- | --- | --- | ---: |
| whole-instrument repeal | 12 | 0 / 0 | 0 / 0 | 0 / 0 | 0 |
| joint decree | 36 | 0 / 0 | 0 / 0 | 9 / 0 | 0 |
| annex-carried edit | 5 | 0 / 0 | 0 / 11 | 0 / 0 | 0 |
| unit named by its title | 36 | 2 / 2 | 4 / 6 | 0 / 1 | 0 |
| bracketed opening words with a quotation | 20 | 2 / 1 | 5 / 0 | 0 / 0 | 3 |
| title replacement | 14 | 3 / 9 | 0 / 2 | 0 / 1 | 0 |
| table, column or header row | 31 | 11 / 0 | 0 / 24 | 0 / 1 | 0 |
| **chapter insertion** | 11 | **11** / 1 | 0 / 1 | 0 / 0 | 0 |
| word-level pre-commencement change | 95 | **16** / 0 | 0 / 1 | **25** / 0 | 0 |
| listed units with a title among them | 450 | **21** / 1 | 43 / 46 | **250** / 25 | 0 |
| commencement at an hour | 0 (the pattern selected commencement sections, which amend nothing) | | | | |

## What it shows, before reading the failures

- **The A2b rules hold on whole-instrument repeals and joint decrees.**
  Nothing incorrect was accepted.
- **The validator accepts wrong results** where the recogniser's evidence
  is wrong but well formed:
  - chapter insertions (11 of 11 supported gold edits);
  - tables (11);
  - word-level pre-commencement changes (16);
  - title replacements of units the format treats as unsupported (9).
- **"Listed units with a title among them" is dominated by one section**
  of 192 edits. Its 250 silent omissions should be read per section, not
  per edit.

The failure inventory for this suite follows separately, after review of
the reserve's.

## Annotation errors found later (recorded and scored apart; the result above stands)

Found while reading the table pattern's failures for the A2c design. Ten
records of one section (chl-0021) carry a malformed gold address,
"TV/2011/190 § 97. § (14)" for `TV/2011/190 § 97 (14)`: one labeller's
consistent slip. The parser's addresses for them are right.

**The fix.** A copy with only those ten addresses corrected:
`eval/reserve-a2b-challenge-labels/labels-final-annotation-corrected.jsonl`,
SHA-256 `8e20df83…`. The frozen labels are unchanged.

| Labels | Incorrect accepted (critical / major) | Selective risk | Supported exact |
| --- | --- | ---: | ---: |
| as frozen | 44 (40 / 4) | 0.113 | 308 / 710 |
| chl-0021 addresses corrected | 37 (33 / 4) | 0.095 | 315 / 710 |

Three of chl-0021's records (-h, -i, -j) remain incorrect for another
reason: a word-level pre-commencement change taken as REPLACE_TEXT, dated
by promulgation instead of its targets' commencement.
