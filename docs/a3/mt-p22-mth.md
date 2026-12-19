# A3 Phase 2.2, workstream 3: the Mth. inventory with Phase 0b (receipt)

Status: **experimental, development.** Dated 2026-12-18. Branch `fix/a3-p22-mth` from db16743
(`feat/a3-p22-integration`). Measured on macOS arm64 (Apple clang), on a shared machine. Data
(outside Git): `eval/a3/p22/mth/`. No reader answer, score or Phase 2.1 evaluation file was
opened; the ledger was read only by the mode C driver and the mode C census.

Question (Phase 2.1 report § 4.4): the Mth. (TV/2012/86) is the Mt.'s transitional and amending
act. Modes A and B hold its 47 changes of the Mt. (the inventory does not read "X a következő
szöveggel lép hatályba") and the frozen run took Mth. 15. § (1), a transitional rule, as the
repeal of Mt. 276. § (2)-(3). Can an inventory of the Mth. recover the changes soundly, and what
does Phase 0b add?

**Answer in brief.**
- The inventory classifies all 417 provisions of the Mth.; 215 mention the Mt.: 46 amendments,
  1 commencement instruction, 37 transitional, 129 references, 0 repeals, 2 unclassified (§ 2).
- Modes A and B, inventory alone: **8,867 unit-dates newly determined** (225 units; 182 units at
  the cutoff, determination at the cutoff 1,615 → 1,797 of 2,214), plus 443 unit-dates of 27
  possible units now determined absent; **7 unit-dates converted to uncertainty** (2012-06-30,
  §§ 53, 122, 126 and the act, by design, § 4.3); **0 determined units changed text or
  lifecycle** (no unsafe-recovery candidate in that sense).
- Phase 0b alone changes the two Mth. 15. § (1) events (certain → refused) and **no state** in
  any mode; both together equal the inventory alone, unit for unit.
- Mode C: no state changes in any configuration; the inventory agrees with every ledger
  operation of the Mth. (no contradiction).
- Commencement instructions are classified and exported (85. § (47)), never applied.

## 1. Phase 0b, ported

`fix/a3-phase0b` (8470539, on 9b45c4a) is unchanged. Its two commits were cherry-picked onto
db16743 without conflict and re-signed:

| Original | Here | Content |
| --- | --- | --- |
| 5a760a1 | f89352b | the destructive predicate's subject (src/verify, opdecide, formal/destructive, fixtures, `tools/subject_mutants.py`, regression class) |
| 8470539 | 12325d6 | its receipt, `docs/validation/a3-phase0b-corrective-2026-12-17.md` |

Record extraction (src/amend, src/verify, src/qualify, src/integrity, test/amend_dump.c) is
identical between 9b45c4a and db16743, so the port extracts exactly what 5a760a1 did; the mode A
input of Phase 0b is its corpus run `eval/a3/phase0b/run/records.jsonl` (b2692e7e…).

Mode B's records come from phase 0 (`fix/a2c6-phase0`, not in db16743). Mode B + Phase 0b needed
a new corpus run: a scratch merge of a006b4a and 8470539 (local commit daf6400, never pushed;
only `tools/a2c6_regress.py` conflicted and was kept at phase 0, the extraction code merged
cleanly; test_verify, test_amend, test_integrity pass), with phase 0's inputs and commands
(`eval/a3/p22/mth/corpus-B-phase0b/`, `run.sh`, `commit.txt`): 379,764 records, 124,074
qualified for application (phase 0: 124,107). Differential against phase 0
(`tools/a3_phase0b_differential.py`, `corpus-B-phase0b/differential.json`): 2,148 records changed,
all by `destructive_subject`, 0 unexplained; 33 destructive records left application, 0 entered;
298 destructive records newly refused, the same profile as Phase 0b on the frozen run (2,147,
33, 298).

## 2. The inventory (`tools/mt_mth_inventory.py`)

It reads the Mth.'s view (`2012-080/01.txt`) and the Mt.'s promulgated view, never the records.
Provisions are cut outside quotations by the sequence of section and paragraph numbers. Two
quotations in the view are left open (58. § a): "(a továbbiakban: Mt.)," lacks its closing mark;
68. § (14)); the count is resynchronised at the next subtitle followed by the next section, and
the provision is **unclassified** (`quotation_unbalanced`).

Classes (exactly one per provision; rules in the tool's header):

| Class | Provisions | Engine |
| --- | ---: | --- |
| (a) amendment (85. § (1)-(46): "Az Mt. X a következő szöveggel lép hatályba:") | 46 | applied only with all four components |
| (d) commencement instruction (85. § (47): 298. § re-enacted; postpones §§ 53, 115-131, 133, 148-152 to 2013-01-01) | 1 | its wording as (a); its lifecycle effect exported (`commencement.json`), not applied |
| (b) transitional applicability (1. § (2) to 18. §, 70. §, …) | 37 | inert |
| (c) reference (other acts' payloads quoting the Mt., 84. §, 90. § (4), annex 1, …) | 129 | inert |
| (e) repeal | 0 | – |
| unclassified (58. §, 68. § (14)) | 2 | held |
| no mention of the Mt. | 202 | – |

Every provision with its class, mentions (inside or outside a quotation, designation chain, the
word after it, role) and evidence: `eval/a3/p22/mth/inventory/inventory.json` (sha256 in the run
manifests); one line per provision: `inventory/inventory-table.tsv`.

**Destructive wording.** One provision has a destructive verb outside quotations: 15. § (1)
("A kollektív szerződés – ha … az Mt. 276. § (2)–(3) bekezdése alapján nem jogosult … – … hatályát
veszti"). Its only Mt. designation is followed by "alapján" (a criterion), so the verb's subject is
not an Mt. unit: **transitional**, its two REPEAL events inert. No provision is classified as a
repeal, so no destructive classification needs the four components here; the rule "Hatályát
veszti az Mt. …" is recognised as an Mt. change formula of a shape the grammar does not read and
is held (unclassified), never applied (self-test).

**The four components** of each change, each with its byte span in the view:
- operation: the formula ("… szöveggel lép hatályba": a pre-commencement REENACT);
- target: one closed designation grammar (`desig_targets`: "N. §-a", "N–M. §-a", "N. § (k)
  bekezdése", "(k) és (l)", "(k)–(l)", "(k) bekezdés x) pontja"); anything else leaves it
  unestablished;
- payload: the quotation after the formula, whitespace-collapsed;
- timing: 87. § (1) ("E törvény – a (2)–(4) bekezdésben foglalt kivétellel – 2012. július 1.
  napján lép hatályba."), with every section number its exceptions (2)-(4) name (26, 35, 43, 57,
  68, 74, 79, 80, 83, 90) excluded, and the Mt.'s own promulgated commencement (298. § (1),
  2012-07-01), on or after which the change takes effect. **Withheld** for 85. § (3), (9), (10):
  their targets (53. § (2), 122. § (2), 126. § (2)) lie in sections 85. § (47) postpones, which
  this workstream does not apply (§ 4.3).

All 47 changes have operation, target and payload established; 44 have timing.

**Matching events.**
- Modes A and B: a component is established when the inventory's reading equals the record's
  (operation and pre-commencement flag, targets as address sets, payload, effective date). With
  all four, the inventory resolves `pre_inv_unresolved`, `pre_target_commencement` and the
  verifier's unread time; the event becomes certain only if the record is identity verified,
  every other verdict confirmed, no refusal and no other reason.
- Mode C: the ledger's operations are adjudicated; the inventory adds nothing and may only
  contradict a component (payload compared without whitespace). It contradicted none.
- A change with no event becomes a held UNKNOWN event (none occurred); an event from a provision
  without a class is held.

Mode A and B outcomes (identical; `runs/inv-A/inventory-events.json`):

| Outcome | Events |
| --- | ---: |
| amendment, all four, certain | 36 |
| commencement (85. § (47)), all four, certain | 1 |
| amendment, all four, still held by `pre_payload_repair` (85. § (7), (24), (25), (28), (34), (44), (45)) | 7 |
| amendment, timing withheld (85. § (3), (9), (10); (10) also payload repair) | 3 |
| transitional, inert (15. § (1) → 276. § (2), (3)) | 2 |

Two of the 37 certain events are refused by the engine's context check, as Phase 2.1 found:
85. § (1) (the gazette's misprint "tájékozatja") and (19).

## 3. The engine and the model (lifecycle semantics changed: Lean first)

An event may carry `inventory: {class, evidence: {op, target, payload, time}}`
(`ap_event.inv`, `inv_ev`). `cik_ap_inv_gate` (src/apply/apply.c), run by `cik_ap_prepare` on every
event:

| Class | Gate |
| --- | --- |
| none (no inventory) | the event as given |
| transitional, reference | **inert**: never scheduled, whatever its type |
| amendment, commencement | applied only with all four components and a non-destructive type, else held |
| repeal | applied only with all four components and a destructive type, else held |
| unclassified (or unknown) | held |

A held event is uncertain at operation level; **without its timing component its time is
unresolved** (never "immediate"). The gate never makes an event certain.

**Lean** (formal/lifecycle): `Cls`, `Inv`, `gate`, `prepI`, `invPrep`, `runI` in
LifecycleDefs.lean; new theorems in checks.json:

| Theorem | Statement | Axiom-free |
| --- | --- | --- |
| `gateTable` | the C gate equals the model's on every class 0-7, evidence pattern 0-15, type 0-8 | yes |
| `invTable` | the C engine equals `runI` on 378 rows (9 templates × 7 classes × 6 evidence patterns, then a certain change a day later) | yes |
| `run_inv_none` | without an inventory `runI = run`: every earlier result carries over | |
| `nondestructive_class_inert` | transitional and reference events are inert | |
| `inert_unchanged`, `transitional_reference_unchanged` | adding such an event anywhere leaves the run unchanged | |
| `destructive_needs_evidence` | a destructive inventoried event the gate leaves certain has the repeal class and all four components | |
| `missing_time_unresolved` | without timing an inventoried event has no date | |
| `unclassified_held` | an unclassified provision's events are uncertain | |
| `gate_never_certifies`, `gate_keeps_event` | the gate never makes an event certain, never changes what it does | |
| `witness_inventory` | non-vacuity on a small act (transitional repeal = no event; repeal with four ends the unit; without timing `[held, time]`; amendment class holds a repeal and applies a text change; a later change applies after a reference, is `input` after a hold) | yes |

**C mutants** (checks.json, each must fail the named theorem; also in `tools/apply_mutants.py`
against test_apply, 73/73 rejected): reference-treated-as-repeal, transitional-treated-as-repeal
(`gateTable`), missing-timing-treated-as-immediate (`invTable`),
destructive-without-payload-evidence, amendment-class-admits-repeal, unclassified-applied
(`gateTable`), held-event-kept-certain, inert-event-scheduled (`invTable`). The lifecycle area has
36 mutants; `tools/test_formal_shards.py` passes with 8 shards.

## 4. Runs and census

Runner `eval/a3/p22/mth/p22_mth_runs.py` (modelled on `p21/runs/p21_runs.py`, unchanged): the
p22-mth engine on the corrected base with int-all's driver flags; `runs/<config>/` with events
(driver and annotated), states, census, inventory, run manifest (engine commit and tree, every
digest); comparisons `compare/*.json` (every unit-date, with addresses, dates, and the changes
each side applied), `compare/SUMMARY.json`, `INDEX.json`.

All twelve configurations were run at 97fc9dc (tree 69516a29…; amend-apply sha256 ce528c5c…). An
earlier run at a017604 and 9b24962 (same engine C; inventory without and with the postponement
rule, § 4.3) is superseded; the inventory events of the final run are byte-identical to the
9b24962 run's.

**Control.** `ctl-{A,B,C}` (int-all's inputs, no inventory) reproduce `int-all-{A,B,C}`: events
byte-identical, 0 unit-dates differ at all 48 dates.

### 4.1 Census against int-all (unit-dates over 48 dates; units in brackets)

| Config | Newly determined | To uncertainty | Determined, other text or lifecycle | Uncertain absent → determined absent | Determined at cutoff |
| --- | ---: | ---: | ---: | ---: | ---: |
| p0b-A | 0 | 0 | 0 | 0 | 1,615 / 2,214 |
| inv-A | 8,867 (225) | 7 (7) | 0 | 443 (27) | 1,797 / 2,214 |
| both-A | 8,867 (225) | 7 (7) | 0 | 443 (27) | 1,797 / 2,214 |
| p0b-B, inv-B, both-B | as A | | | | |
| p0b-C, inv-C, both-C | 0 | 0 | 0 | 0 | 1,770 / 2,209 |

Marginal: both against p0b equals inv against int-all; both against inv: 0 in every mode.
Scope census: silent unit-dates from destructive scope 0 in every run; in inv-A applied events at
the cutoff 175 → 229 (34 Mth. changes and 20 downstream events no longer `uncertain_input`).

### 4.2 What Phase 0b changes

In A and B exactly the two 15. § (1) REPEAL events change: certain (int-all) → refused (held).
276. § (2)-(3) were already uncertain in int-all, behind the held 85. § (39), so no unit-date
changes. In C Phase 0b has no input. With the inventory, the two events are inert whatever their
level, so Phase 0b adds nothing on top. **What it guards:** with 85. § (39) applied, the frozen
repeals would have ended 276. § (2)-(3) on 2012-07-01 (56 known-wrong unit-dates, Phase 2.1
timing receipt); with either correction 276. § (2), (3) are now determined in force with
85. § (39)'s text.

### 4.3 Determined → uncertain (7) and the postponed sections

All 7 are on 2012-06-30: §§ 53, 53 (2), 122, 122 (2), 126, 126 (2) and the act. 85. § (3), (9),
(10) have no established timing (§ 2), so the engine holds them with an unresolved time, which
counts from the Mth.'s promulgation (2012-06-28). The first run (inventory without the
postponement rule, a017604) newly determined §§ 53, 53 (2), 122, 122 (2) **in
force on 2012-07-01**, dates they awaited (85. § (47)): 4 new silent lifecycle errors of the
§ 4.2 kind. The rule withholding their timing removes them: no unit of a postponed section is
newly determined before 2013 in the final runs. The 117 units of those sections that int-all
already reports in force on 2012-07-01 are unchanged (the commencement workstream's).

### 4.4 Unsafe-recovery candidates

**Determined to a different text or lifecycle: 0 unit-dates in every configuration.** The
newly determined unit-dates (8,867 in A and B) are units int-all held behind the 37 recovered
Mth. changes or behind events those released; by section: 135 (839), 203 (810), 273 (736),
222 (598), 276 (482), 85 (474), 101 (393), 298 (392), 134 (388), 267 (368), 205 (343), 279 (322),
281 (276), and 21 more (`compare/int-all-A__inv-A.json`, every address and date). Whether they
are right is for the scored evaluation. The 443 absent unit-dates (27 addresses, e.g.
§ 135 (7)-(8), § 205 (2a), § 298 (8)) are units a held re-enactment might have created; with it
applied, they are determined not to exist (the engine does not report determined absent units).

## 5. Controls

- `tools/test_mth_inventory.py` (in `make check`): classes, an open quotation, a criterion before
  a destructive verb, an Mt. repeal formula held, the 1992 Labour Code not the Mt., the four
  components, a range, a commencement instruction, an unread designation, withheld timing,
  annotation in A (certain, other reasons, inert, payload C, date T, unclassified, unread target,
  unmatched change) and C (agreement, contradiction, a space), isolation.
- test_apply `test_inventory`: the gate over every class, pattern and type, and five engine cases.
- Exhaustive control: every provision in `inventory.json` and `inventory-table.tsv`.

## 6. Checks

On the tree of 05905f6 and again of ffc4ff5 (macOS arm64):

| Check | Result |
| --- | --- |
| `make check` (incl. apply_mutants 73/73, subject_mutants 23/23, verify_mutants 110/110, accept 52/52, qualify 34/34, amend 41/41 + 4/4, test_mth_inventory, test_formal_shards 8 shards) | pass |
| `make lint`, `make abi-check`, `make abbrev-check`, `make CC=gcc-14 BUILD=build/gcc14` | pass |
| `tools/formal.py --area lifecycle --no-mutants` (Lean 4.19.0, shared lock; 97fc9dc) | pass: Defs, Data, Lifecycle.lean (1,005 s, peak 2.0 GB), axioms (every `axiom_free` theorem), `lean --run` 100,000 random cases, 0 disagreements |
| the eight new C mutants (`--mutant-shard 29/36` … `36/36`) | 8/8 rejected in the named theorem (gateTable ×5, invTable ×3), ~12 min each |
| the other 28 lifecycle mutants, the destructive area (Phase 0b) | CI run 50414364537: success |
| B + Phase 0b corpus differential | 2,148 changed, 0 unexplained |

The first push (05905f6, CI run 50409359319) failed on Windows: the inventory's isolation guard
compared paths with "/" and Windows separates with backslashes (`test_mth_inventory: FAIL: the ledger is
refused`). Fixed in ffc4ff5; that run was then cancelled as superseded. CI run 50414364537 on
ffc4ff5: success (every job, including formal (A3) and the eight A3 mutant shards: all 36 lifecycle
mutants).

## 7. Limits

- The inventory is specific to the Mth.'s forms: one formula grammar, one designation grammar.
  Other change formulas on the Mt. are held, not read.
- Classes (b) and (c) are inert: a misclassified real change would be a silent omission. The
  guard is the order of the rules (an Mt. change formula wins; a destructive verb is transitional
  only when every Mt. designation is a criterion) and the exhaustive list; no provision of the
  Mth. other than 85. § has an Mt. change formula.
- 85. § (47)'s commencement effect is not applied: the 117 units of postponed sections int-all
  reports in force on 2012-07-01 stay wrong (§ 4.2 of the Phase 2.1 report); the instruction is in
  `commencement.json` for the commencement workstream. 85. § (3), (9), (10) stay held until it is.
- The 7 payload-repair changes stay held (their payload rests on a repair space).
- Mode C is unchanged: the inventory has nothing to add to the ledger and contradicts nothing.
