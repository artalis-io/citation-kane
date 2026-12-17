# A2c.6: provenance of the inserted spaces in payloads, 2026-12-18

A pre-freeze requirement of A2c.6. The [stage-1 receipt](a2c6-stage1-boundary-cr-2026-12-18.md)
(A7) found that the extraction's space repair can corrupt a payload: in R/2016/EMMI/21 § 2 a)
and b) (issue 2016-125) a space inserted between two opening quotation marks ("az„„A" became
"az „ „A") truncated the new text. The [development qualification](a2c6-development-qualification-2026-12-18.md)
(§ 9) held those records only by coincidence (the inventory), because an inserted space was not
payload provenance. This receipt reports the change that makes it provenance and what it does to
the corpus. Measured on 2026-12-17 on macOS (Apple clang, arm64). Lean and CBMC were not run.

## 1. What was built

**The mapping.**
- The repair map stays the issue's own: `mk/text-repair/ISSUE.json` (`tools/mk_text.py --respace`).
  Its offsets are characters of the newline-normalised source text.
- The caller reads it (the library does no file I/O). `amend-dump --repair FILE`:
  - checks that its `repaired_sha256` is the issue text's SHA-256;
  - converts the k-th offset to a byte offset of the repaired text (character `offset + k`);
  - checks that each such byte is a space.
- `cik_pl_repairs_view` (`src/payload`) maps those issue offsets through the view's source map
  (cik-view/2 segments) to view offsets. An insertion the view removed (furniture, a footnote) or
  replaced by a garbled page's marker has no view byte. A copied byte that is not a space fails.
- The map's digest is the SHA-256 of the map file.

**The reading.** `cik_pl_provenance` names every insertion in a text field's envelope: its
spans, the gaps between them, and outwards across whitespace, quotation marks and brackets.

| Class | Where | Policy 1 |
| --- | --- | --- |
| OUTSIDE | beyond the payload's delimiting marks: a run of marks touches the payload's first (last) token with no whitespace, and the space separates that run from a character that is neither whitespace nor a mark ("a„P" → "a „P", "P”szöveg" → "P” szöveg") | accepted |
| BOUNDARY | any other place outside the payload's tokens: between two marks, between a mark and the payload, in leading or trailing whitespace, between spans | refused |
| WORD | inside the payload, between two letters | refused |
| QUOTE | inside the payload, next to a quotation mark | refused |
| PUNCT | inside the payload, after `, ; : . ! ? ) ]`, before a letter or digit | refused |
| OTHER | inside the payload, anything else, or a byte that is not a space | refused |

More than 16 insertions in one field are refused whatever their class.

**The rule (`cik-repair-policy/1`) and why.**
- An OUTSIDE insertion is no payload byte. The mark run and the payload's bytes are what they
  were without it.
- Every insertion inside a payload is a byte the print may or may not have. The text does not
  decide it: a glued pair "azegyéb" and a split word "szak képzettséggel" have the same
  characters, and the lexicon holds no word forms. So none is accepted, though every one read
  in the sample below was right.
- Every other boundary insertion can move a quotation's delimiters, as in EMMI/21.

**Qualification.** Policy 3 gains `Q_PRE_PAYLOAD_REPAIR` (bit 29). It is set when a field has a
refused insertion, and holds an identity-qualified record at identity.

**Witness invalidation.** `cik-record/3` binds the following for every record with an insertion
in a field's envelope, accepted ones included:
- the policy version;
- the map's digest;
- every insertion: its offset, class and verdict.

A new map or policy therefore invalidates exactly those witnesses. A record without insertions
keeps the digest it had: its witness replays.

**Files changed:**
- `src/payload/payload.{h,c}`: only new functions (`cik_pl_repairs_view`,
  `cik_pl_provenance`, `cik_pl_ins_class_name`) and new types. `cik_pl_read`,
  `cik_pl_render` and the lexicon are unchanged. `payload.c` now includes `ingest.h`.
- `src/qualify/qualify3.{h,c}`:
  - `q_payloads` gains `prov[4]` and `repair_digest`;
  - `cik_q_payloads` takes the repairs (NULL for none);
  - `cik_q_payload_pre` can return `Q_PRE_PAYLOAD_REPAIR`;
  - `Q_PRE_INTEGRITY` includes it;
  - `cik_q_ids3` binds the repair evidence as above;
  - new `cik_q_payload_repaired`.
- `src/ingest` is unchanged.

## 2. The corpus

**Configuration:**
- the corpus, views, lexicon and partitions of the development qualification (`eval/a2c6/devq`);
- every issue's repair map (2,775 maps, 490,519 inserted spaces);
- version-2 witnesses issued afresh on a run without witnesses (`identity_witness.py --v2`,
  same counts as devq: 299,612 witnesses).

The run has the same 378,018 records as `devq/run3`, matched by text, span, group and member.

**Insertions in the envelope of some field, all records (113,911 records):**

| Class | Insertions |
| --- | ---: |
| OUTSIDE | 281,313 |
| WORD | 31,218 |
| PUNCT | 4,448 |
| OTHER | 2,907 |
| QUOTE | 2,796 |
| BOUNDARY | 1,851 |

**Application-qualified records of run3 (128,323):**
- 43,599 have an insertion in a field's envelope;
- 42,023 have only OUTSIDE insertions;
- 1,576 have a refused one, in 652 issues.

| Refused classes of the record | Records |
| --- | ---: |
| BOUNDARY | 759 |
| QUOTE | 372 |
| WORD | 160 |
| PUNCT + WORD | 127 |
| OTHER + PUNCT + WORD | 84 |
| OTHER + WORD | 46 |
| PUNCT | 8 |
| OTHER | 8 |
| BOUNDARY + QUOTE | 4 |
| OTHER + PUNCT + QUOTE + WORD | 4 |
| one each: OTHER + PUNCT, PUNCT + QUOTE + WORD, OTHER + QUOTE + WORD, BOUNDARY + WORD | 4 |

Their insertions:

| Class | Insertions |
| --- | ---: |
| OUTSIDE | 110,594 |
| WORD | 2,717 |
| QUOTE | 1,050 |
| BOUNDARY | 772 |
| PUNCT | 392 |
| OTHER | 300 |

**The 772 BOUNDARY insertions of those records:**

| Shape | Insertions | Example |
| --- | ---: | --- |
| before an opening mark that whitespace separates from the payload | 719 | "az„ , illetve”" → "az „ , illetve”" |
| after a closing mark that whitespace separates from the payload | 43 | "Kincstár) ”szöveg" → "Kincstár) ” szöveg" |
| between two marks | 6 | "alkalmatlan””" → "alkalmatlan” ”" (the EMMI/21 shape, at a closing pair) |
| between a payload's final period and a block's closing mark | 4 | "kiállítva”.”" → "kiállítva”. ”" |

**Inside the payload (WORD, QUOTE, PUNCT, OTHER).** 48 were read (from the first probe, every class): each
split a glued word pair, or a word from punctuation, a digit or a quotation mark, in the way the
print does. None was found wrong. They are refused because the rule cannot tell them from a
wrong split, not because any was shown wrong.

**Before the rule was fixed.** A first probe classed every insertion outside the payload's
tokens as BOUNDARY. That reading refused 43,459 of the 128,323 records (34%). In 110,576 of
its 111,366 boundary insertions (99.3%), the space was beyond an intact mark run: the OUTSIDE
class above.

## 3. Effect on qualification

| Level | run3 | This run |
| --- | ---: | ---: |
| Qualified for application | 128,323 | **126,704** |
| Identity verified | 17,891 | 19,510 |
| Structurally verified | 153,398 | 153,398 |
| Refused | 78,406 | 78,406 |

**The 1,619 records that left application:**
- 1,576 by `Q_PRE_PAYLOAD_REPAIR`;
- 43 by instruction atomicity: a sibling of their instruction was refused for its repair. 31
  of them have no insertion of their own; 12 have only accepted ones.

No record entered application. No other record changed level. Every change is this rule's.

**The collateral (records whose payload was right but is now held):**
- At most 1,619 records (1.26% of 128,323).
- The 3 EMMI/21 records are known wrong.
- The 6 mark-pair and 4 period-mark boundary records are the EMMI shape and were not
  adjudicated.
- The 719 "„ ," records are the largest single component.

## 4. Regression material

`test/regress/a2c6-transformation-integrity.json`, `payload_provenance`:
- Both EMMI/21 § 2 cases now name `expect_insertion_classes` (BOUNDARY, QUOTE).
- `tools/a2c6_regress.py` passes such a case only if every record of the carrier:
  - fails `Q_PRE_PAYLOAD_REPAIR`;
  - is below application;
  - has a refused insertion of a named class.
- Being held by another reason (here the inventory) no longer passes. The tool passes each
  issue's repair map to amend-dump.

**Run with this run's witnesses:**
- 16/16 critical;
- 30/30 incomplete carriers;
- 45/45 controls;
- 2/2 payload provenance;
- 15/15 retrospective;
- `--strict 3` passes.

Each EMMI/21 § 2 record has new-text insertions BOUNDARY (before "„ „") and BOUNDARY (between
the marks). Its old text has one OUTSIDE insertion.

**Unit tests (`test/test_integrity.c`):**
- Adversarial cases, all refused:
  - the EMMI shape (insertions before and between two opening marks), BOUNDARY;
  - the same with the whole outer quotation as the payload, QUOTE;
  - a word split inside a payload ("szak képzettséggel"), WORD;
  - after a comma, PUNCT;
  - between a digit and a letter, OTHER;
  - a leading space inside the span, BOUNDARY;
  - between two closing marks, BOUNDARY;
  - a mark with whitespace before the payload, BOUNDARY;
  - a byte that is not a space, OTHER;
  - more than 16 insertions.
- Positive controls:
  - no insertions;
  - no map;
  - an insertion far from the field (not counted);
  - OUTSIDE before an opening mark and after a closing one;
  - OUTSIDE before a run of two marks.
- The mapping through a real view:
  - an insertion outside the region is dropped;
  - offsets that are not ascending fail;
  - a mapped byte that is not a space fails.
- `cik-record/3`:
  - a new map changes a record with a refused insertion, and one with an accepted insertion;
  - a record without insertions keeps its digest under any map;
  - `Q_PRE_PAYLOAD_REPAIR` holds a record below application.

## 5. Limits

- The rule refuses every insertion inside a payload. A word lexicon could accept a WORD split
  (both words attested, the glued form not). It was not built: the current lexicon
  (cik-lexicon/1) holds only hyphen forms. That would recover at most the 160 WORD-only records.
- The provenance covers a record's text fields only. A repair elsewhere can still change what
  the kernel reads: a subtitle recognised, a target read only on repaired text (A7: 22 + 12 +
  1 differences). This change does not cover those.
- The caller must pass the map. Without `--repair`, an issue's text is taken to have no repair,
  and amend-dump cannot tell. `corpus_run.py` (policy 3) and `a2c6_regress.py` pass it whenever
  the map exists. `corpus_run.py --no-repairs` reproduces runs made before this change.
- The OUTSIDE rule rests on the delimiting mark run being unchanged. The quotation scanner
  (`src/quote`) was not modelled against it. Its evidence is the corpus and the A7 differential.
- The formal models of `src/payload` and `src/qualify/qualify3.c` (stage 4) predate this change.

## Checks (macOS arm64, this commit)

| Check | Result |
| --- | --- |
| `make -j8 check` | pass |
| `make lint` (clang-format 22.1.8) | pass |
| `make abi-check` | pass (no public API change) |
| `make abbrev-check` | pass |
| `make CC=gcc-14 BUILD=build/gcc14 -j8 check` | pass |
| Lean, CBMC, `make formal-check` | not run (another job holds the machine's formal slot) |

## Provenance

The amend-dump binary was built from this change before a clang-format pass that changed only
layout.

| File (data directory, `eval/a2c6/space-provenance/`) | SHA-256 |
| --- | --- |
| `amend-dump` | `1e5d4e60b646476b768c4d6c5d06650cad30b491f05e4b25486066c271e62acf` |
| `run/records.jsonl` | `93f37b95cfb051630b0865a0df8b2e83e2354a6e02b03e7ad0e7a3d437803d04` |
| `run/run.json` | `45a9add2440d0e279d998a5e19c48447ce0a7c72aae4db6653958e3e02bffbdb` |
| `run-nowit/records.jsonl` | `45c0f42a247b99d7d72be45b61189b6e31dba9039d31dd60829d9cd64e351185` |
| `witness/` (index `bb959d8f…`, as devq) | `index.sha256` file: `a1885655dd3cd99b70ff44abbc6e345e05d321e8edc633663c720e54cea8ec93` |
| `effect.json` (the comparison with `devq/run3`) | `e940eede8c4dfabb925ebdc9dc49a3250ce387cce3c9aa8358190ebf71372bec` |
| `regress.json` | `7d75d53d9f36ff16dde326a1357194fbf0410f403f606a03b275872ace20e5d1` |
| lexicon (`devq/lexicon.txt`, unchanged) | `9c19f4f17b8a3a026f15d70bb08c356f3917877c6a0838cf6177152fd4910e93` |
