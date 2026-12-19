# A3 Phase 2.2, workstream 4, stage 2: ownership consensus and the split correction (receipt)

Status: **experimental, development work.** Dated 2026-12-19. Branch `fix/a3-p22-ownership`
(based on db16743). Stage 1 (the blocker breakdown) is `docs/a3/mt-p22-own-breakdown.md`.

## 1. Summary

- **Typography is not admissible for any issue.** The per-issue calibration on PDF coordinates
  (parameters and minimum fixed before any result) found a miss in every issue. In the Mt. issue
  (2012-002) it was one held-out line: a continuation of 107. § c) set at the label column
  (p. 25, x 104.84 = x0). The rule "a line at the label column is the enclosing unit's" is
  therefore false in the source itself, and typography decides nothing.
- **No other constraint fires** on a base dispute in any mode (`instruction` and
  `cross_version` find no case; their code paths and evidence records are exercised by the
  self-test only).
- So **consensus never narrows a dispute**: every disputed unit stays undetermined. What it does
  recover is everything downstream on which all interpretations (both whole-span owners and
  every line boundary between them) agree: inserted items after a disputed list end, and
  sections whose full text is the same under every interpretation.
- **The split correction** ("részmunkaidő" is not the reference word "rész") makes 88. § (1) b)
  and 109. § (2) c) points, removes their two disputes and, through two payloads, recognises
  109. § (3) c) and 61. § (4) d).
- **No unit-date becomes undetermined, and no determined value changes**, in any of the nine
  runs. No soundness violation, no control violation.

| Run | changed, cutoff | all, cutoff | changed, grid | all, grid |
| --- | ---: | ---: | ---: | ---: |
| int-all-A (= B) | 251/560 (44.8%) | 1195/1529 (78.2%) | 1676/4652 (36.0%) | 14792/18121 (81.6%) |
| split-A (= B) | 251/559 (44.9%) | 1196/1528 (78.3%) | 1676/4645 (36.1%) | 14809/18114 (81.8%) |
| consensus-A (= B) | 257/560 (45.9%) | 1201/1529 (78.5%) | 1708/4652 (36.7%) | 14824/18121 (81.8%) |
| both-A (= B) | 257/559 (46.0%) | 1202/1528 (78.7%) | 1708/4645 (36.8%) | 14841/18114 (81.9%) |
| int-all-C | 310/514 (60.3%) | 1253/1482 (84.5%) | 2738/4173 (65.6%) | 15847/17635 (89.9%) |
| split-C | 310/513 (60.4%) | 1254/1481 (84.7%) | 2738/4166 (65.7%) | 15864/17628 (90.0%) |
| consensus-C | 316/514 (61.5%) | 1259/1482 (85.0%) | 2770/4173 (66.4%) | 15879/17635 (90.0%) |
| both-C | 316/513 (61.6%) | 1260/1481 (85.1%) | 2770/4166 (66.5%) | 15896/17628 (90.2%) |

The population and measure are the registered ones (`tools/mt_phase2_score.py`: universe,
changed provisions by ledger v2, read for the population only). Stage 1's ceiling for ownership
was +18 (A) / +53 (C) changed units at the cutoff; consensus without a narrowing constraint
reaches +6 in both.

## 2. Formal model (Lean first)

`formal/lifecycle/Lifecycle.lean`, section "Consensus over bounded local interpretations",
listed in `checks.json`:

| Theorem | Statement |
| --- | --- |
| `consensus_empty` | no admissible interpretation is a refusal, never a value |
| `consensus_sound` | the agreed value is every admissible member's (the truth's, when admissible) |
| `consensus_monotone` | a further sound constraint (a non-empty subset) never changes nor loses a value |
| `fixAt_resolves` | the truth resolves the interpretation that fixes a fragment to the truth's owner |
| `widen_resolves`, `widen_own_text`, `widen_full_text` | cutting a fragment at a boundary keeps every earlier interpretation with the same texts: S only widens |
| `own_text_local` | a unit that may own no fragment of another component has the same own text whatever that component's resolution: no product of disjoint components |
| `consensus_replay_sound` | if the truth resolves one admissible replay split and completes it concretely, a value all admissible replays determine and agree on is the true value (from `ownership_sound`) |

Checked locally (`tools/formal.py --area lifecycle --no-mutants`, lock held, RSS cap 6 GB): every
file passes, axioms pass, the 100,000-case differential has 0 disagreements (§ 7).

**Correspondence.** The engine (C) is unchanged by consensus: each replay is the engine on a base
whose split fixes one interpretation, which `ownership_sound` already covers. The consensus
itself is `tools/mt_p22_consensus.py`; its rules are checked by its self-test, run by `make
check`, with four planted mutants, each rejected: pick the first interpretation; treat an empty
set as agreement; drop the boundary widening; ignore the bound of 16.

## 3. The split correction (separate commit 768b889)

A split correction, not an ownership decision. `reference_after` read "b) részmunkaidő." as a
reference because "részmunkaidő" begins with the reference word "rész" (a Part). A Part is never
designated by a point label; only the compound "részmunk…" is excluded. Re-splitting the
corrected base changes exactly two lists (88. § (1), 109. § (2)); in payloads it also recognises
109. § (3) c) (TV/2018/116) and 61. § (4) d). Tests: the compound after a label is a point;
"c) részében" stays a reference. `formal/lifecycle` reviewed (the model does not describe the
reference words); source map updated.

Census of `split-{A,B,C}` against `int-all-{A,B,C}` (all 48 dates, identical in the three modes):
258 unit-dates undetermined → determined, 136 unit-dates of the four new units, nothing else.

| Unit | Dates | After |
| --- | --- | --- |
| 88. § (1), 88. § (1) a) | all 48 | determined (awaiting to 2012-06-30, then in force) |
| 88. § (1) b) (new) | all 48 | determined |
| 109. § (2), 109. § (2) b) | all 48 | determined (b) repealed from 2019-01-01) |
| 109. § (2) c) (new) | all 48 | determined (repealed from 2019-01-01) |
| 109. §, 109. § (3) b) | 2019-01-01 to 2026-12-31 (26) | determined |
| 109. § (3) c) (new, payload) | 26 | undetermined |
| 61. § (4) c) | 2023-01-01 to 2026-12-31 (14) | determined |
| 61. § (4) d) (new, payload) | 14 | undetermined |

## 4. Typography calibration

`tools/mt_p22_typography.py`, output `eval/a3/p22/own/typo/calibration.json`. Fixed before any
result: a line on the label's page with dx = xMin − x0 ≥ 4.0 pt is a continuation, |dx| ≤ 1.5 pt
the enclosing unit's text, anything else undecided (a miss). Calibration lines: continuation
lines between two sibling items (enumeration fixes them as the item's), and opening lines
between a unit's label and its first item (hierarchy fixes them as the unit's). One list in three
is held out (SHA-256 of issue, page, y). Minimum: 30 lines of each class calibrating, 10
held out. Any miss makes the issue inadmissible. One page of 2012-002 was looked at to set the
tolerances (disclosed in the tool).

| Issue | cal. leaf / parent | held leaf / parent | cal. accuracy | held accuracy | admissible |
| --- | --- | --- | ---: | ---: | --- |
| 2012-002 (Mt.) | 137 / 48 | 60 / 21 | 100% | 98.8% (1 miss) | no |
| 2012-080 | 150 / 69 | 70 / 31 | 74.0% | 75.2% | no |
| 2013-103 | 32 / 22 | 27 / 11 | 40.7% | 29.0% | no |
| 2013-222 | 1254 / 135 | 419 / 65 | 73.1% | 73.4% | no |
| 2014-186 | 265 / 99 | 162 / 65 | 41.2% | 42.3% | no |
| 2015-041 | 855 / 43 | 416 / 21 | 81.9% | 79.9% | no |
| 2016-053 | 408 / 27 | 195 / 0 | 74.7% | 84.1% | no (too few) |
| 2016-088 | 187 / 93 | 59 / 69 | 48.2% | 60.9% | no |
| 2017-037 | 1311 / 91 | 595 / 5 | 85.1% | 77.0% | no (too few) |
| 2018-207 | 275 / 106 | 55 / 73 | 59.3% | 57.0% | no |
| 2019-210 | 57 / 38 | 29 / 10 | 69.5% | 46.2% | no |
| 2022-125 | 422 / 33 | 172 / 18 | 95.0% | 91.6% | no |
| 2022-211 | 296 / 166 | 326 / 56 | 72.7% | 71.2% | no |
| 2024-053 | 211 / 96 | 126 / 43 | 47.6% | 60.4% | no |
| 2026-171 | 9 / 11 | 4 / 0 | 80.0% | 0.0% | no (too few) |

The 2012-002 miss (p. 25): 107. § c) "… heti munkaidőt meghaladó / munkaidő, továbbá" — the
continuation line sits at the label column, exactly where closing words are set. In the amending
issues the quoted Mt. text is set without hanging indents. Decision needed (§ 8): a one-sided
rule ("indented past the label → the item's"; no line at the label column decided) had no miss
in 2012-002, but it was not registered, so it is not used.

## 5. Consensus runs

`tools/mt_p22_consensus.py` over the 40 base disputes (38 after the split correction): every
dispute has 2–5 interpretations (two whole-span owners plus line boundaries); none exceeds 16.
Each component's interpretations are replayed with the engine (all 48 dates), the others kept
disputed. No unit-date in the registered population depends on two base disputes only (stage-1
roots), so no joint replay is needed (`own_text_local`). Payload disputes are not replayed: the
engine splits payloads itself and takes no ownership input for them (§ 8).

Every unit-date that moves from undetermined to determined, with its component (no constraint
decided any of them: the evidence is the agreement of all interpretations of the component):

| Run | Unit | Dates | Component (interpretations) |
| --- | --- | --- | --- |
| A, B | 299. § n), o), p), q), r), s) | from each item's insertion (2016-06-18, 2017-01-01, 2020-01-01, 2020-07-30, 2023-01-01, 2024-05-11) to 2026-12-31: 32, 30, 24, 23, 14, 10 | 299. § / m) (2) |
| A, B | 109. § | 2019-01-01 to 2026-12-31 (26) | 109. § (2) / b) (2) |
| A, B | 146. § | 2023-01-01 to 2025-01-01 (8) | 146. § (3) / e) (2) |
| A, B | 115. § | 2023-01-01 to 2024-09-01 (7) | 115. § (2) / g) (2) |
| C | 299. § n)–s) | as in A | 299. § / m) |
| C | 109. § | 26 | 109. § (2) / b) |
| C | 146. § | 2023-01-01 to 2024-09-01 (7) | 146. § (3) / e) |
| both-A, B | as consensus-A without 109. § (decided by the split correction) | | |
| both-C | as consensus-C without 109. § | | |

The full list with dates, texts and records is `eval/a3/p22/own/census-vs-int-all.json`. Every
text agrees with the other runs where both determine the unit (174 of 174 in A, 166 of 166 in
C); the 109. § text from consensus over the old, defective split equals the text after the split
correction.

**Soundness control.** For each constraint, the consensus without it: 0 unit-dates gained or
changed, 0 lost (no constraint fired). Replays: 0 unit-dates determined in the plain run with a
different value in any interpretation.

**Census** (`mt_scope_census`): silent unit-dates from scope 0 in every run; the counts differ
from int-all only by the transitions and clearings of the units above.

## 6. Runs

`eval/a3/p22/own/runs/<config>/`, script `p22_own_runs.py`, each with `run-manifest.json`
(engine commit and binary digest, inputs, states digests), census, and for consensus runs
`consensus.json`. Engines from clean worktrees: split and both at 768b889, consensus at db16743;
the consensus tool at its commit.

| File | SHA-256 |
| --- | --- |
| `typo/calibration.json` | `265e9f0c…68a0` |
| `census-vs-int-all.json` | `a017dc75…e402` |
| `determination.json` | `c2280c26…3289` |
| `runs/p22_own_runs.py` | `2ea6e755…4a9a` (the copy used; it skips self-copy) |
| `runs/split-{A,B,C}/run-manifest.json` | `8a67eadb…`, `581ef870…`, `db78582c…` |
| `runs/consensus-{A,B,C}/run-manifest.json` | `220a5182…`, `dd6a1001…`, `c3b545dd…` |
| `runs/both-{A,B,C}/run-manifest.json` | `11cc4c6c…`, `c4ea3b57…`, `064172d5…` |

The consensus runs were made with the tool at a2857ae (applied lists carry the events applied in
every admissible replay); an earlier set at 79d151b had identical states but the plain applied
lists, which left 6 transitions unattributed in the census.

## 7. Validation

- `make check`, `make lint`, `make abi-check`, `make abbrev-check`, `make CC=gcc-14
  BUILD=build/gcc14`: pass before every commit (the consensus self-test is in `make check`).
- Formal: `formal/lifecycle` with the new theorems and the reviewed split.c: pass (Lifecycle.lean
  665 s, axioms, differential 100,000 cases, 0 disagreements). The C mutants run in CI's eight
  shards (none added; split.c's existing mutants still apply).
- CI: recorded in the final report (the runners were queued for hours on 2026-12-19).

## 8. Limits and decisions needed

1. **Typography**: inadmissible everywhere under the registered rule. The one-sided variant
   would need its own pre-registration and a fresh calibration set (all of 2012-002 has been
   seen).
2. **Payload disputes** are not replayed: that needs an engine input that fixes a payload
   split's owner (a C change in a formally reviewed file). In C they hold most of the
   ownership-only unit-dates of re-enacted text (stage 1: 356 of 760 over all units and the grid;
   338 of 407 changed).
3. **Disputed units themselves** cannot become determined without a narrowing constraint.
4. Consensus output: applied lists add the events applied in every admissible replay of a
   deciding component; `changes.jsonl` is the plain run's.
