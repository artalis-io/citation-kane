# A2c.5: the carriage-return differential, garbled-page exposure and stage-1 corrections, 2026-12-16

Follow-up to [the stage-1 receipt](a2c5-stage1-boundary-verifier-2026-12-16.md), on review.

**What this covers:**
- the carriage-return differential across all 312 affected issues;
- the exposure of the baseline's qualified records to garbled pages;
- three corrections to stage 1: the receipts' garbled-page count, the verifier's line ends,
  and a sanitizer fault CI found;
- where the two reconciliations asked for already stand.

The baseline (`a2c-baseline-2026-12-16`), the archive's texts and its instruments are
unchanged. Nothing here qualifies or disqualifies a record yet: the source conditions
below take effect in stage 2.

## 1. The carriage-return differential

`tools/cr_differential.py` takes every issue whose source_text has a carriage return and
a repair map: 312 issues, 193,597 CRs. Each issue runs in four variants:

| Variant | Text |
| --- | --- |
| source | source_text as extracted: CRs kept, no spaces inserted |
| newline | the newline normalisation only |
| spaces | the recorded spaces only, CRs kept |
| repaired | both steps: production's repaired_text |

**Every variant goes through the whole pipeline:**
- the boundary verifier;
- the splitter (`mk_instruments.py`);
- the segmenter (`segment-dump`): every provision's address and extent;
- the amendment parser (`amend-dump`): every record's targets, texts, support and
  commencement.

**Extents are compared by visible characters.** An extent is the number of non-whitespace
characters before it, so inserted spaces and changed line ends do not shift it. Every
difference is listed. Nothing is sampled.

**Anchor:** the repaired variant's 5,120 instrument files equal the archive's, byte for
byte.

**Where the CRs are:** almost all are inside table cells. pdftotext writes them as
`\t\r  ` between cells of graphics-drawn tables, such as numeric grids and coin
images. Normalised, each cell becomes its own line.

### The newline step alone

| Comparison | Verifier partition | Instrument files | Units | Records |
| --- | --- | --- | --- | --- |
| source / newline | identical (after the fix below) | byte-identical | identical | identical |
| spaces / repaired | identical (after the fix below) | byte-identical | identical | identical |

**The newline step has no effect downstream.** The splitter reads text with universal
newlines (`read_text`). It normalises every CR again, whatever the text it is given.

**It had one effect on the verifier**, before the fix in § 3: in 2017-024 read raw, an
annex caption joined the next heading. See § 3.

### The spaces step

The newline step changes nothing, so every difference between source and repaired is the
word-space repair of 2026-12-14 (`mk_text.py --respace`). That repair was checked before,
but only at segmentation level. This is its first record-level account.

| Measure | Count |
| --- | ---: |
| Instrument files whose units differ | 7 (61 units) |
| Files whose records differ | 288 |
| Difference lines | 917 |
| …touching a record accepted on either side | 433 |

**By mechanism** (source → repaired). A record matches across variants by its carrier,
operation and targets. When the targets change, the record appears on each side, so it
gives two or more lines.

| Mechanism | Lines | Records | Accepted on either side |
| --- | ---: | ---: | ---: |
| A quoted text gains its word spaces ("a„X”szöveg" → "a „X” szöveg"); the targets and operation are unchanged | 265 | 265 | 230 |
| Targets found where the raw text read none: the subtitle name runs into its quotation mark ("alcíme„X”") | 372 | 184 | 143, all newly accepted |
| Targets changed | 72 | 36 | 31: 15 newly accepted, 16 accepted on the raw text |
| `within` loses a trailing article ("…pontjában az" → "…pontjában") | 145 | 145 | 1 |
| Support, refusal, completeness or text changed otherwise | 52 | 33 | 4 newly accepted, 1 accepted on the raw text |
| A record on one side only | 11 | 9 | 1 newly accepted |

**Every record accepted on the raw text whose targets or acceptance the repair changed was
read: 17 records** (the 16 accepted with changed targets, and R/2015/KORM/413 § 19 h)).

| Outcome | Records |
| --- | ---: |
| The raw text would accept a wrong target; the repaired text has the right one | 10 |
| The raw text accepts; the repaired text refuses (coverage loss, safe) | 7 |
| The repaired text accepts a wrong target | 0 |

**The 10 wrong acceptances the raw text would make:**
- a chapter instead of the inserted section (5 cases, for example "TV/1998/19 fejezet:XXX"
  for "590/A. §");
- a range cut short (52/B–52/F instead of 52/B–52/G; 18/C instead of 18/A–18/C);
- a section for a subtitle's repeal (2 cases, TV/2017/93 § 14 c) and § 30 c));
- a spurious extra target (R/2016/HM/25 § 97 (2)).

**The 7 refusals:** the repaired text reads the whole subtitle-and-sections repeal, or an
annex part, and refuses it as unaddressable.

**The newly accepted records:** 175 records are accepted only on the repaired text. A
seeded sample of 20 carriers (21 records, seed 20261216) was read against the text. All 21
are correct.

### What this establishes

- **The undeclared newline normalisation changed no instrument file, unit or record.** It
  changed one verifier boundary, by 27 characters of an annex caption, on text the
  production verifier never reads. That fault is fixed (§ 3).
- **The space repair removes wrong acceptances and adds none, on every changed record.**
  The baseline was measured on the repaired text.
- **The 2026-12-14 addendum's "only by added spaces: every file is otherwise identical"
  is false for these 312 issues.** The CR step was also applied. The extraction
  receipts now declare it.

**Replayable normalisation provenance.** Each receipt rebuilds repaired_text from
source_text byte for byte:
- the newline normalisation, with its counts;
- the inserted spaces, at their recorded offsets.

**Not yet replayable:** the splitter's own transformations. These are its universal-newline
read, the font folds, and the furniture and footnote removal. Stage 2's instrument views
replace the splitter's files with views of the partition, each with an offset map to
repaired_text. Every byte then traces to the source by recorded steps.

## 2. Garbled-page exposure

### The count, corrected

**Receipt version 1 counted a CR as a control character.** It declared 486 legible table
pages garbled, all in the 312 CR issues. Their control share without the CR is 0.

**Receipt version 2** (`cik-extraction-receipt/2`) excludes line terminators (LF, CR, tab
and form feed). The splitter applies its 5% threshold to repaired_text, where a CR is
already an LF, so the two now judge alike.

| Measure | Stage-1 receipt | Corrected |
| --- | ---: | ---: |
| Garbled pages | 1,709, in 88 issues | **1,223, in 30 issues** |
| …in instrument regions | | 1,222 |
| …in unresolved text | | 1 (2011-165, p. 642) |
| …in the contents | | 0 |

**By year:**

| Year | Garbled pages |
| --- | ---: |
| 2009 | 189 |
| 2011 | 210 |
| 2012 | 444 |
| 2013 | 363 |
| 2014, 2016, 2017, 2023, 2025 | 17 in all |

### Which qualified records depend on them

`tools/garbled_exposure.py` measures this against the baseline's 288,836
application-qualified records (run-step4c).

| Dependency | Records |
| --- | ---: |
| **Direct**: the carrier, new text or a target's evidence spans a garbled page | **0** |
| **Same instrument**: the record's instrument contains a garbled page | **802**, in 22 instruments |
| …with an absolute commencement | 441 |
| …with a relative commencement | 361 |
| …where a hidden heading is possible: the issue's contents has an entry with no heading, or the page touches unresolved text | 111, in 2011-165 (two files) |
| A target instrument contains a garbled page | 246 |

**Instruments with the most exposed records:**

| Instrument | Records |
| --- | ---: |
| R/2012/KORM/417 | 219 |
| R/2013/KORM/74 | 119 |
| R/2017/EMMI/1 | 119 |
| R/2011/NFM/91 | 111 |
| R/2012/VM/128 | 83 |
| R/2017/MEKH/7 | 56 |

**Why same-instrument is the exposure, not only direct:**
- A garbled page in an instrument can hold its commencement clause, a provision the
  segmenter never sees (so a record's carrier could be misnumbered), or another
  instrument's heading (so its records are owned by the wrong instrument).
- None of these can be shown independent of the page without reading it.
- No direct dependency exists only because the parser never reads across the
  "[[garbled page]]" line.

**Hidden headings:**
- No contents page is garbled, so every hidden instrument would still have a contents
  entry.
- The verifier would then mark it missing and its page unresolved.
- That happened only in 2011-165.

**Target instruments with garbled pages are reported, not counted as exposure.** A
target's identity evidence is its heading, which was legible: it was indexed. The garbled
page matters to the target's own records, which are counted above.

### Policy for stage 2

| Condition | Consequence |
| --- | --- |
| No extraction receipt (2010-178 to 2010-182) | `Q_PRE_SOURCE` for every record of the issue; available for research and extraction |
| Receipt replay or digest mismatch | `Q_PRE_SOURCE` for the issue (none today) |
| Unresolved instrument ownership | `Q_PRE_SOURCE` for the records of an instrument adjoining an unresolved region, and for every record depending on it |
| A garbled page in the record's instrument | `Q_PRE_SOURCE` (802 baseline records), unless the page is independently recovered (none yet) |

## 3. Corrections to stage 1

| Fault | Found by | Fix |
| --- | --- | --- |
| The receipts' garbled count included 486 legible pages | this exposure work | receipt/2 (§ 2) |
| The verifier ended lines at LF only, so a CR left a caption on the same line as the next heading (2017-024 read raw: 27 characters of MNB/3's annex caption assigned to MEKH/1) | the differential | a line ends at LF, CR or CRLF, as the splitter reads it; `test_line_terminators` gives the same regions for an issue written with LF, CR and CRLF, and fails on the old verifier |
| `qsort` was called with a null base when no boundary was found; glibc declares it non-null, so UBSan stopped `test_ingest` (CI, run 49721038925, sanitizers) | CI on 2d558b1 | sort only when there are boundaries; a null text of length 0 is read as "" |
| The index differential listed recovered keys in set order, so its digest varied between runs | comparing reruns | sorted; reruns under two hash seeds are byte-identical |

**None changes a production partition:**
- all 3,206 partition digests are unchanged;
- the stage-1 gates pass as before: 42,298 established, 0.2676% unresolved, regression
  46 of 46, and every mutant, metamorphic, concatenation and binding gate.

## 4. The two reconciliations

**From 86 suspected missing instruments to 73 confirmed omissions:** settled in
[the design, § 9's exact union](../design/a2c5-source-integrity.md) (commit 1e3825e).

The 86 is the union of three sources: the census's 42 true headings, the 2 known cases
NGM/55 and TV/2012/7, and the 85 contents misses. Each instrument was then classified
against the issue's text:

| Class | Count |
| --- | ---: |
| Confirmed omissions (62 inside another instrument's file, 11 in no file) | 73 |
| Local-government decrees: confirmed omissions of a kind the key scheme lacks | 7 |
| Indexed under a defective key, so not missing | 6 |
| **Total** | **86** |

The 4 unacquired issues make the 90 entries of `missing-instrument-union.json`. Stage 1's
outcome for each class is in its receipt.

**The comprehensive baseline audit:** published in full in
[a2c-qualification-audit-complete-2026-12-16.md](a2c-qualification-audit-complete-2026-12-16.md)
(same commit). It covers all 2,100 records, errors by field, and the mechanisms.
- Representative complete-record correctness is 95.28% (93.8–96.5%).
- The critical error rate is 4.52% (3.4–6.0%), against the 2% threshold, which is not met.
- Source integrity accounts for none of the 47 representative errors.

## Provenance

| File (data directory) | SHA-256 |
| --- | --- |
| `eval/a2c5/extraction/summary.json` (receipt/2) | `b1eae423436ed2d687ccb9f266ca4f7b28fb129ad88db6f72e1c7b1b6fa4c33a` |
| `eval/a2c5/ingest/summary.json` | `7efa2f807f8f30fa73edcf68317a3aa332ccf4b21ca77d9165e52be5b9b259e5` |
| `eval/a2c5/ingest/differential.json` | `6db95a8a5026f925ea4a89181f7ca167c7630b8af91355f183b69c628a01fa9e` |
| `eval/a2c5/ingest/partitions.jsonl` | `9270c4ebfc466076c3694918198dd628472e9d5cd7dd1dba457fbab1df7313cb` |
| `eval/a2c5/cr-differential/differential.json` | `4c180f14026b1716491424ab3653745e4c02fca801769b663a263d129ad5da82` |
| `eval/a2c5/garbled-exposure.json` | `f48238b3d7f3ba2371a75e09d1bfa078bc94a740b214b695c7f8836196a57e46` |

**Earlier outputs are kept for comparison:** `extraction-v1/`, `ingest-v1/`,
`cr-differential-v1/` and `garbled-exposure-v1.json`.

**Produced at this commit** by `tools/extraction_receipt.py`, `tools/ingest_corpus.py`,
`tools/cr_differential.py` and `tools/garbled_exposure.py`, with pdftotext and pdfinfo
25.01.0.
