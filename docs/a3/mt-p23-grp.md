# A3 Phase 2.3 `grp`: instructions split into independent parts

Status: **experimental development result.** Dated 2026-12-22. Branch `fix/a3-p23-grp` from
`feat/a3-p23-int` at ec3b896. Data (not in Git): `~/artalis.io/data/citation-kane/eval/a3/p23/grp/`.
No evaluation truth was opened and nothing was scored. No ledger reached a mode A or B input. No
registered output, ledger, threshold, earlier run directory or receipt was changed; the int2, int and
p22 runs were only read. Read by hand: TV/2013/252 § 175 (1)–(4) and (34) in the Magyar Közlöny view
(`2013-222/01.txt`, lines 7748–7770 and 7930–7939). **A determination is not a correctness claim.**

## 1. In brief

- **Rule:** a mode C instruction is split into separately designated parts only when their independence
  is demonstrated from the text structure (§ 2): own complete formula, disjoint footprints, no
  commencement, ordering, structural, payload or cross-reference dependency. Otherwise the current
  grouping is kept. It lives in the driver (`tools/mt_ledger_records.py --instruction parts`,
  correction 9); **the engine and its grouping are unchanged.**
- **What it splits on the ledger:** one group. TV/2013/252 § 175 (3)+(4)+(34) becomes three
  instructions: (3) the title of subtitle 5, (4) § 9 (1), and (34), which stays one atomic
  instruction of eight operations. Correction 8 had joined them only by C1, through the title
  change's subtree. Every other grouping decision is the same as int2's (§ 4).
- **(34) is not split further.** Its points a)–e) share the introductory words "Az Mt." and the
  closing words "szöveg lép." (view lines 7930–7939), so by the brief's own criterion they are one
  atomic group (C5; C9 would refuse each point too).
- **Results at 2026-12-31** (fixed denominators 510 A / 513 C; registered population in brackets):

  | Run | Determined | int2 |
  | --- | --- | --- |
  | A (= B) | **405/510 = 79.4%** (397/502) | 405/510 |
  | C | **429/513 = 83.6%** (410/494) | 416/513 = 81.1% |
  | Before consensus | A 399/510, C 423/513 | A 399/510, C 410/513 |

  **The hypothesis 433/513 = 84.4% is not reached:** 13 of `iorder`'s 17 provisions come back;
  § 9 (3), § 56 (2), § 59 and § 234 (3) stay undetermined, because they are (34)'s other targets
  and (34) is one instruction. 433 would need (34)'s points split, which the criterion refuses.
- **Collateral against int2:** A and B byte-identical (events and all 144 state files, consensus and
  plain). C: **0 newly undetermined, 0 changed determined values**, 895 unit-dates (31 units) newly
  determined, all inside `iorder`'s 1,220. **`wrong_confident` is untouched (no scoring); 0 unsafe
  flags** in every mode against int2, p23int and p22int.
- **A/C common census:** 378 common units, 16,541 unit-dates, **0 value disagreements** (int2: 367,
  16,135, 0). A only 19, C only 32 (int2 30, 30).
- **Controls:** conservation 0 unaccounted (A, B); pre-commencement, held force and commencement
  boundary 0 violations in every run; silent-omission substitute 437 present, 8 superseded, 0
  absent; permutation test **0 differences in every seed (1–8) for A, B and C**.
- **Checks:** `make -j8 check` pass (`grp_mutants` 13/13 rejected), `make lint` pass. No C changed,
  so no sanitizer or formal job was run (§ 7).

## 2. The rule (correction 9, `--instruction parts`)

### 2.1 Where the grouping lives

- **Mode C:** the driver `tools/mt_ledger_records.py` names each event's instruction; the engine applies
  each named instruction atomically and gathers its operations (`same_ins`). Correction 9 changes only
  the names the driver writes. **No engine, `src/apply` or formal file changed.** The within-instruction
  order rule (`iorder`), replacement semantics and operation semantics are untouched.
- **Modes A and B:** the instruction is the scanner's record (`mt_reconstruct_auto.py`), and a record
  names one designated part. No A or B instruction holds two designated parts (§ 4), so there is
  nothing a splitting rule can split there; A's and B's grouping and events are unchanged
  (byte-identical events and states, § 5).

### 2.2 The criterion

Candidates are the carrier provisions of one amending section, located and corroborated in the
instrument's view as in correction 8 (paragraph level; points stay with their paragraph). Two
candidates become separate atomic instructions **only when every criterion holds with positive
evidence**; a failing or unevaluable criterion joins them, and joins are transitive. Every operation
of one carrier stays in it, so atomicity within each resulting instruction, payload ownership and each
part's commencement are unchanged.

| Criterion | Joins two parts when … | Brief's condition |
| --- | --- | --- |
| C1 disjoint effects, by footprint | a target of one is the same as, contains or lies in a target of the other. A title change (REPLACE_TITLE) writes its unit's title only, so it is related only to the same unit and to the units containing it, not to a unit strictly inside it | overlapping targets, payload into another's target |
| C2 no unresolved shared designation (unchanged) | a target is unresolved (an inserted subtitle) or a range overlaps the other's target | overlapping targets, structural |
| C3 no shared payload (correction 8, unchanged) | payload spans overlap, or a payload lies outside its carrier | payload ownership |
| C4 commencement established and independent | an event has no date, or a part's recorded commencement names the other part's carrier | commencement dependency |
| C5 complete instructions (unchanged) | both are points of one paragraph (or of a section without paragraphs) | shared introductory and closing words |
| C6 no cross-reference (correction 8, unchanged) | a carrier is unlocated or uncorroborated, or its own words refer to another provision | shared or referring words |
| **C7** no order interaction (iorder model) | the model's `iInt` holds for an operation of each: a unit one touches (target, an insertion's parent, a range's members; unresolved: assumed) lies in a target's subtree of the other, and the pair is not a title change with an operation strictly inside it (the engine's `title_apart`) | ordering interaction under `iorder` |
| **C8** no structural dependency | a pair C1 separated by the title footprint has a structural inner operation (insertion, repeal, annulment, range, several targets, unconverted, or a re-enactment at section level or above: anything that may change the retitled unit's members), or a carrier's own words renumber or re-designate ("számozás", "átszámoz", "jelölés") | renumbering or structural dependency |
| **C9** own complete formula | a carrier's own words (outside quotations and bracketed context words) do not name the amended act ("2012. évi I. törvény" in any case form, or the abbreviation the instrument defines for it) or hold no finite operative predicate ("lép", "egészül ki", "hatályát veszti", …; "helyébe" alone is not one) | shared introductory or closing words |

- What changed against correction 8 is C1's footprint for title changes; C4's dependency, C7, C8 and C9
  are additional refusals. So correction 9 can only split where correction 8 joined by C1 through a
  title change, and can join what correction 8 split (it did not, § 4).
- **Why a title change and an operation inside its unit are independent:** the title change reads and
  writes the title only (`effOp` of `replaceTitle` changes `title` at its target and nothing else); the
  inner text operation reads and writes the inner unit's text. Neither's precondition reads what the
  other writes, so each succeeds or is refused alike in either order and apart. This is the engine's
  own `title_apart`, by which `iorder` already lets them commute inside one instruction. One direction is
  not symmetric in the engine: a *held or refused* title change still marks its unit's whole subtree
  (fail closed), so the inner part's units are undetermined then, as when grouped. A refused inner part
  marks only its own targets' subtrees, which never contain the title (§ 6).
- **The manifest** (`driver.json`, `grouping`) records every pair's criteria and evidence, and the pairs
  the title footprint separated (`title_footprint`).

## 3. TV/2013/252 § 175 (3), (4), (34)

Text (view `2013-222/01.txt`, read by hand):
- (3) "Az Mt. 5. alcímének címe helyébe a következő cím lép: „5. A személyiségi jogok védelme”";
- (4) "Az Mt. 9. § (1) bekezdése helyébe a következő rendelkezés lép: „(1) …”";
- (34) "Az Mt. a) 9. § (2) bekezdésében … b) 9. § (3) bekezdés első és második mondatában … c) 10. § (1)
  bekezdésében és 56. § (2) bekezdésében … d) 59. §-ában … e) 234. § (3) bekezdésében … szöveg lép."

| Pair | Correction 8 | Correction 9 |
| --- | --- | --- |
| (3)–(4) | C1 fails (subtitle 5 contains § 9 (1)) | C1 holds by footprint (title vs § 9 (1), a re-enactment below section level: C8 holds); C7 holds (`title_apart`); C9 holds for both |
| (3)–(34) | C1 fails (subtitle 5 contains § 9 (2), (3), § 10 (1)) | as above for § 9 (2), § 9 (3), § 10 (1) (text replacements); § 56 (2), § 59, § 234 (3) lie outside subtitle 5 |
| (4)–(34) | all hold (joined only through (3)) | all hold |
| (34) a)–e) | one carrier in the ledger ("§ 175 (34)"); points share "Az Mt." and "szöveg lép." | unchanged: one instruction |

Engine outcome in C at 2014-03-15 (plain and consensus alike):
- (34): the two § 9 (2) replacements disagree between orders (`iorder`), so (34)'s targets § 9 (2),
  § 9 (3), § 10 (1), § 56 (2), § 59, § 234 (3) are undetermined with `instruction_order`, **existence
  kept**.
- (3) and (4) apply: subtitle 5's title, § 9 (1) and the existence of subtitle 5's members stay
  determined (int2: all undetermined, existence too).
- TV/2019/34 § 100 (2019-04-26) re-enacts § 9 (2), § 10 and § 11 and inserts subtitle 5/A, § 11/A and
  § 300; it is no longer held as uncertain input, so § 9 (2) and § 10 (1) are determined again from
  2019-04-26, as § 9 (2) is in A.
- Still undetermined at the cutoff: § 9 (3), § 56 (2), § 59, § 234 (3) (blocker `instruction_order`).
  In A, § 9 (3) is undetermined too (held), and § 56 (2), § 59, § 234 (3) are determined: A's
  instructions are the points (§ 4.2).

## 4. Census of multi-part instructions (`grp/census/`, `tools/mt_p23_grp.py`)

### 4.1 Mode C (grp-C, `driver.json` `grouping`)

283 instructions in int2, 285 here. 31 carrier sections with several carrier provisions:

| Decision | Groups | Why |
| --- | --- | --- |
| split, as int2 | 20: TV/2012/86 § 85 (47 parts), TV/2013/103 § 8 (29), TV/2016/23 § 2, TV/2017/159 § 202 (8), TV/2018/116 § 2 and § 10, TV/2019/126 §§ 80, 86 (4), 88, TV/2020/65 § 16, TV/2021/79 § 12 (5), TV/2022/74 §§ 116 (5), 118, 133 (3), 135, 139, 145 (4), 146, 147, 149 (3) | every criterion holds for every pair, C7–C9 included |
| split further | **1: TV/2013/252 § 175** (34 parts; int2 kept (3)+(4)+(34) as one) | § 3 |
| kept: points of one paragraph or section (C5; shared opening and closing words) | 8: TV/2015/223 § 86, TV/2016/49 § 10, TV/2017/197 § 321, TV/2019/126 § 89, TV/2019/34 § 102, TV/2020/135 § 40 (also C1, C7: two changes of § 297 (4)), TV/2020/65 § 18, TV/2023/70 § 72 | C5 |
| kept: unresolved designation | 2: TV/2013/245 § 71 (inserted § 44/A), TV/2019/34 § 100 (inserted subtitle 5/A) | C2, and C7 (an unresolved address is assumed to interact) |

17 single-carrier instructions have several operations (one designated part, its operations sharing
its formula; nothing to split), for example TV/2022/74 § 150 (10 operations) and § 151 (7). No group
was joined that int2 split: correction 9 refused no split of correction 8.

### 4.2 Modes A and B

327 instructions each (plus the base). 16 have several operations; **none has more than one
designated part** (carrier): one record is one designated part, for example § 175 (34) c) "10. § (1)
bekezdésében és 56. § (2) bekezdésében" (one formula, two targets) or TV/2019/126 § 84 (a range
re-enacted and a paragraph inserted). Split 0, kept 16, because a rule that splits designated parts
has nothing to split.

**Finding (not changed here): A and B are finer than the criterion establishes.** In 12 amending
provisions A and B give each point of one paragraph or section its own instruction, though the
points share opening and closing words: TV/2013/252 § 175 (34) a)–e), TV/2015/223 § 86,
TV/2016/49 § 10, TV/2017/197 § 321, TV/2019/126 § 89, TV/2019/34 § 102, TV/2020/135 § 40,
TV/2020/65 § 18, TV/2022/74 §§ 150, 151, TV/2023/70 § 72, TV/2024/57 § 20 (`points_apart`). Under
this rule they would be one atomic instruction each. Applied to A, § 175 (34) would be one
instruction there too, and A would lose § 56 (2), § 59, § 234 (3) and others from 2014-03-15. The rule
here only splits; it does not merge A's records. **Decision needed:** whether A's and B's point-level
instructions stand, or whether points that share their paragraph's words are one instruction in every
mode (A then loses determination, C is unchanged).

## 5. Runs (`grp/runs/`, runner `grp_runs.py`)

A copy of int2's `p23int2_runs.py` with the mechanism `grp` (C: `--instruction parts` instead of
`provision`); everything else, inputs and ledger v3.2 + `--primary` included, as int2. Engine and driver
at 7a636ef (signed). All runs fresh.

| Run | Events (sha256) | Equal to | Seconds (plain / consensus) |
| --- | --- | --- | --- |
| grp-A | 2d3d1dc1… | p23int2-A | 322 / 4,322 |
| grp-B | 1a41a5d0… | p23int2-B | 276 / 4,310 |
| grp-C | 6530b161… | p23int2-C except 10 events' `instruction` field | 301 / 3,931 |

- C's events equal int2's in every field but `instruction`, on 10 events: ledger:094 → `#§ 175 (3)`,
  ledger:134 → `#§ 175 (4)`, the other eight → `#§ 175 (34)`.
- Primary-evidence check of C: 359 payload events, 359 consistent, 0 refused (as int2).
- State identity with int2: A, B and their plain runs **byte-identical** (144 files each). C differs in
  105 files, the dates from 2014-03-15.
- Host contention: three consensus streams, the permutation test and `make check` ran together; the
  timings are not comparable with int2's.

## 6. Collateral and census (`grp/controls/controls.json`, `brief.json`, `census/`; `grp_controls.py`)

| Against int2 | Newly determined | Newly undetermined | Changed determined value | Appeared / disappeared |
| --- | --- | ---: | ---: | --- |
| A, B (consensus and plain) | 0 | 0 | 0 | 0 / 0 |
| C (consensus; plain the same) | **895 unit-dates, 31 units** (31 at the cutoff) | **0** | **0** | 0 / 210 unit-dates |

- The 895 lie inside `iorder`'s 1,220 lost unit-dates (int2's census against p23int): 0 outside it.
  The 325 still lost are 10 units: § 9, § 9 (2) and § 10, § 10 (1) up to 2019-04-26; § 9 (3), § 56,
  § 56 (2), § 59, § 234, § 234 (3) to the cutoff.
- The 210 disappeared unit-dates are `iorder`'s possible units (§ 10 (5), § 11 points), which
  appeared in int2 only while subtitle 5 was undetermined.
- Units newly determined: subtitle 5 (title), subtitle 5/A, § 9 (1), § 9 (2), § 10, § 10 (1)–(5),
  § 11 and its paragraphs and points, § 11/A and its paragraphs, § 22 (2) b), § 300.
- **Against p23int** (before `iorder`): C has § 9, § 9 (2), (3), § 10, § 10 (1), § 56, § 56 (2), § 59,
  § 234, § 234 (3) undetermined (325 unit-dates), the § 128 family as in int2 (`l128`), nothing else.
  A and B: § 9 (2), 15 unit-dates, as int2.
- **Status changes at the cutoff** (changed population): C against int2, 13 undetermined → determined:
  subtitle 5 title, subtitle 5/A, § 9 (1), § 9 (2), § 10 (1)–(4), § 11 (1), (2), § 11/A, § 22 (2) b),
  § 300. None the other way. A, B: none.
- **Unsafe recovery** (destructive before the date while determined in force; the other mode
  determining another value): **0** in A, B and C against int2, p23int and p22int.

**A/C census** (W5's rule, grp-A with grp-C):

| | Common units | Unit-dates | Value disagreements | History-only (units) | A only | C only | Both | Neither |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| grp | 378 | 16,541 | **0** | 231 (11) | 19 | 32 | 378 | 65 |
| int2 | 367 | 16,135 | 0 | 156 (8) | 30 | 30 | 367 | 67 |

- A only now: § 56 (2), § 59, § 234 (3) (the (34) targets, § 4.2) and 16 others that were A only
  before `iorder` too (§ 118 (4), § 121 (1), § 127 (2), § 130, § 135 (7), § 143 (5), § 146 (1),
  § 146 (1) b), § 195 (5), § 295 (6), § 295 (9), § 297, § 297 (4), § 66 (6), § 77 (2) a), § 98 (2)).
- C only gains § 11 (1), § 11 (2) (A holds TV/2019/34 § 100's § 11). Dead in one mode only: 7, as int2.

## 7. Controls and checks

| Control | A | B | C |
| --- | --- | --- | --- |
| conservation (`a3_conservation.py check`) | **0 unaccounted**: applied 290, held 49, inert 2, superseded 1; 324 covered + 1 inert (= int2) | the same | – |
| pre-commencement | 275 changes, 4 resurrections, **0 violations** | the same | 277, 4, **0** |
| held force | 10 held events, 1,765 unit-dates, **0 violations** | the same | 2, 43, **0** |
| commencement boundary (41 boundary dates, own engine, against p22int-noconsensus) | **0 violations**; exit 1 by design on 1,659 lifecycle and 7,207 wording changed unit-dates (= int2) | the same | **0 violations**; 3,092 and 7,938 (int2 2,542 and 6,633: the recovered units) |
| silent-omission substitute (p22int's items; score file not opened) | **437 present, 8 superseded, 0 absent** | the same | no items |
| permutation test (`mt_p23_order.py permute`, seeds 1–8, plain runs) | **0 in every seed** | **0** | **0** |

The plain runs give the same control results (conservation applied 283, held 56 before consensus).

**Driver tests** (`mt_ledger_records.py --self-test`, in `make check`):
- positive: a title change and text operations and a paragraph re-enactment strictly inside its
  subtitle are split; on a view, a retitled subtitle's section is split from a member's text change;
  correction 8 keeps them together (the control that the change is the footprint);
- negative controls, each a planted dependent pair that must be refused a split: the same unit, a
  containing unit, a second title change, a text change of the container, a payload into the other's
  target (C1); insertions, repeals, annulments, ranges, unconverted operations and section-level
  re-enactments inside a retitled unit, and renumbering words (C8); an ordering interaction the
  footprint does not see, and the engine's `title_apart` both ways (C7); a commencement naming the
  other part (C4); a part without the act or without a closing predicate, and an unlocated carrier
  (C9, C6); points of one paragraph (C5); transitive joins; on a view, two paragraphs sharing one
  closing "szöveg lép" and the points of a section, both kept.
- **`tools/grp_mutants.py`**: 13 one-line mutants of the rule (each criterion weakened, the footprint
  widened or narrowed, "helyébe" read as a predicate, the mode falling back to correction 8); each
  must make the self-test fail. **13/13 rejected** (`make check`).

| Check (macOS arm64, Apple clang 17) | Result |
| --- | --- |
| `make -j8 check` (at 7a636ef plus the census tool's Makefile line) | **pass**, 15:05 (`grp_mutants` 13/13, `ledger_primary_mutants` 10/10, `apply_mutants` 100/100 and every other suite) |
| `make lint` | **pass** |
| `--instruction provision` | byte-identical to int2's driver output (events 9ebb7dfc…, re-run here) |

**Not run, and why:**
- **Formal (Lean, CBMC):** the engine, `src/apply` and every file in a formal area's `source-map.json`
  are unchanged, and the engine's grouping (by the driver's instruction name) is unchanged; so no model
  changed and no C mutant was added. The independence of a title change from an operation inside its
  unit is the engine's `title_apart`, which `iorder` argued and tested but did not prove (its receipt,
  § 3); `cgran`'s `split_held_spares` covers disjoint effects only. **Open:** a Lean theorem that a
  title change and an operation strictly inside its unit give each other's trial the same outcome
  (it needs `effOp` of `replaceTitle` to change only the title, and no unit under a sticky or `fcov`
  doubt to be determined).
- `make sanitize`, `thread-sanitize`, fuzz: no C changed.
- Linux GCC, Windows: CI only.
- leave-one-out, increments, `nogeometry`, `iorder`'s exhaustive input orders: not re-run.

## 8. Limits and open decisions

1. **433/513 is not reached; 429/513 is measured.** The remaining four (§ 9 (3), § 56 (2), § 59,
   § 234 (3)) need (34)'s points split, which shared opening and closing words forbid under the brief's
   criterion. Whether points of one formula are independent is a decision; this branch keeps them
   together.
2. **A's points are finer than the rule** (§ 4.2): a decision for the lead, with its cost to A.
3. **C9 is lexical:** the act's designation (the amended act's number in any case form, or the
   abbreviation the instrument defines for it) and a list of finite predicates. A missing predicate
   or act refuses the split (conservative); a predicate word inside the carrier's own words that
   belongs to another sentence (a heading after the last paragraph of a section) could satisfy it. No
   such case changes a decision here: every split pair also passes C1–C8.
4. **C8 is conservative:** any insertion, repeal or section-level re-enactment inside a retitled unit
   keeps the title change with it, though only membership changes depend on it.
5. **One-way propagation stays:** a held or refused title change still marks its unit's members
   (the engine's fail-closed marking), so the split helps only where the inner part fails.
6. **Mode C only:** the evidence (located and corroborated carriers) uses the ledger's recorded
   carrier lines.

## 9. Commits, CI, data

- 7a636ef (signed): the driver rule, its self-tests, `tools/grp_mutants.py`, `make check`.
- The receipt commit: `tools/mt_p23_grp.py` (census, self-test in `make check`) and this receipt.
- CI: the branch is pushed once, at the receipt commit; the run id is in the report to the coordinator.
- Data (`eval/a3/p23/grp/`): `runs/` (`grp_runs.py`, `batch.sh`, `batch.log`, six runs with manifests),
  `controls/` (`controls.json`, `brief.json`, `census/`, `rechecks/`, `permute/`), `census/` (the
  grouping censuses), `probe/` (the driver in both modes), scripts `grp_controls.py`,
  `grp_rechecks.sh`, `grp_permute.sh`, logs `make-check.log`, `make-lint.log`, `rechecks.log`,
  `permute.log`, `controls.log`.

