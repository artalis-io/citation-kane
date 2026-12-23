# A3 Phase 2.3, workstream `ceil`: the decision table by cumulative replay on integration 4

Status: **experimental, analytical only.** Dated 2026-12-23. Branch `fix/a3-p23-ceil` from the local
`int4` head d3f3d02. Data (not in Git): `eval/a3/p23/ceil/` in the data tree.

What was and was not touched:
- No engine C file, tool, driver, inventory, ledger, registered output or threshold was changed. This
  receipt is the only file in Git. The analysis code is data-side (`ceil/*.py`).
- No earlier run directory or receipt was changed. The int4, int3, int2, dep, dep2, cal and own data were
  only read.
- No evaluation truth was opened, and nothing was scored. Nothing under `p23/heldout/` or `njt/` was read.
  The calibration draw was not run, and no geometry-derived decision is treated as determined.
- Hand inspection is logged in `ceil/inspected.jsonl` (2 lines). Two Magyar Közlöny texts we hold were
  read: the commencement provisions of TV/2021/101 and TV/2026/34 (§ 4.2).

**A determination is not a correctness claim.** Every row below the measured int4 row is a
counterfactual engine replay with resolutions injected. It is a ceiling under the mechanism's stated
assumption, not a measurement of an implemented mechanism.

## 1. In brief

**The decision table** (2026-12-31; fixed denominators 510 A, 513 C; common denominator 520 = the
union of the two; 95% = 485 / 488 / 494). Every counterfactual row is a cumulative engine replay (int4's binary,
all 48 grid dates), never a sum of deltas. A robust row is replayed in every interpretation world.

| Evidence level | Kind | A /510 | C /513 | A /520 | C /520 | Either /520 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Phase 2.2 | measured | 308 | 311 | | | |
| Integration 2 | measured | 405 | 416 | | | |
| Simultaneous substitution (int3) | measured | 405 | 433 | | | |
| Combined correctness fixes (int4) | measured | **405** | **439** | 415 | 445 | 456 |
| All defensible non-geometry recoveries | counterfactual | **451 = 88.4%** | **474 = 92.4%** | 461 | 481 | 481 |
| — of which without ownership (P4) | counterfactual | 439 | 462 | 449 | 469 | 469 |
| Plus qualifying calibration strata (*hypothetical: draw not run*; 2014-186, 2022-211) | counterfactual | **455 = 89.2%** | **478 = 93.2%** | 465 | 485 | 485 |
| **Maximum defensible reconstruction** | counterfactual | **455** (451 until a stratum qualifies) | **478** (474) | 465 | 485 | 485 |
| *Not defensible:* + every layout reading, the unqualifiable issues included | counterfactual | 493 | 498 | 503 | 505 | 505 |
| *(the same without ownership agreement: dep2's all-strata row + strata)* | counterfactual | 485 | 490 | 495 | 497 | 497 |

- **The defensible ceiling is below 95% in both modes**: A 455/510, 30 short of 485; C 478/513,
  10 short of 488. § 6 classifies every residual provision.
- **95% is reached only by reading the layout of issues that can never qualify.** Adding every layout
  reading (dep2's all-strata gazette encoding) to the maximum reaches A 493/510 and C 498/513. That adds
  38 (A) and 20 (C) provisions whose only evidence is the layout of 2012-080, 2013-103 or 2015-041, or
  one of two unassessed readings. The calibration plan rules those issues out (dep2 § 10.3).
- **Ownership share** of the non-geometry row (§ 5): A 12 of 46, C 12 of 35. In each mode that is the
  § 99 narrowing (4) and the ownership agreement (8). The rest is mode-specific: in A, the inventory
  witnesses and readers (34); in C, the point attribution and compound targets (23).
- **Differences from dep2:**
  - A is unchanged by int3/int4. All 34 dep2 worlds replayed on int4 resolve the same sets.
  - C released 23 provisions and exposed 2 blockers (§ 3).
  - Three findings move rows. dep2 had no non-geometry route for C; point attribution and compound
    targets give C +23. Ownership agreement (§ 4.4) gives +8 in each mode. Reading two commencement
    clauses confirms § 94 (4) and § 188 (§ 4.2).
- **Cutoff (2026-12-12) and 2026-12-31 agree in every measured run and every replay** (§ 7).
- **No replay used by a row has collateral.** There are 269 worlds in all. Against the plain run, at all
  48 dates, each has 0 newly undetermined unit-dates and 0 changed determined values. The one exception
  is a diagnostic agreement world used by no row (§ 8). There are 0 A/C value
  disagreements on the 520 at every row.

## 2. Method

- **Harness.** `ceil_route.py` is dep2's `route_worlds.py` (same world semantics: `certain`, `gazette`,
  `encode`, `new`, `baseline`), with three changes:
  - **Reads through the validator.** It reads through the run validator (`tools/a3_engine_config.py`, as
    `mt_p23_dep` uses it). It opens int4-A, -A-plain, -C and -C-plain with `Guard.open`. Each plain run is
    opened with the consuming engine, so the binary digest is checked: int4's 16aecf7 build, sha256
    161bfee7…, the runs' own. Replay output is written through `layout()` and read back through
    `open_states(..., unsealed=True)`, the witness check. Every run validated qualified. No legacy mode
    was used.
  - **`patch`.** A new world key, `patch`, replaces fields of an event (used for C's ledger records,
    § 4.3).
  - **More output.** It records the resolved set at the cutoff as well. It also records the compact value
    (state, wording, title, force) of all 520 union provisions, for the census.
- **Static attribution.** `ceil_static.py` is dep2's `static_att.py` on int4.
- **Counting.** As dep2 does:
  - Replays run on the plain run (the int4 consensus is not re-run on top).
  - A provision counts if it is undetermined in the int4 consensus run and det, dead or absent in the
    replay at 2026-12-31.
  - Fixed figure = measured + resolved.
  - The 520 census carries the consensus run's determinations over onto each replay. At the int4 row it
    reproduces int4's own census exactly: 404 / 11 / 41 / 64, 0 disagreements.
- **Robust levels.**
  - **Calibration.** A provision counts only if it is determined in every interpretation world (8 for the
    strata, as dep2 § 10.1).
  - **Ownership agreement.** It counts only if it is determined in every world *and* has the same value in
    all of them (§ 4.4).

## 3. Reconciliation with dep2 (task 1)

**Mode A.** The int4 events are dep2's int2 events, with the same 345 ids. Only 2 `instruction` names
differ (isol's § 40 c) join).
- The static analysis is identical: 105 undetermined, 53 roots, the same groups (P4 64, other Acts'
  identity/commencement/inventory 36, payload 2, application 2, source 1).
- Every one of dep2's 34 A worlds (`levels`, `levels-A2`, `cal`, `route`), replayed on int4, resolves
  exactly dep2's set: 0 differences.
- So int3/int4 released no A root and exposed none: § 9 (2)'s simul recovery is before the cutoff, and
  prov and isol change no A value.

**Mode C.** 97 → 74 undetermined. The 383 event ids are unchanged; 30 `instruction` names differ.

| Released by | Provisions |
| --- | --- |
| grp + simul (int3): root `X:ledger:094` (`instruction_order`) | 17: alcím 5 (title), 5/A, § 9 (1)–(3), § 10 (1)–(4), § 11 (1), (2), § 11/A, § 56 (2), § 59, § 234 (3), § 300, § 22 (2) b) |
| isol (int4) | 6: § 130, § 66 (6) (statically behind the § 294 (1) payload root), § 295 (6), § 297, § 297 (4) (behind § 99 (3)'s), § 188 (behind ledger:091) |

**Newly exposed blockers:**
- **§ 22 (2).** It was bound by ledger:094 and its ownership root. Now ownership alone binds it:
  `O:§ 22 (2)@payload:ledger:107`, layout-undecided.
- **§ 165 (4).** Its static root was ledger:091's `label`. isol split TV/2017/197 § 321 into points, which
  exposes the point's own refusal `R:ledger:177:absent`. That is the same application refusal A has for
  § 165 (4) (legal interpretation).
- **No other root appeared.** `X:ledger:094` is gone.

**dep2's C expectations against int4:**
- dep2 bounded C at "420 (≤ 453)": 416 + 4 strata + at most 33 from grp/simul.
- Measured: grp/simul released 17 of ledger:094's 18. ledger:091's 15 are not grouping: isol released one
  (§ 188), and § 4.3 explains the rest. isol added 6. Result: 439.
- dep2 found no geometry-free route for C. Two exist:
  - **The § 150 grouping holds.** The 13 provisions behind `H:ledger:187/265` are held by propagation
    through the ledger's single carrier for TV/2022/74 § 150. Only § 298 (5) needs the hyphen join.
  - **The ledger:091 refusal.** It is a compound insertion recorded with one target.

## 4. Mechanisms (task 2)

### 4.1 Mode A

| Mechanism | Provisions alone (replay) | Evidence standard (why defensible without geometry) | Status |
| --- | ---: | --- | --- |
| **T** inventory as identity/time witness (TV/2021/130 § 74, TV/2013/245 § 71 (2), TV/2019/110 § 79) | 18 | The verifier confirmed address, carrier, instrument and operation. The act inventory reads the time from the gazette text (exception paragraphs; H/2022/ME/30, `inv`'s registered evidence). No component is inferred | proposed (dep2), not implemented |
| **C71** compound subtitle insertion (TV/2013/245 § 71 (1)) | 7 | inventory grammar: the text names subtitle 24/A and § 44/A; `memb` semantics exist | proposed, not implemented |
| **AB** Constitutional Court decisions, time by Abtv. § 45 | 3 | statutory default rule in a held text (TV/2011/151); must refuse a pro futuro decision | proposed, not implemented |
| **PR** payload repair, nested quotation marks (TV/2019/34 § 100 (4)) | 2 | quotation boundaries in the text | proposed (general part of the `mth` repair), not implemented |
| **Single-root** § 9 (3) (sentence designation), § 146 (2) (H/2025/AB/1 address), § 188 (time), § 94 (4) (time) | 4 | text. § 188 and § 94 (4) are now **read** (§ 4.2): each event's date is the commencement clause's | proposed, not implemented |
| **N99** § 99 narrowing by the two "záró szövegrészében" designations | 4 | the drafters' own characterisation of the closing words refutes the `leaf` owner | **implemented on the unmerged `own` branch** (wip/a3-p23-own-33f44a5, `narrow`, Lean-proved). Not run on int4. W5's `closer` encoding stands for the narrowed consensus |
| **AG** ownership agreement (§ 4.4) | 8 | no owner is decided. Only provisions with the same value under both owners are determined | the payload-dispute consensus of `own` (`tools/mt_p23_consensus.py`, unmerged). Its only run (p22 bases) failed on a comparator bug, fixed in 150914d, never rerun. Approximated here by W5's two owners |
| All of the above together | **46 → 451** | | |

### 4.2 The two commencement readings (dep2's OTH-3, OTH-4)

- **TV/2021/101 § 140 → § 94 (4).**
  - § 10 (1): the act commences the day after promulgation, except (2)–(16).
  - No exception names § 140 or its subtitle 35. Promulgated 2021-06-28, so § 140 commences 2021-06-29.
    That is the event's date and the ledger's (ledger:254).
  - The conditional paragraphs (14)–(16) do not reach it. **Engineering, not evidence limitation:** the
    defensible A maximum is 451/455, not one less.
- **TV/2026/34 § 209 → § 188.**
  - § 209 is in subtitle 124. § 63 (3) names "a 123–125. alcím": the 61st day after promulgation
    (2026-07-28), which is 2026-09-27. That is the event's date and the ledger's (ledger:379).
  - The verifier's `contradicted` is its own misreading of a subtitle range. **Engineering.**

### 4.3 Mode C

| Mechanism | Provisions alone | Evidence standard | Status |
| --- | ---: | --- | --- |
| **PA** point attribution (ledger v3.3). A C instruction is split where A's point grouping of the same instrument is finer: same instrument, operation and target, unique match. The splits are TV/2013/245 § 71, TV/2016/67 § 129, TV/2019/34 § 100, TV/2022/74 § 150 and § 151, TV/2024/57 § 20 | 17 | the gazette's point structure, as isol's criterion reads it for A. The ledger records one carrier for these | **deferred open gap** (isol addendum § 1.3; int4 § 12 item 2), not implemented. The replay uses A's grouping as the stand-in. TV/2013/252 § 175 (34) does not map uniquely and was not split |
| **C71C** the compound insertion's targets. ledger:091 carries `scope_class: compound` ("new subtitle 24/A and new § 44/A (1)–(7)") but one target, § 44/A. The engine refuses it (`label`: the payload starts with the subtitle). Patched to A's two targets (alcím 24/A, § 44/A) | 10 | the ledger's own recorded scope and the payload's text | not implemented (ledger conversion) |
| **N99** | 0 alone; 4 with PA (§ 99 (3) is also held through § 150's grouping) | as A | as A |
| **AG** | 8 | as A | as A |
| PA + C71C | 23 (overlap: the 4 § 50 points) | | |
| All together | **35 → 474** | | |

A's T, AB, PR, single-root and C71 holds are not undetermined in C: the ledger supplies them.

### 4.4 Ownership agreement (new)

**Test.** Every payload-ownership root of a provision still residual at the calibration level was
replayed on the non-geometry level twice: once in W5's `leaf` world and once in its `closer` world
(`spec-M-agree.json`: 60 worlds in A, 56 in C). These are the two owners, and every such dispute has
n = 2.

Three outcomes:
- **Expressed and invariant.** The two worlds make the root's own disputed unit differ, and another
  provision is determined in both with the same value. A consensus over the owners determines it without
  deciding the owner. Found for two roots in each mode:
  - TV/2012/86 § 85 (44) on § 294 (1) (the leaf § 294 (1) i) differs): § 294 (1) j), k), k) ka), l), m),
    n);
  - TV/2021/79 § 12 (1) on § 44/A (1) a) (§ 44/A (1) differs): § 44/A, § 44/A (1) a) ab).
- **Not expressed.** For § 134 (1), § 135 (4), § 140 (2), § 205 (1), § 222 (1)/(2), § 276 (1), § 99 (2),
  § 113 (1) and § 294 (1) g)/h), both encodings give the same state everywhere on the 520. The engine's
  block rule reads the re-lined payload the same way. That is layout deciding the owner, as the gazette
  encoding does, not agreement, and **none of these is counted.**
- **Owner-dependent.** The rest are determined in both worlds with different values: no consensus.

**Cumulative replay.** Both roots in all four owner combinations on top of the non-geometry level
(`spec-M-ag.json`), and the two corners × the 8 strata worlds:
- The 8 are determined, value-invariant, with 0 collateral.
- The replay also determines § 294 (1) g) gg) and h) hd) (layout, excluded), and § 294 (1) i) and
  § 44/A (1) (owner-dependent, excluded).

**Caveats.**
- `own`'s consensus cuts the disputed words at every word boundary, which is more interpretations than
  W5's two owners. The 8 are an upper bound for it until it runs on int4.
- § 44/A (1) is determined in both worlds, but its wording is known under one owner only. It is not
  counted; it could add 1 under a state-only consensus.

## 5. Ownership share (P4, the next engineering step)

| Mode | Non-geometry row | Ownership (P4) | Other mechanisms | Without ownership (replay) |
| --- | ---: | --- | --- | ---: |
| A | 451 (+46) | **12**: N99 4 (§ 99 (3), (3a)–(3c)), AG 8 | 34: T 18, C71 7, AB 3, PR 2, single-root 4 | 439 |
| C | 474 (+35) | **12**: N99 4, AG 8 | 23: PA 17, C71C 10 (4 shared) | 462 |

- Without ownership, the non-geometry rows are A 439 and C 462 (replays).
- The qualifying strata (+4 in each mode: § 101 (1) j), § 113 (1) c), § 123 (5) c), § 295 (1) i)) are
  ownership too, but decided by layout. So all of the calibration row's gain is P4.
- **What the ownership branch would deliver on int4:** the 4 by `narrow` (implemented, Lean-proved, not
  merged, not run on int4). Its consensus gives at most 8 more, to be measured.

## 6. Residual at the defensible maximum (task 3)

Every residual provision, by its binding root.

### 6.1 Mode A: 455 + 55 = 510 (30 short of 485)

| Category | n | Provisions | Specific reason | What evidence could move it |
| --- | ---: | --- | --- | --- |
| evidence limitation: layout-decided, issue can never qualify | **36** | 2012-080 (TV/2012/86): § 134 (1) c), d), § 135 (4) e), § 143 (1) c), § 205 (1) b), § 216 (1) c), § 222 (1) c), (2) c), § 227 (3) b), § 262 (3) c), § 276 (1) b), § 279 (1) b), § 294 (1) g) gg), h) hd), § 85 (1) c), § 99 (2) b) (16). 2013-103 (TV/2013/103): § 135 (1) a)–c), (2) a)–n), (3), § 287 (2) b) (19). 2015-041: § 140 (2) (1) | the owner is readable only from the layout. 2012-080 quotes no other law (no calibration material); 2013-103 has too few unexposed items; 2015-041's material is exposed (cal plan § B3.3, § B4) | an independent textual witness of the boundary: a later instrument whose quoted old words span it (none among the held events; dep2's search found occurrence evidence only for § 99 (3)), or a qualified layout method from other material. Neither is held |
| evidence limitation: layout reading not assessed | **2** | § 104 (2) d) (2016-088, root exposed by `struct`), § 298 (5) (the hyphen join "munkaerő- kölcsönzésért", TV/2018/116 § 13 and TV/2022/5 § 64) | no plan covers them | a calibration plan for 2016-088; for § 298 (5), evidence that the hyphen is a real hyphen and not a line-end break (layout, or a lexical rule that would need registering) |
| evidence limitation: owner undecided, values differ | **10** | § 22 (2), § 66 (3), § 83 (1), § 101 (1) i), § 115 (2) f), g), § 215 (1) b), § 219 (3) c), § 276 (2) b), § 294 (1) i) | both owners are admissible and give different values. The layout does not decide (§ 83 (1) also needs TV/2013/252 § 175 (14), 2013-222). § 101 (1) i), § 115 (2) and § 83 (1) are in the qualifiable strata, but the hyphen signal decides § 101 (1) j) and not i). § 115 (2) f) holds in one world only | a drafting adjudication of each closing-words owner (a new evidence kind; it would need registering), or a later amendment quoting the words |
| evidence limitation: base dispute | **3** | § 2 (2) b), § 146 (3) e), § 83 e) | typography failed (Phase 2.2) | a qualified typographic reading of the base |
| evidence limitation: owner-dependent wording | **1** | § 44/A (1) | its wording depends on TV/2021/79 § 12 (1)'s owner (2021-118, cannot qualify) | as the undecided disputes |
| legal interpretation | **2** | § 159 (4) b) (Mth. § 85 (19), `context`), § 165 (4) (TV/2017/197 § 321 b), `absent`) | whether each instruction applies as read | an independent legal adjudication of each refusal |
| source limitation | **1** | § 51 (4) (TV/2023/109 § 48, `pre_source`) | issue 2023-187 is held with `source: 2`, `source_receipt: 0`: the copy's provenance is unrecorded | a provenance-receipted acquisition of issue 2023-187 from the official publication |
| engineering limitation | **0** | | every engineering mechanism is in the 455 | |

**Why the defensible ceiling is below 95%, precisely.**
- Reaching 485 needs 30 of the 55. Without the 36 unqualifiable layout provisions only 19 remain, so at
  least 11 of the 36 are needed.
- Even every residual outside those 36 (unassessed 2, undecided 10, base 3, wording 1, legal 2,
  source 1) gives 474.
- Every route to 485 therefore needs a layout reading of an issue the calibration plan has ruled out.
  That is a calibration whose generalisation cannot be substantiated. The not-defensible row (493) is
  the only one at or above 485.
- **No further development increment can close the gap:** the engineering residual is 0.

### 6.2 Mode C: 478 + 35 = 513 (10 short of 488)

| Category | n | Provisions | Reason / what could move it |
| --- | ---: | --- | --- |
| evidence limitation: layout-decided, unqualifiable issue | **18** | 2012-080: the same 16 as A. 2013-103: § 287 (2) b). 2015-041: § 140 (2) | as A. In C, § 135 (1)–(3) are not undetermined (the ledger records them) |
| evidence limitation: unassessed layout reading | **2** | § 104 (2) d), § 298 (5) | as A |
| evidence limitation: owner undecided | **10** | the same 10 as A | as A |
| evidence limitation: base | **3** | § 2 (2) b), § 146 (3) e), § 83 e) | as A |
| evidence limitation: owner-dependent wording | **1** | § 44/A (1) | as A |
| legal interpretation | **1** | § 165 (4) (`R:ledger:177:absent`, newly exposed in int4) | as A. § 159 (4) b) and § 51 (4) are determined in C |
| engineering / source | **0** | | |

- Reaching 488 needs 10 of the 35. The 17 outside the unqualifiable layout provisions would give 495
  only if every one moved, and none can move with what we hold:
  - 2 unassessed layout readings;
  - 10 owner adjudications;
  - 3 typographic readings;
  - 1 owner-dependent wording;
  - 1 legal adjudication.
- Every route to 488 therefore needs evidence not held, or a decision of inapplicability without
  evidence, just as in A. The engineering residual is 0.

### 6.3 On 520

- Maximum defensible: A 465, C 485, either 485. 95% is 494.
- Not defensible (every layout reading): A 503, C 505. The row's 520 figures are the all-layout census
  (495 / 497) plus the 8 agreement provisions, which are disjoint from it.
- The 520 adds no new category: the 7 A-only and 10 C-only population provisions are determined in the
  other mode, apart from those listed above.

## 7. Cutoff (2026-12-12) against 2026-12-31 (task 4)

- **Measured int4 runs.** A 405, A-plain 399, C 439 and C-plain 433 are the same at both dates.
  - The changed population is the same 598 at both dates (`dates-measured.json`).
  - No unit changes status between them.
  - No A or C event takes effect after 2026-12-12 (none in the window, none later).
- **Replays.** Every world's resolved set at the cutoff equals its 2026-12-31 set.
- **The 520 census** is identical at both dates in every row.
- So the prospective 2026-12-31 snapshot equals the cutoff on the publications held. It would differ only
  through publications after issue 2026/194, which the corpus does not hold.

## 8. Checks

| Check | Result |
| --- | --- |
| Validator | all four int4 runs `qualified`; every replay record `status: ok`, read back through the witness check |
| Reproduction | int4 static = dep2 static (A); dep2's 34 A worlds identical on int4; the int4-row census = int4 receipt § 9 |
| Collateral | 0 newly undetermined unit-dates, 0 changed determined values, every world, 48 dates (one diagnostic encoding world, TV/2013/103 `closer` on § 135 (2) alone, has 792 newly undetermined unit-dates and is excluded: it is not used by any row) |
| A/C value disagreements on the 520 | 0 at every row (interpretation worlds paired) |
| `make -j8 check`, `make lint` | **pass** (Apple clang 17, macOS arm64; `ceil/make-check.log`, `make-lint.log`) |
| Formal, mutants, sanitizers | no C changed: none due, none run |

Not run here: Linux, Windows (CI only), thread-sanitize, fuzz. CI runs on push (run id in the report).

## 9. Limits and what could not be done

- **Not run.** `own`'s narrowing and consensus were not run on int4: the branch is not merged. N99 and AG
  are W5-encoding stand-ins.
- **PA's stand-in.** PA uses A's grouping in place of a ledger v3.3. TV/2013/252 § 175 (34) did not map
  uniquely and was left as one carrier.
- **Counting by plain replay.** The consensus is carried over, not re-run on each replay. A provision
  that needs both the base-dispute consensus and a new resolution would be missed: an undercount, if
  any.
- **Two owners per dispute.** The agreement test covers W5's two owners per dispute only.
- **Layout exclusions.** The § 4.4 "not expressed" exclusions are judged on the 520 union, not on every
  unit of the state.
- **Not reached.** The 37 unqualifiable layout provisions were not looked at further. Any route through
  them needs evidence the brief excludes.
- **Host.** It was contended (load 4 to 10); times are not meaningful.

## 10. Data (`eval/a3/p23/ceil/`)

| File | Content |
| --- | --- |
| `ceil_common.py`, `ceil_route.py`, `ceil_static.py`, `ceil_dates.py`, `ceil_consunion.py` | guarded setup, replay harness, static attribution, cutoff measurement, consensus statuses on the 520 |
| `static-{A,C}.json`, `dates-measured.json`, `cons-union.json` | their outputs |
| `dep2-specs/`, `spec-*.json`, `mkspec_C.py`, `mkspec_own.py`, `mkspec_ag.py`, `pa-map.json` | world specs and generators |
| `r-*.json` (+ `.log`) | every replay |
| `ceil_analyse.py` → `analysis.json`; `agree_analyse.py` → `agree-{A,C}.json`; `ag_final.py` → `ag-final-{A,C}.json`; `ag_census.py` → `ag-census.json` | the tables |
| `inspected.jsonl` | hand inspection |
