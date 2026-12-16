# A2c.5 stage 1: the issue boundary verifier and extraction receipts, 2026-12-16

Stage 1 of [the A2c.5 design](../design/a2c5-source-integrity.md) (§ 4A, § 8, § 9). The
verifier partitions each issue's text; nothing downstream reads it yet. Ownership in the
kernel and `Q_PRE_SOURCE` are stage 2. The extraction, index, records and baseline
(`a2c-baseline-2026-12-16`) are unchanged.

## What was built

| Part | Where | Role |
| --- | --- | --- |
| Boundary verifier | `src/ingest/` (C, `cik_ing_*`) | Partitions an issue into ordered, disjoint regions covering every byte. Pure, allocator-injected, no Python. |
| Unit tests | `test/test_ingest.c` (in `make check`) | Synthetic issues: every heading variant and its mutant, uncertainty cases, false headings, metamorphic cases, conservation on random and truncated texts. |
| Corpus driver | `test/ingest_dump.c` | One JSON partition per issue. |
| Corpus harness | `tools/ingest_corpus.py` | The gates below, over the local archive. |
| Extraction receipts | `tools/extraction_receipt.py` | Per issue: PDF to text, with the trust assumptions named. |

**The public API is deferred.** `cik_ing_*` is internal in this stage. It becomes public
with the versioned ABI of stage 3, so the ABI changes once, not twice. `make abi-check` is
unchanged: 14 functions.

The Python splitter (`tools/mk_instruments.py`) is not used. Its index is compared only as
an untrusted proposal.

## How a boundary is established

**The partition's region classes:**
- instrument;
- contents;
- part heading;
- furniture;
- imprint;
- other (a contents item without an instrument key: court decisions, the consolidated
  Fundamental Law, local-government decrees);
- unresolved.

**An instrument region needs:**
- a body heading under the verifier's own grammar, whose address key (through the
  library's scanner) equals that of a contents entry of the issue;
- structural evidence:
  - the heading's printed page equals the entry's page; or
  - a signature block or part heading directly before it; or
  - numbering restarting directly after it, before the next signature.

**Each failure leaves text unresolved, never dropped or merged:**

| Failure | What becomes unresolved |
| --- | --- |
| A heading with no entry | from that heading |
| An entry with no heading | every region on its page, and every region between the neighbouring entries' headings |
| Several candidates with evidence for one entry | each candidate |
| No structural evidence | the heading's region |
| An annex caption naming another instrument of the issue | the region holding the caption |
| Text after a part heading or after the imprint that no heading explains | that text |

**Page furniture inside an instrument** (running headers, page numbers, a last-page
imprint that pdftotext emitted out of order) stays in the region. It is never deleted.

## Gates

All pass on all 3,206 issues: `ingest_corpus.py` exits 0.

| Gate | Result |
| --- | --- |
| Conservation, checked in Python independently of the C code: regions tile [0, length), and the text digest is the file's SHA-256 | 3,206 / 3,206 |
| Regression material (`test/regress/a2c5-source-integrity.json`): 42 embedded headings and their hosts established, the 2 false positives not split, NGM/55 and TV/2012/7 established | 46 / 46 |
| Splitter mutants: each grammar rule removed in turn; every regression case it covers turns unresolved, never concatenated; every rule covers at least one case | 6 / 6 rules: the article 3 cases, multi-line issuer 9, bare "rendelet"/"határozat" 14, number without dot 6, date without dot 3, spaced date 2; no concatenation |
| Metamorphic, one adjacent established pair (A, B) in every fifth issue | B's contents entry removed: 565 / 565. B's heading removed: 565 / 565. A and B exchanged: 565 / 565, 536 of them with both still established. |
| Silent concatenation: a splitter instrument whose heading lies inside another established instrument | none |
| Extraction binding: the receipt's repaired_text digest equals the partition's text digest | 3,201 bound, 0 mismatched |
| `make check`, lint, ABI, generated tables, gcc-14, the full suite under UBSan, and the UBSan build over the corpus | pass |

**The metamorphic properties are stated for regions.** The isolation property for records
(stage 2) needs the kernel.
- **Entry removed:** B is not established, and its heading falls in an unresolved region.
- **Heading removed:** neither A nor B is established over B's text.
- **Exchange:** an established A or B keeps exactly its text, unless it adjoins an
  unresolved region, which stage 2's `Q_PRE_SOURCE` withholds.

**The gates found real faults during development, all fixed:**
- An act heading with no entry and no signature or numbering evidence was ignored, so its
  text merged into the previous act. Such a heading now counts as a boundary, left
  unresolved, when its title ends "-ról/-ről".
- An annex's own page numbers ("1273") were read as the gazette's, so a missing entry's
  page fell outside the absorbing region's page range.
- A caption line was taken as the first line of a multi-line issuer.
- The imprint printed mid-issue swallowed the next heading.
- Issues with no part heading after the contents had their first instruments inside the
  contents.

## Corpus results

Data directory: `eval/a2c5/ingest/` (`partitions.jsonl`, `summary.json`,
`differential.json`).

| Measure | Value |
| --- | ---: |
| Issues | 3,206 |
| Contents entries (with a designation) | 43,156 (42,371) |
| Instruments established | 42,298 |
| Contents entries with no heading found | 19 |
| Bytes in instrument regions | 95.56% |
| Bytes in other regions (court decisions and the like) | 2.80% |
| Bytes in contents, parts, furniture and imprints | 1.37% |
| **Bytes unresolved** | **0.27%** (119 regions) |

**Unresolved regions by reason** (a region can carry several):

| Reason | Regions |
| --- | ---: |
| text no heading explains | 55 |
| a heading with no contents entry | 26 |
| an entry with no heading | 22 |
| no structural evidence | 15 |
| an annex of another instrument | 1 |

**Against the splitter's index** (42,317 rows):

| Outcome | Rows | Notes |
| --- | ---: | --- |
| Established under the same key | 42,156 | |
| In an unresolved region | 58 | |
| Absent | 103 | 79 index rows with no key (the Constitutional Court's plenary decisions, established here under their printed designation); 20 "headings" the splitter took from inside the contents; 4 inside unresolved text |

**The verifier finds 142 instruments the index lacks:**
- 59 under an address key: 28 decrees, 18 acts, 13 resolutions;
- 83 under their printed designation only, mostly Constitutional Court orders and plenary
  decisions.

**The exact missing-instrument union** (90 entries, design § 9):

| Union class | Outcome |
| --- | --- |
| 73 confirmed omissions | 69 established; 4 unresolved (a heading misprinted "20012", "A Kormány1655/2015." with no space, a heading without its article "Kormány 339/2024.", a misprinted KE number) |
| 6 under a defective key | 5 unresolved (the keyless KJE/PJE decisions, KE/37, NFM/94); TV/2011/200 established under its printed designation "CXCX" |
| 7 local-government decrees | located as other regions, owned by no instrument |
| 4 issues not acquired | residual, as before |

## Extraction receipts (PDF to text)

Data directory: `eval/a2c5/extraction/`, one receipt per issue plus `summary.json`.

| Measure | Value |
| --- | ---: |
| Issues with a receipt | 3,201 |
| PDF digest matches the manifest | 3,201 |
| Extracted page count equals the PDF's (pdfinfo) | 3,201 |
| Pages | 232,661 |
| Pages without text | 0 |
| Pages declared garbled (more than 5% control characters) | 1,709, in 88 issues: **corrected to 1,223, in 30 issues** (see below) |
| repaired_text rebuilt byte for byte from source_text and the declared transformations | 3,201 |

**Correction, the same day.** Receipt version 1 counted a carriage return as a control
character. That declared 486 legible table pages garbled. Receipt version 2 excludes line
terminators: 1,223 garbled pages, in 30 issues.

The follow-up receipt, [a2c5-source-conditions-2026-12-16.md](a2c5-source-conditions-2026-12-16.md),
also corrects:
- the verifier's line ends (LF, CR and CRLF);
- a null `qsort` base, which CI's sanitizers found.

It changes no partition. It also gives the carriage-return differential and the
garbled-page exposure.

**A finding: an undeclared newline transformation.**
- 312 issues' source_text contains 193,597 lone carriage returns.
- `mk_text.py --respace` read source_text with universal newlines. Each CR became a line
  feed in repaired_text before the spaces were inserted.
- The repair maps record only the spaces. Their source hashes and offsets refer to the
  newline-normalised text.
- `mk_text.py --verify` reads files the same way, so it could not see this.
- The receipts now declare the step (`newline_normalisation`, with its count), and rebuild
  repaired_text exactly.
- In those 312 issues, every CR is a line break in the text the verifier and the
  segmenter read. Its effect on segmentation has not been measured.

**A provenance gap.** Five issues, 2010-178 to 2010-182, have PDFs and text but no entry
in the download manifest: no URL, retrieval time or recorded digest. They have no
receipt. Their PDF provenance is not established.

**Trust assumptions, cited by name in every receipt:**
- **T1.** Text pdftotext extracts from a page is that page's text, in content order.
- **T2.** Text it does not extract is flagged only by the declared heuristics: empty pages,
  the control-character share, garbled pages.
- **T3.** The download is the publisher's original because its digest matches the
  manifest. The publisher's signature is not verified.

## What the verifier trusts

- **The contents and the printed page numbers.** They are evidence, not ground truth: a
  misprint in either leaves text unresolved, never misassigned.
- **The library's scanner, for address keys.** Headings and entries go through the same
  scanner, so a scanner fault would have to strike both the same way to go unseen.
- **T1–T3, for the text itself.**

## Limits and what comes next

- **Residual unresolved text, 0.27%.** It includes headings printed without the article or
  without a space, and 42 imprints followed by text the verifier cannot place. None is
  guessed.
- **Stage 2.**
  - Instrument views derived from the partition, with offset maps.
  - Ownership of every evidence span in the kernel.
  - `Q_PRE_SOURCE` for records whose instrument adjoins an unresolved region.
  - The record-level isolation properties.
  - The gate: the five TV/2012/17 records dated 2012-03-31, and the 268 positive controls
    unchanged.
  - A policy for issues without an extraction receipt. I propose `Q_PRE_SOURCE`.
- **Stage 3.** The public `cik_ing_*` API with the versioned ABI and witness v2. The
  witness binds the partition digest, which covers the segmentation version
  (`cik-ing/1`), the text digest and every region.
- **Stage 4.** The Lean models of § 5.

## Provenance

| File (data directory) | SHA-256 |
| --- | --- |
| `eval/a2c5/ingest/summary.json` | `7efa2f807f8f30fa73edcf68317a3aa332ccf4b21ca77d9165e52be5b9b259e5` |
| `eval/a2c5/ingest/differential.json` | `c82da3c73304f566db30640e8b90112c9b2f5d4fcbedc00209aa3610c5d80522` |
| `eval/a2c5/ingest/partitions.jsonl` | `fc227edcb4e9643c28ab000f63dcab92f489ac676b5c3d4562f0a4220ffd89a0` |
| `eval/a2c5/extraction/summary.json` | `61f12ceee34dac71680feefe45f1bef9653572ed7eee4b0e25c4fff1ef0bb45c` |

Produced by `tools/ingest_corpus.py` and `tools/extraction_receipt.py` at this commit,
with pdftotext and pdfinfo 25.01.0.

These outputs are kept as `extraction-v1/` and `ingest-v1/`. The corrected outputs and
their digests are in [the follow-up receipt](a2c5-source-conditions-2026-12-16.md).
`summary.json` is unchanged.
