# A3 Phase 2.3, workstream `mech`: the five geometry-free mode A mechanisms on integration 4

Status: **experimental, development.** Dated 2026-12-25. Branch `fix/a3-p23-mech` from the int4 head
d3f3d02. Data (not in Git): `eval/a3/p23/mech/` in the data tree.

What was and was not touched:
- Changed: `tools/mt_act_inventory.py` (the act inventory and its annotation) and its test
  `tools/test_act_inventory.py`. New: `tools/mech_mutants.py`, `tools/mt_verifier_clauses.py`. Two
  `Makefile` lines.
- **No C file, formal model, source map, ledger, driver, engine or payload-ownership code changed.** So no
  Lean job was due and none was run. The parallel `own2` port (`src/apply/apply.c`, `formal/lifecycle`,
  `tools/mt_p23_consensus.py`) shares no file with this branch.
- No evaluation truth was opened, and nothing was scored.
- Nothing under `p23/heldout/` or `njt/` was read, and `eval/a3/p23/` was never walked.
- The calibration draw was not run. No geometry-derived decision became determined. The ledger was not
  changed: v3.3 stays deferred.
- No earlier run directory or receipt was changed. The int4, ceil, dep2 and resid data were only read.

**A determination is not a correctness claim.** Every figure below is the current defensible ceiling under
the identified mechanisms and the available evidence. None is an intrinsic ceiling.

## 1. In brief

- **Results at 2026-12-31** (fixed denominators 510 A / 513 C). These are fresh consensus runs of the SR
  stage, read through the guard:

  | Run | int4 | mech | Change |
  | --- | ---: | ---: | ---: |
  | A | 405/510 | **432/510 = 84.7%** | +27 |
  | B | 405/510 | **432/510** | +27 |
  | C (v3.2 + `--primary`) | 439/513 | **439/513 = 85.6%** | 0 (events byte-identical with int4's) |
  | C-v31 (+ `--primary`) | 437/513 | **437/513** | 0 (byte-identical events) |

- **Per mechanism, measured against the ceiling's estimate** (A, provisions on the 510):

  | Mechanism | Estimate | Measured | Note |
  | --- | ---: | ---: | --- |
  | T | 18 | **18** | |
  | C71 | 7 | **0** | finding, § 3 |
  | AB | 3 | **3** | |
  | PR | 2 | **2** | |
  | single-root | 4 | **4** | |
  | total | 34 | **27** | |

- **Collateral against int4:** 0 newly undetermined unit-dates, 0 changed determined values, 0 appeared or
  disappeared, 0 unsafe rows, in A, B, C and C-v31. Newly determined: A and B 53 units / 1,231 unit-dates;
  C 0. Mode C does not change, by design. Every newly determined
  provision reconciles with int4's residual inventory: **27 of 27, UNRECONCILED 0** (§ 9).
- **C71 = 0 is a finding, not a shortfall to recover.**
  - The grammar reads the compound insertion of TV/2013/245 § 71 (1), and its membership.
  - The event's only remaining hold is the payload repair.
  - Its payload still reads "amunkáltató amunkaviszony" in § 44/A (7). The repair inserted spaces after
    "(7)", before "(1)–(3)" and between words, not at quotation boundaries.
  - The ceiling's 7 applied the extracted words unchecked (dep2 § 6: "Its value is not checked").
  - The PR rule was not relaxed.
- **One bug was found by the generalisation exercise** and fixed (5a1559f): applicability points were
  read through the word "megsemmisített".
- **Cutoff 2026-12-12 = 2026-12-31** in every run (§ 7).
- **Four-population census** on the 520 at every date: both 426, A only 16, C only 19, neither 59, **0 value
  disagreements** (int4: 404, 11, 41, 64).
- **Controls:**
  - conservation 0 unaccounted;
  - pre-commencement, held force and commencement boundary: 0 violations;
  - silent-omission substitute: 437 present, 8 superseded, 0 absent;
  - 8-seed permutation: 0 differences in A, B, C and C-v31;
  - unsafe: 0 rows in 23 checks;
  - the 24 historical § 128 unsafe unit-dates: preserved, none reproduced;
  - iorder-perm harness: 0 / 0 / 0.
- **The lead's clarifications** are each covered:
  - AB's typed outcomes and the Abtv. version per decision: § 3.3;
  - T's circularity guard with planted cases: § 3.1;
  - generalisation outside the Mt.'s chain: § 8;
  - residual conservation against the resid inventory: § 9;
  - no scope expansion: the ceiling's figures are used as upper bounds only.

## 2. Commits

| Commit | %G? | Content |
| --- | --- | --- |
| f5a2551 | G | T: the act inventory as identity and time witness of a refused record |
| 9a346a6 | G | C71: compound subtitle insertion |
| 7d2954c | G | AB: Constitutional Court decisions dated by Abtv. § 45 (1) |
| ac0c3c5 | G | PR: payload repair at nested quotation marks |
| 24ee06d | G | single-root: sentence designations, the units of unread clauses, the verifier's undated clause |
| 5a1559f | G | AB fix: applicability points and annulments read by the verb (§ 8) |
| this receipt | G | |

- The commits follow the brief's order. No mechanism needed another's code.
- **The runs were made at the stage commits.** 5a1559f only changes the listing of applicability points.
  - Its inventory differs from 24ee06d's in one field only: `decision_time.applicability` of H/2025/AB/1,
    which now lists point 5.
  - Its annotation of the A, B and C stage inputs is byte-identical with the SR stage's output (checked).
  - So the SR runs stand for the head.

## 3. The mechanisms: rule, evidence standard, refusals

All five live in `mt_act_inventory.py annotate` (modes A and B only; in mode C the inventory still only
contradicts). The inventory is regenerated per stage with that stage's tool.

### 3.1 T: the act inventory as identity and time witness

**Rule.** A held record becomes certain only when all of the following hold:
- Its refusal names only components the verifier left **unread**: `verify_time` or `time_unresolved` (time),
  `verify_address` (address).
- Every other verdict is `confirmed`.
- Its other reasons are only the ones the refusal itself causes, or the record pipeline's own inventory:
  - `no_witness`: no identity witness is issued for an unsupported record;
  - `pre_group`: the group is incomplete while the record is refused;
  - `pre_time`: a conditional time is no calendar time;
  - the record pipeline's own inventory reasons.
- The act inventory reads the **same view's** complete instruction, one to one, with all four components
  (operation, target, payload, time) equal to the event's.

**Evidence standard: an independent reading of the same gazette text.**
- The record (the amendment parser) and the inventory (another grammar) read the text separately.
- The verifier's gap is filled only where the verifier says *unread*, never where it says *contradicted*.
  The single-root exception in § 3.5 is documented there.

**Circularity guard: the witness must be disjoint from the event's own claim.**
- The time must come from a commencement clause **outside the instruction**. The inventory now records each
  provision's governing clause span (`time_clause`), and the span must be disjoint from the instruction.
- Or it must come from typed evidence of **another instrument and another view**: the `time_evidence`
  determination is neither the event's instrument nor its file.
- The guard also applies to identity-verified records now. That changed no int4 event.
- Planted circular cases, all refused (`test_mech_t`):
  - the instruction's own words as the time clause;
  - evidence naming the event's own instrument;
  - evidence read from the event's own view.
  - The positive control is evidence of H/2022/ME/30 from another view.
- Mutants: 9.

**Other refusals (tests):**
- a contradicted time;
- an unread verdict the refusal does not name;
- a refusal of another component;
- another integrity reason;
- an identity reason (`witness_text`);
- another view;
- another date (contradiction, held).

**Measured: 18** (estimate 18).
- TV/2021/130 § 74: subtitle 87, § 196 (1)–(5), § 197 (1)–(5). Its time is from H/2022/ME/30, `inv`'s
  registered evidence.
- TV/2013/245 § 71 (2): § 50 (1) a), b), (2) a), b).
- TV/2019/110 § 79: § 34 (3).
- The same rule also certifies TV/2022/5 § 63 (§ 214 (1) f)), whose time is from the same evidence. §
  214 (1) f) is **outside both fixed populations and the 520**: `dep/population-{A,C}.json` have no entry for
  it. It is not counted and not in the residual, so the residual diff does not list it. The evidence is the
  same kind as § 74's, so the recovery is kept; it is recorded here as outside the denominator.
- TV/2022/5 § 64 stays held by `pre_payload_join` (the hyphen, layout).

### 3.2 C71: compound subtitle insertion

**Rule.**
- "… a következő N. alcímmel egészül ki: „N. Cím / M. § …”" is read as one INSERT of the subtitle and its
  sections (formula `F2-compound`).
- The membership is read from the payload's own lines:
  - the first line is the heading, with the label the formula names;
  - every line opening a section is a member. A section opening is its label, then "(1)" or capitalised
    text; a citation at a line start continues in lower case.
  - The sections must be strictly increasing.
- `pre_semantics` (the record's operation reading disagrees with the independent one) is resolved **only**
  by this reading. The engine applies it with the membership semantics (`memb`).

**Evidence standard: the payload's text.** The gazette sets each section on a new line.

**Refusals, typed `compound_membership:*`:**
- another label in the heading;
- a section opening inside a line;
- a section out of order;
- a nested quotation;
- a line like another heading or a numbered point;
- no section after the heading.
- Also: another formula's operation disagreement, a membership the event reads otherwise, and a payload
  repair that still holds.
- Mutants: 7.

**Measured: 0** (estimate 7).
- The inventory reads TV/2013/245 § 71 (1) as INSERT [subtitle 24/A, § 44/A]. A naive line rule also
  took a citation line "205. § (3) bekezdés" as a member; the capitalisation condition refuses it.
- With C71 the event's only remaining hold is `pre_payload_repair`. I checked this by removing that hold,
  which made the event certain.
- PR refuses the repair (`repair_not_quotation_boundary`). The repair map (2013-218, digest e4310ad…, the
  record's own) inserted 11 spaces in the line "(7)Az(1)–(3)bekezdésbenfoglaltak…":
  - after "(7)";
  - around "(1)–(3)";
  - between words.
- Even repaired, the line reads "amunkáltató amunkaviszony" (the true text has "a munkáltató a
  munkaviszony"). The record's words and the inventory's reading both carry that defect.
- **Why the ceiling's 7 rested on unchecked words:**
  - dep2's `certain` world applied a held event "with the words, targets and date as extracted". Its value
    is not checked (dep2 § 6).
  - No A/C comparison could catch it. In mode C, § 44/A (7) is undetermined: ledger:091's compound
    targets (C71C) are deferred. So the ceiling's "0 A/C value disagreements" did not cover it.
  - Applying the event would have determined § 44/A (7) with a wrong word. Partial application is not
    allowed: the insertion is one event.
- § 44/A, (1) and (1) a) ab) would also need TV/2021/79 § 12 (1)'s owner. That is a typed blocker of
  another event and stays.

### 3.3 AB: Constitutional Court decisions, Abtv. § 45 (1)

**Rule.**
- The inventory reads a decision's annulment point: "… az Mt. N. § (k) bekezdés(ének) „W” szövegrésze …
  megsemmisíti", the words and the target. Every designation in the point must agree.
- It reads the typed time outcome of the whole operative part (every point up to "Indokolás"):

  | Outcome | Words | Time |
  | --- | --- | --- |
  | `default` | none of the below | Abtv. § 45 (1): the day after publication |
  | `stated_default` | "… közzétételét követő napon hatályát veszti" | the day after publication, in the decision's words |
  | `explicit` | one date ("2013. április 30-ával", "… napjával"): pro futuro, or back in time with a date | that date; **the default is never applied** |
  | `ambiguous` | two different dates | refused |
  | `retrospective` | "visszamenőleg", "visszaható", "ex tunc" without a date | refused |
  | `prevention` | "nem lép hatályba" | refused (no annulment of a text in force) |
  | `departure` | § 45 (4) invoked without a date | refused |
  | applicability | a point "… nem alkalmazható" without the verb "megsemmisíti" | no text change; listed only |

- **The Abtv. version.**
  - New command `abtv` reads § 45 (1) from the held Abtv. view (TV/2011/151, `2011-136/01.txt`, sha256
    ff1c2f3a…) and checks that it states the default.
  - It scans the corpus for every amendment of § 45:
    - TV/2013/131 inserts (1a) (2013-07-12);
    - TV/2018/122 replaces (6) (2018-12-20);
    - TV/2025/111 replaces (1) (2025-12-19);
    - TV/2026/52 replaces (1) (2026-09-18).
  - The default applies only when (1) as promulgated is the text in force on the publication date: no
    amendment of (1) or of the whole section by then, and every other inserted or replaced paragraph not
    naming "(1) bekezdés".
  - (1a) concerns the Fundamental Law's amendments (read by hand); (6) concerns criminal review.
  - The time source must be another view than the decision's.
- The event must equal the reading in words, target, sentence and date.

**Evidence standard.** The decision's own operative words, or the statutory default in a held text, in its
version on the decision's publication date (reconstructed from the Magyar Közlöny issues held; never the
Nemzeti Jogszabálytár).

**Per decision:**

| Decision | Published | Outcome | Abtv. version applied | Date | Provisions |
| --- | --- | --- | --- | --- | --- |
| H/2014/AB/17 | 2014-05-30 | `default` | § 45 (1) as promulgated (TV/2011/151); amended by then: (1a) only | 2014-05-31 | § 65 (5), § 65 (6) |
| H/2023/AB/22 | 2023-10-04 | `default`; point 2 applicability (no text change) | § 45 (1) as promulgated; amended by then: (1a), (6) | 2023-10-05 | § 276 (8) |
| H/2025/AB/1 | 2025-02-27 | `stated_default` (point 4); point 5 applicability | not needed (the decision's own words). § 45 (1) as promulgated was in force: its replacement is dated 2025-12-19 | 2025-02-28 | § 146 (2) (single-root, § 3.5) |

**Refusals (tests):**
- pro futuro against the default date: contradiction;
- two dates;
- retrospective;
- prevention;
- departure;
- (1) replaced by the date;
- a paragraph naming (1);
- (1) not read;
- before the Abtv.;
- the rule read from the decision's own view (circular);
- other words;
- another reason;
- no Abtv. evidence.
- Mutants: 12.

**Measured: 3** (estimate 3).

### 3.4 PR: payload repair at nested quotation marks

**Rule.** `pre_payload_repair` falls only when all of the following hold:
- Every space the extraction repair (`mk_text.py --respace`, the `mk/text-repair` maps) inserted in the
  record's carrier separates a letter or digit from an **inner** quotation mark, on the mark's outer side,
  inside the outer quotation. The carrier is the issue span in the repaired issue text; the map's
  `repaired_sha256` must be that text's.
- The quotation marks are balanced and nested at most two deep.
- No inner closing mark precedes the formula's own words ("szöveg", "szövegrész", "rendelkezés lép"). If
  one did, the inner mark could be the outer boundary.
- The inventory's quotation reading equals the event's words.

**Evidence standard.**
- The boundaries come from the text.
- The source text (`text-source`) read „legalább„Bizalmas!”minősítési"; the respacing only separates the
  inner quotation from the words around it.

**Refusals (tests), typed:**
- a space inside a word;
- a space after a label;
- a space at the payload's boundary;
- a space before the outer opening mark after a letter;
- a space after the outer closing mark;
- an ambiguous inner boundary;
- unbalanced marks;
- nesting three deep;
- a map of another text;
- no repair maps;
- other words.
- Mutants: 8.

**Measured: 2** (estimate 2): TV/2019/34 § 100 (4) → § 11 (1), (2). Its two inserted spaces are around
„Bizalmas!”.

### 3.5 Single-root

| Provision | Root | Rule | Evidence standard |
| --- | --- | --- | --- |
| § 9 (3) | TV/2013/252 § 175 (34) b), refused `verify_address` (unread) | "N. § (k) bekezdés(ének) első és második mondatában": one REPLACE_TEXT per sentence, matched only to the event of that sentence. Then T supplies the unread address | the designation's words |
| § 146 (2) | H/2025/AB/1 1., refused `verify_address` | the decision's "N. § (k) bekezdés <ordinal> mondatának utolsó fordulata („W”)" with AB's time | the decision's words |
| § 94 (4) | TV/2021/101 § 140, time unread (`regime_unread_clause`) | a commencement clause whose time is not read but whose units are is unread **only for the units it names**. Those are every "N. §" and "N. alcím" over its text. A chapter, a part or the act as a whole leaves it unread. A list part unread for every unit is bounded the same way. § 10 (13)–(16) name §§ 93, 96–99, 103, 105–110, 122, 130, 144, 181, 190, 192, 66 and subtitle 14, not § 140 (subtitle 35). So the general clause gives 2021-06-29 | the commencement clause's text |
| § 188 | TV/2026/34 § 209, time **contradicted** by the verifier | a contradicted time yields only when the verifier's own reading of the governing clause has no date (kind event or unread). The clause is matched uniquely by its opening words in `mt_verifier_clauses.py`'s record of `verify-dump clauses`; a dated verifier clause never yields. The verifier reads § 63 (3) ("A 19–34. alcím … a 123–125. alcím … az e törvény kihirdetését követő 61. napon") as kind `event`. The inventory reads 2026-09-27 = the record's date | the clause's text, and the verifier's recorded undated reading. The verifier's "contradicted" is no contrary date |

**Refusals (tests):**
- a whole-paragraph event against a sentence operation;
- a chapter named by an unread clause;
- a section in a named subtitle;
- the act as a whole;
- no verifier clauses;
- a dated verifier clause;
- two matching verifier clauses.
- Mutants: 7.

**Measured: 4** (estimate 4).

## 4. Tests and mutants

- `tools/test_act_inventory.py`: new `test_mech_t`, `test_mech_c71`, `test_mech_ab`, `test_mech_pr`,
  `test_mech_single_root`.
  - Each has positive cases and the negative cases above.
  - The planted circular, pro futuro, ambiguous-boundary and unread-membership cases all refuse.
  - The earlier test "a sentence-level designation is not read" now expects the reading, by design.
- `tools/mech_mutants.py` (in `make check`): **42 one-line mutants, all rejected**. T 9, C71 7, AB 12, PR 8,
  single-root 7.
  - No formal model was added, so no formal mutant and no `checks.json` change.
  - The CI lifecycle shards are unchanged.
- `tools/mt_verifier_clauses.py --self-test` is in `make check`.

## 5. Runs (`eval/a3/p23/mech/runs/`, runner `mech_runs.py`)

**The runner** is a copy of int4's `int4_runs.py`. What changed:
- The stages are this branch's signed commits T, C71, AB, PR and SR. Each stage's engine and tools come
  from `git archive`.
- The act inventory is regenerated per stage with the stage's own tool, into `mech/inputs/<commit>/`.
- From AB on: `abtv.json`. From PR on: the repair maps (read only). From SR on: the verifier's clauses
  (the stage's `build/verify-dump`).
- Every other input and flag is int4's.
- Every run is fresh and validated through the guard.
- Host: macOS arm64, Apple clang. The host was shared, with load 40 to 110, so the times are not
  meaningful. Consensus runs took about 5,400 s each.

| Run | Events sha256 | Note |
| --- | --- | --- |
| mech-T/C71-A(-plain) | b13f7f70… | C71 = T |
| mech-AB-A | 5e880ff3… | |
| mech-PR-A | 45a2e9be… | |
| mech-SR-A | f9909380… | |
| mech-SR-B | 2b633b92… | |
| mech-{T,C71,AB,PR,SR}-C(-plain) | **17c319fd… = int4-C** | byte-identical events at every stage |
| mech-SR-C-v31 | 7498bf19… = int4-C-v31 | |

**Increments** (A at 2026-12-31, by each stage's own runs; plain in brackets):

| Stage | Commit | A consensus | A plain | Newly determined (A consensus, against the previous stage) | Unsafe |
| --- | --- | ---: | ---: | --- | ---: |
| int4 (reference) | d3f3d02 | 405 | 399 | | |
| + T | f5a2551 | **423** (+18) | 417 | 28 units / 637 unit-dates: subtitle 87, § 196 (1)–(5), § 197 (1)–(5) (dead by the cutoff), § 50 (1) a), b), (2) a), b), § 34 (3) | 0 |
| + C71 | 9a346a6 | **423** (+0) | 417 | none; states byte-identical with T's | 0 |
| + AB | 7d2954c | **426** (+3) | 420 | 5 units / 134: § 65 (5), (6), § 276 (8) | 0 |
| + PR | ac0c3c5 | **428** (+2) | 422 | 13 units / 325: § 11 (1), (2) | 0 |
| + SR | 24ee06d | **432** (+4) | 426 | 7 units / 135: § 9 (3), § 146 (2), § 188, § 94 (4) | 0 |

- No stage changed a determined value or made anything undetermined.
- B equals A at every stage. Its stage plains are checked against int4-B-plain: 28 → 28 → 33 → 46 → 52
  units.

C is 439/513 at every stage. Its events are byte-identical with int4's. This is by design: the mechanisms
act only in modes A and B.

## 6. Collateral and controls (`controls/`, `controls-legacy/`; scripts `mech_controls.py`, `mech_rechecks.sh`, `mech_permute.sh`)

`mech_controls.py` is a reduced copy of int4's controls. It ran under `tools/a3_guarded_exec.py`:
- `--part qualified`: every run validated, strict;
- `--part legacy`: p22int and p23int under `--legacy-run`, output labelled.

**Collateral** (census of all 48 grid dates, unit-dates):

| Against | Mode | Newly determined (units / unit-dates) | Newly undetermined | Changed value | Appeared / disappeared |
| --- | --- | --- | ---: | ---: | --- |
| **int4** | A, B | **53 / 1,231** | **0** | **0** | 0 / 0 |
| **int4** | A, B plain | 52 / 1,225 | 0 | 0 | 0 / 0 |
| **int4** | C, C plain, C-v31, C-v31 plain | 0 | 0 | 0 | 0 / 0 (states byte-identical) |
| int3 | A, B / C | 53 / 6 (isol's, as int4) | 0 | 0 | 0 / 0 |
| int2 | A, B / C | 54 / 44 | 0 | 0 | 0 / 14 (iorder's possible units, as int4) |
| p22int (legacy) | A, B / C | 200 / 217 | 0 | 0 | as int4 |
| p23int (legacy) | C | 6 | 0 | 2 (§ 128, l128: as int4) | 1 / 0 (§ 128 (2), as int4) |

- **Unsafe recovery: 0 rows in all 23 checks.** This covers A, B, C against int4, int3 and int2; C-v31
  against int4; each stage increment of A; and the legacy p22int/p23int checks, including A against p22int
  with C-v31 as the other mode.
- **Status changes at the cutoff, A against int4:** exactly the 27 provisions of § 1. 22 go undet → det;
  § 197 (1)–(5) go undet → dead (determined as no longer in force at the cutoff). None goes the other way.
- **A/C exclusive sets** at the cutoff: both 403, A only 16, C only 17, neither 58, dead in one mode only 2
  (int4: 386, 11, 34, 63, 7).
- **A/C common census:** 403 common units, 17,728 unit-dates, **0 value disagreements**. History only: 167
  unit-dates in 8 units, as int4.
- **§ 227 (1) b)** at 2026-12-31: repealed and determined, in A and B.

**Rechecks** (each run's own engine; `controls/rechecks-summary.json`):

| Control | A (= B) | C (v3.2) | C-v31 |
| --- | --- | --- | --- |
| conservation | **0 unaccounted**: applied 305, held 34, inert 2, supplement 1, superseded 1; 324 covered + 1 inert (int4: 292 / 47). Plain: 298 / 41 | – | – |
| pre-commencement | 275 changes, 4 resurrections, **0 violations** (= int4) | 277, 4, **0** | 277, 4, **0** |
| held force | 4 held, 1,001 unit-dates, all undetermined, **0 violations** (int4: 10, 1,765) | 2, 43, **0** (= int4) | 3, 115, **0** (= int4) |
| commencement boundary (41 boundary dates, against p22int-noconsensus) | **0 violations**. Exit 1 by design (unit-dates changed): 2,162 lifecycle / 8,560 wording (int4 1,659 / 7,207) | **0**; = int4 | **0**; = int4 |
| silent-omission substitute | **437 present, 8 superseded, 0 absent** (= int4) | – | – |
| permutation (`mt_p23_order permute`, seeds 1–8, plain runs) | **0 in every seed** (A and B) | **0 in every seed** | **0 in every seed** |
| historical § 128 regression (p23int's 24 unsafe unit-dates) | – | preserved; **none reproduced**; p23int-C's states match its manifest; § 128 text A = C at every date (0 differences) | – |

- **Primary-evidence check of C** at every stage: v3.2 has 359 payload events, all consistent (318 `agree`
  + 1 `agree_layout` per stream). v3.1 refuses ledger:203 (`ledger_contained`), as in int4.

## 7. Census, cutoff and harness

**Four-population census** (`census4/`). The script is `p23/int3/int3_census4.py`, reused unchanged with
the SR archive's validator. The common denominator is 520; every one of the 48 dates is covered.

| Pair, 2026-12-31 | Both | A only | C only | Neither | Value disagreements |
| --- | ---: | ---: | ---: | ---: | ---: |
| **mech** | **426** | **16** | **19** | **59** (58 undet/undet, 1 undet/absent) | **0** |
| mech-v31 | 424 | 18 | 19 | 59 | 0 |
| int4 (recomputed; = int4's receipt) | 404 | 11 | 41 | 64 | 0 |

- **Unit-dates** (24,960):
  - mech: both 19,903, A only 285, C only 563, neither 4,209;
  - int4: 19,469, 119, 997, 4,375.
- **0 value disagreements at every date**, in every pair.

**Cutoff 2026-12-12 against 2026-12-31.** Every run of this branch and of int4 has the same fixed count at
both dates and 0 provisions whose status differs. Examples: mech-SR-A 432 / 432, C 439 / 439, C-v31
437 / 437, every stage's A.

**iorder-perm harness** (`perm/`; this tree's engine, built in the SR archive; every instruction k ≤ 8,
every permutation, variants array, file and combined):
- A and B plain runs: 16 instructions, all k = 2. **0 raw, 0 class and 0 normalised differences.**
- The instruction whose composition changed is TV/2013/252 § 175 (34) b) (A 2013-222/01.txt#1813, B #1817).
  Both its sentence events are now certain, and it is covered.
- C's events are byte-identical with int4's, so int4's C harness result (0 / 0 / 0, § 175 (34) at k = 8)
  stands. C was not rerun.


## 8. Generalisation outside the Mt. amendment chain

Expectations were written before the run (`general/expectations.json`); results are in
`general/results.json`.

| Mechanism | Case (MK material held) | Expected | Result |
| --- | --- | --- | --- |
| T | property, 2,140 acts that do not cite the Mt. (2012–2026), 91,516 timed sections: every timed section has its governing clause span, disjoint from the section unless the section is the commencement provision | 0 without span, 0 overlaps | 0 without span; **7 overlaps, all general commencement clauses dating their own section** (TV/2013/159 § 34 (1), TV/2014/88 § 440 (1), TV/2015/130 § 11 (1), TV/2016/93 § 158 (1), TV/2017/41 § 22 (1), TV/2017/95 § 30 (1), TV/2017/136 § 104 (1); the check's regex missed "lép\nhatályba"). T's guard refuses such a self-dated witness by design |
| T | TV/2012/70 § 20 | general time, the day after promulgation; clause § 27, disjoint | relative 2012-06-20, general; clause [22540, 22732] disjoint from [18895, 19379]: **as expected** |
| C71 | TV/2012/70 § 19 ("A NET tv. a következő 17. alcímmel egészül ki") | [alcim:17, § 30] | **as expected** |
| AB | H/2013/AB/4 ("2013. április 30-ával megsemmisíti", pro futuro) | explicit 2013-04-30 | **as expected** |
| AB | H/2024/AB/9 (retrospective with a date; point 2 applicability) | explicit 2022-08-04; applicability [decision:2] | date **as expected**; applicability **[] (deviation)**: the point reads "Az … megsemmisített rendelkezés nem alkalmazható", and the rule took "megsemmisít" for the verb. Fixed in 5a1559f, with a test and a mutant |
| AB | H/2022/AB/14 | default; Abtv. (1) as promulgated | default; version (1) as promulgated, (1a) and (6) amended: **as expected** |
| PR | 2026-157, „(3) … a „Magyar igazolvány”, valamint a „Magyar hozzátartozói igazolvány” …” | accepted if every inserted space is on an inner mark's outer side | 2 inserted spaces, both before an inner „; **accepted, as expected** |
| single-root | "2. § (3) bekezdés második mondatában" (TV/2009/142, Hjt.) | § 2 (3), sentence 2 | **as expected** |
| single-root | "32/D. § (3) bekezdésében és (4) bekezdés második mondatában" (TV/2012/93 h)) | unread | **as expected** |
| single-root | property, the same 2,140 acts: this tree's regime reader against int4's | no read time changes; no section named by a units-only clause gains a time | 0 changed times; 6,911 sections newly timed in 162 regimes newly read, **0 of them named by such a clause** |
| single-root | the verifier's clause readings of TV/2012/70 | parsed, no failure | 1 clause, date 2012-06-20: **as expected** |

## 9. Residual conservation

Tool and registry: `tools/mt_p23_residual.py` from origin/fix/a3-p23-resid at 4c1e7d8, used from a `git
archive` and not merged. The registry is a copy with T, C71, AB, PR and SR marked `implemented`, kept in the
data dir (`resid/registry-mech.json`); the committed registry was not edited. The build ran on
mech-SR-A / mech-SR-C with `--previous eval/a3/p23/resid/int4-residual.json`.

```
A: newly determined 27, reconciled 27, UNRECONCILED 0, newly undetermined 0, roots resolved 10, new 0, reclassified 1
C: newly determined 0, reconciled 0, UNRECONCILED 0, newly undetermined 0, roots resolved 0, new 0, reclassified 0
```

- **Roots resolved (10):**
  - H|H/2014/AB/17|?
  - H|H/2023/AB/22|1.
  - H|H/2025/AB/1|1.
  - H|TV/2013/245|§ 71 (2)
  - H|TV/2013/252|§ 175 (34) b)
  - H|TV/2019/110|§ 79
  - H|TV/2019/34|§ 100 (4)
  - H|TV/2021/101|§ 140
  - H|TV/2021/130|§ 74
  - H|TV/2026/34|§ 209
- Every one of the 27 was in int4's residual under one of these roots. The downstream recoveries are
  flagged, e.g. subtitle 87's title.
- **Reclassified (1): H|TV/2013/245|§ 71 (1)**, C71: approved-unimplemented → implemented.
  - It is still binding for 7 provisions (A `by_status`: "implemented" 7).
  - The route is implemented, but its event stays held by the payload repair (§ 3.2). The registry's C71
    route therefore no longer describes what binds them.
  - Recorded as a finding for the registry's owner. This branch does not edit it.
- **§ 214 (1) f)** is not in the diff: it is outside the 510, 513 and 520 (§ 3.1).
- A at the new inventory: 432 determined, 78 undetermined, 42 roots. The registry's level ceilings are A
  439 / 451 / 455 and C 462 / 474 / 478. They are upper bounds; the measured figure is 432.

## 10. Checks: executed here and pending

Host: macOS arm64, Apple clang 17 for `make check`, Homebrew LLVM clang for the sanitizers, Python 3.15. The
host was shared (load 40 to 110), so the times are not comparable.

| Check | Result |
| --- | --- |
| `make -j8 check` (5a1559f) | **pass** (exit 0). Includes `test_act_inventory` (passed), `mech_mutants` **42/42 rejected**, `mt_verifier_clauses --self-test`, and every earlier suite: verify, subject, accept, qualify, amend, apply mutants, guard controls and mutants, `iorder_perm` self-test, `test_formal_shards` |
| `make lint` (5a1559f) | **pass**: `tools/lint.py`, the guard's `--lint` (154 tools, 22 exemptions), the clang-format check |
| `make sanitize CC=/opt/homebrew/opt/llvm/bin/clang` (5a1559f) | **started, not completed at this commit.** It was still building the instrumented tests after more than 5 hours: the host was at load 80 to 110 and the job ran niced. **Pending.** No C file changed since int4, whose sanitize run on the same `src/` passed. The log is `make-sanitize.log` |
| guard | every run fresh, through the validator; the controls under `a3_guarded_exec` |
| Formal (Lean, CBMC) | **not due, not run**: no C file and no source map changed. `tools/formal.py --review` is not needed |
| generalisation exercises | § 8 |
| residual conservation | § 9: 27/27 reconciled |

**Pending: CI only, or not run.**
- `make sanitize` here: not completed (above).
- Linux GCC and clang, Windows: CI only. The branch push starts CI.
- `make thread-sanitize`, `make fuzz`: not run (no C change).
- The lifecycle, match and structure mutants in Lean: CI only. Unchanged.

## 11. Assurance boundary

There are four levels:
- **abstract semantics:** Lean theorems over modelled inputs;
- **C correspondence:** differential, mutation and exhaustive tests linking the C to the model;
- **legal interpretation:** the documented statutory reading the semantics encodes;
- **source extraction:** empirical validation of the inputs against the gazette.

| Mechanism | Abstract semantics | C correspondence | Legal interpretation | Source extraction |
| --- | --- | --- | --- | --- |
| T | none (an input rule; a dated certain event is the engine's existing semantics, Lean `completion_allowed`, `uncertainty_sound`) | not applicable (no C); tool tests and 9 mutants | none needed beyond `inv`'s reading of commencement clauses and H/2022/ME/30 | the 18 provisions' instructions were read in the views (§ 3.1); the property over 2,140 acts (§ 8) |
| C71 | `memb`'s existing model | as for `memb` | the compound insertion's reading | the payload defect "amunkáltató" (§ 3.2): **source extraction is the binding limit** |
| AB | none | tool tests, 12 mutants | **Abtv. § 45 (1) as the default; the typed outcomes are a documented reading, not independently reviewed** | 3 decisions in the corpus and 3 outside the Mt.'s chain |
| PR | none | tool tests, 8 mutants | none | the repair maps and `text-source` (the respacing's own record) |
| single-root | none | tool tests, 7 mutants | the commencement reading of § 10 (TV/2021/101) and § 63 (TV/2026/34) | the verifier's recorded clause readings (`verify-dump`) |

Across all four levels, **a determination is not a correctness claim.** No scoring was run and no truth was
opened.

## 12. Open gaps (listed, not decided)

1. **C71's 7 provisions** (subtitle 24/A, § 44/A (1) b), (2)–(5), (7)) stay held by the payload repair. A
   source-extraction correction of 2013-218's line would release them, but none is held. The registry's C71
   route is implemented but no longer binding: it is reclassified, and its owner should record the payload
   repair as the binding cause.
2. **AB's typed outcomes** read the operative part by its words. A decision that fixes its time in a way the
   word lists do not catch would be read as `default`. The three Mt. decisions and three outside the chain
   were read by hand. The Abtv. amendment scan is by pattern; an amendment of § 45 worded otherwise would be
   missed.
3. **The single-root time override** depends on the verifier's clause dump (`verify-dump clauses`, a test
   program) being recorded per run. It is matched by the clause's opening words.
4. **§ 214 (1) f)** is recovered by T but lies outside every fixed population and the 520.
5. The ownership mechanisms (N99, AG) remain on `own2`. The calibration draw and ledger v3.3 remain
   deferred.
6. Host contention makes every time here incomparable.

## 13. Data (`eval/a3/p23/mech/`)

- `runs/`: `mech_runs.py`, `batch.sh`, `batch.log`, the 27 run directories.
- `engines/src-<commit>/`: the five stage archives.
- `inputs/<commit>/`: each stage's `inventory.json`, `abtv.json` and `verifier-clauses.json`; `inputs/head/`
  holds 5a1559f's inventory.
- `controls/`, `controls-legacy/`, `census4/`, `perm/`, `general/`, `resid/` (the tool tree from 4c1e7d8,
  `registry-mech.json`, `mech-residual.json`, `mech-diff.json`).
- Scripts and logs: `mech_controls.py`, `mech_rechecks.sh`, `mech_permute.sh`, `rechecks_summary.py`,
  `tools/` (`invdiff.py`, `annodiff.py`); `make-check.log`, `make-lint.log`, `make-sanitize.log`.
