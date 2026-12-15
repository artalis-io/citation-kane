# A2c step 2: commencement found and read by the verifier (C1), with correction, 2026-12-15

Development data only. The A2b freeze, its tag, receipts, labels and
predictions are unchanged. No fresh reserve has been touched.

## What was built

**Lean before C** (as reviewed). The semantics `formal/commence/Commence.lean`
was committed first (`0965a59`). The resolver `cik_vf_resolve` transcribes
it. The clause reader below feeds it.

**Discovery is the verifier's own** (`src/verify/clauses.c`):
- Every "hatályba" outside the verifier's own quotations is accounted for.
  It is either a verb ("lép(nek) hatályba", "hatályba lép(nek)", across any
  white space, line breaks included), a noun ("hatálybalépés", "hatályba
  lépés", "hatályba léptető", "hatályba nem lépés"), or a narrative or duty
  ("lépett hatályba", "hatályba kell lépnie").
- **Anything else counts as unreadable, and an unreadable sentence leaves
  every date of the instrument unconfirmed.**
- The parser's proposed clause is never used. Its date is only compared.

**Each sentence is read into a clause:**

| Part | Reading |
| --- | --- |
| subject | the instrument itself ("Ez a rendelet", "E törvény", "A rendelet" …), or the own units its designator chains name. Chains include ranges written with both designators ("az 58. §–65. §"), lists after the verb, subtitles and chapters. Reading stops where the time expression begins |
| exceptions | "– a (2)–(4) bekezdésben foglalt kivétellel –", "– … meghatározott eltérésekkel –": the clauses lying in those own units. Every unit named must hold a clause the verifier read, or the exception is unread and refuses. "– a 3. § kivételével –": units excepted by name (`exceptSels`, added to the Lean model and every proof rechecked) |
| time | its own date reader: absolute dates with hours, and relative times ("kihirdetését követő 8. napon", "… harmadik hónap első napján", "kihirdetése napján"), only when they name this instrument's own publication. Another document's publication, a condition ("de legkorábban"), or a second event is an event |
| partial dating | "A 19. §-nak … megállapító rendelkezése", "az Nkt.-nak a 2. §-sal megállapított 46/A. § (3) bekezdése": partial on the own unit named, so that carrier refuses |
| foreign | a sentence designating another instrument before its first designator ("Az Mt. 85. §-a …"), or a pre-commencement change ("… helyett … szöveggel lép hatályba") |

**Guards** (each found by a failure on development data, each with a
control and a mutant):
1. **The designator guard.** A subject is a run of designator chains joined
   only by articles, connectives and item labels at a line's start.
   - A designator word, a number or a point's label inside that run that no
     chain read makes the sentence unreadable. A unit the grammar misses is
     never dropped silently.
   - Found by "az 58. §–65. §", read at first as §§ 58 and 65 only; then by
     "a 26 és 27. §" and "a 41. § c–f) pontja", found by the correction
     audit.
   - Another word ends the subject. Designators after it are allowed only
     as another document's description ("… szóló 2024. évi LXXX. törvény
     127. §-a"), never as this instrument's own ("e rendelet 4. §-a").
   - Two unambiguous printing slips are read as written: a space after a
     range's dash ("a 204– 207. §") and a dot after "§" before the list
     goes on ("az 54. §.,").
2. **Overflow refuses.** A list longer than the bounds is never truncated.
3. **The foreign-names guard.** A sentence set aside as foreign that names a
   unit covering the carrier leaves the carrier's time unconfirmed. A
   misclassification can only refuse.
4. **Container placement.** A subtitle or chapter selector the verifier
   cannot place for a carrier refuses. The verifier reads subtitle and
   chapter headings itself.

**The carrier's time is checked** (`check_time`), and the kernel now requires
it (`AC_VC_TIME`) for a clause's calendar time. A court's annulment and a
pre-commencement change are exempt: their times are not a clause's.
- Resolved and equal to the proposal: **confirmed**.
- Resolved to another date: **contradicted**, and a correction is offered.
- Refused by the resolver (none covers, ambiguous, event, partial, split,
  exception unread) or unread: **not confirmed**, refused.

**Correction** (review decision). When the verifier establishes another date
uniquely, a corrected candidate is built:
- its date and clause come from the verifier;
- the proposal's date is kept as `proposed_commences`;
- the candidate goes through the whole kernel again, with every check
  re-verified.

Accepted, it is reported as `accepted_after_correction`.

**Civil calendar (assurance item D).** `src/verify/civil.c` counts years and
months, a method other than the parser's era arithmetic. The formal area
`civil` holds:
- a reference semantics written from the Gregorian rule
  (`CivilDefs.lean`);
- a `decide` table (814 rows);
- an exhaustive executable differential over every date 1990–2100, with its
  day count, 23 day offsets from 0 to 400, and 0–24 months after every
  month: **1,006,308 rows, 0 disagreements**;
- a C mutant (February always 28), rejected.

## Formal

| Area | Result |
| --- | --- |
| `commence` | tables (1,170 rows), every theorem, axioms, 100,000-case executable differential (0 disagreements), 3/3 C mutants rejected |
| `civil` | table (814 rows), theorems (`leap_rule`, `months_sum` over 400 years), 1,006,308-row differential, 1/1 C mutant rejected |
| `accept` | the model extended with the time requirement (`verified` over operation, time kind and confirmations; `verified_required` with a non-vacuity example on every side; the class table exercises `verify_time`). Lean: every table and theorem, 5/5 C mutants rejected. **CBMC, the open obligation from step 1: discharged.** `check_accept_total` and `check_accept_sound` pass, 0 of 1,054 properties failing, including the new assertion that an accepted calendar time was confirmed by the verifier. Cover goals: 31 of 31 and 25 of 25 reached. Rerun after formatting changed `accept.c`'s whitespace (reviewed again): Lean pass, 5/5 mutants; CBMC 0 of 1,054 failing in both checks |

## Controls and mutation tests

**The requested mutations,** each in both directions:

| Mutation | Proposal mutated (the verifier must not confirm) | Text mutated (the verifier reads what it says) |
| --- | --- | --- |
| remove an exception | | with "– a 3. § kivételével –" and no clause for § 3, § 3 is not confirmed (none covers). Without it, the general date is § 3's |
| truncate a selector | § 2 b) proposed with the date of "a 2. § a) pontja": contradicted, corrected to the general date | "A 2. §": § 2 b) is July's |
| substitute a sibling point | § 2 b) given § 2 a)'s date: contradicted, corrected | |
| broaden a point to its section | § 2 dated as a whole: refused, split (a clause names § 2 a)) | |
| omit a competing clause | § 3 given the general date while (3) dates it: contradicted, corrected to (3)'s | paragraph (3) holding no clause while the general clause excepts it: the exception is unread, refused |

Further controls cover:
- the verb broken over a line;
- an unplaceable "hatályba";
- an unread designator in a subject;
- an event ("de legkorábban"), and another document's publication;
- relative days across a line break, and a month's first day;
- a partial dating;
- a section range written with both designators;
- a set-aside sentence naming the carrier;
- the narrative past tense;
- a chapter named by number;
- the civil calendar's round trip and leap years.

**Mutants:** `tools/verify_mutants.py` 48/48 rejected (21 new for C1);
`tools/accept_mutants.py` 52/52 (2 new).

## Development data: three outcomes apart, and errors eliminated against introduced

`tools/a2c_outcomes.py`, frozen measure (`a2b_measure.py`, schema 3), against
the frozen A2b output on the same labels:

| Set | Accepted as proposed (precision) | Accepted after correction (precision) | Refused records | Incorrect accepted, A2b → step 2 | Errors eliminated | **Errors introduced** | Supported exact, A2b → step 2 |
| --- | --- | --- | ---: | --- | ---: | ---: | --- |
| A2b reserve (314 sections) | 246 (0.935) | 22 (1.0) | 208 | 47 → 16 | 31 | **0** | 232 → 243 |
| challenge (annotation-corrected) | 386 (0.9171) | 1 (1.0) | 180 | 37 → 32 | 5 | **0** | 315 → 316 |
| A2 reserve | 56 (1.0) | 0 | 45 | 0 → 0 | 0 | **0** | 55 → 55 |

Partial-commencement set (corrected scoring), A2b → step 2:
- organic: correct 70 → 76, **wrong accepted 8 → 1**, refused 5 → 6;
- synthetic: correct 35 → 38, **wrong accepted 7 → 0**, refused 9 → 13.

The remaining organic case (pc-24-a) was misdescribed here; see
*Corrections after review* below: its date and its operation are right, and
the disagreement is a labelling convention.

**The 47 held-out errors** (`tools/a2c_regress.py`): **31 of 45 critical
demonstrated prevented** (step 1: 6). **All 25 commencement cases** are
included: res-0041's six points corrected to their exact dates, the rest
refused or corrected. The 14 that remain are governing instrument 11 (step
3), operation 2 and quotation 1 (step 4). The two majors are res-0199-a
(item E) and res-0263-b.

**Supported exact lost against A2b on the reserve:** 7 (res-0096-a, res-0096-b, res-0096-c, res-0096-e, res-0096-f, res-0096-j, res-0281): res-0096 is the omnibus R/2016/KORM/379, whose 300-unit clause omits a "pontja" in the gazette text, so the designator guard refuses the instrument's dates; res-0281 is a "3–7 pontja" without its dot in TV/2022/55. Both are refusals over defective source text. Gained: 18 (res-0041-b, res-0041-c, res-0041-d, res-0041-e, res-0041-f, res-0041-g, res-0141-a, res-0160-a, res-0225-c, res-0225-d, res-0225-e, res-0297, res-0303-a, res-0303-d, res-0303-e, res-0303-f, res-0303-g, res-0303-h).

## Corpus

`tools/corpus_run.py`, results keyed by text file (see the reconciliation
below), 42,238 index rows and 377,898 records in every run:

| | A2b | Step 1 | Step 2 |
| --- | ---: | ---: | ---: |
| accepted | 323,123 | 321,073 | **306,073** |
| of which accepted after correction | | | 17,179 |
| newly refused against A2b | | 2,050 (address 1,583, carrier 470) | 20,096 (time 18,353, address 1,583, carrier 358) |
| newly accepted against A2b (a time the parser left unresolved, now established) | | 0 | 3,046 |
| accepted with another date than A2b's (corrections of A2b's accepted records) | | 0 | 14,133 |

Step 1 restated on the corrected tool: the same 2,050 newly refused (the
step-1 receipt's figures stand). Step 2 against step 1: 18,159 newly refused
(time 18,158), in 256 instruments.

**Corrections audited** against the text, one per instrument, seeded:
- 34 of 34 correct.
- Typical causes: a clause naming only a sibling point (§ 17 g), § 22
  a)–b)–d), § 46 a), § 31 k)–l), § 16 15.), so the carrier takes the general
  date; a range or subtitle covering a carrier the parser dated generally;
  a time the parser left unresolved.

**Newly refused, audited** (seeded sample of 40, step 1 → step 2):
- **35** lie in an instrument with a commencement sentence the verifier
  cannot read. Nearly every one is a slip in the gazette text: "276,",
  "66 és 67." (a missing dot), "a–g)", "c–f)" (a missing bracket), "§–a",
  ",,", "Etörvény", "amelléklete", "10. §. a), és b)".
- **4** are resolver refusals (an event, a split, an ambiguity).
- **1** has another cause.
- Under the conservative policy every date of such an instrument is
  refused.
- The refusals are concentrated: R/2016/KORM/379 alone accounts for 2,844,
  the top 10 instruments for about 49%, the top 50 for about 85%.
- The audits found and fixed, before this final run:
  - foreign-sentence over-guarding;
  - an exception without dashes read as an event;
  - a wrapped citation line read as a section heading;
  - two unambiguous printing slips (now read);
  - short names with a digit ("R7.").

**For review:**
- **The coverage cost.** About 4.6% of A2b's accepted records against step
  1, mostly from defective commencement text in a few hundred instruments.
- **A finer policy is possible.** Refuse only the carriers an unreadable
  sentence could name: those not covered by a more specific readable
  clause, and those whose numbers occur in its unread fragments. It would
  recover much of this, but it needs an argument that it cannot admit a
  wrong date. It is not adopted without review.

## Reconciling 323,123 against 323,124

**The A2b qualification receipt's 377,898 records and 323,123 accepted are
right. The step-1 receipt's baseline of 323,124 was wrong.**
- The instrument index holds 13 keys that name two texts each.
  - Most are the same decision published twice (the OVB decisions,
    H/2015/KORM/1078).
  - Three are distinct instruments: H/2017/KORM/1010 (I. 11. against II.
    1.), H/2025/KORM/1033 (II. 25. against II. 27.), and R/2026/EUM/1, where
    the minister for EU affairs' EUM 1/2026 and the minister of health's
    EüM 1/2026 fold to the same issuer code.
- `tools/corpus_run.py` kept its results by instrument key. For R/2026/EUM/1
  it stored one text's output (4 records, 2 accepted) for both index rows,
  in place of each text's own (1 record, 1 accepted; 4 records, 1 accepted):
  +3 records, +1 accepted.
- The tool now keys results by text file. Rerun on the frozen build, it
  gives 377,898 and 323,123, the qualification's figures. Step 1's corpus
  differential, rerun on the corrected tool, is restated below.
- **Assurance item I's uniqueness invariant fails on these 13 keys.** It is
  recorded for step 3.

## Fixtures carried to step 4

The 16 correct records that item S refused in the step-1 audit (its own
quotation tracking) are `test/regress/step4-quotation-collateral.json`, with
`tools/fixture_check.py`. They are refused now, conservatively. Step 4 must
accept them (`--require`).

## Corrections after review (2026-12-15)

**pc-24-a.** The record's operation is PRE_COMMENCEMENT_CHANGE, which is
right; it was not read for a replacement. The label gives the amending
decree's own commencement (2023-10-31 23:00); the record gives the target
provision's commencement (2023-11-01), which the A2 contract asks for. So the
organic partial set has **0 wrong dates** and **1 record scored incorrect on
a labelling convention**, not a parser or verifier error. It is recorded for
the label set's next revision.

**Transitions against A2b.** Record identities are stable across runs (keyed
by text file and record order; 377,898 matched in every diff):

| A2b | Step 2 | Records |
| --- | --- | ---: |
| accepted | accepted | 303,027 |
| accepted | refused | 20,096 |
| refused | accepted | 3,046 |
| refused | refused | 51,729 |

So 323,123 − 20,096 + 3,046 = 306,073, a net reduction of 17,050. The 3,046
newly accepted are all accepted after correction: 3,034 times the parser
left unresolved, 8 before promulgation, 4 conditional. They are audited as
their own stratum in the step-2b receipt.

**The 34-of-34 correction audit was too small** to bound the error rate
usefully (Wilson 95% upper bound about 10%). It is superseded by the 372-case
stratified blind audit in `a2c-step2b-correction-audit-2026-12-15.md`, which
found wrong corrections this audit missed.

**CI.** This commit's run (49516776789) and the follow-up 69e143e's
(49517995352) are recorded in the step-2b receipt.
