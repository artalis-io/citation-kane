/-
The legislative lifecycle (docs/design/mt-phase2-design.md § 2-7, 9 and 11):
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
  block (one date and phase), with the commutation check.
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
  - `atomic_union`: the applied events are a union of whole instructions;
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
  - witnesses by `decide`: resolution, the existence counterexample of the
    model notes, every refusal code, atomicity, pre-commencement, a
    same-date conflict, an unresolved time, locality, ownership (disputed
    and established words, with and without events), one per operation type
    (`witness_scope`), typed operations on a disputed chain
    (`witness_scope_owner`).
* Correspondence: rows exported by driver.c from the real C (`decide`, no
  axioms): 1,375 over hand-made bases (`oneTable0`-`twoTable4`) and the
  rows over the ownership shapes (`ownTable0`-`ownTable2`: the real
  splitter's split of a composed text against the model's `shSplit`, with
  typed destructive operations on the shapes' chains), `coverage`; and 100,000
  random event lists run against `run` (LifecycleRun.lean, `lean --run`).
* Not modelled (the C's, tested by test/test_apply.c): text scopes other
  than the whole subtree (opening and closing words, a sentence, a title),
  target ranges and lists, the structural splitter beyond the ownership
  shapes, the context check. `fullDet`'s soundness after events is argued
  (design § 11, note 8), proved at the split only.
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

theorem coverage : oneRows0.length = 125 ∧ oneRows1.length = 125 ∧ twoRows0.length = 225 ∧
    twoRows1.length = 225 ∧ twoRows2.length = 225 ∧ twoRows3.length = 225 ∧
    twoRows4.length = 225 ∧ ownRows0.length = 360 ∧ ownRows1.length = 360 ∧ ownRows2.length = 120 := by decide

theorem isPre_refl (a : Addr) : isPre a a = true := by
  induction a with
  | nil => rfl
  | cons x xs ih => simp [isPre, ih]

theorem isPre_of_eq {a b : Addr} (h : (a == b) = true) : isPre b a = true := by
  have : a = b := by simpa using h
  subst this; exact isPre_refl a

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
  obtain ⟨h1, h2, _, h4, h5, h6, h7, h8, h9, h10⟩ := h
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
  | replaceTitle n => simp only; split <;> simp_all [XEq]
  | repeal => simp only; split <;> simp_all [XEq, endV]
  | annul => simp only; split <;> simp_all [XEq, endV]
  | commence => simp only; split <;> split <;> simp_all [XEq]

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

theorem aApply_sticky (E : Eng) e d : (aApply E e d).sticky = E.sticky := rfl

theorem aApply_out (E : Eng) e d a (h : isPre e.target a = false) : (aApply E e d).u a = E.u a := by
  simp [aApply, h]

theorem aApply_det (E : Eng) e d a (h : isPre e.target a = true) :
    ((aApply E e d).u a).det = ((if ow e a then (owTop e a).isNone else (E.u a).det) && !covers E.sticky a) := by
  simp only [aApply, h, ite_true]; cases ow e a <;> simp

theorem aApply_ex (E : Eng) e d a (h : isPre e.target a = true) :
    ((aApply E e d).u a).ex = ((ow e a || (E.u a).ex) && !covers E.sticky a) := by
  simp [aApply, h]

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

theorem aApply_R (U : List Addr) (E : Eng) (c : St) (e e' : Event) d (hR : R E c) (hX : RX E c) (hI : Inv E)
    (hres : evRes e e') (hd : ready U E e = true) :
    R (aApply E e d) (effOp c e') ∧ RX (aApply E e d) (effOp c e') ∧ Inv (aApply E e d) := by
  have ht := (evRes_fields hres).1
  obtain ⟨hx, hq⟩ := ready_reads U E c e hR hX hd
  -- the concrete effect with e agrees with the engine's where the engine says so
  have hdet : ∀ a, (ow e a = true ∨ (E.u a).det = true) → effOp c e a = effOp (vals E) e a := by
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
    R E c → RX E c → Inv E → tryG U d E g = .ok E' →
    ∃ c', applyAll U c g' = some c' ∧ R E' c' ∧ RX E' c' ∧ Inv E' ∧ E'.sticky = E.sticky := by
  induction g with
  | nil =>
    intro g' E E' c hg hR hX hI h
    cases g' with
    | nil => simp [tryG] at h; subst h; exact ⟨c, rfl, hR, hX, hI, rfl⟩
    | cons _ _ => cases hg
  | cons e es ih =>
    intro g' E E' c hg hR hX hI h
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
          obtain ⟨c', h1, h2, h3, h4, h5⟩ := ih es' _ _ _ hes hR' hX' hI' h
          refine ⟨c', ?_, h2, h3, h4, by rw [h5, aApply_sticky]⟩
          simp only [applyAll, pre_res U c he, pre_agree U E c e hR hX hd, hp]
          exact h1

/-- A concrete step the engine's step stands for: first any change inside
the units an unresolved time covers (an unresolved event happening now);
then the group itself, with any resolution of its payloads' disputed
ownership, or, for an uncertain group, any change inside its targets'
subtrees (every completion of it, by `completion_allowed`). -/
def Allowed (U : List Addr) (E : Eng) (g : List Event) (c c' : St) : Prop :=
  ∃ cp : St, (∀ a, covers E.sticky a = false → cp a = c a) ∧
    (if gUnc g = true then ∀ a, covers (targets g) a = false → c' a = cp a
     else ∃ g', GRes g g' ∧ c' = cstepG U cp g')

theorem R_perturb (E : Eng) (c cp : St) (hR : R E c) (hX : RX E c) (hI : Inv E)
    (hp : ∀ a, covers E.sticky a = false → cp a = c a) : R E cp ∧ RX E cp := by
  constructor
  · intro a ha
    cases hs : covers E.sticky a with
    | true => rw [(hI a hs).1] at ha; cases ha
    | false => rw [hp a hs]; exact hR a ha
  · intro a ha
    cases hs : covers E.sticky a with
    | true => rw [(hI a hs).2] at ha; cases ha
    | false => rw [hp a hs]; exact hX a ha

theorem estepG_sound (U : List Addr) d (E : Eng) (g : List Event) (c c' : St) (hR : R E c) (hX : RX E c)
    (hI : Inv E) (hA : Allowed U E g c c') :
    R (estepG U d E g) c' ∧ RX (estepG U d E g) c' ∧ Inv (estepG U d E g) := by
  obtain ⟨cp, hcp, hstep⟩ := hA
  obtain ⟨hRp, hXp⟩ := R_perturb E c cp hR hX hI hcp
  unfold estepG
  cases hu : gUnc g with
  | true =>
    rw [hu] at hstep
    simp only [ite_true]
    obtain ⟨hR1, hX1⟩ := markU_R E cp c' (targets g) (heldBlk g) d hRp hXp hstep
    have hI1 := markU_Inv E (targets g) (heldBlk g) d hI
    split
    · refine ⟨hR1, hX1, ?_⟩
      intro a ha
      simp only [covers_append, markU_sticky, Bool.or_eq_true] at ha
      show ((markU E (targets g) (heldBlk g) d).u a).det = false ∧ ((markU E (targets g) (heldBlk g) d).u a).ex = false
      rw [markU_det, markU_ex]
      rcases ha with h1 | h1
      · simp [(hI a h1).1, (hI a h1).2]
      · simp [h1]
    · exact ⟨hR1, hX1, hI1⟩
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
      obtain ⟨c', h1, h2, h3, h4, _⟩ := tryG_ok U d g g' E E' cp hg' hRp hXp hI ht
      simp only
      refine ⟨?_, ?_, h4⟩
      · unfold cstepG; rw [h1]; exact h2
      · unfold cstepG; rw [h1]; exact h3
    | refused ev r =>
      obtain ⟨h1, h2⟩ := markU_R E cp _ _ _ d hRp hXp hfr
      exact ⟨h1, h2, markU_Inv E _ _ d hI⟩
    | input ev =>
      obtain ⟨h1, h2⟩ := markU_R E cp _ _ _ d hRp hXp hfr
      exact ⟨h1, h2, markU_Inv E _ _ d hI⟩

inductive Steps (U : List Addr) (d : Nat) : Eng → List (List Event) → St → St → Prop
  | nil (E : Eng) (c : St) : Steps U d E [] c c
  | cons (E : Eng) (g : List Event) (gs : List (List Event)) (c c1 c2 : St) :
      Allowed U E g c c1 → Steps U d (stepN U d E g) gs c1 c2 → Steps U d E (g :: gs) c c2

/-- A concrete run the engine's run stands for: allowed steps, block by block. -/
inductive Completes (U : List Addr) : Eng → List (List (List Event)) → St → St → Prop
  | nil (E : Eng) (c : St) : Completes U E [] c c
  | cons (E : Eng) (b : List (List Event)) (bs : List (List (List Event))) (c c1 c2 : St) :
      Steps U (bDate b) E b c c1 → Completes U (stepBlock U E b) bs c1 c2 → Completes U E (b :: bs) c c2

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

theorem steps_sound (U : List Addr) d : ∀ (E : Eng) (gs : List (List Event)) (c c' : St), R E c → RX E c →
    Inv E → Steps U d E gs c c' →
    R (gs.foldl (stepN U d) E) c' ∧ RX (gs.foldl (stepN U d) E) c' ∧ Inv (gs.foldl (stepN U d) E) := by
  intro E gs c c' hR hX hI h
  induction h with
  | nil E c => exact ⟨hR, hX, hI⟩
  | cons E g gs c c1 c2 hA _ ih =>
    obtain ⟨h1, h2, h3⟩ := estepG_sound U d E g c c1 hR hX hI hA
    exact ih ((norm_R U _ _).2 h1) ((norm_RX U _ _).2 h2) ((norm_Inv U _).2 h3)

theorem markPairs_R (d : Nat) (ps : List (List Event × List Event)) : ∀ (E : Eng) (c : St), R E c → RX E c →
    Inv E → R (markPairs d E ps) c ∧ RX (markPairs d E ps) c ∧ Inv (markPairs d E ps) := by
  induction ps with
  | nil => intro E c hR hX hI; exact ⟨hR, hX, hI⟩
  | cons p ps ih =>
    intro E c hR hX hI
    obtain ⟨h1, h2⟩ := markU_R E c c (targets p.1 ++ targets p.2) [.conflict (gId p.1), .conflict (gId p.2)] d
      hR hX (fun _ _ => rfl)
    exact ih _ c h1 h2 (markU_Inv E _ _ d hI)

theorem completes_sound (U : List Addr) : ∀ (E : Eng) (bs : List (List (List Event))) (c c' : St), R E c →
    RX E c → Inv E → Completes U E bs c c' →
    R (bs.foldl (stepBlock U) E) c' ∧ RX (bs.foldl (stepBlock U) E) c' ∧ Inv (bs.foldl (stepBlock U) E) := by
  intro E bs c c' hR hX hI h
  induction h with
  | nil E c => exact ⟨hR, hX, hI⟩
  | cons E b bs c c1 c2 hS _ ih =>
    obtain ⟨h1, h2, h3⟩ := steps_sound U (bDate b) E b c c1 hR hX hI hS
    obtain ⟨h4, h5, h6⟩ := markPairs_R (bDate b) _ _ c1 h1 h2 h3
    exact ih ((norm_R U _ _).2 h4) ((norm_RX U _ _).2 h5) ((norm_Inv U _).2 h6)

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
  exact (completes_sound U _ _ s c hR hX hI h).1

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
  exact (completes_sound U _ _ c0 c hR hX hI h).1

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

/-- Every completion of an uncertain group is a step the engine stands for. -/
theorem completion_allowed (U : List Addr) (E : Eng) (g : List Event) (c : St) (alt : Nat → Option Op)
    (hu : gUnc g = true) : Allowed U E g c (cstepG U c (complete alt g)) := by
  refine ⟨c, fun _ _ => rfl, ?_⟩
  rw [hu]
  intro a ha
  exact cstepG_frame U c _ a (complete_targets alt g a ha)

/-- Every resolution of a certain group's payload ownership is a step the
engine stands for. -/
theorem payload_resolution_allowed (U : List Addr) (E : Eng) (g g' : List Event) (c : St)
    (hu : gUnc g = false) (hg : GRes g g') : Allowed U E g c (cstepG U c g') :=
  ⟨c, fun _ _ => rfl, by rw [hu]; exact ⟨g', hg, rfl⟩⟩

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
    (hown : payOwn pay (a.drop e.target.length) = none) (hs : covers E.sticky a = false) :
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
    rw [aApply_det E e d a ha, hw]; simp [hot, hs]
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
  · split <;> exact Or.inl rfl
  · split
    · rename_i E' h; exact Or.inr (by simp [tryG_applied U d g E E' h])
    · exact Or.inl rfl
    · exact Or.inl rfl

theorem markPairs_applied (d : Nat) : ∀ (ps : List (List Event × List Event)) (E : Eng),
    (markPairs d E ps).applied = E.applied
  | [], _ => rfl
  | _ :: ps, E => by simp only [markPairs, List.foldl]; exact markPairs_applied d ps _

/-- The applied events of steps over groups: the earlier ones and some of
the groups, whole. -/
theorem fold_applied (U : List Addr) d : ∀ (gs : List (List Event)) (E : Eng),
    ∃ S : List (List Event), (∀ g ∈ S, g ∈ gs) ∧
      (gs.foldl (stepN U d) E).applied = E.applied ++ S.flatMap (fun g => g.map (·.id))
  | [], E => ⟨[], by simp, by simp⟩
  | g :: gs, E => by
    obtain ⟨S, hS, he⟩ := fold_applied U d gs (stepN U d E g)
    simp only [List.foldl]
    rcases estepG_applied U d E g with h | h
    · refine ⟨S, fun x hx => List.mem_cons_of_mem _ (hS x hx), ?_⟩
      rw [he, stepN, norm_applied, h]
    · refine ⟨g :: S, ?_, ?_⟩
      · intro x hx
        simp only [List.mem_cons] at hx
        rcases hx with rfl | hx
        · exact List.mem_cons_self
        · exact List.mem_cons_of_mem _ (hS x hx)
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
whole instructions (groups of the schedule). -/
theorem atomic_union (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event) (t : Nat) :
    ∃ S : List (List Event), (∀ g ∈ S, g ∈ schedule es t) ∧
      (runO U s amb es t).applied = S.flatMap (fun g => g.map (·.id)) := by
  suffices h : ∀ (bs : List (List (List Event))) (E : Eng), (∀ b ∈ bs, ∀ g ∈ b, g ∈ schedule es t) →
      ∃ S : List (List Event), (∀ g ∈ S, g ∈ schedule es t) ∧
        (bs.foldl (stepBlock U) E).applied = E.applied ++ S.flatMap (fun g => g.map (·.id)) by
    obtain ⟨S, h1, h2⟩ := h (blocks (schedule es t)) (initO s amb) (fun b hb g hg => blocks_mem _ b hb g hg)
    exact ⟨S, h1, by simpa [runO, runFrom, initO] using h2⟩
  intro bs
  induction bs with
  | nil => intro E _; exact ⟨[], by simp, by simp⟩
  | cons b bs ih =>
    intro E hb
    obtain ⟨S1, h1, e1⟩ := fold_applied U (bDate b) b E
    obtain ⟨S2, h2, e2⟩ := ih (stepBlock U E b) (fun b' hb' => hb b' (List.mem_cons_of_mem _ hb'))
    refine ⟨S1 ++ S2, ?_, ?_⟩
    · intro g hg
      simp only [List.mem_append] at hg
      rcases hg with hg | hg
      · exact hb b (List.mem_cons_self) g (h1 g hg)
      · exact h2 g hg
    · simp only [List.foldl] at e2 ⊢
      rw [e2]
      simp only [stepBlock, norm_applied, markPairs_applied, e1, List.flatMap_append, List.append_assoc]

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
def Le (E1 E2 : Eng) : Prop :=
  E1.sticky = E2.sticky ∧ ∀ a, ((E1.u a).det = true → (E2.u a).det = true ∧ (E2.u a).v = (E1.u a).v) ∧
    ((E1.u a).ex = true → (E2.u a).ex = true ∧ XEq (E2.u a).v (E1.u a).v)

theorem Le_norm (U : List Addr) (E1 E2 : Eng) (h : Le E1 E2) : Le (norm U E1) (norm U E2) := by
  simp only [Le, norm_u, norm_sticky]; exact h

theorem markU_mono (E1 E2 : Eng) ts1 ts2 bs1 bs2 d (h : Le E1 E2)
    (ht : ∀ a, covers ts2 a = true → covers ts1 a = true) :
    Le (markU E1 ts1 bs1 d) (markU E2 ts2 bs2 d) := by
  refine ⟨h.1, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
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
theorem markU_le_any (E1 E2 E2' : Eng) ts bs d (h : Le E1 E2) (hs : E2'.sticky = E2.sticky)
    (hf : ∀ a, covers ts a = false → E2'.u a = E2.u a) : Le (markU E1 ts bs d) E2' := by
  refine ⟨by rw [markU_sticky, hs]; exact h.1, fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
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
  refine ⟨by simp [aApply_sticky, h.1], fun a => ⟨fun ha => ?_, fun ha => ?_⟩⟩
  · cases hp : isPre e.target a with
    | false =>
      rw [aApply_out E1 e d a hp] at ha ⊢
      rw [aApply_out E2 e d a hp]; exact (h.2 a).1 ha
    | true =>
      rw [aApply_det E1 e d a hp] at ha
      rw [aApply_det E2 e d a hp, aApply_v E2 e d a hp, aApply_v E1 e d a hp, ← h.1]
      simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
      cases hw : ow e a with
      | true =>
        rw [hw] at ha; simp only [ite_true] at ha
        exact ⟨by simp [ha.1, ha.2], hval a (Or.inl hw)⟩
      | false =>
        rw [hw] at ha; simp only [Bool.false_eq_true, ite_false] at ha
        exact ⟨by simp [((h.2 a).1 ha.1).1, ha.2], hval a (Or.inr ha.1)⟩
  · cases hp : isPre e.target a with
    | false =>
      rw [aApply_out E1 e d a hp] at ha ⊢
      rw [aApply_out E2 e d a hp]; exact (h.2 a).2 ha
    | true =>
      rw [aApply_ex E1 e d a hp] at ha
      rw [aApply_ex E2 e d a hp, aApply_v E2 e d a hp, aApply_v E1 e d a hp, ← h.1]
      simp only [Bool.and_eq_true, Bool.or_eq_true, Bool.not_eq_true'] at ha
      rcases ha.1 with hw | hex
      · exact ⟨by simp [hw, ha.2], eff_ow_x U _ _ e a hw hx⟩
      · obtain ⟨h1, h2⟩ := (h.2 a).2 hex
        refine ⟨by simp [h1, ha.2], ?_⟩
        cases hw : ow e a with
        | true => exact eff_ow_x U _ _ e a hw hx
        | false => exact eff_x_self _ _ e a hw h2

theorem tryG_frame (U : List Addr) d : ∀ (g : List Event) (E E' : Eng), tryG U d E g = .ok E' →
    E'.sticky = E.sticky ∧ ∀ a, covers (targets g) a = false → E'.u a = E.u a
  | [], E, E', h => by simp [tryG] at h; subst h; exact ⟨rfl, fun _ _ => rfl⟩
  | e :: es, E, E', h => by
    simp only [tryG] at h
    split at h
    · cases h
    · split at h
      · cases h
      · obtain ⟨h1, h2⟩ := tryG_frame U d es _ _ h
        refine ⟨by rw [h1, aApply_sticky], fun a ha => ?_⟩
        simp only [targets, List.map_cons, covers_cons, Bool.or_eq_false_iff] at ha
        rw [h2 a ha.2, aApply_out E e d a ha.1]

theorem estepG_frame (U : List Addr) d (E : Eng) (g : List Event) (hu : gUnc g = false) :
    (estepG U d E g).sticky = E.sticky ∧ ∀ a, covers (targets g) a = false → (estepG U d E g).u a = E.u a := by
  unfold estepG
  simp only [hu, Bool.false_eq_true, ite_false]
  split
  · rename_i E' h; exact tryG_frame U d g E E' h
  · exact ⟨rfl, fun a ha => by simp [markU, ha]⟩
  · exact ⟨rfl, fun a ha => by simp [markU, ha]⟩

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

theorem estepG_mono (U : List Addr) d (E1 E2 : Eng) (g : List Event) (h : Le E1 E2) :
    Le (estepG U d E1 g) (estepG U d E2 g) := by
  cases hu : gUnc g with
  | true =>
    have hm := markU_mono E1 E2 (targets g) (targets g) (heldBlk g) (heldBlk g) d h (fun _ x => x)
    simp only [estepG, hu, ite_true]
    split
    · refine ⟨by simp [markU_sticky, h.1], hm.2⟩
    · exact hm
  | false =>
    cases ht : tryG U d E1 g with
    | ok E1' =>
      obtain ⟨E2', h2, hl⟩ := tryG_mono U d g E1 E2 E1' h ht
      simp only [estepG, hu, Bool.false_eq_true, ite_false, ht, h2]
      exact hl
    | refused ev r =>
      have hf := estepG_frame U d E2 g hu
      have : estepG U d E1 g = markU E1 (targets g) [.refused ev r] d := by
        simp [estepG, hu, ht]
      rw [this]; exact markU_le_any _ _ _ _ _ d h hf.1 hf.2
    | input ev =>
      have hf := estepG_frame U d E2 g hu
      have : estepG U d E1 g = markU E1 (targets g) [.input ev] d := by
        simp [estepG, hu, ht]
      rw [this]; exact markU_le_any _ _ _ _ _ d h hf.1 hf.2

/-- Holding one more event: the event with id k made uncertain. -/
def flipE (k : Nat) (e : Event) : Event := if e.id == k then { e with certain := false } else e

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

theorem estepG_weak (U : List Addr) d (E1 E2 : Eng) (g : List Event) (k : Nat) (h : Le E1 E2) :
    Le (estepG U d E1 (g.map (flipE k))) (estepG U d E2 g) := by
  cases hu : gUnc g with
  | true =>
    have hu' := flip_unc k g hu
    have hm := markU_mono E1 E2 (targets (g.map (flipE k))) (targets g) (heldBlk (g.map (flipE k))) (heldBlk g) d h
      (by rw [targets_flip]; exact fun _ x => x)
    simp only [estepG, hu, hu', ite_true, flip_eff_any, targets_flip]
    rw [targets_flip] at hm
    split
    · exact ⟨by simp [markU_sticky, h.1], hm.2⟩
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
      simp only [estepG, hu', ite_true, hne, Bool.false_eq_true, ite_false]
      rw [targets_flip]
      exact markU_le_any _ _ _ _ _ d h hf.1 hf.2

theorem stepN_weak (U : List Addr) d (E1 E2 : Eng) (g : List Event) (k : Nat) (h : Le E1 E2) :
    Le (stepN U d E1 (g.map (flipE k))) (stepN U d E2 g) :=
  Le_norm U _ _ (estepG_weak U d E1 E2 g k h)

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

theorem stepBlock_weak (U : List Addr) (k : Nat) (b : List (List Event)) (E1 E2 : Eng) (h : Le E1 E2) :
    Le (stepBlock U E1 (b.map (List.map (flipE k)))) (stepBlock U E2 b) := by
  have hd : bDate (b.map (List.map (flipE k))) = bDate b := by
    cases b with
    | nil => rfl
    | cons g _ => cases g <;> simp [bDate, gDate, flipE_date]
  simp only [stepBlock, hd]
  apply Le_norm
  have hf := fold_weak U (bDate b) k b E1 E2 h
  refine ⟨?_, fun a => ?_⟩
  · rw [(markPairs_eq _ _ _ []).1, (markPairs_eq _ _ _ []).1]; exact hf.1
  · obtain ⟨_, hv1, hd1, hx1⟩ := markPairs_eq (bDate b) (conflicts U (bDate b) E1 (b.map (List.map (flipE k))))
      ((b.map (List.map (flipE k))).foldl (stepN U (bDate b)) E1) a
    obtain ⟨_, hv2, hd2, hx2⟩ :=
      markPairs_eq (bDate b) (conflicts U (bDate b) E2 b) (b.foldl (stepN U (bDate b)) E2) a
    refine ⟨fun ha => ?_, fun ha => ?_⟩
    · rw [hd1] at ha
      rw [hd2, hv2, hv1]
      simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
      obtain ⟨h1, h2⟩ := (hf.2 a).1 ha.1
      refine ⟨?_, h2⟩
      cases hc : covers (pairT (conflicts U (bDate b) E2 b)) a with
      | false => simp [h1]
      | true => rw [conflicts_weak U (bDate b) E1 E2 k h b a hc] at ha; cases ha.2
    · rw [hx1] at ha
      rw [hx2, hv2, hv1]
      simp only [Bool.and_eq_true, Bool.not_eq_true'] at ha
      obtain ⟨h1, h2⟩ := (hf.2 a).2 ha.1
      refine ⟨?_, h2⟩
      cases hc : covers (pairT (conflicts U (bDate b) E2 b)) a with
      | false => simp [h1]
      | true => rw [conflicts_weak U (bDate b) E1 E2 k h b a hc] at ha; cases ha.2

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
      simp only [List.map_cons, groupGo, flipE_instr]
      split
      · have := groupGo_map k es ((f :: fs ++ [e]) :: acc)
        simpa using this
      · have := groupGo_map k es ([e] :: (f :: fs) :: acc)
        simpa using this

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
  simp only [blocks, schedule, groups, hf, sortE_map, hg]
  exact this

/-- **Monotonicity of uncertainty** (design § 6): holding one more event
(adding its blocker) never makes a unit determined, and never changes a
determined unit's value. -/
theorem uncertainty_monotone (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event)
    (t k : Nat) (a : Addr) (h : ((runO U s amb (es.map (flipE k)) t).u a).det = true) :
    ((runO U s amb es t).u a).det = true ∧
      ((runO U s amb es t).u a).v = ((runO U s amb (es.map (flipE k)) t).u a).v := by
  suffices hl : Le (runO U s amb (es.map (flipE k)) t) (runO U s amb es t) from (hl.2 a).1 h
  simp only [runO, runFrom, schedule_flip]
  generalize blocks (schedule es t) = bs
  suffices ∀ (E1 E2 : Eng), Le E1 E2 → Le ((bs.map (List.map (List.map (flipE k)))).foldl (stepBlock U) E1)
      (bs.foldl (stepBlock U) E2) from this _ _ ⟨rfl, fun _ => ⟨fun h => ⟨h, rfl⟩, fun h => ⟨h, rfl, rfl⟩⟩⟩
  induction bs with
  | nil => intro _ _ h; exact h
  | cons b bs ih => intro E1 E2 h; exact ih _ _ (stepBlock_weak U k b E1 E2 h)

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
def ev (id : Nat) (op : Op) (t : Addr) (d : Nat) (certain := true) (inst := id) (pre := false) : Event :=
  ⟨id, id, op, t, pre, some d, d, inst, id, certain⟩
def go : Event := ev 100 .commence [] 1
def at_ (es : List Event) (t : Nat) (a : Addr) : AU := (run U base (go :: es) t).u a
end W

open W in
/-- Resolution: a held text change makes § 1 (1) uncertain; a later
re-enactment of § 1 determines it again, and the interval stays in its
history with its blocker and the resolving event. -/
theorem witness_resolution :
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 false] 2 P1).det = false ∧
    at_ [ev 1 (.replaceText [2] [7] false) P1 2 false, ev 2 (.reenact 1 [⟨[], [9], none, none⟩, ⟨[(2, 1)], [8], none, none⟩]) S 3] 3 P1 =
      ⟨⟨.inForce, [8], none⟩, true, true, [], 2, [⟨2, 3, 2, [.held 1]⟩]⟩ := by decide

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
    at_ [ev 1 (.replaceText [2] [7] false) P1 1 (pre := true)] 1 P1 = ⟨⟨.inForce, [7, 3], none⟩, true, true, [], 0, []⟩ ∧
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2 (pre := true)] 2 P1).blk = [.refused 1 .state] := by
  decide

open W in
/-- Same date, different instruments: replacing the same words two ways does
not commute, so both units are uncertain; changes of different words commute. -/
theorem witness_conflict :
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2, ev 2 (.replaceText [2] [8] false) P1 2] 2 P1).blk =
      [.refused 2 .occurrence, .conflict 1, .conflict 2] ∧
    (at_ [ev 1 (.replaceText [2] [7] false) P1 2, ev 2 (.replaceText [3] [8] false) P1 2] 2 P1) =
      ⟨⟨.inForce, [7, 8], none⟩, true, true, [], 0, []⟩ := by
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
def ev (id : Nat) (op : Op) (t : Addr) (certain := true) : Event := ⟨id, id, op, t, false, some 2, 2, id, id, certain⟩
def go : Event := ⟨100, 100, .commence, [], false, some 1, 1, 100, 100, true⟩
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
    split <;> simp [markU_v]
  · split at h
    · rename_i E' hok; exact tryG_life_change U d g E E' hok a h
    · exfalso; apply h; simp [markU_v]
    · exfalso; apply h; simp [markU_v]

theorem markPairs_v (d : Nat) : ∀ (ps : List (List Event × List Event)) (E : Eng) (a : Addr),
    ((markPairs d E ps).u a).v = (E.u a).v
  | [], _, _ => rfl
  | p :: ps, E, a => by
    show ((markPairs d (markU E (targets p.1 ++ targets p.2) [.conflict (gId p.1), .conflict (gId p.2)] d)
      ps).u a).v = (E.u a).v
    rw [markPairs_v d ps _ a, markU_v]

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
      exact ⟨g, List.mem_cons_self, scope_attributed U d E g a h1⟩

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

theorem schedule_mem (es : List Event) (t : Nat) (g : List Event) (hg : g ∈ schedule es t) (e : Event)
    (he : e ∈ g) : e ∈ es := by
  have hg' : g ∈ groupGo (sortE (es.filter (fun e => decide (date e ≤ t)))) [] := hg
  rcases groupGo_mem _ [] g hg' e he with h | ⟨_, h, _⟩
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
    · simp only [stepBlock, norm_u, markPairs_v] at h1
      obtain ⟨g, hg, e, he, hx⟩ := fold_life U (bDate b) b E a h1
      exact ⟨e, schedule_mem es t g (hb b List.mem_cons_self g hg) e he, hx⟩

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
    at_ [ev 1 (.annulText [3] false) P1 2] 2 P1 = ⟨⟨.inForce, [2], none⟩, true, true, [], 0, []⟩ ∧
    (at_ [ev 1 (.repealText [3] false) P1 2] 2 P1).v = (at_ [ev 1 (.annulText [3] false) P1 2] 2 P1).v ∧
    (at_ [ev 1 (.replaceText [3] [7] false) P1 2] 2 P1).v = ⟨.inForce, [2, 7], none⟩ ∧
    (at_ [ev 1 (.reenact 1 [⟨[], [8], none, none⟩]) P1 2] 2 P1).v = ⟨.inForce, [8], none⟩ ∧
    (at_ [ev 1 .annul P1 2] 2 P1).v.life = .repealed ∧
    (at_ [ev 1 .annul P1 2] 2 S).v.life = .inForce ∧
    (at_ [ev 1 .annul S 2] 2 P1).v.life = .repealed ∧
    (at_ [ev 1 .repeal P1 2] 2 P1).v.life = .repealed ∧
    (at_ [ev 1 .repeal P1 2] 2 T).v.life = .inForce ∧
    at_ [ev 1 (.unitWithOld true [3]) P1 2] 2 P1 = ⟨⟨.inForce, [2, 3], none⟩, false, false, [.refused 1 .scope], 2, []⟩ ∧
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

end CikLifecycle
