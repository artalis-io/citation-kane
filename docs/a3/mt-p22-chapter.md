# A3 Phase 2.2, workstream 2: structural repeals (receipt)

Status: **experimental, development.** Dated 2026-12-19. Branch `fix/a3-p22-chapter` from
db16743. No scored evaluation here: the coordinator runs it. No reader answers, scores or
evaluation truth were opened. The ledger was read once, after the fact, for the single check in
§ 5.3; it never entered modes A or B.

## 1. The defect

Phase 2.1 report § 4.1: TV/2016/49 § 10 reads "Hatályát veszti a munka törvénykönyvéről szóló
2012. évi I. törvény a) 2. § (2) bekezdés b) pontja, b) XVII. Fejezete." (view
`2016-071/13.txt`, bytes 10547–10566 for item b).

- The A2c.6 pipeline (frozen mode A, and Phase 0 mode B) has a record for item b), instruction
  10, but **refused with no target** (`no_target`, `verify_address`); its time (2016-09-01) was
  read.
- `tools/mt_reconstruct_auto.py` keeps only records with an Mt. target, so the record was dropped
  without trace: chapter XVII stayed in force and determined from 2016-09-01. Silent.
- By the engine's own base hierarchy (document order of the corrected base; the reference in
  `eval/a3/p21/hierarchy` agrees and is ledger-independent, but is not used by A or B), chapter XVII
  holds §§ 223–227 and subtitle 101 (before § 227).

## 2. Design

### 2.1 Model first (`formal/lifecycle`, design § 15)

Historical membership: a part, chapter or subtitle end at date d ends its heading and its members
**at d**, with all subordinate structure.

- `creates f x`: an INSERT or REENACT whose target lies in x's subtree or is its ancestor.
- `mayExist lay es e x`: x is a base unit, or (e dated d) some event creates x with `date ≤ d`; an
  end of unresolved time may take effect later and reads every unit.
- `possD`: units of unestablished membership (`memI = none`, § 13) that may exist at the end's date.
  `trEv` now reads the run's events for it: with possible members the end is `unplacedEnd`
  (refused `membership`) with a copy per possible member.

Theorems (all in `checks.json`; tables and witnesses axiom-free, checked by `formal.py`):

| Theorem | Statement |
| --- | --- |
| `memTable1` | 24 `hist` rows: the real C equals the model (decide, no axioms) |
| `hist_later_irrelevant`, `hist_later_trEv` | an event effective after the end's date never changes its possible members or its translation (after the date excluded) |
| `hist_earlier_member` | a unit created by an event effective by the date, of unestablished membership, is a possible member (before the date included) |
| `hist_after_excluded` | a non-base unit no event creates by the date is never a possible member |
| `struct_end_exact` | with no possible member the end is one event on the nested container |
| `struct_end_local` | then it ends exactly the units nested under the container (heading, members, their paragraphs and points) and leaves every other unit unchanged |
| `struct_end_unknown` | with a possible member, the container and every possible member get an `unplacedEnd` (refused, no effect: `membership_refused`), so the full candidate set is uncertain |
| `end_idempotent` | an end of an ended, never-commenced or absent unit changes nothing; no end makes a unit live (no resurrection) |
| `witness_hist` | non-vacuity: before/on/after the date, held, unresolved (promulgated before/after), established member, the part, the refused translation |

The `hist` rows (driver.c `hist_tables`) cover: insertion after the repeal (applied, § 5 never a
member), before and on the date (refused), held insertion, unresolved insertion promulgated before
and after the date, unresolved end, inserted established member (ended), already repealed member
(stays repealed), repeal twice (second refused `state`, nothing comes back), adjacent chapters (§ 5
and § 7 at chapter boundaries), the part (§ 5 an established member), subtitle 2 with § 5 before and
after, a held heading change (the renumbering case), an annulment, a run before the end's date,
and an established plus a possible member together.

**Renumbering.** The engine has no renumbering operation; the automatic path cannot type one. It
can only reach the engine as a held or UNKNOWN event on the container, which (§ 2.2) covers its
members, and a later end is refused. Membership is never moved to a new label by guess.

**Not modelled** (recorded in design § 15.6): an insertion into the label range of a container
after the container's end (the model nests it under the ended container and refuses; the C inserts
it with flat addresses). No row has one.

### 2.2 C (`src/apply/apply.c`)

- `ap_node.made`: the earliest date of an INSERT or REENACT reaching the top-level unit (from
  `cik_ap_prepare`); `cik_ap_may_exist`; `member_hist`, `end_when` (unresolved end: every date).
  The membership refusal, the marking of held/refused ends and the unresolved-time cover read
  membership at the end's date.
- **Container marking for any type** (a soundness gap found by the `hist` row of a held heading
  change): a held, refused or unresolved event of any type on one container now covers the
  container's established members, as the model's nesting always did (a completion may be the
  container's end). Before, only ends did. Possible members are still covered by ends only.

C mutants (new, all in `checks.json`, each pre-checked to make `memTable1` false; the CI shards
run them through Lean):

| Mutant | What it breaks |
| --- | --- |
| `membership-current-not-historical` | possible members read over the whole universe (current membership) |
| `container-heading-kept` | the container's heading not ended (sections only) |
| `adjacent-container-touched` | a section's container taken as the first, not the last, before it |
| `unknown-membership-as-empty` | an unestablished member treated as a non-member |
| `end-resurrects-repealed` | an end makes a repealed unit live |
| `held-container-change-not-covering-members` | the soundness gap of § 2.2 |
| `unresolved-end-read-at-promulgation` | an unresolved end read at its promulgation date |

The existing mutant `container-end-not-propagated` was re-anchored to the changed line. The shard
check (`tools/test_formal_shards.py`) passes with 35 mutants. `tools/apply_mutants.py`: two new
mutants, three re-anchored, and `heads not covered` now removes the heads and the container marking
together (alone it is subsumed by the new marking); 67/67 rejected. New `test_apply` cases:
insertion after the repeal, already repealed member, held heading change, UNKNOWN on the act.

### 2.3 Extraction (`tools/a3_structural.py records`)

From gazette text only. A repeal clause ("Hatályát veszti …", "… hatályát veszti", "hatályukat
vesztik") whose object is a structural designation: chapter ("XVII. Fejezete", "fejezete", "XI/A.",
ranges "IV–VI.", "Harmadik Rész XII. Fejezete"), part (by word or numeral), subtitle (number, the
section it precedes, its quoted words). Object only when a separator follows ("címe", "Fejezetében
… szövegrész", an annex's chapter are excluded). The act: the item's own closest citation, else
exactly one act in the lead-in; abbreviations only when defined right after the act's citation.
Output: supplementary records in the run's format (policy `cik-a3-p22-structural/1`), never a change
of the frozen files. Certain only for a chapter or part with one act and an absolute time taken from
the pipeline's own record of the same item; everything else held.

For the Mt. the extraction yields exactly one record, in A and in B: TV/2016/49 § 10 b), REPEAL
`fejezet:XVII`, 2016-09-01, qualified (time from the refused record 82946ce0…).

### 2.4 Completeness guard (`mt_reconstruct_auto.py --guard`)

Independent of the extraction. Census of every amending instruction of an act or a Constitutional
Court decision (a decree cannot amend an act) that cites the Mt. outside quoted payloads and
context words (`[…]`, a "(Az …)" line), list item by list item (a, b, c with Hungarian digraphs;
a wrapped "g) pontját" is no item), decisions only in their operative part, point by point. An
instruction must overlap a record with an Mt. target; otherwise it becomes an UNKNOWN on the
whole act (target `""`), held, blocker `completeness_unextracted`, from the pipeline's time for the
item (else unresolved). No narrower scope is established without a target.

`--supplement` and `--guard` are off by default: the default driver reproduces the registered
events byte for byte (A `4f39f8e7…`, B `54bdcabf…`, checked).

## 3. Census of silent omissions (whole Mt. history, corpus to 2026-12-12)

`eval/a3/p22/chapter/extract/census-{A,B}[-nosupplement].json`:

| | Mt. instructions | covered by a record | covered by the supplement | uncovered |
| --- | ---: | ---: | ---: | ---: |
| A, frozen records | 326 | 325 | – | **1** (TV/2016/49 § 10 b) |
| A' (+ supplement) | 326 | 325 | 1 | **0** |
| B, Phase 0 records | 326 | 325 | – | **1** (the same) |
| B' (+ supplement) | 326 | 325 | 1 | **0** |

Recall of the census against the pipeline: every one of the 341 mode-A records with an Mt. target
overlaps a census instruction (341/341). Iterations removed false positives (Constitutional Court
reasoning, payload context, a cited act inside another act's title, wrapped list labels, decrees);
the self-test (18 synthetic cases, `make check`) pins each rule.

The guard-only runs show the failure path: with the extraction off, the guard turns the one uncovered
instruction into an UNKNOWN on the act from 2016-09-01, and every unit becomes undetermined from
then on (guard-A: 1,678 units, 49,392 unit-dates determined → undetermined vs int-all-A;
determination at the cutoff 0%). Sound, and deliberately expensive: it is the price of a missing
target.

## 4. Runs and state census (`eval/a3/p22/chapter/runs`, runner `p22_chapter_runs.py`)

All on the branch engine (commit in each run manifest), corrected base, typed operations, the
Phase 2.1 dates. States compared with `compare_states.py` to `eval/a3/p21/runs/int-all-*`
(`diff/*.json`, every changed unit-date with address, date, before, after).

| Run vs reference | det → undet | undet → det | state change, determined | state change, undetermined |
| --- | ---: | ---: | ---: | ---: |
| engine-A vs int-all-A | 19 units / 670 | 0 | 0 | 0 |
| prime-A (A') vs int-all-A | 19 / 670 | 0 | **47 / 1,457** | 6 / 186 |
| prime-A-typed vs int-all-A-typed | 19 / 670 | 0 | 47 / 1,457 | 6 / 186 |
| guard-A vs int-all-A | 1,678 / 49,392 | 0 | 0 | 32 / 562 |
| B runs vs int-all-B | identical to A (prime-B states = prime-A states) | | | |
| C vs int-all-C | 12 / 330 | 0 | 0 | 0 |
| C-typed vs int-all-C-typed | 12 / 330 | 0 | 0 | 0 |

**The repair (A', B').** From 2016-09-01 to every later grid date (31 dates), in force →
repealed and determined: `fejezet:XVII`, `alcím:101`, §§ 223, 224, 225, 226 with all their
paragraphs and points, and § 227 (1) a), c), d), (2), (2) a), b), (4), (4) a)–c) — 47 units. Six
§ 227 units ((1), (1) b), (3), (3) a)–b) and § 227 itself) become repealed but stay undetermined
(their ownership disputes of Phase 2.1). Nothing else changes state. Scope census: no silent
unit-dates from scope; whole-unit ends 59 → 112.

**Collateral (all modes): the container marking of § 2.2.** Two held title replacements of
subtitles from 2014-03-15 (A/B records 4effc1a6 `alcim:5`, 3ca8e9f4 `alcim:76`, held
`identity_verified`) now cover their members: §§ 9 (1)–(2), 10, 10 (1)–(4), 11, 11 (1)–(2) (to
2019-01-01), 179 and (1)–(5), 56 and 56 (2), and from 2019-04-26 § 10 (5) — 19 units, 670
unit-dates in A and B; in C 12 units (§§ 10 (2)–(4), 11 with (1)–(2) to 2019-01-01; § 179 and
(1)–(5)), 330 unit-dates. Determination at the cutoff: A 72.94% → 72.22%, C 80.13% → 79.86%. No
determined unit changes value; mode C otherwise identical (no regression in states). 14 absent
universe units are now reported (absent, undetermined) because the held events cover them.

## 5. Controls

### 5.1 Synthetic

Lean `hist` rows and `witness_hist` (§ 2.1), `test_apply` cases (§ 2.2), and the extraction
self-test: the defect's form, inflections, ranges, /A chapters, parts by word and numeral, the
three subtitle forms, a chapter inside a part, a subject-first repeal, numbered lists, exclusions
(title, words in a chapter, annex chapter, a decree's abbreviation, the act in another act's title,
payload and context words, wrapped labels, decision reasoning).

### 5.2 Independently sourced (gazette text, all acts, no ledger)

Two independent extractors of structural repeals over the whole corpus
(`controls-independent.json`): the A2c.6 pipeline's REPEAL records with a container target (71) and
this extractor (276 designations with an engine address).
- **Agree: 50.**
- **Pipeline only: 21**, all subtitles named by their words or by the section they precede (the
  pipeline resolves them against its base; this extractor leaves them unformed). No chapter or
  part, no Mt. unit among them. (Two chapter misses of an earlier iteration, a subject-first "A Vgt.
  IV. Fejezete hatályát veszti" and a numbered list, are now read and pinned in the self-test.)
- **p22 only: 226** unit addresses (ranges expanded): 50 certain chapter/part repeals, 175 held
  (mostly numbered subtitles), 1 already extracted under another file key. The certain ones include TV/2016/49 and, for other acts, e.g. TV/2011/201 (2011-165)
  `TV/2010/185` V. and VI. Fejezete, TV/2012/76 ranges I–IV./I–V. Fejezete, TV/2013/252 IX. and X.
  Fejezete, TV/2021/93 III., III/C., IX. Fejezete: the same pipeline gap as the defect (list items
  "b) XVII. Fejezete" with the act in the lead-in), now outside the Mt. They are a measurement, not
  applied anywhere.
- Within the Mt. history the only structural repeal in the corpus is TV/2016/49 § 10 b); the
  pipeline's other Mt. container records (`alcim:5`, `5/A`, `24/A`, `76`, `87`) are insertions,
  title changes and a re-enactment, not repeals.

### 5.3 After-the-fact check against the ledger (not an input)

Ledger v3.1, `first_order`, TV/2016/49 carrier § 10 b): REPEAL, "XVII. Fejezet", whole chapter,
commences 2016-09-01. The independent extraction matches on carrier, operation, unit and date.
No other ledger entry was read.

## 6. Validation

- `formal.py --area lifecycle --no-mutants` (local, under the formal lock): all theorems pass
  (Lifecycle.lean 997 s), axioms clean, 100,000 random cases 0 disagreements. Mutants: pre-checked
  locally against the tables; full Lean rejection in the CI shards.
- `make check`, `make lint`, `make abi-check`, `make abbrev-check`, `make CC=gcc-14
  BUILD=build/gcc14`: pass. `apply_mutants` 67/67.
- Frozen inputs byte-identical: A records `147327e9…`, B records `77215a85…`; registered events
  reproduced.

## 7. Limits and open points

- The container marking change (§ 2.2) is a soundness correction with a determination cost in every
  mode (§ 4). It is the model's semantics; a narrower rule (e.g. a held title change cannot end
  members) would need its own model change and authorisation.
- The guard's scope is the whole act: one future extraction failure costs all determination from its
  date. Narrowing needs an established target.
- The census is a text heuristic with measured recall against the pipeline (341/341), not proven
  complete; an Mt. instruction that cites the act in a form it does not read (e.g. an unforeseen
  abbreviation) would be missed by the guard too.
- The extractor does not resolve subtitles by words or by the section they precede (held,
  unformed); not needed for the Mt. history in the corpus.

## 8. CI

| Commit | Run | Result |
| --- | --- | --- |
| aec65f5 (first push) | 50408387347 | failure: Windows native (gcc, clang) only, the extraction self-test wrote CRLF temp files; every other job, including the eight A3 mutant shards, passed |
| b96c5f2 (fix: LF temp files) | 50411227546 | success, all jobs |
