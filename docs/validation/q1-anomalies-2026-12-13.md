# Q1 receipt: text conservation and anomaly inventory (review item 3)

Date: 2026-12-13. Branch `feat/v2-design`. Tool: `tools/seg_anomalies.py`.
The segmenter is the one in `pipeline-frozen-2026-12-13`, plus the
post-freeze fix that addresses parts and chapters under their book. Data,
outside the repository: `~/artalis.io/data/citation-kane/mk/anomalies/`
(`anomalies.jsonl`, `conservation.json`, and a snapshot of every
instrument's units for the next run's diff).

Scope: 18,751 acts and decrees from 3,175 issues, 577 MB of text.
Resolutions and treaties are not segmented and not counted.

## Conservation

Every byte falls into exactly one class:

| Class | Bytes | Share |
| --- | ---: | ---: |
| provisions (sections, annexes) | 538,247,436 | 93.25% |
| head (heading, title, preamble) | 18,486,833 | 3.20% |
| tail (signatures, notes) | 9,309,412 | 1.61% |
| structure headings | 7,023,287 | 1.22% |
| section titles | 655,834 | 0.11% |
| whitespace | 107,252 | 0.02% |
| garbled pages, between provisions | 13,408 | 0.002% |
| **unclassified** | **3,346,247** | **0.58%** |

Garbled pages inside a provision are counted with the provision. Their
total is in the extraction section of the
[archive receipt](q1-archive-2026-12-13.md).

The unclassified 0.58% is text between provisions that the segmenter did
not take. 111 regions exceed 200 bytes. The largest come from three
causes:

| Cause | Examples | Effect |
| --- | --- | --- |
| **Annex headings broken one word per line** by the 2012–2013 layout ("1.\nmelléklet\na\n315/2012.\n(XI.\n13.)\nKorm.\nrendelethez") | `R/2012/VM/102` (1.2 MB), `R/2013/NMHH/2`, `R/2012/KORM/315`, `R/2012/KORM/20`, `R/2013/KORM/64` | the annex is not a unit; its text is not addressable |
| **Unnumbered annexes after the signature** ("Melléklet a 76/2009. … rendelethez", a numbering table) | `R/2009/KHEM/76`, `R/2012/BM/71`, `TV/2012/155` | the same |
| **The next part of the issue attached to the last instrument** ("VIII. A Kúria határozatai …") | `R/2023/KORM/300` | another publication's text sits inside a decree |

## Anomalies

2,833 instruments have at least one anomaly.

| Kind | Count | Instruments | Classified from a sample of the gazette text |
| --- | ---: | ---: | --- |
| duplicate addresses | 2,526 | 668 | **99% annexes** (`melleklet:N`). Forms inside an annex carry placeholder headings ("22. melléklet a …. (….) IM rendelethez"), which are taken as this decree's annexes. 8 chapters and 7 points account for the rest |
| unbalanced quotation marks in a provision | 2,351 | — | **real truncations seen.** In `TV/2017/69` § 102, quoted new wording starts with "XXIII. FEJEZET" and is taken as a real chapter, cutting the section short. Other cases are uncertain: table text in annexes, and paragraphs inside a block quote that open with a mark |
| long units | 1,714 | — | mostly annexes, which are expected to be long. 68 sections exceed 100 KB and 218 paragraphs or points exceed 20 KB: to review, as a swallowed quote is the likely cause |
| numbering | 138 | 114 | real gaps in the sample (`R/2022/KORM/238` § 70 after 68, `TV/2011/187` § 34 after 32): sections lost or not recognised |
| segmenter warnings ("quote closed at the next section") | 121 | 121 | the inline-quote resynchronisation in action: each one is a dropped quotation mark in the gazette or a missed one in the segmenter |
| unclassified over 200 bytes | 111 | — | see above |

**Changes between segmenter versions:** this is the first snapshot, so
there is nothing to diff yet. The next run diffs against it.

## Impact on the Labour Code

- **The Labour Code itself (`TV/2012/1`) has no anomaly.**
- **21 of its 45 amenders have one or more**, almost all unbalanced
  quotation marks (examples: `TV/2017/197` §§ 177, 192, 222, 366, 474;
  `TV/2022/74` §§ 4, 29, 67, 139, 222). One of these units, `TV/2021/141`
  § 54, is the held-out false positive.
- Every gold-set carrier is checked against this list before its record is
  accepted ([gold proposal](a0-mt-gold-proposal-2026-12-13.md)).

## Proposed fixes, in priority order

Each fix gets a test, a re-run of this report, and a diff against the
snapshot.

1. **Quoted structure headings.** A heading inside quoted new wording
   ("„XXIII. FEJEZET") must not close the section. This is the main cause
   of truncated quotes, and it affects the Labour Code's amenders directly.
2. **Placeholder annex headings** ("a …. (….) IM rendelethez") are content,
   not annexes.
3. **Annex headings broken one word per line** (2012–2013): join the lines
   before testing for a heading.
4. **Issue-part headings** ("VIII. A Kúria határozatai") end the last
   instrument, in the splitter.
5. **Numbering gaps:** review the 114 instruments.
6. **Long sections over 100 KB:** review the 68.

None of these changes the A0 held-out receipt, which stays as written.
