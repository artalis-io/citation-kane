# A2b held-out evaluation: failure inventory, 2026-12-15

Written after the first-result receipt (`a2b-heldout-2026-12-15.md`,
committed first). Every incorrect accepted result was read against the
gazette. **Nothing has been changed:** no implementation, no scoring rule,
no label.

**Reserve annotation errors found: none.** In each failure read, the label
agrees with the text.

## A2 against A2b on the same reserve

The frozen A2 (`a2-frozen-2026-12-15`) was run on the same reserve with the
same labels and runner, for comparison only
(`eval/reserve-a2b-results/2026-12-15-a2-comparison/`, read-only).

| Measure | A2 | A2b |
| --- | ---: | ---: |
| incorrect accepted (critical) | 54 (52) | 47 (45) |
| **wrong targets accepted** | **37** | **19** |
| wrong temporal expressions accepted | 26 | 25 |
| spurious accepted | 5 | 2 |
| selective risk | 0.180 | 0.166 |
| canonical exact, supported | 224 / 300 = 0.747 | 232 / 300 = 0.773 |
| atomic precision / recall | 0.828 / 0.756 | 0.847 / 0.791 |
| entirely correct sections | 260 / 314 | 267 / 314 |

**The acceptance kernel generalised in part.** It halved the wrong targets
and spurious edits A2 accepted on unseen text. It removed **none** of the
temporal errors: those are made by the recogniser's commencement reading,
and they reach the validator as well-formed evidence. That is the
review's claim 2 (truthful evidence), which the validator does not
establish (`a2b-formal-2026-12-15.md`). **A2b introduced none of the
incorrect acceptances below.** The frozen A2 accepts 46 of the 47 records
identically (same carrier, operation, targets, date and texts). The 47th,
0272, has the same wrong act in both; A2b's new chapter rule adds the
chapter to the record.

## The 47 incorrect accepted results, by cause

**Errors cluster by section.** A list item inherits its section's fault:
5 sections hold 33 of the 47.

| Cause | Results | Sections | Kind |
| --- | ---: | --- | --- |
| **A commencement clause naming one point of a section dates every point of it.** "A 6. § a) pontja 2017. április 1-jén", "a 92. § c) pontja 2022. november 30-án", "a 63. § b) pontja … 31. napon": the clause is matched at section level, and the whole section's points take its date | **20** | 0041 (6), 0096 (2), 0303 (7, one of them an event-dated gold edit), 0225 (5) | temporal: recogniser evidence |
| **Another act named inside the amended instrument's title.** "A … 2011. évi LXXXV. törvény végrehajtásáról szóló 343/2011. (XII. 29.) Korm. rendelet a) …" gives the law, not the decree; likewise "… 2011. évi CXIII. törvény egyes rendelkezéseinek végrehajtásáról szóló 290/2011. … rendelet" | **11** | 0249 (10), 0272 | target: act resolution |
| **A text deletion without the word "szövegrész"** ("8. § (2) bekezdésében az „…” szöveg", "8.2. alpontjában a „szerinti”") read as the repeal of the whole unit. In 0131 the unit is also an annex subtitle named by its title in the nominative ("„9. … SZAK” alcím 8. pont"), which the title rule does not cover | 5 | 0070, 0131 (4) | operation and target |
| **Other commencement readings:** "A rendelet 1–12. §-a …" taken for another act; a clause that lists its units after the verb ("2013. szeptember 1-jén lép hatályba … h) a 69. §"); "… de legkorábban 2025. április 1-jén lép hatályba", a condition read as a date; a date read from a quoted provision | 4 | 0141, 0160, 0283, 0176 | temporal: recogniser evidence |
| **Targets:** a paragraph given as its section (§ 11 for § 11 (5)); a sub-numbered annex point (3. for 3.7.); a list item's targets misassigned | 4 | 0016, 0257, 0225 (2) | target |
| **Spurious:** "megsemmisíti" in an electoral decree (the ballots are destroyed) taken as a court's annulment; a list item's target emitted twice | 2 | 0026, 0225 | spurious |
| **Operation:** word-level 'szövegrész helyett … szöveggel' with the formula in the parent's closing words read as REPLACE_TEXT, not PRE_COMMENCEMENT_CHANGE | 1 | 0220 | operation |
| **Texts:** a page footnote inside new wording; a re-enactment's text starting at the preceding subtitle's heading | 2 (major) | 0199, 0263 | text |

## Not exact but not accepted (refused 19, omitted 4, grouping 5)

The 19 refusals are explicit, by design:
- `no_target`: 13;
- `time_unresolved`: 5;
- `scope`: 1.

The 4 omissions and 5 grouping differences carry no wrong content.

## What this says

1. **The validator is necessary but not sufficient.** Its invariants
   reject edits whose evidence is missing or inconsistent. It cannot reject
   an edit whose evidence is present, local and well formed but read wrongly
   from the text. On unseen text, nearly every critical error that remains
   is of that kind.
2. **The temporal errors (24 of the 25) come from one stage:** the
   commencement reader's match of a clause to a carrier. A clause that names
   a narrower unit than the carrier is a structural fact the reader can
   record as evidence: the unit the clause names. An invariant can then
   require that the dated unit contain the carrier, or the carrier contain
   it. That turns claim 2 into a checkable property for time. **It is a
   design proposal, not a change.**
3. **The target errors** are narrower:
   - act resolution through a title chain ("… végrehajtásáról szóló …");
   - text deletions without "szövegrész";
   - a few address forms.

   An evidence-level invariant also exists here: **a quotation in the
   carrier that the edit does not consume** (an "az „…” szöveg" left over
   from a whole-unit repeal) **is unexplained evidence**.
4. **The figures depend on a few sections.** Five sections carry 33 of the
   47, so the effective number of independent failures is much smaller
   than 47, and the bounds are wide. A per-section measure would state the
   uncertainty better.

**No change is made and none is proposed here without review.** The
challenge suites are scored separately and reported apart.
