# A0 receipt: the frozen amendment finder on held-out amenders

Date: 2026-12-13. Host: macOS 26.6.2 (M1 Max), Python 3.15, Poppler
`pdftotext` 25.01.0. Branch `feat/v2-design`. Design:
[v2-amendments.md](../design/v2-amendments.md), § 6, decisions 8 and 14.

This is the first held-out result, written before any correction to the
pipeline. Later fixes get their own receipts and do not change this one.

## What was frozen

- `finder-frozen-2026-12-13`: `tools/find_amendments.py`, SHA-256
  `ea7e2443…`, tagged before any held-out amender was in the archive.
- `pipeline-frozen-2026-12-13`: extraction, splitting, the scanner, the
  segmenter and the finder, with every digest in
  [pipeline-freeze-2026-12-13.txt](pipeline-freeze-2026-12-13.txt).

Two things changed between the two tags, and both are disclosed here:
- `tools/mk_instruments.py` no longer skips mostly-garbled issues. The fix
  came from classifying issues that yielded no instruments, not from a
  held-out amender.
- The `cik-scan` binary's digest changed, because the segmenter is linked
  into the same library. `src/scan/scan.c` is byte-identical.

The finder script is byte-identical across both tags. It was run once, on
the re-split archive, and its output was scored as it stands.

## The archive at evaluation

- 3,175 issues from 2009 to 2026, split into 41,668 instruments.
- Two issues are missing in 2012–2026:
  - **2019/100**: the publisher returns HTTP 403 on every attempt;
  - **2022/1**: not in the publisher's listing for December 2021 or
    January 2022.

  No amender the NJT lists falls in either.
- Annexes published as separate files (`mk_fetch.py --annexes`) are not
  part of the split instruments. That is an extraction gap (decision 13).
  The Labour Code has no annexes.

## Sets

- **Development:** amenders the NJT lists that were in the archive when
  the finder was tuned, taken from the instrument index saved before the
  re-split.
- **Held out:** amenders the NJT lists that were absent then and are
  present now.
- **To adjudicate:** finder hits from newly acquired issues that the NJT
  does not list. Each is judged against the gazette text, not counted as a
  false positive by default.

## Result 1: the oracle as frozen

The inventory was built from the footnotes of the NJT's 42 states,
`footnotes.json`, as it was when the finder was tuned.

| Set | Found | Recall | Exact two-sided 95% interval |
| --- | ---: | ---: | --- |
| Development | 28 / 28 | 1.000 | 0.877–1.000 |
| Held out | 10 / 11 | 0.909 | 0.587–0.998 |

- **Missed:** `H/2023/AB/8`.
- **To adjudicate:** 7 finder hits in the held-out period that the NJT
  does not list.

## Adjudication, and two defects in the oracle

Six of the seven were genuine Labour Code amendments when read in the
gazette:
- `TV/2022/23` § 40 inserts § 51(7);
- `TV/2023/113` § 1 replaces § 122(4a);
- `TV/2024/29` § 71 inserts § 204/A;
- `TV/2026/34`, `TV/2026/49` and `TV/2026/72` amend § 188, § 71(3) and
  § 102(1).

The NJT does list all six. Two defects in the inventory builder (in the
data directory, not the repository) left them out:
1. **Footnote numbers are reassigned between states.** The builder keyed
   footnotes by number and kept the first text it saw, so a later
   footnote under a reused number was dropped.
2. **A missing verb.** 68 footnotes read "… iktatta be" (inserted), and
   the verb list had only "beiktatta".

The corrected inventory, `footnotes-v2.json`, was rebuilt from every
footnote of every state, not just for these six. It lists 45 amenders,
39 before. It added exactly these six and removed none.

**Bias:** the finder's own hits revealed these oracle defects. An amender
that both the old oracle and the finder missed would stay invisible.
After the rebuild none is visible, but that is weaker evidence than an
oracle checked independently of the finder.

The seventh, `TV/2021/141`, is a **false positive**. Every Labour Code
citation in it sits inside quoted new wording for the Haj.tv. (which
defines its own "Mt."). The text has 142 opening quotation marks and 141
closing ones. A block quote opens every paragraph and closes once, and
the finder's quote tracking does not have the multi-paragraph and
stray-mark rules the segmenter got after the freeze.

## Result 2: the same frozen output, corrected oracle

| Set | Found | Recall | Exact two-sided 95% interval |
| --- | ---: | ---: | --- |
| Development | 28 / 28 | 1.000 | 0.877–1.000 |
| Held out | 16 / 17 | 0.941 | 0.713–0.999 |

- **Precision in the held-out period:** 17 hits, 16 confirmed, 1 false
  positive (`TV/2021/141`), so 0.941.
- **The miss is `H/2023/AB/8`.** Its operative part finds that § 294(1)
  g) gg), **already repealed** on 2022-12-31, *was* unconstitutional
  ("megállapítja, hogy … alaptörvény-ellenes volt"), and bans its
  application in pending cases. It changes no state's text, but it is a
  legislative event the NJT records. The finder counts a Constitutional
  Court decision only where its operative part annuls ("megsemmisíti").
  This form was noticed before the freeze and deliberately not tuned for.

## Limits

- Small samples. 16 of 17 gives a 95% interval from 71% to 99.9%.
  Amenders of one act are not independent, representative observations,
  so even that interval is optimistic.
- The oracle was corrected after seeing the finder's output (see Bias
  above).
- The NJT is a comparison source, not ground truth. Every disagreement
  here was settled by reading the gazette.
- Recall is measured per instrument: does the finder find the amending
  instrument at all? Whether it finds every amending provision inside
  that instrument is the amending-provision gold set's job (A0, next).

## Defects to fix after this receipt

1. Quote tracking in `find_amendments.py`: apply the segmenter's
   multi-paragraph-quote and stray-mark rules.
2. Constitutional Court findings on repealed provisions, with application
   bans. These are an event with no text change and need their own kind in
   the event model (§ 5) rather than counting as an amendment of the text.

Both fixes will be measured against a new held-out set, not this one.

## Reproduce

From the data directory:
```
python3 -I tools/find_amendments.py TV/2012/1 --out mt_amend_heldout.jsonl
python3 -I njt/heldout_eval.py mt_amend_heldout.jsonl index-before-resplit.jsonl [njt/TV-2012-1/footnotes-v2.json]
```
The index saved before the re-split, the finder's output and both
reports are kept outside the repository, under
`~/artalis.io/data/citation-kane/eval/a0-heldout-2026-12-13/`.
