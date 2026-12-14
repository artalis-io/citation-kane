# A2b challenge: partial commencement, first result, 2026-12-15

**Written before any outcome was inspected.** The frozen A2b parser
(`a2b-frozen-2026-12-15`, built from the tag) was run once on the
partial-commencement challenge (review decision 3). It is a challenge set,
selected for difficulty: its figures estimate nothing about the population,
and are not pooled with the reserve.

## The set

An independent annotator selected and labelled it without parser access
(`eval/reserve-a2b-partial/`, data directory). The candidate instruments
were chosen by pattern from instruments outside every excluded and drawn
set. The developer had not read the labels before the run.

| Set | Edits | Source | SHA-256 |
| --- | ---: | --- | --- |
| organic | 84 | 34 carriers in real instruments | `a838ae61…644c` |
| synthetic | 51 | 12 synthetic instruments written by the annotator | `fb864614…c4f` |

Categories:
- different dates within one section;
- an inserted structure with a delayed part;
- exceptions by enumerated reference;
- commencement at an hour;
- negative controls (an inserted structure sharing one date).

`split_needed` marks edits whose carrier's content commences on more than
one date.

**Scorer:** `tools/partial_eval.py` (`fc9ac28`), committed before the run.
Results, read-only (`eval/reserve-a2b-results/2026-12-15-partial/`):
- `outcomes.jsonl` `26d3cf84…5f8d`;
- `raw.jsonl` `f9b6b7ba…002`;
- `report.json` `92f147a4…be6d`.

## Result

Each labelled edit is matched to a parser record in its carrier.

| Outcome | Meaning |
| --- | --- |
| correct | accepted with the labelled date (and hour) |
| **wrong accepted** | accepted with another date, or with a date where the label is event-dependent |
| refused | matched, not supported |
| missing | no record matched |

| Category | Organic: correct / **wrong accepted** / refused / missing | Synthetic: correct / **wrong accepted** / refused / missing |
| --- | --- | --- |
| different dates in one section | 10 / **5** / 2 / 0 | 4 / **2** / 0 / 0 |
| inserted structure, delayed part | 7 / **0** / 0 / 12 | 2 / **1** / 2 / 10 |
| enumerated exceptions | 6 / **2** / 3 / 5 | 13 / **2** / 0 / 0 |
| hour | 6 / **1** / 0 / 1 | 5 / **0** / 0 / 0 |
| negative control | 6 / **0** / 0 / 18 | 3 / **0** / 0 / 7 |
| **all** | 35 / **8** / 5 / 36 (of 84) | 27 / **5** / 2 / 17 (of 51) |
| split needed | 7 / **7** / 4 / 0 | 2 / **5** / 2 / 10 |

**The principal figure:** 8 organic and 5 synthetic edits were accepted
with a wrong date. Most are in the categories the reserve's failure
inventory found:
- different dates within one section;
- enumerated exceptions.

Where the carrier's content commences on several dates (`split_needed`),
refusal is the intended result. 7 organic and 5 synthetic such edits were
accepted with a wrong date instead.

## A limitation of the scorer, found on reading the result

The scorer lets each parser record match one labelled edit only. The
parser gives an inserted range or section one record (one INSERT of §§
140/A–140/B); the annotator labelled one edit per unit, down to
paragraphs. The scorer is left as it ran.

**Analysis after the result.** Re-reading each "missing" edit:
- 46 are covered by a parser record's range;
- 6 are units inside a record's unit;
- 1 is a different unit (pc-13-b).

Scoring each covered edit by its covering record's support and date:

| Set | Correct | **Wrong accepted** | Refused | Missing |
| --- | ---: | ---: | ---: | ---: |
| organic (84) | 70 | **8** | 5 | 1 |
| synthetic (51) | 35 | **7** | 9 | 0 |
| organic, split needed (18) | 7 | **7** | 4 | 0 |
| synthetic, split needed (19) | 3 | **7** | 9 | 0 |

- **Organic:** the wrong-accepted count is unchanged at 8.
- **Synthetic:** 2 more wrong dates were hidden in "missing". syn-12-c and
  -e are paragraphs of an inserted section dated on the day after
  promulgation, while the record carries the later date.
- **Wrong dates accepted under this reading:** 15 of 135 edits.
  - Of the 37 edits whose carrier needs a split, 14 are accepted with a
    wrong date; only 13 are refused as intended.
  - All 34 negative controls (24 organic, 10 synthetic) are correct.

This bears out the reserve's failure inventory: the commencement reader,
not the validator, decides these dates.

## Corrected scoring (a separate commit, after review; the result above stands as run)

`tools/partial_eval.py` now lets a record whose range or unit contains a
labelled unit cover it, without consuming the record. `--legacy` keeps the
first run's scoring, and reproduces its `report.json` and
`outcomes.jsonl` byte for byte.

Corrected run, same frozen parser:
`eval/reserve-a2b-results/2026-12-15-partial-corrected/` (report
`ef67348c3e7958fb…`).

| Set | Old: correct / wrong accepted / refused / missing | Corrected: correct / wrong accepted / refused / missing |
| --- | --- | --- |
| organic (84) | 35 / 8 / 5 / 36 | 70 / **8** / 5 / 1 |
| synthetic (51) | 27 / 5 / 2 / 17 | 35 / **7** / 9 / 0 |

The corrected figures equal the analysis after the result above.
