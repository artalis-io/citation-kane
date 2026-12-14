# A0 receipt: annotation qualification of the amending-provision gold set

Date: 2026-12-14. Branch `feat/v2-design`. Direction of 2026-12-14 (points
1–5 and 7). This receipt completes the qualification of the gold set
frozen as the candidate baseline in
[a0-gold-frozen-2026-12-14.md](a0-gold-frozen-2026-12-14.md).

**The original freeze is preserved:**
- tag `gold-a0-frozen-2026-12-14`, signed commit `f011bb5`;
- its receipt and agreement measurements stand unchanged.

Every correction since is a separate signed commit:

| Commit | Change |
| --- | --- |
| `934cd01` | A2 reserve frozen ([a2-reserve-2026-12-14.md](a2-reserve-2026-12-14.md)) |
| `5c6deba` | `source_operation_id`; a `support` class on every line |
| `d39bb06` | two corrections found by the bidirectional comparison |
| `97e2aa2` | open item 7 closed: Abtv. § 45 and the court decisions' dates |
| `d77371f` | three text representations; repair maps; matching rule M1 |
| this commit | print differences marked; this receipt |

## 1. Bidirectional comparison of the two passes

- **Method:** the blind second pass was put through the same convention
  rules as the gold:
  - replacements and repeals expand into one atomic edit per unit;
  - consecutive new units form a range;
  - every new unit is a target;
  - addresses take the segmenter's canonical form;
  - named subdivisions go in `within`.

  It was then compared with the gold **in both directions** on the 124
  sampled packets: gold-only edits, second-pass-only edits, and every
  field of matched edits (old and new text, opening, closing, `after`,
  `within`, `stated_result`, `source_annex`, `sentences`, commencement,
  execution).
- **Result before correction:** 0 amending disagreements, 2 gold-only, 2
  second-pass-only, 1 field difference.
  - **Two were gold errors, now corrected:**
    - `gen-rank-163`: the inserted § 375/B was missing as a target;
    - `gen-rank-076-c`: a replacement in a subtitle's title lacked its
      `within`.
  - **One is explained:** in `gen-rank-071-b` the second pass wrote an
    annex point as `3. 1.`, and the segmenter's canonical address is
    `melleklet:21 3. 3.1.`, which the gold has.
- **Result after correction:** no unexplained discrepancy in either
  direction. The original measurement (152/152 matched edits agreeing,
  8 convention differences) stands in the freeze receipt.

## 2. Convention fields

- **`source_operation_id`:** atomic edits expanded from one legislative
  instruction share it. 10 instructions are expanded so.
- **`support`:** one class per line, chosen from `supported`,
  `unsupported_target` (with its reason in `unsupported`),
  `unresolved_temporal`, `ambiguous` and `non_amending`. Parser output
  will add `unrecognized`.

  | Class | Lines |
  | --- | ---: |
  | supported | 572 |
  | unsupported_target | 21 (10 carried by the amending instrument's own annex, 6 titles, 4 tables, 1 annex division) |
  | unresolved_temporal | 4 (conditional commencements) |
  | ambiguous | 0 |
  | non_amending | 66 |

  Unsupported and unresolved records are positives. They are never
  scored as negatives and never dropped from coverage.
- **No record remains marked `doubt`.**

## 3. Commencement and execution dates

- **The packet builder was repaired.** It used to take the last 12
  clauses, annex tables included. It now takes every commencement clause
  of the body, quoted wording excluded.
- **Every dated edit was checked independently** against its
  instrument. The drafter's mechanical commencement reader computed a
  date for each edit from the amending act's text, and every disagreement
  was read in the act:
  - 531 dates agree.
  - 16 differ, and **in all 16 the gold is right**. The reader misses:
    - paragraph-level clauses ("a 8. § (4) és (8) bekezdése");
    - "és" lists of sections ("a 86. és 87. §");
    - section lists ("Az 1., 3., 12. és 17. §");
    - a shared noun ("a 6–8. és a 10–11. alcím");
    - "ötödik hónap 1. napján".
  - **47 pre-commencement changes** take the Labour Code's commencement
    as amended: 2012-07-01, or 2013-01-01 for §§ 53, 115–131, 133 and
    148–152, which TV/2012/86 § 85 (47) moved. All 47 agree.
  - **3 court decisions** are dated by § 4 below.
- **Execution equals commencement** on every record (Jat. § 12).

## 4. The Constitutional Court decisions (open item 7)

Abtv. § 45 was read from its promulgated text (MK 2011/136), and every
later version was checked.

- **§ 45 (1)** is the rule: the day after publication.
  - Original text: in force 2012-01-01 to 2022-03-20.
  - As amended by 2022. évi I. törvény § 35: in force 2022-03-21 to
    2025-12-31. Publication now means the Magyar Közlöny or the
    Alkotmánybíróság Határozatai, whichever comes first.
  - As amended by 2025. évi CXI. törvény § 9: from 2026-01-01.
- **§ 45 (4)** lets the Court depart from the rule.

The amendment finder **missed** the 2022 change. It was found by reading
the amending act.

| Decision | Published | Effect | Basis | Kind | Exceptional effect |
| --- | --- | --- | --- | --- | --- |
| 17/2014 AB | MK 2014/76, 2014-05-30 | 2014-05-31 | statutory, original § 45 (1) | annulment of words in force | none; the surviving text is stated |
| 22/2023 AB | MK 2023/141, 2023-10-04 | 2023-10-05 | statutory, § 45 (1) as of 2022 | annulment of words in force | no application in the pending case or any pending case (point 2) |
| 1/2025 AB | MK 2025/19, 2025-02-27 | 2025-02-28 | stated in operative point 4 | annulment of words in force | none |
| 8/2023 AB (court event) | MK 2023/88, 2023-06-20 | none: no text ceases | — | a finding on a provision already repealed | application ban (§ 45 (2), (4)) |

**22/2023 AB:**
- **Journal issue not found.** The Alkotmánybíróság Határozatai issue
  carrying it was not located; issue 2023/20, of 2023-11-07, does not
  carry it.
- **The date does not depend on it.** The decision's designation "(X. 4.)"
  is its publication date and equals the Magyar Közlöny's. The journal
  dates decisions by the same designation: its 2023/17 issue, of
  2023-08-07, carries 19/2023 (VIII. 7.). So it cannot have published the
  decision earlier, and the effect date is the same under either reading.
- **Recorded in full.** Each record's `temporal_basis` holds this
  derivation.

## 5. Extraction and quotation integrity

**Three representations.** `source_text` (`mk/text-source`) is immutable,
read-only and covers 3,206 issues. `repaired_text` (`mk/text-raw`) is the
source plus inserted spaces. A repair map per issue records each space in
source offsets: 2,775 maps and 490,519 spaces. `mk_text.py --verify`
gives **0 failures**. `match_text` is the repaired text plus rule M1 only
(design § 5): an old text opening with a space before `,` `.` `;` `:` is
matched without it, and only where the result is unique in the addressed
target.

**Quoted texts, 771:**

| Class | Texts |
| --- | ---: |
| exact verbatim in the repaired text | 763 |
| verbatim; will need M1 to apply (an old text opening „ , …) | 4 |
| verbatim to the repaired text, but the print differs (`print_differs`: "abekövetkező" for "a bekövetkező", "amunkáltató amunkaviszony" for "a munkáltató a munkaviszony") | 2 |
| not verbatim, a deliberate exception (`not_verbatim`: a page footnote left out; a quotation split at an inserted paragraph) | 2 |

**Visual comparison with the printed PDFs.** 14 records were rendered
from the gazette PDFs: 17 page crops, located by word coordinates and the
quotation marks. They were compared with the record by reading the image.

| Stratum | Records | Result |
| --- | --- | --- |
| quotation boundaries | gen-rank-012-d, 053-b, 036-e | match |
| diacritics (2012, substituted fonts) | mt-0015, gen-rank-073-b | match |
| punctuation (dashes, §, %) | gen-rank-023-d, mt-0049 | match |
| repaired spacing | gen-rank-073-a, mt-0041 | match, except the residue in 073-a, now recorded in `print_differs` |
| quotations opening with punctuation | mt-0323, gen-rank-024-d | match; the space after the opening mark is printed |
| page breaks | mt-0049, mt-0129, gen-rank-119-b | match; running headers and footnotes are outside the quotation |
| the two exceptions | mt-0129, gen-rank-119-b | the reasons are accurate |
| random | mt-0175 | match |

The first rendering of `gen-rank-012-d` landed on item c), which starts
alike. The locator now matches the quotation marks too. The record itself
was right.

## 6. Reserve

See [a2-reserve-2026-12-14.md](a2-reserve-2026-12-14.md).
- 74 sections, frozen with hashes.
- 4 instruments carry development records and 1 is a development target.
- A 68-section instrument-disjoint subset.

## 7. What the gold set is now

`test/gold/amendments.jsonl`: 663 lines (597 edits, 66 negatives), 0
doubts, every line classified. `test/gold/court-events.jsonl`: 1 event.
`make amend-gold-check` passes.

**Limits:**
- **One pass for three quarters.** Three quarters of the packets rest on
  one labelling pass, plus the drafts, the mechanical checks and the
  independent date check.
- **A small visual sample.** The visual comparison covered 14 records.
- **Extraction residue.** The 2 print differences remain until the
  extraction improves.
- **Unsupported constructs** (tables, titles, annex divisions, annex-carried
  edits) wait for the segmenter.

## Addendum: review of 2026-12-14, A0 closed

**Decision.** The reviewer closed A0 as **qualified with documented
limitations**. The original freeze, the qualification corrections and
the receipts are preserved.

**Correction to § 4.** The finder did not miss the amending act.
2022. évi I. törvény was among its hits for the Abtv., because it also
re-enacts Abtv. § 44 (1). It missed a second **sentence** in that act,
§ 35's amendment of § 45 (1). Recall is measured per instrument, so this
was not a discovery miss, but it hid a provision-level amendment.
- **Root cause:** the finder's subject rule skipped an amending sentence
  when another instrument was cited within the 400 bytes before it, and
  it counted citations **inside quotation marks**. § 34's quoted new
  wording cites the Alaptörvény, so § 35's "Az Abtv. 45. § (1)
  bekezdésében …" was taken to belong to another act's context.
- **Fix:** citations inside quotation marks no longer count as a
  preceding subject.
- **Regression fixtures** (`find_amendments.py --self-test`, in
  `make check`) reproduce the construction without the archive. The old
  rule fails them.
- The corpus-wide exposure, and the separately qualified amendment
  histories of the Jat., the Jszr. and the Abtv., are in
  [a2-critical-legislation-2026-12-14.md](a2-critical-legislation-2026-12-14.md).

**Reconciliation of § 3 against all 597 edits.** Every edit falls in
exactly one group:

| Group | Edits | Check | Result |
| --- | ---: | --- | --- |
| dated from the amending act's own clauses | 543 | the mechanical reader against the gold | 527 agree; 16 differ, the gold right in all 16 |
| conditional (`unresolved_temporal`) | 4 | the same | 4 agree, unresolved in both |
| pre-commencement changes | 47 | their target's commencement as amended | 47 agree |
| Constitutional Court decisions | 3 | `temporal_basis` (§ 4) | derived and recorded |
| **total** | **597** | | no overlaps, no exclusions |

The 531 agreements in § 3 are the 527 plus the 4 conditional.

**Scorer qualification.**
- `amend_score.py --self-test` (in `make check`) scores the gold against
  itself at 1.0 on every field.
- It also builds 12 mutants and rejects all 12:
  - an edit removed;
  - an edit duplicated;
  - a target paragraph changed;
  - an operation changed;
  - a commencement shifted by a day;
  - opening and closing words swapped;
  - an annex subdivision dropped;
  - a Hungarian diacritic changed;
  - two edits merged;
  - an insertion split wrongly;
  - an unsupported edit turned into a negative;
  - a whole packet omitted.

**Discontinuous text.** The two interrupted quotations now carry
`text_refs`: ordered, non-overlapping byte spans in the repaired
instrument, pinned by its hash, with each excluded span and its reason.
`amend_gold.py` checks that they rebuild the texts exactly.
