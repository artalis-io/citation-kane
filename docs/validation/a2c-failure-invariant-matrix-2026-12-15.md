# A2c failure-to-invariant matrix, 2026-12-15

Every one of the 47 incorrect results the frozen A2b accepted on its
held-out reserve (`a2b-heldout-2026-12-15.md`,
`a2b-heldout-errors-2026-12-15.md`), mapped to the A2c checks proposed in
`docs/design/a2c-evidence.md`. Each row was read against the gazette text.

The checks, by their design section:

| Code | Check |
| --- | --- |
| **C1** | hierarchical commencement coverage, with exceptions and ambiguity refusal (A2c.1) |
| **C2** | governing-instrument witness for nested titles (A2c.2) |
| **C3** | quotation accounting (A2c.3) |
| **C4** | operation consistency: the operative expression witnesses the operation (A2c.3) |
| **C5** | canonical address completeness: every designator in the operative phrase is in the target address or `within` (A2c.0, canonical addressing) |
| **C6** | date-clause evidence: the date token lies outside quotations, in the sentence that holds the operative verb (A2c.1) |

"Corrected" means the check would establish the right value; "refused"
means it would block acceptance. Both remove the error.

## The 47

| # | Gold record | Kind | Fault (read in the text) | Prevented by | Outcome under A2c |
| ---: | --- | --- | --- | --- | --- |
| 1–6 | res-0041-b … -g | date | "(2) A 6. § a) pontja 2017. április 1-jén lép hatályba" dated every point of § 6; b)–e) take the general 2017-01-01 | C1 | corrected |
| 7–8 | res-0096-h, -i | date | § 168 (2) a) is named by its own clause (2017-04-01); the section-level match took the clause naming "168. § (1) bekezdése, (2) bekezdés b) pontja" | C1 | corrected |
| 9–14 | res-0303-a, -d, -e, -f, -g, -h | date | "a 92. § c) pontja 2022. november 30-án": every point of § 92 took it; the rest take the general day after promulgation | C1 | corrected |
| 15 | res-0303-b | date, support | "a 92. § b) pontja … kormányhatározat … közzétételét követő napon": event-dated | C1 | refused (event) |
| 16–20 | res-0225-a, -c, -d, -e, -f | date (and two matching artefacts) | "a 63. § b) pontja … 31. napon" dated every point of § 63; the rest take "harmadik napon" (2024-12-23). The target differences of -a and -f are artefacts of the record matching: item f)'s range came as three records, item a) was refused | C1 | corrected (dates). Records: a) stays refused (its target is not read); f) is a grouping difference |
| 21 | res-0225-p6 (spurious) | spurious | the third record of item f)'s range, paired with no gold record by the matching | C1 | not an error once dated: a grouping difference |
| 22 | res-0141-a | date | "(2) A rendelet 1–12. §-a … 2012. április 1-jén": "A rendelet" taken for another act | C1 | corrected, if the selector grammar reads "A rendelet" as the instrument; otherwise refused (the general clause's exception cannot be resolved) |
| 23 | res-0160-a | date | "(2) 2013. szeptember 1-jén lép hatályba … h) a 69. § (1) bekezdése …": the units listed after the verb were not read | C1 | refused: the general clause names exceptions ("a (2)–(4) bekezdésben meghatározott kivétellel") that cannot all be resolved. Corrected if the selector grammar takes lists after the verb |
| 24 | res-0176-a | date | "11 . §" (a stray space) not segmented; the fallback read "2021. február 8-án" from text quoted inside § 10 | C6 (and C1) | refused: the date lies in a quotation. Corrected once the section label with a space is segmented |
| 25 | res-0283 | date, support | "… jogerőre emelkedését követő napon, de legkorábban 2025. április 1-jén": an event read as a date; the carrier lies in the "36–46. alcím" the clause names | C1 | refused (event; the subtitle selector covers the carrier) |
| 26–35 | res-0249-b … -l | target | "A … 2011. évi LXXXV. törvény végrehajtásáról szóló 343/2011. (XII. 29.) Korm. rendelet a) …": the law, named in the decree's title, was taken | C2 | corrected (the decree is the governing instrument) |
| 36 | res-0272 | target | "… 2011. évi CXIII. törvény egyes rendelkezéseinek végrehajtásáról szóló 290/2011. (XII. 22.) Korm. rendelet": the same | C2 | corrected |
| 37 | res-0070-h | operation | "8. § (2) bekezdésében az „… Igazgatóság” szöveg": a text deletion without "szövegrész" read as the repeal of the paragraph | C3 | refused: a quotation without a role under a whole-unit repeal. Corrected if C3 gives "az „X” szöveg" the deleted-text role |
| 38–40 | res-0131-a, -b, -c | operation, support | "„9. … SZAK” alcím 8. pont 8.2. alpontjában a „szerinti”": a deletion read as a repeal, in an annex subtitle named by its title | C3, C5 | refused |
| 41 | res-0131-d | support | the same division accepted as supported on the whole annex | C5 | refused (designators beyond the address) |
| 42 | res-0016-e | target | "11. § (5) bekezdésében": the target came as § 11 | C5 | refused (the paragraph designator is not in the target) |
| 43 | res-0257 | target | an annex point "3.7." given as "3." | C5 | refused |
| 44 | res-0026-p1 (spurious) | spurious | "megsemmisíti" in an electoral decree (the ballots are destroyed) taken as a court's annulment | C4 | refused: an annulment needs a court decision as its instrument and an act's provision as its object |
| 45 | res-0220-a | operation | "a „X” szövegrész helyett a „Y” szöveggel", the formula "lép hatályba" in the parent's closing words, read as REPLACE_TEXT | C4 | refused: REPLACE_TEXT needs the witness "helyébe … lép", and "helyett … szöveggel" witnesses a pre-commencement change. Corrected if C4 maps the witness to its operation |
| 46 | res-0263-b | text (major) | "126/A. §-a helyébe a következő rendelkezés, az azt megelőző alcím helyébe a következő alcím lép": one quotation holds the subtitle and the section, and the new text began at the heading | C3 (roles within a quotation) | partly: C3 requires the heading and the section as separate roles. Refused until a quotation can be split by role |
| 47 | res-0199-a | text (major) | a page footnote printed inside the new wording | none | **not prevented.** The footnote is inside the quotation, and no proposed check sees it. A residual for the extraction stage |

## Summary

Superseded by the reconciliation below (review of 2026-12-15): the first
summary's rows were not disjoint, and the review report's "9 remaining
prevented" should have read 10.

## Reconciliation (review of 2026-12-15)

Each of the 47 has exactly one **primary class**; other checks that also
bear on it are listed as overlaps. The executable form is
`test/regress/a2b-heldout-47.json`, checked by `tools/a2c_regress.py`
against the frozen measure (`a2b_measure.py`, schema 3).

| Primary class | Check | Cases | Critical | Major | Overlaps |
| --- | --- | ---: | ---: | ---: | --- |
| commencement | C1 | 25 | 25 | 0 | C6 on res-0176-a; record grouping on res-0225-a, -f and the spurious -p6 |
| governing instrument | C2 | 11 | 11 | 0 | none |
| quotation (deletion read as repeal) | C3 | 4 | 4 | 0 | C5 on res-0131-a, -b, -c |
| address completeness | C5 | 3 | 3 | 0 | none |
| operation | C4 | 2 | 2 | 0 | C1 on res-0220-a (its time follows its operation) |
| quotation split by role | C3 | 1 | 0 | 1 | none |
| extraction (footnote in new wording) | E (assurance plan, § 7a of the design) | 1 | 0 | 1 | none |
| **total** | | **47** | **45** | **2** | |

- **25 + 11 + 4 + 3 + 2 + 1 + 1 = 47.**
- **Predicted to be prevented by C1–C6:** 46. That is all 45 critical cases
  and one major, res-0263-b, by refusal.
- **res-0199-a** (major) is not reached by C1–C6. The extraction-anomaly
  check of the assurance plan (item E: a page footnote marker inside a
  quotation) is predicted to refuse it.
- **res-0225-a, -f and the spurious -p6:** item f)'s range "84. § (3)–(5)"
  came as three records, and the runner paired gold -a with one of them.
  With the right date, every atom of those records is in the gold, so the
  frozen measure counts a grouping difference. C1 alone removes all three.
  Gold -a (an annex point) stays refused.

**Predicted against demonstrated.** The matrix predicts. A prevention
counts as demonstrated only when `tools/a2c_regress.py` finds the case no
longer accepted incorrectly in a run of the A2c pipeline.
- Baseline, the frozen A2b output: 0 of 47 prevented.
- Each implementation step's receipt reports the count it demonstrates.
- **Step 1** (`a2c-step1-addresses-2026-12-15.md`): 6 of the 45 critical
  (C5).
- **Step 2** (`a2c-step2-commencement-2026-12-15.md`): 31 of the 45
  critical. Every commencement case is included.
  - res-0225-f and -p6 clear as grouping differences, as predicted.
  - res-0225-a is no longer an incorrect acceptance. Its gold annex point is
    still not produced, so the measure classes it as not exact.
  - Remaining: governing 11, operation 2, quotation 1.

## Collateral refusals: what must be measured

Corpus-wide, in the frozen A2b output (323,123 accepted edits):

| Check | Accepted edits it applies to | Risk |
| --- | ---: | --- |
| C1 | about 6,150: their section has a point or paragraph dated by its own clause (a text estimate) | an exception or list the selector grammar does not read refuses the whole section |
| C2 | 5,401: their carrier names a "törvény/rendelet … szóló N/YYYY." chain | a governing phrase the witness grammar does not parse is refused |
| C3 | 872 accepted repeals with a quotation in their carrier | many are legitimate (a quoted title naming the repealed unit, a quoted designation); each needs a role or is refused |
| C5 | not yet measured | over-strict designator matching refuses correct targets |

**Gate for every check:** collateral refusals measured on:
- the development gold;
- the A2 and A2b reserves, both development data now;
- the corpus differential, by section and instrument, with a stratified
  audit of the newly refused records.

## Beyond the 47: the challenge suites (not yet inventoried)

The pattern-selected challenge's 44 incorrect acceptances and the
partial-commencement set's 15 have not been read one by one.

By pattern, the partial-commencement errors fall to C1, and the
"listed units with a title" errors to C5 and C3.

**Tables and chapter insertions,** read before the design was fixed:
- **Seven of the table pattern's "wrong targets" are annotation errors.**
  Section chl-0021 carries a malformed gold address ("§ 97. § (14)"),
  recorded and scored apart in `a2b-challenge-2026-12-15.md`. Its other
  three records are a word-level pre-commencement change taken as
  REPLACE_TEXT and dated by promulgation: **C4** (its witness is
  "szöveggel lép hatályba", not "helyébe … lép") and C1.
- **Chapter insertions** are mostly a convention difference. The gold gives
  a range of chapters (IV/B–IV/D); the parser gives the first chapter and
  its sections. Where several chapters are inserted, the parser's record
  misses the later ones: **C3** (the quotation holds more chapter headings
  than the record has targets) and a format decision on chapter ranges.
  One unnumbered new chapter was accepted as supported; the label has it
  unsupported (**C5**: a structural unit with no address).

The rest of the challenge failures are read in the A2c implementation's
first inventory.
