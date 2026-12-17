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

/-! # Policy 3 (A2c.6 stage 4: F4, F5, the record-3 identity)

The C is tied to the model by QualifyData.lean (`decide`, no axioms): `table3` (524 rows: every
set of the seven integrity bits, and stray bits, over a record qualified, structural, identity
and refused); `atomicTable` (517 rows: every grouping of up to two records by any instruction
index, and of three records every partition and two indexes naming another record, at every
level); `depTable` (344 rows: the dependency pass over every dependency of up to two records,
and of the first two of three); `closeTable` (273 rows: cik_q_close over the same three-record
cases, without dependencies, and a chain of four); `instTable` (121 rows: the instructions of
up to four records over three carriers); `idsTable` (112 pairs of records one bound field apart,
or none, with and without a lexicon join, with and without an insertion); `payloadTable` (580
rows: the payload preconditions, the lexicon and repair dependence); and by QualifyRun.lean
(100,000 random cases each of policy 3, atomicity, the dependency pass and closure, 20,000
identity pairs). -/

theorem table3 : rows3.all check3 = true := by decide +kernel
theorem atomicTable : atomicRows.all checkAtomic = true := by decide +kernel
theorem depTable : depRows.all checkDep = true := by decide +kernel
theorem closeTable : closeRows.all checkClose = true := by decide +kernel
theorem instTable : instRows.all checkInst = true := by decide +kernel
theorem idsTable : idsRows.all checkIds = true := by decide +kernel
theorem payloadTable : payloadRows.all checkPayload = true := by decide +kernel

theorem coverage3 :
    rows3.length = 524 ∧ atomicRows.length = 517 ∧ depRows.length = 344 ∧ closeRows.length = 273 ∧
    instRows.length = 121 ∧ idsRows.length = 112 ∧ payloadRows.length = 580 ∧
    [0, 1].all (fun b => idsRows.any (fun r => r.head? == some b)) = true := by
  decide +kernel

/-! ## F4, fail-closed -/

theorem intFails_caller {integ k : Nat} (h : k ∈ intFails integ) : k ∈ callerBits :=
  (List.mem_filter.mp h).1

/-- The instruction's precondition is never a caller's: atomicity alone sets it. -/
theorem instruction_not_caller (integ : Nat) : INSTRUCTION ∉ intFails integ := by
  intro h
  have := intFails_caller h
  simp [callerBits, INSTRUCTION] at this

theorem maskW_nil : maskW [] = 0 := by decide

/-- Any integrity precondition holds the record below application. -/
theorem fail_closed {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source integ : Nat}
    (h : intFails integ ≠ []) : (qualify3 e own ids w x source integ).level ≠ 3 := by
  have hb : (intFails integ).isEmpty = false := by
    cases hl : intFails integ with
    | nil => exact absurd hl h
    | cons _ _ => rfl
  unfold qualify3
  simp only [hb, Bool.false_or]
  split
  · rename_i hc
    simp only [Bool.or_eq_true, beq_iff_eq] at hc
    rcases hc with hc | hc <;> simp [hc]
  · simp

/-- Policy 3 never raises a level, and is policy 2 when no precondition fails. -/
theorem qualify3_le (e : Edit) (own : Nat) (ids : Ids) (w : Option Wit) (x : Expect) (source integ : Nat) :
    (qualify3 e own ids w x source integ).level ≤ (qualify2 e own ids w x source).level := by
  unfold qualify3
  simp only []
  split
  · exact Nat.le_refl _
  · rename_i hc
    simp only [Bool.or_eq_true, beq_iff_eq, not_or] at hc
    show 2 ≤ _
    omega

theorem qualify3_conservative (e : Edit) (own : Nat) (ids : Ids) (w : Option Wit) (x : Expect) (source integ : Nat)
    (h : intFails integ = []) : qualify3 e own ids w x source integ = qualify2 e own ids w x source := by
  unfold qualify3
  simp [h, maskW_nil]

theorem bit_blocks {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source integ k : Nat}
    (hk : k ∈ callerBits) (h : hasBit integ k = true) : (qualify3 e own ids w x source integ).level ≠ 3 := by
  apply fail_closed
  intro hn
  have : k ∈ intFails integ := List.mem_filter.mpr ⟨hk, h⟩
  rw [hn] at this
  simp at this

/-- An ambiguous payload, a disagreeing operation reading, an obligation no target meets, a
target no obligation accounts for, an unread instruction: each holds the record below
application. -/
theorem payload_blocks {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source integ : Nat}
    (h : hasBit integ 24 = true) : (qualify3 e own ids w x source integ).level ≠ 3 := bit_blocks (by decide) h
theorem semantics_blocks {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source integ : Nat}
    (h : hasBit integ 25 = true) : (qualify3 e own ids w x source integ).level ≠ 3 := bit_blocks (by decide) h
theorem missing_blocks {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source integ : Nat}
    (h : hasBit integ 26 = true) : (qualify3 e own ids w x source integ).level ≠ 3 := bit_blocks (by decide) h
theorem surplus_blocks {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source integ : Nat}
    (h : hasBit integ 27 = true) : (qualify3 e own ids w x source integ).level ≠ 3 := bit_blocks (by decide) h
theorem repair_blocks {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source integ : Nat}
    (h : hasBit integ 29 = true) : (qualify3 e own ids w x source integ).level ≠ 3 := bit_blocks (by decide) h
theorem unresolved_blocks {e : Edit} {own : Nat} {ids : Ids} {w : Option Wit} {x : Expect} {source integ : Nat}
    (h : hasBit integ 28 = true) : (qualify3 e own ids w x source integ).level ≠ 3 := bit_blocks (by decide) h

/-- The composition of test/amend_dump.c: an ambiguous field (class 2, formal/payload
`ambiguous_iff`), a disagreement of the operation reading (formal/completeness), or any
inventory finding sets a caller precondition. -/
theorem integrity_fails {cls uns : List Nat} {sem inv : Nat}
    (h : cls.any (· == 2) = true ∨ uns.any (· == 1) = true ∨ sem ≠ 0 ∨ hasBit inv 0 = true ∨
      hasBit inv 1 = true ∨ hasBit inv 2 = true) :
    intFails (integrityOf cls uns sem inv) ≠ [] := by
  unfold integrityOf payloadPre
  generalize ha : cls.any (· == 2) = a at h ⊢
  generalize hu : uns.any (· == 1) = u at h ⊢
  generalize hb : (sem != 0) = b at h ⊢
  have hb' : (sem ≠ 0) ↔ b = true := by rw [← hb]; simp
  rw [hb'] at h
  generalize hc : hasBit inv 0 = c at h ⊢
  generalize hd : hasBit inv 1 = d at h ⊢
  generalize he : hasBit inv 2 = f at h ⊢
  cases a <;> cases u <;> cases b <;> cases c <;> cases d <;> cases f <;> simp at h <;> decide

/-! ## F5, atomicity -/

theorem atomic_length (vs : List Verdict) (inst : List Nat) : (atomic vs inst).length = vs.length := by
  simp [atomic]

theorem atomic_getD (vs : List Verdict) (inst : List Nat) {i : Nat} (hi : i < vs.length) :
    (atomic vs inst).getD i vz = atomic1 vs inst i := by
  simp [atomic, List.getD_eq_getElem?_getD, List.getElem?_map, List.getElem?_range hi]

theorem other_iff (vs : List Verdict) (inst : List Nat) (i : Nat) :
    other vs inst i = true ↔
      ∃ j, j < vs.length ∧ j ≠ i ∧ inst.getD j 0 = inst.getD i 0 ∧ (vs.getD j vz).level ≠ 3 := by
  simp [other, List.any_eq_true, List.mem_range, and_assoc]

theorem atomic1_level (vs : List Verdict) (inst : List Nat) (i : Nat) :
    (atomic1 vs inst i).level = (vs.getD i vz).level ∨
      ((vs.getD i vz).level = 3 ∧ (atomic1 vs inst i).level = 2) := by
  unfold atomic1
  simp only []
  split
  · split
    · rename_i h; right; simp at h; exact ⟨h, rfl⟩
    · split
      · rename_i _ h; left; simp at h; simp [h]
      · left; rfl
  · left; rfl

/-- After atomicity a record is qualified for application exactly when every record of its
instruction was. -/
theorem atomic_app_iff (vs : List Verdict) (inst : List Nat) {i : Nat} (hi : i < vs.length) :
    ((atomic vs inst).getD i vz).level = 3 ↔
      ∀ j, j < vs.length → inst.getD j 0 = inst.getD i 0 → (vs.getD j vz).level = 3 := by
  rw [atomic_getD vs inst hi]
  unfold atomic1
  simp only []
  constructor
  · intro h
    split at h
    · split at h
      · simp at h
      · split at h <;> simp_all
    · rename_i ho
      intro j hj hs
      by_cases hji : j = i
      · subst hji; exact h
      · have : ¬ (vs.getD j vz).level ≠ 3 := fun hn => ho ((other_iff vs inst i).mpr ⟨j, hj, hji, hs, hn⟩)
        exact Decidable.not_not.mp this
  · intro h
    have ho : other vs inst i = false := by
      cases hc : other vs inst i
      · rfl
      · obtain ⟨j, hj, _, hs, hn⟩ := (other_iff vs inst i).mp hc
        exact absurd (h j hj hs) hn
    simp only [ho, Bool.false_eq_true, if_false]
    exact h i hi rfl

/-- The records qualified for application are a union of whole instructions. -/
theorem atomic_union (vs : List Verdict) (inst : List Nat) {i j : Nat} (hi : i < vs.length) (hj : j < vs.length)
    (hs : inst.getD i 0 = inst.getD j 0) :
    ((atomic vs inst).getD i vz).level = 3 ↔ ((atomic vs inst).getD j vz).level = 3 := by
  rw [atomic_app_iff vs inst hi, atomic_app_iff vs inst hj, hs]

/-- A record whose own verdict is below application holds every record of its instruction:
with `fail_closed`, a failing integrity precondition holds the whole instruction. -/
theorem atomic_blocks_instruction (vs : List Verdict) (inst : List Nat) {i j : Nat} (hi : i < vs.length)
    (hj : j < vs.length) (hs : inst.getD i 0 = inst.getD j 0) (h : (vs.getD i vz).level ≠ 3) :
    ((atomic vs inst).getD j vz).level ≠ 3 := by
  intro ha
  exact h ((atomic_app_iff vs inst hj).mp ha i hi hs)

/-- Atomicity only lowers application to identity; it never raises a level and leaves refused,
structural and identity levels as they were. -/
theorem atomic_level (vs : List Verdict) (inst : List Nat) {i : Nat} (hi : i < vs.length) :
    ((atomic vs inst).getD i vz).level = (vs.getD i vz).level ∨
      ((vs.getD i vz).level = 3 ∧ ((atomic vs inst).getD i vz).level = 2) := by
  rw [atomic_getD vs inst hi]; exact atomic1_level vs inst i

/-- A record is never held by itself alone: when atomicity changes it, another record of its
instruction is below application. -/
theorem never_alone (vs : List Verdict) (inst : List Nat) {i : Nat} (hi : i < vs.length)
    (h : (atomic vs inst).getD i vz ≠ vs.getD i vz) :
    ∃ j, j < vs.length ∧ j ≠ i ∧ inst.getD j 0 = inst.getD i 0 ∧ (vs.getD j vz).level ≠ 3 := by
  rw [atomic_getD vs inst hi] at h
  unfold atomic1 at h
  cases ho : other vs inst i
  · simp [ho] at h
  · exact (other_iff vs inst i).mp ho

/-- Determinism and locality: a record's result depends only on its own verdict and the
levels of its instruction's records. -/
theorem atomic_local (vs vs' : List Verdict) (inst : List Nat) {i : Nat} (hl : vs'.length = vs.length)
    (hv : vs'.getD i vz = vs.getD i vz)
    (hg : ∀ j, j < vs.length → inst.getD j 0 = inst.getD i 0 → (vs'.getD j vz).level = (vs.getD j vz).level) :
    atomic1 vs' inst i = atomic1 vs inst i := by
  have ho : other vs' inst i = other vs inst i := by
    cases h1 : other vs inst i <;> cases h2 : other vs' inst i
    · rfl
    · obtain ⟨j, hj, hji, hs, hn⟩ := (other_iff vs' inst i).mp h2
      have := (other_iff vs inst i).mpr ⟨j, by omega, hji, hs, by rw [← hg j (by omega) hs]; exact hn⟩
      rw [h1] at this; simp at this
    · obtain ⟨j, hj, hji, hs, hn⟩ := (other_iff vs inst i).mp h1
      have := (other_iff vs' inst i).mpr ⟨j, by omega, hji, hs, by rw [hg j hj hs]; exact hn⟩
      rw [h2] at this; simp at this
    · rfl
  unfold atomic1
  rw [ho, hv]

/-! ## F5, dependencies across instructions (cik_q_dependent) -/

theorem getD_set_self {vs : List Verdict} {i : Nat} {v : Verdict} (h : i < vs.length) :
    (vs.set i v).getD i vz = v := by
  simp [List.getD_eq_getElem?_getD, h]

theorem getD_set_ne {vs : List Verdict} {i j : Nat} {v : Verdict} (h : j ≠ i) :
    (vs.set i v).getD j vz = vs.getD j vz := by
  simp [List.getD_eq_getElem?_getD, List.getElem?_set_ne (Ne.symm h)]

/-- The invariant of the pass after k records: the verdicts keep their number; a level is
unchanged or application lowered to identity; the records not yet visited are unchanged; and
a visited record still qualified for application had every record of its dependency
instruction qualified for application before the pass. -/
structure DepInv (vs : List Verdict) (inst dep : List Nat) (k : Nat) (s : List Verdict) : Prop where
  length : s.length = vs.length
  level : ∀ j, (s.getD j vz).level = (vs.getD j vz).level ∨
    ((vs.getD j vz).level = 3 ∧ (s.getD j vz).level = 2)
  later : ∀ j, k ≤ j → s.getD j vz = vs.getD j vz
  sound : ∀ i, i < k → (s.getD i vz).level = 3 → dep.getD i 0 < vs.length →
    ∀ j, j < vs.length → inst.getD j 0 = inst.getD (dep.getD i 0) 0 → (vs.getD j vz).level = 3

theorem depInv_step {vs : List Verdict} {inst dep : List Nat} {k : Nat} {s : List Verdict}
    (h : DepInv vs inst dep k s) : DepInv vs inst dep (k + 1) (depStep inst dep s k) := by
  unfold depStep
  simp only []
  split
  · -- no dependency, or not qualified: unchanged
    rename_i hc
    refine ⟨h.length, h.level, fun j hj => h.later j (by omega), ?_⟩
    intro i hi hl hd j hj hs
    by_cases hik : i < k
    · exact h.sound i hik hl hd j hj hs
    · have : i = k := by omega
      subst this
      simp only [Bool.or_eq_true, decide_eq_true_eq, bne_iff_ne, ne_eq] at hc
      rcases hc with hc | hc
      · rw [h.length] at hc; omega
      · exact absurd hl hc
  · split
    · -- held
      rename_i _ hany
      have hk : k < s.length := by
        rename_i hc
        simp only [Bool.or_eq_true, decide_eq_true_eq, bne_iff_ne, ne_eq, not_or, Decidable.not_not] at hc
        by_cases hks : k < s.length
        · exact hks
        · have : s.getD k vz = vz := by
            simp [List.getD_eq_getElem?_getD, List.getElem?_eq_none (Nat.le_of_not_lt hks)]
          have h2 := hc.2
          rw [this] at h2; simp [vz] at h2
      refine ⟨by simp [h.length], ?_, ?_, ?_⟩
      · intro j
        by_cases hj : j = k
        · subst hj
          rw [getD_set_self hk]
          rename_i hc
          simp only [Bool.or_eq_true, decide_eq_true_eq, bne_iff_ne, ne_eq, not_or, Decidable.not_not] at hc
          right
          refine ⟨?_, rfl⟩
          rcases h.level j with e | ⟨e, _⟩
          · rw [← e]; exact hc.2
          · exact e
        · rw [getD_set_ne hj]; exact h.level j
      · intro j hj
        rw [getD_set_ne (by omega)]
        exact h.later j (by omega)
      · intro i hi hl hd j hj hs
        by_cases hik : i = k
        · subst hik; rw [getD_set_self hk] at hl; simp at hl
        · rw [getD_set_ne hik] at hl
          exact h.sound i (by omega) hl hd j hj hs
    · -- not held: every record of the dependency's instruction qualified as the pass found it
      rename_i hc hany
      refine ⟨h.length, h.level, fun j hj => h.later j (by omega), ?_⟩
      intro i hi hl hd j hj hs
      by_cases hik : i < k
      · exact h.sound i hik hl hd j hj hs
      · have : i = k := by omega
        subst this
        have hnot := hany
        simp only [Bool.not_eq_true, List.any_eq_false, List.mem_range, Bool.and_eq_true, beq_iff_eq,
          bne_iff_ne, ne_eq, not_and, Decidable.not_not] at hnot
        have hsj := hnot j (by rw [h.length]; exact hj) hs
        rcases h.level j with e | ⟨_, e⟩
        · rw [← e]; exact hsj
        · rw [e] at hsj; simp at hsj

theorem depInv_fold (vs : List Verdict) (inst dep : List Nat) :
    ∀ k, k ≤ vs.length → DepInv vs inst dep k ((List.range k).foldl (depStep inst dep) vs)
  | 0, _ => ⟨rfl, fun _ => Or.inl rfl, fun _ _ => rfl, fun _ h => absurd h (Nat.not_lt_zero _)⟩
  | k + 1, hk => by
    rw [List.range_succ, List.foldl_append]
    exact depInv_step (depInv_fold vs inst dep k (by omega))

/-- After the dependency pass a record is qualified for application only if every record of
the instruction it depends on was qualified for application when the pass began (after
atomicity). -/
theorem dependent_sound (vs : List Verdict) (inst dep : List Nat) {i : Nat} (hi : i < vs.length)
    (hl : ((dependent vs inst dep).getD i vz).level = 3) (hd : dep.getD i 0 < vs.length) :
    ∀ j, j < vs.length → inst.getD j 0 = inst.getD (dep.getD i 0) 0 → (vs.getD j vz).level = 3 :=
  (depInv_fold vs inst dep vs.length (Nat.le_refl _)).sound i hi hl hd

/-- The pass only lowers application to identity. -/
theorem dependent_level (vs : List Verdict) (inst dep : List Nat) (j : Nat) :
    ((dependent vs inst dep).getD j vz).level = (vs.getD j vz).level ∨
      ((vs.getD j vz).level = 3 ∧ ((dependent vs inst dep).getD j vz).level = 2) :=
  (depInv_fold vs inst dep vs.length (Nat.le_refl _)).level j

/-- With the integrity preconditions: a record that fails one, or whose instruction or
dependency instruction has a record that does, is never applied after both passes. -/
theorem both_passes_fail_closed (vs : List Verdict) (inst dep : List Nat) {i j : Nat} (hi : i < vs.length)
    (hj : j < vs.length) (h : (vs.getD j vz).level ≠ 3)
    (hrel : inst.getD j 0 = inst.getD i 0 ∨
      (dep.getD i 0 < vs.length ∧ inst.getD j 0 = inst.getD (dep.getD i 0) 0)) :
    ((dependent (atomic vs inst) inst dep).getD i vz).level ≠ 3 := by
  intro hl
  have hlen : (atomic vs inst).length = vs.length := atomic_length vs inst
  rcases hrel with hs | ⟨hd, hs⟩
  · rcases dependent_level (atomic vs inst) inst dep i with e | ⟨_, e⟩
    · rw [e] at hl
      exact atomic_blocks_instruction vs inst hj hi hs h hl
    · rw [e] at hl; simp at hl
  · have := dependent_sound (atomic vs inst) inst dep (by rw [hlen]; exact hi) hl (by rw [hlen]; exact hd)
      j (by rw [hlen]; exact hj) hs
    rcases atomic_level vs inst hj with e | ⟨e, _⟩
    · rw [e] at this; exact h this
    · exact h e

/-- The pass reads the verdicts as they stand, in one pass, and holds only the dependent
record: the application-qualified set is not closed in general. Two rows of the C's table
(`depTable`): a record held for its dependency while another record of its instruction
without that dependency stays qualified (instruction 0 applied in part); and a chain, where
record 0 depends on record 1's instruction, held later in the same pass for its own
dependency, so record 0 stays qualified beside an unqualified dependency. -/
theorem dependent_not_closed :
    depRows.contains [3, 0, 0, 2, 2, 4294967295, 4294967295, 3, 0, 0, 3, 0, 0, 2, 16777216, 16777216,
      2, 8388608, 8388608, 3, 0, 0, 2, 16777216, 16777216] = true ∧
    depRows.contains [3, 0, 1, 2, 1, 2, 4294967295, 3, 0, 0, 3, 0, 0, 2, 16777216, 16777216,
      3, 0, 0, 2, 8388608, 8388608, 2, 16777216, 16777216] = true := by
  decide +kernel

/-- The control of test/test_integrity.c: an insertion (record 1) depending on a renumbering
(record 0, its own instruction) is held while the renumbering is not qualified, and released
when it is. -/
theorem witness_dependency :
    (dependent [⟨2, 2 ^ 19, 2 ^ 19⟩, ⟨3, 0, 0⟩] [0, 1] [4294967295, 0]).map (·.level) = [2, 2] ∧
    (dependent [⟨3, 0, 0⟩, ⟨3, 0, 0⟩] [0, 1] [4294967295, 0]).map (·.level) = [3, 3] := by
  decide

theorem instructions_carrier (sp : List (Nat × Nat)) {m : Nat} (hm : m < sp.length) :
    sp.getD ((instructions sp).getD m 0) (0, 0) = sp.getD m (0, 0) := by
  unfold instructions
  have hl : ((List.range sp.length).map (fun i =>
      ((List.range i).find? (fun k => sp.getD k (0, 0) == sp.getD i (0, 0))).getD i)).getD m 0 =
      ((List.range m).find? (fun k => sp.getD k (0, 0) == sp.getD m (0, 0))).getD m := by
    rw [List.getD_eq_getElem?_getD, List.getElem?_map, List.getElem?_range hm]
    rfl
  rw [hl]
  generalize hF : (List.range m).find? (fun k => sp.getD k (0, 0) == sp.getD m (0, 0)) = F
  cases F with
  | none => rfl
  | some k =>
    have hk := List.find?_some hF
    simp only [beq_iff_eq] at hk
    exact hk

/-- cik_q_instructions unites records only when they share a carrier (the converse, that it
unites every pair sharing one, is `instTable`'s on its domain and the differential's). -/
theorem instructions_sound (sp : List (Nat × Nat)) {i j : Nat} (hi : i < sp.length) (hj : j < sp.length)
    (h : (instructions sp).getD i 0 = (instructions sp).getD j 0) : sp.getD i (0, 0) = sp.getD j (0, 0) := by
  rw [← instructions_carrier sp hi, ← instructions_carrier sp hj, h]

/-! ## The record-3 identity -/

/-- A changed join, in any field, changes cik-record/3. -/
theorem ids3_joins {r cb ce d d' rd rd' : Nat} {fs fs' : List PField} {ps ps' : List PProv}
    (h : enc3 r cb ce d fs rd ps = enc3 r cb ce d' fs' rd' ps') : fs = fs' := by
  unfold enc3 at h
  injection h

/-- The lexicon's digest is bound exactly when a lexicon entry decided a join. -/
theorem ids3_lexicon (r cb ce d d' rd : Nat) (fs : List PField) (ps : List PProv) :
    enc3 r cb ce d fs rd ps = enc3 r cb ce d' fs rd ps ↔ d = d' ∨ lexJoin fs = false := by
  unfold enc3
  cases hl : lexJoin fs <;> simp

/-- The repair map's digest is bound exactly when a field has an inserted space. -/
theorem ids3_repair (r cb ce d rd rd' : Nat) (fs : List PField) (ps : List PProv) :
    enc3 r cb ce d fs rd ps = enc3 r cb ce d fs rd' ps ↔ rd = rd' ∨ repaired ps = false := by
  unfold enc3
  cases hl : repaired ps <;> simp

/-- A record with an insertion: a changed insertion (offset, class, safety, count) or
provenance overflow changes cik-record/3. -/
theorem ids3_insertions {r cb ce d d' rd rd' : Nat} {fs fs' : List PField} {ps ps' : List PProv}
    (hr : repaired ps = true) (h : enc3 r cb ce d fs rd ps = enc3 r cb ce d' fs' rd' ps') : ps = ps' := by
  unfold enc3 at h
  injection h with _ _ _ _ _ _ h7 _ h9
  rw [hr] at h7 h9
  rw [← h7] at h9
  simpa using h9

/-- With digests standing for their encodings (`code` injective: SHA-256 collision
resistance), a witness issued for one cik-record/3 stops qualifying the record when its
encoding changes. -/
theorem ids3_invalidation {e : Edit} {own : Nat} {ids : Ids} {wt : Wit} {x : Expect} {source integ : Nat}
    (code : Rec3 → Nat) (hc : ∀ a b, code a = code b → a = b) (A B : Rec3) (hAB : A ≠ B)
    (hw : wt.record = code A) (hr : ids.record = code B) :
    (qualify3 e own ids (some wt) x source integ).level ≤ 1 := by
  have h2 := invalidation_record (e := e) (own := own) (x := x) (source := source) (ids := ids) (wt := wt)
    (Or.inl (fun he => hAB (hc _ _ (by rw [← hw, ← hr, he]))))
  exact Nat.le_trans (qualify3_le _ _ _ _ _ _ _) h2

theorem join_invalidates {e : Edit} {own : Nat} {ids : Ids} {wt : Wit} {x : Expect} {source integ : Nat}
    (code : Rec3 → Nat) (hc : ∀ a b, code a = code b → a = b) {r cb ce d d' rd rd' : Nat}
    {fs fs' : List PField} {ps ps' : List PProv}
    (hf : fs ≠ fs') (hw : wt.record = code (enc3 r cb ce d fs rd ps))
    (hr : ids.record = code (enc3 r cb ce d' fs' rd' ps')) :
    (qualify3 e own ids (some wt) x source integ).level ≤ 1 :=
  ids3_invalidation code hc _ _ (fun h => hf (ids3_joins h)) hw hr

theorem lexicon_invalidates {e : Edit} {own : Nat} {ids : Ids} {wt : Wit} {x : Expect} {source integ : Nat}
    (code : Rec3 → Nat) (hc : ∀ a b, code a = code b → a = b) {r cb ce d d' rd : Nat} {fs : List PField}
    {ps : List PProv} (hl : lexJoin fs = true) (hd : d ≠ d') (hw : wt.record = code (enc3 r cb ce d fs rd ps))
    (hr : ids.record = code (enc3 r cb ce d' fs rd ps)) :
    (qualify3 e own ids (some wt) x source integ).level ≤ 1 :=
  ids3_invalidation code hc _ _ (fun h => by
    rcases (ids3_lexicon r cb ce d d' rd fs ps).mp h with h | h
    · exact hd h
    · rw [hl] at h; simp at h) hw hr

/-- A new repair map invalidates the witness of every record with an insertion. -/
theorem repair_invalidates {e : Edit} {own : Nat} {ids : Ids} {wt : Wit} {x : Expect} {source integ : Nat}
    (code : Rec3 → Nat) (hc : ∀ a b, code a = code b → a = b) {r cb ce d rd rd' : Nat} {fs : List PField}
    {ps : List PProv} (hp : repaired ps = true) (hd : rd ≠ rd') (hw : wt.record = code (enc3 r cb ce d fs rd ps))
    (hr : ids.record = code (enc3 r cb ce d fs rd' ps)) :
    (qualify3 e own ids (some wt) x source integ).level ≤ 1 :=
  ids3_invalidation code hc _ _ (fun h => by
    rcases (ids3_repair r cb ce d rd rd' fs ps).mp h with h | h
    · exact hd h
    · rw [hp] at h; simp at h) hw hr

/-- A record no lexicon entry decided keeps its identity under a new lexicon; a record with
no insertion keeps it under a new repair map. -/
theorem lexicon_irrelevant (r cb ce d d' rd : Nat) (fs : List PField) (ps : List PProv) (hl : lexJoin fs = false) :
    enc3 r cb ce d fs rd ps = enc3 r cb ce d' fs rd ps := (ids3_lexicon r cb ce d d' rd fs ps).mpr (Or.inr hl)

theorem repair_irrelevant (r cb ce d rd rd' : Nat) (fs : List PField) (ps : List PProv) (hp : repaired ps = false) :
    enc3 r cb ce d fs rd ps = enc3 r cb ce d fs rd' ps := (ids3_repair r cb ce d rd rd' fs ps).mpr (Or.inr hp)

/-! ## F5, closure (cik_q_close) -/

theorem countP_le {p q : Nat → Bool} : ∀ {l : List Nat}, (∀ x ∈ l, q x = true → p x = true) →
    l.countP q ≤ l.countP p
  | [], _ => Nat.le_refl _
  | a :: l, h => by
    have ih := countP_le (l := l) (fun x hx => h x (List.mem_cons_of_mem _ hx))
    rw [List.countP_cons, List.countP_cons]
    have ha := h a (List.mem_cons_self ..)
    cases hq : q a <;> cases hp : p a <;> simp_all <;> omega

theorem countP_eq_sub {p q : Nat → Bool} : ∀ {l : List Nat}, (∀ x ∈ l, q x = true → p x = true) →
    l.countP q = l.countP p → ∀ x ∈ l, p x = true → q x = true
  | [], _, _, _, hx, _ => nomatch hx
  | a :: l, h, hc, x, hx, hpx => by
    have hsub : ∀ x ∈ l, q x = true → p x = true := fun x hx => h x (List.mem_cons_of_mem _ hx)
    have hle := countP_le hsub
    rw [List.countP_cons, List.countP_cons] at hc
    have ha := h a (List.mem_cons_self ..)
    have key : l.countP q = l.countP p ∧ (p a = true → q a = true) := by
      cases hq : q a
      · cases hp : p a
        · rw [hq, hp] at hc
          exact ⟨by simpa using hc, fun h => absurd h Bool.false_ne_true⟩
        · rw [hq, hp] at hc
          simp only [Bool.false_eq_true, if_false, if_true, Nat.add_zero] at hc
          exact absurd hc (by omega)
      · have hp : p a = true := ha hq
        rw [hq, hp] at hc
        simp only [if_true] at hc
        exact ⟨by omega, fun _ => rfl⟩
    rcases List.mem_cons.mp hx with rfl | hx
    · exact key.2 hpx
    · exact countP_eq_sub hsub key.1 x hx hpx

theorem dependent_length (vs : List Verdict) (inst dep : List Nat) :
    (dependent vs inst dep).length = vs.length :=
  (depInv_fold vs inst dep vs.length (Nat.le_refl _)).length

theorem round_length (inst : List Nat) (dep : Option (List Nat)) (vs : List Verdict) :
    (round inst dep vs).length = vs.length := by
  cases dep with
  | none => exact atomic_length vs inst
  | some d => simp only [round]; rw [dependent_length, atomic_length]

/-- A round only lowers application to identity. -/
theorem round_app {inst : List Nat} {dep : Option (List Nat)} {vs : List Verdict} {j : Nat}
    (hj : j < vs.length) (h : ((round inst dep vs).getD j vz).level = 3) : (vs.getD j vz).level = 3 := by
  have ha : ((atomic vs inst).getD j vz).level = 3 → (vs.getD j vz).level = 3 := by
    intro h3
    rcases atomic_level vs inst hj with e | ⟨e, _⟩
    · rw [← e]; exact h3
    · exact e
  cases dep with
  | none => exact ha h
  | some d =>
    apply ha
    simp only [round] at h
    rcases dependent_level (atomic vs inst) inst d j with e | ⟨e, _⟩
    · rw [← e]; exact h
    · exact e

theorem appCount_round (inst : List Nat) (dep : Option (List Nat)) (vs : List Verdict) :
    appCount (round inst dep vs) ≤ appCount vs := by
  unfold appCount
  rw [round_length]
  apply countP_le
  intro j hj h
  simp only [beq_iff_eq] at h ⊢
  exact round_app (List.mem_range.mp hj) h

/-- A round that leaves the count unchanged leaves every record qualified for application as
it was. -/
theorem stable_same {inst : List Nat} {dep : Option (List Nat)} {vs : List Verdict}
    (hs : appCount (round inst dep vs) = appCount vs) {j : Nat} (hj : j < vs.length) :
    ((round inst dep vs).getD j vz).level = 3 ↔ (vs.getD j vz).level = 3 := by
  refine ⟨round_app hj, fun h => ?_⟩
  unfold appCount at hs
  rw [round_length] at hs
  have := countP_eq_sub (l := List.range vs.length)
    (p := fun j => (vs.getD j vz).level == 3) (q := fun j => ((round inst dep vs).getD j vz).level == 3)
    (fun j hj h => by simp only [beq_iff_eq] at h ⊢; exact round_app (List.mem_range.mp hj) h) hs j
    (List.mem_range.mpr hj) (by simp only [beq_iff_eq]; exact h)
  simpa using this

/-- After a stable round the qualified set is a union of whole instructions, closed under
dependencies on unqualified instructions. -/
theorem stable_closed {inst : List Nat} {dep : Option (List Nat)} {vs : List Verdict}
    (hs : appCount (round inst dep vs) = appCount vs) :
    (∀ i j, i < vs.length → j < vs.length → inst.getD j 0 = inst.getD i 0 →
      ((round inst dep vs).getD i vz).level = 3 → ((round inst dep vs).getD j vz).level = 3) ∧
    (∀ d, dep = some d → ∀ i, i < vs.length → ((round inst dep vs).getD i vz).level = 3 →
      d.getD i 0 < vs.length → ∀ j, j < vs.length → inst.getD j 0 = inst.getD (d.getD i 0) 0 →
      ((round inst dep vs).getD j vz).level = 3) := by
  have hA : ∀ i, i < vs.length → ((round inst dep vs).getD i vz).level = 3 →
      ((atomic vs inst).getD i vz).level = 3 := by
    intro i hi h
    cases dep with
    | none => exact h
    | some d =>
      simp only [round] at h
      rcases dependent_level (atomic vs inst) inst d i with e | ⟨e, _⟩
      · rw [← e]; exact h
      · exact e
  refine ⟨fun i j hi hj hs' h => ?_, fun d hd i hi h hdi j hj hs' => ?_⟩
  · have := (atomic_app_iff vs inst hi).mp (hA i hi h) j hj hs'
    exact (stable_same hs hj).mpr this
  · subst hd
    have hl : (atomic vs inst).length = vs.length := atomic_length vs inst
    have h1 := dependent_sound (atomic vs inst) inst d (by rw [hl]; exact hi) h (by rw [hl]; exact hdi) j
      (by rw [hl]; exact hj) hs'
    have h2 : (vs.getD j vz).level = 3 := by
      rcases atomic_level vs inst hj with e | ⟨e, _⟩
      · rw [← e]; exact h1
      · exact e
    exact (stable_same hs hj).mpr h2

theorem appCount_le_length (vs : List Verdict) : appCount vs ≤ vs.length := by
  unfold appCount
  have := List.countP_le_length (p := fun i => (vs.getD i vz).level == 3) (l := List.range vs.length)
  simpa using this

/-- Every non-final round lowers the count, so the rounds end in a stable one. -/
theorem closeGo_stable (inst : List Nat) (dep : Option (List Nat)) : ∀ (k : Nat) (vs : List Verdict),
    appCount vs < k → ∃ P : List Verdict, P.length = vs.length ∧ closeGo inst dep k vs = round inst dep P ∧
      appCount (round inst dep P) = appCount P
  | 0, _, h => absurd h (Nat.not_lt_zero _)
  | k + 1, vs, h => by
    simp only [closeGo]
    split
    · rename_i he
      exact ⟨vs, rfl, rfl, by simpa using he⟩
    · rename_i he
      have hle := appCount_round inst dep vs
      have hne : appCount (round inst dep vs) ≠ appCount vs := by simpa using he
      obtain ⟨P, hP, hc, hs⟩ := closeGo_stable inst dep k (round inst dep vs) (by omega)
      exact ⟨P, by rw [hP, round_length], hc, hs⟩

/-- After cik_q_close the records qualified for application are a union of whole
instructions, and no record qualified for application depends on an instruction with a record
that is not. -/
theorem close_closed (vs : List Verdict) (inst : List Nat) (dep : Option (List Nat)) :
    (closeQ vs inst dep).length = vs.length ∧
    (∀ i j, i < vs.length → j < vs.length → inst.getD j 0 = inst.getD i 0 →
      ((closeQ vs inst dep).getD i vz).level = 3 → ((closeQ vs inst dep).getD j vz).level = 3) ∧
    (∀ d, dep = some d → ∀ i, i < vs.length → ((closeQ vs inst dep).getD i vz).level = 3 →
      d.getD i 0 < vs.length → ∀ j, j < vs.length → inst.getD j 0 = inst.getD (d.getD i 0) 0 →
      ((closeQ vs inst dep).getD j vz).level = 3) := by
  obtain ⟨P, hP, hc, hs⟩ := closeGo_stable inst dep (vs.length + 1) vs
    (Nat.lt_succ_of_le (appCount_le_length vs))
  unfold closeQ
  rw [hc]
  obtain ⟨h1, h2⟩ := stable_closed hs
  refine ⟨by rw [round_length, hP], fun i j hi hj => h1 i j (by omega) (by omega),
    fun d hd i hi h hdi j hj => h2 d hd i (by omega) h (by omega) j (by omega)⟩

/-- Closure never raises a level: a record qualified for application after it was before. -/
theorem close_app (inst : List Nat) (dep : Option (List Nat)) : ∀ (k : Nat) (vs : List Verdict) (j : Nat),
    j < vs.length → ((closeGo inst dep k vs).getD j vz).level = 3 → (vs.getD j vz).level = 3
  | 0, _, _, _, h => h
  | k + 1, vs, j, hj, h => by
    simp only [closeGo] at h
    split at h
    · exact round_app hj h
    · exact round_app hj (close_app inst dep k _ j (by rw [round_length]; exact hj) h)

/-- One round is not enough: a chain of four instructions, the last record structural (the
C's row in `closeTable`); the single dependency pass leaves the first two qualified, closure
holds the whole chain. -/
theorem witness_close :
    (dependent (atomic [⟨3, 0, 0⟩, ⟨3, 0, 0⟩, ⟨3, 0, 0⟩, ⟨1, 1, 2 ^ 19 + 1⟩] [0, 1, 2, 3]) [0, 1, 2, 3]
      [1, 2, 3, 4294967295]).map (·.level) = [3, 3, 2, 1] ∧
    (closeQ [⟨3, 0, 0⟩, ⟨3, 0, 0⟩, ⟨3, 0, 0⟩, ⟨1, 1, 2 ^ 19 + 1⟩] [0, 1, 2, 3]
      (some [1, 2, 3, 4294967295])).map (·.level) = [2, 2, 2, 1] := by
  decide

/-! ## Witnesses (decide, no axioms) -/

/-- One instruction expanded into three kernel groups (records 0, 1 and 3 share a carrier),
and an unrelated one: a refused record holds its siblings in the other groups at identity,
itself refused; the other instruction qualifies whole. -/
theorem witness_groups :
    instructions [(10, 50), (10, 50), (60, 70), (10, 50)] = [0, 0, 2, 0] ∧
    (atomic [⟨3, 0, 0⟩, ⟨0, 0, 2 ^ 19⟩, ⟨3, 0, 0⟩, ⟨3, 0, 0⟩] [0, 0, 2, 0]).map (·.level) = [2, 0, 3, 2] ∧
    (atomic [⟨3, 0, 0⟩, ⟨0, 0, 2 ^ 19⟩, ⟨3, 0, 0⟩, ⟨3, 0, 0⟩] [0, 0, 2, 0]).getD 1 vz = ⟨0, 0, 2 ^ 19⟩ := by
  decide

/-- Duplicated records of one instruction qualify together; two records below application
hold each other. -/
theorem witness_duplicates :
    (atomic [⟨3, 0, 0⟩, ⟨3, 0, 0⟩] [0, 0]).map (·.level) = [3, 3] ∧
    atomic [⟨2, 2 ^ 19, 2 ^ 19⟩, ⟨1, 1, 1⟩] [0, 0] =
      [⟨2, 2 ^ 19 + 2 ^ 23, 2 ^ 19 + 2 ^ 23⟩, ⟨1, 1, 1 + 2 ^ 23⟩] := by
  decide

/-- A missing obligation (an instruction whose obligation has no record target: a zero-output
instruction), a surplus target, normalisation ambiguity (a field of class 2) and the
operation reading's disagreement each hold a record qualified under policy 2 at identity;
the instruction bit from a caller is ignored. -/
theorem witness_integrity :
    (qualify3 exEdit 7 exIds (some exWit) exExp 0 0).level = 3 ∧
    (qualify3 exEdit 7 exIds (some exWit) exExp 0 (integrityOf [0, 0, 0, 0] [0, 0, 0, 0] 0 1)).level = 2 ∧
    (qualify3 exEdit 7 exIds (some exWit) exExp 0 (integrityOf [0, 0, 0, 0] [0, 0, 0, 0] 0 2)).level = 2 ∧
    (qualify3 exEdit 7 exIds (some exWit) exExp 0 (integrityOf [0, 2, 0, 0] [0, 0, 0, 0] 0 0)).level = 2 ∧
    (qualify3 exEdit 7 exIds (some exWit) exExp 0 (integrityOf [0, 0, 0, 0] [0, 1, 0, 0] 0 0)).level = 2 ∧
    (qualify3 exEdit 7 exIds (some exWit) exExp 0 (integrityOf [0, 0, 0, 0] [0, 0, 0, 0] 4 0)).level = 2 ∧
    (qualify3 exEdit 7 exIds (some exWit) exExp 0 (2 ^ 23)).level = 3 := by
  decide

end CikQualify
