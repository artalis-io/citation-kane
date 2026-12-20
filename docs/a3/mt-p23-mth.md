# A3 Phase 2.3a (`mth`): Mth. payload recovery from the gazette PDF (receipt)

Status: **experimental, development.** Dated 2026-12-20. Branch `fix/a3-p23-mth` from `feat/a3-p23`
at 4f4f45f. Measured on macOS arm64 (Apple clang), on a shared machine. Data (outside Git):
`~/artalis.io/data/citation-kane/eval/a3/p23/mth/`. No evaluation truth was opened. No ledger was
read in modes A or B. Ledger v2 was read only for W5's population definition, and through the
silent-omission recheck as a control. Hand inspection is logged in `inspected.jsonl` (10 lines).

**The question.** Modes A and B still held eight Mth. (TV/2012/86) changes of the Mt.: 85. § (7),
(10), (24), (25), (28), (34), (44) and (45). The inventory had all four components for each, but
`pre_payload_repair` held them. W5 projected that fixing these holds alone would recover
+42 changed provisions, for 3 engineer-days. Can the holds be discharged soundly from primary
evidence?

**Answer in brief.**
- **What the hold actually is.** It is not a quotation-boundary doubt. Each payload rests on
  spaces that the text repair (`tools/mk_text.py --respace`) inserted inside the quotation. On
  tightly justified pages, pdftotext's raw mode drops word spaces. The repair puts back the
  boundaries that pdftotext's default mode finds. Policy `cik-repair-policy/1` refuses these
  spaces because the text alone cannot tell a glued pair from a split word. The inventory read
  the same repaired view, so its payload component was never independent evidence for these
  spaces.
- **Mechanism (general).** A stdlib reader of the PDF's content streams (`tools/a3_pdf_glyphs.py`)
  gives every glyph's position. `tools/a3_payload_geometry.py` then decides every in-line space
  of a quoted payload from the gap between glyphs, measured in em. It also establishes the
  payload's boundaries: the printed opening and closing marks, the line structure and the page.
  When the evidence is ambiguous it abstains, typed C. The inventory consumes the result
  (`--payload-geometry`).
- **Evidence.** On the issue the eight payloads come from (2012-080), the gap histogram has
  an empty valley: 0 of 247,205 same-line glyph pairs lie between 0.05 and 0.10 em.
  - Every one of the 66 refused repair spaces in the eight payloads is a printed gap of
    0.127–0.150 em, so the geometry confirms all of them.
  - The geometry also finds **3 spaces the repaired text lacks**: "asaját" → "a saját" in
    85. § (44), and "avárandós" and "afiatal" in (45). These are the repair's deliberate
    lone-letter exception. The recovered payloads carry the spaces, and the record's text is kept
    as provenance.
  - Issue-wide, the geometry confirms 29,297 of 29,297 extraction spaces and 839 of 839 repair
    spaces on 2,894 lines. It refutes none, finds 38 missing spaces and leaves 0 gaps
    undecided.
- **Result in A and B (identical states).** All eight changes become certain.
  - +2,660 unit-dates newly determined (68 units; 59 at the cutoff).
  - **+42 changed provisions**: 36 determined, 6 determined dead. This is exactly W5's "P3 alone"
    set of 42, provision for provision.
  - Registered share 60.4% → **68.3%** (344/504). On the fixed denominator, 60.4% → **67.5%**
    (344/510).
  - **0 collateral, 0 changed determined values, 0 contradictions of known components, 0 unsafe
    recoveries.** The 702 unit-dates that "disappear" are 30 possible units, undetermined-absent
    before; the applied re-enactments now determine that they do not exist.
- **85. § (10)** is resolved. Its commencement rests on independent primary evidence:
  - 87. § (1) dates the Mth. 2012-07-01 and does not except 85. §;
  - 85. § (47)'s new 298. § (2) postpones § 126 to 2013-01-01;
  - together these are the authorised pre-commencement reading already used for (3) and (9).

  Its wording rests on the geometry (1 repair space confirmed, gap 0.147 em). § 126 (2) is
  determined awaiting with the Mth. wording on 2012-07-01, and in force from 2013-01-01.
- **Mode C is unchanged** by design: the events and the states at all 48 dates are byte-identical
  to `p22int-C`.
- **A/C.** Of the 61 provisions determined only in C:
  - 33 are now determined in A, and all 33 agree with C's value;
  - 5 are now dead in both modes;
  - 23 remain C-only.
- **W5's census of the 256 common determinations against p22int-C** is unchanged: 0 value
  disagreements, the same 27 history-only unit-dates. On the 33 newly common provisions:
  362 unit-dates, 0 value disagreements, 23 history-only.

## 1. What held the eight changes

In `p22int-A` each event's only blocker was `held:identity_verified`, with reasons
`["pre_payload_repair"]`. The inventory had resolved `pre_inv_unresolved` and
`pre_target_commencement`. The record's `payload.new_text.inserted` names the inserted spaces
(for example 85. § (7): one `WORD` insertion, "munkavállaló| beosztás"). The record lists at most
16 insertions per field. The geometry counts all of them (32 in 85. § (44)).

| Provision | Target | Pages | Lines | Repair spaces (all confirmed) | Missing spaces |
| --- | --- | --- | ---: | ---: | ---: |
| 85. § (7) | § 99 | 55 | 25 | 1 | 0 |
| 85. § (10) | § 126 (2) | 56 | 3 | 1 | 0 |
| 85. § (24) | § 208 (2) | 58 | 3 | 4 | 0 |
| 85. § (25) | § 215 (1) | 58–59 | 7 | 5 | 0 |
| 85. § (28) | § 219 (3) | 59 | 8 | 11 | 0 |
| 85. § (34) | § 260 (3) | 60 | 4 | 1 | 0 |
| 85. § (44) | § 294 (1) | 62 | 31 | 32 | 1 ("a saját") |
| 85. § (45) | § 295 | 62–63 | 26 | 11 | 2 ("a várandós", "a fiatal") |

The geometry confirms the boundary of each payload. In every case the opening „ and the closing ”
are printed glyphs adjacent to the span. Every view line is a whole line of the issue text. The
lines between them are furniture only (a running head and a page number) at a page break. The
per-payload evidence (glyph positions of both marks, every line's page, source line and in-line
repair offsets) is in `geometry/geometry-2012-080.json`.

## 2. The mechanism

**`tools/a3_pdf_glyphs.py`** (stdlib only):
- PDF support: classic files and cross-reference streams, object streams, FlateDecode with PNG
  predictors, and the page tree.
- Text operators: BT, ET, Tf, Tc, Tw, Tz, TL, Ts, Td, TD, Tm, T*, Tj, TJ, ', " and cm/q/Q.
- Fonts: simple fonts with /Widths, base encodings, /Differences and ToUnicode.
- Anything else is reported as unsupported for that page and never guessed: Type0 or Type3 fonts,
  rotated or skewed text, other filters.
- Each glyph's start x is the text rendering matrix's origin. Its end x adds the glyph's advance
  width. TJ displacements move the next glyph.
- Self-test: a synthetic PDF with a TJ displacement and a /Differences glyph (ő).

**`tools/a3_payload_geometry.py`**. Its input is the issue's PDF, its untouched extraction
(`text-source`), the repaired text (`text-raw`) with its repair map, the instrument's view, and
payload spans (here every change provision of the Mth. inventory). It decides as follows:

| Evidence | What is established | Abstention (typed C) |
| --- | --- | --- |
| line structure | every view line of the span is a whole line of the repaired issue text (view folds õ û → ő ű undone); the first line is unique in the issue; between consecutive lines only furniture, and only across a page break | first line absent or not unique; a line not the next; text between lines without a page break |
| page | the line's page from the source text's form feeds | – |
| glyphs | each non-space character aligned to a glyph of its page (sequence alignment of the page's source characters with its glyphs) | a character without a glyph; an unsupported page |
| in-line spaces | gap g = (x0 of the next glyph − x1 of the previous) / font size: g < 0.05 em no space, g ≥ 0.10 em space | 0.05 ≤ g < 0.10; the two glyphs on different baselines or sizes |
| calibration | the issue's whole histogram has at most 1e-4 of same-line pairs in [0.05, 0.10) | otherwise every payload of the issue abstains (`uncalibrated`) |
| boundaries | the character before the span is „ (or "), the one after it is ” (or "), each aligned to a printed glyph | a mark missing or not printed |

**Output.** The output keeps the original (view) text and the recovered text, which is the view
text with every in-line space set by the geometry. Line breaks are kept. Each non-trivial
decision is recorded with its kind: `repair_confirmed`, `repair_refuted`, `missing_space` or
`source_refuted`. The record also carries the page, the gap, the glyph x positions and the
characters. The recovered text equals the original once all whitespace is removed; this is
checked again by the inventory.

**`tools/mt_mth_inventory.py --payload-geometry`** (modes A and B):
- `pre_payload_repair` is resolved only by an *established* geometry for the same provision. The
  geometry must come from the same view (sha256), the same span and the same text, and must
  differ from the view in spaces only.
- If the inventory also establishes all four components and nothing else holds the record, the
  event becomes certain. It carries the recovered payload, with
  `provenance.payload_geometry = {original_new, recovered_new, changed, counts, boundary, pages,
  corrections, geometry_sha256}`.
- Without an established geometry, the hold stays and the blocker records
  `payload_geometry: {why, typed: ["C"]}`.
- The geometry is attached to every inventory change it establishes. For the 37 changes that
  were already certain, the recovered text equals the record's (`changed: false`).
- Mode C does not use it.

**Lifecycle semantics are unchanged.** The new tools supply evidence for a qualification reason
and the payload's spaces. The engine, the inventory gate (`cik_ap_inv_gate`) and the Lean model
are untouched, and so is every C file. Lean-first does not apply, and there is no C mutant. The
executable correspondence (gateTable, invTable) is unaffected.

**Mutants of the evidence rules** (`tools/payload_geometry_mutants.py`, in `make check`;
13/13 rejected):
- in the geometry tool: an ambiguous gap decided or not abstaining; uncalibrated accepted; an
  unsupported page ignored; boundaries or line uniqueness unchecked; a missing space dropped; a
  refuted repair kept;
- in the inventory: geometry used without establishment, on another span, or with a non-space
  change; the repair resolved without geometry; the recovered payload not applied.

Three mutants first survived:
- an ambiguous gap decided;
- an unsupported middle page ignored (the boundary check alone caught a single-page case);
- a duplicate first line accepted.

The self-test was strengthened with a three-page payload, a duplicated first line and the
recorded decision. All three are now rejected.

## 3. Runs

Runner: `runs/p23_mth_runs.py`. It is a copy of `p22/runs-final/p22_runs.py` with the same inputs
and flags, run on this branch's engine and tools, plus `--payload-geometry` in A and B.

| Config | Engine commit | Events sha256 (first 16) |
| --- | --- | --- |
| `ctl-noconsensus-A` (control: p22int-noconsensus-A here) | d53cc87 | e2d35136… = p22int-noconsensus-A, **states byte-identical at all 48 dates** |
| `p23mth-noconsensus-A`, `p23mth-A` | d53cc87 | 01124a65… |
| `p23mth-noconsensus-B`, `p23mth-B` | d53cc87 | e9b00ce3…; **every state file identical to p23mth-A** |
| `p23mth-noconsensus-C`, `p23mth-C` | d53cc87 | 36093ceb… = p22int-C; states identical to p22int-C (and the plain run to p22int-noconsensus-C) |

Geometry file: `geometry/geometry-2012-080.json` (sha256 bd9e9310…). It was produced by d53cc87's
tool. The later commit changes only the self-test, and the payload output is identical (checked).

## 4. Census (unit-dates over 48 dates; `compare/`)

| vs p22int | Newly determined | Newly undetermined (collateral) | Changed determined value | Contradicts a known component | Possible units now determined absent |
| --- | ---: | ---: | ---: | ---: | ---: |
| p23mth-A | 2,660 (68 units) | 0 | 0 | 0 | 702 (30 units) |
| p23mth-B | 2,660 (68 units) | 0 | 0 | 0 | 702 (30 units) |
| p23mth-C | 0 | 0 | 0 | 0 | 0 |
| p23mth-noconsensus-A vs p22int-noconsensus-A | 2,660 (68) | 0 | 0 | 0 | 702 (30) |

**Newly determined units at 2026-12-31 (59):**
- § 126, § 126 (2);
- § 208, § 208 (2);
- § 215, § 215 (1), § 215 (1) a);
- § 219, § 219 (3), a), b);
- § 260, § 260 (3);
- § 294 (1) a)–f), g) ga)–gf), h) ha)–hc);
- § 295 (1) a)–h), § 295 (2)–(9), § 295 (7) a)–c);
- § 99 (1), (2), (2) a), (4), (4) a), (4) b), (5), (5) a), (6), (7), (7) a), (8).

**Units now determined absent (30, never at the cutoff):** § 294 (1) j)–n) with their points,
§ 295 (1) h), i), (6)–(9), (7) a)–d), § 99 (3a)–(3c), § 99 (7) a), b).

**Commencement boundary check** (boundary snapshots generated for p23mth-A and
p23mth-noconsensus-A; `regress/commencement-*.json`):
- 42 boundary dates, **0 violations**.
- The check exits 1 only because wording fields changed against p22int; that is the recovery
  itself. All 886 lifecycle and 3,939 wording unit-date changes it lists fall into one of two
  groups:
  - the newly determined or now-absent unit-dates above;
  - unit-dates undetermined in both runs whose undetermined proposal moved (19 units under
    §§ 99, 215 (1), 219 (3), 294 (1), 295).
- None is a determined value.

## 5. Controls

| Control | A | B | C |
| --- | --- | --- | --- |
| conservation (`a3_conservation.py check`) | **0 unaccounted**; applied 254 (p22int 230), held 85 (109), inert 2, supplementary 1, superseded 1; instructions 324 covered + 1 inert | the same | – (unchanged run) |
| pre-commencement (`mt_p22_precommence_check.py`) | 276 changes, 4 resurrections checked, 0 violations | the same | unchanged run |
| held force (`mt_p22_held_force_check.py`) | 39 held events, 3,180 unit-dates, 3,096 undetermined, 84 settled later, **0 violations** | the same | unchanged run |
| silent omissions (`mt_p22_silent_recheck.py`, p22int's 473 registered flags) | **465 effect present, 8 superseded, 0 absent** | the same | no items |
| positive controls | the inventory self-tests (classes, four components, open quotation, criterion before a destructive verb, the § 227 (1) b) admissibility fixture); the geometry self-tests and 13 mutants | | |
| registered outputs | unchanged; mode C untouched | | |

About the silent-omission control: the score file is evaluation output and was not opened. Its
473 items (ledger id, date, target) were taken from `p22/runs-final/regress/silent-recheck.json`.
The pseudo score file reproduces p22int-A exactly (465/8/0) before being applied here.

## 6. Against W5's projection (`measure.json`, W5's own population function)

| | p22int-A | p23mth-A (= B) | p22int-C = p23mth-C |
| --- | ---: | ---: | ---: |
| determined / registered population | 308 / 510 (60.4%) | **344 / 504 (68.3%)** | 311 / 513 (60.6%) |
| fixed denominator (510 A, 513 C) | 60.4% | **67.5%** | 60.6% |
| undetermined | 202 | 160 | 202 |
| determined dead | 88 | 94 | 84 |

**How the changed provisions moved:**
- undetermined → determined: 36;
- undetermined → dead: 6 (§ 99 (4) a), b), § 294 (1) h) ha)–hc), § 295 (4));
- determined → undetermined: 0.

**Recovered against projected.** W5's "P3 alone" class has 42 provisions, and all **42/42** are
recovered. No provision outside that class became determined. The 13 provisions W5 classed as
P3 in combination stay undetermined, as W5 predicted. Their remaining blockers are the
**newly exposed downstream blockers**:
- ownership disputes (P4): § 215 (1) b), § 219 (3) c), § 294 (1) g) gg), § 294 (1) h) hd),
  § 294 (1) i), § 99 (2) b), § 295 (1) i) (also held);
- held events of other Acts (P2): § 294 (1) k), k) ka), l), m), n);
- an uncertain input: § 294 (1) j).

§ 99 (3) remains undetermined behind its own blockers (an ownership dispute and later
operations). W5's attribution already places it outside P1-P4.

## 7. A/C after the change (changed provisions, 2026-12-31, against p22int-C)

| Pair (A \| C) | p22int-A | p23mth-A |
| --- | ---: | ---: |
| det \| det | 256 | **289** |
| A only (det or dead \| undet) | 62 | 66 |
| C only (undet \| det or dead) | 61 | 23 |
| neither | 141 | 137 |

**Changes:**
- **C-only → both determined: 33.** At the cutoff, A's value (state, text, in-force status) equals
  C's in all 33. Over every grid date: 362 unit-dates, 0 value disagreements, 23 history-only.
  The 33 are § 99 (1), (2) a), (5), (6), (7), § 126 (2), § 208 (2), § 215 (1) a), § 219 (3) a),
  b), § 260 (3), § 294 (1) a), c)–f), g) ga)–gd), § 295 (1) a)–h), § 295 (2), (3), (5), (7),
  (8).
- **C-only → dead in both: 5**, the W5 "live mismatches": § 99 (4) a), b) and § 294 (1) h)
  ha)–hc).
- **Neither → A only: 4.** § 294 (1) b), § 295 (6) and § 295 (9) are now determined in A; § 295 (4)
  is now dead in A. C holds them for its own reasons (payload typography and ownership in
  §§ 294–295, W5 § 8).

**The 256 common determinations** (W5's census rule, p23mth-A against p22int-C, 2,826
unit-dates): 0 disagreements on any value, and the same 27 history-only unit-dates W5 found.
No previously agreeing value changed.

## 8. Known limits

- **Calibration is per issue.** The em thresholds are fixed. An issue whose histogram has no
  valley at them abstains as a whole. Only 2012-080 has been run. Other issues, other fonts or
  other typesetting (Type0/CID fonts, rotated text) are unsupported until each is checked.
- **Line breaks keep the pipeline's treatment.** The tool decides only spaces inside a line.
  Hyphenation and line-end joins are as in every other payload.
- **The missing-space defect class is latent elsewhere.** The repair deliberately never splits
  a lone letter from a lowercase word ("asaját"). The geometry found 38 such places in this issue,
  3 of them in Mth. payloads, and all 3 are corrected here. The same class can sit in payloads
  that the current policy accepts without a flag, because no space was inserted. In the 37
  already-certain Mth. payloads the geometry found none. Elsewhere in the corpus it is unmeasured.
  It is a whitespace error, not a wording one, and it is reported, not fixed corpus-wide.
- **Mode C** has no input from this mechanism. Space differences are not contradictions there.
- **One reading per payload.** Glyph-to-text alignment is a sequence alignment per page. Every
  payload character had a glyph here. A page whose extraction and glyph order differ widely would
  abstain by `unaligned`.

## 9. Files

- Code (branch): `tools/a3_pdf_glyphs.py`, `tools/a3_payload_geometry.py`,
  `tools/payload_geometry_mutants.py`, `tools/mt_mth_inventory.py` (`--payload-geometry`),
  `tools/test_mth_inventory.py`, `Makefile` (three self-tests in `make check`).
- Data (`eval/a3/p23/mth/`):
  - `geometry/` (`geometry-2012-080.json`, `issue-agreement-2012-080.json`);
  - `runs/` (`p23_mth_runs.py`, eight configurations);
  - `compare/` (unit-date censuses);
  - `regress/` (conservation, pre-commencement, held force, commencement boundary, silent recheck,
    and the pseudo score file);
  - `measure.py`, `measure.json` (shares, W5 projection, exclusive sets, censuses);
  - `ac-transitions.json`, `compare.py`, `boundary.py`, `run_checks.sh`, `inspected.jsonl`.
