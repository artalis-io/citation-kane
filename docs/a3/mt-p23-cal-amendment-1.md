# A3 Phase 2.3: per-issue layout calibration, amendment 1 (before the draw)

Status: **registered amendment; nothing drawn, nothing read.** Dated 2026-12-22. Branch
`fix/a3-p23-cal`, on top of the registration commit 248e90a. This note amends
[mt-p23-cal-preregistration.md](mt-p23-cal-preregistration.md) ("the registration") before the
draw. It answers the registration's five open questions (§ 14) with the project lead's default
decisions, and it adds what those decisions require. The registered text is not edited. Its only
change is an appended § 15 that points here.

Where this note and the registration differ, this note governs. Everything it does not change
stands as registered.

| Object | SHA-256 |
| --- | --- |
| Registration text at 248e90a (as registered) | `37d28ebf3326e78ab5c3f48b452028fce8d8a2ae1d72cf85f29eb16e3fd0360c` |
| Tool at 248e90a (as registered) | `32691e7ae44310e27416d5997e5321ae6160b59486cb53be9e8f8e360ffbf78f` |
| **Tool as amended** (`tools/mt_p23_cal_sample.py`, `VERSION = cik-a3-p23-cal/2`) | **`bdbb6c2d10beb73f1b04088d388d64bf4dc70018cd7cacfe158211e07c7d7408`** |
| Seed commitment (unchanged) | `e3f74cf182d5155f7143d60108cb6d6c4ec06a83270e74a4fd217f961a849a56` |

**The draw has not been run, and it cannot run yet.** `draw` refuses until the project lead's
reading budget is registered (§ A8). The registration text's digest after the appended § 15, and
this note's digest, are in the commit report.

## A1. The project lead's decisions and the open questions

The project lead gave five default decisions without seeing the exact questions:
1. pre-register the calibration methods and acceptance thresholds;
2. use fresh, independently adjudicated material outside the Mt. evaluation population;
3. calibrate per gazette issue, accounting for different layouts **within** an issue;
4. require independent structural corroboration before typography resolves an ownership dispute;
5. preserve geometry-disabled comparisons, and keep uncertainty when evidence conflicts.

The lead also requires a separate qualification receipt before any geometry-derived decision is
enabled in the cumulative engine (§ A7).

The defaults map onto the registration's open questions as follows.

| Open question (§ 14) | Settled by | Outcome |
| --- | --- | --- |
| Q1 Root count | fact, recomputed | the graph is right: 22 / 15 (A), 19 / 14 (C) (§ A2) |
| Q2 Transfer from other laws' quoted text | default 2, narrowed by default 3 | accepted, for the same issue **and stratum** only (§ A3) |
| Q3 Pages A2c.6 auditors saw | default 2 ("fresh") | excluded as E6 (§ A4) |
| Q4 Small issues may be refused | defaults 1 and 3 | stands; strata make refusal more likely (§ A5) |
| Q5 Reading budget | **not decided by the lead** | minimum sizes computed and caps proposed; **open** (§ A8) |

Default 1 is met by this note and the registration together: every method and threshold is fixed
before the draw, and the tool refuses to draw until the remaining open item (the budget) is
registered too.

## A2. Q1: the root count

Recomputed from W5's `eval/a3/p23/dep/graph.json` (SHA-256
`ef32e119e476a8189a078b884a7f7d492732e18c01968340fbe8532948b608e9`; `work/graph.json` is
byte-identical). The roots counted have mechanism `P4-payload-lines`.

| | Decided by the layout (`achievable-with-calibration`) | Undecided (`theoretical`) | Total |
| --- | ---: | ---: | ---: |
| Mode A, roots | **22** | **15** | 37 |
| Mode A, distinct disputed provisions (`top`) | 20 | 13 | 33 |
| Mode C, roots | **19** | **14** | 33 |
| Mode C, distinct disputed provisions | 19 | 12 | 31 |
| of which TV/2012/86 (Mth.), A / C | 17 / 15 | 4 / 4 | 21 / 19 |

`stage-A.json` and `stage-C.json` give the same counts. Every undecided root carries the same
evidence, "gazette view layout does not decide the dispute (undecided)". The verdict comes from
`mechanism()` in `tools/mt_p23_dep.py`: a payload ownership root is `achievable-with-calibration`
exactly when its re-read view layout is `decided`.

**Answer: the graph is right.** W5's receipt ([mt-p23-dep.md](mt-p23-dep.md) § 5) says "17 roots
decided … 16 undecided". That is not a count of any set in the graph:
- 17 is TV/2012/86's decided count in mode A, not the total;
- 16 matches no definition tried here. The candidates were roots, distinct provisions, roots in
  a sufficient set (A 18 / 14), roots with a sole gain (A 14 / 9), and the union of A and C (41 /
  29; the two modes' root keys are disjoint);
- 17 + 16 = 33, which is mode C's total. The text most likely put TV/2012/86's A count beside a
  remainder of C's total.

The dependency receipt is dated and is not rewritten. This note records the correction. The
registration's population table (§ 2) already used the graph's counts, so nothing in the
population changes.

## A3. Q2: transfer from other laws' quoted text (default 2)

The calibration material is the quoted text, in the same gazette issue, of amendments to laws
**other than** the Mt. That fits default 2 on each count:
- **Outside the Mt. evaluation population.** The held-out audit's items are units of the Mt.
  ([mt-p23-heldout-registration.md](mt-p23-heldout-registration.md) § 1). E1, E3 and E4 remove
  every Mt. line and every page with a line of an Mt.-directed section (§ A6).
- **Fresh.** No development step read it. Phase 2.2's lines (E2), every page named in an
  inspection log or a W5 root (E4), and, by this amendment, every page an A2c.6 auditor was given
  (E6) are excluded.
- **Independently adjudicated.** Each item is read by two fresh readers. They did not design the
  rule and see no signal, class or coordinate. A third reader takes their disagreements
  (registration § 7).

The alternative is the Mt. payloads' own structure-fixed lines. Default 2 rules it out: those
sections were inspected in development, and the held-out frame covers them.

**Default 3 narrows the transfer assumption.** A verdict now transfers only to disputed lines in
the **same issue and the same layout stratum** (§ A5). Before, it transferred to any line of the
issue. The receipt states this assumption beside every verdict, as the registration requires.

## A4. Q3: pages A2c.6 auditors saw (default 2): exclusion E6

"Fresh" excludes them. The registration's exclusion table gains a row:

| # | Exclusion | Source | Digest |
| --- | --- | --- | --- |
| E6 | **Every page named by an A2c.6 audit packet** in a population issue, whatever the packet's question | `eval/a2c6/audit/records/batch-*.json`, `instruments/I-*.json`, `matching/M-*.json`, `thirdreader/T-*.json` | page set `370df5a4e24d75bcb6f39356a6fc8cbce9ead43c0f9d3612a24f4626a1d8cf9e`; the audit's `registered-2.sha256` `a84a69b41b3ee878c1e2818f5e251d0b1df17b8003bf192fab0bb92353b46d87`, `manifest-2.json` `80483586fa158f4705b05cf04aee67a2597ba6d4c0663c9ac2c17ee461db7e1e` |

**How E6 is computed** (`a2c6_pages`). The tool reads only these fields, and no text, record or
answer:
- record packets: `source.pdf` and `source.pdf_pages`;
- instrument packets: `instrument`, `pdf` and `pdf_pages`;
- matching and third-reader packets: `instrument` and `pdf_pages`. These packets carry no PDF
  path, so the issue comes from the instrument packet with the same key. A packet whose
  instrument has no instrument packet refuses the draw.

The steps:
1. A page range `[first, last]` is inclusive.
2. The issue is the PDF's file name.
3. The union per issue is written canonically: JSON with sorted keys and pages, and no spaces.
4. Its SHA-256 must equal the digest registered above (`A2C6_PAGES_SHA256`), or the draw refuses.
5. In each population issue, every page of the union is excluded whole, like an E3 page.

The manifest records the number of pages excluded by E6 and the number excluded by E6 alone.

At registration the union names 7,227 pages in 892 issues. The matching and third-reader packets
add no page beyond their instrument packets. The pages it names per population issue:

| Issue | 2012-080 | 2013-103 | 2013-222 | 2014-186 | 2015-041 | 2016-053 | 2019-210 | 2021-118 | 2022-211 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Pages named | 1 | 1 | 174 | 5 | 0 | 1 | 1 | 1 | 4 |

2013-222 loses 174 pages, the span of an instrument packet. Its frame may become too small (Q4).

What was read to set E6 up: the packets' field names; one record and one instrument packet's
`pdf` and `pdf_pages`; the matching and third-reader packets' top-level keys and `instrument`
values; and the page union itself. No packet text was read.

Not covered by E6:
- The A2c.6 re-adjudication packets (`eval/a2c6/readjudication/`) carry no page identifier, only
  `issue_span`. Turning a span into pages would mean reading views, so they are not included.
- Audits before A2c.6 (A2c qualification, A2c.5 stage 5) are not A2c.6 material and are outside
  Q3.

## A5. Default 3: layout strata within an issue

**Stratum of a line.** It comes from structure only, never from a reader's class, a signal or a
decision. A stratum is the triple *section type | column count | page geometry class*:

| Component | Definition (fixed now) |
| --- | --- |
| Section type | The kind of the host instrument: `act`, `decree`, `resolution` or `other`, with `-annex` added inside an annex. Read outside quotations, in reading order. **An Act heading** is a line that is exactly `YYYY. évi ROMAN. törvény`, and it also gives the Act's key `TV/YYYY/N`. **A decree, resolution or other heading** is a line starting `A`/`Az` with `N/YYYY. (MONTH. DAY.)` and ending in `rendelete`, `határozata` (or `utasítása`, `végzése`, `közleménye`, all `other`); the ending word may be the first word of the next line. **An annex** starts at a line beginning `[N.] [számú] melléklet` and runs to the next instrument heading. Before the first heading the type is `other`. A heading inside a quotation changes nothing |
| Column count | Per page. **2** iff at least 5 lines of at least 6 words end left of the page centre **and** at least 5 such lines start right of it; else **1**. The 5 and 6 are the registration's `XR_MIN_LINES` and `XR_MIN_WORDS` |
| Page geometry class | Per page. The page size in points, rounded to whole points (for example `596x842` portrait, `842x596` landscape) |

L and M of an item lie on one page inside one open quotation, so the item has one stratum.
Misdetecting a heading only moves items between strata. It cannot depend on the outcome.

**Per stratum, not per issue.** Everything the registration did per issue is now done per
(issue, stratum):
- the sample (caps, the per-quotation cap of 4, and the random stream
  `seed/issue/stratum/split/class`);
- the hanging indent h, which needs at least 30 calibration W-items in that stratum;
- each signal's admissibility, with the registration's thresholds unchanged (§ 8);
- the combined held-out rule (no wrong decision);
- the frame-defect refusal (more than 10% unconfirmed refuses the stratum);
- the geometry-disabled comparison (§ A7).

xR stays per page and column, as registered. The split stays by quotation, as registered: a
quotation spanning two strata keeps one split.

**Refusing a stratum with too few items** happens twice:
1. **At the draw, unread.** After sampling, a stratum whose sample meets **no** signal's count
   minima in both splits is refused and not put in any packet. The minima are those of
   registration § 8, read on structural classes: F needs ≥ 30 calibration and ≥ 59 held-out
   continuation items; H needs ≥ 30 and ≥ 59 `B`; I needs ≥ 30 calibration `W-item`, ≥ 10
   calibration `O`, ≥ 20 held-out `O` and ≥ 59 held-out `O` + `B`. The manifest records the
   refused strata and their sample counts.
2. **At scoring**, the same minima on reader-confirmed items, as registered.

A refused stratum is never admissible and gains no layout constraint.

**Target strata.** For each issue the tool also computes the strata of the segments that carry
the issue's P4-payload-lines roots. A carrier is a root's `carrier` in `graph.json`. Its segment
is the one headed by the carrier's section number inside the root instrument's own Act. The
tool reads these Mt. lines only for their stratum labels. It writes no Mt. text. Carriers it
cannot locate are recorded as `target_carriers_not_located`.

A verdict can only ever serve a root whose disputed line lies in an admissible stratum of its own
issue. A root in any other stratum stays undecided.

**Q4 stands.** Small single-purpose Acts may lack enough non-Mt. quoted list text, and strata
divide what there is. More refusals are possible: whole issues, or every target stratum of an
issue. That is an accepted outcome, not a reason to pool strata or relax a threshold.

## A6. Default 4: typography never resolves an ownership dispute alone

The calibration measures whether layout signals agree with structure on lines that the structure
already fixes. **Admissibility is necessary but not sufficient.** When a later step applies an
admissible stratum's combined decision to a disputed line (closing words after a list's last
item), the decision counts only if **independent structural corroboration** agrees. The rule is
`resolve` in the tool, and the application step must use it unchanged.

**What counts as corroboration.** Exactly these three kinds, each naming an owner (`leaf` or
`closer`) for the disputed words:

| Kind | Counts when | Owner it gives |
| --- | --- | --- |
| `designation` | An amending provision, in a Magyar Közlöny issue we hold, names a part of the **same unit in the same text state** (between the payload's commencement and the unit's next replacement). Either it designates the parent's closing words (`záró szövegrész`, in any case form such as `záró szövegrészében`, `záró szövegrésze`), or it replaces or amends the list's last item by a quotation that contains the disputed words as the item's text, or that ends before them | closing words: `closer`; the item's quotation contains the words: `leaf`; the item's quotation ends before them: `closer` |
| `label-sequence` | The numbering or label sequence of the same quotation places the disputed line. If a later label in the quotation is the successor sibling of the item that holds the line, the line lies inside the list. If the line itself begins with a label of the parent's or an ancestor's sequence, it starts a new block | inside the list: `leaf`; a new block: `closer` (the new unit) |
| `section-boundary` | A section (`N. §`), a paragraph `(n)`, a structural heading or the closing quotation mark `”` falls at the line boundary in question, so the words after it belong to the next unit | `closer` (the next unit) |

**Not corroboration**, because it is typography or comes from it:
- coordinates, indentation, line width or fill;
- hyphenation;
- the gazette view's line breaks, and the engine's view block rule (`AP_BLOCK_WIDTH`, 80 code
  points);
- Phase 2.2's typography;
- punctuation;
- the meaning of the words.

Sources that are never used: the Nemzeti Jogszabálytár, and anything under the held-out seal.
Any Mt. text read to find a designation is logged under the held-out exposure rules, as
registration § 11 already requires.

**Outcomes** (`resolve(layout, corroboration, view)`). Every conflict keeps uncertainty. Each
row's blocker is typed:

| Situation | Result |
| --- | --- |
| The layout decides, and every corroboration names the same owner | **decided**, with the layout and the corroboration kinds as provenance |
| The layout decides, but there is no corroboration | uncertain, `no-structural-corroboration` |
| The layout and the corroboration disagree | uncertain, `layout-structure-conflict` |
| Corroborations disagree with each other | uncertain, `structure-conflict` |
| The engine's own view-line decision disagrees with the layout | uncertain, `layout-view-conflict` |
| The layout makes no decision (a refused or inert stratum, or a signal conflict) | uncertain, `no-layout-decision` |
| A non-structural "corroboration" (any other kind) is offered | refused (an error, never a decision) |

Structure alone may sometimes decide a line, for example a label sequence or section boundary
that fixes it. That is not a geometry-derived decision, and it is outside this experiment and
its qualification.

## A7. Default 5 and the engine: comparisons, uncertainty and the qualification receipt

**A geometry-disabled comparison is mandatory in the calibration receipt.** For every scored
(issue, stratum), the score writes a `comparison` beside the verdict:
- the held-out combined decisions with the admissible signals;
- the same with every coordinate signal (I and F) disabled. Only H stays, which reads the
  line-end text;
- no layout at all (every item undecided);
- the counts of items decided only with geometry, decided only without it, and changed by it.

The receipt reports all three columns. A receipt without them is incomplete and cannot be
qualified.

**Uncertainty is kept wherever evidence conflicts:**
- signals disagree: F against H or I, no decision (registration § 6);
- the layout disagrees with structure, structure disagrees with itself, or the layout disagrees
  with the engine's view rule (§ A6);
- readers disagree and reader 3 matches neither, so the item is unresolved and not scored;
- a stratum is refused, too small, unreliable or wrong on the held-out split.

None of these is ever turned into a decision by a default, a preference order or a tie-break.

**The qualification receipt.** Geometry-derived decisions stay off in the cumulative engine (the
Mt. reconstruction ledger runs, modes A and C) until a **separate qualification receipt** has
been signed and the project lead has approved it. That receipt comes **after** the calibration
receipt (`docs/a3/mt-p23-cal.md`) and must show:
1. each P4-payload-lines root that lies in an admissible stratum: its disputed boundary in PDF
   coordinates, its stratum, the layout decision, the corroboration found (kind and source) and
   `resolve`'s result or blocker;
2. engine runs at 2026-12-31 with geometry-derived decisions **disabled** (the reference) and
   **enabled**, on the fixed denominators (A 510, C 513, ledger v3.2 with `--primary` for C);
3. collateral against the reference: newly determined, newly undetermined, and changed
   determined values, each with its adjudicated reason;
4. `wrong_confident` = 0;
5. the held-out exposure log for every Mt. page read in step 1;
6. the formal and review obligations of any C change (AGENTS.md).

The calibration receipt alone enables nothing.

## A8. Q5: minimum sample sizes and the reading budget (open)

**The registered thresholds fix the minimum counts.**
- A signal is admissible only with zero wrong decisions in both splits, and at least 59 held-out
  items on which it could err. That gives an exact one-sided 95% upper bound on its error rate of
  at most 5% (1 − 0.05^(1/59) = 4.95%).
- The test's power is the chance that a signal with true error rate p passes: (1 − p)^n over the
  n at-risk items of both splits. At n = 59 that is 94% for p = 0.1%, 74% for p = 0.5%, 55% for
  p = 1% and 5% for p = 5%. At n = 89 (59 held-out plus 30 calibration) it is 92%, 64%, 41% and
  1%. So 80% power needs p ≤ 0.38% at n = 59 and p ≤ 0.25% at n = 89. A signal has to be nearly
  perfect to pass. Larger samples lower the power for a fixed p.
- The "at least k correct held-out decisions" rules need enough items for the signal to fire.
  The sizes below give an 80% chance of reaching k, for a firing rate r that is unknown before
  the draw:

  | Rule | r = 0.1 | 0.2 | 0.3 | 0.5 | 0.8 |
  | --- | ---: | ---: | ---: | ---: | ---: |
  | k = 5 (F on held-out `B`, H on held-out continuations) | 66 | 33 | 21 | 12 | 7 |
  | k = 10 (I on held-out `W-item`) | 124 | 61 | 40 | 24 | 14 |

**Minimum per (issue, stratum).** These are reader-confirmed items. The column marked "drawn"
allows the 10% unconfirmed share the registration tolerates (÷ 0.9, rounded up).

| To give the chance of | Calibration (confirmed) | Held-out (confirmed) | Confirmed | Drawn |
| --- | --- | --- | ---: | ---: |
| F only | 30 continuation | 59 continuation + `B` for 5 F firings (≥ 12 at r = 0.5) | 101 | 114 |
| H only | 30 `B` | 59 `B` + continuations for 5 hyphens (≥ 33 at r = 0.2) | 122 | 137 |
| I only | 30 `W-item`, 10 `O` | 20 `O`, 39 `B` (O + B ≥ 59), `W-item` for 10 firings (≥ 14 at r = 0.8) | 113 | 129 |
| **All three** | 30 `W-item`, 10 `O`, 30 `B` (70) | 59 `B`, 20 `O`, 39 `W-item` (118) | **188** | **213** |

The minimum per issue is this minimum times the issue's strata in scope. An issue whose Mt.
payloads sit in one stratum needs 213 drawn items for a chance at all three signals.

**Proposed caps per (issue, stratum)** (`CAPS` in the tool; they replace the registered per-issue
caps):

| Split | W-item | W-para | O | B | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calibration | 40 | 10 | 15 | 40 | 105 |
| Held-out | 50 | 15 | 25 | 70 | 160 |
| **Per stratum** | | | | | **265** |

After a 10% loss these caps still meet every count minimum: 63 held-out `B`, 81 held-out
continuations, 22 held-out `O`, 36 calibration `W-item` and `B`. They are 52 items above the
213-item floor, as margin for firing rates and the per-quotation cap.

**Budget options for the lead.** The registered design was about 3,400 items × 2 readers.

| Option | Scope | Upper bound | Readings |
| --- | --- | --- | --- |
| **A (proposed)** | target strata only: the strata of each issue's Mt. payloads, which are the only strata a verdict could serve | 265 × (target strata); 2,385 if each of the 9 issues has one target stratum that fills every cap | ≤ 4,770, plus reader 3 on disagreements |
| B | every stratum that passes the size gate | 265 × (all sized strata); unknown before `plan` | ≤ 2 × bound, plus reader 3 |

Small issues will not fill their caps, and the size gate drops strata unread, so the realised
counts will be lower than these bounds.

**Proposed procedure.**
1. The coordinator runs `tools/mt_p23_cal_sample.py plan --data … --out …/cal/plan`. It uses no
   seed, samples nothing, opens no packet and computes no signal. It writes per issue the strata,
   their page counts, the target strata and the frame size per stratum and class, and the exact
   seedless upper bound of the sample under `CAPS` for both scopes.
2. The lead chooses the scope and a `max_items` at least the plan's bound for that scope, or
   lowers the caps.
3. The choice is registered by a signed amendment that sets `BUDGET` in the tool. Until then
   `draw` refuses. With a budget, `draw` also refuses if the seedless bound exceeds `max_items`,
   and it checks this **before** reading the seed.

Caps are never changed after the draw.

**Open for the lead:** the scope (A or B), `max_items`, and whether to keep the proposed caps.

## A9. Seed

**The seed commitment stays valid; no new seed.** Reasons:
- the seed file (mode 0400) has not been read by anyone, including for this amendment;
- no draw, split, sample or packet exists;
- the amendment was fixed without any value derived from the seed, so it cannot have been tuned
  to it;
- the split function is unchanged (SHA-256 of `seed|issue|page|y`, by quotation);
- the sampler's streams now include the stratum, which is fixed before the seed is read.

The tool still refuses any seed whose digest differs from
`e3f74cf182d5155f7143d60108cb6d6c4ec06a83270e74a4fd217f961a849a56`.

## A10. Changes to registration §§ 9, 10 and 12

**§ 9, what may not change after the draw**, now also covers:
- the strata definition and target strata;
- E6 and its digest;
- `resolve` and its corroboration kinds;
- the comparison;
- the budget.

**§ 10, commands.** `plan` is added (above), and `draw` needs a registered `BUDGET`. The manifest
gains these fields:
- per issue: `strata_pages`, `target_strata`, `target_carriers_not_located`, `frame_by_stratum`,
  `excluded_mt_pages`, `excluded_a2c6_pages`, `excluded_a2c6_only` and `strata_refused`;
- per stratum and split: `frame` and `sample`;
- `bound`, and `BUDGET` in `params`.

`verdicts.json` is per (issue, stratum), each with `comparison`. The receipt reports per (issue,
stratum) everything that registration § 10 lists per issue, and adds:
- the strata and target strata;
- E6's effect;
- the three comparison columns;
- the refused strata with their reasons.

**§ 12, validation, re-run on the amended tool:**
- `tools/mt_p23_cal_sample.py --self-test` (in `make check`) covers everything listed in
  registration § 12. It also covers:
  - heading recognition, including refusing body lines that cite an Act, and that a heading
    inside a quotation changes nothing;
  - column count, page geometry class, annex, stratum labels on frame items, and target strata
    with an unlocated carrier;
  - per-stratum caps and streams, scope filtering, the size gate and the seedless bound;
  - E6 on a synthetic packet tree, including matching packets, the refusal of an orphan
    third-reader packet and the refusal of an unregistered page set;
  - per-stratum scoring and refused strata carried into the score;
  - every branch of `resolve`, and the comparison's signal set;
  - the budget refusal.
- **Planted mutants: 34 of 34 rejected** by the self-test (a scratch run, not in the repository):
  - the registration's 16, re-applied to the amended code: a conflict decides; no page
    exclusion; no per-quotation cap; F wrong on `O` ignored; I wrong on `O` ignored; closing
    words taken as `W`; the seed unchecked; no frame-defect refusal; the indent share ignored; a
    quote-led reference kept; the Phase 2.2 count check off; the carrier check off; the split
    degenerate; the sealed-path guard off; the Mt. text check off; the held-out minimum ignored;
  - 18 new: strata pooled in the sampler; strata pooled in the score; the size gate off; the size
    gate's held-out minimum ignored; column count ignored; annex ignored; headings read inside
    quotations; target scope ignored; E6 off; E6 digest unchecked; E6 matching and third-reader
    packets ignored; typography decides without corroboration; a layout-structure conflict
    decides; a structure conflict decides; a layout-view conflict ignored; a non-structural
    corroboration accepted; the comparison keeps F; the budget gate off.
  - The budget-gate mutant is caught because the self-test's draw call then fails on a
    nonexistent path instead of refusing. That is a weaker catch than an assertion.
- A smoke run of the seedless preparation on issue 2009-179, outside the population, exercised
  the real code path end to end: the bbox, the Phase 2.2 line parity, E6, headings, strata and
  the bound. Two stand-ins were needed. The Mt. detector was stubbed, because that issue has no
  Mt. section and the tool correctly refuses it. The `p23/s99` log was skipped (open item 1). The
  run printed only counts and stratum labels: 21,177 lines, all one Act, with an annex in
  portrait and landscape.
- `make check` and `make lint` on this branch, and CI, are in the commit report.

**Held-out disjointness, re-checked by construction.** It still holds at all three exposure
levels, for the reason in registration § 4:
- the frame contains no Mt. line (E1) and no page with any line of an Mt.-directed or
  logged-carrier section (E3, E4);
- this amendment only adds exclusions (E6) and divides the frame into strata. No inclusion rule
  changed;
- the new reads are of two kinds. The A2c.6 packets' page fields are not held-out material. The
  stratum labels of carrier segments are computed inside the tool from pages E3 already reads
  for the detector, and only labels and counts are written. No Mt. text goes into the plan,
  manifest or packets;
- the reader packets are unchanged in content: text and page only, from the item's own page.

Nothing under `heldout/` was listed, walked or opened. The tool's guard still refuses that path.
`exclusion_sources` lists the entries of `eval/a3/p23` one level deep, skips the `heldout` name
without opening it, and reads `<dir>/inspected.jsonl` for the other entries. That listing ran
once here, in the smoke run.

## A11. Disclosures

- Read for this amendment:
  - W5's `graph.json`, `work/graph.json`, `stage-A.json` and `stage-C.json`, `summary.md`
    (searched) and `tools/mt_p23_dep.py` (the verdict code);
  - the key schemas of the p23 inspection logs, read by name;
  - the A2c.6 packet fields named in § A4;
  - the A2c.6 audit registration and execution log (packet formats).
- No population PDF, bbox, view or frame was opened or computed. `plan` was not run.
- The seed was not read. The draw was not run.

## A12. Still open

1. **`eval/a3/p23/s99/inspected.jsonl`.** This log appeared after the registration. Its 5 lines
   have the keys `date`, `what`, and `finding` or `fields`, but no `unit` or `section`. Registration
   § 3 says such a line refuses the draw, and `plan` refuses too. Its owner must bring it to the
   registered schema (`instrument`, `carrier`, `section`, `unit`, `why`), or a further amendment
   must say how it is handled. This amendment does not relax the rule.
2. **The reading budget** (§ A8): the scope, `max_items` and the caps. The lead decides; `draw`
   refuses until then.
3. **Re-adjudication pages.** The A2c.6 re-adjudication packets name no page (§ A4). Should the
   lead want them excluded, a span-to-page mapping must be registered first.
4. **Applying the verdicts** stays out of scope (registration § 11). It must use `resolve`
   (§ A6) and is followed by the qualification receipt (§ A7).
