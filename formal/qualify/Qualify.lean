/-
Qualification policy 2 (A2c.5 stage 3; modelled in stage 4): cik_q_qualify2 against
QualifyDefs.lean.

The C is tied to the model by QualifyData.lean (`table`, `decide`, no axioms; 488 rows: every
evidence kind of a target with and without its reference, issue and expected partition, under
every trust setting; each binding of the witness and of the expectation broken in turn; the
record's support, times and preconditions; each source condition) and by QualifyRun.lean
(100,000 random cases run against `qualify2`).

Proved for every record, witness and expectation:
  * dependency closure: qualified for application exactly when the record is supported and
    no reason fails (`level_app_iff`); then every dependency is met (`closure`): the source
    is established, the witness is version 2 and bound to this record, text, place, instrument,
    index, partition and interval, the own key and every target are confirmed by evidence the
    consumer trusts, each index-confirmed target in its issue's expected partition, and no
    commencement, second-order, division, time or group precondition is open;
  * identity soundness: designation-only, ambiguous, missing or unestablished evidence on any
    target, or an own key not confirmed by the index, is at most structural
    (`identity_soundness`, `designation_only_excluded`); catalogue or correction evidence the
    consumer has not chosen to trust is too (`untrusted_excluded`);
  * witness invalidation: a witness that qualified a record stops qualifying it when the
    partition, the interval, the index, a target issue's expected partition, the record, its
    text or its place changes, or when it is not version 2 (`invalidation_*`,
    `version_fails_closed`);
  * semantic stability against witness validity: re-segmentation that leaves the record
    unchanged but gives the issue a new partition digest invalidates the witness
    (`stale_after_resegmentation`), and a witness re-issued for the new partition restores
    the same verdict (`reissued_restores`); `resegmentation_witness` shows both on one record;
  * boundary uncertainty: any source condition, or a text that is not a view of a verified
    partition, holds the record below application (`source_blocks`, `unverified_blocks`).

Trust assumptions (README.md): equal digests mean equal objects (SHA-256 collision
resistance); the witness issuer assigns evidence kinds as tools/identity_witness.py states.
-/
import QualifyData
namespace CikQualify

set_option maxHeartbeats 0
set_option maxRecDepth 100000

/-! ## The table (decide, no axioms) -/

theorem table : rows.all checkRow = true := by decide +kernel

def rowLevel (r : List Nat) : Nat :=
  match parseRow r with
  | some (_, _, _, _, _, _, v) => v.level
  | none => 99

theorem coverage :
    rows.length = 488 ∧ [0, 1, 2, 3].all (fun l => rows.any (fun r => rowLevel r == l)) = true :=
  ⟨by decide +kernel, by decide +kernel⟩

/-! ## Levels -/

theorem level_app_iff (e : Edit) (own : Nat) (ids : Ids) (w : Option Wit) (x : Expect)
    (source : Nat) :
    (qualify2 e own ids w x source).level = 3 ↔
      e.supported = true ∧ idFails e own ids w x = [] ∧ preFails e x source = [] := by
  unfold qualify2
  cases hs : e.supported <;> cases hi : (idFails e own ids w x).isEmpty <;>
    cases hp : (preFails e x source).isEmpty <;>
    simp_all [List.isEmpty_iff]

theorem level_le_one_of_id (e : Edit) (own : Nat) (ids : Ids) (w : Option Wit) (x : Expect)
    (source : Nat) (h : idFails e own ids w x ≠ []) : (qualify2 e own ids w x source).level ≤ 1 := by
  unfold qualify2
  have : (idFails e own ids w x).isEmpty = false := by
    cases hl : idFails e own ids w x with
    | nil => exact absurd hl h
    | cons _ _ => rfl
  cases hs : e.supported <;> simp [this]

theorem level_ge_two_id (e : Edit) (own : Nat) (ids : Ids) (w : Option Wit) (x : Expect)
    (source : Nat) (h : 2 ≤ (qualify2 e own ids w x source).level) : idFails e own ids w x = [] := by
  cases hl : idFails e own ids w x with
  | nil => rfl
  | cons _ _ =>
    have := level_le_one_of_id e own ids w x source (by simp [hl])
    omega

/-! ## What an empty failure list means -/

theorem evReason_none {ev : Nat} (h : evReason ev = none) : ev = 1 ∨ ev = 2 ∨ ev = 3 := by
  unfold evReason at h
  by_cases hc : (ev == 1 || ev == 2 || ev == 3) = true
  · simp only [Bool.or_eq_true, beq_iff_eq] at hc
    rcases hc with (h1 | h2) | h3
    · exact Or.inl h1
    · exact Or.inr (Or.inl h2)
    · exact Or.inr (Or.inr h3)
  · simp only [hc, Bool.false_eq_true, if_false] at h
    by_cases h4 : ev = 4 <;> by_cases h5 : ev = 5 <;> by_cases h7 : ev = 7 <;> simp_all

/-- A target that adds no reason: its key is the record's, its evidence confirms it, with a
reference, and the evidence's own checks hold. -/
structure TargetOk (x : Expect) (k : Nat) (t : WT) : Prop where
  key : t.key = k
  ev : t.ev = 1 ∨ t.ev = 2 ∨ t.ev = 3
  ref : t.ref ≠ 0
  index : t.ev = 1 → t.issue ≠ 0 ∧ ∃ m, x.issues = some m ∧ lookup t.issue m = some t.part
  catalogue : t.ev = 2 → x.catalogue = true
  corrections : t.ev = 3 → x.corrections = true

theorem targetFails_nil {x : Expect} {p : Nat × WT} (h : targetFails x p = []) :
    TargetOk x p.1 p.2 := by
  unfold targetFails at h
  by_cases hk : p.2.key = p.1
  · simp only [hk, bne_self_eq_false, Bool.false_eq_true, if_false] at h
    cases he : evReason p.2.ev with
    | some r => simp [he] at h
    | none =>
      simp only [he] at h
      have hev := evReason_none he
      unfold confirmed at h
      rw [List.append_eq_nil_iff] at h
      obtain ⟨hr, hc⟩ := h
      refine ⟨hk, hev, ?_, ?_, ?_, ?_⟩
      · intro h0; simp [h0] at hr
      · intro h1
        simp only [h1, show ((1 : Nat) == 1) = true from rfl, if_true] at hc
        split at hc
        · rename_i m hm
          by_cases hc' : (p.2.issue != 0 && lookup p.2.issue m == some p.2.part) = true
          · simp only [Bool.and_eq_true, bne_iff_ne, ne_eq, beq_iff_eq] at hc'
            exact ⟨hc'.1, m, hm, hc'.2⟩
          · simp [hc'] at hc
        · simp at hc
      · intro h2
        simp only [h2, show ((2 : Nat) == 1) = false from rfl, show ((2 : Nat) == 2) = true from rfl,
          Bool.false_eq_true, if_false, if_true] at hc
        cases hcat : x.catalogue <;> simp_all
      · intro h3
        simp only [h3, show ((3 : Nat) == 1) = false from rfl, show ((3 : Nat) == 2) = false from rfl,
          show ((3 : Nat) == 3) = true from rfl, Bool.false_eq_true, if_false, if_true] at hc
        cases hcor : x.corrections <;> simp_all
  · have : (p.2.key != p.1) = true := by simpa using hk
    simp [this] at h

theorem mem_zip_right {α β : Type} : ∀ (as : List α) (bs : List β), as.length = bs.length →
    ∀ b ∈ bs, ∃ a, (a, b) ∈ as.zip bs
  | [], [], _, _, hb => by simp at hb
  | a :: as, b' :: bs, hl, b, hb => by
    cases hb with
    | head => exact ⟨a, List.mem_cons_self ..⟩
    | tail _ hb =>
      obtain ⟨a', ha'⟩ := mem_zip_right as bs (by simpa using hl) b hb
      exact ⟨a', List.mem_cons_of_mem _ ha'⟩

/-- A version-2 witness that adds no identity reason binds this record and confirms every key. -/
structure WitnessOk (e : Edit) (own : Nat) (ids : Ids) (x : Expect) (w : Wit) : Prop where
  version : w.version = 2
  record : w.record = ids.record
  text : w.text = ids.text
  place : w.place = ids.place
  instrument : w.instrument = own
  index : x.index = some w.index
  date : w.dateAgrees = true
  partition : x.part = some w.part
  rstart : w.rstart = x.rstart
  rend : w.rend = x.rend
  ownEv : w.ownEv = 1
  ownRef : w.ownRef ≠ 0
  count : w.targets.length = e.targets.length
  bound : e.targets.length ≤ 8
  targets : ∀ p ∈ e.targets.zip w.targets, TargetOk x p.1 p.2

theorem id_ok {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {w : Wit} (h : idFails e own ids (some w) x = []) :
    WitnessOk e own ids x w := by
  unfold idFails at h
  by_cases hv : w.version = 2
  · simp only [hv, bne_self_eq_false, Bool.false_eq_true, if_false, List.append_eq_nil_iff,
      ite_eq_right_iff, reduceCtorEq, imp_false, bne_iff_ne, ne_eq, Decidable.not_not,
      Bool.not_eq_true', Bool.or_eq_true, not_or, beq_iff_eq] at h
    obtain ⟨⟨⟨⟨⟨⟨⟨⟨⟨hr, ht⟩, hp⟩, hi⟩, hx⟩, hd⟩, hpt⟩, hrg⟩, ho⟩, htg⟩ := h
    unfold targetsFails at htg
    by_cases hc : (w.targets.length != e.targets.length || 8 < e.targets.length) = true
    · simp [hc] at htg
    · simp only [hc, Bool.false_eq_true, if_false, List.flatMap_eq_nil_iff] at htg
      simp only [Bool.or_eq_true, bne_iff_ne, ne_eq, decide_eq_true_eq, not_or,
        Decidable.not_not, Nat.not_lt] at hc
      exact ⟨hv, hr, ht, hp, hi, by simpa using hx, by simpa using hd, by simpa using hpt,
        hrg.1, hrg.2, ho.1, ho.2, hc.1, hc.2, fun p hp' => targetFails_nil (htg p hp')⟩
  · have : (w.version != 2) = true := by simpa using hv
    simp [this] at h

/-! ## Dependency closure -/

/-- Qualified for application only when every dependency is met: the source is established
and its text a view of the verified partition; the witness is version 2 and bound to this
record, text, place, instrument, index, partition and interval; the own key is confirmed by
the index; every target is confirmed by evidence the consumer trusts, an index-confirmed one
in its issue's expected partition; and no application precondition is open. -/
theorem closure {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source : Nat} (h : (qualify2 e own ids w x source).level = 3) :
    e.supported = true ∧ source = 0 ∧ x.part ≠ none ∧
    (∃ wt, w = some wt ∧ WitnessOk e own ids x wt) ∧
    e.preOp = false ∧ e.time ≠ 3 ∧ e.second = false ∧ e.division = false ∧ e.group = false ∧
    (e.time = 1 ∨ e.time = 2 ∨ e.time = 5) := by
  obtain ⟨hs, hi, hp⟩ := (level_app_iff e own ids w x source).mp h
  refine ⟨hs, ?_, ?_, ?_, ?_⟩
  · unfold preFails at hp
    simp only [List.append_eq_nil_iff] at hp
    by_cases h0 : source = 0
    · exact h0
    · have : (source != 0 || x.part == none) = true := by simp [h0]
      simp [this] at hp
  · unfold preFails at hp
    simp only [List.append_eq_nil_iff] at hp
    intro hn
    have : (source != 0 || x.part == none) = true := by simp [hn]
    simp [this] at hp
  · cases hw : w with
    | none => simp [hw, idFails] at hi
    | some wt => rw [hw] at hi; exact ⟨wt, rfl, id_ok hi⟩
  · unfold preFails at hp
    simp only [List.append_eq_nil_iff, ite_eq_right_iff, reduceCtorEq, imp_false,
      Bool.or_eq_true, beq_iff_eq, not_or, Bool.not_eq_true', Bool.not_eq_eq_eq_not,
      Bool.not_true] at hp
    obtain ⟨⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩, _⟩ := hp
    refine ⟨by simpa using h1.2, h1.1, by simpa using h2, by simpa using h3, by simpa using h5, ?_⟩
    by_cases t1 : e.time = 1
    · exact Or.inl t1
    by_cases t2 : e.time = 2
    · exact Or.inr (Or.inl t2)
    by_cases t5 : e.time = 5
    · exact Or.inr (Or.inr t5)
    exfalso
    apply h4
    simp [t1, t2, t5, h1.1]

/-! ## Identity soundness -/

/-- Evidence that does not confirm (designation only, ambiguous, missing, unestablished, none)
on any target, or an own key the index does not confirm: at most structurally verified. -/
theorem identity_soundness {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} {wt : Wit}
    (h : (∃ t ∈ wt.targets, ¬(t.ev = 1 ∨ t.ev = 2 ∨ t.ev = 3)) ∨ wt.ownEv ≠ 1) :
    (qualify2 e own ids (some wt) x source).level ≤ 1 := by
  apply level_le_one_of_id
  intro hi
  have ok := id_ok hi
  rcases h with ⟨t, ht, hev⟩ | ho
  · obtain ⟨k, hk⟩ := mem_zip_right e.targets wt.targets ok.count.symm t ht
    exact hev (ok.targets _ hk).ev
  · exact ho ok.ownEv

theorem designation_only_excluded {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} {wt : Wit} {t : WT} (ht : t ∈ wt.targets)
    (hd : t.ev = 4) : (qualify2 e own ids (some wt) x source).level ≤ 1 :=
  identity_soundness (Or.inl ⟨t, ht, by omega⟩)

/-- Catalogue or correction evidence counts only when the consumer trusts it. -/
theorem untrusted_excluded {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} {wt : Wit} {t : WT} (ht : t ∈ wt.targets)
    (hu : (t.ev = 2 ∧ x.catalogue = false) ∨ (t.ev = 3 ∧ x.corrections = false)) :
    (qualify2 e own ids (some wt) x source).level ≤ 1 := by
  apply level_le_one_of_id
  intro hi
  have ok := id_ok hi
  obtain ⟨k, hk⟩ := mem_zip_right e.targets wt.targets ok.count.symm t ht
  have tk := ok.targets _ hk
  rcases hu with ⟨h2, hc⟩ | ⟨h3, hc⟩
  · have := tk.catalogue h2; simp_all
  · have := tk.corrections h3; simp_all

/-! ## Witness invalidation -/

theorem version_fails_closed {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} {wt : Wit} (hv : wt.version ≠ 2) :
    (qualify2 e own ids (some wt) x source).level ≤ 1 :=
  level_le_one_of_id _ _ _ _ _ _ (fun hi => hv (id_ok hi).version)

theorem no_witness {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} : (qualify2 e own ids none x source).level ≤ 1 :=
  level_le_one_of_id _ _ _ _ _ _ (by simp [idFails])

theorem invalidation_partition {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} {wt : Wit} (p : Nat) (hp : p ≠ wt.part) :
    (qualify2 e own ids (some wt) { x with part := some p } source).level ≤ 1 :=
  level_le_one_of_id _ _ _ _ _ _ (fun hi => hp (by simpa using (id_ok hi).partition))

theorem invalidation_interval {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} {wt : Wit} (s t : Nat)
    (h : s ≠ wt.rstart ∨ t ≠ wt.rend) :
    (qualify2 e own ids (some wt) { x with rstart := s, rend := t } source).level ≤ 1 :=
  level_le_one_of_id _ _ _ _ _ _ (fun hi => by
    have ok := id_ok hi
    rcases h with h | h
    · exact h ok.rstart.symm
    · exact h ok.rend.symm)

theorem invalidation_index {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} {wt : Wit} (i : Option Nat)
    (hi : i ≠ some wt.index) :
    (qualify2 e own ids (some wt) { x with index := i } source).level ≤ 1 :=
  level_le_one_of_id _ _ _ _ _ _ (fun h => hi (id_ok h).index)

theorem invalidation_record {e : Edit} {own : Nat} {x : Expect} {source : Nat} {ids : Ids} {wt : Wit}
    (h : ids.record ≠ wt.record ∨ ids.text ≠ wt.text ∨ ids.place ≠ wt.place) :
    (qualify2 e own ids (some wt) x source).level ≤ 1 :=
  level_le_one_of_id _ _ _ _ _ _ (fun hi => by
    have ok := id_ok hi
    rcases h with h | h | h
    · exact h ok.record.symm
    · exact h ok.text.symm
    · exact h ok.place.symm)

/-- A target confirmed by the index stops qualifying when its issue's expected partition is
no longer the one the witness recorded (its issue re-segmented). -/
theorem invalidation_target_partition {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} {wt : Wit} {t : WT}
    (ht : t ∈ wt.targets) (h1 : t.ev = 1) (m : List (Nat × Nat))
    (hm : lookup t.issue m ≠ some t.part) :
    (qualify2 e own ids (some wt) { x with issues := some m } source).level ≤ 1 :=
  level_le_one_of_id _ _ _ _ _ _ (fun hi => by
    have ok := id_ok hi
    obtain ⟨k, hk⟩ := mem_zip_right e.targets wt.targets ok.count.symm t ht
    obtain ⟨_, m', hm', hl⟩ := (ok.targets _ hk).index h1
    simp at hm'
    subst hm'
    exact hm hl)

/-! ## Semantic stability against witness validity -/

/-- Re-segmentation that leaves the record unchanged (the same ids: its view, and so its
fields, unchanged; formal/ingest `region_view_stable`) but gives the issue a new partition
digest still invalidates the witness: the record must be re-witnessed. -/
theorem stale_after_resegmentation {e : Edit} {own : Nat} {ids : Ids} {x : Expect} {source : Nat} {wt : Wit} (p' : Nat) (hp : p' ≠ wt.part) :
    (qualify2 e own ids (some wt) { x with part := some p' } source).level ≤ 1 :=
  invalidation_partition p' hp

/-- The target checks read the consumer's trusted issues, catalogue and corrections, never
the instrument's own partition. -/
theorem targetsFails_part (e : Edit) (w : Wit) (x : Expect) (a b : Option Nat) :
    targetsFails e w { x with part := a } = targetsFails e w { x with part := b } := rfl

/-- A witness re-issued for the new partition restores the verdict exactly. -/
theorem reissued_restores (e : Edit) (own : Nat) (ids : Ids) (wt : Wit) (x : Expect) (source p' : Nat) :
    qualify2 e own ids (some { wt with part := p' }) { x with part := some p' } source =
      qualify2 e own ids (some wt) { x with part := some wt.part } source := by
  have ht : targetsFails e { wt with part := p' } { x with part := some p' } =
      targetsFails e wt { x with part := some wt.part } := targetsFails_part e wt x _ _
  have hi : idFails e own ids (some { wt with part := p' }) { x with part := some p' } =
      idFails e own ids (some wt) { x with part := some wt.part } := by
    simp only [idFails, ht, bne_self_eq_false]
  have hp : preFails e { x with part := some p' } source = preFails e { x with part := some wt.part } source := by
    simp [preFails]
  simp only [qualify2, hi, hp]

/-! ## Boundary uncertainty -/

theorem source_blocks {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source : Nat} (hs : source ≠ 0) :
    (qualify2 e own ids w x source).level ≠ 3 := by
  intro h
  exact hs (closure h).2.1

theorem unverified_blocks {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source : Nat} (hx : x.part = none) :
    (qualify2 e own ids w x source).level ≠ 3 := by
  intro h
  exact (closure h).2.2.1 hx

/-! ## Witnesses (decide, no axioms) -/

def exEdit : Edit := ⟨true, [1, 2], 1, false, false, false, false⟩
def exIds : Ids := ⟨11, 12, 0⟩
def exWit : Wit := ⟨2, 11, 12, 0, 7, 3, true, 1, 9, 4, 10, 20, [⟨1, 1, 1, 5, 8⟩, ⟨2, 1, 2, 6, 8⟩]⟩
def exExp : Expect := ⟨some 3, some 4, 10, 20, some [(1, 5), (2, 6)], false, false⟩

/-- One record at every level: qualified; a target known by its designation alone
(structural); a precondition open (identity); unsupported (refused). -/
theorem witness_levels :
    (qualify2 exEdit 7 exIds (some exWit) exExp 0).level = 3 ∧
    (qualify2 exEdit 7 exIds (some { exWit with targets := [⟨1, 4, 0, 0, 8⟩, ⟨2, 1, 2, 6, 8⟩] })
      exExp 0).level = 1 ∧
    (qualify2 { exEdit with group := true } 7 exIds (some exWit) exExp 0).level = 2 ∧
    (qualify2 { exEdit with supported := false } 7 exIds (some exWit) exExp 0).level = 0 := by
  decide

/-- The record re-segmented into a partition with digest 44: the old witness fails; the one
re-issued for 44 qualifies it again. -/
theorem resegmentation_witness :
    (qualify2 exEdit 7 exIds (some exWit) exExp 0).level = 3 ∧
    (qualify2 exEdit 7 exIds (some exWit) { exExp with part := some 44 } 0).level = 1 ∧
    (qualify2 exEdit 7 exIds (some { exWit with part := 44 }) { exExp with part := some 44 } 0).level = 3 := by
  decide

end CikQualify
