# A3 Phase 2.3, workstream W5 (`dep`): dependency analysis of the undetermined changed provisions

Status: **experimental, analytical only.** Dated 2026-12-20. Branch `fix/a3-p23-dep` from
`feat/a3-p23` at 8552090. No engine C, driver, inventory, ledger, registered output or production
configuration is changed; every counterfactual is an oracle configuration in a temporary
directory. No evaluation truth was opened (the common rules' forbidden paths are refused by the
tool). **A counterfactual determination says nothing about correctness.**

Data: `~/artalis.io/data/citation-kane/eval/a3/p23/dep/` (outputs listed in § 11). Hand
inspection: `inspected.jsonl` (25 lines, each with provision, section, instrument and carrier).

## 1. Population (reproduced exactly)

| | determined / changed population, 2026-12-31 | undetermined |
| --- | ---: | ---: |
| `p22int-A` | 308 / 510 | **202** |
| `p22int-C` | 311 / 513 | **202** |

Per unit identical to `p23/pre/popcompare.json` and to `blockers-final/unit-dates.jsonl`.
Fixed-population A/C split (popcompare's replica, reproduced): on the **520** changed units live
in A or C, both determined 256, A only 62, C only 61, neither 141 (analytical union 379, 72.9%);
on the **492** live in all six runs (P2/P2.1/P2.2 × A/C), 256 / 52 / 53 / 131 (union 361,
73.4%). The union is an analytical ceiling, never automatic coverage.

## 2. Method

**Tool.** `tools/mt_p23_dep.py` (`run`, `tables`, `census`, `differential`; `--self-test` in
`make check`). It imports and extends the Phase 2.2 tracer (`mt_p22_own_breakdown.Tracer`,
`payload_comps`), the consensus component model (`mt_p22_consensus.components`, `resolve`) and the
held-event classes (`mt_p21_mth_blockers.classes`). Engine: `build/amend-apply` built at 8552090;
it reproduces `p22int-noconsensus-A` byte for byte at all 48 dates. The plain and consensus runs
carry identical blockers on every undetermined unit at 2026-12-31, so counterfactuals run on the
plain events (omitting the consensus replay can only under-count).

**Static attribution.** Roots per provision from the tracer on the final states: held event `H:`,
refused certain event `R:`, same-date pair `Q:`, ownership dispute `O:` (base split or payload),
traced through `uncertain_input` propagation and undetermined descendants.

**Resolution oracle.** Resolving a root means a sound mechanism has established the true fact.
The truth is unknown, so each root is replaced by *every candidate truth* (its worlds) and a
provision counts as determined by a set R only if it is determined (or determined dead, or
absent: outside the population) in **every** combination of R's worlds (full product, used for
every R_p; one-at-a-time only for the all-roots sets, flagged).

| Root | Worlds | Why it models resolution faithfully |
| --- | --- | --- |
| held event, dated | `asread`; also `inert` when the hold names instruction or identity doubt | a held event stands for any operation on its target or none (Lean `completion_allowed`); as-read stands for every certain operation of the same type and target (determination does not depend on the words) |
| held event, undated (conditional commencement) | `at_promulgation`, `at_cutoff`, `inert` | an unresolved date may fall at any later step (`deferred_allowed`) |
| mode C held event without payload words | `textA`: the automatic path's words of the same operation | a payload resolution needs words; none is invented |
| refused `label` | `lines`: the payload re-read from the instrument's gazette view with its line breaks; where a list runs p) r) a placeholder q) line stands in for the missing sequence rule (oracle device, its text is no value) | the splitter already reads multi-line text so; the instrument's layout establishes unit starts |
| refused `compound` | `compound_split`: title replaced, payload sections re-enacted, the section the payload omits repealed | oracle for a missing semantics |
| refused `context` / `occurrence` / `absent` | `nocontext`+`inert` / `inert` | the instruction as read does not fit; a corrected certain operation would also determine the unit |
| same-date pair | `posterior`, `prior` | both orders are completions |
| base ownership | every interpretation of the component (≤ 16) | `ownership_sound` |
| payload ownership | `leaf` (words on the leaf's line), `closer` (block break before them); only that unit's slice made multi-line | the splitter's own evidence rules give exactly that owner |

A world is **excluded** when an event certain in the input and applied in the default world is
refused there for its own precondition (the consensus `instruction` constraint's reasoning): A 19
provisions, C 6 relied on at least one exclusion.

**Sufficient sets.** Start from the static roots; if not robustly determined, trace the
provision in the failing world and add the revealed roots (a resolved event can then be refused,
or apply a payload with its own dispute); repeat; minimise; then search alternative sets among the
roots that touch the provision in single-root runs. Engine world runs: A 16,215, C 3,742.

**Controls.** Every world is compared with the plain run: a unit determined there must keep every
known component of its value. **No violation remains.** Two flagged classes were tool artefacts,
fixed in the tool and re-run: the comparison first read `text` of a unit whose own text is
undetermined (§ 227 (3)); the compound split first ignored mode C's singular `target` field.

## 3. Mode A: attribution, sufficient sets, graph

Every one of the 202 has a robustly sufficient set (theoretical D = 202). Smallest R_p: 1 root
127, 2 roots 65, 3 roots 6, 5 roots 4. Alternative minimal sets: 4 provisions (§ 222 (1) c),
§ 222 (2) c), § 276 (1) b), § 276 (2) b)), all an encoding side effect (re-encoding one disputed
unit settles its sibling in the same payload); no genuine alternative route was found.

**Shared prerequisites** (most provisions needing them; `graph.json` has all 111 roots):

| Root | P-class | Mechanism | Verdict | Static | In R_p | Sole D | Loss from all |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| TV/2012/86 § 85 (44) → § 294 (1) | P3 | P3-payload | achievable | 22 | 22 | 13 | 22 |
| TV/2018/116 § 11 → § 135 (1)–(3) | P1 | P1-qgap | needs semantics | 18 | 18 | 0 | 18 |
| TV/2013/103 § 8 (11) → § 135 (1),(2) (revealed) | P1 | P1-lines | achievable | 0 | 18 | 0 | 18 |
| TV/2012/86 § 85 (45) → § 295 | P3 | P3-payload | achievable | 17 | 17 | 16 | 17 |
| TV/2021/130 § 74 → subtitle 87 (held: conditional) | other | P2-conditional+identity+inventory | achievable | 13 | 13 | 0 | 13 |
| TV/2021/130 § 74 → subtitle 87 (compound, revealed) | P1 | P1-compound | needs semantics | 0 | 13 | 0 | 13 |
| TV/2012/86 § 85 (7) → § 99 | P3 | P3-payload | achievable | 12 | 12 | 7 | 12 |
| TV/2013/252 § 175 (3) → subtitle 5 | P2 | P2-inventory | achievable | 11 | 11 | 8 | 11 |
| TV/2013/245 § 71 (1) → subtitle 24/A, § 44/A | other | P2-identity+inventory+payload+time | achievable | 10 | 10 | 7 | 10 |
| TV/2016/67 § 124 → § 104 | P1 | P1-lines | achievable | 9 | 9 | 9 | 9 |

**Necessary combinations.** 13 subtitle-87 provisions need *both* the conditional date and the
compound semantics; 18 § 135 provisions need both the p) r) rule and the TV/2013/103 payload
re-read; §§ 294–295 lists need the Mth. payload and then their own payload dispute.

**Marginal gains by cause class** (robust counterfactual D):

| Class | Roots | Sole | Loss when removed from "all" |
| --- | ---: | ---: | ---: |
| P3 Mth. holds | 8 | 42 | 59 |
| P2 other Acts' holds | 28 | 39 | 51 |
| P1 structural refusals | 5 | 33 | 46 |
| P4 ownership | 44 | 28 | 44 |
| commencement + identity + inventory (other Acts) | 12 | 17 | 34 |
| application refusals | 7 | 3 | 8 |
| same-date | 1 | 2 | 2 |
| source | 1 | 1 | 1 |

Combinations: P1+P2 72, P1+P3 75, P2+P3 81, P3+P4 78, P1+P2+P3 114, P2+P3+P4 122,
**P1+P2+P3+P4 155**.

## 4. Classification of the 202 (A) and reconciliation with 159 / 91.6%

| Class (counterfactual) | Provisions |
| --- | ---: |
| P3 alone | 42 |
| P2 alone | 39 |
| P1 alone | 33 |
| P4 alone | 28 |
| P3+P4 | 8 |
| P2+P3+P4 | 5 |
| **Union of P1-P4** | **155** |
| Outside P1-P4 | 47 |

The 47 outside, each with its residual root:

| Provisions | Residual | Category |
| --- | --- | --- |
| subtitle 87 title, § 196 (1)–(5), § 197 (1)–(5) (13) | TV/2021/130 § 74 conditional commencement (+ P1 compound) | deferred engineering (evidence exists: H/2022/ME/30) **and** unsupported semantics (membership-changing subtitle replacement) |
| subtitle 24/A, § 44/A … (10) | TV/2013/245 § 71 (1): identity, inventory, payload repair, time unread | deferred engineering |
| § 50 (1) a), b), (2) a), b), § 146 (2), § 34 (3), § 94 (4) (7) | identity + inventory + time of TV/2013/245 § 71 (2), H/2025/AB/1, TV/2019/110 § 79, TV/2021/101 § 140 | deferred engineering |
| § 65 (5), (6), § 276 (8) (3) | inventory + time (H/2014/AB/17, H/2023/AB/22) | deferred engineering |
| § 11 (1), (2) (2) | payload repair, TV/2019/34 § 100 (4) | deferred engineering |
| § 298 (5) (1) | TV/2022/5 § 64 conditional (H/2022/ME/30) + TV/2018/116 § 13 payload | deferred engineering |
| § 9 (3) (1) | TV/2013/252 § 175 (34) b): identity + inventory, then an `occurrence` refusal caused by the **engine defect in § 9** | deferred engineering (defect fix) |
| § 99 (3), (3a)–(3c) (4) | TV/2020/135 § 40 a) and TV/2022/74 § 150 d) refused `occurrence` once the § 99 re-enactments are resolved | missing evidence (needs adjudication: the same refusals appear in mode C) |
| § 159 (4) b), § 165 (4), § 188 (3) | refusals `context` (Mth. § 85 (19)), `absent` (TV/2017/197 § 321 b)), `occurrence` (TV/2017/197 § 321 c), TV/2026/34 § 209) | missing evidence |
| § 128, § 128 (3) (2) | same-day TV/2018/117 § 95 / TV/2019/126 § 83 | unsupported semantics (ordering rule) |
| § 51 (4) (1) | `pre_source` hold, TV/2023/109 § 48 | missing evidence |

Fundamental source limitation: **0** (no root names a missing gazette issue or a gazette
defect).

**Reconciliation.** The proposal's static ceiling (159, 91.6%) becomes **155** ((308 + 155)/510 = 90.8% as
the proposal counts; registered share with the 19 dead or absent outcomes leaving the population
444/491 = 90.4%): § 99 (3), (3a), (3b), (3c)
are in the static union, but once their P2/P3 holds are resolved as read the engine refuses two
later text operations on § 99 (3), so they need an application root outside P1-P4. No provision
outside the static union entered it. The static count also hides that 18 P1 provisions need a
semantic extension (p) r)) and 13 provisions need P1-compound semantics on top of a P2-class
time resolution.

## 5. Theoretical versus achievable recovery

Per-root verdicts and evidence sources are in `stage-A.json`/`graph.json` (`verdict`,
`evidence`). Summary by mechanism:

| Mechanism | Verdict | Evidence in the data dir |
| --- | --- | --- |
| P3-payload (Mth. § 85 (7), (10), (24), (25), (28), (34), (44), (45)) | achievable | TV/2012/86 gazette view; the inventory's quotation-boundary payload |
| P2-inventory (28 roots) | achievable | each amending Act's gazette view |
| P2-identity / P2-time / P2-payload | achievable | the instrument's own text (target, commencement provision, quotation) |
| P2-conditional (TV/2021/130 § 74; TV/2022/5 § 64) | achievable | **H/2022/ME/30** (Prime Minister's determination: condition occurred 2022-06-01, both Acts), corroborated by R/2022/KORM/181 |
| P1-lines (TV/2016/67 § 124, TV/2013/252 § 175 (10), TV/2013/103 § 8 (11)) | achievable | gazette view line structure; tested: each re-read payload splits and applies |
| P1-qgap (TV/2018/116 § 11) | evidence yes, **semantics missing** | the gazette sets p) r) (no q)); the splitter's sequence has no such gap |
| P1-compound (TV/2021/130 § 74) | evidence yes, **semantics missing** | subtitle 87 re-enacted with § 196 only: § 197 ends |
| same-date-order (§ 128) | evidence yes, **semantics missing** | promulgation order; no ordering rule in the engine |
| P4-payload-lines | 17 roots decided by the layout (block width calibrated only on the base: **per-issue calibration needed**); 16 undecided | amending Act's gazette view |
| P4-base-typography (§ 2 (2), § 83, § 115 (2), § 146 (3), …) | theoretical | base PDF exists; Phase 2.2 typography calibration failed |
| application refusals | theoretical | no independent evidence the instruction does not apply as read |
| source (§ 51 (4)) | theoretical | `pre_source`: the record's provenance |

**D by evidence level (A, engine-verified):** achievable now **116** (registered share 416/502
= 82.9%); with semantic extensions or calibration **175** (464/491 = 94.5%); theoretical **202**.
The provisions beyond 175 need: undecided payload ownership (21), application refusals (8), base
typography (4), source (1) (some overlap with alternative engine routes).

## 6. Optimisation (A): cost of D ≥ 177

Costs c (engineer-days, rough; basis: each Phase 2.2 workstream with Lean, C, controls and census
took on the order of 5–10 days, driver-only changes on engine semantics fewer): P1-lines 3,
P1-qgap 5, P1-compound 5, P2-inventory 10, P2-identity 4, P2-time 4, P2-payload 3,
P2-conditional 6, P3-payload 3, P3-time 2, P4-payload-lines 6, P4-base-typography 8,
same-date-order 4, application 1 per refusal (theoretical only), source 2. A root counts only if
every mechanism it needs is chosen. Exhaustive over mechanism subsets; every frontier point
verified by an engine run.

| Evidence level | D ≥ 177 | Best D (engine) | Cost | Shortfall |
| --- | --- | ---: | ---: | ---: |
| achievable now | **infeasible** | 116 | 33 d | 61 |
| + semantic extensions + per-issue calibration | **infeasible** | 175 | 53 d | **2** |
| theoretical (incl. unsound-today application/typography) | feasible | 181 at 39 d | 39 d | – |

Frontier (achievable now): 3 d → 42 (P3-payload); 6 → 57 (+P1-lines); 13 → 81 (P2-inventory +
P3); 16 → 96; 24 → 106 (+P2-identity, P2-time); 27 → 115 (+P2-payload); 33 → 116
(+P2-conditional). With semantics/calibration: 27 d → 140 (P1-lines, P1-qgap, P2-inventory,
P3-payload, P4-payload-lines); 38 → 159; 49 → 173 (+P1-compound, P2-conditional, P2-payload);
53 → 175 (+same-date order). Full frontiers in `summary.md`.

**Conclusion: D ≥ 177 is infeasible with sound mechanisms and currently admissible evidence;**
the best sound result is 175 (94.5% registered share), and only if three semantic extensions
(p) r) sequence, compound replacement, same-day ordering) and per-issue layout calibration are
accepted. Reaching 177 would need the theoretical-only mechanisms (deciding application
refusals or base typography without evidence), which are excluded.

## 7. Mode C

202 undetermined; robust sufficient set for 187; **15 none** (subtitle 24/A / § 44/A, § 50
points, § 165 (4), § 188: the ledger's compound insertion TV/2013/245 § 71 (1) is refused `label`
even when re-read, and the ledger groups § 71 (1)–(2) in one instruction). Classes: P1 43, P4 43,
P1+P4 1, outside 100 (P2-payload + application 95, P2-payload 6, application 3, same-date 2;
the static "payload" group of 89). D: achievable now **9**, with semantics/calibration **73**,
theoretical **187**; target 177 (95% of 513) infeasible at both sound levels, feasible only
theoretically (181 at 23 d with `application`).

The C structure differs from A for one reason above all: **instruction granularity**. The ledger
driver groups a whole amending section into one instruction (TV/2013/252#175: 45 events;
A's largest instruction has 2). `atomic_union` then lets one sibling operation hold the group:
two payload-less ledger operations (§ 175 (24) → § 221 (1), § 175 (28) → § 228 (5); the ledger
head occurs twice in the view) hold 131 units; once supplied with words, the § 175 (34) b)
operation on § 9 (3) is refused by the line-break defect (§ 9) and holds 83.

## 8. Mode-exclusive determinations and the A/C differential

**A-only (62; C loses).** Primary: different atomicity constraints **61** (secondary: missing
extraction 44, different payload interpretation 17, operation granularity 8), missing extraction
1. C's undetermination: **unnecessary conservatism in all 62** (`differential.json`). In 61 the
unit's own operations are not in doubt: a sibling operation of the same ledger instruction holds it
(instruction granularity). The sibling's own hold is itself justified under the engine's rules in
17 of them (§ 121 (1), § 127 (2), § 195 (5), § 213 b), § 55 (1) b), c), § 77 (2) a), § 98 (2): the
p) r) `label` refusal of TV/2018/116 § 11 on § 135 (2); § 118 (4), § 135 (7), § 143 (5), § 146 (1),
§ 146 (1) b): the § 115 (2) payload ownership dispute; § 130, § 66 (6): the § 294 (1) dispute;
§ 297, § 297 (4): the § 99 (3) dispute), but it reaches these units only through the grouping.
The other 45 are held by the two payload-less ledger operations (payload head occurring twice, not
disambiguated by the carrier position). No ledger-path defect beyond the granularity choice was found.

**C-only (61; A loses).** Primary: ledger-specific evidence **58** (the ledger adjudicates what
the automatic inventory holds: Mth. payload repairs in 38 cases, other Acts' unclassified provisions in 29 (overlapping),
unread identity/time), different payload interpretation 1 (§ 159 (4) b), Mth. § 85 (19) context),
different uncertainty propagation 1, other 1 (§ 51 (4), source hold). **Automatic recovery from
primary evidence without the ledger: yes 50, partly 9, no 2** (partly: base-typography disputes
in §§ 294–295; no: § 159 (4) b), § 51 (4)). Ledger evidence stays outside.

**Live mismatches (17).** § 172 a)–d), § 83 a)–d), § 226 (1), (3): repealed and determined in A,
held in C by the § 175 group (ledger:110/114). § 204 (3), § 294 (1) h) ha)–hc), § 99 (4) a), b):
dead in C, held in A (TV/2013/196 § 27; Mth. § 85 (44); Mth. § 85 (7)). Subtitle 24/A: absent in
C (refused insertion), existence-undetermined in A.

Per-case evidence (events of both sides, blockers, instruments only on one side):
`differential.json`, `exclusive.json`.

**Census of the 256 common determinations** (every grid date where both determine the unit:
2,826 unit-dates). Fields: state, existence, kind, text, own text and title, entry into force,
children. **0 disagreements on any determined value.** 27 unit-dates differ only in `history`
(the record of past uncertainty: event identifiers, or an interval one mode had); listed, not
attributed, in `common-disagreements.json`.

## 9. Defect found (reported, not fixed)

**Text-operation occurrence matching is byte-exact while base texts keep gazette line breaks**
(`count_in`, src/apply/apply.c). TV/2013/252 § 175 (34) b), sentence 2 of § 9 (3): the old words
"személyhez fűződő jogáról" are "személyhez\nfűződő jogáról" in the base; the operation is refused
`occurrence`. Confirmed by a run with the old words' space replaced by the base's newline: it
applies and § 9 (3) is determined. **Conservative, not silent** (refusal, never a wrong value);
latent in the final runs (the event is held), binding once its hold is resolved: A 1 provision,
C 83 through instruction grouping. A fix (white-space-insensitive matching) is a semantics change
(Lean `count`, mutants) for Phase 2.3.

## 10. Limits

- Robustness is over the listed worlds; "as read" stands for every certain operation of the same
  type and target, not for a different target or type. Inert is offered only for instruction or
  identity doubts.
- Payload-ownership worlds choose a boundary inside the disputed words; values, not determination,
  depend on it. One revealed root is an encoding artefact: the TV/2013/103 § 8 (11) `label`
  refusal appears only when the oracle makes two of its units multi-line; its `lines` world (the
  gazette re-read) is a legitimate mechanism, so the 18 § 135 sets stand, but its mechanism is the
  layout reading of payload ownership.
- Alternative sufficient sets were searched among roots touching the provision (≤ 3 roots); the
  set-based D under-counts the engine (A: 168 vs 175), so every D reported above is engine-verified.
- Costs are relative estimates for ranking, not plans.
- Consensus is not replayed in counterfactuals (can only under-count).
- Mode C uses ledger v3.1 events as the final runs do; no ledger reached an A or B input.

## 11. Outputs (data dir `eval/a3/p23/dep/`)

`population-{A,C}.json`, `stage-{A,C}.json` (roots, attribution, sufficient sets with search
logs), `analysis-{A,C}.json` (gains, classification, achievable D, optimisation), `graph.json`
(roots → provisions, sufficient-set hyperedges, gains), `summary.md` (generated tables, full
frontiers), `differential.json`, `exclusive.json`, `census-ac.json`, `common-disagreements.json`,
`fixed492.json`, `shares.json`, `inspected.jsonl`; `work/cache-{A,C}.jsonl` (every world run).

Run: `tools/mt_p23_dep.py run --data DATA --engine build/amend-apply --out DATA/eval/a3/p23/dep/work --jobs 6`,
then `tables`, `census DATA`, `differential DIR`.
