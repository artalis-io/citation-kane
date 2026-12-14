# Corpus-wide finder differential and critical-legislation qualification, 2026-12-14

The amendment finder (`tools/find_amendments.py`) changed after it was
frozen (`finder-frozen-2026-12-13`). This receipt compares the current
finder with the frozen one over the whole archive (2012–2026), explains
every loss, measures the gains, re-runs the held-out NJT evaluation,
and compares the finder on the three critical acts with an independent
regex. It also makes the comparison a permanent gate.

Addresses, offsets and counts only. No gazette text is in Git. The A2
reserve has not been read.

## The gate

`make finder-gate` runs `tools/finder_diff.py`: both finders, on the
same scanner output, for every act each instrument cites outside
quotation marks. Every difference is written as a sentence or an
(instrument, act) pair. The gate **fails on any loss not explained** in
the latest `test/finder/explained-*.jsonl`. The frozen finder is the
baseline indefinitely. Pairs the baseline accepted that the hierarchy
of norms now refuses (EU acts, the Fundamental Law) are reported apart
as `refused_by_norms`; they don't count as losses. The gate needs the
archive and takes about 40 minutes on four cores. It is a release
criterion for the finder, not part of `make check`.

**Result at `e0337d4`** (`make finder-gate`, whole archive): 56,735
new sentences, 8,469 new pairs, 518 lost sentences, 11 lost pairs,
**0 unexplained losses**. A further 2,335 baseline pairs are
`refused_by_norms`: the frozen finder had accepted an EU act or the
Fundamental Law as amended, which no indexed instrument can do.

## Five runs: what the differential found and what was fixed

| Run | Finder | Lost sentences | Lost pairs | New sentences | New pairs |
|---|---|---|---|---|---|
| 1 | `d2a557a` | 1,155 | 59 | 34,172 | 5,102 |
| 3 | `a042ede` | 737 | 42 | 48,706 | 8,512 |
| 4 | `1210e4c` | 532 | 13 | 49,399 | 8,229 |
| 5 | `ea4a3dc` | 518 | 11 | 56,735 | 8,469 |

(Run 2 was stopped and superseded.) Each run's losses were read, and
every real regression was fixed with a fixture that fails without its
rule:

| Fixed in | Regression | Losses it caused |
|---|---|---|
| `d2a557a` (before run 1) | Short-name declarations in square brackets taken as opening words (2026 gazette) | 46 in one month |
| `7051f8c` | A table's closing mark, misprinted as an opening mark alone on its line, kept a block quote open over the instructions after it | about 900 of run 1's |
| `a042ede` | Another act's title inside quoted old text blocked the subject; the subject window crossed into the previous section | 2014. évi XXV., 2018. évi CXXV. törvény |
| `7fa14f3` | EU acts and the Fundamental Law accepted as amendable (precision fix) | 102 sentences, 38 pairs in run 1 |
| `1210e4c` | A quotation the gazette left unclosed swallowed the following sections; a clause end found inside quoted old text | 215/2021., 381/2020. Korm. rendelet |
| `ea4a3dc` | A clause end fired after a label ('III/A. Fejezettel', '1. Fejezet', '6.1. D:2'); a title blocked the subject of an amended instruction | chapter insertions, annex instructions, resolution points, 2024. évi XXVII. törvény 39. § |

The quotation rules changed in the A2 parser too (`7051f8c`,
`1210e4c`), since it shares them. Development scores were unchanged.

## The losses at `ea4a3dc`: 529, all explained

| Class | Losses | Pair still found? | Explanation |
|---|---|---|---|
| Lost pair | 11 | no | Each read and adjudicated a **correct removal**: 6 cite the act only in bracketed opening or closing words (context, Jszr. § 107); 3 only inside quoted wording; 2 only mention it in new wording, with no formula applying to it. One (2016. évi CLXXII. törvény) quotes a pending instruction of the 2016. évi CIV. törvény, an amendment of an amendment, where the Kttv. is what that instruction acts on. |
| Wording | 271 | yes | The citation is inside quoted old or new text. |
| Context | 36 | yes | The citation is in bracketed opening or closing words. |
| Moved | 31 | yes | The same instruction is accepted at another sentence. |
| Kept | 33 | yes | The baseline also counted a subtitle heading's citation or another act's title; the operative sentence is still accepted, or the act is only in another act's title. |
| **Known loss**: swallowed | 147 | yes | A quotation the gazette left unbalanced runs over an instruction. |

**Known sentence-level losses.** Quotations the gazette left
unbalanced can still swallow later instructions: closing marks missing
or misprinted, a mark opening mid-word, extraction control characters,
untabbed section headings of 2012. The frozen finder recorded no span
for an unbalanced quotation, so it excluded nothing after one, which
was over-inclusive. The current finder closes them by the rules above
and in the remaining cases may run over instructions.

The classifier separates "wording" from "swallowed" by layout, and is
imperfect. A sample of 12 from each class found 3 of 12 "wording"
losses to be swallowed instructions, and 1 of 12 "swallowed" to be
wording. So the swallowed losses are estimated at **about 200
sentences** (147 classified, plus about 65 among "wording"), not
counted exactly. In every one the (instrument, act) pair is still
found. Instrument-level discovery is unaffected; sentence-level
recall is not.

One more known loss: 5 sentences of 31/2012. EMMI rendelet, whose
extracted text has one word per line. Its pair is still found.

The A2 parser shares these quotation rules, so in those instruments it
can miss the swallowed edits too. A repair is a follow-up, against the
segmenter or the PDF layout, and not done here.

## Gains: precision

New pairs and sentences were sampled and read against the text:

- run 3's new pairs, 25 sampled: 23 genuine amendments. The other 2 were
  EU acts listed in annexes, removed by `7fa14f3`;
- run 5's sentences new since run 4, 30 sampled: 30 genuine amending
  sentences.

Most gains come from the subject check now staying within the
citation's own sentence. The old 400-byte window reached back into the
preamble's authorising citation (`… felhatalmazás alapján … rendeli
el: 1. § Az … rendelet …`) and blocked the instrument's first
instruction.

## Held-out NJT evaluation (Labour Code), current finder

Same inventory (`footnotes-v2.json`) and the same pre-resplit index as
`a0-heldout-finder-2026-12-13.md`:

| | Frozen finder (receipt of 2026-12-13, v2) | Current finder |
|---|---|---|
| Development recall | 28/28 | 28/28 |
| Held-out recall | 16/17 = 0.941 (missed `H/2023/AB/8`) | 16/17 = 0.941 (same) |
| Held-out-period hits not listed by the NJT | 1 (`TV/2021/141`, adjudicated a false positive) | 0 |
| Held-out precision | 16/17 | 16/16 |

The single miss is the Constitutional Court decision, which belongs to
the separate court-events set (decision 17).

## Critical acts against an independent regex

The independent regex finds instruments by the act's title or defined
short name near an amendment formula, outside quotation marks, from
2012. It doesn't use `cik-scan`.

| Act | Frozen finder | Current finder | Regex | Agree | Current only | Regex only |
|---|---|---|---|---|---|---|
| Jat. (2010. évi CXXX. törvény) | 17 | 19 | 17 | 17 | 2 | 0 |
| Jszr. (61/2009. IRM rendelet) | 7 | 8 | 6 | 6 | 2 | 0 |
| Abtv. (2011. évi CLI. törvény) | 25 | 25 | 25 | 24 | 1 | 1 |

Every regex instrument is found by the current finder, except one
explained by design. The Jat. now includes the two instruments the
frozen finder missed (2012. évi XXXVI. and CXIV. törvény).

Adjudication of the differences, by reading each sentence:

- **Current only, genuine (4):** 2011. évi CLXXXIX. and CCI. törvény
  (Jat.), and 43/2011. KIM rendelet (Jszr.), all before the regex's
  2012 window. 2024. évi LXVII. törvény (Abtv., a repeal the regex
  didn't match).
- **Current only, false (1):** 38/2024. NGM rendelet → Jszr. The
  archive record of that decree runs on into the next item of the
  issue, a Kúria Önkormányzati Tanács decision, whose 'megsemmisít'
  matched. **Archive anomaly:** instrument splitting, recorded for the
  Q1 anomaly report. Not a finder fault.
- **Regex only (1):** 2026. évi XXXV. törvény → Abtv. It amends a
  pending instruction of the Módtv. that acts on the Abtv.; its target
  is the Módtv. (A2 `instruction_acts_on`, design § 9b).

## Limits

- The swallowed-loss figure is an estimate from samples of 12; the
  instrument-level claim (no lost pair is a real amendment) rests on
  reading all 11.
- The precision samples are 25 and 30 items; small, but every item was
  read.
- The NJT inventory covers the Labour Code only; the Ptk. inventory
  stays unread until the pipeline is re-frozen (decision 9).
