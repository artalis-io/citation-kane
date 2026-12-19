# A3 Phase 2.2: integration of the five workstream branches (receipt)

Status: **experimental, development.** Dated 2026-12-19. Branch `feat/a3-p22-integration`, from
db16743. No truth was read: no reader answers, no scores, no `eval/a3/p21/eval*`. The ledger
reaches mode C only, as before; ledger v2 is read once more, as in the ownership breakdown, only
to define the registered changed-provision population for the dimension tables (§ 6.3). Data
(outside Git): `eval/a3/p22/runs/`.

## 1. Merges

Five signed `--no-ff` merges, in order, each reading the branch's receipt first (the fifth,
conservation, was added during the integration):

| # | Merge commit | Branch (head) | Receipt | Conflicts |
| ---: | --- | --- | --- | --- |
| 1 | b37f7e1 | fix/a3-p22-commencement (4682481) | `docs/a3/mt-p22-comm.md` | none (the base was db16743) |
| 2 | ef5d3f6 | fix/a3-p22-mth (d548322) | `docs/a3/mt-p22-mth.md` | Lifecycle.lean, checks.json, driver.c, source-map.json, amend_apply.c, apply_mutants.py |
| 3 | d2e263d | fix/a3-p22-ownership (be0bfba) | `docs/a3/mt-p22-own.md`, `mt-p22-own-breakdown.md` | Lifecycle.lean, checks.json, source-map.json |
| 4 | e96f574 | fix/a3-p22-chapter (7d04ab1) | `docs/a3/mt-p22-chapter.md` | Makefile, Lifecycle.lean, checks.json, driver.c, source-map.json, apply.c, apply_mutants.py, mt_reconstruct_auto.py |
| – | 617563e | integration commit | this receipt § 7 | `tools/mt_mth_inventory.py --postponed pre` (default unchanged) |
| – | 02dee5b | integration commit | § 9 | CI: the A3 mutants in twelve shards |
| 5 | 3df6181 | fix/a3-p22-conservation (2ce3d20; from 7d04ab1, its three commits) | `docs/a3/mt-p22-conservation.md` | none (tools and tests only; no C, no Lean) |
| – | 292234d | integration commit | § 5.5 | conservation check: inventory-inert events (interaction) |
| – | 6042ad4, 4518786, 47c1179 | integration commits | § 2.4, § 10 | the coordinator's decisions; commencement controls, held-commencement mutant, inventory admissibility, check tools |
| 6 | 3d5baf0 | fix/a3-p22-conservation (9b0f27f; follow-up) | `docs/a3/mt-p22-conservation.md` | none (tools, tests, docs) |
| – | 56e9e69 | integration commit | § 9 | CI scheduling only: concurrency per branch, formal max-parallel 4, time limits on every job |

`src/apply/apply.{c,h}`, `test/test_apply.c` and `LifecycleDefs.lean` merged textually in merges
2 and 3 but were reviewed for meaning, not taken as merged.

### 1.1 Resolutions

Every resolution keeps both sides; none picks one.

- **Lean, checks.json, apply_mutants.py**: unions. Every theorem, `axiom_free` entry and C mutant
  of every branch is present (checked mechanically against each branch's checks.json and
  apply_mutants list: nothing missing).
- **Re-anchored mutant**: `commencement-boundary-exclusive` (checks.json and apply_mutants)
  matched the schedule line `if (ev_date(&ev[i]) <= date)`, which the inventory changed to
  `if (!ev[i].inert && ev_date(&ev[i]) <= date)`; it now mutates the merged line (still rejected
  in comTable0, § 4).
- **LifecycleDefs**: `opOfCode 7` is `.commence []` (the commencement's exceptions).
- **driver.c**: an `L_ev` carries both the exceptions and the inventory; every table generator of
  every branch kept, plus the integration tables (§ 2).
- **LifecycleData.lean** regenerated from the merged C after each merge with the existing driver,
  never hand-merged: after merge 2 `invRows` changed (each unit's report now carries `wd`); after
  merge 3 the export was byte-identical (no row reads the reference word "rész"); after merge 4
  `memRows1` changed (`wd`). New tables `invComRows` (336) and `invHistRows` (28).
- **apply.c (merge 4)**: the inventory gate and historical membership's `made_at` sit side by
  side; `cik_ap_prepare` runs the gate first, then `made_at`, so a held event without timing
  counts from its promulgation in both.
- **mt_reconstruct_auto.py**: `--commencement` with `--supplement` and `--guard`; both manifests'
  sections kept. The supplement's records also reach the commencement reader's candidate filter
  (no 298. § record among them: no effect).
- **test/amend_apply.c**: the event format documents `except`, `force_only` and `inventory`.
- **Makefile**: both self-tests (consensus, structural extraction).
- **Source map**: `apply.c` and `split.c` hashes recorded with `tools/formal.py --review` after
  review of each change.

## 2. Interactions, proved

Each interaction found while merging is resolved model first: the Lean statement, then the C,
then a correspondence table exported from the merged C and a C mutant the table rejects.

### 2.1 Commencement × inventory gate (merge 2)

**Found:** the model's gate `prepI` holds an event with `co := false`; the driver gives the C
`co` as both `content_only` and `force_only`, but `cik_ap_inv_apply` cleared only
`content_only`. A held COMMENCE of unresolved date would have kept the date-only doubt in the C
(`markF`: wording kept) and lost it in the model (`markK`: wording dropped). The C is changed to
the model: a held commencement's doubt is operation-level. This is the sound direction: the
inventory did not establish the operation, target or payload, so "only the date is doubtful"
does not hold.

| Theorem | Statement |
| --- | --- |
| `invComTable` | 336 rows exported from the merged C: the general commencement dated or of unresolved date (date-only doubt), with no exception or § 2 excepted, through the inventory (none, transitional, commencement instruction, unclassified; all four components or the timing missing), then none or a pre-commencement change of the excepted § 2 with all four components or without timing; days 1, 2, 3, 5 (axiom-free) |
| `gate_hold_not_force` | a held event is never a date-only commencement (`foEv` false) |
| `gate_apply_keeps` | an applied event passes unchanged (exceptions, date-only doubt, date) |
| `gate_keeps_exceptions` | the gate never changes a commencement's exceptions |
| `force_needs_evidence` | an inventoried event still date-only after the gate is of the amendment or commencement class with all four components |
| `dims_sound_inv` | the three dimensions (existence, wording, entry into force) stay sound through the gate (`runI`), from `dims_sound` |
| `witness_inventory_commence` | non-vacuity (axiom-free): inventoried general commencement = plain; date-only doubt kept as commencement instruction (wording known), lost when unclassified, nothing commenced when transitional; a pre-commencement change of the excepted § 2 applies (awaiting, new wording) and without timing is held `[held, time]`; a change inside the unresolved reach is `input` and leaves it wholly uncertain; a transitional repeal leaves § 2 determined |

Already general and carried over: `inert_unchanged` (an inert event anywhere, including under an
unresolved commencement, leaves the run unchanged), `gate_keeps_event`, `missing_time_unresolved`.

C mutant `held-commencement-keeps-force-only` (drop `e->force_only = false` on hold): rejected in
`invComTable` (local, 963 s); also in apply_mutants against a new test_apply case (an inventoried
date-only commencement of § 2 as commencement instruction / unclassified / transitional).

New hypothesis: none in the existing theorems. `dims_sound_inv` assumes the concrete base equals
the engine's (`heq`), as `dims_sound` does with no ownership input.

### 2.2 Consensus × the dimensions (merge 3)

With per-section commencement a state line also carries `wording_determined`, `in_force` and
`in_force_determined`. The consensus tool compared only the registered fields and copied the
first admissible replay's line, so it could have reported a dimension one replay leaves
undetermined or gives otherwise. **Change**: `tools/mt_p22_consensus.py` KEYS include the three
dimensions (agreement on more fields can only narrow). Theorem `consensus_replay_dims_sound`: a
wording, or an entry into force, that every admissible replay determines and agrees on is the
truth's when the truth resolves one replay (from `dims_sound` and `own_text_sound`; no new
hypothesis beyond `consensus_replay_sound`'s). Self-test: 4/4 planted mutants still rejected. On
the corpus the change determines exactly what the ownership branch's consensus did (§ 5.2).

### 2.3 Historical membership × inventory × commencement (merge 4)

**Found (1):** `made_at` (a unit can exist from the earliest insertion that can create it) read
every event, the inert ones too; the model's `mayExist` reads the run's events, which are the
gated ones (`invPrep`). An inert insertion would have made a possible member in the C (end
refused) and none in the model (end applied). The C now skips inert events in `made_at`.

**Found (2):** `trEv` nested an event's target with the layout but not a commencement's
exceptions, while the C's exceptions are flat addresses: under a container layout the model
ignored an exception the C honours. `trEv` now nests the exceptions. An exception naming a
container would mean different things (C: the heading only; nested model: its members); the C
now refuses such an event (`cik_ap_prepare`, INVALID_ARGUMENT) rather than guess. The regime
reader produces section exceptions only (§§ 53, 115–131, 133, 148–152).

| Theorem | Statement |
| --- | --- |
| `invHistTable` | 28 rows exported from the merged C (14 cases, days 2 and 6): an insertion before a chapter's repeal read as transitional (inert: end applies), as amendment with all four (possible member: refused), without timing promulgated after / before the end (applied / refused), unclassified (held, timing kept: refused); the end itself as repeal with all four (applied), as amendment (held: members covered), transitional (inert), without timing (held, unresolved: members covered); members awaiting commencement (§ 2 excepted) ended (never commenced) and § 2's own later commencement changing nothing; an end under an unresolved commencement of the act (members ended, wording known, entry into force unknown), with § 2 excepted; a held pre-commencement change of § 2 before the end (axiom-free) |
| `inert_creates_nothing` | an inert event changes no end's possible members (`possD`) |
| `inert_trEv_unchanged` | the whole translated run is the run without the inert event |

C mutant `inert-insertion-creates-member` (made_at reads inert events): in checks.json
(invHistTable) and apply_mutants (test_apply: an inert insertion before a chapter repeal; the
container-exception refusal is a test_apply case too).

The interactions the coordinator named, "a held or inert inventory event under an unresolved
commencement" and "a container end on members awaiting commencement or inventory-held", are rows
of `invComTable` and `invHistTable` and cases of the two witnesses; "the gate's events carrying
the new wd/in_force dimensions" is `dims_sound_inv` plus the `wd` field every exported row now
carries.

### 2.4 The integration's C changes (acknowledged by the coordinator)

Each follows the model and narrows behaviour; none widens what the engine determines.

| C change (`src/apply/apply.c`) | Model | Theorem / table | C mutant (rejected) |
| --- | --- | --- | --- |
| `cik_ap_inv_apply`: a held event loses `force_only` with `content_only` | `prepI` clears `co` | `invComTable`, `gate_hold_not_force`, `witness_inventory_commence` | `held-commencement-keeps-force-only` (formal: invComTable; apply_mutants with a test_apply case) |
| `cik_ap_prepare`: `made_at` skips inert events | `mayExist` reads `invPrep` | `invHistTable`, `inert_creates_nothing`, `inert_trEv_unchanged` | `inert-insertion-creates-member` (formal: invHistTable; apply_mutants with a test_apply case) |
| `cik_ap_prepare`: a commencement exception naming a container is refused (INVALID_ARGUMENT) | `trEv` nests exceptions; a container exception is not modelled | – (a refusal outside the model's domain; no exported row has one) | `a commencement exception naming a container accepted` (apply_mutants, against the test_apply case) |

## 3. Theorem and mutant union

| | db16743 | +commencement | +mth | +ownership | +chapter | integration | total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| theorems (checks.json) | 79 | +23 | +12 | +9 | +10 | +11 | **144** (147 with § 10) |
| axiom-free | 32 | +6 | +3 | 0 | +2 | +3 | **46** |
| C mutants (formal) | 28 | +9 | +8 | 0 | +7 | +2 | **54** (55 with § 10) |
| apply_mutants | 65 | | | | | | **87** (88 with § 10; all rejected) |

Integration theorems (11): `invComTable`, `gate_hold_not_force`, `gate_apply_keeps`,
`gate_keeps_exceptions`, `force_needs_evidence`, `dims_sound_inv`, `witness_inventory_commence`,
`consensus_replay_dims_sound`, `invHistTable`, `inert_creates_nothing`, `inert_trEv_unchanged`.
Integration mutants (2 formal, 3 apply_mutants): `held-commencement-keeps-force-only`,
`inert-insertion-creates-member`; apply_mutants also `a commencement exception naming a container
accepted`.
Mutants per table: comTable0 8, oneTable0 7, memTable1 7, ownTable0 6, gateTable 5, typTable0 4,
memTable0 3, invTable 3, twoTable0 2, typTable1 2, one each for twoTable1–4, oneTable1,
invComTable, invHistTable. `tools/test_formal_shards.py`: 54 mutants over 8 shards, each once.

## 4. Formal results (local, macOS arm64, Lean 4.19.0, shared lock, RSS cap 6 GB)

| Tree | Check | Result |
| --- | --- | --- |
| b37f7e1 (merge 1) | tree identical to 4682481, whose receipt records the run | – |
| ef5d3f6 (merge 2) | `formal.py --area lifecycle --no-mutants` | pass: Defs, Data (regenerated = C export), Lifecycle.lean 927 s (peak 2.3 GB), axioms, differential 100,000 cases 0 disagreements |
| ef5d3f6 | mutants 31/46 `commencement-boundary-exclusive` (re-anchored), 46/46 `held-commencement-keeps-force-only` (new) | rejected in comTable0 (499 s), in invComTable (963 s) |
| ef5d3f6 | `formal.py --area destructive` (Phase 0b) | pass, all 7 mutants rejected |
| d2e263d (merge 3) | `--no-mutants` | pass: Lifecycle.lean 1,507 s, axioms, differential 0 disagreements |
| 617563e (merge 4 + tool option) | `--no-mutants` | pass: Lifecycle.lean 1,244 s (peak 2.2 GB), axioms (46 axiom-free), differential 0 disagreements |
| 617563e | mutant 54/54 `inert-insertion-creates-member` (new) | rejected in invHistTable (1,187 s) |
| 4518786 (§ 10 controls) | `--no-mutants` (Lifecycle.lean 1,197 s, axioms, differential); mutant 55/55 `held-commencement-content-only-keeps-lifecycle` | pass; rejected in comTable0 (1,079 s) |
| 3df6181, 292234d (merge 5, conservation tool) | no C, Lean or source-map change (tools and tests only); `make check` incl. the conservation self-test with the new inert case, the guard cases and the regression fixture | pass |
| 617563e | `make check` (apply_mutants 86/86, test_formal_shards, consensus self-test 4/4, structural self-test 18, test_mth_inventory), `make lint`, `make abi-check`, `make abbrev-check`, `make CC=gcc-14 BUILD=build/gcc14` | all pass |

The integration theorems were first checked against the compiled merge-2 model in scratch files,
then in the files themselves. The other 51 C mutants run in CI's shards (§ 9): they were rejected
on their branches, and their tables were regenerated here.

## 5. Runs and census

Runner `eval/a3/p22/runs/p22_runs.py` (copied from `p21/runs/p21_runs.py`, which is unchanged;
INT = this worktree; it refuses a dirty tree and builds `amend-apply`). Every run at engine commit
617563e except `p22int-guardpartial` (292234d). Merge 5 changes the A/B driver (the guard by
attribution); every A/B plain configuration was rerun at 3df6181 (`runs/recheck/`): events, every
state file and the engine binary are byte-identical, so the 617563e runs stand for the merged
tree (C's driver is unchanged). Each run uses the corrected base split by the merged engine and
the 48 dates of `p21/runs/dates.txt`; each `run-manifest.json` has the engine commit and tree, binary, base, driver, inputs (records
or ledger, supplement), inventory, consensus, events, census and every state file's SHA-256.
Censuses: `p22_census.py` (every registered field; transitions; determined value changes; the
entry-into-force dimension; the scope census's silent count; every unit-date with its address),
written by `p22_report.py` to `census/*.json` and `CENSUS.json`; dimensions `p22_dims.py` →
`DIMS.json`.

Supplements: `a3_structural.py records` against the Phase 0b records (A) and the B+0b records
(B) give the same single record as the chapter workstream's (byte-identical), and the census with
it: 326 Mt. instructions, 325 covered by records, 1 by the supplement, **0 uncovered** (without
it: 1, TV/2016/49 § 10 b).

| Config | Inputs | Events | Events SHA-256 | Manifest SHA-256 |
| --- | --- | ---: | --- | --- |
| p22int-control-A / B / C | int-all's | 343 / 343 / 382 | `8085d82a…` / `ff653745…` / `04ba195a…` (= int-all's) | `7a6dda03…` / `a76d186c…` / `4c0f225f…` |
| p22int-noconsensus-A / B / C | everything but consensus | 345 / 345 / 383 | `c0a6e14f…` / `80358bcf…` / `1c566e85…` | `8cf7e7c0…` / `7f8154a3…` / `38198499…` |
| p22int-A / B / C | everything | as above | as above | `ebed56ba…` / `b49293e1…` / `1a79c134…` |
| p22int-noguard-A / B | p22int without `--guard` | 345 | `c0a6e14f…` / `80358bcf…` | `a3274ca2…` / `b848b1c6…` |
| p22int-guardonly-A / B | p22int without `--supplement` | 345 | `91ae4493…` / `c37116a9…` | `7f12819d…` / `36f3ba6e…` |
| p22int-mthpre-A / B / C | p22int + `--postponed pre` | 345 / 345 / 383 | `e2d35136…` / `95c97ac0…` / `36093ceb…` | `78d36845…` / `25805e1e…` / `cfd80fc6…` |
| p22int-guardpartial-plain-A / B | noconsensus + `--guard-partial` (3df6181 / 292234d) | 369 | `57f2bf17…` / `b40f8b1d…` | `cdb51d37…` / `bffe4d1e…` |

`p22int-{m}`: `--commencement sections`; the Mth. inventory (`mt_mth_inventory.py`); Phase 0b (A:
`eval/a3/phase0b/run/records.jsonl`, B: `eval/a3/p22/mth/corpus-B-phase0b/run/records.jsonl`; C has no
record input); the split correction (engine); A/B: `--supplement` and `--guard`; consensus by
replay over the plain run. C takes neither `--supplement` nor `--guard`: both read the automatic
path's records (chapter receipt § 2.3–2.4).

### 5.1 Control

`p22int-control-{m}` reproduces `int-all-{m}`'s events byte for byte. Its states differ by
exactly the two engine corrections the merge brings, and by nothing else (checked by comparing
the control with each branch's single-correction run):

| Mode | vs int-all | = split correction (vs `own/split-{m}`: 0 left) | = container marking (vs `chapter/engine-{m}`, `chapter/C`: 0 left) |
| --- | --- | --- | --- |
| A, B | 188 unit-dates (6 units) undetermined → determined, 136 new unit-dates (4 units), 670 (19) determined → undetermined, 210 (14) absent units now reported; 0 determined values changed | 88. § (1) a), 109. § (2) b), 109. §, 109. § (2), 109. § (3) b), 61. § (4) c); new 88. § (1) b), 109. § (2) c), 109. § (3) c), 61. § (4) d) | the 19 members of `alcim:5`, `alcim:76` held title changes; 14 absent universe units the held events now cover; 25 unit-dates of § 10 (5) from 2019-04-26 (in force → absent, undetermined: its insertion now `input`) |
| C | 188 (6), 136 (4), 330 (12), 210 (14); 0 | same | the 12 units of the chapter receipt |

### 5.2 Census against int-all (unit-dates over 48 dates; units in brackets)

| Config | undet → det | det → undet | determined value changed | in-force changed | appeared / disappeared | silent (scope) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| control-A, -B | 188 (6) | 670 (19) | 0 | 25 (1) | 346 / 0 | 0 |
| noconsensus-A, -B | 9,055 (231) | 677 (26) | 1,574 (164) | 4,682 (255) | 346 / 443 | 0 |
| **p22int-A, -B** | **9,203 (239)** | **677 (26)** | **1,574 (164)** | **4,815 (261)** | 346 / 443 | **0** |
| noguard-A, -B | 9,203 (239) | 677 (26) | 1,574 (164) | 4,815 (261) | 346 / 443 | 0 |
| guardonly-A, -B | 3,168 (219) | 49,399 (1,685) | 117 (117) | 5,295 (336) | 2,141 / 258 | 0 |
| mthpre-A, -B | 9,387 (243) | 670 (19) | 1,574 (164) | 4,815 (261) | 346 / 443 | 0 |
| control-C | 188 (6) | 330 (12) | 0 | 0 | 346 / 0 | 0 |
| noconsensus-C | 188 (6) | 330 (12) | 123 (123) | 126 (126) | 346 / 0 | 0 |
| **p22int-C** | **328 (13)** | **330 (12)** | **123 (123)** | **259 (132)** | 346 / 0 | **0** |
| mthpre-C | = p22int-C | | | | | |

B equals A in every count (as on every branch). **Determined value changes, all explained**
(`census/int-all-*__p22int-*.json`, every address and date):
- 1,457 unit-dates (47 units) in force → repealed from 2016-09-01: TV/2016/49 § 10 b), chapter
  XVII (`fejezet:XVII`, `alcím:101`, §§ 223–226, § 227 (1) a), c), d), (2), (2) a)–b), (4), (4)
  a)–c)), the chapter receipt's repair (A/B only; C already had it from the ledger);
- 117 (A/B) / 123 (C) unit-dates in force → awaiting on 2012-07-01: §§ 53, 115–131, 133, 148–152
  (126 units; the other 9 in A/B and 3 in C are among them but undetermined, below).
No other determined unit changes value in any configuration.

### 5.3 Each branch's effect reproduces in the merged runs

| Effect (A; B identical) | Branch run vs int-all | In p22int-A vs int-all |
| --- | --- | --- |
| commencement: unit-dates in force → awaiting on 2012-07-01 | 126 (117 determined) | 126 (117 determined; undetermined: §§ 53, 53 (2), 122, 122 (2), 126, 126 (2) held Mth. changes, § 115 (2) g), § 123 (5) c), § 129 (1) c)) |
| inventory: units newly determined | 225 units, 8,867 unit-dates; 7 to uncertainty; 443 absent unit-dates gone | all 8,867 present (0 missing); the same 7; the same 443 |
| split correction | 188 + 136 new | same |
| consensus | 148 unit-dates (299. § n)–s), 146. §, 115. §; 109. § decided by the split) | 148, the same units and dates (p22int vs noconsensus) |
| structural repeal | 47 units / 1,457 determined repealed; 6 § 227 units repealed undetermined | 47 / 1,457 the same; § 227 see below |
| container marking | 19 units / 670 | the same 19 / 670 |

C: commencement 126 (123 determined), split 188 + 136, consensus 140 (299. § n)–s), 146. §),
container 12 / 330; the inventory changes nothing in C, as on its branch.

**Interaction effects.** Every count is additive: undet → det 9,203 = 8,867 (inventory) + 188
(split) + 148 (consensus); det → undet 677 = 7 + 670; value changes 1,574 = 117 + 1,457; in-force
changes 4,815 = 126 + 2,888 + 133 + 1,668; in C 328 = 188 + 140, 259 = 126 + 133. One interaction
changes values beyond any single branch: **§ 227, (1), (1) b), (3), (3) a)** — undetermined in force
in int-all, determined in force from 2012-07-01 by the inventory (its re-enactments resolve their
ownership), repealed and undetermined from 2016-09-01 by the structural repeal alone — are in
p22int determined **repealed** from 2016-09-01 (5 units × 31 dates = 155 unit-dates, counted in the
inventory's 8,867). Only § 227 (3) b) stays undetermined. The chapter receipt's "6 more § 227
units repealed but undetermined" is therefore 1 in the cumulative run. Commencement × inventory:
the Mth. changes of §§ 53 (2), 122 (2), 126 (2) are held without timing (withheld), so those 6
units are undetermined on 2012-07-01 although commencement made them awaiting (§ 7 removes 4).

### 5.4 The guard (A/B)

- **Collateral cost of the guard in p22int: zero.** With the supplement the guard finds 0
  uncovered instructions, so `p22int-noguard-{A,B}`'s events are byte-identical to `p22int`'s and
  every state file is identical (0 unit-dates differ).
- **Failure path** (`p22int-guardonly`, no supplement): the uncovered TV/2016/49 § 10 b) becomes an
  UNKNOWN on the act from 2016-09-01: against p22int, 54,819 unit-dates (1,886 units) determined →
  undetermined, 0 the other way; determination at every date from 2016-09-01 is 0 (cutoff 0 / 1,567
  registered units). Before 2016-09-01 nothing differs. Sound and deliberately expensive, as the
  chapter receipt describes; the container uncertainty propagation stays conservative.
- **`--guard-partial`** (`p22int-guardpartial-plain-{A,B}`, extra; the consensus replay was
  stopped after 45 minutes: under a whole-act UNKNOWN every replay carries the same hold, so it
  cannot add a determination): 24 instructions guarded (the conservation branch had 23).
  Determination is **zero from 2012-06-30**, not from 2013-07-31 as on the conservation branch:
  against p22int-noconsensus 83,080 unit-dates (2,007 units) determined → undetermined; at the
  cutoff 0 of 1,567, changed 0 of 598; over the grid only 2012-01-06 keeps any (1,429).
  **Interaction:** the 24th instruction is TV/2012/86 § 15 (1). Phase 0b refuses its two records,
  which makes the instruction partial under `--guard-partial` (on the conservation branch the
  frozen records were certain, so it was covered). Its guard UNKNOWN (instrument TV/2012/86) then
  passes through the Mth. inventory, which has no provision for a guard event and classes it
  `unclassified`: held, and without established timing its time is removed (the gate), so it
  counts from the Mth.'s promulgation (2012-06-28) instead of the pipeline's 2012-07-01. Both
  layers are sound (they only widen uncertainty), but `--guard-partial` turns a provision the
  inventory shows changes no Mt. text (transitional) into a whole-act hold. Not in the main
  configurations.

### 5.5 Conservation (merge 5) and TV/2012/86 § 15 (1)

`tools/a3_conservation.py check` (records, supplement, index, run; `p22/runs/conservation/`) on
every A/B configuration. **Interaction found:** in the integration the Mth. inventory classes
TV/2012/86 § 15 (1) as transitional, so its two REPEAL events are inert: never scheduled
(`cik_ap_inv_gate`; `nondestructive_class_inert`), their units determined. The check, which does
not know the inventory, called that a silent hold and failed p22int-A/B (3 unaccounted: the two
records and the instruction). It now gives an inventory-inert event the fate `inert` and an
instruction whose covering records are all inert the fate `inert` (292234d; self-test: any other
unapplied event on a determined unit stays unaccounted).

| Config (A; B identical) | Unaccounted | Result | Fates (records; instructions) |
| --- | ---: | --- | --- |
| **p22int** | 0 | **pass** | applied 228, held 111, inert 2, supplement applied 1, refused record superseded 1; covered 324, inert 1 |
| **p22int-noconsensus** | 0 | **pass** | applied 221, held 118, inert 2, supplement 1, superseded 1; covered 324, inert 1 |
| p22int-noguard | 0 | pass | as p22int |
| p22int-mthpre | 0 | pass | applied 230, held 109, inert 2, supplement 1, superseded 1; covered 324, inert 1 |
| p22int-guardonly | 0 | pass | applied 104, held 235, inert 2, refused record guarded 1; covered 323, guarded 1, inert 1 |
| p22int-guardpartial (plain) | 0 | pass | held 339, inert 2, supplement held 1, superseded 1; covered 301, guarded 24 |
| p22int-control (int-all's inputs) | 2 | fail (expected) | exactly the Phase 2.1 defect: TV/2016/49 § 10 b)'s refused record and its instruction, neither guarded nor superseded (the conservation receipt's `plain`) |

The census is 325 instructions with the merged guard (324 covered + § 15 (1)).

**TV/2012/86 § 15 (1)** (the two false repeals of Mt. § 276 (2)–(3)), in p22int-A and -B:

| Record (Phase 0b / B+0b records) | Event | Phase 0b | Inventory gate | Engine |
| --- | --- | --- | --- | --- |
| `1d76350d…`, REPEAL § 276 (2) | `1d76350d…` | refused (`verify_carrier`: the destructive verb's subject is not the Mt. unit), event held `held:refused` | class `transitional` (15. § (1): every Mt. designation a criterion, "alapján"), **inert** | never scheduled (`2 inert` in every engine log) |
| `c03b9af1…`, REPEAL § 276 (3) | `c03b9af1…` | same | same | same |

Both layers act independently: either alone keeps the repeals out (Phase 0b makes them uncertain,
the gate removes them). With 85. § (39) applied, § 276 (2), (3) are determined in force with its
text in p22int (the Mth. receipt's § 4.2). In the frozen inputs (control) the two records are
certain and held behind another event.

### 5.6 End-to-end regression: TV/2012/86 § 15 (1)

`tools/a3_p22_regress_15_1.py` (new; needs the run data, so it is a recorded tool run, not part of
`make check`): `--engine build/amend-apply --dates p21/runs/dates.txt --run p22int-A --run p22int-B
--run p22int-C --out eval/a3/p22/runs/regress/15-1.json`: **pass**.

| Case (A and B identical) | § 15 (1) events applied | Stopped by | § 276 (2), (3) at 2026-12-31 |
| --- | --- | --- | --- |
| as run (p22int) | none, at every date | Phase 0b and the inventory gate | in force, determined (85. § (39)'s text) |
| others certain: every other event on § 276 made certain (the 85. § (39) re-enactment `ac02cc85…`, already certain through the inventory; the held H/2023/AB/22 annulment of § 276 (8) `2be6b663…`) | none | Phase 0b and the inventory gate | in force, determined |
| … and the § 15 (1) events made certain (Phase 0b removed) | none | **the inventory gate** (transitional: inert) | in force, determined |
| … and their inventory removed (gate removed, Phase 0b kept) | none | **Phase 0b** (`verify_carrier`: refused, held) | not applied (held) |
| … both removed (non-vacuity) | both (`1d76350d…` § 276 (2), `c03b9af1…` § 276 (3)) | – | repealed |
| mode C (p22int-C) | there is no § 15 (1) event (the ledger has no operation there) | – | – |

Each mechanism alone keeps both repeals from application. `make check` covers each one
synthetically on the same text: the Phase 0b regression class (`test/regress/a3-phase0b-destructive.json`,
the 2012-080 § 15 (1) record with "Mt. 276. § (2)–(3) is its criterion"), `test_mth_inventory`
(a criterion before a destructive verb is transitional; its certain REPEAL of § 276 (2) is inert)
and `test_apply` (a certain transitional repeal is inert, the unit stays in force).

## 6. Three dimensions, all provisions and changed provisions

Population (`p22_dims.py`): the registered measure's (the Phase 2 universe's units present at a
grid date, a determined dead unit excluded; a title unit by `own_determined`); "changed": a dated
ledger v2 operation effective by the date on the unit, an ancestor or, for an inserted unit, a
descendant, exactly as `tools/mt_phase2_score.py` and the ownership breakdown define it (ledger v2
read for this population only, SHA-256 checked; it never reaches an engine). Columns: n; registered
(the registered determination); **wording** (`wording_determined`: the unit's own text, title and
liveness); **lifecycle** (`in_force_determined`: entry into force); **existence**
(`existence_determined`). Phase 2.1 runs have no wording or lifecycle field ("–"). Counts, not
scores: no truth was read.

At the cutoff grid date (2026-12-31):

| Run | all: n | reg. | wording | lifecycle | existence | changed: n | reg. | wording | lifecycle | existence |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| int-all-A (= B) | 1,529 | 1,195 | – | – | 1,232 | 560 | 251 | – | – | 263 |
| control-A (= B) | 1,528 | 1,184 | 1,168 | 1,219 | 1,219 | 559 | 239 | 223 | 250 | 250 |
| noconsensus-A (= B) | 1,478 | 1,244 | 1,219 | 1,294 | 1,294 | 510 | 300 | 275 | 326 | 326 |
| **p22int-A (= B)** | 1,478 | **1,250** | **1,225** | **1,300** | **1,300** | 510 | **306** | **281** | **332** | **332** |
| noguard-A (= B) | = p22int-A | | | | | | | | | |
| guardonly-A (= B) | 1,567 | 0 | 0 | 0 | 0 | 598 | 0 | 0 | 0 | 0 |
| mthpre-A (= B) | 1,478 | 1,252 | 1,227 | 1,302 | 1,302 | 510 | 308 | 283 | 334 | 334 |
| guardpartial-plain-A (= B) | 1,567 | 0 | 0 | 0 | 0 | 598 | 0 | 0 | 0 | 0 |
| int-all-C | 1,482 | 1,253 | – | – | 1,310 | 514 | 310 | – | – | 342 |
| control-C | 1,481 | 1,249 | 1,225 | 1,304 | 1,304 | 513 | 305 | 281 | 336 | 336 |
| noconsensus-C | 1,481 | 1,249 | 1,225 | 1,304 | 1,304 | 513 | 305 | 281 | 336 | 336 |
| **p22int-C** (= mthpre-C) | 1,481 | **1,255** | **1,231** | **1,310** | **1,310** | 513 | **311** | **287** | **342** | **342** |

Summed over the 12 grid dates:

| Run | all: n | reg. | wording | lifecycle | existence | changed: n | reg. | wording | lifecycle | existence |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| int-all-A | 18,121 | 14,792 | – | – | 15,236 | 4,652 | 1,676 | – | – | 1,767 |
| control-A | 18,114 | 14,709 | 14,594 | 15,129 | 15,129 | 4,645 | 1,576 | 1,461 | 1,660 | 1,660 |
| noconsensus-A | 17,688 | 15,610 | 15,395 | 16,188 | 16,188 | 4,226 | 2,484 | 2,269 | 2,726 | 2,726 |
| **p22int-A** | 17,688 | **15,642** | **15,427** | **16,220** | **16,220** | 4,226 | **2,516** | **2,301** | **2,758** | **2,758** |
| guardonly-A | 18,359 | 6,864 | 6,807 | 7,087 | 7,087 | 4,806 | 645 | 588 | 711 | 711 |
| mthpre-A | 17,688 | 15,664 | 15,449 | 16,242 | 16,242 | 4,226 | 2,538 | 2,323 | 2,780 | 2,780 |
| guardpartial-plain-A | 18,704 | 1,429 | 1,429 | 1,467 | 1,467 | 4,912 | 0 | 0 | 0 | 0 |
| int-all-C | 17,635 | 15,847 | – | – | 16,505 | 4,173 | 2,738 | – | – | 3,043 |
| control-C | 17,628 | 15,814 | 15,595 | 16,448 | 16,448 | 4,166 | 2,688 | 2,469 | 2,986 | 2,986 |
| **p22int-C** | 17,628 | **15,846** | **15,627** | **16,480** | **16,480** | 4,166 | **2,720** | **2,501** | **3,018** | **3,018** |

Reading: n falls in A/B (1,529 → 1,478) because the 47 chapter XVII units and the 443 absent
unit-dates become determined dead and leave the population. **Lifecycle equals existence in every
run**: on the corpus the commencement regime is established (no unresolved `force_only`
commencement, `fsticky` empty), so entry into force is known exactly where the lifecycle is. Wording
is below registered by 16–25 units: the registered measure counts a unit whose full text is
determined although its own wording is a possible owner of disputed closing words inside it
(`cik_ap_full_det`); `wording_determined` is the unit's own wording, which stays open there.

## 6a. Five results, four properties

The four properties are defined in [`docs/a3/properties.md`](properties.md): **conservation**
(nothing discovered disappears silently), **completeness** (everything relevant was discovered),
**correctness** (each discovered operation was interpreted correctly) and **sound reconstruction**
(every determined historical state is justified by sufficient evidence). They are reported
separately; none stands in for another.

| Result | p22int-A, -B | p22int-C | Property |
| --- | --- | --- | --- |
| 1. Record conservation (`a3_conservation.py check`) | **pass**, 0 unaccounted: 228 applied, 111 held, 2 inert (§ 15 (1)), 1 supplementary applied, 1 refused record superseded; 67,501 (A) / 67,782 (B) irrelevant with reasons, 4 own | not applicable (the check reads the automatic path's records; C's operations are the ledger's) | conservation |
| 2. Instruction completeness (census coverage) | 325 Mt. instructions recognised: 324 covered by records, 1 inert (§ 15 (1)), 0 guarded, 0 uncovered; the independent scan finds no unrecognised amending instruction of an act and one decision form (H/2023/AB/8, no text effect) | the ledger's 382 operations (completeness of the ledger is its own adjudication) | completeness |
| 3. Target correctness | what can be shown without truth: every applied event passed the verifier and the engine's preconditions; Phase 0b refuses destructive records whose verb's subject is not the Mt. unit (2 here); the Mth. inventory establishes operation, target and payload for all 47 Mth. changes and timing for 44, each matched against the records (37 events become certain; 0 contradictions with the ledger in C); the structural extraction agrees with the pipeline on 50 of 71 container repeals (no disagreement on a unit both read); the ledger reconciliation (report only) finds one census instruction with no ledger operation, § 15 (1), which the corrected runs keep out (§ 5.6). **Not established:** whether each bound Mt. unit, text and date is the true one (case d′: a record bound to the wrong unit); the scored evaluation measures it | ledger-adjudicated; the inventory contradicts no ledger operation | correctness |
| 4. Textual determination (wording, cutoff) | 1,225 of 1,478 units (281 of 510 changed); registered 1,250 (306) | 1,231 of 1,481 (287 of 513); registered 1,255 (311) | sound reconstruction (wording dimension) |
| 5. Lifecycle determination (cutoff) and correctness | 1,300 of 1,478 (332 of 510 changed); the regime of entry into force is read from the gazette (§§ 53, 115–131, 133, 148–152 on 2013-01-01) and the commencement receipt's boundary check (day before, of and after every commencement date) has 0 violations; correctness against truth not established | 1,310 of 1,481 (342 of 513) | sound reconstruction (entry-into-force dimension); correctness |

Sound reconstruction itself is the formal result (§ 4): every determined dimension holds in every
completion of the run's uncertainty (`dims_sound`, `dims_sound_inv`, `consensus_replay_dims_sound`,
the correspondence tables), relative to the inputs: an incorrect certain operation would give a
determined but wrong state, which is a correctness failure, not a soundness one.

**No expansion of production semantics.** Beyond the authorised workstream corrections, the
integration changes behaviour only where an interaction required it, and each change narrows or
is opt-in: a held commencement loses its date-only doubt (more uncertainty, § 2.1); an inert event
creates no possible member (follows the model, § 2.3); a commencement exception naming a container
is refused (§ 2.3); the consensus tool agrees on more fields (§ 2.2); the conservation check
accounts inventory-inert events (accounting only, § 5.5); `--postponed pre` is opt-in and off in
every main configuration (§ 7); CI shards (§ 9). The main configurations use no option beyond those
the coordinator listed.

## 7. The Mth. 85. § (3), (9), (10) interaction (`p22int-mthpre-{m}`)

The Mth. workstream withheld the timing of 85. § (3), (9), (10) because their targets (Mt. 53. §
(2), 122. § (2), 126. § (2)) lie in sections 85. § (47) postpones to 2013-01-01, which it did not
apply. With per-section commencement merged the postponement is applied: those sections await
until 2013-01-01. The changes are "… a következő szöveggel lép hatályba" (pre-commencement
REENACTs) and the Mth. itself takes effect on 2012-07-01 (87. § (1); 85. § is not among its
exceptions), so each change sets the wording of an awaiting unit on 2012-07-01, which then enters
into force with it on 2013-01-01.

**Feasible and sound under the wording dimension.** `mt_mth_inventory.py --postponed pre` (new
integration option; default unchanged; self-test added) keeps the timing of such a change when it
is a pre-commencement change whose date (2012-07-01) is before its target's postponed date
(2013-01-01), recording `time_postponed_target`; the engine applies it only if the target awaits
on that date (`precommence_awaiting`; otherwise refused `state`, uncertain). It never claims
entry into force: the units stay `not_yet` until 2013-01-01.

Outcome in A and B: 85. § (3) and (9) become certain (all four components, no other blocker);
(10) stays held (its payload repair). Census of `p22int-mthpre-{A,B}` against `p22int-{A,B}`:
**+191 unit-dates (7 units) undetermined → determined, nothing else**: §§ 53, 53 (2), 122,
122 (2) at all 47 dates from 2012-06-30 (on 2012-07-01 awaiting with the Mth. wording, from
2013-01-01 in force), and the act, § 126, § 126 (2) on 2012-06-30 only (the held changes no longer
count from the Mth.'s promulgation once their date is known). 0 determined values changed, 0
in-force changes, 0 determined → undetermined (the 7 of § 5.3 disappear). Mode C: no state changes
(the ledger already applies these operations on 2012-07-01; with the option the inventory merely
agrees on their time, so the events differ only in that annotation).

It is kept out of `p22int-{m}`. It is the same reading as the commencement receipt's open point
(§ 7 there: pre-commencement changes of excepted sections dated by the general date) and needs the
same decision (§ 8).

## 8. Limits and decisions

1. **Pre-commencement changes of postponed sections** (commencement receipt § 7; § 7 here). Mode C
   (ledger) and `p22int-mthpre` date them on 2012-07-01, the wording of an awaiting unit; A/B in
   `p22int` hold them. Adopting `--postponed pre` in the main A/B configuration needs your
   decision.
2. **Container exceptions of a commencement** are refused by the C (§ 2.3) and not modelled; the
   regime reader produces none.
3. **Guard** stays whole-act; its collateral cost is zero only because the supplement covers the
   one gap. A future uncovered instruction costs all determination from its date (§ 5.4).
4. **Mutant coverage locally**: the three new or re-anchored mutants were run here; all 54 run in
   CI's shards. CI's first run on 617563e had four A3 mutant shards cancelled at the 90-minute job
   limit (seven mutants each); they now run in twelve shards with a 150-minute limit (§ 9).
5. **Decided by the coordinator:** `--guard-partial` is not part of `--guard`; it stays a separate
   measured configuration (`p22int-guardpartial`, § 5.4). `--postponed pre` stays out of the main
   configurations; `p22int-mthpre` goes to the user for review (§ 7). Twelve shards with a 150-minute
   limit are accepted; `tools/test_formal_shards.py` keeps enforcing that every mutant runs exactly
   once.
6. **Residual risk, accepted for now (conservation check × inventory):** the check trusts the
   inventory's `transitional` and `reference` classes (§ 5.5). A misclassified real change would be
   accounted `inert`, not unaccounted. The guard against it is the inventory's exhaustive list of
   every provision with its class and evidence (`inventory.json`, `inventory-table.tsv`) and its
   rule order (Mth. receipt § 7).
7. The four missing gazette issues remain explicit corpus limitations; local determination stays
   separate from corpus completeness. Nothing here was scored.

## 9. CI

| Commit | Run | Result |
| --- | --- | --- |
| 617563e (the four merges, the inventory option) | 50458740825 | cancelled: every build, test, sanitizer and Windows job, `formal (A3)` (proofs), A2c, A2c.5, A2c.6, qualify and A3 mutant shards 2, 4, 7, 8 passed; shards 1, 3, 5, 6 were cancelled at the 90-minute job limit (every mutant they reached was rejected: 6, 4, 6 and 5 of 7; no mutant survived) |
| 347bf59 (twelve shards, merge 5, conservation interaction, receipt) | 50480564142 | cancelled: every job passed except A3 mutant shard 2/12, cancelled at the 90-minute limit after rejecting the 4 mutants it reached (5 per shard at 15-20 minutes each on the hosted runner); all other 11 shards passed |
| 99ea875 (§ 15 (1) regression, properties) | 50486804398 | cancelled by the integrator: superseded by the timeout fix |
| 12b662c (formal job limit 150 minutes) | 50491072691 | **success**, all 26 jobs (12 A3 mutant shards) |
| 47c1179 (§ 10) | 50510353645 | cancelled by the coordinator (superseded; the org's job limit) |
| final head (merge 6, CI scheduling, this receipt) | see the report | |

## 10. Final authorised items (after acceptance of the development results)

### 10.1 Pre-commencement wording is the main configuration

From here on `p22int-{m}` reads Mth. 85. § (3), (9), (10) with `--postponed pre`; the earlier main
configuration is kept as `p22int-nopre-{m}`. The new runs are under `eval/a3/p22/runs-final/`;
every directory under `eval/a3/p22/runs/` is unchanged (it was scored).

**Qualification (1a).** View `2012-080/01.txt` (TV/2012/86). Offsets are the inventory's
character offsets, with UTF-8 byte offsets in brackets.

| Provision | Instruction (formula) | Payload | Target |
| --- | --- | --- | --- |
| 85. § (3) | "(3) Az Mt. 53. § (2) bekezdése a következő szöveggel lép hatályba:" 215047–215113 [243445–243518] | 215115–215538 [243522–243989] | Mt. 53. § (2) |
| 85. § (9) | "(9) Az Mt. 122. § (2) bekezdése a következő szöveggel lép hatályba:" 219255–219322 [248120–248194] | 219324–219660 [248198–248572] | Mt. 122. § (2) |
| 85. § (10) | "(10) Az Mt. 126. § (2) bekezdése a következő szöveggel lép hatályba:" 219662–219730 [248576–248651] | 219732–219982 [248655–248930] | Mt. 126. § (2) |

The governing provisions:
- **The postponement.** 85. § (47) "Az Mt. 298. §-a a következő szöveggel lép hatályba:" sits at
  244913–244969 [276826–276888]. Its new 298. § (2) "E törvény a) 53. §-a, b) 115–131. §-a, c)
  133. §-a, d) 148–152. §-a 2013. január 1. napján lép hatályba." sits at 245068–245175
  [277002–277123]. It postpones the target sections to 2013-01-01.
- **The Mth.'s own commencement.** 87. § (1) "E törvény – a (2)–(4) bekezdésben foglalt
  kivétellel – 2012. július 1. napján lép hatályba." sits at 247354–247456 [279589–279706]. 85. §
  is not among the sections (2)–(4) except (26, 35, 43, 57, 68, 74, 79, 80, 83, 90).

**Temporal applicability.**
- The wording is established on **2012-07-01**: the Mth.'s date, an inclusive snapshot.
- The units await until then and enter into force on **2013-01-01** with that wording.
- 85. § (3) and (9) are applied: certain, all four components.
- **85. § (10) stays held** because of its payload repair (a repair space in its quotation). Its
  time is now established, so it counts from 2012-07-01, not from the promulgation.

**Distinctions in the state lines (1b).** No new field was needed; the existing dimensions keep
the four apart:

| Situation | State line |
| --- | --- |
| wording established before commencement | `state` awaiting, `in_force` `not_yet`, `wording_determined` true, the new text (e.g. 53. § (2) on 2012-07-01) |
| wording actually in force | `in_force` `in_force` from the unit's commencement (53. § (2) from 2013-01-01) |
| a later amendment or repeal | the change log (`DATE.changes.jsonl`: event, date, from, to) and `in_force` `no_longer` after a repeal; a pre-commencement change never moves a unit out of `repealed` (§ 10.2) |
| unresolved commencement | `in_force_determined` false with a `time` blocker of the COMMENCE (`fsticky`); wording may stay determined |

### 10.2 Permanent controls (1c)

The pre-commencement reading needs no semantics change. The properties hold in the model and are
now stated and tested.

| Control | Lean | Synthetic (`make check`) | Real data (`tools/mt_p22_precommence_check.py`) |
| --- | --- | --- | --- |
| no pre-commencement change makes a unit in force before its commencement | `precommence_awaiting` (existing) | test_apply `test_precommence_controls` 1: § 2 awaiting on ACT, ACT+1, ACT2−92, ACT2−1, in force from ACT2 | p22int-mthpre-A/B: 215 pre-commencement changes; C: 278; every change awaiting → awaiting, awaiting → never_commenced (a unit the replacing text drops) or absent → awaiting (a unit it adds); no live unit reported `in_force` before the engine commences it: 0 violations |
| a later repeal cannot be undone by a pre-commencement change | `precommence_no_resurrection` (new) | test 2: § 2 repealed before commencement, a pre-commencement re-enactment refused `state`, § 2 never commenced | every change out of `repealed` or `never_commenced` (4 in A/B, 3 in C) is a certain, non-pre INSERT or REENACT: 0 violations |
| a pre-commencement change under an unresolved commencement leaves in-force undetermined | `fcov_keeps_force_open` (new) | test 3: § 2's commencement of unresolved date (date-only doubt), a pre-commencement change: wording set, `ex` false, force open | none on the corpus: the regime is resolved, so no unit has an open commencement (counted: 0) |

### 10.3 Operation-level doubt of a held commencement (2)

- **Theorem `held_commence_force_open` (new)**: a held group that is not date-only and contains a
  COMMENCE leaves `ex`, the entry-into-force dimension, false on every unit the commencement
  reaches, at the step it could take effect.
- From then on `dims_sound` (force component), `typed_sound` and `uncertainty_sound` show that a
  later step re-determines entry into force only where every completion agrees: a later certain
  operation that settles it (`replacement_resolves`). An unresolved time stays covered
  (`sticky`), so a held commencement of unresolved date keeps the reach undetermined from its
  promulgation on.
- **C mutant `held-commencement-content-only-keeps-lifecycle`**: `co_ev` accepts a COMMENCE, so a
  held commencement claiming a content-only doubt keeps its lifecycle. It is listed in
  checks.json against `comTable0`. The pre-check found 36 rows changed, and it was **rejected in
  comTable0** locally (1,079 s). It is also in apply_mutants against test_apply test 4 (88/88
  rejected).
- **Adversarial control**: test_apply test 4, a dated held COMMENCE with `content_only` set. The
  random differential already draws held commencements (`lean --run`, 100,000 cases).
- **Real data (`tools/mt_p22_held_force_check.py`)**: every held event whose type can make or
  unmake entry into force (COMMENCE, UNKNOWN, REPEAL, ANNUL, REENACT or INSERT of a unit; inert
  events excluded), over its reach from its earliest date:

| Run | Held events | Unit-dates | in_force undetermined | Settled by a later certain lifecycle event | Violations |
| --- | ---: | ---: | ---: | ---: | ---: |
| p22int-A, -B | 49 (32 REENACT, 17 INSERT) | 7,458 | 7,416 | 42 | **0** |
| p22int-C | 4 | 123 | 123 | 0 | **0** |
| p22int-guardonly-A (the guard's UNKNOWN on the act) | 50 | 76,216 | 76,216 | 0 | **0** |

  No held COMMENCE or UNKNOWN occurs in the main runs: the commencement regime is read with
  certainty. The guard-only run is the case where an UNKNOWN that could be a commencement reaches
  every unit.

### 10.4 The inventory depends on structural repeals or the guard (3)

- The inventory-only configuration (Mth. branch `inv-A`) is **not admissible for production**. It
  determined § 227 (1) b) in force on 2026-12-31, although TV/2016/49 § 10 b) repealed chapter XVII
  from 2016-09-01.
- With structural repeals or the guard, the unit is repealed and determined: p22int-A, -B and -C
  on 2026-12-31.
- Regression fixture `test/fixtures/a3-p22-inventory-chapter.json`: labels and states only (unit,
  date, expected lifecycle, the gazette carrier and its byte span).
- `mt_mth_inventory.py` now refuses to annotate mode A or B events unless the driver manifest shows
  `--supplement` or `--guard`. `--allow-without-structural` exists for measurement only.
- test_mth_inventory checks the fixture and fails if the inventory is admitted without either.

### 10.5 Confirmations (4)

- **Guard fail-closed**: guard-only gives determination 0 from 2016-09-01 and 0 at the cutoff;
  before that date nothing differs (§ 5.4).
- **The 126 postponed unit-dates**: §§ 53, 115–131, 133, 148–152 go in force → awaiting on
  2012-07-01 in every mode (§ 5.3). With `--postponed pre` the Mth. wording of 53. § (2) and
  122. § (2) is established on 2012-07-01 and in force from 2013-01-01.
- **Mth. 15. § (1)**: inert in A and B through the inventory gate, refused by Phase 0b too, never
  applied; C has no such event (§ 5.5, § 5.6).

### 10.6 Silent-omission recheck (`tools/mt_p22_silent_recheck.py`) (5)

- **What it does.** It is the coordinator's recheck made reproducible: for each
  `silent_omissions_v2` item of the deterministic score file it reads the run's state at the date.
  - The fate is `effect_present` when the operation's effect is in the determined state.
  - It is `superseded` when the unit was ended, as the run's own change log shows, by a certain
    applied REPEAL or ANNUL dated on or after the operation and by the date. That covers its own
    repeal, an ancestor's or its container's.
  - Otherwise it is `effect_absent`.
- **What it reads.** It refuses reader and development-answer paths. Its synthetic self-test is
  in `make check`.
- **Self-check run** (`eval/a3/p22/runs/regress/silent-recheck.json`):

| Run (score file name) | effect_present | superseded | effect_absent |
| --- | ---: | ---: | ---: |
| p22int-A, -B | 437 | 8 | 0 |
| p22int-mthpre-A, -B | 465 | 8 | 0 |
| inv-A, -B (inventory only) | 437 | 0 | **8** |
| C runs | no items | | |

- **The 8 superseded items** are ledger:030, a re-enactment of § 227 (3), at the 8 grid dates
  from 2019-01-01. The chapter XVII repeal of 2016-09-01 ends the unit.
- **The 8 absent items in inv-A/B** are ledger:151, the chapter XVII repeal itself, which the
  inventory-only run does not have (§ 10.4).

## 11. Final runs (merge 6: conservation follow-up, 9b0f27f)

**Merge 6.** 3d5baf0 merges fix/a3-p22-conservation at 9b0f27f; that branch's CI 50501547722
passed every job. The merge brings tools, tests and docs only: Court decisions recognised and
classified, range expansion, partial and target-context regression fixtures, and the no_act
audit with three fates. There was no conflict. The integration's `inert` fate in
`a3_conservation.py` merges beside the new no_act classifier, and its self-test passes.

### 11.1 Two reconciliations and one limitation (conservation final review)

Source: `eval/a3/p22/conservation/reconcile/final-review-reconciliation.json`.

**Shared-span groups.** The packet preflight emits one label per sibling pair, which gives 9
pairwise labels. Those labels form **7 groups**:
- P009/P011;
- P048/P049;
- P072/P073;
- P071/P075/P077;
- P078/P080;
- P154/P155;
- P157/P158.

They hold **8 excess records** (162 − 154). The three-record group P071/P075/P077 yields three
pairwise labels but only two excess records.

**no_act, mode A vs B.** There are 1,339 in A and 1,347 in B, a net difference of **+8**: 18 occur
in A only and 26 in B only. The instruments are the same; mode B's Phase 0 re-extraction splits two
of them into more records:
- TV/2012/208 § 1 (2) e): 8 records in B against 5 in A (+3);
- TV/2017/159: 8 structurally verified records against 3 (+5).

The refused records of TV/2017/159, TV/2014/99 and TV/2018/125 occur in both modes under different
record ids.

**relevance_unresolved: an explicit historical-completeness limitation.** 625 records (51
instruments) have the fate `relevance_unresolved`. For each of them the no_act audit can neither
prove irrelevance nor find positive evidence that it concerns the Mt. It is a statement about the
completeness of the historical record (the completeness property, `docs/a3/properties.md`):
- it is kept separate from determination and costs none;
- no unit is held for it;
- the conservation check accounts it as a fate of its own, never `irrelevant`.

### 11.2 Final runs (`eval/a3/p22/runs-final/`, engine 3d5baf0)

The runner is `runs-final/p22_runs.py`. Every directory under `eval/a3/p22/runs/` is unchanged.
- `p22int-{m}` is now the main configuration: it reads the Mth. changes of postponed sections as
  pre-commencement wording (`--postponed pre`).
- `p22int-nopre-{m}` is the earlier main configuration.
- In A and B the inventory receives `--driver-manifest`; § 10.4 explains why.
- The engine binary is the same throughout.
- A full disk on the shared machine interrupted two consensus runs (p22int-C, p22int-noguard-A)
  and two conservation checks mid-way. They were repeated from scratch (each run directory is
  rebuilt), and every manifest records engine commit 3d5baf0.

| Run | Engine | Events | Events SHA-256 | Manifest SHA-256 |
| --- | --- | ---: | --- | --- |
| p22int-A / B / C | 3d5baf0 | 345 / 345 / 383 | `e2d35136…` / `95c97ac0…` / `36093ceb…` | `2a035c5f…` / `22dff7e1…` / `6b3b3b27…` |
| p22int-nopre-A / B / C | 3d5baf0 | 345 / 345 / 383 | `c0a6e14f…` / `80358bcf…` / `1c566e85…` | `3e601422…` / `c5322c5c…` / `5b2d79e9…` |
| p22int-noconsensus-A / B / C | 3d5baf0 | 345 / 345 / 383 | as p22int | `b94d3227…` / `388db2bb…` / `19ec9dd4…` |
| p22int-control-A / B / C | 3d5baf0 | 343 / 343 / 382 | `8085d82a…` / `ff653745…` / `04ba195a…` | `1da823b8…` / `eea2cee7…` / `65f5428c…` |
| p22int-noguard-A / B | 3d5baf0 | 345 | as p22int | `859a5ce2…` / `544913bb…` |
| p22int-guardonly-A / B | 3d5baf0 | 345 | `b3fc8bd8…` / `ac30b84b…` | `422bc722…` / `4b1835ec…` |
| p22int-guardpartial-plain-A / B | 3d5baf0 | 369 | `4177c734…` / `dff16921…` | `1197bc2f…` / `e3248379…` |

**Byte comparison** (`runs-final/bytecompare.json`). Each pair matches on events, base and all 144
state files, byte for byte:
- `p22int-nopre-{A,B,C}` against the earlier `runs/p22int-{A,B,C}` (the scored main runs);
- `p22int-nopre-plain` against `runs/p22int-noconsensus`;
- `p22int-noconsensus` and `p22int` against `runs/p22int-mthpre-plain` and `runs/p22int-mthpre`;
- the three controls against `runs/p22int-control`.

So neither the conservation follow-up nor the § 10 controls change any state: the new main
configuration is exactly the measured `p22int-mthpre`.

The guard-only and guard-partial events differ from the earlier runs for two reasons: they now
include the pre-commencement reading, and the merged census classifies the Court decisions.

**Conservation** (`a3_conservation.py check`, `runs-final/conservation/`; A and B identical):

| Config | Unaccounted | Result | Mt-target records | Instructions | relevance_unresolved |
| --- | ---: | --- | --- | --- | ---: |
| **p22int** | 0 | **pass** | applied 230, held 109, inert 2; supplementary applied 1; superseded 1 | covered 324, inert 1 | 625 |
| p22int-noconsensus | 0 | pass | applied 223, held 116, inert 2; supplementary 1; superseded 1 | covered 324, inert 1 | 625 |
| **p22int-nopre** | 0 | **pass** | applied 228, held 111, inert 2; supplementary 1; superseded 1 | covered 324, inert 1 | 625 |
| p22int-noguard | 0 | pass | as p22int | as p22int | 625 |
| p22int-guardonly | 0 | pass | applied 106, held 233, inert 2; refused record guarded 1 | covered 323, guarded 1, inert 1 | 625 |
| p22int-guardpartial-plain | 0 | pass | held 339, inert 2; supplementary held 1 | covered 301, guarded 24 | 625 |
| p22int-control (int-all's inputs) | 2 | fail (expected) | applied 167, held 174 | covered 324, unaccounted 1 | 625 |

The control fails only on the Phase 2.1 defect: TV/2016/49 § 10 b)'s refused record and its
instruction.

The irrelevance proofs number 66,880 in A and 67,161 in B. They are fewer than at the first run
because the merged no_act classifier now gives 625 records the fate `relevance_unresolved`
(§ 11.1).

**Check tools on the final runs** (`runs-final/regress/`):

| Tool | p22int-A, -B | p22int-nopre-A, -B | p22int-C, nopre-C | guard-only A |
| --- | --- | --- | --- | --- |
| `mt_p22_precommence_check.py` | 215 pre-commencement changes, 4 exits from repealed, 0 violations | 213, 4, 0 | 278, 3, 0 | – |
| `mt_p22_held_force_check.py` | 47 held events, 7,366 unit-dates, 7,324 undetermined, 42 settled later, **0 violations** | 49, 7,458, 7,416, 42, 0 | 4, 123, 123, 0, 0 | 48, 76,124, 76,124, 0, 0 |
| `mt_p22_silent_recheck.py` (score names: p22int-mthpre-{m} = p22int-{m}, p22int-{m} = p22int-nopre-{m}) | 465 effect present, 8 superseded, 0 absent | 437, 8, 0 | no items | – |

The main configuration has 47 held events, two fewer than nopre's 49: 85. § (3) and (9) are now
applied.
