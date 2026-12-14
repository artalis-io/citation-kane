# A2 qualification for the reserve freeze, 2026-12-15

This answers the review of 2026-12-14 ("repair the quotation handling
before freezing A2"). The A2 implementation at `8e2fce6` stays the
development baseline, with its measurements preserved in
`a2-development-2026-12-14.md`. Both reserve sets remain untouched.

Everything below is at `75b0fc9` (code) and `9936c89` (gate inventory),
on `feat/v2-design`. Addresses, offsets and counts only; no gazette text
is in Git.

## 1. Shared quotation analysis (items 2 and 3)

`src/quote/quote.{h,c}` is now the one implementation of quotation
boundaries. The segmenter and the parser call it directly; the finder
calls it through `build/quote-dump`. Design § 9c gives the evidence order:

1. explicit syntax;
2. the instrument's own structure: its tabbed section headings, its own
   annex headings (a decree's or an act's, by its own number or the
   gazette's placeholder), the next label of its own numbering;
3. amendment formula grammar: a strict frame and an act named before it;
4. PDF layout: not available in the text representation;
5. otherwise unresolved.

**Recorded per quotation:** the reason it closes where it does
(`explicit`, `alt_closer`, `frame`, `table_mark`, `own_heading`,
`own_annex`, `own_section`, `structural`, `unresolved`). Every reason but
`explicit` is a recovered boundary, with that reason as its provenance.

**Gaps.** A quotation holding a line that may open an instruction is
reported as a gap. Such a line opens with an own label, or with an article
followed by any word, a stray mark ignored. A strict instruction test
decides it: a frame, with an act named before it in the line's own clause.
An explicit closing bounds that clause; a recovered or unresolved one does
not.

The parser reports every gap (`am_edits.g`, with the unit holding it).
**An instrument with a gap is not complete**, and its reconstruction must
not be qualified unconditionally over the gap's scope. The finder reports
a citation inside a gap as a gap sentence, never silently skipping it.
Edits whose texts come from a recovered boundary carry
`AM_INC_QUOTE_RECOVERED`, as provenance only.

**Measurement:**

| Measure | Result |
|---|---|
| C port against the prototype | equal on 17,687 texts |
| 3,000 sampled instruments | 34,113 explicit closings; 107 own-annex, 79 table-mark, 18 structural, 17 frame, 17 unresolved, 4 own-heading, 3 alt-closer |
| Structural recoveries | all sampled ones read: real instructions |
| Gaps in the sample | 1 instrument |
| Development set | 4 instruments with a gap: 2 real hidden annex instructions (R/2012/NFM/78, R/2017/KORM/457), 2 conservative (substantive law using 'hatályát veszti' in its ordinary sense) |
| test_quote | every rule pinned; 17 mutants rejected (each rule reverted fails a test); allocation failures |

**Segmentation gold:** two versioned corrections, logged in
`test/gold/corrections.jsonl` with record hashes, reason and evidence.
Each is an own provision that a quotation had swallowed:
TV/2011/179 § 190 (2), and R/2012/VM/151 § 3 b), already recorded as a
known incomplete region. `seg-gold-check`: 14,694 units exact.

## 2. Exact inventory of the corpus losses (items 1 and 4)

`make finder-gate` compares the current finder with the frozen one over
the whole archive. Each loss now carries a release class, and the gate
fails on any genuine silent loss or unclassified loss, whatever its
explanation:

| Release class | Treatment | Losses at `75b0fc9` | Decided by |
|---|---|---|---|
| Confirmed correct removal | accept | 185 | 120 wording, 22 context, 16 title: decisive rules, every one also read; 27 read individually |
| Equivalent instruction relocated | accept | 48 | the gate (the pair's next accepted sentence follows with no amendment formula outside quotations) |
| Known unsupported extraction (gap) | accept, limitation stated | 40 | the gate (a gap reported there) |
| Genuine silent loss | fail | **0** | |

That is 262 lost sentences and 11 lost pairs in all, every one
classified; the inventory is `test/finder/explained-2026-12-15.jsonl`.
**`make finder-gate`: failing 0.** All 11 lost pairs were read: 6 cite the
act only in bracketed opening words, 2 only mention it in new wording,
and 3 only in quoted wording.

The 40 known gaps lie in 27 (instrument, act) pairs, all decrees with
annexes or tables, and every one of those pairs is still found at other
sentences.

**How the inventory was reached.** Reading the 224 losses left
unclassified by run 7 found **33 genuine instructions silently lost**.
They came from these causes:

- unlabelled annex instructions inside quotations;
- an act's own annex headings, which the analysis did not yet know;
- a period after an abbreviation at a line end;
- a section line's paragraph missing from the own numbering;
- wrapped references ending a clause;
- the finder's sentence end inside quoted text;
- annex headings not ending a sentence;
- the formula 'kiegészül'.

All were fixed with tests that fail when the rule is reverted. Of the 33,
22 are now accepted and 11 reported as gaps.

Differential progression, against the frozen finder:

| Run | Commit | Lost sentences | Lost pairs | New sentences | New pairs |
|---|---|---|---|---|---|
| 5 | `ea4a3dc` | 518 | 11 | 56,735 | 8,469 |
| 7 | `117b162` | 336 | 12 | 54,854 | 8,864 |
| 8 | `75b0fc9` | 262 | 11 | 59,458 | 9,034 |

Run 8 also counts 2,312 baseline pairs refused by the hierarchy of norms
(an EU act or the Fundamental Law as target).

## 3. Precision of the new finds (item 5)

A stratified sample of the 59,458 new sentences: 130 sentences, drawn
from a random pool of 600. Each was attributed to the finder version that
first accepts it, i.e. the rule that introduced it, and every one was
read against its text.

| | Result |
|---|---|
| Genuine amending sentences | **124/130 = 0.954** (95% CI 0.902–0.983) |
| Correct (instrument, act) pair | **130/130** (95% CI 0.972–1.000) |
| The other 6 | subtitle headings ('157. A társasházakról szóló … törvény módosítása') directly before the instruction; the pair is right, the sentence is the heading |

By period: 2012–14 23/24, 2015–17 23/24, 2018–20 25/26, 2021–23
24/26, 2024–26 29/30. By type: resolutions 27/27, decrees 52/53, acts
45/50.

By rule:

| Rule | Introduced by | Genuine |
|---|---|---|
| Quoted subjects, established-by | `8903f19` | 40/40 |
| Construction faults | `0cda7d6` | 22/22 |
| Regression fixes | `74864c4` | 8/8 |
| Subject within the sentence | `a042ede` | 27/33 |
| Unclosed quotations, clause ends | `1210e4c` | 8/8 |
| Label periods, amended instructions | `ea4a3dc` | 11/11 |
| Shared analysis, scanner forms | current | 8/8 |

All 6 headings come from `a042ede`. A subtitle with no closing period
joins the next section's formula. The fix is to treat a subtitle line as
a sentence boundary; it is a follow-up, not done here.

## 4. Scanner: the three parser workarounds moved (item 6)

Three forms the parser had worked around are now read by the scanner
(`117b162`), and the parser's own citation fallbacks are gone:

- joint decrees: 'PM–SZMM együttes rendelet' → `R/2008/PM-SZMM/9`;
- the older annex style, 'N. számú melléklet';
- the bracketed short-title definition of the 2025–26 gazette.

The older annex style and the bracket are read additively. Where their
units cannot be addressed, the citation stays the named instrument, as
before. An old-style annex never extends a list of units.

The citation output, old against new scanner, over all 42,238
instruments:

**Gains and supersessions:**

| Change | Citations |
|---|---|
| Superseded by a deeper citation | 24,181 |
| New old-style annex citations | 18,946 |
| New citations after a bracket definition | 1,668 |
| New joint decrees | 1,435 |
| Partial → resolved | 1,102 |
| Superseded and now resolved | 734 |

Among the supersessions are corrections. The old scanner read
'…rendelethez\n7. melléklet' as annex 7 of the preceding decree; it was
the amending decree's own next annex heading. 'Ptk.' had been bound to
the 1959 Civil Code.

**Losses and changes:**

| Change | Citations | Reading |
|---|---|---|
| Bracket contents no longer a separate citation | 2,951 | the policy for the parenthesised form; they repeat the instrument just cited |
| Status changed by the existing context rule near a newly recognised joint decree | 45 | about 30 wrong-confident self-resolutions removed; about 15 correct ones become partial, exactly as for an ordinary decree |
| Resolved → unresolved, resolved → partial, or less specific | **0** | |

Scores unchanged: synthetic 2,000/2,000, edge cases 34/34, Magyar
Közlöny sample 113/113, resolution 0.991, wrong-confident 0. Fuzz smoke
clean.

## 5. NJT metrics (item 7)

Labour Code, same inventory and pre-resplit index as the receipt of
2026-12-13. The original metric is preserved; the taxonomy is added:

| | NJT inventory coverage | Direct textual amendments | Court events |
|---|---|---|---|
| Development | 28/28 | 27/27 | 1/1 |
| Held out | 16/17 = 0.941 | **14/14** | 2/3 |

The held-out set holds three Constitutional Court decisions, not one.
Two annul text through their operative part, and the finder discovers
them. The miss, `H/2023/AB/8`, changes no text (decision 17, the
court-events set). No instrument is found only through a gap.

## 6. Reruns (item 8)

**Development qualification, A2 contract (`75b0fc9`):**

| | Labour Code | General |
|---|---|---|
| Supported complete-record exact | 334/338 = 0.988 | 227/234 = 0.970 |
| Supported target resolution | 0.997 | 0.991 |
| Unconditional complete-record exact | 337/341 = 0.988 | 232/256 = 0.906 |
| Edit recall / precision | 0.994 / 1.000 | 0.988 / 1.000 |

The general slice gained 1 supported edit through the scanner forms.
No development-set error was optimised; the review asked not to.

**Checks:**

| Check | Result |
|---|---|
| `make check` | all suites; finder self-test 24/24; scorer self-test 12/12 mutants rejected |
| Segmentation gold | 14,694 units exact (2 logged corrections) |
| `make sanitize` (Homebrew LLVM: ASan, UBSan) | pass |
| `make fuzz-smoke` | 3 × 200,000 iterations, no invariant failures |
| Full corpus differential | §§ 2 and 3 |

**Critical acts against the independent regex:**

| Act | Agree with regex | Finder only (genuine) | Regex only |
|---|---|---|---|
| Jat. | 17/17 | 2: 2011. évi CLXXXIX. and CCI. törvény, before the regex's 2012 window | 0 |
| Jszr. | 6/6 | 1: 43/2011. KIM rendelet | 0 |
| Abtv. | 24/25 | 1: 2024. évi LXVII. törvény, a repeal the regex misses | 1: 2026. évi XXXV. törvény, an amendment of a pending Módtv. instruction, by design |

The false positive of 2026-12-14 (38/2024. NGM rendelet, whose archive
record runs into a Kúria decision) is gone.

## Limits

- Text representation only: there is no PDF layout evidence (evidence
  step 4).
- Gaps are conservative: a gap may be a false alarm (2 of the 4
  development gaps are), and only withholds unconditional qualification.
- Precision is measured on a sample of 130, with the confidence
  intervals above.
- The subtitle-heading sentence imprecision (§ 3) is open.
