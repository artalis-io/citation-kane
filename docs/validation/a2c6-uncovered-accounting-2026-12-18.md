# A2c.6 uncovered-formula accounting, 2026-12-18

The development-qualification run (`eval/a2c6/devq/run3`,
[receipt § 5](a2c6-development-qualification-2026-12-18.md)) counted 33,766 amendment formulas
outside quotations that no parser record covers, in 6,212 instruments. That receipt counted
them but did not say what they are. This receipt classifies every one of them mechanically and
measures the classification on an adjudicated sample. It also writes the artefact that keeps
the unresolved ones visible to reconstruction.

Two questions stay separate throughout:
- **Record qualification:** whether a record the parser produced is right. Not changed here.
- **Reconstruction completeness:** whether every instruction that may change a target was
  recorded. This receipt is about this one only. An uncovered instruction never changes a
  record's qualification. It restricts what may be claimed about the targets it may affect.

**Not done:** no change to the parser, the kernel, qualification or any record; no Lean, CBMC
or formal job; no push or merge.

## 1. What was built

| Item | Change |
| --- | --- |
| Every uncovered position | `cik_inv_own` (`src/integrity/inventory.c`) exposes the account's own-lifecycle test unchanged. `amend-dump --policy 3` adds one `{"uncovered_formula": {"pos", "issue_pos"}}` line per uncovered formula after `instrument_account`. Library behaviour and every other dump line are unchanged |
| Classifier | `tools/uncovered_accounting.py` (standard library): `classify`, `sample`, `score`. Its docstring holds the class definitions, the target rules and the downstream contract |
| Artefact | `eval/a2c6/uncovered/reconstruction-dependencies.jsonl`, `targets.json`, `summary.json` |

**The positions reproduce the run exactly.** The extended dump ran over the 6,212 instruments
with an uncovered formula, with run3's arguments (`--region R --policy 3 --lexicon
devq/lexicon.txt --source N`; `positions.rerun.py`). For all 6,212:
- the `instrument_account` line equals run3's, field for field;
- the number of positions equals `uncovered`;
- the first position equals `first_uncovered`.

The run had 0 mismatches. At every one of the 33,766 positions the view file has a formula
word (`position_mismatch`: 0).

Run3's binary was bbfd1ea plus an uncommitted diff, and that diff equals 8b7f01e for
`src/`. This dump is 8202198 plus the change above (`positions.dump.diff`, binary digest in
`positions.dump.sha256`).

## 2. The classes and how they are decided

The classes are those of the brief. Class 2 is counted from the run's accounts and is not
re-adjudicated.

| Class | Meaning | Decided by (in this order) |
| --- | --- | --- |
| 1 confirmed non-amendment | No restriction | Positive rules only (below) |
| 2 supported, extracted | A record's carrier or opening words hold it | The run's account |
| 3 supported, missed | A construction the kernel records, with a designated target, and no record: a completeness defect | Text replacement, re-enactment, insertion or repeal of a section unit, a whole annex, an annex's numbered point or its lettered sub-point, a title, or a whole instrument |
| 4 genuine unsupported | A construction the kernel cannot record: an explicit reconstruction gap | Table rows, cells, columns and fields; renumbering; the budget act's appropriation structure; annex divisions the kernel cannot address (decimal, lettered or roman points, parts, chapters, titles, appendices); points of OGY resolutions; annexed non-law documents. Also amendments of Government, President, PM and ministerial resolutions (next paragraph) |
| 5 ambiguous | Not placed | Everything else |
| 6 target unknown | A supported construction whose target the text and the instrument's own definitions do not establish | — |

**Why resolutions are class 4.** In run3, Government, President, PM and ministerial
resolutions (`H/…/KORM`, `KE`, `ME`, …) produced no record at all. Records target such a
resolution twice: two whole repeals, from an act and a decree. The resolutions'
`N. pont` structure has no address form in the kernel. The pipeline therefore excludes them in
practice, and the brief puts such amendments in class 4. OGY resolutions with sections, and
their whole repeal or whole-annex replacement, are recorded, so those stay in class 3.

**Class 1 positive rules:**
- **Treaty text.** The text of a promulgation, either after its text marker
  ("… szövege a következő:") or in its annexes when the body says that an annex holds the text
  ("… hiteles … szövegét a 2. melléklet tartalmazza").
- **Prose.**
  - Succession or substitution in a rule ("az NMH helyébe az OTH lép"): the clause names no
    unit, quotation or instrument, and no payload follows.
  - Participles ("a pénzbüntetés helyébe lépő szabadságvesztés", "hatályát vesztett").
  - The conditional lapse of a permit or decision.
  - Extension prose without "következő" and without an inserted unit.
- **Decision reasoning.** The reasoning of a Constitutional Court or election-body decision,
  after its "Indokolás" heading.
- **Own provisions.** The instrument's own provisions, when "e határozat", "ez a rendelet" and
  similar are the only subject.

**Fail-closed.** Anything the rules cannot place goes to 5 or 6, never to 1.

**Targets.** The designations in the clause at quotation depth 0 are read, in this order:
1. Acts, decrees and resolutions by number. The instrument's own heading is excluded.
2. "Alaptörvény".
3. Short names, through the instrument's own "(a továbbiakban: X)" definitions (the nearest
   one before the formula).
4. The list lead.
5. The enclosing section.

If none of these gives a designation, the target is "unknown". A repeal that leads its list
("Hatályát veszti a) …, b) …") takes every designation of the list.

## 3. Results (final classification)

| Class | Occurrences | Amending instruments | Targets named | Lines with target "unknown" |
| --- | ---: | ---: | ---: | ---: |
| 1 confirmed non-amendment | 1,421 | 536 | — (does not restrict) | — |
| 2 supported, extracted (covered) | 222,371 | 14,500 | — | — |
| 3 supported, missed | 2,242 | 930 | 578 | 0 |
| 4 genuine unsupported | 29,765 | 5,348 | 3,118 | 1,271 |
| 5 ambiguous | 143 | 87 | 53 | 54 |
| 6 target cannot be established | 195 | 62 | 0 | 195 |
| **Uncovered total (1 + 3–6)** | **33,766** | **6,212** | | |

The total formula count is 258,007 = 222,371 covered + 1,870 own lifecycle (the kernel's own
test) + 33,766 uncovered.

**Restricting lines (classes 3–6):** 32,345.
- They name 3,332 distinct target keys.
- 515 amending instruments have "unknown" lines.
- Together, 4,061 target keys have at least one restricting line, named or through an
  "unknown" line.

**Reasons within the classes:**

| Class | Reason | Occurrences |
| --- | --- | ---: |
| 1 | Treaty text | 584 |
| 1 | Succession prose | 551 |
| 1 | Participle | 110 |
| 1 | Decision reasoning | 107 |
| 1 | Own provision | 41 |
| 1 | Extension prose | 23 |
| 1 | Conditional lapse | 5 |
| 3 | Text replacement or re-enactment | 1,539 |
| 3 | Insertion | 652 |
| 3 | Repeal | 51 |
| 4 | Table | 14,071 |
| 4 | Annex division | 9,842 |
| 4 | Government, President, PM or ministerial resolution | 5,489 |
| 4 | Budget appropriation structure | 304 |
| 4 | OGY resolution point | 42 |
| 4 | Renumbering | 15 |
| 4 | Non-law document | 2 |
| 5 | Replacement not placed | 97 |
| 5 | "számozása" not placed | 36 |
| 5 | Insertion not placed | 8 |
| 5 | Repeal not placed | 2 |

**Where the instructions are carried.** Of the class 3 lines, 2,086 of 2,242 are in the
amending instrument's own annexes: "1. melléklet a … rendelethez: 1. Az R. 2. melléklet 8.
pontja helyébe …". The parser reads carriers in sections only (run3 carriers: `§` units, plus
185 resolution points). Class 4 has 21,757 annex-carried lines.

*Inference.* Most of the missed class is one parser limit, not scattered defects: an
instruction carried in an annex. The field `in_amending_annex` lets the lead re-bucket these
as class 4 if annex carriage is judged unsupported rather than missed.

## 4. Measurement

### 4.1 The adjudicated sample

`sample --n 150 --seed 20261218` drew 145 occurrences:
- 23 from class 1, 25 from class 3, 48 from class 4, 24 from class 5 and 25 from class 6;
- 18 (class, reason) strata, with at least three per stratum.

The sample was drawn from the classification frozen at that moment. I adjudicated each one by
reading its source text in the view: about 700 bytes before the formula and 260 after, and
further back where a list lead was needed. For each I recorded:
- the true class;
- whether the targets are right (`adjudicated.jsonl`, with a note on every disagreement).

**Score of the frozen classification** (`score.frozen.json`; measured before any fix):

| Predicted class | n | Correct | Precision | Targets right / wrong |
| --- | ---: | ---: | ---: | --- |
| 1 | 23 | 22 | 0.957 | — |
| 3 | 25 | 24 | 0.960 | 24 / 1 |
| 4 | 48 | 46 | 0.958 | 45 / 2 |
| 5 | 24 | 0 | 0.000 | (residual class) |
| 6 | 25 | 0 | 0.000 | (residual class) |

**Confusion (predicted → adjudicated).**

| Predicted | Adjudicated | n |
| --- | --- | ---: |
| 1 | 1 | 22 |
| 1 | 4 | 1 |
| 3 | 3 | 24 |
| 3 | 4 | 1 |
| 4 | 4 | 46 |
| 4 | 3 | 2 |
| 5 | 1 | 19 |
| 5 | 4 | 4 |
| 5 | 3 | 1 |
| 6 | 3 | 14 |
| 6 | 4 | 6 |
| 6 | 1 | 5 |

**What the confusion shows:**
- **One hidden instruction** (1 → 4). A whole repeal of a Government resolution
  (`H/2022/KORM/1521`) was read as the resolution's own provision. The instrument's own heading
  ("A Kormány 1521/2022. … Korm. határozata") was taken as a designation of itself. This is the
  fail-closed failure the brief forbids.
- **Classes 5 and 6 are residual.** No sampled occurrence was truly undecidable to a reader:
  - class 5 was mostly prose the rules did not recognise (19 of 24): organ succession in a
    paragraph that starts with "(5)", participles after a section sign, form footnotes;
  - class 6 was mostly real instructions whose target lies in a lead or a short name the
    classifier did not resolve: "Megállapodást kihirdető törvény 1", lower-case "határozat",
    "CLIV törvény" without its period, "Alapkr." not defined in the instrument.
- In both residual classes the error is in the conservative direction: the line restricts
  more than it needs to.
- **Restrictions overstated:** 24 of the 49 class 5 and class 6 lines were class 1 (no
  restriction needed).

### 4.2 Fixes after adjudication (development-biased)

After the score I fixed seven general faults that the adjudication exposed:
1. The instrument's own heading is not a target. This fixes the hidden instruction, and
   12 lines move from class 1 to class 4.
2. A repeal lead that ends on its designation takes the list that follows.
3. Point ranges ("777–781. ponttal") are recognised.
4. "évi CLIV törvény" without its period is read as an act designation.
5. An annex heading of the amending instrument glued to the clause ("7. melléklet a 2013. évi
   CCLII. törvényhez A Batv. 1. melléklet 1. pontja …") is not read as the annex address. This
   was the largest fault: 967 lines move from class 4 to class 3.
6. The clause's own unit label ("10. § (1)") does not count as an address for the prose rules.
7. A sentence boundary is taken only after a lower-case word ("veszti. Az …"), not after a
   short name ("A Stabtv. Mellékletének …").

**Changes from frozen to final.**

| From class | To class | Lines |
| ---: | ---: | ---: |
| 4 | 3 | 967 |
| 4 | 6 | 20 |
| 1 | 4 | 12 |
| 5 | 1 | 8 |
| 6 | 3 | 5 |
| 4 | 5 | 3 |
| 4 | 1 | 3 |
| 1 | 5 | 3 |
| 3 | 4 | 2 |

I spot-checked 12 random lines that moved from class 4 to class 3. All 12 are numbered points
of whole annexes and belong in class 3.

**The final classification on the same sample** (`score.json`) is development-biased: the
fixes were made after reading these cases.

| Predicted class | n | Correct | Precision | Targets right / wrong |
| --- | ---: | ---: | ---: | --- |
| 1 | 22 | 22 | 1.000 | — |
| 3 | 25 | 25 | 1.000 | 23 / 2 |
| 4 | 50 | 48 | 0.960 | 46 / 3 |
| 5 | 24 | 0 | 0.000 | (residual class) |
| 6 | 24 | 0 | 0.000 | (residual class) |

On this sample there are no hidden instructions. Classes 5 and 6 still overstate 24
restrictions.

**A hold-out of 30.** I drew 30 more occurrences, 10 each from classes 1, 3 and 4 of the
final classification, with seed 20261219 and excluding the sample. I adjudicated them the same
way (`holdout-adjudicated.jsonl`). All 30 agree with the classifier. One class 3 target list
also names the act in the decree's title besides the decree; that is a superset, conservative.

*Inference.* Class 1 is precise enough that the fail-closed direction holds. The frozen
version hid at least one real instruction per 23 class 1 lines, and that fault is fixed and
re-measured clean (22 + 10 class 1 lines). Classes 3 and 4 are each about 0.96–1.0 precise.
Their main confusion is with each other, and both restrict reconstruction. These are sample
estimates, not bounds: 145 + 30 lines, one adjudicator, who also wrote the classifier. The
independent audit (proposal § 4) should re-adjudicate a fresh sample.

## 5. The Munka Törvénykönyve (Mt., TV/2012/1)

Final classification:
- **No uncovered instruction names TV/2012/1** (classes 3–6: 0).
- **No "unknown" line comes from an instrument whose records touch it** (0).

Under the contract in § 7, no uncovered instruction in the corpus restricts the Mt.'s
reconstruction. For context, 341 records from 44 amending instruments target TV/2012/1.

The frozen classification had two Mt. dependencies, both of which adjudicate as not affecting
it:
- **One class 5 line naming TV/2012/1** (`TV/2022/57`). It is organ succession in a
  transitional provision: "… a korábbi vagyonkezelő … helyébe … az NSÜ Zrt. lép". The Mt.
  designation came from the list lead. This is now class 1.
- **One class 6 "unknown" line** (`TV/2013/252`, whose other records touch the Mt.). It reads
  "A Stabtv. Mellékletének 4. pontja helyébe …", and the clause cut after "Stabtv." hid the
  designation. It is now class 3, targeting `TV/2008/104` through the instrument's definition
  of "Stabtv.".

*Inference.* The Mt. figure depends on target extraction. An Mt. instruction whose
designation the classifier missed would be an "unknown" line of an instrument touching the Mt.
The contract counts such a line for the Mt., and there are none.

## 6. The 20 most affected targets

The count is restricting lines that name the target, plus "unknown" lines of amending
instruments whose other records touch it.

| Target | Total | Named | Named by class | Amending instruments (named) | Unknown lines (instruments) |
| --- | ---: | ---: | --- | ---: | --- |
| R/1993/NM/9 | 1,067 | 1,058 | 3: 52, 4: 1,006 | 59 | 9 (4) |
| R/2011/KORM/118 | 795 | 704 | 3: 57, 4: 647 | 9 | 91 (4) |
| R/2015/NMHH/7 | 699 | 699 | 3: 9, 4: 690 | 15 | 0 |
| H/2016/KORM/1084 | 568 | 568 | 4: 568 | 157 | 0 |
| R/1990/KOHEM/5 | 461 | 393 | 3: 13, 4: 380 | 26 | 68 (4) |
| R/2004/ESZCSM/32 | 460 | 452 | 3: 17, 4: 435 | 30 | 8 (3) |
| R/2012/NEFMI/9 | 445 | 443 | 3: 1, 4: 442 | 24 | 2 (2) |
| R/2012/NEFMI/10 | 371 | 368 | 3: 8, 4: 360 | 20 | 3 (3) |
| R/2014/KORM/272 | 342 | 332 | 3: 11, 4: 320, 5: 1 | 45 | 10 (2) |
| TV/1995/117 | 330 | 227 | 3: 13, 4: 214 | 53 | 103 (12) |
| R/2001/FVM/7 | 311 | 309 | 3: 2, 4: 307 | 11 | 2 (2) |
| R/2009/IRM-OM-PTNM/57 | 307 | 305 | 3: 1, 4: 304 | 20 | 2 (1) |
| H/2016/KORM/1037 | 292 | 292 | 4: 292 | 81 | 0 |
| R/2013/KORM/4 | 289 | 272 | 3: 47, 4: 225 | 18 | 17 (3) |
| H/2016/KORM/1247 | 288 | 288 | 4: 288 | 74 | 0 |
| H/2016/KORM/1006 | 276 | 276 | 4: 276 | 58 | 0 |
| H/2016/KORM/1004 | 222 | 222 | 4: 222 | 27 | 0 |
| R/2007/EUM/14 | 221 | 217 | 3: 7, 4: 210 | 18 | 4 (2) |
| R/2005/GKM/24 | 216 | 216 | 3: 18, 4: 198 | 13 | 0 |
| R/2013/NGM/38 | 209 | 204 | 3: 1, 4: 203 | 9 | 5 (2) |

*Inference.* The most affected targets are decrees with large tabular or decimally numbered
annexes, plus Government resolutions:
- R/1993/NM/9: health-service codes;
- R/2011/KORM/118: nuclear safety code;
- R/2015/NMHH/7: frequency plan;
- R/2004/ESZCSM/32: EÜ points;
- TV/1995/117: personal income tax act annexes;
- 2016 operative-programme resolutions.

Their reconstruction is incomplete mainly through class 4 gaps (tables and annex divisions),
not parser misses.

## 7. The artefact and its contract

`eval/a2c6/uncovered/reconstruction-dependencies.jsonl` has one line per (amending
instrument, uncovered instruction), 33,766 in all. Each line has:
- `class` and `class_name`, `reason`;
- `formula`;
- `pos` (view byte) and `issue_pos` (issue byte);
- `targets` (keys, or `["unknown"]`) and `target_basis`;
- `restricts` (classes 3–6);
- `in_amending_annex`;
- the `clause`.

`targets.json` gives, per target:
- the restricting lines naming it, by class, and their amending instruments;
- the "unknown" lines of amending instruments whose records touch it.

`unknown_by_instrument` lists each instrument with "unknown" lines and every target its other
records touch.

**Contract** (in the tool's docstring): no claim of complete reconstruction of a target T may
ignore either of these:
- a restricting line that names T;
- a restricting "unknown" line of an amending instrument whose other records touch T.

Class 1 lines do not restrict.

*Inference.* "Unknown" lines are bound only to the targets their instrument's records touch.
An instrument whose only instructions are unknown touches nothing, so its unknown lines bind
no target. That case is listed in `unknown_by_instrument` with an empty `touches`, so a
consumer can treat it as affecting any target.

## 8. Limits

- **One adjudicator.** The adjudicator also wrote the classifier. The frozen score is the
  unbiased one for that version. The final score on the same sample is development-biased. The
  30-line hold-out is small and covers only classes 1, 3 and 4.
- **Supported versus unsupported follows run3's address forms.** It is not a reading of the
  kernel's grammar. For example, two-level annex points (`melleklet:N N. N.`) exist in 69
  refused records, and I counted them as unsupported. Annex carriage is counted as supported
  (class 3).
- **The brief puts own provisions in class 1.** That includes a self-amendment with a later
  commencement, such as "15. § (2) A 2. melléklet helyébe a 11. melléklet lép" in
  `R/2017/MEKH/13`. Such a line does change the instrument's own text later. The classifier
  puts such lines (when it sees no subject) in class 6, which is conservative.
- **Gazette corrections are counted as class 4.** Two sampled corrections ("Helyreigazítás",
  "számozása helyesen …") were adjudicated class 4 and classified 5.
- **Target keys are built from designations.** Joint ministerial decrees
  (`R/2009/IRM-OM-PTNM/57`) and accent-stripped issuers (`KöM` → `KOM`) may not match the
  index's key form. Keys are not checked against the index.
- **Short names come only from the instrument's own definitions.** The abbreviation table is
  not used (brief).

## 9. Reproduction and checks

```sh
make build/amend-dump                       # this branch: adds the uncovered_formula lines
U=$CIK_DATA/eval/a2c6/uncovered
DUMP=$PWD/build/amend-dump; (cd $U && python3 positions.rerun.py $DUMP)   # 6,212 instruments, ~1 min, 8 jobs
python3 -I tools/uncovered_accounting.py classify --positions $U/positions.jsonl \
    --records $CIK_DATA/eval/a2c6/devq/run3/records.jsonl --views $CIK_DATA/eval/a2c6/devq/views --out $U
python3 -I tools/uncovered_accounting.py sample --out $U --n 150 --seed 20261218
python3 -I tools/uncovered_accounting.py score --out $U --adjudicated $U/adjudicated.jsonl
```

`classify` refuses to run if the positions disagree with the run's accounts. To rerun over a
new run, the lead regenerates the positions with this branch's `amend-dump`. The sample ids
are line numbers of the positions file; `score` checks that each id still names the same
occurrence.

**Checks** (macOS, Apple clang; gcc-14 from Homebrew):

| Check | Result |
| --- | --- |
| `make -j8 check` | Passed (exit 0) |
| `make CC=gcc-14 BUILD=build/gcc14 -j8 check` | Passed (exit 0; the only warnings are 46 of the linker's "overriding deployment version") |
| `make lint` | Passed (exit 0): boundaries and clang-format |

No formal, Lean or CBMC job was run. `src/integrity/inventory.c` gained a three-line wrapper
around an existing static function. Neither it nor `test/amend_dump.c` is in any
`formal/*/source-map.json` (checked with grep), so no formal review is triggered.

**Data** (outside Git, `eval/a2c6/uncovered/`):
- `positions.jsonl`, `positions.dump.sha256`, `positions.dump.diff`, `positions.rerun.py`;
- `reconstruction-dependencies.jsonl`, `targets.json`, `summary.json`, `classify.log`;
- the frozen classification: `reconstruction-dependencies.frozen.jsonl`,
  `summary.frozen.json`, `score.frozen.json`;
- `sample.jsonl`, `adjudicated.jsonl`, `score.json`, `holdout-adjudicated.jsonl`.
