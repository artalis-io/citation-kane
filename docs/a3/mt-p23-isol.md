# A3 Phase 2.3 `isol`: fault isolation of instruction grouping, and one criterion for points

Status: **experimental development result.** Dated 2026-12-23. Branch `fix/a3-p23-isol` from
`fix/a3-p23-grp` at bbc6f81. Data (not in Git): `~/artalis.io/data/citation-kane/eval/a3/p23/isol/`.
No evaluation truth was opened and nothing was scored. No ledger reached a mode A or B input. No
registered output, ledger, run directory or receipt of another workstream was changed; grp, int2, int
and p22 runs were only read. Read by hand: the 13 amending provisions of § 4 in the Magyar Közlöny
issue texts (the spans the A records name). **A determination is not a correctness claim.**

## 1. In brief

- **Task 1, fault injection (mode C, every multi-part carrier section, 31 groups, 192 parts):** four
  faults, each part in turn, three groupings (as run by grp, grp's predecessor int2, fully atomic).
  **0 mismatches** between the rule's expectation and the engine in every grouping (§ 3). What
  isolation buys: at baseline 155 of 192 parts are eligible as grp groups them, 153 as int2 did, 109
  atomically; under the faults 16,334 sibling observations stay eligible (grp) against 3,237
  (atomic). On TV/2013/252 § 175 the natural fault already present ((34)'s orders disagree on § 9 (2))
  holds every one of the 34 paragraphs atomically, (3), (4) and (34) under int2, and only (34) under
  grp.
- **Finding (not changed): a removed introductory wording is not held by the pipeline, and the
  driver's answer is to coarsen.** Mode C takes the amended act from the ledger, so no operation is
  held; the driver's C9 then fails for the part and joins it with every sibling of its section: in
  173 of 192 injections the whole section becomes one instruction (4,294 sibling joins beyond the
  parts that share the words). Safe, but the opposite of isolation (§ 3.3).
- **Task 2, A/B shared-wording points:** 13 provisions (grp's 12 and TV/2016/67 § 129, numbered
  points). By the independence criterion with the shared words distributed (§ 2), **12 are justified**
  and keep their split; **one fails: TV/2020/135 § 40 c) ca)/cb)** (one point, the same target § 297 (4),
  order interaction). The fault injection confirms it: in A and B the only 4 mismatches are those two
  subpoints holding each other; joined, 0 (§ 4).
- **One criterion (correction 10):** the driver's pair criteria with C5 and C9 evaluated on points with
  their shared words distributed (`--instruction points`); A and B apply the same function to their
  records (`tools/mt_p23_isol.py regroup`). C then splits 7 more groups and § 40 into a), b), c); A and
  B join § 40 c) ca)+cb). Points-level decisions now agree in all modes (§ 2.3).
- **Results at 2026-12-31** (fixed denominators 510 A / 513 C; registered in brackets):

  | Run | Determined | grp | int2 |
  | --- | --- | --- | --- |
  | isol-C (points) | **435/513 = 84.8%** (416/494) | 429/513 | 416/513 |
  | isol-A = isol-B (criterion on whole sections) | **396/510 = 77.6%** (388/502) | 405/510 | 405/510 |
  | A/B, criterion on points only (plain replay, § 5.2) | equal to grp-A-plain: 0 units changed | | |

- **Collateral against grp:** C: **145 unit-dates (6 units) newly determined, 0 newly undetermined,
  0 changed values** (§ 130, § 188, § 295 (6), § 297, § 297 (4), § 66 (6)); each equals A's value (A/C
  common census: 374 units, 16,430 unit-dates, **0 value disagreements**). A, B: **0 newly determined,
  400 unit-dates (16 units) newly undetermined, 0 changed values**: all of TV/2019/34 § 100, which the
  criterion joins (as it does in C) because (2) and (7) insert units the base does not resolve
  (C2, C7), and A holds § 100 (4) (`held:identity_verified`). § 40 c)'s and § 71's joins cost nothing.
  **0 unsafe flags** in every mode against grp, int2, p23int and p22int. `wrong_confident` untouched
  (no scoring).
- **Decision needed (§ 6):** whether A and B apply the criterion to whole sections (one criterion with
  C, cost 9 determined units in A and B) or to points only (cost 0; § 100's paragraphs stay split in
  A/B though C keeps them joined).

## 2. The criterion (correction 10)

### 2.1 Statement

Two parts of one amending section are separate instructions only when every criterion of
correction 9 (docs/a3/mt-p23-grp.md § 2.2: C1–C4, C6–C8) holds with positive evidence, and:
- **C5 (points):** two points of one formula unit (paragraph, or section without paragraphs) are
  complete instructions when both are located in the view (labels a, b, c … or 1., 2., 3. at quotation
  depth zero; two-letter subpoints continue their point), they are different points (two subpoints of
  one point share that point's words and are joined), and each point, with the unit's words before its
  first point and after the last quotation of its last point **distributed** to it, names the amended
  act, holds a finite predicate, designates its own target in its own words, and holds its own
  quotation when its operations need words (a payload in the shared words is shared: joined).
- **C9 (points):** a point's own formula is that distributed formula.
A failing or unevaluable criterion joins; joins are transitive. No instrument is named anywhere.

### 2.2 Where it lives

- Mode C: `tools/mt_ledger_records.py --instruction points` (`point_formula`, `unit_points`,
  `distributed_points`, `formula_of`; `pair_criteria(..., points=True)`). `--instruction parts` is
  byte-identical to grp's driver output (events d6abe80e…, re-run here).
- Modes A, B: `tools/mt_p23_isol.py regroup` builds one candidate per record (its carrier located and
  corroborated in the instrument's view by the record's issue line, as the driver corroborates the
  ledger's carrier line) and calls the same `group_independent`. Ranges are expanded to their members
  where the labels allow, else kept as an unparsed range (overlaps everything). It runs after the line
  evidence and before the same-day ordering step, so the inventory and line steps see the records as grp
  did. The A/B commencement is the record's determined date: there is no commencement wording in which
  one part could name another (C4's naming test has nothing to read; a documented difference).
- `--scope points` (A/B only, uncommitted, § 7): only the points of one formula unit are judged.

### 2.3 Decisions by mode (points of one formula unit)

| Provision | A, B (records) | C (ledger carriers) |
| --- | --- | --- |
| TV/2015/223 § 86 a), b); TV/2016/49 § 10; TV/2017/197 § 321; TV/2019/126 § 89; TV/2019/34 § 102; TV/2020/65 § 18; TV/2023/70 § 72 | split (unchanged) | **split** (grp: kept by C5) |
| TV/2020/135 § 40 | a), b) apart, **c) ca)+cb) joined** | a), b) apart, c) ca)+cb) joined (grp: all four kept) |
| TV/2013/252 § 175 (34) a)–e); TV/2022/74 § 150, § 151; TV/2024/57 § 20; TV/2016/67 § 129 | split (justified) | the ledger records one carrier (the paragraph or section): one instruction |

The remaining difference is the ledger's granularity, not the criterion: C cannot split (34) without
attributing each ledger entry to a point (open, § 7).

Section-level decisions in A/B with the same criterion: 35 sections with several records, 33 split,
joined: TV/2013/245 § 71 (1)+(2) and TV/2019/34 § 100 (1)–(7) (C2 unresolved inserted designation, C7),
and § 40 c) — the same joins as C makes.

## 3. Task 1: fault injection (`tools/mt_p23_isol.py inject`)

### 3.1 Method

Input: grp's plain C run (base and engine input events, `grp-C-plain`); the population is every group of
the driver manifest with several carrier provisions (31). For each grouping, each part and each fault, the
engine is run on a copy of the events at the group's dates (a single-date run equals the full run's state:
checked, 2014-03-15 byte-identical). Faults (definitions in the tool's docstring): `payload` (corrupt and
refused as `payload_contradicted`), `target` (the unit renumbered 997: absent), `ambiguous` (old words that
occur twice → `occurrence`; for a re-enactment or title change a conflicting second reading →
`instruction_order` on that unit only; for an insertion a second insertion → `exists`), `intro` (every
operation under the removed words held). Expected: the faulted part held; parts in the same engine group
(instruction, date and phase) held; for `intro` the parts of the same formula unit held; a part inside a
faulted (not moved) title change held (fail-closed marking); every other part eligible. A conflicting
reading confines its doubt to the contested unit (iorder). Parts held at baseline are listed, not compared.

### 3.2 Results (`faults/C-grp.json`, `A-grp.json`, `B-grp.json`)

| Mode, grouping | Parts eligible at baseline | Faulted part held / expected | Siblings eligible (expected eligible) | Siblings held (expected held) | Mismatches |
| --- | ---: | ---: | ---: | ---: | ---: |
| C, grp (as run) | 155/192 | 610/610 | 16,334 | 156 | **0** |
| C, int2 (§ 175 (3)+(4)+(34) one) | 153/192 | 602/602 | 16,072 | 154 | **0** |
| C, atomic section | 109/192 | 426/426 | 3,237 | 8,885 | **0** |
| A (= B), as run (points apart) | 32/47 | 98/98 | 255 | 124 | **4** |
| A (= B), isol grouping (§ 40 c) joined) | 32/47 | 98/98 | 253 | 130 | **0** |
| A (= B), atomic paragraph | 9/47 | 23/23 | 0 | 23 | 0 |

20 (C) and 45 (A, B) injections were not applicable (a repeal has no payload or replacement).

**§ 175 (C).** Baseline: grp 31 of 34 paragraphs eligible ((34) held by `instruction_order`), int2 29
((3), (4) held with it), atomic 0. With grp's split: a fault in (34) leaves (3), (4) and the 29 others
eligible (every fault); a fault in (4) holds (4) only; a `payload` or `intro` fault in (3) holds (3) and
(4) (fail-closed marking of subtitle 5's subtree, expected), a `target` or conflicting-reading fault in
(3) holds (3) only. Under int2's grouping and atomically nothing more can be held: the natural fault
already holds them.

**The 4 A/B mismatches** are TV/2020/135 § 40 c) ca) and cb): a fault in one holds the other
(`same_date_conflict`, `uncertain_input`), though A and B give them separate instructions. They are one
point acting on one paragraph; with them joined (isol) the matrix has none.

### 3.3 The driver's response to a removed introduction (`faults/intro-regroup.json`)

C9 re-evaluated with the act's designation removed from the faulted part's formula unit, all other evidence
as recorded: under grp's and isol's criteria alike, 173 of 192 injections join the faulted part with parts
that do not share the removed words (all 34 paragraphs of § 175 for (3) or (34)). Together with § 3.1's
observation that no pipeline stage holds the part's own operations, the expected behaviour (hold the
dependent points, keep the others eligible) is not what the pipeline does. Not changed here: it is the
approved C9 (a failing criterion joins).

## 4. Task 2: the 13 shared-wording provisions in A and B

Read in the issue texts. Every provision has its act in the opening words ("A munka törvénykönyvéről szóló
2012. évi I. törvény" or "Az Mt."), and its predicate either in the opening ("Hatályát veszti …") or in the
closing words ("… szöveg lép."). Distributed verdicts (all points dated alike by A):

| Provision | Points (targets) | Own designation, own quotation | Verdict |
| --- | --- | --- | --- |
| TV/2013/252 § 175 (34) | a) § 9 (2) (two replacements), b) § 9 (3), c) § 10 (1), § 56 (2), d) § 59, e) § 234 (3) | yes, yes | justified |
| TV/2015/223 § 86 | a) § 130, b) § 294 (1) k) ka) | yes, yes | justified |
| TV/2016/49 § 10 | a) § 2 (2) b), b) chapter XVII (repeals) | yes, none needed | justified |
| TV/2016/67 § 129 (numbered) | 1. § 140 (1) b) ba), 2. § 209 (1) | yes, yes | justified |
| TV/2017/197 § 321 | a) § 44/A (1) b), b) § 165 (4), c) § 188 | yes, yes | justified |
| TV/2019/126 § 89 | a) § 66 (6), b) § 130 | yes, yes | justified |
| TV/2019/34 § 102 | a) § 197 (2), (3), b) § 213 d) (repeals) | yes | justified |
| TV/2020/135 § 40 | a) § 99 (3), b) § 295 (6), c) ca) and cb) both § 297 (4) | ca), cb): no (designation in c)) | a), b), c) justified; **ca)+cb) not** (one point, same target, C1, C7) |
| TV/2020/65 § 18 | a) § 115 (2) g), b) § 209 (2) a) | yes, yes | justified |
| TV/2022/74 § 150 | a)–j): ten distinct units | yes, yes | justified |
| TV/2022/74 § 151 | a)–f): six distinct units (text and unit repeals) | yes | justified |
| TV/2023/70 § 72 | a) § 80 (3), b) § 203 (2) (repeals) | yes | justified |
| TV/2024/57 § 20 | a)–e): five distinct units | yes, yes | justified |

Correction: § 40 c) ca)+cb) become one instruction in A and B. Its cost by replay: **0** (both plain and
consensus, § 5). The full-section criterion's further joins (§ 71, § 100) are not shared-wording cases;
their cost is § 5.1.

## 5. Runs and collateral

### 5.1 Runs (`isol/runs/`, runner `isol_runs.py`, a copy of grp's)

| Run | Events (sha256) | Seconds | Against grp |
| --- | --- | --- | --- |
| isol-A-plain / isol-A | 680ea27c… | 527 / 6,231 | instruction field differs on 11 events, nothing else |
| isol-B-plain / isol-B | 8d1c8b55… | 659 / 6,261 | the same 11 |
| isol-C-plain / isol-C | 17c319fd… | 700 / 5,945 | instruction field differs on 20 events (the 8 groups of § 2.3) |

Engine and tools at b37f0f1 + 73dcf14 (signed). Host load average 130–180 during the runs (other agents);
timings are not comparable.

| Against grp | Newly determined | Newly undetermined | Changed value | Appeared / disappeared |
| --- | --- | ---: | ---: | --- |
| C (consensus) | 145 unit-dates, 6 units | **0** | **0** | 0 / 0 |
| C (plain) | 153, 7 units (+ § 209 (2) a)) | 0 | 0 | 0 / 0 |
| A, B (consensus and plain) | 0 | 400 unit-dates, 16 units (§ 100's family) | **0** | 0 / 0 |

- Status changes at the cutoff: C 6 undetermined → determined (§ 130, § 188, § 295 (6), § 297,
  § 297 (4), § 66 (6)); A, B 9 determined → undetermined (alcím:5/A, § 9 (2), § 10 (1)–(4), § 11/A,
  § 22 (2) b), § 300).
- A/C census (isol): 374 common units, 16,430 unit-dates, **0 value disagreements**; A only 14 (grp 19),
  C only 42 (grp 32).
- Unsafe recovery: 0 in A, B and C against grp, int2, p23int and p22int.
- The C gains are the isolation of real faults: e.g. TV/2015/223 § 86 b)'s target § 294 (1) k) ka) is
  uncertain input, which under grp held a) (§ 130) too; split, § 130 takes A's text.

### 5.2 Points-only scope in A (plain replay)

grp-A-plain's engine input with only § 40 c) ca)+cb) joined, the engine over all dates: **0 units differ in
determination or determined text** from grp-A-plain. Consensus, B and the controls were not run for it.

## 6. Decisions for the lead

1. **A/B scope of the shared criterion.** Whole sections (as committed and run: one criterion with C, A and
   B lose § 100's 9 units at the cutoff, 400 unit-dates) or points only (cost 0, but § 100 and § 71 stay
   split in A/B while C keeps them joined).
2. **C9's response to a missing introduction** (§ 3.3): join the section (now) or hold the part.
3. **Point attribution in C** for paragraph-level ledger carriers ((34), § 150, § 151): would bring C's
   (34) in line with A (§ 9 (3), § 56 (2), § 59, § 234 (3)); not attempted.

## 7. Checks, and what was not done

| Check (macOS arm64, Apple clang 17) | Result |
| --- | --- |
| `make -j8 check` at 73dcf14 | **pass** (`grp_mutants` 21/21 rejected, 8 of them correction 10's; `mt_p23_isol` self-test) |
| `make lint` | **pass** |
| `mt_ledger_records.py --instruction parts` | byte-identical to grp-C-plain's driver events |

- **Not committed:** `tools/mt_p23_isol.py regroup --scope points` (§ 2.2, tested by its self-test) and
  this receipt. GPG signing stopped answering (passphrase cache expired; `gpg --clearsign` times out), and
  nothing is committed unsigned.
- **Not run:** isol rechecks (conservation, pre-commencement, held force, commencement boundary,
  silent-omission substitute) and the permutation test (scripts `isol_rechecks.sh`, `isol_permute.sh`
  ready); points-only A/B consensus runs; formal jobs (no C file of any formal area changed, no model
  changed); `make sanitize` (no C changed); Linux GCC and Windows (CI only).
- Limits: the fault injection is on the engine's input, so it tests isolation by the engine, not the
  detection of each fault (a corrupt payload without primary evidence would be applied); "eligible" needs
  every target determined at the date, so groups whose targets are undetermined for other reasons give no
  comparison (37 of 192 C parts held at baseline).
