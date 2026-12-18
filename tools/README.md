# Tools

Development tools: Python standard library only (plus Poppler's `pdftotext`
for `mk_text.py`), never a runtime dependency. Data they download or derive
lives outside the repository, by default in `~/artalis.io/data/citation-kane`.

| Tool | Purpose |
| --- | --- |
| `check_gold.py` | Validate gold files against [docs/gold-format.md](../docs/gold-format.md) |
| `synth_citations.py` | Generate the synthetic gold set from the citation grammar (deterministic seed) |
| `mark_gold.py` | Turn hand cases written with ⟦…⟧ / ⟪…⟫ markers into gold records |
| `mk_fetch.py` | Fetch Magyar Közlöny issues from the official RSS feed, politely, with a manifest |
| `mk_text.py` | Extract text from the fetched PDFs with `pdftotext` |
| `extraction_receipt.py` | A2c.5: one receipt per issue for PDF to text (digests, page counts by `pdfinfo`, per-page accounting, the declared transformations and omissions, trust assumptions T1–T3) |
| `ingest_corpus.py` | A2c.5: run the C boundary verifier (`build/ingest-dump`) over the archive and check its gates: conservation, the regression material, splitter mutants, metamorphic cases, extraction binding; the splitter's index as an untrusted comparison |
| `cr_differential.py` | A2c.5: the carriage-return differential: every affected issue in four variants (as extracted, newline step only, spaces only, repaired) through the verifier, splitter, segmenter and amendment parser; every difference, compared in visible characters; with `--views` (A2c.6 A7): through ingest, views, the kernel and policy-2 qualification instead, with the gate |
| `boundary_differential.py` | A2c.6 D: two partition runs compared issue by issue; every changed region, each change block checked from the text against the boundary fix that explains it |
| `garbled_exposure.py` | A2c.5: where each garbled page lies, and which application-qualified records depend on one, directly or through their instrument |
| `view_run.py` | A2c.5 stage 2: the established partition regions as instrument views (`ingest-dump --views`, cleaning `cik-view/1`), with an index in the splitter's format and each region's source conditions |
| `stage2_gate.py` | A2c.5 stage 2: records read from views against the baseline: the wrong commencements fixed, the positive controls unchanged, qualification populations by reason |
| `isolation_corpus.py` | A2c.5 stage 2: record-level isolation on sampled adjacent pairs: exchanged, entry removed, heading removed |
| `identity_witness.py` | The identity-witness provider: version-1 witnesses for the baseline; `--v2` version-2 witnesses (policy `cik-qualify/2`) with each key's evidence type, bound to the partitions, and the expected partition digests for `amend-dump --partitions` |
| `coverage_inventory.py` | A2c.5: every baseline record no longer read (with its region's reason), every record a source condition holds, and every recovered record by mechanism and instrument |
| `qualification_waterfall.py` | A2c.5 stage 3: where each record stops under policy 2: the cumulative tiers, each tier alone, every overlap, identity by reason |
| `witness_invalidation.py` | A2c.5 stage 3: version-1 witnesses, re-segmented issues and moved intervals invalidate every dependent witness, on a corpus sample |
| `uncovered_accounting.py` | A2c.6: classify every amendment formula with no parser record (amend-dump's `uncovered_formula` lines) into non-amendment, missed, unsupported, ambiguous or unknown target; write the reconstruction-dependency artefact; draw and score an adjudicated sample |
| `a2c6_audit_sample.py` | A2c.6: the independent audit's freeze record, sampling manifest and blind packets (record strata U, D, E, C, R; instrument-level representative and targeted), deterministic, fixed before any reading ([pre-registration](../docs/design/a2c6-audit-preregistration.md)) |
| `mt_base_fidelity.py` | A3 Phase 2.1 correction 4: lost word spaces in a frozen view corrected only where the PDF word geometry (`pdftotext -bbox-layout`) and the lexicons agree, with a source-preserving evidence log and byte map; the word lexicon, the split-tree accounting check, the control sample and its score ([receipt](../docs/validation/a3-p21-base-fidelity-2026-12-18.md)) |
| `a3_members_check.py` | A3 Phase 2.1 container membership: the part, chapter and subtitle the engine places each base unit in (`amend-apply --members`, by document order) against the independent gazette hierarchy; needs data outside the repository |
| `label_mk.py` | Build gold records from labelled Magyar Közlöny excerpts (by exact substring) |
| `harvest_short_titles.py` | Collect `(a továbbiakban: …)` definitions of laws as abbreviation-table candidates |
| `score.py` | Score `cik-scan` on gold sets: full level or instrument level (C1); `--gates` fails below the 0.1.0 gates (`make gates`) |
| `build_abbrev_table.py` | Build `data/abbreviations.json` from the candidates and `data/abbreviations.hand.json` by fixed review rules |
| `gen_abbrev_builtin.py` | Generate `src/scan/abbrev_builtin.h`, the compiled-in table, from `data/abbreviations.json` (`make abbrev-table`; `make check` verifies it is current) |
| `check_abi.py` | Compare the ABI probe's output with `test/fixtures/abi-<major>.json`, and require the probe to cover every public member and constant (`make abi-check`) |
| `check_exports.py` | Require the export list, the header's `CIK_API` functions and the shared library's exports to agree, and the static archive to stay in `cik_` (`make abi-check`) |
| `lint.py` | Library boundaries: no stdio, exit, environment, direct allocation or non-C11 calls in `src/`; header and CLI includes (`make lint`, with `--self-test`) |
| `format.sh` | clang-format 22.1.8 over the handwritten C (`make format`; `--check` in `make lint`) |
| `fuzz_seeds.py` | Write the gold texts and fixture lines into libFuzzer corpus directories (`make fuzz`) |
| `formal.py` | Run the formal checks of `formal/`: source-map review, CBMC, Lean tables and proofs, one job at a time with memory and time caps (`make formal-check`); `--fetch` the pinned Lean |

`make gold-check` builds the generated sets into `build/gold/` and validates
them with the committed `test/gold/mk_sample.jsonl`.
