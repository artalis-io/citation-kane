# A3 Phase 2.3 `simul`: simultaneous text replacement within one instruction

Status: **experimental development result.** Dated 2026-12-22. Branch `fix/a3-p23-simul` from
`feat/a3-p23-int` at ec3b896. Data (not in Git): `~/artalis.io/data/citation-kane/eval/a3/p23/simul/`
(§ 10). No evaluation truth was opened and nothing was scored. No ledger reached a mode A or B input.
No registered output, ledger, threshold, earlier run directory or receipt was changed. Instruction
grouping was not changed (the `grp` workstream owns it). Read by hand: R/2009/IRM/61 §§ 100, 101,
105, 116, 119 (Magyar Közlöny 2009-182/01.txt), TV/2013/252 § 175 (34) (2013-222/01.txt), Mt. § 9 (2)
as promulgated (2012-002/01.txt) and as re-enacted by TV/2019/34 § 100 (1) (2019-063/05.txt).
**A determination is not a correctness claim.**

## 1. Question and answer

`iorder` left Mt. § 9 (2) undetermined at 15 dates (2014-03-15 to 2019-01-01): of the two orders of
TV/2013/252 § 175 (34) a)'s two replacements, one applies both and the other finds "személyhez fűződő
jog" twice and refuses. Its open decision 2 named a simultaneous reading; this branch adds it.

- **Semantics.** An instruction's ReplaceText operations of one target are one *simultaneous
  substitution*: every replacement is matched against the text before the instruction, the chosen
  occurrences are replaced at once, and the words outside them are kept byte for byte. It is one item
  of the order enumeration; every other operation keeps the `iorder` treatment (§ 2.3).
- **Result at 2026-12-31** (fixed denominators 510 A / 513 C):

  | Run | int2 | simul |
  | --- | --- | --- |
  | A (= B) | 405/510 = 79.4% | **405/510 = 79.4%** (registered 397/502) |
  | C (v3.2 + `--primary`) | 416/513 = 81.1% | **433/513 = 84.4%** (registered 414/494) |

- **§ 9 (2) is determined at all 15 dates** in A, B and C, with one text, justified in § 4.
- **Collateral against int2: no unit-date becomes undetermined and no determined value changes**, in
  any mode. Newly determined: A, B § 9 (2) × 15; C exactly the 38 units / 1,220 unit-dates `iorder`
  had made undetermined (unit-date for unit-date), and the 14 possible units / 210 unit-dates `iorder`
  had made appear disappear again (the same list). Against p23int (before `iorder`) A has no difference
  and C none outside `l128`'s § 128 change: every newly determined value is p23int's.
- Ordering: the 8-seed permutation test and the exhaustive input-order check find **0 differences**
  (§ 7).

## 2. The rule

### 2.1 Basis in the gazette text

- § 100 (2) a): a text replacement (szövegcserés módosítás) is the text that takes the place of a part
  of a unit's text *in force* ("szerkezeti egysége valamely hatályos szövegrésze helyébe lépő szöveg").
  The old words of each replacement are words of the text in force before the provision, never words
  another replacement of the same provision wrote.
- § 101 (2): the amendment takes effect at the provision's entry into force: the replacements of one
  provision take effect at one time, not in a sequence.
- § 105 (3) b): a replaced text part lies within one unit (an occurrence never spans two units).
- § 116 (1): text replacements cannot be regulated in one provision with repeals of text parts; § 119
  (3) gives the repeal of a text part its own form. Deletion and annulment of words are therefore not
  text replacements in the sense of § 100 (2) a).

### 2.2 The substitution (model `Op.simText`, `simRes`; C `sim_step`)

- A **site** is one occurrence of a replacement's old words in a live unit of its scope, in the text
  before the instruction (every position, overlapping occurrences included; in the C, layout-equivalent
  positions when the replacement matches up to the layout, as formal/match).
- An **assignment** chooses sites. It is admissible when (a) the chosen spans are pairwise disjoint (no
  two replacements claim overlapping words; no occurrence is claimed by two), (b) every unchosen site
  overlaps a chosen one (an occurrence left alone lies in words another replacement takes), and (c)
  each replacement has exactly one chosen site, at least one if it replaces every occurrence (the
  exactly-once rule against the original text, other replacements' words excluded).
- **Refused** `occurrence` (existence kept, as every occurrence refusal of word operations): no
  admissible assignment (conflicting or missing words, or a count failing the exactly-once rule), two
  admissible assignments giving different texts (none is ever picked), or a replacement whose own
  occurrences overlap ("B B" in "B B B B": where its words begin is not established; an exhaustive
  search, § 5, showed the rule would otherwise determine the middle occurrence). More than 12 contested
  sites are not enumerated: refused `order`, fail closed.
- An uncontested site is in every admissible assignment (`iso_forced`): model and C enumerate the
  uncontested sites with every sublist of the contested ones.
- The replacements are read in a canonical order (`sortK rkey`): their listing order never matters.

### 2.3 Composition with the `iorder` rule, and the boundary

- `items`: the operations that are not ReplaceText sharing their target with another ReplaceText of
  the instruction, then one substitution per shared target. The order enumeration, consensus, typed
  blocker `instruction_order` and the 7! bound of `iorder` run over the items unchanged.
- Within a substitution there is no order to decide: by § 100 (2) a) no replacement reads another's
  output.
- Between a substitution and any other operation (insertion, re-enactment, repeal, annulment, title
  change, commencement, deletion or annulment of words) the text still fixes no order, so `iorder`
  still enumerates: a substitution and a deletion that disagree by order stay undetermined
  (`witness_iorder`, rows 24, 25, 31-34, `test_iorder`). § 100 (2) a) speaks of replacements only;
  making other operation types simultaneous would be a reading the text does not give.
- The applied events of an instruction are its own events in canonical order (`fixA`; C: rewritten
  after the canonical run), so reports keep every replacement's event.
- Not joined: replacements of different but nested targets (§ 9 and § 9 (2)) keep the order treatment
  (conservative); in the C, a ReplaceText with several targets or a range too. Neither occurs in A, B
  or C (§ 6).

## 3. Lean (`formal/lifecycle`)

New definitions (LifecycleDefs.lean): `Rep`, `Site`, `occs`, `sites`, `ovl`, `indep`, `dom`, `card`,
`admB`, `contested`, `iso`, `selfOvl`, `subs`, `SMAX`, `cands`, `sortP`, `splice`, `outU`, `simRes`,
`simBig`, `simEff`, `sortK`/`insK`/`dedupA`/`rkey`; `Op.simText rs us` in `preOp`, `effOp`, `reads`,
`textOp`, `wordOp`, `illScoped`, `opc`; `isRep`, `inSim`, `simTs`, `simEv`, `items`, `fixA`; `estepI`
over the items; `AllowedI` (Lifecycle.lean) over `itemsI`.

Theorems (all in `checks.json`; the general ones for every input):
- `simul_perm`, `simul_pre_perm`: the listing order changes neither decision nor result;
  `items_perm`: nor the instruction's items (so `iorder_input_free` needs no new hypothesis).
- `simul_atomic`: determined → every replacement has a chosen occurrence in its target's subtree and
  the effect is that assignment's; otherwise the state is unchanged.
- `simul_weave`: in every unit the original text is gaps and the chosen old words in turn, and the
  result is the *same gaps* with the new words in their places (preservation; no consumption: old
  words are segments of the original, new words appear verbatim).
- `simul_disjoint`; refusal: `simul_conflict` (two replacements whose only occurrences overlap),
  `simul_ambiguous` (a once-replacement with two occurrences outside every other's words),
  `simul_self`, `simul_refused` (no admissible assignment, or two that differ).
- `simul_determined` (determined exactly when an admissible assignment exists and all give the same
  units) and `simul_value` (the result is then every admissible assignment's).
- `iso_forced`, `items_cov`, `items_unc`, `items_unit`; locality lemmas (`simEff_local`, `simEff_x`,
  `simEff_dead`, `simEff_out`) used in `frame`, `eff_local`, `pre_local`, `eff_w_self`,
  `text_existence_frame`, `lifecycle_wf`, `eff_absent`.
- Restated over the items, still proved: `estepI_sound` (so `uncertainty_sound`, `owner_base_sound`),
  `iorder_consensus`, `iorder_sound`, `iorder_uncertain`, `iorder_typed`, `iorder_refused`,
  `iorder_input_free`, `estepI_applied` (hence `atomic_union`), `estepI_mono`, `estepI_weak`,
  `estepI_IX`, `estepI_attributed`.
- `decide`, axiom-free: `witness_simul` (the § 9 (2) shape "X J"→"Z J", "X"→"Z" on "X J X" determined
  "Z J Z" in both input orders; every "X"→"J" with "J"→"Q" gives "J Q J"; a conflict; an ambiguity)
  and `witness_iorder` (now a substitution against a deletion: undetermined, `iorder 1`).
- Correspondence: `iordTable` 19 → 37 rows: the § 9 (2) rows now determined, the iorder bound over
  eight deletions, no consumption, conflicts in both input orders, ambiguity, a substitution against a
  deletion at one and two positions and in two components, beside an insertion, a third replacement
  inside another's words, over a subtree, two differing assignments, dominance ("B B C B C"),
  self-overlap ("B B B B C"). Driver: unit texts up to six tokens.

## 4. § 9 (2), justified from the gazette

- **Text in force before 2014-03-15** (Mt. as promulgated, 2012-002/01.txt lines 63-65): "(2) A
  munkavállaló személyhez fűződő joga akkor korlátozható, … arányos. A személyhez fűződő jog
  korlátozásának módjáról, feltételeiről és várható tartamáról a munkavállalót előzetesen tájékoztatni
  kell."
- **The provision** (TV/2013/252 § 175 (34) a), 2013-222/01.txt): "9. § (2) bekezdésében a „személyhez
  fűződő joga” szövegrész helyébe a „személyiségi joga”, valamint a „személyhez fűződő jog” szövegrész
  helyébe „személyiségi jog” … szöveg lép", in force 2014-03-15.
- **Against the text in force:** "személyhez fűződő joga" occurs once. "személyhez fűződő jog" occurs
  twice: inside "személyhez fűződő joga" (the first replacement's words) and before "korlátozásának".
  The only admissible assignment gives the first replacement the first occurrence and the second
  replacement the second (the other would leave the first replacement without its words). Determined.
- **Value at each of the 15 dates** (2014-03-15, 2014-05-31, 2014-07-01, 2015-01-01, 2015-03-15,
  2015-03-27, 2016-01-01, 2016-04-16, 2016-06-18, 2016-09-01, 2017-01-01, 2017-03-24, 2018-01-01,
  2018-07-01, 2019-01-01), one text, the same in A, B and C (sha256 61d52dea…):
  "(2) A munkavállaló személyiségi joga akkor korlátozható, ha a korlátozás a munkaviszony
  rendeltetésével⏎közvetlenül összefüggő okból feltétlenül szükséges és a cél elérésével arányos. A
  személyiségi jog⏎korlátozásának módjáról, feltételeiről és várható tartamáról a munkavállalót
  előzetesen tájékoztatni kell.⏎"
  No other event of A touches § 9 (2) between these dates (the held (34) b) is § 9 (3)); the
  changes record both (34) a) events on 2014-03-15.
- **Corroboration:** TV/2019/34 § 100 (1) (2019-063/05.txt lines 1739-1742) re-enacts § 9 (2) from
  2019-04-26: "A munkavállaló személyiségi joga akkor korlátozható … A személyiségi jog korlátozásának
  módjáról, feltételeiről és várható tartamáról, továbbá …", the substitution's words with the 2019
  addition after "tartamáról".
- C: § 9 (3)'s two sentence-scoped replacements (§ 175 (34) b); held in A and B) are one substitution
  and determine "… a személyiségi jogáról … személyiségi jogáról …"; the § 175 instruction is refused in
  no order, so subtitle 5 and its members, § 56 (2), § 59, § 234 (3) and TV/2019/34 § 100's targets are
  determined again, with p23int's values.

## 5. C changes, tests, mutants

- `src/apply/apply.h`: `AP_OP_SIM` (internal, class TEXT), `ap_event.sim`/`nsim` (struct tagged).
- `src/apply/apply.c`: `step_group` builds the items (a synthetic AP_OP_SIM event per shared target:
  smallest member id and position, members by id); `iorder_step` takes the items and the instruction's
  events (applied list rewritten); `apply_group` runs `sim_step` (ready, preconditions, context check,
  sites, self-overlap, bound, enumeration, comparison, effect, one `ap_chg` per member and unit).
- `test/test_apply.c`: `test_simul` (§ 9 (2) in both input orders at one and two positions, both
  events applied; no consumption; a replacement matching only another's output refused; conflict;
  ambiguity; every-occurrence with one occurrence inside another's words; the § 9 (3) sentence pair in
  both orders); `test_iorder` updated (substitution against a deletion; the bound over deletions; the
  24-permutation input-order test unchanged, passing).
- Mutants 73 → **80** (`checks.json`). New: `simul-not-formed`, `simul-first-assignment`,
  `simul-card-relaxed`, `simul-bound-widened`, `simul-applied-items`, `simul-self-overlap-allowed`,
  `simul-dominance-dropped`, each rejected by `iordTable`. `iorder-not-enumerated`'s edit follows the
  split line (same effect). `iorder-position-trusted` is now rejected by `twoTable2` only (its
  `iordTable` rows became determined substitutions, and with a substitution against a deletion the
  first-refusal runs cover the difference): its registered theorem was changed to `twoTable2`.
- Pre-check (each mutated C's tables regenerated and every row evaluated against the model with
  `lean --run`): all 80 rejected by their registered theorem. 76 were run against the 33-row driver,
  the four last added or affected (`iorder-position-trusted`, `iorder-product-dropped`,
  `simul-self-overlap-allowed`, `simul-dominance-dropped`) against the final 37-row driver; the rows
  added later only add checks. CI: 40 lifecycle shards of at most two.
- The dominance and self-overlap rows come from a brute-force search over two replacements and texts
  of up to five tokens: dominance first matters at five tokens.

## 6. Census

- Instructions with ≥ 2 REPLACE_TEXT (main events): A 3, B 3, C 9 (k = 8, 2, 2, 3, 2, 4, 2, 10, 5).
- Shared targets (substitutions formed): A and B one each (§ 9 (2); the § 9 (3) pair is held); C three
  (§ 9 (2), the § 9 (3) sentence pair, § 297 (4) in TV/2020/135 § 40, whose input is undetermined in
  every run, unchanged). No REPLACE_TEXT with several targets or a range; no nested-target pair.
- No refusal by the substitution's bound or by self-overlap in any run.

## 7. Controls (`controls/`)

| Control | A | B | C |
| --- | --- | --- | --- |
| census vs int2 (48 dates) | § 9 (2) × 15 newly determined; 0 undetermined, **0 changed values** | the same | 38 units / 1,220 unit-dates newly determined (= `iorder`'s list), 14 possible units / 210 unit-dates gone (= `iorder`'s appeared); 0 undetermined, **0 changed values** |
| census vs int2 plain | the same | the same | the same |
| census vs p23int | identical | – | identical outside § 128 (`l128`) |
| unsafe vs p22int and vs int2 | **0** | 0 | 0 |
| A/C common census | 381 units, 16,715 unit-dates, **0 value disagreements** (181 history only) | | |
| conservation | 0 unaccounted (324 covered, 1 inert) | the same | – |
| pre-commencement | 275 changes, 4 resurrections, **0 violations** | the same | 277, 4, **0** |
| held force | 10 held, 1,765 unit-dates, **0 violations** | the same | 2, 43, **0** |
| commencement boundary | 41 dates, **0 violations** (exit 1 by design: 1,659 / 7,207 changed vs p22int) | the same | 41, **0** (3,092 / 8,018 changed vs p22int) |
| silent-omission substitute | 437 present, 8 superseded | the same | – |
| permutation test (8 seeds, plain) | **0 in every seed** | **0 in every seed** | **0 in every seed** |
| exhaustive input orders (§ 7.1) | 3 instructions, 6 variants, **0** | 3, 6, **0** | 9, 179, **0** |

### 7.1 Exhaustive input orders (`simul_exhaustive.py`)

For every instruction with ≥ 2 REPLACE_TEXT events, the input lines of those events were permuted (the
others in place), each variant run through the engine on all 48 dates and compared with the plain run
(`mt_p23_order.compare_states`). Every permutation when k! ≤ 720 (A, B: three pairs each; C: seven
instructions, 158 variants). Above it (C: § 175 (3)+(34)+(4), k = 8; TV/2022/74 § 150, k = 10): every
combination of each target's replacements' orders plus every rotation of all (11 and 10 variants), not
all k! orders. **191 variants, 0 differences.**

## 8. Checks

| Check | Result |
| --- | --- |
| lifecycle `--no-mutants` at e993e46 (shared lock) | **pass**: Defs 7.3 s, Data 1.5 s, `Lifecycle.lean` **4,840 s** (peak 2,981 MB; load average about 45 from other jobs), axioms pass, `lean --run` **100,000 cases, 0 disagreements** |
| match, structure `--no-mutants` | **pass** (144 s; 45 s); their tables byte-identical (their drivers do not reach `cik_ap_run`) |
| mutant pre-check (80, § 5) | **80/80 rejected**; not run in Lean locally (CI) |
| development differential before the run | 100,000 random cases, 0 disagreements; every table (4,457 rows) agrees |
| `make -j8 check` | pass (`apply_mutants.py`, `test_formal_shards.py` with 40 shards) |
| `make lint` | pass |
| `make sanitize` (Homebrew clang) | **pass** (no sanitizer report; gold sets wrong_confident 0) |

Source maps of lifecycle, match and structure reviewed against `apply.c` and updated (`--review`).

**Not run here:** the 80 lifecycle mutants in Lean (CI); Linux GCC, Windows; `make thread-sanitize`,
`make fuzz`; leave-one-out, increments, `nogeometry`, C-v31.

## 9. Limits and open decisions

1. Nested targets are not joined (§ 2.3): replacements on § 9 and on § 9 (2) of one instruction keep
   the order treatment. None occurs; joining them needs a substitution over several targets.
2. The C's scoped (sentence, opening, closing, title), layout-equivalent and context-checked
   replacements are not in the model (as before); `test_simul` and the runs exercise them.
3. A self-overlapping replacement inside a substitution is refused, where alone the exact matcher's
   non-overlapping count would read it (the layout matcher already refuses overlaps). Conservative.
4. Exhaustive ordering of the two large C instructions is not all k! orders (§ 7.1).
5. The determination is the engine's reading of the gazette text, reasoned in § 4; no consolidated
   text was consulted (none admissible).

## 10. Data (`eval/a3/p23/simul/`)

- `runs/`: `simul_runs.py` (copy of int2's `p23int2_runs.py`: paths, branch, names, manifest version
  only), `batch.sh`, `batch.log`, `p23simul-{A,B,C}` and `-plain` with manifests. Events equal int2's:
  A 2d3d1dc1…, B 1a41a5d0…, C 00869ad3…. Consensus seconds: A 2,364, B 2,357, C 1,772.
- `controls/`: `controls.json`, `brief.json`, `rechecks/`, `permute/`, `exhaustive-{A,B,C}.json`;
  scripts `simul_controls.py`, `simul_rechecks.sh`, `simul_permute.sh`, `simul_exhaustive.py`.
- `formal/`: `formal.sh` and logs; `make-check.log`, `make-lint.log`, `make-sanitize.log`.

## 11. Commits and CI

- Engine and model of every run: e993e46 (signed). The receipt commit changes no engine source; a
  commit cannot carry its own CI run (the run id is in the report).
