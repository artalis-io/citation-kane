# Project status

This is the single place to learn where Citation Kane stands. It lives on `main` so that every
session finds it, whichever branch it starts on. Branch heads move independently of this file, so
every head below carries the time it was observed. Read the branch itself for its current head.

**Observed:** 2026-12-22 17:15 CET.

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
| Head when observed | `ec3b896`, 2026-12-22 (receipt `docs/a3/mt-p23-integration2.md`: the § 128, configuration and within-instruction order fixes); CI run 51052292234 queued when observed. Previous head `619193d` green (run 50830831124, 55 jobs) |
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

| Changed provisions at 2026-12-31, fixed denominator | Phase 2.2 | `619193d` | `ec3b896` |
| --- | ---: | ---: | ---: |
| Automatic (mode A) | 308/510 = 60.4% | 405/510 = 79.4% | 405/510 = 79.4% |
| Ledger-assisted (mode C, ledger v3.2 with primary-evidence check) | 311/513 = 60.6% | 433/513 = 84.4% (v3.1) | 416/513 = 81.1% |

At `ec3b896` modes A and C agree on all 16,135 commonly determined unit-dates (`619193d` had 24
§ 128 disagreements, kept as recorded unsafe-recovery evidence). C's drop is caution, not error: its
§ 175 instruction is atomic, so § 9 (2)'s order uncertainty spreads to 17 provisions (being fixed).

Mode A has 105 undetermined provisions: 64 ownership (P4), 36 other Acts' identity, commencement and
inventory, 5 others. 485/510 needs 80 more; full ownership recovery alone would give 469/510 = 92.0%.

Ledger v3.2 is canonical for mode C, always with the primary-evidence check (`--primary`); v3.1 is
kept unchanged.

## Phase 2.3 workstreams (observed 2026-12-22 17:15 CET)

| Workstream | Branch | State |
| --- | --- | --- |
| Mth. payload geometry, other Acts' inventory, line-break matching, mode C granularity, label sequences and subtitle membership, same-day ordering | `fix/a3-p23-{mth,inv,ws,cgran,struct,order}` | integrated (`619193d`) |
| W5 receipt correction | `fix/a3-p23-dep` | integrated (`5796684`) |
| § 128 ledger payload defect: primary-evidence check, refusal, ledger v3.2 | `fix/a3-p23-l128` | integrated (`ec3b896`) |
| Line evidence requires date context | `fix/a3-p23-cfg` | integrated (`ec3b896`) |
| § 9 (2) within-instruction order: consensus over admissible orders | `fix/a3-p23-iorder` | integrated (`ec3b896`) |
| § 99 adjudication | `fix/a3-p23-s99` | receipt done (`2185e46`); § 99 (3), (3a)–(3c) are held only by ownership |
| Independent instruction grouping (general rule; § 175 case) | `fix/a3-p23-grp` | in progress (approved) |
| Simultaneous substitution within an instruction, formal model first | `fix/a3-p23-simul` | in progress (approved) |
| Shared configuration validation for every reader; explicit legacy mode | `fix/a3-p23-guard` | in progress (mandatory) |
| Refreshed dependency analysis: route to 485/510 outside ownership | `fix/a3-p23-dep2` | in progress |
| Layout calibration | `fix/a3-p23-cal` | pre-registration amended to the lead's defaults; the draw waits for the reading budget |
| Ownership (P4, 2.3d) | `fix/a3-p23-own` | paused, not merged; unpushed signed commits preserved at `wip/a3-p23-own-33f44a5`. Resumes after green integration CI |

## Decisions and holds

- The two correctness defects (§ 128, § 9 (2)) are resolved on the integration branch; qualified
  once its CI is green.
- Geometry-derived ownership decisions need a calibration receipt and then a separate
  qualification receipt before the cumulative engine uses them.
- **Sealed:** the registered held-out evaluation (`eval/a3/p23/heldout/`). Never open it during
  development.
- **Not authorised:** merging A2c or A3 into `main`, the qualification freeze, a fresh reserve,
  publication. Each needs the project lead's approval.
- Formal CI time limits raised provisionally (lifecycle 5,400 s, 33 mutant shards); full obligation
  coverage under them is to be confirmed.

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
