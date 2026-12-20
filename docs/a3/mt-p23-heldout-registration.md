# A3 Phase 2.3: held-out correctness audit (registration; sealed, not executed)

Registered before any Phase 2.3 development, at signed head 5b252bf (Phase 2.2 final). The
audit is executed only after the Phase 2.3 development results have been reviewed, against an
engine and protocol frozen at a signed commit first. Tool: `tools/mt_p23_heldout.py`.

## 1. Frame

The Phase 2 universe (1,567 units: leaves, titled units' titles and ledger-inserted units), less:

| Exclusion | Units |
| --- | ---: |
| In any Phase 2 reader packet or key (first, second, third reader) | 397 |
| Address or ancestor named in an A3 document, fixture, tool or the lifecycle model at 5b252bf (75 files) | 243 |
| **Frame (never read, never named in development)** | **927** |

Development dates excluded from the date draw: the 48 dates of the Phase 2, 2.1 and 2.2 grids.

Operations used for strata: ledger v3.1's first order (dated entries), plus the Mt.'s one
certain structural repeal (chapter XVII, TV/2016/49 § 10 b), 2016-09-01), which ledger v2 lacks.
Each item also records whether it is changed under the registered ledger v2 definition.

## 2. Strata and allocation

| Stratum | Rule | Size |
| --- | --- | ---: |
| CH, census | every frame unit with an operation by 2026-12-31 on it, an ancestor or (inserted unit) a descendant | 188 units, 86 sections (178 changed under v2) |
| UN, sample | 150 of the 739 frame units with no operation, without replacement | 150 |
| TX, targeted | 25 of the 33 insertions or repeals on frame units; the day before and the day of effect | 50 items |

**One date per provision** in CH and UN: a calendar day drawn uniformly from [first effective
operation (CH) or 2012-01-06 (UN), or an inserted unit's first date, 2026-12-31], never a
development date. CH and UN form the representative sample (UN weighted 739/150 for
all-provision estimates); TX is targeted, reported separately and never pooled with them.

Items dated on or after a missing issue's conditional date (2019/100: 2020-01-01; 2022/1:
2022-06-01; 2026/120 and 2026/142: 2026-12-31) are reported both included and conditional.

## 3. Seed and sealing

- The seed is secret; its SHA-256 is committed here before the draw and the seed is revealed at
  execution, so the sample cannot be regenerated from the repository.
- Seed SHA-256: `906082e0d4bab457ec2e761fa8b3d9e398931cde54e653fe0412eab5fe0cd715`
- The sample is written only under `eval/a3/p23/heldout/` (data tree, outside Git).
- **Drawn 2026-12-20** after commit 17606b5 (this registration with the seed commitment):
  `heldout.json` SHA-256 `90adc17233ce30a824a150aebcd3bb6957a60adaa842328a7c586b1873f364e6`;
  388 items (CH 188, UN 150, TX 50). Both files are read-only. That directory joins the truth-isolation list: development agents
  never read it, and nothing from it reaches development.
- Every provision a Phase 2.3 development agent inspects in gazette text is logged with its
  section and the amendment instruction (instrument and carrier) through which it was seen.
- **Refinement (2026-12-20, before execution; the sample is unchanged):** the registered sample
  is preserved and reported in full whatever development later touches. Exposure is reported at
  three levels: the provision itself, its section, and a shared amendment instruction (an item is
  exposed if development inspected any provision amended by the same instruction). The unexposed
  subset at each level is reported separately as the contamination-adjusted result. Repeated
  observations of one provision or section are never treated as independent.

## 4. Reading and scoring (at execution)

- Two independent readers per item plus adjudication, as in Phase 2
  (`eval/a3/phase2/readers/INSTRUCTIONS-readers.md`); packets carry ledger v3.1 entries and the
  structural repeal, and no engine output.
- Judgement per item: existence, wording, in-force status; correct / wrong / uncertain against
  the frozen Phase 2.3 automatic (A) and ledger-assisted (C) outputs, and against Phase 2.2 final
  for transitions (newly recovered, collateral, unsafe recovery, regression).
- Exhaustive mechanical checks on the frozen outputs: conservation, held-force, pre-commencement
  wording and the direct silent-omission recheck.

## 5. Statistics

- Upper bounds: exact one-sided Clopper–Pearson 95%, counting independently by provision, section,
  latest amending Act, shared operation, commencement mechanism and reconstruction mechanism;
  finite-population correction reported alongside (CH is a census of its frame).
- Required independent observations at zero errors: 149 for 2%, 299 for 1%, 598 for 0.5%.
- **Limitation, stated now:** CH has 188 provisions in 86 sections. Even with every one
  determined and none wrong, the section-level bound is 3.4%; at the provision level 2% is
  reachable only if at least 149 of the 188 are determined. The untouched Mt. population cannot
  give 300 independent changed provision histories, and development data are not recycled as
  independent evidence.

## 6. Second-statute evaluation (prepared, not started)

Because of §5, an independent qualification bound needs a second statute. Preparation, for the
Phase 2.3 review: the same frame rules, readers and statistics on an act never used in
development, chosen from the candidates (Ptk., Btk., Pp., Ákr.) by amendment volume and corpus
coverage, with its own registration and seed before any engine run on it.
