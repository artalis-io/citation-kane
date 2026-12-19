# A3 Phase 2.2, workstream 1: per-section commencement (receipt)

Status: **experimental, development.** Dated 2026-12-19. Branch `fix/a3-p22-commencement`, from
`feat/a3-p22-integration` at db16743. No truth was read: no reader answers, no scores, no
`eval-dev`. The ledger enters mode C only, as it already did.

## 1. The defect

Phase 2.1 report §4.2. The engine had one `base:commence` event: the whole act in force from
2012-07-01, read from the promulgated Mt. 298. § (1). Before that date the Mth. (TV/2012/86)
85. § (47) replaced 298. § ("Az Mt. 298. §-a a következő szöveggel lép hatályba"): the act enters
into force on 2012-07-01 "a (2) bekezdés szerinti kivétellel", and (2) puts §§ 53, 115–131, 133
and 148–152 into force on 2013-01-01. Every mode showed those sections in force from 2012-07-01.
The text measure could not see it.

## 2. Design

**Three dimensions per unit.** Existence (enacted or inserted, not removed), wording (text and
title as of the date) and entry into force (not yet, in force, no longer, never) are tracked and
reported separately:
- the engine keeps a new per-unit flag `wd` (wording determined) next to `det` (the value) and
  `ex` (the lifecycle and title). `det` implies `wd`; `wd` may hold while `ex` does not;
- state lines add `wording_determined`, `in_force` (`not_enacted`, `not_yet`, `in_force`,
  `no_longer`, `never`) and `in_force_determined`. Every registered field (`state`,
  `determined`, `own_determined`, `existence_determined`, `partly`, `text`, `own_text`, `title`)
  keeps its meaning and computation.

**Commencement with exceptions.** A COMMENCE carries `except`: units of its targets' subtrees it
does not reach. The exception overrides the general commencement on the excepted subtrees only.

**Commencement of a unit repealed before it commenced** is no longer a refusal: the unit is
never commenced and stays so (before, a separate commencement of such a unit was refused `state`
and made it uncertain).

**Unresolved or conflicting commencement.** A COMMENCE of unresolved date whose doubt is the
date only (`force_only`: its operation and scope are read from a commencement clause) marks
exactly its reach (targets' subtrees outside the exceptions): lifecycle undetermined, time
unknown (typed T), wording kept. The reach stays covered (`fsticky`), so no later step
determines the lifecycle again; it may take effect at any later step or never. Conflicting
clauses are given to the engine as such a commencement from the earliest date any of them gives.
A doubtful COMMENCE without `force_only` keeps Phase 2's operation-level treatment.

**Temporal convention.** A snapshot at date t applies every event dated on or before t: a
commencement dated d is reflected from d itself (inclusive) and in no snapshot before
(exclusive at d − 1). Unchanged from Phase 2; now stated and proved (`schedule_inclusive`).

**Sourcing (no ledger in A or B).** `tools/mt_commencement.py` reads the regime from the gazette
views:
1. the promulgated Mt. 298. § (from its view);
2. each replacement of 298. § the run names (A/B: records; C: the run's events), used only if it
   is a pre-commencement replacement of the whole section, promulgated before the date it
   replaces, and the instrument's view has the formula exactly once; the new text is read from
   the gazette quotation, not from the record (the record's payload is compared and recorded);
3. a corpus check: every view of an instrument promulgated from the Mt. on is searched for an
   amending formula on 298. § as a whole or on a commencement paragraph; one that no reading
   explains makes the regime unresolved.
The grammar reads "E törvény [– a (N) bekezdés szerinti kivétellel –] DATE lép hatályba." and
"E törvény ITEMS DATE lép hatályba." (sections and ranges of sections); anything else saying
"hatályba" makes the regime unresolved, and an unresolved regime is one `force_only` COMMENCE of
the act of unresolved date. The drivers use it with `--commencement sections`; the default
(`whole`) reproduces the registered events byte for byte.

On the corpus the regime is established: general 2012-07-01 except §§ 53, 115–131, 133, 148–152
(24 sections), those on 2013-01-01, read from TV/2012/86 85. § (47) (view 2012-080/01.txt,
formula at byte 244918, quotation 244971–246432; the record's payload agrees). The corpus check
finds five amending formulas on 298. §: that one (relevant, explained) and amendments of
(5) and (7) by TV/2013/103, TV/2018/116, TV/2022/5 and TV/2022/74, which are not commencement
paragraphs.

## 3. Lean (formal/lifecycle)

Model changes (LifecycleDefs.lean): `Op.commence (ex : List Addr)`; `AU.wd`; `Eng.fsticky`
and `fcov`; `foEv`, `foG`, `fScope`, `markF`; `estepG` marks a group of `force_only`
commencements with `markF`; `aApply` keeps `wd` under `fcov` and drops `det`/`ex`; the typed
status's T is unknown under `fsticky` too; `Force`, `forceOf`, `Dims`, `dims`; the commencement
precondition accepts a never-commenced target. Soundness carries a new relation `RW` (wording:
text, title, liveness) and invariant `InvW`; `Allowed` admits life-only perturbations under
`fsticky` and, for a `force_only` group, any wording-preserving change of its reach.

New theorems (all in checks.json):

| Theorem | Statement |
| --- | --- |
| `commence_exception` | a commencement brings into force exactly the awaiting units under its target outside its exceptions, and keeps every wording |
| `commence_exception_keeps`, `commence_reaches` | the two halves: excepted units unchanged; reached awaiting units in force |
| `commence_w`, `eff_w_self` | a commencement changes no wording; outside a payload every operation maps equal wordings to equal wordings |
| `commence_only_awaiting` | a commencement changes only awaiting units |
| `repeal_before_commence` | a repeal or annulment of an awaiting unit makes it never commenced, and no commencement changes that |
| `commence_pre` | the commencement precondition (absent refused, in force or repealed refused `state`, awaiting or never commenced accepted) |
| `precommence_awaiting` | an applied pre-commencement change finds its target awaiting and leaves it awaiting |
| `groupGo_flatten`, `schedule_inclusive` | a snapshot at t applies exactly the events dated ≤ t |
| `force_doubt_exact` | an unresolved `force_only` commencement leaves every unit outside its reach untouched and, on its reach, keeps value and wording, makes the lifecycle undetermined and T unknown |
| `force_completion_allowed`, `force_deferred_allowed` | every completion of it, now or at a later step, is a step the engine stands for |
| `dims_sound` | every known dimension (existence, wording, entry into force) holds in every concrete run |
| `markF_mono`, `markK_le_markF` | monotonicity with the new marking (`uncertainty_monotone`, `typed_monotone` carry over; the latter's T component is now an implication) |
| `witness_commence_exception`, `witness_commence_amend`, `witness_commence_repeal`, `witness_commence_unresolved`, `witness_commence_unresolved_exception` | `decide` witnesses at the day before, of and after each date (axiom-free) |
| `comTable0` | 480 rows exported from the C (axiom-free) |

Existing statements changed by the new hypotheses they need: `replacement_resolves`,
`content_recovery` and `idempotent_reenact` assume the unit is not under an unresolved
commencement (`fcov … = false`); `completion_allowed` and `typed_completion_allowed` apply to
groups that are not `force_only` (those have `force_completion_allowed`).

**Correspondence.** driver.c exports the C's `wd` for every unit of every row and the
exceptions of every COMMENCE; new `comRows0`: the general commencement on day 2 with each of four
exception sets, the excepted § 2's own commencement (none, certain on day 4, unresolved
`force_only` from day 4, held), a day-3 operation on § 2 (none, pre-commencement text change,
repeal, pre-commencement re-enactment, insertion), every reading day 1–5; plus 80 rows with the
general commencement itself unresolved. The random differential now draws exceptions and
`force_only` commencements.

**C mutants** (formal/lifecycle/checks.json, each must fail the named theorem; also in
tools/apply_mutants.py against test/test_apply.c):

| Mutant | Theorem |
| --- | --- |
| commence-exception-ignored | comTable0 |
| commence-exception-holds-whole-act | comTable0 |
| commencement-boundary-exclusive (`<=` → `<` on the snapshot date) | comTable0 |
| repeal-before-commencement-still-commences | comTable0 |
| never-commenced-commencement-refused | comTable0 |
| unresolved-commencement-drops-wording | comTable0 |
| unresolved-commencement-ignores-exceptions | comTable0 |
| unresolved-commencement-not-kept (no fsticky) | comTable0 |
| operation-level-doubt-keeps-wording | oneTable0 |

**Formal result** (local, macOS arm64, Lean 4.19.0, `tools/formal.py --area lifecycle --no-mutants`,
memory-capped, under the shared lock): LifecycleDefs, LifecycleData (regenerated from the C),
Lifecycle.lean (every listed theorem) pass in 838 s, peak 2.2 GB; every `axiom_free` theorem
depends on no axiom; the executable differential agrees on 100,000 random cases (with
exceptions and `force_only` commencements). The 9 new C mutants were checked locally to change
the rows of their named table (comTable0: 240, 240, 232, 4, 4, 96, 48, 104 rows; oneTable0: 96
rows), so the table's `decide` fails for each; the full mutant rejection runs in CI's 8 shards
(`tools/test_formal_shards.py` passes with 37 mutants). tools/apply_mutants.py: 74/74 rejected.

## 4. C

`src/apply/apply.{h,c}`: `ap_event.except/nexcept/force_only`, `ap_node.wd`, `ap_state.fsticky`
(deep-copied by the clone, freed with the state), `mark_force` (the model's `markF`), the
exclusion in the commencement effect, `fcov` in the overwrite rule, `wd` in every marking and
copy, `cik_ap_force_open`, `cik_ap_commence_reaches`; the time status includes `fsticky`.
`test/amend_apply.c` reads `except` and `force_only` and writes the new fields.
`test/test_apply.c` `test_commencement`: the synthetic controls of every case (exception at a
section and at a paragraph, days ACT−1, ACT, ACT+1, ACT2−1, ACT2, ACT2+1; change, repeal and
replacement before commencement; unresolved commencement force-only and operation-level;
unresolved general commencement with an exception).

## 5. Runs (eval/a3/p22/comm/runs/, runner p22_runs.py)

`comm-{A,B,C}` = Phase 2.1 `int-all-{A,B,C}` (same records, ledger v3.1 for C, corrected base,
typed events; C with view labels, independent instructions, base fidelity) plus
`--commencement sections`, on this branch's engine. Each base is byte-identical to its
`int-all` base.

| Config | Engine commit | Events | Events SHA-256 | Base = int-all base |
| --- | --- | ---: | --- | --- |
| comm-A | 87b5070 | 344 | `e734172a3c782df3…` | yes |
| comm-B | 87b5070 | 344 | `1e48d3e0e9d6006b…` | yes |
| comm-C | 87b5070 | 383 | `1b28ed92a5a63ab4…` | yes |

The runs used 87b5070; later commits change only tests, formatting, the Lean files, the check tool and this receipt, not the engine or the drivers.

**Census against int-all-{A,B,C}** (tools/mt_p22_commencement_check.py, `check-{A,B,C}.json`):

| Mode | Grid dates | Unit-dates whose lifecycle changed | Unit-dates whose registered wording fields changed |
| --- | ---: | ---: | ---: |
| A | 48 | 126 (all on 2012-07-01, in_force → awaiting) | 0 |
| B | 48 | 126 (same units) | 0 |
| C | 48 | 126 (same units) | 0 |

The 126 units are §§ 53, 115–131, 133, 148–152 and their paragraphs and points (per section:
53: 10, 115: 10, 116: 1, 117: 13, 118: 8, 119: 3, 120: 1, 121: 3, 122: 6, 123: 11, 124: 4,
125: 1, 126: 6, 127: 6, 128: 1, 129: 6, 130: 1, 131: 3, 133: 4, 148: 5, 149: 9, 150: 5, 151: 6,
152: 3). No other grid date lies between 2012-07-01 and 2013-01-01, so no other grid date
changes. Determination (determined, own, existence, text) changed for no unit in any mode:
determined → undetermined 0, undetermined → determined 0. The registered measures therefore see
no difference.

## 6. Commencement dates and boundary snapshots

Every distinct date an event of the run takes effect (or, of unresolved date, is promulgated),
with the snapshots the day before, of and after it (`<run>/boundary/`). For each date the check
verifies: every lifecycle change between d−1 and d has a change record of an operation applied
on d; no lifecycle changes between d and d+1 unless an event takes effect on d+1; every applied
commencement brings its whole awaiting reach into force and leaves every excepted unit
unchanged; every change of determination is in the scope of an event of d. Violations: 0 in A,
B and C.

| Date | Events (held) | Instruments | Date source | Lifecycle changes d−1→d (explained) | Determination changes |
| --- | --- | --- | --- | ---: | ---: |
| 2012-07-01 (A) | 50 (47) | TV/2012/1, TV/2012/86 | Mt. 298. § as replaced by TV/2012/86 85. § (47) (1); absolute; target_commencement | 1725 (1725) | 333 |
| 2012-07-01 (C) | 51 (0) | TV/2012/1, TV/2012/86 | 2012-07-01; Mt. 298. § as replaced by TV/2012/86 85. § (47) (1) | 1780 (1780) | 60 |
| 2013-01-01 (A) | 1 (0) | TV/2012/1 | Mt. 298. § as replaced by TV/2012/86 85. § (47) (2) | 126 (126) | 0 |
| 2013-01-01 (C) | 1 (0) | TV/2012/1 | Mt. 298. § as replaced by TV/2012/86 85. § (47) (2) | 126 (126) | 0 |
| 2013-08-01 (A) | 31 (6) | TV/2013/103, TV/2013/133 | absolute; relative | 41 (41) | 30 |
| 2013-08-01 (C) | 34 (0) | TV/2013/103, TV/2013/133 | 2013-08-01 | 55 (55) | 31 |
| 2013-11-30 (A) | 1 (1) | TV/2013/196 | relative | 0 (0) | 4 |
| 2013-11-30 (C) | 1 (0) | TV/2013/196 | 2013-11-30 | 1 (1) | 0 |
| 2014-01-01 (A) | 2 (0) | TV/2013/103 | absolute | 0 (0) | 0 |
| 2014-01-01 (C) | 2 (0) | TV/2013/103 | 2014-01-01 | 0 (0) | 0 |
| 2014-03-15 (A) | 43 (8) | TV/2013/252 | absolute | 42 (42) | 30 |
| 2014-03-15 (C) | 45 (2) | TV/2013/252 | 2014-03-15 | 0 (0) | 103 |
| 2014-05-31 (A) | 1 (1) | H/2014/AB/17 | statutory_default | 0 (0) | 1 |
| 2014-05-31 (C) | 1 (0) | H/2014/AB/17 | 2014-05-31 (day after publication; decision sets no other… | 0 (0) | 0 |
| 2014-07-01 (A) | 2 (2) | TV/2013/245 | absolute | 0 (0) | 34 |
| 2014-07-01 (C) | 3 (0) | TV/2013/245 | 2014-07-01 | 0 (0) | 30 |
| 2015-01-01 (A) | 5 (2) | TV/2014/99 | absolute | 0 (0) | 1 |
| 2015-01-01 (C) | 5 (0) | TV/2014/99 | 2015-01-01 | 0 (0) | 3 |
| 2015-03-15 (A) | 1 (0) | TV/2014/102 | absolute | 0 (0) | 0 |
| 2015-03-15 (C) | 1 (0) | TV/2014/102 | 2015-03-15 | 1 (1) | 2 |
| 2015-03-27 (A) | 3 (0) | TV/2015/17 | relative | 8 (8) | 8 |
| 2015-03-27 (C) | 3 (0) | TV/2015/17 | 2015-03-27 | 5 (5) | 2 |
| 2016-01-01 (A) | 2 (0) | TV/2015/223 | absolute | 0 (0) | 0 |
| 2016-01-01 (C) | 2 (0) | TV/2015/223 | 2016-01-01 | 0 (0) | 1 |
| 2016-04-16 (A) | 2 (0) | TV/2016/23 | relative | 4 (4) | 1 |
| 2016-04-16 (C) | 2 (0) | TV/2016/23 | 2016-04-16 | 4 (4) | 2 |
| 2016-06-18 (A) | 7 (0) | TV/2016/67 | relative | 11 (11) | 5 |
| 2016-06-18 (C) | 8 (0) | TV/2016/67 | 2016-06-18 | 10 (10) | 4 |
| 2016-09-01 (A) | 1 (0) | TV/2016/49 | absolute | 1 (1) | 0 |
| 2016-09-01 (C) | 2 (0) | TV/2016/49 | 2016-09-01 | 54 (54) | 0 |
| 2017-01-01 (A) | 3 (0) | TV/2016/67 | absolute | 0 (0) | 12 |
| 2017-01-01 (C) | 3 (0) | TV/2016/67 | 2017-01-01 | 0 (0) | 12 |
| 2017-03-24 (A) | 1 (0) | TV/2017/13 | relative | 1 (1) | 2 |
| 2017-03-24 (C) | 1 (0) | TV/2017/13 | 2017-03-24 | 1 (1) | 2 |
| 2018-01-01 (A) | 10 (1) | TV/2017/130, TV/2017/159 | absolute | 0 (0) | 0 |
| 2018-01-01 (C) | 12 (0) | TV/2017/130, TV/2017/159 | 2018-01-01 | 0 (0) | 5 |
| 2018-07-01 (A) | 3 (0) | TV/2017/197 | absolute | 0 (0) | 2 |
| 2018-07-01 (C) | 3 (1) | TV/2017/197 | 2018-07-01 | 0 (0) | 2 |
| 2019-01-01 (A) | 17 (1) | TV/2018/116, TV/2018/117 | absolute | 13 (13) | 8 |
| 2019-01-01 (C) | 22 (1) | TV/2018/116, TV/2018/117 | 2019-01-01 | 16 (16) | 41 |
| 2019-04-26 (A) | 11 (2) | TV/2019/34 | relative | 11 (11) | 18 |
| 2019-04-26 (C) | 11 (0) | TV/2019/34 | 2019-04-26 | 3 (3) | 29 |
| 2020-01-01 (A) | 15 (3) | TV/2018/117, TV/2019/110, TV/2019/126 | absolute | 11 (11) | 14 |
| 2020-01-01 (C) | 17 (0) | TV/2018/117, TV/2019/110, TV/2019/126 | 2020-01-01 | 10 (10) | 12 |
| 2020-07-30 (A) | 6 (2) | TV/2019/126 | absolute | 0 (0) | 1 |
| 2020-07-30 (C) | 12 (0) | TV/2019/126 | 2020-07-30 | 8 (8) | 5 |
| 2020-09-01 (A) | 6 (2) | TV/2020/65 | absolute | 1 (1) | 4 |
| 2020-09-01 (C) | 7 (0) | TV/2020/65 | 2020-09-01 | 2 (2) | 1 |
| 2021-01-01 (A) | 1 (0) | TV/2020/43 | absolute | 0 (0) | 0 |
| 2021-01-01 (C) | 1 (0) | TV/2020/43 | 2021-01-01 | 0 (0) | 0 |
| 2021-03-01 (A) | 4 (0) | TV/2020/135 | absolute | 0 (0) | 0 |
| 2021-03-01 (C) | 4 (0) | TV/2020/135 | 2021-03-01 | 0 (0) | 5 |
| 2021-06-29 (A) | 1 (1) | TV/2021/101 | relative | 0 (0) | 1 |
| 2021-06-29 (C) | 1 (0) | TV/2021/101 | 2021-06-29 | 0 (0) | 0 |
| 2021-07-08 (A) | 5 (0) | TV/2021/79 | relative | 0 (0) | 0 |
| 2021-07-08 (C) | 5 (0) | TV/2021/79 | 2021-07-08 | 0 (0) | 0 |
| 2021-12-17 (A) | 1 (1) | TV/2021/130 | conditional | 0 (0) | 17 |
| 2022-05-26 (A) | 2 (2) | TV/2022/5 | conditional | 0 (0) | 1 |
| 2022-06-01 (C) | 3 (1) | TV/2021/130, TV/2022/5 | 118. § (1): on the end of the emergency declared by 27/20…; on the end of the emergency declared by Korm. rendelet 27… | 1 (1) | 17 |
| 2022-07-26 (A) | 2 (0) | TV/2022/22, TV/2022/23 | relative | 2 (2) | 2 |
| 2022-07-26 (C) | 2 (0) | TV/2022/22, TV/2022/23 | 2022-07-26 | 2 (2) | 2 |
| 2023-01-01 (A) | 77 (1) | TV/2022/22, TV/2022/74 | absolute | 103 (103) | 41 |
| 2023-01-01 (C) | 89 (0) | TV/2022/22, TV/2022/74 | 2023-01-01 | 105 (105) | 57 |
| 2023-10-05 (A) | 1 (1) | H/2023/AB/22 | statutory_default | 0 (0) | 0 |
| 2023-10-05 (C) | 1 (0) | H/2023/AB/22 | not stated in the decision; general rule: day after publi… | 0 (0) | 0 |
| 2024-01-01 (A) | 3 (0) | TV/2023/113, TV/2023/70 | absolute | 3 (3) | 0 |
| 2024-01-01 (C) | 3 (0) | TV/2023/113, TV/2023/70 | 2024-01-01 | 4 (4) | 0 |
| 2024-05-11 (A) | 5 (2) | TV/2024/28 | relative | 0 (0) | 3 |
| 2024-05-11 (C) | 5 (0) | TV/2024/28 | 2024-05-11 | 1 (1) | 1 |
| 2024-07-01 (A) | 1 (0) | TV/2024/29 | absolute | 3 (3) | 0 |
| 2024-07-01 (C) | 1 (0) | TV/2024/29 | 2024-07-01 | 3 (3) | 0 |
| 2024-09-01 (A) | 1 (1) | TV/2023/109 | absolute | 0 (0) | 1 |
| 2024-09-01 (C) | 1 (0) | TV/2023/109 | 2024-09-01 | 0 (0) | 0 |
| 2025-01-01 (A) | 12 (5) | TV/2024/57 | absolute | 1 (1) | 3 |
| 2025-01-01 (C) | 14 (0) | TV/2024/57 | 2025-01-01 | 3 (3) | 8 |
| 2025-02-28 (A) | 1 (1) | H/2025/AB/1 | relative | 0 (0) | 1 |
| 2025-02-28 (C) | 1 (0) | H/2025/AB/1 | 2025-02-28 | 0 (0) | 0 |
| 2026-09-27 (A) | 1 (1) | TV/2026/34 | relative | 0 (0) | 1 |
| 2026-09-27 (C) | 1 (0) | TV/2026/34 | 2026-09-27 | 0 (0) | 0 |
| 2026-10-01 (A) | 1 (0) | TV/2026/49 | absolute | 0 (0) | 0 |
| 2026-10-01 (C) | 1 (0) | TV/2026/49 | 2026-10-01 | 0 (0) | 0 |
| 2026-11-14 (A) | 1 (0) | TV/2026/72 | relative | 0 (0) | 0 |
| 2026-11-14 (C) | 1 (0) | TV/2026/72 | 2026-11-14 | 0 (0) | 0 |

B's dates and counts equal A's (its events differ only in records that do not change any date). The two commencements of the Mt.: on 2012-07-01 `base:commence` reaches 1,725 awaiting units, all in force that day, and the 126 excepted units keep their lifecycle (A, B and C); on 2013-01-01 `base:commence:2013-01-01:2` brings all 126 into force (in A and B, 3 of them with their lifecycle flagged undetermined by held Mth. events, as before). Dates in A only (2021-12-17, 2022-05-26: promulgation of events of unresolved date) and in C only (2022-06-01: the ledger's resolved date) reflect the modes' inputs.

## 7. Limits and decisions

- **Pre-commencement changes of excepted sections.** The Mth. 85. § changes of §§ 53 (2),
  122 (2) and 126 (2) "enter into force with the following text". Their records' time is "the
  target's commencement", which the drivers keep mapping to the general date (2012-07-01), so
  the excepted sections carry the Mth. wording from 2012-07-01 while awaiting 2013-01-01. Reading
  it as each target's own commencement (2013-01-01) would change their wording on the grid date
  2012-07-01 (in A and B these events are held, so only mode C would change). Left unchanged so
  that wording stays as registered; **needs the coordinator's decision.**
- The regime reader covers the Mt.'s own commencement clause; an amending act's commencement of
  its own provisions is the record's (or ledger's) date, as before.
- An insertion of a section into an exception range before the exception date would not be
  held back (none in the corpus: § 118/A is inserted in 2023).
- `force_only` is set only by the regime reader; a held COMMENCE from any other source keeps the
  operation-level treatment.
- The four missing gazette issues remain explicit corpus limitations; they do not touch this
  workstream's dates.
