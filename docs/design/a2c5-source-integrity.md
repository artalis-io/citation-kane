# A2c.5 source integrity and corpus assurance: design and impact assessment

Status: **approved 2026-12-16, with the amendments in § 9.** Stage 1 (the boundary
verifier and the extraction receipts) is implemented: see
[its receipt](../validation/a2c5-stage1-boundary-verifier-2026-12-16.md), with
[its corrections](../validation/a2c5-source-conditions-2026-12-16.md). Stage 2 (views,
ownership and `Q_PRE_SOURCE`) is implemented: see
[its receipt](../validation/a2c5-stage2-ownership-2026-12-16.md). Stage 3 (strict identity,
witness version 2, the public `cik_ing_*` API under API version 2) is implemented: see
[its receipt](../validation/a2c5-stage3-identity-abi-2026-12-16.md). Stage 4 (the Lean
models of § 5 and § 9: `formal/ingest`, `formal/qualify`; the view's map as `cik-view/2`) is
implemented: see [its receipt](../validation/a2c5-stage4-lean-models-2026-12-16.md). Stage 5
(the re-run and the audit of the recovered population) is done: see
[its receipt](../validation/a2c5-stage5-rerun-recovered-audit-2026-12-16.md), with
[its group correction](../validation/a2c6-audit-statistics-2026-12-17.md). Stages 4 and 5 were
accepted as engineering milestones on 2026-12-17; A2c is not qualified for reconstruction, and
the next phase is [A2c.6](a2c6-transformation-integrity.md). A2c.2b, merge, freeze and the
fresh reserve are on hold.

Evidence:
- [the 19 keys and embedded instruments](../validation/a2c-index-keys-and-outside-2026-12-16.md);
- [the comprehensive audit](../validation/a2c-qualification-audit-adjudicated-2026-12-15.md);
- regression material: `test/regress/a2c5-source-integrity.json`.

## 0. The baseline is preserved

The experimental baseline is preserved in three places:
- **Implementation:** decbefe (step 4), with receipts through ddc41d0 and the signed
  tag `a2c-baseline-2026-12-16`.
- **Data:** `eval/a2c5/baseline-manifest.json`, whose SHA-256 is `f7b8b972…`. It
  records SHA-256 digests of:
  - the instrument files and index (`index.jsonl` `3d18a1a6…`);
  - the raw issue texts;
  - the qualified run (`records.jsonl` `5a5cf929…`);
  - its witnesses;
  - the whole audit directory. The audit manifest's digest is still the registered
    `fdd7a34a…`.
- **Read-only:** those trees are now read-only. A2c.5 writes to new locations.

**No blind audit work is outstanding.** The audit's 2,100 records are all adjudicated,
and both rechecks are done. Every audit packet was drawn from the baseline, and no
auditor has seen anything after it.

## 1. Why a separate phase

**The verifier shares the splitter's premise.** The kernel and verifier check that a
transformation follows from its instrument's text. They take the instrument's text
as given: one file from `tools/mk_instruments.py`.

**So a mis-split file yields a self-consistent wrong answer.** TV/2012/17's file also
holds TV/2012/18. Read independently, the file says TV/2012/17's § 5 commences
2012-10-01. No check downstream of the file can refuse that.

**Assurance therefore has to start at the issue, before any instrument file exists.**

## 2. What the baseline splitter gets wrong

`tools/mk_instruments.py` splits an issue at the lines it recognises as headings.
Each instrument runs to the next recognised heading, and it drops the text before
the first one. Every fault found so far is one of its rules:

| Rule (decbefe) | What it misses | Known cases |
| --- | --- | ---: |
| `ACT`: `^YYYY. évi R. törvény$` | an act headed "A 2012. évi … törvény" | 2, plus TV/2012/7 |
| An act's title must end `-ról/-ről` plus optional `*` | a title ending in " *", or in a footnote digit ("kihirdetéséről1") | 7 |
| `DECREE` is one line | an issuer printed over two or three lines (every PTNM decree) | 9 |
| `DECREE` ends `rendelete\|határozata` | "… NFM rendelet", "… Korm. határozat" (common in 2011–12) | 13, plus NGM/55 |
| `DECREE` wants `N/YYYY. (M. D.)` exactly | "13/2019 (IV. 12.)", "(XII. 18)", "(VI. 29. )" | 11 |
| Text before the first recognised heading is dropped | the issue's first instrument, when its heading is missed | TV/2012/7 |
| An instrument's end is never checked | everything above becomes silent concatenation | — |

## 3. Impact assessment

### Lost instruments

These counts come from three independent detections:
- **The embedded-heading census** (`tools/index_embedded_census.py`) finds 44
  headings in 43 files.
  - 42 are true instruments; 2 are false positives (a table cell and an amendment
    instruction).
  - None of the 42 is indexed anywhere.
- **Known misses outside the census:** NGM/55 (after an unclosed annex quotation)
  and TV/2012/7 (dropped).
- **Table-of-contents reconciliation** (a prototype measurement, not a component).
  It takes every issue's contents entries dated the issue's own day or year, keeps
  those whose body heading exists, and compares them with the index.
  - **Over 3,206 issues** it finds 42,187 such entries, of which 85 are not in the
    index.
    - 66 have their text inside another instrument's file;
    - 19 are in no file, either dropped or under a keyless row.
  - **Overlap with the census:** it finds 43 of the 44 known cases. It misses one,
    H/2017/KORM/1776.
  - **New finds:** it adds 42 instruments the census missed. They are mostly
    Constitutional Court decisions, local-government decrees, presidential
    resolutions and acts.

**The union is 86 instruments** missing from the index, all published in acquired
issues. A further 4 issues were never acquired: 2019-100, 2022-001, 2026-120 and
2026-142.

### Records

**Application-qualified records in files that host another instrument: 273.**
- 5 are wrong: TV/2012/17 § 5.
- 268 are correct because both instruments happen to have the same date. They are the
  positive controls.

**No record is read from an embedded instrument's provisions.** The cost is missing
records: those instruments' own amendments never enter the corpus.

### Qualification populations under strict identity

Run `run-step4c`:

| Population | `qualified_for_application` | `identity_verified` |
| --- | ---: | ---: |
| current (decbefe) | 288,836 | 9,523 |
| with at least one designation-only target | 148,028 (51.2%) | 4,939 |
| **strict identity**: every target index-confirmed | **140,808** | 4,584 |
| strict, and the carrier's file hosts no other instrument | 140,686 | 4,573 |
| strict, and the carrier's issue has no unresolved boundary | 137,424 | 4,431 |

**The last row is an upper bound for the new contract.** The table-of-contents measure
does not yet see every boundary fault, and index confirmation itself will require an
established boundary (§ 4D).

### Three metrics, kept apart

| Metric | Measures | Current value |
| --- | --- | --- |
| **Extraction accuracy** | does the record say what its source says? | Audit estimate: 95.3% (93.8–96.5%). Index-confirmed records: 480/505 (95.1%, cluster 93.0–97.0%). Designation-only: 473/495 (95.6%, 93.4–97.5%). |
| **Identity coverage** | does every instrument it names resolve to one verified identity? | 140,808 of 288,836 application-qualified records under strict identity |
| **Application readiness** | extraction, identity, source integrity, and every precondition | the populations above, after A2c.5's gates |

**The two classes are extracted equally well.** Designation-only targets are an
identity gap, not an extraction gap. The audit scored the instrument as the source
designates it, so it does not establish that the designation names one real
instrument.

## 4. Design

### A. Independent issue-level boundary verification

**A new verifier, written apart from the splitter**, which becomes an untrusted
proposer (as the parser is to the verifier). It works on the issue's raw text
(`text-raw`). Its output is a **partition** of the issue: an ordered list of regions
that are disjoint and cover every byte. Each region has a class:
- instrument (with its key and kind);
- table of contents;
- part heading ("II. Törvények", "V. A Kormány tagjainak rendeletei");
- page furniture;
- editorial matter;
- correction notice;
- annex, with its owning instrument;
- other recognised content;
- **unresolved**.

**Three kinds of evidence, reconciled:**
1. **Contents entries.** Each gives a designation, a title and a page.
2. **Body headings,** under a grammar written for this verifier. It is tested against
   the variants in § 2, and covers:
   - the article "A";
   - multi-line issuers;
   - "rendelet"/"rendelete";
   - missing or spaced dots;
   - a footnote marker or digit after a title.
3. **Structural signals:**
   - a signature block ("s. k." and an office line) ending the previous instrument;
   - section numbering restarting at "1. §";
   - the part headings;
   - annex captions naming their owner ("N. melléklet a … rendelethez");
   - the issue's page numbers against the contents' pages.

**A boundary is established** when a body heading agrees with a contents entry of the
issue, and with structural evidence on at least one side: a signature block before
it, or numbering restarting after it.
- **A heading with no contents entry,** or an entry with no heading, is unresolved.
  So is a numbering restart with no heading.
- **The unresolved region** includes the text around it, up to the nearest
  established boundaries.
- **Text before the first boundary** must be classified as contents, part heading or
  furniture, or it is unresolved. It is never dropped.

**Conservation.** The regions' byte lengths sum to the issue's length. Cleaning (font
folds, page furniture) is recorded as transformations of a region, never as deletion.
The existing `anomalies/conservation.json` checks byte classes inside instrument
files. It cannot see text between them; the partition can.

**Where it lives.** Recommendation: in C, as a library component (`src/ingest`,
`cik_ing_*`), pure and allocator-injected like the verifier. Python harnesses would
drive it over the corpus.
- **Why C:** Hull integration needs it, and the formal invariants in § 5 should be
  stated against the code that runs.
- **The cost:** a new public surface, and the contents parser in C.
- **The alternative:** a Python reference first, ported once its rules settle. That is
  faster to iterate, at the price of two implementations to keep in agreement.

### B. Immutable source ownership

**Every instrument gets a source interval:** (issue digest, [start, end)) in the
issue's raw text, taken from the established partition.
- **Instrument files** become derived views. Each carries its interval and its
  offset map.
- **Every evidence span a record uses** maps back to issue coordinates. That covers
  the carrier, target evidence, old and new text, commencement and execution
  evidence, and short-name declarations.

The kernel then gets one new check: **`owner(span)`, computed from the partition,
never from the file.**

**Ordinary, instrument-local evidence:**
- `owner(carrier) = owner(e)`, and
- `span(e) ⊆ interval(owner(carrier))`.

**This constrains ownership, not location.** Commencement is not restricted to closing
provisions. Any provision of the same instrument may set a date, and that
completeness is kept.

**Cross-instrument mechanisms are a separate evidence kind** (`cross_instrument`).
Examples:
- an instrument commencing with another's commencement;
- an act whose date an implementing decree sets.

Each needs its own grammar and witness. Until it has one, the record is refused.

**Uncertain boundaries.** A record whose instrument's interval touches an unresolved
region keeps a new precondition, `Q_PRE_SOURCE`, and is never qualified for
application. "Touches" means the region adjoins the interval, or it is the
instrument's own unresolved start.

### C. Metamorphic isolation tests

From each instrument with an established boundary, the generator makes variants
**A ++ B** and **B ++ A**, where B is an unrelated instrument. B's properties are
varied:
- commencement rules, including special rules naming A's section numbers ("Az 5. §
  … lép hatályba");
- section numbering that overlaps A's;
- general exceptions;
- issuer;
- quotation structure, including an unclosed quotation;
- heading typography: every variant in § 2.

**The properties:**
1. **Isolation.** With the A/B boundary established, A's accepted records are
   identical to A alone. Spans are compared relative to their owner.
2. **Uncertainty.** When the boundary cannot be established, none of A's records
   that the uncertainty could affect is qualified for application.
3. **Inverse.** The same holds with B before A.

**Where they run:**
- **In CI:** on fixed seeds over the regression material and synthetic B
  instruments.
- **On the corpus:** over sampled pairs.

**This would have caught TV/2012/17–18 without knowing the right date.** Appending
TV/2012/18 changes TV/2012/17 § 5's date, and isolation forbids that.

**Splitter mutants.** Each heading rule of § 2 is removed in turn from the boundary
verifier's grammar. The mutant must turn the affected regression cases unresolved,
never into silent concatenation.

### D. Identity evidence types

`OUTSIDE` is retired in favour of explicit evidence on each target, and on the
instrument's own key:

| Evidence | Meaning | Identity-qualifying |
| --- | --- | --- |
| `index_confirmed` | a unique index instrument whose source boundary is established | yes |
| `external_confirmed` | a historical identity witness from an independent catalogue (§ 4F) | yes |
| `correction_confirmed` | identity through a verified correction notice (§ 4F) | yes |
| `designation_only` | a well-formed designation; nothing confirms it | no |
| `ambiguous` | several plausible instruments | no |
| `missing` | the instrument should exist where we look, and does not | no |

**What changes:**
- **Qualification.** `identity_verified` needs every target, and the own key, to be
  identity-qualifying. A designation-only record stays `structurally_verified`,
  with the new reason `Q_ID_DESIGNATION_ONLY`.
  - Its extraction and evidence are kept unchanged.
  - Nothing is recovered by matching heuristics. Class D, the issuer misprints, stays
    unqualified until a correction notice or the catalogue confirms it.
- **The witness format** gains a version, and each target's evidence type. For
  `external_confirmed` and `correction_confirmed`, it also carries the evidence
  reference's digest.
- **The public API.** `cik_q_qualify`'s witness parsing and reasons change. This is an
  ABI change under 0.2.0-dev; `make abi-check` and the export list are updated
  with it.

### E. Witness invalidation

A witness is already bound to the index digest. It would also be bound to:
- **the partition digest** of the instrument's issue, and of each confirmed target's
  issue;
- **the instrument's interval;**
- **for each target, its evidence reference digest:** the index row, the correction
  notice or the catalogue entry.

**The consumer passes the expected partition digests**, as it passes `expected_index`
today. A change in segmentation, in an instrument's identity, or in any index or
evidence digest then makes every dependent witness stale.
- **Stale witnesses qualify nothing.**
- **Re-issue and re-qualification** show which records changed, as record digests do
  now.

### F. Separate plans

1. **Missing issues** (2019-100, 2022-001, 2026-120, 2026-142):
   - acquire them with `tools/mk_fetch.py`;
   - verify their digests into the archive manifest;
   - run the boundary verifier on them.

   Until then, the keys they publish (3 of the 19) are `missing`.
2. **Verified correction notices.** Notices such as 2011-165 for TV/2011/200 and
   2018-215 for NVTNM/9 become correction records bound to their source span. A
   correction is `correction_confirmed` only when all of these hold:
   - the notice names the printed designation and the corrected one;
   - the printed form matches the instrument's heading;
   - the instrument's boundary is established.

   This immediately covers 2 keys and 26 references.
3. **Issuer misprints in citing text** (class D, 4 keys, 9 references): there is no
   automatic resolution.
   - They stay `designation_only` or `ambiguous`.
   - They are listed for confirmation by a correction notice or by the catalogue.
   - Number and date agreement alone is not evidence.
4. **Historical instrument identity catalogue.** This comes before historical
   reconstruction: which instruments existed, their canonical identity (designation,
   date, issuer) and their publication evidence (issue, page, digest).
   - **Concentration:**
     - the 148,028 designation-only records name 3,854 distinct instruments;
     - the most cited 500 cover 78.8% of them;
     - 1,000 cover 91.6%;
     - 2,000 cover 98.4%.
   - **Era:** 2,328 of the 3,854 are from the 2000s, 716 from the 1990s, and 620 from
     2010–11 before coverage.
   - **First step:** establish which primary sources are available for those years,
     and under what terms. NJT stays set aside, and no NJT-derived content enters Git.
   - **Then:** catalogue entries backed by the gazette's own contents pages and
     headings. That needs only the boundary verifier, not full-text processing.

## 5. Formal invariants (Lean roadmap)

The proofs are over a model in which the partition is given. Whether boundary
detection is correct is an empirical question, measured separately:
- contents agreement;
- the metamorphic suite;
- blind boundary audits.

| Property | Statement over the model |
| --- | --- |
| Source conservation | The regions are pairwise disjoint, ordered, and their union is [0, len). Every region has exactly one class. No transformation removes bytes from accounting. |
| Instrument isolation | For a record r owned by A, the kernel's decision is a function of A's interval alone: decide(r, A ++ B) = decide(r, A), with spans taken relative to the owner. |
| Evidence ownership | Every accepted material assertion has an evidence span e with owner(e) = owner(carrier) and e ⊆ interval(owner), or a `cross_instrument` witness. |
| Identity soundness | `designation_only`, `ambiguous` or `missing` on any target or own key ⇒ ¬`identity_verified`. |
| Boundary uncertainty | An unresolved region adjacent to interval(owner(r)) ⇒ ¬`qualified_for_application`(r). |
| Witness invalidation | The partition digest, interval or evidence digest differs from the witness's ⇒ the witness is rejected. |

**C correspondence**, as for `formal/destructive`:
- the decision function is exported;
- every fact combination is checked against the model;
- C mutants must each be rejected.

## 6. Trust-boundary changes

| Component | Now (decbefe) | After A2c.5 |
| --- | --- | --- |
| Splitter (`mk_instruments.py`) | trusted: its files are the instruments | untrusted proposer; its files are views of verified intervals |
| Boundary verifier | none | trusted, with conservation and formal invariants; its detection is measured empirically |
| Kernel commencement | any matching provision in the file | owned by the carrier's instrument, or refused |
| Witness provider | trusted for key status; `OUTSIDE` by rule | trusted for evidence types; `designation_only` never qualifies; correction and catalogue evidence carry digests |
| Index | trusted list of keys | each row tied to an established interval and its partition digest |
| Consumer (Hull) | passes `expected_index` | passes `expected_index` and the expected partition digests |

## 7. Expected corpus impact

- **Application-qualified falls** from 288,836 to at most 137,424–140,686, mainly
  through strict identity. That is the honest figure under the new contract.
- **Recovered instruments.** About 86 instruments, and the 4 issues once acquired,
  add records that do not exist today. Their own amendments, such as TV/2012/18's
  sections amending the food-chain act, will need the same audit as any other
  newly accepted record.
- **Resolved keys.**
  - Class B: 918 of the 982 `UNKNOWN` target references become index-confirmable
    once re-split.
  - Class C: correction notices cover 26 more.
- **Recovered identity coverage** comes only from evidence:
  - correction notices first;
  - then the catalogue, where the first 500 instruments would cover most of the
    148,028.
- **A fresh independent audit** of the re-qualified population, with new
  instruments, measures all three metrics again.

## 8. Sequence and gates

1. **Review of this design.**
2. **The boundary verifier and partition.** Gate: all of these pass:
   - the regression material: every expected boundary established, the 2 false
     positives not split, TV/2012/7 and NGM/55 found;
   - contents reconciliation;
   - conservation;
   - the metamorphic suite.
3. **Ownership in the kernel, and `Q_PRE_SOURCE`.** Gate:
   - the 5 TV/2012/17 records dated 2012-03-31;
   - the 268 positive controls unchanged;
   - the isolation properties hold.
4. **Identity evidence types and witness v2,** with the ABI change. Gate: identity
   soundness and invalidation tests; qualify mutants.
5. **Formal models** for § 5.
6. **Re-run, and a fresh blind audit.**

Missing-issue acquisition and correction notices can run alongside 2–4. The
historical catalogue is its own track.

Still on hold: A2c.2b, merge, freeze, fresh reserve.

## 9. Amendments on approval (2026-12-16)

### Components

| Component | Responsibility |
| --- | --- |
| Python splitter (`tools/mk_instruments.py`) | Untrusted candidate segmentation. Also corpus management, differential testing and fixture generation. No second Python verifier is kept. |
| C boundary verifier (`src/ingest`, `cik_ing_*`) | Production verification: an issue-level API, independent of amendment extraction. Hull can verify an issue and produce a receipt without a Python runtime. |
| Lean | Reference semantics of partition, ownership and acceptance, and the properties of § 5 and below |

### Two levels of conservation

**1. Source-extraction conservation (PDF → text): interface now, assurance later.**

An extraction receipt per issue records:
- **The original:** its digest (already in `mk/manifest.json`), its URL, the time
  retrieved, and its page count read from the PDF.
- **The extractor:** its name, version and mode.
- **The extracted outputs:**
  - `source_text`: the untouched `pdftotext -raw` output, with its digest;
  - `repaired_text`: with its digest and its repair map (`text-repair/`, already
    kept).
- **Per page:**
  - the byte range the page contributed to `source_text`;
  - its character count;
  - its control-character share;
  - whether it is garbled;
  - whether any text was extracted;
  - its form-feed index.
- **Declared omissions and anomalies:**
  - pages with no text;
  - garbled pages;
  - furniture removed by cleaning, with its offsets;
  - images without text;
  - attachments not extracted.

The receipt's check: the extracted page count equals the PDF's, and every page has
an entry. Any page missing text is an explicit omission, never silent.

**Trust assumptions while PDF-level verification is deferred:**
- **T1.** Text that `pdftotext` extracts from a page is that page's text in content
  order.
- **T2.** Text it does not extract (images, vector glyphs, tables drawn as graphics)
  is flagged only by the declared heuristics: empty pages, the control-character
  share, garbled pages.
- **T3.** The download is the publisher's original, because its digest matches the
  manifest. Verification of the publisher's signature waits for the source research
  (catalogue track).

All three are assumptions, not checks, and a receipt cites them by name.

**2. Segmentation conservation (text → partition).** Every byte of the issue's
`repaired_text` belongs to exactly one partition region (§ 4A). Cleaning is a
recorded transformation, never a deletion. The partition cites the extraction
receipt's digest, so a perfect partition of an incomplete extraction shows its
omissions.

### The witness (version 2)

A version-2 witness binds at least:
- the original issue digest (PDF);
- the extracted issue digest (`repaired_text`);
- the segmentation version and the partition digest;
- the instrument occurrence: its key, region index and span;
- the amendment record digest;
- per target and for the own key, the identity evidence type and its evidence
  digest;
- the qualification-policy version.

**Old witnesses fail closed.** A version-1 witness, or a witness under another
policy version, qualifies nothing under the new policy. The baseline reader (the
version-1 parser and policy) is kept behind an explicit baseline mode, so the
baseline's qualification can be reproduced. That mode is never the default.

The ABI change is versioned: the library's ABI version and the witness format version
are stated, and checked by `make abi-check`.

### Two further invariants (§ 5)

| Property | Statement over the model |
| --- | --- |
| Segmentation refinement stability | Refining a partition, by turning an unresolved region into established regions, leaves unchanged the decisions of records owned by established instruments whose intervals and relevant evidence are unchanged. Witnesses whose bound digests change are still re-issued. |
| Qualification dependency closure | `qualified_for_application`(r) holds only if every dependency of r meets its assurance requirement: the source owner is established; every target and the own key are identity-qualifying; the commencement evidence is owned (or witnessed as cross-instrument); the group is complete; and every operation-specific prerequisite holds. |

### The missing-instrument union, exact

`eval/a2c5/missing-instrument-union.json` (data directory) has 90 entries: the
union of the 42 true census headings, NGM/55, TV/2012/7, the 85 contents misses
(including H/2017/KORM/1776, which the contents check missed), and the 4 absent
issues.

| Status | Count | Meaning |
| --- | ---: | --- |
| **Confirmed omission:** text inside another instrument's file | 62 | the body heading is found in the issue and in a neighbour's file |
| **Confirmed omission:** text in no file | 11 | all dropped prefixes: the text lies before the issue's first indexed instrument |
| **Confirmed omission:** unsupported kind | 7 | local-government decrees published in the gazette; neither the splitter nor the key scheme has the kind |
| **Indexed under a defective key** | 6 | 3 keyless court rulings (KJE, PJE); TV/2011/200, keyless and printed "CXCX."; H/2012/KE/37 and R/2011/NFM/94, whose own headings misprint the year |
| **Residual uncertainty** | 4 issues | 2019-100, 2022-001, 2026-120, 2026-142 were never acquired; their contents are unknown |

**Further heading variants** found in this reconciliation, which § 4A's grammar must
cover:
- a missing space ("A Kormány1655/2015.");
- a president's resolution without "KE" (2012);
- PTNM headings continued on the next line.

**Residual uncertainty beyond the 4 issues:** an instrument that both the census and
the contents check miss is not counted. The C verifier's contents reconciliation
replaces both measures, and its unresolved regions bound that remainder.

### Extraction accuracy remains the larger problem

[The complete audit results](../validation/a2c-qualification-audit-complete-2026-12-16.md):
- **The representative error rate** is 4.7%, critical 4.5% (3.4–6.0%), against a
  2% threshold.
- **Source integrity** accounts for none of the 47 representative errors.
- **Four extraction mechanisms** account for 39 of them: scope broadening, the
  line-break hyphen, subtitle headings, misplaced insertions.

A2c.5 does not change that measure. Those mechanisms need their own phase, with a
fresh sample.
