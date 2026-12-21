# A3 Phase 2.3, workstream `cgran`: mode C instruction granularity (P1)

Status: **experimental.** Dated 2026-12-21. Branch `fix/a3-p23-cgran` from `feat/a3-p23` at 4f4f45f,
with the `ws` workstream's three commits cherry-picked (signed; `fix/a3-p23-ws` at 2e8163f: the
layout equivalence `formal/match`, needed for item (a)). Data:
`~/artalis.io/data/citation-kane/eval/a3/p23/cgran/`. No evaluation truth was opened; ledger data
reached mode C only; no registered output, ledger, threshold or earlier run directory was changed.
Hand inspection: `inspected.jsonl` (§ 10).

## 1. The problem (W5)

W5 (`docs/a3/mt-p23-dep.md` § 7, § 8) found that the ledger driver keeps TV/2013/252 § 175 as one
atomic instruction (34 carrier paragraphs, 45 events), because correction 6's criterion C3 (no
shared payload) fails for every pair that includes a carrier whose payload head was not found: two
such carriers, § 175 (24) → Mt. § 221 (1) and § 175 (28) → Mt. § 228 (5) (each head occurs twice in
the instrument's view), joined the whole section transitively, and held 131 units through
`atomic_union`. This explained 61 of the 62 provisions determined only in A.

## 2. Design

### 2.1 One instruction per carrier provision, where independence is established

New driver option `--instruction provision` (correction 8, `tools/mt_ledger_records.py`):
correction 6 with each carrier provision located in the instrument's own view.

- **Locating a carrier** (`view_layout`, `carrier_extent`). A section label "N. §" and a paragraph
  label "(k)" at a line start, outside every quotation („ … ”). The paragraphs of a section must
  be numbered 1, 2, 3, … (an inserted "3a" may follow 3), with no words between the section label
  and paragraph (1) (no opening formula shared by the paragraphs), and the quotation depth must be
  back at zero where each extent ends. A line-start "(k)" followed by a lower-case word is a
  wrapped reference ("(3) bekezdéssel egészül ki"), not a label; any wrong inclusion or exclusion
  breaks the consecutive sequence and leaves the section unlocated. The quotation depth is counted
  from each section label; when a quotation is left open (a printing error: TV/2017/159 prints
  „értékét (forint/deviza) szöveg with no closing mark), that section is unlocated and the next
  section is recognised only by its number (N = M + 1). The extent runs to the next paragraph or
  section label.
- **Corroboration.** The ledger records the carrier's line in the issue text
  (`where.issue_line`). The extent is corroborated when that line's words (white space normalised,
  and the 2012 issues' Latin-1 stand-ins õ, û read as ő, ű) occur as a line of the view, and every
  such line lies inside the extent.
- **C3 (no shared payload)** now also holds when both carriers are located, corroborated and
  disjoint, every located payload span lies inside its own carrier's extent, and a carrier whose
  operations need words holds a quotation. A carrier's quoted payload is part of the carrier, so
  separate carriers share none, whether or not a payload's head was found. Correction 6 could not
  see this and joined a carrier with an unlocated payload to every other carrier.
- **C6 (no cross-reference)**, new and required for every pair: both carriers located and
  corroborated, and neither carrier's own words refer to a provision other than the amended act's
  unit it names. A carrier's own words exclude its quotations and the amended act's context words
  in square brackets. A reference is "e §", or any "bekezdés", "pont", "alpont" or "mondat" with no
  section designation in its clause. Two cases are not references: the definite "a bekezdés", "a §"
  taking up the unit just named, and a new unit introduced by "következő".
- **Unchanged:** C1 (disjoint effects, with containers), C2 (no unresolved designation or range),
  C4 (commencement established) and C5 (points of one paragraph, or of a section without
  paragraphs, are one instruction: they share the opening and closing words). Every operation of
  one carrier stays in it. The rule never splits a carrier, and never splits where any criterion
  fails or cannot be evaluated.

### 2.2 The payload head by the carrier position (item b)

New driver option `--payload-carrier`. A head that the existing rules leave ambiguous is resolved
only when exactly one occurrence, with its tail, lies inside the carrier's located and
corroborated extent. For a point carrier this is the point's own extent ("321. § c)"). Payload
location is the only use of the point level; atomicity stays at the paragraph (C5). A single
occurrence outside the carrier's extent is refused (`payload_carrier`): a new guard against a
silent wrong payload. It fired 0 times. The resolution is recorded in the event's provenance
(`carrier_position`: extent, occurrences, occurrences inside). Without a located and corroborated
extent nothing changes, and the uncertainty is kept.

Resolved, each with 2 occurrences in the view and 1 inside the carrier: ledger:110 (§ 175 (24) →
§ 221 (1)), ledger:114 (§ 175 (28) → § 228 (5)), ledger:178 (TV/2017/197 321. § c) → § 188).

### 2.3 What the rule decides on the ledger

`--instruction provision` makes the same grouping decision as correction 6 for every group except
one (`runs/cgran-both-plain-C/driver.json`, `grouping`). 142 groups: 111 single carriers; 21
split; 10 kept. TV/2013/252 § 175 is now split into 32 instructions: 31 single paragraphs and one
group of three, § 175 (3), (4), (34). These three stay together by C1 (§ 175 (3) replaces the title
of subtitle 5, which contains §§ 9–10, the targets of (4) and (34)). The other 20 splits are
unchanged and now also pass C3 structurally and C6. The groups kept by correction 6 stay kept for
the same reasons: C2 for TV/2013/245 § 71 and TV/2019/34 § 100; C5 for points of one paragraph
(TV/2015/223 § 86, TV/2016/49 § 10, TV/2017/197 § 321, TV/2019/126 § 89, TV/2019/34 § 102,
TV/2020/135 § 40, TV/2020/65 § 18, TV/2023/70 § 72). Every carrier in a multi-candidate group was
located and corroborated. The three carriers that could not be parsed (Constitutional Court
decisions: "rendelkező rész …") are single-candidate groups, so nothing changes for them.

## 3. Lean (formal/lifecycle, written before the driver)

The engine's atomicity is unchanged: an instruction is still applied all or nothing. Only the
granularity the driver presents changes. Lean theorems in `Lifecycle.lean`
(§ "Instruction granularity"), listed in `checks.json`, proved with at most `propext` and
`Quot.sound`:

| Theorem | Statement |
| --- | --- |
| `tryG_append` | the trial of `g ++ h` is the trial of `g`, then of `h` from its result |
| `tryG_applied_irrel` | the trial reads nothing of the applied list |
| `estepG_frame_u` | every step (applied, held, refused, input, date-only commencement) changes only units in its targets' subtrees |
| `split_preserves_det` | **for every certainty of the events**, every unit the grouped instruction `g ++ h` leaves determined, the split (`g`, then `h`) leaves identical (value, existence, wording, blockers, history). A finer granularity loses no determination and changes no determined value; when all operations are certain and the group applies, the two results are the same |
| `split_held_exact` | a held part (not date-only) marks every unit of its targets' subtrees undetermined and leaves every other unit unchanged: it holds exactly its dependants |
| `split_held_spares` | under disjoint effects (no target of one is the same as, an ancestor of or a descendant of a target of the other: the driver's C1), `h`'s step leaves every unit of `g`'s targets' subtrees as `g`'s step left it |

What the split can determine beyond the grouped instruction is exactly `g`'s effect in the case
where `h` alone fails or is held. This is sound only when `g` and `h` are different instructions
in the instrument. The model cannot decide that: it is the driver's structural evidence (C1–C6).
Checked with the whole area (§ 13).

## 4. Item (a): the context check's white-space normalisation

`context_check` (`src/apply/apply.c`) compared the parent's opening and closing words after
`norm_ws`. That function collapsed every run of white space to one space and trimmed both ends of
both texts: an unrestricted white-space-insensitive comparison, against the user's decision.

**Where it acts.** Mode C events carry no context words (0 of 383). The check returns at once for
every mode C event, so `norm_ws` could not affect any mode C determination. Modes A and B do carry
context words (343 events each); the comment "C only" was wrong. An instrumented engine (scratch
only, not committed) logged every context comparison in the plain A, B and C runs at all 48 dates.
A and B each made 393 comparisons and C made none. Of A's 393, 301 passed, and every pass was
byte-exact: the opening words matched the text after the label byte for byte, and the closing
words matched the text's end once its trailing terminator ("", "\n" or " ") was set aside. The 92
failures fail under every comparison. On these inputs no decision depended on the normalisation.
That is no guarantee for other inputs (consensus worlds, future records), so the comparison was
replaced.

**Replacement** (`cik_ap_ctx_match`): the words must match the start of the parent's text after
its label (closing words: its end) up to the layout equivalence of `formal/match` (`lay_at`, the
`ws` workstream's relation: a single line break standing for an inter-word space, never next to a
hyphen, dash, slash or other white space) and nothing else. The only white space outside the
comparison is the rendering's trailing terminator after the parent's last word. No white space is
removed, collapsed or skipped inside either text. A layout-equivalent window has the same length
and every non-white-space byte equal. `ws`'s commits are cherry-picked for this (signed, same
content); the coordinator's merge of `fix/a3-p23-ws` brings the same hunks.

**Evidence:** `test_ctx_match` in `test/test_apply.c` covers a byte-exact match, a match across a
wrap, closing words before the terminator, and refusals for a doubled space, leading white space,
deleted white space, the words' own trailing space, a blank line, a hyphen's line break, words
longer than the text, and empty words. The existing engine test that accepted "A   tag" (three
spaces) now passes with "A tag", and a new case checks that the collapsed spaces refuse. Engine
runs: cgran-ctl-A and cgran-ctl-B match the `ws` runs exactly (census: no difference at any date),
and cgran-ctl-C matches p22int-C exactly. The replacement changes no state in any mode, consensus
included. `formal/match` and `formal/lifecycle` source maps were re-reviewed; the context check
stays outside the lifecycle model (design § 9), and `formal/match`'s scope now names
`cik_ap_ctx_match`.

## 5. Runs

Configurations in `eval/a3/p23/cgran/runs/` (driver `cgran_runs.py`: `p22_runs.py` (runs-final) with
this branch's worktree; inputs, flags, tools and the consensus replay unchanged except the C
driver flags):

| Run | What | Events SHA-256 |
| --- | --- | --- |
| `cgran-ctl-{A,B,C}` (+ `-plain`) | p22int-M's inputs, this branch's engine | = p22int (A `e2d35136…`, B `95c97ac0…`, C `36093ceb…`) |
| `cgran-both-C` (+ `-plain`), **main** | `--instruction provision --payload-carrier` | `225d82ce…` |
| `cgran-provision-C` (+ `-plain`) | `--instruction provision` only | `8566b4e2…` |
| `cgran-head-C` (+ `-plain`) | `--payload-carrier` only (correction 6) | `225d82ce…` (= main) |

The head-only variant produces the main run's events byte for byte, and the same grouping: once
the three heads are found, correction 6's C3 no longer fails and correction 6 splits § 175 the
same way. Correction 8 adds the evidence that this split is structurally established: both
carriers located and corroborated, no cross-reference. Correction 6 alone never checked
cross-references. The provision-only variant keeps the three operations without words: their
carriers are split off and held on their own (§ 175 (24), (28)), and 321. § stays one instruction
by C5.

## 6. Census (every unit, every one of the 48 grid dates)

`tools/mt_p23_ws_census.py`, `eval/a3/p23/cgran/census/`:

| Pair | newly determined | newly undetermined (collateral) | changed determined value | other (blockers, history) |
| --- | ---: | ---: | ---: | ---: |
| cgran-ctl-A / p22int-A | 1 (§ 188, `ws`) | 0 | 0 | 2 |
| cgran-ctl-A / ws-A | 0 | 0 | 0 | 0 |
| cgran-ctl-B / p22int-B, / ws-B | as A | 0 | 0 | as A |
| cgran-ctl-C / p22int-C | 0 | 0 | 0 | 0 (byte-identical states) |
| **cgran-both-C / p22int-C** | **141 units** (4,949 unit-dates) | **0** | **0** | 55 |
| cgran-provision-C / p22int-C | 134 | 0 | 0 | 55 |
| cgran-both-plain-C / p22int-noconsensus-C | 140 | 0 | 0 | 56 |

**Attribution (plain runs).** The main run's events, applied with the base engine (4f4f45f, without
`ws`), already determine 133 units; the `ws` line-break fix adds 10: § 9, § 9 (2), § 9 (3), § 10,
§ 10 (1), § 56, § 56 (2), § 59, § 234, § 234 (3). These are the targets of the group § 175 (3),
(4), (34), where (34) b) on § 9 (3) is the W5 defect. Without `ws` that group is refused
`occurrence`, and the refusal now reaches only its own targets
(`census/census-attribution-plain-C.json`).

**Changed population at 2026-12-31 (mode C, registered rule):** 62 undetermined → determined:
§ 6 (1), (2), § 7, § 7 (3), subtitle 5 title, § 9 (1)–(3), § 10 (1)–(4), § 11 (1), (2), § 11/A,
§ 21 (4), § 22 (2) b), (6), (7), § 24 (1), § 27 (1), § 30, § 31, § 43 (3), (4), § 56 (2), § 59,
§ 127 (1), § 140 (1), § 140 (1) b) ba), § 160, § 163 (2), (3), § 177, subtitle 76 title,
§ 179 (1)–(5), § 209 (1), (2), (2) a), (2) b), (3)–(5), § 212 (1), (4), § 221 (1), (4),
§ 228 (3)–(6), § 229 (8), § 234 (3), § 238 (3), § 286 (2), § 294 (1) b), subtitle 5/A, § 300.
10 undetermined → determined dead: § 83 a)–d), § 172 a)–d), § 226 (1), (3). No unit goes the
other way.

**Unsafe recovery: none.**
- At every unit-date where a newly determined C unit is also determined in A (3,306 of 4,949),
  the value is identical: state, text, own text, title and entry into force, white space exact.
- Of the 141 units, none has an A operation (same instrument and target, destructive or textual)
  that C lacks.
- The 6 units that become undetermined again at a later date (§ 22, § 22 (2), § 83 (1),
  § 83 (1) c), § 115, § 127) do so through existing ownership disputes, not refusals.
- No newly determined value meets a later refusal.

## 7. Shares, A/C differential and the 256 common determinations

| | Phase 2.2 (p22int) | cgran (main) |
| --- | --- | --- |
| A registered | 308/510 = 60.4% | 308/510 = 60.4% (A unchanged at 2026-12-31) |
| C registered (dead units leave) | 311/513 = 60.6% | **373/503 = 74.2%** |
| C fixed denominator 513 | 311/513 = 60.6% | **373/513 = 72.7%** |
| C, provision only | | 368/503 = 73.2%; fixed 368/513 = 71.7% |

A/C pairs on the changed units live in A or C (`report-main.json`):

| | Phase 2.2 | cgran |
| --- | ---: | ---: |
| population | 520 | 510 (10 now dead in both) |
| both determined | 256 | **291** |
| A only | 62 | **17** |
| C only | 61 | **88** |
| neither | 141 | 114 |
| analytical union | 379 | 396 |
| live mismatches | 17 | 7 (subtitle 24/A, § 204 (3), § 294 (1) h) ha)–hc), § 99 (4) a), b)) |

Exclusive sets after the change:
- **A only (17):** § 55 (1) b), c), § 66 (6), § 77 (2) a), § 98 (2), § 118 (4), § 121 (1),
  § 127 (2), § 130, § 135 (7), § 143 (5), § 146 (1), § 146 (1) b), § 195 (5), § 213 b), § 297,
  § 297 (4).
- **C only (88):** the 61 of Phase 2.2, plus 27 new: subtitle 5 title, subtitle 5/A, subtitle 76
  title, § 9 (1)–(3), § 10 (1)–(4), § 11 (1), (2), § 22 (6), (7), § 56 (2), § 163 (2), (3),
  § 179 (1)–(5), § 228 (3)–(6), § 294 (1) b).
- No unit left C only, and no unit became A only.

**Census of the common determinations:** all 291 units both modes determine, at every main grid
date where both determine them (3,195 unit-dates). There are **0 disagreements on any determined
value** (state, existence, kind, text, own text, title, entry into force, children). 37 unit-dates
differ in `history` only. The original 256 are all still common and none changed value. The
census against p22int-C shows no changed value anywhere.

### The 62 Phase 2.2 A-only provisions (reported; A's soundness is not adjudicated here)

| Outcome in C | n | Provisions |
| --- | ---: | --- |
| determined, **value equal to A's** | 45 | § 6 (1), (2), § 7, § 7 (3), § 11/A, § 21 (4), § 22 (2) b), § 24 (1), § 27 (1), § 30, § 31, § 43 (3), (4), § 59, § 127 (1), § 140 (1), § 140 (1) b) ba), § 160, § 177, § 209 (1), (2), (2) a), (2) b), (3), (4), (5), § 212 (1), (4), § 221 (1), (4), § 229 (8), § 234 (3), § 238 (3), § 286 (2), § 300; determined dead, as in A: § 83 a)–d), § 172 a)–d), § 226 (1), (3) |
| determined, value differs | **0** | |
| still undetermined | 17 | as listed above |

Every comparison is exact (white space included; no white-space-only difference occurred). These
45 are W5's "unnecessary conservatism 45". The 17 are W5's "justified 17": the p) r) refusal and
payload ownership disputes reached through other groups. Their C blockers are uncertain input from
ledger:339, :347, :373, :228, :245, :148/:228/:230, and the ownership of § 146 (1)
(`report-main.json`, `ref_only_A`).

## 8. Against W5

W5's static attribution in C (`dep/stage-C.json`) names 80 undetermined provisions whose roots all
lie among the four this workstream resolves: `H:ledger:110`, `H:ledger:114` (payload heads,
§ 175 (24), (28)), `H:ledger:178` (321. § c)) and `R:ledger:137:s2:occurrence` (the § 9 (3)
line break, through `ws`). Of these, **69 are recovered** (59 determined, 10 determined dead). 11
remain undetermined, each now behind a newly exposed downstream blocker:

| Provisions | Newly exposed blocker |
| --- | --- |
| § 28 (1)–(6) | TV/2013/252 § 175 (10) REENACT § 28 refused `label` (W5's P1-lines root in A; now on its own instruction) |
| § 165 (4), § 188 | uncertain input from 321. § a) → § 44/A (1) b) (ledger:179): 321. § stays one instruction (points share the opening and closing words, C5), and § 44/A is undetermined (the refused insertion TV/2013/245 § 71 (1), W5's "none") |
| § 294 (1) j) | uncertain input: ledger:123 inserts into § 294 (1), whose own text is open |
| § 22 (2), § 83 (1) | payload ownership disputes |

Another 8 provisions have some (not all) of their roots among the four: 3 were recovered. W5 put
the granularity loss at 131 units held through the two payload-less operations, plus 83 behind the
§ 9 (3) defect once those had words. The census finds 141 units newly determined in the tree (all
units, not only the changed population), which is consistent with that. W5's provision-level
projection for mode C (`analysis-C.json`) is in fixed denominators 513: the change moves C from
311 to 373 determined (+62) and 10 provisions to determined dead.

## 9. Controls

| Control | A | B | C |
| --- | --- | --- | --- |
| conservation (`a3_conservation.py check`) | 0 unaccounted (ctl and plain) | 0 unaccounted (ctl and plain) | – (mode C) |
| pre-commencement (`mt_p22_precommence_check.py`) | 215 changes, 4 resurrection checks, 0 violations | same | main: 278, 4, 0 violations |
| held force (`mt_p22_held_force_check.py`) | 47 held events, 7,366 unit-dates, 0 violations (= p22, = ws) | same | main: 2 held events (p22: 4), 43 unit-dates, all undetermined, 0 violations |
| commencement census and boundary (`mt_p22_commencement_check.py` on the plain runs, boundary snapshots at the day before, of and after every event date) | 0 lifecycle changes, 22 wording unit-dates (§ 188, `ws`); 42 boundary dates, 0 violations | same | main plain: 41 boundary dates, **0 violations**; the census flags the 2,566 lifecycle and 5,889 wording unit-dates of the recovered units, by design (rc 1) |
| silent-omission recheck (`mt_p22_silent_recheck.py`) | **not run**: its input is the deterministic score file (evaluation truth, off limits); for the coordinator | | |
| census against p22int-{A,B,C} | § 6 | § 6 | § 6: 0 collateral, 0 changed values |
| `make check`, `lint`, `abi-check`, `abbrev-check`, gcc-14 build | pass | | |
| positive controls | `test_ctx_match` and the "A   tag" refusal (C); the driver self-test (`mt_ledger_records.py --self-test`: layout, open quotation, wrapped reference, point extent, carrier payload resolution and refusal, structural C3, C6, corroboration); `mt_p23_cgran.py --self-test`; the 45 A-only units now matching A exactly | | |
| Lean | § 3 and § 13 | | |

Mutants: no new formal C mutant (the C change is the context check, outside the lifecycle model;
`formal/match`'s tables and mutants test `lay_at`, which is unchanged). `make check`'s mutant
suites (apply, amend, qualify, accept and the rest) all reject.

`cgran-head-C` equals `cgran-both-C` at every date (census: no difference).

## 10. Code

- `tools/mt_ledger_records.py`: `--instruction provision` (`view_layout`, `carrier_extent`,
  `consecutive`, `own_words`, `cross_references`, `corr_norm`, `structural_payload`, C6 in
  `pair_criteria`), `--payload-carrier` (`find_payload(extent=…)`, the `payload_carrier` refusal,
  `carrier_position` provenance, the manifest's `payload_carrier` list), self-tests. The existing
  modes are byte-identical (the control run reproduces `p22int-noconsensus-C`'s driver events).
- `src/apply/apply.c`, `apply.h`: `cik_ap_ctx_match`; `norm_ws` removed. `test/test_apply.c`:
  `test_ctx_match`, the context test without collapsed spaces.
- `formal/lifecycle/Lifecycle.lean`, `checks.json`: § 3. Source maps for `lifecycle` and `match`
  re-reviewed (`tools/formal.py --review`). `formal/match/source-map.json`'s scope names
  `cik_ap_ctx_match`.
- `tools/mt_p23_cgran.py`: the population report (`report`, `--self-test` in `make check`).
- Cherry-picked from `fix/a3-p23-ws` (2e8163f): `formal/match`, `cik_ap_occ*`, the layout log,
  `tools/mt_p23_ws_census.py`, `docs/a3/mt-p23-ws.md`.
- No public (`cik.h`) symbol changes.

## 11. Limits and open points

- **Exposure.** `inspected.jsonl` has 345 lines: the gazette lines of TV/2013/252 § 175 (22)–(34)
  (payload-head structure), the first 70 characters of each paragraph of TV/2013/103 § 8 (wrapped
  references), the first line of TV/2017/159 § 202 (1) and the unclosed quotation in an earlier
  section of TV/2017/159 (another act), and the carriers' recorded first lines that the driver's
  diagnostic output showed while corroboration was calibrated (one line per ledger entry of the
  groups printed). Exposure is mostly first lines of carriers (the operative designation), across
  most amending instruments' carriers; the coordinator should weigh it against the held-out sample.
- **Structure is from the view only.** A carrier is located only by labels at quotation depth zero
  and consecutive numbering. Sections with a shared opening formula, inserted paragraph labels the
  rule does not know, or a misprinted label stay unlocated, and their carriers are then never
  split by correction 8. The N = M + 1 recovery after an open quotation assumes the instrument
  numbers its sections consecutively. A wrong guess either breaks the sequence (unlocated, so
  conservative) or truncates the previous section (its spans then fall outside its extent, so not
  split).
- **C6 is lexical.** It flags any "bekezdés", "pont", "alpont" or "mondat" whose clause has no
  section designation, which over-flags (conservative). It accepts "a §" and "a bekezdés" as
  taking up the unit just named, and a reference inside a clause that also names an amended act's
  section (for example "Az Mt. 230. §-a az (1) bekezdés szerinti …"). Such a reference would be
  read as the Mt.'s paragraph. No such carrier occurs among the ledger's multi-carrier groups (all
  pass C6), but the rule cannot tell an amending act's own "(1) bekezdés" from the amended act's
  inside such a clause.
- **Corroboration uses the ledger** (its recorded carrier line), so it is mode C only. An
  automatic analogue would need the carrier located from the scanner's own records.
- **The payload head by carrier position** resolved 3 heads. It relies on the carrier extent: a
  payload printed outside its carrier (never seen) would be refused, not misread.
- **Atomicity of points (C5) is kept.** 321. § a)–c) stays one instruction, so § 165 (4) and § 188
  stay held behind the undetermined § 44/A (§ 8). Splitting points that share opening and closing
  words would need evidence the shared words do not join them; not attempted.
- **Item (a) relies on `ws`.** The context comparison uses `lay_at`. This branch contains `ws`'s
  commits, so `ws`'s Lean area, CI shards and limits apply here too.
- **Silent-omission recheck not run** (needs the score file).
- **CI:** the first push's run was queued behind other branches for over two hours; its result and
  the receipt push's are in the coordinator report. CI runs the 12 lifecycle mutant shards; locally
  only `--no-mutants`.

## 12. Outputs (data dir `eval/a3/p23/cgran/`)

`runs/` (`cgran_runs.py`, `runs.log`, the 14 runs with manifests, boundary snapshots in the plain
runs); `census/` (census against p22int, ws and between variants; `census-attribution-plain-C.json`);
`controls/` (`run_controls.sh`, `boundary.sh`, conservation, commencement, held-force and
pre-commencement outputs); `report-main.json` (cgran-ctl-A with cgran-both-C),
`report-both-C-vs-p22A.json`, `report-provision.json`; `inspected.jsonl`.

## 13. Formal results (here, one job under the shared lock, memory-capped by `tools/formal.py`)

`CIK_LEAN=… tools/formal.py --area lifecycle --area match --no-mutants`:
- lifecycle: LifecycleDefs, LifecycleData (tables regenerated from the real C: identical),
  Lifecycle.lean **pass** (1,235 s, peak 2.5 GB), axioms pass (correspondence tables axiom-free),
  `lean --run LifecycleRun.lean` 100,000 cases, 0 disagreements;
- match: Match.lean **pass** (161 s, peak 1.5 GB), axioms pass, `lean --run MatchRun.lean`
  100,000 cases, 0 disagreements.

Mutants: not run locally (CI runs the 12 A3 shards and the match shards); no new mutant was added.
