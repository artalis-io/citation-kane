# A3 Phase 2.3, workstream `struct`: structural refusals and the structural semantic extensions (P1)

Status: **experimental development result.** Dated 2026-12-21. Branch `fix/a3-p23-struct` from
`feat/a3-p23` at 4f4f45f. No registered output, ledger, scorer, threshold or earlier run
directory was changed; no evaluation truth was opened. Data:
`~/artalis.io/data/citation-kane/eval/a3/p23/struct/` (runs, controls, `inspected.jsonl`, 13
lines). **A determination is not a correctness claim.**

## 1. What changed

| Item | Mechanism | Where |
| --- | --- | --- |
| 1. Label refusals | the payload's gazette line starts as candidate evidence of unit starts; the flat reading and the line reading are combined, the line reading used only where the flat one is refused, disagreement refused `boundary` | `tools/a3_payload_lines.py` (driver step), `cik_ap_split_lines`, `cik_ap_payload_bounds_lines`, `cik_ap_lines_combine`, `read_payload` (src/apply) |
| 2./4. Compound refusal, subtitle membership | a subtitle re-enacted with some of the sections it heads: the heading replaced, the named sections re-enacted, the omitted heads ended, in one atomic instruction; an omitted head of unestablished membership refuses `membership` | `compound_heads`, `expand`, `apply_uop` (`end` operations), src/apply/apply.c |
| 3. p) → r) | the label-sequence gap: p → r and v → x, only at line starts | `cik_ap_seq_gap`, `successor_gap`, src/apply/split.c |

The units' texts are always the flat payload's bytes (a line reading only moves unit
boundaries), so no determined value changes because of the layout. The ownership evidence
(closing words) still reads only the text's own line breaks: the line starts never settle an
ownership dispute (that is P4's block-width question).

### 1.1 Label refusals: line evidence (item 1)

`tools/a3_payload_lines.py` finds each REENACT/INSERT payload in its instrument's gazette view
(characters in order, white space and „ ” ignored). Exactly one occurrence is required; several
are narrowed only by the event's own provenance span, and only when that span **contains**
exactly one (mode C: `provenance.payload.span`; modes A/B: `provenance.issue_span` less the
instrument's start in its issue). It writes `payload_lines: {"bytes", "starts"}`: the flat byte
offsets where the view starts a line (a token start whose view character has only blanks, tabs
or „ before it on its line). Coverage: A/B 270 of 271 payloads (268 unique, 2 by span, 1 not
decidable), C 306 of 307 (304, 2, 1).

The engine (`read_payload`) splits the payload flat, then with the line starts, and combines
(`cik_ap_lines_combine`, Lean `combine`): no line evidence → flat; both read the same units →
flat; flat refused, lines read → lines; flat reads and lines refuse, or both read different
units → refused `boundary`; both refused → the flat refusal. The operative expression's targets
still decide which units the payload must hold (the LIST/RANGE expectations are unchanged).
`amend-apply` rejects line starts that do not fit the payload (length, offsets, a start not after
white space).

### 1.2 The label-sequence gap (item 3)

Evidence (all 3,207 gazette issue views, 42,215 files): transitions between consecutive lettered
point lines. A "p)" line is followed by "q)" 971 times and by "r)" 21 times (2.1%); "v)" by "w)"
215 and by "x)" 12 (5.3%); for every other letter the skip rate is 0.17%–0.69% (o → q 0.69%,
q → s 0.26%). Read by hand: 20 of the 21 p → r cases are continuous lists whose drafter omitted q
(the 21st, 2018-184/01, is a new list starting at q) after a list ending at p)); all 12 v → x
are continuous lists omitting w. q and w are the Latin letters foreign to the traditional
Hungarian alphabet; the convention evidenced is that a drafter may skip them.

Rule (`cik_ap_seq_gap`, Lean `seqGap`, `succ`): b follows a also when a = p, b = r or a = v,
b = x (single letters, after a subpoint's prefix), **only when the labels are read at line
starts** (the text's own line breaks or given line starts). Never in single-line text, never any
other letter, digraph rules unchanged. Abstention: a skipped letter that occurs later is out of
sequence (refused, test `a gap whose letter follows`); in single-line text the gap is refused as
before. The base Mt. splits byte-identically.

### 1.3 Membership-changing subtitle replacement (items 2 and 4)

TV/2021/130 § 74: "Az Mt. 87. alcíme helyébe a következő rendelkezés lép:" with the heading and
§ 196 only; subtitle 87 headed §§ 196 and 197. The instrument replaces the structural unit; the
payload's own words establish the heading and § 196; § 197, an established member the payload
omits, ends with the replacement. The C previously refused every compound whose sections differ
from the heads (`compound`). Now (`compound_heads`): every payload section must be a live section
the subtitle heads (unchanged); the live heads it omits must each be an **established member**
(`cik_ap_member == 1`), else `membership` (never guessed); they become `end` operations of the
same instruction (journal: all or nothing). Provenance: the omitted section's change is
`REENACT`, in force → repealed, on the replacement's date. Membership is read at the date (an
added section that cannot yet exist is not a head); the base layout is never changed, so the
earlier membership is read back at every earlier date. A payload section the subtitle does not
head still refuses `compound`; a possible member the payload names is placed by the instrument's
own words (C only, not modelled).

### 1.4 Date context (coordinator decision of 2026-12-21; a general correctness fix)

The first runs showed the flat splitter taking an ordinal day for a numbered point ("2012.
július 1. napján", "november 1. és december 25–26."): p22int reports phantom units
**§ 298 (1) 1.** and **§ 102 (1) 1.** (A, B, C). The disagreement rule (kept) refused those
payloads. The root cause is fixed in the splitter (`cik_ap_date_context`, Lean `dateCtx`): a
numbered label whose preceding word is a month name (lower case or capitalised) is **never a
label when it does not start a line**; at a line start after a month that ends the line before,
the split **abstains** (refused, `ambiguous`); otherwise nothing changes. Evidence (all gazette
views): a month name followed on the same line by "N." occurs 54,511 times; the 401 cases
followed by a capitalised word were read by hand by their continuation (the 25 most frequent
continuations, about 370 cases, and the rest sampled): every one a date (tables of dates,
deadlines, "Május 1. tér"), none a numbered point. After a line break the pattern occurs 1,481
times and includes real numbered points ("2015. május–június / 2. A Honvédelmi …", numbered
tables): ambiguous, hence the abstention. Effect on the Mt.: the base splits byte-identically;
of all A and C payloads exactly the three that were refused `boundary` change (TV/2012/86 § 85
(47), TV/2017/13 § 4, TV/2026/72 § 3; ledger:045, :164, :381): their flat and line readings now
agree and they apply.

## 2. Lean (semantics first)

**formal/lifecycle** (the model already nests a container's members under it, so its
`.reenact` of the nested subtitle is exactly the membership-changing replacement; the C was the
one refusing). Model change: `trEv` refuses a compound re-enactment of a container with an
omitted possible member (`possR`) as `unplacedEnd` with copies (as for ends). New theorems:
`replace_effect` (omitted units end, outside unchanged), `replace_neighbours` (units not nested
under the container keep their values), `replace_exact`, `replace_unknown`, `replace_parent`
(every top-level unit is an established member, established outside, unable to exist at the date,
named by the payload, or refuses with a copy marking it uncertain), `replace_atomic`,
`replace_history` (an event after t never changes the run at t; with `hist_later_trEv` for the
layout), `witness_replace` (non-vacuity, `decide`), and the correspondence table `memTable2`
(11 `rep` rows exported by driver.c from the C's compound: full and reduced payload, held,
unresolved, possible member omitted or with every head named, a member inserted after, atomic
with a refused operation, a later change of the omitted section, an omitted section already
repealed). C mutants: `replacement-omitted-member-kept`, `replacement-membership-unchecked`,
`replacement-refused-as-before` (memTable2).

**formal/structure** (new area): `StructureDefs.lean` (successor relation with the gap, the
combination, line starts on a list), `Structure.lean`: `no_gap_single_line`, `gap_monotone`,
`gap_only_qw`, `seqGap_skips`, `gap_letter`, `combine_flat_unchanged`, `combine_lines_only`,
`combine_no_override`, `combine_disagree`, `combine_agree`, `combine_both_refused`;
`date_never_label` (a label candidate preceded by a month name on its line is never a label),
`date_line_abstains`, `date_other_unchanged`; by `decide` (axiom-free): `succ_increasing`,
`witness_gap`, `succTable0`-`succTable7` (5,364 successor rows from `cik_ap_successor`),
`combTable` (16), `splitTable`, `pbTable` (line starts given to the splitter and to the payload
boundaries), `dateTable` (48 rows of `cik_ap_date_context`: the months lower and capitalised,
other words, with and without a line start), `dateSplitTable` (the splitter on a day after a
month, a label at a line start after a month, numbered points without one). C mutants (10): gap
without line evidence, gap for any letter, gap not taken, disagreement accepted, lines override
flat, split and payload line starts ignored, month context dropped, line start not abstaining,
date context ignored by the split.

Formal runs and their results are in § 6.


## 3. C changes and tests

src/apply/split.c, apply.c, apply.h; test/amend_apply.c (`payload_lines` input, `"lines"` in
`--payloads`). test/test_apply.c: the compound tests changed to the new semantics (§ 2 ends, § 3
untouched, provenance, earlier date, atomicity, an omitted head of unestablished membership
refused), `test_payload_lines` (gap with and without lines, given line starts, ownership
unchanged, engine: read, disagreement refused, agreement unchanged, the combination).
tools/apply_mutants.py: 12 new mutants; **98/98 rejected**. Date-context tests in `test_payload_lines`.

## 4. Runs and census (vs p22int, all 48 dates)

Configurations (`runs/p23struct_runs.py`): `struct-plain-M` (p22int-noconsensus inputs, struct
engine, line evidence), `struct-M` (+ consensus), `struct-nolines-plain-M` (engine only),
`struct-nostruct-plain-A` (not admissible: Mth. inventory without structural repeals/guard).

| Census vs p22int | to determined (units / at 2026-12-31) | to undetermined | determined value changed | appeared / disappeared (final) |
| --- | ---: | ---: | ---: | --- |
| A (= B) | 17 / 17 | **0** | **0** | 5 / 2 |
| C | 60 / 57 | **0** | **0** | 5 / 2 |
| nolines A, B | 0 | 0 | 0 | 0 / 2 (the phantoms only) |
| nolines C | 16 / 16 | 0 | 0 | 0 / 2 (subtitle 87; the phantoms) |

**Newly determined (2026-12-31).** A, B: § 104, § 104 (1), (2), (2) a)–c), e), (3)–(5);
§ 28, § 28 (1)–(6). C: those of § 104, subtitle 87 with § 196 (1)–(5) and § 197 (1)–(5)
(§ 197 determined repealed from 2022-06-01), § 135 (1)–(3) with their points, § 213, § 213 b),
§ 295 (4), § 55, § 55 (1) b), c). **Collateral: none.**

**The only determined-structure change: correction of a p22 silent defect** (the phantom
units). In A, B and C alike: **§ 298 (1) 1.** disappears at all 46 grid dates from 2012-07-01
to 2026-12-31 and **§ 102 (1) 1.** at all 29 grid dates from 2017-03-24 to 2026-12-31 (in
p22int: existence determined, in force, text undetermined); their parents' own text becomes
determined at the same unit-dates (§ 298 (1): 46, § 102 (1): 29; `own_determined` false →
true; the own text is the paragraph's words including the day, "… 2012. július 1. napján lép
hatályba."); no full text, state or lifecycle changes. Every unit-date is listed in
`controls/phantom-removal.json` and the census files. § 135 (2) r), s), § 28 (7)–(9) now exist
as nodes (absent at 2026-12-31 in A; r), s) in force in C).

**Unsafe recovery: none.** The check flags 42 unit-dates in C (§ 213 b), § 55 (1) b), c): a
REPEAL_TEXT of words before the date); each operation's words are absent from the determined
text (effect present), the unit rightly stays in force. A and B: 0. No other-mode value
disagreement.

**§ 227 (1) b) counterexample:** struct-A repealed (determined); struct-nostruct-plain-A in
force (determined): the counterexample reappears without structural extraction and guard, as
required.

**Structural regression population:** `test/fixtures/a3-structural-regression.json` (50 repeals
of other acts) passes its check in `make check` and is not an input of any run (events target
the Mt. only).

## 5. W5 measures

| | p22int registered | struct registered | fixed denominator |
| --- | --- | --- | --- |
| A (= B) | 60.39% (308/510) | **63.06% (321/509)** | 63.14% (322/510) |
| C | 60.62% (311/513) | **68.25% (344/504)** | 68.81% (353/513) |

Recovered against W5's projection (units of the 202 whose sufficient sets contain the root):

| Root (W5) | A: recovered / in sets / W5 sole | C |
| --- | --- | --- |
| P1-lines § 104 (TV/2016/67 § 124) | 8 / 9 / 9 | 8 / 9 / 9 (ledger:156) |
| P1-lines § 28 (TV/2013/252 § 175 (10)) | 6 / 6 / 6 | 0 / 83 / 0 (ledger:120; the § 175 group stays held by ledger:110/114) |
| P1-qgap § 135 (TV/2018/116 § 11) | 0 / 18 / 0 | 21 / 34 / 21 (ledger:184) |
| P1-lines § 135 (TV/2013/103 § 8 (11), revealed) | 0 / 18 / 0 | – |
| P1-compound subtitle 87 (TV/2021/130 § 74) | 0 / 13 / 0 | 13 / 13 / 13 (ledger:255) |
| P1 alone (W5 class) | **14 of 33** | **42 of 43** |

Newly exposed downstream blockers:
- § 104 (2) d): the payload's closing-words ownership (`esetében.` after d)), P4.
- § 135 (A): TV/2018/116's payload now reads (gap + lines) but its range target (1)–(3) needs
  § 135 (1)–(3) determined, and § 135 (1), (2) carry the closing-words ownership dispute of the
  TV/2013/103 § 8 (11) payload (blockers `uncertain_input`, then `ownership`). **The TV/2013/103
  "label refusal" is not a label refusal:** the flat payload splits; W5's refusal appeared only
  under its partial multi-line encoding. Its real root is payload ownership by layout (P4), so the
  18 § 135 units need P4, not P1. In C the target is § 135 (2) alone and the units recover.
- Subtitle 87 (A): the replacement semantics is in place, but the event stays held by its
  conditional commencement (P2-conditional, H/2022/ME/30); with that evidence (workstream `inv`)
  it would apply. In C (ledger date) it applies.
- C § 28: ledger:120 now reads, but its instruction group stays held (ledger:110/114).

A/C exclusivity (changed, 2026-12-31): p22 A-only 52, C-only 55 → struct 55, 78. Common census
(W5's method, struct-A vs struct-C): **266** common units, 2,941 unit-dates compared, **0 value
disagreements**, 27 history-only (p22: 256, 2,826, 0, 27).

## 6. Controls

Outputs: `controls/` (data dir); scripts `p23struct_controls.py`, `p23struct_rechecks.sh`.

| Control | A (= B) | C |
| --- | --- | --- |
| conservation (`a3_conservation.py check`) | **0 unaccounted**; applied 233, held 106, inert 2, supplementary 1, superseded 1; instructions 324 covered + 1 inert | – (mode C not covered by the tool) |
| pre-commencement (`mt_p22_precommence_check.py`) | 214 changes, 4 exits checked, **0 violations** | 277, 3, **0** |
| held force (`mt_p22_held_force_check.py`) | 47 held events, 7,366 unit-dates, 7,324 undetermined, 42 settled later, **0 violations** | 4, 123, 123, 0, **0** |
| commencement boundary (`mt_p22_commencement_check.py`, plain runs with boundary snapshots) | 42 boundary dates, **0 violations** | 41, **0** |
| silent omissions (`mt_p22_silent_recheck.py`, the 473 items of p22int's final runs taken from `p22/runs-final/regress/silent-recheck.json`; the score file not opened) | **465 effect present, 8 superseded, 0 absent** | no items |
| unsafe recovery | 0 | 0 (42 flags explained, § 4) |
| § 227 (1) b) | repealed in struct-A; in force in the inadmissible nostruct run | – |
| 256-common census | 266 common, 0 value disagreements | |
| apply mutants (`tools/apply_mutants.py`) | 98/98 rejected (12 new) | |
| formal/structure (`tools/formal.py --area structure`, local, with mutants) | pass; 10/10 C mutants rejected; tables axiom-free | |
| formal/lifecycle (`--no-mutants`, local, at f089ead; the date fix leaves its exported table byte-identical) | pass: Lifecycle.lean 2,096 s, axioms, 100,000-case differential 0 disagreements; the 58 mutants (3 new) run in CI's 12 shards | |

CI: see the final report (run ids are recorded there).

## 7. Known limits

- The disagreement rule refuses (coordinator decision: kept); the date-context fix removes the
  only disagreements found. A future disagreement is refused, never resolved by the layout.
- A numbered point at a line start after a line ending in a month name is refused (abstention);
  none occurs in the Mt.'s base or payloads.
- Payloads without a unique view occurrence (1 in A/B, 1 in C) get no line evidence.
- The gap admits only q and w; other skips stay refused.
- A possible member named by a replacement's payload is applied by the C on the instrument's
  words and not represented in the model.
- `ws` changes src/apply/apply.c occurrence matching; both branches change apply.c/apply.h and
  test/amend_apply.c (disjoint hunks); the formal source maps need a joint review on integration.
