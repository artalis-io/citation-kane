/-
The legislative lifecycle (docs/design/mt-phase2-design.md § 2-7, 9, 11 and 12):
the reference semantics of the experimental reconstruction engine
(src/apply/apply.c), written before it, which is tested against it.

* Model (LifecycleDefs.lean). Addresses are paths of (level, label); a
  unit's value is its lifecycle (absent, awaiting commencement, in force,
  repealed, never commenced), its text (tokens) and its title. Events carry
  an operation (re-enactment, insertion, text replacement, repeal and
  annulment of words with an exactly-once or every-occurrence flag, title
  replacement, repeal and annulment of a unit, commencement, and the untyped
  boundary event "unit-level end with words", always refused), a target, the pre-commencement flag, the order
  key (date, phase, promulgation, instrument, position; the phase puts
  pre-commencement changes before commencements on one date), an
  instruction and a certainty flag; an unresolved time is no date.
  `preOp` gives design § 4's refusal codes; `effOp` the effect;
  `applyAll` one instruction, all or nothing (the concrete semantics);
  `estepG` the engine's step, which tracks for every unit whether it is
  determined, whether its existence (lifecycle and title) is, its blockers
  and its resolved intervals; `run`/`runO` all events by a date, block by
  block (one date and phase). Within a block the order key decides nothing
  (A3 Phase 2.3): `adm` gives the admissible orders of the block's
  instructions (every order, or those respecting the precedences `aft` the
  driver established), `canon` the one applied, and `mergeU` keeps a unit
  determined only when every admissible order determines it the same.
* Structural ownership (notes of 2026-12-18, design § 11). A split is its
  fragments in document order, each with its possible owners (`Frag`); a
  unit's own text and full text under a resolution (`ownText`, `fullText`);
  the possible owners of disputed words start undetermined with existence
  determined (`initO`, blocker `owner`); payload units carry their
  ownership (`PE.own`); `fullDet` the engine's full-text determination.
* Theorems (for every input):
  - `frame`: an operation changes only its target's subtree (and so, by an
    insertion, its parent's set of children);
  - `order_independent`: a permutation of the events gives the same run;
  - same-day ordering (A3 Phase 2.3): `adm_exact` (the admissible orders
    are exactly the permutations of the block respecting every stated
    precedence, or all of them when none does; `perms_mem`, `adm_resp`,
    `canon_mem`), `consensus_accepted` and `consensus_value` (a block
    determines a unit exactly when every admissible order determines it with
    one value, and that is its value; `stepBlock_det`, `stepBlock_ex`,
    `stepBlock_wd` per dimension), `uncertainty_preserved` and
    `existence_preserved` (two admissible orders that disagree leave the unit
    undetermined), `confluent_unit` and `pair_consensus` (commuting
    instructions may be applied in either order; two incomparable ones are
    accepted only when both orders agree), `precedence_applied` (a single
    admissible order, an established precedence, is applied whatever the
    key), `block_order_free` (the order in which a block's groups are
    presented never changes what it determines nor a determined value), and
    `uncertainty_sound` over every admissible order of every block
    (`Completes`, `mergeU_sound`);
  - the orders of one instruction's operations (A3 Phase 2.3, iorder): no
    textual position or input order fixes one; `estepI` applies the canonical
    order (`icanon`, by content) and keeps a unit determined only when every
    order of the operations agrees (`mergeI`). `iorder_consensus` (determined
    exactly when every order determines it with one value), `iorder_sound` (a
    determined value is the value of every order), `iorder_uncertain` (two
    orders that disagree leave it undetermined), `iorder_typed` (the blocker
    `iorder` names the instruction), `iorder_refused` (above `IMAX` orders the
    instruction is refused `order`, fail closed), `iorder_input_free`
    (presenting the operations in another order changes nothing determined),
    `estepI_sound` (every concrete step, `AllowedI`, applies them in any
    order), `witness_iorder` (a substitution and a deletion that disagree);
  - simultaneous text replacement (A3 Phase 2.3, simul; R/2009/IRM/61
    § 100 (2) a): a replacement takes the place of words of the text in
    force): an instruction's replacements of one target are one item, a
    simultaneous substitution (`items`, `Op.simText`), matched against the
    text before the instruction and applied at once; every other operation
    keeps the order treatment above. `simul_perm` (the order in which the
    replacements are listed changes neither the decision nor the result;
    `simul_pre_perm`, `items_perm`: nor the instruction's items),
    `simul_atomic` (all or nothing: a determined substitution gives every
    replacement a chosen occurrence, otherwise it changes nothing),
    `simul_weave` (preservation and no consumption: in every unit the original
    is gaps and old words in turn and the result the same gaps, byte for byte,
    with the new words in their places), `simul_disjoint` (chosen spans never
    overlap), `simul_conflict`, `simul_ambiguous`, `simul_self` and
    `simul_refused` (overlapping claims, an occurrence count that fails the
    exactly-once rule outside every other replacement's words, a replacement
    whose own occurrences overlap, and admissible assignments that differ are
    refused), `simul_determined` and `simul_value` (determined exactly when an
    admissible assignment exists and all give the same text, which is then the
    result), `iso_forced` (an uncontested occurrence is in every admissible
    assignment, so the enumeration loses nothing), `items_cov`;
    `witness_simul` (the Mt. § 9 (2) shape determined in both input orders,
    no consumption, a conflict, an ambiguity);
  - `atomic_union`: the applied events are a union of whole instructions,
    each in some order of its operations;
  - `precondition_exact`: an instruction is applied only when every
    precondition holds in the state just before its operation, refused
    exactly when one fails (`refusal_named`: with its code);
  - `uncertainty_sound`: a unit reported determined has its reported value
    in every concrete run the engine stands for (`Completes`), which include
    every completion of the uncertain events: each replaced by any operation
    on its target or skipped (`completion_allowed`), an unresolved one taking
    effect at any later step (`deferred_allowed`), and every resolution of a
    payload's disputed ownership (`payload_resolution_allowed`);
  - `replacement_resolves`: a certain, dated re-enactment of a unit whose
    existence is determined determines every unit of its payload whose own
    text the payload establishes, with a value independent of earlier
    completions and of the payload's resolution;
  - `uncertainty_monotone`: holding one more event never makes a unit
    determined, nor changes a determined unit's value;
  - `commute_irrelevant`: instructions that agree in both orders on the
    universe agree everywhere;
  - `lifecycle_wf`: on a coherent state an applied operation moves units only
    along design § 2's transitions (with the two of the model notes);
  - ownership: `own_text_sound` and `own_text_tight` (a unit's own text is
    the same under every resolution exactly when it may own no disputed
    fragment), `full_text_sound` and `full_text_tight` (a unit's full text
    is, exactly when every disputed fragment's possible owners lie all in
    its subtree or all outside), `ownership_sound` (for every resolution of
    a split and every completion, a unit the engine reports determined has
    its value; `owner_base_sound` for any base differing only in the
    possible owners' texts), `owner_undetermined`, `full_det_sound` (the
    engine's full-text determination at the split);
  - destructive scope (A3 Phase 2.1): `text_existence_frame` (a text-level
    operation changes no lifecycle), `annulText_as_deleteText` (same text,
    distinct type), `illScoped_refused`, `destructive_local` (a unit-level
    end changes only its target's subtree), `scope_attributed` (one step) and
    `run_scope_attributed` (a whole run, from any ownership input: every
    lifecycle change comes from a unit-level operation on the unit or an
    ancestor), `run_text_life`;
  - typed uncertainty (notes of 2026-12-18, § 12): a unit's status is
    existence, content, structure, time and a completeness label
    (`tstatus`, `kOf`); a held event's doubt may be content only (`coEv`),
    whose completions keep the lifecycle and title of `coKeep`'s units
    (`typed_completion_allowed`; `completion_allowed` now for
    operation-level doubts); an occurrence refusal of text operations raises
    content only (`refKeep`). `typed_sound` (every known component agrees
    across the concrete runs; `uncertainty_sound` is its value component),
    `content_recovery`, `existence_not_recovered_by_replace`,
    `recovery_sound` and `replace_text_no_recovery` (only an applied
    overwrite clears a component), `typed_frame`, `uncertainty_propagates`
    and `ready_needs`, `history_preserved`, `idempotent_mark` and
    `idempotent_reenact`, `dependency_closure`, `ownership_common_ancestor`,
    `k_label_only` and `k_monotone`, `typed_monotone`;
  - container membership (design § 13): `container_end_local`,
    `membership_refused`;
  - per-unit commencement (A3 Phase 2.2): a unit's existence, wording and
    entry into force are three dimensions (`dims`, `Force`), each known or
    not (`wd`: wording; `ex`: lifecycle). A commencement carries exceptions
    (`commence_exception`: the exception overrides the general commencement
    on the excepted subtrees only, `commence_exception_keeps`,
    `commence_reaches`), changes no wording (`commence_w`) and only awaiting
    units (`commence_only_awaiting`; `repeal_before_commence`: a unit
    repealed before it commenced never enters into force; `commence_pre`: its
    commencement is then no refusal); a change before commencement applies to
    an awaiting unit and leaves it awaiting (`precommence_awaiting`); a
    snapshot at `t` applies exactly the events dated on or before `t`
    (`schedule_inclusive`: inclusive on the date, exclusive the day before).
    A commencement of unresolved date whose doubt is the date only (`foEv`,
    `markF`, `fsticky`) leaves exactly its reach with the lifecycle and time
    unknown and the wording known (`force_doubt_exact`), every completion of
    it, now or later, is a step the engine stands for
    (`force_completion_allowed`, `force_deferred_allowed`), and
    `dims_sound` shows every known dimension sound. Witnesses at the day
    before, of and after each date (`witness_commence_*`);
  - structural repeal over historical membership (A3 Phase 2.2, design
    § 15): `hist_later_irrelevant` and `hist_later_trEv` (events after the
    end's date never change it), `hist_earlier_member` (a unit created by
    the date is a possible member), `hist_after_excluded`,
    `struct_end_exact` and `struct_end_local` (heading, members and their
    subordinate structure, nothing else), `struct_end_unknown` (unknown
    membership: the container and every possible member refused and
    covered), `end_idempotent` (no resurrection);
  - instruction granularity (A3 Phase 2.3, docs/a3/mt-p23-cgran.md): an
    instruction `g ++ h` presented as two instructions `g` and `h` loses no
    determination and changes no determined value (`split_preserves_det`,
    from `tryG_append`, `tryG_applied_irrel` and `estepG_frame_u`); a held
    part marks exactly its targets' subtrees (`split_held_exact`) and, under
    disjoint effects, never its sibling's (`split_held_spares`);
  - witnesses by `decide`: resolution, the existence counterexample of the
    model notes, every refusal code, atomicity, pre-commencement, a
    same-date conflict, a same-day order with and without an established
    precedence (`witness_order`), an unresolved time, locality, ownership (disputed
    and established words, with and without events), one per operation type
    (`witness_scope`), typed operations on a disputed chain
    (`witness_scope_owner`), content recovery and its refusal, typed
    refusals, two resolved intervals, idempotence, completeness, membership
    (`witness_membership`), historical membership (`witness_hist`).
* Correspondence: rows exported by driver.c from the real C (`decide`, no
  axioms), each with every unit's typed status and completeness count:
  1,375 over hand-made bases (`oneTable0`-`twoTable4`), 642 same-day
  ordering rows (`ordTable0`: every pair of 15 templates from one
  instrument; `ordTable1`: from two instruments with the precedence "the
  second follows the first" against the order key; `ordTable2`: triples of
  four templates with no precedence, one precedence, and a contradictory
  one), 37 rows of one instruction's operations (`iordTable`: the Mt. § 9 (2)
  shape in both input orders and at two positions, a consensus, a chain, a
  common refusal, the product of two components, an insertion and a change
  inside it, no interaction, a held instruction, the bound, an atomic third
  operation, an instruction interleaved by another's position, two refusals whose
  order decides what is kept; A3 Phase 2.3 simul: the order bound over
  deletions, no consumption, a conflict in both input orders, an ambiguity, a
  substitution and a deletion that disagree, a substitution beside an
  insertion, a third replacement inside another's words, a substitution over a
  subtree, two assignments that differ, dominance, a self-overlapping
  replacement), 285 typed rows
  (`typTable0`: every pair of 15 templates, the first held with a
  content-only doubt; `typTable1`: two content-only holds, a resolution, a
  third hold and a second resolution, read on two dates), 840 over the
  ownership shapes (`ownTable0`-`ownTable2`: the real splitter's split of a
  composed text against the model's `shSplit`, with typed destructive
  operations on the shapes' chains), 21 membership rows (`memTable0`), 24
  historical membership rows (`memTable1`), 480 commencement rows
  (`comTable0`: exceptions, a separate commencement, certain, of unresolved
  date or held, changes before it, every day around both dates), the
  inventory's gate (`gateTable`, `invTable`) and its interactions with
  commencement (`invComTable`) and with historical membership
  (`invHistTable`),
  `coverage`; and 100,000 random event lists, with content-only doubts and
  completeness items, run against `run` (LifecycleRun.lean, `lean --run`).
* The instruction inventory (A3 Phase 2.2): an event may carry the class its
  provision has in an inventory of the amending act and the components the
  inventory established (operation type, target, payload, timing). `gate`
  makes a transitional or reference provision's events inert, holds a
  destructive type without the repeal class and all four components, and
  leaves a held event's time unresolved without its timing component;
  `runI` runs what it leaves (`gateTable`, `invTable`,
  `transitional_reference_unchanged`, `destructive_needs_evidence`,
  `missing_time_unresolved`, `unclassified_held`, `witness_inventory`).
* Not modelled (the C's, tested by test/test_apply.c): text scopes other
  than the whole subtree (opening and closing words, a sentence, a title),
  target ranges and lists, the structural splitter beyond the ownership
  shapes, the context check (and its typed refusal; its comparison is the
  layout equivalence of formal/match, `cik_ap_ctx_match`), the evidence rule that
  sets `co` (`cik_ap_content_only`). `fullDet`'s soundness after events is
  argued (design § 11, note 8), proved at the split only.
-/
import LifecycleData
set_option maxRecDepth 100000
set_option maxHeartbeats 4000000
-- one theorem at a time: the table chunks' `decide`s would otherwise run in parallel
set_option Elab.async false
namespace CikLifecycle

/-! ## Tables: the C engine (src/apply/apply.c) equals `run` on every row
LifecycleData.lean exports (`decide`, no axioms). Rows: 25 operation
templates in 5 variants on two bases (`oneRows0`, `oneRows1`: certain, held,
unresolved, pre-commencement before and after the act commences); every pair
of 15 of the templates on one date from two instruments in reverse instrument order
(`twoRows0`), on consecutive dates (`twoRows1`), as one instruction
(`twoRows2`), the first held (`twoRows3`) or of unresolved time (`twoRows4`);
every ownership shape with 10 events (`ownRows0`-`ownRows2`, by the list's
unit: a paragraph, a section with points, a section with paragraphs). -/

/- Each table is checked in chunks of 50 rows (each `decide` stays under a
few GB); a chunk's theorem carries its table's name, in the namespace of the
chunk, and the table's theorem is the conjunction of its chunks. -/

namespace C0
theorem oneTable0 : ((oneRows0.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem oneTable0 : ((oneRows0.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem oneTable0 : ((oneRows0.drop 100).take 50).all checkRow = true := by decide
end C2

theorem oneTable0 :
    ((oneRows0.drop 0).take 50).all checkRow = true ∧
    ((oneRows0.drop 50).take 50).all checkRow = true ∧
    ((oneRows0.drop 100).take 50).all checkRow = true :=
  ⟨C0.oneTable0, C1.oneTable0, C2.oneTable0⟩

namespace C0
theorem oneTable1 : ((oneRows1.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem oneTable1 : ((oneRows1.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem oneTable1 : ((oneRows1.drop 100).take 50).all checkRow = true := by decide
end C2

theorem oneTable1 :
    ((oneRows1.drop 0).take 50).all checkRow = true ∧
    ((oneRows1.drop 50).take 50).all checkRow = true ∧
    ((oneRows1.drop 100).take 50).all checkRow = true :=
  ⟨C0.oneTable1, C1.oneTable1, C2.oneTable1⟩

namespace C0
theorem twoTable0 : ((twoRows0.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem twoTable0 : ((twoRows0.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem twoTable0 : ((twoRows0.drop 100).take 50).all checkRow = true := by decide
end C2

namespace C3
theorem twoTable0 : ((twoRows0.drop 150).take 50).all checkRow = true := by decide
end C3

namespace C4
theorem twoTable0 : ((twoRows0.drop 200).take 50).all checkRow = true := by decide
end C4

theorem twoTable0 :
    ((twoRows0.drop 0).take 50).all checkRow = true ∧
    ((twoRows0.drop 50).take 50).all checkRow = true ∧
    ((twoRows0.drop 100).take 50).all checkRow = true ∧
    ((twoRows0.drop 150).take 50).all checkRow = true ∧
    ((twoRows0.drop 200).take 50).all checkRow = true :=
  ⟨C0.twoTable0, C1.twoTable0, C2.twoTable0, C3.twoTable0, C4.twoTable0⟩

namespace C0
theorem twoTable1 : ((twoRows1.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem twoTable1 : ((twoRows1.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem twoTable1 : ((twoRows1.drop 100).take 50).all checkRow = true := by decide
end C2

namespace C3
theorem twoTable1 : ((twoRows1.drop 150).take 50).all checkRow = true := by decide
end C3

namespace C4
theorem twoTable1 : ((twoRows1.drop 200).take 50).all checkRow = true := by decide
end C4

theorem twoTable1 :
    ((twoRows1.drop 0).take 50).all checkRow = true ∧
    ((twoRows1.drop 50).take 50).all checkRow = true ∧
    ((twoRows1.drop 100).take 50).all checkRow = true ∧
    ((twoRows1.drop 150).take 50).all checkRow = true ∧
    ((twoRows1.drop 200).take 50).all checkRow = true :=
  ⟨C0.twoTable1, C1.twoTable1, C2.twoTable1, C3.twoTable1, C4.twoTable1⟩

namespace C0
theorem twoTable2 : ((twoRows2.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem twoTable2 : ((twoRows2.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem twoTable2 : ((twoRows2.drop 100).take 50).all checkRow = true := by decide
end C2

namespace C3
theorem twoTable2 : ((twoRows2.drop 150).take 50).all checkRow = true := by decide
end C3

namespace C4
theorem twoTable2 : ((twoRows2.drop 200).take 50).all checkRow = true := by decide
end C4

theorem twoTable2 :
    ((twoRows2.drop 0).take 50).all checkRow = true ∧
    ((twoRows2.drop 50).take 50).all checkRow = true ∧
    ((twoRows2.drop 100).take 50).all checkRow = true ∧
    ((twoRows2.drop 150).take 50).all checkRow = true ∧
    ((twoRows2.drop 200).take 50).all checkRow = true :=
  ⟨C0.twoTable2, C1.twoTable2, C2.twoTable2, C3.twoTable2, C4.twoTable2⟩

namespace C0
theorem twoTable3 : ((twoRows3.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem twoTable3 : ((twoRows3.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem twoTable3 : ((twoRows3.drop 100).take 50).all checkRow = true := by decide
end C2

namespace C3
theorem twoTable3 : ((twoRows3.drop 150).take 50).all checkRow = true := by decide
end C3

namespace C4
theorem twoTable3 : ((twoRows3.drop 200).take 50).all checkRow = true := by decide
end C4

theorem twoTable3 :
    ((twoRows3.drop 0).take 50).all checkRow = true ∧
    ((twoRows3.drop 50).take 50).all checkRow = true ∧
    ((twoRows3.drop 100).take 50).all checkRow = true ∧
    ((twoRows3.drop 150).take 50).all checkRow = true ∧
    ((twoRows3.drop 200).take 50).all checkRow = true :=
  ⟨C0.twoTable3, C1.twoTable3, C2.twoTable3, C3.twoTable3, C4.twoTable3⟩

namespace C0
theorem twoTable4 : ((twoRows4.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem twoTable4 : ((twoRows4.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem twoTable4 : ((twoRows4.drop 100).take 50).all checkRow = true := by decide
end C2

namespace C3
theorem twoTable4 : ((twoRows4.drop 150).take 50).all checkRow = true := by decide
end C3

namespace C4
theorem twoTable4 : ((twoRows4.drop 200).take 50).all checkRow = true := by decide
end C4

theorem twoTable4 :
    ((twoRows4.drop 0).take 50).all checkRow = true ∧
    ((twoRows4.drop 50).take 50).all checkRow = true ∧
    ((twoRows4.drop 100).take 50).all checkRow = true ∧
    ((twoRows4.drop 150).take 50).all checkRow = true ∧
    ((twoRows4.drop 200).take 50).all checkRow = true :=
  ⟨C0.twoTable4, C1.twoTable4, C2.twoTable4, C3.twoTable4, C4.twoTable4⟩

namespace C0
theorem ownTable0 : ((ownRows0.drop 0).take 40).all checkOwnRow = true := by decide
end C0

namespace C1
theorem ownTable0 : ((ownRows0.drop 40).take 40).all checkOwnRow = true := by decide
end C1

namespace C2
theorem ownTable0 : ((ownRows0.drop 80).take 40).all checkOwnRow = true := by decide
end C2

namespace C3
theorem ownTable0 : ((ownRows0.drop 120).take 40).all checkOwnRow = true := by decide
end C3

namespace C4
theorem ownTable0 : ((ownRows0.drop 160).take 40).all checkOwnRow = true := by decide
end C4

namespace C5
theorem ownTable0 : ((ownRows0.drop 200).take 40).all checkOwnRow = true := by decide
end C5

namespace C6
theorem ownTable0 : ((ownRows0.drop 240).take 40).all checkOwnRow = true := by decide
end C6

namespace C7
theorem ownTable0 : ((ownRows0.drop 280).take 40).all checkOwnRow = true := by decide
end C7

namespace C8
theorem ownTable0 : ((ownRows0.drop 320).take 40).all checkOwnRow = true := by decide
end C8

theorem ownTable0 :
    ((ownRows0.drop 0).take 40).all checkOwnRow = true ∧
    ((ownRows0.drop 40).take 40).all checkOwnRow = true ∧
    ((ownRows0.drop 80).take 40).all checkOwnRow = true ∧
    ((ownRows0.drop 120).take 40).all checkOwnRow = true ∧
    ((ownRows0.drop 160).take 40).all checkOwnRow = true ∧
    ((ownRows0.drop 200).take 40).all checkOwnRow = true ∧
    ((ownRows0.drop 240).take 40).all checkOwnRow = true ∧
    ((ownRows0.drop 280).take 40).all checkOwnRow = true ∧
    ((ownRows0.drop 320).take 40).all checkOwnRow = true :=
  ⟨C0.ownTable0, C1.ownTable0, C2.ownTable0, C3.ownTable0, C4.ownTable0, C5.ownTable0, C6.ownTable0, C7.ownTable0, C8.ownTable0⟩

namespace C0
theorem ownTable1 : ((ownRows1.drop 0).take 40).all checkOwnRow = true := by decide
end C0

namespace C1
theorem ownTable1 : ((ownRows1.drop 40).take 40).all checkOwnRow = true := by decide
end C1

namespace C2
theorem ownTable1 : ((ownRows1.drop 80).take 40).all checkOwnRow = true := by decide
end C2

namespace C3
theorem ownTable1 : ((ownRows1.drop 120).take 40).all checkOwnRow = true := by decide
end C3

namespace C4
theorem ownTable1 : ((ownRows1.drop 160).take 40).all checkOwnRow = true := by decide
end C4

namespace C5
theorem ownTable1 : ((ownRows1.drop 200).take 40).all checkOwnRow = true := by decide
end C5

namespace C6
theorem ownTable1 : ((ownRows1.drop 240).take 40).all checkOwnRow = true := by decide
end C6

namespace C7
theorem ownTable1 : ((ownRows1.drop 280).take 40).all checkOwnRow = true := by decide
end C7

namespace C8
theorem ownTable1 : ((ownRows1.drop 320).take 40).all checkOwnRow = true := by decide
end C8

theorem ownTable1 :
    ((ownRows1.drop 0).take 40).all checkOwnRow = true ∧
    ((ownRows1.drop 40).take 40).all checkOwnRow = true ∧
    ((ownRows1.drop 80).take 40).all checkOwnRow = true ∧
    ((ownRows1.drop 120).take 40).all checkOwnRow = true ∧
    ((ownRows1.drop 160).take 40).all checkOwnRow = true ∧
    ((ownRows1.drop 200).take 40).all checkOwnRow = true ∧
    ((ownRows1.drop 240).take 40).all checkOwnRow = true ∧
    ((ownRows1.drop 280).take 40).all checkOwnRow = true ∧
    ((ownRows1.drop 320).take 40).all checkOwnRow = true :=
  ⟨C0.ownTable1, C1.ownTable1, C2.ownTable1, C3.ownTable1, C4.ownTable1, C5.ownTable1, C6.ownTable1, C7.ownTable1, C8.ownTable1⟩

namespace C0
theorem ownTable2 : ((ownRows2.drop 0).take 40).all checkOwnRow = true := by decide
end C0

namespace C1
theorem ownTable2 : ((ownRows2.drop 40).take 40).all checkOwnRow = true := by decide
end C1

namespace C2
theorem ownTable2 : ((ownRows2.drop 80).take 40).all checkOwnRow = true := by decide
end C2

theorem ownTable2 :
    ((ownRows2.drop 0).take 40).all checkOwnRow = true ∧
    ((ownRows2.drop 40).take 40).all checkOwnRow = true ∧
    ((ownRows2.drop 80).take 40).all checkOwnRow = true :=
  ⟨C0.ownTable2, C1.ownTable2, C2.ownTable2⟩

namespace C0
theorem typTable0 : ((typRows0.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem typTable0 : ((typRows0.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem typTable0 : ((typRows0.drop 100).take 50).all checkRow = true := by decide
end C2

namespace C3
theorem typTable0 : ((typRows0.drop 150).take 50).all checkRow = true := by decide
end C3

namespace C4
theorem typTable0 : ((typRows0.drop 200).take 50).all checkRow = true := by decide
end C4

theorem typTable0 :
    ((typRows0.drop 0).take 50).all checkRow = true ∧
    ((typRows0.drop 50).take 50).all checkRow = true ∧
    ((typRows0.drop 100).take 50).all checkRow = true ∧
    ((typRows0.drop 150).take 50).all checkRow = true ∧
    ((typRows0.drop 200).take 50).all checkRow = true :=
  ⟨C0.typTable0, C1.typTable0, C2.typTable0, C3.typTable0, C4.typTable0⟩

namespace C0
theorem typTable1 : ((typRows1.drop 0).take 28).all checkRow = true := by decide
end C0

namespace C1
theorem typTable1 : ((typRows1.drop 28).take 28).all checkRow = true := by decide
end C1

namespace C2
theorem typTable1 : ((typRows1.drop 56).take 28).all checkRow = true := by decide
end C2

theorem typTable1 :
    ((typRows1.drop 0).take 28).all checkRow = true ∧
    ((typRows1.drop 28).take 28).all checkRow = true ∧
    ((typRows1.drop 56).take 28).all checkRow = true :=
  ⟨C0.typTable1, C1.typTable1, C2.typTable1⟩

/- Per-unit commencement (A3 Phase 2.2): the general commencement with
exceptions, the excepted unit's own commencement (certain, of unresolved date
with a doubt on the date only, held), a change before it, read on every day
around both dates (`comRows0`, driver.c's com_tables). -/
namespace C0
theorem comTable0 : ((comRows0.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem comTable0 : ((comRows0.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem comTable0 : ((comRows0.drop 100).take 50).all checkRow = true := by decide
end C2

namespace C3
theorem comTable0 : ((comRows0.drop 150).take 50).all checkRow = true := by decide
end C3

namespace C4
theorem comTable0 : ((comRows0.drop 200).take 50).all checkRow = true := by decide
end C4

namespace C5
theorem comTable0 : ((comRows0.drop 250).take 50).all checkRow = true := by decide
end C5

namespace C6
theorem comTable0 : ((comRows0.drop 300).take 50).all checkRow = true := by decide
end C6

namespace C7
theorem comTable0 : ((comRows0.drop 350).take 50).all checkRow = true := by decide
end C7

namespace C8
theorem comTable0 : ((comRows0.drop 400).take 50).all checkRow = true := by decide
end C8

namespace C9
theorem comTable0 : ((comRows0.drop 450).take 50).all checkRow = true := by decide
end C9

theorem comTable0 :
    ((comRows0.drop 0).take 50).all checkRow = true ∧
    ((comRows0.drop 50).take 50).all checkRow = true ∧
    ((comRows0.drop 100).take 50).all checkRow = true ∧
    ((comRows0.drop 150).take 50).all checkRow = true ∧
    ((comRows0.drop 200).take 50).all checkRow = true ∧
    ((comRows0.drop 250).take 50).all checkRow = true ∧
    ((comRows0.drop 300).take 50).all checkRow = true ∧
    ((comRows0.drop 350).take 50).all checkRow = true ∧
    ((comRows0.drop 400).take 50).all checkRow = true ∧
    ((comRows0.drop 450).take 50).all checkRow = true :=
  ⟨C0.comTable0, C1.comTable0, C2.comTable0, C3.comTable0, C4.comTable0, C5.comTable0, C6.comTable0, C7.comTable0,
   C8.comTable0, C9.comTable0⟩

/-! ### Same-day ordering rows (A3 Phase 2.3): one instrument; an established precedence; triples -/

namespace C0
theorem ordTable0 : ((ordRows0.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem ordTable0 : ((ordRows0.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem ordTable0 : ((ordRows0.drop 100).take 50).all checkRow = true := by decide
end C2

namespace C3
theorem ordTable0 : ((ordRows0.drop 150).take 50).all checkRow = true := by decide
end C3

namespace C4
theorem ordTable0 : ((ordRows0.drop 200).take 50).all checkRow = true := by decide
end C4

theorem ordTable0 :
    ((ordRows0.drop 0).take 50).all checkRow = true ∧
    ((ordRows0.drop 50).take 50).all checkRow = true ∧
    ((ordRows0.drop 100).take 50).all checkRow = true ∧
    ((ordRows0.drop 150).take 50).all checkRow = true ∧
    ((ordRows0.drop 200).take 50).all checkRow = true :=
  ⟨C0.ordTable0, C1.ordTable0, C2.ordTable0, C3.ordTable0, C4.ordTable0⟩

namespace C0
theorem ordTable1 : ((ordRows1.drop 0).take 50).all checkRow = true := by decide
end C0

namespace C1
theorem ordTable1 : ((ordRows1.drop 50).take 50).all checkRow = true := by decide
end C1

namespace C2
theorem ordTable1 : ((ordRows1.drop 100).take 50).all checkRow = true := by decide
end C2

namespace C3
theorem ordTable1 : ((ordRows1.drop 150).take 50).all checkRow = true := by decide
end C3

namespace C4
theorem ordTable1 : ((ordRows1.drop 200).take 50).all checkRow = true := by decide
end C4

theorem ordTable1 :
    ((ordRows1.drop 0).take 50).all checkRow = true ∧
    ((ordRows1.drop 50).take 50).all checkRow = true ∧
    ((ordRows1.drop 100).take 50).all checkRow = true ∧
    ((ordRows1.drop 150).take 50).all checkRow = true ∧
    ((ordRows1.drop 200).take 50).all checkRow = true :=
  ⟨C0.ordTable1, C1.ordTable1, C2.ordTable1, C3.ordTable1, C4.ordTable1⟩

namespace C0
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 0).take 8).all checkRow = true := by decide
end C0

namespace C1
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 8).take 8).all checkRow = true := by decide
end C1

namespace C2
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 16).take 8).all checkRow = true := by decide
end C2

namespace C3
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 24).take 8).all checkRow = true := by decide
end C3

namespace C4
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 32).take 8).all checkRow = true := by decide
end C4

namespace C5
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 40).take 8).all checkRow = true := by decide
end C5

namespace C6
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 48).take 8).all checkRow = true := by decide
end C6

namespace C7
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 56).take 8).all checkRow = true := by decide
end C7

namespace C8
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 64).take 8).all checkRow = true := by decide
end C8

namespace C9
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 72).take 8).all checkRow = true := by decide
end C9

namespace C10
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 80).take 8).all checkRow = true := by decide
end C10

namespace C11
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 88).take 8).all checkRow = true := by decide
end C11

namespace C12
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 96).take 8).all checkRow = true := by decide
end C12

namespace C13
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 104).take 8).all checkRow = true := by decide
end C13

namespace C14
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 112).take 8).all checkRow = true := by decide
end C14

namespace C15
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 120).take 8).all checkRow = true := by decide
end C15

namespace C16
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 128).take 8).all checkRow = true := by decide
end C16

namespace C17
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 136).take 8).all checkRow = true := by decide
end C17

namespace C18
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 144).take 8).all checkRow = true := by decide
end C18

namespace C19
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 152).take 8).all checkRow = true := by decide
end C19

namespace C20
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 160).take 8).all checkRow = true := by decide
end C20

namespace C21
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 168).take 8).all checkRow = true := by decide
end C21

namespace C22
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 176).take 8).all checkRow = true := by decide
end C22

namespace C23
set_option maxHeartbeats 16000000 in
theorem ordTable2 : ((ordRows2.drop 184).take 8).all checkRow = true := by decide
end C23

theorem ordTable2 :
    ((ordRows2.drop 0).take 8).all checkRow = true ∧
    ((ordRows2.drop 8).take 8).all checkRow = true ∧
    ((ordRows2.drop 16).take 8).all checkRow = true ∧
    ((ordRows2.drop 24).take 8).all checkRow = true ∧
    ((ordRows2.drop 32).take 8).all checkRow = true ∧
    ((ordRows2.drop 40).take 8).all checkRow = true ∧
    ((ordRows2.drop 48).take 8).all checkRow = true ∧
    ((ordRows2.drop 56).take 8).all checkRow = true ∧
    ((ordRows2.drop 64).take 8).all checkRow = true ∧
    ((ordRows2.drop 72).take 8).all checkRow = true ∧
    ((ordRows2.drop 80).take 8).all checkRow = true ∧
    ((ordRows2.drop 88).take 8).all checkRow = true ∧
    ((ordRows2.drop 96).take 8).all checkRow = true ∧
    ((ordRows2.drop 104).take 8).all checkRow = true ∧
    ((ordRows2.drop 112).take 8).all checkRow = true ∧
    ((ordRows2.drop 120).take 8).all checkRow = true ∧
    ((ordRows2.drop 128).take 8).all checkRow = true ∧
    ((ordRows2.drop 136).take 8).all checkRow = true ∧
    ((ordRows2.drop 144).take 8).all checkRow = true ∧
    ((ordRows2.drop 152).take 8).all checkRow = true ∧
    ((ordRows2.drop 160).take 8).all checkRow = true ∧
    ((ordRows2.drop 168).take 8).all checkRow = true ∧
    ((ordRows2.drop 176).take 8).all checkRow = true ∧
    ((ordRows2.drop 184).take 8).all checkRow = true :=
  ⟨C0.ordTable2, C1.ordTable2, C2.ordTable2, C3.ordTable2, C4.ordTable2, C5.ordTable2, C6.ordTable2, C7.ordTable2, C8.ordTable2, C9.ordTable2, C10.ordTable2, C11.ordTable2, C12.ordTable2, C13.ordTable2, C14.ordTable2, C15.ordTable2, C16.ordTable2, C17.ordTable2, C18.ordTable2, C19.ordTable2, C20.ordTable2, C21.ordTable2, C22.ordTable2, C23.ordTable2⟩

/-! ### The orders of one instruction's operations (A3 Phase 2.3, iorder) -/

namespace C0
theorem iordTable : ((iordRows.drop 0).take 6).all checkRow = true := by decide
end C0

namespace C1
theorem iordTable : ((iordRows.drop 6).take 6).all checkRow = true := by decide
end C1

namespace C2
theorem iordTable : ((iordRows.drop 12).take 6).all checkRow = true := by decide
end C2

namespace C3
theorem iordTable : ((iordRows.drop 18).take 6).all checkRow = true := by decide
end C3

namespace C4
theorem iordTable : ((iordRows.drop 24).take 6).all checkRow = true := by decide
end C4

namespace C5
theorem iordTable : ((iordRows.drop 30).take 6).all checkRow = true := by decide
end C5

namespace C6
theorem iordTable : ((iordRows.drop 36).take 6).all checkRow = true := by decide
end C6

theorem iordTable :
    ((iordRows.drop 0).take 6).all checkRow = true ∧
    ((iordRows.drop 6).take 6).all checkRow = true ∧
    ((iordRows.drop 12).take 6).all checkRow = true ∧
    ((iordRows.drop 18).take 6).all checkRow = true ∧
    ((iordRows.drop 24).take 6).all checkRow = true ∧
    ((iordRows.drop 30).take 6).all checkRow = true ∧
    ((iordRows.drop 36).take 6).all checkRow = true :=
  ⟨C0.iordTable, C1.iordTable, C2.iordTable, C3.iordTable, C4.iordTable, C5.iordTable, C6.iordTable⟩

theorem coverage : oneRows0.length = 125 ∧ oneRows1.length = 125 ∧ twoRows0.length = 225 ∧
    twoRows1.length = 225 ∧ twoRows2.length = 225 ∧ twoRows3.length = 225 ∧
    twoRows4.length = 225 ∧ typRows0.length = 225 ∧ typRows1.length = 60 ∧
    ownRows0.length = 360 ∧ ownRows1.length = 360 ∧ ownRows2.length = 120 ∧ memRows0.length = 21 ∧
    comRows0.length = 480 ∧ memRows1.length = 24 ∧ ordRows0.length = 225 ∧ ordRows1.length = 225 ∧
    ordRows2.length = 192 ∧ iordRows.length = 37 := by decide

theorem isPre_refl (a : Addr) : isPre a a = true := by
  induction a with
  | nil => rfl
  | cons x xs ih => simp [isPre, ih]

theorem isPre_of_eq {a b : Addr} (h : (a == b) = true) : isPre b a = true := by
  have : a = b := by simpa using h
  subst this; exact isPre_refl a

theorem lexLe_trans : ∀ (a b c : List Nat), lexLe a b = true → lexLe b c = true → lexLe a c = true
  | [], _, _, _, _ => rfl
  | _ :: _, [], _, h, _ => by cases h
  | _ :: _, _ :: _, [], _, h => by cases h
  | x :: xs, y :: ys, z :: zs, h1, h2 => by
    simp only [lexLe, Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at h1 h2 ⊢
    rcases h1 with h1 | ⟨rfl, h1⟩ <;> rcases h2 with h2 | ⟨rfl, h2⟩
    · exact Or.inl (Nat.lt_trans h1 h2)
    · exact Or.inl h1
    · exact Or.inl h2
    · exact Or.inr ⟨rfl, lexLe_trans xs ys zs h1 h2⟩

theorem lexLe_total : ∀ (a b : List Nat), (lexLe a b || lexLe b a) = true
  | [], _ => rfl
  | _ :: _, [] => by simp [lexLe]
  | x :: xs, y :: ys => by
    have ih := lexLe_total xs ys
    simp only [lexLe, Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at ih ⊢
    rcases Nat.lt_trichotomy x y with h | rfl | h
    · exact Or.inl (Or.inl h)
    · rcases ih with ih | ih
      · exact Or.inl (Or.inr ⟨rfl, ih⟩)
      · exact Or.inr (Or.inr ⟨rfl, ih⟩)
    · exact Or.inr (Or.inl h)

theorem lexLe_antisymm : ∀ (a b : List Nat), lexLe a b = true → lexLe b a = true → a = b
  | [], [], _, _ => rfl
  | [], _ :: _, _, h => by cases h
  | _ :: _, [], h, _ => by cases h
  | x :: xs, y :: ys, h1, h2 => by
    simp only [lexLe, Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq] at h1 h2
    rcases h1 with h1 | ⟨rfl, h1⟩
    · rcases h2 with h2 | ⟨h2, _⟩
      · exact absurd (Nat.lt_trans h1 h2) (Nat.lt_irrefl _)
      · subst h2; exact absurd h1 (Nat.lt_irrefl _)
    · rcases h2 with h2 | ⟨_, h2⟩
      · exact absurd h2 (Nat.lt_irrefl _)
      · rw [lexLe_antisymm xs ys h1 h2]

/-! ## Simultaneous text replacement (A3 Phase 2.3, simul)

`simText` (LifecycleDefs.lean): one instruction's replacements of one target,
matched against the text in force before the instruction and applied at once. -/

theorem insK_perm {α : Type} (k : α → List Nat) (x : α) : ∀ l : List α, (insK k x l).Perm (x :: l)
  | [] => List.Perm.refl _
  | y :: ys => by
    simp only [insK]
    split
    · exact List.Perm.refl _
    · exact ((insK_perm k x ys).cons y).trans (List.Perm.swap x y ys)

theorem sortK_perm {α : Type} (k : α → List Nat) : ∀ l : List α, (sortK k l).Perm l
  | [] => List.Perm.refl _
  | x :: xs => (insK_perm k x (sortK k xs)).trans ((sortK_perm k xs).cons x)

theorem insK_sorted {α : Type} (k : α → List Nat) (x : α) : ∀ l : List α,
    l.Pairwise (fun a b => lexLe (k a) (k b) = true) → (insK k x l).Pairwise (fun a b => lexLe (k a) (k b) = true)
  | [], _ => by simp [insK]
  | y :: ys, h => by
    simp only [insK]
    rw [List.pairwise_cons] at h
    split
    · rename_i hxy
      refine List.Pairwise.cons ?_ (List.pairwise_cons.2 h)
      intro z hz
      simp only [List.mem_cons] at hz
      rcases hz with rfl | hz
      · exact hxy
      · exact lexLe_trans _ _ _ hxy (h.1 z hz)
    · rename_i hxy
      have hyx : lexLe (k y) (k x) = true := by
        have := lexLe_total (k x) (k y)
        simpa [hxy] using this
      refine List.Pairwise.cons ?_ (insK_sorted k x ys h.2)
      intro z hz
      have := (insK_perm k x ys).mem_iff.1 hz
      simp only [List.mem_cons] at this
      rcases this with rfl | hz
      · exact hyx
      · exact h.1 z hz

theorem sortK_sorted {α : Type} (k : α → List Nat) : ∀ l : List α,
    (sortK k l).Pairwise (fun a b => lexLe (k a) (k b) = true)
  | [] => List.Pairwise.nil
  | x :: xs => insK_sorted k x _ (sortK_sorted k xs)

/-- Sorting by an injective key forgets the order of the input. -/
theorem sortK_eq {α : Type} (k : α → List Nat) (hk : ∀ a b, k a = k b → a = b) {l l' : List α}
    (h : l.Perm l') : sortK k l = sortK k l' :=
  List.Perm.eq_of_sorted (le := fun a b => lexLe (k a) (k b) = true)
    (fun a b _ _ h1 h2 => hk a b (lexLe_antisymm _ _ h1 h2)) (sortK_sorted k l) (sortK_sorted k l')
    ((sortK_perm k l).trans (h.trans (sortK_perm k l').symm))

theorem lK_app {a b x y : List Nat} (h : lK a ++ x = lK b ++ y) : a = b ∧ x = y := by
  simp only [lK, List.cons_append, List.cons.injEq] at h
  exact List.append_inj h.2 h.1

theorem pairs_inj : ∀ (a b : Addr), a.flatMap (fun p => [p.1, p.2]) = b.flatMap (fun p => [p.1, p.2]) →
    a.length = b.length → a = b
  | [], [], _, _ => rfl
  | [], _ :: _, _, h => by simp at h
  | _ :: _, [], _, h => by simp at h
  | x :: xs, y :: ys, h, hl => by
    simp only [List.flatMap_cons, List.cons_append, List.nil_append, List.cons.injEq] at h
    simp only [List.length_cons, Nat.add_right_cancel_iff] at hl
    rw [pairs_inj xs ys h.2.2 hl, Prod.ext h.1 h.2.1]

theorem aK_inj (a b : Addr) (h : aK a = aK b) : a = b := by
  simp only [aK, List.cons.injEq] at h
  exact pairs_inj a b h.2 h.1

theorem bn_inj (a b : Bool) (h : bn a = bn b) : a = b := by
  cases a <;> cases b <;> simp_all [bn]

theorem rkey_inj (r r' : Rep) (h : rkey r = rkey r') : r = r' := by
  cases r; cases r'
  simp only [rkey, List.cons_append, List.nil_append, List.cons.injEq, List.append_assoc] at h
  obtain ⟨h1, h2, h3, h4, h5⟩ := h
  obtain ⟨ho, h5⟩ := lK_app h5
  obtain ⟨hn, h6⟩ := lK_app h5
  have ht := aK_inj _ _ h6
  have ha := bn_inj _ _ h3
  have hp := bn_inj _ _ h4
  subst h1 h2 ho hn ht ha hp
  rfl

theorem iany_perm' {α : Type} {l l' : List α} (h : l.Perm l') (p : α → Bool) : l.any p = l'.any p := by
  rw [Bool.eq_iff_iff]; simp only [List.any_eq_true]
  exact ⟨fun ⟨x, hx, hp⟩ => ⟨x, h.mem_iff.1 hx, hp⟩, fun ⟨x, hx, hp⟩ => ⟨x, h.mem_iff.2 hx, hp⟩⟩

/-- **Permutation invariance**: the order in which an instruction's replacements
are listed changes neither the decision nor the result. -/
theorem simul_perm (s : St) (us : List Addr) {rs rs' : List Rep} (h : rs.Perm rs') :
    simRes s rs us = simRes s rs' us ∧ simBig s rs us = simBig s rs' us ∧ simEff s rs us = simEff s rs' us := by
  have he := sortK_eq rkey rkey_inj h
  refine ⟨?_, ?_, ?_⟩
  · simp only [simRes, he]
  · simp only [simBig, he]
  · simp only [simEff, simRes, he]

/-- The precondition of a simultaneous substitution does not depend on the
order of its replacements either. -/
theorem simul_pre_perm (U : List Addr) (s : St) (e : Event) (us : List Addr) {rs rs' : List Rep}
    (h : rs.Perm rs') (he : e.op = .simText rs us) :
    preOp U s e = preOp U s { e with op := .simText rs' us } := by
  obtain ⟨h1, h2, -⟩ := simul_perm s us h
  have hi : illScoped (.simText rs us) = illScoped (.simText rs' us) := by
    simp only [illScoped]; exact iany_perm' h _
  simp only [preOp, he, hi, unplaced, h1, h2, iany_perm' h]

/-! ### Assignments -/

theorem mem_subs {α : Type} : ∀ (l Y : List α), Y ∈ subs l → ∀ y ∈ Y, y ∈ l
  | [], Y, hY, y, hy => by simp [subs] at hY; subst hY; cases hy
  | x :: xs, Y, hY, y, hy => by
    simp only [subs, List.mem_append, List.mem_map] at hY
    rcases hY with ⟨Z, hZ, rfl⟩ | hY
    · simp only [List.mem_cons] at hy
      rcases hy with rfl | hy
      · exact List.mem_cons_self
      · exact List.mem_cons_of_mem _ (mem_subs xs Z hZ y hy)
    · exact List.mem_cons_of_mem _ (mem_subs xs Y hY y hy)

/-- An assignment enumerated is admissible and takes only sites. -/
theorem cands_mem (s : St) (rs : List Rep) (us : List Addr) (X : List Site) (h : X ∈ cands s rs us) :
    admB rs (sites s us rs) X = true ∧ ∀ x ∈ X, x ∈ sites s us rs := by
  by_cases hs : selfOvl (sites s us rs) = true
  · simp [cands, hs] at h
  simp only [cands, hs, Bool.false_eq_true, ite_false, List.mem_filter, List.mem_map] at h
  obtain ⟨⟨Y, hY, rfl⟩, ha⟩ := h
  refine ⟨ha, fun x hx => ?_⟩
  rcases List.mem_append.1 hx with hx | hx
  · exact (List.mem_filter.1 hx).1
  · exact (List.mem_filter.1 (mem_subs _ Y hY x hx)).1

theorem ovl_comm (x y : Site) : ovl x y = ovl y x := by
  simp only [ovl]
  rw [Bool.and_assoc, Bool.and_assoc, Bool.and_comm (decide (x.p < _))]
  congr 1
  · exact Bool.eq_iff_iff.2 ⟨fun h => by simp at h ⊢; exact h.symm, fun h => by simp at h ⊢; exact h.symm⟩

theorem indep_iff : ∀ X : List Site, indep X = true ↔ X.Pairwise (fun x y => ovl x y = false)
  | [] => by simp [indep]
  | x :: xs => by
    simp only [indep, Bool.and_eq_true, List.all_eq_true, Bool.not_eq_true', List.pairwise_cons, indep_iff xs]

/-- A site that overlaps no other is chosen by every admissible assignment that
takes only sites: an occurrence nothing else covers is its replacement's. So
the enumeration loses nothing by always taking the uncontested sites. -/
theorem iso_forced (O X : List Site) (hX : ∀ x ∈ X, x ∈ O) (hd : dom O X = true) (y : Site) (hy : y ∈ iso O) :
    y ∈ X := by
  simp only [iso, List.mem_filter, Bool.not_eq_true'] at hy
  simp only [dom, List.all_eq_true, List.any_eq_true] at hd
  obtain ⟨x, hx, hov⟩ := hd y hy.1
  by_cases hxy : x = y
  · exact hxy ▸ hx
  · exfalso
    have : contestedB O y = true := by
      simp only [contestedB, List.any_eq_true, Bool.and_eq_true, bne_iff_ne, ne_eq]
      exact ⟨x, hX x hx, hxy, hov⟩
    rw [hy.2] at this; cases this

theorem simSame_iff (us : List Addr) (s : St) (X Y : List Site) :
    simSame us s X Y = true ↔ ∀ a ∈ us, outU s X a = outU s Y a := by
  simp only [simSame, List.all_eq_true, beq_iff_eq]

/-- **Determination only on identical output**: the substitution is determined
exactly when some assignment is admissible and every two admissible
assignments give the same units. -/
theorem simul_determined (s : St) (rs : List Rep) (us : List Addr) :
    (simRes s rs us).isSome = true ↔ cands s (sortK rkey rs) us ≠ [] ∧
      ∀ X ∈ cands s (sortK rkey rs) us, ∀ Y ∈ cands s (sortK rkey rs) us, ∀ a ∈ us, outU s X a = outU s Y a := by
  unfold simRes
  split
  · rename_i hc; simp [hc]
  · rename_i X Xs hc
    rw [hc]
    constructor
    · intro h
      split at h
      · rename_i hall
        refine ⟨by simp, fun A hA B hB a ha => ?_⟩
        have hx : ∀ Z ∈ X :: Xs, outU s Z a = outU s X a := by
          intro Z hZ
          simp only [List.mem_cons] at hZ
          rcases hZ with rfl | hZ
          · rfl
          · exact ((simSame_iff us s X Z).1 (List.all_eq_true.1 hall Z hZ) a ha).symm
        rw [hx A hA, hx B hB]
      · cases h
    · intro ⟨_, h⟩
      have hall : Xs.all (simSame us s X) = true :=
        List.all_eq_true.2 fun Z hZ => (simSame_iff us s X Z).2 fun a ha =>
          h X List.mem_cons_self Z (List.mem_cons_of_mem _ hZ) a ha
      simp [hall]

theorem simRes_mem (s : St) (rs : List Rep) (us : List Addr) (X : List Site) (h : simRes s rs us = some X) :
    X ∈ cands s (sortK rkey rs) us := by
  unfold simRes at h
  split at h
  · cases h
  · rename_i Y Ys hc
    split at h
    · cases h; rw [hc]; exact List.mem_cons_self
    · cases h

theorem sites_unit (s : St) (us : List Addr) (rs : List Rep) (x : Site) (h : x ∈ sites s us rs) :
    x.r ∈ rs ∧ x.a ∈ us ∧ isPre x.r.t x.a = true ∧ live (s x.a).life = true ∧ x.r.old ≠ [] ∧
      startsWith x.r.old ((s x.a).text.drop x.p) = true := by
  simp only [sites, sitesR, List.mem_flatMap] at h
  obtain ⟨r, hr, hx⟩ := h
  split at hx
  · cases hx
  · rename_i hne
    simp only [List.mem_flatMap] at hx
    obtain ⟨a, ha, hx⟩ := hx
    split at hx
    · rename_i hc
      simp only [List.mem_map, occs, List.mem_filter] at hx
      obtain ⟨p, ⟨_, hp⟩, rfl⟩ := hx
      simp only [Bool.and_eq_true] at hc
      exact ⟨hr, ha, hc.1, hc.2, fun h0 => hne (by simp only at h0; simp [h0]), hp⟩
    · cases hx

theorem outU_out (s : St) (us : List Addr) (rs : List Rep) (X : List Site) (hX : ∀ x ∈ X, x ∈ sites s us rs)
    (a : Addr) (ha : a ∉ us) : outU s X a = s a := by
  unfold outU
  have : X.any (fun x => x.a == a) = false := by
    rw [Bool.eq_false_iff]; intro h
    simp only [List.any_eq_true, beq_iff_eq] at h
    obtain ⟨x, hx, rfl⟩ := h
    exact ha (sites_unit s us rs x (hX x hx)).2.1
  simp [this]

/-- **The determined result** is the result of every admissible assignment. -/
theorem simul_value (s : St) (rs : List Rep) (us : List Addr) (X : List Site) (h : simRes s rs us = some X) :
    ∀ Y ∈ cands s (sortK rkey rs) us, simEff s rs us = outU s Y := by
  intro Y hY
  have hX := simRes_mem s rs us X h
  have hd := (simul_determined s rs us).1 (by simp [h])
  funext a
  simp only [simEff, h]
  by_cases ha : a ∈ us
  · exact hd.2 X hX Y hY a ha
  · rw [outU_out s us _ X (cands_mem s _ us X hX).2 a ha, outU_out s us _ Y (cands_mem s _ us Y hY).2 a ha]

/-- **Refusal**: without an admissible assignment, or with two admissible
assignments that differ, nothing is determined (and `preOp` refuses
`occurrence`). -/
theorem simul_refused (s : St) (rs : List Rep) (us : List Addr)
    (h : cands s (sortK rkey rs) us = [] ∨ ∃ X ∈ cands s (sortK rkey rs) us, ∃ Y ∈ cands s (sortK rkey rs) us,
      ∃ a ∈ us, outU s X a ≠ outU s Y a) :
    simRes s rs us = none := by
  cases hr : simRes s rs us with
  | none => rfl
  | some X =>
    exfalso
    have hd := (simul_determined s rs us).1 (by simp [hr])
    rcases h with h | ⟨A, hA, B, hB, a, ha, hne⟩
    · exact hd.1 h
    · exact hne (hd.2 A hA B hB a ha)

theorem countP_two {α : Type} (p : α → Bool) : ∀ (l : List α) (x y : α), x ∈ l → y ∈ l → x ≠ y → p x = true →
    p y = true → 2 ≤ l.countP p
  | [], _, _, hx, _, _, _, _ => by cases hx
  | z :: zs, x, y, hx, hy, hxy, px, py => by
    simp only [List.mem_cons] at hx hy
    rw [List.countP_cons]
    rcases hx with rfl | hx <;> rcases hy with rfl | hy
    · exact absurd rfl hxy
    · have := List.countP_pos_iff.2 ⟨y, hy, py⟩; simp only [px, ite_true]; omega
    · have := List.countP_pos_iff.2 ⟨x, hx, px⟩; simp only [py, ite_true]; omega
    · have := countP_two p zs x y hx hy hxy px py; split <;> omega

theorem card_one (rs : List Rep) (X : List Site) (h : card rs X = true) (r : Rep) (hr : r ∈ rs) :
    1 ≤ X.countP (fun x => x.r == r) ∧ (r.all = false → X.countP (fun x => x.r == r) = 1) := by
  simp only [card, List.all_eq_true] at h
  have := h r hr
  cases ha : r.all with
  | true =>
    simp only [ha, ite_true, decide_eq_true_eq] at this; exact ⟨this, fun h => by cases h⟩
  | false =>
    simp only [ha, Bool.false_eq_true, ite_false, beq_iff_eq] at this; exact ⟨by omega, fun _ => this⟩

/-- **Self-overlap is refused**: a replacement two of whose own occurrences
overlap is not determined. -/
theorem simul_self (s : St) (rs : List Rep) (us : List Addr) (h : selfOvl (sites s us (sortK rkey rs)) = true) :
    simRes s rs us = none := by
  apply simul_refused; left
  simp [cands, h]

/-- **Ambiguity is refused**: a replacement of one occurrence whose old words
occur twice where no other replacement's words cover them fails the
exactly-once rule against the original text. -/
theorem simul_ambiguous (s : St) (rs : List Rep) (us : List Addr) (r : Rep) (hr : r ∈ rs) (hna : r.all = false)
    (x y : Site) (hx : x ∈ iso (sites s us (sortK rkey rs))) (hy : y ∈ iso (sites s us (sortK rkey rs)))
    (hxy : x ≠ y) (hxr : x.r = r) (hyr : y.r = r) : simRes s rs us = none := by
  apply simul_refused; left
  rw [List.eq_nil_iff_forall_not_mem]
  intro X hX
  obtain ⟨ha, hs⟩ := cands_mem s _ us X hX
  simp only [admB, Bool.and_eq_true] at ha
  have hx' := iso_forced _ X hs ha.1.2 x hx
  have hy' := iso_forced _ X hs ha.1.2 y hy
  have h2 := countP_two (fun z => z.r == r) X x y hx' hy' hxy (by simp [hxr]) (by simp [hyr])
  have h1 := (card_one _ X ha.2 r ((sortK_perm rkey rs).mem_iff.2 hr)).2 hna
  omega

theorem countP_one_mem (X : List Site) (r : Rep) (h : 1 ≤ X.countP (fun x => x.r == r)) : ∃ x ∈ X, x.r = r := by
  obtain ⟨x, hx, hp⟩ := List.countP_pos_iff.1 h
  exact ⟨x, hx, by simpa using hp⟩

theorem indep_pair (X : List Site) (h : indep X = true) (x y : Site) (hx : x ∈ X) (hy : y ∈ X) (hxy : x ≠ y) :
    ovl x y = false := by
  rw [indep_iff] at h
  induction X with
  | nil => cases hx
  | cons z zs ih =>
    rw [List.pairwise_cons] at h
    simp only [List.mem_cons] at hx hy
    rcases hx with rfl | hx <;> rcases hy with rfl | hy
    · exact absurd rfl hxy
    · exact h.1 y hy
    · rw [ovl_comm]; exact h.1 x hx
    · exact ih h.2 hx hy

/-- **Conflicts are refused**: two replacements whose only occurrences overlap (they claim the same words, or overlapping ones). -/
theorem simul_conflict (s : St) (rs : List Rep) (us : List Addr) (r1 r2 : Rep) (h1 : r1 ∈ rs) (h2 : r2 ∈ rs) (x1 x2 : Site) (hne : r1 ≠ r2)
    (hx1 : ∀ z ∈ sites s us (sortK rkey rs), z.r = r1 → z = x1)
    (hx2 : ∀ z ∈ sites s us (sortK rkey rs), z.r = r2 → z = x2)
    (hov : ovl x1 x2 = true) : simRes s rs us = none := by
  apply simul_refused; left
  rw [List.eq_nil_iff_forall_not_mem]
  intro X hX
  obtain ⟨ha, hs⟩ := cands_mem s _ us X hX
  simp only [admB, Bool.and_eq_true] at ha
  have hp := sortK_perm rkey rs
  obtain ⟨z1, hz1, hr1⟩ := countP_one_mem X r1 (card_one _ X ha.2 r1 (hp.mem_iff.2 h1)).1
  obtain ⟨z2, hz2, hr2⟩ := countP_one_mem X r2 (card_one _ X ha.2 r2 (hp.mem_iff.2 h2)).1
  have e1 := hx1 z1 (hs z1 hz1) hr1
  have e2 := hx2 z2 (hs z2 hz2) hr2
  subst e1 e2
  have hd : z1 ≠ z2 := fun h => hne (hr1.symm.trans (h ▸ hr2))
  rw [indep_pair X ha.1.1 z1 z2 hz1 hz2 hd] at hov
  cases hov

/-- **Atomicity**: a determined substitution applies every replacement (each has
a chosen occurrence, in its target's subtree) and nothing else; otherwise it
applies none (`simEff` is the state itself). -/
theorem simul_atomic (s : St) (rs : List Rep) (us : List Addr) :
    (∃ X, simRes s rs us = some X ∧ simEff s rs us = outU s X ∧ X.Pairwise (fun x y => ovl x y = false) ∧
      ∀ r ∈ rs, ∃ x ∈ X, x.r = r ∧ isPre r.t x.a = true) ∨
    (simRes s rs us = none ∧ simEff s rs us = s) := by
  cases h : simRes s rs us with
  | none => right; exact ⟨rfl, by simp [simEff, h]⟩
  | some X =>
    left
    obtain ⟨ha, hs⟩ := cands_mem s _ us X (simRes_mem s rs us X h)
    simp only [admB, Bool.and_eq_true] at ha
    refine ⟨X, rfl, by simp [simEff, h], (indep_iff X).1 ha.1.1, fun r hr => ?_⟩
    obtain ⟨x, hx, hxr⟩ := countP_one_mem X r (card_one _ X ha.2 r ((sortK_perm rkey rs).mem_iff.2 hr)).1
    exact ⟨x, hx, hxr, hxr ▸ (sites_unit s us _ x (hs x hx)).2.2.1⟩

/-- The chosen spans are pairwise disjoint: no two replacements claim
overlapping words and no occurrence is claimed twice. -/
theorem simul_disjoint (s : St) (rs : List Rep) (us : List Addr) (X : List Site) (h : simRes s rs us = some X) :
    X.Pairwise (fun x y => ovl x y = false) := by
  obtain ⟨ha, -⟩ := cands_mem s _ us X (simRes_mem s rs us X h)
  simp only [admB, Bool.and_eq_true] at ha
  exact (indep_iff X).1 ha.1.1

/-! ### Preservation: the original and the result as one weave -/

/-- `Weave t t' ps`: `t` is gaps and old words in turn, `t'` the same gaps with
the new words in their places (`ps`: the (old, new) pairs in text order). -/
inductive Weave : List Nat → List Nat → List (List Nat × List Nat) → Prop
  | nil (t : List Nat) : Weave t t []
  | cons (g o n t t' : List Nat) (ps : List (List Nat × List Nat)) :
      Weave t t' ps → Weave (g ++ o ++ t) (g ++ n ++ t') ((o, n) :: ps)

theorem startsWith_eq : ∀ (o l : List Nat), startsWith o l = true → l = o ++ l.drop o.length
  | [], l, _ => by simp
  | _ :: _, [], h => by simp [startsWith] at h
  | x :: xs, y :: ys, h => by
    simp only [startsWith, Bool.and_eq_true, beq_iff_eq] at h
    obtain ⟨rfl, h⟩ := h
    simp only [List.cons_append, List.length_cons, List.drop_succ_cons]
    exact congrArg (x :: ·) (startsWith_eq xs ys h)

theorem insP_perm (x : Site) : ∀ l : List Site, (insP x l).Perm (x :: l)
  | [] => List.Perm.refl _
  | y :: ys => by
    simp only [insP]
    split
    · exact List.Perm.refl _
    · exact ((insP_perm x ys).cons y).trans (List.Perm.swap x y ys)

theorem sortP_perm : ∀ l : List Site, (sortP l).Perm l
  | [] => List.Perm.refl _
  | x :: xs => (insP_perm x (sortP xs)).trans ((sortP_perm xs).cons x)

theorem insP_sorted (x : Site) : ∀ l : List Site, l.Pairwise (fun a b => a.p ≤ b.p) →
    (insP x l).Pairwise (fun a b => a.p ≤ b.p)
  | [], _ => by simp [insP]
  | y :: ys, h => by
    simp only [insP]
    rw [List.pairwise_cons] at h
    split
    · rename_i hxy
      refine List.Pairwise.cons ?_ (List.pairwise_cons.2 h)
      intro z hz
      simp only [List.mem_cons] at hz
      rcases hz with rfl | hz
      · exact hxy
      · exact Nat.le_trans hxy (h.1 z hz)
    · rename_i hxy
      refine List.Pairwise.cons ?_ (insP_sorted x ys h.2)
      intro z hz
      have := (insP_perm x ys).mem_iff.1 hz
      simp only [List.mem_cons] at this
      rcases this with rfl | hz
      · omega
      · exact h.1 z hz

theorem sortP_sorted : ∀ l : List Site, (sortP l).Pairwise (fun a b => a.p ≤ b.p)
  | [] => List.Pairwise.nil
  | x :: xs => insP_sorted x _ (sortP_sorted xs)

theorem splice_weave (orig : List Nat) (a0 : Addr) : ∀ (L : List Site) (k : Nat),
    (∀ x ∈ L, x.a = a0 ∧ k ≤ x.p ∧ x.r.old ≠ [] ∧ startsWith x.r.old (orig.drop x.p) = true) →
    L.Pairwise (fun x y => x.p ≤ y.p ∧ ovl x y = false) →
    Weave (orig.drop k) (splice (orig.drop k) k L) (L.map (fun x => (x.r.old, x.r.new)))
  | [], k, _, _ => by simp only [splice, List.map_nil]; exact Weave.nil _
  | x :: L, k, hL, hp => by
    rw [List.pairwise_cons] at hp
    obtain ⟨hxa, hk, hne, hsw⟩ := hL x List.mem_cons_self
    have hd : orig.drop x.p = (orig.drop k).drop (x.p - k) := by
      rw [List.drop_drop]; congr 1; omega
    have h1 : (orig.drop k).drop (x.p - k) = x.r.old ++ ((orig.drop k).drop (x.p - k)).drop x.r.old.length := by
      rw [← hd]; exact startsWith_eq _ _ hsw
    have ht : (orig.drop k).take (x.p - k) ++ x.r.old ++ (orig.drop k).drop (x.p - k + x.r.old.length) =
        orig.drop k := by
      have e : (orig.drop k).drop (x.p - k + x.r.old.length) = ((orig.drop k).drop (x.p - k)).drop x.r.old.length := by
        rw [List.drop_drop, List.drop_drop, List.drop_drop]; try (congr 1; omega)
      rw [e, List.append_assoc, ← h1, List.take_append_drop]
    have hrest : (orig.drop k).drop (x.p - k + x.r.old.length) = orig.drop (x.p + x.r.old.length) := by
      rw [List.drop_drop]; congr 1; omega
    have ih := splice_weave orig a0 L (x.p + x.r.old.length) (fun y hy => by
        obtain ⟨hya, _, hyne, hysw⟩ := hL y (List.mem_cons_of_mem _ hy)
        obtain ⟨hle, hov⟩ := hp.1 y hy
        refine ⟨hya, ?_, hyne, hysw⟩
        simp only [ovl, hxa, hya, beq_self_eq_true, Bool.true_and, Bool.and_eq_false_iff,
          decide_eq_false_iff_not, Nat.not_lt] at hov
        have : 0 < y.r.old.length := List.length_pos_iff.2 hyne
        omega) hp.2
    simp only [splice, List.map_cons]
    rw [← hrest] at ih
    have := Weave.cons ((orig.drop k).take (x.p - k)) x.r.old x.r.new _ _ _ ih
    rw [ht] at this
    exact this

/-- **Preservation, no consumption**: in every unit, the original text is gaps
and the chosen replacements' old words in turn, and the result is the same
gaps, byte for byte, with each chosen replacement's new words in its place.
The old words are matched in the original text; no replacement reads another's
new words. -/
theorem simul_weave (s : St) (rs : List Rep) (us : List Addr) (X : List Site) (h : simRes s rs us = some X)
    (a : Addr) : ∃ ps : List (List Nat × List Nat),
      ps.Perm ((X.filter (fun x => x.a == a)).map (fun x => (x.r.old, x.r.new))) ∧
      Weave (s a).text (simEff s rs us a).text ps := by
  obtain ⟨ha, hs⟩ := cands_mem s _ us X (simRes_mem s rs us X h)
  simp only [admB, Bool.and_eq_true] at ha
  have hind := (indep_iff X).1 ha.1.1
  simp only [simEff, h, outU]
  split
  · refine ⟨(sortP (X.filter (fun x => x.a == a))).map (fun x => (x.r.old, x.r.new)),
      (sortP_perm _).map _, ?_⟩
    have hw := splice_weave (s a).text a (sortP (X.filter (fun x => x.a == a))) 0 (fun x hx => by
        have hx' := (sortP_perm _).mem_iff.1 hx
        simp only [List.mem_filter, beq_iff_eq] at hx'
        have := sites_unit s us _ x (hs x hx'.1)
        exact ⟨hx'.2, Nat.zero_le _, this.2.2.2.2.1, hx'.2 ▸ this.2.2.2.2.2⟩) (by
        have h1 := sortP_sorted (X.filter (fun x => x.a == a))
        have h2 : (sortP (X.filter (fun x => x.a == a))).Pairwise (fun x y => ovl x y = false) :=
          ((hind.filter _).perm (sortP_perm _).symm (fun {x y} h => by rw [ovl_comm]; exact h))
        exact h1.and h2)
    simpa using hw
  · rename_i hn
    have : X.filter (fun x => x.a == a) = [] := by
      rw [List.filter_eq_nil_iff]; intro x hx hxa
      exact hn (List.any_eq_true.2 ⟨x, hx, hxa⟩)
    rw [this]; exact ⟨[], List.Perm.refl _, Weave.nil _⟩

/-! ### Locality of a simultaneous substitution -/

theorem flatMap_congr_mem {α β : Type} (l : List α) (f g : α → List β) (h : ∀ a ∈ l, f a = g a) :
    l.flatMap f = l.flatMap g := by
  induction l with
  | nil => rfl
  | cons x xs ih =>
    simp only [List.flatMap_cons]
    rw [h x List.mem_cons_self, ih (fun a ha => h a (List.mem_cons_of_mem _ ha))]

theorem sites_local (s1 s2 : St) (us : List Addr) (rs : List Rep) (h : ∀ b ∈ us, s1 b = s2 b) :
    sites s1 us rs = sites s2 us rs := by
  simp only [sites]
  congr 1; funext r
  unfold sitesR
  cases r.old.isEmpty
  · exact flatMap_congr_mem _ _ _ (fun b hb => by rw [h b hb])
  · rfl

theorem outU_local (s1 s2 : St) (X : List Site) (a : Addr) (h : s1 a = s2 a) : outU s1 X a = outU s2 X a := by
  simp only [outU, h]

theorem simRes_local (s1 s2 : St) (rs : List Rep) (us : List Addr) (h : ∀ b ∈ us, s1 b = s2 b) :
    simRes s1 rs us = simRes s2 rs us ∧ simBig s1 rs us = simBig s2 rs us := by
  have hc : cands s1 (sortK rkey rs) us = cands s2 (sortK rkey rs) us := by
    simp only [cands, sites_local s1 s2 us _ h]
  have hs : ∀ X Y, simSame us s1 X Y = simSame us s2 X Y := fun X Y => by
    simp only [simSame]
    rw [Bool.eq_iff_iff]; simp only [List.all_eq_true, beq_iff_eq]
    exact ⟨fun H b hb => by rw [← outU_local s1 s2 X b (h b hb), ← outU_local s1 s2 Y b (h b hb)]; exact H b hb,
      fun H b hb => by rw [outU_local s1 s2 X b (h b hb), outU_local s1 s2 Y b (h b hb)]; exact H b hb⟩
  refine ⟨?_, by simp only [simBig, sites_local s1 s2 us _ h]⟩
  simp only [simRes, hc]
  split
  · rfl
  · rename_i X Xs _
    have : Xs.all (simSame us s1 X) = Xs.all (simSame us s2 X) := by
      congr 1; funext Y; exact hs X Y
    rw [this]

theorem simEff_local (s1 s2 : St) (rs : List Rep) (us : List Addr) (a : Addr) (h : ∀ b ∈ us, s1 b = s2 b)
    (ha : s1 a = s2 a) : simEff s1 rs us a = simEff s2 rs us a := by
  simp only [simEff, (simRes_local s1 s2 rs us h).1]
  cases simRes s2 rs us with
  | some X => exact outU_local s1 s2 X a ha
  | none => exact ha

theorem outU_x (s : St) (X : List Site) (a : Addr) : (outU s X a).life = (s a).life ∧ (outU s X a).title = (s a).title := by
  unfold outU; split <;> exact ⟨rfl, rfl⟩

/-- A simultaneous substitution changes words only: never a lifecycle or a title. -/
theorem simEff_x (s : St) (rs : List Rep) (us : List Addr) (a : Addr) :
    (simEff s rs us a).life = (s a).life ∧ (simEff s rs us a).title = (s a).title := by
  cases hr : simRes s rs us with
  | some X => simp only [simEff, hr]; exact outU_x s X a
  | none => simp only [simEff, hr, and_self]

@[simp] theorem simEff_life (s : St) (rs : List Rep) (us : List Addr) (a : Addr) :
    (simEff s rs us a).life = (s a).life := (simEff_x s rs us a).1

/-- Outside its universe a simultaneous substitution changes nothing. -/
theorem simEff_out (s : St) (rs : List Rep) (us : List Addr) (a : Addr) (ha : a ∉ us) : simEff s rs us a = s a := by
  cases hr : simRes s rs us with
  | some X =>
    simp only [simEff, hr]
    exact outU_out s us _ X (cands_mem s _ us X (simRes_mem s rs us X hr)).2 a ha
  | none => simp only [simEff, hr]

/-- A unit that is not live keeps its value. -/
theorem simEff_dead (s : St) (rs : List Rep) (us : List Addr) (a : Addr) (hl : live (s a).life = false) :
    simEff s rs us a = s a := by
  cases hr : simRes s rs us with
  | none => simp only [simEff, hr]
  | some X =>
    simp only [simEff, hr, outU]
    have hX := (cands_mem s _ us X (simRes_mem s rs us X hr)).2
    have : X.any (fun x => x.a == a) = false := by
      rw [Bool.eq_false_iff]; intro h
      simp only [List.any_eq_true, beq_iff_eq] at h
      obtain ⟨x, hx, rfl⟩ := h
      have := (sites_unit s us _ x (hX x hx)).2.2.2.1
      rw [hl] at this; cases this
    simp [this]

theorem frame (s : St) (e : Event) (a : Addr) (h : isPre e.target a = false) : effOp s e a = s a := by
  have hne : (a == e.target) = false := by
    cases hq : (a == e.target) with
    | false => rfl
    | true => have := isPre_of_eq hq; rw [this] at h; cases h
  unfold effOp
  cases e.op <;> simp [h, hne]

theorem target_mem_reads (U : List Addr) (e : Event) : e.target ∈ reads U e := by
  unfold reads; cases e.op <;> simp

theorem eff_local (U : List Addr) (s1 s2 : St) (e : Event) (a : Addr)
    (hr : ∀ r ∈ reads U e, s1 r = s2 r) (ha : s1 a = s2 a) : effOp s1 e a = effOp s2 e a := by
  have ht := hr _ (target_mem_reads U e)
  unfold effOp
  cases hop : e.op with
  | insert l p an =>
    have hp : s1 (parent e.target) = s2 (parent e.target) := hr _ (by simp [reads, hop])
    simp [ha, hp]
  | simText rs us =>
    simp only
    rw [simEff_local s1 s2 rs us a (fun b hb => hr b (by simp [reads, hop, hb])) ha, ha]
  | _ => simp [ha, ht]

theorem eff_ow (U : List Addr) (s1 s2 : St) (e : Event) (a : Addr)
    (hr : ∀ r ∈ reads U e, s1 r = s2 r) (hw : ow e a = true) : effOp s1 e a = effOp s2 e a := by
  have ht := hr _ (target_mem_reads U e)
  unfold ow at hw
  unfold effOp
  cases hop : e.op with
  | reenact l p =>
    rw [hop] at hw
    simp only [Bool.and_eq_true] at hw
    simp only [hw.1, ite_true]
    cases hpa : payAt p (List.drop e.target.length a) with
    | none => rw [hpa] at hw; cases hw.2
    | some x => simp [ht]
  | insert l p an =>
    rw [hop] at hw
    have hp : s1 (parent e.target) = s2 (parent e.target) := hr _ (by simp [reads, hop])
    simp only [Bool.and_eq_true] at hw
    simp only [hw.1, ite_true]
    cases hpa : payAt p (List.drop e.target.length a) with
    | none => rw [hpa] at hw; cases hw.2
    | some x => simp [hp]
  | _ => rw [hop] at hw; cases hw

theorem foldl_congr_mem {β : Type} (l : List Addr) (f g : β → Addr → β) (b : β)
    (h : ∀ a ∈ l, ∀ x, f x a = g x a) : l.foldl f b = l.foldl g b := by
  induction l generalizing b with
  | nil => rfl
  | cons a as ih =>
    simp only [List.foldl]
    rw [h a (by simp)]
    exact ih _ (fun x hx => h x (by simp [hx]))

theorem total_local (U : List Addr) (s1 s2 : St) (t : Addr) (old : List Nat)
    (h : ∀ a ∈ subtree U t, s1 a = s2 a) : total U s1 t old = total U s2 t old := by
  unfold total
  exact foldl_congr_mem _ _ _ _ (fun a ha x => by rw [h a ha])

theorem pre_local (U : List Addr) (s1 s2 : St) (e : Event)
    (hr : ∀ r ∈ reads U e, s1 r = s2 r) : preOp U s1 e = preOp U s2 e := by
  have ht := hr _ (target_mem_reads U e)
  unfold preOp
  cases hop : e.op with
  | insert l p an =>
    have hp : s1 (parent e.target) = s2 (parent e.target) := hr _ (by simp [reads, hop])
    cases an with
    | none => simp [illScoped, unplaced, ht, hp]
    | some x =>
      have hx : s1 x = s2 x := hr _ (by simp [reads, hop])
      simp [illScoped, unplaced, ht, hp, hx]
  | replaceText o n al =>
    have hs : ∀ a ∈ subtree U e.target, s1 a = s2 a := fun a ha => hr a (by simp [reads, hop, ha])
    simp [illScoped, unplaced, ht, occOk, total_local U s1 s2 e.target o hs]
  | repealText o al =>
    have hs : ∀ a ∈ subtree U e.target, s1 a = s2 a := fun a ha => hr a (by simp [reads, hop, ha])
    simp [illScoped, unplaced, ht, occOk, total_local U s1 s2 e.target o hs]
  | annulText o al =>
    have hs : ∀ a ∈ subtree U e.target, s1 a = s2 a := fun a ha => hr a (by simp [reads, hop, ha])
    simp [illScoped, unplaced, ht, occOk, total_local U s1 s2 e.target o hs]
  | simText rs us =>
    have hu : ∀ b ∈ us, s1 b = s2 b := fun b hb => hr b (by simp [reads, hop, hb])
    have hts : ∀ r ∈ rs, s1 r.t = s2 r.t := fun r hr' => hr r.t (by
      rw [show reads U e = e.target :: (rs.map (·.t) ++ us) by simp [reads, hop]]
      exact List.mem_cons_of_mem _ (List.mem_append_left _ (List.mem_map_of_mem (f := fun r : Rep => r.t) hr')))
    obtain ⟨h1, h2⟩ := simRes_local s1 s2 rs us hu
    have e1 : rs.any (fun r => (s1 r.t).life == .absent) = rs.any (fun r => (s2 r.t).life == .absent) := by
      rw [Bool.eq_iff_iff]; simp only [List.any_eq_true]
      exact ⟨fun ⟨r, hr', h⟩ => ⟨r, hr', by rw [← hts r hr']; exact h⟩, fun ⟨r, hr', h⟩ => ⟨r, hr', by rw [hts r hr']; exact h⟩⟩
    have e2 : rs.any (fun r => !live (s1 r.t).life) = rs.any (fun r => !live (s2 r.t).life) := by
      rw [Bool.eq_iff_iff]; simp only [List.any_eq_true]
      exact ⟨fun ⟨r, hr', h⟩ => ⟨r, hr', by rw [← hts r hr']; exact h⟩, fun ⟨r, hr', h⟩ => ⟨r, hr', by rw [hts r hr']; exact h⟩⟩
    have e3 : rs.any (fun r => r.pre && (s1 r.t).life != .awaiting) =
        rs.any (fun r => r.pre && (s2 r.t).life != .awaiting) := by
      rw [Bool.eq_iff_iff]; simp only [List.any_eq_true]
      exact ⟨fun ⟨r, hr', h⟩ => ⟨r, hr', by rw [← hts r hr']; exact h⟩, fun ⟨r, hr', h⟩ => ⟨r, hr', by rw [hts r hr']; exact h⟩⟩
    simp only [illScoped, unplaced, ht, e1, e2, e3, h1, h2]
  | _ => simp [illScoped, unplaced, ht]


/-! ## Soundness of the engine's certainty -/

/-- Two values with one lifecycle and title (what `ex` determines). -/
def XEq (u v : UV) : Prop := u.life = v.life ∧ u.title = v.title

theorem XEq_of_eq {u v : UV} (h : u = v) : XEq u v := by subst h; exact ⟨rfl, rfl⟩

theorem XEq_trans {u v w : UV} (h1 : XEq u v) (h2 : XEq v w) : XEq u w := ⟨h1.1.trans h2.1, h1.2.trans h2.2⟩

/-- The engine's determined units carry the concrete value. -/
def R (E : Eng) (c : St) : Prop := ∀ a, (E.u a).det = true → c a = (E.u a).v

/-- Units whose existence the engine determines carry the concrete lifecycle
and title. -/
def RX (E : Eng) (c : St) : Prop := ∀ a, (E.u a).ex = true → XEq (c a) (E.u a).v

/-- Units an unresolved time covers are never determined, nor their existence. -/
def Inv (E : Eng) : Prop := ∀ a, covers E.sticky a = true → (E.u a).det = false ∧ (E.u a).ex = false

/-! ### Wording and unresolved commencement (A3 Phase 2.2)

A unit's wording: its text, its title and whether it is live (enacted and
not removed). A commencement changes none of them. -/

def WEq (u v : UV) : Prop := u.text = v.text ∧ u.title = v.title ∧ live u.life = live v.life

theorem WEq_refl (u : UV) : WEq u u := ⟨rfl, rfl, rfl⟩

theorem WEq_of_eq {u v : UV} (h : u = v) : WEq u v := by subst h; exact WEq_refl _

theorem WEq_trans {u v w : UV} (h1 : WEq u v) (h2 : WEq v w) : WEq u w :=
  ⟨h1.1.trans h2.1, h1.2.1.trans h2.2.1, h1.2.2.trans h2.2.2⟩

/-- Units whose wording the engine determines carry the concrete wording. -/
def RW (E : Eng) (c : St) : Prop := ∀ a, (E.u a).wd = true → WEq (c a) (E.u a).v

/-- Units an unresolved time covers have no determined wording; units an
unresolved commencement covers have no determined value or lifecycle. -/
def InvW (E : Eng) : Prop :=
  (∀ a, covers E.sticky a = true → (E.u a).wd = false) ∧
  (∀ a, fcov E a = true → (E.u a).det = false ∧ (E.u a).ex = false)

/-! ### Resolutions of a payload's ownership -/

/-- `q` reads payload unit `p` with any owner for its disputed words: only the
text of a unit whose own text the payload's split leaves open may differ. -/
def peRes (p q : PE) : Prop := p.rel = q.rel ∧ p.title = q.title ∧ p.own = q.own ∧ (p.own = none → p.text = q.text)

def PRes : List PE → List PE → Prop
  | [], [] => True
  | p :: ps, q :: qs => peRes p q ∧ PRes ps qs
  | _, _ => False

def opRes : Op → Op → Prop
  | .reenact l p, .reenact l' q => l = l' ∧ PRes p q
  | .insert l p an, .insert l' q an' => l = l' ∧ an = an' ∧ PRes p q
  | o, o' => o = o'

/-- `e'` is `e` with any resolution of its payload's disputed ownership. -/
def evRes (e e' : Event) : Prop := opRes e.op e'.op ∧ { e' with op := e.op } = e

theorem PRes_refl (p : List PE) : PRes p p := by
  induction p with
  | nil => trivial
  | cons x xs ih => exact ⟨⟨rfl, rfl, rfl, fun _ => rfl⟩, ih⟩

theorem opRes_refl (o : Op) : opRes o o := by
  cases o <;> simp [opRes, PRes_refl]

theorem evRes_refl (e : Event) : evRes e e := ⟨opRes_refl _, rfl⟩

theorem opRes_cases {o o' : Op} (h : opRes o o') :
    o' = o ∨ (∃ l p q, o = .reenact l p ∧ o' = .reenact l q ∧ PRes p q) ∨
      (∃ l an p q, o = .insert l p an ∧ o' = .insert l q an ∧ PRes p q) := by
  cases o <;> cases o' <;> simp only [opRes, reduceCtorEq] at h <;> (try exact Or.inl h.symm) <;> (try exact Or.inl rfl)
  · rename_i l p l' q; obtain ⟨rfl, h⟩ := h; exact Or.inr (Or.inl ⟨l, p, q, rfl, rfl, h⟩)
  · rename_i l p an l' q an'; obtain ⟨rfl, rfl, h⟩ := h; exact Or.inr (Or.inr ⟨l, an, p, q, rfl, rfl, h⟩)

theorem evRes_fields {e e' : Event} (h : evRes e e') :
    e'.target = e.target ∧ e'.id = e.id ∧ e'.instr = e.instr ∧ e'.pre = e.pre ∧ e'.eff = e.eff ∧
      e'.prom = e.prom ∧ e'.inst = e.inst ∧ e'.pos = e.pos ∧ e'.certain = e.certain := by
  obtain ⟨_, h⟩ := h
  cases e; cases e'
  simp only [Event.mk.injEq] at h
  obtain ⟨h1, h2, _, h4, h5, h6, h7, h8, h9, h10, _⟩ := h
  exact ⟨h4, h1, h2, h5, h6, h7, h8, h9, h10⟩

theorem find_res (r : Addr) : ∀ (p q : List PE), PRes p q →
    (p.find? (fun z => z.rel == r) = none ∧ q.find? (fun z => z.rel == r) = none) ∨
    ∃ x y, p.find? (fun z => z.rel == r) = some x ∧ q.find? (fun z => z.rel == r) = some y ∧ peRes x y
  | [], [], _ => Or.inl ⟨rfl, rfl⟩
  | [], _ :: _, h => by cases h
  | _ :: _, [], h => by cases h
  | x :: xs, y :: ys, ⟨h, hs⟩ => by
    have hrel : (x.rel == r) = (y.rel == r) := by rw [h.1]
    simp only [List.find?_cons]
    cases hx : (x.rel == r) with
    | true => rw [← hrel, hx]; exact Or.inr ⟨x, y, rfl, rfl, h⟩
    | false => rw [← hrel, hx]; exact find_res r xs ys hs

theorem payAt_res (p q : List PE) (r : Addr) (h : PRes p q) :
    (payAt q r).isSome = (payAt p r).isSome ∧ (payAt q r).map Prod.snd = (payAt p r).map Prod.snd ∧
      payOwn q r = payOwn p r ∧ (payOwn p r = none → payAt q r = payAt p r) := by
  unfold payAt payOwn
  rcases find_res r p q h with ⟨h1, h2⟩ | ⟨x, y, h1, h2, hxy⟩
  · simp [h1, h2]
  · obtain ⟨_, ht, ho, hx⟩ := hxy
    simp only [h1, h2]
    refine ⟨rfl, by simp [ht], ho.symm, fun hn => ?_⟩
    rw [hx hn, ht]

/-- What the effect does to `a`, as a function of the payload entry there. -/
theorem payAt_cases (p q : List PE) (r : Addr) (h : PRes p q) :
    (payAt p r = none ∧ payAt q r = none) ∨
      ∃ t t' ti, payAt p r = some (t, ti) ∧ payAt q r = some (t', ti) ∧ (payOwn p r = none → t' = t) := by
  obtain ⟨h1, h2, _, h4⟩ := payAt_res p q r h
  cases hp : payAt p r with
  | none =>
    left; refine ⟨rfl, ?_⟩
    cases hq : payAt q r with
    | none => rfl
    | some _ => rw [hp, hq] at h1; cases h1
  | some x =>
    cases hq : payAt q r with
    | none => rw [hp, hq] at h1; cases h1
    | some y =>
      right
      rw [hp, hq] at h2
      simp only [Option.map_some', Option.some.injEq] at h2
      obtain ⟨xt, xti⟩ := x; obtain ⟨yt, yti⟩ := y
      simp only at h2
      refine ⟨xt, yt, xti, rfl, by rw [h2], fun hn => ?_⟩
      have := h4 hn; rw [hp, hq] at this; simp at this; exact this.1

theorem ow_res {e e' : Event} (h : evRes e e') (a : Addr) : ow e' a = ow e a := by
  have ht := (evRes_fields h).1
  unfold ow; rw [ht]
  rcases opRes_cases h.1 with ho | ⟨l, p, q, h1, h2, hpq⟩ | ⟨l, an, p, q, h1, h2, hpq⟩
  · rw [ho]
  · rw [h1, h2]; simp only; rw [(payAt_res _ _ _ hpq).1]
  · rw [h1, h2]; simp only; rw [(payAt_res _ _ _ hpq).1]

theorem owTop_res {e e' : Event} (h : evRes e e') (a : Addr) : owTop e' a = owTop e a := by
  have ht := (evRes_fields h).1
  unfold owTop; rw [ht]
  rcases opRes_cases h.1 with ho | ⟨l, p, q, h1, h2, hpq⟩ | ⟨l, an, p, q, h1, h2, hpq⟩
  · rw [ho]
  · rw [h1, h2]; simp only; rw [(payAt_res _ _ _ hpq).2.2.1]
  · rw [h1, h2]; simp only; rw [(payAt_res _ _ _ hpq).2.2.1]

theorem reads_res (U : List Addr) {e e' : Event} (h : evRes e e') : reads U e' = reads U e := by
  have ht := (evRes_fields h).1
  unfold reads; rw [ht]
  rcases opRes_cases h.1 with ho | ⟨l, p, q, h1, h2, hpq⟩ | ⟨l, an, p, q, h1, h2, hpq⟩
  · rw [ho]
  · rw [h1, h2]
  · rw [h1, h2]

theorem lifeOp_res {e e' : Event} (h : evRes e e') : lifeOp e'.op = lifeOp e.op := by
  rcases opRes_cases h.1 with ho | ⟨l, p, q, h1, h2, hpq⟩ | ⟨l, an, p, q, h1, h2, hpq⟩
  · rw [ho]
  · rw [h1, h2]; rfl
  · rw [h1, h2]; rfl

theorem pre_res (U : List Addr) (s : St) {e e' : Event} (h : evRes e e') : preOp U s e' = preOp U s e := by
  obtain ⟨ht, _, _, hp, _⟩ := evRes_fields h
  unfold preOp; rw [ht, hp]
  rcases opRes_cases h.1 with ho | ⟨l, p, q, h1, h2, hpq⟩ | ⟨l, an, p, q, h1, h2, hpq⟩
  · rw [ho]
  · rw [h1, h2]; simp [illScoped, unplaced]
  · rw [h1, h2]; simp [illScoped, unplaced]

theorem eff_res_x (s : St) {e e' : Event} (h : evRes e e') (a : Addr) : XEq (effOp s e' a) (effOp s e a) := by
  have ht := (evRes_fields h).1
  unfold effOp; rw [ht]
  rcases opRes_cases h.1 with ho | ⟨l, p, q, h1, h2, hpq⟩ | ⟨l, an, p, q, h1, h2, hpq⟩
  · rw [ho]; exact ⟨rfl, rfl⟩
  · rw [h1, h2]; simp only
    split
    · rcases payAt_cases p q (a.drop e.target.length) hpq with ⟨hp, hq⟩ | ⟨t, t', ti, hp, hq, _⟩
      · rw [hp, hq]; exact ⟨rfl, rfl⟩
      · rw [hp, hq]; exact ⟨rfl, rfl⟩
    · exact ⟨rfl, rfl⟩
  · rw [h1, h2]; simp only
    split
    · rcases payAt_cases p q (a.drop e.target.length) hpq with ⟨hp, hq⟩ | ⟨t, t', ti, hp, hq, _⟩
      · rw [hp, hq]; exact ⟨rfl, rfl⟩
      · rw [hp, hq]; exact ⟨rfl, rfl⟩
    · exact ⟨rfl, rfl⟩

theorem eff_res (s : St) {e e' : Event} (h : evRes e e') (a : Addr) (hw : ow e a = false ∨ owTop e a = none) :
    effOp s e' a = effOp s e a := by
  have ht := (evRes_fields h).1
  unfold effOp; rw [ht]
  rcases opRes_cases h.1 with ho | ⟨l, p, q, h1, h2, hpq⟩ | ⟨l, an, p, q, h1, h2, hpq⟩
  · rw [ho]
  · rw [h1, h2]; simp only
    split
    · rename_i hpre
      rcases payAt_cases p q (a.drop e.target.length) hpq with ⟨hp, hq⟩ | ⟨t, t', ti, hp, hq, hn⟩
      · rw [hp, hq]
      · rw [hp, hq]
        have : payOwn p (a.drop e.target.length) = none := by
          rcases hw with hw | hw
          · simp [ow, h1, hpre, hp] at hw
          · simp only [owTop, h1, Option.map_eq_none'] at hw; exact hw
        rw [hn this]
    · rfl
  · rw [h1, h2]; simp only
    split
    · rename_i hpre
      rcases payAt_cases p q (a.drop e.target.length) hpq with ⟨hp, hq⟩ | ⟨t, t', ti, hp, hq, hn⟩
      · rw [hp, hq]
      · rw [hp, hq]
        have : payOwn p (a.drop e.target.length) = none := by
          rcases hw with hw | hw
          · simp [ow, h1, hpre, hp] at hw
          · simp only [owTop, h1, Option.map_eq_none'] at hw; exact hw
        rw [hn this]
    · rfl

/-- A group read with a resolution of each payload. -/
def GRes : List Event → List Event → Prop
  | [], [] => True
  | e :: es, e' :: es' => evRes e e' ∧ GRes es es'
  | _, _ => False

theorem GRes_refl (g : List Event) : GRes g g := by
  induction g with
  | nil => trivial
  | cons e es ih => exact ⟨evRes_refl e, ih⟩

theorem targets_res : ∀ (g g' : List Event), GRes g g' → targets g' = targets g
  | [], [], _ => rfl
  | [], _ :: _, h => by cases h
  | _ :: _, [], h => by cases h
  | e :: es, e' :: es', ⟨h, hs⟩ => by
    have := targets_res es es' hs
    simp only [targets, List.map_cons] at this ⊢
    rw [(evRes_fields h).1, this]

/-! ### Operations that read only lifecycles and titles -/

/-- `lifeOp`s read only the target: its lifecycle and title, and decide. -/
theorem reads_life (U : List Addr) (e : Event) (h : lifeOp e.op = true) : reads U e = [e.target] := by
  unfold reads; cases hop : e.op <;> simp_all [lifeOp]

theorem pre_life_local (U : List Addr) (s1 s2 : St) (e : Event) (h : lifeOp e.op = true)
    (ht : XEq (s1 e.target) (s2 e.target)) : preOp U s1 e = preOp U s2 e := by
  obtain ⟨hl, hti⟩ := ht
  unfold preOp
  cases hop : e.op <;> simp_all [lifeOp]

theorem eff_life_local (U : List Addr) (s1 s2 : St) (e : Event) (a : Addr) (h : lifeOp e.op = true)
    (ht : XEq (s1 e.target) (s2 e.target)) (ha : ow e a = true ∨ s1 a = s2 a) :
    effOp s1 e a = effOp s2 e a := by
  obtain ⟨hl, hti⟩ := ht
  have hown : ow e a = false → s1 a = s2 a := fun hw => by
    rcases ha with ha | ha
    · rw [hw] at ha; cases ha
    · exact ha
  unfold effOp
  cases hop : e.op with
  | reenact l p =>
    simp only
    split
    · rename_i hpre
      cases hp : payAt p (List.drop e.target.length a) with
      | none =>
        have : ow e a = false := by simp [ow, hop, hpre, hp]
        simp [hown this]
      | some x => simp [hl, hti]
    · rename_i hn
      have : ow e a = false := by simp only [ow, hop]; simp [hn]
      rw [hown this]
  | repeal =>
    have : ow e a = false := by simp [ow, hop]
    rw [hown this]
  | annul =>
    have : ow e a = false := by simp [ow, hop]
    rw [hown this]
  | commence =>
    have : ow e a = false := by simp [ow, hop]
    rw [hown this]
  | replaceTitle n =>
    have : ow e a = false := by simp [ow, hop]
    rw [hown this]
  | unitWithOld f o =>
    have : ow e a = false := by simp [ow, hop]
    rw [hown this]
  | unplacedEnd b =>
    have : ow e a = false := by simp [ow, hop]
    rw [hown this]
  | _ => rw [hop] at h; cases h

theorem eff_x_self (s1 s2 : St) (e : Event) (a : Addr) (hw : ow e a = false) (ha : XEq (s1 a) (s2 a)) :
    XEq (effOp s1 e a) (effOp s2 e a) := by
  obtain ⟨hl, hti⟩ := ha
  unfold effOp
  cases hop : e.op with
  | reenact l p =>
    simp only
    split
    · rename_i hpre
      cases hp : payAt p (List.drop e.target.length a) with
      | none => simp [endV, hl, hti, XEq]
      | some x => simp [ow, hop, hpre, hp] at hw
    · exact ⟨hl, hti⟩
  | insert l p an =>
    simp only
    split
    · rename_i hpre
      cases hp : payAt p (List.drop e.target.length a) with
      | none => exact ⟨hl, hti⟩
      | some x => simp [ow, hop, hpre, hp] at hw
    · exact ⟨hl, hti⟩
  | replaceText o n al => simp only; split <;> split <;> simp_all [XEq]
  | repealText o al => simp only; split <;> split <;> simp_all [XEq]
  | annulText o al => simp only; split <;> split <;> simp_all [XEq]
  | unitWithOld f o => exact ⟨hl, hti⟩
  | unplacedEnd b => exact ⟨hl, hti⟩
  | simText rs us =>
    simp only; split
    · obtain ⟨x1, t1⟩ := simEff_x s1 rs us a
      obtain ⟨x2, t2⟩ := simEff_x s2 rs us a
      exact ⟨by rw [x1, x2, hl], by rw [t1, t2, hti]⟩
    · exact ⟨hl, hti⟩
  | replaceTitle n => simp only; split <;> simp_all [XEq]
  | repeal => simp only; split <;> simp_all [XEq, endV]
  | annul => simp only; split <;> simp_all [XEq, endV]
  | commence ex => simp only; split <;> split <;> simp_all [XEq]

/-- Outside a payload's units, an operation changes a unit's wording only
through the unit's own wording (and keeps whether it is live up to the
operation's own ending). -/
theorem eff_w_self (s1 s2 : St) (e : Event) (a : Addr) (hw : ow e a = false) (ha : WEq (s1 a) (s2 a))
    (hus : ∀ rs us, e.op = .simText rs us → ∀ b ∈ us, s1 b = s2 b) :
    WEq (effOp s1 e a) (effOp s2 e a) := by
  obtain ⟨ht, hti, hl⟩ := ha
  unfold effOp
  cases hop : e.op with
  | reenact l p =>
    simp only
    split
    · rename_i hpre
      cases hp : payAt p (List.drop e.target.length a) with
      | none =>
        refine ⟨ht, hti, ?_⟩
        cases h1 : (s1 a).life <;> cases h2 : (s2 a).life <;> simp_all [endV, endL, live]
      | some x => simp [ow, hop, hpre, hp] at hw
    · exact ⟨ht, hti, hl⟩
  | insert l p an =>
    simp only
    split
    · rename_i hpre
      cases hp : payAt p (List.drop e.target.length a) with
      | none => exact ⟨ht, hti, hl⟩
      | some x => simp [ow, hop, hpre, hp] at hw
    · exact ⟨ht, hti, hl⟩
  | replaceText o n al => simp only; split <;> split <;> simp_all [WEq]
  | repealText o al => simp only; split <;> split <;> simp_all [WEq]
  | annulText o al => simp only; split <;> split <;> simp_all [WEq]
  | unitWithOld f o => exact ⟨ht, hti, hl⟩
  | unplacedEnd b => exact ⟨ht, hti, hl⟩
  | simText rs us =>
    simp only; split
    · have hu := hus rs us hop
      by_cases hm : a ∈ us
      · rw [simEff_local s1 s2 rs us a hu (hu a hm)]; exact ⟨rfl, rfl, rfl⟩
      · rw [simEff_out s1 rs us a hm, simEff_out s2 rs us a hm]; exact ⟨ht, hti, hl⟩
    · exact ⟨ht, hti, hl⟩
  | replaceTitle n => simp only; split <;> simp_all [WEq]
  | repeal =>
    simp only; split
    · refine ⟨ht, hti, ?_⟩
      cases h1 : (s1 a).life <;> cases h2 : (s2 a).life <;> simp_all [endV, endL, live]
    · exact ⟨ht, hti, hl⟩
  | annul =>
    simp only; split
    · refine ⟨ht, hti, ?_⟩
      cases h1 : (s1 a).life <;> cases h2 : (s2 a).life <;> simp_all [endV, endL, live]
    · exact ⟨ht, hti, hl⟩
  | commence ex =>
    simp only
    split <;> split <;> (refine ⟨by simp_all, by simp_all, ?_⟩) <;>
      (cases h1 : (s1 a).life <;> cases h2 : (s2 a).life <;> simp_all [live])

/-- A commencement changes no wording: its effect keeps every unit's text,
title and liveness. -/
theorem commence_w (s : St) (e : Event) (ex : List Addr) (hop : e.op = .commence ex) (a : Addr) :
    WEq (effOp s e a) (s a) := by
  unfold effOp; rw [hop]; simp only
  split
  · rename_i h; simp only [Bool.and_eq_true, beq_iff_eq] at h
    exact ⟨rfl, rfl, by simp [h.2, live]⟩
  · exact WEq_refl _

theorem eff_ow_x (U : List Addr) (s1 s2 : St) (e : Event) (a : Addr) (hw : ow e a = true)
    (hr : ∀ r ∈ reads U e, XEq (s1 r) (s2 r)) : XEq (effOp s1 e a) (effOp s2 e a) := by
  have ht := hr _ (target_mem_reads U e)
  unfold ow at hw
  unfold effOp
  cases hop : e.op with
  | reenact l p =>
    rw [hop] at hw
    simp only [Bool.and_eq_true] at hw
    simp only [hw.1, ite_true]
    cases hpa : payAt p (List.drop e.target.length a) with
    | none => rw [hpa] at hw; cases hw.2
    | some x =>
      obtain ⟨t, ti⟩ := x
      simp only
      refine ⟨ht.1, ?_⟩
      split
      · cases ti <;> simp [ht.2]
      · rfl
  | insert l p an =>
    rw [hop] at hw
    have hp : XEq (s1 (parent e.target)) (s2 (parent e.target)) := hr _ (by simp [reads, hop])
    simp only [Bool.and_eq_true] at hw
    simp only [hw.1, ite_true]
    cases hpa : payAt p (List.drop e.target.length a) with
    | none => rw [hpa] at hw; cases hw.2
    | some x => exact ⟨hp.1, rfl⟩
  | _ => rw [hop] at hw; cases hw

/-! ### The engine's steps -/

theorem covers_append (xs ys : List Addr) (a : Addr) :
    covers (xs ++ ys) a = (covers xs a || covers ys a) := by
  simp [covers, List.any_append]

theorem markU_v (E : Eng) ts bs d a : ((markU E ts bs d).u a).v = (E.u a).v := by
  simp only [markU]; cases covers ts a <;> rfl

theorem markU_det (E : Eng) ts bs d a :
    ((markU E ts bs d).u a).det = ((E.u a).det && !covers ts a) := by
  simp only [markU]; cases covers ts a <;> simp

theorem markU_ex (E : Eng) ts bs d a :
    ((markU E ts bs d).u a).ex = ((E.u a).ex && !covers ts a) := by
  simp only [markU]; cases covers ts a <;> simp

theorem markU_sticky (E : Eng) ts bs d : (markU E ts bs d).sticky = E.sticky := rfl
theorem markU_fsticky (E : Eng) ts bs d : (markU E ts bs d).fsticky = E.fsticky := rfl
theorem markU_fcov (E : Eng) ts bs d a : fcov (markU E ts bs d) a = fcov E a := rfl

theorem markU_wd (E : Eng) ts bs d a :
    ((markU E ts bs d).u a).wd = ((E.u a).wd && !covers ts a) := by
  simp only [markU]; cases covers ts a <;> simp

theorem markU_W (E : Eng) (c c' : St) ts bs d (hW : RW E c) (hI : InvW E)
    (hc : ∀ a, covers ts a = false → c' a = c a) : RW (markU E ts bs d) c' ∧ InvW (markU E ts bs d) := by
  refine ⟨fun a ha => ?_, fun a ha => ?_, fun a ha => ?_⟩
  · rw [markU_wd] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [markU_v, hc a ha.2]
    exact hW a ha.1
  · rw [markU_wd]; rw [markU_sticky] at ha; simp [hI.1 a ha]
  · rw [markU_det, markU_ex]; rw [markU_fcov] at ha; simp [(hI.2 a ha).1, (hI.2 a ha).2]

theorem markU_R (E : Eng) (c c' : St) ts bs d (hR : R E c) (hX : RX E c)
    (hc : ∀ a, covers ts a = false → c' a = c a) : R (markU E ts bs d) c' ∧ RX (markU E ts bs d) c' := by
  constructor
  · intro a ha
    rw [markU_det] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [markU_v, hc a ha.2]
    exact hR a ha.1
  · intro a ha
    rw [markU_ex] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [markU_v, hc a ha.2]
    exact hX a ha.1

theorem markU_Inv (E : Eng) ts bs d (h : Inv E) : Inv (markU E ts bs d) := by
  intro a ha
  rw [markU_det, markU_ex]
  rw [markU_sticky] at ha
  simp [(h a ha).1, (h a ha).2]

/-! ### Typed marking (correction 7) -/

theorem markK_v (E : Eng) ts kp bs d a : ((markK E ts kp bs d).u a).v = (E.u a).v := by
  simp only [markK]; cases covers ts a <;> rfl

theorem markK_det (E : Eng) ts kp bs d a :
    ((markK E ts kp bs d).u a).det = ((E.u a).det && !covers ts a) := by
  simp only [markK]; cases covers ts a <;> simp

theorem markK_ex (E : Eng) ts kp bs d a :
    ((markK E ts kp bs d).u a).ex =
      (if covers ts a then (E.u a).ex && kp a && !covers E.sticky a else (E.u a).ex) := by
  simp only [markK]; cases covers ts a <;> simp

theorem markK_sticky (E : Eng) ts kp bs d : (markK E ts kp bs d).sticky = E.sticky := rfl
theorem markK_fsticky (E : Eng) ts kp bs d : (markK E ts kp bs d).fsticky = E.fsticky := rfl
theorem markK_fcov (E : Eng) ts kp bs d a : fcov (markK E ts kp bs d) a = fcov E a := rfl

theorem markK_wd (E : Eng) ts kp bs d a :
    ((markK E ts kp bs d).u a).wd = ((E.u a).wd && !covers ts a) := by
  simp only [markK]; cases covers ts a <;> simp

theorem markK_W (E : Eng) (c c' : St) ts kp bs d (hW : RW E c) (hI : InvW E)
    (hc : ∀ a, covers ts a = false → c' a = c a) : RW (markK E ts kp bs d) c' ∧ InvW (markK E ts kp bs d) := by
  refine ⟨fun a ha => ?_, fun a ha => ?_, fun a ha => ?_⟩
  · rw [markK_wd] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [markK_v, hc a ha.2]
    exact hW a ha.1
  · rw [markK_wd]; rw [markK_sticky] at ha; simp [hI.1 a ha]
  · rw [markK_det, markK_ex]; rw [markK_fcov] at ha
    split <;> simp [(hI.2 a ha).1, (hI.2 a ha).2]
theorem markK_applied (E : Eng) ts kp bs d : (markK E ts kp bs d).applied = E.applied := rfl

theorem markK_out (E : Eng) ts kp bs d a (h : covers ts a = false) : (markK E ts kp bs d).u a = E.u a := by
  simp [markK, h]

theorem markK_R (E : Eng) (c c' : St) ts kp bs d (hR : R E c) (hX : RX E c)
    (hc : ∀ a, covers ts a = false → c' a = c a)
    (hk : ∀ a, covers ts a = true → kp a = true → XEq (c' a) (c a)) :
    R (markK E ts kp bs d) c' ∧ RX (markK E ts kp bs d) c' := by
  constructor
  · intro a ha
    rw [markK_det] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [markK_v, hc a ha.2]
    exact hR a ha.1
  · intro a ha
    rw [markK_ex] at ha
    rw [markK_v]
    cases hcv : covers ts a with
    | false =>
      rw [hcv] at ha; simp only [Bool.false_eq_true, ite_false] at ha
      rw [hc a hcv]; exact hX a ha
    | true =>
      rw [hcv] at ha; simp only [ite_true, Bool.and_eq_true] at ha
      exact XEq_trans (hk a hcv ha.1.2) (hX a ha.1.1)

theorem markK_Inv (E : Eng) ts kp bs d (h : Inv E) : Inv (markK E ts kp bs d) := by
  intro a ha
  rw [markK_sticky] at ha
  rw [markK_det, markK_ex]
  split <;> simp [(h a ha).1, (h a ha).2, ha]

theorem aApply_sticky (E : Eng) e d : (aApply E e d).sticky = E.sticky := rfl
theorem aApply_fsticky (E : Eng) e d : (aApply E e d).fsticky = E.fsticky := rfl
theorem aApply_fcov (E : Eng) e d a : fcov (aApply E e d) a = fcov E a := rfl

theorem aApply_out (E : Eng) e d a (h : isPre e.target a = false) : (aApply E e d).u a = E.u a := by
  simp [aApply, h]

theorem aApply_det (E : Eng) e d a (h : isPre e.target a = true) :
    ((aApply E e d).u a).det =
      ((if ow e a then (owTop e a).isNone else (E.u a).det) && !(covers E.sticky a || fcov E a)) := by
  simp only [aApply, h, ite_true]; cases ow e a <;> simp [Bool.and_assoc]

theorem aApply_ex (E : Eng) e d a (h : isPre e.target a = true) :
    ((aApply E e d).u a).ex = ((ow e a || (E.u a).ex) && !(covers E.sticky a || fcov E a)) := by
  simp [aApply, h, Bool.and_assoc]

theorem aApply_wd (E : Eng) e d a (h : isPre e.target a = true) :
    ((aApply E e d).u a).wd = ((if ow e a then (owTop e a).isNone else (E.u a).wd) && !covers E.sticky a) := by
  simp only [aApply, h, ite_true]; cases ow e a <;> simp

theorem aApply_v (E : Eng) e d a (h : isPre e.target a = true) :
    ((aApply E e d).u a).v = effOp (vals E) e a := by
  simp [aApply, h]

/-- What a ready event reads agrees between a concrete state and the engine's
values: fully for what it needs determined, in lifecycle and title for a
`lifeOp`'s target. -/
theorem ready_reads (U : List Addr) (E : Eng) (c : St) (e : Event) (hR : R E c) (hX : RX E c)
    (hd : ready U E e = true) :
    (∀ r ∈ reads U e, XEq (c r) (vals E r)) ∧ (lifeOp e.op = false → ∀ r ∈ reads U e, c r = vals E r) := by
  unfold ready at hd
  cases hl : lifeOp e.op with
  | true =>
    rw [hl] at hd; simp only [ite_true] at hd
    refine ⟨fun r hr => ?_, fun h => by cases h⟩
    rw [reads_life U e hl] at hr; simp at hr; subst hr; exact hX _ hd
  | false =>
    rw [hl] at hd; simp only [Bool.false_eq_true, ite_false, List.all_eq_true] at hd
    have heq : ∀ r ∈ reads U e, c r = vals E r := fun r hr => hR r (hd r hr)
    exact ⟨fun r hr => XEq_of_eq (heq r hr), fun _ => heq⟩

theorem pre_agree (U : List Addr) (E : Eng) (c : St) (e : Event) (hR : R E c) (hX : RX E c)
    (hd : ready U E e = true) : preOp U c e = preOp U (vals E) e := by
  obtain ⟨hx, hq⟩ := ready_reads U E c e hR hX hd
  cases hl : lifeOp e.op with
  | true => exact pre_life_local U c (vals E) e hl (hx _ (target_mem_reads U e))
  | false => exact pre_local U c (vals E) e (hq hl)

/-- The concrete effect of a ready event agrees with the engine's where the
engine says so: on the units its payload overwrites and the determined ones. -/
theorem aApply_hdet (U : List Addr) (E : Eng) (c : St) (e : Event) (hR : R E c) (hX : RX E c)
    (hd : ready U E e = true) :
    ∀ a, (ow e a = true ∨ (E.u a).det = true) → effOp c e a = effOp (vals E) e a := by
  obtain ⟨hx, hq⟩ := ready_reads U E c e hR hX hd
  intro a ha
  cases hl : lifeOp e.op with
  | true =>
    refine eff_life_local U c (vals E) e a hl (hx _ (target_mem_reads U e)) ?_
    rcases ha with h | h
    · exact Or.inl h
    · exact Or.inr (hR a h)
  | false =>
    rcases ha with h | h
    · exact eff_ow U c (vals E) e a (hq hl) h
    · exact eff_local U c (vals E) e a (hq hl) (hR a h)

theorem aApply_W (U : List Addr) (E : Eng) (c : St) (e e' : Event) d (hR : R E c) (hX : RX E c)
    (hW : RW E c) (hI : InvW E) (hres : evRes e e') (hd : ready U E e = true) :
    RW (aApply E e d) (effOp c e') ∧ InvW (aApply E e d) := by
  have ht := (evRes_fields hres).1
  have hdet := aApply_hdet U E c e hR hX hd
  refine ⟨fun a ha => ?_, fun a ha => ?_, fun a ha => ?_⟩
  · cases hp : isPre e.target a with
    | false =>
      rw [aApply_out E e d a hp] at ha ⊢
      rw [frame c e' a (by rw [ht]; exact hp)]; exact hW a ha
    | true =>
      rw [aApply_wd E e d a hp] at ha
      rw [aApply_v E e d a hp]
      simp only [Bool.and_eq_true] at ha
      cases hw : ow e a with
      | true =>
        rw [hw] at ha; simp only [ite_true, Option.isNone_iff_eq_none] at ha
        rw [eff_res c hres a (Or.inr ha.1)]
        exact WEq_of_eq (hdet a (Or.inl hw))
      | false =>
        rw [hw] at ha; simp only [Bool.false_eq_true, ite_false] at ha
        rw [eff_res c hres a (Or.inl hw)]
        refine eff_w_self c (vals E) e a hw (hW a ha.1) (fun rs us hop b hb => ?_)
        have hl : lifeOp e.op = false := by simp [lifeOp, hop]
        exact (ready_reads U E c e hR hX hd).2 hl b (by simp [reads, hop, hb])
  · rw [aApply_sticky] at ha
    cases hp : isPre e.target a with
    | false => rw [aApply_out E e d a hp]; exact hI.1 a ha
    | true => rw [aApply_wd E e d a hp]; simp [ha]
  · rw [aApply_fcov] at ha
    cases hp : isPre e.target a with
    | false => rw [aApply_out E e d a hp]; exact hI.2 a ha
    | true => rw [aApply_det E e d a hp, aApply_ex E e d a hp]; simp [ha]

theorem aApply_R (U : List Addr) (E : Eng) (c : St) (e e' : Event) d (hR : R E c) (hX : RX E c) (hI : Inv E)
    (hres : evRes e e') (hd : ready U E e = true) :
    R (aApply E e d) (effOp c e') ∧ RX (aApply E e d) (effOp c e') ∧ Inv (aApply E e d) := by
  have ht := (evRes_fields hres).1
  obtain ⟨hx, hq⟩ := ready_reads U E c e hR hX hd
  -- the concrete effect with e agrees with the engine's where the engine says so
  have hdet := aApply_hdet U E c e hR hX hd
  refine ⟨?_, ?_, ?_⟩
  · intro a ha
    cases hp : isPre e.target a with
    | false =>
      rw [aApply_out E e d a hp] at ha ⊢
      rw [frame c e' a (by rw [ht]; exact hp)]; exact hR a ha
    | true =>
      rw [aApply_det E e d a hp] at ha
      rw [aApply_v E e d a hp]
      simp only [Bool.and_eq_true] at ha
      cases hw : ow e a with
      | true =>
        rw [hw] at ha; simp only [ite_true, Option.isNone_iff_eq_none] at ha
        rw [eff_res c hres a (Or.inr ha.1)]
        exact hdet a (Or.inl hw)
      | false =>
        rw [hw] at ha; simp only [Bool.false_eq_true, ite_false] at ha
        rw [eff_res c hres a (Or.inl hw)]
        exact hdet a (Or.inr ha.1)
  · intro a ha
    cases hp : isPre e.target a with
    | false =>
      rw [aApply_out E e d a hp] at ha ⊢
      rw [frame c e' a (by rw [ht]; exact hp)]; exact hX a ha
    | true =>
      rw [aApply_ex E e d a hp] at ha
      rw [aApply_v E e d a hp]
      refine XEq_trans (eff_res_x c hres a) ?_
      simp only [Bool.and_eq_true, Bool.or_eq_true] at ha
      rcases ha.1 with hw | hex
      · exact eff_ow_x U c (vals E) e a hw hx
      · cases hw : ow e a with
        | true => exact eff_ow_x U c (vals E) e a hw hx
        | false => exact eff_x_self c (vals E) e a hw (hX a hex)
  · intro a ha
    rw [aApply_sticky] at ha
    cases hp : isPre e.target a with
    | false => rw [aApply_out E e d a hp]; exact hI a ha
    | true => rw [aApply_det E e d a hp, aApply_ex E e d a hp]; simp [ha]

theorem covers_cons (t : Addr) (ts : List Addr) (a : Addr) :
    covers (t :: ts) a = (isPre t a || covers ts a) := by simp [covers]

theorem applyAll_frame (U : List Addr) (s s' : St) (g : List Event) (h : applyAll U s g = some s')
    (a : Addr) (ha : covers (targets g) a = false) : s' a = s a := by
  induction g generalizing s with
  | nil => simp [applyAll] at h; rw [h]
  | cons e es ih =>
    simp only [targets, List.map_cons, covers_cons, Bool.or_eq_false_iff] at ha
    simp only [applyAll] at h
    split at h
    · cases h
    · rw [ih _ h ha.2, frame s e a ha.1]

theorem cstepG_frame (U : List Addr) (s : St) (g : List Event) (a : Addr)
    (ha : covers (targets g) a = false) : cstepG U s g a = s a := by
  unfold cstepG
  cases h : applyAll U s g with
  | none => rfl
  | some s' => exact applyAll_frame U s s' g h a ha

theorem ready_of (U : List Addr) (E : Eng) (e : Event) (h : ¬(!ready U E e) = true) : ready U E e = true := by
  cases hr : ready U E e with
  | true => rfl
  | false => rw [hr] at h; exact absurd rfl h

theorem tryG_ok (U : List Addr) d (g : List Event) : ∀ (g' : List Event) (E E' : Eng) (c : St), GRes g g' →
    R E c → RX E c → Inv E → RW E c → InvW E → tryG U d E g = .ok E' →
    ∃ c', applyAll U c g' = some c' ∧ R E' c' ∧ RX E' c' ∧ Inv E' ∧ E'.sticky = E.sticky ∧
      RW E' c' ∧ InvW E' ∧ E'.fsticky = E.fsticky := by
  induction g with
  | nil =>
    intro g' E E' c hg hR hX hI hW hIW h
    cases g' with
    | nil => simp [tryG] at h; subst h; exact ⟨c, rfl, hR, hX, hI, rfl, hW, hIW, rfl⟩
    | cons _ _ => cases hg
  | cons e es ih =>
    intro g' E E' c hg hR hX hI hW hIW h
    cases g' with
    | nil => cases hg
    | cons e' es' =>
      obtain ⟨he, hes⟩ := hg
      simp only [tryG] at h
      split at h
      · cases h
      · rename_i hall
        have hd := ready_of U E e hall
        cases hp : preOp U (vals E) e with
        | some r => rw [hp] at h; cases h
        | none =>
          rw [hp] at h
          obtain ⟨hR', hX', hI'⟩ := aApply_R U E c e e' d hR hX hI he hd
          obtain ⟨hW', hIW'⟩ := aApply_W U E c e e' d hR hX hW hIW he hd
          obtain ⟨c', h1, h2, h3, h4, h5, h6, h7, h8⟩ := ih es' _ _ _ hes hR' hX' hI' hW' hIW' h
          refine ⟨c', ?_, h2, h3, h4, by rw [h5, aApply_sticky], h6, h7, by rw [h8, aApply_fsticky]⟩
          simp only [applyAll, pre_res U c he, pre_agree U E c e hR hX hd, hp]
          exact h1

/-- A concrete step the engine's step stands for: first any change inside
the units an unresolved time covers (an unresolved event happening now);
then the group itself, with any resolution of its payloads' disputed
ownership, or, for an uncertain group, any change inside its targets'
subtrees that keeps the lifecycle and title of the units its content-only
doubts keep (`keepG`; every completion of it, by `completion_allowed` and
`typed_completion_allowed`). -/
def Allowed (U : List Addr) (E : Eng) (g : List Event) (c c' : St) : Prop :=
  ∃ cp : St, (∀ a, covers E.sticky a = false → fcov E a = false → cp a = c a) ∧
    (∀ a, covers E.sticky a = false → WEq (cp a) (c a)) ∧
    (if gUnc g = true then
       (if foG g = true then (∀ a, fScope g a = false → c' a = cp a) ∧ (∀ a, WEq (c' a) (cp a))
        else (∀ a, covers (targets g) a = false → c' a = cp a) ∧
          (∀ a, keepG g a = true → XEq (c' a) (cp a)))
     else ∃ g', GRes g g' ∧ c' = cstepG U cp g')

/-- What one instruction's concrete steps order (A3 Phase 2.3, iorder and simul):
its items (`items`: the replacements of one target as one simultaneous
substitution, every other operation alone) when it applies, its operations
when it is held or has one. -/
def itemsI (U : List Addr) (g : List Event) : List Event :=
  if g.length ≤ 1 then g else if gUnc g = true then g else items U g

/-- The concrete steps of one instruction (A3 Phase 2.3, iorder): its items in
any order (no textual position or input order fixes one), each as above; the
replacements of one target take effect together, read against the text in
force (simul). -/
def AllowedI (U : List Addr) (E : Eng) (g : List Event) (c c' : St) : Prop :=
  ∃ o : List Event, o.Perm (itemsI U g) ∧ Allowed U E o c c'

/-! ### Units whose lifecycle and title a step keeps -/

theorem eff_text_x (s : St) (e : Event) (a : Addr) (h : wordOp e.op = true) : XEq (effOp s e a) (s a) := by
  unfold effOp
  cases hop : e.op with
  | replaceText o n al => simp only; split <;> simp [XEq]
  | repealText o al => simp only; split <;> simp [XEq]
  | annulText o al => simp only; split <;> simp [XEq]
  | simText rs us =>
    simp only; split
    · exact simEff_x s rs us a
    · exact ⟨rfl, rfl⟩
  | _ => rw [hop] at h; cases h

theorem eff_keep_text (s : St) (e : Event) (a : Addr) (h : isPre e.target a = false ∨ wordOp e.op = true) :
    XEq (effOp s e a) (s a) := by
  rcases h with h | h
  · rw [frame s e a h]; exact ⟨rfl, rfl⟩
  · exact eff_text_x s e a h

theorem applyAll_xk (U : List Addr) (a : Addr) : ∀ (g : List Event) (s s' : St), applyAll U s g = some s' →
    (∀ e ∈ g, ∀ s0 : St, XEq (effOp s0 e a) (s0 a)) → XEq (s' a) (s a)
  | [], s, s', h, _ => by simp [applyAll] at h; subst h; exact ⟨rfl, rfl⟩
  | e :: es, s, s', h, hg => by
    simp only [applyAll] at h
    split at h
    · cases h
    · exact XEq_trans (applyAll_xk U a es _ s' h (fun e' he' => hg e' (List.mem_cons_of_mem _ he')))
        (hg e List.mem_cons_self s)

theorem cstepG_xk (U : List Addr) (s : St) (g : List Event) (a : Addr)
    (hg : ∀ e ∈ g, ∀ s0 : St, XEq (effOp s0 e a) (s0 a)) : XEq (cstepG U s g a) (s a) := by
  unfold cstepG
  cases h : applyAll U s g with
  | none => exact ⟨rfl, rfl⟩
  | some s' => exact applyAll_xk U a g s s' h hg

theorem wordOp_res {e e' : Event} (h : evRes e e') : wordOp e'.op = wordOp e.op := by
  rcases opRes_cases h.1 with h1 | ⟨l, p, q, h1, h2, _⟩ | ⟨l, an, p, q, h1, h2, _⟩
  · rw [h1]
  · rw [h1, h2]; rfl
  · rw [h1, h2]; rfl

theorem GRes_mem : ∀ (g g' : List Event), GRes g g' → ∀ e' ∈ g', ∃ e ∈ g, evRes e e'
  | [], [], _, _, h => by cases h
  | [], _ :: _, h, _, _ => by cases h
  | _ :: _, [], h, _, _ => by cases h
  | e :: es, x :: xs, h, e', he' => by
    obtain ⟨h1, h2⟩ := h
    simp only [List.mem_cons] at he'
    rcases he' with rfl | he'
    · exact ⟨e, List.mem_cons_self, h1⟩
    · obtain ⟨e0, h0, h3⟩ := GRes_mem es xs h2 e' he'
      exact ⟨e0, List.mem_cons_of_mem _ h0, h3⟩

/-- A refused group whose refusal keeps `a` (an occurrence refusal of text
operations over it): every concrete step it stands for keeps `a`'s
lifecycle and title. -/
theorem refKeep_x (U : List Addr) (cp : St) (g g' : List Event) (hg : GRes g g') (r : Refusal) (a : Addr)
    (hk : refKeep g r a = true) : XEq (cstepG U cp g' a) (cp a) := by
  apply cstepG_xk
  intro e' he' s0
  obtain ⟨e, he, hr⟩ := GRes_mem g g' hg e' he'
  simp only [refKeep, Bool.and_eq_true, List.all_eq_true] at hk
  have := hk.2 e he
  apply eff_keep_text
  rw [(evRes_fields hr).1, wordOp_res hr]
  simpa [Bool.or_eq_true, Bool.not_eq_true'] using this

theorem keepG_none (g : List Event) (a : Addr) (h : g.any (fun e => e.eff.isNone) = true) : keepG g a = false := by
  simp only [List.any_eq_true] at h
  obtain ⟨e, he, hn⟩ := h
  have : g.all (fun e => e.eff.isSome) = false := by
    cases hx : g.all (fun e => e.eff.isSome) with
    | false => rfl
    | true =>
      have := List.all_eq_true.1 hx e he
      cases h2 : e.eff with
      | none => rw [h2] at this; cases this
      | some _ => rw [h2] at hn; cases hn
  simp [keepG, this]

theorem keepG_dated (g : List Event) (a : Addr) (h : keepG g a = true) : g.any (fun e => e.eff.isNone) = false := by
  cases hx : g.any (fun e => e.eff.isNone) with
  | false => rfl
  | true => rw [keepG_none g a hx] at h; cases h

theorem R_perturb (E : Eng) (c cp : St) (hR : R E c) (hX : RX E c) (hI : Inv E) (hW : RW E c) (hIW : InvW E)
    (hp : ∀ a, covers E.sticky a = false → fcov E a = false → cp a = c a)
    (hpw : ∀ a, covers E.sticky a = false → WEq (cp a) (c a)) : R E cp ∧ RX E cp ∧ RW E cp := by
  refine ⟨fun a ha => ?_, fun a ha => ?_, fun a ha => ?_⟩
  · cases hs : covers E.sticky a with
    | true => rw [(hI a hs).1] at ha; cases ha
    | false =>
      cases hf : fcov E a with
      | true => rw [(hIW.2 a hf).1] at ha; cases ha
      | false => rw [hp a hs hf]; exact hR a ha
  · cases hs : covers E.sticky a with
    | true => rw [(hI a hs).2] at ha; cases ha
    | false =>
      cases hf : fcov E a with
      | true => rw [(hIW.2 a hf).2] at ha; cases ha
      | false => rw [hp a hs hf]; exact hX a ha
  · cases hs : covers E.sticky a with
    | true => rw [hIW.1 a hs] at ha; cases ha
    | false => exact WEq_trans (hpw a hs) (hW a ha)

/-! ### Unresolved commencement: the engine's marking -/

theorem markF_v (E : Eng) g d a : ((markF E g d).u a).v = (E.u a).v := by
  simp only [markF]; cases fScope g a <;> rfl

theorem markF_det (E : Eng) g d a : ((markF E g d).u a).det = ((E.u a).det && !fScope g a) := by
  simp only [markF]; cases fScope g a <;> simp

theorem markF_ex (E : Eng) g d a : ((markF E g d).u a).ex = ((E.u a).ex && !fScope g a) := by
  simp only [markF]; cases fScope g a <;> simp

theorem markF_wd (E : Eng) g d a : ((markF E g d).u a).wd = (E.u a).wd := by
  simp only [markF]; cases fScope g a <;> rfl

theorem markF_sticky (E : Eng) g d : (markF E g d).sticky = E.sticky := rfl
theorem markF_applied (E : Eng) g d : (markF E g d).applied = E.applied := rfl

theorem markF_out (E : Eng) g d a (h : fScope g a = false) : (markF E g d).u a = E.u a := by
  simp [markF, h]

theorem markF_fcov (E : Eng) g d a : fcov (markF E g d) a = (fcov E a || fScope g a) := by
  simp [markF, fcov, fScope, List.any_append, List.any_map, Function.comp_def]

theorem markF_sound (E : Eng) (c c' : St) g d (hR : R E c) (hX : RX E c) (hI : Inv E) (hW : RW E c)
    (hIW : InvW E) (hc : ∀ a, fScope g a = false → c' a = c a) (hw : ∀ a, WEq (c' a) (c a)) :
    R (markF E g d) c' ∧ RX (markF E g d) c' ∧ Inv (markF E g d) ∧ RW (markF E g d) c' ∧ InvW (markF E g d) := by
  refine ⟨fun a ha => ?_, fun a ha => ?_, fun a ha => ?_, fun a ha => ?_, fun a ha => ?_, fun a ha => ?_⟩
  · rw [markF_det] at ha; simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [markF_v, hc a ha.2]; exact hR a ha.1
  · rw [markF_ex] at ha; simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [markF_v, hc a ha.2]; exact hX a ha.1
  · rw [markF_sticky] at ha; rw [markF_det, markF_ex]; simp [(hI a ha).1, (hI a ha).2]
  · rw [markF_wd] at ha; rw [markF_v]; exact WEq_trans (hw a) (hW a ha)
  · rw [markF_sticky] at ha; rw [markF_wd]; exact hIW.1 a ha
  · rw [markF_fcov] at ha; rw [markF_det, markF_ex]
    simp only [Bool.or_eq_true] at ha
    rcases ha with h | h
    · simp [(hIW.2 a h).1, (hIW.2 a h).2]
    · simp [h]

theorem estepG_sound (U : List Addr) d (E : Eng) (g : List Event) (c c' : St) (hR : R E c) (hX : RX E c)
    (hI : Inv E) (hW : RW E c) (hIW : InvW E) (hA : Allowed U E g c c') :
    R (estepG U d E g) c' ∧ RX (estepG U d E g) c' ∧ Inv (estepG U d E g) ∧
      RW (estepG U d E g) c' ∧ InvW (estepG U d E g) := by
  obtain ⟨cp, hcp, hcw, hstep⟩ := hA
  obtain ⟨hRp, hXp, hWp⟩ := R_perturb E c cp hR hX hI hW hIW hcp hcw
  unfold estepG
  cases hu : gUnc g with
  | true =>
    rw [hu] at hstep
    simp only [ite_true] at hstep
    simp only [ite_true]
    cases hf : foG g with
    | true =>
      rw [hf] at hstep; simp only [ite_true] at hstep
      obtain ⟨hout, hw⟩ := hstep
      simp only [ite_true]
      exact markF_sound E cp c' g d hRp hXp hI hWp hIW hout hw
    | false =>
      rw [hf] at hstep; simp only [Bool.false_eq_true, ite_false] at hstep
      simp only [Bool.false_eq_true, ite_false]
      obtain ⟨hout, hkp⟩ := hstep
      obtain ⟨hR1, hX1⟩ := markK_R E cp c' (targets g) (keepG g) (heldBlk g) d hRp hXp hout
        (fun a _ hk => hkp a hk)
      have hI1 := markK_Inv E (targets g) (keepG g) (heldBlk g) d hI
      obtain ⟨hW1, hIW1⟩ := markK_W E cp c' (targets g) (keepG g) (heldBlk g) d hWp hIW hout
      split
      · rename_i hn
        refine ⟨hR1, hX1, ?_, hW1, ?_, hIW1.2⟩
        · intro a ha
          simp only [covers_append, markK_sticky, Bool.or_eq_true] at ha
          show ((markK E (targets g) (keepG g) (heldBlk g) d).u a).det = false ∧
            ((markK E (targets g) (keepG g) (heldBlk g) d).u a).ex = false
          rw [markK_det, markK_ex]
          rcases ha with h1 | h1
          · split <;> simp [(hI a h1).1, (hI a h1).2, h1]
          · simp [h1, keepG_none g a hn]
        · intro a ha
          simp only [covers_append, markK_sticky, Bool.or_eq_true] at ha
          show ((markK E (targets g) (keepG g) (heldBlk g) d).u a).wd = false
          rw [markK_wd]
          rcases ha with h1 | h1
          · simp [hIW.1 a h1]
          · simp [h1]
      · exact ⟨hR1, hX1, hI1, hW1, hIW1⟩
  | false =>
    rw [hu] at hstep
    simp only [Bool.false_eq_true, ite_false] at hstep
    simp only [Bool.false_eq_true, ite_false]
    obtain ⟨g', hg', hc'⟩ := hstep
    subst hc'
    have hfr : ∀ a, covers (targets g) a = false → cstepG U cp g' a = cp a := fun a ha =>
      cstepG_frame U cp g' a (by rw [targets_res g g' hg']; exact ha)
    cases ht : tryG U d E g with
    | ok E' =>
      obtain ⟨c', h1, h2, h3, h4, _, h6, h7, _⟩ := tryG_ok U d g g' E E' cp hg' hRp hXp hI hWp hIW ht
      simp only
      refine ⟨?_, ?_, h4, ?_, ?_, h7.2⟩
      · unfold cstepG; rw [h1]; exact h2
      · unfold cstepG; rw [h1]; exact h3
      · unfold cstepG; rw [h1]; exact h6
      · exact h7.1
    | refused ev r =>
      obtain ⟨h1, h2⟩ := markK_R E cp _ (targets g) (refKeep g r) [.refused ev r] d hRp hXp hfr
        (fun a _ hk => refKeep_x U cp g g' hg' r a hk)
      obtain ⟨h3, h4⟩ := markK_W E cp _ (targets g) (refKeep g r) [.refused ev r] d hWp hIW hfr
      exact ⟨h1, h2, markK_Inv E _ _ _ d hI, h3, h4⟩
    | input ev =>
      obtain ⟨h1, h2⟩ := markU_R E cp _ _ _ d hRp hXp hfr
      obtain ⟨h3, h4⟩ := markU_W E cp _ _ _ d hWp hIW hfr
      exact ⟨h1, h2, markU_Inv E _ _ d hI, h3, h4⟩

inductive Steps (U : List Addr) (d : Nat) : Eng → List (List Event) → St → St → Prop
  | nil (E : Eng) (c : St) : Steps U d E [] c c
  | cons (E : Eng) (g : List Event) (gs : List (List Event)) (c c1 c2 : St) :
      AllowedI U E g c c1 → Steps U d (stepN U d E g) gs c1 c2 → Steps U d E (g :: gs) c c2

/-! ### The admissible orders of a block (A3 Phase 2.3) -/

theorem insAll_perm {α : Type} (x : α) : ∀ (l p : List α), p ∈ insAll x l → p.Perm (x :: l)
  | [], p, h => by simp only [insAll, List.mem_singleton] at h; subst h; exact List.Perm.refl _
  | y :: ys, p, h => by
    simp only [insAll, List.mem_cons, List.mem_map] at h
    rcases h with rfl | ⟨q, hq, rfl⟩
    · exact List.Perm.refl _
    · exact ((insAll_perm x ys q hq).cons y).trans (List.Perm.swap x y ys)

theorem insAll_mem {α : Type} (x : α) : ∀ (l1 l2 : List α), l1 ++ x :: l2 ∈ insAll x (l1 ++ l2)
  | [], l2 => by cases l2 <;> simp [insAll]
  | y :: ys, l2 => by
    simp only [List.cons_append, insAll, List.mem_cons, List.mem_map]
    exact Or.inr ⟨_, insAll_mem x ys l2, rfl⟩

/-- `perms` lists exactly the orders of a list. -/
theorem perms_perm {α : Type} : ∀ (l p : List α), p ∈ perms l → p.Perm l
  | [], p, h => by simp only [perms, List.mem_singleton] at h; subst h; exact List.Perm.refl _
  | x :: xs, p, h => by
    simp only [perms, List.mem_flatMap] at h
    obtain ⟨q, hq, hp⟩ := h
    exact (insAll_perm x q p hp).trans ((perms_perm xs q hq).cons x)

theorem perms_complete {α : Type} : ∀ (l p : List α), p.Perm l → p ∈ perms l
  | [], p, h => by rw [h.eq_nil]; simp [perms]
  | x :: xs, p, h => by
    obtain ⟨l1, l2, rfl⟩ := List.append_of_mem (h.mem_iff.2 List.mem_cons_self)
    have h' : (l1 ++ l2).Perm xs := (List.perm_middle.symm.trans h).cons_inv
    simp only [perms, List.mem_flatMap]
    exact ⟨l1 ++ l2, perms_complete xs _ h', insAll_mem x l1 l2⟩

theorem perms_mem {α : Type} (l p : List α) : p ∈ perms l ↔ p.Perm l :=
  ⟨perms_perm l p, perms_complete l p⟩

/-- **Admissible orders, exactly**: an order of the block is admissible iff it
is a permutation of the block's groups that respects every stated precedence,
or, when no permutation respects them all, any permutation. -/
theorem adm_exact (b o : List (List Event)) :
    o ∈ adm b ↔ o.Perm b ∧ (resp o = true ∨ ∀ o' ∈ perms b, resp o' = false) := by
  unfold adm
  split
  · rename_i he
    rw [perms_mem]
    simp only [List.isEmpty_iff, List.filter_eq_nil_iff, Bool.not_eq_true] at he
    exact ⟨fun h => ⟨h, Or.inr he⟩, fun h => h.1⟩
  · rename_i he
    rw [List.mem_filter, perms_mem]
    constructor
    · exact fun h => ⟨h.1, Or.inl h.2⟩
    · intro ⟨hp, hr⟩
      refine ⟨hp, ?_⟩
      rcases hr with hr | hr
      · exact hr
      · exfalso; apply he
        simp only [List.isEmpty_iff, List.filter_eq_nil_iff, Bool.not_eq_true]
        exact hr

theorem adm_perm (b o : List (List Event)) (h : o ∈ adm b) : o.Perm b := ((adm_exact b o).1 h).1

/-- **Precedence**: when some order respects every stated precedence, every
admissible order does (a dropped precedence would admit more orders). -/
theorem adm_resp (b : List (List Event)) (h : ∃ o ∈ perms b, resp o = true) :
    ∀ o ∈ adm b, resp o = true := by
  intro o ho
  rcases ((adm_exact b o).1 ho).2 with hr | hr
  · exact hr
  · obtain ⟨o', ho', hr'⟩ := h; rw [hr o' ho'] at hr'; cases hr'

theorem adm_ne (b : List (List Event)) : adm b ≠ [] := by
  intro h
  have : b ∈ adm b := by
    rw [adm_exact]
    refine ⟨List.Perm.refl _, ?_⟩
    by_cases hb : resp b = true
    · exact Or.inl hb
    · by_cases hx : ∃ o' ∈ perms b, resp o' = true
      · obtain ⟨o', ho', hr⟩ := hx
        have := (adm_exact b o').2 ⟨perms_perm b o' ho', Or.inl hr⟩
        rw [h] at this; cases this
      · exact Or.inr (fun o' ho' => by simpa using fun h' => hx ⟨o', ho', h'⟩)
  rw [h] at this; cases this

theorem pick_perm {α : Type} (p : α → Bool) : ∀ (l : List α) (q : α × List α), pick p l = some q →
    l.Perm (q.1 :: q.2)
  | [], q, h => by simp [pick] at h
  | x :: xs, q, h => by
    simp only [pick] at h
    split at h
    · cases h; exact List.Perm.refl _
    · cases hq : pick p xs with
      | none => rw [hq] at h; cases h
      | some q' =>
        rw [hq] at h; cases h
        exact ((pick_perm p xs q' hq).cons x).trans (List.Perm.swap q'.1 x q'.2)

theorem topo_perm : ∀ (n : Nat) (l : List (List Event)), (topo n l).Perm l
  | 0, l => List.Perm.refl _
  | n + 1, l => by
    simp only [topo]
    split
    · rename_i q hq
      exact ((topo_perm n q.2).cons q.1).trans (pick_perm _ l q hq).symm
    · exact List.Perm.refl _

/-- The order the engine applies is admissible. -/
theorem canon_mem (b : List (List Event)) : canon b ∈ adm b := by
  unfold canon
  split
  · rename_i hr
    exact (adm_exact b _).2 ⟨topo_perm _ b, Or.inl hr⟩
  · cases h : adm b with
    | nil => exact absurd h (adm_ne b)
    | cons o os => simp

theorem canon_perm (b : List (List Event)) : (canon b).Perm b := adm_perm b _ (canon_mem b)

/-- A concrete run the engine's run stands for: allowed steps, block by block,
the groups of each block in any admissible order (A3 Phase 2.3: the order key
does not fix the order of one day's instructions). -/
inductive Completes (U : List Addr) : Eng → List (List (List Event)) → St → St → Prop
  | nil (E : Eng) (c : St) : Completes U E [] c c
  | cons (E : Eng) (b : List (List Event)) (bs : List (List (List Event))) (o : List (List Event)) (c c1 c2 : St) :
      o ∈ adm b → Steps U (bDate b) E o c c1 → Completes U (stepBlock U E b) bs c1 c2 →
      Completes U E (b :: bs) c c2

/-! ### The consensus of the admissible orders -/

theorem mergeU_v (rs : List Eng) (C : Eng) c d (a : Addr) : ((mergeU rs C c d).u a).v = (C.u a).v := by
  simp only [mergeU]; split <;> rfl

theorem mergeU_sticky (rs : List Eng) (C : Eng) c d : (mergeU rs C c d).sticky = C.sticky := rfl
theorem mergeU_fsticky (rs : List Eng) (C : Eng) c d : (mergeU rs C c d).fsticky = C.fsticky := rfl
theorem mergeU_applied (rs : List Eng) (C : Eng) c d : (mergeU rs C c d).applied = C.applied := rfl
theorem mergeU_fcov (rs : List Eng) (C : Eng) c d a : fcov (mergeU rs C c d) a = fcov C a := rfl

theorem sameAU_eq {r x : AU} (h : sameAU r x = true) : r.det = x.det ∧ r.ex = x.ex ∧ r.wd = x.wd ∧ r.v = x.v := by
  simp only [sameAU, Bool.and_eq_true, beq_iff_eq] at h
  exact ⟨h.1.1.1, h.1.1.2, h.1.2, h.2⟩

theorem mergeU_det (rs : List Eng) (C : Eng) c d (a : Addr) :
    ((mergeU rs C c d).u a).det = ((C.u a).det && !rs.any (fun r => disD (r.u a) (C.u a))) := by
  simp only [mergeU]
  split
  · rfl
  · rename_i h
    simp only [List.any_eq_true, Bool.not_eq_true', not_exists, not_and, Bool.not_eq_false] at h
    have : rs.any (fun r => disD (r.u a) (C.u a)) = false := by
      rw [List.any_eq_false]
      intro r hr
      obtain ⟨h1, -, -, h4⟩ := sameAU_eq (h r hr)
      simp [disD, h1, h4]
    simp [this]

theorem mergeU_ex (rs : List Eng) (C : Eng) c d (a : Addr) :
    ((mergeU rs C c d).u a).ex = ((C.u a).ex && !rs.any (fun r => disX (r.u a) (C.u a))) := by
  simp only [mergeU]
  split
  · rfl
  · rename_i h
    simp only [List.any_eq_true, Bool.not_eq_true', not_exists, not_and, Bool.not_eq_false] at h
    have : rs.any (fun r => disX (r.u a) (C.u a)) = false := by
      rw [List.any_eq_false]
      intro r hr
      obtain ⟨-, h2, -, h4⟩ := sameAU_eq (h r hr)
      simp [disX, h2, h4]
    simp [this]

theorem mergeU_wd (rs : List Eng) (C : Eng) c d (a : Addr) :
    ((mergeU rs C c d).u a).wd = ((C.u a).wd && !rs.any (fun r => disW (r.u a) (C.u a))) := by
  simp only [mergeU]
  split
  · rfl
  · rename_i h
    simp only [List.any_eq_true, Bool.not_eq_true', not_exists, not_and, Bool.not_eq_false] at h
    have : rs.any (fun r => disW (r.u a) (C.u a)) = false := by
      rw [List.any_eq_false]
      intro r hr
      obtain ⟨-, -, h3, h4⟩ := sameAU_eq (h r hr)
      simp [disW, h3, h4]
    simp [this]

theorem mergeU_hist (rs : List Eng) (C : Eng) c d (a : Addr) : ((mergeU rs C c d).u a).hist = (C.u a).hist := by
  simp only [mergeU]; split <;> rfl

/-- The consensus keeps soundness: if one of the runs relates to a concrete
state, so does the merge (it keeps only what every run determines the same). -/
theorem mergeU_sound (rs : List Eng) (C : Eng) c d (c1 : St) (r : Eng) (hr : r ∈ rs) (hR : R r c1)
    (hX : RX r c1) (hW : RW r c1) (hI : Inv C) (hIW : InvW C) :
    R (mergeU rs C c d) c1 ∧ RX (mergeU rs C c d) c1 ∧ Inv (mergeU rs C c d) ∧
      RW (mergeU rs C c d) c1 ∧ InvW (mergeU rs C c d) := by
  refine ⟨fun a ha => ?_, fun a ha => ?_, fun a ha => ?_, fun a ha => ?_, fun a ha => ?_, fun a ha => ?_⟩
  · rw [mergeU_det] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false] at ha
    have hd := ha.2 r hr
    simp only [disD, ha.1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at hd
    rw [mergeU_v, ← hd.2]; exact hR a hd.1
  · rw [mergeU_ex] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false] at ha
    have hd := ha.2 r hr
    simp only [disX, ha.1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at hd
    rw [mergeU_v]
    have h := hX a hd.1
    exact ⟨h.1.trans hd.2.1, h.2.trans hd.2.2⟩
  · rw [mergeU_sticky] at ha
    rw [mergeU_det, mergeU_ex, (hI a ha).1, (hI a ha).2]; simp
  · rw [mergeU_wd] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false] at ha
    have hd := ha.2 r hr
    simp only [disW, ha.1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at hd
    rw [mergeU_v]
    have h := hW a hd.1
    exact ⟨h.1.trans hd.2.1, h.2.1.trans hd.2.2.1, h.2.2.trans hd.2.2.2⟩
  · rw [mergeU_sticky] at ha
    rw [mergeU_wd, hIW.1 a ha]; simp
  · rw [mergeU_fcov] at ha
    rw [mergeU_det, mergeU_ex, (hIW.2 a ha).1, (hIW.2 a ha).2]; simp

theorem norm_u (U : List Addr) (E : Eng) (a : Addr) : (norm U E).u a = E.u a := by
  simp only [norm]
  split
  · rename_i p hp
    have hm := List.mem_of_find?_eq_some hp
    have hk := List.find?_some hp
    simp only [List.mem_map] at hm
    obtain ⟨a', _, rfl⟩ := hm
    simp at hk; subst hk; rfl
  · rfl

theorem norm_sticky (U : List Addr) (E : Eng) : (norm U E).sticky = E.sticky := rfl
theorem norm_applied (U : List Addr) (E : Eng) : (norm U E).applied = E.applied := rfl

theorem norm_R (U : List Addr) (E : Eng) (c : St) : R (norm U E) c ↔ R E c := by
  simp only [R, norm_u]

theorem norm_RX (U : List Addr) (E : Eng) (c : St) : RX (norm U E) c ↔ RX E c := by
  simp only [RX, norm_u]

theorem norm_Inv (U : List Addr) (E : Eng) : Inv (norm U E) ↔ Inv E := by
  simp only [Inv, norm_u, norm_sticky]

theorem norm_fsticky (U : List Addr) (E : Eng) : (norm U E).fsticky = E.fsticky := rfl

theorem norm_fcov (U : List Addr) (E : Eng) a : fcov (norm U E) a = fcov E a := rfl

theorem norm_RW (U : List Addr) (E : Eng) (c : St) : RW (norm U E) c ↔ RW E c := by
  simp only [RW, norm_u]

theorem norm_InvW (U : List Addr) (E : Eng) : InvW (norm U E) ↔ InvW E := by
  simp only [InvW, norm_u, norm_sticky, norm_fcov]

/-! ### The orders of one instruction's operations (A3 Phase 2.3, iorder)

`estepI` applies an instruction's operations in the canonical order and keeps
a unit determined only when every order of them agrees (`mergeI`); a concrete
step (`AllowedI`) applies them in any order. Permutation invariance of the
group predicates, the canonical order, the consensus and its soundness. -/

theorem iany_perm {α : Type} {l l' : List α} (h : l.Perm l') (p : α → Bool) : l.any p = l'.any p := by
  rw [Bool.eq_iff_iff]; simp only [List.any_eq_true]
  exact ⟨fun ⟨x, hx, hp⟩ => ⟨x, h.mem_iff.1 hx, hp⟩, fun ⟨x, hx, hp⟩ => ⟨x, h.mem_iff.2 hx, hp⟩⟩

theorem iall_perm {α : Type} {l l' : List α} (h : l.Perm l') (p : α → Bool) : l.all p = l'.all p := by
  rw [Bool.eq_iff_iff]; simp only [List.all_eq_true]
  exact ⟨fun hx x hm => hx x (h.mem_iff.2 hm), fun hx x hm => hx x (h.mem_iff.1 hm)⟩

theorem icov_perm {g g' : List Event} (h : g.Perm g') (a : Addr) :
    covers (targets g) a = covers (targets g') a := iany_perm (h.map _) _

theorem gUnc_perm {g g' : List Event} (h : g.Perm g') : gUnc g = gUnc g' := iany_perm h _

theorem foG_perm {g g' : List Event} (h : g.Perm g') : foG g = foG g' := by
  have he : g.isEmpty = g'.isEmpty := by
    have hl := h.length_eq
    cases g <;> cases g' <;> simp_all
  simp only [foG, he, iall_perm h]

theorem fScope_perm {g g' : List Event} (h : g.Perm g') (a : Addr) : fScope g a = fScope g' a :=
  iany_perm h _

theorem keepG_perm {g g' : List Event} (h : g.Perm g') (a : Addr) : keepG g a = keepG g' a := by
  simp only [keepG]; rw [iall_perm h, iall_perm h]

/-- An uncertain group's concrete steps do not depend on its order. -/
theorem Allowed_perm (U : List Addr) (E : Eng) {g g' : List Event} (c c' : St) (hu : gUnc g = true)
    (h : g.Perm g') (hA : Allowed U E g c c') : Allowed U E g' c c' := by
  obtain ⟨cp, h1, h2, h3⟩ := hA
  refine ⟨cp, h1, h2, ?_⟩
  have hu' : gUnc g' = true := by rw [← gUnc_perm h]; exact hu
  rw [hu] at h3; rw [hu', ← foG_perm h]
  simp only [ite_true] at h3 ⊢
  cases hf : foG g with
  | true =>
    simp only [hf, ite_true] at h3 ⊢
    exact ⟨fun a ha => h3.1 a (by rw [fScope_perm h]; exact ha), h3.2⟩
  | false =>
    simp only [hf, Bool.false_eq_true, ite_false] at h3 ⊢
    exact ⟨fun a ha => h3.1 a (by rw [icov_perm h]; exact ha),
      fun a ha => h3.2 a (by rw [keepG_perm h]; exact ha)⟩

theorem glueStep_flat (e : Event) (bs : List (List Event)) : (glueStep e bs).flatten = e :: bs.flatten := by
  unfold glueStep
  split
  · split <;> simp
  · simp

theorem glue_flat : ∀ g : List Event, (glue g).flatten = g
  | [] => rfl
  | e :: es => by
    show (glueStep e (glue es)).flatten = e :: es
    rw [glueStep_flat, glue_flat es]

theorem insB_flat (b : List Event) : ∀ l : List (List Event), ((insB b l).flatten).Perm (b ++ l.flatten)
  | [] => by simp [insB]
  | x :: xs => by
    simp only [insB]
    split
    · simp only [List.flatten_cons]; exact List.Perm.refl _
    · simp only [List.flatten_cons]
      have h2 : (x ++ (b ++ xs.flatten)).Perm (b ++ (x ++ xs.flatten)) := by
        rw [← List.append_assoc, ← List.append_assoc]
        exact List.perm_append_comm.append_right _
      exact ((insB_flat b xs).append_left x).trans h2

theorem sortB_flat : ∀ l : List (List Event), ((sortB l).flatten).Perm l.flatten
  | [] => List.Perm.refl _
  | b :: bs => by
    simp only [sortB, List.flatten_cons]
    exact (insB_flat b (sortB bs)).trans ((sortB_flat bs).append_left b)

/-- The canonical order is an order of the instruction's operations. -/
theorem icanon_perm (g : List Event) : (icanon g).Perm g := by
  have h := sortB_flat (glue g)
  rw [glue_flat] at h
  exact h

theorem icanon_mem (g : List Event) : icanon g ∈ perms g := (perms_mem g _).2 (icanon_perm g)

theorem perm_short {o g : List Event} (h : o.Perm g) (hl : g.length ≤ 1) : o = g := by
  rcases g with _ | ⟨x, _ | ⟨y, ys⟩⟩
  · exact List.Perm.eq_nil h
  · exact List.perm_singleton.1 h
  · simp at hl

theorem mergeI_v (rs : List Eng) (C : Eng) n d (a : Addr) : ((mergeI rs C n d).u a).v = (C.u a).v := by
  simp only [mergeI]; split <;> rfl

theorem mergeI_sticky (rs : List Eng) (C : Eng) n d : (mergeI rs C n d).sticky = C.sticky := rfl
theorem mergeI_fsticky (rs : List Eng) (C : Eng) n d : (mergeI rs C n d).fsticky = C.fsticky := rfl
theorem mergeI_applied (rs : List Eng) (C : Eng) n d : (mergeI rs C n d).applied = C.applied := rfl
theorem mergeI_fcov (rs : List Eng) (C : Eng) n d a : fcov (mergeI rs C n d) a = fcov C a := rfl

theorem mergeI_det (rs : List Eng) (C : Eng) n d (a : Addr) :
    ((mergeI rs C n d).u a).det = ((C.u a).det && !rs.any (fun r => disD (r.u a) (C.u a))) := by
  simp only [mergeI]
  split
  · rfl
  · rename_i h
    simp only [List.any_eq_true, Bool.not_eq_true', not_exists, not_and, Bool.not_eq_false] at h
    have : rs.any (fun r => disD (r.u a) (C.u a)) = false := by
      rw [List.any_eq_false]
      intro r hr
      obtain ⟨h1, -, -, h4⟩ := sameAU_eq (h r hr)
      simp [disD, h1, h4]
    simp [this]

theorem mergeI_ex (rs : List Eng) (C : Eng) n d (a : Addr) :
    ((mergeI rs C n d).u a).ex = ((C.u a).ex && !rs.any (fun r => disX (r.u a) (C.u a))) := by
  simp only [mergeI]
  split
  · rfl
  · rename_i h
    simp only [List.any_eq_true, Bool.not_eq_true', not_exists, not_and, Bool.not_eq_false] at h
    have : rs.any (fun r => disX (r.u a) (C.u a)) = false := by
      rw [List.any_eq_false]
      intro r hr
      obtain ⟨-, h2, -, h4⟩ := sameAU_eq (h r hr)
      simp [disX, h2, h4]
    simp [this]

theorem mergeI_wd (rs : List Eng) (C : Eng) n d (a : Addr) :
    ((mergeI rs C n d).u a).wd = ((C.u a).wd && !rs.any (fun r => disW (r.u a) (C.u a))) := by
  simp only [mergeI]
  split
  · rfl
  · rename_i h
    simp only [List.any_eq_true, Bool.not_eq_true', not_exists, not_and, Bool.not_eq_false] at h
    have : rs.any (fun r => disW (r.u a) (C.u a)) = false := by
      rw [List.any_eq_false]
      intro r hr
      obtain ⟨-, -, h3, h4⟩ := sameAU_eq (h r hr)
      simp [disW, h3, h4]
    simp [this]

theorem mergeI_hist (rs : List Eng) (C : Eng) n d (a : Addr) : ((mergeI rs C n d).u a).hist = (C.u a).hist := by
  simp only [mergeI]; split <;> rfl

/-- A unit every order leaves as the canonical one is the canonical one. -/
theorem mergeI_same (rs : List Eng) (C : Eng) n d (a : Addr) (h : ∀ r ∈ rs, r.u a = C.u a) :
    (mergeI rs C n d).u a = C.u a := by
  have hn : rs.any (fun r => !sameAU (r.u a) (C.u a)) = false := by
    rw [List.any_eq_false]; intro r hr; rw [h r hr]; simp [sameAU]
  simp only [mergeI, hn, Bool.false_eq_true, ite_false]

theorem mergeI_det_iff (rs : List Eng) (C : Eng) n d (a : Addr) :
    ((mergeI rs C n d).u a).det = true ↔
      (C.u a).det = true ∧ ∀ r ∈ rs, (r.u a).det = true ∧ (r.u a).v = (C.u a).v := by
  rw [mergeI_det]
  simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false]
  constructor
  · intro ⟨h1, h2⟩
    refine ⟨h1, fun r hr => ?_⟩
    have := h2 r hr
    simp only [disD, h1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true,
      beq_iff_eq] at this
    exact this
  · intro ⟨h1, h2⟩
    refine ⟨h1, fun r hr => ?_⟩
    obtain ⟨h3, h4⟩ := h2 r hr
    simp [disD, h1, h3, h4]

theorem mergeI_ex_iff (rs : List Eng) (C : Eng) n d (a : Addr) :
    ((mergeI rs C n d).u a).ex = true ↔
      (C.u a).ex = true ∧ ∀ r ∈ rs, (r.u a).ex = true ∧ XEq (r.u a).v (C.u a).v := by
  rw [mergeI_ex]
  simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false]
  constructor
  · intro ⟨h1, h2⟩
    refine ⟨h1, fun r hr => ?_⟩
    have := h2 r hr
    simp only [disX, h1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true,
      beq_iff_eq, and_assoc] at this
    exact ⟨this.1, this.2.1, this.2.2⟩
  · intro ⟨h1, h2⟩
    refine ⟨h1, fun r hr => ?_⟩
    obtain ⟨h3, h4, h5⟩ := h2 r hr
    simp [disX, h1, h3, h4, h5]

/-- The consensus keeps soundness (as `mergeU_sound`). -/
theorem mergeI_sound (rs : List Eng) (C : Eng) n d (c1 : St) (r : Eng) (hr : r ∈ rs) (hR : R r c1)
    (hX : RX r c1) (hW : RW r c1) (hI : Inv C) (hIW : InvW C) :
    R (mergeI rs C n d) c1 ∧ RX (mergeI rs C n d) c1 ∧ Inv (mergeI rs C n d) ∧
      RW (mergeI rs C n d) c1 ∧ InvW (mergeI rs C n d) := by
  refine ⟨fun a ha => ?_, fun a ha => ?_, fun a ha => ?_, fun a ha => ?_, fun a ha => ?_, fun a ha => ?_⟩
  · rw [mergeI_det] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false] at ha
    have hd := ha.2 r hr
    simp only [disD, ha.1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at hd
    rw [mergeI_v, ← hd.2]; exact hR a hd.1
  · rw [mergeI_ex] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false] at ha
    have hd := ha.2 r hr
    simp only [disX, ha.1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at hd
    rw [mergeI_v]
    have h := hX a hd.1
    exact ⟨h.1.trans hd.2.1, h.2.trans hd.2.2⟩
  · rw [mergeI_sticky] at ha
    rw [mergeI_det, mergeI_ex, (hI a ha).1, (hI a ha).2]; simp
  · rw [mergeI_wd] at ha
    simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false] at ha
    have hd := ha.2 r hr
    simp only [disW, ha.1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at hd
    rw [mergeI_v]
    have h := hW a hd.1
    exact ⟨h.1.trans hd.2.1, h.2.1.trans hd.2.2.1, h.2.2.trans hd.2.2.2⟩
  · rw [mergeI_sticky] at ha
    rw [mergeI_wd, hIW.1 a ha]; simp
  · rw [mergeI_fcov] at ha
    rw [mergeI_det, mergeI_ex, (hIW.2 a ha).1, (hIW.2 a ha).2]; simp

theorem estepI_short (U : List Addr) d (E : Eng) (g : List Event) (hl : g.length ≤ 1) :
    estepI U d E g = estepG U d E g := by
  unfold estepI; rw [if_pos hl]

theorem estepI_held (U : List Addr) d (E : Eng) (g : List Event) (hl : ¬ g.length ≤ 1) (hu : gUnc g = true) :
    estepI U d E g = estepG U d E (icanon g) := by
  unfold estepI; rw [if_neg hl, if_pos hu]

theorem estepI_big (U : List Addr) d (E : Eng) (g : List Event) (hl : ¬ g.length ≤ 1) (hu : gUnc g = false)
    (hb : iBig U (items U g) = true) :
    estepI U d E g = markU E (targets (items U g)) [.refused (gId (icanon (items U g))) .order] d := by
  unfold estepI; rw [if_neg hl, if_neg (by simp [hu]), if_pos hb]

theorem estepI_merge (U : List Addr) d (E : Eng) (g : List Event) (hl : ¬ g.length ≤ 1) (hu : gUnc g = false)
    (hb : iBig U (items U g) = false) :
    estepI U d E g = mergeI ((perms (items U g)).map (estepG U d E))
      (fixA E (icanon g) (estepG U d E (icanon (items U g)))) (gId (icanon (items U g))) d := by
  unfold estepI; rw [if_neg hl, if_neg (by simp [hu]), if_neg (by simp [hb])]

theorem fixA_u (E : Eng) (g : List Event) (C : Eng) : (fixA E g C).u = C.u := rfl

theorem allowed_exists (U : List Addr) (E : Eng) (g : List Event) (c : St) : ∃ c', Allowed U E g c c' := by
  cases hu : gUnc g with
  | true =>
    refine ⟨c, c, fun _ _ _ => rfl, fun _ _ => WEq_refl _, ?_⟩
    cases hf : foG g with
    | true =>
      simp only [hu, hf, ite_true]
      exact ⟨fun _ _ => by trivial, fun _ => WEq_refl _⟩
    | false =>
      simp only [hu, hf, ite_true, Bool.false_eq_true, ite_false]
      exact ⟨fun _ _ => by trivial, fun _ _ => ⟨rfl, rfl⟩⟩
  | false =>
    refine ⟨cstepG U c g, c, fun _ _ _ => rfl, fun _ _ => WEq_refl _, ?_⟩
    simp only [hu, Bool.false_eq_true, ite_false]; exact ⟨g, GRes_refl g, rfl⟩

/-! ### The items of an instruction (A3 Phase 2.3, simul) -/

theorem inSim_perm {g g' : List Event} (h : g.Perm g') : inSim g = inSim g' := by
  funext e; simp only [inSim, atT, (h.filter _).length_eq]

theorem simTs_perm {g g' : List Event} (h : g.Perm g') : simTs g = simTs g' := by
  simp only [simTs, inSim_perm h]
  rw [sortK_eq aK aK_inj ((h.filter _).map _)]

theorem simEv_perm (U : List Addr) {g g' : List Event} (h : g.Perm g') (t : Addr) :
    simEv U g t = simEv U g' t := by
  simp only [simEv, atT]
  rw [sortK_eq rkey rkey_inj ((h.filter _).map _)]

/-- **The items do not depend on the input order**: a simultaneous
substitution's replacements are in canonical order and its other fields are
functions of them. -/
theorem items_perm (U : List Addr) {g g' : List Event} (h : g.Perm g') : (items U g).Perm (items U g') := by
  have e1 : (simTs g).map (simEv U g) = (simTs g').map (simEv U g') := by
    rw [simTs_perm h]; congr 1; funext t; exact simEv_perm U h t
  simp only [items]
  rw [e1, inSim_perm h]
  exact (h.filter _).append_right _

theorem itemsI_perm (U : List Addr) {g g' : List Event} (h : g.Perm g') : (itemsI U g).Perm (itemsI U g') := by
  have hl := h.length_eq
  have hu := gUnc_perm h
  unfold itemsI
  rw [hl, hu]
  split
  · exact h
  · split
    · exact h
    · exact items_perm U h

theorem mem_dedupA {α : Type} [BEq α] [LawfulBEq α] : ∀ (l : List α) (x : α), x ∈ dedupA l ↔ x ∈ l
  | [], x => by simp [dedupA]
  | [y], x => by simp [dedupA]
  | y :: z :: zs, x => by
    simp only [dedupA]
    split
    · rename_i hyz
      have := beq_iff_eq.1 hyz; subst this
      rw [mem_dedupA (y :: zs) x]; simp
    · rw [List.mem_cons, mem_dedupA (z :: zs) x, ← List.mem_cons]

theorem mem_simTs (g : List Event) (t : Addr) : t ∈ simTs g ↔ ∃ e ∈ g, inSim g e = true ∧ e.target = t := by
  simp only [simTs, mem_dedupA, (sortK_perm aK _).mem_iff, List.mem_map, List.mem_filter]
  exact ⟨fun ⟨e, ⟨he, hs⟩, ht⟩ => ⟨e, he, hs, ht⟩, fun ⟨e, he, hs, ht⟩ => ⟨e, ⟨he, hs⟩, ht⟩⟩

/-- The items cover the instruction's targets, no more and no less. -/
theorem items_cov (U : List Addr) (g : List Event) (a : Addr) :
    covers (targets (items U g)) a = covers (targets g) a := by
  rw [Bool.eq_iff_iff]
  simp only [covers, targets, items, List.map_append, List.any_append, Bool.or_eq_true, List.any_map,
    List.any_eq_true, List.mem_filter, Function.comp_def]
  constructor
  · rintro (⟨e, ⟨he, _⟩, h⟩ | ⟨t, ht, h⟩)
    · exact ⟨e, he, h⟩
    · obtain ⟨e, he, _, rfl⟩ := (mem_simTs g t).1 ht
      exact ⟨e, he, h⟩
  · rintro ⟨e, he, h⟩
    cases hs : inSim g e with
    | false => exact Or.inl ⟨e, ⟨he, by simp [hs]⟩, h⟩
    | true => exact Or.inr ⟨e.target, (mem_simTs g _).2 ⟨e, he, hs, rfl⟩, h⟩

/-- An applying instruction's items are certain and dated. -/
theorem items_unc (U : List Addr) (g : List Event) (hu : gUnc g = false) : gUnc (items U g) = false := by
  simp only [gUnc, items, List.any_append, Bool.or_eq_false_iff, List.any_eq_false] at hu ⊢
  refine ⟨fun x hx => hu x (List.mem_filter.1 hx).1, fun x hx => ?_⟩
  obtain ⟨t, _, rfl⟩ := List.mem_map.1 hx
  simp [uncertainE, simEv]

/-- An item of a unit-level type is one of the instruction's operations (a
simultaneous substitution is text-level). -/
theorem items_unit (U : List Addr) (g : List Event) (e : Event) (he : e ∈ items U g) (hu : unitOp e.op = true) :
    e ∈ g := by
  simp only [items, List.mem_append, List.mem_filter, List.mem_map] at he
  rcases he with ⟨he, _⟩ | ⟨t, _, rfl⟩
  · exact he
  · simp [simEv, unitOp] at hu

/-- Every step has a concrete step it stands for (`allowed_exists`, the
items in the order given). -/
theorem allowedI_exists (U : List Addr) (E : Eng) (g : List Event) (c : St) : ∃ c', AllowedI U E g c c' := by
  obtain ⟨c', h⟩ := allowed_exists U E (itemsI U g) c
  exact ⟨c', itemsI U g, List.Perm.refl _, h⟩

/-- **Soundness of one instruction's step** (A3 Phase 2.3, iorder and simul):
whatever order of its items a concrete step applies, the engine's step relates
to it. -/
theorem estepI_sound (U : List Addr) d (E : Eng) (g : List Event) (c c' : St) (hR : R E c) (hX : RX E c)
    (hI : Inv E) (hW : RW E c) (hIW : InvW E) (hA : AllowedI U E g c c') :
    R (estepI U d E g) c' ∧ RX (estepI U d E g) c' ∧ Inv (estepI U d E g) ∧
      RW (estepI U d E g) c' ∧ InvW (estepI U d E g) := by
  obtain ⟨o, ho, hAo⟩ := hA
  by_cases hl : g.length ≤ 1
  · have ho' : o.Perm g := by unfold itemsI at ho; rw [if_pos hl] at ho; exact ho
    rw [estepI_short U d E g hl, ← perm_short ho' hl]
    exact estepG_sound U d E o c c' hR hX hI hW hIW hAo
  cases hu : gUnc g with
  | true =>
    have ho' : o.Perm g := by unfold itemsI at ho; rw [if_neg hl, if_pos hu] at ho; exact ho
    rw [estepI_held U d E g hl hu]
    have hu' : gUnc o = true := by rw [gUnc_perm ho']; exact hu
    exact estepG_sound U d E (icanon g) c c' hR hX hI hW hIW
      (Allowed_perm U E c c' hu' (ho'.trans (icanon_perm g).symm) hAo)
  | false =>
    have ho' : o.Perm (items U g) := by
      unfold itemsI at ho; rw [if_neg hl, if_neg (by simp [hu])] at ho; exact ho
    have hu' : gUnc o = false := by rw [gUnc_perm ho']; exact items_unc U g hu
    cases hb : iBig U (items U g) with
    | true =>
      rw [estepI_big U d E g hl hu hb]
      obtain ⟨cp, hcp, hcw, hstep⟩ := hAo
      obtain ⟨hRp, hXp, hWp⟩ := R_perturb E c cp hR hX hI hW hIW hcp hcw
      rw [hu'] at hstep
      simp only [Bool.false_eq_true, ite_false] at hstep
      obtain ⟨g', hg', rfl⟩ := hstep
      have hfr : ∀ a, covers (targets (items U g)) a = false → cstepG U cp g' a = cp a := fun a ha =>
        cstepG_frame U cp g' a (by rw [targets_res o g' hg', icov_perm ho']; exact ha)
      obtain ⟨h1, h2⟩ := markU_R E cp _ (targets (items U g)) [.refused (gId (icanon (items U g))) .order] d hRp hXp hfr
      obtain ⟨h3, h4⟩ := markU_W E cp _ (targets (items U g)) [.refused (gId (icanon (items U g))) .order] d hWp hIW hfr
      exact ⟨h1, h2, markU_Inv E _ _ d hI, h3, h4⟩
    | false =>
      rw [estepI_merge U d E g hl hu hb]
      have hr := estepG_sound U d E o c c' hR hX hI hW hIW hAo
      obtain ⟨c3, hc3⟩ := allowed_exists U E (icanon (items U g)) c
      obtain ⟨-, -, i3, -, i5⟩ := estepG_sound U d E (icanon (items U g)) c c3 hR hX hI hW hIW hc3
      exact mergeI_sound _ _ _ d c' (estepG U d E o) (List.mem_map_of_mem ((perms_mem _ o).2 ho'))
        hr.1 hr.2.1 hr.2.2.2.1 i3 i5

/-- **Consensus of an instruction's orders** (A3 Phase 2.3, iorder): an
instruction of several certain operations, within the bound, determines a
unit exactly when every order of its items determines it, all with one
value. -/
theorem iorder_consensus (U : List Addr) d (E : Eng) (g : List Event) (a : Addr) (hl : ¬ g.length ≤ 1)
    (hu : gUnc g = false) (hb : iBig U (items U g) = false) :
    ((estepI U d E g).u a).det = true ↔
      (∀ o, o.Perm (items U g) → ((estepG U d E o).u a).det = true) ∧
      ∀ o, o.Perm (items U g) → ∀ o', o'.Perm (items U g) → ((estepG U d E o).u a).v = ((estepG U d E o').u a).v := by
  rw [estepI_merge U d E g hl hu hb, mergeI_det_iff, fixA_u]
  constructor
  · intro ⟨_, h2⟩
    have hm : ∀ o, o.Perm (items U g) → ((estepG U d E o).u a).det = true ∧
        ((estepG U d E o).u a).v = ((estepG U d E (icanon (items U g))).u a).v :=
      fun o ho => h2 _ (List.mem_map_of_mem ((perms_mem _ o).2 ho))
    exact ⟨fun o ho => (hm o ho).1, fun o ho o' ho' => (hm o ho).2.trans (hm o' ho').2.symm⟩
  · intro ⟨h1, h2⟩
    refine ⟨h1 _ (icanon_perm _), fun r hr => ?_⟩
    obtain ⟨o, ho, rfl⟩ := List.mem_map.1 hr
    have ho' := (perms_mem _ o).1 ho
    exact ⟨h1 o ho', h2 o ho' _ (icanon_perm _)⟩

/-- **Soundness of an instruction's consensus**: a value the instruction
determines is the value of every order of its items. -/
theorem iorder_sound (U : List Addr) d (E : Eng) (g : List Event) (a : Addr) (hl : ¬ g.length ≤ 1)
    (hu : gUnc g = false) (hb : iBig U (items U g) = false) (h : ((estepI U d E g).u a).det = true) :
    ∀ o, o.Perm (items U g) → ((estepG U d E o).u a).det = true ∧
      ((estepG U d E o).u a).v = ((estepI U d E g).u a).v := by
  intro o ho
  have hc := (iorder_consensus U d E g a hl hu hb).1 h
  rw [estepI_merge U d E g hl hu hb, mergeI_v, fixA_u]
  exact ⟨hc.1 o ho, hc.2 o ho _ (icanon_perm _)⟩

/-- **Uncertainty**: two orders of an instruction's items that disagree on a
unit (one leaves it undetermined, or their values differ) leave it
undetermined. -/
theorem iorder_uncertain (U : List Addr) d (E : Eng) (g : List Event) (a : Addr) (hl : ¬ g.length ≤ 1)
    (hu : gUnc g = false) (hb : iBig U (items U g) = false) (o o' : List Event) (ho : o.Perm (items U g))
    (ho' : o'.Perm (items U g))
    (h : ¬ (((estepG U d E o).u a).det = true ∧ ((estepG U d E o').u a).det = true ∧
      ((estepG U d E o).u a).v = ((estepG U d E o').u a).v)) :
    ((estepI U d E g).u a).det = false := by
  cases hd : ((estepI U d E g).u a).det with
  | false => rfl
  | true =>
    exfalso; apply h
    obtain ⟨h1, h2⟩ := (iorder_consensus U d E g a hl hu hb).1 hd
    exact ⟨h1 o ho, h1 o' ho', h2 o ho o' ho'⟩

/-- **The input order is no evidence**: presenting an instruction's operations
in another order changes neither what it determines nor a determined value
(the bound read on both presentations; the items correspond, `items_perm`). -/
theorem iorder_input_free (U : List Addr) d (E : Eng) (g g' : List Event) (a : Addr) (hp : g.Perm g')
    (hl : ¬ g.length ≤ 1) (hu : gUnc g = false) (hb : iBig U (items U g) = false)
    (hb' : iBig U (items U g') = false) :
    ((estepI U d E g).u a).det = ((estepI U d E g').u a).det ∧
      (((estepI U d E g).u a).det = true → ((estepI U d E g).u a).v = ((estepI U d E g').u a).v) := by
  have hl' : ¬ g'.length ≤ 1 := by rw [← hp.length_eq]; exact hl
  have hu' : gUnc g' = false := by rw [← gUnc_perm hp]; exact hu
  have hip := items_perm U hp
  have hiff : ∀ o : List Event, o.Perm (items U g) ↔ o.Perm (items U g') :=
    fun o => ⟨fun h => h.trans hip, fun h => h.trans hip.symm⟩
  have heq : ((estepI U d E g).u a).det = true ↔ ((estepI U d E g').u a).det = true := by
    rw [iorder_consensus U d E g a hl hu hb, iorder_consensus U d E g' a hl' hu' hb']
    constructor
    · intro ⟨h1, h2⟩
      exact ⟨fun o ho => h1 o ((hiff o).2 ho), fun o ho o' ho' => h2 o ((hiff o).2 ho) o' ((hiff o').2 ho')⟩
    · intro ⟨h1, h2⟩
      exact ⟨fun o ho => h1 o ((hiff o).1 ho), fun o ho o' ho' => h2 o ((hiff o).1 ho) o' ((hiff o').1 ho')⟩
  refine ⟨Bool.eq_iff_iff.2 heq, fun hd => ?_⟩
  have s1 := iorder_sound U d E g a hl hu hb hd (items U g) (List.Perm.refl _)
  have s2 := iorder_sound U d E g' a hl' hu' hb' (heq.1 hd) (items U g) hip
  rw [← s1.2, ← s2.2]

theorem steps_sound (U : List Addr) d : ∀ (E : Eng) (gs : List (List Event)) (c c' : St), R E c → RX E c →
    Inv E → RW E c → InvW E → Steps U d E gs c c' →
    R (gs.foldl (stepN U d) E) c' ∧ RX (gs.foldl (stepN U d) E) c' ∧ Inv (gs.foldl (stepN U d) E) ∧
      RW (gs.foldl (stepN U d) E) c' ∧ InvW (gs.foldl (stepN U d) E) := by
  intro E gs c c' hR hX hI hW hIW h
  induction h with
  | nil E c => exact ⟨hR, hX, hI, hW, hIW⟩
  | cons E g gs c c1 c2 hA _ ih =>
    obtain ⟨h1, h2, h3, h4, h5⟩ := estepI_sound U d E g c c1 hR hX hI hW hIW hA
    exact ih ((norm_R U _ _).2 h1) ((norm_RX U _ _).2 h2) ((norm_Inv U _).2 h3) ((norm_RW U _ _).2 h4)
      ((norm_InvW U _).2 h5)

theorem markPairs_R (d : Nat) (ps : List (List Event × List Event)) : ∀ (E : Eng) (c : St), R E c → RX E c →
    Inv E → RW E c → InvW E → R (markPairs d E ps) c ∧ RX (markPairs d E ps) c ∧ Inv (markPairs d E ps) ∧
      RW (markPairs d E ps) c ∧ InvW (markPairs d E ps) := by
  induction ps with
  | nil => intro E c hR hX hI hW hIW; exact ⟨hR, hX, hI, hW, hIW⟩
  | cons p ps ih =>
    intro E c hR hX hI hW hIW
    obtain ⟨h1, h2⟩ := markU_R E c c (targets p.1 ++ targets p.2) [.conflict (gId p.1), .conflict (gId p.2)] d
      hR hX (fun _ _ => rfl)
    obtain ⟨h3, h4⟩ := markU_W E c c (targets p.1 ++ targets p.2) [.conflict (gId p.1), .conflict (gId p.2)] d
      hW hIW (fun _ _ => rfl)
    exact ih _ c h1 h2 (markU_Inv E _ _ d hI) h3 h4

theorem steps_exists (U : List Addr) d : ∀ (gs : List (List Event)) (E : Eng) (c : St), ∃ c', Steps U d E gs c c'
  | [], E, c => ⟨c, Steps.nil E c⟩
  | g :: gs, E, c => by
    obtain ⟨c1, h1⟩ := allowedI_exists U E g c
    obtain ⟨c2, h2⟩ := steps_exists U d gs (stepN U d E g) c1
    exact ⟨c2, Steps.cons E g gs c c1 c2 h1 h2⟩

theorem completes_sound (U : List Addr) : ∀ (E : Eng) (bs : List (List (List Event))) (c c' : St), R E c →
    RX E c → Inv E → RW E c → InvW E → Completes U E bs c c' →
    R (bs.foldl (stepBlock U) E) c' ∧ RX (bs.foldl (stepBlock U) E) c' ∧ Inv (bs.foldl (stepBlock U) E) ∧
      RW (bs.foldl (stepBlock U) E) c' ∧ InvW (bs.foldl (stepBlock U) E) := by
  intro E bs c c' hR hX hI hW hIW h
  induction h with
  | nil E c => exact ⟨hR, hX, hI, hW, hIW⟩
  | cons E b bs o c c1 c2 ho hS _ ih =>
    obtain ⟨h1, h2, h3, h4, h5⟩ := steps_sound U (bDate b) E o c c1 hR hX hI hW hIW hS
    obtain ⟨c3, hc3⟩ := steps_exists U (bDate b) (canon b) E c
    obtain ⟨-, -, i3, -, i5⟩ := steps_sound U (bDate b) E (canon b) c c3 hR hX hI hW hIW hc3
    obtain ⟨h6, h7, h8, h9, h10⟩ := mergeU_sound ((adm b).map (runB U (bDate b) E))
      (runB U (bDate b) E (canon b)) (canon b) (bDate b) c1 (runB U (bDate b) E o)
      (List.mem_map_of_mem ho) h1 h2 h4 i3 i5
    exact ih ((norm_R U _ _).2 h6) ((norm_RX U _ _).2 h7) ((norm_Inv U _).2 h8) ((norm_RW U _ _).2 h9)
      ((norm_InvW U _).2 h10)

/-- The initial state's invariants: from a base (and the possible owners'
blockers), nothing is covered by an unresolved time or commencement, and
every unit's wording is determined unless it may own disputed words. -/
theorem init_W (s c0 : St) (amb : List (Addr × (Addr × Nat))) (hx : ∀ a, XEq (c0 a) (s a))
    (heq : ∀ a, ownB amb a = [] → c0 a = s a) : RW (initO s amb) c0 ∧ InvW (initO s amb) := by
  refine ⟨fun a ha => ?_, fun a ha => by simp [initO, covers] at ha, fun a ha => by simp [initO, fcov] at ha⟩
  simp only [initO, List.isEmpty_iff] at ha
  exact WEq_of_eq (heq a ha)

/-- **Soundness of certainty** (design § 6): a unit the engine reports
determined has its reported value in every concrete run the engine stands
for, that is under every completion of the uncertain events
(`completion_allowed`, `deferred_allowed`) and every resolution of the
payloads' disputed ownership (`payload_resolution_allowed`). -/
theorem uncertainty_sound (U : List Addr) (s : St) (es : List Event) (t : Nat) (c : St)
    (h : Completes U (initE s) (blocks (schedule es t)) s c) :
    ∀ a, ((run U s es t).u a).det = true → c a = ((run U s es t).u a).v := by
  have hR : R (initE s) s := fun a _ => rfl
  have hX : RX (initE s) s := fun a _ => ⟨rfl, rfl⟩
  have hI : Inv (initE s) := fun a ha => by simp [initE, initO, covers] at ha
  obtain ⟨hW, hIW⟩ := init_W s s [] (fun _ => ⟨rfl, rfl⟩) (fun _ _ => rfl)
  exact (completes_sound U _ _ s c hR hX hI hW hIW h).1

/-- **Ownership** (notes of 2026-12-18): a unit the engine reports determined
has its reported value in every concrete run from every base that differs
from the engine's only in the own texts of the possible owners of disputed
words (`amb`), under every completion and payload resolution. -/
theorem owner_base_sound (U : List Addr) (s c0 : St) (amb : List (Addr × (Addr × Nat))) (es : List Event)
    (t : Nat) (c : St) (hx : ∀ a, XEq (c0 a) (s a)) (heq : ∀ a, ownB amb a = [] → c0 a = s a)
    (h : Completes U (initO s amb) (blocks (schedule es t)) c0 c) :
    ∀ a, ((runO U s amb es t).u a).det = true → c a = ((runO U s amb es t).u a).v := by
  have hR : R (initO s amb) c0 := fun a ha => by
    simp only [initO, List.isEmpty_iff] at ha; exact heq a ha
  have hX : RX (initO s amb) c0 := fun a _ => hx a
  have hI : Inv (initO s amb) := fun a ha => by simp [initO, covers] at ha
  obtain ⟨hW, hIW⟩ := init_W s c0 amb hx heq
  exact (completes_sound U _ _ c0 c hR hX hI hW hIW h).1

/-- A completion: every uncertain event replaced by another operation on the
same target, or skipped. -/
def complete (alt : Nat → Option Op) (g : List Event) : List Event :=
  g.filterMap (fun e => if uncertainE e then (alt e.id).map (fun o => { e with op := o }) else some e)

theorem complete_mem (alt : Nat → Option Op) (g : List Event) (e' : Event) (h : e' ∈ complete alt g) :
    ∃ e ∈ g, e.target = e'.target := by
  simp only [complete, List.mem_filterMap] at h
  obtain ⟨e, he, hf⟩ := h
  refine ⟨e, he, ?_⟩
  split at hf
  · cases ha : alt e.id with
    | none => rw [ha] at hf; cases hf
    | some o => rw [ha] at hf; simp at hf; rw [← hf]
  · simp at hf; rw [hf]

theorem complete_targets (alt : Nat → Option Op) (g : List Event) (a : Addr)
    (h : covers (targets g) a = false) : covers (targets (complete alt g)) a = false := by
  cases hc : covers (targets (complete alt g)) a with
  | false => rfl
  | true =>
    simp only [covers, targets, List.any_map, List.any_eq_true, Function.comp] at hc
    obtain ⟨e', he', hp⟩ := hc
    obtain ⟨e, he, ht⟩ := complete_mem alt g e' he'
    have : covers (targets g) a = true := by
      simp only [covers, targets, List.any_map, List.any_eq_true, Function.comp]
      exact ⟨e, he, by rw [ht]; exact hp⟩
    rw [this] at h; cases h

theorem keepG_uncovered (g : List Event) (a : Addr) (hco : ∀ e ∈ g, coEv e = false) (hk : keepG g a = true) :
    covers (targets g) a = false := by
  cases hc : covers (targets g) a with
  | false => rfl
  | true =>
    exfalso
    simp only [covers, targets, List.any_map, List.any_eq_true, Function.comp] at hc
    obtain ⟨e, he, hp⟩ := hc
    simp only [keepG, Bool.and_eq_true, List.all_eq_true] at hk
    have := hk.2 e he
    simp [hp, hco e he] at this

/-- Every completion of an uncertain group whose doubts are operation-level
(Phase 2's: any operation on the target, or none) is a step the engine
stands for. -/
theorem completion_allowed (U : List Addr) (E : Eng) (g : List Event) (c : St) (alt : Nat → Option Op)
    (hu : gUnc g = true) (hfo : foG g = false) (hco : ∀ e ∈ g, coEv e = false) :
    Allowed U E g c (cstepG U c (complete alt g)) := by
  refine ⟨c, fun _ _ _ => rfl, fun _ _ => WEq_refl _, ?_⟩
  simp only [hu, hfo, ite_true, Bool.false_eq_true, ite_false]
  have hfr : ∀ a, covers (targets g) a = false → cstepG U c (complete alt g) a = c a :=
    fun a ha => cstepG_frame U c _ a (complete_targets alt g a ha)
  refine ⟨hfr, fun a hk => ?_⟩
  rw [hfr a (keepG_uncovered g a hco hk)]; exact ⟨rfl, rfl⟩

/-- What a content completion of an event may do (design § 3): a text
operation's, any text operation on the target; a re-enactment's, a
re-enactment with any payload that keeps the target's title. Skipping is
the completion `none`. -/
def coAlt : Op → Op → Prop
  | .reenact l _, o => ∃ p', o = .reenact l p' ∧ rootTitle p' = none
  | .replaceText .., o => wordOp o = true
  | .repealText .., o => wordOp o = true
  | .annulText .., o => wordOp o = true
  | _, _ => False

/-- Applying the event as read is one of its content completions. -/
theorem coAlt_self (e : Event) (h : coEv e = true) : coAlt e.op e.op := by
  cases hop : e.op with
  | reenact l p =>
    have h' := h
    simp only [coEv, coOp, hop, Bool.and_eq_true, Option.isNone_iff_eq_none] at h'
    exact ⟨p, rfl, h'.2⟩
  | replaceText o n al => rfl
  | repealText o al => rfl
  | annulText o al => rfl
  | _ => simp [coEv, coOp, hop] at h

theorem payAt_nil (pay : List PE) : ∃ t, payAt pay [] = some (t, rootTitle pay) := by
  unfold rootTitle
  cases h : payAt pay [] with
  | none => unfold payAt at h; split at h <;> simp at h
  | some x => exact ⟨x.1, by simp⟩

/-- A content completion keeps the lifecycle and title of the units the
event's `coKeep` names. -/
theorem coKeep_x (s : St) (e : Event) (o : Op) (a : Addr) (hco : coEv e = true) (hk : coKeep e a = true)
    (ho : coAlt e.op o) : XEq (effOp s { e with op := o } a) (s a) := by
  cases hop : e.op with
  | reenact l p =>
    rw [hop] at ho
    obtain ⟨p', rfl, hti⟩ := ho
    have ha : a = e.target := by simpa [coKeep, hop, wordOp] using hk
    subst ha
    obtain ⟨t, ht⟩ := payAt_nil p'
    rw [hti] at ht
    simp [effOp, isPre_refl, ht, XEq]
  | replaceText o1 n1 al1 => rw [hop] at ho; exact eff_text_x s _ a ho
  | repealText o1 al1 => rw [hop] at ho; exact eff_text_x s _ a ho
  | annulText o1 al1 => rw [hop] at ho; exact eff_text_x s _ a ho
  | _ => simp [coEv, coOp, hop] at hco

theorem complete_cases (alt : Nat → Option Op) (g : List Event) (e' : Event) (h : e' ∈ complete alt g) :
    ∃ e ∈ g, (uncertainE e = false ∧ e' = e) ∨
      (uncertainE e = true ∧ ∃ o, alt e.id = some o ∧ e' = { e with op := o }) := by
  simp only [complete, List.mem_filterMap] at h
  obtain ⟨e, he, hf⟩ := h
  refine ⟨e, he, ?_⟩
  cases hu : uncertainE e with
  | false => rw [hu] at hf; simp at hf; exact Or.inl ⟨rfl, hf.symm⟩
  | true =>
    rw [hu] at hf
    cases ha : alt e.id with
    | none => rw [ha] at hf; simp at hf
    | some o => rw [ha] at hf; simp at hf; exact Or.inr ⟨rfl, o, rfl, hf.symm⟩

/-- **Typed completions** (design § 3): every completion of an uncertain
group that completes each content-only event with one of its content
completions (`coAlt`, or skipping it) and every other uncertain event with
any operation on its target is a step the engine stands for. -/
theorem typed_completion_allowed (U : List Addr) (E : Eng) (g : List Event) (c : St) (alt : Nat → Option Op)
    (hu : gUnc g = true) (hfo : foG g = false)
    (halt : ∀ e ∈ g, coEv e = true → ∀ o, alt e.id = some o → coAlt e.op o) :
    Allowed U E g c (cstepG U c (complete alt g)) := by
  refine ⟨c, fun _ _ _ => rfl, fun _ _ => WEq_refl _, ?_⟩
  simp only [hu, hfo, ite_true, Bool.false_eq_true, ite_false]
  refine ⟨fun a ha => cstepG_frame U c _ a (complete_targets alt g a ha), fun a hk => ?_⟩
  apply cstepG_xk
  intro e' he' s0
  obtain ⟨e, he, hc⟩ := complete_cases alt g e' he'
  simp only [keepG, Bool.and_eq_true, List.all_eq_true] at hk
  have hke := hk.2 e he
  cases hp : isPre e.target a with
  | false =>
    rcases hc with ⟨_, rfl⟩ | ⟨_, o, _, rfl⟩
    · rw [frame s0 e' a hp]; exact ⟨rfl, rfl⟩
    · have := frame s0 { e with op := o } a hp
      rw [this]; exact ⟨rfl, rfl⟩
  | true =>
    rw [hp] at hke
    simp only [Bool.not_true, Bool.false_or, Bool.and_eq_true] at hke
    rcases hc with ⟨hun, rfl⟩ | ⟨_, o, ho, rfl⟩
    · exfalso
      have hce : e'.certain = true := by
        cases h : e'.certain <;> simp_all [uncertainE]
      simp [coEv, hce] at hke
    · exact coKeep_x s0 e o a hke.1 hke.2 (halt e he hke.1 o ho)

/-- Every resolution of a certain group's payload ownership is a step the
engine stands for. -/
theorem payload_resolution_allowed (U : List Addr) (E : Eng) (g g' : List Event) (c : St)
    (hu : gUnc g = false) (hg : GRes g g') : Allowed U E g c (cstepG U c g') :=
  ⟨c, fun _ _ _ => rfl, fun _ _ => WEq_refl _, by rw [hu]; exact ⟨g', hg, rfl⟩⟩

theorem isPre_trans : ∀ (a b c : Addr), isPre a b = true → isPre b c = true → isPre a c = true
  | [], _, _, _, _ => rfl
  | _ :: _, [], _, h, _ => by cases h
  | _ :: _, _ :: _, [], _, h => by cases h
  | x :: xs, y :: ys, z :: zs, h1, h2 => by
    simp only [isPre, Bool.and_eq_true, beq_iff_eq] at h1 h2 ⊢
    exact ⟨h1.1.trans h2.1, isPre_trans xs ys zs h1.2 h2.2⟩

/-- An event of unresolved time happening at a later step (any operations on
its target) changes only units its unresolved time covers: a perturbation
`Allowed` admits. -/
theorem deferred_allowed (U : List Addr) (E : Eng) (h : List Event) (c : St)
    (hs : ∀ e ∈ h, covers E.sticky e.target = true) :
    ∀ a, covers E.sticky a = false → cstepG U c h a = c a := by
  intro a ha
  apply cstepG_frame
  cases hc : covers (targets h) a with
  | false => rfl
  | true =>
    exfalso
    simp only [covers, targets, List.any_map, List.any_eq_true, Function.comp] at hc
    obtain ⟨e, he, hp⟩ := hc
    have := hs e he
    simp only [covers, List.any_eq_true] at this
    obtain ⟨t, ht, htp⟩ := this
    have h2 : covers E.sticky a = true :=
      List.any_eq_true.mpr ⟨t, ht, isPre_trans _ _ _ htp hp⟩
    rw [h2] at ha; cases ha

/-- **Resolution** (rule 6, with the notes of 2026-12-18): a certain, dated
re-enactment of a unit whose existence is determined (`ex`: its text may be
disputed) determines every unit of its payload whose own text the payload
establishes, however uncertain it was, and the concrete value no longer
depends on earlier completions nor on how the payload's disputed words are
resolved (it is the same for every concrete state `R` and `RX` relate). -/
theorem replacement_resolves (U : List Addr) d (E : Eng) (e : Event) (lbl : Nat) (pay : List PE) (a : Addr)
    (hop : e.op = .reenact lbl pay) (hc : e.certain = true) (heff : e.eff.isSome = true)
    (hpre : e.pre = false) (hex : (E.u e.target).ex = true) (hlive : live (E.u e.target).v.life = true)
    (hlab : lastLabel e.target = some lbl) (ha : isPre e.target a = true)
    (hpay : (payAt pay (a.drop e.target.length)).isSome = true)
    (hown : payOwn pay (a.drop e.target.length) = none) (hs : covers E.sticky a = false)
    (hfc : fcov E a = false) :
    ((estepG U d E [e]).u a).det = true ∧
    ∀ c1 c2 e1 e2, R E c1 → RX E c1 → R E c2 → RX E c2 → evRes e e1 → evRes e e2 →
      cstepG U c1 [e1] a = cstepG U c2 [e2] a := by
  have hl : lifeOp e.op = true := by rw [hop]; rfl
  have hrd : ready U E e = true := by simp [ready, hl, hex]
  have hpo : preOp U (vals E) e = none := by
    have hl' : (E.u e.target).v.life ≠ .absent := by
      intro h; rw [h] at hlive; cases hlive
    simp [preOp, illScoped, unplaced, hop, vals, hlive, hpre, hlab, hl']
  have hun : gUnc [e] = false := by
    cases he : e.eff with
    | none => rw [he] at heff; cases heff
    | some _ => simp [gUnc, uncertainE, hc, he]
  have hw : ow e a = true := by simp [ow, hop, ha, hpay]
  have hot : owTop e a = none := by simp [owTop, hop, hown]
  constructor
  · simp only [estepG, hun, Bool.false_eq_true, ite_false, tryG, hrd, Bool.not_true, hpo]
    rw [aApply_det E e d a ha, hw]; simp [hot, hs, hfc]
  · intro c1 c2 e1 e2 h1 hx1 h2 hx2 he1 he2
    have hv1 : XEq (c1 e.target) (vals E e.target) := hx1 _ hex
    have hv2 : XEq (c2 e.target) (vals E e.target) := hx2 _ hex
    have hp1 : preOp U c1 e1 = none := by
      rw [pre_res U c1 he1, pre_life_local U c1 (vals E) e hl hv1]; exact hpo
    have hp2 : preOp U c2 e2 = none := by
      rw [pre_res U c2 he2, pre_life_local U c2 (vals E) e hl hv2]; exact hpo
    simp only [cstepG, applyAll, hp1, hp2, Option.getD_some]
    rw [eff_res c1 he1 a (Or.inr hot), eff_res c2 he2 a (Or.inr hot),
      eff_life_local U c1 (vals E) e a hl hv1 (Or.inl hw), eff_life_local U c2 (vals E) e a hl hv2 (Or.inl hw)]


/-! ## Order independence -/

theorem insE_perm (e : Event) : ∀ l : List Event, (insE e l).Perm (e :: l)
  | [] => List.Perm.refl _
  | x :: xs => by
    simp only [insE]
    split
    · exact List.Perm.refl _
    · exact ((insE_perm e xs).cons x).trans (List.Perm.swap e x xs)

theorem sortE_perm : ∀ l : List Event, (sortE l).Perm l
  | [] => List.Perm.refl _
  | e :: es => (insE_perm e (sortE es)).trans ((sortE_perm es).cons e)

theorem insE_sorted (e : Event) : ∀ l : List Event, l.Pairwise (fun a b => keyLe a b = true) →
    (insE e l).Pairwise (fun a b => keyLe a b = true)
  | [], _ => by simp [insE]
  | x :: xs, h => by
    simp only [insE]
    rw [List.pairwise_cons] at h
    split
    · rename_i hex
      refine List.Pairwise.cons ?_ (List.pairwise_cons.2 h)
      intro y hy
      simp only [List.mem_cons] at hy
      rcases hy with rfl | hy
      · exact hex
      · exact lexLe_trans _ _ _ hex (h.1 y hy)
    · rename_i hex
      have hxe : keyLe x e = true := by
        have := lexLe_total (key e) (key x)
        simp only [keyLe] at hex ⊢
        simpa [hex] using this
      refine List.Pairwise.cons ?_ (insE_sorted e xs h.2)
      intro y hy
      have := (insE_perm e xs).mem_iff.1 hy
      simp only [List.mem_cons] at this
      rcases this with rfl | hy
      · exact hxe
      · exact h.1 y hy

theorem sortE_sorted : ∀ l : List Event, (sortE l).Pairwise (fun a b => keyLe a b = true)
  | [] => List.Pairwise.nil
  | e :: es => insE_sorted e _ (sortE_sorted es)

/-- **Order independence** (design § 3): the run does not depend on the order
in which the events are presented, when the order key is unique (an
instrument and a position name one event). -/
theorem order_independent (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es es' : List Event)
    (t : Nat) (hp : es.Perm es') (hk : ∀ a ∈ es, ∀ b ∈ es, key a = key b → a = b) :
    runO U s amb es t = runO U s amb es' t := by
  have hf := hp.filter (fun e => decide (date e ≤ t))
  have hs : sortE (es.filter (fun e => decide (date e ≤ t))) = sortE (es'.filter (fun e => decide (date e ≤ t))) := by
    apply List.Perm.eq_of_sorted (le := fun a b => keyLe a b = true) _ (sortE_sorted _) (sortE_sorted _)
    · exact (sortE_perm _).trans (hf.trans (sortE_perm _).symm)
    · intro a b ha hb h1 h2
      have ha' := (List.mem_filter.1 ((sortE_perm _).mem_iff.1 ha)).1
      have hb' := (List.mem_filter.1 ((sortE_perm _).mem_iff.1 hb)).1
      exact hk a ha' b (hp.mem_iff.2 hb') (lexLe_antisymm _ _ h1 h2)
  simp only [runO, runFrom, schedule, hs]

/-! ## Atomicity and exact preconditions -/

theorem aApply_applied (E : Eng) e d : (aApply E e d).applied = E.applied := rfl
theorem markU_applied (E : Eng) ts bs d : (markU E ts bs d).applied = E.applied := rfl

theorem tryG_applied (U : List Addr) d : ∀ (g : List Event) (E E' : Eng), tryG U d E g = .ok E' →
    E'.applied = E.applied
  | [], E, E', h => by simp [tryG] at h; rw [h]
  | e :: es, E, E', h => by
    simp only [tryG] at h
    split at h
    · cases h
    · split at h
      · cases h
      · rw [tryG_applied U d es _ _ h, aApply_applied]

/-- A step adds to the applied events all of its group's, or none. -/
theorem estepG_applied (U : List Addr) d (E : Eng) (g : List Event) :
    (estepG U d E g).applied = E.applied ∨ (estepG U d E g).applied = E.applied ++ g.map (·.id) := by
  unfold estepG
  split
  · split
    · exact Or.inl rfl
    · simp only; split <;> exact Or.inl rfl
  · split
    · rename_i E' h; exact Or.inr (by simp [tryG_applied U d g E E' h])
    · exact Or.inl rfl
    · exact Or.inl rfl

theorem markPairs_applied (d : Nat) : ∀ (ps : List (List Event × List Event)) (E : Eng),
    (markPairs d E ps).applied = E.applied
  | [], _ => rfl
  | _ :: ps, E => by simp only [markPairs, List.foldl]; exact markPairs_applied d ps _

theorem estepI_applied (U : List Addr) d (E : Eng) (g : List Event) :
    ∃ g' : List Event, g'.Perm g ∧ ((estepI U d E g).applied = E.applied ∨
      (estepI U d E g).applied = E.applied ++ g'.map (·.id)) := by
  unfold estepI
  split
  · exact ⟨g, List.Perm.refl g, estepG_applied U d E g⟩
  split
  · exact ⟨icanon g, icanon_perm g, estepG_applied U d E _⟩
  split
  · exact ⟨g, List.Perm.refl g, Or.inl rfl⟩
  · refine ⟨icanon g, icanon_perm g, ?_⟩
    rw [mergeI_applied]
    simp only [fixA]
    split
    · rename_i hlen
      rcases estepG_applied U d E (icanon (items U g)) with h | h
      · exact Or.inl h
      · left; rw [h]; rw [h, List.length_append, beq_iff_eq] at hlen
        have : (List.map (fun x => x.id) (icanon (items U g))).length = 0 := by omega
        rw [List.length_eq_zero_iff.1 this, List.append_nil]
    · exact Or.inr rfl

/-- The applied events of steps over groups: the earlier ones and some of
the groups, whole (each in some order of its operations). -/
theorem fold_applied (U : List Addr) d : ∀ (gs : List (List Event)) (E : Eng),
    ∃ S : List (List Event), (∀ g ∈ S, ∃ g' ∈ gs, g.Perm g') ∧
      (gs.foldl (stepN U d) E).applied = E.applied ++ S.flatMap (fun g => g.map (·.id))
  | [], E => ⟨[], by simp, by simp⟩
  | g :: gs, E => by
    obtain ⟨S, hS, he⟩ := fold_applied U d gs (stepN U d E g)
    simp only [List.foldl]
    obtain ⟨g', hp, hg⟩ := estepI_applied U d E g
    rcases hg with h | h
    · refine ⟨S, fun x hx => ?_, ?_⟩
      · obtain ⟨y, hy, hxy⟩ := hS x hx; exact ⟨y, List.mem_cons_of_mem _ hy, hxy⟩
      · rw [he, stepN, norm_applied, h]
    · refine ⟨g' :: S, ?_, ?_⟩
      · intro x hx
        simp only [List.mem_cons] at hx
        rcases hx with rfl | hx
        · exact ⟨g, List.mem_cons_self, hp⟩
        · obtain ⟨y, hy, hxy⟩ := hS x hx; exact ⟨y, List.mem_cons_of_mem _ hy, hxy⟩
      · rw [he, stepN, norm_applied, h]; simp

theorem blockGo_mem : ∀ (gs : List (List Event)) (acc : List (List (List Event))) (b : List (List Event)),
    b ∈ blockGo gs acc → ∀ g ∈ b, g ∈ gs ∨ ∃ b' ∈ acc, g ∈ b'
  | [], acc, b, hb, g, hg => by
    simp only [blockGo, List.mem_reverse] at hb; exact Or.inr ⟨b, hb, hg⟩
  | x :: xs, [], b, hb, g, hg => by
    simp only [blockGo] at hb
    rcases blockGo_mem xs _ b hb g hg with h | ⟨b', hb', hg'⟩
    · exact Or.inl (List.mem_cons_of_mem _ h)
    · simp at hb'; subst hb'; simp at hg'; exact Or.inl (by rw [hg']; exact List.mem_cons_self)
  | x :: xs, c :: acc, b, hb, g, hg => by
    simp only [blockGo] at hb
    split at hb
    · split at hb
      · rcases blockGo_mem xs _ b hb g hg with h | ⟨b', hb', hg'⟩
        · exact Or.inl (List.mem_cons_of_mem _ h)
        · simp only [List.mem_cons] at hb'
          rcases hb' with rfl | hb'
          · simp only [List.mem_append, List.mem_singleton] at hg'
            rcases hg' with hg' | rfl
            · exact Or.inr ⟨_, List.mem_cons_self, hg'⟩
            · exact Or.inl (List.mem_cons_self)
          · exact Or.inr ⟨b', List.mem_cons_of_mem _ hb', hg'⟩
      · rcases blockGo_mem xs _ b hb g hg with h | ⟨b', hb', hg'⟩
        · exact Or.inl (List.mem_cons_of_mem _ h)
        · simp only [List.mem_cons] at hb'
          rcases hb' with rfl | rfl | hb'
          · simp at hg'; exact Or.inl (by rw [hg']; exact List.mem_cons_self)
          · exact Or.inr ⟨_, List.mem_cons_self, hg'⟩
          · exact Or.inr ⟨b', List.mem_cons_of_mem _ hb', hg'⟩
    · rcases blockGo_mem xs _ b hb g hg with h | ⟨b', hb', hg'⟩
      · exact Or.inl (List.mem_cons_of_mem _ h)
      · simp only [List.mem_cons] at hb'
        rcases hb' with rfl | hb'
        · simp at hg'; exact Or.inl (by rw [hg']; exact List.mem_cons_self)
        · exact Or.inr ⟨b', List.mem_cons_of_mem _ hb', hg'⟩

theorem blocks_mem (gs : List (List Event)) (b : List (List Event)) (hb : b ∈ blocks gs) (g : List Event)
    (hg : g ∈ b) : g ∈ gs := by
  rcases blockGo_mem gs [] b hb g hg with h | ⟨_, h, _⟩
  · exact h
  · cases h

/-- **Atomicity** (design § 5): the applied events of a run are a union of
whole instructions (groups of the schedule), each in some order of its
operations (A3 Phase 2.3, iorder). -/
theorem atomic_union (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event) (t : Nat) :
    ∃ S : List (List Event), (∀ g ∈ S, ∃ g' ∈ schedule es t, g.Perm g') ∧
      (runO U s amb es t).applied = S.flatMap (fun g => g.map (·.id)) := by
  suffices h : ∀ (bs : List (List (List Event))) (E : Eng), (∀ b ∈ bs, ∀ g ∈ b, g ∈ schedule es t) →
      ∃ S : List (List Event), (∀ g ∈ S, ∃ g' ∈ schedule es t, g.Perm g') ∧
        (bs.foldl (stepBlock U) E).applied = E.applied ++ S.flatMap (fun g => g.map (·.id)) by
    obtain ⟨S, h1, h2⟩ := h (blocks (schedule es t)) (initO s amb) (fun b hb g hg => blocks_mem _ b hb g hg)
    exact ⟨S, h1, by simpa [runO, runFrom, initO] using h2⟩
  intro bs
  induction bs with
  | nil => intro E _; exact ⟨[], by simp, by simp⟩
  | cons b bs ih =>
    intro E hb
    obtain ⟨S1, h1, e1⟩ := fold_applied U (bDate b) (canon b) E
    obtain ⟨S2, h2, e2⟩ := ih (stepBlock U E b) (fun b' hb' => hb b' (List.mem_cons_of_mem _ hb'))
    refine ⟨S1 ++ S2, ?_, ?_⟩
    · intro g hg
      simp only [List.mem_append] at hg
      rcases hg with hg | hg
      · obtain ⟨g', hg', hp⟩ := h1 g hg
        exact ⟨g', hb b (List.mem_cons_self) g' ((canon_perm b).mem_iff.1 hg'), hp⟩
      · exact h2 g hg
    · simp only [List.foldl] at e2 ⊢
      rw [e2]
      simp only [stepBlock, norm_applied, mergeU_applied, runB, e1, List.flatMap_append, List.append_assoc]

theorem vals_aApply (E : Eng) e d : vals (aApply E e d) = effOp (vals E) e := by
  funext a
  cases hp : isPre e.target a with
  | false => simp only [vals, aApply_out E e d a hp]; rw [frame _ e a hp]; rfl
  | true => simp only [vals, aApply_v E e d a hp]

/-- **Exact preconditions** (design § 4): the engine applies an instruction
only when every operation's precondition holds in the state just before it,
and refuses it exactly when one fails (`applyAll` checks them in turn). -/
theorem precondition_exact (U : List Addr) d : ∀ (g : List Event) (E : Eng),
    (∀ E', tryG U d E g = .ok E' → applyAll U (vals E) g = some (vals E')) ∧
    (∀ ev r, tryG U d E g = .refused ev r → applyAll U (vals E) g = none)
  | [], E => ⟨fun E' h => by simp [tryG] at h; simp [applyAll, h], fun ev r h => by simp [tryG] at h⟩
  | e :: es, E => by
    obtain ⟨ih1, ih2⟩ := precondition_exact U d es (aApply E e d)
    constructor
    · intro E' h
      simp only [tryG] at h
      split at h
      · cases h
      · split at h
        · cases h
        · rename_i hp
          simp only [applyAll, hp]
          rw [← vals_aApply E e d]; exact ih1 E' h
    · intro ev r h
      simp only [tryG] at h
      split at h
      · cases h
      · split at h
        · rename_i r' hp; simp [applyAll, hp]
        · rename_i hp
          simp only [applyAll, hp]
          rw [← vals_aApply E e d]; exact ih2 ev r h

/-- The engine's refusal names the precondition that failed. -/
theorem refusal_named (U : List Addr) d (E : Eng) (e : Event)
    (hd : ready U E e = true) (r : Refusal) (h : preOp U (vals E) e = some r) :
    tryG U d E [e] = .refused e.id r := by
  simp [tryG, hd, h]

/-! ## Monotonicity of uncertainty -/

/-- E1 is at most as determined as E2, and agrees with it where determined
(in value, and in lifecycle and title where its existence is). -/
def LeT (E1 E2 : Eng) : Prop :=
  (∀ a, covers E2.sticky a = true → covers E1.sticky a = true) ∧
  (∀ a, fcov E2 a = true → (covers E1.sticky a || fcov E1 a) = true)

def Le (E1 E2 : Eng) : Prop :=
  LeT E1 E2 ∧ ∀ a, ((E1.u a).det = true → (E2.u a).det = true ∧ (E2.u a).v = (E1.u a).v) ∧
    ((E1.u a).ex = true → (E2.u a).ex = true ∧ XEq (E2.u a).v (E1.u a).v)

theorem LeT_congr {E1 E2 E1' E2' : Eng} (h : LeT E1 E2) (h1 : E1'.sticky = E1.sticky ∧ E1'.fsticky = E1.fsticky)
    (h2 : E2'.sticky = E2.sticky ∧ E2'.fsticky = E2.fsticky) : LeT E1' E2' := by
  simp only [LeT, fcov, h1.1, h1.2, h2.1, h2.2]; exact h

theorem LeT_sticky {E1 E2 : Eng} (h : LeT E1 E2) (a : Addr) (hs : covers E1.sticky a = false) :
    covers E2.sticky a = false := by
  cases h2 : covers E2.sticky a with
  | false => rfl
  | true => rw [h.1 a h2] at hs; cases hs

theorem LeT_free {E1 E2 : Eng} (h : LeT E1 E2) (a : Addr) (hs : (covers E1.sticky a || fcov E1 a) = false) :
    (covers E2.sticky a || fcov E2 a) = false := by
  simp only [Bool.or_eq_false_iff] at hs ⊢
  refine ⟨LeT_sticky h a hs.1, ?_⟩
  cases h2 : fcov E2 a with
  | false => rfl
  | true => have := h.2 a h2; simp [hs.1, hs.2] at this

theorem LeT_app {E1 E2 : Eng} (h : LeT E1 E2) (ts : List Addr) :
    LeT { E1 with sticky := E1.sticky ++ ts } { E2 with sticky := E2.sticky ++ ts } := by
  refine ⟨fun a ha => ?_, fun a ha => ?_⟩
  · simp only [covers_append, Bool.or_eq_true] at ha ⊢
    rcases ha with ha | ha
    · exact Or.inl (h.1 a ha)
    · exact Or.inr ha
  · simp only [fcov] at ha
    have := h.2 a ha
    simp only [covers_append, fcov, Bool.or_eq_true] at this ⊢
    rcases this with h1 | h1
    · exact Or.inl (Or.inl h1)
    · exact Or.inr h1

theorem Le_norm (U : List Addr) (E1 E2 : Eng) (h : Le E1 E2) : Le (norm U E1) (norm U E2) := by
  refine ⟨LeT_congr h.1 ⟨rfl, rfl⟩ ⟨rfl, rfl⟩, fun a => ?_⟩
  simp only [norm_u]; exact h.2 a

theorem markU_mono (E1 E2 : Eng) ts1 ts2 bs1 bs2 d (h : Le E1 E2)
    (ht : ∀ a, covers ts2 a = true → covers ts1 a = true) :
    Le (markU E1 ts1 bs1 d) (markU E2 ts2 bs2 d) := by
  refine ⟨LeT_congr h.1 ⟨rfl, rfl⟩ ⟨rfl, rfl⟩, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · rw [markU_det] at ha ⊢
    rw [markU_v, markU_v]
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    obtain ⟨h1, h2⟩ := (h.2 a).1 ha.1
    refine ⟨?_, h2⟩
    cases hc : covers ts2 a with
    | false => simp [h1]
    | true => rw [ht a hc] at ha; cases ha.2
  · rw [markU_ex] at ha ⊢
    rw [markU_v, markU_v]
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    obtain ⟨h1, h2⟩ := (h.2 a).2 ha.1
    refine ⟨?_, h2⟩
    cases hc : covers ts2 a with
    | false => simp [h1]
    | true => rw [ht a hc] at ha; cases ha.2

/-- Marking the targets on the left dominates any change inside them on
the right. -/
theorem markU_le_any (E1 E2 E2' : Eng) ts bs d (h : Le E1 E2)
    (hs : E2'.sticky = E2.sticky ∧ E2'.fsticky = E2.fsticky)
    (hf : ∀ a, covers ts a = false → E2'.u a = E2.u a) : Le (markU E1 ts bs d) E2' := by
  refine ⟨LeT_congr h.1 ⟨rfl, rfl⟩ hs, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · rw [markU_det] at ha
    rw [markU_v]
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [hf a ha.2]
    exact (h.2 a).1 ha.1
  · rw [markU_ex] at ha
    rw [markU_v]
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [hf a ha.2]
    exact (h.2 a).2 ha.1

theorem markK_mono (E1 E2 : Eng) ts1 ts2 kp1 kp2 bs1 bs2 d (h : Le E1 E2)
    (ht : ∀ a, covers ts2 a = true → covers ts1 a = true)
    (hk : ∀ a, covers ts2 a = true → kp1 a = true → kp2 a = true) :
    Le (markK E1 ts1 kp1 bs1 d) (markK E2 ts2 kp2 bs2 d) := by
  refine ⟨LeT_congr h.1 ⟨rfl, rfl⟩ ⟨rfl, rfl⟩, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · rw [markK_det] at ha ⊢
    rw [markK_v, markK_v]
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    obtain ⟨h1, h2⟩ := (h.2 a).1 ha.1
    refine ⟨?_, h2⟩
    cases hc : covers ts2 a with
    | false => simp [h1]
    | true => rw [ht a hc] at ha; cases ha.2
  · rw [markK_ex] at ha ⊢
    rw [markK_v, markK_v]
    cases hc1 : covers ts1 a with
    | false =>
      rw [hc1] at ha; simp only [Bool.false_eq_true, ite_false] at ha
      obtain ⟨h1, h2⟩ := (h.2 a).2 ha
      refine ⟨?_, h2⟩
      cases hc2 : covers ts2 a with
      | false => simp [h1]
      | true => rw [ht a hc2] at hc1; cases hc1
    | true =>
      rw [hc1] at ha; simp only [ite_true, Bool.and_eq_true, Bool.not_eq_true'] at ha
      obtain ⟨⟨hx, hkp⟩, hs⟩ := ha
      obtain ⟨h1, h2⟩ := (h.2 a).2 hx
      refine ⟨?_, h2⟩
      cases hc2 : covers ts2 a with
      | false => simp [h1]
      | true =>
        have hs2 : covers E2.sticky a = false := LeT_sticky h.1 a hs
        simp [h1, hk a hc2 hkp, hs2]

/-- A marking that keeps no existence on the left dominates any change inside
its targets on the right. -/
theorem markK_le_any (E1 E2 E2' : Eng) ts kp bs d (h : Le E1 E2)
    (hs : E2'.sticky = E2.sticky ∧ E2'.fsticky = E2.fsticky)
    (hf : ∀ a, covers ts a = false → E2'.u a = E2.u a) (hk : ∀ a, covers ts a = true → kp a = false) :
    Le (markK E1 ts kp bs d) E2' := by
  refine ⟨LeT_congr h.1 ⟨rfl, rfl⟩ hs, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · rw [markK_det] at ha
    rw [markK_v]
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    rw [hf a ha.2]
    exact (h.2 a).1 ha.1
  · rw [markK_ex] at ha
    rw [markK_v]
    cases hc : covers ts a with
    | false =>
      rw [hc] at ha; simp only [Bool.false_eq_true, ite_false] at ha
      rw [hf a hc]; exact (h.2 a).2 ha
    | true => rw [hc] at ha; simp [hk a hc] at ha

theorem ready_mono (U : List Addr) (E1 E2 : Eng) (e : Event) (h : Le E1 E2) (hd : ready U E1 e = true) :
    ready U E2 e = true ∧ (∀ r ∈ reads U e, XEq (vals E2 r) (vals E1 r)) ∧
      (lifeOp e.op = false → ∀ r ∈ reads U e, vals E2 r = vals E1 r) := by
  unfold ready at hd ⊢
  cases hl : lifeOp e.op with
  | true =>
    rw [hl] at hd; simp only [ite_true] at hd ⊢
    obtain ⟨h1, h2⟩ := (h.2 e.target).2 hd
    refine ⟨h1, fun r hr => ?_, fun h => by cases h⟩
    rw [reads_life U e hl] at hr; simp at hr; subst hr; exact h2
  | false =>
    rw [hl] at hd; simp only [Bool.false_eq_true, ite_false, List.all_eq_true] at hd ⊢
    exact ⟨fun r hr => ((h.2 r).1 (hd r hr)).1, fun r hr => XEq_of_eq ((h.2 r).1 (hd r hr)).2,
      fun _ r hr => ((h.2 r).1 (hd r hr)).2⟩

theorem aApply_mono (U : List Addr) (E1 E2 : Eng) (e : Event) d (h : Le E1 E2)
    (hd : ready U E1 e = true) : Le (aApply E1 e d) (aApply E2 e d) := by
  obtain ⟨_, hx, hq⟩ := ready_mono U E1 E2 e h hd
  have hval : ∀ a, (ow e a = true ∨ (E1.u a).det = true) → effOp (vals E2) e a = effOp (vals E1) e a := by
    intro a ha
    cases hl : lifeOp e.op with
    | true =>
      refine eff_life_local U (vals E2) (vals E1) e a hl (hx _ (target_mem_reads U e)) ?_
      rcases ha with h' | h'
      · exact Or.inl h'
      · exact Or.inr ((h.2 a).1 h').2
    | false =>
      rcases ha with h' | h'
      · exact eff_ow U _ _ e a (hq hl) h'
      · exact eff_local U _ _ e a (hq hl) ((h.2 a).1 h').2
  refine ⟨LeT_congr h.1 ⟨rfl, rfl⟩ ⟨rfl, rfl⟩, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · cases hp : isPre e.target a with
    | false =>
      rw [aApply_out E1 e d a hp] at ha ⊢
      rw [aApply_out E2 e d a hp]; exact (h.2 a).1 ha
    | true =>
      rw [aApply_det E1 e d a hp] at ha
      rw [aApply_det E2 e d a hp, aApply_v E2 e d a hp, aApply_v E1 e d a hp]
      simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
      have hf2 := LeT_free h.1 a ha.2
      cases hw : ow e a with
      | true =>
        rw [hw] at ha; simp only [ite_true] at ha
        exact ⟨by simp [ha.1, hf2], hval a (Or.inl hw)⟩
      | false =>
        rw [hw] at ha; simp only [Bool.false_eq_true, ite_false] at ha
        exact ⟨by simp [((h.2 a).1 ha.1).1, hf2], hval a (Or.inr ha.1)⟩
  · cases hp : isPre e.target a with
    | false =>
      rw [aApply_out E1 e d a hp] at ha ⊢
      rw [aApply_out E2 e d a hp]; exact (h.2 a).2 ha
    | true =>
      rw [aApply_ex E1 e d a hp] at ha
      rw [aApply_ex E2 e d a hp, aApply_v E2 e d a hp, aApply_v E1 e d a hp]
      simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
      have hf2 := LeT_free h.1 a ha.2
      simp only [Bool.or_eq_true] at ha
      rcases ha.1 with hw | hex
      · exact ⟨by simp [hw, hf2], eff_ow_x U _ _ e a hw hx⟩
      · obtain ⟨h1, h2⟩ := (h.2 a).2 hex
        refine ⟨by simp [h1, hf2], ?_⟩
        cases hw : ow e a with
        | true => exact eff_ow_x U _ _ e a hw hx
        | false => exact eff_x_self _ _ e a hw h2

theorem tryG_frame (U : List Addr) d : ∀ (g : List Event) (E E' : Eng), tryG U d E g = .ok E' →
    (E'.sticky = E.sticky ∧ E'.fsticky = E.fsticky) ∧ ∀ a, covers (targets g) a = false → E'.u a = E.u a
  | [], E, E', h => by simp [tryG] at h; subst h; exact ⟨⟨rfl, rfl⟩, fun _ _ => rfl⟩
  | e :: es, E, E', h => by
    simp only [tryG] at h
    split at h
    · cases h
    · split at h
      · cases h
      · obtain ⟨h1, h2⟩ := tryG_frame U d es _ _ h
        refine ⟨⟨by rw [h1.1, aApply_sticky], by rw [h1.2, aApply_fsticky]⟩, fun a ha => ?_⟩
        simp only [targets, List.map_cons, covers_cons, Bool.or_eq_false_iff] at ha
        rw [h2 a ha.2, aApply_out E e d a ha.1]

theorem estepG_frame (U : List Addr) d (E : Eng) (g : List Event) (hu : gUnc g = false) :
    ((estepG U d E g).sticky = E.sticky ∧ (estepG U d E g).fsticky = E.fsticky) ∧
      ∀ a, covers (targets g) a = false → (estepG U d E g).u a = E.u a := by
  unfold estepG
  simp only [hu, Bool.false_eq_true, ite_false]
  split
  · rename_i E' h; exact tryG_frame U d g E E' h
  · exact ⟨⟨rfl, rfl⟩, fun a ha => by simp [markK, ha]⟩
  · exact ⟨⟨rfl, rfl⟩, fun a ha => by simp [markU, ha]⟩

/-- A refusal on the left is the same refusal on the right. -/
theorem tryG_mono_ref (U : List Addr) d : ∀ (g : List Event) (E1 E2 : Eng) (ev : Nat) (r : Refusal), Le E1 E2 →
    tryG U d E1 g = .refused ev r → tryG U d E2 g = .refused ev r
  | [], _, _, _, _, _, h1 => by simp [tryG] at h1
  | e :: es, E1, E2, ev, r, h, h1 => by
    simp only [tryG] at h1
    split at h1
    · cases h1
    · rename_i hall
      have hd := ready_of U E1 e hall
      obtain ⟨hd2, hx, hq⟩ := ready_mono U E1 E2 e h hd
      have hpre : preOp U (vals E2) e = preOp U (vals E1) e := by
        cases hl : lifeOp e.op with
        | true => exact pre_life_local U _ _ e hl (hx _ (target_mem_reads U e))
        | false => exact pre_local U _ _ e (hq hl)
      cases hp : preOp U (vals E1) e with
      | some r' =>
        rw [hp] at h1
        simp only [tryG, hd2, Bool.not_true, Bool.false_eq_true, ite_false, hpre, hp]
        exact h1
      | none =>
        rw [hp] at h1
        have := tryG_mono_ref U d es _ (aApply E2 e d) ev r (aApply_mono U E1 E2 e d h hd) h1
        simp only [tryG, hd2, Bool.not_true, Bool.false_eq_true, ite_false, hpre, hp]
        exact this

theorem tryG_mono (U : List Addr) d : ∀ (g : List Event) (E1 E2 E1' : Eng), Le E1 E2 →
    tryG U d E1 g = .ok E1' → ∃ E2', tryG U d E2 g = .ok E2' ∧ Le E1' E2'
  | [], E1, E2, E1', h, h1 => by simp [tryG] at h1; subst h1; exact ⟨E2, rfl, h⟩
  | e :: es, E1, E2, E1', h, h1 => by
    simp only [tryG] at h1
    split at h1
    · cases h1
    · rename_i hall
      have hd := ready_of U E1 e hall
      obtain ⟨hd2, hx, hq⟩ := ready_mono U E1 E2 e h hd
      have hpre : preOp U (vals E2) e = preOp U (vals E1) e := by
        cases hl : lifeOp e.op with
        | true => exact pre_life_local U _ _ e hl (hx _ (target_mem_reads U e))
        | false => exact pre_local U _ _ e (hq hl)
      cases hp : preOp U (vals E1) e with
      | some r => rw [hp] at h1; cases h1
      | none =>
        rw [hp] at h1
        obtain ⟨E2', h2, hl⟩ := tryG_mono U d es _ (aApply E2 e d) E1' (aApply_mono U E1 E2 e d h hd) h1
        refine ⟨E2', ?_, hl⟩
        simp only [tryG, hd2, Bool.not_true, Bool.false_eq_true, ite_false, hpre, hp]
        exact h2

theorem markF_mono (E1 E2 : Eng) g d (h : Le E1 E2) : Le (markF E1 g d) (markF E2 g d) := by
  refine ⟨⟨fun a ha => h.1.1 a ha, fun a ha => ?_⟩, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · rw [markF_fcov] at ha ⊢
    simp only [Bool.or_eq_true] at ha ⊢
    rcases ha with ha | ha
    · have := h.1.2 a ha; simp only [Bool.or_eq_true] at this
      rcases this with h1 | h1
      · exact Or.inl h1
      · exact Or.inr (Or.inl h1)
    · exact Or.inr (Or.inr ha)
  · rw [markF_det] at ha ⊢; rw [markF_v, markF_v]
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    obtain ⟨h1, h2⟩ := (h.2 a).1 ha.1
    exact ⟨by simp [h1, ha.2], h2⟩
  · rw [markF_ex] at ha ⊢; rw [markF_v, markF_v]
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    obtain ⟨h1, h2⟩ := (h.2 a).2 ha.1
    exact ⟨by simp [h1, ha.2], h2⟩

theorem fScope_covers (g : List Event) (a : Addr) (h : fScope g a = true) : covers (targets g) a = true := by
  simp only [fScope, List.any_eq_true, Bool.and_eq_true] at h
  obtain ⟨e, he, h1, _⟩ := h
  simp only [covers, targets, List.any_map, List.any_eq_true, Function.comp]
  exact ⟨e, he, h1⟩

/-- An operation-level marking (with the targets' time unresolved) on the left
dominates the marking of an unresolved commencement on the right. -/
theorem markK_le_markF (E1 E2 : Eng) (g : List Event) kp bs d (h : Le E1 E2)
    (hk : ∀ a, covers (targets g) a = true → kp a = false) :
    Le { markK E1 (targets g) kp bs d with sticky := (markK E1 (targets g) kp bs d).sticky ++ targets g }
      (markF E2 g d) := by
  refine ⟨⟨fun a ha => ?_, fun a ha => ?_⟩, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · rw [markF_sticky] at ha
    simp only [markK_sticky, covers_append, Bool.or_eq_true]; exact Or.inl (h.1.1 a ha)
  · rw [markF_fcov] at ha
    simp only [markK_sticky, covers_append, Bool.or_eq_true] at ha ⊢
    rcases ha with ha | ha
    · have := h.1.2 a ha; simp only [Bool.or_eq_true] at this
      rcases this with h1 | h1
      · exact Or.inl (Or.inl h1)
      · exact Or.inr h1
    · exact Or.inl (Or.inr (fScope_covers g a ha))
  · change ((markK E1 (targets g) kp bs d).u a).det = true at ha
    rw [markK_det] at ha; simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
    have hs : fScope g a = false := by
      cases hf : fScope g a with
      | false => rfl
      | true => rw [fScope_covers g a hf] at ha; cases ha.2
    change ((markF E2 g d).u a).det = true ∧ ((markF E2 g d).u a).v = ((markK E1 (targets g) kp bs d).u a).v
    rw [markF_out E2 g d a hs, markK_v]; exact (h.2 a).1 ha.1
  · change ((markK E1 (targets g) kp bs d).u a).ex = true at ha
    rw [markK_ex] at ha
    cases hc : covers (targets g) a with
    | true => rw [hc] at ha; simp [hk a hc] at ha
    | false =>
      rw [hc] at ha; simp only [Bool.false_eq_true, ite_false] at ha
      have hs : fScope g a = false := by
        cases hf : fScope g a with
        | false => rfl
        | true => rw [fScope_covers g a hf] at hc; cases hc
      change ((markF E2 g d).u a).ex = true ∧ XEq ((markF E2 g d).u a).v ((markK E1 (targets g) kp bs d).u a).v
      rw [markF_out E2 g d a hs, markK_v]; exact (h.2 a).2 ha

theorem foG_unresolved (g : List Event) (h : foG g = true) : g.any (fun e => e.eff.isNone) = true := by
  simp only [foG, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff, List.all_eq_true] at h
  obtain ⟨e, he⟩ := List.exists_mem_of_ne_nil g h.1
  have := h.2 e he
  simp only [foEv, Bool.and_eq_true] at this
  exact List.any_eq_true.2 ⟨e, he, this.2⟩

theorem foG_dated (g : List Event) (h : g.any (fun e => e.eff.isNone) = false) : foG g = false := by
  cases hf : foG g with
  | false => rfl
  | true => rw [foG_unresolved g hf] at h; cases h

theorem estepG_mono (U : List Addr) d (E1 E2 : Eng) (g : List Event) (h : Le E1 E2) :
    Le (estepG U d E1 g) (estepG U d E2 g) := by
  cases hu : gUnc g with
  | true =>
    cases hf : foG g with
    | true =>
      simp only [estepG, hu, hf, ite_true]; exact markF_mono E1 E2 g d h
    | false =>
    have hm := markK_mono E1 E2 (targets g) (targets g) (keepG g) (keepG g) (heldBlk g) (heldBlk g) d h
      (fun _ x => x) (fun _ _ x => x)
    simp only [estepG, hu, hf, ite_true, Bool.false_eq_true, ite_false]
    split
    · exact ⟨LeT_app hm.1 _, hm.2⟩
    · exact hm
  | false =>
    cases ht : tryG U d E1 g with
    | ok E1' =>
      obtain ⟨E2', h2, hl⟩ := tryG_mono U d g E1 E2 E1' h ht
      simp only [estepG, hu, Bool.false_eq_true, ite_false, ht, h2]
      exact hl
    | refused ev r =>
      have h2 := tryG_mono_ref U d g E1 E2 ev r h ht
      have e1 : estepG U d E1 g = markK E1 (targets g) (refKeep g r) [.refused ev r] d := by
        simp [estepG, hu, ht]
      have e2 : estepG U d E2 g = markK E2 (targets g) (refKeep g r) [.refused ev r] d := by
        simp [estepG, hu, h2]
      rw [e1, e2]; exact markK_mono _ _ _ _ _ _ _ _ d h (fun _ x => x) (fun _ _ x => x)
    | input ev =>
      have hf := estepG_frame U d E2 g hu
      have : estepG U d E1 g = markU E1 (targets g) [.input ev] d := by
        simp [estepG, hu, ht]
      rw [this]; exact markU_le_any _ _ _ _ _ d h hf.1 hf.2

/-- Holding one more event: the event with id k made uncertain, with an
operation-level doubt (a held content-only event so loses its typing). -/
def flipE (k : Nat) (e : Event) : Event := if e.id == k then { e with certain := false, co := false } else e

theorem flipE_target (k : Nat) (e : Event) : (flipE k e).target = e.target := by
  unfold flipE; split <;> rfl
theorem flipE_eff (k : Nat) (e : Event) : (flipE k e).eff = e.eff := by
  unfold flipE; split <;> rfl
theorem flipE_key (k : Nat) (e : Event) : key (flipE k e) = key e := by
  unfold flipE; split <;> rfl
theorem flipE_date (k : Nat) (e : Event) : date (flipE k e) = date e := by
  unfold flipE; split <;> rfl
theorem flipE_phase (k : Nat) (e : Event) : phase (flipE k e) = phase e := by
  unfold flipE; split <;> rfl
theorem flipE_instr (k : Nat) (e : Event) : (flipE k e).instr = e.instr := by
  unfold flipE; split <;> rfl
theorem flipE_inst (k : Nat) (e : Event) : (flipE k e).inst = e.inst := by
  unfold flipE; split <;> rfl
theorem flipE_reads (U : List Addr) (k : Nat) (e : Event) : reads U (flipE k e) = reads U e := by
  unfold flipE; split <;> rfl

theorem targets_flip (k : Nat) (g : List Event) : targets (g.map (flipE k)) = targets g := by
  simp [targets, flipE_target]

theorem flip_unc (k : Nat) (g : List Event) (h : gUnc g = true) : gUnc (g.map (flipE k)) = true := by
  simp only [gUnc, List.any_eq_true, List.any_map, Function.comp] at h ⊢
  obtain ⟨e, he, hu⟩ := h
  refine ⟨e, he, ?_⟩
  simp only [uncertainE, Bool.or_eq_true, Bool.not_eq_true'] at hu ⊢
  unfold flipE; split
  · exact Or.inl rfl
  · exact hu

theorem flip_id (k : Nat) (g : List Event) (h : gUnc (g.map (flipE k)) = false) : g.map (flipE k) = g := by
  suffices h2 : ∀ e ∈ g, flipE k e = e by
    calc g.map (flipE k) = g.map id := List.map_congr_left h2
      _ = g := List.map_id g
  intro e he
  unfold flipE
  split
  · rename_i hk
    exfalso
    have : gUnc (g.map (flipE k)) = true := by
      simp only [gUnc, List.any_eq_true, List.mem_map]
      exact ⟨_, ⟨e, he, rfl⟩, by simp [flipE, hk, uncertainE]⟩
    rw [this] at h; cases h
  · rfl

theorem flip_eff_any (k : Nat) (g : List Event) :
    (g.map (flipE k)).any (fun e => e.eff.isNone) = g.any (fun e => e.eff.isNone) := by
  simp [List.any_map, Function.comp_def, flipE_eff]

theorem coEv_flip (k : Nat) (e : Event) (h : coEv (flipE k e) = true) : coEv e = true := by
  unfold flipE at h; split at h
  · simp [coEv] at h
  · exact h

theorem coKeep_flip (k : Nat) (e : Event) (a : Addr) : coKeep (flipE k e) a = coKeep e a := by
  unfold flipE; split <;> rfl

theorem keepG_flip (k : Nat) (g : List Event) (a : Addr) (h : keepG (g.map (flipE k)) a = true) :
    keepG g a = true := by
  simp only [keepG, Bool.and_eq_true, List.all_eq_true, List.mem_map, forall_exists_index, and_imp,
    forall_apply_eq_imp_iff₂] at h ⊢
  refine ⟨fun e he => by have := h.1 e he; rwa [flipE_eff] at this, fun e he => ?_⟩
  have := h.2 e he
  rw [flipE_target, coKeep_flip] at this
  simp only [Bool.or_eq_true, Bool.not_eq_true', Bool.and_eq_true] at this ⊢
  rcases this with h1 | ⟨h1, h2⟩
  · exact Or.inl h1
  · exact Or.inr ⟨coEv_flip k e h1, h2⟩

theorem keepG_flip_certain (k : Nat) (g : List Event) (a : Addr) (hu : gUnc g = false)
    (hc : covers (targets g) a = true) : keepG (g.map (flipE k)) a = false := by
  simp only [covers, targets, List.any_map, List.any_eq_true, Function.comp] at hc
  obtain ⟨e, he, hp⟩ := hc
  have hce : e.certain = true := by
    have : uncertainE e = false := by
      cases hx : uncertainE e with
      | false => rfl
      | true => have : gUnc g = true := List.any_eq_true.2 ⟨e, he, hx⟩; rw [this] at hu; cases hu
    simp [uncertainE] at this; exact this.1
  have hco : coEv (flipE k e) = false := by
    unfold flipE; split
    · simp [coEv]
    · simp [coEv, hce]
  cases hk : keepG (g.map (flipE k)) a with
  | false => rfl
  | true =>
    simp only [keepG, Bool.and_eq_true, List.all_eq_true, List.mem_map, forall_exists_index, and_imp,
      forall_apply_eq_imp_iff₂] at hk
    have := hk.2 e he
    rw [flipE_target, hp, hco] at this; simp at this

theorem foG_flip (k : Nat) (g : List Event) (h : ¬ g.map (flipE k) = g) : foG (g.map (flipE k)) = false := by
  cases hf : foG (g.map (flipE k)) with
  | false => rfl
  | true =>
    exfalso; apply h
    simp only [foG, Bool.and_eq_true, List.all_eq_true] at hf
    calc g.map (flipE k) = g.map id := List.map_congr_left (fun e he => ?_)
      _ = g := List.map_id g
    have := hf.2 (flipE k e) (List.mem_map.2 ⟨e, he, rfl⟩)
    unfold flipE at this ⊢; split <;> simp_all [foEv]

theorem estepG_weak (U : List Addr) d (E1 E2 : Eng) (g : List Event) (k : Nat) (h : Le E1 E2) :
    Le (estepG U d E1 (g.map (flipE k))) (estepG U d E2 g) := by
  cases hu : gUnc g with
  | true =>
    have hu' := flip_unc k g hu
    by_cases hid : g.map (flipE k) = g
    · rw [hid]; exact estepG_mono U d E1 E2 g h
    have hfo' := foG_flip k g hid
    have hm := markK_mono E1 E2 (targets (g.map (flipE k))) (targets g) (keepG (g.map (flipE k))) (keepG g)
      (heldBlk (g.map (flipE k))) (heldBlk g) d h
      (by rw [targets_flip]; exact fun _ x => x) (fun a _ hk => keepG_flip k g a hk)
    rw [targets_flip] at hm
    cases hf : foG g with
    | true =>
      have hn : (g.map (flipE k)).any (fun e => e.eff.isNone) = true := by
        rw [flip_eff_any]; exact foG_unresolved g hf
      simp only [estepG, hu, hu', hf, hfo', ite_true, Bool.false_eq_true, ite_false, hn]
      rw [targets_flip]
      exact markK_le_markF E1 E2 g _ _ d h (fun a _ => keepG_none _ a hn)
    | false =>
      simp only [estepG, hu, hu', hf, hfo', ite_true, Bool.false_eq_true, ite_false, flip_eff_any]
      rw [targets_flip]
      split
      · exact ⟨LeT_app hm.1 _, hm.2⟩
      · exact hm
  | false =>
    cases hu' : gUnc (g.map (flipE k)) with
    | false => rw [flip_id k g hu']; exact estepG_mono U d E1 E2 g h
    | true =>
      have hf := estepG_frame U d E2 g hu
      have hne : (g.map (flipE k)).any (fun e => e.eff.isNone) = false := by
        rw [flip_eff_any]
        cases hx : g.any (fun e => e.eff.isNone) with
        | false => rfl
        | true =>
          exfalso
          simp only [List.any_eq_true] at hx
          obtain ⟨e, he, hn⟩ := hx
          have : gUnc g = true := List.any_eq_true.2 ⟨e, he, by simp [uncertainE, hn]⟩
          rw [this] at hu; cases hu
      simp only [estepG, hu', ite_true, hne, foG_dated _ hne, Bool.false_eq_true, ite_false]
      refine markK_le_any _ _ _ _ _ _ d h hf.1 (by rw [targets_flip]; exact hf.2) (fun a ha => ?_)
      rw [targets_flip] at ha
      exact keepG_flip_certain k g a hu ha

theorem ekey_flip (k : Nat) (e : Event) : ekey (flipE k e) = ekey e := by
  unfold flipE; split <;> rfl

theorem flipE_id (k : Nat) (e : Event) : (flipE k e).id = e.id := by
  unfold flipE; split <;> rfl

theorem glueStep_map (k : Nat) (e : Event) (bs : List (List Event)) :
    glueStep (flipE k e) (bs.map (List.map (flipE k))) = (glueStep e bs).map (List.map (flipE k)) := by
  match bs with
  | [] => rfl
  | [] :: bs => rfl
  | (f :: fs) :: bs =>
    simp only [List.map_cons, glueStep, flipE_id]
    split <;> rfl

theorem glue_map (k : Nat) : ∀ g : List Event, glue (g.map (flipE k)) = (glue g).map (List.map (flipE k))
  | [] => rfl
  | e :: es => by
    show glueStep (flipE k e) (glue (es.map (flipE k))) = (glueStep e (glue es)).map (List.map (flipE k))
    rw [glue_map k es, glueStep_map]

theorem bkey_map (k : Nat) (b : List Event) : bkey (b.map (flipE k)) = bkey b := by
  cases b <;> simp [bkey, ekey_flip]

theorem insB_map (k : Nat) (b : List Event) : ∀ l : List (List Event),
    insB (b.map (flipE k)) (l.map (List.map (flipE k))) = (insB b l).map (List.map (flipE k))
  | [] => rfl
  | x :: xs => by
    simp only [List.map_cons, insB, bkey_map]
    split
    · rfl
    · simp [insB_map k b xs]

theorem sortB_map (k : Nat) : ∀ l : List (List Event),
    sortB (l.map (List.map (flipE k))) = (sortB l).map (List.map (flipE k))
  | [] => rfl
  | b :: bs => by simp only [List.map_cons, sortB, sortB_map k bs, insB_map]

theorem icanon_flip (k : Nat) (g : List Event) : icanon (g.map (flipE k)) = (icanon g).map (flipE k) := by
  simp only [icanon, glue_map, sortB_map, List.map_flatten]

/-- The two merges of the same orders from two engine states keep the order
of determination (`Le`). -/
theorem mergeI_le (L : List (List Event)) (f1 f2 : List Event → Eng) (c : List Event) (hc : c ∈ L)
    (n d : Nat) (h : ∀ o ∈ L, Le (f1 o) (f2 o)) :
    Le (mergeI (L.map f1) (f1 c) n d) (mergeI (L.map f2) (f2 c) n d) := by
  have hcl := h c hc
  refine ⟨LeT_congr hcl.1 ⟨rfl, rfl⟩ ⟨rfl, rfl⟩, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · rw [mergeI_det_iff] at ha
    obtain ⟨h1, h2⟩ := (hcl.2 a).1 ha.1
    rw [mergeI_v, mergeI_v]
    refine ⟨(mergeI_det_iff _ _ _ _ a).2 ⟨h1, fun r hr => ?_⟩, h2⟩
    obtain ⟨o, ho, rfl⟩ := List.mem_map.1 hr
    have hd := ha.2 (f1 o) (List.mem_map_of_mem ho)
    obtain ⟨h3, h4⟩ := ((h o ho).2 a).1 hd.1
    exact ⟨h3, by rw [h4, hd.2, h2]⟩
  · rw [mergeI_ex_iff] at ha
    obtain ⟨h1, h2⟩ := (hcl.2 a).2 ha.1
    rw [mergeI_v, mergeI_v]
    refine ⟨(mergeI_ex_iff _ _ _ _ a).2 ⟨h1, fun r hr => ?_⟩, h2⟩
    obtain ⟨o, ho, rfl⟩ := List.mem_map.1 hr
    have hd := ha.2 (f1 o) (List.mem_map_of_mem ho)
    obtain ⟨h3, h4⟩ := ((h o ho).2 a).2 hd.1
    exact ⟨h3, XEq_trans h4 (XEq_trans hd.2 ⟨h2.1.symm, h2.2.symm⟩)⟩

theorem Le_fields {X X' Y Y' : Eng} (hx : X.u = X'.u ∧ X.sticky = X'.sticky ∧ X.fsticky = X'.fsticky)
    (hy : Y.u = Y'.u ∧ Y.sticky = Y'.sticky ∧ Y.fsticky = Y'.fsticky) (h : Le X Y) : Le X' Y' := by
  obtain ⟨h1, h2⟩ := h
  refine ⟨LeT_congr h1 ⟨hx.2.1.symm, hx.2.2.symm⟩ ⟨hy.2.1.symm, hy.2.2.symm⟩, ?_⟩
  rw [← hx.1, ← hy.1]; exact h2

theorem estepI_mono (U : List Addr) d (E1 E2 : Eng) (g : List Event) (h : Le E1 E2) :
    Le (estepI U d E1 g) (estepI U d E2 g) := by
  by_cases hl : g.length ≤ 1
  · rw [estepI_short U d E1 g hl, estepI_short U d E2 g hl]; exact estepG_mono U d E1 E2 g h
  cases hu : gUnc g with
  | true =>
    rw [estepI_held U d E1 g hl hu, estepI_held U d E2 g hl hu]; exact estepG_mono U d E1 E2 _ h
  | false =>
    cases hb : iBig U (items U g) with
    | true =>
      rw [estepI_big U d E1 g hl hu hb, estepI_big U d E2 g hl hu hb]
      exact markU_mono E1 E2 _ _ _ _ d h (fun _ x => x)
    | false =>
      rw [estepI_merge U d E1 g hl hu hb, estepI_merge U d E2 g hl hu hb]
      exact Le_fields ⟨rfl, rfl, rfl⟩ ⟨rfl, rfl, rfl⟩
        (mergeI_le (perms (items U g)) (estepG U d E1) (estepG U d E2) (icanon (items U g)) (icanon_mem _) _ d
          (fun o _ => estepG_mono U d E1 E2 o h))

/-- A certain group held by `flipE` on the left is dominated by any step on
the right that changes nothing outside the group's targets. -/
theorem estepG_held_le (U : List Addr) d (E1 E2 Y : Eng) (h' : List Event) (k : Nat) (hl : Le E1 E2)
    (hu : gUnc h' = false) (hu' : gUnc (h'.map (flipE k)) = true)
    (hs : Y.sticky = E2.sticky ∧ Y.fsticky = E2.fsticky)
    (hf : ∀ a, covers (targets h') a = false → Y.u a = E2.u a) :
    Le (estepG U d E1 (h'.map (flipE k))) Y := by
  have hne : (h'.map (flipE k)).any (fun e => e.eff.isNone) = false := by
    rw [flip_eff_any]
    cases hx : h'.any (fun e => e.eff.isNone) with
    | false => rfl
    | true =>
      exfalso
      simp only [List.any_eq_true] at hx
      obtain ⟨e, he, hn⟩ := hx
      have : gUnc h' = true := List.any_eq_true.2 ⟨e, he, by simp [uncertainE, hn]⟩
      rw [this] at hu; cases hu
  simp only [estepG, hu', ite_true, hne, foG_dated _ hne, Bool.false_eq_true, ite_false]
  refine markK_le_any _ _ _ _ _ _ d hl hs (by rw [targets_flip]; exact hf) (fun a ha => ?_)
  rw [targets_flip] at ha
  exact keepG_flip_certain k h' a hu ha

theorem estepI_weak (U : List Addr) d (E1 E2 : Eng) (g : List Event) (k : Nat) (h : Le E1 E2) :
    Le (estepI U d E1 (g.map (flipE k))) (estepI U d E2 g) := by
  have hlen : (g.map (flipE k)).length = g.length := List.length_map _
  by_cases hl : g.length ≤ 1
  · rw [estepI_short U d E1 _ (by rw [hlen]; exact hl), estepI_short U d E2 g hl]
    exact estepG_weak U d E1 E2 g k h
  have hl' : ¬ (g.map (flipE k)).length ≤ 1 := by rw [hlen]; exact hl
  cases hu : gUnc g with
  | true =>
    rw [estepI_held U d E1 _ hl' (flip_unc k g hu), estepI_held U d E2 g hl hu, icanon_flip]
    exact estepG_weak U d E1 E2 (icanon g) k h
  | false =>
    cases hu' : gUnc (g.map (flipE k)) with
    | false => rw [flip_id k g hu']; exact estepI_mono U d E1 E2 g h
    | true =>
      rw [estepI_held U d E1 _ hl' hu', icanon_flip]
      have hcu : gUnc (icanon g) = false := by rw [gUnc_perm (icanon_perm g)]; exact hu
      have hcu' : gUnc ((icanon g).map (flipE k)) = true := by
        rw [← icanon_flip, gUnc_perm (icanon_perm _)]; exact hu'
      have hfc := estepG_frame U d E2 (icanon g) hcu
      cases hb : iBig U (items U g) with
      | true =>
        rw [estepI_big U d E2 g hl hu hb]
        refine estepG_held_le U d E1 E2 _ (icanon g) k h hcu hcu' ⟨rfl, rfl⟩ (fun a ha => ?_)
        have hc : covers (targets (items U g)) a = false := by
          rw [items_cov, ← icov_perm (icanon_perm g)]; exact ha
        simp only [markU, hc, Bool.false_eq_true, ite_false]
      | false =>
        rw [estepI_merge U d E2 g hl hu hb]
        have hiu := items_unc U g hu
        have hci : gUnc (icanon (items U g)) = false := by rw [gUnc_perm (icanon_perm _)]; exact hiu
        have hfi := estepG_frame U d E2 (icanon (items U g)) hci
        refine estepG_held_le U d E1 E2 _ (icanon g) k h hcu hcu' hfi.1 (fun a ha => ?_)
        have hai : covers (targets (items U g)) a = false := by
          rw [items_cov, ← icov_perm (icanon_perm g)]; exact ha
        have hsame : ∀ r ∈ (perms (items U g)).map (estepG U d E2),
            r.u a = (fixA E2 (icanon g) (estepG U d E2 (icanon (items U g)))).u a := by
          intro r hr
          obtain ⟨o, ho, rfl⟩ := List.mem_map.1 hr
          have hou : gUnc o = false := by rw [gUnc_perm ((perms_mem _ o).1 ho)]; exact hiu
          have hoa : covers (targets o) a = false := by rw [icov_perm ((perms_mem _ o).1 ho)]; exact hai
          rw [(estepG_frame U d E2 o hou).2 a hoa, fixA_u,
            hfi.2 a (by rw [icov_perm (icanon_perm _)]; exact hai)]
        rw [mergeI_same _ _ _ _ a hsame, fixA_u]
        exact hfi.2 a (by rw [icov_perm (icanon_perm _)]; exact hai)

theorem stepN_weak (U : List Addr) d (E1 E2 : Eng) (g : List Event) (k : Nat) (h : Le E1 E2) :
    Le (stepN U d E1 (g.map (flipE k))) (stepN U d E2 g) :=
  Le_norm U _ _ (estepI_weak U d E1 E2 g k h)

theorem fold_weak (U : List Addr) d (k : Nat) : ∀ (b : List (List Event)) (E1 E2 : Eng), Le E1 E2 →
    Le ((b.map (List.map (flipE k))).foldl (stepN U d) E1) (b.foldl (stepN U d) E2)
  | [], _, _, h => h
  | g :: gs, E1, E2, h => fold_weak U d k gs _ _ (stepN_weak U d E1 E2 g k h)

theorem commutes_weak (U : List Addr) d (E1 E2 : Eng) (g h : List Event) (k : Nat) (hl : Le E1 E2)
    (hc : commutes U d E1 (g.map (flipE k)) (h.map (flipE k)) = true) : commutes U d E2 g h = true := by
  have hx := stepN_weak U d _ _ h k (stepN_weak U d E1 E2 g k hl)
  have hy := stepN_weak U d _ _ g k (stepN_weak U d E1 E2 h k hl)
  simp only [commutes, targets_flip, List.all_eq_true, Bool.and_eq_true, beq_iff_eq] at hc ⊢
  intro a ha
  obtain ⟨⟨h1, h2⟩, h3⟩ := hc a ha
  obtain ⟨h4, h5⟩ := (hx.2 a).1 h1
  obtain ⟨h6, h7⟩ := (hy.2 a).1 h2
  exact ⟨⟨h4, h6⟩, by rw [h5, h7, h3]⟩

def pairT (ps : List (List Event × List Event)) : List Addr := ps.flatMap (fun p => targets p.1 ++ targets p.2)

theorem markPairs_eq (d : Nat) : ∀ (ps : List (List Event × List Event)) (E : Eng) (a : Addr),
    (markPairs d E ps).sticky = E.sticky ∧ ((markPairs d E ps).u a).v = (E.u a).v ∧
    ((markPairs d E ps).u a).det = ((E.u a).det && !covers (pairT ps) a) ∧
    ((markPairs d E ps).u a).ex = ((E.u a).ex && !covers (pairT ps) a)
  | [], E, a => by simp [markPairs, pairT, covers]
  | p :: ps, E, a => by
    obtain ⟨h1, h2, h3, h4⟩ :=
      markPairs_eq d ps (markU E (targets p.1 ++ targets p.2) [.conflict (gId p.1), .conflict (gId p.2)] d) a
    simp only [markPairs, List.foldl] at h1 h2 h3 h4 ⊢
    refine ⟨by rw [h1]; rfl, by rw [h2, markU_v], ?_, ?_⟩
    · rw [h3, markU_det]
      simp only [pairT, List.flatMap_cons, covers_append]
      simp only [pairT] at *
      cases (E.u a).det <;> cases covers (targets p.1 ++ targets p.2) a <;> simp
    · rw [h4, markU_ex]
      simp only [pairT, List.flatMap_cons, covers_append]
      simp only [pairT] at *
      cases (E.u a).ex <;> cases covers (targets p.1 ++ targets p.2) a <;> simp

theorem markPairs_fsticky (d : Nat) : ∀ (ps : List (List Event × List Event)) (E : Eng),
    (markPairs d E ps).fsticky = E.fsticky
  | [], E => rfl
  | p :: ps, E => by simp only [markPairs, List.foldl] at *; exact markPairs_fsticky d ps _

theorem gInst_flip (k : Nat) (g : List Event) : gInst (g.map (flipE k)) = gInst g := by
  cases g <;> simp [gInst, flipE_inst]

theorem interact_flip (U : List Addr) (k : Nat) (g h : List Event) :
    interact U (g.map (flipE k)) (h.map (flipE k)) = interact U g h := by
  simp [interact, targets_flip, touch, List.flatMap_map, flipE_reads]

theorem conflicts_weak (U : List Addr) d (E1 E2 : Eng) (k : Nat) (hl : Le E1 E2) :
    ∀ (b : List (List Event)) (a : Addr), covers (pairT (conflicts U d E2 b)) a = true →
      covers (pairT (conflicts U d E1 (b.map (List.map (flipE k))))) a = true
  | [], a, h => by simp [conflicts, pairT, covers] at h
  | g :: gs, a, h => by
    simp only [conflicts, List.map_cons, pairT, List.flatMap_append, covers_append, Bool.or_eq_true] at h ⊢
    rcases h with h | h
    · left
      simp only [covers, List.any_eq_true, List.mem_flatMap, List.mem_map, List.mem_filter] at h ⊢
      obtain ⟨t, ⟨p, ⟨x, ⟨hx, hP⟩, rfl⟩, ht⟩, hta⟩ := h
      refine ⟨t, ⟨(g.map (flipE k), x.map (flipE k)), ⟨x.map (flipE k), ⟨⟨x, hx, rfl⟩, ?_⟩, rfl⟩, ?_⟩, hta⟩
      · simp only [Bool.and_eq_true, Bool.not_eq_true', bne_iff_ne, ne_eq] at hP ⊢
        refine ⟨⟨by rw [gInst_flip, gInst_flip]; exact hP.1.1, by rw [interact_flip]; exact hP.1.2⟩, ?_⟩
        cases hc : commutes U d E1 (g.map (flipE k)) (x.map (flipE k)) with
        | false => rfl
        | true => rw [commutes_weak U d E1 E2 g x k hl hc] at hP; exact hP.2
      · simpa [targets_flip] using ht
    · right; exact conflicts_weak U d E1 E2 k hl gs a h

/-! ### The block's characterisation and monotonicity (A3 Phase 2.3) -/

theorem stepBlock_v (U : List Addr) (E : Eng) (b : List (List Event)) (a : Addr) :
    ((stepBlock U E b).u a).v = ((runB U (bDate b) E (canon b)).u a).v := by
  simp only [stepBlock, norm_u, mergeU_v]

theorem stepBlock_det (U : List Addr) (E : Eng) (b : List (List Event)) (a : Addr) :
    ((stepBlock U E b).u a).det = true ↔
      ∀ o ∈ adm b, ((runB U (bDate b) E o).u a).det = true ∧
        ((runB U (bDate b) E o).u a).v = ((runB U (bDate b) E (canon b)).u a).v := by
  simp only [stepBlock, norm_u, mergeU_det, Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false,
    List.mem_map, forall_exists_index, and_imp, forall_apply_eq_imp_iff₂]
  constructor
  · intro ⟨h1, h2⟩ o ho
    have := h2 o ho
    simp only [disD, h1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at this
    exact this
  · intro h
    have hc := (h (canon b) (canon_mem b)).1
    refine ⟨hc, fun o ho => ?_⟩
    obtain ⟨h1, h2⟩ := h o ho
    simp [disD, h1, h2]

theorem stepBlock_ex (U : List Addr) (E : Eng) (b : List (List Event)) (a : Addr) :
    ((stepBlock U E b).u a).ex = true ↔
      ∀ o ∈ adm b, ((runB U (bDate b) E o).u a).ex = true ∧
        XEq ((runB U (bDate b) E o).u a).v ((runB U (bDate b) E (canon b)).u a).v := by
  simp only [stepBlock, norm_u, mergeU_ex, Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false,
    List.mem_map, forall_exists_index, and_imp, forall_apply_eq_imp_iff₂]
  constructor
  · intro ⟨h1, h2⟩ o ho
    have := h2 o ho
    simp only [disX, h1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at this
    exact ⟨this.1, this.2.1, this.2.2⟩
  · intro h
    have hc := (h (canon b) (canon_mem b)).1
    refine ⟨hc, fun o ho => ?_⟩
    obtain ⟨h1, h2, h3⟩ := h o ho
    simp [disX, h1, h2, h3]

theorem stepBlock_wd (U : List Addr) (E : Eng) (b : List (List Event)) (a : Addr) :
    ((stepBlock U E b).u a).wd = true ↔
      ∀ o ∈ adm b, ((runB U (bDate b) E o).u a).wd = true ∧
        WEq ((runB U (bDate b) E o).u a).v ((runB U (bDate b) E (canon b)).u a).v := by
  simp only [stepBlock, norm_u, mergeU_wd, Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false,
    List.mem_map, forall_exists_index, and_imp, forall_apply_eq_imp_iff₂]
  constructor
  · intro ⟨h1, h2⟩ o ho
    have := h2 o ho
    simp only [disW, h1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at this
    exact ⟨this.1, this.2.1, this.2.2.1, this.2.2.2⟩
  · intro h
    have hc := (h (canon b) (canon_mem b)).1
    refine ⟨hc, fun o ho => ?_⟩
    obtain ⟨h1, h2, h3, h4⟩ := h o ho
    simp [disW, h1, h2, h3, h4]

theorem flipE_aft (k : Nat) (e : Event) : (flipE k e).aft = e.aft := by
  unfold flipE; split <;> rfl

theorem gIns_flip (k : Nat) (g : List Event) : gIns (g.map (flipE k)) = gIns g := by
  cases g <;> simp [gIns, flipE_instr]

theorem req_flip (k : Nat) (g h : List Event) : req (g.map (flipE k)) (h.map (flipE k)) = req g h := by
  simp [req, gIns_flip, List.any_map, Function.comp_def, flipE_aft]

theorem resp_flip (k : Nat) : ∀ o : List (List Event), resp (o.map (List.map (flipE k))) = resp o
  | [] => rfl
  | g :: gs => by simp [resp, List.all_map, Function.comp_def, req_flip, resp_flip k gs]

theorem insAll_map {α β : Type} (f : α → β) (x : α) : ∀ l : List α,
    insAll (f x) (l.map f) = (insAll x l).map (List.map f)
  | [] => rfl
  | y :: ys => by simp [insAll, insAll_map f x ys, List.map_map, Function.comp_def]

theorem perms_map {α β : Type} (f : α → β) : ∀ l : List α, perms (l.map f) = (perms l).map (List.map f)
  | [] => rfl
  | x :: xs => by
    simp only [List.map_cons, perms, perms_map f xs, List.flatMap_map, List.map_flatMap, insAll_map]

theorem adm_flip (k : Nat) (b : List (List Event)) :
    adm (b.map (List.map (flipE k))) = (adm b).map (List.map (List.map (flipE k))) := by
  have hf : (perms (b.map (List.map (flipE k)))).filter resp =
      ((perms b).filter resp).map (List.map (List.map (flipE k))) := by
    rw [perms_map, List.filter_map]
    congr 1
    apply List.filter_congr
    intro o _
    simp [Function.comp_def, resp_flip]
  unfold adm
  rw [hf, perms_map]
  generalize (perms b).filter resp = L
  cases L <;> simp

theorem pick_map {α β : Type} (f : α → β) (p : α → Bool) (p' : β → Bool) (hp : ∀ x, p' (f x) = p x) :
    ∀ l : List α, pick p' (l.map f) = (pick p l).map (fun q => (f q.1, q.2.map f))
  | [] => rfl
  | x :: xs => by
    simp only [List.map_cons, pick, hp]
    split
    · rfl
    · rw [pick_map f p p' hp xs]; cases pick p xs <;> rfl

theorem topo_flip (k : Nat) : ∀ (n : Nat) (l : List (List Event)),
    topo n (l.map (List.map (flipE k))) = (topo n l).map (List.map (flipE k))
  | 0, l => rfl
  | n + 1, l => by
    have hp := pick_map (List.map (flipE k)) (fun g => l.all (fun h => !req g h))
      (fun g => (l.map (List.map (flipE k))).all (fun h => !req g h))
      (fun g => by simp [List.all_map, Function.comp_def, req_flip]) l
    simp only [topo]
    rw [hp]
    cases pick (fun g => l.all (fun h => !req g h)) l with
    | none => rfl
    | some q => simp [topo_flip k n q.2]

theorem canon_flip (k : Nat) (b : List (List Event)) :
    canon (b.map (List.map (flipE k))) = (canon b).map (List.map (flipE k)) := by
  unfold canon
  rw [List.length_map, topo_flip, resp_flip, adm_flip]
  split
  · rfl
  · cases adm b <;> rfl

theorem XEq_symm {u v : UV} (h : XEq u v) : XEq v u := ⟨h.1.symm, h.2.symm⟩

theorem stepBlock_weak (U : List Addr) (k : Nat) (b : List (List Event)) (E1 E2 : Eng) (h : Le E1 E2) :
    Le (stepBlock U E1 (b.map (List.map (flipE k)))) (stepBlock U E2 b) := by
  have hd : bDate (b.map (List.map (flipE k))) = bDate b := by
    cases b with
    | nil => rfl
    | cons g _ => cases g <;> simp [bDate, gDate, flipE_date]
  have hf : ∀ o, Le (runB U (bDate b) E1 (o.map (List.map (flipE k)))) (runB U (bDate b) E2 o) :=
    fun o => fold_weak U (bDate b) k o E1 E2 h
  have hc := hf (canon b)
  rw [← canon_flip] at hc
  refine ⟨?_, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · have hc' : LeT (runB U (bDate (b.map (List.map (flipE k)))) E1 (canon (b.map (List.map (flipE k)))))
        (runB U (bDate b) E2 (canon b)) := by rw [hd]; exact hc.1
    exact LeT_congr hc' ⟨rfl, rfl⟩ ⟨rfl, rfl⟩
  · rw [stepBlock_det, hd] at ha
    have hcd := (ha _ (canon_mem _)).1
    obtain ⟨hc1, hc2⟩ := (hc.2 a).1 hcd
    rw [stepBlock_v, stepBlock_v, hd, hc2]
    refine ⟨(stepBlock_det U E2 b a).2 (fun o ho => ?_), rfl⟩
    have h1 := ha (o.map (List.map (flipE k))) (by rw [adm_flip]; exact List.mem_map_of_mem ho)
    obtain ⟨h2, h3⟩ := (hf o).2 a |>.1 h1.1
    exact ⟨h2, by rw [h3, h1.2, hc2]⟩
  · rw [stepBlock_ex, hd] at ha
    have hcx := (ha _ (canon_mem _)).1
    obtain ⟨hc1, hc2⟩ := (hc.2 a).2 hcx
    rw [stepBlock_v, stepBlock_v, hd]
    refine ⟨(stepBlock_ex U E2 b a).2 (fun o ho => ?_), hc2⟩
    have h1 := ha (o.map (List.map (flipE k))) (by rw [adm_flip]; exact List.mem_map_of_mem ho)
    obtain ⟨h2, h3⟩ := (hf o).2 a |>.2 h1.1
    exact ⟨h2, XEq_trans h3 (XEq_trans h1.2 (XEq_symm hc2))⟩

/-! ### Same-day ordering: consensus, preservation, order freedom (A3 Phase 2.3) -/

/-- **Consensus** (A3 Phase 2.3): a block determines a unit exactly when every
admissible order of its instructions determines it, all with one value. -/
theorem consensus_accepted (U : List Addr) (E : Eng) (b : List (List Event)) (a : Addr) :
    ((stepBlock U E b).u a).det = true ↔
      (∀ o ∈ adm b, ((runB U (bDate b) E o).u a).det = true) ∧
      ∀ o ∈ adm b, ∀ o' ∈ adm b, ((runB U (bDate b) E o).u a).v = ((runB U (bDate b) E o').u a).v := by
  rw [stepBlock_det]
  constructor
  · intro h
    exact ⟨fun o ho => (h o ho).1, fun o ho o' ho' => (h o ho).2.trans (h o' ho').2.symm⟩
  · intro ⟨h1, h2⟩ o ho
    exact ⟨h1 o ho, h2 o ho _ (canon_mem b)⟩

/-- The value a block determines is the value of every admissible order. -/
theorem consensus_value (U : List Addr) (E : Eng) (b : List (List Event)) (a : Addr)
    (h : ((stepBlock U E b).u a).det = true) :
    ∀ o ∈ adm b, ((stepBlock U E b).u a).v = ((runB U (bDate b) E o).u a).v := by
  intro o ho; rw [stepBlock_v]; exact ((stepBlock_det U E b a).1 h o ho).2.symm

/-- **Uncertainty preserved**: when two admissible orders disagree on a unit
(one leaves it undetermined, or their values differ), the block leaves it
undetermined. -/
theorem uncertainty_preserved (U : List Addr) (E : Eng) (b : List (List Event)) (a : Addr)
    (o o' : List (List Event)) (ho : o ∈ adm b) (ho' : o' ∈ adm b)
    (h : ¬ (((runB U (bDate b) E o).u a).det = true ∧ ((runB U (bDate b) E o').u a).det = true ∧
      ((runB U (bDate b) E o).u a).v = ((runB U (bDate b) E o').u a).v)) :
    ((stepBlock U E b).u a).det = false := by
  cases hd : ((stepBlock U E b).u a).det with
  | false => rfl
  | true =>
    exfalso; apply h
    obtain ⟨h1, h2⟩ := (consensus_accepted U E b a).1 hd
    exact ⟨h1 o ho, h1 o' ho', h2 o ho o' ho'⟩

/-- The same for existence (lifecycle and title): kept only when every
admissible order determines it the same. -/
theorem existence_preserved (U : List Addr) (E : Eng) (b : List (List Event)) (a : Addr)
    (o o' : List (List Event)) (ho : o ∈ adm b) (ho' : o' ∈ adm b)
    (h : ¬ (((runB U (bDate b) E o).u a).ex = true ∧ ((runB U (bDate b) E o').u a).ex = true ∧
      XEq ((runB U (bDate b) E o).u a).v ((runB U (bDate b) E o').u a).v)) :
    ((stepBlock U E b).u a).ex = false := by
  cases hd : ((stepBlock U E b).u a).ex with
  | false => rfl
  | true =>
    exfalso; apply h
    have h1 := (stepBlock_ex U E b a).1 hd
    exact ⟨(h1 o ho).1, (h1 o' ho').1, XEq_trans (h1 o ho).2 (XEq_symm (h1 o' ho').2)⟩

/-- **Commuting instructions**: where every admissible order gives a unit the
same report, the block gives it that report: either order may be used. -/
theorem confluent_unit (U : List Addr) (E : Eng) (b : List (List Event)) (a : Addr)
    (h : ∀ o ∈ adm b, (runB U (bDate b) E o).u a = (runB U (bDate b) E (canon b)).u a) :
    (stepBlock U E b).u a = (runB U (bDate b) E (canon b)).u a := by
  simp only [stepBlock, norm_u, mergeU]
  split
  · rename_i hx
    exfalso
    obtain ⟨r, hr, hne⟩ := List.any_eq_true.1 hx
    obtain ⟨o, ho, rfl⟩ := List.mem_map.1 hr
    rw [h o ho] at hne
    simp [sameAU] at hne
  · rfl

theorem req_self (g : List Event) : req g g = false := by simp [req]

theorem adm_pair (g h : List Event) (h1 : req g h = false) (h2 : req h g = false) :
    adm [g, h] = [[g, h], [h, g]] := by
  simp [adm, perms, insAll, resp, h1, h2]

/-- Two incomparable instructions of one day (neither must follow the other):
the block determines a unit exactly when both orders determine it with one
value. -/
theorem pair_consensus (U : List Addr) (E : Eng) (g h : List Event) (a : Addr)
    (h1 : req g h = false) (h2 : req h g = false) :
    ((stepBlock U E [g, h]).u a).det = true ↔
      ((runB U (bDate [g, h]) E [g, h]).u a).det = true ∧ ((runB U (bDate [g, h]) E [h, g]).u a).det = true ∧
      ((runB U (bDate [g, h]) E [g, h]).u a).v = ((runB U (bDate [g, h]) E [h, g]).u a).v := by
  rw [consensus_accepted, adm_pair g h h1 h2]
  constructor
  · intro ⟨hd, hv⟩
    exact ⟨hd _ (by simp), hd _ (by simp), hv _ (by simp) _ (by simp)⟩
  · intro ⟨hd1, hd2, hv⟩
    refine ⟨fun o ho => ?_, fun o ho o' ho' => ?_⟩
    · simp only [List.mem_cons, List.mem_singleton, List.not_mem_nil, or_false] at ho
      rcases ho with rfl | rfl
      · exact hd1
      · exact hd2
    · simp only [List.mem_cons, List.mem_singleton, List.not_mem_nil, or_false] at ho ho'
      rcases ho with rfl | rfl <;> rcases ho' with rfl | rfl
      · rfl
      · exact hv
      · exact hv.symm
      · rfl

theorem adm_ordered (g h : List Event) (h1 : req g h = false) (h2 : req h g = true) :
    adm [g, h] = [[g, h]] := by
  simp [adm, perms, insAll, resp, h1, h2]

/-- **An established precedence**: when the second instruction must follow
the first, that is the block's only admissible order and the block applies
it, whatever the order key says. -/
theorem precedence_applied (U : List Addr) (E : Eng) (b : List (List Event)) (o : List (List Event))
    (h : adm b = [o]) (a : Addr) : (stepBlock U E b).u a = (runB U (bDate b) E o).u a := by
  have hc : canon b = o := by
    have := canon_mem b; rw [h] at this; simpa using this
  rw [← hc]
  exact confluent_unit U E b a (fun o' ho' => by rw [h] at ho'; simp at ho'; rw [ho', hc])

theorem adm_congr (b b' : List (List Event)) (hp : b.Perm b') (o : List (List Event)) :
    o ∈ adm b ↔ o ∈ adm b' := by
  rw [adm_exact, adm_exact]
  have hm : ∀ o', o' ∈ perms b ↔ o' ∈ perms b' := fun o' => by
    rw [perms_mem, perms_mem]; exact ⟨fun h => h.trans hp, fun h => h.trans hp.symm⟩
  constructor
  · intro ⟨h1, h2⟩; exact ⟨h1.trans hp, h2.imp id (fun h o' ho' => h o' ((hm o').2 ho'))⟩
  · intro ⟨h1, h2⟩; exact ⟨h1.trans hp.symm, h2.imp id (fun h o' ho' => h o' ((hm o').1 ho'))⟩

/-- **Order freedom** (A3 Phase 2.3): the order in which a block's groups are
presented (by the order key's promulgation, instrument and position, or by
the input) never changes what the block determines, nor a determined value. -/
theorem block_order_free (U : List Addr) (E : Eng) (b b' : List (List Event)) (hp : b.Perm b')
    (hd : bDate b = bDate b') (a : Addr) :
    ((stepBlock U E b).u a).det = ((stepBlock U E b').u a).det ∧
    (((stepBlock U E b).u a).det = true → ((stepBlock U E b).u a).v = ((stepBlock U E b').u a).v) := by
  have key : ∀ (b b' : List (List Event)), b.Perm b' → bDate b = bDate b' →
      ((stepBlock U E b).u a).det = true → ((stepBlock U E b').u a).det = true ∧
        ((stepBlock U E b).u a).v = ((stepBlock U E b').u a).v := by
    intro b b' hp hd h
    obtain ⟨h1, h2⟩ := (consensus_accepted U E b a).1 h
    have h1' : ∀ o ∈ adm b', ((runB U (bDate b') E o).u a).det = true := fun o ho => by
      rw [← hd]; exact h1 o ((adm_congr b b' hp o).2 ho)
    have h2' : ∀ o ∈ adm b', ∀ o' ∈ adm b',
        ((runB U (bDate b') E o).u a).v = ((runB U (bDate b') E o').u a).v := fun o ho o' ho' => by
      rw [← hd]; exact h2 o ((adm_congr b b' hp o).2 ho) o' ((adm_congr b b' hp o').2 ho')
    refine ⟨(consensus_accepted U E b' a).2 ⟨h1', h2'⟩, ?_⟩
    rw [stepBlock_v, stepBlock_v, ← hd]
    exact h2 _ (canon_mem b) _ ((adm_congr b b' hp _).2 (canon_mem b'))
  constructor
  · cases h1 : ((stepBlock U E b).u a).det with
    | true => exact ((key b b' hp hd h1).1).symm
    | false =>
      cases h2 : ((stepBlock U E b').u a).det with
      | false => rfl
      | true => rw [(key b' b hp.symm hd.symm h2).1] at h1; cases h1
  · intro h; exact (key b b' hp hd h).2

theorem insE_map (k : Nat) (e : Event) : ∀ l : List Event,
    insE (flipE k e) (l.map (flipE k)) = (insE e l).map (flipE k)
  | [] => rfl
  | x :: xs => by
    simp only [List.map_cons, insE, keyLe, flipE_key]
    split
    · rfl
    · simp [insE_map k e xs]

theorem sortE_map (k : Nat) : ∀ l : List Event, sortE (l.map (flipE k)) = (sortE l).map (flipE k)
  | [] => rfl
  | e :: es => by simp only [List.map_cons, sortE, sortE_map k es, insE_map]

theorem groupGo_map (k : Nat) : ∀ (l : List Event) (acc : List (List Event)),
    groupGo (l.map (flipE k)) (acc.map (List.map (flipE k))) = (groupGo l acc).map (List.map (flipE k))
  | [], acc => by simp [groupGo, List.map_reverse]
  | e :: es, [] => by
    have := groupGo_map k es [[e]]
    simpa [groupGo] using this
  | e :: es, g :: acc => by
    cases g with
    | nil =>
      have := groupGo_map k es ([e] :: acc)
      simpa [groupGo] using this
    | cons f fs =>
      simp only [List.map_cons, groupGo, sameE, flipE_instr, flipE_date, flipE_phase]
      split
      · have := groupGo_map k es ((f :: fs ++ [e]) :: acc)
        simpa using this
      · have := groupGo_map k es ([e] :: (f :: fs) :: acc)
        simpa using this

theorem sameG_flip (k : Nat) (g h : List Event) :
    sameG (g.map (flipE k)) (h.map (flipE k)) = sameG g h := by
  cases g <;> cases h <;> simp [sameG, sameE, flipE_instr, flipE_date, flipE_phase]

theorem gatherGo_map (k : Nat) : ∀ (n : Nat) (l : List (List Event)),
    gatherGo n (l.map (List.map (flipE k))) = (gatherGo n l).map (List.map (flipE k))
  | 0, l => rfl
  | _ + 1, [] => rfl
  | n + 1, g :: gs => by
    simp only [List.map_cons, gatherGo, List.map_append]
    have h1 : (gs.map (List.map (flipE k))).filter (sameG (g.map (flipE k))) =
        (gs.filter (sameG g)).map (List.map (flipE k)) := by
      rw [List.filter_map]; congr 1; apply List.filter_congr; intro h _; simp [Function.comp_def, sameG_flip]
    have h2 : (gs.map (List.map (flipE k))).filter (fun h => !sameG (g.map (flipE k)) h) =
        (gs.filter (fun h => !sameG g h)).map (List.map (flipE k)) := by
      rw [List.filter_map]; congr 1; apply List.filter_congr; intro h _; simp [Function.comp_def, sameG_flip]
    rw [h1, h2, gatherGo_map k n, ← List.map_flatten]

theorem gDate_flip (k : Nat) (g : List Event) : gDate (g.map (flipE k)) = gDate g := by
  cases g <;> simp [gDate, flipE_date]
theorem gPhase_flip (k : Nat) (g : List Event) : gPhase (g.map (flipE k)) = gPhase g := by
  cases g <;> simp [gPhase, flipE_phase]

theorem blockGo_map (k : Nat) : ∀ (gs : List (List Event)) (acc : List (List (List Event))),
    blockGo (gs.map (List.map (flipE k))) (acc.map (List.map (List.map (flipE k)))) =
      (blockGo gs acc).map (List.map (List.map (flipE k)))
  | [], acc => by simp [blockGo, List.map_reverse]
  | g :: gs, [] => by
    have := blockGo_map k gs [[g]]
    simpa [blockGo] using this
  | g :: gs, b :: acc => by
    cases b with
    | nil =>
      have := blockGo_map k gs ([g] :: acc)
      simpa [blockGo] using this
    | cons h hs =>
      simp only [List.map_cons, blockGo, gDate_flip, gPhase_flip]
      split
      · have := blockGo_map k gs ((h :: hs ++ [g]) :: acc)
        simpa using this
      · have := blockGo_map k gs ([g] :: (h :: hs) :: acc)
        simpa using this

theorem schedule_flip (k : Nat) (es : List Event) (t : Nat) :
    blocks (schedule (es.map (flipE k)) t) = (blocks (schedule es t)).map (List.map (List.map (flipE k))) := by
  have hf : (es.map (flipE k)).filter (fun e => decide (date e ≤ t)) =
      (es.filter (fun e => decide (date e ≤ t))).map (flipE k) := by
    rw [List.filter_map]
    congr 1
    apply List.filter_congr
    intro e _
    simp [flipE_date]
  have := blockGo_map k (groups (sortE (es.filter (fun e => decide (date e ≤ t))))) []
  have hg := groupGo_map k (sortE (es.filter (fun e => decide (date e ≤ t)))) []
  simp only [List.map_nil, groups] at this hg
  simp only [blocks, schedule, groups, hf, sortE_map, hg, List.length_map, gatherGo_map]
  exact this

theorem run_weak (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event) (t k : Nat) :
    Le (runO U s amb (es.map (flipE k)) t) (runO U s amb es t) := by
  simp only [runO, runFrom, schedule_flip]
  generalize blocks (schedule es t) = bs
  suffices ∀ (E1 E2 : Eng), Le E1 E2 → Le ((bs.map (List.map (List.map (flipE k)))).foldl (stepBlock U) E1)
      (bs.foldl (stepBlock U) E2) from this _ _ ⟨⟨fun _ h => h, fun _ h => by simp [h]⟩,
        fun _ => ⟨fun h => ⟨h, rfl⟩, fun h => ⟨h, rfl, rfl⟩⟩⟩
  induction bs with
  | nil => intro _ _ h; exact h
  | cons b bs ih => intro E1 E2 h; exact ih _ _ (stepBlock_weak U k b E1 E2 h)

/-- **Monotonicity of uncertainty** (design § 6): holding one more event
(adding its blocker, with an operation-level doubt) never makes a unit
determined, and never changes a determined unit's value. -/
theorem uncertainty_monotone (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event)
    (t k : Nat) (a : Addr) (h : ((runO U s amb (es.map (flipE k)) t).u a).det = true) :
    ((runO U s amb es t).u a).det = true ∧
      ((runO U s amb es t).u a).v = ((runO U s amb (es.map (flipE k)) t).u a).v :=
  ((run_weak U s amb es t k).2 a).1 h

/-- **Typed monotonicity** (correction 7): less certainty in, less out,
component by component. Holding an event, or turning a held event's
content-only doubt into an operation-level one (`flipE` does both), never
makes a unit's existence, its value (content and structure) or its time
known, and never changes what is known. -/
theorem typed_monotone (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event)
    (t k : Nat) (a : Addr) :
    let E1 := runO U s amb (es.map (flipE k)) t
    let E2 := runO U s amb es t
    ((tstatus E1 a).e = true → (tstatus E2 a).e = true ∧ XEq (E2.u a).v (E1.u a).v) ∧
    ((E1.u a).det = true → (E2.u a).det = true ∧ (E2.u a).v = (E1.u a).v) ∧
    ((tstatus E1 a).t = true → (tstatus E2 a).t = true) := by
  have hl := run_weak U s amb es t k
  refine ⟨(hl.2 a).2, (hl.2 a).1, fun ht => ?_⟩
  have h1 : (covers (runO U s amb (es.map (flipE k)) t).sticky a || fcov (runO U s amb (es.map (flipE k)) t) a)
      = false := by
    simp only [tstatus, Bool.and_eq_true, Bool.not_eq_true'] at ht; simp [ht.1, ht.2]
  have h2 := LeT_free hl.1 a h1
  simp only [Bool.or_eq_false_iff] at h2
  simp [tstatus, h2.1, h2.2]

/-! ## Commutation -/

/-- The payload of an event. -/
def payload (e : Event) : List PE :=
  match e.op with
  | .reenact _ p => p
  | .insert _ p _ => p
  | _ => []

/-- Every unit a group may create lies in the universe. -/
def InU (U : List Addr) (g : List Event) : Prop :=
  ∀ e ∈ g, e.target ∈ U ∧ ∀ p ∈ payload e, e.target ++ p.rel ∈ U

/-- The concrete commutation check: both orders agree on the universe. -/
def ccommutes (U : List Addr) (s : St) (g h : List Event) : Bool :=
  U.all (fun a => cstepG U (cstepG U s g) h a == cstepG U (cstepG U s h) g a)

theorem isPre_drop : ∀ (t a : Addr), isPre t a = true → t ++ a.drop t.length = a
  | [], a, _ => rfl
  | _ :: _, [], h => by cases h
  | x :: xs, y :: ys, h => by
    simp only [isPre, Bool.and_eq_true, beq_iff_eq] at h
    obtain ⟨rfl, h⟩ := h
    simp [isPre_drop xs ys h]

theorem payAt_some (pay : List PE) (r : Addr) (x : List Nat × Option (List Nat)) (h : payAt pay r = some x) :
    r = [] ∨ ∃ p ∈ pay, p.rel = r := by
  unfold payAt at h
  split at h
  · rename_i p hp
    exact Or.inr ⟨p, List.mem_of_find?_eq_some hp, by simpa using List.find?_some hp⟩
  · split at h
    · rename_i hr; exact Or.inl (by simpa using hr)
    · cases h

theorem eff_absent (U : List Addr) (s : St) (e : Event) (a : Addr) (ha : a ∉ U) (hs : s a = absentV)
    (he : e.target ∈ U ∧ ∀ p ∈ payload e, e.target ++ p.rel ∈ U) : effOp s e a = absentV := by
  have hne : (a == e.target) = false := by
    cases h : (a == e.target) with
    | false => rfl
    | true => have : a = e.target := by simpa using h
              subst this; exact absurd he.1 ha
  have hpay : ∀ pay, payload e = pay → isPre e.target a = true → payAt pay (a.drop e.target.length) = none := by
    intro pay hp hpre
    cases hx : payAt pay (a.drop e.target.length) with
    | none => rfl
    | some x =>
      exfalso
      rcases payAt_some pay _ x hx with hr | ⟨p, hp', hr⟩
      · have := isPre_drop _ _ hpre
        rw [hr, List.append_nil] at this
        rw [← this] at ha; exact ha he.1
      · have := he.2 p (by rw [hp]; exact hp')
        rw [hr, isPre_drop _ _ hpre] at this; exact ha this
  unfold effOp
  cases hop : e.op with
  | reenact l p =>
    simp only
    split
    · rename_i hpre; rw [hpay p (by simp [payload, hop]) hpre, hs]; rfl
    · exact hs
  | insert l p an =>
    simp only
    split
    · rename_i hpre; rw [hpay p (by simp [payload, hop]) hpre]; exact hs
    · exact hs
  | replaceTitle n => simp [hne, hs]
  | commence => simp [hs, absentV]
  | repeal => simp only; split <;> simp [hs, absentV, endV, endL]
  | annul => simp only; split <;> simp [hs, absentV, endV, endL]
  | replaceText o n al => simp [hs, absentV, live]
  | repealText o al => simp [hs, absentV, live]
  | annulText o al => simp [hs, absentV, live]
  | unitWithOld f o => simp [hs]
  | unplacedEnd b => simp [hs]
  | simText rs us =>
    simp only; split
    · rw [simEff_dead s rs us a (by simp [hs, absentV, live]), hs]
    · exact hs

theorem cstepG_absent (U : List Addr) (g : List Event) (hg : InU U g) (a : Addr) (ha : a ∉ U) :
    ∀ s : St, s a = absentV → cstepG U s g a = absentV := by
  intro s hs
  unfold cstepG
  suffices ∀ (g' : List Event) (s s' : St), (∀ e ∈ g', e ∈ g) → s a = absentV → applyAll U s g' = some s' →
      s' a = absentV by
    cases h : applyAll U s g with
    | none => exact hs
    | some s' => exact this g s s' (fun _ x => x) hs h
  intro g'
  induction g' with
  | nil => intro s s' _ hs h; simp [applyAll] at h; rw [← h]; exact hs
  | cons e es ih =>
    intro s s' hm hs h
    simp only [applyAll] at h
    split at h
    · cases h
    · exact ih _ s' (fun x hx => hm x (List.mem_cons_of_mem _ hx))
        (eff_absent U s e a ha hs (hg e (hm e (List.mem_cons_self)))) h

/-- **Commutation** (design § 3): when two instructions agree in both orders
on every unit of the universe, they agree everywhere, so the order between
them is immaterial (the universe holds every unit and payload address). -/
theorem commute_irrelevant (U : List Addr) (s : St) (g h : List Event)
    (hs : ∀ a, a ∉ U → s a = absentV) (hg : InU U g) (hh : InU U h) (hc : ccommutes U s g h = true) :
    ∀ a, cstepG U (cstepG U s g) h a = cstepG U (cstepG U s h) g a := by
  intro a
  by_cases ha : a ∈ U
  · simpa using List.all_eq_true.1 hc a ha
  · rw [cstepG_absent U h hh a ha _ (cstepG_absent U g hg a ha s (hs a ha)),
      cstepG_absent U g hg a ha _ (cstepG_absent U h hh a ha s (hs a ha))]

/-! ## The lifecycle (design § 2) -/

/-- The transitions of design § 2, and the two the model notes add: an
insertion into a unit in force is inserted and commenced at once; a
re-enactment of an ancestor re-occupies a repealed or never-commenced
address. -/
inductive Trans : Life → Life → Prop
  | refl (l : Life) : Trans l l
  | insert : Trans .absent .awaiting
  | insertInForce : Trans .absent .inForce
  | commence : Trans .awaiting .inForce
  | neverCommenced : Trans .awaiting .never
  | repeal : Trans .inForce .repealed
  | reoccupy (l l' : Life) : (l = .repealed ∨ l = .never) → live l' = true → Trans l l'

/-- Coherent states: nothing in force under a unit awaiting commencement,
nothing under an absent unit. -/
def Coh (s : St) : Prop :=
  ∀ p a, isPre p a = true → ((s p).life = .awaiting → (s a).life ≠ .inForce) ∧
    ((s p).life = .absent → (s a).life = .absent)

theorem trans_endL (l : Life) : Trans l (endL l) := by
  cases l <;> simp [endL] <;> first | exact Trans.refl _ | exact Trans.neverCommenced | exact Trans.repeal

theorem trans_into_live (l l' : Life) (hl' : live l' = true) (hc : l' = .awaiting → l ≠ .inForce) : Trans l l' := by
  cases l' <;> simp [live] at hl'
  · cases l
    · exact Trans.insert
    · exact Trans.refl _
    · exact absurd rfl (hc rfl)
    · exact Trans.reoccupy _ _ (Or.inl rfl) rfl
    · exact Trans.reoccupy _ _ (Or.inr rfl) rfl
  · cases l
    · exact Trans.insertInForce
    · exact Trans.commence
    · exact Trans.refl _
    · exact Trans.reoccupy _ _ (Or.inl rfl) rfl
    · exact Trans.reoccupy _ _ (Or.inr rfl) rfl

/-- **Lifecycle** (design § 2): on a coherent state, an applied operation
moves every unit only along the transitions of `Trans`. -/
theorem lifecycle_wf (U : List Addr) (s : St) (e : Event) (a : Addr) (hpre : preOp U s e = none) (hc : Coh s) :
    Trans (s a).life (effOp s e a).life := by
  unfold effOp
  cases hop : e.op with
  | reenact l p =>
    have hlive : live (s e.target).life = true := by
      unfold preOp at hpre; rw [hop] at hpre
      simp only [illScoped, unplaced, Bool.false_eq_true, ite_false] at hpre
      split at hpre
      · cases hpre
      · split at hpre
        · cases hpre
        · rename_i h; simpa using h
    simp only
    split
    · rename_i hpre'
      split
      · exact trans_into_live _ _ hlive (fun hw hf => (hc e.target a hpre').1 hw hf)
      · exact trans_endL _
    · exact Trans.refl _
  | insert l p an =>
    have hpl : (s e.target).life = .absent ∧ live (s (parent e.target)).life = true := by
      unfold preOp at hpre; rw [hop] at hpre
      simp only [illScoped, unplaced, Bool.false_eq_true, ite_false] at hpre
      split at hpre
      · cases hpre
      · split at hpre
        · cases hpre
        · rename_i h1 h2; exact ⟨by simpa using h1, by simpa using h2⟩
    simp only
    split
    · rename_i hpre'
      split
      · have := (hc e.target a hpre').2 hpl.1
        rw [this]; exact trans_into_live _ _ hpl.2 (by simp)
      · exact Trans.refl _
    · exact Trans.refl _
  | replaceText o n al => simp only; split <;> exact Trans.refl _
  | repealText o al => simp only; split <;> exact Trans.refl _
  | annulText o al => simp only; split <;> exact Trans.refl _
  | unitWithOld f o => exact Trans.refl _
  | unplacedEnd b => exact Trans.refl _
  | simText rs us =>
    simp only; split
    · rw [(simEff_x s rs us a).1]; exact Trans.refl _
    · exact Trans.refl _
  | replaceTitle n => simp only; split <;> exact Trans.refl _
  | repeal => simp only; split
              · exact trans_endL _
              · exact Trans.refl _
  | annul => simp only; split
             · exact trans_endL _
             · exact Trans.refl _
  | commence =>
    simp only; split
    · rename_i h; simp only [Bool.and_eq_true, beq_iff_eq] at h; rw [h.2]; exact Trans.commence
    · exact Trans.refl _



/-! ## Structural ownership (notes of 2026-12-18) -/

theorem contains_mem {l : List Addr} {a : Addr} : l.contains a = true ↔ a ∈ l := by
  simp [List.contains_iff_exists_mem_beq]

/-- An undisputed fragment with words has one owner, whatever the resolution. -/
theorem undisputed_owner (f : Frag) (h : fragDisputed f = false) (ht : f.toks.isEmpty = false)
    (o1 o2 : Addr) (h1 : o1 ∈ f.owners) (h2 : o2 ∈ f.owners) : o1 = o2 := by
  have h' : (f.owners.any (fun o => f.owners.any (· != o))) = false := by
    simpa [fragDisputed, ht] using h
  apply Classical.byContradiction
  intro hne
  have : (f.owners.any (fun o => f.owners.any (· != o))) = true :=
    List.any_eq_true.2 ⟨o1, h1, List.any_eq_true.2 ⟨o2, h2, by simpa [bne_iff_ne] using Ne.symm hne⟩⟩
  rw [this] at h'; cases h'

/-- **Own texts** (structure uncertainty): two resolutions of a split give a
unit the same own text unless it may own a disputed fragment (`ownDet`). -/
theorem own_text_sound : ∀ (sp : List Frag) (r1 r2 : List Addr) (u : Addr), resolves sp r1 = true →
    resolves sp r2 = true → ownDet sp u = true → ownText sp r1 u = ownText sp r2 u
  | [], [], [], _, _, _, _ => rfl
  | [], _ :: _, _, _, h, _, _ => by simp [resolves] at h
  | [], [], _ :: _, _, _, h, _ => by simp [resolves] at h
  | _ :: _, [], _, _, h, _, _ => by simp [resolves] at h
  | _ :: _, _ :: _, [], _, _, h, _ => by simp [resolves] at h
  | f :: fs, o1 :: os1, o2 :: os2, u, h1, h2, hd => by
    simp only [resolves, Bool.and_eq_true] at h1 h2
    have hd' : disputed (f :: fs) u = false := by simpa [ownDet] using hd
    simp only [disputed, List.any_cons, Bool.or_eq_false_iff] at hd'
    have ih := own_text_sound fs os1 os2 u h1.2 h2.2 (by simp only [ownDet, disputed, hd'.2]; rfl)
    simp only [ownText]; rw [ih]; congr 1
    have m1 := contains_mem.1 h1.1
    have m2 := contains_mem.1 h2.1
    cases ht : f.toks.isEmpty with
    | true => simp only [List.isEmpty_iff] at ht; simp [ht]
    | false =>
      cases hf : fragDisputed f with
      | false => rw [undisputed_owner f hf ht o1 o2 m1 m2]
      | true =>
        have hu : u ∉ f.owners := fun hm => by
          have := hd'.1; rw [hf, contains_mem.2 hm] at this; cases this
        have n1 : (o1 == u) = false := by simp only [beq_eq_false_iff_ne, ne_eq]; intro h; subst h; exact hu m1
        have n2 : (o2 == u) = false := by simp only [beq_eq_false_iff_ne, ne_eq]; intro h; subst h; exact hu m2
        simp [n1, n2]

/-- **Full texts**: two resolutions give a unit the same full text (own words,
children, closing words, in document order) when every disputed fragment's
possible owners lie all inside its subtree or all outside (`fullFixed`). -/
theorem full_text_sound : ∀ (sp : List Frag) (r1 r2 : List Addr) (u : Addr), resolves sp r1 = true →
    resolves sp r2 = true → fullFixed sp u = true → fullText sp r1 u = fullText sp r2 u
  | [], [], [], _, _, _, _ => rfl
  | [], _ :: _, _, _, h, _, _ => by simp [resolves] at h
  | [], [], _ :: _, _, _, h, _ => by simp [resolves] at h
  | _ :: _, [], _, _, h, _, _ => by simp [resolves] at h
  | _ :: _, _ :: _, [], _, _, h, _ => by simp [resolves] at h
  | f :: fs, o1 :: os1, o2 :: os2, u, h1, h2, hd => by
    simp only [resolves, Bool.and_eq_true] at h1 h2
    simp only [fullFixed, List.all_cons, Bool.and_eq_true] at hd
    have ih := full_text_sound fs os1 os2 u h1.2 h2.2 (by simp [fullFixed, hd.2])
    simp only [fullText]; rw [ih]; congr 1
    have m1 := contains_mem.1 h1.1
    have m2 := contains_mem.1 h2.1
    cases ht : f.toks.isEmpty with
    | true => simp only [List.isEmpty_iff] at ht; simp [ht]
    | false =>
      cases hf : fragDisputed f with
      | false => rw [undisputed_owner f hf ht o1 o2 m1 m2]
      | true =>
        have hd1 := hd.1
        simp only [hf, Bool.not_true, Bool.false_or, Bool.or_eq_true, List.all_eq_true] at hd1
        rcases hd1 with hin | hout
        · rw [hin o1 m1, hin o2 m2]
        · have a1 := hout o1 m1; have a2 := hout o2 m2
          simp only [Bool.not_eq_true'] at a1 a2
          rw [a1, a2]

/-- The split's reading: the first possible owner of every fragment. -/
def firstOwners (sp : List Frag) : List Addr := sp.map (fun f => f.owners.headD [])

theorem firstOwners_resolves : ∀ sp : List Frag, (∀ f ∈ sp, f.owners ≠ []) → resolves sp (firstOwners sp) = true
  | [], _ => rfl
  | f :: fs, h => by
    simp only [firstOwners, List.map_cons, resolves, Bool.and_eq_true]
    refine ⟨?_, firstOwners_resolves fs (fun g hg => h g (List.mem_cons_of_mem _ hg))⟩
    have hne := h f List.mem_cons_self
    cases ho : f.owners with
    | nil => exact absurd ho hne
    | cons x xs => simp

/-- **Own texts, exactly**: a possible owner of a disputed fragment has two
resolutions with different own texts, so the engine's rule is the sound one
that loses nothing (it cannot report such a unit determined). -/
theorem own_text_tight : ∀ (sp : List Frag) (u : Addr), (∀ f ∈ sp, f.owners ≠ []) → disputed sp u = true →
    ∃ r1 r2, resolves sp r1 = true ∧ resolves sp r2 = true ∧ ownText sp r1 u ≠ ownText sp r2 u
  | [], _, _, h => by simp [disputed] at h
  | f :: fs, u, hne, h => by
    have hne' : ∀ g ∈ fs, g.owners ≠ [] := fun g hg => hne g (List.mem_cons_of_mem _ hg)
    simp only [disputed, List.any_cons, Bool.or_eq_true, Bool.and_eq_true] at h
    by_cases hh : fragDisputed f = true ∧ f.owners.contains u = true
    · obtain ⟨hf, hu⟩ := hh
      have hum := contains_mem.1 hu
      -- another owner than u
      have : ∃ o ∈ f.owners, o ≠ u := by
        simp only [fragDisputed, Bool.and_eq_true, List.any_eq_true, bne_iff_ne, ne_eq] at hf
        obtain ⟨_, x, hx, y, hy, hxy⟩ := hf
        by_cases hxu : x = u
        · subst hxu; exact ⟨y, hy, hxy⟩
        · exact ⟨x, hx, hxu⟩
      obtain ⟨o, ho, hou⟩ := this
      have ht : f.toks ≠ [] := by
        simp only [fragDisputed, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff] at hf
        exact hf.1
      refine ⟨u :: firstOwners fs, o :: firstOwners fs, ?_, ?_, ?_⟩
      · simp [resolves, hum, firstOwners_resolves fs hne']
      · simp [resolves, ho, firstOwners_resolves fs hne']
      · intro heq
        simp only [ownText, beq_self_eq_true, ite_true] at heq
        have hou' : (o == u) = false := by simpa using hou
        rw [hou'] at heq
        simp only [Bool.false_eq_true, ite_false, List.nil_append] at heq
        have := congrArg List.length heq
        simp only [List.length_append] at this
        have : f.toks.length = 0 := by omega
        exact ht (List.eq_nil_of_length_eq_zero this)
    · have hd : disputed fs u = true := by
        rcases h with h | h
        · exact absurd h hh
        · simpa [disputed] using h
      obtain ⟨r1, r2, h1, h2, hne2⟩ := own_text_tight fs u hne' hd
      have hm : (f.owners.headD []) ∈ f.owners := by
        cases ho : f.owners with
        | nil => exact absurd ho (hne f List.mem_cons_self)
        | cons x xs => simp
      refine ⟨f.owners.headD [] :: r1, f.owners.headD [] :: r2, ?_, ?_, ?_⟩
      · have hm' : f.owners.head?.getD [] ∈ f.owners := by simpa using hm
        simp [resolves, hm', h1]
      · have hm' : f.owners.head?.getD [] ∈ f.owners := by simpa using hm
        simp [resolves, hm', h2]
      · intro heq; simp only [ownText, List.append_cancel_left_eq] at heq; exact hne2 heq

/-- **Full texts, exactly**: when a disputed fragment's possible owners lie
both inside and outside a unit's subtree, two resolutions give it different
full texts, so `fullFixed` is the precise condition. -/
theorem full_text_tight : ∀ (sp : List Frag) (u : Addr), (∀ f ∈ sp, f.owners ≠ []) → fullFixed sp u = false →
    ∃ r1 r2, resolves sp r1 = true ∧ resolves sp r2 = true ∧ fullText sp r1 u ≠ fullText sp r2 u
  | [], _, _, h => by simp [fullFixed] at h
  | f :: fs, u, hne, h => by
    have hne' : ∀ g ∈ fs, g.owners ≠ [] := fun g hg => hne g (List.mem_cons_of_mem _ hg)
    have hm : (f.owners.headD []) ∈ f.owners := by
      cases ho : f.owners with
      | nil => exact absurd ho (hne f List.mem_cons_self)
      | cons x xs => simp
    simp only [fullFixed, List.all_cons, Bool.and_eq_false_iff] at h
    by_cases hh : (!fragDisputed f || f.owners.all (isPre u) || f.owners.all (fun o => !isPre u o)) = false
    · simp only [Bool.or_eq_false_iff, Bool.not_eq_false', List.all_eq_false, Bool.not_eq_true',
        Bool.not_eq_false] at hh
      obtain ⟨⟨hf, ⟨i, hi, hin⟩⟩, ⟨o, ho, hout⟩⟩ := hh
      have ht : f.toks ≠ [] := by
        simp only [fragDisputed, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff] at hf
        exact hf.1
      refine ⟨o :: firstOwners fs, i :: firstOwners fs, ?_, ?_, ?_⟩
      · simp [resolves, ho, firstOwners_resolves fs hne']
      · simp [resolves, hi, firstOwners_resolves fs hne']
      · intro heq
        simp only [fullText, hout, hin, ite_true, Bool.false_eq_true, ite_false, List.nil_append] at heq
        have := congrArg List.length heq
        simp only [List.length_append] at this
        have : f.toks.length = 0 := by omega
        exact ht (List.eq_nil_of_length_eq_zero this)
    · have hd : fullFixed fs u = false := by
        rcases h with h | h
        · exact absurd h hh
        · simpa [fullFixed] using h
      obtain ⟨r1, r2, h1, h2, hne2⟩ := full_text_tight fs u hne' hd
      refine ⟨f.owners.headD [] :: r1, f.owners.headD [] :: r2, ?_, ?_, ?_⟩
      · have hm' : f.owners.head?.getD [] ∈ f.owners := by simpa using hm
        simp [resolves, hm', h1]
      · have hm' : f.owners.head?.getD [] ∈ f.owners := by simpa using hm
        simp [resolves, hm', h2]
      · intro heq; simp only [fullText, List.append_cancel_left_eq] at heq; exact hne2 heq

/-- A base read from a split under a resolution: lifecycles and titles as
given, own texts the fragments the resolution gives each unit. -/
def stOf (L : Addr → Life × Option (List Nat)) (sp : List Frag) (r : List Addr) : St :=
  fun a => ⟨(L a).1, ownText sp r a, (L a).2⟩

theorem ambOf_none (sp : List Frag) (a : Addr) (h : ownB (ambOf sp) a = []) : ownDet sp a = true := by
  cases hd : disputed sp a with
  | false => simp [ownDet, hd]
  | true =>
    exfalso
    simp only [disputed, List.any_eq_true, Bool.and_eq_true] at hd
    obtain ⟨f, hf, hfd, ha⟩ := hd
    have hmem : (a, (f.owners.headD [], f.owners.length)) ∈ ambOf sp := by
      simp only [ambOf, List.mem_flatMap]
      exact ⟨f, hf, by simp [hfd, contains_mem.1 ha]⟩
    simp only [ownB, List.map_eq_nil_iff, List.filter_eq_nil_iff] at h
    simpa using h _ hmem

/-- **Ownership** (notes of 2026-12-18): for every resolution of a split's
disputed ownership (`r`) and every completion of the events, a unit the engine
reports determined, run from the split's own reading (`r0`) with its
ownership (`ambOf`), has its reported value. So a possible owner of disputed
words is never reported determined on the strength of the split alone
(`owner_undetermined`); only an overwrite can determine it
(`replacement_resolves`). -/
theorem ownership_sound (U : List Addr) (L : Addr → Life × Option (List Nat)) (sp : List Frag)
    (r0 r : List Addr) (es : List Event) (t : Nat) (c : St)
    (h0 : resolves sp r0 = true) (h1 : resolves sp r = true)
    (h : Completes U (initO (stOf L sp r0) (ambOf sp)) (blocks (schedule es t)) (stOf L sp r) c) :
    ∀ a, ((runO U (stOf L sp r0) (ambOf sp) es t).u a).det = true →
      c a = ((runO U (stOf L sp r0) (ambOf sp) es t).u a).v :=
  owner_base_sound U (stOf L sp r0) (stOf L sp r) (ambOf sp) es t c (fun _ => ⟨rfl, rfl⟩)
    (fun a ha => by simp [stOf, own_text_sound sp r r0 a h1 h0 (ambOf_none sp a ha)]) h

theorem owner_undetermined (sp : List Frag) (s : St) (a : Addr) (h : disputed sp a = true) :
    ((initO s (ambOf sp)).u a).det = false ∧ ((initO s (ambOf sp)).u a).ex = true := by
  refine ⟨?_, rfl⟩
  cases hb : (ownB (ambOf sp) a).isEmpty with
  | false => simp [initO, hb]
  | true =>
    have := ambOf_none sp a (List.isEmpty_iff.1 hb)
    simp [ownDet, h] at this

/-- **The parent's full text** at the split: where the engine reports a unit's
full text determined (`fullDet`), it is the same under every resolution,
provided each disputed fragment's possible owners form a chain under the
first (its top) and lie in the universe. -/
theorem full_det_sound (U : List Addr) (s : St) (sp : List Frag) (a : Addr)
    (hchain : ∀ f ∈ sp, fragDisputed f = true → ∀ o ∈ f.owners, isPre (f.owners.headD []) o = true)
    (hU : ∀ f ∈ sp, ∀ o ∈ f.owners, o ∈ U) (hd : fullDet U (initO s (ambOf sp)) a = true) :
    ∀ r1 r2, resolves sp r1 = true → resolves sp r2 = true → fullText sp r1 a = fullText sp r2 a := by
  intro r1 r2 h1 h2
  apply full_text_sound sp r1 r2 a h1 h2
  simp only [fullFixed, List.all_eq_true]
  intro f hf
  cases hfd : fragDisputed f with
  | false => simp
  | true =>
    simp only [Bool.not_true, Bool.false_or, Bool.or_eq_true, List.all_eq_true, Bool.not_eq_true']
    by_cases htop : isPre a (f.owners.headD []) = true
    · exact Or.inl (fun o ho => isPre_trans _ _ _ htop (hchain f hf hfd o ho))
    · refine Or.inr (fun o ho => ?_)
      cases hin : isPre a o with
      | false => rfl
      | true =>
        exfalso
        have hsub : o ∈ subtree U a := List.mem_filter.2 ⟨hU f hf o ho, hin⟩
        have hb := List.all_eq_true.1 hd o hsub
        have hmem : (o, (f.owners.headD [], f.owners.length)) ∈ ambOf sp := by
          simp only [ambOf, List.mem_flatMap]
          exact ⟨f, hf, by simp [hfd, ho]⟩
        have hk : Blk.owner (f.owners.headD []) f.owners.length ∈ ownB (ambOf sp) o := by
          simp only [ownB, List.mem_map, List.mem_filter]
          exact ⟨_, ⟨hmem, by simp⟩, rfl⟩
        have hne : (ownB (ambOf sp) o).isEmpty = false := by
          cases h' : ownB (ambOf sp) o with
          | nil => rw [h'] at hk; cases hk
          | cons _ _ => rfl
        simp only [initO, hne, Bool.false_or, Bool.and_eq_true, List.all_eq_true] at hb
        have := hb.2 _ hk
        simp only [chainIn, Bool.and_eq_true] at this
        exact htop this.1.1


/-! ## Typed uncertainty (correction 7, docs/design/mt-p21-typed-uncertainty.md)

A unit's status is five components (`tstatus`, `kOf`): existence (E: the
engine's `ex`), content (C), structure (S: owner blockers, a refused label),
time (T: no unresolved time covers it) and completeness (K: a label). -/

/-- C and S known together are the determined value. -/
theorem cs_det (E : Eng) (a : Addr) (hc : (tstatus E a).c = true) (hs : (tstatus E a).s = true) :
    (E.u a).det = true := by
  simp only [tstatus] at hc hs
  cases hd : (E.u a).det with
  | true => rfl
  | false =>
    exfalso
    rw [hd] at hc
    simp only [Bool.false_or, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff,
      List.all_eq_true] at hc hs
    obtain ⟨⟨_, hne⟩, hall⟩ := hc
    obtain ⟨k, hk⟩ := List.exists_mem_of_ne_nil _ hne
    have h1 := hall k hk
    have h2 := hs k hk
    rw [h1] at h2; cases h2

/-- **Typed soundness** (design § 3, `typed_sound`): every component the
engine reports known agrees across every concrete run it stands for (every
typed completion, every payload resolution, every base its ownership
input allows): a known existence fixes the lifecycle and title; known
content and structure fix the value; an open time leaves existence and
value unknown. `uncertainty_sound` is the value component. -/
theorem typed_sound (U : List Addr) (s c0 : St) (amb : List (Addr × (Addr × Nat))) (es : List Event)
    (t : Nat) (c : St) (hx : ∀ a, XEq (c0 a) (s a)) (heq : ∀ a, ownB amb a = [] → c0 a = s a)
    (h : Completes U (initO s amb) (blocks (schedule es t)) c0 c) (a : Addr) :
    let E := runO U s amb es t
    ((tstatus E a).e = true → XEq (c a) (E.u a).v) ∧
    ((tstatus E a).c = true → (tstatus E a).s = true → c a = (E.u a).v) ∧
    ((tstatus E a).t = false → (tstatus E a).e = false ∧ (E.u a).det = false) := by
  have hR : R (initO s amb) c0 := fun a ha => by
    simp only [initO, List.isEmpty_iff] at ha; exact heq a ha
  have hX : RX (initO s amb) c0 := fun a _ => hx a
  have hI : Inv (initO s amb) := fun a ha => by simp [initO, covers] at ha
  obtain ⟨hW, hIW⟩ := init_W s c0 amb hx heq
  obtain ⟨h1, h2, h3, _, h5⟩ := completes_sound U _ _ c0 c hR hX hI hW hIW h
  refine ⟨fun he => h2 a he, fun hc hs => h1 a (cs_det _ a hc hs), fun ht => ?_⟩
  have hcv : (covers (runO U s amb es t).sticky a || fcov (runO U s amb es t) a) = true := by
    simp only [tstatus, Bool.and_eq_false_iff, Bool.not_eq_false'] at ht; simpa [Bool.or_eq_true] using ht
  simp only [Bool.or_eq_true] at hcv
  rcases hcv with hcv | hcv
  · obtain ⟨hd, hx⟩ := h3 a hcv
    exact ⟨by simpa [tstatus] using hx, hd⟩
  · obtain ⟨hd, hx⟩ := h5.2 a hcv
    exact ⟨by simpa [tstatus] using hx, hd⟩

/-- **The three dimensions** (A3 Phase 2.2): whatever the engine reports
known of a unit's existence (live or not), its wording (text and title) and
its entry into force (not yet, in force, no longer, never) holds in every
concrete run it stands for. They are separate: an unresolved commencement
leaves a unit's wording and existence known and its entry into force not
(`force_doubt_exact`). -/
theorem dims_sound (U : List Addr) (s c0 : St) (amb : List (Addr × (Addr × Nat))) (es : List Event)
    (t : Nat) (c : St) (hx : ∀ a, XEq (c0 a) (s a)) (heq : ∀ a, ownB amb a = [] → c0 a = s a)
    (h : Completes U (initO s amb) (blocks (schedule es t)) c0 c) (a : Addr) :
    let E := runO U s amb es t
    ((dims E a).existence = true → live (c a).life = live (E.u a).v.life) ∧
    ((dims E a).wording = true → (c a).text = (E.u a).v.text ∧ (c a).title = (E.u a).v.title) ∧
    ((dims E a).force = true → forceOf (c a).life = forceOf (E.u a).v.life) := by
  have hR : R (initO s amb) c0 := fun a ha => by
    simp only [initO, List.isEmpty_iff] at ha; exact heq a ha
  have hX : RX (initO s amb) c0 := fun a _ => hx a
  have hI : Inv (initO s amb) := fun a ha => by simp [initO, covers] at ha
  obtain ⟨hW, hIW⟩ := init_W s c0 amb hx heq
  obtain ⟨_, h2, _, h4, _⟩ := completes_sound U _ _ c0 c hR hX hI hW hIW h
  refine ⟨fun he => ?_, fun hw => ⟨(h4 a hw).1, (h4 a hw).2.1⟩, fun hf => congrArg forceOf (h2 a hf).1⟩
  simp only [dims, Bool.or_eq_true] at he
  rcases he with he | he
  · exact congrArg live (h2 a he).1
  · exact (h4 a he).2.2

/-- A content-only hold is a `markK` (no unresolved time). -/
theorem estepG_held (U : List Addr) d (E : Eng) (g : List Event) (a : Addr) (hu : gUnc g = true)
    (hk : keepG g a = true) : estepG U d E g = markK E (targets g) (keepG g) (heldBlk g) d := by
  simp [estepG, hu, keepG_dated g a hk, foG_dated g (keepG_dated g a hk)]

/-- **Content recovery** (design § 4, `content_recovery`): a content-only
hold of a unit leaves its existence known, so a later certain, dated
re-enactment of the unit itself determines it, with no ancestor's
re-enactment needed (the § 140 shape). -/
theorem content_recovery (U : List Addr) d d' (E : Eng) (g : List Event) (e : Event) (lbl : Nat) (pay : List PE)
    (hu : gUnc g = true) (hk : keepG g e.target = true) (hex : (E.u e.target).ex = true)
    (hs : covers E.sticky e.target = false) (hlive : live (E.u e.target).v.life = true)
    (hop : e.op = .reenact lbl pay) (hc : e.certain = true) (heff : e.eff.isSome = true) (hpre : e.pre = false)
    (hlab : lastLabel e.target = some lbl) (hown : payOwn pay [] = none) (hfc : fcov E e.target = false) :
    ((stepN U d E g).u e.target).ex = true ∧ ((estepG U d' (stepN U d E g) [e]).u e.target).det = true := by
  obtain ⟨g', hp, hst0⟩ : ∃ g', g'.Perm g ∧ estepI U d E g = estepG U d E g' := by
    by_cases hl : g.length ≤ 1
    · exact ⟨g, List.Perm.refl g, estepI_short U d E g hl⟩
    · exact ⟨icanon g, icanon_perm g, estepI_held U d E g hl hu⟩
  have hu' : gUnc g' = true := by rw [gUnc_perm hp]; exact hu
  have hk' : keepG g' e.target = true := by rw [keepG_perm hp]; exact hk
  have hst : stepN U d E g = norm U (markK E (targets g') (keepG g') (heldBlk g') d) := by
    simp only [stepN, hst0, estepG_held U d E g' e.target hu' hk']
  have hex1 : ((stepN U d E g).u e.target).ex = true := by
    rw [hst, norm_u, markK_ex]; split <;> simp [hex, hk', hs]
  refine ⟨hex1, ?_⟩
  have hs1 : covers (stepN U d E g).sticky e.target = false := by rw [hst, norm_sticky, markK_sticky]; exact hs
  have hl1 : live ((stepN U d E g).u e.target).v.life = true := by rw [hst, norm_u, markK_v]; exact hlive
  have hp : (payAt pay (e.target.drop e.target.length)).isSome = true := by
    obtain ⟨t0, h0⟩ := payAt_nil pay; simp [h0]
  exact (replacement_resolves U d' _ e lbl pay e.target hop hc heff hpre hex1 hl1 hlab (isPre_refl _) hp
    (by simpa using hown) hs1 (by rw [hst, norm_fcov, markK_fcov]; exact hfc)).1

/-- **Existence is not recovered by "helyébe"** (design § 4,
`existence_not_recovered_by_replace`): with the existence of a unit
unknown, a re-enactment of the unit itself determines neither its existence
nor its value (it is held, `input`; the model notes' counterexample,
`witness_existence`). -/
theorem existence_not_recovered_by_replace (U : List Addr) d (E : Eng) (e : Event) (lbl : Nat) (pay : List PE)
    (hop : e.op = .reenact lbl pay) (hex : (E.u e.target).ex = false) :
    ((estepG U d E [e]).u e.target).ex = false ∧ ((estepG U d E [e]).u e.target).det = false := by
  have hd : (E.u e.target).det = false ∨ True := Or.inr trivial
  have hcov : covers (targets [e]) e.target = true := by simp [covers, targets, isPre_refl]
  unfold estepG
  cases hu : gUnc [e] with
  | true =>
    have hf : foG [e] = false := by simp [foG, foEv, isCommence, hop]
    simp only [ite_true, hf, Bool.false_eq_true, ite_false]
    split <;> simp [markK_det, markK_ex, hcov, hex]
  | false =>
    have hr : ready U E e = false := by simp [ready, hop, lifeOp, hex]
    simp only [Bool.false_eq_true, ite_false, tryG, hr, Bool.not_false, ite_true]
    simp [markU_det, markU_ex, hcov]

theorem tryG_recover (U : List Addr) d : ∀ (g : List Event) (E E' : Eng) (a : Addr), tryG U d E g = .ok E' →
    ((E.u a).det = false → (E'.u a).det = true → ∃ e ∈ g, ow e a = true ∧ owTop e a = none) ∧
    ((E.u a).ex = false → (E'.u a).ex = true → ∃ e ∈ g, ow e a = true)
  | [], E, E', a, h => by
    simp [tryG] at h; subst h
    exact ⟨fun h1 h2 => (by rw [h1] at h2; cases h2), fun h1 h2 => (by rw [h1] at h2; cases h2)⟩
  | e :: es, E, E', a, h => by
    simp only [tryG] at h
    split at h
    · cases h
    · split at h
      · cases h
      · obtain ⟨ih1, ih2⟩ := tryG_recover U d es _ _ a h
        constructor
        · intro h1 h2
          cases h3 : ((aApply E e d).u a).det with
          | false => obtain ⟨x, hx, hw⟩ := ih1 h3 h2; exact ⟨x, List.mem_cons_of_mem _ hx, hw⟩
          | true =>
            refine ⟨e, List.mem_cons_self, ?_⟩
            cases hp : isPre e.target a with
            | false => rw [aApply_out E e d a hp, h1] at h3; cases h3
            | true =>
              rw [aApply_det E e d a hp] at h3
              cases hw : ow e a with
              | false => rw [hw, h1] at h3; simp at h3
              | true =>
                rw [hw] at h3
                simp only [ite_true, Bool.and_eq_true, Option.isNone_iff_eq_none] at h3
                exact ⟨rfl, h3.1⟩
        · intro h1 h2
          cases h3 : ((aApply E e d).u a).ex with
          | false => obtain ⟨x, hx, hw⟩ := ih2 h3 h2; exact ⟨x, List.mem_cons_of_mem _ hx, hw⟩
          | true =>
            refine ⟨e, List.mem_cons_self, ?_⟩
            cases hp : isPre e.target a with
            | false => rw [aApply_out E e d a hp, h1] at h3; cases h3
            | true =>
              rw [aApply_ex E e d a hp, h1] at h3
              simp at h3; exact h3.1

/-- **Recovery soundness** (only justified components are cleared): a step
makes a unit's value known only through an applied, certain group that
overwrites the unit with a payload unit whose own text it establishes, and
its existence only through an applied group that overwrites it
(a re-enactment of it or of an ancestor, an insertion). Holds, refusals,
`input` and conflicts never clear anything. -/
theorem recovery_sound (U : List Addr) d (E : Eng) (g : List Event) (a : Addr) :
    ((E.u a).det = false → ((estepG U d E g).u a).det = true →
      gUnc g = false ∧ ∃ e ∈ g, ow e a = true ∧ owTop e a = none) ∧
    ((E.u a).ex = false → ((estepG U d E g).u a).ex = true → gUnc g = false ∧ ∃ e ∈ g, ow e a = true) := by
  unfold estepG
  cases hu : gUnc g with
  | true =>
    simp only [ite_true]
    constructor
    · intro h1 h2; exfalso
      split at h2
      · simp [markF_det, h1] at h2
      · split at h2 <;> simp [markK_det, h1] at h2
    · intro h1 h2; exfalso
      split at h2
      · simp [markF_ex, h1] at h2
      · split at h2 <;> simp [markK_ex, h1] at h2
  | false =>
    simp only [Bool.false_eq_true, ite_false]
    split
    · rename_i E' ht
      obtain ⟨r1, r2⟩ := tryG_recover U d g E E' a ht
      exact ⟨fun h1 h2 => ⟨by trivial, r1 h1 h2⟩, fun h1 h2 => ⟨by trivial, r2 h1 h2⟩⟩
    · constructor
      · intro h1 h2; simp [markK_det, h1] at h2
      · intro h1 h2; simp [markK_ex, h1] at h2
    · constructor
      · intro h1 h2; simp [markU_det, h1] at h2
      · intro h1 h2; simp [markU_ex, h1] at h2

/-- A text substitution never resolves content (the mutant "REPLACE_TEXT
resolving C"): it needs the prior content, and overwrites nothing. -/
theorem replace_text_no_recovery (U : List Addr) d (E : Eng) (g : List Event) (a : Addr)
    (ht : ∀ e ∈ g, wordOp e.op = true) (h : (E.u a).det = false) : ((estepG U d E g).u a).det = false := by
  cases h2 : ((estepG U d E g).u a).det with
  | false => rfl
  | true =>
    obtain ⟨_, e, he, hw, _⟩ := (recovery_sound U d E g a).1 h h2
    have := ht e he
    cases hop : e.op <;> simp [hop, wordOp] at this <;> simp [ow, hop] at hw

/-- **Frame preservation**: a step changes no unit outside its group's
targets' subtrees, whatever its outcome. -/
theorem typed_frame (U : List Addr) d (E : Eng) (g : List Event) (a : Addr)
    (ha : covers (targets g) a = false) : (estepG U d E g).u a = E.u a := by
  cases hu : gUnc g with
  | false => exact (estepG_frame U d E g hu).2 a ha
  | true =>
    simp only [estepG, hu, ite_true]
    split
    · have hs : fScope g a = false := by
        cases hf : fScope g a with
        | false => rfl
        | true => rw [fScope_covers g a hf] at ha; cases ha
      exact markF_out E g d a hs
    · split <;> simp [markK, ha]

theorem addB_mem (bs : List Blk) (b k : Blk) (h : k ∈ bs) : k ∈ addB bs b := by
  unfold addB; split
  · exact h
  · exact List.mem_append_left _ h

theorem addB_self (bs : List Blk) (b : Blk) : b ∈ addB bs b := by
  unfold addB; split
  · rename_i h; simpa using h
  · simp

theorem foldl_addB_mem : ∀ (bs l : List Blk) (k : Blk), k ∈ l → k ∈ bs.foldl addB l
  | [], _, _, h => h
  | b :: bs, l, k, h => foldl_addB_mem bs _ k (addB_mem l b k h)

theorem foldl_addB_self : ∀ (bs l : List Blk) (k : Blk), k ∈ bs → k ∈ bs.foldl addB l
  | [], _, _, h => by cases h
  | b :: bs, l, k, h => by
    simp only [List.mem_cons] at h
    rcases h with rfl | h
    · exact foldl_addB_mem bs _ _ (addB_self l _)
    · exact foldl_addB_self bs _ k h

/-- **Typed uncertainty** (A3 Phase 2.3, iorder): a unit some order of the
instruction's operations reports differently carries the blocker naming the
instruction (its first operation in the canonical order). -/
theorem iorder_typed (U : List Addr) d (E : Eng) (g : List Event) (a : Addr) (hl : ¬ g.length ≤ 1)
    (hu : gUnc g = false) (hb : iBig U (items U g) = false) (o : List Event) (ho : o.Perm (items U g))
    (h : sameAU ((estepG U d E o).u a) ((estepG U d E (icanon (items U g))).u a) = false) :
    Blk.iorder (gId (icanon (items U g))) ∈ ((estepI U d E g).u a).blk := by
  rw [estepI_merge U d E g hl hu hb]
  have hn : ((perms (items U g)).map (estepG U d E)).any
      (fun r => !sameAU (r.u a) ((fixA E (icanon g) (estepG U d E (icanon (items U g)))).u a)) = true :=
    List.any_eq_true.2 ⟨_, List.mem_map_of_mem ((perms_mem _ o).2 ho), by simp [fixA_u, h]⟩
  simp only [mergeI, hn, ite_true]
  exact addB_self _ _

/-- **Refusal above the bound** (fail closed): when the orders the engine
would enumerate number more than `IMAX`, every unit under the instruction's
targets is undetermined, its existence too, with the refusal `order`. -/
theorem iorder_refused (U : List Addr) d (E : Eng) (g : List Event) (a : Addr) (hl : ¬ g.length ≤ 1)
    (hu : gUnc g = false) (hb : iBig U (items U g) = true) (hc0 : covers (targets g) a = true) :
    ((estepI U d E g).u a).det = false ∧ ((estepI U d E g).u a).ex = false ∧
      Blk.refused (gId (icanon (items U g))) .order ∈ ((estepI U d E g).u a).blk := by
  have hc : covers (targets (items U g)) a = true := by rw [items_cov]; exact hc0
  rw [estepI_big U d E g hl hu hb]
  refine ⟨by rw [markU_det]; simp [hc], by rw [markU_ex]; simp [hc], ?_⟩
  simp only [markU, hc, ite_true]
  exact foldl_addB_self _ _ _ (List.mem_singleton.2 rfl)

/-! ### Witnesses: one instruction's operations (TV/2013/252 § 175 (34) a), Mt. § 9 (2))

The text "X J X" (`[2, 3, 2]`).

* `witness_iorder` (orders still enumerated): "X J" → "Z J" with the deletion
  of "X". The replacement first, both apply; the deletion first, "X" occurs
  twice and the instruction is refused. The orders disagree, so the paragraph
  is undetermined, with the blocker naming the instruction, whichever order
  the input gives.
* `witness_simul` (simultaneous replacement, A3 Phase 2.3 simul): the Mt.
  § 9 (2) shape, "X J" → "Z J" and "X" → "Z", is one substitution against the
  text in force: "X J" occurs once, and of the two occurrences of "X" one lies
  inside "X J", so "X" has exactly one occurrence of its own. The paragraph is
  determined, "Z J Z", in both input orders (it was undetermined under the
  order enumeration). "X" → "J" (every occurrence) with "J" → "Q": the second
  never reads the first's output ("J Q J"). Two replacements of overlapping
  words ("X J" and "J X") conflict, and one of a word that occurs twice outside
  every other replacement is ambiguous: both are refused, with the paragraph's
  existence kept. Two independent replacements are applied together. -/

def wU : List Addr := [[], [(4, 1)], [(4, 1), (5, 1)]]

def wS : St := baseSt [([], ⟨.inForce, [], none⟩), ([(4, 1)], ⟨.inForce, [1], none⟩),
  ([(4, 1), (5, 1)], ⟨.inForce, [2, 3, 2], none⟩)]

def wEv (id : Nat) (o : Op) : Event := ⟨id, 1, o, [(4, 1), (5, 1)], false, some 2, 1, 1, 1, true, false, []⟩

theorem witness_iorder :
    ((run wU wS [wEv 1 (.replaceText [2, 3] [7, 3] false), wEv 2 (.repealText [2] false)] 3).u
      [(4, 1), (5, 1)]).det = false ∧
    ((run wU wS [wEv 2 (.repealText [2] false), wEv 1 (.replaceText [2, 3] [7, 3] false)] 3).u
      [(4, 1), (5, 1)]).det = false ∧
    ((run wU wS [wEv 1 (.replaceText [2, 3] [7, 3] false), wEv 2 (.repealText [2] false)] 3).u
      [(4, 1), (5, 1)]).blk.contains (.iorder 1) = true ∧
    ((run wU wS [wEv 2 (.repealText [2] false), wEv 1 (.replaceText [2, 3] [7, 3] false)] 3).u
      [(4, 1), (5, 1)]).blk.contains (.iorder 1) = true ∧
    ((run wU wS [wEv 1 (.replaceText [3] [9] false), wEv 2 (.replaceText [2] [7] true)] 3).u
      [(4, 1), (5, 1)]).det = true ∧
    ((run wU wS [wEv 1 (.replaceText [3] [9] false), wEv 2 (.replaceText [2] [7] true)] 3).u
      [(4, 1), (5, 1)]).v.text = [7, 9, 7] := by
  decide

theorem witness_simul :
    ((run wU wS [wEv 1 (.replaceText [2, 3] [7, 3] false), wEv 2 (.replaceText [2] [7] false)] 3).u
      [(4, 1), (5, 1)]).det = true ∧
    ((run wU wS [wEv 1 (.replaceText [2, 3] [7, 3] false), wEv 2 (.replaceText [2] [7] false)] 3).u
      [(4, 1), (5, 1)]).v.text = [7, 3, 7] ∧
    ((run wU wS [wEv 2 (.replaceText [2] [7] false), wEv 1 (.replaceText [2, 3] [7, 3] false)] 3).u
      [(4, 1), (5, 1)]).det = true ∧
    ((run wU wS [wEv 2 (.replaceText [2] [7] false), wEv 1 (.replaceText [2, 3] [7, 3] false)] 3).u
      [(4, 1), (5, 1)]).v.text = [7, 3, 7] ∧
    ((run wU wS [wEv 1 (.replaceText [2] [3] true), wEv 2 (.replaceText [3] [9] false)] 3).u
      [(4, 1), (5, 1)]).v.text = [3, 9, 3] ∧
    ((run wU wS [wEv 1 (.replaceText [2] [3] true), wEv 2 (.replaceText [3] [9] false)] 3).u
      [(4, 1), (5, 1)]).det = true ∧
    ((run wU wS [wEv 1 (.replaceText [2, 3] [7] false), wEv 2 (.replaceText [3, 2] [8] false)] 3).u
      [(4, 1), (5, 1)]).det = false ∧
    ((run wU wS [wEv 1 (.replaceText [2, 3] [7] false), wEv 2 (.replaceText [3, 2] [8] false)] 3).u
      [(4, 1), (5, 1)]).ex = true ∧
    ((run wU wS [wEv 1 (.replaceText [2] [7] false), wEv 2 (.replaceText [3] [9] false)] 3).u
      [(4, 1), (5, 1)]).det = false ∧
    ((run wU wS [wEv 1 (.replaceText [2] [7] false), wEv 2 (.replaceText [3] [9] false)] 3).u
      [(4, 1), (5, 1)]).blk.contains (.refused 1 .occurrence) = true := by
  decide

/-- **Uncertainty propagation** (dependent operations inherit unresolved
prerequisites): a certain instruction one of whose operations cannot
decide its precondition (`input`: a text operation or insertion over an
undetermined value, a re-enactment, repeal or commencement of a unit whose
existence is unknown) is not applied; every unit under its targets keeps
its blockers, gains the instruction's, and loses its value and existence. -/
theorem uncertainty_propagates (U : List Addr) d (E : Eng) (g : List Event) (ev : Nat)
    (hu : gUnc g = false) (h : tryG U d E g = .input ev) (a : Addr) (ha : covers (targets g) a = true) :
    ((estepG U d E g).u a).det = false ∧ ((estepG U d E g).u a).ex = false ∧
    (∀ k ∈ (E.u a).blk, k ∈ ((estepG U d E g).u a).blk) ∧ Blk.input ev ∈ ((estepG U d E g).u a).blk := by
  have he : estepG U d E g = markU E (targets g) [.input ev] d := by simp [estepG, hu, h]
  rw [he]
  refine ⟨by simp [markU_det, ha], by simp [markU_ex, ha], fun k hk => ?_, ?_⟩
  · simp only [markU, ha, ite_true]; exact foldl_addB_mem _ _ k hk
  · simp only [markU, ha, ite_true]; exact foldl_addB_self _ _ _ List.mem_cons_self

/-- What readiness asks (design § 5, `uncertain_input` split): a text
operation needs its target's value (C), a re-enactment only its existence (E). -/
theorem ready_needs (U : List Addr) (E : Eng) (e : Event) (h : ready U E e = true) :
    (wordOp e.op = true → (E.u e.target).det = true) ∧ (lifeOp e.op = true → (E.u e.target).ex = true) := by
  unfold ready at h
  constructor
  · intro ht
    have hl : lifeOp e.op = false := by cases hop : e.op <;> simp_all [wordOp, lifeOp]
    rw [hl] at h; simp only [Bool.false_eq_true, ite_false, List.all_eq_true] at h
    exact h _ (target_mem_reads U e)
  · intro hl; rw [hl] at h; simpa using h

/-! ### History -/

/-- Every unit's resolved intervals in `E1` are a prefix of its intervals in `E2`. -/
def HP (E1 E2 : Eng) : Prop := ∀ a, (E1.u a).hist <+: (E2.u a).hist

theorem HP_refl (E : Eng) : HP E E := fun _ => List.prefix_refl _

theorem HP_trans {E1 E2 E3 : Eng} (h1 : HP E1 E2) (h2 : HP E2 E3) : HP E1 E3 := fun a => (h1 a).trans (h2 a)

theorem markU_HP (E : Eng) ts bs d : HP E (markU E ts bs d) := by
  intro a; simp only [markU]; split <;> exact List.prefix_refl _

theorem markK_HP (E : Eng) ts kp bs d : HP E (markK E ts kp bs d) := by
  intro a; simp only [markK]; split <;> exact List.prefix_refl _

theorem aApply_HP (E : Eng) e d : HP E (aApply E e d) := by
  intro a
  cases hp : isPre e.target a with
  | false => rw [aApply_out E e d a hp]; exact List.prefix_refl _
  | true =>
    simp only [aApply, hp, ite_true]
    split <;> split <;> first | exact List.prefix_append _ _ | exact List.prefix_refl _

theorem tryG_HP (U : List Addr) d : ∀ (g : List Event) (E E' : Eng), tryG U d E g = .ok E' → HP E E'
  | [], E, E', h => by simp [tryG] at h; subst h; exact HP_refl _
  | e :: es, E, E', h => by
    simp only [tryG] at h
    split at h
    · cases h
    · split at h
      · cases h
      · exact HP_trans (aApply_HP E e d) (tryG_HP U d es _ _ h)

theorem markF_HP (E : Eng) g d : HP E (markF E g d) := by
  intro a; simp only [markF]; split <;> exact List.prefix_refl _

theorem estepG_HP (U : List Addr) d (E : Eng) (g : List Event) : HP E (estepG U d E g) := by
  unfold estepG
  split
  · split
    · exact markF_HP E g d
    · simp only; split
      · exact markK_HP E _ _ _ d
      · exact markK_HP E _ _ _ d
  · split
    · rename_i E' h; exact tryG_HP U d g E E' h
    · exact markK_HP E _ _ _ d
    · exact markU_HP E _ _ d

theorem markPairs_HP (d : Nat) : ∀ (ps : List (List Event × List Event)) (E : Eng), HP E (markPairs d E ps)
  | [], E => HP_refl E
  | p :: ps, E => HP_trans (markU_HP E _ _ d) (markPairs_HP d ps _)

theorem estepI_HP (U : List Addr) d (E : Eng) (g : List Event) : HP E (estepI U d E g) := by
  unfold estepI
  split
  · exact estepG_HP U d E g
  split
  · exact estepG_HP U d E _
  split
  · exact markU_HP E _ _ d
  · intro a; rw [mergeI_hist]; exact estepG_HP U d E _ a

theorem fold_HP (U : List Addr) d : ∀ (gs : List (List Event)) (E : Eng), HP E (gs.foldl (stepN U d) E)
  | [], E => HP_refl E
  | g :: gs, E => HP_trans (fun a => by rw [stepN, norm_u]; exact estepI_HP U d E g a) (fold_HP U d gs _)

theorem stepBlock_HP (U : List Addr) (E : Eng) (b : List (List Event)) : HP E (stepBlock U E b) := by
  intro a
  simp only [stepBlock, norm_u, mergeU_hist]
  exact (fold_HP U _ (canon b) E) a

theorem blocks_HP (U : List Addr) : ∀ (bs : List (List (List Event))) (E : Eng), HP E (bs.foldl (stepBlock U) E)
  | [], E => HP_refl E
  | b :: bs, E => HP_trans (stepBlock_HP U E b) (blocks_HP U bs _)

/-- **Historical preservation**: later blocks (later dates, later
recoveries) only add resolved intervals; every earlier interval, with its
blockers and the event that resolved it, stays as it was. -/
theorem history_preserved (U : List Addr) (E : Eng) (bs1 bs2 : List (List (List Event))) (a : Addr) :
    ((bs1.foldl (stepBlock U) E).u a).hist <+: (((bs1 ++ bs2).foldl (stepBlock U) E).u a).hist := by
  rw [List.foldl_append]; exact blocks_HP U bs2 _ a

/-! ### Idempotence -/

theorem addB_of_mem (bs : List Blk) (b : Blk) (h : b ∈ bs) : addB bs b = bs := by
  unfold addB; simp [h]

theorem foldl_addB_fix : ∀ (bs L : List Blk), (∀ k ∈ bs, k ∈ L) → bs.foldl addB L = L
  | [], _, _ => rfl
  | b :: bs, L, h => by
    simp only [List.foldl]
    rw [addB_of_mem L b (h b List.mem_cons_self)]
    exact foldl_addB_fix bs L (fun k hk => h k (List.mem_cons_of_mem _ hk))

theorem foldl_addB_idem (bs l : List Blk) : bs.foldl addB (bs.foldl addB l) = bs.foldl addB l :=
  foldl_addB_fix bs _ (fun k hk => foldl_addB_self bs l k hk)

/-- **Idempotence of marking**: re-establishing the same uncertainty (the
same targets, blockers and kept existences) changes nothing. -/
theorem idempotent_mark (E : Eng) ts kp bs d d' :
    (markK (markK E ts kp bs d) ts kp bs d').u = (markK E ts kp bs d).u := by
  funext a
  by_cases hc : covers ts a = true
  · simp only [markK, hc, ite_true, Bool.false_eq_true, ite_false, foldl_addB_idem]
    cases (E.u a).ex <;> cases kp a <;> cases covers E.sticky a <;> rfl
  · simp only [markK]; simp [hc]

theorem endL_idem (l : Life) : endL (endL l) = endL l := by cases l <;> rfl

theorem pre_reenact_life (U : List Addr) (s1 s2 : St) (e : Event) (lbl : Nat) (pay : List PE)
    (hop : e.op = .reenact lbl pay) (hl : (s1 e.target).life = (s2 e.target).life) :
    preOp U s1 e = preOp U s2 e := by
  unfold preOp; rw [hop]; simp [hl]

theorem eff_reenact_at (s : St) (e : Event) (lbl : Nat) (pay : List PE) (hop : e.op = .reenact lbl pay)
    (a : Addr) (hp : isPre e.target a = true) :
    effOp s e a = match payAt pay (a.drop e.target.length) with
      | some (t, ti) => ⟨(s e.target).life, t, if a == e.target then (match ti with | some x => some x | none => (s e.target).title) else ti⟩
      | none => endV (s a) := by
  simp only [effOp, hop, hp, ite_true]
  rfl

theorem eff_reenact_idem (s : St) (e : Event) (lbl : Nat) (pay : List PE) (hop : e.op = .reenact lbl pay)
    (a : Addr) : effOp (effOp s e) e a = effOp s e a := by
  cases hp : isPre e.target a with
  | false => rw [frame _ e a hp, frame s e a hp]
  | true =>
    have htg := eff_reenact_at s e lbl pay hop e.target (isPre_refl _)
    rw [eff_reenact_at (effOp s e) e lbl pay hop a hp, eff_reenact_at s e lbl pay hop a hp, htg]
    obtain ⟨t0, h0⟩ := payAt_nil pay
    simp only [List.drop_length, h0, beq_self_eq_true, ite_true]
    cases hpa : payAt pay (a.drop e.target.length) with
    | none =>
      simp [endV, endL_idem]
    | some x =>
      obtain ⟨t, ti⟩ := x
      simp only
      by_cases ha : a = e.target
      · subst ha
        simp only [List.drop_length] at hpa
        rw [h0] at hpa
        cases hpa
        cases hr : rootTitle pay <;> simp
      · have : (a == e.target) = false := by simpa using ha
        simp [this]

theorem filter_addB_owner (l : List Blk) (t : Addr) (n : Nat) :
    (addB l (.owner t n)).filter (fun k => !isOwnerB k) = l.filter (fun k => !isOwnerB k) := by
  unfold addB; split <;> simp [List.filter_append, isOwnerB]

theorem filter_nonowner_idem (l : List Blk) :
    (l.filter (fun k => !isOwnerB k)).filter (fun k => !isOwnerB k) = l.filter (fun k => !isOwnerB k) := by
  simp [List.filter_filter]

theorem aApply_idem (E Y : Eng) e d d' (lbl : Nat) (pay : List PE) (hop : e.op = .reenact lbl pay)
    (hu : Y.u = (aApply E e d).u) (hst : Y.sticky = E.sticky) (hfs : Y.fsticky = E.fsticky) (a : Addr) :
    (aApply Y e d').u a = Y.u a := by
  have hfc : fcov Y a = fcov E a := by simp only [fcov, hfs]
  cases hp : isPre e.target a with
  | false => exact aApply_out Y e d' a hp
  | true =>
    have hv : vals Y = effOp (vals E) e := by
      funext b; show (Y.u b).v = _; rw [hu]; exact congrFun (vals_aApply E e d) b
    have hx : Y.u a = (aApply E e d).u a := congrFun hu a
    simp only [aApply, hp, ite_true, hv, hst, hfc, hx, eff_reenact_idem (vals E) e lbl pay hop a]
    cases ow e a <;> cases owTop e a <;> cases covers E.sticky a <;> cases fcov E a <;> cases (E.u a).det <;>
      cases (E.u a).ex <;> cases (E.u a).wd <;> simp [filter_addB_owner, filter_nonowner_idem]

/-- **Idempotence of recovery** (re-establishing identical evidence does not
alter the semantic state): applying an applied re-enactment a second time,
on any date, leaves every unit as the first application left it: values,
certainty, blockers, the date it became uncertain and its history. -/
theorem idempotent_reenact (U : List Addr) d d' (E : Eng) (e : Event) (lbl : Nat) (pay : List PE)
    (hop : e.op = .reenact lbl pay) (hs : covers E.sticky e.target = false) (hfs : fcov E e.target = false)
    (E1 : Eng)
    (h : tryG U d E [e] = .ok E1) (hc : e.certain = true) (heff : e.eff.isSome = true) :
    ∀ a, (estepG U d' (estepG U d E [e]) [e]).u a = (estepG U d E [e]).u a := by
  have hun : gUnc [e] = false := by
    cases he : e.eff with
    | none => rw [he] at heff; cases heff
    | some _ => simp [gUnc, uncertainE, hc, he]
  simp only [tryG] at h
  split at h
  · cases h
  · rename_i hall
    have hd := ready_of U E e hall
    split at h
    · cases h
    · rename_i hpo
      first | cases h | (simp only [tryG] at h; cases h)
      have hw : ow e e.target = true := by
        obtain ⟨t0, h0⟩ := payAt_nil pay
        simp [ow, hop, isPre_refl, h0]
      let E1' := (estepG U d E [e])
      have hE1 : E1' = { aApply E e d with applied := (aApply E e d).applied ++ [e].map (·.id) } := by
        simp [E1', estepG, hun, tryG, hd, hpo]
      have hrd : ready U E1' e = true := by
        have hl : lifeOp e.op = true := by rw [hop]; rfl
        rw [hE1]; simp only [ready, hl, ite_true]
        show ((aApply E e d).u e.target).ex = true
        rw [aApply_ex E e d _ (isPre_refl _), hw]; simp [hs, hfs]
      have hpo2 : preOp U (vals E1') e = none := by
        rw [pre_reenact_life U _ (vals E) e lbl pay hop, hpo]
        rw [hE1]
        show ((aApply E e d).u e.target).v.life = (vals E e.target).life
        rw [aApply_v E e d _ (isPre_refl _), eff_reenact_at _ e lbl pay hop _ (isPre_refl _)]
        obtain ⟨t0, h0⟩ := payAt_nil pay
        simp [h0, vals]
      intro a
      show (estepG U d' E1' [e]).u a = E1'.u a
      have h2 : estepG U d' E1' [e] = { aApply E1' e d' with applied := (aApply E1' e d').applied ++ [e].map (·.id) } := by
        simp [estepG, hun, tryG, hrd, hpo2]
      rw [h2]
      show (aApply E1' e d').u a = E1'.u a
      exact aApply_idem E E1' e d d' lbl pay hop (by rw [hE1]) (by rw [hE1]; rfl) (by rw [hE1]; rfl) a

/-! ### Dependency closure -/

/-- A determined value has a determined existence. -/
def DX (E : Eng) : Prop := ∀ a, (E.u a).det = true → (E.u a).ex = true

theorem markU_DX (E : Eng) ts bs d (h : DX E) : DX (markU E ts bs d) := by
  intro a ha; rw [markU_det] at ha; rw [markU_ex]
  simp only [Bool.and_eq_true] at ha ⊢; exact ⟨h a ha.1, ha.2⟩

theorem markK_DX (E : Eng) ts kp bs d (h : DX E) : DX (markK E ts kp bs d) := by
  intro a ha; rw [markK_det] at ha
  simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
  rw [markK_ex, ha.2]; simp [h a ha.1]

theorem aApply_DX (E : Eng) e d (h : DX E) : DX (aApply E e d) := by
  intro a ha
  cases hp : isPre e.target a with
  | false => rw [aApply_out E e d a hp] at ha ⊢; exact h a ha
  | true =>
    rw [aApply_det E e d a hp] at ha; rw [aApply_ex E e d a hp]
    simp only [Bool.and_eq_true, Bool.or_eq_true] at ha ⊢
    refine ⟨?_, ha.2⟩
    cases hw : ow e a with
    | true => exact Or.inl rfl
    | false => rw [hw] at ha; simp only [Bool.false_eq_true, ite_false] at ha; exact Or.inr (h a ha.1)

theorem aApply_Inv (E : Eng) e d (h : Inv E) : Inv (aApply E e d) := by
  intro a ha
  rw [aApply_sticky] at ha
  cases hp : isPre e.target a with
  | false => rw [aApply_out E e d a hp]; exact h a ha
  | true => rw [aApply_det E e d a hp, aApply_ex E e d a hp]; simp [ha]

theorem tryG_IX (U : List Addr) d : ∀ (g : List Event) (E E' : Eng), tryG U d E g = .ok E' → Inv E → DX E →
    Inv E' ∧ DX E'
  | [], E, E', h, h1, h2 => by simp [tryG] at h; subst h; exact ⟨h1, h2⟩
  | e :: es, E, E', h, h1, h2 => by
    simp only [tryG] at h
    split at h
    · cases h
    · split at h
      · cases h
      · exact tryG_IX U d es _ _ h (aApply_Inv E e d h1) (aApply_DX E e d h2)

theorem markF_IX (E : Eng) g d (hI : Inv E) (hD : DX E) : Inv (markF E g d) ∧ DX (markF E g d) := by
  refine ⟨fun a ha => ?_, fun a ha => ?_⟩
  · rw [markF_sticky] at ha; rw [markF_det, markF_ex]; simp [(hI a ha).1, (hI a ha).2]
  · rw [markF_det] at ha; rw [markF_ex]
    simp only [Bool.and_eq_true] at ha ⊢; exact ⟨hD a ha.1, ha.2⟩

theorem estepG_IX (U : List Addr) d (E : Eng) (g : List Event) (hI : Inv E) (hD : DX E) :
    Inv (estepG U d E g) ∧ DX (estepG U d E g) := by
  unfold estepG
  split
  · split
    · exact markF_IX E g d hI hD
    simp only
    split
    · rename_i hn
      refine ⟨fun a ha => ?_, markK_DX E _ _ _ d hD⟩
      simp only [covers_append, markK_sticky, Bool.or_eq_true] at ha
      show ((markK E (targets g) (keepG g) (heldBlk g) d).u a).det = false ∧
        ((markK E (targets g) (keepG g) (heldBlk g) d).u a).ex = false
      rw [markK_det, markK_ex]
      rcases ha with h1 | h1
      · split <;> simp [(hI a h1).1, (hI a h1).2, h1]
      · simp [h1, keepG_none g a hn]
    · exact ⟨markK_Inv E _ _ _ d hI, markK_DX E _ _ _ d hD⟩
  · split
    · rename_i E' h; exact tryG_IX U d g E E' h hI hD
    · exact ⟨markK_Inv E _ _ _ d hI, markK_DX E _ _ _ d hD⟩
    · exact ⟨markU_Inv E _ _ d hI, markU_DX E _ _ d hD⟩

theorem markPairs_IX (d : Nat) : ∀ (ps : List (List Event × List Event)) (E : Eng), Inv E → DX E →
    Inv (markPairs d E ps) ∧ DX (markPairs d E ps)
  | [], _, h1, h2 => ⟨h1, h2⟩
  | _ :: ps, E, h1, h2 => markPairs_IX d ps _ (markU_Inv E _ _ d h1) (markU_DX E _ _ d h2)

theorem mergeU_IX (rs : List Eng) (C : Eng) c d (hI : Inv C) (hD : DX C) (hr : ∀ r ∈ rs, DX r) :
    Inv (mergeU rs C c d) ∧ DX (mergeU rs C c d) := by
  refine ⟨fun a ha => ?_, fun a ha => ?_⟩
  · rw [mergeU_sticky] at ha
    rw [mergeU_det, mergeU_ex, (hI a ha).1, (hI a ha).2]; simp
  · rw [mergeU_det] at ha
    rw [mergeU_ex]
    simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false] at ha ⊢
    refine ⟨hD a ha.1, fun r hrr => ?_⟩
    have hd := ha.2 r hrr
    simp only [disD, ha.1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at hd
    simp [disX, hr r hrr a hd.1, hd.2]

theorem mergeI_IX (rs : List Eng) (C : Eng) n d (hI : Inv C) (hD : DX C) (hr : ∀ r ∈ rs, DX r) :
    Inv (mergeI rs C n d) ∧ DX (mergeI rs C n d) := by
  refine ⟨fun a ha => ?_, fun a ha => ?_⟩
  · rw [mergeI_sticky] at ha
    rw [mergeI_det, mergeI_ex, (hI a ha).1, (hI a ha).2]; simp
  · rw [mergeI_det] at ha
    rw [mergeI_ex]
    simp only [Bool.and_eq_true, Bool.not_eq_true', List.any_eq_false] at ha ⊢
    refine ⟨hD a ha.1, fun r hrr => ?_⟩
    have hd := ha.2 r hrr
    simp only [disD, ha.1, Bool.true_and, Bool.not_eq_true, Bool.not_eq_false', Bool.and_eq_true, beq_iff_eq, and_assoc] at hd
    simp [disX, hr r hrr a hd.1, hd.2]

theorem estepI_IX (U : List Addr) d (E : Eng) (g : List Event) (hI : Inv E) (hD : DX E) :
    Inv (estepI U d E g) ∧ DX (estepI U d E g) := by
  unfold estepI
  split
  · exact estepG_IX U d E g hI hD
  split
  · exact estepG_IX U d E _ hI hD
  split
  · exact ⟨markU_Inv E _ _ d hI, markU_DX E _ _ d hD⟩
  · obtain ⟨i1, i2⟩ := estepG_IX U d E (icanon (items U g)) hI hD
    exact mergeI_IX _ _ _ d i1 i2 (fun r hr => by
      obtain ⟨o, -, rfl⟩ := List.mem_map.1 hr
      exact (estepG_IX U d E o hI hD).2)

theorem fold_IX (U : List Addr) d : ∀ (gs : List (List Event)) (E : Eng), Inv E → DX E →
    Inv (gs.foldl (stepN U d) E) ∧ DX (gs.foldl (stepN U d) E)
  | [], _, h1, h2 => ⟨h1, h2⟩
  | g :: gs, E, h1, h2 => by
    obtain ⟨i1, i2⟩ := estepI_IX U d E g h1 h2
    exact fold_IX U d gs _ ((norm_Inv U _).2 i1) (fun a ha => by simp only [stepN, norm_u] at ha ⊢; exact i2 a ha)

theorem blocks_IX (U : List Addr) : ∀ (bs : List (List (List Event))) (E : Eng), Inv E → DX E →
    Inv (bs.foldl (stepBlock U) E) ∧ DX (bs.foldl (stepBlock U) E)
  | [], _, h1, h2 => ⟨h1, h2⟩
  | b :: bs, E, h1, h2 => by
    obtain ⟨i1, i2⟩ := fold_IX U (bDate b) (canon b) E h1 h2
    obtain ⟨j1, j2⟩ := mergeU_IX ((adm b).map (runB U (bDate b) E)) _ (canon b) (bDate b) i1 i2
      (fun r hr => by
        obtain ⟨o, -, rfl⟩ := List.mem_map.1 hr
        exact (fold_IX U (bDate b) o E h1 h2).2)
    exact blocks_IX U bs _ ((norm_Inv U _).2 j1) (fun a ha => by
      simp only [stepBlock, norm_u] at ha ⊢; exact j2 a ha)

theorem run_IX (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event) (t : Nat) :
    Inv (runO U s amb es t) ∧ DX (runO U s amb es t) :=
  blocks_IX U _ _ (fun a ha => by simp [initO, covers] at ha) (fun a _ => rfl)

theorem completes_exists (U : List Addr) : ∀ (bs : List (List (List Event))) (E : Eng) (c : St),
    ∃ c', Completes U E bs c c'
  | [], E, c => ⟨c, Completes.nil E c⟩
  | b :: bs, E, c => by
    obtain ⟨c1, h1⟩ := steps_exists U (bDate b) (canon b) E c
    obtain ⟨c2, h2⟩ := completes_exists U bs (stepBlock U E b) c1
    exact ⟨c2, Completes.cons E b bs (canon b) c c1 c2 (canon_mem b) h1 h2⟩

theorem run_invariants (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event) (t : Nat) :
    Inv (runO U s amb es t) ∧ InvW (runO U s amb es t) := by
  have hR : R (initO s amb) s := fun a _ => rfl
  have hX : RX (initO s amb) s := fun a _ => ⟨rfl, rfl⟩
  have hI : Inv (initO s amb) := fun a ha => by simp [initO, covers] at ha
  obtain ⟨hW, hIW⟩ := init_W s s amb (fun _ => ⟨rfl, rfl⟩) (fun _ _ => rfl)
  obtain ⟨c, hc⟩ := completes_exists U (blocks (schedule es t)) (initO s amb) s
  obtain ⟨_, _, h3, _, h5⟩ := completes_sound U _ _ s c hR hX hI hW hIW hc
  exact ⟨h3, h5⟩

theorem chainIn_sb (U : List Addr) (E : Eng) (a : Addr) (l : Life) (k : Blk) (h : chainIn U E a l k = true) :
    isSB k = true := by
  cases k <;> simp_all [chainIn, isSB]

/-- **Dependency closure** (a determined result satisfies all its local
dependencies): when the engine reports a unit's full text determined, every
unit of its subtree has its existence, content and time known (its
structure may be open only for possible owners of disputed words whose
chain lies inside the unit, `fullDet`). -/
theorem dependency_closure (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event) (t : Nat)
    (a : Addr) (h : fullDet U (runO U s amb es t) a = true) :
    ∀ b ∈ subtree U a, (tstatus (runO U s amb es t) b).e = true ∧ (tstatus (runO U s amb es t) b).c = true ∧
      (tstatus (runO U s amb es t) b).t = true := by
  intro b hb
  obtain ⟨hI, hD⟩ := run_IX U s amb es t
  have hIW := (run_invariants U s amb es t).2
  have hb' := List.all_eq_true.1 h b hb
  simp only [Bool.or_eq_true, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff] at hb'
  have hex : ((runO U s amb es t).u b).ex = true := by
    rcases hb' with h1 | ⟨⟨h1, _⟩, _⟩
    · exact hD b h1
    · exact h1
  refine ⟨hex, ?_, ?_⟩
  · simp only [tstatus]
    rcases hb' with h1 | ⟨⟨h1, h2⟩, h3⟩
    · simp [h1]
    · simp only [Bool.or_eq_true, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff, List.all_eq_true]
      exact Or.inr ⟨⟨h1, h2⟩, fun k hk => chainIn_sb U _ a _ k (List.all_eq_true.1 h3 k hk)⟩
  · simp only [tstatus, Bool.not_eq_true']
    cases hc : covers (runO U s amb es t).sticky b with
    | false =>
      cases hf : fcov (runO U s amb es t) b with
      | false => rfl
      | true => rw [(hIW.2 b hf).2] at hex; cases hex
    | true => rw [(hI b hc).2] at hex; cases hex

/-- **Ownership** (design § 6, `ownership_common_ancestor`): when every
disputed fragment's possible owners lie in a unit's subtree, the unit's full
text is the same under every resolution, while each possible owner's own text
is not. -/
theorem ownership_common_ancestor (sp : List Frag) (u : Addr) (hne : ∀ f ∈ sp, f.owners ≠ [])
    (hin : ∀ f ∈ sp, fragDisputed f = true → ∀ o ∈ f.owners, isPre u o = true) :
    (∀ r1 r2, resolves sp r1 = true → resolves sp r2 = true → fullText sp r1 u = fullText sp r2 u) ∧
    (∀ o, disputed sp o = true →
      ∃ r1 r2, resolves sp r1 = true ∧ resolves sp r2 = true ∧ ownText sp r1 o ≠ ownText sp r2 o) := by
  refine ⟨fun r1 r2 h1 h2 => full_text_sound sp r1 r2 u h1 h2 ?_, fun o ho => own_text_tight sp o hne ho⟩
  simp only [fullFixed, List.all_eq_true]
  intro f hf
  cases hfd : fragDisputed f with
  | false => simp
  | true => simp [List.all_eq_true.2 (fun o ho => hin f hf hfd o ho)]

/-! ### Completeness -/

/-- **K is a label** (`k_label_only`): the completeness items never change
any other component of any unit, nor its value. -/
theorem k_label_only (E : Eng) (ks ks' : List (Nat × Nat)) (t : Nat) (a : Addr) :
    (report E ks t a).1 = (report E ks' t a).1 := rfl

theorem kOf_sub (ks : List (Nat × Nat)) (t t' : Nat) (h : t ≤ t') : (kOf ks t).Sublist (kOf ks t') := by
  unfold kOf
  apply List.Sublist.map
  induction ks with
  | nil => exact List.Sublist.slnil
  | cons k ks ih =>
    simp only [List.filter_cons]
    by_cases h1 : k.2 ≤ t
    · have h2 : k.2 ≤ t' := Nat.le_trans h1 h
      simp only [h1, h2, decide_true, ite_true]; exact ih.cons₂ k
    · by_cases h2 : k.2 ≤ t'
      · simp only [h1, h2, decide_true, decide_false, ite_true, Bool.false_eq_true, ite_false]; exact ih.cons k
      · simp only [h1, h2, decide_false, Bool.false_eq_true, ite_false]; exact ih

/-- **K is never resolved**: a later date never drops a completeness item. -/
theorem k_monotone (E E' : Eng) (ks : List (Nat × Nat)) (t t' : Nat) (a a' : Addr) (h : t ≤ t') :
    (report E ks t a).2.Sublist (report E' ks t' a').2 := kOf_sub ks t t' h


/-! ## Witnesses (non-vacuity), by `decide` -/

namespace W
def S : Addr := [(1, 1)]           -- § 1
def P1 : Addr := [(1, 1), (2, 1)]  -- § 1 (1)
def P2 : Addr := [(1, 1), (2, 2)]  -- § 1 (2)
def T : Addr := [(1, 2)]           -- § 2
def U : List Addr := [[], S, P1, P2, T]
def base : St := baseSt [([], ⟨.awaiting, [], none⟩), (S, ⟨.awaiting, [1], none⟩),
  (P1, ⟨.awaiting, [2, 3], none⟩), (T, ⟨.awaiting, [4], some [5]⟩)]
/-- An event: id (also instruction, instrument and position), operation, target, date. -/
def ev (id : Nat) (op : Op) (t : Addr) (d : Nat) (certain := true) (inst := id) (pre := false) (co := false) : Event :=
  ⟨id, id, op, t, pre, some d, d, inst, id, certain, co, []⟩
def go : Event := ev 100 (.commence []) [] 1
def at_ (es : List Event) (t : Nat) (a : Addr) : AU := (run U base (go :: es) t).u a
end W

open W in
/-- Resolution: a held text change makes § 1 (1) uncertain; a later
re-enactment of § 1 determines it again, and the interval stays in its
history with its blocker and the resolving event. -/
theorem witness_resolution :
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 false] 2 P1).det = false ∧
    at_ [ev 1 (.replaceText [2] [7] false) P1 2 false, ev 2 (.reenact 1 [⟨[], [9], none, none⟩, ⟨[(2, 1)], [8], none, none⟩]) S 3] 3 P1 =
      ⟨⟨.inForce, [8], none⟩, true, true, true, [], 2, [⟨2, 3, 2, [.held 1]⟩]⟩ := by decide

open W in
/-- The model notes' counterexample, as the engine handles it: the uncertain
event may have repealed § 1 (1), so a re-enactment of § 1 (1) itself has an
undecided precondition and resolves nothing (`input`); § 1's does. -/
theorem witness_existence :
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 false, ev 2 (.reenact 1 [⟨[], [8], none, none⟩]) P1 3] 3 P1).blk =
      [.held 1, .input 2] ∧
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 false, ev 2 (.reenact 1 [⟨[], [9], none, none⟩, ⟨[(2, 1)], [8], none, none⟩]) S 3] 3 P1).det = true := by
  decide

open W in
/-- Every refusal code is reached, and refuses the whole instruction. -/
theorem witness_refusals :
    (at_ [ev 1 .repeal P2 2] 2 P2).blk = [.refused 1 .absent] ∧
    (at_ [ev 1 (.insert 1 [] none) P1 2] 2 P1).blk = [.refused 1 .exists_] ∧
    (at_ [ev 1 (.replaceText [9] [7] false) P1 2] 2 P1).blk = [.refused 1 .occurrence] ∧
    (at_ [ev 1 (.reenact 2 [] ) P1 2] 2 P1).blk = [.refused 1 .label] ∧
    (at_ [ev 1 .repeal T 2, ev 2 .repeal T 3] 3 T).blk = [.refused 2 .state] ∧
    (at_ [ev 1 (.insert 2 [] (some [(1, 1), (2, 7)])) P2 2] 2 P2).blk = [.refused 1 .anchor] := by
  decide

open W in
/-- Atomicity: the second operation of an instruction is refused, so the
first, otherwise valid, is not applied either. -/
theorem witness_atomic :
    let es := [{ ev 1 (.replaceText [2] [7] false) P1 2 with instr := 5 }, { ev 2 .repeal P2 2 with instr := 5, inst := 1 }]
    (at_ es 2 P1).v.text = [2, 3] ∧ (at_ es 2 P1).det = false ∧ (run U base (go :: es) 2).applied = [100] := by
  decide

open W in
/-- Pre-commencement: on the commencement date the change comes first (phase
0) and the unit commences with the changed text; after commencement it is
refused (`state`). -/
theorem witness_precommence :
    at_ [ev 1 (.replaceText [2] [7] false) P1 1 (pre := true)] 1 P1 = ⟨⟨.inForce, [7, 3], none⟩, true, true, true, [], 0, []⟩ ∧
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 (pre := true)] 2 P1).blk = [.refused 1 .state] := by
  decide

open W in
/-- Same date, different instruments: replacing the same words two ways does
not commute, so both units are uncertain; changes of different words commute. -/
theorem witness_conflict :
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2, ev 2 (.replaceText [2] [8] false) P1 2] 2 P1).blk =
      [.refused 2 .occurrence, .conflict 1, .conflict 2] ∧
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2, ev 2 (.replaceText [3] [8] false) P1 2] 2 P1) =
      ⟨⟨.inForce, [7, 8], none⟩, true, true, true, [], 0, []⟩ := by
  decide

namespace WQ
def S : Addr := [(1, 1)]           -- § 1, undivided
def P1 : Addr := [(1, 1), (2, 1)]  -- § 1 (1)
def P2 : Addr := [(1, 1), (2, 2)]  -- § 1 (2)
def P3 : Addr := [(1, 1), (2, 3)]  -- § 1 (3)
def U : List Addr := [[], S, P1, P2, P3]
def base : St := baseSt [([], ⟨.awaiting, [], none⟩), (S, ⟨.awaiting, [1], none⟩)]
def go : Event := ⟨100, 100, .commence [], [], false, some 1, 1, 100, 100, true, false, []⟩
/-- § 1 re-enacted, divided into (1) and (2), on day 2 (its instrument ranked second). -/
def re : Event :=
  ⟨1, 1, .reenact 1 [⟨[], [9], none, none⟩, ⟨[(2, 1)], [2], none, none⟩, ⟨[(2, 2)], [3], none, none⟩], S, false,
   some 2, 1, 2, 1, true, false, []⟩
/-- § 1 supplemented with (3) on the same day (its instrument ranked first); `aft`: the
instructions it must follow. -/
def ins (aft : List Nat) : Event := ⟨2, 2, .insert 3 [⟨[], [6], none, none⟩] none, P3, false, some 2, 1, 1, 2, true, false, aft⟩
def at_ (es : List Event) (a : Addr) : AU := (run U base (go :: es) 2).u a
end WQ

open WQ in
/-- Same-day order (A3 Phase 2.3; the shape of Mt. § 128 on 2020-01-01): without a
precedence the two orders disagree on (3) (kept, or ended by the re-enactment), so (3) is
undetermined, naming both instructions, while § 1 and (1) are determined; with the established
precedence (the supplement follows the division) the only admissible order applies and (3) is
determined in force. The order key puts the supplement first: it decides nothing. -/
theorem witness_order :
    (at_ [re, ins []] P3).det = false ∧ (at_ [re, ins []] P1).det = true ∧ (at_ [re, ins []] S).det = true ∧
    (at_ [re, ins []] P3).blk = [.conflict 2, .conflict 1] ∧
    at_ [re, ins [1]] P3 = ⟨⟨.inForce, [6], none⟩, true, true, true, [], 0, []⟩ := by
  decide

open W in
/-- An unresolved time stays: a later re-enactment does not resolve it, since
the event may still take effect after it. -/
theorem witness_unresolved :
    let es := [{ ev 1 (.replaceText [2] [7] false) P1 2 with eff := none },
               ev 2 (.reenact 1 [⟨[], [9], none, none⟩, ⟨[(2, 1)], [8], none, none⟩]) S 3]
    (at_ es 3 P1).det = false ∧ (at_ es 3 P1).blk = [.time 1] ∧ (at_ es 3 S).det = true := by
  decide

open W in
/-- Locality (rule 2): an uncertain paragraph leaves its sibling and other
sections determined. -/
theorem witness_locality :
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 false] 2 T).det = true ∧
    (at_ [ev 1 (.insert 2 [⟨[], [6], none, none⟩] none) P2 2, ev 3 (.replaceText [2] [7] false) P1 2 false] 2 P2).det = true := by
  decide


namespace WO
def S : Addr := [(4, 1)]                   -- § 1
def P : Addr := [(4, 1), (5, 1)]           -- § 1 (1)
def A : Addr := [(4, 1), (5, 1), (6, 1)]   -- a)
def C : Addr := [(4, 1), (5, 1), (6, 3)]   -- c)
def D : Addr := [(4, 1), (5, 1), (6, 4)]   -- d)
def U : List Addr := [[], S, P, A, C, D]
/-- The 71. § shape: (1)'s opening words (2), a) (3), c) (4), and words (5)
after c)'s first line that may be c)'s or (1)'s closing words. -/
def amb : List Frag := [⟨[1], [S]⟩, ⟨[2], [P]⟩, ⟨[3], [A]⟩, ⟨[4], [C]⟩, ⟨[5], [P, C]⟩]
/-- The 85. § shape: the same words, established as (1)'s closing words. -/
def est : List Frag := [⟨[1], [S]⟩, ⟨[2], [P]⟩, ⟨[3], [A]⟩, ⟨[4], [C]⟩, ⟨[5], [P]⟩]
def rC : List Addr := [S, P, A, C, C]   -- the words read as c)'s (the split's reading)
def rP : List Addr := [S, P, A, C, P]   -- read as (1)'s closing words
def L : Addr → Life × Option (List Nat) := fun a => (if a == [] || U.contains a && a != D then .awaiting else .absent, none)
def ev (id : Nat) (op : Op) (t : Addr) (certain := true) : Event := ⟨id, id, op, t, false, some 2, 2, id, id, certain, false, []⟩
def go : Event := ⟨100, 100, .commence [], [], false, some 1, 1, 100, 100, true, false, []⟩
def E (sp : List Frag) (r : List Addr) (es : List Event) : Eng := runO U (stOf L sp r) (ambOf sp) (go :: es) 3
end WO

open WO in
/-- Non-vacuity of ownership: with the words disputed, the last point and
its paragraph are undetermined (existence determined), the sibling
determined, the paragraph's and the section's full texts determined and the
last point's not; the two readings differ on c)'s own text and agree on the
paragraph's and the section's full texts. With the owner established, every
unit is determined. -/
theorem witness_ownership :
    ((E amb rC []).u C).det = false ∧ ((E amb rC []).u C).ex = true ∧
    ((E amb rC []).u C).blk = [.owner P 2] ∧ ((E amb rC []).u P).det = false ∧
    ((E amb rC []).u A).det = true ∧
    fullDet U (E amb rC []) P = true ∧ fullDet U (E amb rC []) S = true ∧ fullDet U (E amb rC []) C = false ∧
    ownText amb rC C ≠ ownText amb rP C ∧ fullText amb rC P = fullText amb rP P ∧
    fullText amb rC S = fullText amb rP S ∧ fullText amb rC C ≠ fullText amb rP C ∧
    ((E est rP []).u C).det = true ∧ ((E est rP []).u P).det = true ∧ fullDet U (E est rP []) P = true := by
  decide

open WO in
/-- Non-vacuity of ownership under events: a re-enactment of the paragraph
with established words resolves it and c); with disputed words (a one-line
payload) leaves them undetermined, existence and full text determined; c)
re-enacted or repealed alone is applied, determines c) at most, and the
paragraph's full text is no longer determined; a change of a) applies and
keeps it; a change of the paragraph's subtree and an insertion under it are
`input`. -/
theorem witness_owner_events :
    let pe := fun (r : Addr) (t : List Nat) (o : Option (Addr × Nat)) => (⟨r, t, none, o⟩ : PE)
    ((E amb rC [ev 1 (.reenact 1 [pe [] [2] none, pe [(6, 1)] [3] none, pe [(6, 3)] [4] none]) P]).u C).det = true ∧
    ((E amb rC [ev 1 (.reenact 1 [pe [] [2] none, pe [(6, 1)] [3] none, pe [(6, 3)] [4] none]) P]).u P).det = true ∧
    ((E amb rC [ev 1 (.reenact 1 [pe [] [2] (some ([], 2)), pe [(6, 1)] [3] none, pe [(6, 3)] [4, 5] (some ([], 2))]) P]).u C).det = false ∧
    ((E amb rC [ev 1 (.reenact 1 [pe [] [2] (some ([], 2)), pe [(6, 1)] [3] none, pe [(6, 3)] [4, 5] (some ([], 2))]) P]).u C).ex = true ∧
    fullDet U (E amb rC [ev 1 (.reenact 1 [pe [] [2] (some ([], 2)), pe [(6, 1)] [3] none, pe [(6, 3)] [4, 5] (some ([], 2))]) P]) P = true ∧
    ((E amb rC [ev 1 (.reenact 3 [pe [] [9] none]) C]).u C).det = true ∧
    ((E amb rC [ev 1 (.reenact 3 [pe [] [9] none]) C]).u P).det = false ∧
    fullDet U (E amb rC [ev 1 (.reenact 3 [pe [] [9] none]) C]) P = false ∧
    ((E amb rC [ev 1 .repeal C]).u C).v.life = .repealed ∧
    fullDet U (E amb rC [ev 1 .repeal C]) P = false ∧
    ((E amb rC [ev 1 (.replaceText [3] [7] false) A]).u A).v.text = [7] ∧
    fullDet U (E amb rC [ev 1 (.replaceText [3] [7] false) A]) P = true ∧
    ((E amb rC [ev 1 (.replaceText [3] [7] false) P]).u A).blk = [.input 1] ∧
    ((E amb rC [ev 1 (.insert 4 [pe [] [8] none] none) D]).u D).blk = [.input 1] := by
  decide

open WO in
/-- Typed destructive operations on a disputed closing-words chain (A3 Phase 2.1
integration): AnnulText and DeleteText of the disputed words on the last point,
or AnnulText over the paragraph's subtree, read an undetermined own text, so
they are held (`input`), never applied to a guessed owner; AnnulUnit of the last
point needs only its existence and is applied, and the paragraph's full text is
then not determined (the words may have gone with it); an ANNUL carrying the
words is refused `scope`. -/
theorem witness_scope_owner :
    ((E amb rC [ev 1 (.annulText [5] false) C]).u C).blk = [.owner P 2, .input 1] ∧
    ((E amb rC [ev 1 (.annulText [5] false) C]).u C).v.text = [4, 5] ∧
    ((E amb rC [ev 1 (.repealText [5] false) C]).u C).blk = [.owner P 2, .input 1] ∧
    ((E amb rC [ev 1 (.annulText [5] false) P]).u P).blk = [.owner P 2, .input 1] ∧
    ((E amb rC [ev 1 .annul C]).u C).v.life = .repealed ∧ ((E amb rC [ev 1 .annul C]).u C).ex = true ∧
    fullDet U (E amb rC [ev 1 .annul C]) P = false ∧
    ((E amb rC [ev 1 (.unitWithOld true [5]) C]).u C).blk = [.owner P 2, .refused 1 .scope] ∧
    ((E amb rC [ev 1 (.unitWithOld true [5]) C]).u C).v.life = .inForce := by
  decide

/-! ## Destructive scope (A3 Phase 2.1)

A text-level operation never becomes a unit-level one: the types are distinct
constructors with no conversion, a text-level type never changes a unit's
existence or lifecycle, every lifecycle change of a run is attributed to a
unit-level operation on the unit or an ancestor, a unit-level end changes
only its target's subtree, and an untyped boundary event is refused. -/

/-- **Existence frame**: a text-level operation (ReplaceText, DeleteText,
AnnulText, ReplaceTitle) changes no unit's lifecycle, so no unit's existence. -/
theorem text_existence_frame (s : St) (e : Event) (h : textOp e.op = true) (a : Addr) :
    (effOp s e a).life = (s a).life := by
  unfold effOp
  cases hop : e.op with
  | replaceText o n al => simp only; split <;> rfl
  | repealText o al => simp only; split <;> rfl
  | annulText o al => simp only; split <;> rfl
  | replaceTitle n => simp only; split <;> rfl
  | simText rs us => simp only; split <;> simp
  | _ => simp [hop, textOp] at h

/-- AnnulText has DeleteText's textual effect, and stays a distinct type. -/
theorem annulText_as_deleteText (s : St) (e : Event) (o : List Nat) (al : Bool) :
    effOp s { e with op := .annulText o al } = effOp s { e with op := .repealText o al } ∧
    Op.annulText o al ≠ Op.repealText o al ∧ Op.annulText o al ≠ Op.annul := by
  refine ⟨?_, ?_, ?_⟩
  · funext a; simp [effOp]
  · intro h; cases h
  · intro h; cases h

/-- An untyped boundary event (a unit-level end with words, a text type with
none) is refused `scope`, whatever the state. -/
theorem illScoped_refused (U : List Addr) (s : St) (e : Event) (h : illScoped e.op = true) :
    preOp U s e = some .scope := by
  simp [preOp, h]

/-- **Unit-level ends are local**: a repeal or an annulment leaves every unit
outside its target's subtree as it was, and ends exactly the units inside. -/
theorem destructive_local (E : Eng) (e : Event) d (h : e.op = .repeal ∨ e.op = .annul) (a : Addr) :
    (isPre e.target a = false → (aApply E e d).u a = E.u a) ∧
    (isPre e.target a = true → ((aApply E e d).u a).v = endV (E.u a).v) := by
  refine ⟨aApply_out E e d a, fun ha => ?_⟩
  rw [aApply_v E e d a ha]
  rcases h with h | h <;> simp [effOp, h, ha, vals]

/-- A lifecycle changes only under a unit-level operation, in its target's
subtree. -/
theorem life_change_eff (s : St) (e : Event) (a : Addr) (h : (effOp s e a).life ≠ (s a).life) :
    unitOp e.op = true ∧ isPre e.target a = true := by
  refine ⟨?_, ?_⟩
  · cases hop : e.op with
    | reenact l p => rfl
    | insert l p an => rfl
    | repeal => rfl
    | annul => rfl
    | commence => rfl
    | unitWithOld f o => exact absurd (by simp [effOp, hop]) h
    | unplacedEnd b => exact absurd (by simp [effOp, hop]) h
    | replaceText o n al => exact absurd (text_existence_frame s e (by rw [hop]; rfl) a) h
    | repealText o al => exact absurd (text_existence_frame s e (by rw [hop]; rfl) a) h
    | annulText o al => exact absurd (text_existence_frame s e (by rw [hop]; rfl) a) h
    | replaceTitle n => exact absurd (text_existence_frame s e (by rw [hop]; rfl) a) h
    | simText rs us => exact absurd (text_existence_frame s e (by rw [hop]; rfl) a) h
  · cases hp : isPre e.target a with
    | true => rfl
    | false => exact absurd (by rw [frame s e a hp]) h

theorem aApply_life_change (E : Eng) (e : Event) d (a : Addr)
    (h : ((aApply E e d).u a).v.life ≠ (E.u a).v.life) :
    unitOp e.op = true ∧ isPre e.target a = true := by
  cases hp : isPre e.target a with
  | false => rw [aApply_out E e d a hp] at h; exact absurd rfl h
  | true => rw [aApply_v E e d a hp] at h; exact ⟨(life_change_eff (vals E) e a h).1, rfl⟩

theorem tryG_life_change (U : List Addr) d : ∀ (g : List Event) (E E' : Eng), tryG U d E g = .ok E' →
    ∀ a, (E'.u a).v.life ≠ (E.u a).v.life → ∃ e ∈ g, unitOp e.op = true ∧ isPre e.target a = true
  | [], E, E', h, a, hne => by simp [tryG] at h; subst h; exact absurd rfl hne
  | e :: es, E, E', h, a, hne => by
    simp only [tryG] at h
    split at h
    · cases h
    · split at h
      · cases h
      · by_cases h1 : ((aApply E e d).u a).v.life = (E.u a).v.life
        · obtain ⟨x, hx, hx'⟩ := tryG_life_change U d es _ _ h a (by rw [h1]; exact hne)
          exact ⟨x, List.mem_cons_of_mem _ hx, hx'⟩
        · exact ⟨e, List.mem_cons_self, aApply_life_change E e d a h1⟩

/-- **Attribution, one instruction**: a step changes a unit's lifecycle only
through a unit-level operation of the instruction on the unit or an ancestor
(held, refused and uncertain instructions change no value). -/
theorem scope_attributed (U : List Addr) d (E : Eng) (g : List Event) (a : Addr)
    (h : ((estepG U d E g).u a).v.life ≠ (E.u a).v.life) :
    ∃ e ∈ g, unitOp e.op = true ∧ isPre e.target a = true := by
  unfold estepG at h
  split at h
  · exfalso; apply h
    split
    · simp [markF_v]
    · simp only; split <;> simp [markK_v]
  · split at h
    · rename_i E' hok; exact tryG_life_change U d g E E' hok a h
    · exfalso; apply h; simp [markK_v]
    · exfalso; apply h; simp [markU_v]

theorem markPairs_v (d : Nat) : ∀ (ps : List (List Event × List Event)) (E : Eng) (a : Addr),
    ((markPairs d E ps).u a).v = (E.u a).v
  | [], _, _ => rfl
  | p :: ps, E, a => by
    show ((markPairs d (markU E (targets p.1 ++ targets p.2) [.conflict (gId p.1), .conflict (gId p.2)] d)
      ps).u a).v = (E.u a).v
    rw [markPairs_v d ps _ a, markU_v]

/-- The same for one instruction, in whatever order of its operations. -/
theorem estepI_attributed (U : List Addr) d (E : Eng) (g : List Event) (a : Addr)
    (h : ((estepI U d E g).u a).v.life ≠ (E.u a).v.life) :
    ∃ e ∈ g, unitOp e.op = true ∧ isPre e.target a = true := by
  unfold estepI at h
  split at h
  · exact scope_attributed U d E g a h
  split at h
  · obtain ⟨e, he, hx⟩ := scope_attributed U d E _ a h
    exact ⟨e, (icanon_perm g).mem_iff.1 he, hx⟩
  split at h
  · exfalso; apply h; simp [markU_v]
  · rw [mergeI_v, fixA_u] at h
    obtain ⟨e, he, hx⟩ := scope_attributed U d E _ a h
    exact ⟨e, items_unit U g e ((icanon_perm _).mem_iff.1 he) hx.1, hx⟩

theorem fold_life (U : List Addr) d : ∀ (gs : List (List Event)) (E : Eng) (a : Addr),
    ((gs.foldl (stepN U d) E).u a).v.life ≠ (E.u a).v.life →
    ∃ g ∈ gs, ∃ e ∈ g, unitOp e.op = true ∧ isPre e.target a = true
  | [], E, a, h => absurd rfl h
  | g :: gs, E, a, h => by
    simp only [List.foldl] at h
    by_cases h1 : ((stepN U d E g).u a).v.life = (E.u a).v.life
    · obtain ⟨g', hg', hx⟩ := fold_life U d gs _ a (by rw [h1]; exact h)
      exact ⟨g', List.mem_cons_of_mem _ hg', hx⟩
    · rw [stepN, norm_u] at h1
      exact ⟨g, List.mem_cons_self, estepI_attributed U d E g a h1⟩

theorem groupGo_mem : ∀ (es : List Event) (acc : List (List Event)) (g : List Event),
    g ∈ groupGo es acc → ∀ e ∈ g, e ∈ es ∨ ∃ g' ∈ acc, e ∈ g'
  | [], acc, g, hg, e, he => by
    simp only [groupGo, List.mem_reverse] at hg; exact Or.inr ⟨g, hg, he⟩
  | x :: xs, [], g, hg, e, he => by
    simp only [groupGo] at hg
    rcases groupGo_mem xs _ g hg e he with h | ⟨g', hg', he'⟩
    · exact Or.inl (List.mem_cons_of_mem _ h)
    · simp at hg'; subst hg'; simp at he'; exact Or.inl (by rw [he']; exact List.mem_cons_self)
  | x :: xs, c :: acc, g, hg, e, he => by
    simp only [groupGo] at hg
    split at hg
    · split at hg
      · rcases groupGo_mem xs _ g hg e he with h | ⟨g', hg', he'⟩
        · exact Or.inl (List.mem_cons_of_mem _ h)
        · simp only [List.mem_cons] at hg'
          rcases hg' with rfl | hg'
          · simp only [List.mem_append, List.mem_singleton] at he'
            rcases he' with he' | rfl
            · exact Or.inr ⟨_, List.mem_cons_self, he'⟩
            · exact Or.inl (List.mem_cons_self)
          · exact Or.inr ⟨g', List.mem_cons_of_mem _ hg', he'⟩
      · rcases groupGo_mem xs _ g hg e he with h | ⟨g', hg', he'⟩
        · exact Or.inl (List.mem_cons_of_mem _ h)
        · simp only [List.mem_cons] at hg'
          rcases hg' with rfl | rfl | hg'
          · simp at he'; exact Or.inl (by rw [he']; exact List.mem_cons_self)
          · exact Or.inr ⟨_, List.mem_cons_self, he'⟩
          · exact Or.inr ⟨g', List.mem_cons_of_mem _ hg', he'⟩
    · rcases groupGo_mem xs _ g hg e he with h | ⟨g', hg', he'⟩
      · exact Or.inl (List.mem_cons_of_mem _ h)
      · simp only [List.mem_cons] at hg'
        rcases hg' with rfl | hg'
        · simp at he'; exact Or.inl (by rw [he']; exact List.mem_cons_self)
        · exact Or.inr ⟨g', List.mem_cons_of_mem _ hg', he'⟩

theorem gatherGo_mem : ∀ (n : Nat) (l : List (List Event)) (g : List Event), g ∈ gatherGo n l →
    ∀ e ∈ g, ∃ g' ∈ l, e ∈ g'
  | 0, l, g, hg, e, he => ⟨g, hg, he⟩
  | _ + 1, [], g, hg, _, _ => by simp [gatherGo] at hg
  | n + 1, x :: xs, g, hg, e, he => by
    simp only [gatherGo, List.mem_cons] at hg
    rcases hg with rfl | hg
    · simp only [List.mem_append, List.mem_flatten, List.mem_filter] at he
      rcases he with he | ⟨g', ⟨hg', _⟩, he⟩
      · exact ⟨x, List.mem_cons_self, he⟩
      · exact ⟨g', List.mem_cons_of_mem _ hg', he⟩
    · obtain ⟨g', hg', he'⟩ := gatherGo_mem n _ g hg e he
      exact ⟨g', List.mem_cons_of_mem _ (List.mem_filter.1 hg').1, he'⟩

theorem schedule_mem (es : List Event) (t : Nat) (g : List Event) (hg : g ∈ schedule es t) (e : Event)
    (he : e ∈ g) : e ∈ es := by
  have hg0 : g ∈ groups (sortE (es.filter (fun e => decide (date e ≤ t)))) := hg
  obtain ⟨g1, hg1, he1⟩ := gatherGo_mem _ _ g hg0 e he
  rcases groupGo_mem _ [] g1 hg1 e he1 with h | ⟨_, h, _⟩
  · exact (List.mem_filter.1 ((sortE_perm _).mem_iff.1 h)).1
  · cases h

/-- **Attribution, end to end**: every lifecycle change a run makes, from the
base to any date, comes from a unit-level operation of the input on the unit
or an ancestor. No text-level operation, at any step, changes a lifecycle. -/
theorem run_scope_attributed (U : List Addr) (s : St) (es : List Event) (t : Nat) (a : Addr)
    (h : ((run U s es t).u a).v.life ≠ (s a).life) :
    ∃ e ∈ es, unitOp e.op = true ∧ isPre e.target a = true := by
  suffices hb : ∀ (bs : List (List (List Event))) (E : Eng), (∀ b ∈ bs, ∀ g ∈ b, g ∈ schedule es t) →
      ((bs.foldl (stepBlock U) E).u a).v.life ≠ (E.u a).v.life →
      ∃ e ∈ es, unitOp e.op = true ∧ isPre e.target a = true by
    exact hb (blocks (schedule es t)) (initE s) (fun b hb g hg => blocks_mem _ b hb g hg)
      (by simpa [run, runFrom, initE] using h)
  intro bs
  induction bs with
  | nil => intro E _ h; exact absurd rfl h
  | cons b bs ih =>
    intro E hb h
    simp only [List.foldl] at h
    by_cases h1 : ((stepBlock U E b).u a).v.life = (E.u a).v.life
    · exact ih _ (fun b' hb' => hb b' (List.mem_cons_of_mem _ hb')) (by rw [h1]; exact h)
    · simp only [stepBlock, norm_u, mergeU_v, runB] at h1
      obtain ⟨g, hg, e, he, hx⟩ := fold_life U (bDate b) (canon b) E a h1
      exact ⟨e, schedule_mem es t g (hb b List.mem_cons_self g ((canon_perm b).mem_iff.1 hg)) e he, hx⟩

/-- A run of text-level (or refused untyped) operations only keeps every
unit's lifecycle, so every unit's existence. -/
theorem run_text_life (U : List Addr) (s : St) (es : List Event) (t : Nat)
    (h : ∀ e ∈ es, unitOp e.op = false) (a : Addr) : ((run U s es t).u a).v.life = (s a).life := by
  by_cases hc : ((run U s es t).u a).v.life = (s a).life
  · exact hc
  · obtain ⟨e, he, hu, _⟩ := run_scope_attributed U s es t a hc
    rw [h e he] at hu; cases hu

theorem text_not_unit (o : Op) (h : textOp o = true ∨ illScoped o = true) : unitOp o = false := by
  cases o <;> simp_all [textOp, illScoped, unitOp]

open W in
/-- Non-vacuity, one witness per type on § 1 (1) (text [2, 3]): AnnulText
removes the words and the unit stays in force, determined; DeleteText gives
the same text; ReplaceText; ReEnactUnit; AnnulUnit and RepealUnit end the
unit and its subtree (§ 1 annulled ends § 1 (1)) and nothing above it; an
untyped end with words, and AnnulText without words, are refused `scope` and
change nothing; AnnulText of absent words is refused `occurrence`. -/
theorem witness_scope :
    at_ [ev 1 (.annulText [3] false) P1 2] 2 P1 = ⟨⟨.inForce, [2], none⟩, true, true, true, [], 0, []⟩ ∧
    (at_ [ev 1 (.repealText [3] false) P1 2] 2 P1).v = (at_ [ev 1 (.annulText [3] false) P1 2] 2 P1).v ∧
    (at_ [ev 1 (.replaceText [3] [7] false) P1 2] 2 P1).v = ⟨.inForce, [2, 7], none⟩ ∧
    (at_ [ev 1 (.reenact 1 [⟨[], [8], none, none⟩]) P1 2] 2 P1).v = ⟨.inForce, [8], none⟩ ∧
    (at_ [ev 1 .annul P1 2] 2 P1).v.life = .repealed ∧
    (at_ [ev 1 .annul P1 2] 2 S).v.life = .inForce ∧
    (at_ [ev 1 .annul S 2] 2 P1).v.life = .repealed ∧
    (at_ [ev 1 .repeal P1 2] 2 P1).v.life = .repealed ∧
    (at_ [ev 1 .repeal P1 2] 2 T).v.life = .inForce ∧
    at_ [ev 1 (.unitWithOld true [3]) P1 2] 2 P1 = ⟨⟨.inForce, [2, 3], none⟩, false, false, false, [.refused 1 .scope], 2, []⟩ ∧
    (at_ [ev 1 (.unitWithOld false [3]) P1 2] 2 P1).blk = [.refused 1 .scope] ∧
    (at_ [ev 1 (.annulText [] false) P1 2] 2 P1).blk = [.refused 1 .scope] ∧
    (at_ [ev 1 (.repealText [] false) P1 2] 2 P1).blk = [.refused 1 .scope] ∧
    (at_ [ev 1 (.annulText [9] false) P1 2] 2 P1).blk = [.refused 1 .occurrence] := by
  decide

/-! ## Container membership (A3 Phase 2.1 integration, design § 13)

The `mem` rows run the C on a base listed nested (containers before sections)
with document positions; the model places every unit under its containers by
document order (`nest`) and refuses an end whose membership is not established
(`trEv`). -/

theorem memTable0 : memRows0.all checkMemRow = true := by decide

/-- **Container ends are local** (`destructive_local` generalised to container
subtrees): a unit-level end of a container, placed by the layout, ends exactly
the units of its subtree, which holds its established members' subtrees, and
leaves every other unit as it was (existence frame). -/
theorem container_end_local (lay : Lay) (U : List Addr) (E : Eng) (e : Event) d (c : Addr)
    (h : e.op = .repeal ∨ e.op = .annul) (ht : e.target = nest lay U c) (a : Addr) :
    (isPre (nest lay U c) (nest lay U a) = false → (aApply E e d).u (nest lay U a) = E.u (nest lay U a)) ∧
    (isPre (nest lay U c) (nest lay U a) = true →
      ((aApply E e d).u (nest lay U a)).v = endV (E.u (nest lay U a)).v) := by
  rw [← ht]; exact destructive_local E e d h (nest lay U a)

/-- An end whose membership is not established is refused `membership`, in
every state, and has no effect: never guessed. -/
theorem membership_refused (U : List Addr) (s : St) (e : Event) (b : Bool) (h : e.op = .unplacedEnd b) :
    preOp U s e = some .membership ∧ effOp s e = s := by
  refine ⟨by simp [preOp, h, illScoped, unplaced], ?_⟩
  funext a; simp [effOp, h]

namespace WM
def P : Addr := [(1, 1)]
def C1 : Addr := [(2, 1)]
def S1 : Addr := [(3, 1)]
def C2 : Addr := [(2, 2)]
def S2 : Addr := [(3, 2)]
def X1 : Addr := [(4, 1)]
def X2 : Addr := [(4, 2)]
def X3 : Addr := [(4, 3)]
def X4 : Addr := [(4, 4)]
def X5 : Addr := [(4, 5)]
def X6 : Addr := [(4, 6)]
/-- The `mem` rows' base, listed nested, with document positions. -/
def lay : Lay := [(P, 10), (C1, 20), (S1, 30), (C2, 100), (S2, 60), (X1, 40), (X2, 50), (X4, 70), (X6, 110)]
/-- The same units with their list positions as if they were document order. -/
def listLay : Lay := [(P, 0), (C1, 1), (S1, 2), (C2, 3), (S2, 4), (X1, 5), (X2, 6), (X4, 7), (X6, 8)]
def U : List Addr := [[], P, C1, S1, C2, S2, X1, X2, X3, X4, X5, X6]
end WM

open WM in
/-- Non-vacuity of membership: by document order chapter 1 holds subtitle 2
and § 4, not § 6; by list order § 4 would lie in chapter 2 (the defect the
order excludes); an added § 3 between two of chapter 1's sections lies in it
(its subtitle not established), an added § 5 at its end in neither chapter
(not established); nesting places § 4 under part, chapter 1 and subtitle 2. -/
theorem witness_membership :
    memI lay C1 X4 = some true ∧ memI lay C1 S2 = some true ∧ memI lay C1 X6 = some false ∧
    memI lay S2 X2 = some false ∧ memI lay C2 X6 = some true ∧
    memI listLay C1 X4 = some false ∧ memI listLay C2 X4 = some true ∧
    memI lay C1 X3 = some true ∧ memI lay S1 X3 = none ∧ memI lay C2 X3 = some false ∧
    memI lay C1 X5 = none ∧ memI lay C2 X5 = none ∧ memI lay P X5 = some true ∧
    nest lay U X4 = [(1, 1), (2, 1), (3, 2), (4, 4)] ∧ nest lay U X3 = [(1, 1), (2, 1), (4, 3)] ∧
    isPre (nest lay U C1) (nest lay U X4) = true ∧ isPre (nest lay U C1) (nest lay U X6) = false ∧
    isPre (nest lay U C1) (nest lay U X5) = false := by
  decide

/-! ## Structural repeal over historical membership (A3 Phase 2.2, design § 15)

A repeal of a part, chapter or subtitle ends its heading and every unit of its
membership **at the repeal's effective date**, with all their subordinate
structure. The `hist` rows (`memRows1`) run the C on the `mem` base with
insertions before, on and after the end's date, held and unresolved
insertions and ends, an already repealed member, a repeal twice, adjacent
chapters, the part and a subtitle, and a held change of the heading (a
renumbering the automatic path cannot type). -/

theorem memTable1 : memRows1.all checkMemRow = true := by decide

/-- **Membership is historical (after the date excluded):** an event that takes
effect after an end's date never changes the end's possible members, so never
its translation. -/
theorem hist_later_irrelevant (lay : Lay) (U : List Addr) (es : List Event) (e f : Event) (d : Nat)
    (he : e.eff = some d) (hf : d < date f) :
    possD lay U (f :: es) e = possD lay U es e := by
  unfold possD mayExist
  have h : decide (date f ≤ d) = false := by simp; omega
  simp [he, h]

theorem hist_later_trEv (lay : Lay) (U : List Addr) (es : List Event) (e f : Event) (d : Nat)
    (he : e.eff = some d) (hf : d < date f) :
    trEv lay U (f :: es) e = trEv lay U es e := by
  simp only [trEv, possR, hist_later_irrelevant lay U es e f d he hf]

/-- **Membership is historical (before the date included):** a unit of
unestablished membership created by an event that takes effect by the end's
date is a possible member of the end. -/
theorem hist_earlier_member (lay : Lay) (U : List Addr) (es : List Event) (e f : Event) (x : Addr) (d : Nat)
    (he : e.eff = some d) (hf : f ∈ es) (hc : creates f x = true) (hd : date f ≤ d)
    (hx : x ∈ U) (h1 : x.length = 1) (hm : memI lay e.target x = none) :
    x ∈ possD lay U es e := by
  unfold possD mayExist
  simp only [List.mem_filter, he]
  refine ⟨hx, ?_⟩
  have hany : es.any (fun g => creates g x && decide (date g ≤ d)) = true :=
    List.any_eq_true.mpr ⟨f, hf, by simp [hc, hd]⟩
  simp [h1, hm, hany]

/-- A unit the base does not have and no event creates by the end's date is
never a possible member. -/
theorem hist_after_excluded (lay : Lay) (U : List Addr) (es : List Event) (e : Event) (x : Addr) (d : Nat)
    (he : e.eff = some d) (hb : posIn lay x = none)
    (hn : ∀ f ∈ es, creates f x = true → d < date f) :
    x ∉ possD lay U es e := by
  unfold possD mayExist
  have hany : es.any (fun g => creates g x && decide (date g ≤ d)) = false := by
    apply List.any_eq_false.mpr
    intro g hg hgc
    simp only [Bool.and_eq_true, decide_eq_true_eq] at hgc
    have := hn g hg hgc.1
    omega
  simp [he, hb, hany]

/-- **Exact application:** a unit-level end with no possible member is one
event on the nested container: its heading and every established member's
subtree (`container_end_local`). -/
theorem struct_end_exact (lay : Lay) (U : List Addr) (es : List Event) (e : Event)
    (hop : e.op = .repeal ∨ e.op = .annul) (hD : possD lay U es e = []) :
    trEv lay U es e = [{ e with target := nest lay U e.target }] := by
  rcases hop with h | h <;> simp [trEv, h, hD]

/-- **No effect outside membership:** with no possible member, the structural
repeal ends exactly the units nested under the container (its heading, its
members and their subordinate structure) and leaves every other unit as it
was. -/
theorem struct_end_local (lay : Lay) (U : List Addr) (es : List Event) (E : Eng) (e : Event) d (a : Addr)
    (hop : e.op = .repeal ∨ e.op = .annul) (hD : possD lay U es e = []) :
    ∀ e' ∈ trEv lay U es e,
      (isPre (nest lay U e.target) (nest lay U a) = false → (aApply E e' d).u (nest lay U a) = E.u (nest lay U a)) ∧
      (isPre (nest lay U e.target) (nest lay U a) = true →
        ((aApply E e' d).u (nest lay U a)).v = endV (E.u (nest lay U a)).v) := by
  rw [struct_end_exact lay U es e hop hD]
  intro e' he'
  simp only [List.mem_singleton] at he'
  subst he'
  exact container_end_local lay U E { e with target := nest lay U e.target } d e.target hop rfl a

/-- **Unknown membership ⇒ uncertainty on the full candidate set:** with a
possible member, the end and a copy for every possible member are
`unplacedEnd`, refused `membership` with no effect (`membership_refused`), so
the container's subtree and every possible member's are marked uncertain. -/
theorem struct_end_unknown (lay : Lay) (U : List Addr) (es : List Event) (e : Event) (x : Addr)
    (hop : e.op = .repeal ∨ e.op = .annul) (hc : isCont e.target = true) (hx : x ∈ possD lay U es e) :
    (∃ e' ∈ trEv lay U es e, e'.target = nest lay U e.target ∧ unplaced e'.op = true) ∧
    (∃ e' ∈ trEv lay U es e, e'.target = nest lay U x ∧ unplaced e'.op = true) := by
  have hne : (possD lay U es e).isEmpty = false := by
    cases h : possD lay U es e with
    | nil => rw [h] at hx; simp at hx
    | cons _ _ => rfl
  rcases hop with h | h
  · simp only [trEv, h, hc, hne, Bool.not_false, Bool.and_self, ite_true]
    exact ⟨⟨_, List.mem_cons_self, rfl, rfl⟩,
      ⟨_, List.mem_cons_of_mem _ (List.mem_map_of_mem hx), rfl, rfl⟩⟩
  · simp only [trEv, h, hc, hne, Bool.not_false, Bool.and_self, ite_true]
    exact ⟨⟨_, List.mem_cons_self, rfl, rfl⟩,
      ⟨_, List.mem_cons_of_mem _ (List.mem_map_of_mem hx), rfl, rfl⟩⟩

/-- **Idempotence, no resurrection:** an end of an ended unit changes nothing;
a repealed, never commenced or absent unit stays as it is, and no end makes a
unit live. -/
theorem end_idempotent (v : UV) :
    endV (endV v) = endV v ∧ (v.life = .repealed → endV v = v) ∧ (v.life = .never → endV v = v) ∧
    (v.life = .absent → endV v = v) ∧ live (endV v).life = false := by
  cases v with
  | mk l t ti => cases l <;> simp [endV, endL, live]

namespace WH
open WM
def rep (t : Addr) (d : Option Nat) : Event := ⟨1, 1, .repeal, t, false, d, 1, 1, 1, true, false, []⟩
def ins (x : Addr) (l : Nat) (d : Nat) (prom := d) : Event := ⟨2, 2, .insert l [] none, x, false, some d, prom, 2, 2, true, false, []⟩
def insU (x : Addr) (l : Nat) (prom : Nat) : Event := ⟨2, 2, .insert l [] none, x, false, none, prom, 2, 2, true, false, []⟩
end WH

open WM WH in
/-- Non-vacuity of historical membership: § 5 (unestablished in chapter 1)
inserted after the chapter's repeal is no possible member, inserted before or on
the date, or with an unresolved time promulgated by then, it is; a promulgation
after the date excludes it; an end of unresolved time reads every unit; § 3
(established) and the part's members are never possible members; and the end
with § 5 a possible member is refused with copies on chapter 1 and § 5. -/
theorem witness_hist :
    possD lay U [ins X5 5 3] (rep C1 (some 2)) = [] ∧
    possD lay U [ins X5 5 2] (rep C1 (some 3)) = [X5] ∧
    possD lay U [ins X5 5 3] (rep C1 (some 3)) = [X5] ∧
    possD lay U [insU X5 5 2] (rep C1 (some 3)) = [X5] ∧
    possD lay U [insU X5 5 4] (rep C1 (some 3)) = [] ∧
    possD lay U [ins X5 5 3] (rep C1 none) = [X5] ∧
    possD lay U [ins X3 3 2] (rep C1 (some 3)) = [] ∧
    possD lay U [ins X5 5 2] (rep P (some 3)) = [] ∧
    (trEv lay U [ins X5 5 2] (rep C1 (some 3))).map (fun e => (e.op, e.target)) =
      [(.unplacedEnd false, nest lay U C1), (.unplacedEnd false, nest lay U X5)] ∧
    (trEv lay U [ins X5 5 3] (rep C1 (some 2))).map (fun e => (e.op, e.target)) =
      [(.repeal, nest lay U C1)] := by
  decide

/-! ## Membership-changing replacement (A3 Phase 2.3, docs/a3/mt-p23-struct.md)

A subtitle re-enacted with a payload that holds some of the sections it heads (TV/2021/130
§ 74: the Mt.'s subtitle 87 with § 196 only; § 197 omitted). Under the layout the subtitle's
subtree holds its established members, so the model's re-enactment (`effOp`) replaces the
heading, gives each member the payload holds its payload value and ends each member it omits,
with its subordinate structure; nothing outside the subtree changes. A possible member the
payload does not name refuses the replacement (`membership`, with copies: never guessed). The
`rep` rows (`memRows2`) run the C's compound (src/apply/apply.c, `compound_heads`: the omitted
heads end with the instruction) on the `mem` base: the full and the reduced payload, held, of
unresolved time, with a possible member (omitted, or with the payload naming every head), a
member inserted after the replacement, in one instruction with a refused operation, a later
change of the omitted section, and an omitted section already repealed. -/

theorem memTable2 : memRows2.all checkMemRow = true := by decide

/-- **Effect of the replacement**: inside the replaced unit's subtree, a unit the payload does
not hold ends (an omitted member and its subordinate structure); outside it, every unit keeps
its value (neighbouring sections keep their ownership). -/
theorem replace_effect (s : St) (e : Event) (l : Nat) (pay : List PE) (h : e.op = .reenact l pay)
    (a : Addr) :
    (isPre e.target a = false → effOp s e a = s a) ∧
    (isPre e.target a = true → payAt pay (a.drop e.target.length) = none → effOp s e a = endV (s a)) := by
  refine ⟨fun hp => frame s e a hp, fun hp hn => ?_⟩
  simp [effOp, h, hp, hn]

/-- **Neighbours keep their ownership**: a unit not nested under the replaced container (a
section of another subtitle or chapter, or a non-member) is unchanged. -/
theorem replace_neighbours (lay : Lay) (U : List Addr) (s : St) (e : Event) (c a : Addr)
    (ht : e.target = nest lay U c) (hn : isPre (nest lay U c) (nest lay U a) = false) :
    effOp s e (nest lay U a) = s (nest lay U a) := by
  rw [← ht] at hn; exact frame s e _ hn

/-- **Exact application**: with no omitted possible member, the replacement is one event on
the nested container. -/
theorem replace_exact (lay : Lay) (U : List Addr) (es : List Event) (e : Event) (l : Nat)
    (pay : List PE) (h : e.op = .reenact l pay) (hR : possR lay U es e pay = []) :
    trEv lay U es e = [{ e with target := nest lay U e.target }] := by
  simp [trEv, h, hR]

/-- **Unknown membership ⇒ uncertainty**: an omitted possible member refuses the replacement:
the container and every such unit get an `unplacedEnd` copy, refused `membership` with no
effect (`membership_refused`), so all of them are marked uncertain. -/
theorem replace_unknown (lay : Lay) (U : List Addr) (es : List Event) (e : Event) (l : Nat)
    (pay : List PE) (x : Addr) (h : e.op = .reenact l pay) (hc : isCont e.target = true)
    (hp : compoundPay pay = true) (hx : x ∈ possR lay U es e pay) :
    (∃ e' ∈ trEv lay U es e, e'.target = nest lay U e.target ∧ unplaced e'.op = true) ∧
    (∃ e' ∈ trEv lay U es e, e'.target = nest lay U x ∧ unplaced e'.op = true) := by
  have hne : (possR lay U es e pay).isEmpty = false := by
    cases hh : possR lay U es e pay with
    | nil => rw [hh] at hx; simp at hx
    | cons _ _ => rfl
  simp only [trEv, h, hc, hp, hne, Bool.not_false, Bool.and_self, ite_true]
  exact ⟨⟨_, List.mem_cons_self, rfl, rfl⟩,
    ⟨_, List.mem_cons_of_mem _ (List.mem_map_of_mem hx), rfl, rfl⟩⟩

/-- **Every affected section has a structural parent or explicit uncertainty**: for a
replacement of a container, each top-level unit is an established member (nested under it),
established outside it, unable to exist at the replacement's date (never a member: historical
membership), named by the payload (placed by the instrument's own words), or it refuses the
replacement with a copy that marks it uncertain. -/
theorem replace_parent (lay : Lay) (U : List Addr) (es : List Event) (e : Event) (l : Nat)
    (pay : List PE) (x : Addr) (h : e.op = .reenact l pay) (hc : isCont e.target = true)
    (hp : compoundPay pay = true) :
    memI lay e.target x = some true ∨ memI lay e.target x = some false ∨
    x ∉ possD lay U es e ∨ payNames pay x = true ∨
    (∃ e' ∈ trEv lay U es e, e'.target = nest lay U x ∧ unplaced e'.op = true) := by
  cases hm : memI lay e.target x with
  | some b => cases b <;> simp
  | none =>
    by_cases hd : x ∈ possD lay U es e
    · cases hn : payNames pay x
      · have hx : x ∈ possR lay U es e pay := by
          unfold possR; simp only [List.mem_filter]; exact ⟨hd, by simp [hn]⟩
        exact Or.inr (Or.inr (Or.inr (Or.inr (replace_unknown lay U es e l pay x h hc hp hx).2)))
      · exact Or.inr (Or.inr (Or.inr (Or.inl rfl)))
    · exact Or.inr (Or.inr (Or.inl hd))

/-- **Atomic**: an instruction (the replacement with every other operation of its
instruction) applies whole or leaves the state as it was. -/
theorem replace_atomic (U : List Addr) (s : St) (g : List Event) :
    (∃ s', applyAll U s g = some s' ∧ cstepG U s g = s') ∨
      (applyAll U s g = none ∧ cstepG U s g = s) := by
  unfold cstepG
  cases h : applyAll U s g <;> simp

/-- **Earlier membership stays recoverable**: the replacement is no event of any run before its
date, so every earlier state (and the membership read from the layout, which no event changes)
is the one without it; its translation by the layout ignores events after its date
(`hist_later_trEv`). -/
theorem replace_history (U : List Addr) (s : St) (es : List Event) (e : Event) (t : Nat)
    (h : t < date e) : run U s (e :: es) t = run U s es t := by
  have hd : ¬ date e ≤ t := by omega
  simp [run, runFrom, schedule, List.filter_cons, hd]

namespace WR
open WM
def rpl (pay : List PE) (d : Option Nat) : Event := ⟨1, 1, .reenact 1 pay, S1, false, d, 1, 1, 1, true, false, []⟩
def payOne : List PE := [⟨[], [], some [9], none⟩, ⟨X1, [10], none, none⟩]
def payBoth : List PE := [⟨[], [], some [9], none⟩, ⟨X1, [10], none, none⟩, ⟨X2, [11], none, none⟩]
end WR

open WM WH WR in
/-- Non-vacuity of the replacement: subtitle 1 nests §§ 1 and 2, not § 4 or § 6; the reduced
payload holds § 1 and omits § 2 (which ends); with no possible member it is one event on the
nested subtitle; § 3 inserted before it is an omitted possible member (refused, with copies),
also when the payload names every head; § 3 inserted after it never was a member. -/
theorem witness_replace :
    isPre (nest lay U S1) (nest lay U X1) = true ∧ isPre (nest lay U S1) (nest lay U X2) = true ∧
    isPre (nest lay U S1) (nest lay U X4) = false ∧ isPre (nest lay U S1) (nest lay U X6) = false ∧
    payAt payOne ((nest lay U X2).drop (nest lay U S1).length) = none ∧
    payAt payOne ((nest lay U X1).drop (nest lay U S1).length) = some ([10], none) ∧
    possR lay U [] (rpl payOne (some 2)) payOne = [] ∧
    (trEv lay U [] (rpl payOne (some 2))).map (fun e => (e.op, e.target)) =
      [(.reenact 1 payOne, nest lay U S1)] ∧
    possR lay U [ins X3 3 2] (rpl payOne (some 3)) payOne = [X3] ∧
    possR lay U [ins X3 3 2] (rpl payBoth (some 3)) payBoth = [X3] ∧
    (trEv lay U [ins X3 3 2] (rpl payOne (some 3))).map (fun e => (e.op, e.target)) =
      [(.unplacedEnd false, nest lay U S1), (.unplacedEnd false, nest lay U X3)] ∧
    possR lay U [ins X3 3 3] (rpl payOne (some 2)) payOne = [] := by
  decide

open W in
/-- Content recovery (the § 140 shape): a content-only held text change on
§ 1 (1) leaves its existence known; a later certain re-enactment of § 1 (1)
itself determines it again, and the interval stays in its history. With the
same doubt operation-level the re-enactment is held (`input`). -/
theorem witness_content_recovery :
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 false (co := true)] 2 P1).det = false ∧
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 false (co := true)] 2 P1).ex = true ∧
    at_ [ev 1 (.replaceText [2] [7] false) P1 2 false (co := true), ev 2 (.reenact 1 [⟨[], [8], none, none⟩]) P1 3] 3 P1 =
      ⟨⟨.inForce, [8], none⟩, true, true, true, [], 2, [⟨2, 3, 2, [.held 1]⟩]⟩ ∧
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 false, ev 2 (.reenact 1 [⟨[], [8], none, none⟩]) P1 3] 3 P1).blk =
      [.held 1, .input 2] := by
  decide

open W in
/-- Refusal of recovery is reachable: a content-only flag on a repeal is
operation-level (existence unknown, the re-enactment held); a content-only
re-enactment keeps its target's existence and not its descendants'; an
occurrence refusal of a text change raises content only (a later
re-enactment of the unit resolves it), an absent refusal existence too. -/
theorem witness_typed_refusal :
    (at_ [ev 1 .repeal P1 2 false (co := true), ev 2 (.reenact 1 [⟨[], [8], none, none⟩]) P1 3] 3 P1).blk =
      [.held 1, .input 2] ∧
    (at_ [ev 1 (.reenact 1 [⟨[], [9], none, none⟩]) S 2 false (co := true)] 2 S).ex = true ∧
    (at_ [ev 1 (.reenact 1 [⟨[], [9], none, none⟩]) S 2 false (co := true)] 2 P1).ex = false ∧
    (at_ [ev 1 (.replaceText [9] [7] false) P1 2] 2 P1).ex = true ∧
    (at_ [ev 1 (.replaceText [9] [7] false) P1 2, ev 2 (.reenact 1 [⟨[], [8], none, none⟩]) P1 3] 3 P1).det = true ∧
    (at_ [ev 1 .repeal P2 2] 2 P2).ex = false := by
  decide

open W in
/-- History: two holds of § 1 (1), each resolved by a re-enactment of it;
both intervals stay, in order, with their blockers and resolving events. -/
theorem witness_history :
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 false (co := true), ev 2 (.reenact 1 [⟨[], [8], none, none⟩]) P1 3,
          ev 3 (.replaceText [8] [7] false) P1 4 false (co := true), ev 4 (.reenact 1 [⟨[], [9], none, none⟩]) P1 5] 5 P1).hist =
      [⟨2, 3, 2, [.held 1]⟩, ⟨4, 5, 4, [.held 3]⟩] := by
  decide

open W in
/-- Idempotence: a second, identical re-enactment changes nothing. -/
theorem witness_idempotent :
    at_ [ev 1 (.reenact 1 [⟨[], [8], none, none⟩]) P1 2, ev 2 (.reenact 1 [⟨[], [8], none, none⟩]) P1 3] 3 P1 =
      at_ [ev 1 (.reenact 1 [⟨[], [8], none, none⟩]) P1 2] 3 P1 := by
  decide

open W in
/-- Completeness is a label: items published by the date are listed, later
ones not, and the status is the same with or without them. -/
theorem witness_completeness :
    report (run U base [go] 3) [(1, 2), (2, 5)] 3 P1 = (⟨true, true, true, true⟩, [1]) ∧
    (report (run U base [go] 3) [] 3 P1).1 = ⟨true, true, true, true⟩ := by
  decide

/-! ## Per-unit commencement (A3 Phase 2.2)

The three dimensions of a unit (existence, wording, entry into force) and
commencement: a general commencement with explicit exceptions, a separate
(delayed) commencement of the excepted units, changes made before
commencement, a repeal or replacement before commencement, the temporal
selection at the boundaries, and a commencement of unresolved date. -/

/-- **General commencement with exceptions**: a commencement brings into
force exactly the awaiting units of its target's subtree outside its
exceptions; the exception overrides it on the excepted subtrees only, and it
changes no wording anywhere (`commence_w`). -/
theorem commence_exception (s : St) (e : Event) (ex : List Addr) (hop : e.op = .commence ex) (a : Addr) :
    (effOp s e a).life =
      (if isPre e.target a && !covers ex a && (s a).life == .awaiting then .inForce else (s a).life) ∧
    WEq (effOp s e a) (s a) := by
  refine ⟨?_, commence_w s e ex hop a⟩
  unfold effOp; rw [hop]; simp only
  split <;> rfl

theorem commence_exception_keeps (s : St) (e : Event) (ex : List Addr) (hop : e.op = .commence ex) (a : Addr)
    (h : covers ex a = true) : effOp s e a = s a := by
  unfold effOp; rw [hop]; simp [h]

theorem commence_reaches (s : St) (e : Event) (ex : List Addr) (hop : e.op = .commence ex) (a : Addr)
    (hp : isPre e.target a = true) (hx : covers ex a = false) (hl : (s a).life = .awaiting) :
    (effOp s e a).life = .inForce := by
  unfold effOp; rw [hop]; simp [hp, hx, hl]

/-- A commencement changes only awaiting units: a unit repealed before it
commenced (never commenced) never enters into force by a commencement. -/
theorem commence_only_awaiting (s : St) (e : Event) (ex : List Addr) (hop : e.op = .commence ex) (a : Addr)
    (hl : (s a).life ≠ .awaiting) : effOp s e a = s a := by
  unfold effOp; rw [hop]; simp [hl]

/-- **Repeal before commencement**: a repeal (or annulment) of an awaiting
unit makes it never commenced, and no commencement changes that. -/
theorem repeal_before_commence (s : St) (e e2 : Event) (ex : List Addr) (hop : e.op = .repeal ∨ e.op = .annul)
    (hop2 : e2.op = .commence ex) (a : Addr) (hp : isPre e.target a = true) (hl : (s a).life = .awaiting) :
    (effOp s e a).life = .never ∧ effOp (effOp s e) e2 a = effOp s e a := by
  have h1 : (effOp s e a).life = .never := by
    unfold effOp; rcases hop with h | h <;> rw [h] <;> simp [hp, endV, endL, hl]
  exact ⟨h1, commence_only_awaiting _ e2 ex hop2 a (by rw [h1]; simp)⟩

/-- The commencement precondition: a unit that is absent is refused, one
that is in force or repealed is refused `state`, one awaiting or never
commenced (repealed before commencement) is not: the latter changes
nothing. -/
theorem commence_pre (U : List Addr) (s : St) (e : Event) (ex : List Addr) (hop : e.op = .commence ex) :
    preOp U s e = (if (s e.target).life == .absent then some .absent
      else if (s e.target).life != .awaiting && (s e.target).life != .never then some .state else none) := by
  unfold preOp; rw [hop]
  simp only [illScoped, unplaced, Bool.false_eq_true, ite_false]

/-- **Changes before commencement**: a pre-commencement change that applies
(its precondition holds) finds its target awaiting, and a text, title or
re-enactment change leaves it awaiting: the wording changes, the unit is
still not in force. -/
theorem precommence_awaiting (U : List Addr) (s : St) (e : Event) (hpre : preOp U s e = none) (hp : e.pre = true)
    (hop : textOp e.op = true ∨ ∃ l p, e.op = .reenact l p) :
    (s e.target).life = .awaiting ∧ (effOp s e e.target).life = .awaiting := by
  have hl : (s e.target).life = .awaiting := by
    unfold preOp at hpre
    rcases hop with h | ⟨l, p, h⟩
    · cases hop' : e.op <;> rw [hop'] at h hpre <;> simp only [textOp] at h <;> (try cases h) <;>
        cases hlf : (s e.target).life <;> simp_all [illScoped, unplaced, live] <;> (split at hpre <;> simp_all)
    · rw [h] at hpre
      cases hlf : (s e.target).life <;> simp_all [illScoped, unplaced, live] <;> (split at hpre <;> simp_all)
  refine ⟨hl, ?_⟩
  rcases hop with h | ⟨l, p, h⟩
  · unfold effOp
    cases hop' : e.op <;> rw [hop'] at h <;> simp [textOp] at h <;> simp only <;>
      (try split) <;> (try split) <;> simp_all
  · unfold effOp; rw [h]; simp only [isPre_refl, ite_true, List.drop_length]
    obtain ⟨t, ht⟩ := payAt_nil p
    rw [ht]; exact hl

/-- Grouping keeps every event, in order. -/
theorem groupGo_flatten : ∀ (l : List Event) (acc : List (List Event)),
    (groupGo l acc).flatten = acc.reverse.flatten ++ l
  | [], acc => by simp [groupGo]
  | e :: es, [] => by simp [groupGo, groupGo_flatten es [[e]]]
  | e :: es, g :: acc => by
    cases g with
    | nil => simp [groupGo, groupGo_flatten es ([e] :: acc)]
    | cons f fs =>
      simp only [groupGo]
      split
      · rw [groupGo_flatten es ((f :: fs ++ [e]) :: acc)]; simp
      · rw [groupGo_flatten es ([e] :: (f :: fs) :: acc)]; simp

theorem gatherGo_flat_mem : ∀ (n : Nat) (l : List (List Event)) (e : Event),
    e ∈ (gatherGo n l).flatten ↔ e ∈ l.flatten
  | 0, l, e => Iff.rfl
  | _ + 1, [], e => by simp [gatherGo]
  | n + 1, g :: gs, e => by
    simp only [gatherGo, List.flatten_cons, List.mem_append, gatherGo_flat_mem n, List.mem_flatten,
      List.mem_filter]
    constructor
    · rintro ((h | ⟨x, ⟨hx, _⟩, h⟩) | ⟨x, ⟨hx, _⟩, h⟩)
      · exact Or.inl h
      · exact Or.inr ⟨x, hx, h⟩
      · exact Or.inr ⟨x, hx, h⟩
    · rintro (h | ⟨x, hx, h⟩)
      · exact Or.inl (Or.inl h)
      · cases hp : sameG g x
        · exact Or.inr ⟨x, ⟨hx, by simp [hp]⟩, h⟩
        · exact Or.inl (Or.inr ⟨x, ⟨hx, hp⟩, h⟩)

/-- **Temporal selection** (the boundary convention): a snapshot at `t`
applies exactly the events dated on or before `t`. A commencement (or any
change) dated `d` is reflected from the snapshot of `d` itself onwards and
in no snapshot before it: inclusive at `d`, exclusive at `d − 1`. -/
theorem schedule_inclusive (es : List Event) (t : Nat) (e : Event) :
    e ∈ (schedule es t).flatten ↔ e ∈ es ∧ date e ≤ t := by
  simp only [schedule, groups, gatherGo_flat_mem, groupGo_flatten, List.reverse_nil, List.flatten_nil, List.nil_append,
    (sortE_perm _).mem_iff, List.mem_filter, decide_eq_true_eq]

theorem fo_unc (g : List Event) (h : foG g = true) : gUnc g = true := by
  simp only [foG, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff, List.all_eq_true] at h
  obtain ⟨hne, hall⟩ := h
  obtain ⟨e, he⟩ := List.exists_mem_of_ne_nil g hne
  have := hall e he
  simp only [foEv, Bool.and_eq_true, Option.isNone_iff_eq_none] at this
  exact List.any_eq_true.2 ⟨e, he, by simp [uncertainE, this.2]⟩

/-- **Unresolved commencement, exactly**: a group of commencements of
unresolved date whose doubt is the date only leaves every unit outside its
scope (the targets' subtrees outside the exceptions) untouched, and on its
scope keeps the value and the wording determined as they were, while the
lifecycle (entry into force) becomes undetermined and stays covered (`fcov`,
time unknown): uncertainty of type T on exactly the affected units. -/
theorem force_doubt_exact (U : List Addr) d (E : Eng) (g : List Event) (a : Addr) (hf : foG g = true) :
    (fScope g a = false → (estepG U d E g).u a = E.u a) ∧
    (fScope g a = true → ((estepG U d E g).u a).v = (E.u a).v ∧ ((estepG U d E g).u a).wd = (E.u a).wd ∧
      ((estepG U d E g).u a).det = false ∧ ((estepG U d E g).u a).ex = false ∧
      (tstatus (estepG U d E g) a).t = false) ∧
    (estepG U d E g).sticky = E.sticky := by
  have he : estepG U d E g = markF E g d := by simp [estepG, fo_unc g hf, hf]
  rw [he]
  refine ⟨markF_out E g d a, fun hs => ⟨markF_v E g d a, markF_wd E g d a, by simp [markF_det, hs],
    by simp [markF_ex, hs], ?_⟩, rfl⟩
  simp [tstatus, markF_fcov, hs]

theorem applyAll_keep (U : List Addr) (a : Addr) : ∀ (g : List Event) (s s' : St), applyAll U s g = some s' →
    (∀ e ∈ g, ∀ s0 : St, effOp s0 e a = s0 a) → s' a = s a
  | [], s, s', h, _ => by simp [applyAll] at h; subst h; rfl
  | e :: es, s, s', h, hg => by
    simp only [applyAll] at h
    split at h
    · cases h
    · rw [applyAll_keep U a es _ s' h (fun e' he' => hg e' (List.mem_cons_of_mem _ he')),
        hg e List.mem_cons_self s]

theorem applyAll_w (U : List Addr) (a : Addr) : ∀ (g : List Event) (s s' : St), applyAll U s g = some s' →
    (∀ e ∈ g, ∀ s0 : St, WEq (effOp s0 e a) (s0 a)) → WEq (s' a) (s a)
  | [], s, s', h, _ => by simp [applyAll] at h; subst h; exact WEq_refl _
  | e :: es, s, s', h, hg => by
    simp only [applyAll] at h
    split at h
    · cases h
    · exact WEq_trans (applyAll_w U a es _ s' h (fun e' he' => hg e' (List.mem_cons_of_mem _ he')))
        (hg e List.mem_cons_self s)

/-- Commencements change a unit only inside their scope, and never its
wording. -/
theorem commences_keep (U : List Addr) (s : St) (h : List Event) (a : Addr)
    (hc : ∀ e ∈ h, ∃ ex, e.op = .commence ex ∧ (isPre e.target a && !covers ex a) = false) :
    cstepG U s h a = s a := by
  unfold cstepG
  cases hs : applyAll U s h with
  | none => rfl
  | some s' =>
    refine applyAll_keep U a h s s' hs (fun e he s0 => ?_)
    obtain ⟨ex, hop, hk⟩ := hc e he
    simp only [Bool.and_eq_false_iff, Bool.not_eq_false'] at hk
    rcases hk with hk | hk
    · exact frame s0 e a hk
    · exact commence_exception_keeps s0 e ex hop a hk

theorem commences_w (U : List Addr) (s : St) (h : List Event) (a : Addr)
    (hc : ∀ e ∈ h, ∃ ex, e.op = .commence ex) : WEq (cstepG U s h a) (s a) := by
  unfold cstepG
  cases hs : applyAll U s h with
  | none => exact WEq_refl _
  | some s' =>
    refine applyAll_w U a h s s' hs (fun e he s0 => ?_)
    obtain ⟨ex, hop⟩ := hc e he
    exact commence_w s0 e ex hop a

theorem foG_commence (g : List Event) (hf : foG g = true) : ∀ e ∈ g, ∃ ex, e.op = .commence ex := by
  intro e he
  simp only [foG, Bool.and_eq_true, List.all_eq_true] at hf
  have := hf.2 e he
  simp only [foEv, Bool.and_eq_true] at this
  cases hop : e.op <;> rw [hop] at this <;> simp [isCommence] at this
  exact ⟨_, rfl⟩

/-- Every completion of a group of commencements of unresolved date (each
taking effect now, or not now) is a step the engine stands for. -/
theorem force_completion_allowed (U : List Addr) (E : Eng) (g : List Event) (c : St) (hf : foG g = true)
    (p : Event → Bool) : Allowed U E g c (cstepG U c (g.filter p)) := by
  refine ⟨c, fun _ _ _ => rfl, fun _ _ => WEq_refl _, ?_⟩
  rw [fo_unc g hf, hf]; simp only [ite_true]
  have hc := foG_commence g hf
  refine ⟨fun a ha => commences_keep U c _ a (fun e he => ?_), fun a => commences_w U c _ a
    (fun e he => hc e (List.mem_filter.1 he).1)⟩
  obtain ⟨ex, hop⟩ := hc e (List.mem_filter.1 he).1
  refine ⟨ex, hop, ?_⟩
  cases hk : (isPre e.target a && !covers ex a) with
  | false => rfl
  | true =>
    exfalso
    have : fScope g a = true :=
      List.any_eq_true.2 ⟨e, (List.mem_filter.1 he).1, by simpa [exOf, hop] using hk⟩
    rw [this] at ha; cases ha

/-- A commencement of unresolved date taking effect at a later step changes
only units its scope covers (`fcov`), and no wording: a perturbation
`Allowed` admits. -/
theorem force_deferred_allowed (U : List Addr) (E : Eng) (h : List Event) (c : St)
    (hs : ∀ e ∈ h, ∃ ex, e.op = .commence ex ∧ (e.target, ex) ∈ E.fsticky) :
    (∀ a, fcov E a = false → cstepG U c h a = c a) ∧ (∀ a, WEq (cstepG U c h a) (c a)) := by
  refine ⟨fun a ha => commences_keep U c h a (fun e he => ?_),
    fun a => commences_w U c h a (fun e he => (hs e he).elim (fun ex h => ⟨ex, h.1⟩))⟩
  obtain ⟨ex, hop, hm⟩ := hs e he
  refine ⟨ex, hop, ?_⟩
  cases hk : (isPre e.target a && !covers ex a) with
  | false => rfl
  | true =>
    exfalso
    have : fcov E a = true := List.any_eq_true.2 ⟨(e.target, ex), hm, hk⟩
    rw [this] at ha; cases ha

namespace WC
def S1 : Addr := [(1, 1)]           -- § 1
def P1 : Addr := [(1, 1), (2, 1)]  -- § 1 (1)
def S2 : Addr := [(1, 2)]           -- § 2
def S3 : Addr := [(1, 3)]           -- § 3
def U : List Addr := [[], S1, P1, S2, S3]
def base : St := baseSt [([], ⟨.awaiting, [], none⟩), (S1, ⟨.awaiting, [1], none⟩),
  (P1, ⟨.awaiting, [2, 3], none⟩), (S2, ⟨.awaiting, [4], none⟩), (S3, ⟨.awaiting, [5], none⟩)]
def ev (id : Nat) (op : Op) (t : Addr) (d : Nat) (certain := true) (pre := false) (co := false) : Event :=
  ⟨id, id, op, t, pre, some d, d, id, id, certain, co, []⟩
/-- The act's general commencement on day 2, with exceptions. -/
def gen (ex : List Addr) : Event := ev 100 (.commence ex) [] 2
/-- The excepted § 2's own commencement on day 4. -/
def del : Event := ev 101 (.commence []) S2 4
def at_ (es : List Event) (t : Nat) (a : Addr) : AU := (run U base es t).u a
def lifeAt (es : List Event) (t : Nat) (a : Addr) : Life := (at_ es t a).v.life
end WC

open WC in
/-- General commencement with an exception, and the excepted unit's own
later commencement, at the day before, of and after each date (`del` on
day 4, the general one on day 2): § 2 stays awaiting until day 4 inclusive
of day 3, enters into force on day 4; every other unit enters on day 2; an
exception of a paragraph keeps only the paragraph back. -/
theorem witness_commence_exception :
    (List.range 6).map (lifeAt [gen [S2], del] · S2) = [.awaiting, .awaiting, .awaiting, .awaiting, .inForce, .inForce] ∧
    (List.range 6).map (lifeAt [gen [S2], del] · S1) = [.awaiting, .awaiting, .inForce, .inForce, .inForce, .inForce] ∧
    (List.range 6).map (lifeAt [gen [S2], del] · S3) = [.awaiting, .awaiting, .inForce, .inForce, .inForce, .inForce] ∧
    lifeAt [gen [S2], del] 2 [] = .inForce ∧
    lifeAt [gen [P1]] 3 S1 = .inForce ∧ lifeAt [gen [P1]] 3 P1 = .awaiting ∧
    (at_ [gen [S2], del] 3 S2).det = true ∧ (at_ [gen [S2], del] 4 S2).det = true ∧
    lifeAt [gen [], del] 3 S2 = .inForce ∧ (at_ [gen [], del] 4 S2).blk = [.refused 101 .state] := by
  decide

open WC in
/-- A change before the excepted unit commences: its wording changes on
day 3 while it still awaits commencement, and it enters into force with the
new wording on day 4; a replacement (re-enactment) likewise. Without the
exception the same pre-commencement change is refused (`state`): § 2 is
already in force. -/
theorem witness_commence_amend :
    at_ [gen [S2], del, ev 1 (.replaceText [4] [6] false) S2 3 (pre := true)] 3 S2 =
      ⟨⟨.awaiting, [6], none⟩, true, true, true, [], 0, []⟩ ∧
    at_ [gen [S2], del, ev 1 (.replaceText [4] [6] false) S2 3 (pre := true)] 4 S2 =
      ⟨⟨.inForce, [6], none⟩, true, true, true, [], 0, []⟩ ∧
    at_ [gen [S2], del, ev 1 (.reenact 2 [⟨[], [7], none, none⟩]) S2 3 (pre := true)] 4 S2 =
      ⟨⟨.inForce, [7], none⟩, true, true, true, [], 0, []⟩ ∧
    (at_ [gen [], del, ev 1 (.replaceText [4] [6] false) S2 3 (pre := true)] 3 S2).blk = [.refused 1 .state] := by
  decide

open WC in
/-- A repeal before commencement: § 2 never commences, and its own later
commencement leaves it so (determined). -/
theorem witness_commence_repeal :
    (List.range 6).map (lifeAt [gen [S2], del, ev 1 .repeal S2 3] · S2) =
      [.awaiting, .awaiting, .awaiting, .never, .never, .never] ∧
    (at_ [gen [S2], del, ev 1 .repeal S2 3] 5 S2).det = true := by
  decide

open WC in
/-- A commencement of unresolved date whose doubt is the date only (from
day 4): before day 4 nothing changes; from day 4 § 2's entry into force is
unknown (lifecycle and time), its wording and existence stay known, and
every other unit is untouched (exactly the affected units). A later
re-enactment of § 2 does not settle its entry into force; the same
commencement held with an operation-level doubt makes § 2 wholly
uncertain. -/
theorem witness_commence_unresolved :
    let fo : Event := { ev 101 (.commence []) S2 4 (certain := false) (co := true) with eff := none }
    at_ [gen [S2], fo] 3 S2 = ⟨⟨.awaiting, [4], none⟩, true, true, true, [], 0, []⟩ ∧
    at_ [gen [S2], fo] 4 S2 = ⟨⟨.awaiting, [4], none⟩, false, false, true, [.held 101, .time 101], 4, []⟩ ∧
    dims (run U base [gen [S2], fo] 5) S2 = ⟨true, true, false⟩ ∧
    (tstatus (run U base [gen [S2], fo] 5) S2).t = false ∧
    at_ [gen [S2], fo] 5 S1 = at_ [gen [S2]] 5 S1 ∧ at_ [gen [S2], fo] 5 S3 = at_ [gen [S2]] 5 S3 ∧
    (at_ [gen [S2], fo, ev 2 (.reenact 2 [⟨[], [7], none, none⟩]) S2 5] 5 S2).ex = false ∧
    (at_ [gen [S2], fo, ev 2 (.reenact 2 [⟨[], [7], none, none⟩]) S2 5] 5 S2).det = false ∧
    (at_ [gen [S2], { fo with co := false }] 4 S2).wd = false := by
  decide

open WC in
/-- An unresolved general commencement with an exception: its doubt reaches
every unit but the excepted § 2, which stays determined. -/
theorem witness_commence_unresolved_exception :
    let fo : Event := { ev 100 (.commence [S2]) [] 2 (certain := false) (co := true) with eff := none }
    (at_ [fo] 3 S1).ex = false ∧ (at_ [fo] 3 S1).wd = true ∧ (at_ [fo] 3 P1).ex = false ∧
    at_ [fo] 3 S2 = ⟨⟨.awaiting, [4], none⟩, true, true, true, [], 0, []⟩ ∧
    (tstatus (run U base [fo] 3) S2).t = true ∧ (tstatus (run U base [fo] 3) S3).t = false := by
  decide

/-! ## The instruction inventory (A3 Phase 2.2, docs/a3/mt-p22-mth.md)

The gate (LifecycleDefs.lean: `gate`, `prepI`, `runI`) is the C's
(`cik_ap_inv_gate`; `cik_ap_inv_apply`, run by `cik_ap_prepare` on every event;
inert events left out of `cik_ap_run`'s schedule): `gateTable` on every class
number, evidence pattern and type; `invTable` end to end on 378 rows (nine
templates, every class, six evidence patterns: all four, each one missing,
none; then a certain change of (1) a day later). -/

theorem gateTable : gateRows = gateSpec := by decide

namespace C0
theorem invTable : ((invRows.drop 0).take 50).all checkInvRow = true := by decide
end C0

namespace C1
theorem invTable : ((invRows.drop 50).take 50).all checkInvRow = true := by decide
end C1

namespace C2
theorem invTable : ((invRows.drop 100).take 50).all checkInvRow = true := by decide
end C2

namespace C3
theorem invTable : ((invRows.drop 150).take 50).all checkInvRow = true := by decide
end C3

namespace C4
theorem invTable : ((invRows.drop 200).take 50).all checkInvRow = true := by decide
end C4

namespace C5
theorem invTable : ((invRows.drop 250).take 50).all checkInvRow = true := by decide
end C5

namespace C6
theorem invTable : ((invRows.drop 300).take 50).all checkInvRow = true := by decide
end C6

namespace C7
theorem invTable : ((invRows.drop 350).take 50).all checkInvRow = true := by decide
end C7

theorem invTable :
    invRows.length = 378 ∧
    ((invRows.drop 0).take 50).all checkInvRow = true ∧
    ((invRows.drop 50).take 50).all checkInvRow = true ∧
    ((invRows.drop 100).take 50).all checkInvRow = true ∧
    ((invRows.drop 150).take 50).all checkInvRow = true ∧
    ((invRows.drop 200).take 50).all checkInvRow = true ∧
    ((invRows.drop 250).take 50).all checkInvRow = true ∧
    ((invRows.drop 300).take 50).all checkInvRow = true ∧
    ((invRows.drop 350).take 50).all checkInvRow = true :=
  ⟨by decide, C0.invTable, C1.invTable, C2.invTable, C3.invTable, C4.invTable, C5.invTable, C6.invTable, C7.invTable⟩

/-- Without an inventory the gate is the identity: every earlier result about
`run` holds for `runI` on events without one. -/
theorem prepI_none (e : Event) : prepI noInv e = some e := rfl

theorem inv_none (es : List Event) : invPrep (es.map (fun e => (e, noInv))) = es := by
  induction es with
  | nil => rfl
  | cons e es ih =>
    simp only [invPrep, List.map_cons, List.filterMap_cons, prepI_none] at ih ⊢
    rw [ih]

theorem run_inv_none (U : List Addr) (s : St) (es : List Event) (t : Nat) :
    runI U s (es.map (fun e => (e, noInv))) t = run U s es t := by
  simp only [runI, inv_none]

/-- A transitional applicability provision or a reference changes no text:
its events are inert, whatever their type. -/
theorem nondestructive_class_inert (i : InvR) (o : Op) (h : i.cls = .transit ∨ i.cls = .ref) :
    gate i o = .inert := by
  rcases h with h | h <;> simp [gate, h]

/-- An inert event leaves the state unchanged: the run with it, wherever it
stands, is the run without it. -/
theorem inert_unchanged (U : List Addr) (s : St) (xs ys : List (Event × InvR)) (t : Nat) (e : Event)
    (i : InvR) (h : gate i e.op = .inert) : runI U s (xs ++ (e, i) :: ys) t = runI U s (xs ++ ys) t := by
  simp [runI, invPrep, List.filterMap_append, prepI, h]

/-- So a repeal (or any event) read from a transitional provision or a
reference changes nothing: a reference is never evidence of a destructive
operation. -/
theorem transitional_reference_unchanged (U : List Addr) (s : St) (xs ys : List (Event × InvR)) (t : Nat)
    (e : Event) (i : InvR) (h : i.cls = .transit ∨ i.cls = .ref) :
    runI U s (xs ++ (e, i) :: ys) t = runI U s (xs ++ ys) t :=
  inert_unchanged U s xs ys t e i (nondestructive_class_inert i e.op h)

theorem prepI_cases (i : InvR) (e e' : Event) (h : prepI i e = some e') :
    (gate i e.op = .apply ∧ e' = e) ∨
    (gate i e.op = .hold ∧ e' = { e with certain := false, co := false, eff := if i.time then e.eff else none }) := by
  unfold prepI at h
  cases hg : gate i e.op <;> simp [hg] at h <;> simp [h]

/-- A destructive event of an inventoried provision that the gate leaves
certain has the repeal class and all four components: operation type,
target, payload and timing. -/
theorem destructive_needs_evidence (i : InvR) (e e' : Event) (hc : i.cls ≠ .none)
    (hd : destructive e.op = true) (hp : prepI i e = some e') (hu : uncertainE e' = false) :
    i.cls = .repeal ∧ all4 i = true := by
  rcases prepI_cases i e e' hp with ⟨hg, _⟩ | ⟨_, he⟩
  · obtain ⟨c, a, b, d, f⟩ := i
    cases c <;> simp_all [gate, all4]
  · subst he; simp [uncertainE] at hu

/-- Without its timing component an inventoried event's time is unresolved:
never "immediate", never its promulgation as a known date. -/
theorem missing_time_unresolved (i : InvR) (e e' : Event) (hc : i.cls ≠ .none) (ht : i.time = false)
    (hp : prepI i e = some e') : e'.eff = none := by
  rcases prepI_cases i e e' hp with ⟨hg, _⟩ | ⟨_, he⟩
  · obtain ⟨c, a, b, d, f⟩ := i
    cases c <;> simp_all [gate, all4]
  · subst he; simp [ht]

/-- An unclassified provision's events are held. -/
theorem unclassified_held (i : InvR) (e e' : Event) (hc : i.cls = .unclassified)
    (hp : prepI i e = some e') : uncertainE e' = true := by
  rcases prepI_cases i e e' hp with ⟨hg, _⟩ | ⟨_, he⟩
  · simp [gate, hc] at hg
  · subst he; simp [uncertainE]

/-- The gate never makes an event certain, and never changes what it does. -/
theorem gate_never_certifies (i : InvR) (e e' : Event) (hp : prepI i e = some e') :
    e'.certain = true → e.certain = true := by
  rcases prepI_cases i e e' hp with ⟨_, he⟩ | ⟨_, he⟩ <;> subst he <;> simp

theorem gate_keeps_event (i : InvR) (e e' : Event) (hp : prepI i e = some e') :
    e'.id = e.id ∧ e'.instr = e.instr ∧ e'.op = e.op ∧ e'.target = e.target ∧ e'.pre = e.pre ∧
    e'.prom = e.prom ∧ e'.inst = e.inst ∧ e'.pos = e.pos := by
  rcases prepI_cases i e e' hp with ⟨_, he⟩ | ⟨_, he⟩ <;> subst he <;> simp

open W in
/-- Non-vacuity of the inventory: a certain repeal of § 2 read from a
transitional provision leaves the state as without it; from a repeal with all
four components it ends § 2; without its timing it holds § 2 with an
unresolved time; under the amendment class a repeal is held and a text change
applies; an unclassified provision's repeal is held; after a reference's
repeal a later change applies, after a held one it is `input`. -/
theorem witness_inventory :
    (runI U base [(go, noInv), (ev 1 .repeal T 2, ⟨.transit, true, true, true, true⟩)] 3).u T =
      (run U base [go] 3).u T ∧
    ((runI U base [(go, noInv), (ev 1 .repeal T 2, ⟨.repeal, true, true, true, true⟩)] 3).u T).v.life = .repealed ∧
    ((runI U base [(go, noInv), (ev 1 .repeal T 2, ⟨.repeal, true, true, true, true⟩)] 3).u T).det = true ∧
    ((runI U base [(go, noInv), (ev 1 .repeal T 2, ⟨.repeal, true, true, true, false⟩)] 3).u T).blk =
      [.held 1, .time 1] ∧
    ((runI U base [(go, noInv), (ev 1 .repeal T 2, ⟨.amend, true, true, true, true⟩)] 3).u T).blk = [.held 1] ∧
    ((runI U base [(go, noInv), (ev 1 (.replaceText [4] [7] false) T 2, ⟨.amend, true, true, true, true⟩)] 3).u T).v.text = [7] ∧
    ((runI U base [(go, noInv), (ev 1 .repeal T 2, ⟨.unclassified, true, true, true, true⟩)] 3).u T).det = false ∧
    ((runI U base [(go, noInv), (ev 1 .repeal T 2, ⟨.ref, false, false, false, false⟩),
        (ev 2 (.replaceText [4] [7] false) T 3, noInv)] 3).u T).v.text = [7] ∧
    ((runI U base [(go, noInv), (ev 1 .repeal T 2, ⟨.repeal, true, false, true, true⟩),
        (ev 2 (.replaceText [4] [7] false) T 3, noInv)] 3).u T).blk = [.held 1, .input 2] := by
  decide


/-! ## Commencement and the inventory (A3 Phase 2.2 integration)

The per-section commencement (`Op.commence ex`, `foEv`, `markF`, `fsticky`,
`wd`) and the inventory's gate (`gate`, `prepI`, `runI`) meet in two places: a
commencement may carry an inventory, and a change the inventory reads may be
made before commencement, under an unresolved commencement. `invComTable`
checks the merged C end to end on 336 rows (the general commencement dated or
of unresolved date with a doubt on the date only, with or without an
exception, through the inventory: none, transitional, commencement
instruction, unclassified, with all four components or the timing missing;
then none, or a pre-commencement change of the excepted § 2 with all four
components or without its timing; read on days 1, 2, 3, 5). -/

namespace C0
theorem invComTable : ((invComRows.drop 0).take 50).all checkInvRow = true := by decide
end C0

namespace C1
theorem invComTable : ((invComRows.drop 50).take 50).all checkInvRow = true := by decide
end C1

namespace C2
theorem invComTable : ((invComRows.drop 100).take 50).all checkInvRow = true := by decide
end C2

namespace C3
theorem invComTable : ((invComRows.drop 150).take 50).all checkInvRow = true := by decide
end C3

namespace C4
theorem invComTable : ((invComRows.drop 200).take 50).all checkInvRow = true := by decide
end C4

namespace C5
theorem invComTable : ((invComRows.drop 250).take 50).all checkInvRow = true := by decide
end C5

namespace C6
theorem invComTable : ((invComRows.drop 300).take 50).all checkInvRow = true := by decide
end C6

theorem invComTable :
    invComRows.length = 336 ∧
    ((invComRows.drop 0).take 50).all checkInvRow = true ∧
    ((invComRows.drop 50).take 50).all checkInvRow = true ∧
    ((invComRows.drop 100).take 50).all checkInvRow = true ∧
    ((invComRows.drop 150).take 50).all checkInvRow = true ∧
    ((invComRows.drop 200).take 50).all checkInvRow = true ∧
    ((invComRows.drop 250).take 50).all checkInvRow = true ∧
    ((invComRows.drop 300).take 50).all checkInvRow = true :=
  ⟨by decide, C0.invComTable, C1.invComTable, C2.invComTable, C3.invComTable, C4.invComTable, C5.invComTable, C6.invComTable⟩


/-- A held event is never a commencement whose doubt is the date only: the
hold makes the doubt operation-level, so the engine marks it with `markK`
(wording dropped), never `markF`. The C clears `force_only` with
`content_only` (`cik_ap_inv_apply`). -/
theorem gate_hold_not_force (i : InvR) (e e' : Event) (hg : gate i e.op = .hold)
    (hp : prepI i e = some e') : foEv e' = false := by
  rcases prepI_cases i e e' hp with ⟨hg', _⟩ | ⟨_, he⟩
  · rw [hg] at hg'; cases hg'
  · subst he; simp [foEv]

/-- An event the gate applies is passed unchanged: its exceptions, its
date-only doubt and its date stay the event's. -/
theorem gate_apply_keeps (i : InvR) (e : Event) (hg : gate i e.op = .apply) :
    prepI i e = some e := by simp [prepI, hg]

/-- The gate never changes a commencement's exceptions. -/
theorem gate_keeps_exceptions (i : InvR) (e e' : Event) (hp : prepI i e = some e') :
    exOf e'.op = exOf e.op := by rw [(gate_keeps_event i e e' hp).2.2.1]

/-- An inventoried event that is still a date-only commencement after the
gate is of the amendment or commencement class with all four components. -/
theorem force_needs_evidence (i : InvR) (e e' : Event) (hc : i.cls ≠ .none)
    (hp : prepI i e = some e') (hf : foEv e' = true) :
    (i.cls = .amend ∨ i.cls = .commence) ∧ all4 i = true := by
  rcases prepI_cases i e e' hp with ⟨hg, he⟩ | ⟨_, he⟩
  · rw [he] at hf
    have hcom : isCommence e.op = true := by
      simp only [foEv, Bool.and_eq_true] at hf; exact hf.1.2
    obtain ⟨ex, hx⟩ : ∃ ex, e.op = .commence ex := by
      revert hcom; cases e.op <;> simp [isCommence]
    rw [hx] at hg
    obtain ⟨c, a, b, d, f⟩ := i
    cases c <;> simp_all [gate, all4, destructive]
  · rw [he] at hf; simp [foEv] at hf

/-- The three dimensions stay sound through the inventory: every known
existence, wording and entry into force of `runI` holds in every concrete run
of the gated events. -/
theorem dims_sound_inv (U : List Addr) (s c0 : St) (es : List (Event × InvR)) (t : Nat) (c : St)
    (hx : ∀ a, XEq (c0 a) (s a)) (heq : ∀ a, c0 a = s a)
    (h : Completes U (initO s []) (blocks (schedule (invPrep es) t)) c0 c) (a : Addr) :
    let E := runI U s es t
    ((dims E a).existence = true → live (c a).life = live (E.u a).v.life) ∧
    ((dims E a).wording = true → (c a).text = (E.u a).v.text ∧ (c a).title = (E.u a).v.title) ∧
    ((dims E a).force = true → forceOf (c a).life = forceOf (E.u a).v.life) :=
  dims_sound U s c0 [] (invPrep es) t c hx (fun a _ => heq a) h a


open WC in
/-- Non-vacuity of the interaction: a general commencement with an exception
read as a commencement instruction with all four components acts as without
an inventory; an unresolved commencement whose doubt is the date only keeps
the wording of its reach as such an instruction, loses it when unclassified
(held: operation-level), and commences nothing when transitional (inert); a
pre-commencement change of the excepted § 2 with all four components applies
under it (§ 2 awaiting with the new wording), and without its timing is held
with an unresolved time; a pre-commencement change inside the unresolved
reach is `input` (its target's lifecycle is unknown) and leaves it wholly
uncertain; a transitional repeal of § 2 leaves it determined. -/
theorem witness_inventory_commence :
    let fo : Event := { ev 100 (.commence [S2]) [] 2 (certain := false) (co := true) with eff := none }
    let c4 : InvR := ⟨.commence, true, true, true, true⟩
    let a4 : InvR := ⟨.amend, true, true, true, true⟩
    (runI U base [(gen [S2], c4)] 3).u S1 = at_ [gen [S2]] 3 S1 ∧
    (runI U base [(gen [S2], c4)] 3).u S2 = at_ [gen [S2]] 3 S2 ∧
    ((runI U base [(fo, c4)] 3).u S1).ex = false ∧ ((runI U base [(fo, c4)] 3).u S1).wd = true ∧
    ((runI U base [(fo, ⟨.unclassified, true, true, true, true⟩)] 3).u S1).wd = false ∧
    ((runI U base [(fo, ⟨.transit, true, true, true, true⟩)] 3).u S1) =
      ⟨⟨.awaiting, [1], none⟩, true, true, true, [], 0, []⟩ ∧
    (runI U base [(fo, c4), (ev 1 (.replaceText [4] [6] false) S2 3 (pre := true), a4)] 3).u S2 =
      ⟨⟨.awaiting, [6], none⟩, true, true, true, [], 0, []⟩ ∧
    ((runI U base [(fo, c4), (ev 1 (.replaceText [4] [6] false) S2 3 (pre := true),
        ⟨.amend, true, true, true, false⟩)] 3).u S2).blk = [.held 1, .time 1] ∧
    ((runI U base [(fo, c4), (ev 1 (.replaceText [1] [6] false) S1 3 (pre := true), a4)] 3).u S1).blk =
      [.held 100, .time 100, .input 1] ∧
    ((runI U base [(fo, c4), (ev 1 (.replaceText [1] [6] false) S1 3 (pre := true), a4)] 3).u S1).wd = false ∧
    (runI U base [(fo, c4), (ev 1 .repeal S2 3, ⟨.transit, true, true, true, true⟩)] 3).u S2 =
      ⟨⟨.awaiting, [4], none⟩, true, true, true, [], 0, []⟩ := by
  decide

/-! ## Consensus over bounded local interpretations (A3 Phase 2.2, workstream 4)

An interpretation of a disputed list end is a split in which that fragment has
one owner (`fixAt`), or in which its words are cut at a boundary into two
fragments with the same possible owners (`splitAt`, the widening: every earlier
interpretation is still there, `widen_*`). The admissible interpretations are
those the constraints leave. A unit is determined by consensus when the list of
admissible interpretations is non-empty and every member gives it the same
value (`consensus`); an empty list is a refusal, a disagreement leaves it
undetermined. The engine is run once per interpretation (a replay); each run
is sound for every resolution of its own split (`ownership_sound`), so a value
on which all admissible runs agree is the true one as soon as the truth
resolves one of them (`consensus_replay_sound`). -/

/-- The admissible interpretations agree: `some v` when the list is non-empty
and every member gives `v`; `none` when it is empty (a refusal) or when two
members differ (undetermined). -/
def consensus {α β : Type} [DecidableEq β] : List α → (α → β) → Option β
  | [], _ => none
  | s :: ss, f => if ss.all (fun x => decide (f x = f s)) then some (f s) else none

/-- **No admissible interpretation is a refusal**, never a value. -/
theorem consensus_empty {α β : Type} [DecidableEq β] (f : α → β) : consensus ([] : List α) f = none := rfl

/-- **Consensus is sound**: the agreed value is every admissible member's, in
particular the truth's when the truth is admissible. -/
theorem consensus_sound {α β : Type} [DecidableEq β] (S : List α) (f : α → β) (v : β)
    (h : consensus S f = some v) : ∀ t ∈ S, f t = v := by
  cases S with
  | nil => simp [consensus] at h
  | cons s ss =>
    simp only [consensus] at h
    split at h
    · rename_i hall
      simp only [Option.some.injEq] at h
      subst h
      intro t ht
      simp only [List.mem_cons] at ht
      rcases ht with rfl | ht
      · rfl
      · have := List.all_eq_true.1 hall t ht
        simpa using this
    · cases h

/-- **A further sound constraint never changes a value nor loses one**: on a
non-empty sublist of the admissible interpretations the consensus is the same. -/
theorem consensus_monotone {α β : Type} [DecidableEq β] (S S' : List α) (f : α → β) (v : β)
    (h : consensus S f = some v) (hsub : ∀ x ∈ S', x ∈ S) (hne : S' ≠ []) : consensus S' f = some v := by
  have hv := consensus_sound S f v h
  cases S' with
  | nil => exact absurd rfl hne
  | cons s ss =>
    have hs : f s = v := hv s (hsub s (by simp))
    have hall : ss.all (fun x => decide (f x = f s)) = true := by
      apply List.all_eq_true.2
      intro x hx
      have : f x = v := hv x (hsub x (by simp [hx]))
      simp [this, hs]
    simp only [consensus]
    rw [if_pos hall, hs]

/-- One fragment's possible owners narrowed to one: an interpretation. -/
def fixAt : List Frag → Nat → Addr → List Frag
  | [], _, _ => []
  | f :: fs, 0, o => ⟨f.toks, [o]⟩ :: fs
  | f :: fs, k + 1, o => f :: fixAt fs k o

/-- **The truth resolves its interpretation**: a resolution of the split whose
owner of fragment `k` is `o` resolves the split with that fragment fixed to `o`. -/
theorem fixAt_resolves : ∀ (sp : List Frag) (r : List Addr) (k : Nat) (o : Addr),
    resolves sp r = true → r[k]? = some o → resolves (fixAt sp k o) r = true
  | [], _, _, _, h, _ => by cases ‹List Addr› <;> simp_all [resolves, fixAt]
  | _ :: _, [], _, _, h, _ => by simp [resolves] at h
  | f :: fs, o' :: os, 0, o, h, hk => by
    simp only [List.getElem?_cons_zero, Option.some.injEq] at hk
    subst hk
    simp only [resolves, fixAt, Bool.and_eq_true] at h ⊢
    exact ⟨by simp, h.2⟩
  | f :: fs, o' :: os, k + 1, o, h, hk => by
    simp only [List.getElem?_cons_succ] at hk
    simp only [resolves, fixAt, Bool.and_eq_true] at h ⊢
    exact ⟨h.1, fixAt_resolves fs os k o h.2 hk⟩

/-- A fragment's words cut at a boundary: two fragments with the same possible
owners (the widening by a boundary inside the disputed words). -/
def splitAt : List Frag → Nat → Nat → List Frag
  | [], _, _ => []
  | f :: fs, 0, n => ⟨f.toks.take n, f.owners⟩ :: ⟨f.toks.drop n, f.owners⟩ :: fs
  | f :: fs, k + 1, n => f :: splitAt fs k n

/-- The resolution of the cut split that gives both parts the old owner. -/
def dupAt : List Addr → Nat → List Addr
  | [], _ => []
  | o :: os, 0 => o :: o :: os
  | o :: os, k + 1 => o :: dupAt os k

/-- **Widening keeps every interpretation** (S only widens): each resolution of
the split resolves the cut split. -/
theorem widen_resolves : ∀ (sp : List Frag) (r : List Addr) (k n : Nat),
    resolves sp r = true → resolves (splitAt sp k n) (dupAt r k) = true
  | [], [], _, _, _ => by simp [splitAt, dupAt, resolves]
  | [], _ :: _, _, _, h => by simp [resolves] at h
  | _ :: _, [], _, _, h => by simp [resolves] at h
  | f :: fs, o :: os, 0, n, h => by
    simp only [resolves, Bool.and_eq_true] at h
    simp only [splitAt, dupAt, resolves, Bool.and_eq_true]
    exact ⟨h.1, h.1, h.2⟩
  | f :: fs, o :: os, k + 1, n, h => by
    simp only [resolves, Bool.and_eq_true] at h
    simp only [splitAt, dupAt, resolves, Bool.and_eq_true]
    exact ⟨h.1, widen_resolves fs os k n h.2⟩

/-- … with the same own texts. -/
theorem widen_own_text : ∀ (sp : List Frag) (r : List Addr) (k n : Nat) (u : Addr),
    ownText (splitAt sp k n) (dupAt r k) u = ownText sp r u
  | [], _, _, _, _ => by cases ‹List Addr› <;> simp [splitAt, dupAt, ownText]
  | _ :: _, [], k, _, _ => by cases k <;> simp [splitAt, dupAt, ownText]
  | f :: fs, o :: os, 0, n, u => by
    simp only [splitAt, dupAt, ownText]
    cases o == u <;> simp [← List.append_assoc, List.take_append_drop]
  | f :: fs, o :: os, k + 1, n, u => by
    simp only [splitAt, dupAt, ownText]
    rw [widen_own_text fs os k n u]

/-- … and the same full texts. -/
theorem widen_full_text : ∀ (sp : List Frag) (r : List Addr) (k n : Nat) (u : Addr),
    fullText (splitAt sp k n) (dupAt r k) u = fullText sp r u
  | [], _, _, _, _ => by cases ‹List Addr› <;> simp [splitAt, dupAt, fullText]
  | _ :: _, [], k, _, _ => by cases k <;> simp [splitAt, dupAt, fullText]
  | f :: fs, o :: os, 0, n, u => by
    simp only [splitAt, dupAt, fullText]
    cases isPre u o <;> simp [← List.append_assoc, List.take_append_drop]
  | f :: fs, o :: os, k + 1, n, u => by
    simp only [splitAt, dupAt, fullText]
    rw [widen_full_text fs os k n u]

/-- **Locality** (no product over disjoint components): a unit that may own no
fragment of a second component has the same own text whatever that
component's resolution, so its interpretations need not be enumerated. -/
theorem own_text_local : ∀ (sp1 sp2 : List Frag) (r1 r2 r2' : List Addr) (u : Addr),
    sp1.length = r1.length → resolves sp2 r2 = true → resolves sp2 r2' = true →
    (∀ f ∈ sp2, u ∉ f.owners) →
    ownText (sp1 ++ sp2) (r1 ++ r2) u = ownText (sp1 ++ sp2) (r1 ++ r2') u
  | [], sp2, [], r2, r2', u, _, h2, h2', hu => by
    simp only [List.nil_append]
    induction sp2 generalizing r2 r2' with
    | nil => cases r2 <;> cases r2' <;> simp_all [resolves]
    | cons f fs ih =>
      cases r2 with
      | nil => simp [resolves] at h2
      | cons o os =>
        cases r2' with
        | nil => simp [resolves] at h2'
        | cons o' os' =>
          simp only [resolves, Bool.and_eq_true] at h2 h2'
          have m := contains_mem.1 h2.1
          have m' := contains_mem.1 h2'.1
          have hf := hu f (by simp)
          have n1 : (o == u) = false := by
            simp only [beq_eq_false_iff_ne, ne_eq]; intro h; subst h; exact hf m
          have n2 : (o' == u) = false := by
            simp only [beq_eq_false_iff_ne, ne_eq]; intro h; subst h; exact hf m'
          simp only [ownText, n1, n2]
          exact congrArg _ (ih os os' h2.2 h2'.2 (fun g hg => hu g (by simp [hg])))
  | [], _, _ :: _, _, _, _, hl, _, _, _ => by simp at hl
  | _ :: _, _, [], _, _, _, hl, _, _, _ => by simp at hl
  | f :: fs, sp2, o :: os, r2, r2', u, hl, h2, h2', hu => by
    simp only [List.cons_append, ownText]
    rw [own_text_local fs sp2 os r2 r2' u (by simpa using hl) h2 h2' hu]

/-- **Consensus over replays is sound.** `S` lists the admissible
interpretations, each a split run by the engine from its own base
resolution. If the truth `r` resolves one of them (`hs`, `hr`: the
constraints are sound for it, `fixAt_resolves`) and `c` completes that run
concretely, then a value on which all the runs agree for `a`, each determining
it, is `c a`. -/
theorem consensus_replay_sound (U : List Addr) (L : Addr → Life × Option (List Nat))
    (S : List (List Frag)) (r0 : List Frag → List Addr) (es : List Event) (t : Nat)
    (s : List Frag) (r : List Addr) (c : St) (a : Addr) (v : UV)
    (h0 : ∀ q ∈ S, resolves q (r0 q) = true) (hs : s ∈ S) (hr : resolves s r = true)
    (h : Completes U (initO (stOf L s (r0 s)) (ambOf s)) (blocks (schedule es t)) (stOf L s r) c)
    (hdet : ∀ q ∈ S, ((runO U (stOf L q (r0 q)) (ambOf q) es t).u a).det = true)
    (hv : consensus S (fun q => ((runO U (stOf L q (r0 q)) (ambOf q) es t).u a).v) = some v) :
    c a = v := by
  have h1 := ownership_sound U L s (r0 s) r es t c (h0 s hs) hr h a (hdet s hs)
  rw [h1]
  exact consensus_sound S _ v hv s hs


/-- **Consensus over replays is sound for the dimensions** (A3 Phase 2.2
integration): a wording, or an entry into force, that every admissible replay
determines (`dims`) and on which all agree is the truth's, when the truth
resolves one of them. So the consensus tool may report a unit's wording and
entry into force only when every replay determines and agrees on them, as it
does for the value (`consensus_replay_sound`). -/
theorem consensus_replay_dims_sound (U : List Addr) (L : Addr → Life × Option (List Nat))
    (S : List (List Frag)) (r0 : List Frag → List Addr) (es : List Event) (t : Nat)
    (s : List Frag) (r : List Addr) (c : St) (a : Addr)
    (h0 : ∀ q ∈ S, resolves q (r0 q) = true) (hs : s ∈ S) (hr : resolves s r = true)
    (h : Completes U (initO (stOf L s (r0 s)) (ambOf s)) (blocks (schedule es t)) (stOf L s r) c) :
    (∀ w, (∀ q ∈ S, (dims (runO U (stOf L q (r0 q)) (ambOf q) es t) a).wording = true) →
      consensus S (fun q => (((runO U (stOf L q (r0 q)) (ambOf q) es t).u a).v.text,
        ((runO U (stOf L q (r0 q)) (ambOf q) es t).u a).v.title)) = some w →
      ((c a).text, (c a).title) = w) ∧
    (∀ f, (∀ q ∈ S, (dims (runO U (stOf L q (r0 q)) (ambOf q) es t) a).force = true) →
      consensus S (fun q => forceOf ((runO U (stOf L q (r0 q)) (ambOf q) es t).u a).v.life) = some f →
      forceOf (c a).life = f) := by
  have hd := dims_sound U (stOf L s (r0 s)) (stOf L s r) (ambOf s) es t c (fun _ => ⟨rfl, rfl⟩)
    (fun a ha => by simp [stOf, own_text_sound s r (r0 s) a hr (h0 s hs) (ambOf_none s a ha)]) h a
  refine ⟨fun w hw hv => ?_, fun f hf hv => ?_⟩
  · obtain ⟨ht, hti⟩ := hd.2.1 (hw s hs)
    rw [ht, hti]; exact consensus_sound S _ w hv s hs
  · rw [hd.2.2 (hf s hs)]; exact consensus_sound S _ f hv s hs


/-! ## Historical membership, the inventory and commencement (A3 Phase 2.2 integration)

A structural end reads the run's events for historical membership (`possD`,
`mayExist`). With the inventory, the run's events are the gated ones
(`invPrep`): an inert insertion creates nothing, a held one without its
timing may create from its promulgation. With per-section commencement, an
end of members awaiting commencement makes them never commenced, and under a
commencement of unresolved date an ended member keeps its wording known.
`invHistTable` checks the merged C on 28 rows (14 cases, read on days 2 and
6); `driver.c`'s `inv_hist_tables` lists them. A commencement's exceptions
are nested with the layout (`trEv`); the C refuses an exception that names a
container. -/

namespace C0
theorem invHistTable : ((invHistRows.drop 0).take 14).all checkMemIRow = true := by decide
end C0

namespace C1
theorem invHistTable : ((invHistRows.drop 14).take 14).all checkMemIRow = true := by decide
end C1

theorem invHistTable :
    invHistRows.length = 28 ∧
    ((invHistRows.drop 0).take 14).all checkMemIRow = true ∧
    ((invHistRows.drop 14).take 14).all checkMemIRow = true :=
  ⟨by decide, C0.invHistTable, C1.invHistTable⟩

/-- An inert event creates nothing: the possible members of every end are
those without it. -/
theorem inert_creates_nothing (lay : Lay) (U : List Addr) (xs ys : List (Event × InvR)) (e f : Event)
    (i : InvR) (h : gate i e.op = .inert) :
    possD lay U (invPrep (xs ++ (e, i) :: ys)) f = possD lay U (invPrep (xs ++ ys)) f := by
  simp [invPrep, List.filterMap_append, prepI, h]

/-- So the whole translated run is the run without it. -/
theorem inert_trEv_unchanged (lay : Lay) (U : List Addr) (xs ys : List (Event × InvR)) (e : Event)
    (i : InvR) (h : gate i e.op = .inert) :
    let es := invPrep (xs ++ (e, i) :: ys)
    let es' := invPrep (xs ++ ys)
    es.flatMap (trEv lay U es) = es'.flatMap (trEv lay U es') := by
  have : invPrep (xs ++ (e, i) :: ys) = invPrep (xs ++ ys) := by
    simp [invPrep, List.filterMap_append, prepI, h]
  simp only [this]


/-! ## Commencement controls (A3 Phase 2.2 integration, coordinator item 1c and 2)

Three properties the pre-commencement reading relies on, and the operation-level
doubt of a held commencement:
- `precommence_awaiting` (above): an applied pre-commencement change finds its
  target awaiting and leaves it awaiting, so no such change makes a unit in
  force before its commencement;
- `precommence_no_resurrection`: a pre-commencement change of a repealed,
  never-commenced or absent unit is refused, so it cannot undo a repeal;
- `fcov_keeps_force_open`: a change applied under an unresolved commencement
  leaves the entry into force of every unit it reaches undetermined, and the
  unresolved commencement stays (`fsticky`);
- `held_commence_force_open`: a held commencement (operation-level doubt, not
  date-only) leaves the lifecycle of every unit it reaches undetermined. -/

theorem precommence_no_resurrection (U : List Addr) (s : St) (e : Event) (hp : e.pre = true)
    (hop : textOp e.op = true ∨ ∃ l p, e.op = .reenact l p) (hl : (s e.target).life ≠ .awaiting) :
    preOp U s e ≠ none := fun h => hl (precommence_awaiting U s e h hp hop).1

theorem fcov_keeps_force_open (E : Eng) (e : Event) (d : Nat) (a : Addr) (hp : isPre e.target a = true)
    (hf : fcov E a = true) : ((aApply E e d).u a).ex = false ∧ (aApply E e d).fsticky = E.fsticky := by
  refine ⟨?_, rfl⟩
  simp [aApply, hp, hf]

theorem held_commence_force_open (U : List Addr) (d : Nat) (E : Eng) (g : List Event) (e : Event) (a : Addr)
    (hu : gUnc g = true) (hfo : foG g = false) (he : e ∈ g) (hc : isCommence e.op = true)
    (hp : isPre e.target a = true) : ((estepG U d E g).u a).ex = false := by
  have hk : keepG g a = false := by
    have : coOp e.op = false := by
      cases h : e.op <;> simp_all [isCommence, coOp]
    simp only [keepG, Bool.and_eq_false_iff]
    right
    simp only [List.all_eq_false]
    exact ⟨e, he, by simp [hp, coEv, this]⟩
  have hcov : covers (targets g) a = true := by
    simp only [covers, targets, List.any_map, List.any_eq_true]
    exact ⟨e, he, hp⟩
  unfold estepG
  simp only [hu, hfo, ite_true, Bool.false_eq_true, ite_false]
  split <;> simp [markK, hcov, hk]

/-! ## Instruction granularity (A3 Phase 2.3, workstream `cgran`, docs/a3/mt-p23-cgran.md)

The engine applies each instruction (a group of the schedule) atomically. A
driver may present one amending section's operations as one instruction
`g ++ h` or, where the instrument establishes that the parts are independent
(separate carrier provisions, separate quoted payloads, no shared closing
formula or cross-reference, disjoint effects), as two instructions `g` and
`h`. The engine's semantics are unchanged; these theorems bound what the
finer granularity can change:
- `tryG_append`: the trial of `g ++ h` is the trial of `g`, then of `h`;
- `split_preserves_det`: every unit the grouped instruction leaves
  determined is left with the same value, existence, wording and blockers
  by the split (`g`, then `h`), for every certainty of their events: a finer
  granularity loses no determination and changes no determined value;
- `split_held_exact`: a held part marks exactly the units in its targets'
  subtrees (its dependants) and leaves every other unit as it was;
- `split_held_spares`: under disjoint effects (no target of one is the
  same as, an ancestor of or a descendant of a target of the other) a held
  `h` leaves every unit in `g`'s targets' subtrees as `g`'s step left it.
What the split may determine beyond the grouped instruction is exactly
`g`'s effect where `h` alone fails or is held: sound only when `g` and `h`
are different instructions in the instrument, the driver's evidence. -/

theorem tryG_append (U : List Addr) d : ∀ (g h : List Event) (E : Eng),
    tryG U d E (g ++ h) = match tryG U d E g with
      | .ok E' => tryG U d E' h
      | .refused ev r => .refused ev r
      | .input ev => .input ev
  | [], h, E => by simp [tryG]
  | e :: es, h, E => by
    simp only [List.cons_append, tryG]
    split
    · rfl
    · split
      · rfl
      · exact tryG_append U d es h _

/-- The engine's trial reads nothing of the applied list. -/
theorem tryG_applied_irrel (U : List Addr) d : ∀ (g : List Event) (E : Eng) (l : List Nat),
    tryG U d { E with applied := l } g = match tryG U d E g with
      | .ok E' => .ok { E' with applied := l }
      | .refused ev r => .refused ev r
      | .input ev => .input ev
  | [], E, l => by simp [tryG]
  | e :: es, E, l => by
    have hr : ready U { E with applied := l } e = ready U E e := rfl
    have hv : vals { E with applied := l } = vals E := rfl
    have ha : aApply { E with applied := l } e d = { aApply E e d with applied := l } := rfl
    simp only [tryG, hr, hv, ha]
    split
    · rfl
    · split
      · rfl
      · exact tryG_applied_irrel U d es _ l

theorem gUnc_append (g h : List Event) : gUnc (g ++ h) = (gUnc g || gUnc h) := by
  simp [gUnc, List.any_append]

theorem targets_append (g h : List Event) : targets (g ++ h) = targets g ++ targets h := by
  simp [targets]

/-- Every step changes only units in its targets' subtrees (held and
refused steps included); a step of date-only commencements only its scope. -/
theorem estepG_frame_u (U : List Addr) d (E : Eng) (g : List Event) (a : Addr)
    (ha : covers (targets g) a = false) : (estepG U d E g).u a = E.u a := by
  unfold estepG
  split
  · split
    · have : fScope g a = false := by
        cases hf : fScope g a
        · rfl
        · rw [fScope_covers g a hf] at ha; cases ha
      simp [markF, this]
    · split <;> simp [markK, ha]
  · split
    · rename_i E' h; exact (tryG_frame U d g E E' h).2 a ha
    · simp [markK, ha]
    · simp [markU, ha]

theorem estepG_frameF (U : List Addr) d (E : Eng) (g : List Event) (a : Addr)
    (hf : foG g = true) (ha : fScope g a = false) : (estepG U d E g).u a = E.u a := by
  have hu : gUnc g = true := by
    simp only [foG, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff, List.all_eq_true] at hf
    obtain ⟨hne, hall⟩ := hf
    obtain ⟨e, he⟩ := List.exists_mem_of_ne_nil g hne
    have := hall e he
    simp only [foEv, Bool.and_eq_true] at this
    simp only [gUnc, List.any_eq_true]
    exact ⟨e, he, by simp [uncertainE, this.2]⟩
  simp [estepG, hu, hf, markF, ha]

theorem foG_append (g h : List Event) (hf : foG (g ++ h) = true) :
    (g = [] ∨ foG g = true) ∧ (h = [] ∨ foG h = true) := by
  simp only [foG, Bool.and_eq_true, Bool.not_eq_true', List.isEmpty_eq_false_iff, List.all_append,
    List.append_ne_nil_of_left_ne_nil] at hf
  refine ⟨?_, ?_⟩
  · cases g with
    | nil => exact Or.inl rfl
    | cons x xs => right; simp only [foG, Bool.and_eq_true]; exact ⟨by simp, hf.2.1⟩
  · cases h with
    | nil => exact Or.inl rfl
    | cons x xs => right; simp only [foG, Bool.and_eq_true]; exact ⟨by simp, hf.2.2⟩

theorem fScope_append (g h : List Event) (a : Addr) : fScope (g ++ h) a = (fScope g a || fScope h a) := by
  simp [fScope, List.any_append]

theorem estepG_nil (U : List Addr) d (E : Eng) : (estepG U d E []).u = E.u := by
  simp [estepG, gUnc, tryG]

/-- **Granularity preserves determination**: a unit the grouped instruction
`g ++ h` leaves determined, the split (`g`, then `h`) leaves identical. -/
theorem split_preserves_det (U : List Addr) d (E : Eng) (g h : List Event) (a : Addr)
    (hdet : ((estepG U d E (g ++ h)).u a).det = true) :
    (estepG U d (estepG U d E g) h).u a = (estepG U d E (g ++ h)).u a := by
  -- outside the grouped instruction's reach, every step is the identity
  have outside : covers (targets (g ++ h)) a = false →
      (estepG U d (estepG U d E g) h).u a = (estepG U d E (g ++ h)).u a := by
    intro hc
    rw [targets_append, covers_append, Bool.or_eq_false_iff] at hc
    rw [estepG_frame_u U d _ h a hc.2, estepG_frame_u U d E g a hc.1, estepG_frame_u U d E (g ++ h) a
      (by rw [targets_append, covers_append, hc.1, hc.2]; rfl)]
  cases hu : gUnc (g ++ h)
  · -- every event certain and dated
    rw [gUnc_append, Bool.or_eq_false_iff] at hu
    cases ht : tryG U d E g with
    | ok E1 =>
      cases ht2 : tryG U d E1 h with
      | ok E2 =>
        have hg : estepG U d E g = { E1 with applied := E1.applied ++ g.map (·.id) } := by
          simp [estepG, hu.1, ht]
        have hgh : tryG U d E (g ++ h) = .ok E2 := by rw [tryG_append, ht]; exact ht2
        have h2 : tryG U d { E1 with applied := E1.applied ++ g.map (·.id) } h =
            .ok { E2 with applied := E1.applied ++ g.map (·.id) } := by
          rw [tryG_applied_irrel, ht2]
        have hu' : gUnc (g ++ h) = false := by rw [gUnc_append, hu.1, hu.2]; rfl
        rw [hg]
        simp only [estepG, hu.2, hu', h2, hgh, Bool.false_eq_true, ite_false]
      | refused ev r =>
        have hgh : tryG U d E (g ++ h) = .refused ev r := by rw [tryG_append, ht]; exact ht2
        by_cases hc : covers (targets (g ++ h)) a = true
        · exfalso
          have : ((estepG U d E (g ++ h)).u a).det = false := by
            simp [estepG, gUnc_append, hu.1, hu.2, hgh, markK, hc]
          rw [this] at hdet; cases hdet
        · exact outside (by simpa using hc)
      | input ev =>
        have hgh : tryG U d E (g ++ h) = .input ev := by rw [tryG_append, ht]; exact ht2
        by_cases hc : covers (targets (g ++ h)) a = true
        · exfalso
          have : ((estepG U d E (g ++ h)).u a).det = false := by
            simp [estepG, gUnc_append, hu.1, hu.2, hgh, markU, hc]
          rw [this] at hdet; cases hdet
        · exact outside (by simpa using hc)
    | refused ev r =>
      have hgh : tryG U d E (g ++ h) = .refused ev r := by rw [tryG_append, ht]
      by_cases hc : covers (targets (g ++ h)) a = true
      · exfalso
        have : ((estepG U d E (g ++ h)).u a).det = false := by
          simp [estepG, gUnc_append, hu.1, hu.2, hgh, markK, hc]
        rw [this] at hdet; cases hdet
      · exact outside (by simpa using hc)
    | input ev =>
      have hgh : tryG U d E (g ++ h) = .input ev := by rw [tryG_append, ht]
      by_cases hc : covers (targets (g ++ h)) a = true
      · exfalso
        have : ((estepG U d E (g ++ h)).u a).det = false := by
          simp [estepG, gUnc_append, hu.1, hu.2, hgh, markU, hc]
        rw [this] at hdet; cases hdet
      · exact outside (by simpa using hc)
  · -- some event held or of unresolved time: the grouped step marks its reach
    cases hf : foG (g ++ h)
    · by_cases hc : covers (targets (g ++ h)) a = true
      · exfalso
        have : ((estepG U d E (g ++ h)).u a).det = false := by
          simp only [estepG, hu, hf, ite_true, Bool.false_eq_true, ite_false]
          split <;> simp [markK, hc]
        rw [this] at hdet; cases hdet
      · exact outside (by simpa using hc)
    · -- date-only commencements: the grouped step marks its scope
      by_cases hs : fScope (g ++ h) a = true
      · exfalso
        have : ((estepG U d E (g ++ h)).u a).det = false := by
          simp [estepG, hu, hf, markF, hs]
        rw [this] at hdet; cases hdet
      · have hs' : fScope (g ++ h) a = false := by simpa using hs
        rw [fScope_append, Bool.or_eq_false_iff] at hs'
        obtain ⟨fg, fh⟩ := foG_append g h hf
        have e1 : (estepG U d E g).u a = E.u a := by
          rcases fg with rfl | fg
          · rw [estepG_nil]
          · exact estepG_frameF U d E g a fg hs'.1
        have e2 : ∀ E', (estepG U d E' h).u a = E'.u a := by
          intro E'
          rcases fh with rfl | fh
          · rw [estepG_nil]
          · exact estepG_frameF U d E' h a fh hs'.2
        rw [e2, e1, estepG_frameF U d E (g ++ h) a hf (by rw [fScope_append, hs'.1, hs'.2]; rfl)]

/-- **A held part holds exactly its dependants**: a held (not date-only)
instruction marks every unit in its targets' subtrees undetermined and leaves
every other unit unchanged. -/
theorem split_held_exact (U : List Addr) d (E : Eng) (h : List Event) (a : Addr)
    (hu : gUnc h = true) (hf : foG h = false) :
    (covers (targets h) a = true → ((estepG U d E h).u a).det = false) ∧
      (covers (targets h) a = false → (estepG U d E h).u a = E.u a) := by
  refine ⟨fun hc => ?_, fun hc => estepG_frame_u U d E h a hc⟩
  simp only [estepG, hu, hf, ite_true, Bool.false_eq_true, ite_false]
  split <;> simp [markK, hc]

theorem isPre_comparable : ∀ (x y a : Addr), isPre x a = true → isPre y a = true →
    isPre x y = true ∨ isPre y x = true
  | [], _, _, _, _ => Or.inl (by simp [isPre])
  | _ :: _, [], _, _, _ => Or.inr (by simp [isPre])
  | x :: xs, y :: ys, [], hx, _ => by simp [isPre] at hx
  | x :: xs, y :: ys, z :: zs, hx, hy => by
    simp only [isPre, Bool.and_eq_true, beq_iff_eq] at hx hy ⊢
    rcases isPre_comparable xs ys zs hx.2 hy.2 with h | h
    · exact Or.inl ⟨hx.1.trans hy.1.symm, h⟩
    · exact Or.inr ⟨hy.1.trans hx.1.symm, h⟩

/-- **Disjoint effects keep a held part away from its sibling**: when no
target of `h` is the same as, an ancestor of or a descendant of a target of
`g`, `h`'s step (held or not) leaves every unit of `g`'s targets' subtrees
as `g`'s step left it. -/
theorem split_held_spares (U : List Addr) d (E : Eng) (g h : List Event) (a : Addr)
    (hdisj : ∀ t ∈ targets g, ∀ t' ∈ targets h, isPre t t' = false ∧ isPre t' t = false)
    (ha : covers (targets g) a = true) :
    (estepG U d (estepG U d E g) h).u a = (estepG U d E g).u a := by
  apply estepG_frame_u
  cases hc : covers (targets h) a
  · rfl
  · exfalso
    simp only [covers, List.any_eq_true] at ha hc
    obtain ⟨t, ht, hta⟩ := ha
    obtain ⟨t', ht', hta'⟩ := hc
    rcases isPre_comparable t t' a hta hta' with h1 | h1
    · rw [(hdisj t ht t' ht').1] at h1; cases h1
    · rw [(hdisj t ht t' ht').2] at h1; cases h1

end CikLifecycle
