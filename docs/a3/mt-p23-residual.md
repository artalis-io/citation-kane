# A3 Phase 2.3, workstream `resid`: the machine-readable residual inventory

The residual inventory is a permanent engineering artefact. Its regeneration and `diff` are a standing
step of every integration (§ 6). The tool is statute-agnostic; the statute comes from a profile (§ 2).

Status: **tool and data.** Dated 2026-12-25. Branch `fix/a3-p23-resid` from `feat/a3-p23-int` at d3f3d02
(integration 4). Data (not in Git): `eval/a3/p23/resid/` in the data tree.

**Framing.** The counterfactual levels below (A 451 or 455 of 510; C 474 or 478 of 513) are *the current
defensible ceiling under the identified mechanisms and available evidence*. We have not established an
intrinsic ceiling on reconstruction from the gazette. A level counts provisions whose every required
route is in the level. It is a projection, not a measurement of an implemented mechanism, and a
determination is not a correctness claim.

What was and was not touched:
- No engine C file, ledger, `formal/` file, registered output or threshold was changed. No earlier run
  directory or receipt was changed. The int4, ceil, dep2 and dep data were only read.
- No evaluation truth was opened. Nothing under `p23/heldout/` or `njt/` was read, and nothing was
  scored. The calibration draw was not run, and geometry stays gated.
- In Git:
  - the tool `tools/mt_p23_residual.py`;
  - its registration as a consumer of the run validator (`tools/a3_run_guard_check.py`, `CONSUMERS`);
  - its self-test in `make check`;
  - the registry `docs/a3/mt-p23-residual-registry.json` and the Mt. statute profile
    `docs/a3/mt-p23-residual-profile-mt.json`;
  - the schema `docs/a3/mt-p23-residual-schema.md`;
  - the int4 inventory `docs/a3/mt-p23-residual-int4.json`;
  - this receipt.

## 1. In brief

- **The inventory** (`cik-a3-residual/2`; compatibility in the schema) covers every undetermined changed provision of int4 at
  2026-12-31, per mode: A 105 of 510 and C 74 of 513, plus the 520 common denominator (A 415, C 445,
  either 456, as int4's census). Each provision has:
  - its undetermined grid dates;
  - its blocker chains;
  - its earliest unresolved dependency (or an explicit multi-root list);
  - the required evidence, category and route status for every root it reaches;
  - its provenance.

  A per-root view lists each root's downstream provisions (the transitive closure) per mode.
  A cause view gives the residual by category and by independent root cause, counting roots as well
  as provisions (§ 3.1).
- **Reconciliation with the ceiling receipt** (`fix/a3-p23-ceil` c339c9f): **full agreement.**
  - Static roots: identical for all 105 A and 74 C provisions.
  - The three counterfactual levels: identical sets.
  - The residual category of each of A's 55 and C's 35: identical (§ 4).
- **Residual conservation** (`diff`, the lead's integration criterion):
  - Every newly determined provision must have been in the previous residual, and every route it
    needed must now be `implemented`. Otherwise it is UNRECONCILED and the tool exits 1, as it does
    for a newly undetermined provision.
  - int4 against itself: 0 failures.
- **Published early** in the data tree for the `mech` and `own2` agents:
  `eval/a3/p23/resid/int4-residual.json`, schema `cik-a3-residual/2`, sha256 `24d4adf4…04c6`. It is
  identical to the committed `docs/a3/mt-p23-residual-int4.json`.
  - The first publication (`cik-a3-residual/1`, sha256 `9bcc1be1…0358`) is kept as
    `int4-residual.v1.json`.
  - `diff` of v1 against v2: 0 failures, so every `/1` field is unchanged.

## 2. Method

- **Runs.** `int4-A` and `int4-C` (the consensus final runs), opened with `Guard.open`. Both
  `qualified`. Engine 16aecf7, binary sha256 `161bfee7…331e`. Configuration records
  `{date_context, line_evidence, status ok}` with 270 (A) and 308 (C) events with lines.
- **Statute profile.** `docs/a3/mt-p23-residual-profile-mt.json` supplies everything statute-specific:
  - statute TV/2012/1 and the accepted base text sha256, checked against both runs' manifests;
  - the date 2026-12-31;
  - the population rule `w5-ledger-v2`;
  - the fixed reference populations, with declared denominators 510 and 513 (checked);
  - the instrument index.

  The tool itself names no statute. A Pp. inventory needs a Pp. profile and registry, and new code
  only if neither population rule (`w5-ledger-v2`, `reference`) fits.
- **Population.** W5's rule (`mt_p23_dep.population`, ledger v2 for "changed" only).
  - The fixed denominator is the reference population `p23/dep/population-{A,C}.json`: its changed
    `det`/`undet` units, 510 and 513.
  - Determined means `det` or determined `dead`. At int4: A 405, C 439.
- **Blocker graph.**
  - The shared tracer (`mt_p22_own_breakdown.Tracer`, the engine's `cik_ap_full_det` rule) is
    subclassed only to record the edges it walks. A propagation keeps its event as a node.
  - Checked on every build: acyclic, no edge out of a root, every undetermined provision reaches a
    root, and the reached roots equal the tracer's.
  - `--check-static` compared every provision's roots with ceil's `static-{A,C}.json`: equal for all
    179.
- **Earliest unresolved dependency.** The reached root with the earliest date: the event's effective
  date, else its promulgation; a base dispute counts as the base. At int4, 19 A provisions have a tie,
  listed in full:
  - the 18 § 135 provisions: two disputes of one payload, TV/2013/103 § 8 (11);
  - § 9 (3): two held operations of TV/2013/252 § 175 (34) b).

  C has none.
- **Requirements.**
  - Each reached root is matched to the registry by its semantic key, which is stable across heads
    and modes: `kind|instrument|carrier[|top][|refusal]`.
  - A root reached only through a cuttable event takes the cheaper of the cut and its own route. A
    cuttable event at int4 is one of mode C's single carriers, TV/2022/74 § 150 and TV/2024/57 § 20
    (point attribution).
  - Roots that a replay exposed behind a static root are added as `revealed`:
    - TV/2021/79 § 12 (1) on § 44/A, in both modes;
    - TV/2013/252 § 175 (14) on § 83 (1).
  - The provision's status is its worst requirement's status. Its category is the hardest among the
    binding items.
- **Registry.**
  - It is the ceiling receipt's classification (§§ 4–6) and dep2's, recorded per root.
  - Per-provision routes only where a property is measured per provision: value invariance across
    owners (AG), the § 101 (1) j) hyphen signal (CAL), and the § 50 points (PA).
  - An unlisted root is `unclassified`. None at int4.

## 3. The int4 inventory: summary (2026-12-31)

**By category and status of the binding route** (fixed denominators):

| Category | Status | Binding route | A | C |
| --- | --- | --- | ---: | ---: |
| engineering | approved-unimplemented | T (inventory witness) | 18 | |
| engineering | approved-unimplemented | C71 (compound subtitle insertion) | 7 | |
| engineering | approved-unimplemented | AG (ownership agreement) | 6 | 6 |
| engineering | approved-unimplemented | AG + C71 (§ 44/A, § 44/A (1) a) ab)) | 2 | |
| engineering | approved-unimplemented | SR (single-root) | 4 | |
| engineering | approved-unimplemented | N99 (§ 99 narrowing) | 4 | |
| engineering | approved-unimplemented | AB (Constitutional Court time) | 3 | |
| engineering | approved-unimplemented | PR (payload repair) | 2 | |
| engineering | deferred (ledger v3.3) | PA (point attribution) | | 21 |
| engineering | deferred (ledger v3.3) | C71C (compound targets) | | 8 |
| evidence | deferred (calibration draw) | CAL | 4 | 4 |
| evidence | deferred (external adjudication) | OWNER-ADJ (owner undecided, or owner-dependent wording) | 11 | 10 + 1 (with C71C) |
| evidence | none-known | LAYOUT-UNQ (issue cannot qualify) | 36 | 18 |
| evidence | none-known | LAYOUT-UNASSESSED (2016-088) | 1 | 1 |
| evidence | none-known | HYPHEN (§ 298 (5)) | 1 | 1 |
| evidence | none-known | BASE-TYPO | 3 | 3 |
| legal_interpretation | deferred (external adjudication) | LEGAL | 2 | 1 |
| source_acquisition | none-known | SOURCE (issue 2023-187) | 1 | |
| | | **total** | **105** | **74** |

- **Totals by category:** A: engineering 46, evidence 56, legal 2, source 1. C: engineering 35,
  evidence 38, legal 1.
- **Totals by status:** A: approved-unimplemented 46, deferred 17, none-known 42. C:
  approved-unimplemented 6, deferred 45, none-known 23.
- **In C, the 21 PA provisions:**
  - the 4 § 50 points;
  - 8 behind TV/2022/74 § 150's carrier, which reads § 298 (5);
  - the 4 § 99 (3) provisions, which also need N99;
  - 5 behind TV/2024/57 § 20's carrier, which reads § 115 (2).

**Counterfactual levels** (the current defensible ceiling under the identified mechanisms and available
evidence):

| Level (registry) | Routes | A /510 | C /513 |
| --- | --- | ---: | ---: |
| measured int4 | | 405 | 439 |
| non-geometry without ownership | T, C71, AB, PR, SR, PA, C71C | 439 | 462 |
| non-geometry | + N99, AG | 451 | 474 |
| with qualifying calibration (*draw not run*) | + CAL | 455 | 478 |

**Per root** (53 roots in A, 38 in C; 53 semantic keys: § 9 (3)'s two held operations share one). The A and C columns count downstream provisions,
the transitive closure.

| Root (semantic key) | Issue | Route | Status | Category | A | C |
| --- | --- | --- | --- | --- | ---: | ---: |
| `O\|TV/2013/103\|§ 8 (11)\|§ 135 (1)` and `…\|§ 135 (2)` | 2013-103 | LAYOUT-UNQ | none-known | evidence | 18 | |
| `H\|TV/2018/116\|§ 13`, `H\|TV/2022/5\|§ 64` | 2018-207, 2022-088 | HYPHEN (C: 12 of 13 by the PA cut) | none-known | evidence | 1 | 13 |
| `O\|TV/2012/86\|§ 85 (44)\|§ 294 (1)` | 2012-080 | OWNER-ADJ (j)–n): AG) | deferred | evidence | 7 | 7 |
| `H\|TV/2021/130\|§ 74` | 2021-231 | T | approved-unimplemented | engineering | 13 | |
| `R\|TV/2013/245\|§ 71 (1)\|label` | 2013-218 | C71C (§ 50 points: PA) | deferred | engineering | | 13 |
| `H\|TV/2013/245\|§ 71 (1)` | 2013-218 | C71 | approved-unimplemented | engineering | 10 | |
| `O\|TV/2022/74\|§ 129\|§ 115 (2)` | 2022-211 | OWNER-ADJ (C: 5 by the PA cut) | deferred | evidence | 2 | 7 |
| `O\|TV/2019/126\|§ 82\|§ 99 (3)` | 2019-210 | N99 | approved-unimplemented | engineering | 4 | 4 |
| `H\|TV/2013/245\|§ 71 (2)` | 2013-218 | T | approved-unimplemented | engineering | 4 | |
| `O\|TV/2016/23\|§ 2 (1)\|§ 101 (1)` | 2016-053 | OWNER-ADJ (j): CAL) | deferred | evidence | 2 | 2 |
| `H\|H/2014/AB/17`, `H\|H/2023/AB/22` | 2014-076, 2023-141 | AB | approved-unimplemented | engineering | 3 | |
| `H\|TV/2019/34\|§ 100 (4)` | 2019-063 | PR | approved-unimplemented | engineering | 2 | |
| 16 TV/2012/86 § 85 payload disputes (§ 134 (1), § 135 (4), § 143 (1), § 205 (1), § 216 (1), § 222 (1), (2), § 227 (3), § 262 (3), § 276 (1), § 279 (1), § 294 (1) g), h), § 85 (1), § 99 (2)) | 2012-080 | LAYOUT-UNQ | none-known | evidence | 16 | 16 |
| TV/2013/103 § 8 (28), TV/2015/17 § 2 | 2013-103, 2015-041 | LAYOUT-UNQ | none-known | evidence | 2 | 2 |
| TV/2016/67 § 124 | 2016-088 | LAYOUT-UNASSESSED | none-known | evidence | 1 | 1 |
| 6 more payload disputes (TV/2012/86 § 85 (25), (28), (39) on § 276 (2); TV/2013/103 § 8 (2); TV/2013/252 § 175 (6); TV/2022/74 § 122) | | OWNER-ADJ | deferred | evidence | 6 | 6 |
| TV/2022/74 § 128, § 133 (2), § 146 (1) | 2022-211 | CAL | deferred | evidence | 3 | 3 |
| base § 2 (2), § 83, § 146 (3) | base | BASE-TYPO | none-known | evidence | 3 | 3 |
| `R\|TV/2017/197\|§ 321 b)\|absent`, `R\|TV/2012/86\|§ 85 (19)\|context` | 2017-216, 2012-080 | LEGAL | deferred | legal_interpretation | 2 | 1 |
| H/2025/AB/1, TV/2013/252 § 175 (34) b), TV/2021/101 § 140, TV/2026/34 § 209 | | SR | approved-unimplemented | engineering | 4 | |
| TV/2019/110 § 79 | 2019-206 | T | approved-unimplemented | engineering | 1 | |
| `H\|TV/2023/109\|§ 48` | 2023-187 | SOURCE | none-known | source_acquisition | 1 | |

The full per-root table (one row per key) is `root_view` in the inventory.

### 3.1 By category and independent root cause (`cause_view`)

A cause is a semantic root key, or the cut event for a cut. **Shared** means the cause binds more than
one provision in a mode. A provision with several causes is counted under each.

**Outside the highest level** (with qualifying calibration: the 55 A and 35 C residual provisions):

| Category | Provisions A / C | Independent causes | Shared | Single-provision | Causes by route |
| --- | ---: | ---: | ---: | ---: | --- |
| evidence | 52 / 34 | 36 | 4 | 32 | LAYOUT-UNQ 19, OWNER-ADJ 11, BASE-TYPO 3, HYPHEN 2, LAYOUT-UNASSESSED 1 |
| legal_interpretation | 2 / 1 | 2 | 0 | 2 | LEGAL 2 |
| source_acquisition | 1 / 0 | 1 | 0 | 1 | SOURCE 1 |
| **total** | **55 / 35** | **39** | **4** | **35** | |

- **The 4 shared causes:**
  - the two disputes of TV/2013/103 § 8 (11), which jointly bind the 18 § 135 provisions in A
    (issue 2013-103, layout, cannot qualify);
  - TV/2012/86 § 85 (11) on § 134 (1): 2 provisions;
  - TV/2022/74 § 129 on § 115 (2): 2 provisions, owner undecided.
- **Single-provision causes.** All 35 others bind one provision each. 35 of the 39 bind in both modes.
- **Joint causes.** 20 A provisions and 2 C provisions have more than one cause:
  - the 18 § 135 provisions;
  - § 298 (5): two hyphen holds;
  - § 83 (1): its owner and the revealed TV/2013/252 § 175 (14).
- **What this tells the review.** At the highest level the residual is almost entirely one evidence
  item per provision. Apart from the 2013-103 payload, no single piece of evidence moves more than two
  provisions in a mode. This is a limit set by the evidence we hold under the identified mechanisms,
  not an engineering backlog: no engineering cause remains at this level.

**Binding (worst status), all undetermined provisions** (A 105, C 74): 59 independent causes.

| Category | Provisions A / C | Causes | Shared |
| --- | ---: | ---: | ---: |
| engineering | 46 / 36 | 17 | 11 |
| evidence | 56 / 38 | 39 | 5 |
| legal_interpretation | 2 / 1 | 2 | 0 |
| source_acquisition | 1 / 0 | 1 | 0 |

- **The engineering causes are concentrated.** 17 causes cover 46 A and 36 C provisions. 11 of them
  are shared: T's TV/2021/130 § 74 binds 13; C71 on TV/2013/245 § 71 (1) binds 9 in A, and C71C or PA on its ledger record binds 13 in C;
  PA's TV/2022/74 § 150 carrier binds 12.
- **Outside the non-geometry level without ownership:** the engineering left is 3 causes and 12
  provisions per mode, all ownership (N99, and AG on two disputes).

Full lists are in `cause_view` (`binding`, and `outside:<level>` for each level).

## 4. Reconciliation with the ceiling receipt (task 3)

Script: `resid/reconcile_ceil.py`. It reads the inventory and ceil's `analysis.json` and
`ag-final-{A,C}.json`. Output: `int4-reconcile-ceil.json`.

| Check | A | C |
| --- | --- | --- |
| Undetermined set and static roots (`--check-static`) | 105 = 105, every root set equal | 74 = 74, every root set equal |
| Level "non-geometry without ownership" vs ceil `NG without ownership` | 34 = 34 | 23 = 23 |
| Level "non-geometry" vs ceil NG ∪ AG (value-invariant, layout-free) | 46 = 46 | 35 = 35 |
| Level "with qualifying calibration" vs ceil NG + strata ∪ AG + cal | 50 = 50 | 39 = 39 |
| Residual at that level vs ceiling § 6 tables (provision by provision) | 55 = 55, 0 disagreements | 35 = 35, 0 disagreements |

**Differences explained.** No set differs. Three points of representation differ, by design:

1. **Earliest root ≠ binding root.**
   - The inventory's earliest root is a time-ordered fact of the graph. The ceiling's binding root is
     what remains once every mechanism of a level is applied. The inventory has both: the earliest
     root, plus every requirement with its route.
   - In A they differ for one provision. § 44/A (1)'s earliest root is TV/2013/245 § 71 (1) (C71). It
     stays residual through the revealed owner of TV/2021/79 § 12 (1) (owner-dependent wording).
   - In C, § 99 (3)–(3c)'s earliest root is the § 298 (5) hyphen hold (2019-01-01), reached through
     TV/2022/74 § 150's carrier. The PA cut resolves that path, and N99 the ownership root, as the
     ceiling's "N99: 4 with PA".
2. **Two ceiling categories map to three registry routes.**
   - The ceiling's "layout reading not assessed" (2) is LAYOUT-UNASSESSED (§ 104 (2) d)) plus HYPHEN
     (§ 298 (5)).
   - Its "owner-dependent wording" (1) is OWNER-ADJ reached through a revealed root.
   - The reconciliation script maps them back and compares exactly.
3. **One route per root and provision.**
   - In C the § 50 points are resolved by PA or by C71C (the ceiling's "overlap: the 4 § 50 points").
   - The registry records PA. Both routes lie in the same levels, so no count changes.

The full undetermined sets at int4 (A 105, C 74) are the ceiling's static sets.
- **A:** the 50 outside the 55 are the 455 level's 34 + 4 (N99) + 8 (AG) + 4 (CAL).
- **C:** the 39 outside the 35 are 23 (PA, C71C) + 4 (N99 with PA) + 8 (AG) + 4 (CAL).

## 5. Residual conservation (`diff`)

- **Rule.** A provision determined in the new inventory and not in the previous one is reconciled
  only when:
  - it was in the previous residual, and
  - every route of its previous requirements (roots, cuts and revealed roots, downstream recoveries
    included) has status `implemented` in the new inventory's routes.
- **Recording.** Each reconciled provision records:
  - its previous earliest roots;
  - its root keys;
  - whether the recovery was downstream (a root with more than one provision).
- **Failures.** Exit 1 for any unreconciled provision or any newly undetermined one. Reclassified,
  resolved and new roots are listed.
- **Integration procedure.**
  - First mark each merged mechanism's route `implemented` in the registry, in its own commit.
  - Then run `build --previous docs/a3/mt-p23-residual-int4.json`.
  - A recovery through a route still `approved-unimplemented` fails, and so does any recovery
    outside the residual.
- **Self-test** (planted, in `make check`):
  - recoveries by an implemented route reconcile;
  - a downstream recovery is attributed to its root;
  - a recovery whose route is not implemented is UNRECONCILED;
  - a recovery whose root has no registered route is UNRECONCILED;
  - a determination outside the previous residual is UNRECONCILED;
  - a newly undetermined provision fails.

## 6. Regeneration: a standing step of every integration

Every integration (Mt., and any later statute) regenerates the inventory and diffs it against the
latest committed one before its receipt is written. From the integration worktree, with `$DATA` the
data tree and `$RUNS` the integration's run directory:

```
python3 -I tools/mt_p23_residual.py build --data "$DATA" \
  --profile docs/a3/mt-p23-residual-profile-mt.json \
  --a "$RUNS/<name>-A" --c "$RUNS/<name>-C" \
  --registry docs/a3/mt-p23-residual-registry.json --label <name>-<head> \
  --previous docs/a3/mt-p23-residual-<latest>.json --diff-out <out>/diff.json \
  --out <out>/residual.json --graph-out <out>/graph.json
```

1. **Before the build, update the registry, in its own commit:**
   - set a route's status to `implemented` when its mechanism is merged and run;
   - classify any new root.

   The build lists unclassified roots in `summary.unclassified_roots`. They must be classified, never
   left to default.
2. **Run the build.** It stops if a run's base text is not the profile's statute, or if a fixed
   denominator differs from the profile's. It exits 1 when `diff` fails. Each failure is either a
   regression or a recovery without an implemented route. It is explained before the integration
   proceeds.
3. **Record the results in the integration receipt:**
   - the diff counts (newly determined, reconciled, unreconciled, newly undetermined, roots resolved,
     new and reclassified);
   - the `cause_view` totals.
4. **Commit the new inventory** beside the previous one as `docs/a3/mt-p23-residual-<name>.json`. A
   dated inventory is never rewritten. The next integration diffs against the latest.
5. **Another statute** uses its own profile (`cik-a3-residual-profile/1`) and its own registry,
   following the same steps.

The int4 build script is `resid/regen.sh`. It writes:
- `int4-residual.json`, identical to the committed file;
- `int4-graph.json`;
- `int4-reconcile-ceil.json`;
- `int4-selfdiff.json`.

## 7. Checks

| Check | Result |
| --- | --- |
| `mt_p23_residual.py --self-test` (28 planted cases) | pass. Cases: downstream closure through an event; single earliest root, and a tie as an explicit list; every provision has one earliest root or a list; binding category; an unclassified root not guessed; a cut taken only when cheaper; level counts; a root removed changes the downstream sets; a cycle rejected; a provision with no root rejected; an edge out of a root rejected; a better cut taken; the six `diff` cases (§ 5); a local path refused; carrier normalisation; the cause view (roots counted, shared and joint causes, a level's remaining causes); the statute profile (an absolute path refused, the statute bound to the run, another statute's run refused) |
| Guard static check (`a3_run_guard_check.py --lint`) | pass (153 tools) |
| Negative controls, new consumer (`--controls --only residual`) | 17/17 as required (2 run slots) |
| Bypass mutants (`--mutants --only residual`) | 3/3 caught: unvalidated, silent legacy fallback, first run only |
| `check` on the int4 inventory | valid. No local path. No gazette text: every string is an address, a designation, a code, an issue id, a digest or the registry's own wording; the only non-ASCII letters are in `alcím` addresses |
| `make -j8 check`, `make lint` | pass (§ 7.1) |
| Formal, sanitizers | no C changed: none due, none run |

### 7.1 Build checks

Both were run here (Apple clang, macOS arm64) and **passed**. Logs: `resid/make-check.log`,
`resid/make-lint.log`.
- **`make -j8 check`:**
  - the residual self-test (28 cases);
  - the guard lint self-test and lint (153 tools);
  - guard controls: 557/557 over 33 consumers, the new one 17/17;
  - guard mutants: 83/83 caught, the new consumer 3/3;
  - every other suite as on int4.
- **`make lint`:** pass.

Linux (GCC) and Windows run on CI only.

## 8. Limits

- **Statute-specific code still shared.** Two pieces are named, not hidden:
  - The population rule `w5-ledger-v2` is the Mt.'s (`mt_p23_dep.population`).
  - The shared tracer (`mt_p22_own_breakdown`) labels Mt. amendments' root classes `inventory_mth`.
    Those labels go into `classes` only; routes, categories and counts do not use them.

  A Pp. build would use `reference` or a new named rule.

- **The registry is a transcription of the ceiling receipt's classification, not a new analysis.**
  - The counterfactual knowledge behind it (which provisions a mechanism resolves, value invariance
    across owners, revealed roots) comes from ceil's and dep2's replays. It is not recomputed here.
  - A later head's revealed roots are known only once someone replays them.
- **Tie-breaking.** One route is recorded per (root, provision). Equivalent alternatives in the same
  levels are not listed (C's § 50 points: PA or C71C).
- **Cuts take a path, not a provision.** A cut applies only to roots reached exclusively through
  cuttable events. A root with any direct path keeps its own route (C's § 298 (5)).
- **Population.** The fixed denominator is the reference population from `p23/dep`. A unit that leaves
  the changed population at a later head is listed by `diff` (`left_population`), not counted.
- **Not done.**
  - No replay was run.
  - The ownership consensus (`own`) is not on int4. AG and N99 stay approved-unimplemented.
  - "none-known" means that no plan is registered to obtain the evidence. It does not mean that no
    method could exist; for example, issue 2023-187 could be acquired.

## 9. Data (`eval/a3/p23/resid/`)

| File | Content |
| --- | --- |
| `int4-residual.json` | the inventory (= `docs/a3/mt-p23-residual-int4.json`) |
| `int4-graph.json` | the blocker graphs (nodes, edges, per-date status) |
| `int4-reconcile-ceil.json`, `reconcile_ceil.py` | § 4 |
| `int4-selfdiff.json` | `diff` of int4 against itself: 0 failures |
| `int4-residual.v1.json` | the first publication (`cik-a3-residual/1`); `diff` against v2: 0 failures |
| `regen.sh`, `regen.log`, `build.log` | the build |
| `make-check.log`, `make-lint.log` | § 7.1 |
