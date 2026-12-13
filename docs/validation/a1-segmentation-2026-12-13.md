# A1 receipt: segmentation (version 2)

Date: 2026-12-13. Host: macOS 26.6.2 (M1 Max), Apple clang 17, Homebrew
LLVM 22.1.8, Poppler `pdftotext`, Python 3. Branch `feat/v2-design`. Design:
[v2-amendments.md](../design/v2-amendments.md).

## What exists

- **Extraction:** `tools/mk_text.py --raw` uses `pdftotext -raw`, which
  keeps the content-stream order. The default reading order separated list
  labels from their text: `b)` and `c)` alone, their text after the page
  number.
- **Splitting:** `tools/mk_instruments.py` splits each issue into its acts,
  decrees and resolutions, keyed by `cik-scan` on the heading. It:
  - folds the font substitutes: `õ`/`û` in every year; in 2011 `Ę` and `ŋ`
    for `ő`, `Ħ` and `ť` for `ű`;
  - removes the running header, page numbers and footnotes;
  - marks unreadable pages (`[[garbled page]]`, counted per instrument).

  An act heading must stand alone on its line, have a title ending in
  `-ról`/`-ről` within six lines, and not continue a sentence or start a
  list item.
- **The segmenter** (`src/segment/`, internal until A6) gives each
  instrument its units with addresses in v1's format and byte spans. The
  units are:
  - books, parts, chapters, subtitles (`alcim:N`, or
    `fejezet:XIX alcim:2` where numbering restarts per chapter, as in the
    Ptk.);
  - sections, paragraphs, points and sub-points, including letters under a
    numbered point (`§ 459 (1) 26. f)`) and a third level beneath them
    (`24. c) ca)`);
  - annexes, and the lists inside them, nested by the order their label
    styles appear (`melleklet:1 A) a)`, `melleklet:2 1. 1.1.`).

  The rules:
  - A label is taken only when it continues its level's numbering (Jszr.
    § 109).
  - A label must be followed by a space and must not be followed by
    lowercase text: `(2) bekezdése`, `b) pontja`, `(2)–(3) bekezdés` and
    `1. § c) pontjában` are citations.
  - Quoted new wording is skipped.
  - A strong section heading out of order is taken once, because the raw
    order can move a block.
  - Inside an inline quote, the instrument's next section heading closes a
    quotation mark the gazette dropped.
  - An unnumbered section title (the Btk.) belongs to no provision.
  - The signatures end the body.
- **Tools:**
  - `build/segment-dump` prints the units as JSON;
  - `tools/seg_audit.py` reports label-like lines not taken and units after
    lines that do not end a unit;
  - `tools/seg_gold.py` freezes and checks the gold set (`make
    seg-gold-check`).

## The gold set

`test/gold/segments.jsonl`: 20 instruments and 14,537 units, stored as
addresses and spans with the text's SHA-256. The text is not in the
repository.

The instruments:
- six chosen for importance or difficulty:
  - the Labour Code (Mt., MK 2012/2);
  - the Civil Code (Ptk., 2013/31: books, per-chapter subtitles, bracketed
    section titles);
  - the Criminal Code (Btk., 2012/92: unnumbered section titles, nested
    definitions);
  - the Nationalities Act (2011/154, a reordered PDF);
  - an act with six annexes (2011. évi CLXXVII.);
  - an omnibus amending act (2013. évi LXXXIV.);
- fourteen at random among the non-treaty acts and decrees, 2011–2026
  (seed 20261213).

The review, per instrument:
1. **Numbering:** checked at every level for gaps.
2. **Audit suspects:** every missed label and every unit after an
   unpunctuated line was inspected, about 180 in all.
3. **Labels:** all 14,484 numbered units begin with their own label in
   written form (`12/A. §`, `(2a)`, `b)`, `10.`).
4. **Reading:** 40 random units were read whole.

The review found eight defects, each fixed with a test that only it
decides:

| Defect | Fix |
| --- | --- |
| Headings ended in tabs (2018 issues) | trailing blanks trimmed |
| A block moved by `pdftotext -raw` stalled the numbering (2011–2012) | strong out-of-order headings taken once |
| Acts merged: a four-line title, a `**` footnote mark, a title starting with a proper noun | the splitter's heading test |
| Wrapped subtitle titles starting `(` | look-ahead stops only at real paragraph labels |
| Letters under numbered points, and one level below | sub-point and item levels |
| Ptk. subtitles restart per chapter | restart after a chapter, part or book; the chapter in the address |
| `1. § c) pontjában` in a preamble, `(2)–(3) bekezdés` wrapped | section text cannot start lowercase or with a label; a label needs a space after it |
| A dropped closing quotation mark swallowed 38 sections | inline-quote resynchronisation (101 times in 73 of 15,861 instruments) |
| Unnumbered Btk. titles inside the previous paragraph | title lines above a section cut |

Results:

| Instrument | Units (from the gold file) | Numbering |
| --- | ---: | --- |
| Mt. | 1,852 | complete: §§ 1–299, chapters I–XXIV, subtitles 1–118 |
| Ptk. | 6,209 | complete over 8 books |
| Btk. | 3,032 | complete; 4 audit suspects, all wrapped citations |
| Nationalities Act | 1,026 | **known gap**: §§ 156–182 inside a moved quoted block |
| `R/2012/VM/151` | 165 | **known gap**: points of § 3 after the gazette's dropped quotation mark |
| the 15 others | 2,253 | complete |

The two known gaps are recorded in the gold records' `known` field.

## Corpus audit

1,103 issues were split into 15,861 instruments; the archive was still
being fetched. Leaving out treaties, resolutions and garbled pages, 6,812
instruments gave 578,504 units, including 110,659 sections. The audit found:
- 2.5 label-like lines per instrument not taken, mostly wrapped citations
  and treaty text;
- 0.48 units per instrument after an unpunctuated line, mostly list
  conjunctions and opening clauses.

## Checks run

| Check | Result |
| --- | --- |
| `test_segment` (in `make check`): structure, inserted labels, numbered points, sub-points and items, references, quotes, resynchronisation and its limit, out-of-order and repeated headings, subtitles per chapter, titles, signatures, annexes, span nesting, allocation failures | pass. Four rules were mutation-checked; each mutant failed |
| `fuzz/fuzz_segment.c` (standalone, ASan + UBSan, Homebrew clang) | 300,000 inputs, no failures |
| libFuzzer, seeded with 150 real instruments | 283,465 runs, no findings |
| `make seg-gold-check` | 14,537 units, precision and recall 1.0000 |
| `make check`, `lint` | pass |

## Not done

- **Tables:** annex tables, which amendments address by cell
  (`táblázat A:6`), need the PDF's geometry. They wait until a replay reaches
  a table edit; the Labour Code has no annexes.
- **Decimal point numbering in the body** (`4.1.` under `4.`) is left
  unsplit rather than given guessed addresses. Annexes have it.
- **Treaty texts** keep their own numbering; they are not segmented.
- **A block quote moved by the raw order:** the resynchronisation applies
  only to inline quotes. New wording can hold any heading, so the moved block
  is not cut short.
- **Pre-2010 drafting** has not been reviewed.

## Addendum, later on 2026-12-13: a wrong diagnosis corrected

The Nationalities Act's gap above (§§ 156–182) was **not** a block moved
by `pdftotext -raw`. Two things in the gazette caused it, both found while
drafting amending-provision records (A0):
- **Multi-paragraph quotes.** A quoted block of several paragraphs opens
  each paragraph with `„` and closes only once at the end (`„Munkahelyi
  bölcsőde` / `„44. § …”`, 2015. évi CCXXIII. törvény § 24). Counting depth
  left the quote open. A `„` opening a line inside an open block quote now
  continues it. The same fault cut `TV/2015/223` from 94 sections to 24.
- **A stray mark.** `„ XII. FEJEZET` has an opening mark followed by a
  space, which a real opening mark never has. It is now ignored.

Both rules have tests. The Nationalities Act now has 244 sections. § 224 has
no heading in the extracted text, and § 33 is out of order and taken as
such. The gold was re-frozen: 20 instruments and 14,692 units (the Nationalities Act 1,181); the other 19 are unchanged.

## Addendum: ambiguous structure addresses

The corpus anomaly report (`tools/seg_anomalies.py`) found 61 duplicate
addresses in the Ptk.: its parts and chapters restart in each book, but were
addressed `TV/2013/5 resz:1`. Inside a book they are now addressed under it
(`TV/2013/5 konyv:2 resz:1`, `… konyv:6 fejezet:XIX alcim:2`), and the
address grammar (`docs/gold-format.md`) allows a path of enclosing
structure units. The gold was re-frozen: 280 Ptk. addresses renamed, with
every span identical and no duplicates left. A test covers the rule and
fails when it is mutated out.
