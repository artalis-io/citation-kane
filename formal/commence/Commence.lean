/-
Commencement by typed selectors (docs/design/a2c-evidence.md § 3): the
reference semantics, written before the production C resolver
(src/verify), which is tested against it.

* Model. A carrier's location is its containers (kind, label) and its unit
  path (level, kind, label); labels are order keys. A commencement clause
  has selectors (the whole instrument, a unit path whose steps may be
  ranges, a range of containers), a time (a date, an event, or unread), the
  clauses it excepts, and two refusal flags (an exception it cannot read; a
  partial dating of a unit's content). `resolve` gives the carrier's time
  and the clause it comes from, or a refusal with its reason.
* The applicable clause: of the clauses that cover the carrier and do not
  except it, the most specific (whole 0, container 1, a path 2 + its
  length). Refusal is mandatory when no clause covers it, when two clauses
  of that specificity give different times, when the time is an event or
  unread, when a covering clause declares an exception it cannot read, when
  the applicable clause dates only part of a content, and when a clause
  names a unit strictly inside the carrier (the carrier commences in parts).
* Theorems (general, for every clause set and location):
  - `sound`: an accepted time is the date of a clause with a selector that
    covers the carrier;
  - `isolation`: a path selector whose step differs from the carrier's at
    the same position never covers it (siblings never inherit), and so
    `isolated_never_applies`: such a clause never dates the carrier;
  - `exception_sound`: the applicable clause never excepts the carrier;
  - `unique`: every other covering clause of the same specificity gives
    the same date;
  - `frame`: adding a clause that neither covers the carrier nor names a
    unit inside it changes nothing;
  - `invalidation`: adding a covering clause at least as specific, with
    another time, never leaves the old date accepted;
  - non-vacuity: concrete clause sets reach every result, and witnesses of
    non-monotonicity (`nonmono_conflict`, `nonmono_exception`).
-/
namespace CikCommence

/-- A unit of the carrier's path: level (0 section or annex, 1 paragraph,
2 point, 3 subpoint), kind, label key. -/
structure Step where
  level : Nat
  kind : Nat
  label : Nat
deriving DecidableEq, Repr

structure Loc where
  containers : List (Nat × Nat)
  units : List Step
deriving DecidableEq, Repr

/-- A selector step: a label, or a range of labels lo..hi. -/
structure SelStep where
  level : Nat
  kind : Nat
  lo : Nat
  hi : Nat
deriving DecidableEq, Repr

inductive Sel where
  | whole
  | units (path : List SelStep)
  | container (kind lo hi : Nat)
deriving DecidableEq, Repr

def stepIn (s : SelStep) (u : Step) : Bool :=
  s.level == u.level && s.kind == u.kind && decide (s.lo ≤ u.label) && decide (u.label ≤ s.hi)

/-- The selector's path is a prefix of the unit path, step by step. -/
def prefixCovers : List SelStep → List Step → Bool
  | [], _ => true
  | _ :: _, [] => false
  | s :: ss, u :: us => stepIn s u && prefixCovers ss us

def covers : Sel → Loc → Bool
  | .whole, _ => true
  | .units p, x => !p.isEmpty && prefixCovers p x.units
  | .container k lo hi, x => x.containers.any (fun c => c.1 == k && decide (lo ≤ c.2) && decide (c.2 ≤ hi))

/-- A path selector naming a unit strictly inside the carrier: the carrier's
path is its proper prefix, exactly. -/
def exactly (s : SelStep) (u : Step) : Bool :=
  s.level == u.level && s.kind == u.kind && s.lo == u.label && s.hi == u.label

def properPrefix : List Step → List SelStep → Bool
  | [], _ :: _ => true
  | [], [] => false
  | _ :: _, [] => false
  | u :: us, s :: ss => exactly s u && properPrefix us ss

def inside : Sel → Loc → Bool
  | .units p, x => !x.units.isEmpty && properPrefix x.units p
  | _, _ => false

def spec : Sel → Nat
  | .whole => 0
  | .container .. => 1
  | .units p => 2 + p.length

inductive Time where
  | date (d : Nat)
  | event
  | unread
deriving DecidableEq, Repr

structure Clause where
  sels : List Sel
  time : Time
  excepts : List Nat
  exceptUnread : Bool
  partialDate : Bool
deriving DecidableEq, Repr

inductive Reason where
  | noneCovers | ambiguous | event | unread | exceptionUnread | partialDate | split
deriving DecidableEq, Repr

inductive Result where
  | time (d : Nat) (clause : Nat)
  | refuse (r : Reason)
deriving DecidableEq, Repr

/-- The specificity at which a clause covers x: the best covering selector's,
or none. -/
def coverSpec (c : Clause) (x : Loc) : Option Nat :=
  (c.sels.filter (fun s => covers s x)).foldl (fun acc s => some (max (acc.getD 0) (spec s))) none

def coversAny (c : Clause) (x : Loc) : Bool := (coverSpec c x).isSome

/-- Clause i excepts x: one of the clauses it excepts covers x. -/
def excepted (cs : List Clause) (c : Clause) (x : Loc) : Bool :=
  c.excepts.any (fun j => match cs[j]? with
    | some e => coversAny e x
    | none => false)

def candidates (cs : List Clause) (x : Loc) : List Nat :=
  (List.range cs.length).filter (fun i => match cs[i]? with
    | some c => coversAny c x && !excepted cs c x
    | none => false)

def specOf (cs : List Clause) (x : Loc) (i : Nat) : Nat :=
  match cs[i]? with
  | some c => (coverSpec c x).getD 0
  | none => 0

def best (cs : List Clause) (x : Loc) (cand : List Nat) : Nat :=
  cand.foldl (fun m i => max m (specOf cs x i)) 0

def timeOf (cs : List Clause) (i : Nat) : Time :=
  match cs[i]? with
  | some c => c.time
  | none => .unread

def flagOf (cs : List Clause) (i : Nat) (f : Clause → Bool) : Bool :=
  match cs[i]? with
  | some c => f c
  | none => false

def resolve (cs : List Clause) (x : Loc) : Result :=
  if cs.any (fun c => c.sels.any (fun s => inside s x)) then .refuse .split
  else
    let cand := candidates cs x
    match cand with
    | [] => .refuse .noneCovers
    | _ :: _ =>
      if cand.any (fun i => flagOf cs i (·.exceptUnread)) then .refuse .exceptionUnread
      else
        let m := best cs x cand
        let top := cand.filter (fun i => specOf cs x i == m)
        match top with
        | [] => .refuse .noneCovers
        | i :: _ =>
          if !(top.all (fun j => timeOf cs j == timeOf cs i)) then .refuse .ambiguous
          else if flagOf cs i (·.partialDate) then .refuse .partialDate
          else match timeOf cs i with
            | .date d => .time d i
            | .event => .refuse .event
            | .unread => .refuse .unread

/-! Theorems -/

theorem coverSpec_some_mem (c : Clause) (x : Loc) (n : Nat) (h : coverSpec c x = some n) :
    ∃ s ∈ c.sels, covers s x = true := by
  unfold coverSpec at h
  generalize hl : c.sels.filter (fun s => covers s x) = l at h
  cases l with
  | nil => simp at h
  | cons s _ =>
    have : s ∈ c.sels.filter (fun s => covers s x) := by rw [hl]; simp
    rw [List.mem_filter] at this
    exact ⟨s, this.1, this.2⟩

/-- How `resolve` reaches a time: the applicable clause is a candidate of
the best specificity whose time is that date, and every candidate of that
specificity has the same time. -/
theorem resolve_time (cs : List Clause) (x : Loc) (d i : Nat) (h : resolve cs x = .time d i) :
    i ∈ candidates cs x ∧ timeOf cs i = .date d ∧
      specOf cs x i = best cs x (candidates cs x) ∧
      ∀ j ∈ candidates cs x, specOf cs x j = best cs x (candidates cs x) → timeOf cs j = .date d := by
  unfold resolve at h
  split at h
  · cases h
  · generalize hc : candidates cs x = cand at h
    cases cand with
    | nil => cases h
    | cons c0 rest =>
      simp only at h
      split at h
      · cases h
      · generalize hm : best cs x (c0 :: rest) = m at h
        generalize ht : (c0 :: rest).filter (fun i => specOf cs x i == m) = top at h
        cases top with
        | nil => cases h
        | cons i0 more =>
          simp only at h
          split at h
          · cases h
          · rename_i hall
            split at h
            · cases h
            · generalize htm : timeOf cs i0 = tm at h
              cases tm with
              | event => cases h
              | unread => cases h
              | date d0 =>
                simp only [Result.time.injEq] at h
                obtain ⟨rfl, rfl⟩ := h
                have hi0 : i0 ∈ (c0 :: rest).filter (fun i => specOf cs x i == m) := by
                  rw [ht]; simp
                rw [List.mem_filter] at hi0
                simp only [Bool.not_eq_true', Bool.not_eq_false] at hall
                refine ⟨hi0.1, htm, ?_, ?_⟩
                · simpa using hi0.2
                · intro j hj hjs
                  have hjt : j ∈ (c0 :: rest).filter (fun i => specOf cs x i == m) := by
                    rw [List.mem_filter]; exact ⟨hj, by simpa using hjs⟩
                  rw [ht] at hjt
                  have := List.all_eq_true.mp hall j hjt
                  rw [← htm]; simpa using this

theorem mem_candidates (cs : List Clause) (x : Loc) (i : Nat) (h : i ∈ candidates cs x) :
    ∃ c, cs[i]? = some c ∧ coversAny c x = true ∧ excepted cs c x = false := by
  unfold candidates at h
  rw [List.mem_filter] at h
  obtain ⟨_, h2⟩ := h
  cases hc : cs[i]? with
  | none => rw [hc] at h2; cases h2
  | some c =>
    rw [hc] at h2
    simp only [Bool.and_eq_true, Bool.not_eq_true'] at h2
    exact ⟨c, rfl, h2.1, h2.2⟩

/-- Soundness: an accepted time is the date of a clause one of whose
selectors covers the carrier. -/
theorem sound (cs : List Clause) (x : Loc) (d i : Nat) (h : resolve cs x = .time d i) :
    ∃ c, cs[i]? = some c ∧ c.time = .date d ∧ ∃ s ∈ c.sels, covers s x = true := by
  obtain ⟨hm, ht, _, _⟩ := resolve_time cs x d i h
  obtain ⟨c, hc, hcov, _⟩ := mem_candidates cs x i hm
  refine ⟨c, hc, ?_, ?_⟩
  · unfold timeOf at ht; rw [hc] at ht; exact ht
  · unfold coversAny at hcov
    cases hs : coverSpec c x with
    | none => rw [hs] at hcov; cases hcov
    | some n => exact coverSpec_some_mem c x n hs

/-- Exception soundness: the applicable clause never excepts the carrier. -/
theorem exception_sound (cs : List Clause) (x : Loc) (d i : Nat) (h : resolve cs x = .time d i) :
    ∃ c, cs[i]? = some c ∧ excepted cs c x = false := by
  obtain ⟨hm, _, _, _⟩ := resolve_time cs x d i h
  obtain ⟨c, hc, _, he⟩ := mem_candidates cs x i hm
  exact ⟨c, hc, he⟩

/-- Uniqueness: every candidate of the applicable specificity gives the same
date. -/
theorem unique (cs : List Clause) (x : Loc) (d i j : Nat) (h : resolve cs x = .time d i)
    (hj : j ∈ candidates cs x) (hs : specOf cs x j = specOf cs x i) : timeOf cs j = .date d := by
  obtain ⟨_, _, hbest, hall⟩ := resolve_time cs x d i h
  exact hall j hj (hs.trans hbest)

/-- Isolation: a path selector whose step differs from the carrier's at the
same position never covers it. "A 92. § c) pontja" never covers § 92 a). -/
theorem isolation (p : List SelStep) (s : SelStep) (xs : List Step) (u : Step) (r : List Step)
    (hlen : p.length = xs.length) (hs : stepIn s u = false) :
    prefixCovers (p ++ [s]) (xs ++ u :: r) = false := by
  induction p generalizing xs with
  | nil =>
    cases xs with
    | nil => simp [prefixCovers, hs]
    | cons _ _ => simp at hlen
  | cons a p ih =>
    cases xs with
    | nil => simp at hlen
    | cons b xs =>
      simp only [List.cons_append, prefixCovers]
      rw [ih xs (by simpa using hlen)]
      simp

/-- A clause whose every selector is a path disjoint from the carrier at some
position never dates it. -/
theorem isolated_never_applies (cs : List Clause) (x : Loc) (d i : Nat) (c : Clause)
    (hc : cs[i]? = some c) (hiso : ∀ s ∈ c.sels, covers s x = false) :
    resolve cs x ≠ .time d i := by
  intro h
  obtain ⟨c', hc', _, s, hs, hcov⟩ := sound cs x d i h
  rw [hc] at hc'
  cases hc'
  rw [hiso s hs] at hcov
  cases hcov


/-! Frame: an unrelated clause changes nothing -/

theorem get_snoc_lt (cs : List Clause) (d : Clause) (j : Nat) (h : j < cs.length) :
    (cs ++ [d])[j]? = cs[j]? := List.getElem?_append_left h

theorem get_snoc_eq (cs : List Clause) (d : Clause) : (cs ++ [d])[cs.length]? = some d := by
  simp

theorem get_snoc_gt (cs : List Clause) (d : Clause) (j : Nat) (h : cs.length < j) :
    (cs ++ [d])[j]? = none ∧ cs[j]? = none := by
  constructor
  · apply List.getElem?_eq_none; simp; omega
  · apply List.getElem?_eq_none; omega

theorem excepted_snoc (cs : List Clause) (d c : Clause) (x : Loc) (hd : coversAny d x = false) :
    excepted (cs ++ [d]) c x = excepted cs c x := by
  unfold excepted
  congr 1
  funext j
  by_cases h1 : j < cs.length
  · rw [get_snoc_lt cs d j h1]
  · by_cases h2 : j = cs.length
    · subst h2; rw [get_snoc_eq]; simp [List.getElem?_eq_none, hd]
    · obtain ⟨a, b⟩ := get_snoc_gt cs d j (by omega)
      rw [a, b]

theorem candidates_snoc (cs : List Clause) (d : Clause) (x : Loc) (hd : coversAny d x = false) :
    candidates (cs ++ [d]) x = candidates cs x := by
  unfold candidates
  rw [List.length_append, List.length_singleton, List.range_succ, List.filter_append]
  have hlast : List.filter (fun i => match (cs ++ [d])[i]? with
      | some c => coversAny c x && !excepted (cs ++ [d]) c x
      | none => false) [cs.length] = [] := by
    simp [hd]
  rw [hlast, List.append_nil]
  apply List.filter_congr
  intro i hi
  rw [List.mem_range] at hi
  rw [get_snoc_lt cs d i hi]
  cases cs[i]? with
  | none => rfl
  | some c => simp only [excepted_snoc cs d c x hd]

theorem any_congr_mem {α} (l : List α) (f g : α → Bool) (h : ∀ a ∈ l, f a = g a) : l.any f = l.any g := by
  induction l with
  | nil => rfl
  | cons y ys ih =>
    simp only [List.any_cons]
    rw [h y (by simp), ih (fun a ha => h a (by simp [ha]))]

theorem all_congr_mem {α} (l : List α) (f g : α → Bool) (h : ∀ a ∈ l, f a = g a) : l.all f = l.all g := by
  induction l with
  | nil => rfl
  | cons y ys ih =>
    simp only [List.all_cons]
    rw [h y (by simp), ih (fun a ha => h a (by simp [ha]))]

theorem cand_lt (cs : List Clause) (x : Loc) (i : Nat) (h : i ∈ candidates cs x) : i < cs.length := by
  unfold candidates at h
  rw [List.mem_filter, List.mem_range] at h
  exact h.1

theorem foldl_congr_mem (l : List Nat) (f g : Nat → Nat) (a : Nat) (h : ∀ i ∈ l, f i = g i) :
    l.foldl (fun m i => max m (f i)) a = l.foldl (fun m i => max m (g i)) a := by
  induction l generalizing a with
  | nil => rfl
  | cons y ys ih =>
    simp only [List.foldl]
    rw [h y (by simp)]
    exact ih _ (fun i hi => h i (by simp [hi]))

/-- Frame: a clause that neither covers the carrier nor names a unit inside
it changes nothing. -/
theorem frame (cs : List Clause) (d : Clause) (x : Loc) (hd : coversAny d x = false)
    (hin : d.sels.any (fun s => inside s x) = false) :
    resolve (cs ++ [d]) x = resolve cs x := by
  have hl : ∀ i, i < cs.length → (cs ++ [d])[i]? = cs[i]? := fun i h => get_snoc_lt cs d i h
  have hspec : ∀ i ∈ candidates cs x, specOf (cs ++ [d]) x i = specOf cs x i := by
    intro i hi; unfold specOf; rw [hl i (cand_lt cs x i hi)]
  have htime : ∀ i ∈ candidates cs x, timeOf (cs ++ [d]) i = timeOf cs i := by
    intro i hi; unfold timeOf; rw [hl i (cand_lt cs x i hi)]
  have hflag : ∀ i ∈ candidates cs x, ∀ f, flagOf (cs ++ [d]) i f = flagOf cs i f := by
    intro i hi f; unfold flagOf; rw [hl i (cand_lt cs x i hi)]
  have hbest : best (cs ++ [d]) x (candidates cs x) = best cs x (candidates cs x) := by
    unfold best; exact foldl_congr_mem _ _ _ 0 hspec
  unfold resolve
  rw [List.any_append, candidates_snoc cs d x hd]
  simp only [List.any_cons, List.any_nil, hin, Bool.or_false]
  split
  · rfl
  · generalize hc : candidates cs x = cand at hspec htime hflag hbest
    cases cand with
    | nil => rfl
    | cons c0 rest =>
      simp only
      rw [any_congr_mem _ _ _ (fun i hi => hflag i hi _)]
      split
      · rfl
      · rw [hbest]
        have hfilt : (c0 :: rest).filter (fun i => specOf (cs ++ [d]) x i == best cs x (c0 :: rest)) =
            (c0 :: rest).filter (fun i => specOf cs x i == best cs x (c0 :: rest)) :=
          List.filter_congr (fun i hi => by rw [hspec i hi])
        rw [hfilt]
        generalize ht : (c0 :: rest).filter (fun i => specOf cs x i == best cs x (c0 :: rest)) = top
        have hsub : ∀ i ∈ top, i ∈ c0 :: rest := by
          intro i hi; rw [← ht] at hi; exact (List.mem_filter.mp hi).1
        cases top with
        | nil => rfl
        | cons i0 more =>
          simp only
          have hi0 := hsub i0 (by simp)
          rw [all_congr_mem _ _ _ (fun j hj => by rw [htime j (hsub j hj), htime i0 hi0])]
          rw [hflag i0 hi0, htime i0 hi0]


/-! Invalidation: a conflicting clause is never ignored -/

theorem foldl_max_ge_acc (l : List Nat) (f : Nat → Nat) (a : Nat) : a ≤ l.foldl (fun m i => max m (f i)) a := by
  induction l generalizing a with
  | nil => exact Nat.le_refl a
  | cons y ys ih => exact Nat.le_trans (Nat.le_max_left a (f y)) (ih _)

theorem foldl_max_ge (l : List Nat) (f : Nat → Nat) (a j : Nat) (h : j ∈ l) :
    f j ≤ l.foldl (fun m i => max m (f i)) a := by
  induction l generalizing a with
  | nil => cases h
  | cons y ys ih =>
    simp only [List.foldl]
    rcases List.mem_cons.mp h with h | h
    · subst h; exact Nat.le_trans (Nat.le_max_right a (f j)) (foldl_max_ge_acc ys f _)
    · exact ih _ h

theorem foldl_max_le (l : List Nat) (f : Nat → Nat) (a k : Nat) (ha : a ≤ k) (h : ∀ j ∈ l, f j ≤ k) :
    l.foldl (fun m i => max m (f i)) a ≤ k := by
  induction l generalizing a with
  | nil => exact ha
  | cons y ys ih =>
    simp only [List.foldl]
    exact ih _ (Nat.max_le.mpr ⟨ha, h y (by simp)⟩) (fun j hj => h j (by simp [hj]))

theorem excepted_snoc_mono (cs : List Clause) (d c : Clause) (x : Loc)
    (h : excepted cs c x = true) : excepted (cs ++ [d]) c x = true := by
  unfold excepted at *
  rw [List.any_eq_true] at *
  obtain ⟨j, hj, hc⟩ := h
  refine ⟨j, hj, ?_⟩
  by_cases h1 : j < cs.length
  · rw [get_snoc_lt cs d j h1]; exact hc
  · rw [List.getElem?_eq_none (by omega : cs.length ≤ j)] at hc; cases hc

/-- Invalidation: if x's time was t through clause i, a newly read clause that
covers x at least as specifically, is not excepted for x, and gives another
time, leaves no clause dating x at t. -/
theorem invalidation (cs : List Clause) (d : Clause) (x : Loc) (t i k : Nat)
    (h : resolve cs x = .time t i) (hdk : coverSpec d x = some k) (hk : specOf cs x i ≤ k)
    (hde : excepted (cs ++ [d]) d x = false) (hdt : d.time ≠ .date t) :
    ∀ j, resolve (cs ++ [d]) x ≠ .time t j := by
  intro j hj
  obtain ⟨_, _, hbi, _⟩ := resolve_time cs x t i h
  obtain ⟨_, _, _, hall⟩ := resolve_time (cs ++ [d]) x t j hj
  have hn : cs.length ∈ candidates (cs ++ [d]) x := by
    unfold candidates
    rw [List.mem_filter, List.mem_range, get_snoc_eq]
    refine ⟨by simp, ?_⟩
    simp [coversAny, hdk, hde]
  have hspn : specOf (cs ++ [d]) x cs.length = k := by
    unfold specOf; rw [get_snoc_eq]; simp only [hdk]; rfl
  have hle : ∀ j' ∈ candidates (cs ++ [d]) x, specOf (cs ++ [d]) x j' ≤ k := by
    intro j' hj'
    have hlt := cand_lt (cs ++ [d]) x j' hj'
    simp at hlt
    by_cases hjn : j' = cs.length
    · subst hjn; rw [hspn]; exact Nat.le_refl k
    · have hj'lt : j' < cs.length := by omega
      obtain ⟨c, hc, hcov, hex⟩ := mem_candidates (cs ++ [d]) x j' hj'
      rw [get_snoc_lt cs d j' hj'lt] at hc
      have hold : j' ∈ candidates cs x := by
        unfold candidates
        rw [List.mem_filter, List.mem_range, hc]
        refine ⟨hj'lt, ?_⟩
        cases hx : excepted cs c x
        · simp only [hcov, hx, Bool.not_false, Bool.and_self]
        · rw [excepted_snoc_mono cs d c x hx] at hex; cases hex
      have : specOf (cs ++ [d]) x j' = specOf cs x j' := by
        unfold specOf; rw [get_snoc_lt cs d j' hj'lt]
      rw [this]
      exact Nat.le_trans (by unfold best; exact foldl_max_ge _ _ 0 j' hold) (hbi ▸ hk)
  have hbest : best (cs ++ [d]) x (candidates (cs ++ [d]) x) = k := by
    apply Nat.le_antisymm
    · unfold best; exact foldl_max_le _ _ 0 k (Nat.zero_le k) hle
    · rw [← hspn]; unfold best; exact foldl_max_ge _ _ 0 _ hn
  have := hall cs.length hn (hspn.trans hbest.symm)
  unfold timeOf at this
  rw [get_snoc_eq] at this
  exact hdt this

/-! Non-vacuity: concrete clause sets reach every result -/

def sec (n : Nat) : Step := ⟨0, 5, n⟩
def pt (n : Nat) : Step := ⟨2, 9, n⟩
def ssec (n : Nat) : SelStep := ⟨0, 5, n, n⟩
def spt (n : Nat) : SelStep := ⟨2, 9, n, n⟩
def at92 (n : Nat) : Loc := ⟨[], [sec 92, pt n]⟩

/-- The general clause, and § 92 c) on its own date (res-0303). -/
def general : Clause := ⟨[.whole], .date 100, [], false, false⟩
def c92c : Clause := ⟨[.units [ssec 92, spt 3]], .date 200, [], false, false⟩

example : resolve [general, c92c] (at92 3) = .time 200 1 := by decide
example : resolve [general, c92c] (at92 1) = .time 100 0 := by decide   -- § 92 a): isolation
example : resolve [] (at92 1) = .refuse .noneCovers := by decide
example : resolve [general, ⟨[.whole], .date 101, [], false, false⟩] (at92 1) = .refuse .ambiguous := by decide
example : resolve [⟨[.whole], .event, [], false, false⟩] (at92 1) = .refuse .event := by decide
example : resolve [⟨[.whole], .unread, [], false, false⟩] (at92 1) = .refuse .unread := by decide
example : resolve [⟨[.whole], .date 100, [], true, false⟩] (at92 1) = .refuse .exceptionUnread := by decide
example : resolve [⟨[.whole], .date 100, [], false, true⟩] (at92 1) = .refuse .partialDate := by decide
example : resolve [general, c92c] ⟨[], [sec 92]⟩ = .refuse .split := by decide  -- § 92 in parts
/-- An exception: the general clause excepts what clause 1 covers. -/
example : resolve [⟨[.whole], .date 100, [1], false, false⟩, c92c] (at92 3) = .time 200 1 := by decide
/-- A container range ("a 36–46. alcím") covers a carrier in subtitle 40. -/
example : resolve [general, ⟨[.container 4 36 46], .date 300, [], false, false⟩] ⟨[(4, 40)], [sec 7]⟩ =
    .time 300 1 := by decide

/-! Non-monotonicity in the evidence, deliberate (design § 6) -/

/-- A conflicting clause, newly read, invalidates an accepted date. -/
theorem nonmono_conflict :
    resolve [general] (at92 1) = .time 100 0 ∧
      resolve [general, ⟨[.whole], .date 101, [], false, false⟩] (at92 1) = .refuse .ambiguous := by
  decide

/-- An exception, newly read, invalidates the general clause's date: here the
excepting clause cannot be read, and the carrier is refused. -/
theorem nonmono_exception :
    resolve [general] (at92 1) = .time 100 0 ∧
      resolve [⟨[.whole], .date 100, [], true, false⟩] (at92 1) = .refuse .exceptionUnread := by
  decide

/-- Non-vacuity of `frame` and `invalidation`: their hypotheses are met. -/
example : coversAny c92c (at92 1) = false ∧ c92c.sels.any (fun s => inside s (at92 1)) = false ∧
    resolve ([general] ++ [c92c]) (at92 1) = resolve [general] (at92 1) := by decide
example : resolve [general] (at92 3) = .time 100 0 ∧ coverSpec c92c (at92 3) = some 4 ∧
    specOf [general] (at92 3) 0 ≤ 4 ∧ excepted ([general] ++ [c92c]) c92c (at92 3) = false ∧
    resolve ([general] ++ [c92c]) (at92 3) = .time 200 1 := by decide

/-- Non-vacuity of `isolation`: its hypotheses are met, and without them the
selector covers. -/
example : prefixCovers ([ssec 92] ++ [spt 3]) ([sec 92] ++ pt 1 :: []) = false ∧
    prefixCovers ([ssec 92] ++ [spt 3]) ([sec 92] ++ pt 3 :: []) = true := by decide

end CikCommence
