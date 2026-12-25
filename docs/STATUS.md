# Project status

This is the single place to learn where Citation Kane stands. It lives on `main` so that every
session finds it, whichever branch it starts on. Branch heads move independently of this file, so
every head below carries the time it was observed. Read the branch itself for its current head.

**Observed:** 2026-12-25 03:09 CET.

## Released

- **0.1.0** on `main`: milestones C0–C5, the scanner (instruments, units, abbreviations, short
  titles, self-references, carrying) and the check API. Design: `docs/design/scope-and-design.md`.
- The gold sets pass every 0.1.0 gate with no wrong confident answers (`make gates`). Any change
  that makes `wrong_confident` non-zero is a regression, whatever else it improves.
- There are no check verdicts against real law: no clean dated source of consolidated texts exists.
  The check API is tested on a synthetic fixture. C6 (Hull integration) happens in Hull.
- Renamed from Cite Swayze on 2026-12-13 (prefix `cik_`/`CIK_`). Dated receipts keep the old name
  and are never rewritten.

## Active milestone: A3, experimental reconstruction of the Mt.

The Labour Code (2012. évi I. törvény, `TV/2012/1`) reconstructed at chosen dates from the Magyar
Közlöny alone, naming every provision whose text the system cannot vouch for. This is an
experiment, not a product. It builds on the amending-provision work (A2c), which is not merged.

| | |
| --- | --- |
| Canonical integration branch | **`feat/a3-p23-int`** (Phase 2.3) |
| Head when observed | `d3f3d02`, 2026-12-24 (receipt `docs/a3/mt-p23-integration4.md`: canonical provenance order, exhaustive ordering harness, point-scope grouping, Windows UTF-8 fix); CI run 51475007287 green, 63/63 jobs. Previous heads: `f2f707a` (int3: configuration validation, § 175 grouping, simultaneous substitution; receipt `mt-p23-integration3.md`), `ec3b896` green (run 51052292234, 59 jobs) |
| Lineage | `main` ← `feat/a2c` (branched at `9b45c4a`, before the A2c.6 addendum `4321cb0`) ← `feat/a3-mt` ← `feat/a3-p21-integration` ← `feat/a3-p22-integration` ← `feat/a3-p23` ← `feat/a3-p23-int` |
| Not in the lineage | `fix/a2c6-phase0` (Phase 0 code; its Mt. differential in mode B was identical to the frozen run, `5dc99cb`); Phase 0b reached Phase 2.2 by cherry-pick, not by merging `fix/a3-phase0b` |
| Receipts | `docs/a3/` on the integration branch; A2c receipts in `docs/validation/` and `docs/design/` |
| Data (outside Git) | `~/artalis.io/data/citation-kane/eval/a3/` |

**Completed phases:** A2c.6 independent audit; Phase 0 (superscripts, scope qualifiers); Phase 0b
(transitional rule); Phase 1 (independent Mt. amendment ledger, v3.1); Phase 2 (reconstruction);
Phase 2.1 (structural and uncertainty corrections); Phase 2.2 (integration, `5b252bf`); Phase 2.3
held-out registration (`eaf14a5`) and W5 dependency analysis (`dc1235f`).

**Qualification status: not qualified.** Development results only. Registered final-date threshold:
determination ≥ 95% (485/510 changed provisions); unflagged incorrect ≤ 1%, upper 95% bound ≤ 2%
(`docs/a3/mt-phase2-preregistration.md` § 7). A determination is not a correctness claim.

| Changed provisions at 2026-12-31, fixed denominator | Phase 2.2 | `ec3b896` | `f2f707a` | `d3f3d02` |
| --- | ---: | ---: | ---: | ---: |
| Automatic (mode A) | 308/510 = 60.4% | 405/510 = 79.4% | 405/510 = 79.4% | 405/510 = 79.4% |
| Ledger-assisted (mode C, ledger v3.2 with primary-evidence check) | 311/513 = 60.6% | 416/513 = 81.1% | 433/513 = 84.4% | 439/513 = 85.6% |

Increments by actual replay: `ec3b896` 405/416 → + configuration validation 405/416 → + § 175
grouping 405/429 → + simultaneous substitution 405/433 → + provenance order 405/433 → + ordering
harness 405/433 → + point-scope grouping 405/439. No increment changed a determined value or raised
an unsafe flag. On the common 520-provision denominator at `d3f3d02`: both 404, A only 11, C only 41,
neither 64; A and C disagree on no unit-date at any of the 48 historical dates. The corpus cutoff
(2026-12-12) and the 2026-12-31 snapshot give identical results.

**Defensible ceiling without geometry** (receipt `docs/a3/mt-p23-ceiling.md` on `fix/a3-p23-ceil`,
cumulative replay on `d3f3d02`): A 451/510 = 88.4%, C 474/513 = 92.4%; with two calibration strata
that could qualify (hypothetical; the draw has not run) A 455 = 89.2%, C 478 = 93.2%. Not built yet:
ownership (12 per mode), five mode A mechanisms (34), ledger v3.3 point attribution and two-target
records (23 in C). The residual below 95% is evidence-limited, not engineering: in A, 36 provisions
rest on layout readings in three issues the calibration cannot qualify (2012-080, 2013-103,
2015-041), 10 on owner disputes, 3 on base typography, 2 on unassessed readings, 1 on owner-dependent
wording, 2 on legal interpretation (§ 159 (4) b), § 165 (4)) and 1 on a source limitation (§ 51 (4):
issue 2023-187 has no provenance receipt). 485/510 would need at least 11 of the 36 layout
provisions. The lead's decision on accepting the ceiling is pending.

Ledger v3.2 is canonical for mode C, always with the primary-evidence check (`--primary`); v3.1 is
kept unchanged.

## Phase 2.3 workstreams (observed 2026-12-25 03:09 CET)

| Workstream | Branch | State |
| --- | --- | --- |
| Mth. payload geometry, other Acts' inventory, line-break matching, mode C granularity, label sequences and subtitle membership, same-day ordering | `fix/a3-p23-{mth,inv,ws,cgran,struct,order}` | integrated (`619193d`) |
| W5 receipt correction | `fix/a3-p23-dep` | integrated (`5796684`) |
| § 128 ledger payload defect: primary-evidence check, refusal, ledger v3.2 | `fix/a3-p23-l128` | integrated (`ec3b896`) |
| Line evidence requires date context | `fix/a3-p23-cfg` | integrated (`ec3b896`) |
| § 9 (2) within-instruction order: consensus over admissible orders | `fix/a3-p23-iorder` | integrated (`ec3b896`) |
| § 99 adjudication | `fix/a3-p23-s99` | receipt done (`2185e46`); § 99 (3), (3a)–(3c) are held only by ownership |
| Shared configuration validation for every reader; explicit legacy mode | `fix/a3-p23-guard` | integrated (`f2f707a`) |
| Independent instruction grouping (general rule; § 175 case) | `fix/a3-p23-grp` | integrated (`f2f707a`) |
| Simultaneous substitution within an instruction, formal model first | `fix/a3-p23-simul` | integrated (`f2f707a`); a documented semantic assumption until independently reviewed |
| Exhaustive ordering harness (all orders, k ≤ 10); mode C replacement inventory | `fix/a3-p23-perm` | integrated (`d3f3d02`) |
| Canonical provenance order | `fix/a3-p23-prov` | integrated (`d3f3d02`) |
| Fault isolation; one point criterion for A, B and C; incomplete-formula hold | `fix/a3-p23-isol` | integrated (`d3f3d02`) |
| Refreshed dependency analysis | `fix/a3-p23-dep2` | done; superseded by the ceiling analysis |
| Defensible ceiling and residual classification | `fix/a3-p23-ceil` | receipt done (`c339c9f`); decisions pending |
| Layout calibration | `fix/a3-p23-cal` | pre-registration amended to the lead's defaults; the draw is not run (recommended: do not draw) |
| Ownership (P4, 2.3d) | `fix/a3-p23-own` | approved; resumes on `d3f3d02` from `wip/a3-p23-own-33f44a5` |

Open gaps: nested provision targets (separate workstream); ledger v3.3 point attribution (deferred);
mode C scoped and layout replacements outside the formal model; § 175 grouping independence not
proved in Lean; A/B fault matrix not rerun at point scope.

## Decisions and holds

- The two correctness defects (§ 128, § 9 (2)) are resolved on the integration branch, with green
  CI on `ec3b896` and on `d3f3d02`.
- Geometry-derived ownership decisions need a calibration receipt and then a separate
  qualification receipt before the cumulative engine uses them.
- **Sealed:** the registered held-out evaluation (`eval/a3/p23/heldout/`). Never open it during
  development.
- **Not authorised:** merging A2c or A3 into `main`, the qualification freeze, a fresh reserve,
  publication. Each needs the project lead's approval.
- Formal CI time limits raised provisionally (lifecycle 5,400 s per mutant, 150 minutes per job, 41
  mutant shards at `d3f3d02`). One shard on `ec3b896` hit the 150-minute limit and passed on re-run
  in 108 minutes; slow mutants take up to 75 minutes each, so the shard budget is tight.

## Phase 2.3 completion criteria (before the held-out evaluation is opened)

- Green CI on the exact signed integration head.
- Exhaustive ordering checks.
- Incremental and leave-one-out comparisons.
- Geometry-disabled reconstruction.
- Updated W5 dependency analysis.
- Complete A/C disagreement census.
- Regression checks for every historical silent error and unsafe recovery.
- Separate results for the actual corpus cutoff and the prospective 2026-12-31 snapshot.

The 95% determination and 2% error-bound thresholds are not relaxed.

## After the Mt.

The next independent statute is the Pp. (Code of Civil Procedure), then the Ptk. (Civil Code) as the
scalability benchmark. Neither influences the remaining Mt. development decisions.

## Recovering a session

Follow the procedure in [AGENTS.md](../AGENTS.md#recovering-the-project-state). When this file
disagrees with what the branches and CI show, they win: report the difference and update this file.
