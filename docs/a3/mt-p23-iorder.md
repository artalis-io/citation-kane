# A3 Phase 2.3 `iorder`: the order of operations within one instruction

Status: **experimental development result.** Dated 2026-12-22. Branch `fix/a3-p23-iorder` from
`feat/a3-p23-int` at 619193d. Data (not in Git): `~/artalis.io/data/citation-kane/eval/a3/p23/iorder/`
(§ 10). No evaluation truth was opened and nothing was scored. No ledger reached a mode A or B input.
No registered output, ledger, threshold or earlier run directory was changed. Read by hand: the § 9 (2)
events (the integration receipt's `inspected.jsonl` line) and R/2009/IRM/61 §§ 100 and 105 in the
Magyar Közlöny view (2009-182/01.txt). **A determination is not a correctness claim.**

## 1. Question and answer

Defect 2 of the integration receipt (`mt-p23-integration.md` § 8). TV/2013/252 § 175 (34) a) gives
two REPLACE_TEXT operations on Mt. § 9 (2) at one position, [745517, 0]:
- "személyhez fűződő joga" → "személyiségi joga";
- "személyhez fűződő jog" → "személyiségi jog".

The engine ordered an instruction's operations by position, then input index, so the input file
decided the legislative meaning. The permutation test failed in A and B (15 unit-dates in 5 of 8 seeds).

**What the rule decides for § 9 (2): uncertainty, not a consensus.** The two orders disagree:
- longer old words first, both replacements apply;
- shorter first, "személyhez fűződő jog" occurs twice (once inside "joga"), the occurrence check
  fails and the instruction is refused.

So § 9 (2) is undetermined from 2014-03-15 to 2019-01-01 (15 unit-dates, A and B), its existence
still determined, with the typed blocker `instruction_order` naming the instruction. Not at the cutoff.

| 2026-12-31 | p23int | iorder, fixed denominator | iorder, registered |
| --- | ---: | ---: | ---: |
| A (= B) | 405/510 = 79.4% | **405/510 = 79.4%** | 397/502 = 79.1% (unchanged) |
| C | 433/513 = 84.4% | **416/513 = 81.1%** | 397/494 = 80.4% (p23int 414/494) |

- **A, B:** the only change against p23int is § 9 (2) at 15 dates (determined → undetermined).
  0 newly determined, 0 changed determined values.
- **C:** 17 provisions of the changed population become undetermined at the cutoff. 0 newly
  determined, 0 changed determined values. Why (§ 8, open decision 1):
  - C's instruction is coarser: the `gran` grouping makes § 175 (3)+(34)+(4) one instruction of ten
    operations (the subtitle 5 title, § 9 (1)–(3), § 10 (1), § 56 (2), § 59, § 234 (3)), and an
    instruction is atomic. In the refusing order the whole instruction is refused.
  - The refused title change marks subtitle 5 with its members (§ 9, § 10, § 11), their existence too.
  - TV/2019/34 § 100 (2019-04-26) acts on those members (§ 10, § 11, § 11/A, § 22 (2) b), § 300,
    subtitle 5/A), so it is held as uncertain input.
  - In all, 38 units (1,220 unit-dates, 2014-03-15 to 2026-12-31) become undetermined.
- **The permutation test passes in A, B and C for every seed** (§ 7).

## 2. The rule

### 2.1 Which semantics, and where the text fixes an order

- **The supported semantics** is the engine's:
  - an instruction's operations are applied in turn, each to the text the earlier ones left;
  - a text operation checks its occurrences in that text (exactly once unless "every");
  - an instruction is atomic (all or nothing).
- **The text fixes no execution order** in this semantics:
  - R/2009/IRM/61 § 100 (2) a) defines a text replacement as text replacing a text part *in force*
    ("valamely hatályos szövegrésze helyébe lépő szöveg"), not the text a sibling replacement left.
  - § 105 (4) orders the *parts of one* replacement sentence ("az alábbi sorrendben": the unit, the
    old words, "szövegrész helyébe", the new words, "szöveg lép"). It does not order several
    replacements.
  - No provision found sequences the operations of one amending provision. As in the `order` receipt
    (§ 101 (2): an amendment's time is its entry into force), they take effect at one time.
  - The listing order (the extraction's position, or the ledger's) is therefore no evidence. The
    textual order is used **nowhere** as an execution order, so every order of an instruction's
    operations is admissible.

### 2.2 Consensus, uncertainty, refusal

- **The canonical order** is the one representative the engine applies: by position, then by content
  (type, targets, old words, new words, all, payload units, anchor, then the C-only fields). It
  **never uses the input index**. Operations identical in every compared field are interchangeable:
  no state can differ by their order.
- **Identical outcomes → consensus.** A unit keeps its determined value, lifecycle and wording, each
  separately, when every order gives the same.
- **Different outcomes → uncertainty.** A unit any order reports differently:
  - loses the dimensions the orders disagree in;
  - gets the blocker `instruction_order` (C `AP_B_IORDER`), naming the instruction by its first
    event in the canonical order.
  - Other units are untouched.
- **Insufficient evidence → refusal.** The admissible set is established only when the enumeration is
  bounded:
  - the product of the orders of the instruction's interaction components must be at most
    **5,040 (7!)**, `AP_IORDER_MAX`;
  - above it the instruction is refused `order` (`AP_R_ORDER`): every unit under its targets is
    undetermined, its existence too (fail closed);
  - no run reached the bound (§ 6).
- A held instruction applies nothing (order-free). An instruction of one operation has one order.

### 2.3 One instruction is one group (found by the permutation test)

- The first version passed A and B but failed C's permutation test in every seed (1,305 differences).
- Cause: the key order (date, phase, promulgation, instrument, carrier position) split an instruction
  when another instruction's events lay between its carrier positions.
  - C's § 175 instruction ran as two atomic groups: the title change and § 9 (1) at 7854/7857, the
    other eight at 8020.
  - The test redraws one carrier position per instruction and so reunited it.
- Now an instruction's later events join its first (same instruction, date and phase) before groups
  are formed, and a group also ends at a date or phase. This was a latent defect of the grouping,
  independent of this rule.
- In the `twoRows2` table, pairs that mix phases in one instruction (a commencement with an amendment)
  are now one group per phase.

### 2.4 The C (`src/apply/apply.c`)

- `apply_group` is the old group step, unchanged: one instruction in a given order.
- `step_group` sorts the operations canonically (`iop_cmp`, a stable insertion sort; the input index
  is never compared), then `iorder_step`:
  - computes the interaction components with the block's `interact` on single operations. A title
    change and an operation strictly inside its target (`title_apart`) are excluded: a title change
    alters the title only, so they commute. Without it, C's § 175 title change formed a component of
    seven with its members' operations: 5,040 orders per date, 31 min per run instead of 1, with
    byte-identical states;
  - refuses above the bound;
  - applies the canonical order, then runs every combination of the components' orders (their
    product, each operation in its canonical place) from the state before the instruction;
  - when any order is refused, also runs every order of each component *first*, the rest canonical
    (`iorder_merge`). Which operation fails first, and so the refusal code and the existence it keeps,
    depends on how the components interleave; these runs reach every first refusal;
  - compares every run with the canonical one per node, as the block consensus does (`node_dis`).
- `cik_ap_run` gathers each instruction's events (`same_ins`).
- `apply.h`: `AP_R_ORDER` ("order") and `AP_B_IORDER` ("instruction_order") appended to their enums.

## 3. Lean (`formal/lifecycle`)

New definitions:
- `opc`, `ekey` (the content key: the C's `iop_cmp` on the model's fields);
- `glue` (consecutive events with one id are one C operation: the model's expansion of a container
  end into copies, `trEv`), `icanon`;
- `iInt` (with `titleApart`), `iComps`, `iOrders`, `IMAX`, `iBig`;
- `mergeI`, `estepI`; `stepN` now uses `estepI`; `Refusal.order`, `Blk.iorder`;
- `AllowedI` (a concrete step applies the operations in any order); `Steps` uses it;
- `sameE`, `sameG`, `gatherGo`: `groupGo` splits on date and phase, `groups` gathers an instruction.

Theorems (all in `checks.json`):
- `estepI_sound`: the engine's step relates to every concrete step, in any order of the operations.
  So `uncertainty_sound` and `owner_base_sound` now quantify over every order of every instruction.
- `iorder_consensus`: an instruction determines a unit exactly when every order of its operations
  determines it, all with one value. `iorder_sound`: a determined value is the value of every order.
- `iorder_uncertain`: two orders that disagree leave the unit undetermined. `iorder_typed`: a unit an
  order reports differently carries `iorder` naming the instruction.
- `iorder_refused`: above `IMAX`, every unit under the targets is undetermined, its existence too,
  with the refusal `order`.
- `iorder_input_free`: presenting the operations in another order changes neither what is determined
  nor a determined value. The bound is a hypothesis on both presentations: that `iBig` is invariant
  under permutation is not proved.
- Re-proved with `estepI`: `icanon_perm`, `mergeI_sound`, `estepI_weak` (so `uncertainty_monotone`
  and `typed_monotone` hold), `estepI_attributed` (`run_scope_attributed`), history preservation,
  invariants. `atomic_union` now reads: each applied instruction whole, in some order of its operations.
- Grouping: `gatherGo_mem`, `gatherGo_map`, `gatherGo_flat_mem`; `schedule_mem`, `schedule_flip`,
  `schedule_inclusive` re-proved.
- `witness_iorder` (`decide`, axiom-free): the § 9 (2) shape ("X J" → "Z J" and "X" → "Z" on
  "X J X") is undetermined with `iorder 2` in both input orders; two commuting changes of one
  paragraph are determined ("Z I Z").
- Correspondence: `iordTable`, 19 rows exported by `driver.c` (axiom-free):
  - the § 9 (2) shape in both input orders, and at two positions in both orders;
  - a consensus in both input orders; a chain; a common refusal;
  - two components that only succeed jointly (both input orders);
  - an insertion with a change inside it; no interaction; a held instruction in both input orders;
  - the bound (eight operations); an atomic third operation (one position, and three);
  - an instruction interleaved by another's position;
  - two refusals whose order decides what existence is kept.
  - The random differential now ties a same-instruction operation's position to the previous one's
    half the time.
- Correspondence, not proof: the C's component decomposition equals the model's every order when
  non-interacting operations commute (`interact`, argued as in `order`; `title_apart` argued above;
  checked by the tables and the differential).

**Checks** (local, `tools/formal.py`, one job at a time under the shared lock; logs in `formal/`):

| Job | Result |
| --- | --- |
| lifecycle `--no-mutants` at 14d17bc | **pass**: Defs 6.9 s, Data 1.5 s, `Lifecycle.lean` 2,775 s (peak 2,940 MB), axioms pass, `lean --run` **100,000 cases, 0 disagreements** |
| match, structure `--no-mutants` at 14d17bc | **pass** (159 s; 45 s). Their tables are byte-identical: their drivers do not reach `cik_ap_run` |
| lifecycle mutant shard 36/37 at 14d17bc (`iorder-gather-dropped` and one older mutant) | **2/2 rejected**: `iorder-gather-dropped` in `iordTable` (3,080 s), `operation-level-doubt-keeps-wording` in `oneTable0` (307 s) |
| lifecycle mutant shards 34–36/36 at 8375cca (the first engine) | 6/6 rejected: `iorder-first-refusal-dropped` (then in `twoTable2`), `iorder-bound-ignored` and `iorder-untyped` in `iordTable`, three older mutants (2,566–2,630 s each) |

- Earlier full runs: lifecycle passed at 8375cca (3,708 s) and at 056e5f3 (2,962 s); match and
  structure passed at both.
- The source maps of lifecycle, match and structure were reviewed against `apply.c` and updated.
- Before each full run, every table was evaluated against the model with `#eval` (all agree), each new
  C mutant was checked the same way (§ 5), and a 20,000-case differential ran (0 disagreements).

## 4. C changes and tests

- Files: `src/apply/apply.c`, `src/apply/apply.h` (two enum values), `test/test_apply.c`
  (`test_iorder`), `formal/lifecycle/driver.c` (the `iord` rows, a tied position in the random cases,
  blocker tag 6).
- `.github/workflows/ci.yml`: 37 lifecycle mutant shards of at most two (73 mutants).
- At 8375cca: `make check` passed (`apply_mutants.py` 98/98 rejected) and `make lint` passed after
  `make format`.
- At 14d17bc: `make check` passes (`apply_mutants.py` 98/98 rejected, `test_formal_shards.py`), and `make lint`.
- `test_iorder` (C, on a base shaped like Mt. § 9 (2)):
  - the shape in both input orders: undetermined, existence kept, typed, 2. § untouched;
  - a consensus; an atomic third operation; the bound;
  - **the input-order test**: every one of the 24 permutations of the input of a four-operation
    instruction (the shape and two changes of 2. §), all at one position and each at its own, gives
    the same report. Every node's determination, values and blockers are compared, the blockers by
    content, because ids follow the input order.

## 5. Mutants

| Mutant (one-line C edit) | Fails | `iordRows` that fail (pre-check) |
| --- | --- | --- |
| iorder-input-index-tiebreak (the input index instead of the type in the canonical order) | `iordTable` | 0, 4, 7, 8, 15 |
| iorder-not-enumerated (the canonical order only) | `iordTable` | 0–3, 6, 8–10, 15–18 |
| iorder-position-trusted (operations at different positions never enumerated) | `iordTable` | 2, 16, 17 |
| iorder-product-dropped (only the first component's orders) | `iordTable` | 8, 9 |
| iorder-first-refusal-dropped | `iordTable` | 18 |
| iorder-bound-ignored | `iordTable` | 14 |
| iorder-untyped (`same_date_conflict` for the blocker) | `iordTable` | 0–3, 6, 8–10, 15–18 |
| iorder-gather-dropped (an instruction's events not gathered) | `iordTable` | 17 |

The pre-check regenerated the table from each mutated C at 14d17bc and evaluated every table against
the model: each mutant fails only the rows listed. CI runs all 73.

## 6. Census of instructions (all p23int event files; final engine instrumented at the cutoff)

- **Tied positions** (two operations of one instruction at one position), over every p23int event file
  (main, plain, controls, increments, leave-one-out, `nogeometry`, `nostruct`):
  - **only the § 9 (2) instruction**, in A (`2013-222/01.txt#1811`) and B (`#1815`);
  - **C: none** (the ledger gives the two operations positions 540 and 544).
- **Instructions of several operations** in the main runs: A 16, B 16, C 51. The final engine,
  instrumented (a scratch copy with `fprintf`, not committed; `controls/census-engine/`), evaluated
  at the cutoff 14, 14 and 51.
  - Interacting operations: A and B only the § 9 (2) pair (2 orders). C:
    - the § 175 instruction (ten operations): the § 9 (2) pair and the § 9 (3) sentence pair, 4 orders;
    - TV/2020/135 § 40: two changes of § 297 (4), 2 orders.
  - No component above two operations; the most orders enumerated for one instruction: 4. **No
    refusal by the bound.**
  - **Orders disagree only for the § 9 (2) instruction**: A, B 1 unit; C the § 175 instruction, 30
    units on 2014-03-15 (subtitle 5 and its members' subtrees, § 56 (2), § 59, § 234 (3)).
    TV/2020/135 § 40's two orders agree.
  - Refused in some order with every order agreeing (consensus, unchanged):
    - A, B: `2022-211/03.txt#310` (the repeals of § 135 (2) m) and n)) and `2024-119/03.txt#17`;
    - C: 12.

## 7. Controls (`controls/`)

| Control | A | B | C |
| --- | --- | --- | --- |
| census vs p23int (48 dates) | § 9 (2) undetermined at 15 dates; **0 collateral, 0 changed determined values** | the same | 38 units, 1,220 unit-dates undetermined (§ 1); 0 newly determined, **0 changed determined values**; 14 possible units appear at some dates (none at the cutoff) |
| census vs p23int plain | the same | the same | the same |
| census vs p22int | 152 units newly determined (134 at the cutoff), 0 undetermined, 0 changed values (= p23int) | the same | 173 (164 at the cutoff), 0, 0 (p23int: 211, 202) |
| unsafe recovery | 24 other-mode flags, all § 128 (defect 1, unchanged); 0 destructive | the same | the same 24 |
| conservation (`a3_conservation.py check`) | **0 unaccounted**; 324 covered + 1 inert (= p23int) | the same | – |
| pre-commencement | 275 changes, 4 resurrections, **0 violations** | the same | 277, 4, **0** |
| held force | 10 held events, 1,765 unit-dates, **0 violations** | the same | 2, 43, **0** |
| commencement boundary | 41 boundary dates, **0 violations** (exit 1 by design on the 1,659 lifecycle and 7,207 wording unit-dates changed against p22int, = p23int) | the same | 41, **0** (2,518 and 6,609 changed; p23int 3,068 and 7,994) |
| silent-omission substitute (p22int's items) | **437 present, 8 superseded, 0 absent** (= p23int) | the same | no items |
| **permutation test** (`mt_p23_order.py permute`, seeds 1–8, plain runs) | **0 differences in every seed** | **0 in every seed** | **0 in every seed** |
| **exhaustive input orders of the instruction** | both orders × positions as read and exchanged: **4 variants, 0 differences** | 4, **0** | every order of the four § 9 (2)/(3) operations: **24, 0** |

- Common census A/C (W5's rule): 367 units, 16,135 unit-dates, 24 value disagreements, all § 128
  (defect 1). A only 30, C only 30 (p23int 16, 33).
- Exhaustive check: every permutation of the instruction's operation lines in the event file (the other
  lines in place), run through the engine on all dates; each run's determined view must equal the
  plain run's. For C, ten operations give 10! input orders: only the four interacting ones were
  permuted (the engine enumerates the orders internally).

## 8. Limits and open decisions

1. **C's grouping widens the uncertainty.** In A the § 9 (2) operations are their own instruction
   ((34) a)). In C `gran` makes § 175 (3)+(34)+(4) one atomic instruction, so the refusing order also
   refuses the title of subtitle 5 and § 10 (1), § 56 (2), § 59, § 234 (3), § 9 (1), § 9 (3). Through
   the title, subtitle 5's members, and TV/2019/34 § 100's targets after them, lose determination. That
   is the rule applied to the instruction as C groups it. **Decision needed:** whether C's instruction
   for this carrier should be the point ((34) a)), which would confine the uncertainty to § 9 (2) as
   in A.
2. **A simultaneous semantics would determine § 9 (2).** Read as R/2009/IRM/61 § 100 (2) a) reads it,
   each old text is a part of the text *in force*, and the two replacements do not overlap if the longer
   match wins. The engine has no such semantics; adding one is a design decision, not this branch's.
- The C's component decomposition (with `title_apart`) is argued, not proved, equal to the model's
  every order. The bound's invariance under permutation (`iBig`) is not proved: it is a hypothesis of
  `iorder_input_free`.
- Content-identical operations keep their incoming relative order; no state can differ by it.
- The bound refusal is exercised only by the table, the test and a mutant: no run reached it.
- Not run: leave-one-out, increments, `nogeometry` (only the engine changed). Local mutants: four
  shards (two engines); CI runs all 73.
- The commits after 8375cca change the engine (grouping, `title_apart`). Every number in §§ 1, 6 and 7
  is from the final engine; the first engines' runs and controls are kept in `first-engine-8375cca/`
  and `second-engine-056e5f3/`.

## 9. Commits and CI

- Engine of every final run: 14d17bc (signed; tree 81ab937f). The run manifests record HEAD and the
  index tree.
- 056e5f3's runs started before its signing (the GPG agent's cache had expired), recorded with the
  index tree 22d9e852, which the signed commit reproduces.
- The receipt commit changes no engine source. A commit cannot carry its own CI run; the run id is in
  the report to the coordinator.

## 10. Data (`eval/a3/p23/iorder/`)

- `runs/`:
  - `iorder_runs.py`: copied from `p23/int/runs/p23int_runs.py`; paths, branch, configurations and
    provenance (the index tree) only;
  - `batch.log`, `p23iorder-{A,B,C}` and `-plain`, each with `run-manifest.json`;
  - events equal p23int's: A 2d3d1dc1…, B 1a41a5d0…, C 6a832b93…;
  - `first-engine-8375cca/`, `second-engine-056e5f3/`.
- `controls/`: `controls.json`, `brief.json`, `census/`, `rechecks/`, `permute/`, `exhaustive/`,
  `census-engine/`, and the earlier engines' controls.
- Scripts: `iorder_controls.py`, `iorder_rechecks.sh`, `iorder_permute.sh`, `iorder_exhaustive.py`,
  `iorder_checks.sh`.
- `formal/`: `formal.sh` and logs (earlier engines in subdirectories). `tools/`: the pinned Lean 4.19.0.
