/-
The no-broadening invariant (A2c): an accepted operation never acts on a
broader legislative unit than the source designates. The reference semantics
is ScopeDefs.lean; the production C (src/verify/scope.c) agrees with it on
every row of ScopeData.lean (`decide`) and on 100,000 random cases
(ScopeRun.lean).

* Theorems, for every set of paths and every target:
  - `sound`: a confirmed target is named by an exact path;
  - `no_broadening`: a target named by a path has a unit at every level the
    path designates, inside the designated range: it never stops above the
    designation (the "3. § 48a. pontja" read as § 3 class);
  - `no_narrowing`: from the path's first level down, the target has no
    level the path does not designate: it never goes below the designation;
  - `inexact_never_confirms`: if every path naming the target is inexact (the
    designation goes on in a form the grammar does not hold), the target is
    never confirmed: unsupported fine-grained designators never degrade into
    accepted operations on their parent units;
  - `confirmed_exact`: the three together.
* Non-vacuity: concrete witnesses reach every result, and counterexamples
  show a parent (§ 2 for "§ 2 (1)"), a sibling, an inexact path ("3. § 48a.
  pontja") and a title are never confirmed.
* Out of scope (separate obligations): that the verifier's chain reads the
  source correctly, and that its exactness flag is set wherever the
  designation goes on (tools/verify_mutants.py, the C5 controls, the audits).
-/
import ScopeData
set_option maxRecDepth 100000
set_option maxHeartbeats 4000000
namespace CikScope

theorem exactTable : exactRows.all check = true := by decide
theorem inexactTable : inexactRows.all check = true := by decide
theorem pairTable : pairRows.all check = true := by decide
theorem titleTable : titleRows.all check = true := by decide
theorem coverage :
    exactRows.length = 1134 ∧ inexactRows.length = 648 ∧ pairRows.length = 450 ∧
      titleRows.length = 378 := by decide

/-! General theorems -/

theorem sound (ps : List (Path × Bool)) (t : Target) (h : scope ps t = 1) :
    ∃ pe ∈ ps, pe.2 = true ∧ names pe.1 t = true := by
  unfold scope at h
  split at h
  · rename_i hany
    obtain ⟨pe, hm, hp⟩ := List.any_eq_true.mp hany
    simp only [Bool.and_eq_true] at hp
    exact ⟨pe, hm, hp.1, hp.2⟩
  · split at h <;> simp at h

theorem inexact_never_confirms (ps : List (Path × Bool)) (t : Target)
    (h : ∀ pe ∈ ps, names pe.1 t = true → pe.2 = false) : scope ps t ≠ 1 := by
  intro hs
  obtain ⟨pe, hm, he, hn⟩ := sound ps t hs
  have := h pe hm hn
  rw [this] at he
  exact Bool.noConfusion he

theorem levelOk_of_names (p : Path) (t : Target) (h : names p t = true) :
    ∃ s0 rest, p.steps = s0 :: rest ∧ ∀ l, l < 4 → levelOk p t s0.level l = true := by
  unfold names at h
  split at h
  · simp at h
  · rename_i s0 rest hst
    refine ⟨s0, rest, hst, ?_⟩
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at h
    have hall := List.all_eq_true.mp h.2
    intro l hl
    have hm : l ∈ [0, 1, 2, 3] := by
      match l, hl with
      | 0, _ => simp
      | 1, _ => simp
      | 2, _ => simp
      | 3, _ => simp
    exact hall l hm

theorem no_broadening (p : Path) (t : Target) (h : names p t = true) (l : Nat) (hl : l < 4)
    (s : Step) (hs : atL p l = some s) :
    ∃ k key, tAt t l = some (k, key) ∧ stepHas s k key = true := by
  obtain ⟨s0, _, _, hok⟩ := levelOk_of_names p t h
  have h1 := hok l hl
  unfold levelOk at h1
  rw [hs] at h1
  cases ht : tAt t l with
  | none => rw [ht] at h1; simp at h1
  | some kk =>
    rw [ht] at h1
    obtain ⟨k, key⟩ := kk
    exact ⟨k, key, rfl, h1⟩

theorem no_narrowing (p : Path) (t : Target) (h : names p t = true) (s0 : Step)
    (rest : List Step) (hst : p.steps = s0 :: rest) (l : Nat) (hl : l < 4)
    (hge : s0.level ≤ l) (ht : (tAt t l).isSome = true) : (atL p l).isSome = true := by
  obtain ⟨s1, _, hst', hok⟩ := levelOk_of_names p t h
  rw [hst] at hst'
  injection hst' with hs1
  subst hs1
  have h1 := hok l hl
  unfold levelOk at h1
  cases ha : atL p l with
  | some _ => rfl
  | none =>
    rw [ha] at h1
    cases htl : tAt t l with
    | none => rw [htl] at ht; simp at ht
    | some kk =>
      rw [htl] at h1
      simp at h1
      omega

theorem confirmed_exact (ps : List (Path × Bool)) (t : Target) (h : scope ps t = 1) :
    ∃ pe ∈ ps, pe.2 = true ∧ names pe.1 t = true ∧
      (∀ l, l < 4 → ∀ s, atL pe.1 l = some s →
        ∃ k key, tAt t l = some (k, key) ∧ stepHas s k key = true) ∧
      (∀ s0 rest, pe.1.steps = s0 :: rest → ∀ l, l < 4 → s0.level ≤ l →
        (tAt t l).isSome = true → (atL pe.1 l).isSome = true) := by
  obtain ⟨pe, hm, he, hn⟩ := sound ps t h
  exact ⟨pe, hm, he, hn, fun l hl s hs => no_broadening pe.1 t hn l hl s hs,
    fun s0 rest hst l hl hge ht => no_narrowing pe.1 t hn s0 rest hst l hl hge ht⟩

/-! Witnesses and counterexamples (sections kind 5, paragraphs 8, points 9) -/

def sec (n : Nat) : Step := ⟨0, 5, n, n⟩
def par (n : Nat) : Step := ⟨1, 8, n, n⟩
def pt (n : Nat) : Step := ⟨2, 9, n, n⟩
def tgt (s p q : Option Nat) : Target :=
  [s.map (5, ·), p.map (8, ·), q.map (9, ·), none]

/-- "a 2. § (1) bekezdésében": § 2 (1) confirmed. -/
theorem witness_exact : scope [(⟨[sec 2, par 1], false⟩, true)] (tgt (some 2) (some 1) none) = 1 := by
  decide
/-- "a 2. § (1)–(2) bekezdésében": § 2 (2) is one unit of the range. -/
theorem witness_range : scope [(⟨[sec 2, ⟨1, 8, 1, 2⟩], false⟩, true)] (tgt (some 2) (some 2) none) = 1 := by
  decide
/-- "3. § 48a. pontja": the chain reads § 3 and the designation goes on: § 3 is unread. -/
theorem counter_inexact_parent : scope [(⟨[sec 3], false⟩, false)] (tgt (some 3) none none) = 0 := by
  decide
/-- "2. § (1) bekezdés": § 2, the parent, is contradicted. -/
theorem counter_parent : scope [(⟨[sec 2, par 1], false⟩, true)] (tgt (some 2) none none) = 2 := by
  decide
/-- "2. § (1) bekezdés": § 2 (1) a), a unit below the designation, is contradicted. -/
theorem counter_child : scope [(⟨[sec 2, par 1], false⟩, true)] (tgt (some 2) (some 1) (some 1)) = 2 := by
  decide
/-- "2. § (1) bekezdés": its sibling § 2 (2) is contradicted. -/
theorem counter_sibling : scope [(⟨[sec 2, par 1], false⟩, true)] (tgt (some 2) (some 2) none) = 2 := by
  decide
/-- A unit named by its title is never confirmed. -/
theorem counter_title : scope [(⟨[sec 2], true⟩, true)] (tgt (some 2) none none) = 2 := by
  decide
/-- An exact path for one unit confirms it even beside an inexact one. -/
theorem witness_mixed : scope [(⟨[sec 2, par 2], false⟩, false), (⟨[sec 2, par 1], false⟩, true)]
    (tgt (some 2) (some 1) none) = 1 := by
  decide

end CikScope
