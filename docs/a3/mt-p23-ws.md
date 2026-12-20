# A3 Phase 2.3, workstream `ws`: layout-equivalent occurrence matching (the line-break defect, P0)

Status: **experimental.** Dated 2026-12-20. Branch `fix/a3-p23-ws` from `feat/a3-p23` at 4f4f45f.
Data: `~/artalis.io/data/citation-kane/eval/a3/p23/ws/` (outputs in § 9). No evaluation truth was
opened; no ledger reached a mode A or B input; no registered output, ledger, threshold or earlier
run directory was changed. Hand inspection: `inspected.jsonl` (§ 9).

## 1. The defect

W5 (`docs/a3/mt-p23-dep.md` § 9): text-operation occurrence matching (`count_in`,
`src/apply/apply.c`) was byte-exact while base texts keep the gazette's line breaks and amending
words do not (the events' old and new words contain no line break at all: 0 in A, B and C). An
operation whose old words span a line wrap was refused `occurrence`. TV/2013/252 § 175 (34) b),
sentence 2 of Mt. § 9 (3): "személyhez fűződő jogáról" is "személyhez\nfűződő jogáról" in the
base. Conservative (refusal, never a wrong value); latent in the final runs (the event is held);
binding for 1 provision in A and 83 in C once the hold is resolved (W5's projection).

## 2. Decision and design

The user's decision: no unrestricted white-space-insensitive matching and no white-space
deletion; a formally specified equivalence over evidenced formatting transformations.

**The relation** (`formal/match/MatchDefs.lean`). Texts are byte strings (UTF-8).
- **Rule 1, line wrapping.** A single line break where the other text has a space, when the
  break stands for an inter-word space: the character before it can end a word or clause (a
  letter or digit, ASCII or a two-byte Latin letter U+00C0–U+017F; `. , ; : ) ] ? ! %`; `§`;
  `”` `’`), and the character after it can start one (a letter or digit; `( [`; `§`; `„` `“`).
  Never next to a hyphen, en or em dash, figure dash, minus, slash, soft hyphen or any white
  space; so a hyphen or dash never gains or loses a space, a blank line or page break (`\n\n`) is
  never a word space, and a break inside a token is never a space. Both sides of a comparison
  judge their breaks inside themselves (the window and the old words), so a character whose lead
  byte lies outside the window never flanks a break.
- **Rule 2, end-of-line hyphenation.** A hyphen and the line break after it are removed only where
  the evidence (a list of the hyphens' byte offsets) names it a soft wrap hyphen, and only between
  two letters. Every other hyphen is meaningful and kept. The coordinate map records each kept
  byte's original offset.
- **Canonical form.** `canon` turns every rule-1 break into a space and keeps every other byte.
  Two texts are equivalent when their canonical forms are equal (the kernel of a function: an
  equivalence by construction). An occurrence at `p`: the window `t[p, p+|old|)` is equivalent to
  the old words.

**Evidence in the engine.** The engine has no soft-wrap evidence source and passes none: the
instrument views already carry every evidenced hyphen join (cik-view/2; `payload` joins), and the
Mt. base and every event's words contain 0 line-end hyphens (measured). Rule 2 is specified,
proved and implemented (`cik_ap_unwrap`), and exercised by the correspondence tables; in the engine
the text is the original and the coordinates are the identity (`unwrap_nil`, `span_identity`).

**Multiplicity and decision.** The matcher reports the byte-exact non-overlapping count (the
legacy count), the numbers of byte-exact and of layout-equivalent positions (overlaps included),
and whether two layout-equivalent occurrences overlap.
- When every layout-equivalent occurrence is byte-exact, the decision and the replaced spans are
  exactly the legacy ones (`legacy_same`): an engine change only where a line wrap matters.
- Otherwise ("layout path"), a single-occurrence operation needs exactly one admissible
  occurrence (byte-exact or not): two or more refuse it `occurrence`, which keeps the content
  uncertain (`ambiguous_refused`); an every-occurrence operation needs at least one and no two
  overlapping, and replaces every one (`all_superset`: at least the byte-exact spans).
- Whenever the byte-exact and layout-equivalent counts differ the engine records it:
  `amend-apply --layout FILE` (event, target, all, counts, overlap, decision, per run date), and
  every change made on the layout path carries `"layout": true` in `DATE.changes.jsonl`.
- In a whole-subtree scope the counts are summed over the live units' own texts and closing
  words (an occurrence never spans two of them), and the path is decided once per operation.

## 3. Lean (formal/match, written before the C)

`Match.lean`, Lean 4.19.0, core only. General theorems (at most `propext`, `Quot.sound`):

| Property | Theorems |
| --- | --- |
| equivalence | `lay_equivalence` (`lay_refl`, `lay_symm`, `lay_trans`) |
| token boundaries | `lay_length`, `lay_tokens` (white space at the same offsets) |
| numbers, labels, punctuation, hyphens, dashes | `lay_bytes` (every non-white-space byte equal), `lay_differ` (a difference is a rule-1 break against a space), `canonAt_change` |
| meaningful hyphens and dashes | `safeL_hyphen`, `safeL_slash`, `safeL_dash`, `safeL_soft`, `safeL_ws`, and the `safeR_*` five; `hyphen_kept` (no evidence, no removal); `removed_soft` |
| coordinates | `unwrap_nil`, `kept_sorted`, `unwrap_get`, `span_recover`, `span_identity` |
| multiplicity | `exact_lay`, `exPos_sub`, `G_shape`, `count_mono`, `ex_le_lay`, `legacy_sub` |
| application | `unique_required`, `ambiguous_refused`, `legacy_same`, `span_stable`, `all_superset` |

`count_mono` is the general fact behind "multiplicity under the relation ≥ the exact count": for
matches of one length, left-greedy non-overlapping counting is optimal, so a weaker match predicate
never lowers the count (`G_shape`: the count is antitone in the start and skipping at most one
match length loses at most one). `span_stable`: a single-occurrence operation the byte-exact
matcher applied is applied at the same span or refused, never at another.

Witnesses by `decide`: `witness_w5` (the W5 words across the base's break), `witness_dash`,
`witness_hyphen`, `witness_blank`, `witness_join`, `witness_split`, `witness_ambiguous`,
`witness_every`, `witness_soft`, `witness_no_evidence`, `witness_digits`.

**Correspondence** (`driver.c` from the real C; `decide`, no axioms): `ruleTable` (780 rows: every
text of 0–3 characters over {a, b, space, line break, hyphen} against five old words),
`flankTable` (975: every pair of 22 characters around a line break against the words with a
space, and the reverse, plus window edges), `softTable` (600: line-end hyphens under every
evidence subset and a wrong offset), `multTable` (1,456: every text of 0–5 characters over {a,
space, line break} against "a a" and "aa", single and every occurrence). `coverage` fixes the row
counts and the classes the rows reach under the model: layout path, single occurrence, applied
(216 flank, 1 rule, 30 mult rows); every occurrence applied (30); several admissible, refused (3);
overlap, refused (3); byte-exact applied and refused; evidence used (260 soft rows). The tables
are checked in chunks of 250 rows (a first version with 9,960 rows exceeded the runner's 6 GB
cap). `MatchRun.lean`: 100,000 random cases (`lean --run`) over longer texts and 17 characters,
with evidence; 1,029 of them take the layout path.

**C mutants** (`checks.json`; each must fail its named table):

| Mutant | What it breaks | Table |
| --- | --- | --- |
| whitespace-deleted | every white-space byte removed | `ruleTable` |
| line-break-joins-tokens | line breaks removed (joins the words) | `ruleTable` |
| any-white-space-equivalent | unrestricted white-space insensitivity | `ruleTable` |
| hyphen-meaning-ignored | a hyphen's line break as a word space | `flankTable` |
| soft-wrap-without-evidence | every line-end hyphen dropped | `softTable` |
| dash-meaning-ignored | an en dash's line break as a word space | `flankTable` |
| break-before-comma | a line break before a comma as a space | `flankTable` |
| lead-byte-unchecked | a continuation byte without its lead as a letter | `flankTable` |
| coordinates-lost | offsets in the unwrapped text, not the original | `softTable` |
| first-of-several | several admissible occurrences: the first applied | `multTable` |
| overlap-ignored | overlapping occurrences replaced | `multTable` |
| byte-exact-behaviour-changed | the layout path taken without a layout-only match | `multTable` |

`formal/lifecycle`: its model keeps texts as token lists, which this relation refines (layout-
equivalent byte strings denote the same tokens). Its tables and its 100,000 random cases are
byte-identical under the new C. Its mutant `exactly-once-removed` now edits the legacy branch of
`cik_ap_occ_ok` (the old line is gone); it still changes `oneRows1` (2 rows), so `oneTable1` fails.

## 4. C

`src/apply/apply.c`, `apply.h`: `cik_ap_occ`, `cik_ap_occ_layout`, `cik_ap_occ_ok`,
`cik_ap_occ_starts`, `cik_ap_unwrap`, the flank predicates (`letter_l`, `safe_l`, `letter_r`,
`safe_r`, `lay_byte`, `lay_at`), `replace_lay`; the precondition (`occ_of`, `occ_ok`) and the text
effect (`apply_uop`) use them; `ap_chg.layout`; the optional log `ap_state.laylog`
(`ap_layrec`, `cik_ap_laylog_free`, injected allocator; never copied by a state clone, so the
commutation checks never log). `test/amend_apply.c`: `--layout FILE`, `"layout": true` on changes.
`test/test_apply.c`: `test_layout` (wrap, hyphen, no evidence, dash, blank line, missing space,
ambiguity, every occurrence, overlap kept as before, unwrap offsets; engine: ambiguous refused,
every occurrence replaced and marked, single wrapped occurrence applied, the log). No public
(`cik.h`) symbol changes; `make abi-check` passes.

Not changed, reported: the mode C context check (`context_check`) compares the parent's opening
and closing words white-space normalised (`norm_ws`), an unrestricted normalisation that predates
this workstream and is outside occurrence matching.

## 5. Controls

Configurations (`eval/a3/p23/ws/runs/`, driver `ws_runs.py`: p22_runs.py with this branch's
engine; inputs, flags, tools and the consensus replay unchanged; the engine also writes
`--layout layout.jsonl`): `ws-{A,B,C}` = `p22int-{A,B,C}`, `ws-noconsensus-{A,B,C}` =
`p22int-noconsensus-{A,B,C}`. Engine commits: A d9c8735, B and C 3926f96 (3926f96 changes only
`.github/workflows/ci.yml`; the engine source is identical). Events SHA-256 equal the p22 runs'
(A `e2d35136…`, B `95c97ac0…`, C `36093ceb…`).

| Control | A | B | C |
| --- | --- | --- | --- |
| conservation (`a3_conservation.py check`) | 0 unaccounted; one record held → applied (TV/2017/197 § 321 c)) | same | – (mode C) |
| pre-commencement (`mt_p22_precommence_check.py`) | 215 changes, 4 exits from repealed, 0 violations (= p22) | same | 278, 3, 0 (= p22) |
| held force (`mt_p22_held_force_check.py`) | 47 held events, 7,366 unit-dates, 7,324 undetermined, 42 settled later, 0 violations (= p22) | same | 4, 123, 123, 0, 0 (= p22) |
| commencement census and boundary (`mt_p22_commencement_check.py`, boundary snapshots on the plain runs) | 0 lifecycle changes; 22 wording unit-dates changed (§ 188, below); 42 boundary dates, 0 violations | same | 0, 0; 41 dates, 0 violations |
| silent-omission recheck (`mt_p22_silent_recheck.py`) | **not run**: its input is the deterministic score file (evaluation truth, off limits); for the coordinator | | |
| `make check`, `lint`, `abi-check`, `abbrev-check`, gcc-14 build | pass | | |
| positive controls | `test_layout` (C), the witnesses and tables (Lean), § 9 (3) and the 83 (§ 7) | | |
| formal `match` (`tools/formal.py --area match`, here) | Match.lean passes (148 s, peak 1.5 GB), axioms clean, `lean --run MatchRun.lean`: 100,000 cases, 0 disagreements; all 12 C mutants rejected in their tables (local shards 1–4 of 4) | | |
| formal `lifecycle` | tables and 100,000 random cases byte-identical under the new C (no Lean rerun here; CI runs its proofs and 12 shards); source map reviewed and recorded; `exactly-once-removed` retargeted to `cik_ap_occ_ok`'s legacy branch, still changes 2 rows of `oneRows1` | | |

The main-run commencement check exits 1 only for missing boundary snapshots (the consensus runs
have none; the plain runs carry them, 0 violations) and the § 188 wording change, which it flags by
design.

## 6. Census against p22int-{A,B,C}

`tools/mt_p23_ws_census.py` (`eval/a3/p23/ws/census/census-{A,B,C}.json`), every unit at all 48
grid dates:

| Run pair | newly determined | newly undetermined (collateral) | changed determined value | other |
| --- | --- | --- | --- | --- |
| ws-A / p22int-A | **§ 188**, 22 unit-dates (2018-07-01 … 2025-02-28) | 0 | 0 | the act (`uncertain_descendants`, 22 unit-dates); § 188 at 2026-09-27 … 2026-12-31 (blockers and status only: the refusal is gone, the TV/2026/34 § 209 hold remains) |
| ws-B / p22int-B | same | 0 | 0 | same |
| ws-C / p22int-C | none | 0 | 0 | none: every state, change log and applied list byte-identical |
| ws-noconsensus-M / p22int-noconsensus-M | as the main runs | 0 | 0 | as the main runs |

At 2026-12-31: **no unit changes determination or value in any mode** (A 308/510, C 311/513
unchanged; § 188 stays undetermined, held by TV/2026/34 § 209). The 256 determinations common to A
and C and their values are therefore unchanged.

**What changed from refused to applied.** One operation, in A and B: TV/2017/197 § 321 c)
(event `b9c6b2a8…`, certain, from 2018-07-01), REPLACE_TEXT on § 188, old words "nyomozó hatóság
vagy a bíróság jogerős", which the base has as "…nyomozó hatóság vagy\na bíróság jogerős…" (a
break between two letters). Layout log: exact 0, exact positions 0, layout positions 1, applies,
at all 27 grid dates from 2018-07-01. The change carries `"layout": true`. In C the same operation
(ledger:178) is held, so nothing changes.

**Safety of the recovery.** § 188 has two operations in either mode: this one and TV/2026/34 § 209
(2026-09-27, held in A, certain in C). Nothing else touches § 188 or an ancestor between
2018-07-01 and 2026-09-27; the unit stays in force; the new value is the old words replaced as
written. No later or destructive operation contradicts it. Not an unsafe recovery.

**Applied operations and their spans.** No operation applied by both engines changed its target
span or replaced spans: the census finds no changed determined value anywhere, and the layout
logs list no operation on the layout path other than § 321 c) (A, B; C none). No every-occurrence
operation met a layout-only occurrence, and no single-occurrence operation became ambiguous
(applied → refused): 0 in A, B, C.

## 7. Against W5

**Projection reproduced exactly** (`eval/a3/p23/ws/w5/w5_projection.py`, W5's own `robust()` on
every provision whose W5 sufficient set contains the § 175 (34) b) occurrence refusal, that root
replaced by the event resolved as read, with the base engine at 4f4f45f and the ws engine):

| Mode | W5 provisions | base engine | ws engine | violations |
| --- | ---: | ---: | ---: | ---: |
| A (§ 9 (3); root `R:4c617796…:s2:occurrence`) | 1 | 0 | **1** | 0 |
| C (root `R:ledger:137:s2:occurrence`) | 83 | 0 | **83** | 0 |

In every world the § 175 (34) b) operation is refused `occurrence` by the base engine and applied
by the ws engine. No newly exposed downstream blocker: all 84 are robustly determined with the
rest of their W5 sets.

**A further provision W5 had classed as missing evidence.** W5 listed § 188 among the application
refusals ("`occurrence` (TV/2017/197 § 321 c), TV/2026/34 § 209)", missing evidence). The first
refusal was this defect. With the ws engine and W5's worlds for the remaining root
(`H:d4765d79…`, TV/2026/34 § 209 as read or inert) § 188 is determined in both worlds; the base
engine refuses § 321 c) in both (`w5/s188.json`). TV/2026/34 § 209's own `occurrence` refusal, which
W5 revealed in the world that dropped § 321 c), does not occur once § 321 c) applies.

**Shares.** Directly now, nothing changes at 2026-12-31: no unit's determination or deadness
changes, so the registered shares are unchanged; fixed denominators A 308/510 = 60.4% → 60.4%,
C 311/513 = 60.6% → 60.6%. Once the holds are resolved, the line-break mechanism carries 1 (A) and 83 (C)
provisions as W5 projected, plus § 188 in A (W5's 47 outside P1–P4 become 46: § 188 needs only
the TV/2026/34 § 209 hold, a P2-class root).

## 8. Positive control The coordinator's adjudication (`eval/a3/p23/adj/S99-adjudication.json`): TV/2020/135 § 40 a)
(ledger:245) and TV/2022/74 § 150 d) (ledger:346) apply as written to § 99 (3), differences line
breaks only; the engine refuses both `occurrence` in W5's worlds.

**The refusals are not caused by line breaks.** `eval/a3/p23/ws/s99/s99_worlds.py` replays W5's
worlds for § 99 (3) (its search log's last world: the holds resolved, the payload ownership of the
§ 99 (3) re-enactment `O:§ 99 (3)@payload:…` at W5's default `leaf`, the two refusals left live)
with both engines at every grid date, in A and C:
- both engines refuse both operations; the ws engine's layout log has **no record** for them (the
  byte-exact and layout-equivalent counts agree: no occurrence at all);
- both operations are closing-words operations (scope `closing`). In the `leaf` world the
  re-enactment's last sentence ("A megállapodás felmondása esetén … hátrány nem érheti.") is owned
  by point b), not by § 99 (3)'s closing words, so the closing words have no occurrence;
- in the `closer` world (the same sentence owned by § 99 (3) as its closing words) both engines
  apply both operations (ledger:245 from 2021-03-01, ledger:346 from 2023-01-01; A likewise) and
  § 99 (3), (3a), (3b), (3c) are determined at 2026-12-31 (`s99-worlds-closer.json`); again no
  layout record. The re-enactment payloads carry no line breaks (events: 0).

**Cause:** payload ownership of the re-enacted § 99 (3)'s closing sentence (the W5 oracle world
`leaf` for `O:§ 99 (3)@payload:be85db05…` in A, `O:§ 99 (3)@payload:ledger:208` in C), not the
layout. The relation is not the mechanism and no ad hoc fix was made. For the coordinator: the
operations' own scope (closing words of (3)) is evidence for the `closer` reading of that
ownership dispute; that is an ownership-evidence question (W5's P4), not occurrence matching. (coordinator's adjudication)

The coordinator's adjudication (`eval/a3/p23/adj/S99-adjudication.json`): TV/2020/135 § 40 a)
(ledger:245) and TV/2022/74 § 150 d) (ledger:346) apply as written to § 99 (3), differences line
breaks only; the engine refuses both `occurrence` in W5's worlds.

**The refusals are not caused by line breaks.** `eval/a3/p23/ws/s99/s99_worlds.py` replays W5's
worlds for § 99 (3) (its search log's last world: the holds resolved, the payload ownership of the
§ 99 (3) re-enactment `O:§ 99 (3)@payload:…` at W5's default `leaf`, the two refusals left live)
with both engines at every grid date, in A and C:
- both engines refuse both operations; the ws engine's layout log has **no record** for them (the
  byte-exact and layout-equivalent counts agree: no occurrence at all);
- both operations are closing-words operations (scope `closing`). In the `leaf` world the
  re-enactment's last sentence ("A megállapodás felmondása esetén … hátrány nem érheti.") is owned
  by point b), not by § 99 (3)'s closing words, so the closing words have no occurrence;
- in the `closer` world (the same sentence owned by § 99 (3) as its closing words) both engines
  apply both operations (ledger:245 from 2021-03-01, ledger:346 from 2023-01-01; A likewise) and
  § 99 (3), (3a), (3b), (3c) are determined at 2026-12-31 (`s99-worlds-closer.json`); again no
  layout record. The re-enactment payloads carry no line breaks (events: 0).

**Cause:** payload ownership of the re-enacted § 99 (3)'s closing sentence (the W5 oracle world
`leaf` for `O:§ 99 (3)@payload:be85db05…` in A, `O:§ 99 (3)@payload:ledger:208` in C), not the
layout. The relation is not the mechanism and no ad hoc fix was made. For the coordinator: the
operations' own scope (closing words of (3)) is evidence for the `closer` reading of that
ownership dispute; that is an ownership-evidence question (W5's P4), not occurrence matching.

## 9. Outputs and limits

Data (`~/artalis.io/data/citation-kane/eval/a3/p23/ws/`): `runs/` (ws_runs.py, runs.log, the six
runs with manifests, `layout.jsonl` in the plain runs, boundary snapshots in the plain runs),
`census/census-{A,B,C}.json`, `controls/` (run_controls.sh, boundary.sh, conservation, commencement,
held-force and pre-commencement outputs), `w5/` (w5_projection.py, w5-projection.json, s188.py,
s188.json), `s99/` (s99_worlds.py, s99-worlds.json, s99-worlds-closer.json), `inspected.jsonl`
(54 lines: the W5 defect lines, the flank design snippets, § 188, § 204 (1), § 99 (3)).

**Limits.**
- Rule 1's character classes are a fixed allow-list (Latin letters to U+017F, digits, listed
  punctuation, § and quotes). A line break next to a dash is never a space, even where the source
  has a spaced dash ("–\n" 13 times and "\n–" 8 times in the Mt. base): such an operation stays
  refused (none occurs in A, B or C). A blank line or page break inside a unit (`\n\n`, 60 in the
  base) is never a word space.
- The engine has no soft-wrap evidence; rule 2 is proved and implemented but unused in production
  (the views already carry the evidenced joins; 0 line-end hyphens in the base and the events).
- The relation compares a window and the old words each on its own; a break at the window's edge
  is compared byte-exactly. Old words that begin or end with white space match only where that
  white space is the same byte.
- The Lean model covers the matcher on one text; the summing over a subtree's units and the
  effect on the state are the C's (`test_apply`), as `lifecycle` models texts as tokens.
- The mode C context check's white-space normalisation (`norm_ws`) is outside this relation and
  unchanged.
- The silent-omission recheck needs the score file and was not run here.
