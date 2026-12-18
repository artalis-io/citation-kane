# A3 Phase 2.1 integration: the corrections combined, container membership, evaluation runs (2026-12-18)

Status: **experimental.** Branch `feat/a3-p21-integration` (from `fix/a3-p21-ledger` 2b937fc).
Nothing here was scored: no reader answer, score file or `eval/a3/p21/eval/` was opened. Host:
macOS arm64, Apple clang (GCC 14 for the second build); Lean 4.19.0, one job at a time under the
shared lock. Data stays outside Git. The decisions of the combination are in
[mt-p21-integration](../design/mt-p21-integration.md); the container correction in
[design § 13](../design/mt-phase2-design.md).

## 1. Merges

| Commit | Branch | Conflicts |
| --- | --- | --- |
| 15a9d4f | `fix/a3-p21-base` (correction 4) | none |
| 1ed0fb8 | `fix/a3-p21-ownership` (correction 1) | none |
| e60359d | `fix/a3-p21-payload` (corrections 2-3) | split.c, apply.c/h, amend_apply.c, source map |
| 3e741ae | `fix/a3-p21-modec` (corrections 5-6, annulment of words) | mt_ledger_records.py |
| 5191cd6 | `fix/a3-p21-scope` (typed operations) | formal/lifecycle (all), apply.c/h, amend_apply.c, driver, census, Makefile, design |
| 941d995 | `fix/a3-p21-mth-timing` | none |
| 465442b | `fix/a3-p21-design` | none |
| af0340a | container membership (this branch) | – |
| 18c1fed | the combined model's proofs, `witness_scope_owner` | – |
| b0d6f65 | `fix/a3-p21-typed` (correction 7) | formal/lifecycle (all), apply.c/h, test_apply.c, amend_apply.c, apply_mutants.py, design |

Every conflict was resolved by combining both sides (the merge messages and the design note
list each one). No source branch was rebased or rewritten.

## 2. The combined model (`formal/lifecycle`)

| Check | Result |
| --- | --- |
| LifecycleDefs, LifecycleData | pass |
| Lifecycle.lean (every theorem of every branch, 79 listed) | pass, 671 s, peak 2.2 GB |
| Axiom check (tables and witnesses) | pass |
| `lean --run` differential, 100,000 random cases | 0 disagreements |
| Correspondence rows, regenerated from the merged C | 2,521: one 250, two 1,125, typ 285, own 840, mem 21 |
| C mutants of `checks.json` | see § 5 |

**Restated statements** (syntactic only; § 1 of the design note): `witness_scope` (fields `ex`,
`own`); the case splits of `eff_life_local`, `eff_x_self`, `pre_local`, `pre_res`,
`replacement_resolves`, `eff_text_x`, `coAlt_self`, `coKeep_x`, `eff_absent`, `lifecycle_wf`,
`life_change_eff` gained the new constructors; `scope_attributed` reads `markK_v`. The typed
branch's `textOp` is `wordOp` here (it now includes AnnulText). No hypothesis or conclusion of an
existing theorem changed.

## 3. Interaction checks

1. **Ownership × payload splitting.** Tests `test_payload_ownership` (a two-target re-enactment
   whose first paragraph's possible closing words hold a reference "(2) bekezdés": the boundary
   rule finds both units, the ownership rule disputes the last point's words, the paragraph's
   full text stays determined; with a block break the paragraph owns them). Corpus: against
   the single-branch runs, the merged engine (default inputs) differs from the Phase 2 baseline
   on 7,841 unit-dates in A and B, all explained by the ownership-alone or payload-alone runs
   except **§ 64 (3)** (14 unit-dates from 2023-01-01): the payload correction finds § 64 (3) and
   (4) correctly, and the ownership rule then leaves (3) e)'s trailing words ("… miatt került
   sor.", (3)'s closing words in the gazette) disputed between e) and (3); (3)'s full text is
   determined. The payload-alone engine put them in e) (determined, wrong). In C all 11,719
   differing unit-dates are explained by one branch. A range re-enactment over a possible owner
   is held (`uncertain_input`): range expansion reads values (conservative, unchanged).
   Compounds read existence (`compound_heads`), test `test_compound_ownership`.
2. **Atomicity × uncertainty recovery.** With independent instruction groups (mode C, 20 of 142
   groups split), every clearing of uncertainty in the cumulative run is by an established,
   certain, dated re-enactment or insertion of the unit or an ancestor whose existence was
   determined: census rule 6, 16 clearings, 0 unqualified (`int-all-C`, also `-typed`). The
   census reads existence from the new `existence_determined` field (ownership); before, every
   owner resolved by a re-enactment was flagged (7 in A/B, 8 in C on the ownership runs).
3. **Base-text corrections × provenance.** With `--fidelity` and `--labels view`, all 37
   recovered labels' byte spans hold the label in the original view file (checked by the driver
   and again here), each with the corrected view's span beside it; 316 payloads carry
   `span_original`. The corrected base split by the integrated splitter maps every one of 1,851
   unit spans back to the frozen view's split (`mt_base_fidelity.py tree`: 0 failures, every byte
   owned once). Self-test: two glued articles, one before the label.
4. **Typed destructive operations × ownership.** `witness_scope_owner` and the own rows' five
   new templates: AnnulText and DeleteText of disputed words on the last point, or AnnulText over
   the paragraph, are `input` (never applied to a guessed owner); AnnulUnit of the last point
   applies and the paragraph's full text is then not determined; an ANNUL carrying the words is
   refused `scope`.

## 4. Container membership (correction, af0340a, completed in b0d6f65)

- **Membership** from the base's document order, checked against the gazette reference
  (`tools/a3_members_check.py`): 446 units (299 sections, 118 subtitles, 24 chapters, 5 parts),
  **0 mismatches** on the frozen, ownership-split and corrected bases; 126 with membership read
  from list order.
- **Theorems:** `container_end_local` (a container's end ends exactly its own and its members'
  subtrees; existence frame outside), `membership_refused`, `witness_membership`; `memTable0`.
- **Mutants:** formal `container-end-not-propagated`, `membership-from-list-order`,
  `inserted-section-assigned-without-evidence` (memTable0); apply mutants for possible members
  not covered, an added heading ignored, the membership refusal skipped.
- **Census** (`int-all-C`, 48 dates): `container_end_members_live` 155 → **0**; §§ 223–227 are
  repealed from 2016-09-01 (§ 226 undetermined as before); silent unit-dates from scope 25 → 0
  (the words annulments and the chapter repeal). The census now attributes a member's end to its
  container's end (controls N10, two census mutants).
- **Found by the tables:** a refused untyped end of a container (an ANNUL carrying words) did
  not cover the members; it does now, as the model's nested subtree.

## 5. Mutants

| Set | Result |
| --- | --- |
| `tools/apply_mutants.py` (engine against `test_apply`) | 65/65 rejected |
| `tools/mt_scope_mutants.py` (driver tables, engine, census on real data) | 16/16 rejected (14 of the scope branch, 2 new census mutants for container ends) |
| `formal/lifecycle` C mutants (28: 8 Phase 2, 6 ownership, 3 scope, 3 container, 8 typed), each against its named table | 28/28 rejected, each by a `decide` that proved its table false |
| verify, accept, qualify, amend mutants (in `make check`) | all rejected |

Every commit passed `make check`, `make lint`, `make abi-check`, `make abbrev-check` and the GCC 14
build; `make sanitize` (Homebrew LLVM, ASan and UBSan) passed on b0d6f65. CI (Linux GCC, Windows)
has not run: nothing was pushed.

## 6. Evaluation runs (`eval/a3/p21/runs/`, `INDEX.json`)

35 configurations, each with events, states, applied lists, changes (engines that write them),
payload splits (payload and integrated engines), driver and run manifests (every digest, the
engine commit), the base split by the run's engine, and the scope census. Dates: Phase 2's 47
plus 2026-12-12. Script: `runs/p21_runs.py`.

- `baseline-*`: f5254f8 behaviour.
- Single corrections on f5254f8: `own-*`, `pay-*`, `scope-*` (typed events), `scope-engine-*`
  (registered events), `base-*`, `base-fidelity-C`, `modec-{labels,independent,annul}-C`,
  `ledger-v3.1-C`. Built from `git archive` of each branch, not in their worktrees.
- `int-merged-default-*`: the merged engine before the container correction, default inputs.
- `int-default-*`: the final engine, default inputs (registered events, the frozen view re-split).
- `int-all-*`: cumulative (A/B typed events and the corrected base; C ledger v3.1, labels,
  independent instructions, typed events, corrected base and payload views); `int-all-*-typed`
  the same with `amend-apply --typed --conditional`.

Registered event digests reproduced with default flags: A `4f39f8e7…`, B `54bdcabf…`,
C `72540d86…`.

## 7. Limits

- The `mem` rows have no added containers: the C's added-heading rule is tested by `test_apply`
  only. A container's reported full text is its heading.
- Range re-enactments over a possible owner of disputed words are held.
- The C mutants were each checked against their named table only (the same `decide`s as
  Lifecycle.lean), not by a full rerun of the main file (`tools/formal.py` reruns all of it per
  mutant, about 11 minutes each here). Harness and logs: `eval/a3/p21/integration/`.
- No evaluation: the runs are inputs to the separate scoring step.
