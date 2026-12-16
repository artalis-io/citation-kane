# A2c.5 stage 3: strict identity, witness version 2, and the public segmentation API, 2026-12-16

Stage 3 of [the A2c.5 design](../design/a2c5-source-integrity.md) (§ 4D, § 4E, § 9),
with the requirements set on stage 2's acceptance:
- a qualification waterfall, with overlapping reasons counted apart;
- source integrity propagated to identity evidence;
- an explicit unresolved-coverage inventory;
- the recovered population kept apart.

**What changed:**
- **Qualification policy 2:**
  - strict identity evidence on every target and on the own key;
  - version-2 witnesses bound to the partition and to every confirmed target's partition;
  - old witnesses fail closed;
  - every dependency closed before application.
- **The public `cik_ing_*` API** under API version 2.
- **Baseline mode is explicit and never the default:**
  - `amend-dump --baseline` reproduces the baseline exactly;
  - with no mode the driver refuses to run.

## The application-qualified population

| Run | `qualified_for_application` |
| --- | ---: |
| Baseline (run-step4c; policy 1, the splitter's files) | 288,836 |
| Stage 2 (policy 1 on verified views, `Q_PRE_SOURCE`) | 288,306 |
| **Stage 3 (policy 2: strict identity, closed dependencies)** | **140,975** |

### The waterfall (cumulative, in order)

| Tier | Records remaining | Lost at this tier |
| --- | ---: | ---: |
| Records read | 378,018 | |
| Structural acceptance (the kernel accepts) | 299,612 | 78,406 |
| Source integrity (no `Q_PRE_SOURCE`) | 297,906 | 1,706 |
| Confirmed identity (version-2 witness; every target and the own key identity-qualifying) | 145,589 | 152,317 |
| Commencement (a calendar time, not its target's commencement) | 143,842 | 1,747 |
| Group completeness | 140,986 | 2,856 |
| Other preconditions (second-order, a division the grammar cannot hold) | **140,975** | 11 |

**Not read at all**, and kept in the accounting (`coverage-inventory.json`):
- 682 baseline records, 538 of them application-qualified in the baseline.
- They break down as follows.

| Why | Records |
| --- | ---: |
| The instrument's region has no structural evidence | 437 |
| On the page of a contents entry with no heading | 111 |
| A heading with no contents entry | 84 |
| No region carries the key (the heading is outside the grammar, for example R/2024/MK/4's dative issuer) | 35 |
| An annex naming another instrument | 14 |
| Text outside its instrument's established region (R/2021/KORM/177 § 10) | 1 |

### Each tier on its own (records failing it, whatever else they fail)

| Tier | Records |
| --- | ---: |
| Source integrity | 1,706 |
| Confirmed identity | 153,398 |
| Commencement | 1,971 |
| Group completeness | 7,614 |
| Other preconditions | 184 |

### Overlaps among accepted records (every combination that occurs)

| Failing tiers | Records |
| --- | ---: |
| none: qualified for application | 140,975 |
| identity only | 147,399 |
| identity + group | 4,693 |
| group only | 2,856 |
| commencement only | 1,580 |
| source + identity | 1,031 |
| source only | 610 |
| identity + commencement | 218 |
| commencement + other | 167 |
| source + identity + group | 50 |
| source + group | 14 |
| other only | 11 |
| identity + commencement + other | 4 |
| identity + other | 2 |
| identity + commencement + group | 1 |
| source + commencement | 1 |

### The identity tier by reason

| Reason | Records |
| --- | ---: |
| A target known by its designation only | 152,978 |
| A target indexed, its boundary or extraction provenance open (`unestablished`) | 264 |
| The own key not index-confirmed, and a designation-only target | 87 |
| A target that should be indexed and is not (`missing`) | 64 |
| The own key not index-confirmed (ambiguous) | 3 |
| The own date disagrees with the heading, and a designation-only target | 2 |

**Coverage can be recovered safely here, in this order:**

1. **The 152,978 designation-only records.**
   - The historical identity catalogue (design § 4F) addresses them.
   - Its evidence enters as `external_confirmed`, against a catalogue digest the consumer
     chooses to trust.
2. **The 538 unread baseline records.**
   - Recovery means establishing their regions: structural evidence, and the grammar for
     the dative issuer.
   - It must never come from loosening the verifier.
3. **The 7,614 in incomplete groups** (4,693 of them also identity), and the 1,971
   without a calendar commencement. These are the kernel's own coverage, unchanged by
   A2c.5.

## Identity evidence (design § 4D)

**Every target and the own key carry one evidence type.**

| Evidence | Meaning | Identity-qualifying |
| --- | --- | --- |
| `index_confirmed` | the key's index rows are established regions with one heading, in an issue whose extraction receipt binds the text | yes |
| `external_confirmed` | an independent catalogue's entry | yes, only when the consumer trusts that catalogue |
| `correction_confirmed` | a verified correction notice | yes, only when the consumer trusts that set of notices |
| `designation_only` | a key the index cannot hold: an EU act, the Fundamental Law, or one before the index's coverage. This is the baseline's `OUTSIDE`, now not qualifying. | no (`Q_ID_DESIGNATION_ONLY`) |
| `ambiguous` | two distinct headings share the key | no |
| `missing` | the index should hold the key and does not | no |
| `unestablished` | indexed, but only in unresolved regions, or in an issue whose extraction provenance is open | no (`Q_TARGET_UNESTABLISHED`) |

**Source integrity propagates through identity.** A record citing an instrument whose
boundary is unresolved, or whose issue has no bound extraction receipt (2010-178 to
2010-182), does not reach identity. 264 records stop on exactly that.

The target's own garbled pages, and its unresolved neighbours, are not part of its
identity evidence: its heading and its boundary are established. They hold the target's
own records (`Q_PRE_SOURCE`), not the records that cite it.

**No catalogue or correction evidence exists yet.** The library treats both as untrusted
(`Q_EVIDENCE_UNTRUSTED`) until the consumer passes the digest of a catalogue or a
correction set it trusts.

## Witness version 2 and invalidation (design § 4E, § 9)

**A version-2 witness binds:**
- the record's digest, the text's digest, its span, group and member;
- the instrument's key, the evidence type of its own key, and its index row's digest;
- the index digest;
- the instrument's issue, that issue's partition digest, and the instrument's interval;
- per target: its key and evidence type; for `index_confirmed`, its issue and that
  issue's partition digest; and the digest of its evidence reference.

**The qualification policy is `cik-qualify/2` (`CIK_QUALIFICATION_POLICY`).** The
consumer passes what it trusts (`q_expect`):
- the index digest;
- the instrument's partition digest and interval. `amend-dump --region` derives these
  itself, from the partition it builds.
- each issue's expected partition digest (`--partitions`);
- the catalogue and correction digests, if any.

**Invalidation on the corpus** (`tools/witness_invalidation.py`): a seeded 200
instruments, 5,499 records, 2,513 of them identity-verified or qualified for application.
Each change was applied in turn:

| Change | Records invalidated (to structural, with the reason) | Kept |
| --- | ---: | ---: |
| The baseline's version-1 witnesses | 2,513 (1,944 `Q_WITNESS_VERSION`, 569 with no version-1 witness at all) | 0 |
| Every other issue re-segmented (its partition digest changed) | 2,513 (`Q_WITNESS_PARTITION`) | 0 |
| The instrument's own issue re-segmented | 2,513 (`Q_WITNESS_PARTITION`) | 0 |
| The interval moved by one byte | 2,513 (`Q_WITNESS_INTERVAL`) | 0 |

**Unit tests (`test_qualify`, policy 2):** every evidence type, every binding, a trusted
and an untrusted catalogue, a missing reference, the own key, the source conditions, and
`all`, the complete reason set.

**Mutants: 34 of 34 rejected** (`tools/qualify_mutants.py`). The 11 new ones:
- a version-1 witness accepted;
- each partition check removed;
- the interval check removed;
- the own-key evidence check removed;
- designation-only, and an unestablished target, made qualifying;
- untrusted catalogue evidence accepted;
- confirmed evidence without its reference;
- a missing partition taken as a verified source;
- identity without a witness.

**Policy 1 is unchanged.** `amend-dump --baseline` with the baseline's witnesses
reproduces run-step4c: a seeded 300 instruments, all 300 identical.

## The gate

| Gate | Result |
| --- | --- |
| The 5 TV/2012/17 § 5 records commence 2012-03-31 | 5 / 5, qualified for application (their target, TV/2011/194, is index-confirmed) |
| The 268 positive controls: operation, targets, texts, commencement | 268 / 268 unchanged. Every level below application is explained by a source condition or an identity reason. |
| …qualified for application under policy 2 | 24 entries (MNB/5 1, NGM/36 10, KORM/37 2, PM/18 2, KORM/174 9) |
| Isolation over 564 corpus pairs, now with the kernel reading `--region` itself | 0 violations |
| Stage 1's gates and the 22 segmentation-fault cases | pass; every partition digest unchanged by the API refactor |

## The recovered population (for stage 5's audit)

The 1,647 records that qualified for application in stage 2 but not in the baseline are
listed, with their mechanism, in `eval/a2c5/stage2/run/coverage-inventory.json`.

| Mechanism | Stage 2 | Instruments | Qualified for application under policy 2 |
| --- | ---: | ---: | ---: |
| Previously missing target now indexed | 839 | 68 | 839 |
| Recovered source instrument | 431 | 26 | 75 |
| Previously concatenated instruments | 377 | 29 | 178 |
| **Total** | **1,647** | **123** | **1,092** |

**The audit frame, as you set it:** at least 500 records, at least 200, 150 and 150 by
mechanism.
- **Coverage:** every one of the 123 instruments at least once.
- **Checks:**
  - complete transformation correctness;
  - the segmentation and ownership evidence;
  - newly established identity kept apart from newly extracted amendments.

**I propose:**
- all 75 recovered-instrument records that policy 2 still qualifies are in their stratum;
- the rest of each stratum is drawn across all 1,647, since extraction correctness does
  not depend on identity.

## The public API (versioned ABI)

**API version 2 (`CIK_API_VERSION 2`):**
- shared library `libcik.so.2`, `libcik.2.dylib` and `libcik-2.dll`;
- symbol version `CIK_2`;
- ABI fixture `test/fixtures/abi-2.json`.

Every version-1 layout and value is unchanged; 33 entries are added. A program built
against version 1 is refused at `cik_context_create`, as an ABI major change requires.

| Function | Role |
| --- | --- |
| `cik_ing_verify` / `cik_ing_free` | partition an issue's text; the partition keeps the context's allocator and outlives the context |
| `cik_ing_region_count` / `cik_ing_region_get` | the regions (`cik_ing_region`, `struct_size`-versioned): extent, class, evidence, why unresolved, page, key |
| `cik_ing_digest` / `cik_ing_text_digest` / `cik_ing_date` | the partition's digest (over `CIK_SEGMENTATION_VERSION`, the text digest and every region), the text's, the issue date |
| `cik_ing_view_create` / `cik_ing_view_free` | a region's view; the partition must be of this text (its digest is checked) |
| `cik_ing_view_text` / `cik_ing_view_source` | the view's text, and where a view offset lies in the issue |
| `cik_ing_class_string` | region class names |

**The versions are stated in the header and pinned by the fixture:**

| Constant | Value |
| --- | --- |
| `CIK_SEGMENTATION_VERSION` | `cik-ing/1` |
| `CIK_VIEW_VERSION` | `cik-view/1` |
| `CIK_WITNESS_VERSION` | 2 |
| `CIK_QUALIFICATION_POLICY` | `cik-qualify/2` |

**The checks:**
- `make abi-check`: 127 layouts and values;
- 26 exported functions, matching the header, the export list and the library;
- `make install-check`: the installed consumer exercises the segmentation API as C11, as
  C++, and against the shared library.

Qualification and the witness format stay internal. Hull's provider uses them through the
driver until a public qualification API is designed.

## Regression material and inventory

**`test/regress/a2c5-source-integrity.json` gains `segmentation_faults`**, 22 cases checked
structurally by `tools/ingest_corpus.py` (region classes, keys and extents, never source
text):

| Case | What it pins |
| --- | --- |
| Early imprint at the issue's end (KKM/3, MNB/47, BM/17) | the region runs to the end of the text |
| Mid-issue imprint (KORM/177) | it is followed by unresolved text, then KORM/178 |
| Issuer start (16 instruments) | the region's first line carries its own designation |
| KIM/40 and KIM/41 | KIM/40 unresolved, KIM/41 established beside it |
| The 2021-129 formula line | the cleaning keeps it |

Against the partitions before the stage-2 fixes, all 20 fault cases fail.

**`tools/coverage_inventory.py`** lists every unread baseline record with its reason,
every held record with its conditions, and every recovered record by mechanism and
instrument.

## Carried forward

- **The carriage-return differential:**
  [a2c5-source-conditions-2026-12-16.md](a2c5-source-conditions-2026-12-16.md).
- **The comprehensive baseline audit:**
  [a2c-qualification-audit-complete-2026-12-16.md](a2c-qualification-audit-complete-2026-12-16.md).

Nothing in either is superseded. The audit's error rates are measured on the baseline's
population. Policy 2's 140,975 records are a subset of it, plus 1,092 recovered records,
which are not yet audited.

## Next

- **Stage 4:** the Lean models of design § 5, including ownership, the view map,
  refinement stability and dependency closure.
- **Stage 5:** the re-run, and a fresh blind audit with the recovered stratum.
- **Outside A2c.5:** the catalogue track (source terms first) and correction notices.

## Provenance

| File (data directory) | SHA-256 |
| --- | --- |
| `eval/a2c5/stage3/witness/partitions.txt` | `448d4267edf7c7b643acaa4f9e87139e4fafc2711f0bc4ab7bf32f4caf9f967d` |
| `eval/a2c5/stage3/run/records.jsonl` | `8527f24fd8c1ffc686772cee7457ea98490575492a42e9a392366e8b53976981` |
| `eval/a2c5/stage3/run/waterfall.json` | `eee4b07edfaabada2075885c7cfd01561430e7cd08c088df6024af664ad3b495` |
| `eval/a2c5/stage3/run/coverage-inventory.json` | `4f8bce082ec4ef3af3b13ad4cca1335282d02431bcad65b1152f065535ac9c2e` |
| `eval/a2c5/stage3/run/stage2-gate.json` | `37c93fea89677cf65c96c23d5f88ec46c3b34f0b8973245d54369a53d16690a8` |
| `eval/a2c5/stage3/witness-invalidation.json` | `cb265aa4ef3e811f0e3d73fb3c1ca47402b24c07507c1fd9dc886d3f167eb8de` |
| `eval/a2c5/stage2/run/coverage-inventory.json` (the recovered population) | `eb8a6523ac8e46b6123a7c204ec23bf30506f760f4544f5dd83b545d0ebf79c1` |

**Produced at this commit:**

```
tools/identity_witness.py --run eval/a2c5/stage2/run-nowit --data eval/a2c5/stage2/views \
    --out eval/a2c5/stage3/witness --v2 eval/a2c5/ingest/partitions.jsonl
tools/corpus_run.py --regions --data eval/a2c5/stage2/views --witnesses …/witness --out eval/a2c5/stage3/run
tools/qualification_waterfall.py --run …/run --inventory eval/a2c5/stage2/run/coverage-inventory.json
tools/coverage_inventory.py --run …/run --views eval/a2c5/stage2/views
tools/stage2_gate.py --run …/run
tools/witness_invalidation.py --views eval/a2c5/stage2/views --witness …/witness
```

The unwitnessed run is stage 2's: record identities depend only on the view text, which is
unchanged.
