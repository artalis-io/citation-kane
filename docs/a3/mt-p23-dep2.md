# A3 Phase 2.3, workstream `dep2`: the dependency analysis refreshed on the int2 runs, and the route to 485/510

Status: **experimental, analytical only.** Dated 2026-12-22. Branch `fix/a3-p23-dep2` from
`feat/a3-p23-int` at ec3b896. Data, which is not in Git, is in the data tree under `eval/a3/p23/dep2/`.

What was and was not touched:
- No engine C file, tool, driver, inventory, ledger, registered output or threshold was changed.
- No earlier run directory or receipt was changed. The int2, int, dep, inv, own and s99 data were
  only read.
- No evaluation truth was opened. Nothing under `p23/heldout/` or `njt/` was read, and nothing
  was scored.
- Hand inspection is logged in `inspected.jsonl` (18 lines, each with the provision, its section,
  the instrument and the carrier). It covers the act inventory's reading of the held instructions:
  class, skeleton, payload and time.

**Amended the same day (§ 10).** The calibration planning (`cal` amendment 2) found that only two
strata can qualify. § 10 replaces the calibration and maximum-defensible rows of § 4.3 and § 5
with replays of those strata alone. The all-strata figures stay, labelled not defensible.

**A determination is not a correctness claim.** Every row marked *counterfactual* below is an engine
replay with a resolution injected. It is a projection under the stated assumption, not a
measurement of an implemented mechanism.

## 1. In brief

- **Measured (int2, 2026-12-31).**
  - A = B: **405/510** fixed (397/502 registered); C (v3.2 + `--primary`): **416/513**.
  - Undetermined: 105 in A, 105 in B (the same units and roots), 97 in C.
  - The static split of A's 105 reproduces the integration's figures: ownership (P4) 64; other
    Acts' identity, commencement and inventory 36; payload 2; application 2; source 1.
- **The registered objective, 485/510 (≥ 95%), is not reachable by any route this analysis can
  defend.** The cumulative counterfactual replays of mode A give these ceilings:

  | Route | Ceiling | Gap to 485 |
  | --- | --- | ---: |
  | Without any layout or geometry evidence | **443/510 = 86.9%** | 42 |
  | With every layout stratum, the unqualified calibration included | **481/510 = 94.3%** | 4 |
  | Theoretical: also the source hold, and both application refusals decided | 484/510 | 1 |

  - The 26 provisions left after that are ownership disputes. Neither the gazette's text nor its
    layout decides them.
  - The threshold is not relaxed here.
- **The ownership 64 are not 64 recoverable provisions.**
  - The s99 mechanism (the payload's recorded gazette line starts read by the splitter's own block
    rule) resolves **41** of them in replay, with no collateral. That count includes the 18 § 135
    provisions and § 99 (3)–(3c).
  - **23** stay disputed: 20 payload disputes the layout does not decide, and 3 base disputes
    (typography).
  - Only **4** of the 64 (§ 99 (3), (3a)–(3c)) have layout-free evidence: the two
    "záró szövegrészében" designations, the only closing-scope designations in the read
    instruments.
- **Outside ownership** (41 provisions), the admissible mechanisms are below. They read only the
  Magyar Közlöny we hold, and each stands alone in replay:

  | Mechanism | Provisions |
  | --- | ---: |
  | Commencement / identity witness from the act inventory | 18 |
  | Compound subtitle insertion | 7 |
  | Constitutional Court decisions (time by the Abtv.) | 3 |
  | Payload repair for nested quotation marks | 2 |
  | Three single-root mechanisms (§ 9 (3), § 146 (2), § 188) | 3 |
  | Commencement regime (§ 94 (4)) | 1 |
  | Hyphen join (layout-dependent) | 1 |

  Not recovered:
  - 2 application refusals (legal interpretation);
  - 1 source hold (source limitation);
  - 3 § 44/A provisions, which also need an ownership dispute the layout does not decide.
- **The projections' shortfalls are explained provision by provision** (§ 3):
  - Every int2 recovery was projected by W5, and nothing W5 did not project was recovered.
  - The shortfalls come from four causes:
    - mechanisms that were not built: payload-layout ownership, and the other Acts'
      identity/time/payload/conditional;
    - a misattribution: the 18 § 135 provisions are ownership, and W5's line re-read oracle also
      settled their ownership;
    - the same encoding artefact for § 104 (2) d);
    - the date-context collateral, confined to the increment configurations.

## 2. The blocker graph on int2 (task 1)

**Method.**
- `tools/mt_p23_dep.py` unchanged (W5's oracle, worlds and sufficient-set search), driven by
  `dep2_run.py`, which redirects it to the int2 runs:
  - final (consensus) run `p23int2-M`, plain run `p23int2-M-plain`;
  - C's `textA` from `p23int2-A-plain`.
- **Engine.** This worktree's `build/amend-apply` at ec3b896 (its C equals int2's 325721e). It
  reproduces the 2026-12-31 states of `p23int2-{A,B,C,C-v31}-plain` byte for byte.
- **Configurations.** Validated with `tools/a3_engine_config.py check-run` on all six int2 run
  directories (`config-check.log`): every record is `{date_context: true, line_evidence: true,
  status: ok}`, with 270 events with lines in A and B and 308 in C. Every replay's own record
  reads `status: ok`.
- **One adaptation, needed by line evidence** (int2 events carry `payload_lines`, which W5's
  inputs did not):
  - An event whose words the oracle replaces (lines re-read, ownership encodings, textA, compound
    split, and the `payload_layout` probe) loses its `payload_lines`.
  - The engine refuses a record that no longer fits the words. The replacement text carries its
    own line breaks, as in W5 and s99.
  - The tool's `payload_layout` died on this; `dep2_run.py` carries a copy with the one-line
    change.
- **Unguarded readers.** `mt_p23_dep.py` is an unguarded reader (int2 open decision 3). Here it
  read only runs validated above.

**Mode A (105).** Every provision has a robustly sufficient set (`work/stage-A.json`). Roots:

| Static class | Provisions | Roots |
| --- | ---: | --- |
| P4 payload ownership, layout decides (the engine's block rule on the view's lines) | 41 | 21 decided |
| P4 payload ownership, layout undecided | 20 | 12 undecided |
| P4 base ownership | 3 | 3 (§ 2 (2), § 83, § 146 (3)) |
| other Acts: commencement + identity + inventory (± payload) | 36 | 11 held events |
| payload | 2 | TV/2019/34 § 100 (4) |
| application | 2 | refusals: Mth. § 85 (19) `context`, TV/2017/197 § 321 b) `absent` |
| source | 1 | TV/2023/109 § 48 (`pre_source`) |

**Root counts.**
- The search revealed 9 further roots: 6 payload and 1 base ownership, and 2 occurrence refusals
  on § 99 (3).
- The coordinator's W5 graph figures (A 22 decided + 15 undecided = 37 payload roots; C 19 + 14)
  are of p22int. On int2, A has 33 static payload roots (21 + 12) before the revealed ones.
- C's static figures are **19 decided, 14 undecided, 4 base**, matching the coordinator's C
  figures.

**Shared roots (A, provisions whose minimal sufficient set contains the root):**

| Root | Provisions |
| --- | ---: |
| TV/2013/103 § 8 (11) payload (§ 135 (1), (2)): `label` re-read = its gazette lines | 18 |
| TV/2021/130 § 74 (subtitle 87, § 196, § 197): held, `verify_time`, `no_witness`, `pre_group` | 13 |
| TV/2013/245 § 71 (1) (subtitle 24/A, § 44/A): held, unclassified by the inventory | 10 |
| TV/2012/86 § 85 (44) payload (§ 294 (1) g)–n)): 2 decided, 7 undecided | 9 |
| TV/2013/245 § 71 (2) (§ 50 points) | 4 |
| TV/2019/126 § 82 payload (§ 99 (3)) and the two closing-scope refusals | 4 |
| every other root | ≤ 2 |

**Joint dependence of the ownership 64 on non-ownership roots** (minimal sets):
- **42** need only ownership roots.
- **18** (§ 135) are sufficient through the `label` root of the same payload. Its world is the
  gazette line re-read, so its evidence is the payload layout, not a structural rule. **This is
  W5's limit § 10 confirmed.**
- **4** (§ 99 (3)–(3c)) need the ownership root and the `occurrence` refusals of TV/2020/135
  § 40 a) and TV/2022/74 § 150 d) together. The refusals arise only in the `leaf` world (s99 § 3).
  The designations refute that world, so the binding root is ownership.
- **No** ownership provision needs another Act's hold.
- Conversely, 3 non-ownership provisions (§ 44/A, (1), (1) a) ab)) need a revealed ownership root
  as well: TV/2021/79 § 12 (1).

**Mode C (97)** (`work/stage-C.json`, `analysis-C.json`). Static classes:

| Class | Provisions | Root |
| --- | ---: | --- |
| P4 | 51 | |
| `unexplained` | 16 | ledger:094 |
| P1 `label` | 15 | ledger:091, TV/2013/245 § 71 (1), grouped with (2) |
| payload | 9 | ledger:187 / 265, the payload-less ledger holds of TV/2018/116 § 13 and TV/2022/5 § 64, reached through C5's grouping of TV/2022/74 § 150 |
| P4 + payload | 4 | |
| P4 + `unexplained` | 2 | |

- About `unexplained`: ledger:094 is `iorder`'s `instruction_order` blocker, which the Phase 2.2
  tracer does not know, so the oracle has no world for it.
- The oracle finds a sufficient set for **64**, and none for **33**: the 18 bound by ledger:094
  and the 15 bound by ledger:091.
- C's 95% target (488/513) is out of the oracle's reach even with every root resolved: 416 + 64 =
  480.

**Mode B.** B's undetermined set and static roots were compared with A's (`static-B.json`; § 9).
The int2 states of B are byte-identical with A's.

## 3. Measured against projected, per stage (task 2)

**Where the projections come from.** They match W5's engine-verified frontier points exactly
(`dep/analysis-A.json`, `achievable+semantics+calibration`):

| Stage | Projected share | W5 frontier point |
| --- | --- | --- |
| 2.3a | 68.6% = 308 + 42 | P3-payload |
| 2.3b | 79.2% = 308 + 96 | + P1-lines, P2-inventory |
| 2.3c | 87.8% = 308 + 140 | + P1-qgap, **P4-payload-lines** |
| 2.3d | 94.7% = 308 + 175 | + P1-compound, P2-conditional, P2-identity, P2-payload, P2-time, same-date order |

**The comparison** (`w5_projection_units.py`, `stages_measured.py`):
- The projected unit sets were recomputed from W5's own world cache, with no engine run: 42, 96,
  140 and 175, equal to W5's D_engine.
- They were compared with the measured runs (`p23int-inc-{a,b,c}-A`, `p23int2-A`), on the fixed
  population of 510.

| Stage | Projected | Measured | Projected but not recovered | Recovered but not projected | Collateral |
| --- | --- | --- | ---: | ---: | ---: |
| 2.3a | 68.6% | **68.6%** (350) | 0 | 0 | 0 |
| 2.3b | 79.2% | **77.8%** (397) | 3 | 0 | 4 |
| 2.3c | 87.8% | **77.8%** (397) | 47 | 0 | 4 |
| total (int2) vs 2.3d | up to 94.7% | **79.4%** (405) | 78 | 0 | 0 |

**Why each shortfall** (`proj/stages.json` lists every provision):

- **2.3b, −7.**
  - **Date-context collateral:** § 102 (1) and § 298 (1)–(3) are lost (4). Line evidence without
    the date context refuses three payloads. That is `cfg`'s finding, and it was confined to the
    increment configuration.
  - **The same cause:** § 298 (7), (8) are not recovered (2). They need `act` and `date` together.
  - **§ 104 (2) d)** (1). W5 put it in P1-lines. The implemented line evidence keeps the units' flat
    texts and reads line starts only for unit boundaries (`cik_ap_split_lines`). It therefore
    exposes the payload's ownership dispute (TV/2016/67 § 124), which W5's oracle had settled by
    re-encoding the payload with line breaks. **Root attribution: P4, not P1.** It is resolved in
    the layout replay (§ 4).
- **2.3c, −51** (47 not recovered + 4 collateral).
  - **The 2.3c configuration contains no ownership mechanism** (`own` was not merged), but the
    projection's frontier point includes P4-payload-lines.
    - 26 provisions are W5's P4 or P3+P4 or P2+P3+P4: § 134 (1) c), d), § 140 (2), § 143 (1) c),
      § 205 (1) b), § 216 (1) c), § 222 (1) c), (2) c), § 227 (3) b), § 262 (3) c), § 276 (1) b), § 279 (1) b),
      § 287 (2) b), § 294 (1) …, § 85 (1) c), § 99 (2) b), § 135 (4) e).
  - **18 § 135 provisions:** the label gap (`gap`) is implemented, but it adds nothing in A. Their
    binding root is the payload ownership of TV/2013/103 § 8 (11): wrong root attribution (P1 →
    P4).
  - § 104 (2) d) (as above), § 298 (7), (8) (date), and the 4 collateral.
- **Total against 2.3d, −78.**
  - **The 45 above**, without § 298 (7), (8), which the total recovers with the date context.
  - **33 W5 "outside P1–P4" provisions, each held by a mechanism no 2.3 workstream built:**
    - subtitle 87, § 196, § 197 (13): P2-conditional + identity. `inv` dated the event, but the
      identity refusal stays, and `memb` (compound semantics) is in but has nothing to apply.
    - subtitle 24/A, § 44/A (6 of them in the 175) (7): identity/time/payload of TV/2013/245
      § 71 (1).
    - § 50 points (4), § 34 (3), § 94 (4), § 146 (2), § 65 (5), (6), § 276 (8), § 11 (1), (2) and
      § 298 (5): identity/time, AB decisions, payload.
  - **Implemented and materialised:** same-date order (§ 128, § 128 (3)) and P3 (42).
- **New blockers exposed:** none beyond those above. Every int2 recovery was projected, and there
  is no collateral at the cutoff.
- **The int2 `iorder` effect.**
  - **A and B:** 0 at the cutoff. § 9 (2) is undetermined 2014-03-15 … 2019-01-01 (15 unit-dates,
    `instruction_order`), so A's 405 = p23int's 405.
  - **C: −17 provisions at the cutoff** (433 → 416; 38 units, 1,220 unit-dates), all bound to
    ledger:094 in the graph above, with § 22 (2) (ownership) the 18th.
  - That is int2 open decisions 1 and 2. They are the C rows that the grouping and substitution
    branches would replay (§ 5).

## 4. The cumulative replays (tasks 3–5)

**Harness.** `route_worlds.py MODE STATIC SPEC OUT [--run DIR]` replays the engine on a plain run's
base and events, at all 48 grid dates, with a resolution set applied together. It reports:
- the provisions resolved;
- newly undetermined unit-dates and changed determined values against that run, white space
  normalised.

**Resolutions:**

| Resolution | What it injects |
| --- | --- |
| `certain` | held events confirmed as extracted: words, targets and date as in the event; no date is invented |
| `gazette` | s99's encoding: the space before each recorded gazette line start becomes a line break; no byte moves, so `payload_lines` still fits |
| `encode` | W5's ownership encoding |
| `new` | the automatic path's words, for C's payload-less ledger holds |

`--run` takes another engine's plain run (§ 5). Specs:
- `route-spec-A.json`: one mechanism at a time, and cumulative;
- `levels-spec-A.json`: the decision table;
- `levels-spec-C.json`.

**No replay has collateral:** 0 newly undetermined unit-dates and 0 changed determined values in
every world. The one exception is the diagnostic `gazette` on all 270 line-evidence events: 21
newly undetermined unit-dates (§ 205, (2a), (2a) a)). The mechanism must therefore be confined to
the disputed payloads, or that interaction understood first.

### 4.1 Mechanisms outside ownership (A, the 41)

The "Alone" column is a counterfactual replay (`route-A.json`).

| Mechanism (evidence that resolves the root) | Roots → provisions | Alone | Admissible general mechanism? | Wrong-value risk | Depends on |
| --- | --- | ---: | --- | --- | --- |
| **T. Commencement/identity witness.** The held event's verifier refusal is `verify_time` (time unread) with `no_witness`, `pre_group`, while address, carrier, instrument and operation are confirmed. The act inventory reads all four components from the gazette text, and they equal the event's. Time: § 71 (2) 2014-07-01 and § 79 2020-01-01 by the exception paragraphs; § 74 2022-06-01 by H/2022/ME/30, `inv`'s registered evidence | TV/2021/130 § 74 → 13; TV/2013/245 § 71 (2) → 4; TV/2019/110 § 79 → 1 | **18** | yes: the inventory as the missing identity witness (`inv` § 9 put identity refusals out of scope; this would extend its admission rule) | low: no component is inferred. Subtitle 87 relies on `memb`, which is implemented | none |
| **AB. Constitutional Court decisions.** The time is not in the decisions' words; Abtv. § 45 (TV/2011/151, held: 2011-136/01.txt) gives it by default | H/2014/AB/17 → § 65 (5), (6); H/2023/AB/22 → § 276 (8) | **3** | yes, if the Abtv. rule is adopted as a general reader (`inv` § 9 called it an outside rule). The reader must refuse a decision that sets its own date (pro futuro), and the Abtv. text in force at the decision's date | medium: a pro futuro date missed would give a wrong date | none |
| **PR. Payload repair, nested quotation marks.** `pre_payload_repair` (the payload contains „Bizalmas!”). The inventory's quotation reading equals the event's words | TV/2019/34 § 100 (4) → § 11 (1), (2) | **2** | yes (the Mth. `mth` repair's general part; text only) | low | none |
| **C71. Compound subtitle insertion**, TV/2013/245 § 71 (1) (unclassified: `formula_unread:designation`; `pre_payload_repair`, `pre_semantics`, `pre_inv_*`) | → subtitle 24/A, § 44/A (1) b), (2)–(5), (7) | **7** of 10 | yes: an inventory grammar extension. The evidence is the text; `memb`'s semantics exist | medium (new grammar) | § 44/A, (1), (1) a) ab) also need TV/2021/79 § 12 (1)'s ownership, which **the layout does not decide** (replayed) |
| **OTH-1.** TV/2013/252 § 175 (34) b): sentence-level designation, address unread | → § 9 (3) | 1 | yes (inventory grammar: sentence designations); `ws` handles the line-broken old words | low–medium | none |
| **OTH-2.** H/2025/AB/1: address unread | → § 146 (2) | 1 | as AB, plus reading the decision's designation | medium | AB |
| **OTH-3.** TV/2026/34 § 209: the verifier's time is **contradicted**; the inventory reads 2026-09-27, as the event does | → § 188 | 1 | only after the contradiction is explained. The resolution reads the commencement clause; it is not a choice | medium | an adjudicated reading of TV/2026/34 § 63 |
| **OTH-4.** TV/2021/101 § 140: the inventory's commencement regime is unread (§ 10 (14)–(16) set conditions on property or elections) | → § 94 (4) | 1 | engineering if those paragraphs do not name § 140; evidence limitation if they do (an external fact). **Not read here** | – | reading TV/2021/101 § 10 |
| **J298. Hyphen join** (`pre_payload_join`, "munkaerő- kölcsönzésért") | TV/2018/116 § 13 + TV/2022/5 § 64 (+ T for § 64) → § 298 (5) | 1 | **layout-dependent**: whether the hyphen ends a line. As read, the words keep the space. The replay determines the unit, but the value would need the join | **high if applied as read** | T |
| **SRC.** `pre_source` | TV/2023/109 § 48 → § 51 (4) | 1 | no: the record's source provenance is not established | – | – |
| **Application.** Refusals `context` (Mth. § 85 (19)) and `absent` (TV/2017/197 § 321 b)) | → § 159 (4) b), § 165 (4) | (W5 oracle: sufficient as `inert`/`nocontext`) | no: no independent evidence that the instruction does not apply as read | **high** (deciding inapplicability without evidence) | – |

**All non-ownership holds together, without the layout: 36** (`nonG:…`): the 41, less the 2
application refusals and the 3 § 44/A that need ownership.

### 4.2 The ownership 64, given s99 (counterfactual, `gazette-A.json`)

The s99 gazette encoding was replayed on every disputed payload event together (`disputed`) and on
each one alone:

| | Provisions |
| --- | ---: |
| resolved | **41**: the 18 § 135, the 4 § 99 (3)–(3c), and 19 others (§ 104 (2) d), § 134 (1) c), d), § 135 (4) e), § 140 (2), § 143 (1) c), § 205 (1) b), § 216 (1) c), § 222 (1) c), (2) c), § 227 (3) b), § 262 (3) c), § 276 (1) b), § 279 (1) b), § 287 (2) b), § 294 (1) g) gg), h) hd), § 85 (1) c), § 99 (2) b)) |
| layout does not decide | **20**: § 101 (1) i), j), § 113 (1) c), § 115 (2) f), g), § 123 (5) c), § 215 (1) b), § 219 (3) c), § 22 (2), § 276 (2) b), § 294 (1) i)–n) and k) ka), § 295 (1) i), § 66 (3), § 83 (1) |
| base (typography) | **3**: § 2 (2) b), § 146 (3) e), § 83 e) |

- **Collateral:** none. The resolved set equals the `payload_layout` "decided" verdicts.
- **The layout evidence is unqualified.** The block rule's width (80) was calibrated on the base
  view only (W5 § 5). The calibration planning (`cal`) owns its qualification. The 41 are
  therefore a calibration-dependent ceiling, and the "Plus qualifying calibration strata" row is
  parameterised by the stratum set: the `gazette` list of a level spec takes exactly that
  stratum's payload event ids.
- **Layout-free evidence exists for 4 only.** The drafters' characterisations: TV/2020/135 § 40 a)
  and TV/2022/74 § 150 d), the only `closing`-scope operations among the 345 A events (3 others are
  `sentence`-scoped). Narrowing by them (`own`'s `narrow`) refutes the `leaf` reading of § 99 (3).
  - The replay injects W5's `closer` encoding as the stand-in for the surviving interpretations.
    s99 § 4 states that they share (3)'s full text.
  - **This is a counterfactual approximation of the narrowed consensus, not a run of it.**
- **Realistic ownership yield:**
  - 4 layout-free;
  - up to 41 with a qualified per-issue layout rule;
  - 0 more for the 23 without new evidence.
  - Even full recovery of the 64 gives 469/510 (91.96%, the lead's arithmetic).

### 4.3 The decision table (mode A; `levels-A.json`)

Each level is one cumulative engine replay with every resolution of the levels above it. The
engine is this worktree's build (= int2's C) unless stated.

| Evidence level | Kind | Engine | Determined | Remaining | Gap to 485 |
| --- | --- | --- | ---: | ---: | ---: |
| Current automatic baseline (int2) | **measured** | int2 (325721e) | **405** | 105 | 80 |
| After the approved correctness fixes (grp, simul) | **pending**: their engines have not landed. On the int2 engine, 405. In A, grp concerns C's carriers and simul § 9 (2) before 2019, which is determined at the cutoff, so no A change is expected *at the cutoff* | to be replayed with `--run` on their plain runs | 405 (int2 engine) | 105 | 80 |
| All recoveries independent of geometry | counterfactual | int2 | **442** | 68 | 43 |
| Plus qualifying calibration strata (shown: **every** stratum: the 33 disputed payloads + TV/2021/79 § 12 (1), and the § 298 (5) join) | counterfactual, parameterised | int2 | **480** | 30 | 5 |
| Maximum defensible reconstruction (+ § 94 (4), if TV/2021/101 § 10 does not name § 140) | counterfactual | int2 | **481** | 29 | 4 |
| *(not defensible)* + source hold § 51 (4) | counterfactual | int2 | 482 | 28 | 3 |
| *(not defensible)* + both application refusals (W5 oracle, sole sufficient) | oracle | int2 | 484 | 26 | 1 |

Each level's resolutions:

| Level | Resolutions | Provisions |
| --- | --- | ---: |
| Geometry-independent (37) | T | 18 |
| | AB | 3 |
| | PR | 2 |
| | C71 | 7 |
| | OTH-1, OTH-2, OTH-3 | 3 |
| | the § 99 narrowing | 4 |
| Calibration strata (38) | the 37 layout-decided ownership provisions | 37 |
| | the § 298 (5) join | 1 |
| Maximum defensible (1) | § 94 (4) | 1 |

- **Without the § 99 narrowing**, the geometry-independent level is 438.
- **Without any layout, the maximum defensible is 443** (geometry-independent + § 94 (4)) = 86.9%.
  This is a replay too (`levels-A2.json`): 0 collateral.

**Residual classification** (each provision by its binding root; other roots noted). The level
columns are the residual counts after each level.

| Category | Provisions and reason | At 405 | At 442 | At 480 | At 481 |
| --- | --- | ---: | ---: | ---: | ---: |
| **engineering limitation** | The 37 of the geometry-independent level: the evidence is in the gazette text (inventory components, the registered H/2022/ME/30, the Abtv., quotation boundaries, the designations); only the implementation is missing. Also § 94 (4), pending the reading of TV/2021/101 § 10 | 38 | 1 | 1 | 0 |
| **evidence limitation, pending qualification** | The 37 layout-decided ownership provisions and § 298 (5): evidence exists only in the layout, whose calibration is unqualified. They become engineering if a stratum qualifies | 38 | 38 | 0 | 0 |
| **evidence limitation** | 20 payload disputes the layout does not decide; 3 base disputes (typography failed, Phase 2.2); § 44/A, (1), (1) a) ab) (binding: TV/2021/79 § 12 (1)'s undecided payload ownership; also TV/2013/245 § 71 (1)). The gazette's words and layout admit several owners, with different values | 26 | 26 | 26 | 26 |
| **legal interpretation** | § 159 (4) b) (Mth. § 85 (19) refused `context`) and § 165 (4) (TV/2017/197 § 321 b) refused `absent`): whether each instruction applies as read needs adjudication | 2 | 2 | 2 | 2 |
| **source limitation** | § 51 (4): `pre_source`, the record's source provenance is unverifiable | 1 | 1 | 1 | 1 |
| total | | 105 | 68 | 30 | 29 |

Notes on the classification:
- The 20 undecided payload disputes could alternatively be put to legal adjudication, since the
  owner of closing words is a drafting reading. They are classified as evidence limitation because
  no source we hold establishes the boundary, and a reader's answer would be a new kind of
  evidence that would need its own registration.
- **Why the defensible ceiling falls below 485, precisely:** the 29 above.
  - **26 are evidence limitation.** They would need an ownership rule that neither the text nor the
    layout supports: base typography, or a boundary inside one line.
  - **2 are legal interpretation.**
  - **1 is source limitation.**
  - Reaching 485 needs 4 of these 29. Every candidate needs either evidence we do not hold or an
    inapplicability decision without evidence. Both are excluded by the rules.

**Mode C (/513, 95% = 488; `levels-C.json`):**

| Evidence level | Kind | Determined | Remaining | Gap to 488 |
| --- | --- | ---: | ---: | ---: |
| Current baseline (int2, v3.2 + `--primary`) | measured | **416** | 97 | 72 |
| After the correctness fixes | pending (grp, simul). The 33 provisions bound by ledger:094 (18) and ledger:091 (15) are their scope; no replay is possible yet. At most +33 | ≤ 449 | ≥ 64 | – |
| Geometry-independent | counterfactual: no C-specific layout-free root remains outside the grouping (C's other non-ownership roots are the ledger:187/265 words, which need the join) | 416 (+ fixes) | | |
| Plus all calibration strata (22 by the payload layout; 35 with the automatic path's words for ledger:187/265) | counterfactual | **451** (+ fixes ≤ 484) | 62 (≥ 29) | 37 (≥ 4) |
| Maximum defensible | | **≤ 484 = 94.3%** | ≥ 29 | ≥ 4 |

C's residual after the layout level:
- 26 undecided payload ownership disputes + 3 base: evidence limitation;
- 18 ledger:094 and 15 ledger:091: engineering limitation, pending grp/simul. The simultaneous-
  substitution semantics may instead be a legal-interpretation decision (R/2009/IRM/61 § 100 (2) a)).

## 5. Ranked route to 485/510 (task 4)

**Every cumulative value below is a counterfactual engine replay** (`route-A.json`, all 48 dates),
not arithmetic. Each row adds one mechanism to all the rows above it.

| Rank | Mechanism (provisions alone) | Evidence | Cumulative |
| ---: | --- | --- | ---: |
| 1 | payload-layout ownership (41) | **layout: needs a qualified calibration** | 446 |
| 2 | T: inventory as identity and time witness (18) | text | 464 |
| 3 | AB: Constitutional Court decisions by the Abtv. (3) | text | 467 |
| 4 | PR: payload repair for nested quotation marks (2) | text | 469 |
| 5 | J298: the hyphen join (1) | **layout** | 470 |
| 6 | C71: compound subtitle insertion (7) | text | 477 |
| 7 | OTH-1–4: § 175 (34) b), H/2025/AB/1 address, the § 209 time contradiction, the TV/2021/101 regime (4) | text (OTH-3 after adjudication; OTH-4 only if unconditional) | **481** |
| 8 | *(not admissible)* SRC: the source hold (1) | none | 482 |

- **Ranking.** Ranks 2–7 are ordered by provisions per mechanism. Rank 1 is placed first because
  every route needs it; it is ranked separately because its evidence is unqualified.
- **Mechanisms combine additively.** No row exposes a new blocker or loses a provision.

**The minimum set of mechanisms reaching 485: none exists among the admissible ones.**
- All seven admissible mechanisms together reach **481**.
- Without the layout mechanisms (ranks 1 and 5), the route ends at the layout-free maximum
  (§ 4.3).
- Every route to 485 needs at least 4 of the following, and each needs either evidence we do not
  hold or an inapplicability decision without evidence:
  - the 23 ownership disputes without evidence;
  - the 3 § 44/A (also ownership without evidence);
  - the 2 application refusals;
  - the source hold.

**No admissible route reaches 485/510.**

## 6. Measured versus projected (task 5)

| Measured (engine runs of implemented mechanisms) | Counterfactual (injected resolutions; projections) |
| --- | --- |
| int2 A = B 405/510, C 416/513 | every row of § 4.3 below the baseline |
| the stage shares 68.6 / 77.8 / 77.8 / 79.4 | W5's projected unit sets (recomputed from W5's cache) |
| configuration records, reproduction of the int2 states | the gazette, route and level replays |

**Assumptions of the counterfactual rows.**
- A confirmed held event applies with the words, targets and date as extracted. Its value is not
  checked.
- The gazette encoding reads the recorded line starts with the existing width-80 block rule,
  unqualified per issue.
- The § 99 narrowing is approximated by one surviving interpretation.
- J298's value would differ from the as-read words. Its determination counts, its value does not.
- **No row is an expectation. Each is a ceiling under its mechanism's assumption.**

## 7. Checks

| Check | Result |
| --- | --- |
| Reproduction | `p23int2-{A,B,C,C-v31}-plain` 2026-12-31 states byte-identical with this build |
| Configuration | `check-run` ok on the 6 int2 directories; every replay records `status: ok` |
| W5 projection recomputation | 42 / 96 / 114 / 140 / 175 from W5's cache = W5's D_engine (no cache miss) |
| Collateral of every replay | 0 newly undetermined, 0 changed determined values at all 48 dates (the diagnostic all-events gazette aside, § 4) |
| `make -j8 check` (Apple clang 17, macOS arm64) | **pass** (`make-check.log`) |
| `make lint` | **pass** (`make-lint.log`) |
| Engine, formal, mutants, sanitizers | no C change: no formal job, mutant or sanitizer run was due, and none was run |

## 8. Limits

- W5's oracle limits apply (W5 § 10).
- C's ledger:094 has no oracle world, because the tracer predates `iorder`.
- The C correctness-fix row cannot be replayed until grp and simul land. The harness takes their
  plain runs with `--run DIR` and their engine as ENGINE.
- The § 99 narrowing replay is an approximation (§ 4.2). `own` has no int2 run and no receipt; its
  narrowing was not run here.
- TV/2021/101 § 10 (14)–(16) and the TV/2026/34 § 209 time contradiction were not read: their rows
  state both outcomes.
- **A's cost-frontier step was not completed.** W5's optimisation (`analysis-A.json`) was stopped
  after about an hour on the contended host to free it for other agents.
  - A's sufficient sets (`stage-A.json`) are complete.
  - The decision table rests on the replays, not on that step.
  - C's analysis completed.
- Host contention (load average above 100 during the runs) makes the run times meaningless.
- **Not run:** Linux, Windows, thread-sanitize, fuzz. CI runs on push.

## 9. Data (`eval/a3/p23/dep2/`)

| File | Content |
| --- | --- |
| `dep2_run.py` | the W5 run on int2 |
| `static_att.py` | static attribution |
| `static-{A,B,C}.json` | static attribution outputs |
| `work/` | `stage-{A,C}.json`, `analysis-C.json`, `population-C.json`, `cache-{A,C}.jsonl` |
| `w5_projection_units.py`, `stages_measured.py`, `proj/` | the stage comparison |
| `gazette_worlds.py`, `gazette-A.json` | the ownership layout worlds |
| `route_worlds.py` | the cumulative replay harness |
| `route-spec-A.json`, `route-A.json` | mechanisms one at a time, and cumulative |
| `levels-spec-{A,C}.json`, `levels-{A,C}.json`, `levels-spec-A2.json`, `levels-A2.json` | the decision table; the layout-free maximum |
| `config-check.log`, `inspected.jsonl` | configuration check; hand inspection |

## 10. Amendment (2026-12-22): only the qualifiable calibration strata

**Input.** The calibration plan:
- `eval/a3/p23/cal/plan/plan-strata.json`, sha256 2a2fa4a8f4efe78026bfe337977c096685b1f661bf87abc2fe617850e8fa94a7;
- receipt `docs/a3/mt-p23-cal-amendment-2.md` on `fix/a3-p23-cal` at c354815, signed.

Only two strata can qualify: the Act bodies of **2014-186** (TV/2014/102) and **2022-211**
(TV/2022/74). They serve 6 roots in each mode:
- § 101 (1): TV/2014/102 § 11; C ledger:138;
- § 83 (1), § 113 (1), § 115 (2), § 123 (5), § 295 (1): TV/2022/74; C ledger:295, 301, 303, 308, 329.

All six are layout-*undecided* in the int2 graph. The s99 block rule does not decide any of them;
each one's gazette replay resolves 0 (`gazette-A.json`). Only the plan's hyphen signal, with
structural corroboration, could decide them.

### 10.1 Replay (counterfactual; `cal-spec-{A,C}.json`, `cal-{A,C}.json`)

**Method.**
- The base is the layout-free maximum: A 443 (`levels-A2.json`); C 416.
- The 6 roots are resolved with W5's two ownership worlds (`leaf`, `closer`), combined one at a
  time: all `leaf`, each root flipped to `closer` in turn, and all `closer` (8 worlds per mode,
  all 48 dates).
- A provision counts only if it is resolved in **every** world. That is what "the stratum decides
  the boundary, whichever it is" guarantees.
- The six roots touch disjoint sections, so the one-at-a-time combination stands for the full
  product. The worlds are flagged as such.

**Harness fix.** The first C attempt failed: `route_worlds.py`'s `encoder()` swapped `sys.argv`
inside worker threads, a race. The encoder is now built once, before the pool. The A replay was
re-run with the fixed harness and is identical (`cal-A.pre-fix.json` kept).

**Collateral:** none. Every world has 0 newly undetermined unit-dates and 0 changed determined
values.

| Mode | Resolved in every world | In some worlds only | Determined |
| --- | --- | --- | --- |
| A | **+4**: § 101 (1) j), § 113 (1) c), § 123 (5) c), § 295 (1) i) | § 115 (2) f) (undetermined when § 115 (2) is `closer`) | **447/510** (448 in the favourable world) |
| C | **+4**: the same | § 115 (2) f), § 118 (4), § 135 (7), § 143 (5), § 146 (1), § 146 (1) b) (all through § 115 (2); undetermined under `closer`) | **420/513** |

**Against the plan's ceilings.**
- **A:** the plan gives 409–410. The plan's strict 4 include § 115 (2) f) and exclude § 295 (1) i);
  the replay finds the reverse. Its loose 5 equal the union.
- **C:** the plan gives 426 (+10). Six of those ten hold only if § 115 (2)'s boundary falls one way,
  so the robust gain is +4.
- § 83 (1) stays undetermined in both modes: its other root, TV/2013/252 § 175 (14) (2013-222),
  cannot qualify.

### 10.2 The decision table, amended

**Mode A (/510):**

| Evidence level | Kind | Engine | Determined | Remaining | Gap to 485 |
| --- | --- | --- | ---: | ---: | ---: |
| Current automatic baseline | measured | int2 | 405 | 105 | 80 |
| After the approved correctness fixes (grp, simul) | pending; no A change expected at the cutoff | int2 for now | 405 | 105 | 80 |
| All recoveries independent of geometry | counterfactual | int2 | 442 | 68 | 43 |
| Layout-free maximum (+ § 94 (4), if TV/2021/101 § 10 does not name § 140) | counterfactual | int2 | 443 | 67 | 42 |
| **Plus qualifying calibration strata** (2014-186, 2022-211; only if both qualify when executed) | counterfactual | int2 | **447** | 63 | **38** |
| **Maximum defensible reconstruction** | counterfactual | int2 | **447 = 87.6%** | 63 | **38** |
| *Not defensible:* every layout stratum (the § 4.3 row) | counterfactual | int2 | 480 / 481 | 30 / 29 | 5 / 4 |
| *Not defensible:* + source hold, + both application refusals | counterfactual / oracle | int2 | 482 / 484 | | |

Until a stratum is executed and qualifies, the defensible figure is 443.

**Mode C (/513, 95% = 488):**

| Evidence level | Kind | Determined | Remaining | Gap to 488 |
| --- | --- | ---: | ---: | ---: |
| Current baseline (v3.2 + `--primary`) | measured | 416 | 97 | 72 |
| After the correctness fixes (grp, simul) | pending; 33 provisions in their scope (ledger:094 18, ledger:091 15) | 416 (≤ 449) | 97 (≥ 64) | 72 (≥ 39) |
| Geometry-independent | counterfactual | 416 | 97 | 72 |
| **Plus qualifying calibration strata** | counterfactual | **420** | 93 | **68** |
| **Maximum defensible** | counterfactual, + the fixes if they release all 33 | **420 (≤ 453 = 88.3%)** | 93 (≥ 60) | 68 (≥ 35) |
| *Not defensible:* every layout stratum, with the automatic path's words for ledger:187/265 | counterfactual | 451 (≤ 484) | | |

### 10.3 The 38 provisions that were "pending calibration", reclassified

Each provision is listed by the issue whose layout its binding root needs:

| Issue (instrument) | Provisions | Can it ever qualify with material we hold? | Why (plan § B3.3, § B4) |
| --- | ---: | --- | --- |
| 2012-080 (TV/2012/86, the Mth.) | 16: § 134 (1) c), d), § 135 (4) e), § 143 (1) c), § 205 (1) b), § 216 (1) c), § 222 (1) c), (2) c), § 227 (3) b), § 262 (3) c), § 276 (1) b), § 279 (1) b), § 294 (1) g) gg), h) hd), § 85 (1) c), § 99 (2) b) | **never** | 73 of 76 pages are Mt.-directed. The issue quotes no other law, so it has no fresh calibration material at all |
| 2013-103 (TV/2013/103) | 19: § 135 (1) a)–c), (2) a)–n), (3), § 287 (2) b) | **never** | under 59 held-out break items: too little material to meet the registered thresholds |
| 2015-041 (TV/2015/17) | 1: § 140 (2) | **never** | exposure E4 removes 141 of 146 pages: development has already read the material |
| 2016-088 (TV/2016/67) | 1: § 104 (2) d) | **not assessed** | the root is new in int2: `struct`'s line evidence exposed it. It is not in W5's graph, so not in the plan |
| 2018-207 / 2022-088 (TV/2018/116 § 13, TV/2022/5 § 64) | 1: § 298 (5) | **not assessed** | a hyphen join, not an ownership root, so outside the plan's scope |

The § 99 (3)–(3c) layout root is in 2019-210, which also cannot qualify (too few held-out items).
They are counted as layout-free through the designations narrowing (§ 4.2), which does not need
the layout.

**Classification: evidence limitation, not source limitation.**
- **Why not source limitation.**
  - Every one of these issues is held, complete and verified (`established`, no garbled pages).
  - Its text and layout are exactly what was published. Nothing is missing, damaged or
    unverifiable.
- **What is lacking.** Independent evidence that a layout reading of that issue is correct:
  - an issue that quotes no other law (2012-080);
  - an issue with too few unexposed items (2013-103);
  - an issue whose material development has already read (2015-041).
- **Why that is evidence limitation.** In each case the available source cannot establish the
  answer by any qualified method. That is the definition of evidence limitation.
- **The 2 unassessed provisions** are evidence limitation too, until a plan covers them.

### 10.4 Root counts reconciled

| Graph | Source | A payload roots (decided / undecided) | C payload roots (decided / undecided) | Base roots (A / C) |
| --- | --- | --- | --- | --- |
| **W5** | p22int (`dep/stage-{A,C}.json`, `graph.json`); the cal plan uses this graph | **22 / 15** (37) | **19 / 14** (33) | 10 / 4 |
| **int2, static** | the tracer's roots on the int2 final states (`static-{A,C}.json`) | 21 / 12 (33) | 19 / 12 (31) | 3 / 4 |
| **int2, full** | static + revealed by the sufficient-set search (`work/stage-{A,C}.json`) | **23 / 15** (38) | **19 / 14** (33) | 4 / 4 |

**Root by root, A.**
- **20 decided and 12 undecided** are the same roots in both graphs.
- **W5's other 2 decided** (TV/2012/86 § 85 (12) on § 135 (1) and on § 135 (2)) and **3 undecided**
  (TV/2014/102 § 11, TV/2021/79 § 12 (1), TV/2013/252 § 175 (14)) are present in int2. There they
  are revealed by the search, not static: int2's resolved holds put them behind another root.
  That accounts for 22 / 15.
- **int2 adds 1 decided root:** TV/2016/67 § 124 on § 104 (2), exposed by line evidence (§ 3).
- **6 of W5's 10 base roots are gone in int2**, resolved: § 215 (1), § 219 (3), § 294 (1),
  § 294 (1) g), § 295 (1), § 99 (2).

**Root by root, C.**
- **18 decided and 12 undecided** are the same roots in both graphs.
- **W5's ledger:060** (TV/2013/103 § 8 (11) on § 135 (1)) is gone in int2.
- **int2 adds ledger:156** (TV/2016/67 § 124 on § 104 (2)).
- **2 undecided** (ledger:138, ledger:133) are revealed in int2, not static.
- So the C counts agree, 19 / 14, with one root exchanged.

### 10.5 Final residual table at the defensible maximum (A, 447; 63 residual)

| Category | Provisions | Reason |
| --- | ---: | --- |
| engineering limitation | 0 | every engineering mechanism is included at 447 |
| **evidence limitation** | **60** | see the breakdown below |
| legal interpretation | 2 | § 159 (4) b) (Mth. § 85 (19), `context`), § 165 (4) (TV/2017/197 § 321 b), `absent`): whether each instruction applies as read |
| source limitation | 1 | § 51 (4): `pre_source`, unverifiable source provenance |
| **total** | **63** | 447 + 63 = 510 |

The 60 evidence-limitation provisions:

| Provisions | Reason |
| ---: | --- |
| 36 | layout-decided, but the issue can never qualify: 16 in 2012-080, 19 in 2013-103, 1 in 2015-041 (§ 10.3) |
| 2 | layout reading not assessed by any plan: § 104 (2) d), § 298 (5) |
| 16 | payload disputes neither the layout nor a qualifiable stratum decides: § 22 (2), § 66 (3), § 83 (1), § 101 (1) i), § 115 (2) f), g), § 215 (1) b), § 219 (3) c), § 276 (2) b), § 294 (1) i)–n) and k) ka) |
| 3 | base disputes (typography): § 2 (2) b), § 146 (3) e), § 83 e) |
| 3 | § 44/A, (1), (1) a) ab): binding root TV/2021/79 § 12 (1), whose issue 2021-118 cannot qualify; it also needs TV/2013/245 § 71 (1) (engineering) |

**C at 420** (93 residual):

| Category | Provisions |
| --- | ---: |
| engineering limitation, pending grp/simul | 33 |
| evidence limitation: the layout-decided or join-dependent provisions of non-qualifiable or unassessed issues | 35 |
| evidence limitation: undecided payload and base disputes | 25 |
| legal interpretation / source limitation | 0 |

### 10.6 Why the defensible maximum falls below 485

**A reaches 447, 38 short.** Every one of the 63 residual provisions is in the table above, and
none can be recovered defensibly with what we hold:
- **Even everything not in principle unqualifiable** (the 2 unassessed layout provisions, the 2
  legal readings, the source hold) gives only **452**.
- **The 36 provisions of 2012-080, 2013-103 and 2015-041** would need a layout reading those issues
  can never qualify. 2012-080 has no non-Mt. material; 2013-103 has too few items; 2015-041's
  material is exposed.
- **The 22 others** have no layout or text evidence that decides their owner.

**Reaching 485 needs at least 33 of the 36 unqualifiable layout provisions.** That is exactly what
the lead's framing excludes: a calibration whose generalisation cannot be substantiated.

**C reaches at most 453 (only if grp and simul release all 33 order/grouping provisions), 35 short
of 488,** for the same reasons.

**Checks for this amendment.**
- Harness and replays as above.
- `make -j8 check` and `make lint` were re-run on this commit (§ 7).
- No engine, tool or other-branch file changed. The cal branch and its data were only read.

**Data added** (`eval/a3/p23/dep2/`): `cal-spec-{A,C}.json`, `cal-{A,C}.json`, `cal-A.pre-fix.json`,
and `route_worlds.py` with the encoder fix.
