# A3 Phase 2.3 `prov`: provenance in the canonical order of the original events

Status: **experimental development result.** Dated 2026-12-23. Branch `fix/a3-p23-prov` from f2f707a
(int3: guard + grp + simul + receipt). Data (not in Git): `~/artalis.io/data/citation-kane/eval/a3/p23/prov/`
(§ 9). No evaluation truth was opened and nothing was scored. No ledger, threshold, earlier run directory
or receipt was changed. The lead approved listing provenance change records in canonical event order.

## 1. Question and answer

The `perm` harness (docs/a3/mt-p23-perm.md § 4.2) found that the change records of a simultaneous
substitution follow the members' event ids. Event ids are event-file line indices, so the order of the
records changed when the file listed the replacements in another order. This branch makes provenance
independent of event ids and input order, by one general rule.

- **The rule.** Wherever the engine emits provenance for the members of one simultaneous substitution,
  it emits it in the canonical order of the original events: `iop_cmp`, the content order the canonical
  order of an instruction already uses. Among content-identical members the order falls back to the
  event id. This covers the per-unit change records and the skipped context checks (notes). The same
  rule names a substitution: its first member in that order, no longer its smallest id. That name is
  the event a refusal blocker, `instruction_order` or the applied-list key refers to.
- **Two dependences fixed, both general:**
  1. the change-record order (`sim_step`): the one `perm` found on real data;
  2. the substitution's name (`step_group`): found by a new fixture case (I10, a refused substitution)
     after the first fix. Before the change, the blocker of a refused substitution named its
     smallest-id member, so listing its replacements the other way round named the other event. This
     differs even after `perm`'s normalisation. No real run has a refused substitution, so no state
     file shows it.
- **Results.** The harness shows **0 raw differences** across every input-file order for A and B
  § 9 (2) and § 9 (3), for C § 175 (34), and for every other instruction of k ≤ 8 in A, B and C. Before
  the change, § 9 (2) in A and B had one raw difference. C § 175 (34) is k = 8 in int3's grouping
  (grp split § 175 (3)+(34)+(4)), and its full 8! was run.
- **Runs** A, B, C (v3.2 + `--primary`): **every unit-state file and every `applied.json` is byte-identical
  to int3's**, so the counts are int3's (A 405/510, B 405/510, C 433/513) and no determined value changes.
  - A, B: only the 40 `DATE.changes.jsonl` files from 2014-03-15 to 2026-12-31 change, in plain and in
    consensus runs. In each, the two `REPLACE_TEXT` records of § 9 (2) swap places (the same multiset
    of lines).
  - C: no state file changes. In the ledger the members' ids already follow canonical order.
- Exceptions to "0 raw" that remain: two **content-identical** operations (fixture I7) differ only by id,
  so which of them a record names can only follow the ids. No real instruction has such a pair
  (`perm` § 3: one class per operation everywhere).

## 2. The change

### 2.1 C (`src/apply/apply.c`)

- `sim_canon`: the members of a substitution in the order (`iop_cmp`, then id).
- `sim_step`: the context checks and their skip notes, and the change records (one per member and
  unit), are written in `sim_canon` order. Previously they followed `e->sim` order, the members sorted
  by id (the model's `rkey`). The assignment enumeration still reads the members in `rkey` order: its
  result does not depend on that order (`simul_perm`).
- `step_group`: the synthetic substitution event copies its first member in (`iop_cmp`, id) order
  (`*x = *mem[f0]`), no longer `mem[m0]`, the smallest id. Only the id differs: every other field the
  copy keeps is common to the members, and the rest is overwritten.

### 2.2 Model (`formal/lifecycle/LifecycleDefs.lean`)

- `ckey r = [r.pos] ++ lK r.old ++ lK r.new ++ [bn r.all, r.id]`. It is the C's `iop_cmp` on the fields
  in which one target's replacements can differ, with the id last. The driver renders one token as one
  byte and the model's `pos` as `pos[0]`, so the length-then-bytes order of `ibuf_cmp` is the model's
  length-then-tokens order.
- `simEv` names the substitution `((sortK ckey rs).headD rep0).id`, no longer `(rs.headD rep0).id`.
  `rs` is still `sortK rkey`. `simEv_perm` and `items_perm` are unchanged: their proofs rewrite `rs`,
  and the name is a function of `rs`.
- The model has no change records, so the record order (2.1, first point) is C-only. The C's tests and
  the harness check it (§§ 3, 4).

### 2.3 Tables, source maps

- The lifecycle driver, rebuilt from the new C, exports a table that differs from f2f707a's in
  **8 rows of `iordRows`**. These are the rows where a refused substitution's blocker names
  its first member by content, not its smallest id. The match and structure tables are byte-identical.
- `formal/lifecycle/LifecycleData.lean` is regenerated. The lifecycle, match and structure source maps
  were reviewed against `apply.c` and updated (`tools/formal.py --review`).

### 2.4 Mutants and tests

- New lifecycle C mutant **`simul-named-by-smallest-id`** (`*x = *mem[f0]` → `*mem[m0]`, theorem
  `iordTable`). Pre-check: the mutated C's driver exports exactly f2f707a's table, whose 8 `iordRows`
  the new model rejects. Lifecycle mutants 80 → **81**; CI 41 shards of at most two
  (`tools/test_formal_shards.py` passes).
- `test/test_apply.c` `test_prov`:
  - the § 9 (2) pair in both input orders: the change records come out in canonical order;
  - a refused substitution in both input orders: its blocker names the canonical first replacement.
- Two test mutants (`tools/apply_mutants.py`, **102/102 rejected**):
  - "substitution changes by event id" (records in member order again);
  - "substitution named by its smallest id".
- The harness rejects both "restore id order" mutants:
  - records by id: the harness self-test fails, fixture I1 raw differences in the file and combined
    variants (`mutants/changes-by-id.selftest.txt`);
  - name by smallest id: `iorder_perm.py mutants --only simul-named-by-smallest-id` reports it caught
    in fixture I10 (input file and combined variants, items check; `mutants/named.{log,json}`).

### 2.5 The harness on this branch

- The `perm` harness and tools were cherry-picked: 2fc7398, cdc6c16, 9cae89e, signed. One Makefile
  conflict with guard's check lines; both kept.
- guard's static check refuses a tool that takes `--events` without the run validator. So
  `tools/iorder_perm.py` now opens runs through `a3_engine_config.guard`: `run --events RUN/events.jsonl`,
  base defaulting to the run's `base.json`, and `mutants --real LABEL=RUN-EVENTS[,KMAX]`. It is
  registered in guard's `CONSUMERS`: controls 16/16, bypass mutants 2/2 caught.
- The fixture's events file is `fixture-events.jsonl`, since the run-output name is reserved to the
  validator. The fixture gains I10 (a refused substitution) and I11 (a substitution beside a deletion).
- The self-test now requires 0 raw differences in every variant for every fixture instruction but I7.

## 3. Raw invariance (the harness on the prov runs)

Engine c58a2e1, `perm`'s harness, sealed plain runs `prov-{A,B,C}-plain` (their events equal int3's).
Every permutation; variants array, file and combined. "raw" = byte for byte, after relabelling to the
original ids.

| Run | Instructions | raw (array / file / combined) | Note |
| --- | --- | --- | --- |
| A | 15 (k = 2) | 0 / 0 / 0 | § 9 (2) (2013-222/01.txt #1811), § 9 (3) (#1813, held): 0; at simul's engine § 9 (2) had 1 |
| B | 15 (k = 2) | 0 / 0 / 0 | the same (#1815, #1817) |
| C | 49 (k = 2–7; all but § 175 (34) and § 150) | 0 / 0 / 0 | every permutation, every variant; TV/2019/34 § 100 and TV/2022/74 § 151 at k = 7 |
| C § 175 (34) | k = 8: 40,320 permutations × 3 variants | **0 / 0 / 0** (cls 0, norm 0) | holds the § 9 (2) and § 9 (3) substitutions (the § 9 (3) pair sentence-scoped, one member layout-matched); its 6 items in all 720 orders agree with the engine's merge; 210 CPU s |

TV/2022/74 § 150 (C, k = 10) was not rerun: it has no substitution, so this change cannot reach it.
`perm` ran its full 10! at simul's engine, with 0 raw differences.

## 4. Runs A, B, C (v3.2 + `--primary`)

`prov_runs.py` is a copy of int3's runner. Changed: paths, the repository, one stage `prov` = c58a2e1
(engine from `git archive`), configurations `prov-{A,B,C}` with plains, the manifest version and the
tool name. Events are equal to int3's: A 2d3d1dc1…, B 1a41a5d0…, C 6530b161….

| Run | State files (145 each) | Identical to int3 | Differing |
| --- | --- | --- | --- |
| prov-A-plain, prov-A | 48 `DATE.jsonl`, 48 `DATE.applied.json`, 48 `DATE.changes.jsonl`, `engine-config.json` | 105 | 40 `DATE.changes.jsonl` (2014-03-15 … 2026-12-31) |
| prov-B-plain, prov-B | the same | 105 | the same 40 |
| prov-C-plain, prov-C | the same | **145** | none |

- In every differing file the lines are the same multiset. The only unit whose records move is
  § 9 (2). Its two `REPLACE_TEXT` records (TV/2013/252 § 175 (34) a)) now come out as follows:
  - first `cff416b9…` ("személyhez fűződő jog" → "személyiségi jog": shorter old words, canonical first);
  - then `e5efe550…` ("…joga" → "…joga").
  Before the change the order was reversed (smaller id first).
- `consensus.json` and `census.json` differ from int3's only in paths and the engine's identity
  (`inputs/engine`, `run`, `inputs/paths`). Unit states identical means the census, the counts and
  every determined value are int3's: **A 405/510, B 405/510, C 433/513 at 2026-12-31**.
- Collateral against int3: 0 newly determined, 0 newly undetermined, 0 changed values (no unit-state
  byte differs). Wall time: plains 471–524 s, consensus 4,681–4,888 s (load 80–130 from other jobs).

## 5. Checks

| Check | Result |
| --- | --- |
| `make -j8 check` (c58a2e1 tree) | **pass** (`apply_mutants.py` 102/102, `iorder_perm.py --self-test`, `test_formal_shards.py` 41 shards, guard controls and mutants) |
| `make lint` | **pass** (guard lint: 151 tools; clang-format 22.1.8) |
| `make sanitize` (Homebrew LLVM clang, ASan + UBSan) | **pass**: no sanitizer report; harness self-test under ASan + UBSan passes; gold sets wrong_confident 0 |
| lifecycle `--no-mutants` (shared lock, at c58a2e1) | **pass**: Defs 7.1 s, Data 1.5 s, `Lifecycle.lean` **2,843 s** (peak 3,131 MB), axioms pass, `lean --run` **100,000 cases, 0 disagreements**. A first attempt under load 120 was killed at its 7,200 s cap (peak 2,453 MB) without a proof error; rerun with an 18,000 s cap |
| match, structure `--no-mutants` | **pass**: match 157 s (100,000-case differential, 0 disagreements), structure 45 s; their tables byte-identical (§ 2.3) |
| lifecycle mutant `simul-named-by-smallest-id` | pre-checked (§ 2.4); not run in Lean here (CI shard) |

**Not run here:** the 81 lifecycle mutants in Lean (CI); Linux GCC, Windows (CI); `make thread-sanitize`,
`make fuzz`; C-v31 and the increments (only provenance order can change, and C's state files are
identical).

## 6. Limits

1. Content-identical operations of one instruction can be told apart only by their ids, so which one a
   record or a blocker names still follows the input order (fixture I7). No real instruction has such
   a pair.
2. The record order is outside the model (the model has no change records). Only the C test, its
   mutant and the harness check it.
3. The assignment enumeration inside a substitution still reads members in `rkey` (id) order. Its
   result is order-free by `simul_perm`, and the harness confirms it on the real substitutions.

## 7. Commits and CI

- 2fc7398, cdc6c16, 9cae89e: the `perm` harness (cherry-picked). c58a2e1: engine, model, table, tests,
  mutants, harness routing. This receipt. All signed. The commit with this receipt changes no
  engine, model or table file: the runs and checks above are c58a2e1's.
- CI run id: in the report (a commit cannot carry its own run).

## 8. Data (`eval/a3/p23/prov/`)

- `runs/`: `prov_runs.py`, `batch.sh`, `batch.log`, `prov-{A,B,C}` and `-plain`, `statediff.py`,
  `diff-*.json` (each against int3's run of the same name).
- `perm/`: the harness runs (`batch.sh`, `{A,B,C}.json`, shards, `C-175-34.jsonl`). `engine/`: the
  harness binary with `COMMIT` and `SHA256`.
- `formal/`: `formal.sh`, `formal2.sh`, logs (the first lifecycle attempt was killed at its 7,200 s cap
  under load: `lifecycle-attempt1-timeout.log`), the regenerated tables and the mutant pre-check driver.
- `mutants/`: the harness's mutant checks. `checks/`: make logs.
