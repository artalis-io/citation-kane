# A3 Phase 2.3: per-issue layout calibration for payload-line ownership (pre-registration)

Status: **registered; nothing drawn, nothing read.** Dated 2026-12-22. Branch `fix/a3-p23-cal`
from `feat/a3-p23-int` at 619193d. This note fixes the experiment before any calibration line is
drawn or looked at. Once this commit is signed and the coordinator and project lead have approved
it:
- the rule, its parameters, the thresholds, the population and the exclusions do not change;
- the draw happens once and is never repeated;
- any deviation is reported as a deviation, beside the registered result.

Tool: `tools/mt_p23_cal_sample.py` (Python standard library plus the `pdftotext` binary, as
`tools/mt_p22_typography.py`). It holds the frame builder, the sampler, the decision rule and the
scorer. SHA-256 at registration: `32691e7ae44310e27416d5997e5321ae6160b59486cb53be9e8f8e360ffbf78f`.
Its self-test runs in `make check`, and 16 planted mutants of its rules are each rejected by it
(§ 12). **The draw has not been run.**

Data: `~/artalis.io/data/citation-kane/eval/a3/p23/cal/` (outside Git).

## 1. The question

Phase 2.3's dependency analysis ([mt-p23-dep.md](mt-p23-dep.md) § 5) has two ownership
mechanisms waiting for evidence:
- **P4-payload-lines.** Roots whose disputed words sit in an amending Act's quoted payload. Some
  are decided by the engine's block rule (`AP_BLOCK_WIDTH`, 80 code points) on the gazette
  view's lines. That width was set on the Mt. base only, so these roots need a per-issue
  calibration.
- **P4-base-typography.** The Phase 2.2 typography calibration failed for these roots
  ([mt-p22-own.md](mt-p22-own.md) § 4).

The question: **can gazette layout, read from PDF coordinates, decide payload-line ownership per
issue, and in which issues?** The layout here means three things:
- line continuation (a hyphenated line end);
- indentation (a hanging indent);
- block width (the room left at the end of a line).

Concretely: after the last line L of a list item, does the next line M continue the item (the
leaf owns it), or does M start a new block (closing words, which the closer owns)?

**What this can establish.** For each population issue: whether each of three one-sided signals
made **no wrong decision** on structure-fixed lines of that issue's quoted text, with enough
items for an exact 95% upper bound of at most 5% on its error rate. If so, the signal is
**admissible** for that issue.

**What it cannot establish.**
- The disputed case (closing words after a list's last item) is never fixed by the structure, so
  it is never a calibration item. The calibration tests the signals on the nearest structure-fixed
  analogues (§ 5). Transfer to the disputed lines is an assumption: the same issue sets its quoted
  text the same way. The receipt states this assumption beside every verdict.
- It decides nothing about the Mt. base (P4-base-typography). Every line of 2012-002 is excluded:
  all of it was seen in Phase 2.2.
- It applies nothing. Applying admissible signals to the P4 roots is a later, separately
  reviewed step (§ 11).

A failed or thin result never leads to a relaxed rule, a lower threshold, or a second draw.

## 2. Population

The population is the issues of the amending Acts behind the P4-payload-lines roots, as listed in
W5's `eval/a3/p23/dep/graph.json` (SHA-256 `ef32e119e476a8189a078b884a7f7d492732e18c01968340fbe8532948b608e9`).
Instrument-to-issue mapping: `eval/a2c6/devq/views/mk/instruments/index.jsonl`
(`bb959d8faa64d8d367cc5c7e9570deb503524c189d07c983b5f22964a236de72`).

| Issue | Act | Roots A (layout-decided / undecided) | Roots C | PDF SHA-256 |
| --- | --- | --- | --- | --- |
| 2012-080 | TV/2012/86 (Mth.) | 21 (17 / 4) | 19 (15 / 4) | `3932ce8e…98a6` |
| 2013-103 | TV/2013/103 | 4 (3 / 1) | 3 (2 / 1) | `697afe2f…c6e0` |
| 2013-222 | TV/2013/252 | 2 (0 / 2) | 2 (0 / 2) | `6de16c92…7dae` |
| 2014-186 | TV/2014/102 | 1 (0 / 1) | 1 (0 / 1) | `5225216d…a6cb` |
| 2015-041 | TV/2015/17 | 1 (1 / 0) | 1 (1 / 0) | `cb0a23e6…4412` |
| 2016-053 | TV/2016/23 | 1 (0 / 1) | 1 (0 / 1) | `c56ba83f…201c` |
| 2019-210 | TV/2019/126 | 1 (1 / 0) | 1 (1 / 0) | `fdf40871…b572` |
| 2021-118 | TV/2021/79 | 1 (0 / 1) | – | `e8adc223…78af` |
| 2022-211 | TV/2022/74 | 5 (0 / 5) | 5 (0 / 5) | `4e27242d…4110` |
| **9 issues** | | **37 (22 / 15)** | **33 (19 / 14)** | |

"Layout-decided" is W5's verdict `achievable-with-calibration`: the view's lines decide the root
under the engine's block rule. "Undecided" is `theoretical`: the view's lines do not decide it.
All nine issues are measured. An undecided root can gain only from a signal the view rule lacks:
the hanging indent, or the hyphen.

W5's text ([mt-p23-dep.md](mt-p23-dep.md) § 5) speaks of "17 roots decided … 16 undecided". The
graph gives 22 / 15 in A and 19 / 14 in C. 17 is TV/2012/86's count in A. This registration uses
the graph (open question 1).

## 3. Exclusions (fixed now; re-hashed at the draw)

The frame of an issue is its quoted text (§ 5), less the following.

| # | Exclusion | Source | SHA-256 |
| --- | --- | --- | --- |
| E1 | **Issue 2012-002** (the Mt.): not in the population. Every line was used or seen in Phase 2.2 | – | – |
| E2 | **Every line Phase 2.2's typography calibration used** in a population issue. This covers its examples of both classes and both splits, and the label, sibling and first-item lines each example rests on | `eval/a3/p22/own/typo/calibration.json`; tool `tools/mt_p22_typography.py` | `265e9f0c20bc626452169b4bd366a472d00ad25c0789e948a7b3cea6048468a0`; `2caaf43192079beb89f840a0cc8ff18e12647a6b16a868abf50ada482dfa3b40` |
| E3 | **Every page holding any line of an Mt.-directed section** (§ 3.1) | the issue's own text | – |
| E4 | **Every section headed by a carrier section named in an inspection log or a W5 root** of an instrument in the issue, whatever its text. Such sections fall under E3 | the ten logs below; `graph.json` | below |
| E5 | **Sealed material.** `eval/a3/p23/heldout/`, `njt/`, the Phase 2 readers and scores, `p21/eval`, `eval-dev`. The tool refuses these paths | – | – |

**How E2 is computed.** The tool replicates `mt_p22_typography.calibrate` and keeps track of
every line it touches. Before using the replica it checks two things:
- the replica returns exactly the examples that `calibrate` itself returns, on the same lines;
- per split and class, those examples reproduce the counts registered in `calibration.json`.

If either check fails, the draw is refused. The tool also requires the Phase 2.2 bbox cache to be
byte-identical to a fresh `pdftotext -bbox-layout` of the same PDF, and Phase 2.2's line parse to
equal the tool's own. If either differs, the draw is refused.

Phase 2.2 calibrated 8 of the 9 population issues (all but 2021-118). In 2021-118 no line was
used, so E2 excludes nothing there.

| Phase 2.2 bbox cache (`eval/a3/p22/own/typo/bbox/`) | SHA-256 |
| --- | --- |
| `2012-080.bbox.html` | `e7f61a63b6ecdfd60b729e0555a1288c1de2d9ff4c5e8a752a2a8e2844e65fcf` |
| `2013-103.bbox.html` | `54d2b15afe5bc9041d5437585d631b7a1ac5badf46261b7af4a5d770517819ea` |
| `2013-222.bbox.html` | `a41efe31d6c6c7a795aa9210bf07cd45823684403c9feb719b859d4979dee807` |
| `2014-186.bbox.html` | `f710fec393f3dfd3bb5a1925b5428dac5e4d36c0c3ba21acaf087f1254431dc6` |
| `2015-041.bbox.html` | `47f3ed73d12a3de7a67700fea3aca7ad0ab8447cf91bd0086cbf0c4dc4722e2c` |
| `2016-053.bbox.html` | `c08da4900bb78b9c87c16bcffabf23b81e0d0a2bb3bbc8bde95c566712b4d465` |
| `2019-210.bbox.html` | `2f65a326ce91543739de5d2b36118ffcd4f6c6052dd31eb11dfdaa7985cf2936` |
| `2022-211.bbox.html` | `abcc4f5ceb043b9d31f3f6f82ac1a985b13290d9c5736e13a6c0e8d6b52eb0da` |
| `2012-002.bbox.html` (E1; not read by the tool) | `a81575a28b79c24ab97084a068505b1eb367006afd063c3d76f4e08102c382b1` |

**Inspection logs** (Phase 2.3; every line names an Mt. unit, its section, and the instrument and
carrier through which it was seen):

| Log | Lines | SHA-256 at registration |
| --- | ---: | --- |
| `eval/a3/p23/adj/inspected.jsonl` | 153 | `71d0df1ad513b0b09f3b4abe2196b44603433be685be29da672aec102a667c7e` |
| `eval/a3/p23/cgran/inspected.jsonl` | 345 | `ed5562c6cf32757e58b6c7a1c6d367b414c833c38cc3f6f0327f976050c07581` |
| `eval/a3/p23/dep/inspected.jsonl` | 25 | `acf5a1a08a6cb1441d38bf767b4d88c963c03424f882e287ce95555074d8f64f` |
| `eval/a3/p23/int/inspected.jsonl` | 2 | `fca4141d6fca2ddad106504223e19b0bf938e1b76d00587262e7cad6c7217854` |
| `eval/a3/p23/inv/inspected.jsonl` | 130 | `b2240ef2c557737a55dde87f08f49618fb16fd2074de8f6faf696fea6e8bfb6e` |
| `eval/a3/p23/mth/inspected.jsonl` | 10 | `92833d0f573244591ab841f8877cd7071d8c53db379301defd816960969ed3f9` |
| `eval/a3/p23/order/inspected.jsonl` | 32 | `97891dfaa759f5f6aa2bd5abb3431f40e6e201ea8d9265631e7829f17c133cde` |
| `eval/a3/p23/own/inspected.jsonl` | 3 | `10afaf13b17b8bbc865815f95d18e1b10c6b174828de508aca72629b7d97c348` |
| `eval/a3/p23/struct/inspected.jsonl` | 13 | `fe874e862cc895b1213017c93c3757cf4eb7174076d8f374f21931b85e4b14a3` |
| `eval/a3/p23/ws/inspected.jsonl` | 54 | `82c3cbdaff5cf326f43f8e1f2b65c8589960998d111abf1e68dc0537d3cf3cbb` |

`p23/own` belongs to unfinished ownership work and may grow before the draw. The draw re-reads
every `p23/*/inspected.jsonl` except `heldout`, records each digest and applies E4 to all of them.
A log line without `unit` and `section` refuses the draw.

Earlier phases kept no line-level log:
- Phase 2 readers, Phase 2.1, and Phase 2.2 stage 1 (`p22/own/layout/`, the pdftotext layout of
  22 issues read for the Mt. disputes);
- the dependency analysis's view reads.

All of these read Mt. text through Mt.-directed amending provisions, so E3 covers them.

### 3.1 Mt.-directed sections

The tool reads the issue's lines in order. A **section segment** starts at every line outside a
quotation that begins with a section heading (`N. §`), and runs to the next. A segment is
**Mt.-directed** when its text, with or without hyphenated line ends joined, matches either of:
- `munka törvénykönyv` (case-insensitive, so the old Mt. of 1992 too) or `2012. évi I. törvény`;
- `Mt.` as a word (not `Mth.`).

E4 adds every segment headed by a logged or rooted carrier section number. Each such segment that
the text check missed is reported as a **detector miss**.

Every page holding a line of a flagged segment is excluded whole. If an issue has no Mt.-directed
segment, the detector has failed and the draw is refused: every population issue amends the Mt.

The frame is therefore quoted text that amends **other** laws in the same issues. The P4 payloads
are the issues' Mt. payloads; the calibration never reads them.

## 4. Disjointness from the held-out evaluation, without opening it

The held-out registration ([mt-p23-heldout-registration.md](mt-p23-heldout-registration.md)
§§ 1, 3) commits these facts publicly:
- every held-out item is **a unit of the Mt.** (a provision of the Phase 2 universe at a date);
- exposure is counted at three levels: the provision itself, its section, and any provision
  amended by the same amendment instruction.

The calibration frame contains:
- no line of the Mt. (E1);
- no page holding any part of a section that amends, names or quotes the Mt. (E3, E4).

So no calibration item can show a held-out provision, its section, or text of an instruction
that amends the Mt. **Disjointness holds at all three exposure levels by construction.** It
follows from the registration's public frame rule (Mt. units only) and needs no list of held-out
items. Nothing under `heldout/` was opened to establish it, and the tool refuses that path.

Residual risk: the detector misses an Mt.-directed section, and a reader then sees Mt. text. Two
guards answer it:
- the readers' `mt` question (§ 7) excludes the item and records an exposure line;
- every page a reader is shown is logged in `cal/inspected.jsonl` (issue, page, item), so the
  held-out audit can count any exposure.

## 5. Evidence, frame and classes (structure only; never the layout)

**Evidence.** `pdftotext -bbox-layout` of `mk/pdf/ISSUE.pdf` (poppler; the version is recorded),
written to `cal/draw/bbox/`. Each line comes with its words' boxes in PDF points, ordered as in
Phase 2.2 (page, y to 0.1 pt, x). The õ and û font substitutes are folded. Page furniture is
dropped: lines that are a page number alone, or that contain the running head
`MAGYAR KÖZLÖNY`.

**Quotations.** Opening „ and closing ” are tracked in reading order, with nesting depth. A line
belongs to a quotation when it starts inside one or starts with „. Quotations longer than 600
lines are dropped.

**Boundary.** A pair (L, M) of consecutive non-furniture lines that:
- lie in one quotation, with the quotation still open after L;
- lie on the same page and in the same column (xMin either side of the page's centre);
- have M below L by at most 2.5 line heights.

**Labels** (after an optional leading „): point `a)`–`zzz)`, numbered `1.`, paragraph `(1)`,
section `1. §`. Sibling succession is as in Phase 2.2:
- letters: the last letter advances by one;
- numbers: the number advances by one;
- paragraphs: `(n)` to `(n+1)`.

A label's successor sibling is the first later label at the same x (within 0.5 pt), within 60
lines, if it is of the same kind and succeeds it.

| Class | Structure that fixes it | Truth | Reference item for the indent |
| --- | --- | --- | --- |
| `W-item` | L and M inside one list item: after its label, before its successor sibling, no label between | M continues the item | the item |
| `W-para` | the same inside a paragraph with no items | M continues the paragraph | – |
| `O` | M is a line of a unit's opening words: after the unit's label line, before its first item (`a)`, `aa)`, `1.`), which has a successor sibling and sits right of the unit's label | M is the unit's, **not** the first item's | the first item |
| `B` | M begins with a label: the successor sibling of an earlier label, or a first item with a successor | M starts a new block | – |

Lines after a list's last item are never a calibration item: the structure does not fix them.

A reference label must have a measurable x. A label set right after „ does not, so it is never a
reference: `W-item` and `O` items needing one are dropped, and a `B` item keeps no reference.

## 6. The rule (fixed now)

Three one-sided signals:

| Signal | Fires when | Says |
| --- | --- | --- |
| **H** hyphen | L's last word ends in U+002D, U+00AD or U+2010, and M starts with a lower-case letter | M continues L's unit |
| **I** indent | the issue has a hanging indent h (below), and \|xMin(M) − x0 − h\| ≤ 1.5 pt, where x0 is the reference item's label x | M is the item's |
| **F** fill | xR − xMax(L) − width(M's first word) ≥ 6.0 pt | M's first word would have fitted on L, so L ended at a hard break: M starts a new block |

Definitions:
- **xR** is the 75th percentile of xMax over the lines of that page and column with at least 6
  words. With fewer than 5 such lines, F does not fire.
- **h** is the median of xMin(M) − x0 over the **calibration** split's reader-confirmed
  `W-item` items. It is established only if all of these hold:
  - there are at least 30 such items;
  - h ≥ 4.0 pt;
  - at least 80% of the items lie within 1.5 pt of h.
  Otherwise I never fires in that issue.

**Combined decision**, using only the issue's admissible signals:
- F together with H or I: **no decision** (a conflict);
- F alone: a new block (the closer's);
- H or I alone: the leaf's;
- otherwise: no decision.

**No signal ever decides from a line at the label column.** Phase 2.2's two-sided rule failed on
exactly that (a continuation of 107. § c) set at the label column), so it is not used.

**Provenance of the parameters.**
- 1.5 pt and 4.0 pt are Phase 2.2's registered values, set on one page of 2012-002.
- 6.0 pt (more than two word spaces of 10-pt text), 6 words, the 75th percentile and 2.5 line
  heights were fixed from typographic reasoning alone. **No population line, coordinate or
  result was looked at to set them.**
- The only real bbox read in preparing this registration was the cover page of 2009-179 (outside
  the population, not Mt. text), to confirm the markup the parser expects.

## 7. Sampler, seed, split and readers

**Seed.**
- 64 hexadecimal characters from `secrets.token_hex(32)`, generated 2026-12-22 and kept only in
  `eval/a3/p23/cal/seed.txt` (mode 0400, never in Git).
- **SHA-256 of the seed (the file's exact bytes): `e3f74cf182d5155f7143d60108cb6d6c4ec06a83270e74a4fd217f961a849a56`.**
- The tool refuses a seed with any other digest. The seed is revealed in the receipt, after the
  draw.

**Split (by quotation).** An item is held out when the first hexadecimal digit of
SHA-256(`seed|issue|page|y`) of its quotation's first line is 0–7, about half. Otherwise it is in
the calibration split. Every item of a quotation falls in one split. The seed enters the hash, so
the split cannot be predicted from the repository.

**Sample.** For each issue, split and class:
1. the frame's items are sorted by position;
2. they are shuffled by `random.Random("seed/issue/split/class")`;
3. items are taken in that order up to the cap, at most 4 per quotation (typesetting within one
   quotation is correlated).

| Cap per issue | W-item | W-para | O | B |
| --- | ---: | ---: | ---: | ---: |
| calibration | 60 | 20 | 30 | 60 |
| held-out | 60 | 30 | 40 | 80 |

Sampled items across all issues are shuffled by `random.Random("seed/packets")`, numbered
`c23-NNNN`, and put into packets of 25.

**What a packet holds.** The item id, the issue, the PDF path and the page, and the text of the
item's lines with up to 8 lines before L and 4 after M. The context comes from the same page only
(a neighbouring page may be an excluded Mt. page), and L and M are marked.

**What a packet never holds.** The class, the split, any coordinate, any signal, any decision,
or any engine output. These stay in `manifest.json`, which only the coordinator reads.

**Readers: who measures.**

| Role | Who | Sees |
| --- | --- | --- |
| Designer | the agent that wrote this rule and tool | nothing from the draw before the receipt; does not run the draw, the readings or the scoring |
| Coordinator | runs `draw` and `score`, assigns packets, writes the receipt | manifest, verdicts |
| Readers 1 and 2 | fresh agents that did not design the rule, did not see this tool's code, and have not worked in Phase 2.2 or 2.3 ownership | their packets and the named PDF page only |
| Reader 3 | a fresh agent, the same conditions | only items where readers 1 and 2 disagree |

Every item is read by two independent readers. Readers decide the **structure from the text**:
labels and their sequence. They use the PDF page only to confirm that L and M are consecutive lines
of one quotation. Each reader answers per item:

- `consecutive`: L and M are consecutive lines of one quotation on the page;
- `m_label`: M begins with a list-item or paragraph label;
- `relation`, one of:
  - `new_unit`
  - `continues_item`
  - `continues_paragraph`
  - `opening_words`
  - `closing_words`
  - `other`
- `mt`: the quotation is, or amends, the Munka Törvénykönyve.

How answers become a class:
- `new_unit` with `m_label` gives `B`; `continues_item` gives `W-item`; `continues_paragraph`
  gives `W-para`; `opening_words` gives `O`.
- Anything else, or `consecutive` false, is not a class.
- An `mt` answer excludes the item and records an exposure line.
- The final class is the one readers 1 and 2 agree on, or the one reader 3 shares with either of
  them. Otherwise the item is unresolved.

**An item is scored only if its final reader class equals its structural class.** The readers
never see a signal, so this exclusion cannot depend on the outcome.

Readers log every page they open in `cal/inspected.jsonl` (issue, page, item id).

## 8. The decision rule per issue (thresholds fixed now)

The counts below are of scored (reader-confirmed) items. A signal is wrong when:
- F fires on `W-item`, `W-para` or `O`;
- H fires on `B`;
- I fires on `O` or `B`.

A signal is correct when:
- F fires on `B`;
- H fires on `W-item`, `W-para` or `O`;
- I fires on `W-item`.

| Signal | Admissible for the issue iff (all) |
| --- | --- |
| F | 0 wrong in calibration and held-out; ≥ 30 continuation items (W-item + W-para + O) in calibration; **≥ 59** in held-out; ≥ 5 correct held-out decisions |
| H | 0 wrong in both splits; ≥ 30 `B` in calibration; **≥ 59** `B` in held-out; ≥ 5 correct held-out decisions |
| I | h established on calibration; 0 wrong in both splits; ≥ 10 `O` in calibration; ≥ 20 `O` and **≥ 59** `O` + `B` in held-out; ≥ 10 correct held-out decisions |

- 59 is the smallest held-out count at which zero errors give an exact one-sided 95% upper bound
  ≤ 5.0% (1 − 0.05^(1/59) = 4.95%). The bound is reported per signal and issue. Items are
  clustered by quotation (at most 4 per quotation and class), and the receipt also reports the
  number of distinct quotations behind each count.
- A signal with too few correct decisions is **inert** and not admissible: it would decide
  nothing.

**The issue is admissible** iff at least one signal is admissible. Then:
- the combined rule (§ 6), using only admissible signals, must make no wrong decision on the
  held-out split;
- at most 10% of the issue's sampled items may be unconfirmed (reader class differs, unresolved,
  or not a class; `mt` items aside).

If more than 10% are unconfirmed, the structural frame is unreliable there and the issue is
**refused** whatever the signals did.

**On failure: refuse, never guess.**
- A refused issue gets no layout constraint. Its disputes stay disputed, and the engine's
  existing block rule (view text, 80 code points) gains no qualification from this experiment.
- A refused signal is not used in that issue.
- No threshold is lowered.
- No item is re-read to change a class once readings are in, except by the reader-3 rule.
- No second draw is made.

## 9. What may and may not change after the draw

**May not change:**
- the population, the exclusions, the frame rules, the classes, the signals, their parameters;
- the split, the caps, the thresholds, the reader questions;
- the tool's frame, rule and score code.

**May change only as reported deviations, with before-and-after digests:**
- a fix to a crash in packet writing or file handling that changes no item, class, split or
  decision;
- the assignment of readers to packets.

**If a frame defect is found** (for example, readers reject many items of a class), it is
reported, and those items are already excluded by the confirmation rule. It is **not** fixed and
re-drawn under this registration.

A new calibration would need its own registration, a new seed, and a population disjoint from
this sample. No such population exists in these nine issues once this draw has been read.

## 10. Commands and the receipt that will follow

```
tools/mt_p23_cal_sample.py draw  --data ~/artalis.io/data/citation-kane \
    --seed-file ~/artalis.io/data/citation-kane/eval/a3/p23/cal/seed.txt \
    --out ~/artalis.io/data/citation-kane/eval/a3/p23/cal/draw
# readers: cal/draw/packets/batch-NNN.json -> cal/readings/reader-{1,2,3}.jsonl
tools/mt_p23_cal_sample.py score --data ~/artalis.io/data/citation-kane --seed-file …/seed.txt \
    --dir …/cal/draw --reading …/reader-1.jsonl --reading …/reader-2.jsonl [--reading …/reader-3.jsonl]
```

`draw` records the following in `cal/draw/manifest.json` (and `manifest.sha256`):
- the tool digest, the Phase 2.2 tool digest, the pdftotext version and every exclusion source's
  digest;
- per issue: the PDF and bbox digests, the excluded pages, the detector misses, the number of
  Phase 2.2 lines excluded, the reproduced Phase 2.2 counts, and the frame and sample counts by
  split and class;
- the sample.

`draw` refuses to run twice. `score` re-checks the manifest, the seed and every bbox digest, and
writes `verdicts.json` once.

**Receipt** (`docs/a3/mt-p23-cal.md`, after scoring):
- the seed revealed, with its digest check;
- the manifest and verdict digests;
- frame and sample sizes per issue, split and class;
- reader agreement, reader-3 cases and unconfirmed shares;
- per issue: h, each signal's wrong and correct counts per split, its 95% bound and its
  admissibility, the combined held-out decisions, the verdict and the refusal reasons;
- detector misses and `mt` exposures;
- deviations;
- the transfer assumption (§ 1), stated beside the verdicts.

The receipt names which P4 roots lie in admissible issues; it applies nothing.

## 11. Out of scope here

- **Applying the admissible signals to the P4 roots.** That step needs, for each root, its
  disputed boundary located in PDF coordinates, a reference label with a measurable x, and the
  engine input that fixes a payload split's owner (Phase 2.2 limit 2). It is designed and reviewed
  separately. Any hand inspection of a root's Mt. text there is logged under the held-out rules.
- The Mt. base (P4-base-typography): no fresh calibration set exists (E1).
- The A2c.6 audit packets read instrument views of many issues for a different question
  (extraction correctness). They are not an exclusion source here (open question 3).

## 12. Validation at registration

- `tools/mt_p23_cal_sample.py --self-test`, in `make check`, on synthetic bbox pages. It covers:
  - quotation tracking; the Mt.-section detector, including the carrier check and page exclusion;
  - the four classes, including that closing words are never an item and that a quote-led label
    is never a reference;
  - equality of the line parse and the Phase 2.2 replica with `mt_p22_typography` itself, and
    refusal of unreproduced counts;
  - signals, conflict and the hanging-indent estimate; the 95% bound;
  - the seeded, deterministic, capped draw and the split; the seed commitment; sealed paths;
  - reader classes and adjudication; per-signal admissibility; the end-to-end score, including
    refusal of a thin issue and of an unreliable frame.
- Planted mutants, each rejected by the self-test (16/16), from a scratch run (not in the
  repository):
  - a conflict decides;
  - no page exclusion;
  - no per-quotation cap;
  - F wrong on `O` ignored;
  - I wrong on `O` ignored;
  - closing words taken as `W`;
  - the seed unchecked;
  - no frame-defect refusal;
  - the indent share ignored;
  - a quote-led reference kept;
  - the Phase 2.2 count check off;
  - the carrier check off;
  - the split degenerate;
  - the sealed-path guard off;
  - the Mt. text check off;
  - the held-out minimum ignored.
- Results of `make check` and `tools/lint.py` on this branch, and the CI run, are in the commit
  report.

## 13. Disclosures

- No population PDF, bbox, view or frame was opened or computed for this registration.
- The draw has not been run, and the seed has been read by no one.
- While locating the exclusion logs, a `find` over `eval/a3` walked the directory entries under
  `p23/heldout/` (names only). Its filter printed nothing from there, and no file there was
  opened.
- The designer read the public parts of the held-out registration (§§ 1–3) and the exposure
  levels only.

## 14. Open questions for the reviewer

1. **Root count.** The dependency receipt's "17 decided / 16 undecided" against the graph's
   22 / 15 (A) and 19 / 14 (C). This registration uses the graph.
2. **Transfer.** The calibration population is other laws' quoted text in the same issue. Is that
   an acceptable stand-in for the issue's Mt. payloads? The alternative, the Mt. payloads' own
   structure-fixed lines, is excluded because development has inspected those sections and the
   held-out frame covers them.
3. **A2c.6 audit material.** Should pages that A2c.6 auditors saw be excluded too? They answered a
   different question, but it is the same typesetting.
4. **Frame size is unknown until the draw.** Small single-purpose Acts (TV/2015/17, TV/2016/23,
   TV/2014/102, TV/2021/79) may lack non-Mt. quoted list text in their issues. They may then be
   refused for too few items. This is accepted as a possible outcome, not a reason to relax.
5. **Readers.** Two readers per item, for up to about 3,400 items if every frame fills its caps.
   Is the reading budget acceptable, or should the caps be lowered **before** the draw (never
   after)?

## 15. Amendment 1 (2026-12-22, before the draw)

Appended, not edited: §§ 1–14 above stand as registered at 248e90a. **Before the draw,
[mt-p23-cal-amendment-1.md](mt-p23-cal-amendment-1.md) amends them.** That note answers the
open questions (§ 14) with the project lead's default decisions. Where it differs from §§ 1–14,
it governs. It adds:
- exclusion E6 (pages A2c.6 auditors saw);
- layout strata within an issue, with per-stratum calibration and refusal;
- the structural-corroboration rule for applying a layout decision;
- the mandatory geometry-disabled comparison;
- the qualification receipt required before the cumulative engine uses any geometry-derived
  decision;
- the reading-budget gate on `draw`.

It registers the amended tool's digest and keeps the seed commitment.

## 16. Amendment 2 and planning report (2026-12-22, before the draw)

Appended, not edited. [mt-p23-cal-amendment-2.md](mt-p23-cal-amendment-2.md) records:
- the project lead's decisions on amendment 1;
- the seedless planning run (per issue and stratum; `eval/a3/p23/cal/plan/plan-strata.json`);
- the general mechanism for incomplete inspection logs (`tools/mt_p23_exposure.py`, used first for
  the § 99 log);
- exclusion E7 (pages of the A2c.6 re-adjudication instruments);
- the rule that a stratum's unused capacity never transfers to another;
- the statistical account (clustering and multiple decisions).

The draw stays sealed. Scope, caps, budget and the admissibility criterion await the final
registration.
