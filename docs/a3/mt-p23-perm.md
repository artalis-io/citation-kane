# A3 Phase 2.3 `perm`: exhaustive ordering qualification; mode C replacement inventory

Status: **experimental development result.** Dated 2026-12-23. Branch `fix/a3-p23-perm` from
`fix/a3-p23-simul` at 0ba78fe. Data (not in Git): `~/artalis.io/data/citation-kane/eval/a3/p23/perm/`
(§ 9). No evaluation truth was opened and nothing was scored. **No engine source changed** (`src/` is
byte-identical to 0ba78fe), so no run, count or table changes: the counts at 2026-12-31 are simul's
(A 405/510, B 405/510, C v3.2 + `--primary` 433/513), with no collateral against simul or int2 beyond
what simul reported. No formal job was needed (no file of any area's `source-map.json` changed).

## 1. Question and answer

The simul receipt (§ 7.1) checked every input order only up to k! ≤ 720; C's two instructions of ten
operations were tried on per-target orders and rotations. Task 1 closes that gap with a native harness
that runs every permutation of an instruction's operations through the engine's own instruction step.
Task 2 inventories the replacement kinds of A, B and C and their coverage.

- **Every instruction of at least two operations in A (15), B (15) and C (51), every permutation of its
  operations: 0 normalised differences.** That includes both k = 10 instructions (3,628,800
  permutations each). TV/2022/74 § 150 costs 15 ms per permutation in the engine (56,827 CPU s for 10!).
  Its exhaustive run was started only after its fallback checks (§ 4.3) had been run, when the load fell.
  Those checks were: every 10! input through the canonical order and items; every 10! order of its
  items; 36,288 sampled full executions. All gave 0 differences, and they stand as a second check.
- TV/2013/252 § 175 (3)+(34)+(4) (C, k = 10): **all 3,628,800 permutations, 0 normalised differences**;
  its 8 items (two substitutions) in all 40,320 orders agree with the engine's merge.
- **Every order of every instruction's items agrees with the engine's merge** (the exhaustive
  `iorder_consensus`, § 2.3): 0 unsound and 0 inexact units in A, B and C. This checks, on the real
  states, the iorder receipt's correspondence claim "the C's component decomposition equals the
  model's every order" that was argued, not proved.
- **One input dependence found, in provenance order only** (§ 4.2): within a simultaneous substitution
  the per-unit change records follow the members' event ids, so listing the replacements in another
  order in the event file reorders the `changes` of § 9 (2) and § 9 (3). Text, determination,
  blockers and the applied list never differ. Normalised as the brief specifies (provenance in the
  canonical order of the original events), the difference is 0.
- Fault detection (§ 5): of the 15 lifecycle C mutants named `iorder-*` and `simul-*`, the harness
  catches 9: every one that changes order dependence; the other 6 (five substitution value rules and the cost bound) are not order faults (listed).
- Inventory (§ 6): REPLACE_TEXT in A, B and C has no every-occurrence, no several-target, no range
  and no context-checked event; scoped (sentence, closing), layout-matched and substitution events
  occur and are listed with their coverage. REENACT has several-target, range and context-checked
  events in A and B. Gaps marked in § 6.3.

## 2. The harness (`test/iorder_perm.c`, `build/iorder-perm`)

A development tool built by the Makefile (`$(BUILD)/iorder-perm`, in `TESTS`), not part of libcik. It
includes `src/apply/apply.c` (the engine itself, as the formal drivers include their sources) and
`test/amend_apply.c` (the driver's own loaders, `main` renamed), so base, events and preparation are
exactly amend-apply's and every step is the engine's code.

### 2.1 The state before each instruction

- The run is replayed once to the date (2026-12-31; an instruction's state does not depend on a later
  cutoff): the schedule is built as `cik_ap_run` builds it (key order, then one group per instruction,
  date and phase: a copy of those 30 lines), and every block runs through the engine's `step_block`.
- In a block holding an instruction of k ≥ 2 operations, the block's groups are first run on a copy in
  the order `step_block` applies them (`ord_topo`, or key order when the precedence is contradictory),
  and the state just before each such group is kept. These are the states the engine holds before each
  instruction in the canonical run. (The block's other admissible orders, run by `comp_orders`, start
  an instruction from other states; they are not enumerated here, § 8.)
- **Replay check**: the replay's final state must equal `cik_ap_run`'s field for field, else the
  harness stops. It passed for A, B and C (2,221, 2,221 and 2,217 nodes; 343, 343 and 383 events
  scheduled).

### 2.2 The input check (every permutation, through `step_group`)

For each permutation p of the instruction's k events (lexicographic; rank 0 the identity), from a copy
of the state before it, through `step_group` (canonical order, simultaneous substitutions, the iorder
enumeration and merge), in three variants:

| Variant | What varies |
| --- | --- |
| array | the order of the array `step_group` receives; event ids as in the run |
| file | the event file listing the k events in order p in their own lines: the i-th gets the i-th smallest of their ids (ids are file line indices); `step_group` receives them in the schedule's key order (`key_cmp`), as `cik_ap_run` would |
| combined | both: ids as in `file`, passed in order p |

The variants matter: ids are never read by the canonical order, but substitution members are sorted by
id (the model's `rkey`), and blockers, changes, history, notes and the applied list carry ids. A
result is relabelled to the original ids and compared with the run's own result (the run's input) on
every node — lifecycle, determined, existence determined, wording determined, text, closing text,
title, blockers, since, history (and its blockers), notes, changes — and on the state (sticky scopes,
unresolved commencements, applied events). Three levels:

- **raw**: byte for byte;
- **cls**: ids of content-identical operations (`iop_cmp` 0) mapped to the smallest id of their class
  (which of two identical operations is "first" is decided by input order alone);
- **norm** (the gate): cls, and the provenance the instruction added — each node's change records
  after the state before it, and the applied events it added — listed in the canonical order of the
  original events (`iop_cmp`, then class id), stable.

Variants array, file and combined for k ≤ 7; combined alone for k = 10 (it varies both at once; with
pairwise distinct `iop_cmp` keys, which every real instruction has, the array order reaches
`step_group` only through its canonical sort, § 4.3). Also checked on the run's own result
(`prov_check`): when the instruction applies, the applied events it adds are exactly its own, in
canonical order (the model's `fixA`).

### 2.3 The order check (every order of the items, through `apply_group`)

The engine's merge runs the canonical order and, per interaction component, the component orders and
first-refusal runs (`iorder_merge`). The harness instead runs **every** order of the instruction's
items (the operations, a simultaneous substitution as one item) through `apply_group`, the engine's
one-order application, folds per node `node_dis` against the canonical order's result, and requires of
the engine's result (`step_group`): a unit's value, lifecycle and wording stay determined exactly when
no order differs in that dimension, it carries the instruction's `instruction_order` blocker exactly
when some order differs, and its values are the canonical order's. A unit the engine determines where
the merge does not is **unsound**; any other disagreement **inexact** (allowed only when the engine
refused the instruction `order`, its bound, fail closed). The items are rebuilt by a copy of
`step_group`'s item code; the copy is checked on every instruction (`items_check`: `iorder_step` over
the rebuilt items reproduces `step_group`'s result byte for byte). It passed everywhere.

### 2.4 Running, sharding, self-test

- `tools/iorder_perm.py run` lists the instructions, shards k ≥ 8 into contiguous rank ranges, runs
  shards in parallel processes, and merges (sums the input counts, ORs the per-node folds, then
  decides soundness and exactness). `--mode canon` and `--stride` (§ 4.3) are harness options.
- `tools/iorder_perm.py --self-test` (in `make check`) runs the harness on
  `test/fixtures/iorder-perm/` (12 units, 27 events, 9 instructions): the § 9 (2) substitution shape;
  a replacement against a deletion at one position (one order refused); the same at two carriers (both
  orders apply, different texts); two independent components that each differ; two refusals in two
  components (which comes first decides the refusal and the existence kept); eight deletions in one
  unit (8! orders, above the bound: refused `order`); two content-identical deletions; an instruction
  split in key order by another's event; a held instruction. Every gate passes; the expected
  `instruction_order` units, the bound, the substitution, the class and the raw provenance order are
  asserted.

## 3. Results per instruction

Normalised differences, every variant: **0 everywhere**. `sem`: unsound 0, inexact 0 everywhere.
Provenance and items checks: pass everywhere.

### 3.1 A and B (15 instructions each, all k = 2)

| Instructions (A; B the same at its own carriers) | k | perms × variants | raw / cls / norm | items, orders | note |
| --- | --- | --- | --- | --- | --- |
| 2013-103/01.txt #51, #56, #69; 2013-222/01.txt #1782, #1793; 2019-063/05.txt #323; 2019-210/02.txt #206; 2020-150/05.txt #25; 2024-053/08.txt #18; 2024-119/03.txt #15 | 2 | 2 × 3 | 0 / 0 / 0 | 2, 2 | REENACT+INSERT or two REPEALs |
| 2013-222/01.txt #1811 (B #1815): § 9 (2) | 2 | 2 × 3 | file, combined: 1 / 1 / 0 | 1 (substitution), 1 | the raw difference is § 4.2 |
| 2013-222/01.txt #1813 (B #1817): § 9 (3) sentences | 2 | 2 × 3 | 0 / 0 / 0 | 2, 2 (held) | held: nothing applied in any order |
| 2013-222/01.txt #1814 (B #1818) | 2 | 2 × 3 | 0 / 0 / 0 | 2, 2 | |
| 2022-211/03.txt #310; 2024-119/03.txt #17 | 2 | 2 × 3 | 0 / 0 / 0 | 2, 2 (both refused) | refused in every order, one result |

Wall time: A 33 s, B 30 s (8 processes).

### 3.2 C (51 instructions)

| k | instructions | permutations each | evaluated (all variants) | norm | items orders | note |
| --- | --- | --- | --- | --- | --- | --- |
| 2 | 33 | 2 | 6 each | 0 | 1–2 | |
| 3 | 8 | 6 | 18 each | 0 | 6 | TV/2013/245 § 71, TV/2017/197 § 321 refused in every order |
| 4 | 5 | 24 | 72 each | 0 | 6–24 | TV/2020/135 § 40: 3 items (§ 297 (4) substitution), refused in every order (input uncertain); TV/2024/57 § 17 refused in every order |
| 5 | 1 (TV/2024/57 § 20) | 120 | 360 | 0 | 120 | refused in every order |
| 7 | 2 (TV/2019/34 § 100; TV/2022/74 § 151) | 5,040 | 15,120 each | 0 | 5,040 | § 100: 2,564 CPU s; § 151: 34 CPU s |
| 10 | TV/2013/252 § 175 (3)+(34)+(4) | 3,628,800 | 3,628,800 (combined) | 0 (raw/cls 2,721,600: § 4.2) | 8 items, 40,320 | 36 shards, 7,538 CPU s |
| 10 | TV/2022/74 § 150 | 3,628,800 | 3,628,800 (combined); also canon 3,628,800 and a 36,288 sample | 0 (raw, cls 0) | 10 items, 3,628,800 (exhaustive) | refused in every order; 56,827 CPU s |

Every k ≤ 7 instruction: all three variants, every permutation (31,302 executions in C). Wall time:
C except the two k = 10 instructions 8,522 s (8 processes, load 60–170 from other jobs), § 175 about
2 h 10 min. Shard outputs: `runs/{A,B,C,C-rest}-shards/`, merged `runs/{A,B,C-rest}.json`.

## 4. Findings

### 4.1 No order dependence of the result

No permutation of any real instruction's input changes any unit's text, determination, existence,
wording, blockers, history, notes, the state's sticky scopes, unresolved commencements or applied
events, in A, B or C. No real instruction has orders that disagree (the folds are empty: every
instruction's items give one result in every order, applied or refused), consistent with simul's
census (the § 175 instruction is refused in no order; § 297 (4)'s orders agree).

### 4.2 The provenance order inside a substitution follows event ids

`sim_step` writes one change record per member and unit in member order, and members are sorted by
event id (`step_group`, "by event, as the model's rkey (its id first)"). Ids are event-file line
indices, so when the file lists the two replacements of § 9 (2) (or § 9 (3)) the other way round, the
`changes` records of that unit come out in the other order. Measured: A and B § 9 (2): 1 of 2 orders
(file, combined variants); C § 175: 2,721,600 of 3,628,800 (both substitutions; three quarters of the
id assignments reorder at least one pair). The applied list is unaffected (it is rewritten in canonical
order, `fixA`), and so are texts and determinations. Under the brief's normalisation the difference is
0. Whether `DATE.changes.jsonl` should list a substitution's members in canonical order rather than
by id is left open (§ 8): nothing reads that order as evidence.

### 4.3 TV/2022/74 § 150 (k = 10): the fallback

- Measured cost: 15.1 ms per permutation in the engine's step (combined variant; 1,008 permutations in
  15.25 s at load 17), so 10! is 54,800 CPU s for the input check and about 4,700 CPU s for the order
  check (1.3 ms per `apply_group`). A sample of the engine (`sample`) shows the time in the refusal
  marking (`mark_group` → `st_covers` → `cik_ap_addr_eq`): every order of this instruction is refused,
  and every refused run marks the targets' subtrees. Started exhaustively, 8 of its 36 shards ran
  2 h 15 min at load about 170 without finishing; projected more than a day. Stopped (`runs/batch.log`).
- Argument (code of 0ba78fe): `step_group` reads its input array only through the stable insertion
  sort by `iop_cmp` into c and the items built from c; `iop_cmp` never reads the id; when the k events'
  `iop_cmp` keys are pairwise distinct (here: 10 classes of one), c is the same sequence of events for
  every array order. Event ids are then read only as labels (change records, history, blockers, notes,
  the applied list, the layout log) and in two orders: the schedule's `key_cmp` (outside the
  instruction) and the substitution members' sort (§ 150 has no two replacements of one target: no
  substitution). So every input of § 150 executes identically up to a relabelling of ids, and the
  relabelled comparison of the harness is the right equality.
- Tested:
  - **canon, exhaustive**: all 3,628,800 input permutations through the canonical order and the items
    (`--mode canon`: the same events in the same order, the same items): **0 differences** (3.8 CPU s);
  - **order check, exhaustive**: all 3,628,800 orders of its 10 items through `apply_group`, folded and
    compared with the engine's merge: **3,628,800 orders, every one refused, all with the same per-node result: 0 unsound, 0 inexact, the engine's result is the merge** (3,568 CPU s, 36 shards, 13 min wall);
  - **input check, sampled**: every 100th permutation of each of 36 rank ranges (36,288 executions,
    combined variant: array order and ids both permuted, relabelled): **0 differences at every level (raw, cls, norm)**; provenance check passes (575 CPU s, 15.8 ms per execution).
- **Full execution of every input, exhaustive**: when the load fell to about 40, the exhaustive input
  check (combined variant, 72 shards, `runs/batch4.sh`, `runs/C44/full-*.jsonl`) ran from
  2026-12-23T02:07Z to 04:32Z: **all 3,628,800 permutations, 0 differences at every level (raw, cls,
  norm)**, provenance check passing, 56,827 CPU s. So § 150 is covered exhaustively as well; the
  fallback above stands as an independent second check.

## 5. Fault detection

`tools/iorder_perm.py mutants` applies each lifecycle C mutant named `iorder-*` or `simul-*`
(`formal/lifecycle/checks.json`) to a temporary copy of the tree, builds the harness there without
`-Werror` (a mutant may leave a function unused), and runs it on the fixture (k ≤ 8) and on A, B
(k ≤ 7) and C (k ≤ 4). Caught = a gate fails. The unmutated tree passes every run.

| Mutant (registered theorem) | Caught | Gate that fails (where) |
| --- | --- | --- |
| iorder-input-index-tiebreak (`iordTable`) | **yes** | input, file and combined variants (fixture I2: the `instruction_order` blocker names the canonical first event, now chosen by id). The array variant does not catch it: ids are file indices, not array positions |
| iorder-not-enumerated | **yes** | order check unsound and inexact (fixture I2–I5) |
| iorder-position-trusted (`twoTable2`) | **yes** | order check (fixture I3, two carriers; caught only after I3's operations were moved to two carriers: the mutant compares carriers) |
| iorder-product-dropped | **yes** | order check (fixture I4: the second component's orders) |
| iorder-first-refusal-dropped | **yes** | order check (fixture I5: the other first refusal keeps no existence) |
| iorder-untyped | **yes** | order check inexact (fixture: no `instruction_order` blocker) |
| iorder-gather-dropped | **yes** | replay check (fixture I8, and C: the engine's schedule splits an instruction the harness's copy gathers); not by the per-instruction checks |
| simul-not-formed | **yes** | items check and order check (fixture I1, A and B § 9 (2)) |
| simul-applied-items | **yes** | provenance check and input file/combined (fixture I1, A and B § 9 (2): one applied event for two operations) |
| iorder-bound-ignored | no | not an order fault: it enumerates what the engine refuses; with the fixture's 8-deletion instruction each of 8! inputs would run 8! orders (not run: fixture k ≤ 7 for this mutant) |
| simul-first-assignment | no | substitution value rules: the same in every order, so no ordering check can see them; no fixture or real instruction has two admissible assignments that differ |
| simul-card-relaxed | no | as above (no every-occurrence replacement inside a substitution) |
| simul-bound-widened | no | as above (no substitution with more than 12 contested sites) |
| simul-self-overlap-allowed | no | as above (no self-overlapping replacement) |
| simul-dominance-dropped | no | as above (no dominance shape) |

**9 of 15 caught**, every one that changes how the result depends on input order or execution order
(the iorder mutants except the bound, and the two simul mutants that change items or provenance). The
other six are value rules of one substitution or the cost bound; they remain covered by `iordTable` in
Lean (CI), not by this harness. The real runs catch only `simul-not-formed`, `simul-applied-items` (A,
B) and `iorder-gather-dropped` (C): no real instruction has orders that disagree. Logs:
`mutants/mutants-part1.log` (first five, the first attempt's runner stopped at bound-ignored),
`mutants-part2.{log,json}`, `mutants-part3.{log,json}`; `mutants-first-attempt.log` is the run built with
`-Werror` (iorder-not-enumerated failed to build there, position-trusted ran on the one-carrier I3).

## 6. Inventory of replacement kinds (task 2)

### 6.1 Census

Inputs: the main runs' event files (simul plain runs, the same as int2's: A 2d3d1dc1…, B 1a41a5d0…,
C 00869ad3…), the engine's own census at 2026-12-31 (`iorder-perm --census`: scheduled, inert,
instruction size, substitution peers, applied), the runs' layout logs (`layout.jsonl`) and change
records (`"layout": true`) over all 48 dates. "Instructions" are distinct `instruction` fields
(C: the `gran` grouping), "units" distinct targets. "k ≥ 2": events in an instruction of at least two
operations (the harness's population; an instruction of one operation has one order). "Applied": by
2026-12-31.

REPLACE_TEXT (A 46, B 46, C 46 events):

| Kind | A events / instr. / units / k≥2 / applied | B | C |
| --- | --- | --- | --- |
| all (ReplaceText) | 46 / 43 / 39 / 6 / 32 | 46 / 43 / 39 / 6 / 32 | 46 / 17 / 39 / 38 / 16 |
| scope whole | 42 / 40 / 37 / 4 / 32 | the same | 42 / 17 / 37 / 34 / 14 |
| scope sentence (§ 9 (3), s1 and s2) | 2 / 1 / 1 / 2 / 0 (held) | the same | 2 / 1 / 1 / 2 / 2 |
| scope closing (§ 99 (3)) | 2 / 2 / 1 / 0 / 0 | the same | 2 / 2 / 1 / 2 / 0 |
| scope opening, title | 0 | 0 | 0 |
| every occurrence | 0 | 0 | 0 |
| several targets, range | 0 | 0 | 0 |
| context-checked (opening/closing words) | 0 | 0 | 0 |
| layout-equivalent match, applied | 1 (§ 188) / k = 1 | the same | 1 (§ 9 (3) s2, inside the § 175 substitution) / k = 10 |
| substitution member (shared target) | 4 / 2 / 2 / 4 / 2 (§ 9 (2) applied; § 9 (3) held) | the same | 6 / 2 / 3 / 6 / 4 (§ 9 (2), § 9 (3); § 297 (4) not applied) |
| held | 3 | 3 | 0 |
| scheduled, not applied by the cutoff (refused or uncertain input) | 11 | 11 | 30 |

Other replacements:

| Kind | A | B | C |
| --- | --- | --- | --- |
| REPLACE_TITLE (title replacement) | 2, single target, k = 1, applied | the same | 2 (subtitle 5 inside § 175, k = 10; subtitle 76, k = 1), applied |
| REENACT (unit re-enactment), single target | 193 | 193 | 243 |
| REENACT, several targets | 15 (29 units), 1 in k ≥ 2 | the same | 0 |
| REENACT, range | 7, 1 in k ≥ 2 | the same | 0 |
| REENACT, context-checked (opening; opening and closing) | 17; 10 | the same | 0 |

The special events are listed one by one in `inventory/inventory.json` (`special`).

### 6.2 Coverage

Columns: **Lean** the lifecycle model (`formal/lifecycle`: `Op.replaceText old new all`,
`Op.simText`, `Op.replaceTitle`, `Op.reenact`, one target, the whole subtree, byte-exact
occurrences); **differential** the lifecycle tables and random differential (`driver.c`: one target,
whole scope, `all` flag, REPLACE_TITLE, REENACT, substitutions over texts of up to six tokens) and, for
layout, formal/match's differential of the matcher alone; **mutants** formal C mutants (lifecycle,
match) and the engine's test mutants (`tools/apply_mutants.py` against `test/test_apply.c`);
**harness** this branch (every permutation and every order of the real instructions holding such an
event).

| Kind | Lean | Differential | Mutants | Harness |
| --- | --- | --- | --- | --- |
| ReplaceText, whole, once, single target | yes | yes | yes (`exactly-once-removed`, `replace-text-resolving-content`, …) | yes (34 C / 4 A, B events in k ≥ 2) |
| every occurrence | yes (`all`) | yes | yes (`exactly-once-removed`) | **no event** |
| substitution (shared target), exact | yes (`simText`) | yes (`iordTable`, random) | yes (7 `simul-*`) | yes (§ 9 (2) A, B, C; § 9 (3) C; § 297 (4) C) |
| sentence scope | **no** | **no** | test mutant `sentences unsplit` | yes (§ 9 (3) in § 175, C; held in A, B) |
| sentence scope inside a substitution | **no** (`simText` is whole-subtree) | **no** | **none specific** | yes (C § 175) |
| closing scope | **no** | **no** | test mutant `closing scope as opening` | yes in C (§ 150, § 40: refused in every order); A, B k = 1 only |
| opening, title scope (ReplaceText) | **no** | **no** | `closing scope as opening`, `scope check removed` (tests) | **no event** |
| layout-equivalent match, alone | matcher only (`formal/match`), not in the lifecycle | matcher only | 12 match mutants | A, B § 188: k = 1, **no order question** |
| layout-equivalent match inside a substitution | **no** (`simText` sites are byte-exact) | **no** | **none** | yes (C § 9 (3) s2 in § 175) |
| context-checked ReplaceText | **no** | **no** | `context ignored`, `context checked when uncertain` (tests) | **no event** |
| ReplaceText with several targets or a range | **no** | **no** | `range endpoints unchecked` (tests, ranges in general) | **no event**; the substitution never joins them (`sim_rep`) |
| nested targets of one instruction (§ 9 and § 9 (2)) | order treatment only | **no** | **none** | **no event** (simul § 6) |
| REPLACE_TITLE | yes | yes | `content-only for a title change` (tests) | yes (C § 175: subtitle 5, `title_apart`) |
| REENACT, single target | yes | yes | yes | yes |
| REENACT, several targets / range | **no** (one target) | **no** | `range endpoints unchecked` (tests) | yes for the 2 events in k ≥ 2 (A, B: 2019-210/02.txt #206 range, 2020-150/05.txt #25 several); the other 20 k = 1 |
| REENACT, context-checked | **no** | **no** | `context ignored`, `context refusal raising existence` (tests) | yes for the 3 events in k ≥ 2 (A, B: 2020-150/05.txt #25, 2024-053/08.txt #18, 2024-119/03.txt #15); the other 24 k = 1 |
| held replacement | yes (`certain`, `co`) | yes | yes (typed, inventory mutants) | yes (A, B § 9 (3)) |

### 6.3 Gaps

1. **Scoped replacements are outside the model**: sentence and closing scope (8 events in A, B; 4 in C)
   are tested by `test_apply` and its mutants only; no Lean definition, no differential.
2. **A substitution of scoped or layout-matched replacements is outside the model and has no mutant**:
   C's § 9 (3) pair (sentence scope, one member layout-matched) is the only real case; `simText` is
   whole-subtree and byte-exact. The harness shows it order-free (§ 175, all 10! inputs) but checks
   nothing about its value against a reference.
3. **Layout-equivalent matching is modelled only as the matcher** (`formal/match`); its composition
   with the lifecycle (refusals, substitution sites) is not modelled.
4. **Several-target and range unit replacements (REENACT) are outside the model** (22 events in A, B);
   test mutants only.
5. **Context-checked unit replacements are outside the model** (27 events in A, B); test mutants only.
6. **Kinds the engine handles but no input holds** (every-occurrence, opening and title scope, context-
   checked or several-target or range ReplaceText, nested targets of one instruction): no real
   evidence; their only checks are the tests above.
7. The harness covers order, not value: for every kind it shows that no input order or execution order
   changes the engine's result; it does not show that result correct.

## 7. Checks

| Check | Result |
| --- | --- |
| `make -j8 check` | pass at 0b73015 and again on the final tree (81c230b plus the `--fixture-kmax` option), including `iorder_perm.py --self-test` |
| `make lint` (Homebrew clang-format 22.1.8) | pass |
| `make sanitize` (Homebrew LLVM clang, ASan + UBSan; includes the harness self-test) | **pass**: no sanitizer report; the harness self-test passes under ASan + UBSan (`build/san/iorder-perm`); gold sets wrong_confident 0 (working tree between 0b73015 and 81c230b: without `--mode canon` and `--stride`) |
| harness compile with GCC 14 and x86_64-w64-mingw32-gcc, the Makefile's warnings, `-Werror` | clean (compile only) |
| formal (CBMC, Lean) | not needed and not run: no source of any area changed |

**Not run here:** Linux GCC and Windows builds and tests (CI); `make thread-sanitize`, `make fuzz`;
the harness on the consensus replays' event files, leave-one-out, increments, `nogeometry`, C-v31.

## 8. Limits and open decisions

1. TV/2022/74 § 150 and § 175 were run in the combined variant only (array and ids permuted together);
   the separate array and file variants were run for k ≤ 7.
2. Only the canonical run's state before each instruction is used. In a block of several interacting
   instructions, `comp_orders` runs an instruction from other states; those starts are not enumerated.
   Block-level orders are the `order` workstream's (`mt_p23_order.py permute`); block-level mutants
   (`same-date-order-ignored`, `precedence-*`, …) are outside this harness.
3. The order check's items come from a copy of `step_group`'s item code; it is checked against the
   engine on every instruction (`items_check`), but a fault in item formation is seen as a copy
   mismatch, not as an independent reference.
4. The schedule is a copy of `cik_ap_run`'s; the replay check guards it (and catches
   `iorder-gather-dropped` that way, § 5).
5. Open: whether a substitution's change records should be listed in canonical order instead of by
   event id (§ 4.2). Changing it is an engine change (lifecycle source map, tables, Lean `rkey`).
6. Mutant runs on real data stop at k ≤ 7 (A, B) and k ≤ 4 (C): the real instructions above have no
   orders that disagree, so only the fixture exhibits most order faults.

## 9. Data (`eval/a3/p23/perm/`)

- `engine/` (harness at 0b73015, the § 175 and A, B runs), `engine2/` (81c230b: the other C runs,
  § 150), each with `COMMIT` and `SHA256`.
- `runs/`: `batch.sh` (A, B, C; C stopped at § 150), `batch2.sh` (C without the two k = 10
  instructions), `batch3.sh` and `c44one.sh` (§ 150; `batch2.sh`'s xargs line for it was too long),
  logs, `A.json`, `B.json`, `C-rest.json`, shard outputs, `C44/` (canon, sem, sampled input).
- `inventory/`: `inventory.py`, `census-{A,B,C}.jsonl`, `inventory.json`.
- `mutants/`: logs and JSON of the mutant runs. `list/`: the instruction listings. `checks/`: make logs.

## 10. Commits and CI

- 0b73015 harness and fixture; 81c230b census, canon mode, stride, fixture carriers; the receipt and the `--fixture-kmax` option are not committed: signing timed out (the GPG agent's passphrase cache expired; § 10).
  Both commits are signed (G). No engine source changed. The branch was not pushed: the receipt commit
  needs a signature first, and the branch is pushed once. No CI run yet.
