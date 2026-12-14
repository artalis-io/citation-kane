# A0 receipt: the amending-provision gold set, frozen

Date: 2026-12-14. Branch `feat/v2-design`. Format:
[gold-amendments.md](../gold-amendments.md). First pass:
[a0-gold-pass1-2026-12-14.md](a0-gold-pass1-2026-12-14.md). Design
decisions 15–19.

## What is frozen

`test/gold/amendments.jsonl`, 663 lines:

| | Lines |
| --- | ---: |
| Labour Code slice: edits (`mt-`), from the 327 carriers the NJT's inventory names | 341 |
| General slice: edits (`gen-`), from the 100 amending sections among the first 166 drawn at random | 256 |
| General slice: labelled negatives (sections amending nothing) | 66 |

| Operation | Edits |
| --- | ---: |
| REENACT | 219 |
| REPLACE_TEXT | 156 |
| INSERT | 97 |
| REPEAL | 50 |
| PRE_COMMENCEMENT_CHANGE | 47 |
| REPEAL_TEXT | 20 |
| ANNUL | 3 |
| UNRESOLVED | 3 |
| REPLACE_TITLE | 2 |

`test/gold/court-events.jsonl`, 1 line: `H/2023/AB/8` point 1, a finding
that an already-repealed provision was unconstitutional, with an
application ban (decision 17).

**Not in the repository:**
- **The reserve:** ranks 167–240, 104 lines from one labelling pass. It
  stays in the data directory, untouched, as held-out material for the
  parser (A2).
- **The working files:** briefs, packets, both passes and the
  adjudication, under `eval/gold-review/` in the data directory.

## How each record was checked

The `review` field of each record says how it was checked:
- **First pass:** eight independent labellers, gazette text only.
- **Second pass:** a blind relabelling of a random quarter of the
  packets, seed 20261214: 82 Labour Code carriers and 42 general sections,
  with no drafts and no sight of the first pass.
- **Adjudication:** every record marked `doubt`, every annulment's stated
  result, every annex-carried edit and both non-verbatim texts, 47 in
  all, decided from the gazette text.

## Agreement between the two passes

Measured on the 124 sampled packets:

| Measure | Agreement |
| --- | ---: |
| amending or not | 124 / 124 |
| number of edits per packet | 121 / 124 |
| edits matched by operation and target | 152 / 160 |
| fields of the matched edits: old text, new text, opening, closing, `after`, commencement | 152 / 152 each |

The 8 unmatched edits all differ by **convention**, not by reading:
- a replacement over a range, as one record or one per unit;
- a repeal of several units, as one record or several;
- several new units, as a list or a range;
- a subtitle inserted with its section;
- the form of an annex's decimal point;
- an annex division.

Each was settled by the format's rule (one record per edit, a range for
consecutive new units, every new unit a target, the segmenter's address
forms, `within` for divisions) and applied to **every** record, not only
the sampled ones.

**Caveat:** both passes took quoted texts mechanically from the same
packets, so exact text agreement is expected. The agreement that
measures judgement is on operations, targets, splitting and dates.

## Adjudication

Of the 47 records: 20 confirmed, 25 corrected, 2 still doubtful.
- **The two still doubtful,** `mt-0118` (17/2014 AB) and `mt-0303`
  (22/2023 AB), state no date. They take the Abtv. § 45(1) default
  (decision 18) until open item 7 reads § 45.
- **Main corrections:**
  - a subtitle number that restarts per chapter (`TV/2006/5 fejezet:I
    alcim:9`);
  - an annex point in the segmenter's form (`melleklet:21 3. 3.1.`);
  - an annex division moved to `within`;
  - `mt-0323`'s date, which point 4 of the decision does state;
  - `sentences` for "első és második mondatában";
  - `source_annex` for 9 annex-carried edits;
  - `within` for table cells, rows, column headers and titles.

## Mechanical checks (`make amend-gold-check`, `tools/amend_gold.py`)

- every line is JSON with a unique id;
- operations, dates and fields are of the documented forms;
- every address has the grammar's instrument part;
- negatives carry no edit fields;
- **every quoted text, 771 of them, occurs verbatim in its instrument**
  after whitespace normalisation, against the repaired extraction.

  The only exceptions are the two the records name in `not_verbatim`:
  - a page footnote left out of a quotation (`mt-0129`);
  - a quotation split at an inserted paragraph (`gen-rank-119-b`).

The verbatim check runs where the archive is present (locally) and is
skipped, with a message, where it is not.

## Known limits

- **Extraction residue.** Two records quote text in which the repaired
  extraction still joins an article to its word ("amunkáltató
  amunkaviszony" in `mt-0119`, "abekövetkező" in `gen-rank-073-a`). They
  are verbatim to the archive, not to the print. If the respacing
  improves, these records are re-spaced with it.
- **Quotations that open with punctuation** are printed with a space („ ,
  vagy …”; 3,381 times in the corpus against 265 without). The records
  keep the space. The applier must match such old text without it: a rule
  for A2/A4, not for the gold.
- **Not yet addressable:**
  - the edits that use `within` (tables, annex divisions, titles);
  - the "… szerint módosul" annex edits (`UNRESOLVED`).

  These wait for the segmenter to address them.
- **The 66 negatives** come from the general slice only; the Labour Code
  slice has none by construction.
- **Two passes are not ground truth.** The second pass covered a quarter
  of the packets, and the uncovered three quarters rest on one labeller
  plus the drafts and the mechanical checks.
