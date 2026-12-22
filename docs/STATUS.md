# Project status

This is the single place to learn where Citation Kane stands. It lives on `main` so that every
session finds it, whichever branch it starts on. Branch heads move independently of this file, so
every head below carries the time it was observed. Read the branch itself for its current head.

**Observed:** 2026-12-22 00:00 CET.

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
| Head when observed | `619193d`, 2026-12-21 16:11 CET (receipt `docs/a3/mt-p23-integration.md`); CI run 50830831124 in progress when observed |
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

| Changed provisions at 2026-12-31, fixed denominator | Phase 2.2 | Phase 2.3 integration (`619193d`) |
| --- | ---: | ---: |
| Automatic (mode A) | 308/510 = 60.4% | 405/510 = 79.4% |
| Ledger-assisted (mode C) | 311/513 = 60.6% | 433/513 = 84.4% |

Mode A has 105 undetermined provisions: 64 ownership (P4), 36 other Acts' identity, commencement and
inventory, 5 others.

## Phase 2.3 workstreams (observed 2026-12-22 00:00 CET)

| Workstream | Branch | State |
| --- | --- | --- |
| Mth. payload geometry (2.3a) | `fix/a3-p23-mth` | merged into integration |
| Other Acts' inventory (2.3b) | `fix/a3-p23-inv` | merged |
| Line-break occurrence matching | `fix/a3-p23-ws` | merged |
| Mode C granularity | `fix/a3-p23-cgran` | merged |
| Label sequences, subtitle membership, date context | `fix/a3-p23-struct` | merged |
| Same-day ordering | `fix/a3-p23-order` | merged |
| W5 receipt correction | `fix/a3-p23-dep` (`3224feb`) | to integrate (documentation only) |
| **§ 128 ledger payload defect** | `fix/a3-p23-l128` | in progress. Blind adjudication done: TV/2018/117 § 95 enacts § 128 (1) and (2); ledger v3.1's ledger:203 is incomplete. v3.2, primary-evidence consistency check and refusal under way |
| **§ 9 (2) within-instruction order** | `fix/a3-p23-iorder` | in progress: order independence (consensus over admissible orders) |
| Line evidence requires date context | `fix/a3-p23-cfg` | in progress: enforce at every configuration boundary |
| § 99 adjudication | `fix/a3-p23-s99` | in progress: receipt for the 2026-12-20 readers, diagnosis on the integration runs |
| Layout calibration | `fix/a3-p23-cal` | pre-registration in progress; the draw waits for review |
| Ownership (P4, 2.3d) | `fix/a3-p23-own` | paused, not merged. Unpushed signed commits preserved at `wip/a3-p23-own-33f44a5`. Resumes after the correctness fixes are qualified |

## Decisions and holds

- **Resolve the two correctness defects (§ 128, § 9 (2)) before integrating further coverage.**
- **Sealed:** the registered held-out evaluation (`eval/a3/p23/heldout/`). Never open it during
  development.
- **Not authorised:** merging A2c or A3 into `main`, the qualification freeze, a fresh reserve,
  publication. Each needs the project lead's approval.
- Formal CI time limits raised provisionally (lifecycle 5,400 s, 33 mutant shards); full obligation
  coverage under them is to be confirmed.

## Recovering a session

Follow the procedure in [AGENTS.md](../AGENTS.md#recovering-the-project-state). When this file
disagrees with what the branches and CI show, they win: report the difference and update this file.
