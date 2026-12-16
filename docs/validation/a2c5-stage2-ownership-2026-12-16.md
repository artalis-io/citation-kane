# A2c.5 stage 2: instrument views, source ownership and `Q_PRE_SOURCE`, 2026-12-16

Stage 2 of [the A2c.5 design](../design/a2c5-source-integrity.md) (§ 4B, § 4C, § 8 step
3).

**The kernel now reads a view of an established partition region, never the splitter's
file.**
- Every record carries its text's source conditions.
- A record whose source is not established is held below application (`Q_PRE_SOURCE`).

Baseline mode, without the new flags, reproduces the baseline exactly. Stage 3 makes the
new mode the default. The public API is unchanged: `make abi-check` still lists 14
functions.

## What was built

| Part | Where | Role |
| --- | --- | --- |
| Instrument views | `src/ingest/view.c` (`cik_ing_view_make`, `cik_ing_view_to_issue`) | A region's lines, cleaned as the splitter cleans an issue (`cik-view/1`), with a map from every view byte back to the issue |
| Source conditions | `src/qualify` (`Q_SRC_*`, `Q_PRE_SOURCE`) | Any condition holds a record at identity at most; refused and unwitnessed records are unaffected |
| Kernel from the partition | `amend-dump --region R` | Partitions the issue, takes region R (an established instrument with the record's key), reads its view, derives the region's conditions, and checks the owner of every evidence span |
| Unit tests | `test/test_ingest.c` (views, early imprint, issuer start); `test/test_qualify.c` (every condition); `test/test_isolation.c` | In `make check` |
| Corpus tools | `tools/view_run.py`, `tools/stage2_gate.py`, `tools/isolation_corpus.py`; `tools/corpus_run.py --regions` | The views as a corpus, the gate, record-level isolation |
| Mutants | `tools/qualify_mutants.py` | 23 of 23 rejected, including the two new: the source check removed, and `Q_PRE_SOURCE` not set |

### Views

**The cleaning is the splitter's (`mk_instruments.clean_pages`), reimplemented in C.** Per
page:
- the font substitutes are folded;
- a page more than 5% control characters becomes one `[[garbled page]]` line;
- the running header and bare page numbers among a page's first and last three non-empty
  lines are removed;
- a footnote block at the page's foot is removed.

The view of a region is its kept lines, joined by LF, with leading and trailing empty
lines dropped.

**Against the splitter, whole issues cleaned:**
- **Byte-identical in 3,205 of 3,206 issues.**
- **The one difference is a splitter fault.** In 2021-129, Python's `\d` also matches
  Unicode mathematical digits, so the splitter deleted a formula line, "𝟑𝟑𝟑𝟑", as a page
  number. The view keeps it, because page numbers are ASCII.

**Against the splitter's files**, instrument by instrument (established regions with a
unique key in both):

| Outcome | Instruments |
| --- | ---: |
| Byte-identical | 34,153 |
| The view is a prefix: the splitter's file runs on into the following imprint (2,753), part heading or other region | 7,971 |
| Differs otherwise | 17 |
| No splitter file (recovered instruments) | 59 |
| Key not unique in the splitter's index | 15 |

**The 17:**
- 16 are the issuer-start fault below; their views now begin at the heading.
- The 17th is the formula line above.

**The map.**
- Each view byte maps to the issue bytes it derives from.
- An LF joining two kept lines maps to everything between them, including removed lines.
- A garbled-page marker maps to its whole page.

So nothing is deleted without a record. `test_ingest` checks the map's invariants:
- the segments tile the view;
- they map monotonically into the region;
- a copy segment's bytes are the issue's.

### Ownership in the kernel

**`amend-dump --region R KEY DATE ISSUE` runs partition, view and kernel in one C
process.**
- The region must be the established instrument KEY.
- `Q_SRC_UNRESOLVED` (an unresolved neighbour) and `Q_SRC_GARBLED` (a garbled page
  overlapping the region) come from the partition.
- The receipt's conditions come from the caller: `Q_SRC_NO_RECEIPT`, and `Q_SRC_RECEIPT`
  for a receipt that does not bind this text.

**Every evidence span of every record is mapped back to the issue:**
- the carrier;
- the opening words;
- each target's evidence and scope words;
- the old, new, opening, closing and stated texts, with their exclusions;
- the commencement and execution clauses.

A span outside the region marks its record `Q_SRC_OWNER`.

**Over the corpus:**
- 0 records have a span outside the owner's region.
- The region-mode run equals the run over the view files, record for record (378,018).
- So the conditions C derives agree with the ones `view_run.py` computes.

The ownership check holds by construction here: the kernel's only input is the owner's
view. It stays as a check, so a future cross-instrument mechanism (design § 4B) cannot
read another instrument's text unnoticed.

## Two verifier faults stage 2 found, both fixed

| Fault | Effect | Fix |
| --- | --- | --- |
| **The imprint's extent** was twelve lines or up to "Felelős kiadó", which the imprint has not printed since 2020. pdftotext sometimes emits the box before the last instrument's closing lines, which were then read as imprint. | 33 imprint regions swallowed instrument text: R/2025/KKM/3 § 9–10, R/2026/MNB/47 § 13, R/2021/KORM/177 § 10, and R/2022/BM/17 § 4 with its commencement clause. Conservation held; ownership was wrong. No record was wrongly accepted: the affected records were missing or refused. | The extent comes from the box's own line forms (`imprint_end`). Text after it that no heading explains is unresolved (7 regions). |
| **The issuer's start line.** The verifier tried a later start only on the next line, so two closing lines of the previous instrument ("…kétszínű (bo-" / "színűek.”") were read as an issuer's first two lines. | 16 instruments began two lines early, taking the previous instrument's last two lines. No record changed. | Every later line inside the joined heading is tried. |

**Each fix has a regression test that fails without it.**

**After both fixes:**
- 54 partitions change.
- The stage-1 gates pass as before: 42,298 established, regression 46 of 46, and the
  mutant, metamorphic, concatenation and binding gates.
- Unresolved text: 126 regions, 0.2683% of bytes (from 119 and 0.2676%).

## The gate (design § 8, step 3)

| Gate | Result |
| --- | --- |
| The 5 TV/2012/17 § 5 records commence 2012-03-31 | **5 / 5**, still qualified for application |
| The 268 positive controls: operation, targets, texts and commencement unchanged | **268 / 268** |
| …of which still qualified for application | 155 entries |
| …held at identity by `Q_PRE_SOURCE` | the 113 control entries of R/2011/KIM/41 (141 records): its region adjoins the unresolved R/2011/KIM/40, which has no structural evidence |
| Isolation, unit (`test_isolation`): A, and B whose commencement clause names A's section ("Az 1. § 2012. október 1-jén lép hatályba", numbered after A's last section as TV/2012/18 § 45 was) | read as one text, A's § 1 takes B's date (the fault reproduced); from A's view, in either order, A's records equal A alone's, digest for digest; with B's entry removed, every witnessed record of A is held at identity |
| Isolation, corpus (`isolation_corpus.py`): one adjacent pair in every fifth issue, 564 pairs | **0 violations**. Exchanged: identical 521, identical in content with spans shifted 5, A held 10, A not established 28. B's entry removed: A held 564. B's heading removed: A not established 564. |

**The 5 shifted exchanges are a cleaning artefact, not a leak.**
- Cleaning is page-level.
- Exchanging two regions that do not end on a page boundary moves a page edge.
- A running-header line then falls outside the page's last three lines, and A's view keeps
  it.

The records are identical in every field; only their spans move.

**Baseline mode:** `amend-dump` without `--source` or `--region` reproduces the baseline
run (run-step4c), with its witnesses. A seeded 300 of its instruments were run; all 300
gave identical lines.

## The populations

| Level | Baseline (run-step4c) | Views (stage 2) |
| --- | ---: | ---: |
| Records | 377,898 | 378,018 |
| `qualified_for_application` | 288,836 | **288,306** |
| `identity_verified` | 9,523 | 11,237 |
| `structurally_verified` | 962 | 69 |
| Refused | 78,577 | 78,406 |

### Baseline application records no longer qualified: 2,177

**1,639 are held by `Q_PRE_SOURCE`:**

| Condition | Records |
| --- | ---: |
| The instrument adjoins an unresolved region | 863 |
| A garbled page overlaps the instrument | 691 |
| The issue has no extraction receipt (2010-178 to 2010-182) | 85 |

**538 are not read at all.** 537 belong to 14 instruments with no established region:

| Instrument | Records | Why unresolved |
| --- | ---: | --- |
| R/2011/KIM/40 | 306 | no structural evidence |
| R/2012/EMMI/10 | 54 | no structural evidence |
| R/2011/NGM/44 | 33 | on the page of a contents entry with no heading |
| R/2024/MK/4 | 32 | the heading's dative issuer ("…vezető miniszternek") is not in the verifier's grammar, so its entry finds no heading |
| TV/2023/110 | 31 | no contents entry |
| 9 others | 81 | the same reasons |

The 538th is R/2021/KORM/177 § 10. pdftotext emitted an imprint mid-issue between § 9 and
§ 10, and the next decree's heading follows. The imprint is a region, and § 10, after it,
is unresolved text. The rest of KORM/177 is held, because it adjoins that region.

No record that was qualified for application is now refused.

### Records qualified for application now and not in the baseline: 1,647

| Group | Records | Why |
| --- | ---: | --- |
| Structural in the baseline, a target's key unknown | 839 | The target is an instrument the verifier recovered from inside another file (for example TV/2024/52's target), so its key is now indexed |
| New records of recovered instruments | 431 | TV/2012/18, TV/2009/141, TV/2015/129, R/2012/NGM/35 and others: instruments the splitter left inside another file |
| Refused in the baseline, accepted now | 377 | Almost all `verify_time`: the host's file held two commencement clauses, its own and the embedded instrument's, so time verification failed. In the isolated view it verifies, at the same date the parser proposed. |

**These 1,647 are recovered coverage, not verified correctness.** No audit has read them.
Under "eliminate incorrect acceptances before recovering coverage", I propose they form
their own stratum in stage 5's blind audit. Until then they are counted apart from the
288,306 − 1,647 = 286,659 that were already qualified in the baseline. This is for your
decision.

### Garbled pages, after the boundary fixes

- **33 views overlap a garbled page.** The splitter's files had 34.
- **The exposure moved with the boundaries.** R/2011/NFM/91's file held the embedded
  R/2011/NFM/92, and all 13 garbled pages lie in NFM/92's region. NFM/91 is now clean
  (its 111 positive controls stay qualified), and NFM/92 is held.

## Still open

- **The 1,647 recovered records:** the audit stratum above.
- **Coverage to recover, never by loosening:**
  - the dative issuer (R/2024/MK/4);
  - 15 instruments without structural evidence;
  - 7 text blocks after an imprint.
- **Stage 3:**
  - the public `cik_ing_*` API with the versioned ABI;
  - witness v2, binding the partition digest, the region, the view version (`cik-view/1`)
    and the source conditions;
  - `--region` and the conditions become mandatory, and baseline mode explicit.
- **Stage 4:** the Lean models, including ownership and the view map.

## Provenance

| File (data directory) | SHA-256 |
| --- | --- |
| `eval/a2c5/ingest/summary.json` | `efbb19cf559af75dde7e4ea5732fa365bfd89f5e2e6b64b9a49a7af90a858684` |
| `eval/a2c5/ingest/differential.json` | `6db95a8a5026f925ea4a89181f7ca167c7630b8af91355f183b69c628a01fa9e` |
| `eval/a2c5/ingest/partitions.jsonl` | `420678eb035c0ae9a91a050e66710f78ba4d5785d9f865bc2f10db63b753089d` |
| `eval/a2c5/stage2/views/mk/instruments/index.jsonl` | `183cd6a4a94a78c9e442906771fe430f2e6703498122e0756e615e141b926c36` |
| `eval/a2c5/stage2/run/records.jsonl` | `9bfd2dc4678c38dabff53a28b1441dd6db2bc7ea8436a4995ded6e66e417d57a` |
| `eval/a2c5/stage2/run/stage2-gate.json` | `d22cdd3f6a3c208ebd09430aeea66947adacf9113c529c960edb187c9eb096b4` |
| `eval/a2c5/stage2/isolation.json` | `30b232cb60d7715443d051897358bfba888bc0e7092603ffd6fb2f45107b3239` |

**Earlier outputs kept:**
- `ingest-v2/`: the source-conditions receipt's partitions;
- `ingest-run2/`: between the two verifier fixes;
- `stage2-run1/` to `stage2-run3/`: before the fixes, and the view-file run.

**Produced at this commit:**

```
tools/ingest_corpus.py
tools/view_run.py --out eval/a2c5/stage2/views
tools/corpus_run.py --regions --data …/views --out …/run-nowit
tools/identity_witness.py --run …/run-nowit --data …/views --out …/witness
tools/corpus_run.py --regions --data …/views --witnesses …/witness --out …/run
tools/stage2_gate.py --run …/run
tools/isolation_corpus.py
```
