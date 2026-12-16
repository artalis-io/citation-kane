# A2c.6 transformation integrity: design and impact assessment

Status: **proposed 2026-12-17, for review before implementation.** Stages 4 and 5 of A2c.5
were accepted as engineering milestones at signed 151043f, and A2c remains unqualified for
reconstruction.
- **Nothing here changes the pipeline.** The measurements below were made on preserved
  evidence and the stage-5 run.
- **Still on hold:** merge, A2c.2b, the qualification freeze and the fresh reserve.

**Evidence:**
- [the audit statistics](../validation/a2c6-audit-statistics-2026-12-17.md): denominators,
  weights, carrier completeness and the stage-5 correction;
- regression material: `test/regress/a2c6-transformation-integrity.json`;
- impact data, in the data directory under `eval/a2c6/impact/`:
  - `payload-joins.json`;
  - `semantics-signatures.json`;
  - `replacement-probe-*.json`.

## 1. Where A2c stands

| Area | Status |
| --- | --- |
| Source segmentation, ownership, strict identity, witness invalidation | Implemented, formally modelled, CI green |
| **Payload fidelity** | Open: about 1.2% of application-qualified records have a line-break join a rule must decide (§ 3) |
| **Exact operation semantics** | Open: target granularity, scope and operation are the largest error mechanisms |
| **Independent carrier completeness** | Open: about 1% of application-qualified records sit in incomplete carriers, and the atomicity unit is too small (§ 5) |
| Historical identity coverage | Open: the research track (§ 9) |

**The audited application population** is 97,353 of the 140,975 records.
- Record correctness: **95.0%**.
- Record-and-carrier correctness: **94.0%** (91.8–96.0%).
- So the critical rate is about **6%**, against the 2% threshold.
- The remaining **43,622 records (31%)**, in the guard-development instruments, have no
  unbiased estimate.

**Error budget of the frame**, from the representative sample's 59 record-or-carrier failures:

| Source | Records |
| --- | ---: |
| Scope (M1) | 13 |
| Payload joins (M4) | 12 |
| Insertion granularity (M2) | 7 |
| Subtitles (M3) | 7 |
| Incomplete carriers, the record itself right | 12 |
| Other mechanisms | 8 |

**A2c.6 targets the first five**, which make up 51 of the 59 failures.

## 2. Principles

1. **A payload is source data.** Every byte of a record's old or new text comes from the
   view, or from a declared join between view spans. Every join has a justification class,
   and a join no rule decides is refused, not guessed.
2. **Facts about an operation are established twice.** The kernel proposes; an independent
   reading of the same instruction confirms:
   - operation type;
   - complete target address;
   - target granularity;
   - payload boundaries;
   - insertion location.

   Disagreement refuses application. Neither reading sees the other's output.
3. **Obligations come from the source, not from the parser.** An independent inventory states
   what each instruction requires. Completeness is a correspondence between that inventory and
   the records, with multiplicity.
4. **The atomicity unit is the carrier's instruction, not the kernel's group.** Either every
   record of an instruction qualifies for application, or none does.
5. **Every known failure becomes a permanent adversarial fixture with a legitimate positive
   control**, as A2c.5 did for boundaries.

## 3. A. Payload fidelity

### What the corpus shows

`tools/payload_join_census.py` covers every line break inside a record's old or new text in
the stage-5 run. Today every one is rendered as a single space (`test/amend_dump.c`,
`text_field`).

| Break (left token / right token) | Application records | Accepted records | Today's space join is |
| --- | ---: | ---: | --- |
| `word` / `word` | 70,474 | 147,354 | right |
| `X-` / és, vagy, illetve… (suspended compound: "hit- és") | 191 | 409 | right |
| `X-` / `Y`, the corpus has "X-Y" unbroken and not "XY" (compound: "víziközmű-szolgáltató") | **728** | 1,427 | **wrong**: the hyphen stays and no space |
| `X-` / `Y`, the corpus has "XY" and not "X-Y" (hyphenation point: "szolgál- tatásról") | **11** | 40 | **wrong**: the hyphen goes and no space |
| `X-` / `Y`, neither or both forms attested | **502** | 1,060 | **undecidable from the corpus** |
| digit `-` / digit (an account or file number) | **28** | 53 | **wrong**: no space |
| `/` at the line end (an EU act number: "2007/575/ EK") | **15** | 33 | **wrong**: no space |
| `X-` otherwise (chemical names, "COVID-19-") | **7** | 10 | case by case |

**The gazette uses discretionary hyphenation as well as hard hyphens at line ends**
("szakkép- zettséggel", "csomago- lóeszköz"). So no single rule is right:
- dropping every line-end hyphen breaks the compounds;
- keeping every one breaks the hyphenation points.

The 6 stage-5 payload defects and the 12 representative M4 errors are all in the classes this
census marks wrong.

### Design

- **A1. The payload as spans plus joins.**
  - **Representation.** The kernel's text reference becomes a list of view spans and, between
    adjacent spans, a join with a reason:
    - `SPACE`: a word break;
    - `KEEP_HYPHEN`: a hard hyphen, identifier or lexicon-confirmed compound;
    - `DROP_HYPHEN`: a lexicon-confirmed hyphenation point;
    - `SUSPENDED`: a suspended compound, hyphen and space;
    - `NONE`: a path or number continued across a line;
    - `UNDECIDED`.
  - **Rendering.** It is a pure function of the view bytes and the joins.
  - **Recovery.** Every join is invertible: the rendered payload with its joins undone equals
    the view bytes of its spans, line ends included. This is the payload's analogue of the
    cik-view/2 byte conservation.
- **A2. The join rule.**
  - **Decided by the characters:**
    - digit-hyphen-digit gives `KEEP_HYPHEN`;
    - a hyphen before a coordinating word or comma gives `SUSPENDED`;
    - a slash between alphanumerics gives `NONE`.
  - **Decided by the lexicon:** otherwise, the corpus lexicon decides. Its two counts are the
    unbroken single-line forms "X-Y" and "XY", across all views and by exact token.
    - One form attested and the other not: that form's join.
    - Both or neither: `UNDECIDED`.
  - **The lexicon is data.** It is versioned and digested, and a record's verdict cites the
    lexicon digest, like a witness.
- **A3. Refusal.** A record with any `UNDECIDED` join is refused application under a new
  precondition, `Q_PRE_PAYLOAD_JOIN`.
- **A4. Structural headings inside a payload.** This is mechanism M3 and needs design § 4
  (S5). A payload covers exactly the unit or units its targets name.
  - A leading heading line, such as a subtitle's or chapter's title before the first unit
    label, is a separate structural unit.
  - It is either recorded as its own operation (a subtitle insertion) or refused. It is never
    folded into a section's text.
- **A5. Footnotes and editorial material.** The view already removes footnotes and furniture,
  with provenance (cik-view/2).
  - A payload may not span a removed interval except one of reason `ING_RM_HEADER` or
    `ING_RM_PAGE_NUMBER` (page furniture).
  - A footnote reference glued to a word ("kihirdetéséről1") is a removed byte with a reason,
    never payload.
- **A6. Whitespace and punctuation.** These are compared loosely only when matching identity
  (old text against the target), never in output.
  - **Quotation marks.** Payload boundaries are the quotation scanner's (`src/quote`) at the
    payload's own nesting level.
  - **Inner quotation marks** belong to the payload.
- **A7. The carriage-return differential, completed.**
  - **Done so far.** The 2026-12-16 differential ran the 312 CR issues in four variants
    through the baseline splitter, the segmenter and the parser.
  - **What remains is the current pipeline:**
    - ingest (the boundary verifier and views);
    - the kernel;
    - qualification under policy 2.
  - **Method.** `tools/cr_differential.py` gains a views mode. Each of the four variants goes
    through ingest → views → amend → witness → qualify.
  - **Comparison.** Every difference in partition, view bytes, record, payload join or
    verdict is listed, with nothing sampled.
  - **Gate:**
    - no record qualified on one variant with different payload bytes on another;
    - every difference explained by the recorded space repair.

## 4. B. Exact operation semantics

### What the corpus shows

`tools/semantics_signature_census.py` counts mechanical signatures in the stage-5 run.
They are candidates, not confirmed errors.

| Signature | Application records | Accepted records | Audited class |
| --- | ---: | ---: | --- |
| An INSERT targeted at a section whose new text opens with a point or paragraph label ("§ 6 ← 7a. fogyatékos gyermek: …") | **680** | 993 | M2 (rc-0011, rc-0465) |
| A new text opening with a heading before its section's label ("IX/A. FEJEZET HONVÉDELMI BÍRSÁG 63/A. § …") | **304** | 1,741 | M3 (rc-0262 and 4 held) |
| A whole-unit operation whose instruction names a part ("nyitó szövegrész", "mondata", "sora") | **108** | 281 | M1 (rc-0090, rc-0472) |

**The M2 signature is specific.** Every example read was a numbered definition point
inserted into a section and recorded at the section. Applied, it would replace or append to
the whole section.

### Design

**Independent establishment.**
- **The second reading is a separate grammar:** the operation verifier, in the style of the
  A2c.5 boundary verifier. It is built from the existing address grammar (`src/addr`) and
  the quotation scanner (`src/quote`), with its own instruction grammar, and shares no code
  path with the kernel's operation recogniser.
- **For each instruction it states:**
  - **S1, operation:** replace, re-enact, insert, repeal, replace or repeal a phrase,
    renumber, replace a title. Phrase-level operations ("szövegrész … helyébe", "szövegrész
    hatályát veszti") are distinct from unit-level ones.
  - **S2, target granularity and insertion location:**
    - an insertion's target is the unit its payload's leading label opens;
    - "7a." gives a point, "(1a)" a paragraph, "63/A. §" a section;
    - the location ("… pontja a következő 7a. ponttal egészül ki") must agree with that
      label.
  - **S3, scope:** where the instruction names a part of a unit (a sentence, the opening or
    closing words, a table row or column, a phrase), the record's target and operation are at
    that part. Otherwise the record is refused, never broadened.
  - **S4, the complete address:** every level of the instruction's location, with its
    distribution over lists ("7. § (3) és 8. § (1) bekezdésében").
  - **S5, payload boundaries:**
    - the payload is the quotation at the instruction's own nesting level;
    - its leading label sequence matches S2;
    - it contains exactly the units the targets name (§ 3 A4).
- **Agreement:** the record qualifies only if the kernel and the verifier agree on S1–S5
  exactly. Disagreement sets a new precondition, `Q_PRE_SEMANTICS`, with the disagreeing
  facts listed.

**Fixtures.**
- Each of the 16 stage-5 defects and each representative M1–M4 error becomes an adversarial
  case, which must be refused or repaired.
- Each gets a positive control of the same construction, which must keep qualifying. Examples:
  - the same "a következő 7a. ponttal egészül ki" with a correct point target;
  - a section insertion that does carry its own subtitle record.

**Later, the A3 consistency checks.** An experimental reconstruction (§ 11) adds an
independent oracle for S3 and S5:
- the old text must occur in the target's preceding version, exactly once where the
  instruction implies a single place;
- an insertion's label must not already exist.

They are not part of A2c.6's gate.

## 5. C. Independent carrier completeness

### What the evidence shows

**Two faults:**
- **The atomicity unit.** `ids.group` is narrower than an instruction. The kernel puts each
  phrase-replacement pair of a point in its own group, so `group_incomplete` cannot see a
  sibling group's state.
  - The recheck found no partial application in the sample: every rechecked carrier's groups
    were at one level.
  - But a carrier with one group held (a designation-only target in one pair) and another
    qualified would be applied in part.
- **Unrecognised edits.** With the carrier as the unit, incompleteness is:
  - 1.8% of the representative sample (18 records, 68 missing operations);
  - 1.4% of its policy-2 domain;
  - 1.1% of the recovered application population.

  Every case is an edit the parser never recognised, so no record-level check can see it.

| Mechanism (incomplete carriers: 18 representative, 12 stage 5) | Carriers |
| --- | ---: |
| G4: a subtitle inserted with its section | 9 |
| G2: one edit at a list of locations, not every location recorded | 8 |
| G5: a repeal list, items missing or mis-recorded | 5 |
| G3: the renumbering of existing text accompanying an insertion ("(1) bekezdés számozást kap") | 3 |
| G1: several edits in one point (qa-0120 stops after 8 of 21 pairs) | 3 |
| G6: other | 2 |

**A regular-expression inventory is not enough.** A probe of phrase-replacement pairs
(`tools/replacement_inventory_probe.py`) flags 37 application-qualified carriers. Most are
false positives: the payloads carry inner quotation marks ("legalább „megfelelő” …"), which
cut the pattern. One true candidate stands out (R/2020/NMHH/11 § 9 1., 20 pairs). So the
inventory has to use the nesting-aware quotation scanner and a real instruction grammar.

### Design

- **C1. The atomicity unit.**
  - **The unit.** It becomes the carrier's instruction: the smallest carrier unit
    (point/sub-point) that holds the instruction's verb phrase.
  - **Qualification.** A record qualifies for application only if every record of its
    instruction does.
  - **The fix itself.** This is a change to `group_incomplete`'s scope and is independent of
    the inventory.
  - **Expected collateral:** small. No case was observed in the audits, and the stage-1
    measurement will count the carriers whose groups differ in level.
- **C2. The inventory.**
  - **What it is.** An independent reader of each instruction produces its **obligations**,
    without access to the records.
  - **Each obligation is** (operation, unit address, old text or none, new text or none,
    multiplicity).
  - **The grammar:**
    - the location list, distributed: "X. § (1) és (3) bekezdésében";
    - phrase pairs ("„A” szövegrész helyébe a(z) „B” szöveg", with elided "szöveg");
    - phrase repeals ("„A” szövegrész(e) hatályát veszti", "… elhagyásra kerül");
    - unit replacements ("helyébe a következő rendelkezés lép");
    - insertions ("… a következő N. ponttal egészül ki");
    - renumbering ("számozása … -ra változik", "(1) bekezdés számozást kap");
    - repeal lists ("hatályát veszti: a) … b) …");
    - subtitles as units.
  - **Fail-closed.** Any clause the grammar cannot read makes the inventory `UNRESOLVED` for
    the instruction.
- **C3. Matching, multiplicity-aware.**
  - **Expansion.**
    - A record with N targets covers N obligations.
    - A range record covers the unit obligations of a range the instruction states.
    - One designation can carry several operations (a re-enactment and an insertion).
    - Several designations can share one payload.
  - **The question.** A complete matching is a bijection between the obligation multiset
    and the record-target multiset, each pair agreeing on operation, unit, old text and new
    text.
  - **Outcomes:**
    - an obligation unmatched: incomplete;
    - a record target unmatched: spurious;
    - either: the instruction is refused, as is an `UNRESOLVED` inventory.
  - **Reason bits.** They extend the existing group reason, `Q_GROUP_INCOMPLETE`, with
    `Q_GROUP_UNMATCHED` (spurious) and `Q_GROUP_UNRESOLVED`.
- **C4. The inventory's own faithfulness.** This cannot be proved; it is measured:
  - a blind audit of inventory obligations against the source, on a fresh sample of
    instructions stratified by construction;
  - the 30 incomplete and 45 complete-across-groups carriers of the regression material as
    fixed cases;
  - mutants of the grammar (one clause type dropped) that must turn known-complete carriers
    into refusals, never into acceptances.

## 6. D. The two boundary grammar defects

| Defect | Fix | Corpus differential |
| --- | --- | --- |
| R/2020/PTNM/1's own annex is an `other` region | An annex caption naming an instrument of the same issue ("1. melléklet az 1/2020. (X. 8.) PTNM rendelethez") belongs to that instrument when it follows that instrument's region with no other instrument between | **7 captions in 6 issues** are `other` regions today: 2013-073, 2015-103, 2017-194 (2), 2020-221, 2024-061, 2025-002. Every one is listed in the regression file and adjudicated before the change is accepted |
| The 2023 part heading ("fővárosi és vármegyei kormányhivatal …") ends R/2023/IM/18's region | The verifier's part-heading grammar gains the post-2023 "vármegye" forms | **10 heading lines in 8 issues** (2023–2025); every changed region listed and adjudicated |
| TV/2009/140–141's misplaced adoption footnote | None: a known limitation of line-range regions, recorded | — |

**The gate is the A2c.5 one:** every partition that changes is listed, the positive controls
are unchanged, and the regression suite passes.

## 7. Formal invariants (Lean, as in `formal/ingest` and `formal/qualify`)

| Invariant | Statement | Model |
| --- | --- | --- |
| **F1, payload conservation** | The rendered payload with its joins undone equals the view bytes of its spans. Every byte of the rendering is a view byte or a join's declared character | `formal/payload` (new) |
| **F2, join justification** | Each join's reason is consistent with its boundary characters and the lexicon entry (`KEEP_HYPHEN` only with a hyphen before the break, and so on). `UNDECIDED` anywhere implies the record is not application-qualified | `formal/payload` |
| **F3, correspondence** | The checker accepts an instruction iff a multiplicity-preserving bijection exists between the obligations and the expanded record targets, with every pair agreeing. Soundness and completeness of the matching against this relational specification | `formal/completeness` (new) |
| **F4, fail-closed** | `UNRESOLVED` inventory, unmatched obligation, unmatched target, or verifier disagreement each imply refusal | `formal/qualify` (extended) |
| **F5, atomicity** | The application-qualified set is a union of whole instructions | `formal/qualify` |
| **F6, granularity** | An insertion's target level equals its payload's leading label level | `formal/completeness` |
| **F7, no broadening** | A sub-unit scope in the verified facts implies the record's target is that sub-unit | `formal/completeness` |

**Executable correspondence and controls, as in stage 4:**
- **tables:** generated from the C, reaching every join reason, every obligation kind and
  every verdict level. This is the non-vacuity check;
- **differential:** a `lean --run` differential over 100,000 random cases;
- **mutants:** at least one per invariant, each a one-line change to the C that must fail a
  named theorem;
- **axioms:** none beyond `propext` and `Quot.sound`.

**Trust assumptions, stated in `formal/README.md`:**
- The models prove properties of the checker's logic, not that the inventory reads the
  instruction as the law means it. That is C4's measurement.
- The lexicon's counts are data.

## 8. Failure-to-invariant matrix

| Failure (evidence) | Records in evidence | Invariant | Mechanism | Outcome |
| --- | ---: | --- | --- | --- |
| Line-break join inside a compound or identifier (rc-0040, 0100, 0159, 0257, 0359, 0460; M4) | 6 + 12 | F1, F2 | A1–A3 | repaired where decided; refused if `UNDECIDED` |
| Insertion recorded at its container (rc-0011, 0465; M2) | 2 + 7 | F6 | S2 | refused unless kernel and verifier agree |
| Sentence insertion as a paragraph (rc-0472) | 1 | F6, F7 | S2, S3 | refused |
| Phrase scope broadened (rc-0090; M1) | 1 + 13 | F7 | S3 | refused |
| Text-part repeal as unit repeal (rc-0025) | 1 | F3, F7 | S1, C3 | refused |
| Subtitle heading inside new text (rc-0262; 4 held; M3; 9 G4 carriers) | 5 + 7 | F1, F6 | A4, S5, C2 (G4) | split into its own record, or refused |
| Several edits in a point, not all recorded (G1) | 3 carriers | F3 | C2, C3 | refused |
| One edit at a list of locations, not all recorded (G2) | 8 carriers | F3 | C2 (distributed locations) | refused |
| Renumbering of existing text not recorded (G3) | 3 carriers | F3 | C2 | refused |
| Repeal list items missing or mis-recorded (G5) | 5 carriers | F3, F7 | C2, S1 | refused |
| A carrier's groups at different levels | 0 observed | F5 | C1 | whole instruction held |
| Own annex outside its instrument (R/2020/PTNM/1) | 1 instrument | (A2c.5 ownership) | D | region repaired; the annex record then judged as usual |
| Unrecognised 2023 part heading (R/2023/IM/18) | 1 instrument | (A2c.5 partition) | D | region repaired |
| CR normalisation through the current pipeline | 312 issues | F1 | A7 | gate: no qualified payload differs |

## 9. Projected collateral impact

**The baseline** is stage 5's 140,975 application-qualified records. These are upper
bounds from the signature counts: each rule refuses at most what its signature finds, and a
record can hit several rules.

| Rule | Records refused (at most) | Records changed | Share of 140,975 |
| --- | ---: | ---: | ---: |
| A3, undecidable joins | 509 (502 ambiguous, 7 other) | — | 0.36% |
| A2, decided joins (compound, hyphenation point, identifier, EU number) | — | 782 repaired | 0.55% |
| S2, insertion granularity (M2 signature) | 680 | — | 0.48% |
| A4/S5, heading inside a payload (M3 signature) | 304 | some split into a subtitle record | 0.22% |
| S3, sub-unit scope (M1 signature) | 108 | — | 0.08% |
| C1, the instruction as the atomicity unit | small; measured in stage 1 | — | — |
| C2/C3, inventory: incomplete and spurious | about 1.0–1.4%, from the audits | — | ~1.2% |
| C2, inventory `UNRESOLVED` | **unknown**; the stage-1 gate below | — | — |
| D, boundary fixes | the 7 annex regions' and 8 issues' records only | some newly supported | < 0.05% |

**Net of overlap, the projected application population is about 136,000–138,000 records,
excluding inventory `UNRESOLVED` refusals.** That figure is the open risk.

**The inventory gate.** If its unresolved rate on application-qualified instructions exceeds
5%, the grammar is extended before the policy switch, not the threshold relaxed.

**Expected effect on correctness** (an upper bound, not a measurement):
- Among the representative frame's 59 record-or-carrier failures, the targeted classes are
  51.
- The scope and granularity verifiers refuse rather than repair.
- If the verifier and inventory catch the classes as designed, the frame's critical rate
  falls from about 6% towards 1–1.5%.

Only a fresh blind audit can establish that.

## 10. Audit after A2c.6

A fresh representative audit, designed before any reading:
- **Frame:** the whole application population, including the 1,007 guard-development
  instruments as their own stratum.
- **Outcomes:** record correctness and carrier completeness are both scored from the start,
  with all the carrier's records shown to adjudication.
- **Payload texts** are compared in full, not by their first and last eight words.
- **The A2c.6 refusals get their own stratum**, which shows whether each refusal was
  justified, as stage 5 did for holds.

## 11. Historical identity (research track) and experimental A3

**The catalogue.** The research of 2026-12-17
(`eval/catalogue/research-2026-12-17.md`) followed the restrictions:
- 100 listing-page requests;
- no downloads;
- NJT untouched;
- no contact.

| Target set | Keys | Records qualified (curve, set semantics) | Free official archive |
| --- | ---: | ---: | --- |
| Top 100 | 100 | 61,899 | 58 keys (34,289 records); 42 keys before 1998 (27,610) need a licence |
| 2010–2011 gap | 623 | 22,448 (23,308 touched) | all; signed issues |
| **Union** | **709** | **76,856** | |

- **The overlap is 14 keys**, worth 7,491 records.
- **The gap is 326 issues missing from the corpus:**
  - 2010 issues 1–177 and 183–204;
  - 2011 issues 1–127.
  - Those are 338 PDF entries, each with a signature container.
- **The corpus also lacks** 2009 issues 1–178 and 185–196.

**A pilot of 29 issues** would establish the method. It covers the 18 top-100 decrees from
1998–2009 and 11 gap issues. It waits on the publisher's terms, and a draft inquiry (English
and Hungarian) is in the research note for the user to review and send.

**These are projected figures** under the identity-recovery assumptions. Every catalogued
record still faces the error rates above.

**Experimental A3 reconstruction of the Mt.,** as suggested on acceptance:
- **When:** after A2c.6.
- **Status:** explicitly experimental, producing no authoritative output.
- **Its value:** its consistency checks give extraction an independent oracle (§ 4):
  - the replaced text must exist in the preceding version;
  - an inserted label must not already exist;
  - a repeal must find its unit.

## 12. Stages and gates

| Stage | Content | Gate |
| --- | --- | --- |
| 1 | C1 (atomicity unit), A1–A3 (spans, joins, lexicon), A7 (CR differential through the current pipeline), D (boundary fixes) | Collateral measured against § 9; CR gate; boundary differential adjudicated; regression suite |
| 2 | The operation verifier (S1–S5), A4–A6 | Every stage-5 and representative M1–M4 fixture refused or repaired; positive controls unchanged |
| 3 | The inventory and matching (C2, C3) | Unresolved rate ≤ 5%; every regression carrier judged right; mutants refused |
| 4 | Lean models F1–F7, CI | Tables, differential, mutants, axioms, as stage 4 of A2c.5 |
| 5 | Re-run and the fresh representative audit (§ 10) | Decision on qualification |

**Throughout:** signed commits, exact-commit CI, and no merge, A2c.2b, qualification freeze
or fresh reserve.
