# A2c.6 stage 1: the boundary grammar fixes (D) and the carriage-return differential through the current pipeline (A7), 2026-12-18

Two items of stage 1 of [the A2c.6 design](../design/a2c6-transformation-integrity.md)
(§ 3 A7, § 6 D). The other stage-1 items (C1, A1–A3) are not in this receipt. Measured on
2026-12-17 on macOS (Apple clang, arm64); Lean and CBMC were not run.

**Preserved.** The stage-5 outputs (`eval/a2c5/stage5/`) and the 2026-12-16 CR differential
(`eval/a2c5/cr-differential/`) are unchanged. A build of 8283ebb reproduces the stage-5
partitions byte for byte (0 of 3,206 issues differ), so every partition change below is
this change's.

## D. The two boundary grammar defects

### What changed in `src/ingest/ingest.c`

| Fix | Rule |
| --- | --- |
| **Own annex** | A contents item without an address key (a court or electoral decision listed without a date) is located by its identifier on its page. A line that is the caption of the preceding instrument's own annex is no longer a candidate: the caption names an instrument by key (through the scanner), and the nearest region start before it is that instrument's established heading, with nothing between. Any weaker evidence leaves the old behaviour: a caption naming another instrument of the issue, an instrument of another issue, a designation without a key, or one with another instrument between stays where it was |
| **"vármegyei" part heading** | The part-heading grammar gains "A fővárosi és vármegyei kormányhivatal vezetőjének" (the 2023 rename), beside the "megyei" form, which is unchanged |

The caption parser of the existing "annex of another instrument" check is factored out
(`annex_caption`) and shared; that check's behaviour is unchanged.

**The mechanism of the own-annex defect** was not the caption itself but a location: in each
of the 7 cases the keyless entry's identifier matched inside the caption ("2/2013." in
"132/2013.", "1/2017." in "351/2017.", "4/2024." in "14/2024.", "1/2025." in "1001/2025.",
"1/2020.", "3/2015.") on an annex page with no printed page number. The annex then became an
`other` region, and the decision's own heading, no longer claimed, fell into unresolved
text or into the previous decision's region.

### Tests (`test/test_ingest.c`, in `make check`)

| Test | Cases |
| --- | --- |
| `test_own_annex` | Positive: the caption of 31/2014's own annex, after its region, with a keyless Kúria entry "1/2014." whose identifier the caption contains: the annex belongs to R/2014/KORM/31, the decision is located at its own heading, nothing missing. Adversarial, each must stay an `other` region and leave the preceding instrument established and ending at the caption: a caption naming the issue's later decree (41/2014); an instrument of another issue (21/2014. (II. 10.)); 31/2014 after 41/2014's region (another instrument between); a designation without a key |
| `test_county_part_heading` | Positive: "VI. A fővárosi és vármegyei kormányhivatal vezetőjének" and the old "X. A fővárosi és megyei …" control, each with its second line, end the preceding decree as a part region. Adversarial: the same words as body lines, without the numeral, or with words after them, do not split the decree |

Against the library at 8283ebb the two positive tests fail (4 expectations); the adversarial
cases pass on both, as fail-closed controls should.

### The corpus differential

`tools/ingest_corpus.py` at the fix over all 3,206 issues: every gate passes (conservation
3,206; regression 46/46; the six splitter mutants; metamorphic 565/565 ×3; extraction binding
3,201). `tools/boundary_differential.py` (new) compares the result with the stage-5 partitions
and checks each change block from the text: an own-annex block must absorb only keyless
`other` regions opening with a caption whose number, year, kind and issuer are the
instrument's key; a relocated block must start each new `other` region at a line holding the
identifier of a keyless entry the absorbed caption contained; a county-part block must open
with the "vármegyei" heading.

**7 of 3,206 issues change; 61,408 of 61,429 regions are unchanged; 14 change blocks, 0
unexplained.**

| Issue | Fix | Change |
| --- | --- | --- |
| 2013-073 | own annex | R/2013/KORM/132 [50317,57438) absorbs other [57438,163575) (its annex 1) |
| 2013-073 | relocated | unresolved H/2013/PJE/2 [361201,374972) → an empty unresolved region at 361201 and other [361201,374972), the decision "A Kúria 2/2013. (V. 9.) PJE határozata" (its dated heading has no contents entry; 2013-034 already has this shape) |
| 2015-103 | own annex | R/2015/KKM/3 [310096,326801) absorbs other [326801,346358) |
| 2015-103 | relocated | other [346385,371583) splits at 358700, "A Kúria 3/2015. PJE jogegységi határozata" |
| 2017-194 | own annex | R/2017/KORM/351 [32752,36294) absorbs other [36294,41329) and [41329,52661) (annexes 1 and 2) |
| 2017-194 | relocated | unresolved [58984,85652) → part "VII. A Kúria határozatai" + other "A Kúria 1/2017. KMPJE …" |
| 2017-194 | relocated | other [85652,107576) splits at 96948, "A Kúria 1/2017. PJE …" |
| 2020-221 | own annex | R/2020/PTNM/1 [1046,3284) absorbs other [3284,5731) |
| 2020-221 | relocated | unresolved [7707,28045) → part "VIII. A Kúria határozatai" + other "A Kúria 1/2020. KPJE …" |
| 2023-175 | county part | R/2023/IM/18 [617,2629) → [617,2512) + part [2512,2629) |
| 2024-061 | own annex | R/2024/EKM/14 [345085,465968) absorbs other [465968,603549) (annex 2) |
| 2024-061 | relocated | other [875163,998072) splits at 903130, "A Kúria 4/2024. JEH határozata" |
| 2025-002 | own annex | H/2025/KORM/1001 [226980,228183) absorbs other [228183,233521) |
| 2025-002 | relocated | unresolved [236474,258662) → part "X. A Nemzeti Választási Bizottság határozatai" + other |

So the 7 captions of the regression file are all absorbed by their own instrument, and the
relocations repair three decisions' regions that were unresolved and three that were merged
into a neighbouring decision.

| Measure | Stage 5 | After |
| --- | ---: | ---: |
| Instruments established | 42,298 | 42,298 |
| Part / other regions | 8,887 / 797 | 8,891 / 797 |
| Unresolved regions | 126 | 123 |
| Unresolved bytes | 0.2683% | 0.2574% |

**Two corrections to the design's census.**
- The corpus has **one** "vármegyei" part heading, in 2023-175, the issue of R/2023/IM/18.
  The regression file names 2023-052 for it. The "10 heading lines in 8 issues" (§ 6) are
  body lines that begin "fővárosi és vármegyei kormányhivatal" (2023-030:474, 2023-052:364,
  2024-080:825, 2024-084:3517, 3586, 9813, 2024-098:9627, 2024-114:10119, 2025-074:6529,
  2025-089:1999). None is a heading, and none of those issues changed.
- In stage 5 the "vármegyei" heading's two lines did not end R/2023/IM/18's region; they were
  its last lines. Now they are a part region of their own.

**Records** (`amend-dump --region` on every keyed instrument of the 7 issues, 103
instruments, before and after, no witnesses): no record's operation, targets, texts,
support or verdict changed.
- The 78 records of the 5 instruments whose views changed (KKM/3 1, KORM/351 4, PTNM/1 2,
  IM/18 2, EKM/14 69) get new text and record digests, so their stage-5 witnesses no longer
  bind (witness invalidation, by design).
- R/2017/NGM/38 § 11 and R/2020/ITM/36 § 1 lose `Q_SRC_UNRESOLVED`: their regions adjoined
  the formerly unresolved text.
- **R/2020/PTNM/1 § 2, the annex replacement, is still refused** (`unsupported_target`:
  "unaddressable", "unrecognized"): the kernel does not address an annex as a target. The
  regression file's "its annex replacement (§ 2) is then supported" does not hold. That is
  not a boundary fault.

### The formal model

`formal/ingest` covers `src/ingest/ingest.c`. Reviewed against `IngestDefs.lean`:
- `partWf` states that the regions tile the text, each class carries its evidence, and every
  boundary is a line start.
- Neither fix creates a boundary anywhere but a heading's line start. The own-annex rule only
  removes a candidate location. The new part heading is a part region with no evidence and
  no `why`. An instrument that absorbs its annex keeps its key and evidence.
- The model does not describe the heading grammar, so it still describes the C.

The driver (`formal/ingest/driver.c`, built as `tools/formal.py` builds it) exports exactly
`IngestData.lean` (116,473 bytes, equal), so the table is not regenerated.
`tools/formal.py --review --area ingest` records the new hash. Not run here: Lean, CBMC,
`make formal-check` (formal jobs are serialised on this machine), and
`tools/partition_formal.py`, which needs `lean --run`. Instead, a Python transcription of
`partWf` over all 3,206 new partitions (61,430 regions) finds 0 failures. That is not the
Lean check.

## A7. The carriage-return differential through the current pipeline

`tools/cr_differential.py --views` (new mode; the splitter mode is unchanged) runs the 312
CR issues (193,597 CRs, 58,613 recorded inserted spaces) in the four variants. Each variant
goes through:
- the boundary verifier (partition);
- the views (`ingest-dump --views`);
- the kernel and policy-2 qualification on each keyed region (`amend-dump --region`).

Without witnesses a record is at most structurally verified. The receipt's conditions are
passed as 0 to every variant. Everything is compared in visible characters, nothing
sampled:
- the partitions;
- every view, byte for byte;
- every record field;
- the rendered payloads, the new text's raw view bytes and the carrier's extent;
- the verdict: level, reasons and every reason.

Anchor: the repaired variant is `mk/text-raw` byte for byte.

| Variant | Views | Records | Structurally verified | Refused |
| --- | ---: | ---: | ---: | ---: |
| source, newline | 5,122 | 63,001 | 48,139 | 14,862 |
| spaces, repaired | 5,122 | 63,014 | 48,297 | 14,717 |

**The carriage-return step (source/newline, spaces/repaired): no difference of any kind.**
- Partitions are identical.
- All 5,122 views are byte-identical.
- Every record, payload, extent and verdict is identical.

The undeclared newline normalisation has no effect on the current pipeline.

**The space repair (newline/repaired and source/repaired, identical results):**
- 0 partition differences.
- 2,103 views differ, only by ASCII spaces.
- 468 matched records have a changed field; 221 and 234 records exist on one side only.
- 7 verdict changes, 5 of them in level.

Each difference was tested against the recorded spaces: an inserted space must lie inside
the record's carrier, and the payload must be equal once spaces are removed. **47 differences
are not explained by that rule; all 47 were read:**

| Mechanism | Diffs |
| --- | ---: |
| R/2014/NFM/18: the subtitle "1. „A …" is recognised once it has its space, so later carriers end at their subtitles instead of running over them, and § 1's repeal gains its target | 22 |
| A target read only on the repaired text (refused with no target on the raw text); the space was inserted in the preceding sibling item (TV/2014/39 § 104 l), R/2015/BM/43 § 37 4., R/2015/KORM/455 § 25 c), TV/2018/126 § 96 d)–f)) | 12 |
| Refused records whose payload or verifier reading changed (NFM/45 § 21 i), j); TV/2014/16 § 269 b); EMMI/38 § 4 (1); IM/17 § 49 2.; KORM/364 § 128 a) aa), ab), ad); VM/70 § 113 b)) | 9 |
| R/2013/VM/58 § 20: qualified on both; the raw text's new_text is the subtitle name, the repaired text's the inserted sections (the repair fixes it) | 1 |
| **R/2016/EMMI/21 § 2 a) (two targets) and b): qualified on both; the repaired payload is wrong** | 3 |

**The EMMI/21 records.** The repair inserted a space between two opening quotation marks
("az„„A családi …" → "az „ „A családi …"). The kernel then reads only the inner quotation:
- new_text on the repaired text: "A családi napközi működésének követelményei";
- new_text on the raw text: "„A családi napközi működésének követelményei”című módszertani
  útmutatóban", which is right.

The stage-5 run carries the same wrong payload, structurally verified. § 2 c) of the same
instrument has new_text "módszertani útmutatóban" in both, which also looks wrong. It is not
a difference here and was not adjudicated. This belongs to the payload-fidelity work (A1–A3).

### The gate

| Gate | Result |
| --- | --- |
| 1. No record qualified on one variant with different payload bytes on another | **Pass** on the CR-step pairs (0). **Fail** literally on the space pairs: 421 violations; 410 differ only by spaces at a recorded inserted space; 11 do not (VM/58 § 20, the 3 EMMI/21 records, and 7 records qualified only on the repaired text) |
| 2. Every difference explained by the recorded space repair | **Fail** strictly: 47 differences fall outside the rule. All 47 were read and each is caused by the space repair, but outside the record's own carrier or not by spaces alone. 3 are wrong production payloads caused by the repair |

**Summary:**
- The carriage-return normalisation is clean through the current pipeline.
- The space repair is not payload-neutral for qualified records. Gate A7 as stated does not
  pass.

## Checks (macOS arm64, this commit)

| Check | Result |
| --- | --- |
| `make -j8 check` | pass |
| `make lint` (clang-format 22.1.8) | pass |
| `make abi-check` | pass |
| `make abbrev-check` | pass |
| `make CC=gcc-14 BUILD=build/gcc14 -j8 check` | pass |
| Lean, CBMC, `make formal-check`, `partition_formal.py` | not run (see above); CI runs the formal jobs |

## Provenance

| File (data directory) | SHA-256 |
| --- | --- |
| `eval/a2c6/boundary-differential/differential.json` | `7ba448eee5e00c31165ee6ccefe91dc3fb409dc8e2452664df6261e5fe51f34e` |
| `eval/a2c6/boundary-differential/ingest/partitions.jsonl` | `6f9a263ec065be26bac66e5e300832f6c33c6e22554f2f36940a3d573ddfee4e` |
| `eval/a2c6/boundary-differential/ingest/summary.json` | `7ff168f35bcfa1432c817924f3214ce0c99786d6d390fa28849b04f7369a6443` |
| `eval/a2c6/boundary-differential/records-effect.txt` | `689eb0bfbc75b6b0971f441b333d5b44fcd6fd170b49a75e1a0c77b7f8bb0740` |
| `eval/a2c6/cr-differential-views/differential.json` | `1586c9532d8697d995fdfc3811024389435f55b16329d14bdb7ae4a287d40bcc` |

**Produced:**

```
tools/ingest_corpus.py --dump build/ingest-dump --out eval/a2c6/boundary-differential/ingest
tools/boundary_differential.py --before eval/a2c5/stage5/ingest/partitions.jsonl \
    --after eval/a2c6/boundary-differential/ingest/partitions.jsonl --out eval/a2c6/boundary-differential
tools/cr_differential.py --views --jobs 4          # eval/a2c6/cr-differential-views
```
