# A3 Phase 2.2, workstream 4, stage 1: blocker breakdown before ownership recovery

Status: **experimental, development analysis. Nothing is recovered here.** Dated 2026-12-18.
Branch `fix/a3-p22-ownership`, based on `feat/a3-p22-integration` at db16743.

This is the quantitative breakdown that the plan requires before ownership recovery is designed:
for every undetermined unit-date of the cumulative Phase 2.1 runs `int-all-A`, `int-all-B` and
`int-all-C`, which blockers hold it, how much determination each cause could recover alone and
with what it pulls downstream, how large the ownership ambiguities are, and which independent
constraints could bear on them. No engine code changes; stage 2 (the recovery) waits for review.

## 1. Inputs, isolation and method

**Tool.** `tools/mt_p22_own_breakdown.py`. Outputs in `eval/a3/p22/own/` (data directory):

| File | SHA-256 |
| --- | --- |
| `breakdown.json` (every measure, per mode, per grid date, aggregated; roots; components; counterfactuals) | `1f2961b0…93dd4` |
| `unit-dates.jsonl` (one line per undetermined unit-date: direct set, traced classes, routes, roots) | `29ca3f41…7e2e` |
| `tables.md` (the tables below, generated) | `8a78490f…d8d7` |
| `layout/ISSUE.txt` (`pdftotext -layout` of the 22 gazette issues read for the layout constraint) | – |

Run:

```
tools/mt_p22_own_breakdown.py --runs eval/a3/p21/runs --config int-all-A --config int-all-B \
    --config int-all-C --phase2 eval/a3/phase2 --ledger eval/a3/mt-ledger/consolidated/mt-ledger.v2.json \
    --index eval/a2c6/devq/views/mk/instruments/index.jsonl --mk mk --engine build/amend-apply \
    --out eval/a3/p22/own
```

**What it reads.** Engine outputs only (`states/DATE.jsonl`, `DATE.applied.json`, `events.jsonl`,
`payloads.jsonl`, `base.json` of each run), the Phase 2 base tree, the samples' `universe` (no
sample item, no answer), the instrument index, the gazette views and PDFs already in the data
directory. **Ledger v2** is read for one purpose: the changed-provision population, exactly as the
registered measure defines it (`tools/mt_phase2_score.py`, `strata`: a dated ledger operation
effective by the date on the unit, an ancestor, or, for an inserted unit, a descendant). It is
never evidence of a blocker and never reaches the engine. The tool refuses any path under the
Phase 2 readers or scores, `p21/eval` or `eval-dev`. No reader answer, score or evaluation file was
opened.

**Population.** The registered measure's at each of the 12 grid dates (`MAIN`): every universe
unit present in the state, except a determined dead unit; a title unit counts by
`own_determined`, any other by `determined`. Reproduced exactly: changed provisions at 2026-12-31
**44.8 %** (251/560) in A and B and **60.3 %** (310/514) in C; all units 78.2 % (1,195/1,529) and
84.5 % (1,253/1,482). **B is identical to A in every measure**; B is not repeated below.

**Why a unit-date is undetermined** (the engine's `cik_ap_full_det`): the unit and every
descendant must be determined, except possible owners of disputed words whose chain lies inside
the unit and is intact. The *direct* blockers of a unit-date are therefore the blockers of the
unit and of its undetermined descendants, less those exempt ownership blockers. Each is a root
or a propagation:

| Blocker | Treated as |
| --- | --- |
| `ownership` (top, owners) | root; its origin is the base split, or the payload of the latest applied re-enactment or insertion whose split disputes that top |
| `held`, `time_unresolved` (event) | root, classed by the event's evidence (below) |
| `refused` (event, refusal) | root, classed by the refusal; except refusal `uncertain_input` |
| `same_date_conflict` | root |
| `uncertain_input` (event X), `refused`/`uncertain_input` | **upstream propagation**: X could not apply because a unit it reads was undetermined. Traced through what X reads in the same state (targets, ranges expanded, their subtrees, an insertion's parent): their blockers from events effective no later than X, recursively |
| an undetermined descendant | **descendant propagation** (its blockers are the unit's) |

Blockers persist in the state from the date they were set until a certain re-enactment resolves
the unit, so a root set at date d appears at every later grid date it still blocks: the earlier-
date propagation is in the data, and the aggregate counts it once per grid date.

**Root classes.** Mth. (TV/2012/86) held events: `inventory_mth` (the Mth. workstream resolves
their inventory and timing together). Other held events take the classes of
`mt_p21_mth_blockers.classes`: time → `commencement`, instruction → `inventory_other`,
`payload`, `identity`, `source`; mode C's `payload_head`/`payload_join` → `payload`.
Refusals: `label`, `compound`, `membership`, `anchor` → `structural`; `scope`, `boundary` →
`scope`; `absent`, `exists`, `state`, `occurrence`, `context` → `application`. A root may need
several classes (a held event with no witness and an unread time is `identity` + `commencement`).
After the fixes in §1.1 every propagation traced to a root: **0 untraced, 0 unexplained** unit-
dates in every mode.

**Measures.**
- *Sole*: unit-dates whose direct blockers are roots of exactly that class (no propagation, no
  descendant route, no other class).
- *Closure*: unit-dates whose traced root classes, over every route, are a subset of that class —
  the class resolved plus everything only downstream of it.
- *Share if resolved*: (determined + count) / units. It assumes a resolved unit stays in the
  population; one that becomes determined *repealed* leaves it (the counterfactuals in §3 give the
  exact shares).

### 1.1 Two corrections made while building the tool

- A top whose chain is broken (a carrier overwritten, so carriers ≠ owners) is **not** exempt:
  `chain_in` fails and the top is undetermined by its own ownership blocker (§ 22 (2), § 66 (3),
  § 83 (1) in A). The first draft exempted every inside chain and reported them as unexplained.
- A propagation through a disputed unit counts the dispute whatever the date of its current
  origin: a later re-enactment re-disputes the same chain that held the earlier event (§ 115 (2) g)
  in A and C, § 295 (1) i) in C).

## 2. Headline: maximum recoverable determination by cause

### 2.1 Changed provisions, 2026-12-31

| Cause (class) | A sole | A closure | C sole | C closure |
| --- | ---: | ---: | ---: | ---: |
| *determined now* | 251/560 (44.8%) | | 310/514 (60.3%) | |
| ownership | +9 → 46.4% | +18 → 48.0% | +27 → 65.6% | +53 → 70.6% |
| Mth. inventory | +100 → 62.7% | +159 → 73.2% | 0 | 0 |
| commencement/lifecycle | 0 | 0 | 0 | 0 |
| chapter/structural | +14 → 47.3% | +15 → 47.5% | +37 → 67.5% | +57 → 71.4% |
| payload | 0 | +2 → 45.2% | +50 → 70.0% | +75 → 74.9% |
| scope/typed refusals | 0 | 0 | 0 | 0 |
| other: inventory (non-Mth.) | +18 → 48.0% | +23 → 48.9% | 0 | 0 |
| other: source / application / same-date | +1 / +1 / +1 | +1 / +1 / +2 | 0 / 0 / +1 | 0 / 0 / +2 |
| upstream propagation only (direct) | 7 | – | 39 | – |
| descendants only (direct) | 1 | – | 4 | – |
| corpus limitations | 0 | 0 | 0 | 0 |
| *undetermined* | 309 | | 204 | |

### 2.2 All units, 2026-12-31

| Cause (class) | A sole | A closure | C sole | C closure |
| --- | ---: | ---: | ---: | ---: |
| *determined now* | 1195/1529 (78.2%) | | 1253/1482 (84.5%) | |
| ownership | +34 → 80.4% | +43 → 81.0% | +52 → 88.1% | +78 → 89.8% |
| Mth. inventory | +100 → 84.7% | +159 → 88.5% | 0 | 0 |
| chapter/structural | +14 → 79.1% | +15 → 79.1% | +37 → 87.0% | +57 → 88.4% |
| payload | 0 | +2 → 78.3% | +50 → 87.9% | +75 → 89.6% |
| other: inventory (non-Mth.) | +18 → 79.3% | +23 → 79.7% | 0 | 0 |
| upstream propagation only (direct) | 7 | – | 39 | – |
| *undetermined* | 334 | | 229 | |

### 2.3 Aggregated over the 12 grid dates (unit-dates)

| Cause (class) | A changed sole | A changed closure | C changed sole | C changed closure | A all closure | C all closure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| *determined now* | 1676/4652 (36.0%) | | 2738/4173 (65.6%) | | 14792/18121 (81.6%) | 15847/17635 (89.9%) |
| ownership | +64 → 37.4% | +110 → 38.4% | +280 → 72.3% | +407 → 75.4% | +463 → 84.2% | +760 → 94.2% |
| Mth. inventory | +1512 → 68.5% | +1989 → 78.8% | 0 | 0 | +1989 → 92.6% | 0 |
| chapter/structural | +107 → 38.3% | +111 → 38.4% | +260 → 71.8% | +351 → 74.0% | +111 → 82.2% | +351 → 91.8% |
| payload | 0 | +12 → 36.3% | +419 → 75.6% | +587 → 79.7% | +12 → 81.7% | +587 → 93.2% |
| other: inventory (non-Mth.) | +132 → 38.9% | +165 → 39.6% | 0 | 0 | +165 → 82.5% | 0 |
| other: application / same-date / source | +13 / +6 / +2 | +13 / +12 / +2 | 0 / +6 / 0 | 0 / +12 / 0 | | |
| upstream propagation only (direct) | 39 | – | 184 | – | | |
| *undetermined* | 2976 | | 1435 | | 3329 | 1788 |

Per grid date (changed provisions; ownership and Mth. closure):

| Date | A det. | A own. | A Mth. | A undet. | C det. | C own. | C undet. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2012-07-01 | 0/214 | +0 | +204 | 214 | 156/179 | +23 | 23 |
| 2013-08-01 | 44/265 | +2 | +203 | 221 | 209/232 | +23 | 23 |
| 2014-03-15 | 93/332 | +4 | +202 | 239 | 221/308 | +23 | 87 |
| 2019-01-01 | 159/430 | +9 | +177 | 271 | 231/374 | +34 | 143 |
| 2022-06-01 | 164/465 | +12 | +174 | 301 | 236/415 | +44 | 179 |
| 2023-01-01 | 252/554 | +17 | +166 | 302 | 310/505 | +47 | 195 |
| 2025-01-01 | 252/560 | +18 | +159 | 308 | 310/514 | +53 | 204 |
| 2026-12-31 | 251/560 | +18 | +159 | 309 | 310/514 | +53 | 204 |

(All 12 dates are in `tables.md`. 2012-01-06 has no changed provision.)

**Reading the headline.**
- **Mode A/B: ownership is not the main blocker.** Mth. holds are: 159 of 309 undetermined
  changed units at the cutoff depend on Mth. roots only, 1,989 of 2,976 unit-dates over the grid.
  Ownership alone recovers at most +18 (48.0 %). Of the changed units determined at the cutoff in
  `baseline-A` and undetermined in `int-all-A` (25, comparing states only), 13 are held by
  ownership alone, 2 by ownership and Mth., and 10 by non-Mth. holds (commencement + identity +
  inventory). In C the same comparison gives 47: 36 ownership alone, 11 structural.
- **Mode C: ownership is the largest class with payload and structural.** Closure +53 → 70.6 %
  (+407 unit-dates over the grid, 65.6 → 75.4 %). Payload (+75) and structural (+57) are of the
  same size.
- **Commencement and scope contribute nothing alone.** Every commencement root (non-Mth. events
  with an unread or missing time) also carries `identity` and non-Mth. `inventory`; no
  `scope`/`boundary` refusal blocks a unit-date at the grid.
- **Corpus limitations block no unit-date.** Local determination is independent of the four
  missing issues by design (Phase 2.1 report § 2): no blocker names them, and `int-all` runs carry
  no `conditional_on` items. They remain completeness labels, not determination causes.

### 2.4 Ownership disputes by kind (unit-dates whose traced roots include a dispute; grid aggregate)

| Kind (origin : evidence : owners : chain) | A changed involved / ownership only | C changed involved / only | A all involved / only | C all involved / only |
| --- | ---: | ---: | ---: | ---: |
| base : undecided : 2 : point → paragraph | 158 / 19 | 21 / 19 | 470 / 331 | 333 / 331 |
| base : undecided : 2 : point → section | 40 / 40 | 40 / 32 | 68 / 68 | 68 / 60 |
| base : undecided : 2 : subpoint → point | 11 / 0 | – | 24 / 13 | 13 / 13 |
| payload : undecided : 2 : point → paragraph | 65 / 51 | 372 / 338 | 65 / 51 | 372 / 338 |
| payload : undecided : 2 : subpoint → point | – | 22 / 18 | – | 22 / 18 |
| payload : undecided : 3 : subpoint → paragraph | 14 / 0 | – | 14 / 0 | – |

Every live dispute is "undecided" (the words follow the leaf's first line, or in a payload its
first word, and no block break separates them); no live dispute comes from a block break with
more than one closer. In C the changed-provision ownership loss is mostly **payload** disputes:
re-enacted paragraphs whose quoted payload is split without line structure.

## 3. Overlaps, downstream dependencies and validation

### 3.1 Overlaps (traced root classes), changed provisions

| Classes | A 2026-12-31 | A grid | C 2026-12-31 | C grid |
| --- | ---: | ---: | ---: | ---: |
| Mth. inventory | 159 | 1989 | – | – |
| ownership | 18 | 110 | 53 | 407 |
| payload | 2 | 12 | 75 | 587 |
| structural | 15 | 111 | 57 | 351 |
| inventory (non-Mth.) | 23 | 165 | – | – |
| Mth. + ownership | 12 | 128 | – | – |
| Mth. + structural | 18 | 126 | – | – |
| Mth. + inventory (non-Mth.) | 13 | 64 | – | – |
| Mth. + inventory (non-Mth.) + ownership | 9 | 36 | – | – |
| commencement + identity + inventory (non-Mth.) | 20 | 105 | – | – |
| commencement + identity + inventory (non-Mth.) + payload | 10 | 70 | – | – |
| commencement + inventory (non-Mth.) | 2 | 14 | – | – |
| ownership + structural | – | – | 8 | 26 |
| ownership + payload | – | – | 4 | 22 |
| payload + structural | – | – | 5 | 30 |
| same-date | 2 | 12 | 2 | 12 |
| other (application, source, identity + inventory, mixed Mth.) | 6 | 33 | – | – |

The full lists, for all units too, are in `tables.md`.

### 3.2 Routes: direct blockers versus traced roots (changed, grid)

Sole and closure differ by what arrives through propagation. In A, 1,512 unit-dates are held by
Mth. roots directly; 348 more by Mth. plus an `uncertain_input` that traces back to Mth., and
145 by Mth. together with undetermined descendants (closure 1,989). In C, 184 unit-dates are held
**only** through propagation, 21 only through descendants and 40 through both; ownership's closure (+407) is 127 above
its sole count (+280): events held because they read a disputed unit (text operations on a
disputed point, re-enactments of a paragraph whose list end is disputed). The roots and the
unit-dates depending on each are listed in `breakdown.json` (`roots`, with `by_date`).

### 3.3 Counterfactual engine runs

The static closure is an estimate: a resolved root may still be refused, and one resolution can
release more than the union of blockers suggests. Where a cause can be resolved by changing the
engine's *inputs*, the tool re-runs the engine (db16743, which reproduces `int-all-A` and `-C`
byte for byte) and compares:

| Mode | Scenario | Scope | Predicted | Resolved | of which leave as dead | Both | Lost | Share before → after |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | base ownership removed | changed, cutoff | 10 | 11 | 5 | 10 | 0 | 44.8% → 46.3% |
| A | base ownership removed | changed, grid | 59 | 63 | 30 | 59 | 0 | 36.0% → 37.0% |
| A | base ownership removed | all, grid | 412 | 416 | 30 | 412 | 0 | 81.6% → 83.9% |
| A | Mth. events certain | changed, cutoff | 159 | 154 | 19 | 142 | 0 | 44.8% → 71.4% |
| A | Mth. events certain | changed, grid | 1989 | 1737 | 172 | 1665 | 0 | 36.0% → 74.6% |
| A | base ownership + Mth. | changed, cutoff | 179 | 165 | 24 | 155 | 0 | 44.8% → 73.1% |
| A | base ownership + Mth. | changed, grid | 2162 | 1800 | 202 | 1757 | 0 | 36.0% → 75.8% |
| A | every dated held event certain | changed, cutoff | 219 | 201 | 20 | 189 | 0 | 44.8% → 80.0% |
| A | base ownership + every dated held event | changed, cutoff | 248 | 212 | 25 | 210 | 0 | 44.8% → 81.9% |
| C | base ownership removed | changed, cutoff | 9 | 9 | 3 | 9 | 0 | 60.3% → 61.8% |
| C | base ownership removed | changed, grid | 51 | 50 | 18 | 50 | 0 | 65.6% → 66.7% |
| C | every dated held event certain | changed, cutoff | 75 | **0** | 0 | 0 | 0 | 60.3% → 60.3% |

- **Base ownership: the static closure is exact.** Every predicted unit-date resolves (A 412 of
  412 over all units and the grid, C 403 of 404); one to four more resolve. About half of the
  resolved changed unit-dates become determined **repealed** and leave the population (§ 2 (2) b),
  § 83 e), § 109 (2) b), § 146 (3) e)), so the share rises less than the count.
- **Mth.: 142 of 159 confirmed**; 12 predicted unit-dates stay held because the certain event is
  then refused (e.g. § 101 (1) i)–j), § 134 (1) c)–d), § 143 (1) a)–c)), and 12 unpredicted ones
  resolve because an Mth. re-enactment's payload replaces a disputed paragraph (§ 295 (1) a)–h),
  § 140 (1)): cross-version resolution, not a static dependency.
- **Mode C payload holds are not resolvable by certainty.** The five held ledger events
  (`ledger:110`, `:114`, `:178`, `:187`, `:265`) have no payload text; made certain, the engine
  refuses them and nothing is gained. The payload class in C (+75) is a ceiling for a workstream
  that recovers the payload *text*, not for one that only clears the hold.
- **Payload disputes cannot be removed through the inputs** (the engine splits the payload), so
  the ownership closure beyond the base disputes (all units at the cutoff: A 43 − 35 = 8, C 78 −
  34 = 44) is static only.
- Lost is 0 in every scenario.

## 4. Ownership: the bounded local components

A component is one disputed list end: a base chain whose words have no established owner
(`fragments`, owner null) or a payload chain (`payloads.jsonl`, parts with `own`), with its
candidate owners. "Live" means it carries an ownership blocker in some state with that origin.

| Mode | Live components | 2 interpretations | 3 | ≤ 2 | ≤ 4 | ≤ 8 | ≤ 16 | base | payload |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A (= B) | 88 | 85 | 3 | 85 | 88 | 88 | 88 | 40 | 48 |
| C | 129 | 125 | 4 | 125 | 129 | 129 | 129 | 40 | 89 |

A section can hold several disputes; their joint interpretations are the product:

| Mode | Section-dates by joint product | ≤ 2 | ≤ 4 | ≤ 8 | ≤ 16 | > 16 | Sections by their largest product |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | 2: 2121, 4: 285, 6: 35, 8: 40, 12: 44, 16: 14 | 2121 | 2406 | 2481 | 2539 | 0 | 2: 52, 4: 8, 6: 1, 8: 1, 12: 1, 16: 1 |
| C | 2: 2104, 3: 9, 4: 614, 6: 35, 8: 140, 12: 44, 16: 72 | 2104 | 2727 | 2902 | 3018 | 0 | 2: 50, 4: 15, 6: 1, 8: 4, 12: 1, 16: 2 |

(Section-dates over all 48 run dates.) **Every component has at most 3 interpretations and every
section at most 16 joint ones**; the disputes of different paragraphs are independent (disjoint
candidate sets), so per-component evaluation never needs the product. No whole-statute
enumeration is needed.

### 4.1 Constraints that could bear on each live component (counts only; nothing decided)

| Constraint | A base | A payload | C base | C payload |
| --- | ---: | ---: | ---: | ---: |
| hierarchy (the chain; already applied by the splitter) | 40 | 48 | 40 | 89 |
| typography, PDF layout located: continuation lines only | 20 | 0 | 20 | 0 |
| typography, PDF layout located: aligned lines only | 7 | 25 | 7 | 57 |
| typography, PDF layout located: continuation then aligned | 8 | 0 | 8 | 0 |
| typography, PDF layout located: leaf on one line | 2 | 9 | 2 | 17 |
| typography, PDF layout not located or ambiguous | 3 | 14 | 3 | 15 |
| enumeration: the words begin with a list label | 2 | 1 | 2 | 0 |
| enumeration: a later item inserted or re-enacted after the leaf | 3 | 0 | 3 | 3 |
| designation: an operation on a candidate's closing/opening words | 0 | 0 | 0 | 2 |
| designation: a re-enactment of one candidate alone | 0 | 2 | 0 | 2 |
| text substitution: old words inside the disputed words, nowhere else in the target | 1 | 1 | 1 | 2 |
| cross-version: a later version of the chain | 14 | 6 | 14 | 19 |
| cross-version: a later version without a dispute | 0 | 0 | 0 | 1 |

Components by the number of constraints beyond the hierarchy: A 15 none, 49 one, 19 two, 5 three
or more; C 15 none, 76 one, 30 two, 8 three or more.

Notes on applicability, not on outcomes:
- **Typography.** The layout class is computed from `pdftotext -layout` of the issue: the lines
  after the leaf's label line, until the next label or blank line, are "continuation" (indented
  past the leaf's label) or "aligned" (at the label's column or left of it, where the Mt. issue sets
  closing words, e.g. § 2 (1) "terjed ki."). In the Mt. base (2012-002) the convention is visible
  and consistent. Eight base disputes show *continuation then aligned* lines (e.g. § 24 (2) b):
  "ötödik munkanapon" indented as b)'s continuation, "kézbesítettnek kell tekinteni." at the label
  column): there the split's disputed span is coarser than the layout, and an interpretation must
  include the **boundary** inside the words, not just the owner. Amending acts do not always set a
  hanging indent (TV/2013/103's quoted § 148 (2) sets c)'s continuation flush with the labels), so
  for payloads the layout is applicable only after a per-issue calibration on undisputed items.
- **Enumeration.** The two base disputes whose words begin with a label (§ 88 (1): "b)
  részmunkaidő.") are unrecognised list items, i.e. split defects, not ownership questions.
- **Designations.** Only TV/2020/135 and TV/2022/74 (mode C, § 99 (3), scope `closing`) designate
  a candidate's closing words; no Mt.-directed "záró szövegrész" formula appears elsewhere in the
  instruments the runs read.
- **Text substitution.** 1–3 components; the precondition binds only when the instruction's
  target identity is confirmed.
- **Cross-version.** Later versions exist for 20 (A) / 33 (C) components, but only one later
  version is itself undisputed; the Mth. counterfactual shows that a replacing payload resolves a
  dispute (§ 295 (1)), which the engine already does.

## 5. Interaction with the other Phase 2.2 workstreams

Static closure of the *union* (a unit-date counts once, when all its root classes are covered):

| Workstreams resolved | A changed cutoff | A changed grid | A all cutoff | C changed cutoff | C changed grid | C all cutoff |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ownership | +18 → 48.0% | +110 → 38.4% | +43 → 81.0% | +53 → 70.6% | +407 → 75.4% | +78 → 89.8% |
| Mth. | +159 → 73.2% | +1989 → 78.8% | +159 → 88.5% | 0 | 0 | 0 |
| commencement | 0 | 0 | 0 | 0 | 0 | 0 |
| chapter | 0 | 0 | 0 | 0 | 0 | 0 |
| Mth. + ownership (+ commencement, + chapter: no change) | +189 → 78.6% | +2227 → 83.9% | +214 → 92.2% | +53 → 70.6% | +407 → 75.4% | +78 → 89.8% |

- **Ownership and Mth. overlap** in A on 21 changed unit-dates at the cutoff (164 over the grid).
  The union (+189) exceeds the sum of the classes alone (159 + 18 = 177) by the 12 that need
  exactly both; 9 more also need non-Mth. inventory and stay. Counterfactual for base ownership +
  Mth. (payload disputes untouched): 73.1 %.
- **Commencement** covers no undetermined unit-date alone: its roots always also need identity and
  non-Mth. inventory (20 + 10 + 2 changed unit-dates at the cutoff). Its own defect (§ 4.2 of the
  report, postponed commencement of §§ 53, 115–131, 133, 148–152) is silent: those units are
  determined *in force*, so the fix changes states, not determination.
- **Chapter repeal** (A and B) covers no undetermined unit-date either; it changes the
  **denominator**. From 2016-09-01, 39 chapter XVII units are in the changed population, 36 of them
  determined (wrongly in force). Determined repealed, they leave: changed provisions at the cutoff
  go from 251/560 (44.8 %) to 215/521 (**41.3 %**), all units from 78.2 % to 77.8 %. Any ceiling
  for A/B must subtract this. In C the chapter is already repealed (3 undetermined remain).
- **Not covered by any of the four workstreams:** structural refusals (A: three `label`
  refusals, involved in 237 unit-dates over all units and the grid; C: three `label` and one
  `compound`, 407), non-Mth. inventory and identity holds (A), C's payload holds (no payload
  text), same-date conflicts. The cumulative ceiling of the four workstreams for changed
  provisions at the cutoff is therefore **78.6 % in A/B (static), 77.5 % after the chapter
  denominator ((251 + 189 − 36) / (560 − 39))**; the counterfactual without payload disputes gives
  73.1 % before the chapter correction. In **C it is 70.6 %**.

## 6. Limits

- The static tracing takes the union of the blockers of everything an event reads. It can
  over-attribute (the Mth. cross-version case) and it cannot see refusals that a resolved root
  would then meet. The counterfactuals bound both effects for base ownership (exact) and Mth.
  (±12 at the cutoff).
- Payload-origin disputes and every non-input cause (structural refusals, payload text) have
  static numbers only.
- "Determined" is the engine's, not correctness. Phase 2.1 showed that resolving Mth. 85. § (39)
  makes surplus repeals determined wrongly unless Phase 0b's correction is in; the Mth. numbers
  here inherit that caveat.
- The layout classes use `pdftotext -layout` character columns, not PDF coordinates. They are
  applicability counts; stage 2 must use coordinates and calibrate per issue.

## 7. Proposed stage 2: consensus over bounded local components

**Semantics.** For a disputed component K with candidate interpretations I(K) (an owner per
disputed span, and where the layout shows it a boundary inside the span), the admissible set is
S(K) = { s ∈ I(K) | every applicable constraint holds of s }. A provision p is **determined** iff
S(K) is non-empty for every component K that can reach p, and all s1, s2 ∈ S agree on text(p) and
on every lifecycle dimension (existence, state, time). If S(K) is empty, p gets a typed refusal
(the constraints contradict each other), never a choice. If the members of S disagree, p stays
undetermined with an ownership blocker naming the surviving interpretations. The engine never
picks an interpretation, and coverage never selects one.

**Bounded and local.** Components are per list end (≤ 3 interpretations today, ≤ 16 per section);
a hard bound (16, refusal above it) keeps evaluation local. An event that reads a disputed unit is
evaluated once per admissible interpretation of the components it reads; it applies iff all
evaluations agree on everything it writes (else it is held as now). Disputes of disjoint candidate
sets are independent, so the product is never enumerated.

**Constraints, each with its independent justification:**
1. *Hierarchy* (already in the splitter): the candidates are the leaf and its last-child ancestors
   up to the outermost unit with opening words. Justified by the unit tree.
2. *Typography from PDF coordinates*: in an issue whose undisputed list items show a hanging
   indent, a line indented as the leaf's continuation belongs to the leaf; a line at the label
   column or left of it starts the closing words of an ancestor (which one by its column).
   Justified by the gazette's typesetting, *calibrated per issue on items whose ownership the
   structure already fixes* (the next label follows), and refused where the calibration fails.
   This is the only constraint with broad coverage (37 of 40 base disputes located).
3. *Designation by a later amendment*: an operation addressed to a candidate's "záró szövegrész"
   (scope `closing`) admits only interpretations where that candidate holds closing words.
   Justified by the legislator's own designation; requires the instruction's target identity to be
   confirmed (2 components, C).
4. *Text-substitution precondition*: a certain, identity-confirmed text operation on candidate X
   whose old words occur only in the disputed span admits only interpretations where X holds them.
   Justified by the engine's existing precondition (old words occur in the target) applied to the
   instrument's own presupposition (1–3 components).
5. *Enumeration continuity*: words that begin with a list label are an unrecognised item — a split
   correction, not an ownership choice (2 base disputes); an inserted item after the leaf moves
   the list end, which the engine already re-splits.
6. *Cross-version consistency* as a **check only**: if two versions with identical words in the
   same structural position have disjoint admissible sets, refuse; never use one version to choose
   for another.

Rejected: grammatical continuation heuristics (not independent of the dispute), anything from the
ledger in modes A/B, and any rule that prefers the interpretation that applies more events.

**Lean first.** Extend `formal/lifecycle` before any C change:
- `admissible`, `consensus` over `resolves` (the existing `Frag`/`ownText`/`fullText` model);
- `consensus_sound`: if the true resolution is admissible (each constraint sound for it) and S
  agrees on p, the determined value equals the true one (generalises `ownership_sound`);
- `consensus_monotone`: adding a sound constraint never changes a determined value and never
  un-determines p;
- `empty_refuses`: S = ∅ gives a typed refusal, no value;
- `consensus_local`: for disjoint components, per-component consensus equals consensus over the
  product (no global enumeration);
- `event_consensus`: an event read under every admissible interpretation applies iff all agree on
  its writes, and is then sound;
- correspondence tables for the C implementation and C mutants that must be rejected: pick the
  first interpretation; accept on non-empty S without agreement; treat empty S as agreement; apply
  a constraint without its calibration; exceed the bound silently.

**Expected effect (ceiling, not a forecast).** Ownership closure: A changed +18 at the cutoff
(48.0 %), C +53 (70.6 %); over the grid A +110, C +407. The constraints above can only reach
components where they apply; the 15 components with no constraint beyond the hierarchy stay
disputed.
