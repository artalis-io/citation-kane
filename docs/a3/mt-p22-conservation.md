# A3 Phase 2.2: conservation, guard limits, reconciliation, regression population (receipt)

Status: **experimental, development.** Dated 2026-12-19. Branch `fix/a3-p22-conservation` from
`fix/a3-p22-chapter` at 7d04ab1. No scored evaluation: no reader answers, scores or evaluation
truth were opened. The ledger (v3.1) was read only for the reconciliation report (§ 4); it is
never an input of modes A or B, the guard or the conservation check, and those tools refuse any
path under `eval/a3/mt-ledger/`. The frozen records files were opened read-only, with their
SHA-256 taken before and after every check (A `147327e9…`, B `77215a85…`, unchanged).

The principle: **no unresolved legislative operation may disappear silently between extraction
and reconstruction.**

## 1. What changed

| File | Change |
| --- | --- |
| `tools/a3_conservation.py` (new) | `check`: the conservation check (§ 2); `scan`: the independent recognition scan (§ 3.2); `--self-test` (synthetic end-to-end: records → driver → engine → check) and `--guard-tests` (the limitation cases (a)–(f)), both in `make check` |
| `tools/mt_reconstruct_auto.py` | `--guard`: coverage by attribution and the partial rule (§ 3.1); new opt-in `--guard-partial` |
| `tools/a3_structural.py` | Constitutional Court operative points split in sequence (`decision_points`); a point that only rejects a petition is no instruction; one self-test case |
| `tools/a3_ledger_reconcile.py` (new) | the instruction-to-operation reconciliation (§ 4), a report |
| `tools/a3_structural_regression.py`, `test/fixtures/a3-structural-regression.json` (new) | the frozen regression population (§ 5); fixture check in `make check`, corpus comparison `make structural-regression` (local) |
| `Makefile` | the four new checks; the local target |

No C, no formal model, no lifecycle semantics changed (no `formal/*/source-map.json` file was
touched). The registered events are unchanged: `--guard` and `--guard --supplement` reproduce the
chapter runs' events byte for byte in A and B (guard-A `9ed5aedc…`, prime-A `6f91f4dc…`, guard-B
`86cb8593…`, prime-B `d0481e4b…`); only the guard's census in the driver manifest changes (325
instructions, § 3.1).

## 2. The conservation check

### 2.1 Design (`tools/a3_conservation.py check`)

Stages: extraction (the records) → refusal and target filtering (the driver's events) →
reconstruction (the engine's applied lists and states). The check recomputes the guard's census
itself (it does not trust the driver's), streams every record and every uncovered formula of the
run, and gives each one that could affect the Mt. exactly one fate:

| Class (could affect the Mt.) | Fates it can reach |
| --- | --- |
| `mt_target`: a record with an Mt. target | `applied` (every event in an applied list at a grid date on or after its time; `scheduled` if certain and after the last grid date) or `held` (every target unit, or the nearest unit the state has, undetermined at the first grid date on or after its time; types E/C/S/T/K from the state) |
| `supplement`: a structural record | as above |
| `in_instruction`: no Mt. target (refused, unresolved, bound to another act), carrier in an Mt. instruction | `superseded` (a supplementary record re-extracts its item; that record's fate), or `refused_guarded` (its instruction carries the guard's UNKNOWN, held in the engine) |
| `formula_in_instruction`: an uncovered formula inside an Mt. instruction | `held` (the driver's `uncovered:` UNKNOWN) or `refused_guarded` |
| `own`: a record of the Mt. itself | `irrelevant`: the Mt.'s own substantive text (the base) |
| `outside`: any other record or formula of an instrument that designates the Mt. under any form | `irrelevant` with a reason: `other_act` (its own words or lead-in cite another act and designate the Mt. nowhere; an act's subject words without a number are not a designation when another act is cited), `decree` (a decree cannot amend an act), `decision_reasoning`, `heading` (a subtitle heading block before a section), `no_unit` (the carrier designates no unit of any act), `no_act` (no act and no Mt. in its provision, its section or the heading line before the section) |
| Mt. instruction (the census) | `covered` (an attributable Mt.-target or structural record overlaps it) or `guarded` |

Anything else is `unaccounted` and the check exits 1: a record dropped by the driver, a held event
whose unit the state reports determined (a silent hold), a target absent from the state, a refused
record in an instruction with neither guard nor supplement, an outside carrier that designates
the Mt. (an unrecognised instruction), an uncovered instruction. Records of instruments that never
designate the Mt., were promulgated before it, or have no view are outside the population and are
counted by reason. `--strict-partial` also makes a record flagged partial by its own inventory
(`inventory.missing`, incomplete group) unaccounted unless its instruction is guarded.

The self-test (`make check`) runs records → driver → engine → check on a synthetic corpus: without
the guard the refused item, the partial instruction's refused record and the instruction with no
record are unaccounted (exit 1); with the guard all are accounted; a supplementary record
supersedes the refused item; a held event on a determined unit is unaccounted; `--strict-partial`
fails without `--guard-partial` and passes with it.

### 2.2 Results: modes A and B, whole Mt. history (corpus to 2026-12-12)

Runs `eval/a3/p22/conservation/runs/<config>` (branch engine, corrected base, typed operations,
the Phase 2.1 dates; runner `p22_cons_runs.py`), checks `check-<config>[-strict].json`. The check
tool used by every run is the committed `tools/a3_conservation.py` (SHA-256 `035acd4aec096ccc…`;
driver `3f808a8e9f4901cd…`, `a3_structural.py` `5345ca76401b58d7…`).

| Class \ fate | plain-A | guard-A | **A′ (prime-A)** | gp-A | plain-B | guard-B | **B′ (prime-B)** | gp-B |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| mt_target applied | 167 | 61 | 167 | 0 | 167 | 61 | 167 | 0 |
| mt_target held | 174 | 280 | 174 | 341 | 174 | 280 | 174 | 341 |
| supplement applied / held | – | – | 1 / 0 | 0 / 1 | – | – | 1 / 0 | 0 / 1 |
| in_instruction superseded | – | – | 1 | 1 | – | – | 1 | 1 |
| in_instruction refused_guarded | – | 1 | – | – | – | 1 | – | – |
| in_instruction **unaccounted** | **1** | 0 | 0 | 0 | **1** | 0 | 0 | 0 |
| formula_in_instruction | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| own irrelevant | 4 | 4 | 4 | 4 | 4 | 4 | 4 | 4 |
| outside irrelevant | 67,501 | 67,501 | 67,501 | 67,501 | 67,782 | 67,782 | 67,782 | 67,782 |
| instructions covered | 324 | 324 | 325 | 302 | 324 | 324 | 325 | 302 |
| instructions guarded | – | 1 | – | 23 | – | 1 | – | 23 |
| instructions **unaccounted** | **1** | 0 | 0 | 0 | **1** | 0 | 0 | 0 |
| **unaccounted (exit)** | **2 (1)** | 0 (0) | 0 (0) | 0 (0) | **2 (1)** | 0 (0) | 0 (0) | 0 (0) |
| with `--strict-partial` | | | 55 (1) | 0 (0) | | | 55 (1) | 0 (0) |

plain = int-all inputs on this engine, no guard, no supplement (the pipeline as it was): the check
fails on exactly the Phase 2.1 defect, TV/2016/49 § 10 b) (the refused record 82946ce0 and its
instruction), and nothing else. guard: accounted by the guard's UNKNOWN (from 2016-09-01). A′/B′:
the refused record is superseded by the structural record, which is applied (TV/2016/49
`fejezet:XVII` from 2016-09-01). Held mt_target records in A′ by type: EC 153, ECS 16, ECT 4, C 1.
Every irrelevant record is listed with its reason in `check-<config>.json` (`irrelevant`).

Irrelevant, by reason (A′; B′ in brackets): other_act 50,517 (50,660), decree 15,506 (15,636),
no_act 1,339 (1,347), no_unit 91 (91), heading 25 (25), decision_reasoning 23 (23); own 4 (4): the
Mt.'s own § 249 (2) ANNUL, § 252 h) ANNUL, § 281 (1) REPEAL (formula words in its substantive text:
"a bíróság megsemmisíti a választás eredményét", "a kollektív szerződés hatályát veszti") and one
uncovered formula word in it. Outside the population (A′): instruments that never designate the Mt.
326,283 lines, before the Mt. 17,652, no view 2 (B′: 327,716, 17,684, 2).

**Partial records.** 32 Mt.-target records (23 instructions) carry the pipeline's own partial flag
(`inventory.missing` > 0: 23 records; incomplete group: 10; both: 1). Default: held on their own
targets (accounted). `--strict-partial`: in A′/B′ they and their 23 instructions are unaccounted
(55); with `--guard-partial` (gp) all are guarded.

### 2.3 What closing the partial gap costs (gp vs A′), and an unresolved time (case f)

`diff/*.json` (`compare_states.py` of the chapter workstream):

| Run vs reference | det → undet | from | determination at the cutoff |
| --- | --- | --- | --- |
| gp-A vs A′ | 1,716 units, 70,568 unit-dates | 2013-07-31 (TV/2013/103, inventory-flagged, time unresolved → from promulgation) | 0 / 2,214 (A′: 1,599 / 2,214, 72.2%) |
| gp-B vs B′ | identical to A | | |
| nulltime-A vs A′ (one guard UNKNOWN, time unresolved, promulgated 2020-01-01) | 1,635 units, 37,874 unit-dates | 2020-01-01: identical before, every unit undetermined from the promulgation date | 0 / 2,214 |
| A′ vs plain-A | 47 units changed state while determined (the chapter repair), 6 undetermined | 2016-09-01 | unchanged |

## 3. The completeness guard: limitation cases (a)–(f)

### 3.1 Guard changes (driver only)

- **Coverage by attribution.** A record whose carrier overlaps several census instructions covers
  only those whose own text cites its target's label (section, or container label); when none
  does, it covers none of them (they fall to the guard). Real instance: H/2025/AB/1, whose one
  record (point 1, Mt. § 146 (2)) has a carrier over points 1–5 and so "covered" a census
  instruction at point 3 that names Mt. § 55 (1) a). Point 3 only rejects a petition; see next.
- **Decision points in sequence** (`a3_structural.decision_points`). Points after a point 1 of
  the Court are split in sequence, so "4. A megsemmisített rendelkezés … hatályát veszti" is no
  longer glued to point 3. The census loses its one false positive (H/2025/AB/1 point 3):
  **326 → 325 instructions**, nothing else changes in A or B (checked instruction by instruction).
- **Partial rule** (in `--guard`): an instruction that a record covers but that a record of the
  run with no Mt. target also overlaps (refused, unresolved, or bound to another act) is partial:
  the UNKNOWN on the act, blocker `completeness_partial`, unless a supplementary record re-extracts
  that record's item (`p22.time_from_record`). Real instances in A and B: none (every covered
  instruction has only Mt.-target records over it), so no event changes.
- **`--guard-partial`** (opt-in, off by default): a covering record whose own inventory reports an
  obligation no record meets (`inventory.missing`), or whose group is incomplete, makes its
  instruction partial too. 23 instructions in A and in B (§ 3.3 gives the cost).

### 3.2 Results

Synthetic: `a3_conservation.py --guard-tests` (in `make check`) builds a corpus, runs the driver
with `--guard` and the engine, and pins each result; a case the guard does not catch is asserted
as not caught, so a change is noticed. Real: from the census, the conservation runs and the scan.

| Case | Guard | Uncertainty that results | Real-corpus instances |
| --- | --- | --- | --- |
| (a) instruction with no extracted record | **caught** (`completeness_unextracted`) | UNKNOWN on the act, held; time unresolved (no record) → counts from promulgation; engine types E, C, T | none in A or B |
| (b) refused or unresolved target | **caught** (same) | UNKNOWN on the act from the pipeline's time for the item (2014-02-01 in the test); E, C, T | TV/2016/49 § 10 b): guard-A/B UNKNOWN from 2016-09-01; in A'/B' superseded by the structural record |
| (b′) refused record beside a covering record in one instruction | **caught** since this branch (`completeness_partial`) | as (a) | none |
| (c) only some operations extracted, not flagged | **not caught: known silent risk** | none beyond the extracted record's own targets | after-the-fact bound § 4.3: 16 instructions where ledger operations outnumber record target units; 15 are range granularity (one ranged record, several ledger operations), the 16th is (b) |
| (c′) same, flagged by the pipeline's inventory (`missing`) or group | caught only with `--guard-partial` | UNKNOWN on the act | 23 instructions (A, B); default guard: the records are held on their own targets only |
| (d) record bound to another act | **caught** (the instruction has no Mt. record) | as (a) | none |
| (d′) record bound to the wrong Mt. unit | **not caught: known silent risk** (the instruction is covered) | the hold or application lands on the wrong unit | not measured here (needs truth; the scored evaluation measures it). The reconciliation shows one census instruction with no ledger operation that the pipeline binds to Mt. units (TV/2012/86 § 15 (1), § 4.2) |
| (e1) the Mt. by its title words without number | **not caught: known silent risk** | none | 0 amending instructions in the corpus (scan § 3.4) |
| (e2) an "Mt." the instrument never defines | **not caught: known silent risk** | none | 0 (scan) |
| (e3) the Mt. named only inside another act's payload | not an Mt. instruction (correct) | none | n/a |
| (e4) a decision form the census does not read ("alaptörvény-ellenes volt", non-application) | **not caught** | none | H/2023/AB/8 point 1 (Mt. § 294 (1) g) gg), already repealed from 2023-01-01 by TV/2022/74 § 151 e); no change to the text); H/2023/AB/22 point 2 (non-application in one case) |
| (f) unresolved effective date | record: **held** (`certain: false`, `effective: null`; engine T); guard event without a record time: `effective: null`, counts from its promulgation | E, C, T from the promulgation | 3 events with unresolved time in A'; nulltime-A (§ 3.3) |

Lifecycle semantics did not change, so no Lean theorem or C mutant was needed; the cases the guard
does not catch are documented above as known silent risks rather than fixed.

### 3.4 What the recognition step can miss: an independent scan

The 326/326 (now 325/325) coverage holds only inside the recognised population. To estimate what
recognition misses, `a3_conservation.py scan` reads every instrument promulgated on or after the
Mt. whose view designates it under **any** form (its number, its title words, "Mt."; 593
instruments, including decrees and resolutions) and, in each provision with an amending formula
(a decision: each operative point, with a broader set of operative words: "alaptörvény-ellenes",
"nem alkalmazható", "marad hatályban"), lists every designation of the Mt. outside quoted payloads
that lies in no recognised instruction (`eval/a3/p22/conservation/recognition-scan.json`):

| Class | Hits |
| --- | ---: |
| acts: inside a recognised instruction | 398 |
| acts: lead-in of a recognised list instruction | 12 |
| acts: inside another act's title (the Mth.) or naming another act | 34 |
| acts: the 1992 Mt. (`1992. évi XXII.`) | 12 |
| acts: an "Mt." defined for another act (the 1992 Mt.) | 6 |
| acts: subject words with no number, no instruction (TV/2013/240 § 3) | 1 |
| decisions: inside a recognised instruction | 14 |
| decisions: title and preamble | 10 |
| decisions: a point that rejects a petition | 6 |
| decisions: legislative omission (no text change) | 2 |
| decisions: unconstitutional "volt" / non-application without annulment | 4 (H/2023/AB/8 point 1; H/2023/AB/22 point 2) |
| decrees and other instruments (cannot amend an act) | 2 |

No amending instruction of an act was found outside the census. One decision form is not
recognised (e4 above): H/2023/AB/8, which the ledger lists as an ANNUL of Mt. § 294 (1) g) gg)
(§ 4.2). Index rows without a view: 57 (not scanned; the four missing gazette issues stay explicit
corpus limitations). The scan is a text heuristic too: a designation it does not know (an
abbreviation other than "Mt." used without definition) escapes both it and the guard.

## 4. Reconciliation with ledger v3.1 (report only)

`tools/a3_ledger_reconcile.py`, outputs `eval/a3/p22/conservation/reconcile/reconcile-{326,325}.json`.
The ledger has **382 first-order operations** (REENACT 243, INSERT 68, REPLACE_TEXT 45, REPEAL 15,
ANNUL 4, REPEAL_TEXT 4, REPLACE_TITLE 2, OTHER 1) and 2 second-order items reaching the Mt.
(30/2022. ME határozat, commencement days); Phase 2's 384 is 382 + 2. The mapping is explicit
(`instruction_to_ops`, `op_to_instructions`): by designation (350), by designation plus the
operation's Mt. unit cited in the item (29), by the ledger's evidence located in the view (1).

| | 326 census (chapter) | 325 census (this branch) |
| --- | ---: | ---: |
| ledger operations mapped to an instruction | 380 | 380 |
| ledger operations with no instruction | 2 | 2 |
| instructions with ≥ 1 operation | 324 | 324 |
| instructions with no operation | 2 | 1 |
| one instruction → several operations | 43 (34 × 2, 5 × 3, 4 × 4) | 43 |
| one operation → several instructions | 0 | 0 |

### 4.1 Instructions with no ledger operation

| Instruction | Reason (reading of the text) |
| --- | --- |
| H/2025/AB/1 point 3 | a rejection of a petition ("… indítványt elutasítja"), no instruction: a census false positive, removed on this branch (§ 3.1) |
| TV/2012/86 § 15 (1) | a transitional rule: collective agreements concluded by a union not entitled under Mt. § 276 (2)–(3) lapse on 2013-01-01; it changes no Mt. unit. The census reads it as an Mt. instruction ("Mt." + "hatályát veszti"), and the pipeline has two records on it (REPEAL Mt. § 276 (2) and § 276 (3), 299940bb, c15c4f91) — a misbinding in the automatic path (case d′); in A they are certain but not applied, the units being held by another event |

### 4.2 Ledger operations with no recognised instruction

| Operation | Reason |
| --- | --- |
| op 2, H/2023/AB/8 point 1, ANNUL Mt. § 294 (1) g) gg) | the decision declares the provision, in force until 2022-12-31, unconstitutional ("volt") and orders non-application in pending cases; it does not annul text in force. Not recognised by the census (no "megsemmisíti"); the pipeline has no formula there. The unit was already repealed from 2023-01-01 (TV/2022/74 § 151 e), recognised and covered), so the Mt.'s text is unaffected; a recognition gap (e4) |
| op 363, TV/2024/29 § 3 (3), OTHER (commencement of Mt. § 204/A) | a commencement rule of the amending act itself, not an amending instruction; the census excludes own-instrument clauses by design. The insertion it times (TV/2024/29 § 71, Mt. § 204/A) is recognised and covered |
| the 2 second-order items (H/2022/ME/30 a), b)) | determinations of commencement days by a resolution, not instructions of an act or decision; outside the census by design. The Mt. changes they time (TV/2021/130 § 74, TV/2022/5 §§ 63–64) are recognised; their records are held (group incomplete, time unresolved) |

### 4.3 After the fact: a bound on unflagged partial extraction

`reconcile/partial-bound.json` (script beside it): instructions where the ledger has more
operations than the covering mode-A records have Mt. target units. **16 of 326**: 15 involve a
range target (one record re-enacting "(3)–(5)" against several ledger operations: granularity, not
a missing operation), the 16th is TV/2016/49 § 10 b) (case b, guarded). 3 of the 16 are also
flagged by the pipeline's inventory. So no unflagged partial extraction is visible at this
resolution; it is a count bound, not a unit-level check (that needs truth).

## 5. Regression population (other acts; never applied)

`test/fixtures/a3-structural-regression.json`, `units_sha256`
**`7bcf53aeef45b95e29259c8fa3fcb91361796c9b163b7e434097e3623936f600`** (file SHA-256
`ae9deca72a91f76c…`): the structural repeals the p22 extraction reads and the mode-A pipeline has
no record for — **50 certain** (49 in other acts, plus TV/2016/49 `fejezet:XVII` of the Mt.,
flagged `mt`, which is the chapter workstream's supplement and the only one applied, by A'/B',
not by this population) and **175 held** (151 numbered subtitles, 11 chapters, 9 chapter ranges,
3 chapters inside a part, 1 part). Labels only: instrument, carrier, byte span, act, unit, rule,
level, held reason, time; no gazette text.

- `make check`: `--check-fixture` (its digest, schema, counts, no text field longer than a label).
- `make structural-regression` (local, needs the archive): reruns `a3_structural.py records
  --all-acts` on the mode-A records and compares: **225 expected, 225 extracted, 0 missing, 0
  extra, 0 changed**.
- The drivers read structural records only through `--supplement` and only for Mt. targets, so
  the population cannot reach a reconstruction.

## 6. Validation

- `make check` (includes the conservation self-test, the guard cases, the fixture check), `make
  lint`, `make abi-check`, `make abbrev-check`, `make CC=gcc-14 BUILD=build/gcc14`: pass.
- `a3_structural.py --self-test`: 19 cases (one new). `make structural-regression`: 225/225.
- Frozen records unchanged (SHA-256 checked before and after every check and run).
- Registered events: guard-A/B and prime-A/B events byte-identical to the chapter runs.
- Runs were made on the branch tree before its last commit (manifests say `b782666…+dirty`); the
  tool files they used are byte-identical to the committed ones (digests above).

## 7. Limits and decisions

- **(c) partial extraction** is a known silent risk unless the pipeline's inventory flags it; then
  `--guard-partial` closes it at the price of all determination from mid-2013 (§ 2.3). Whether to
  make it part of `--guard` is a decision for the user. A narrower scope would need the inventory's
  own obligation paths, which the records do not carry.
- **(d′) a record bound to the wrong Mt. unit** is not detectable by the guard; the scored
  evaluation measures it. The reconciliation exposes one misbinding (TV/2012/86 § 15 (1) read as
  repeals of Mt. § 276 (2)–(3)); fixing it belongs to the extraction, not to this workstream.
- **(e) recognition** reads the Mt.'s number and defined abbreviations. The independent scan finds
  no unrecognised amending instruction of an act, and one unrecognised decision form (H/2023/AB/8,
  no text effect). Adding "alaptörvény-ellenes … volt" / non-application to the census would make
  that decision an uncovered instruction and the guard would hold every unit from 2023-06-20:
  a decision for the user.
- The irrelevance proofs are text heuristics over the masked text with stated reasons, not proofs
  in the formal sense; the `no_act` class (1,339) is the weakest (a provision citing no act whose
  section and heading line designate no Mt.).
- The conservation check is about records and recognised instructions; an instruction neither
  the pipeline nor the census sees is outside it (§ 3.4 estimates that population).
- The engine types the guard's UNKNOWN on the act as E, C, T on the units (the K is in the blocker
  code, not in the unit status).

## 8. CI

| Commit | Run | Result |
| --- | --- | --- |
| 7bbdbcf (first push; with b782666) | 50461417985 | success, all jobs (host, Windows native, thread sanitizer, formal incl. the eight A3 mutant shards) |
| this receipt update | see the final report | |

## 9. Follow-up (2026-12-19, second pass)

Authorised after the first pass was accepted. No change to production semantics; the registered
events stay byte-identical (A `4f39f8e7…`, B `54bdcabf…`), and so do the guard, prime and
guard-partial events of A and B (checked against the first pass's runs).

### 9.1 Partial extraction: regression material

`--guard-partial` stays opt-in and separately measured (§ 2.3). The 23 instructions it makes
partial (identical in A and B) are frozen, labels only, in `test/fixtures/a3-partial-regression.json`
(`units_sha256` **`7d5aab6d585dc231ead065a794839085a4799a70fcb57a22e2745622023a18ea`**; 23
instructions, 32 records: instrument, provision, item, byte span, covering record ids, carriers,
operations, Mt. targets, inventory counts, group flag, the guard's time). `make check` checks the
fixture; `make partial-regression` (local) reruns the driver with `--guard --guard-partial` and
requires the same labels.

### 9.2 Constitutional Court decisions: recognition separate from semantics

`a3_structural.mt_instructions` now **recognises** every operative point of a decision that cites
the Mt. and has any operative wording of the Court, and **classifies** it (`decision_class`), with
byte-span evidence and a separate `interpretive` field (a constitutional requirement, a legislative
omission, non-application, a declaration of unconstitutionality) for a future legal-reasoning
layer. Only `textually_effective` and `unresolved` points feed the guard (`DECISION_FEEDS`);
the others are irrelevance proofs in the conservation check, with their evidence.

| Class | Rule (from the point's own operative words) |
| --- | --- |
| textually_effective | an annulment ("megsemmisíti"), a repeal, a non-commencement, a text that remains in force |
| non_amending | (i) "alaptörvény-ellenes volt" of a provision the point states was in force only until a date ("…-ig hatályban volt") earlier than the decision, no annulment verb; or (ii) non-application in pending cases ("folyamatban lévő … nem alkalmazható"), no declaration in the present tense |
| rejection | a petition rejected or dismissed ("elutasítja", "visszautasítja"), no declaration |
| interpretive | a constitutional requirement or a legislative omission, nothing textual |
| unresolved | any other operative wording (fed to the guard) |

Recognised points in the corpus (`eval/a3/p22/conservation/cc/census-A-all.json`), 13:

| Decision, point | Class | Interpretive field |
| --- | --- | --- |
| H/2014/AB/17 (single paragraph) | textually_effective | unconstitutionality declared |
| H/2021/AB/18 point 1 | interpretive (omission) | omission |
| H/2021/AB/18 point 2 | rejection | – |
| H/2021/AB/18 point 3 | interpretive (constitutional requirement) | requirement |
| H/2022/AB/17 point 2 | rejection | – |
| **H/2023/AB/8 point 1** | **non_amending** | non-application, unconstitutionality declared |
| H/2023/AB/8 point 2 | rejection | – |
| H/2023/AB/22 point 1 | textually_effective | unconstitutionality declared |
| H/2023/AB/22 point 2 | non_amending (non-application in a pending case) | non-application |
| H/2025/AB/1 point 1 | textually_effective | unconstitutionality declared |
| H/2025/AB/1 point 2 | interpretive (constitutional requirement) | requirement |
| H/2025/AB/1 point 3 | rejection | – |
| H/2025/AB/13 point 1 | rejection | – |

No point is unresolved, so the guard's set is unchanged (3 textually effective points, all
covered).

**H/2023/AB/8** (view `2023-088/06.txt`, promulgated 2023-06-20), point 1 — non-amending,
established from its own operative words:
- bytes 544–580 "2022. december 31-ig hatályban volt": the provision (Mt. § 294 (1) g) gg)) was in
  force only until 2022-12-31, before the decision;
- bytes 624–650 "alaptörvény-ellenes volt": unconstitutionality in the past tense;
- bytes 868–885 "nem alkalmazható": non-application in the closed and pending cases;
- no annulment verb in the point.
Corroboration, not the basis: the repeal from 2023-01-01 is TV/2022/74 § 151 e), recognised and
covered. The ledger records this point as an ANNUL of the same unit; the operative text annuls
nothing (a reading difference, reported). Had it been unresolved, its guard UNKNOWN from
2023-06-20 would cost: **ab8unres-A** below.

| Run vs A′ | det → undet | from | determination at the cutoff |
| --- | --- | --- | --- |
| ab8unres-A (an UNKNOWN on the act, promulgated 2023-06-20, time from promulgation) | 1,606 units, 20,807 unit-dates | 2023-06-20 | 0 / 2,214 (A′ 1,599) |

### 9.3 The count chain 390 → 385 → 384 → 382 → 380/381

`eval/a3/p22/conservation/counts/count-chain.json` (script beside it), computed from the ledgers
and the differentials, key (instrument, carrier section, Mt. unit):

| Count | What | Identities |
| ---: | --- | --- |
| 390 | ledger v1 first-order entries (`mt-ledger.json`) | |
| **385** | v1 differential (Phase 1 report § 7, `mt-reconciliation.md` § 1): 390 − 7 copies + 2 second-order | copies merged: H/2014/AB/17 § 65 (5); H/2023/AB/8 § 294 (1) g) gg); H/2025/AB/1 § 146 (2); TV/2015/223 § 86 → § 130 and → § 294 (1) k) ka); TV/2021/130 § 74 → 87. alcím; TV/2022/5 § 63 → § 214 (1) f). Second-order added: H/2022/ME/30 a) and b) |
| **384** | ledger v2 operations evaluated: − 3 further copies + 2 substitutions split | copies: TV/2015/17 § 1 → § 101 (1) i); TV/2015/17 § 2 → § 140; TV/2022/5 § 64 → § 298 (5). Splits: TV/2013/252 § 175 (34) on § 9 (2); TV/2020/135 § 40 c) ca)/cb) on § 297 (4) |
| **382** | first-order operations of v2, v3 and v3.1 (384 − the 2 second-order) | v2 and v3.1 first-order keys identical (v3/v3.1 corrected fields only) |
| **380** | operations mapped to a guard-feeding census instruction (325) | unmapped: op 2 H/2023/AB/8 point 1 (recognised now, non_amending, not a feeding instruction); op 363 TV/2024/29 § 3 (3) (a commencement rule of the amending act, own-instrument clause, outside the census by design; the insertion it times, § 71 → Mt. § 204/A, is recognised and covered) |
| 381 | operations mapped when every recognised Court point is counted (335 instructions) | op 2 → H/2023/AB/8 point 1; unmapped: op 363 only |

Unmatched recognised instruction: TV/2012/86 § 15 (1) (a transitional rule read as Mt. § 276
(2)–(3) repeals by the census and the pipeline; § 4.1). The 9 non-feeding Court points have no
ledger operation either, which agrees with their classes.

### 9.4 Range granularity: mechanical expansion

`tools/a3_range_expand.py` (report; `reconcile/range-expansion.json`). Record side from the
reconstruction run (prime-A): a re-enactment's range is the units of the state between its
endpoints at the last grid date before its time; an insertion's is the units it creates (label
sequence); never the ledger. Ledger side: each operation's unit. **All 15 cases are exactly
equivalent** (no superset, subset or mismatch):

| Instruction | Units (both sides) | Record side from |
| --- | --- | --- |
| TV/2012/86 § 85 (17) | § 158 (1)–(2) | label sequence (pre-commencement change: time is the Mt.'s commencement, no grid state before it) |
| TV/2012/86 § 85 (23) | § 205, § 206 | label sequence (same) |
| TV/2013/252 § 175 (13) | § 43 (3)–(4) | insertion |
| TV/2017/159 § 202 (6) | § 153 (2)–(4) | state membership |
| TV/2018/116 § 4 | § 97 (2)–(5) | state membership |
| TV/2018/116 § 11 | § 135 (1)–(3) | state membership |
| TV/2019/126 § 84 | § 228 (3)–(6) | state membership + unit |
| TV/2019/126 § 86 (2) | § 295 (1) h)–i) | insertion |
| TV/2019/126 § 86 (3) | § 295 (3)–(5) | state membership |
| TV/2019/126 § 86 (4) | § 295 (6)–(9) | insertion |
| TV/2022/74 § 116 (5) | § 55 (4)–(5) | insertion |
| TV/2022/74 § 118 (2) | § 61 (4)–(6) | insertion |
| TV/2022/74 § 119 | § 64 (3)–(4) | insertion |
| TV/2022/74 § 145 (4) | § 294 (1) m)–n) | insertion |
| TV/2024/57 § 17 | § 99 (3), (3a)–(3c) | insertion + unit |

### 9.5 The `no_act` class as a residual-risk population

`tools/a3_noact_audit.py` (`eval/a3/p22/conservation/noact-audit/`). The 1,339 members of A′'s
`no_act` class (1,246 records, 93 formula words; 96 instruments) are a separate population: the
conservation check's `no_act` reason is **not** a proof for them. Each is classified by stated
rules into demonstrably irrelevant (with the rule) or relevance unresolved, never merged:

| Rule | Members |
| --- | ---: |
| governing subtitle heading "… módosítása" names another act, no Mt. designation between it and the carrier, not in an annex | 822 |
| the carrier designates no unit and the instrument has no Mt. instruction | 105 |
| own-instrument clause ("E törvény …") in an instrument with no Mt. instruction | 8 |
| a declared abbreviation of another act in the carrier | 3 |
| **demonstrably irrelevant** | **938** |
| **relevance unresolved** | **401** |

By stratum (instrument type | class | rule | governing heading | abbreviation token | shared
opening | annex | unit without act | own clause), `census.json` `by_stratum`: the unresolved are 4
under a heading that names the Mt. (TV/2012/86 § 90 (3), "Hatályát veszti a 26. § (18), (20) és
(22) bekezdése, az 57. § (2) bekezdése" under subtitle 65 "A munka törvénykönyvéről … módosítása":
the conservation check's section-and-heading-line test missed the subtitle), 369 + 11 + 14 with no
numbered heading (unit references with no act, undeclared tokens, none), 3 decision members.
Unresolved members by instrument: TV/2012/223 99, TV/2018/125 83, TV/2020/68 76, TV/2013/237 25,
TV/2019/109 15, others ≤ 13.

**Sample.** Seed 20261219, n ≥ 150, method recorded in `draw-plan.json` (SHA-256 `fba60ea2…`)
before the draw: strata from the census, quota max(2, proportional) or the whole stratum, seeded
shuffle inside a stratum with instruments not yet drawn first. **162 members, 59 of the 96
instruments** (113 automatically irrelevant, 49 unresolved): `draw.json` SHA-256
`32e6c78c9a9844a95181f29cfaf830ca5cdb43f8adaed5f574b30d6eb6639b0e`.

**Blind packets.** `packets/P001.md`–`P162.md` and `INDEX.json`: the instrument's heading and
opening, its abbreviation definitions, the nearest earlier subtitle heading and act citation, and
the instruction with the carrier marked ⟦…⟧; no automated class, rule, stratum or pipeline
operation. The automated classifications of the sample are sealed separately:
`sealed/automated-classifications.json`, SHA-256
**`6d52898312c1b1813a560f68ad633abc22da339735de50ba4d5bd33a4c921dae`**. The adjudicator must read
`packets/` only (`census.json` and `draw.json` carry the classes). The comparison is the
coordinator's.

## 10. Third pass: three fates for `no_act`, the blind audit

Decisions after the second pass: the interpretive field is record-only (nothing reads it in Phase
2.2); the `no_act` class is fixed before the adjudication result, without touching the packets,
the draw or the sealed file.

### 10.1 Three fates and the pass/fail policy

A `no_act` member (a record or formula word whose provision cites no act) now ends in one of:
- **irrelevant**, only by one of the four rules of § 9.5 (recorded as `no_act:<rule>`);
- **relevance_unresolved**, a fate of its own, counted and listed (`relevance_unresolved` in each
  `check-*.json`); it does not fail the check and is reported as residual risk;
- **unaccounted** when there is positive Mt. evidence: the governing subtitle heading names the
  Mt. That fails the check unless the member is applied, held or guarded.

**The governing heading** (`a3_noact_audit.governing_heading`) is now the subtitle heading above
the member's section, of any kind (walking back over section starts to the first one with a
numbered heading block right above it), not the nearest earlier heading that names an
amendment. A heading naming the Mt. is positive evidence and never a proof of irrelevance. The
Court-decision members with no act go through the same classifier. A formula word's carrier is
its provision.

Fates, A and B (corpus to 2026-12-12; `check-*.json` of this pass, tool `879e0c769bc4dbaf…`):

| Class / fate | plain-A | guard-A | A′ | plain-B | guard-B | B′ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| mt_target applied / held | 167 / 174 | 61 / 280 | 167 / 174 | 167 / 174 | 61 / 280 | 167 / 174 |
| supplement applied | – | – | 1 | – | – | 1 |
| in_instruction: unaccounted / guarded / superseded | **1** / – / – | – / 1 / – | – / – / 1 | **1** / – / – | – / 1 / – | – / – / 1 |
| own irrelevant | 4 | 4 | 4 | 4 | 4 | 4 |
| outside irrelevant | 66,876 | 66,876 | 66,876 | 67,157 | 67,157 | 67,157 |
| of which no_act by a rule | 714 | 714 | 714 | 722 | 722 | 722 |
| **outside relevance_unresolved** | **625** | **625** | **625** | **625** | **625** | **625** |
| outside unaccounted (positive Mt. evidence) | 0 | 0 | 0 | 0 | 0 | 0 |
| instructions covered / guarded / unaccounted | 324 / – / **1** | 324 / 1 / 0 | 325 / – / 0 | 324 / – / **1** | 324 / 1 / 0 | 325 / – / 0 |
| check | **fail** (TV/2016/49 § 10 b)) | pass | pass | **fail** (same) | pass | pass |

A′, no_act by rule: governing heading of another act's amendment 653, no unit and no Mt.
instruction in the instrument 47, own-instrument clause in an instrument without one 11, declared
abbreviation of another act 3. The 625 relevance-unresolved members lie in 51 instruments
(TV/2017/197 135, TV/2012/223 98, TV/2018/125 83, TV/2020/68 76, TV/2013/237 27, TV/2013/252 26,
TV/2013/240 21, TV/2019/109 16, others fewer); 569 records, 56 formula words. The first pass's 938
rule-proved irrelevant fall to 714: the true governing heading is often a later heading that names
no amendment ("Záró rendelkezések", "Az Alaptörvény … követelményének való megfelelés"), so the
amendment-heading rule no longer applies. Census of this pass: `noact-audit/census-v2.json`.
No member has positive Mt. evidence, so no guard change was needed and A/B registered, guard and
prime events are unchanged.

### 10.2 TV/2012/86 § 90 (3)

The four members are four refused records of one carrier (bytes 282864–282953 of
`2012-080/01.txt`), REPEAL, time 2013-01-01, targets `TV/2012/86 § 26 (18)`, `§ 26 (20)`,
`§ 26 (22)`, `§ 57 (2)` (refusal `target_self`): "(3) Hatályát veszti a 26. § (18), (20) és (22)
bekezdése, az 57. § (2) bekezdése." The governing subtitle is not 65 (the Mt. amendment, § 85),
which the first pass's nearest-amendment-heading test picked: § 90 stands under "67. Záró
rendelkezések"/"68. Az Alaptörvény sarkalatosságra vonatkozó követelményének való megfelelés".

**My determination** (from the instrument's own text): it repeals the instrument's own amending
provisions — § 26 (18), (20), (22) replace Kjt. §§ 44/A, 59 and 80 (the Kjt. is TV/1992/33, defined
in § 26 (1)); § 57 (2) replaces Pftv. § 15 (TV/2004/123, defined in § 57 (1)). None of them acts on
the Mt.; the Mt. appears there only inside the quoted Kjt./Pftv. texts. So the operation cannot act
on the Mt., and nothing has to reach the guard; determination cost 0.

**The blind adjudicator** (packets P009/P011, the same span): "refers to TV/2012/86's own 26. §
(Kjt. amendments) and 57. § (Pftv.), not to the Mt. (the Mt. part is 85. §)." The two
determinations agree.

**Status in the check:** relevance_unresolved (no automated rule proves it; the agreement is
manual), not irrelevant. Had it reached the guard (`noact90-A`: an UNKNOWN on the act from
2013-01-01, first grid date 2013-07-31): 1,716 units, 70,568 unit-dates determined → undetermined,
0 / 2,214 at the cutoff.

### 10.3 The blind adjudication

`noact-audit/comparison.json`; answers `adjudication/answers.jsonl` (SHA-256 `c976343f2e15…`),
against the sealed classifications (`6d528983…`). The adjudicator saw only `packets/`.

| Sealed class \ answer | no | yes | cannot tell |
| --- | ---: | ---: | ---: |
| irrelevant (first-pass rules) | 113 | 0 | 0 |
| unresolved | 49 | 0 | 0 |

One-sided 95% upper bounds on the share of members that act on the Mt., under independence:
**all 162: 1.8%; rule-proved irrelevant: 2.6%; unresolved: 5.9%.** The sample spans only 59
instrument clusters, and members of one instrument are not independent, so the effective n is
smaller and the bounds are optimistic. The audit **bounds** the residual risk; it does not
reclassify any relevance-unresolved member as irrelevant, and the pass/fail policy is unchanged.

The sealed classes come from the second-pass classifier. Under this pass's classifier the 162
sampled members are: 86 irrelevant in both, 47 unresolved in both, 27 first-pass irrelevant now
unresolved, 2 first-pass unresolved now irrelevant. All 162 were adjudicated "no", so the change
cannot have produced a disagreement.

**Audit-design defects** (recorded, the packets are not changed): 9 packets mark a one-byte
carrier (P012, P038, P040, P041, P055, P100, P134, P135, P146): formula words from the pipeline,
whose carrier is the provision (this pass now uses the provision as their carrier); P009 and P011
are the same span (two records of one carrier drawn twice: the draw is over records, not
carriers); P128's marked span shows as " and" because it collides with the ⟦ ⟧ the question text
uses. A future draw should deduplicate carriers, mark a formula word's provision, and use markers
the question text does not use.

### 10.4 Clustering, unique records, unique spans (final)

`relevance_unresolved` stays a distinct fate; no unsampled member is promoted on the strength of
the zero-error result. The registered result above (162 packets) is unchanged; the corrected
figures stand beside it (one-sided 95% upper bound for 0 relevant out of n, 1 − 0.05^(1/n), under
independence):

| Unit | all | rule-proved irrelevant | unresolved |
| --- | --- | --- | --- |
| packets = unique records (registered) | 162 → 1.83% | 113 → 2.62% | 49 → 5.93% |
| unique source spans | 154 → 1.93% | 106 → 2.79% | 48 → 6.05% |
| instruments (clusters) | 59 → **4.95%** | 44 → 6.58% | 16 → 17.07% |

**P009/P011 reconciled:** two distinct records (`4d643125…` targets TV/2012/86 § 57 (2),
`cba9d16c…` § 26 (22)), sibling operations of one carrier; so 162 unique records, but the sample
holds 154 unique spans (7 groups of sibling operations, 9 preflight labels, § 10.5). Treating each instrument
as independent, 0/59 bounds the share of affected instruments at about 4.95%; whether even that
applies depends on the sampling design: the draw was stratified by record strata with a preference
for unseen instruments, not a random sample of instruments, so the instrument-level bound is
indicative only.

### 10.5 Preflight before sealing (`a3_noact_audit.py preflight`, in `make check`)

`packets` now runs a preflight on the packets in memory and writes or seals nothing if it fails:
duplicate records (error); records sharing a span (siblings labelled when their operation, target,
old or new text differ; an identical operation is a duplicate, error); span bounds and character
boundaries (error); spans shorter than 8 bytes (error); markers that occur anywhere but once
around the carrier, or in the view (error; new packets use ⁅ ⁆ and a header that names no marker);
exact recoverability of the marked words against the view's bytes (error). Eight synthetic cases
pin each check in `make check`.

On the registered packets (report only; not regenerated or resealed; markers ⟦ ⟧;
`noact-audit/preflight-registered.json`): 162 packets, 162 unique records, 154 unique spans.

| Check | Packets |
| --- | --- |
| marker collision (the header names ⟦ ⟧) | 162 (all) |
| short span (one byte: formula words) | 9: P012, P038, P040, P041, P055, P100, P134, P135, P146 |
| sibling operations sharing a span (labelled, allowed) | 9 labels: P009/P011, P048/P049, P072/P073, P071/P075/P077, P078/P080, P154/P155, P157/P158 |
| duplicate record or duplicate operation | 0 |
| span bounds | 0 |
| not recoverable (marked words ≠ view bytes, reading the instruction section) | 0 |

P128's " and" is the header collision: the first ⟦…⟧ pair in the file is the question's own;
its instruction section recovers exactly.

### 10.6 Regression fixture: target identity against structural context

`test/fixtures/a3-target-context-regression.json` (`units_sha256`
`51f60458d893c1f8758cd7b5ee6d7d87907aa22e80d877881871e3e13cac1173`), labels only: the four § 90
(3) records, the operative expression (verb "Hatályát veszti", designations 26. § (18), (20),
(22), 57. § (2), no act named), the governing subtitle (68, bytes 280224–280309, names no Mt.), the
candidate headings (65, the Mt. amendment subtitle, names the Mt.; 67 Záró rendelkezések), the
independently established targets (TV/2012/86 § 26 (18), (20), (22) → Kjt. §§ 44/A, 59, 80;
§ 57 (2) → Pftv. § 15; not the Mt.) and the expected fate (relevance_unresolved, no Mt. evidence).
`make check` verifies the labels and reproduces the context synthetically (governing heading 68,
class unresolved; the first pass's reading, the Mt. subtitle as governing, is positive evidence and
never irrelevance); with the views index the same check runs on the real view (passes).

**Principle.** Structural context provides candidate evidence of target identity; the operative
expression establishes the actual target. A subtitle naming the Mt. cannot by itself establish
either relevance or irrelevance.

### 10.7 CI

| Commit | Run | Result |
| --- | --- | --- |
| 2ce3d20 (first pass, receipt) | 50470479146 | success |
| 76293e8 (second pass: Court classes, partial fixture, range expansion, no_act audit tools) | 50488486792 | success, all jobs |
| 36b9289 (third pass: three fates, decision members, receipt) | 50493505205 | in progress at hand-back |
| 10b07b7 (preflight, target-context fixture, clustering; head of the code) | 50495071538 | queued at hand-back |
| this table | reported to the coordinator | |
