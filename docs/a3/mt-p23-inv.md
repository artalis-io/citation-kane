# A3 Phase 2.3, increment 2.3b part 1 (`inv`): the instruction inventory of every amending act and conditional-commencement evidence

Status: **experimental, development.** Dated 2026-12-20. Branch `fix/a3-p23-inv` from `feat/a3-p23`
at 4f4f45f. Data, which is not in Git, is in `eval/a3/p23/inv/`. No evaluation truth was opened. The tool refuses the
forbidden paths. No ledger reached a mode A or B input. Mode C is unchanged. Hand inspections are in
`inspected.jsonl`, 130 lines.

**In brief.**
- The tool reads every act and Constitutional Court decision of the corpus that cites the Mt.,
  except the Mth., which keeps its own tool. That is 76 instruments and 435 provisions, each with
  one class: 248 amendments, 19 repeals, 97 transitional, 61 references and 10 unclassified. Each
  read operation carries four components taken from the gazette text.
- **The four components agree with the record on all 232 certain record events whose instruction
  the grammar reads.** This checks the grammar and the commencement reader against independent
  extractions. The grammar does not read 12 certain events, and 3 lack time because their
  commencement regime is not read. No certain event is contradicted.
- **Modes A and B: 31 held events become certain.** Their only hold was the record pipeline's own
  instruction inventory (`pre_inv_missing`, `pre_inv_surplus`, `pre_inv_unresolved`, and
  `pre_instruction` where the whole instruction now ends certain).
  **62 units are newly determined, 54 of them at 2026-12-31.** No unit is collateral, no
  determined value changes and no recovery is unsafe (§ 6).
- Against W5's projection, **all 39 "P2 alone" provisions are recovered**. Six more are recovered
  outside that class: `§ 10`/subtitle 5 members and § 9 (1), (2) (§ 5).
- Conditional-commencement evidence: H/2022/ME/30 fixes 2022-06-01 for TV/2021/130 § 74 and
  TV/2022/5 §§ 63, 64. R/2022/KORM/181 corroborates the date. The evidence dates 3 held events and
  resolves nothing else. **0 units are newly determined at the cutoff**, as W5 projected (sole 0).
  The next blockers are exposed: identity refusal and compound semantics for subtitle 87, and
  payload join for § 298 (5).

## 1. The inventory (`tools/mt_act_inventory.py inventory`)

Input: the views index and the view files. Ledgers, records and states are never read.
Provisions are cut outside quoted payloads by `tools/a3_structural.py` (sections, paragraphs and
list items). A list item is its own instruction. The lead-in supplies its subject, and the last
item supplies the shared verb ("… szöveg lép."). A provision cites the Mt. when the act's number,
its title or the abbreviation the instrument defines appears outside quotations.

| Class | Rule (in order) | Provisions |
| --- | --- | ---: |
| amendment | the Mt. is the formula's subject and the grammar reads every operation completely | 248 |
| repeal | as above, with a destructive formula; or a textually effective decision point | 19 |
| unclassified | an Mt. formula the grammar cannot read completely (sentence-level, multi-pair, compound subtitle insertion, chapter repeal, numbered list items, a missing article), or a duplicate key | 10 |
| transitional | no amending formula, applicability language | 97 |
| reference | any other mention, including a formula whose subject is another act | 61 |

**Grammar.** Formulas:
- F1, re-enactment, optionally with a following insertion in one quotation;
- F2, insertion, including a new section or subtitle placed by position;
- F3, a subtitle's title;
- F6, "… az alábbiak szerint módosul";
- F7, words replaced;
- repeal of units or of words.

Designations use one closed grammar of sections, paragraphs, ranges, pairs, points and sub-points.
Anything else leaves the provision unclassified. The payload is the quotation, segmented by the
units' labels at line starts. Each segment must start at a label. The opening words in brackets and
the closing words in parentheses are the context.

**Commencement reader.** It reads the instrument's own general clause and every exception
paragraph. Lists cover sections, ranges, paragraphs, points, numbered points, subtitles, chapters
and annexes. A further rule handles "another act's text as set by an own section".

Dates can be absolute dates, the n-th day after promulgation, or the first day of the next or
second month. A conditional clause is not dated.

A part the grammar cannot read stays undecided, but only for the sections it names. It is
undecided for every section when it names a subtitle, a chapter or an annex. Every exception
paragraph the general clause names must be read, or the regime is not read. A provision gets the
general time only when no exception may cover it.

Two soundness defects were found and fixed during development:
- an exception paragraph citing another act was skipped silently, so the general date was given
  wrongly (TV/2013/245 § 71 (2));
- an unread range named only its last section.

Both are now caught by the "every named paragraph" rule and by `_secs_named`.

Output: `eval/a3/p23/inv/inventory.json`, with every provision, class, operations, spans,
skeleton and time.

## 2. Annotation (`annotate`)

Events are matched by carrier label within the instrument. All events of one record instruction
are compared with all operations the inventory reads in that provision.

| Situation | Effect |
| --- | --- |
| held, only `pre_inv_*` (and `pre_target_commencement`), identity verified, verdicts confirmed (unread time accepted), no refusal; instruction complete (one-to-one by type and address set; a unit repeal may be split into one event per unit); all four components equal for every event of the instruction | certain, with `inventory` set to the amendment or repeal class and all four components |
| as above with `pre_instruction` | certain only if every event of the instruction ends certain (fixpoint), and only if the instrument has no renumbering formula on the Mt. (the `cik_q_dependent` route) |
| certain, a component contradicted (value on both sides) | held, with an `inventory` blocker typed E, C or T |
| certain, the grammar cannot read it | as given |
| a record against a transitional or reference class | held, never inert (inertness stays a Mth.-only, Phase 0b-backed rule) |
| an operation read with no event (A, B) | a held UNKNOWN on the read target (`inventory_unmatched`); none on the corpus |
| mode C | contradiction only: payload compared without spaces, context only when the ledger states it; no event added; unmatched operations reported (22, all granularity: the ledger splits per unit) |

The engine's gate (`cik_ap_inv_gate`, Phase 2.2) is reused unchanged. Every resolved event carries
all four components, so the gate passes it. A repeal-class event must be destructive.

**Admissibility.** The tool refuses to annotate mode A or B events unless the driver manifest
shows `--supplement` or `--guard` (`structural_refusal`, as the Mth. inventory does). The
non-admissible measurement configuration `p23inv-nostruct-plain-A` was run with
`--allow-without-structural`. The § 227 (1) b) counterexample still fails there (§ 6).

## 3. Conditional-commencement evidence (`evidence`)

A typed input (`cik-a3-p23-commencement-evidence/1`, `eval/a3/p23/inv/evidence.json`) for a fact
established by another gazette instrument. Every step is read from that instrument's own words.

1. **The determination.** H/2022/ME/30 (MK 2022/94, `2022-094/16.txt`, sha256 recorded) is in the
   corpus. Its operative sentence is read completely. It finds that the cessation of the emergency
   under 27/2021. (I. 29.) Korm. rendelet, as a commencement condition, occurred on 2022-06-01. The
   date is stated twice and both readings must agree.

   Per act:
   - a) TV/2021/130 subtitles 3–11, 16, 19–21, 23–25, 30–34, 36, 37 and 39–41, §§ 79, 80,
     87–94 and 96–103, and annex 1;
   - b) TV/2022/5 as a whole.
2. **The delegation.** The determination cites TV/2021/130 § 104 (6) and TV/2022/5 § 118 (5). Each
   act's text at that paragraph says that the prime minister fixes the date by an individual
   decision published in the gazette.
3. **The same condition.** TV/2021/130 § 104 (4) and TV/2022/5 § 118 (1) make commencement depend
   on the cessation of the emergency "a 27/2021. (I. 29.) Korm. rendelet szerinti". This is the
   determination's condition instrument.
4. **Independent verification.** R/2022/KORM/181 § 1 ends the emergency declared under
   27/2021. (I. 29.) Korm. rendelet, and its § 2 puts it in force on 2022-06-01. The dates agree.
   Without that agreement the evidence is not admitted, and that path is tested.

**Per event.**
- The evidence gives the time only when the carrier's section lies in a unit that both the act's
  conditional provision and the determination list. Subtitle membership comes from the act's own
  headings: TV/2021/130 § 74 is in subtitle 39.
- For a general conditional clause, the section must not be named by its unconditional exception
  paragraphs. TV/2022/5 §§ 63 and 64 are in subtitle 33 and are named by none of (2)–(4).
- **Abstention.** A unit that the act's provision lists but the determination omits is recorded as
  scope-ambiguous: TV/2021/130 subtitles 13, 27 and 29, and §§ 64 and 65. No Mt. event falls there.
  A unit that neither lists gets no time.

**Effect.**
- The evidence fills `effective` and nothing else. Every other hold stays: TV/2021/130 § 74 and
  TV/2022/5 § 63 remain refused at identity (`no_witness`, `pre_group`), and § 64 also needs
  `pre_payload_join`.
- With a date, a held event reaches its units from 2022-06-01 instead of from promulgation.
- Mode C's ledger already dates these operations 2022-06-01. The C events and states are
  byte-identical with and without the evidence.

**Lean.** No engine C file, Lean file or source map changes. The evidence changes an input, not
the lifecycle semantics. A dated held event is the engine's existing semantics: Lean
`completion_allowed` and `uncertainty_sound` hold for any dated event. The obligation the model
cannot discharge is that the date is the true one. That obligation rests on the four read-and-
verify steps above, which `tools/test_act_inventory.py` tests: admission, both abstentions,
excepted sections, the date mismatch, and corroboration missing or failed. No new theorem or
mutant is needed. If the coordinator wants the assumption stated in the model, it would be a
hypothesis on `run` inputs ("an evidence-dated event's date is its true date"), not a semantics
change.

## 4. Runs

Runner `eval/a3/p23/inv/runs/p23inv_runs.py` is a copy of `p22/runs-final/p22_runs.py`. Its
inputs and flags are those of `p22int-*`, plus `mt_act_inventory.py annotate` after the Mth.
inventory. Each configuration has a `run-manifest.json` with every digest. The engine is
`build/amend-apply` at e6a8c4d7, with no C change since 4f4f45f.

| Configuration | Events (sha256, first 16) | Note |
| --- | --- | --- |
| p23inv-control-plain-A / -B / -C | e2d35136… / 95c97ac0… / 36093ceb… | reproduce `p22int-noconsensus-{A,B,C}`: events identical, 0 unit-dates differ |
| p23inv-plain-A / -B | 60f136c3… / 9aa90e02… | act inventory + evidence |
| p23inv-A / -B | 60f136c3… / 9aa90e02… (consensus replay of the plain runs) | main |
| p23inv-invonly-plain-A | 262875be… | inventory without the evidence |
| p23inv-evonly-plain-A | 1cc78878… | evidence without the inventory |
| p23inv-nostruct-plain-A | b4db8516… | **not admissible**: no supplement or guard |
| p23inv-plain-C | 36093ceb… | equals control C: no contradiction, nothing to date; states byte-identical to `p22int-noconsensus-C` |

`p23inv-C` (consensus) is not run. Its plain input is byte-identical to `p22int-noconsensus-C`
(events and all 48 state files), and the replay is deterministic, so `p22int-C` stands for it.

## 5. Census and measures (`eval/a3/p23/inv/controls/`, `p23inv_controls.py`)

### 5.1 Unit-level census against Phase 2.2 final (all 48 dates)

| Run vs reference | Newly determined unit-dates (units) | Newly undetermined (collateral) | Determined value changed | At 2026-12-31: newly determined / collateral / changed |
| --- | ---: | ---: | ---: | --- |
| p23inv-A vs p22int-A | 1,875 (62) | **0** | **0** | 54 / 0 / 0 |
| p23inv-B vs p22int-B | 1,875 (62) | 0 | 0 | 54 / 0 / 0 |
| p23inv-plain-{A,B} vs p22int-noconsensus-{A,B} | 1,875 (62) | 0 | 0 | 54 / 0 / 0 |
| p23inv-invonly-plain-A | 1,875 (62) | 0 | 0 | 54 / 0 / 0 (all gain is the inventory's) |
| p23inv-evonly-plain-A | 0 | 0 | 0 | 0 (§ 5.4) |
| p23inv-plain-C vs p22int-noconsensus-C | 0 | 0 | 0 | 0 (states byte-identical) |
| controls A, B, C | 0 | 0 | 0 | 0 |
| p23inv-nostruct-plain-A (**not admissible**) | 1,875 (62) | 0 | **1,612 (52 units)** | the § 227 counterexample, § 6 |

Units newly determined at 2026-12-31 (54):
- subtitles 5 (title), 5/A and 76 (title);
- § 9 (1), (2);
- § 10 and (1)–(5);
- § 22 (6) with a), b), and § 22 (7);
- § 55, § 55 (1), (1) j)–n);
- § 56, § 56 (2);
- § 139, (2), (3);
- § 163, (2), (3);
- § 179 and (1)–(5);
- § 204 and (1)–(3);
- § 205, (2a), (2a) a);
- § 228 and (3)–(6);
- § 264, (2), (2) o), p);
- § 298 (7), (8).

The full list with dates is in `controls/census-A.json`.

210 unit-dates of 14 units (§ 10 (5) and the § 11 points and paragraphs) leave the state between
2014-03-15 and 2019-01-01. These are possible members that the held title replacement of
subtitle 5 created under the container rule. Once it is resolved, they are absent until TV/2019/34
inserts them on 2019-04-26. The engine does not report absent units as determined. No unit
appears.

### 5.2 Against W5's projection

W5 projects **P2 alone at +39**. **Recovered: 39 provisions of the changed population, all 39 in
W5's "P2" class.** No provision outside that class is recovered, none is lost, and no P2-alone
provision remains. No new downstream blocker appears, unlike § 99 in W5: each recovered
provision's sufficient set was its P2 root.

The resolved roots reach further provisions that stay undetermined, each on the blocker W5 named:
- § 294 (1) k)–n): Mth. § 85 (44) payload repair, then ownership. These are P2+P3+P4, now P3+P4.
- § 295 (1) c), h), i): Mth. § 85 (45) and base typography.
- § 99 (3a)–(3c): Mth. § 85 (7).
- § 115 (2) e) was already determined at the cutoff; earlier dates gain.

The subtitle 87 units and § 298 (5) keep their identity, compound and payload holds (§ 5.4).

| Share, changed provisions, 2026-12-31 | p22int | p23inv |
| --- | ---: | ---: |
| A registered (determined-dead units leave the denominator) | 60.4% (308/510) | **68.0% (346/509)** |
| A fixed denominator 510 (determined or determined dead) | 60.4% (308/510) | **68.0% (347/510)** |
| B | as A | as A |
| C registered / fixed 513 | 60.6% (311/513) | 60.6% (311/513), unchanged |

One provision leaves A's population as determined dead: § 204 (3). TV/2013/196 § 27 re-enacts § 204 with (1) and (2) only. This resolves one of W5's live A/C mismatches, since C already had § 204 (3) dead.

### 5.3 The C-only set and the A/C common census

- The C-only set (undet in A, det in C, from popcompare's pairing) was 55. **15 are now determined
  in A**, so 40 remain C-only. The 15 are:
  - § 139 (2), (3);
  - § 204 (1), (2);
  - § 205 (2a), (2a) a);
  - § 264 (2) o), p);
  - § 298 (7), (8);
  - § 55 (1) j)–n).
- The A-only set grows from 52 to 75. The other 24 recovered provisions are undetermined in C,
  most of them through instruction granularity, as W5 found.
- **The common census** compares the units both modes determine at every grid date where both
  determine them:
  - Phase 2.2: 256 units, 2,826 unit-dates, 0 value disagreements, 27 history-only.
  - Now: **271 units, 2,963 unit-dates, 0 value disagreements**, 19 history-only.

  On all 15 newly common units, every determined value agrees with the ledger-assisted
  reconstruction.

### 5.4 The evidence's effect

- Off the grid, the evidence types the time of 3 held events: `time_unresolved` disappears from
  subtitle 87, § 214 (1) f) and § 298 (5) at 2022-06-01.
- The boundary snapshot of 2022-05-31 shows subtitle 87 and § 196 (1) determined in force with the
  old wording.
- No grid date lies between promulgation (2021-12-17) and 2022-06-01, so the registered census
  changes on no unit-date.
- At the cutoff, determination is unchanged, as W5 projected (sole 0). The next blockers are:
  - subtitle 87 (13): the identity refusal of TV/2021/130 § 74 (`no_witness`, `pre_group`) and
    then P1-compound semantics;
  - § 298 (5): TV/2018/116 § 13 payload join and TV/2022/5 § 64 identity and payload join.

## 6. Controls

| Control | Result |
| --- | --- |
| conservation (`a3_conservation.py check`) | p23inv-plain-A and p23inv-A: **pass, 0 unaccounted**. Applied 230 → 256, held 109 → 83, inert 2, supplement 1, superseded 1; instructions 324 covered + 1 inert. The non-admissible nostruct run fails with 2 unaccounted (TV/2016/49 § 10 b)), as Phase 2.2's control did |
| held commencement (`mt_p22_held_force_check.py`) | p23inv-{plain-A, plain-B, A}: 18 held events, 5,951 unit-dates, all undetermined, **0 violations** |
| pre-commencement (`mt_p22_precommence_check.py`) | 215 changes, 4 resurrections checked, **0 violations** |
| commencement boundaries (`mt_p22_commencement_check.py`, boundary snapshots d−1, d, d+1 of every event date) | plain A and B: 41 boundary dates, **0 violations** |
| effect recheck of every inventory-certified event (`p23inv_effects.py`; the registered silent recheck needs the score file, which is off limits here) | of the 31: effect present 23; 8 on units undetermined by other roots (typed); **0 absent** |
| unsafe recovery (every newly determined or changed unit-date: a destructive event of the run on the unit or an ancestor by that date while in force; the other mode determining another value) | A **0**, B **0**. nostruct-A 1,519 unit-dates over 49 units (chapter XVII: § 223–§ 227 and subtitles), i.e. the counterexample |
| § 227 (1) b) at 2026-12-31 | p23inv-A: repealed, determined. **nostruct (inventory without structural repeals or the guard): in force, determined**, so the counterexample still fails the inventory-only configuration and admissibility stays necessary |
| guard and grammar tests | `tools/test_act_inventory.py` in `make check` (grammar, segmentation, commencement reader, annotation, mode C, evidence, admissibility, forbidden paths) |
| the four components against independent extraction | 232 certain record events agree on all four; 0 contradicted |

## 7. Code

- `tools/mt_act_inventory.py` (new): `inventory`, `evidence`, `annotate`.
- `tools/test_act_inventory.py` (new; `make check`).
- No engine C, Lean, source map, driver, registered output, ledger or earlier run changes. The Mth.
  inventory and every Phase 2.2 tool are unchanged.

Checks on the commit's tree (macOS arm64): `make check`, `make lint`, `make abi-check`,
`make abbrev-check` and `make CC=gcc-14 BUILD=build/gcc14` all pass. No formal job was run:
nothing in a source map changed.

## 8. Completeness lead (coordinator, TV/2018/116 and Mt. § 99 (3))

TV/2018/116 § 1 and § 10 (2) refer from 2019-01-01 to "a 99. § (3) bekezdése szerinti
megállapodás", while the promulgated Mt. § 99 (3) is the winter-time rule.

**The amendment exists and is extracted.** It is the Mth. (TV/2012/86) § 85 (7), "Az Mt. 99. §-a a
következő szöveggel lép hatályba". This is a pre-commencement re-enactment of all of § 99, in force
with the Mt. on 2012-07-01. Its (3) is the written agreement of up to 24 hours a day and 72 hours a
week, and the employee may terminate it. The re-enactment has eight paragraphs, which TV/2018/116 § 6 (replacing
§ 99 (7)) presupposes.

TV/2018/116 itself does not amend § 99 (3): the whole act was read. No other instrument amends
§ 99 (3) before TV/2019/126 § 82 (2020-01-01).

- Modes A and B extract it: event `66dbe1fb…`, carrier Mth. § 85 (7), REENACT § 99, 2012-07-01. It
  is **held** by `pre_payload_repair`, which is W5 root H:66dbe1fb (P3).
- Mode C has it as `ledger:053`, certain.

Not a completeness finding: the operation is in every mode, held with typed uncertainty in A and B.

## 9. Limits

- The grammar reads one formula family. 10 provisions are unclassified: a compound subtitle
  insertion, sentence-level and multi-pair replacements, a chapter repeal (the supplement's), and
  numbered list items. 12 certain events are not read, and a certain event is never held for an
  unread component.
- Constitutional Court decisions are classified but never resolved. The decision's time is not in
  its own words: Abtv. § 45 would be an outside rule. So H/2014/AB/17, H/2023/AB/22 and
  H/2025/AB/1 stay held (W5's P2-time).
- Identity refusals (`held:refused`, the verifier's unread address) are out of scope.
  TV/2013/245 § 71 (1), (2), TV/2019/110 § 79, TV/2021/101 § 140 and TV/2026/34 § 209 stay held.
  So do payload repairs and joins: TV/2018/116 § 13, TV/2019/34 § 100 (4) and TV/2022/5 § 64.
- Commencement regimes with conditions on property or elections (TV/2021/101 (14)–(16),
  TV/2023/109 (5), (9), TV/2024/29 (16), TV/2019/122 (2)) are undecided for the sections they name,
  and wholly so where they name a subtitle.
- Evidence covers one determination and two acts. The mechanism is general: a determination, a
  delegation, the same condition, and a corroboration. Its corroboration rule is specific to the
  emergency decree's form ("… veszélyhelyzetet megszünteti" and its in-force date).
- The registered silent-omission recheck needs the registered score file, which is off limits
  here. The coordinator runs it. The substitute effect recheck is in § 6.
- Mode C gains nothing. The ledger already states these operations, and the 22 operations the
  inventory reads without a one-to-one ledger match are granularity: one ledger operation per unit
  against a multi-unit formula.
