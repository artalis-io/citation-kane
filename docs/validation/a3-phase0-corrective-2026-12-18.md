# A3 phase 0: scope-qualifier binding and script typography, 2026-12-18

The [A2c.6 independent audit](a2c6-independent-audit-2026-12-18.md) found two defect classes in
application-qualified records, independently at record and at instrument level:

- a scope qualifier ("nyitó/záró szövegrész") that belongs to the last of several listed
  locations was given to every location (records a6r-0232, 0608, 0973, 1265, 1486; instruments
  a6i-052, 067, 074, 133), and "bevezető rendelkezésében" was not read as the opening words
  (a6i-170);
- a superscript or subscript in a payload (m², m³, CO₂) became a plain digit followed by a
  space where the text layer broke the line (a6r-0482, 0494, 0659, 0821, 0827, 0903, 1013, 1359).

Phase 0 corrects exactly these two classes. The frozen snapshot (66fd684, binary identical at
9b45c4a) is the experimental control and is untouched. Measured on 2026-12-18 on macOS arm64
(Apple clang; gcc-14 build checked). No formal model covers the files changed (§ 6); Lean and
CBMC were not run.

## 1. The binding rule (src/amend/amend.c, amend.h)

**Grammar.** A location in an amending instruction is a designation followed by a case-marked
head. In a list each conjunct ends in its own marked head:

- „2. § (7) **bekezdésében**" — the head "bekezdés" carries the locative: the whole unit;
- „17. § (2) bekezdés **záró szövegrészében**" — the head is unmarked (nominative, or the genitive
  „bekezdés**ének**", a possessor) and the locative sits on the qualifier: the qualifier's region
  of that designation.

A nominative designation cannot stand alone as a location; it is the possessor of what follows.
So a qualifier binds exactly the designation whose unmarked head immediately precedes it, never
a designation that has already closed its conjunct with a marked head.

**Shared heads.** Labels coordinated under one head share that head and what it carries: „(2) és
(3) bekezdés nyitó szövegrészében" is the opening words of both paragraphs; „20. § (1) bekezdés
a) és b) pontjában" is both whole points; „5. § (1)–(3) és (6) bekezdésében" is all four. This is
the head-sharing of Hungarian coordination (one head noun, several labels). It is accepted
because the labels between are only labels, coordinators, punctuation and articles: there is no
second head to which the qualifier could attach instead.

**Refused, never guessed (scope `AM_SCOPE_UNBOUND`, refusal "scope", reason in `scope_binding`).**

| Reason | When |
| --- | --- |
| `repeated_head` | „(2) bekezdés és (3) bekezdés nyitó …": each label has its own unmarked head. Grammatically possible as a shared possessor, but not the drafting form (Jszr. § 47 shares the head, not the words); conservative choice |
| `unknown` | a qualifier the table does not hold: „nyitó mondata", „bevezető mondat", „záró rendelkezés", „<word> szövegrészében" |
| `unread` | a word the reader does not know between a designation and scope words („(1) bekezdés szerinti …") |
| `no_anchor` | a listed designation not found in the text in order (e.g. „5. és 6. § nyitó …"), with scope words present |
| `sentences` | sentence words („második mondatában") for more than one listed designation (sentence_refs reads the instruction's) |

**The table.** OPENING: nyitó szövegrész, bevezető szövegrész, felvezető szövegrész, bevezető
rendelkezés (a6i-170; elsewhere the words name a chapter, „bevezető rendelkezések", and are read as
a scope only directly after a designation's head); CLOSING: záró szövegrész; TITLE: címében, címéből. Sentence words bind
like a qualifier: the designations they do not name get no sentences.

**Implementation.** `assign_scopes` locates each listed target's last label in the citation text
in order (`anchor_of`), reads the words up to the next listed designation (`read_tail`: neutral
labels and coordinators, unmarked or genitive heads, case-marked heads, table qualifiers,
sentence words, unknown qualifiers, other words) and resolves from the last conjunct backwards
(`bind_list`). Lists with no scope words after any designation keep every target the whole
unit, as before. A single target whose label cannot be located keeps the earlier reading (the
words after its citation). The pair loop of REPLACE_TEXT / REPEAL_TEXT no longer moves the pair's
frame past a scope word („5. § (1) bekezdés záró szövegrészében, valamint 6. § (2) bekezdésében az
„X” szövegrész …" now designates both), while a bare „szövegrész" whose quotation was not read
still ends the frame as before. REPLACE_TEXT, REPEAL_TEXT and REPEAL use the same binding.

**Provenance.** The bound scope is in cik-record/1 (and so cik-record/3) through the target's
scope, so a changed binding invalidates the record's witness. `amend-dump` prints
`"scope":"unbound"` and `"scope_binding"` (own, shared, or the refusal reason) whenever scope words
were read.

## 2. The typography rule (src/payload/typography.c, typography.h)

**What the text layer holds.** `pdftotext -raw` keeps a raised or lowered digit as a plain digit and
ends the line after it, because the next glyph is back on the baseline: „4,0 m²/m²," is
`m2\n/m2\n,`; „CO₂-kibocsátásának" is `CO2\n-kibocsátásának`. A digit that stays on its line
(`m2 nettó`) is printed plain.

**Evidence (word boxes of the issue PDFs, `pdftotext -bbox`, seeded samples).**

| Text layer | Located | Printed |
| --- | ---: | --- |
| letters+digit, line break, then `, . / - ; : )` (m2, m3, CO2, cm/mm/km/dm/Nm + 2/3) | 238 | 238 script, no space before the mark |
| m2, line break, then any byte (80 sampled) | 76 | 73 superscript, 3 plain (a printed line's end or a form field) |
| m2 on its line, then a letter (pages sampled) | 8 | 7 pages plain only, 1 mixed |
| CO2, SO2, SF6, CH4 before a mark; m2 before a mark | 38; 12 | all lowered (subscript); all raised |

**The rule (`cik-typography/1`).** A *script site* is a token ending in ASCII letters and one or
two digits, followed in the view by a whitespace run holding a line break. With the table
(m2, m3, cm2, cm3, mm2, mm3, dm2, dm3, km2, Nm3 superscript; CO2, SO2, NO2, SF6, CH4, NH3, NF3, SO3
subscript):

- next byte a mark that never opens a printed line (`, . ; : ) / - ! ?` or a closing quotation
  mark) and the token in the table: **established**; the digits render as ²/³ or ₂/₃…, the break
  as nothing;
- next byte a letter, digit or other, token in the table: **undecided** (the digit's form and the
  space are not established);
- next byte such a mark, token not in the table: **undecided** (a script the table cannot name);
- a token not in the table followed by a letter: no site, a word break as before;
- an established site whose field goes on in another span (text removed between): undecided.

An undecided site makes the record's payload ambiguous: `Q_PRE_PAYLOAD_JOIN`, held below
application. The payload joins and their rendering (src/payload/payload.c, formal/payload) are
unchanged: the typography module renders the same tokens and joins and only substitutes the
digits and drops the break at an established site; without one its rendering is payload.c's byte
for byte (tested).

**Provenance.** `cik_ty_bind` binds the table version and every site (offsets, kind, entry,
glued) into cik-record/3 for every record with a site; a record without sites keeps its digest.
`amend-dump` lists the sites per field (`"typography"`, `"scripts": [at, right, kind, entry]`).

## 3. Fixtures and mutation controls

**Binding (test/test_amend.c, `test_phase0_binding`): 24 fixtures.** Positive controls (18): the
audit cases' forms (a6r-0232 distributed, a6r-0973 grouped then section, a6r-1486 range then
opening, a6r-1265 illetve + section opening), nested points with a plain locative and with a
shared qualifier, differently qualified consecutive designations, labels under one head, a
qualifier first and a locative after, the genitive with bevezető rendelkezés (a6i-170), felvezető
szövegrész, REPEAL_TEXT, sentence words of one designation, no scope words, one designation, a
section range („4–6. § nyitó …, 7. §-ában") , „194. § rendelkezései" (a head, not a qualifier),
and a bare „szövegrész" pair whose quotation was not read keeping its own designations. Negative
controls (6, refused): repeated head, a qualifier outside the table, an unknown adjective with
szövegrész, two sets of sentence words, an unlocated designation, an unread word before scope
words.

**Typography (test/test_integrity.c, `test_typography`): 16 fixtures plus span and identity
checks.** Positive (8): m²/m², m²/ m², m³/h, CO₂-, m²-t, cm³., km² before a closing quotation mark,
SF₆; unchanged (4): a digit on its line, a non-table token before a word, digits only, three digits;
negative (refused, 5): a table token before a letter (a6r-0821), at the field's end before a word,
an unknown script before a mark, CH4 before a word, an established site followed by a span
boundary.

**Mutants (how the tests fail when the rule is disabled or inverted).** Each mutant is a one-line
source edit applied to a temporary copy of the tree, which is rebuilt and must fail its test;
both tools run in `make check`.

- `tools/amend_mutants.py`: 16 binding mutants against `test_amend` — the rule disabled (no
  scope; scope words read before the anchor), the defect restored (scope over every listed unit),
  the rule inverted (the previous designation's scope), sharing removed (labels under one head
  not shared), each refusal turned into a guess (repeated head shared; unknown qualifier, unread
  words and unlocated designations read as the unit; two sentence sets accepted), genitive heads
  ending their conjunct, sentences of every listed unit, bevezető rendelkezés removed, the scope
  word ending the pair frame, an unread pair keeping its frame, a range's first label not located,
  "rendelkezései" read as a qualifier. The two earlier scope mutants were rewritten for the new
  code. Result: 55/55 rejected (and 4/4 overflow mutants).
- `tools/typography_mutants.py` (new): plain digits rendered; space kept after a script; a letter
  after a table token accepted; an unknown script before a mark ignored; superscript and
  subscript swapped; a span boundary accepted; sites not bound into the record; undecided sites
  not ambiguous. Result: 8/8 rejected.

## 4. Regression classes (tools/a2c6_regress.py, test/regress/)

New file `test/regress/a3-phase0-corrective.json` and two classes:

- `phase0_scope_binding` (36 records): every record of the audited list instructions (the five
  a6r instructions and a6i-052, 067, 074, 133, 170) must have the scope its own designation
  carries, or be refused unbound; another scope fails at any level;
- `phase0_typography` (8 records): the seven rendered cases must contain the printed wording
  („4,0 m²/m²,", „CO₂-kibocsátásának", „100 m³/h", …) and none of „m2 ", „m3 ", „CO2 ", or be
  held; a6r-0821 must be held by payload_join on an undecided site.

Run with the corrected binary and the regenerated witnesses (`--strict 3`, exit 0;
`eval/a3/phase0/regress.json`):

| Class | Frozen (a2c6/final/regress.json) | Phase 0 |
| --- | --- | --- |
| critical_defects | 19/19 | 19/19 |
| incomplete_carriers | 30/30 | 30/30 (rc-0056 completed, below) |
| complete_across_groups | 44/44 | 44/44 |
| payload_provenance | 2/2 | 2/2 |
| retrospective_policy3 | 14/14 | 14/14 |
| known_collateral_policy3 (informational) | 0/24 | 0/24 |
| phase0_scope_binding | 11/36 (frozen binary, no witnesses) | 36/36 |
| phase0_typography | 0/8 (frozen binary, no witnesses) | 8/8 |

**One intended change in an existing class.** `incomplete_carriers` rc-0056 (R/2018/AM/35 § 33 a)):
its missing record (4. § (1), opening words) is now produced because the scope word no longer
ends the pair frame, so the instruction is complete and its records are no longer held for
incompleteness. The case records this (`completed_by`, with the reason), and the tool passes it
only when the named target is present with that scope.

## 5. Corpus differential

**Inputs: exactly the frozen snapshot's.** The views and index of `eval/a2c6/devq/views`, the
lexicon `devq/lexicon.txt` (sha256 9c19f4f1…), every issue's repair map (`corpus_run.py --policy 3`
passes them), the partitions `devq/ingest/partitions.jsonl`. The witnesses were re-issued with
`tools/identity_witness.py --v2` from the new run without witnesses (as for the frozen run): a
corrected record has a new digest, so the frozen witnesses cannot qualify it; the re-issued
`partitions.txt` and `index.sha256` are byte-identical to `final/witness`'s. Binary
`eval/a3/phase0/amend-dump` sha256 5fc69f7b…; a rebuild at dd749cd differs only in its Mach-O UUID
and produces byte-identical output on 153 sampled views. Output: `eval/a3/phase0/run` (summary
`summary.json`, differential `differential.json`, every changed record `differential-records.jsonl`).

| | Frozen | Phase 0 |
| --- | ---: | ---: |
| Records | 378,018 | 379,764 |
| Accepted | 299,612 | 300,920 |
| Qualified for application | 124,117 | 124,107 |
| Identity verified | 22,097 | 22,626 |

**Every changed record, by mechanism** (`tools/a3_phase0_differential.py`; a record changes when
its level, support, scope, sentences or a text field changes, or it exists in one run only):

| Mechanism | Records | Of which left application | Entered application |
| --- | ---: | ---: | ---: |
| scope_binding (scope changed, or refused unbound) | 2,645 | 92 (all held by the semantics reading, § 7) | 0 |
| pair_frame (designations before a scope word now read; lists over 8 keep a different first eight) | 4,340 | 0 | 81 |
| sentence_binding | 162 | 0 | 0 |
| typography_rendered (m², m³, CO₂ … rendered) | 455 | 27 (an undecided site elsewhere in the record) | 0 |
| typography_held (undecided site) | 66 | 66 | 0 |
| instruction_atomicity (a sibling changed by the above) | 188 | 47 | 141 |
| **unexplained** | **0** | | |
| Total | 7,856 | 232 | 222 |

The 141 records entering application through atomicity are correct records whose instruction
was held for a sibling's missing record or wrong scope and is now complete; the 81 pair-frame
records are designations the frozen run lost. A seeded spot check of 11 of these 222 and of all
9 application records whose scope changed while staying applied found every one right (e.g.
R/2020/AM/46 § 25: § 5 (1) and (3) had the opening-words scope of § 8 (1); now whole paragraphs).
A spot check of the rendered payloads (175 application records; m² 365 sites, m³ 52, Nm³ 14, CO₂ 9,
SF₆ 8, km² 5): 15 rendered sites in 10 seeded records read as the print's unit or formula. In the whole run, 8,395 targets are bound
`own` and 624 `shared`; 1,148 are refused unbound (no_anchor 411, unread 672, unknown 34,
sentences 27, repeated_head 4); the binding newly refused 94 records (39 structurally
verified, 55 identity verified, none qualified for application). Records with
script sites: 397 established only (175 applied), 238 with an undecided site (none applied).

**Investigated during the differential, and fixed in dd749cd:** written ranges („4–6. § nyitó
…", „3–12. pontjában") were refused for an unlocated anchor, and „194. § rendelkezései helyébe"
was refused as an unknown qualifier. A first version of the pair-frame change also extended the
frame across a bare „szövegrész" whose quotation was not read (TV/2012/31 § 28 6.); it now
applies only to a scope word.

## 6. Formal models

No file in any `formal/*/source-map.json` changed: `src/amend/amend.c`, `amend.h`,
`src/payload/typography.c/.h`, `test/amend_dump.c` and the Makefile are outside every map; `src/payload/payload.c`,
`src/qualify/qualify3.c`, `src/accept/accept.c` and `src/integrity/semantics.c` are unchanged.
`tools/formal.py --review` was therefore not needed and no formal job was run. The new rules
have no model.

## 7. Limits and open issues

- **Correct records held by the independent semantics reading.** The S3 reading of
  src/integrity/semantics.c (formal/completeness) reads the scope words of the whole clause, so a
  correctly unscoped location in a list with a qualifier elsewhere fails `Q_PRE_SEMANTICS`, and
  atomicity holds its instruction: 92 records that were applied with the wrong scope are now held,
  not applied with the right one (the audit cases a6r-0232, 0608, 0973, 1265, 1486 and a6i-052,
  067, 074, 133 among them; a6i-170 is applied with the opening-words scope). Changing the
  semantics reading is outside phase 0 and needs its model reviewed.
- **Designations the scanner does not return.** „… nyitó szövegrészében és (2) bekezdés záró
  szövegrészében" (a bare paragraph after a qualifier, 132 occurrences in the views) has no
  citation for (2): its record is missing, as before (the inventory holds the instruction).
- **More than eight designations.** `AM_TARGETS_MAX` (8) truncates long lists, before and after;
  the pair-frame change shifts which eight are kept in such lists (most of the 4,340 pair-frame
  changes). Those instructions remain incomplete and are held by the inventory.
- **A single designation whose label is not located** keeps the earlier reading (the first scope
  words after its citation).
- **Typography.** The table holds 18 tokens; a script outside it before a mark, and every table
  token before a letter, is refused, not rendered (238 records with an undecided site, 66 of them
  newly held from application). A plain digit printed at a line's end before a closing mark would
  be rendered as a script (none found in 238 located sites). Footnote and other superscripts on
  tokens outside the table before a letter are not detected (as before). No formal model covers
  the typography module or the binding.
- The `incomplete_carriers` case rc-0056 is now complete (above): its expectation was extended
  with a recorded reason, not relaxed.

## 8. Checks (macOS arm64)

Before each commit (f5bc0ef, 375a635, dd749cd and the receipt commit), on the tree of that commit:

| Check | Result |
| --- | --- |
| `make check` (incl. amend_mutants 53/53 → 55/55, typography_mutants 8/8) | pass |
| `make lint` (clang-format 22.1.8) | pass |
| `make abi-check` (abi-2.json, 127 layouts; exports) | pass |
| `make abbrev-check` | pass |
| `make CC=gcc-14 BUILD=build/gcc14` | pass |
| `tools/a2c6_regress.py --strict 3` with the phase 0 witnesses | pass (above) |

Not run: sanitizers, fuzzing, formal jobs (no source-mapped file changed), CI (not pushed).
