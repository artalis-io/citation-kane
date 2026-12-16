# A2c.5 stage 4: Lean models of segmentation and qualification, 2026-12-16

Stage 4 of [the A2c.5 design](../design/a2c5-source-integrity.md) (§ 5, § 9), with the
requirements set on stage 3's acceptance:
- source conservation, ownership, view correspondence, isolation, witness invalidation,
  dependency closure and identity soundness;
- for the view's map, copied bytes, normalised bytes and removed source intervals kept
  apart, each with its provenance;
- semantic stability kept apart from witness validity;
- non-vacuity, executable Lean/C correspondence, mutation controls and explicit trust
  assumptions.

**Two new formal areas**, run by `make formal-check` like the others
([formal/README.md](../../formal/README.md)):
- [`formal/ingest`](../../formal/ingest): the partition and the instrument view;
- [`formal/qualify`](../../formal/qualify): qualification policy 2.

## A finding, fixed first: the view's map did not account for every source byte

The requirement that removed intervals carry provenance found two gaps in `cik-view/1`'s
map:
- **Removed lines were not recorded as removed.** The LF joining two kept lines mapped to
  everything between them: terminators, running headers, page numbers, footnotes. Nothing
  was lost, but removal and normalisation could not be told apart.
- **Bytes before a view's first line mapped to nothing.** A region that opens with empty
  lines or a page's running header (most do) had those bytes outside every segment.

**`cik-view/2`** (`src/ingest/view.c`, `ingest.h`) accounts for every byte of the region
exactly once, in issue order:

| Kind | | Provenance the map carries |
| --- | --- | --- |
| Copied | `ING_SEG_COPY` | the issue's bytes, byte for byte |
| Normalised | `ING_SEG_FOLD` | one character, folded (õ Õ û Û, Ę ŋ Ħ ť in 2011, a no-break space) |
| | `ING_SEG_LINE_END` | one LF for one line terminator (LF, CR, CRLF, form feed) |
| | `ING_SEG_FINAL` | the final LF, inserted (no source byte) |
| | `ING_SEG_MARKER` | `[[garbled page]]` for a garbled page's bytes |
| Removed | `ING_RM_HEADER`, `ING_RM_PAGE_NUMBER`, `ING_RM_FOOTNOTE`, `ING_RM_EMPTY`, `ING_RM_GARBLED`, `ING_RM_LINE_END` | the whole line with its terminator (or the terminator alone), and the reason |

**What else changed:**
- **Line-start boundaries are now required.** `cik_ing_view_make` refuses a region that does
  not start and end at line starts. Every one of the corpus's 61,429 partition boundaries is
  a line start, so nothing is refused.
- **The view's text is unchanged.**
  - Every stage-2 instrument view was regenerated and compared byte for byte: 0 differ,
    0 missing.
  - The 83 extra files are keyless regions the corpus runner does not write.
- **Only the map changed:** `CIK_VIEW_VERSION` is now `cik-view/2`.
  - `cik_ing_view_source`'s end offset for a line feed is now the end of its own
    terminator.
  - This changes a constant's value inside API version 2, which is not yet released; the
    ABI fixture is updated. There is no second ABI transition.
- **Corpus check of the map.** `ingest-dump --check-maps` (`test/view_check.h`, the same
  invariants as the model's `wf`) ran over every region of all 3,206 issues and each whole
  cleaned text: 64,635 views, 0 problems.

| Segments | Count | Removed intervals | Count | Bytes |
| --- | ---: | --- | ---: | ---: |
| copy | 28,059,426 | running header | 402,242 | 23,399,252 |
| fold | 1,872,454 | page number | 61,366 | 252,050 |
| line end | 26,731,847 | footnote | 12,910 | 967,818 |
| final LF (inserted) | 11 | empty line | 30,844 | 30,844 |
| garbled-page marker | 2,444 | garbled page | 9 | 9 |

## The properties and their theorems

| Property | Required guarantee | Theorems |
| --- | --- | --- |
| Source conservation | every extracted byte belongs to exactly one classified region | `partition_conservation`; `partition_classes` (each class with its evidence); `partition_boundaries` (line starts); `conservation` (every byte of a view's region in exactly one segment or removed interval) |
| Ownership | ordinary commencement evidence belongs to the carrier's instrument | `ownership`: every source offset of every view offset, as a start or an end, lies inside the region; so every span the kernel reads from the view (commencement clause, target evidence, carrier) is the region's instrument's. `seg_inside`, `rm_inside` |
| View correspondence | every retained byte maps correctly to its source position | `view_tiling`; `copy_exact`, `view_byte_source` (a copied byte is the issue's byte at its source offset); normalised: `fold_rule`, `line_end_rule`, `final_rule`, `marker_rule`, `segment_kinds`; removed: `removed_provenance` |
| Isolation | unrelated instruments cannot influence local interpretation under established boundaries | `assemble_local`: the view's text and map are a function of the lines inside the region; `annotate_pages`: a line's cleaning is decided on its page alone. Executable: 16 table pairs and about 20,000 random pairs, P ++ C ++ S against C, every view equal up to the shift |
| Witness invalidation | changed bound evidence invalidates dependent witnesses | `invalidation_partition`, `invalidation_interval`, `invalidation_index`, `invalidation_record`, `invalidation_target_partition`, `version_fails_closed`, `no_witness` |
| Dependency closure | application qualification implies every required dependency is satisfied | `level_app_iff` (application exactly when supported with no failing reason); `closure`: established source and verified view, a version-2 witness bound to record, text, place, instrument, index, partition and interval, the own key and every target confirmed by trusted evidence (an index row in its issue's expected partition), no open precondition. `source_blocks`, `unverified_blocks` (boundary uncertainty) |
| Identity soundness | designation-only evidence cannot establish identity qualification | `identity_soundness`, `designation_only_excluded`; `untrusted_excluded` (catalogue or correction evidence the consumer does not trust) |

**Semantic stability and witness validity are separate theorems:**
- **Semantic stability:** `region_view_stable`. A region's view is a function of the
  text, its interval and the year, whatever the rest of the partition. Re-segmenting the
  issue (refining an unresolved region, say) leaves an unchanged instrument's view, and
  so its records, unchanged.
- **Witness validity:** `stale_after_resegmentation`. The same re-segmentation gives the
  issue a new partition digest, and the witness bound to the old digest stops qualifying
  the unchanged record. `reissued_restores`: a witness re-issued for the new partition
  restores exactly the same verdict.
- **Both on one record:** `resegmentation_witness` (no axioms) shows application, then
  structural, then application again.

**Non-vacuity:**
- **ingest:** `coverage` shows the C's table output reaches every segment kind, every
  removal reason, refused regions, and partitions with contents, parts, furniture, the
  imprint, established instruments and unresolved regions.
- **qualify:** `coverage` shows rows at every level. `witness_levels` gives one record at
  each level.

**Axioms:**
- Every table, coverage and witness theorem depends on no axioms (`decide`, checked by the
  runner).
- Every general theorem uses only `propext` and `Quot.sound`. Three proofs first pulled in
  `Classical.choice` through `omega` on conjunctions; they were rewritten without it.

## Correspondence with the C

| Area | Tables (`decide`) | Executable differential (`lean --run`) | C mutants, each rejected in the named theorem |
| --- | --- | --- | --- |
| ingest | 979 rows: every one-line text of a 14-line alphabet with every terminator, region and year; page layouts for furniture, footnotes and garbled pages; random texts; 16 isolation pairs; 49 synthetic issues' partitions. The one-line rows include `cik_ing_view_source` at every offset | 100,000 random views, isolation pairs and partitions, with the source map at every offset: 0 disagreements | fold as copy, removal unrecorded, a line end mapped over removed lines (`cik-view/1`), page numbers kept, a six-line footnote window, source map off by one: `viewTable`. An instrument without its contents entry, an unresolved region without a reason: `partTable` |
| qualify | 488 rows: every evidence kind of a target with and without its reference, issue and expected partition, under every trust setting; each witness binding and expectation broken in turn; support, times, preconditions; each source condition | 100,000 random cases: 0 disagreements | designation-only qualifying, partition unchecked, interval unchecked, a target's partition unchecked, catalogue trusted by default, source ignored, version 1 accepted: `table` |

**The corpus:**
- **Partitions:** `tools/partition_formal.py` runs every corpus partition through the
  model's `partWf`, as rows of `IngestRun.lean`, with each issue's real line starts:
  3,206 issues and 61,429 regions, 0 failures.
- **Maps:** `ingest-dump --check-maps` covers the map invariants, as above.

**Runtime and memory** (one job at a time, 6 GB cap):

| Area | Lean time | Peak memory | Mutants |
| --- | ---: | ---: | ---: |
| ingest | 44 s | 2.4 GB | 8, about 4 min |
| qualify | 13 s | 2.0 GB | 7, about 1.5 min |

**`tools/formal.py`** gains `sources` in `checks.json`: library files linked with a driver,
since the partition needs the scanner.

## Trust assumptions (stated, not discharged)

- **Digests:** equal SHA-256 digests stand for equal records, texts, partitions and indexes.
  `qualify` models a digest as a number.
- **The witness issuer:** `tools/identity_witness.py` assigns each key's evidence kind.
  `qualify` proves what policy 2 does with the kinds, not that the issuer assigns them
  correctly: `index_confirmed` only for an established region in an issue with a receipt.
  Stage 3 measured that propagation: 264 records stop on an unestablished target.
- **The extraction:** T1–T3 of the design (§ 9); the models start from the text.
- **Boundary detection:** proved invariants are the partition's shape, not that each
  boundary is where its instrument begins. That stays empirical: contents agreement, the
  metamorphic suite, blind audits (stage 5).
- **The cleaning rules:** the model fixes what the C does (`cik-view/2`); whether the
  splitter's rules are right was measured by the stage-2 differential.
- **The tools:** Lean's kernel, its compiler for `lean --run`, the C compiler.

## Limits

- **Isolation is proved at the view's assembly.**
  - Proved: lines outside the region are inert, and cleaning is page-local by
    construction.
  - Checked executably, not proved for every text: that the view of a region in
    P ++ C ++ S equals C's, shifted.
  - Lines on a page the region shares with a neighbour can still change which of the
    region's lines count as page furniture. This is the stage-2 page-level artefact. The
    view's bytes are still the region's own.
- **Ownership covers spans read from the view.** That the kernel picks the right clause
  among the instrument's own is the commencement area's and the audits'.
- **The tables and differentials are bounded.** The general theorems are about the
  models.

## The designation-only count against the net reduction

`tools/qualification_reconcile.py`, stage 2 against stage 3: 378,018 records joined one to
one by record digest. The result, `eval/a2c5/stage4/reconciliation-stage2-stage3.json` in
the data directory, satisfies its identities.

| | Records |
| --- | ---: |
| Application-qualified, stage 2 | 288,306 |
| Application-qualified, stage 3 | 140,975 |
| **Net reduction** | **147,331** |
| Lost: a target known by its designation only | 147,077 |
| Lost: a target unestablished, nothing else (source integrity propagated) | 254 |
| Gained | 0 |

| Records with a designation-only target (stage 3) | Records |
| --- | ---: |
| All | 153,067 |
| Of which the only identity reason (the waterfall's figure) | 152,978 |
| Also the own key not index-confirmed | 87 |
| Also the own date disagreeing | 2 |
| Application-qualified at stage 2 (lost through designation-only) | 147,077 |
| Not application-qualified at stage 2 (already held) | 5,990 |
| held there by an incomplete group | 4,685 |
| by a source condition | 1,031 |
| by a target's commencement | 215 |
| by an incomplete group and a source condition | 50 |
| by second-order and other preconditions | 7 |
| structural there (own date) | 2 |

So 152,978 + 89 − 5,990 + 254 = 147,331.
- **The 5,647 difference** between the designation-only count and the reduction is
  records already held at stage 2 (5,990), offset by multi-reason records (89) and by
  losses that are not designation-only (254).

## Carried forward

- **Unchanged and still reported:** the carriage-return differential and the comprehensive
  baseline audit (`a2c5-source-conditions`, 1e3825e).
- **Still held:** no merge, A2c.2b, qualification freeze or fresh reserve.

## Provenance

| File (data directory) | SHA-256 |
| --- | --- |
| `eval/a2c5/stage4/map-check.jsonl` | `69c029e1f1a095a30df70455e2443fde9614911762b9fc3f654daa19998fd100` |
| `eval/a2c5/stage4/partition-formal.json` | `b54fb5a5cae0d570e17ec4ada3e6705eba54058ec82bba9bdd8ef6c795cbf69f` |
| `eval/a2c5/stage4/reconciliation-stage2-stage3.json` | `be89c005adaf3c8d9747eb17802f5ed0e7959e7f217f3f8559da2dfcd5a96780` |

**Produced at this commit:**

```
ls mk/text-raw/*.txt | xargs -n 50 build/ingest-dump --check-maps > eval/a2c5/stage4/map-check.jsonl
tools/partition_formal.py            # eval/a2c5/ingest/partitions.jsonl through IngestRun.lean
tools/qualification_reconcile.py --before eval/a2c5/stage2/run --after eval/a2c5/stage3/run \
    --out eval/a2c5/stage4/reconciliation-stage2-stage3.json
make formal-check FORMAL_ARGS="--area ingest --area qualify"
```
