# A2b development results, 2026-12-15 (for review)

Review of 2026-12-15: A2 is unqualified for production. A2b covers failure
semantics and generalisation. The primary objective is that no incorrect
amendment is accepted, above all no wrong target or temporal expression.

- **Branch:** `feat/a2b`, from `feat/v2-design` at `82aec89`.
- **The A2 freeze** (`a2-frozen-2026-12-15`) and every A2 receipt are
  unchanged.
- **The fresh reserve is drawn, sealed and unread** (`docs/design/a2b-reserve.md`).

**Every figure below is a development figure.** The A2 reserve became the
regression suite (item 7), and A2b's rules were written from its failures.
No held-out claim is made.

## 1. Schema 2 (item 1)

`docs/gold-amendments.md`, "Schema versions": `old_text` is required for a
word-level `PRE_COMMENCEMENT_CHANGE` whenever the instruction states the
replaced words.
- The development gold has no such record, so it reads the same under both
  schemas.
- The A2 reserve's two frozen label files are its schema-1 and schema-2
  labels.
- Both A2 measurements stand as made.
- The validator enforces the rule (`AC_NO_OLD_TEXT`, with the `helyett`
  evidence).

## 2. Recognition, evidence, acceptance (items 2, 3, 8)

`docs/design/a2b-acceptance.md` is the design. The three stages are separate
code:
- **Recognition** (`src/amend`) proposes edits.
- **Evidence** is recorded at recognition:
  - for every target, the kind and byte span of what names it (`CITED`,
    `CONTEXT`, `PARENT`, `LABEL`, `INSTRUMENT`);
  - for every edit, the carrier's span, the list parent's opening words,
    and whether it is a `helyett` instruction.
- **Acceptance** (`src/accept`, new) decides from the edit and its evidence
  alone:
  - pure, total, deterministic;
  - no allocation, no library call;
  - 19 operation-specific invariants and 3 recognition markers, each a
    refusal bit with a name.

Acceptance replaces A2's `support_of`, so nothing reaches `supported`
except through it. A new support class, `refused`, holds edits refused for
their targets or texts.

| Check | Result |
| --- | --- |
| `test/test_accept.c` | every invariant broken alone sets its own bit and class; a valid edit of every operation is accepted; refusal is monotone; the verdict is the union of the groups |
| `tools/accept_mutants.py` | **39/39** one-line mutants of the validator rejected |
| `formal/accept`, Lean | the C equals the model on 8,782 table rows (8 tables, `decide`, no axioms); general theorems as listed in the design note; 3/3 C mutants fail their named table |
| `formal/accept`, CBMC | `check_accept_total` and `check_accept_sound` (every input, every byte free): 0 of 840 failed each |

Failure semantics (item 3):
- **Targetless acceptance:** `AC_NO_TARGET` (A2 accepted 5 such edits on
  the reserve).
- **Inheritance:** a target's evidence must lie in its own carrier, the
  parent's opening words, or the new text (`AC_TARGET_OUTSIDE`;
  `no_inheritance` is proved). In recognition, a word pair with no unit
  cited before it takes the previous pair's units, never every unit of the
  carrier, and a unit cited but not read gives none.
- **Own-instrument sunset clauses** are not amendments. "Ez a rendelet …
  hatályát veszti" is skipped. Any edit whose target is the amending
  instrument is refused (`AC_TARGET_SELF`).
- **Whole-instrument targets** are explicit: the instrument key alone,
  evidenced by its citation as the last instrument cited.

## 3. Grammar gaps, by general rules (item 4)

Each rule has a fixture that must fire and one that must not
(`test/test_amend.c`, `test_a2b_*`). `tools/amend_mutants.py` disables
each rule in turn: **29/29 mutants rejected**. No rule names an instrument.

| Gap | Rule |
| --- | --- |
| whole instrument repealed (235, 175) | the act cited alone as the object, followed only by the sentence's end or the formula; the last instrument cited (an earlier one may be part of its title) |
| own sunset clause (236) | "Ez a/E rendelet/törvény" as the subject; not "E törvény hatálybalépésével …", which is a time |
| unit named by its title (213-d, 213-e; "„…” alcíme helyébe") | for any operation but an insertion: the act as the target, the title in `within`, unsupported; a title naming a place ("„…” alcímet követő 8/A. §-a") is not the object |
| title naming the place of an insertion (232) | never the new text; a new point placed in a title-named division is unsupported (its address depends on the division) |
| quotation inside bracketed opening words (234) | part of the opening words; never the new text |
| 'címének helyébe a következő rendelkezés lép' (183-a) | `REPLACE_TITLE` (" címe/címének helyébe", never the end of "alcíme") |
| commencement at an hour (240) | "18.00 órakor", on an absolute or relative day: the hour recorded; "…-kor" without an hour stays an event |
| a clause dating part of the carrier (199) | "A 19. §-nak … megállapító rendelkezése …": the carrier has no single time, unresolved |
| a new chapter (199-a, 157) | the chapter target first, then its sections |
| a table or title word among listed units (201-j/k/m, 053-g) | it belongs to the unit it follows only; 'oszlop' and 'címsor' mark a table |
| a renumbering ('8/A. §-a helyébe … 8/B. § lép') | one replacement (refused by its label), never an insertion without the removal |
| a section label printed without '§' | a point directly in an instrument is no address (refused) |
| a point re-enacted with its sub-points ('a) pontja helyébe … „aa) … ab) …”') | split only at a sibling of the cited unit; a sub-point opening the new wording is its content |
| a title replacement holding a section ('27/B. § és az azt megelőző alcím címe helyébe') | a re-enactment |
| a new chapter in place of a title ('VIII. Fejezet 7. címe helyébe a következő VIII/A. Fejezet lép') | refused: a new title opening with a label carries the unit's own label (validator) |

Not addressed:
- 199-b's later-commencing paragraph is refused with its carrier, not split
  out.
- 201-l (an annex title in a list whose parent removal drops it) is left as
  it was.
- The dev errors 119-b and mt-0129 (a footnote and an embedded paragraph in
  new text) are left, as the review asked.

## 4. Measurements (items 5, 6)

`tools/a2b_measure.py`, beside the frozen scorer (unchanged), defined in the
design note:
- **atomic edits:** one per target unit, ranges expanded, units nested in a
  new chapter implied;
- **grouping against omission:** every supported gold record not exact is
  classed;
- **selective risk, acceptance coverage, end-to-end coverage;**
- **incorrect accepted results by severity.**

| Set | Parser | Accepted | Exact / supported gold | Incorrect accepted (critical / major / minor) | Selective risk | Acceptance coverage | End-to-end coverage | Atomic precision / recall | Not exact: grouping / incorrect / refused / omission |
|---|---|---|---|---|---|---|---|---|---|
| dev Labour Code | A2 | 336 | 334/338 | 1 (0 / 1 / 0) | 0.003 | 0.994 | 0.988 | 0.997 / 0.989 | 0 / 2 / 0 / 2 |
| dev Labour Code | A2b | 335 | 334/338 | 1 (0 / 1 / 0) | 0.003 | 0.991 | 0.988 | 0.997 / 0.989 | 0 / 1 / 1 / 2 |
| dev General | A2 | 235 | 227/234 | 6 (5 / 1 / 0) | 0.026 | 1.004 | 0.970 | 0.945 / 0.951 | 1 / 3 / 1 / 2 |
| dev General | A2b | 230 | 227/234 | **1 (0 / 1 / 0)** | 0.004 | 0.983 | 0.970 | 0.968 / 0.955 | 2 / 1 / 2 / 2 |
| regression disjoint 68, schema 1 | A2 | 46 | 34/49 | 10 (5 / 5 / 0) | 0.217 | 0.939 | 0.694 | 0.625 / 0.686 | 0 / 13 / 1 / 1 |
| regression disjoint 68, schema 1 | A2b | 45 | 39/49 | 6 (1 / 5 / 0) | 0.133 | 0.918 | 0.796 | 0.837 / 0.804 | 0 / 8 / 1 / 1 |
| regression disjoint 68, schema 2 | A2 | 46 | 39/49 | 4 (4 / 0 / 0) | 0.087 | 0.939 | 0.796 | 0.768 / 0.843 | 3 / 5 / 1 / 1 |
| **regression disjoint 68, schema 2** | **A2b** | 45 | **44/49** | **0** | **0.000** | 0.918 | **0.898** | **1.000 / 0.961** | 3 / 0 / 1 / 1 |
| regression all 74, schema 2 | A2 | 59 | 50/60 | 6 (6 / 0 / 0) | 0.102 | 0.983 | 0.833 | 0.814 / 0.877 | 3 / 5 / 1 / 1 |
| **regression all 74, schema 2** | **A2b** | 56 | **55/60** | **0** | **0.000** | 0.933 | **0.917** | **1.000 / 0.969** | 3 / 0 / 1 / 1 |

(Acceptance coverage is accepted / supported gold, so it can pass 1 when
unsupported gold edits are accepted, as A2's were.)

- **Schema 1:** the 6 incorrect results are the schema change itself
  (`old_text` of 201-b … 201-i kept), plus 201-e's grouping.
- **Development:**
  - both slices keep every exact record;
  - the General slice's critical acceptances fall from 5 to 0;
  - the one major error left on each slice is a known new-text error
    (119-b, mt-0129).
- **Regression, schema 2: no incorrect result is accepted.** What remains
  not exact:
  - 3 grouping differences (201-c/d/e: one record for three units);
  - 199-a refused (a part of its carrier commences later);
  - 199-b, whose later paragraph is not produced (the omission).
- `make amend-regression` now gates this suite: it fails on any incorrect
  accepted result.

### A correction to the A2 inventory

The A2 inventory counted 0 wrong temporal expressions accepted. At the
level of atoms that is not quite so:
- A2's single 199 record covered §§ 28/A–28/K and carried 2015-11-06.
- That date is right only for 28/B (2); the rest commence 2014-01-01.
- The record matched 199-b, so the runner saw its date as right.

A2b refuses that record (`AM_INC_TIME_PARTIAL`).

## 5. Other checks

| Check | Result |
| --- | --- |
| `make check` (every unit test, both mutation suites, the scorer's 12 mutants, the measures' self-test, the finder self-test) | pass |
| `make sanitize` (ASan and UBSan builds of every test) | pass |
| UBSan parser over the development and regression instruments | byte-identical predictions, no report |
| `make seg-gold-check` | 14,694 units, precision and recall 1.0 |
| `make amend-gold-check` | 663 lines, 0 failures |
| `make finder-gate` | 273 losses, 0 failing (unchanged: A2b does not touch the finder or the quotation analysis) |
| `make lint`, format | pass |
| GCC 14 (`make CC=gcc-14 all`) and the MinGW cross-compiler, `-Werror` | pass (see below) |
| `formal/accept` | pass (Lean, 3 C mutants, 2 CBMC checks); jobs run one at a time, capped |

**CI had been failing on `feat/v2-design` since before the A2 freeze**,
including at the frozen commit `836bc38`. The freeze receipt did not check
CI, and should have. There were two causes, both fixed on this branch
(`e9eaba4`); the frozen tag is unchanged.
- **GCC `-Wformat-truncation`.** The 14 address writes it flagged in
  `segment.c` and `amend.c` now go through a helper that writes an address
  in full or not at all.
- **`formal/text` not re-reviewed after the scanner change of `117b162`.**
  None of the functions the area stands for had changed. The review is
  recorded, and the area passes.

Development predictions and the segmentation gold are identical after the
fix.

## 6. Corpus differential, A2 to A2b (all 42,238 instruments)

Frozen A2 (`a2-frozen-2026-12-15`) against final A2b (`baeb7ce`), on every
instrument of the corpus.

| | A2 | A2b |
| --- | ---: | ---: |
| edit records | 380,439 | 377,734 |
| accepted (supported) | 338,694 | 323,529 |
| instruments with any change | | 7,389 |

Transitions of a record (same carrier, operation and targets):

| From → to | Records | What |
| --- | ---: | --- |
| supported → refused | 14,427 | almost all `target_self`: an instrument amending its own provisions. A2 accepted them, and some were self-targets from an unbound short name. **The policy question in § 8** |
| supported → gone | 8,885 | targetless repeals A2 accepted (own sunset clauses, or records whose target is now read and that reappear as new); 1,087 spurious insertions of sub-points ("ba)–bb)") split off a re-enacted point, now part of the re-enactment |
| new → supported | 6,355 | whole-instrument repeals, targets now read, chapter targets, title replacements |
| unresolved time → supported | 2,254 | an hour on a relative or absolute day ("a kihirdetése napján 14 órakor"), which A2 read as an event. Twelve clauses read against the text (§ 7) |
| unsupported → supported | 863 | a table or title word applied to the listed unit it follows, no longer to every listed unit |
| unresolved time → refused | 813 | the same, now refused for a target reason as well |
| new → unsupported | 570 | units named by their titles; points in title-named divisions |
| supported → unresolved time | 227 | dates before promulgation (`AC_TIME_BEFORE`), refused rather than guessed |
| supported → unsupported | 207 | division words read per unit; title-named objects |
| others | < 400 each | |

Refusal reasons in the A2b output:

| Reason | Records |
| --- | ---: |
| `unaddressable` | 28,834 |
| `unrecognized` | 14,514 |
| `no_target` | 10,304 |
| `time_unresolved` | 9,459 |
| `target_self` | 5,235 |
| `no_new_text` | 2,043 |
| `whole_operation` | 485 |
| others | < 300 each |

**No silent loss of an amendment of another instrument.** 565 carriers
have no record in A2b that had one in A2:
- 553 had only targetless records;
- 12 had only targets in the amending instrument itself.

No carrier with a target in another instrument lost every record.

## 7. Precision audits of what changed

Two independent audits read stratified random samples of the changed
corpus output against the gazette text. A separate agent did each, briefed
with the text and the claims only; I checked every WRONG verdict against the
text. Samples are in the scratchpad, not in Git.

**First audit:** 96 changes, any class, before the audit fixes.

| Class | Correct | Wrong | Unsure |
| --- | ---: | ---: | ---: |
| whole-instrument repeal | 29 | 1 | 0 |
| target now read | 14 | 0 | 1 |
| chapter target | 5 | 1 | 2 |
| targets changed | 8 | 2 | 0 |
| now a title replacement | 8 | 0 | 0 |
| now an insertion | 6 | 4 | 0 |
| carrier now emits nothing | 14 | 1 | 0 |

**Second audit:** 60 A2b acceptances, from instruments outside the first
sample, after the first fixes.

| Class | Correct | Wrong | Unsure |
| --- | ---: | ---: | ---: |
| whole-instrument repeal | 15 | 0 | 5 |
| new record | 11 | 3 | 11 |
| same record, now accepted | 7 | 2 | 6 |

Most unsure verdicts are a short name (alias) defined outside the shown
text, or a list item cut before its "Hatályát veszti".

Every WRONG, and what became of it:

| Audit item | Fault | Now |
| --- | --- | --- |
| 1/#15 | an act named inside the repealed act's title taken as the repealed act | refused: the whole-instrument target is the last instrument cited |
| 1/#96 | 'E törvény hatálybalépésével …' read as the own instrument: the repeal dropped silently | the repeal is emitted (refused: the act is unbound, so the target is the instrument itself) |
| 1/#77, #81 | a renumbering ('8/A. §-a helyébe … 8/B. § lép') read as an insertion | one replacement, refused by its label |
| 1/#73, #74 | 'a 42/B. §-át követő „…” alcíme helyébe' re-enacting § 42/B (A2 too) | unsupported: a unit named by its title |
| 1/#62 | a section label printed without '§' gave 'TV/2011/191 20/B.' | refused (`target_evidence`) |
| 1/#54 | a point added to an annex part named by its title, the part dropped | unsupported |
| 1/#47 | chapter IV/H inserted without its sections '26/ZZZS' … | the chapter alone: the same convention as the development gold (157); not changed |
| 2/#24 | a point re-enacted with its sub-points split into an insertion of ab)–ac) (A2 accepted the re-enactment with no text) | one re-enactment, accepted, with the whole text |
| 2/#32 | '27/B. § és az azt megelőző alcím címe helyébe' as a title replacement | a re-enactment of § 27/B |
| 2/#39 | 'VIII. Fejezet 7. címe helyébe a következő VIII/A. Fejezet lép' as a title of chapter VIII (A2: a re-enactment of chapter VIII) | refused (validator: a new title carries its unit's own label) |
| 2/#51, #57 | 'nyitó/bevezető szövegrészében': the target is the whole paragraph | **not changed**: that is the frozen format's convention (development gold 148-b). It is a risk for replay when the old words recur in the paragraph's points (§ 8) |

The nine hour-based dates the second audit could not see were read against
their clauses in the full texts: all nine are right. Three more were checked
earlier, twelve in all.

Neither audit gives a population estimate:
- the samples are stratified by change class;
- the first audit's faults were fixed before the second;
- the unsure third of the second audit is unresolved.

The fresh reserve is the measurement.

## 8. For review

- **The validator's invariants** (design note) and the **self-amendment
  policy**. A2b refuses every edit whose target is the amending
  instrument. The development gold labels none, so the policy is
  unmeasured; the reserve design asks the labellers to label such
  provisions.
- **The fresh reserve's design** (`docs/design/a2b-reserve.md`):
  - 1,200 identities drawn, at most one section per instrument, unread;
  - a stopping rule of ≥ 300 supported edits and ≥ 100 negatives;
  - a 132-section challenge suite, reported apart.
- **Remaining known limitations:**
  - an annex part named by its title on a point insertion is now
    unsupported, but other uppercase part qualifiers still drop silently
    into the address;
  - a provenance clause ("a … törvény 154. §-ával beiktatott") can still
    name the wrong act. The label check refuses the cases seen, but
    recognition is unchanged.
  - chapter insertions with unusual section suffixes ("26/ZZZS") give
    the chapter alone;
  - partial commencement is refused, not split;
  - 'nyitó/bevezető szövegrészében' targets the whole unit, by the frozen
    convention: a format decision for review.

No merge into main; the fresh reserve is not opened.

## Correction (after review, 2026-12-15; the text above is left as written)

§ 6 and § 8 described the 14,427 records accepted by A2 and refused by A2b as
"almost all `target_self`". **That was wrong.** By refusal reason:

| Reason | Records |
| --- | ---: |
| `no_target` | 8,106 |
| `target_self` (alone) | 4,452 |
| `no_new_text` | 1,805 |
| `target_evidence` | 170 |
| others, and combinations (`target_self` in about 80 of them) | < 100 each |

The self-reference audit (`a2b-self-reference-audit-2026-12-15.md`) samples
both groups separately. Its findings and the changes made from them supersede
§ 8's self-amendment point.
