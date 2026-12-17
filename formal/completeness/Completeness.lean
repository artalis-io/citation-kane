/-
Independent carrier completeness and exact operation semantics (A2c.6 B and C;
docs/design/a2c6-transformation-integrity.md § 7, F3, F6, F7) against CompletenessDefs.lean.

F3, correspondence: cik_inv_bijection (src/integrity/inventory.c), the core of the
inventory's correspondence (cik_inv_match), over a relation `rel o i` between no obligations
and ni items. The C is tied to the model by CompletenessData.lean: every relation of up to 3
obligations and 3 items, 689 rows (`matchTable`, `decide`, no axioms), and by
CompletenessRun.lean (100,000 random relations of up to 6 by 6). On every row
(`correspondence`): every matched pair agrees and no obligation or item is matched twice
(soundness); the matching is of maximum size (`assign_le_best`); and the C matches every
obligation with as many items as obligations exactly when a perfect matching agreeing
everywhere exists (completeness and soundness against `Assign`, whose meaning is
`assign_iff`: a duplicate-free assignment of related items, and `perfect_bijection`: with as
many items, a bijection). `perfect_iff` proves the search exact for every relation.

F6, granularity, and F7, no broadening: cik_sem_decide (src/integrity/semantics.c), a pure
decision over the record's and the reading's facts. CompletenessData.lean holds the C's
decision on every combination of each check's facts, the others held at zero: 116,160
granularity combinations, 12,288 operation and 61,440 scope combinations (`granTable1`-`6`,
`opTable`, `scopeTable1`-`2`); CompletenessRun.lean holds 100,000 random fact sets over the whole
space. Proved for every fact set:
  * an insertion or re-enactment of a unit is accepted only when its payload's leading label
    is the target's deepest unit, of the same kind and label (`granularity_sound`), a numbered
    subtitle by its number (`subtitle_sound`); a heading before a section's label never
    passes (`heading_refused`);
  * a clause naming a sentence, a phrase, the opening or closing words or a table's part is
    never a whole-unit operation (`part_never_whole`); an accepted unit-level operation has
    the scope its clause names (`no_broadening`); a whole-instrument record whose instruction
    names a unit or a part never passes (`whole_instrument_refused`, `whole_instrument_sound`);
    a commencement clause over words, recorded without them, never passes
    (`commencement_words`); words inserted "szöveggel" are never a new unit
    (`insert_with_text`); a phrase replaced or deleted in the opening or closing words or a
    table's row or column is accepted only with that scope, never as the unit's phrase
    (`phrase_part`);
  * the clause's verb decides the operation (`operation_sound`).
Witnesses reach each refusal and each acceptance. That a disagreement holds the record below
application is formal/qualify's (`semantics_blocks`).

Trust assumptions (README.md): the models prove the checkers' logic, not that the inventory
and the reading read the law as meant (the relation and the facts are the C's; C4's audit
measures them).
-/
import CompletenessData
namespace CikCompleteness

set_option maxHeartbeats 0
set_option maxRecDepth 100000

/-! ## The tables (decide, no axioms) -/

theorem matchTable : matchRows.all checkMatch = true := by decide +kernel
theorem granTable1 : granRows1.all checkGran = true := by decide +kernel
theorem granTable2 : granRows2.all checkGran = true := by decide +kernel
theorem granTable3 : granRows3.all checkGran = true := by decide +kernel
theorem granTable4 : granRows4.all checkGran = true := by decide +kernel
theorem granTable5 : granRows5.all checkGran = true := by decide +kernel
theorem granTable6 : granRows6.all checkGran = true := by decide +kernel
theorem opTable : opRows.all checkOp = true := by decide +kernel
theorem scopeTable1 : scopeRows1.all checkScope = true := by decide +kernel
theorem scopeTable2 : scopeRows2.all checkScope = true := by decide +kernel

def matchSize (r : List Nat) : Option (Nat × Nat × Nat) :=
  match parseMatch r with
  | some (no, ni, _, sz, _, _) => some (no, ni, sz)
  | none => none

/-- The tables' sizes, and the matching rows reach a perfect matching, a missing obligation
with as many items, a surplus item and an obligation without items. -/
theorem coverage :
    matchRows.length = 689 ∧
    granRows1.length + granRows2.length + granRows3.length + granRows4.length + granRows5.length +
      granRows6.length = 2640 ∧
    opRows.length = 192 ∧ scopeRows1.length + scopeRows2.length = 960 ∧
    matchRows.any (fun r => matchSize r == some (3, 3, 3)) = true ∧
    matchRows.any (fun r => matchSize r == some (3, 3, 2)) = true ∧
    matchRows.any (fun r => matchSize r == some (2, 3, 2)) = true ∧
    matchRows.any (fun r => matchSize r == some (1, 0, 0)) = true := by
  decide +kernel

/-! ## F3: the search is exact -/

theorem getD_true_lt {r : List Bool} {i : Nat} (h : r.getD i false = true) : i < r.length := by
  by_cases hc : i < r.length
  · exact hc
  · simp [List.getD_eq_getElem?_getD, List.getElem?_eq_none (Nat.le_of_not_lt hc)] at h

theorem not_contains {l : List Nat} {i : Nat} : (!l.contains i) = true ↔ i ∉ l := by
  simp

theorem perfect_iff : ∀ (rows : List (List Bool)) (used : List Nat),
    perfect rows used = true ↔ ∃ f, Assign rows used f
  | [], used => by simp [perfect, Assign]
  | r :: rs, used => by
    simp only [perfect, Assign, List.any_eq_true, List.mem_range, Bool.and_eq_true]
    constructor
    · rintro ⟨i, _, ⟨hr, hu⟩, hp⟩
      obtain ⟨f', hf'⟩ := (perfect_iff rs (i :: used)).mp hp
      exact ⟨i :: f', i, f', rfl, hr, not_contains.mp hu, hf'⟩
    · rintro ⟨_, i, f', rfl, hr, hu, ha⟩
      exact ⟨i, getD_true_lt hr, ⟨hr, not_contains.mpr hu⟩, (perfect_iff rs (i :: used)).mpr ⟨f', ha⟩⟩

/-- A perfect matching avoiding `used`: one related item per obligation, all distinct, none
used. -/
theorem assign_iff : ∀ (rows : List (List Bool)) (used f : List Nat),
    Assign rows used f ↔ f.length = rows.length ∧ f.Nodup ∧ (∀ x ∈ f, x ∉ used) ∧
      ∀ k (h : k < f.length), (rows.getD k []).getD f[k] false = true
  | [], used, f => by
    simp only [Assign, List.length_nil]
    constructor
    · rintro rfl; simp
    · rintro ⟨h, _⟩; exact List.eq_nil_of_length_eq_zero h
  | r :: rs, used, f => by
    simp only [Assign]
    constructor
    · rintro ⟨i, f', rfl, hr, hu, ha⟩
      obtain ⟨h1, h2, h3, h4⟩ := (assign_iff rs (i :: used) f').mp ha
      refine ⟨by simp [h1], ?_, ?_, ?_⟩
      · exact List.nodup_cons.mpr ⟨fun hm => h3 i hm (List.mem_cons_self ..), h2⟩
      · intro x hx
        rcases List.mem_cons.mp hx with rfl | hx
        · exact hu
        · exact fun hm => h3 x hx (List.mem_cons_of_mem _ hm)
      · intro k hk
        cases k with
        | zero => simpa using hr
        | succ k => simpa using h4 k (by simp at hk; omega)
    · rintro ⟨h1, h2, h3, h4⟩
      cases f with
      | nil => exact Nat.noConfusion h1
      | cons i f' =>
        refine ⟨i, f', rfl, by simpa using h4 0 (by simp), h3 i (List.mem_cons_self ..), ?_⟩
        apply (assign_iff rs (i :: used) f').mpr
        obtain ⟨hn1, hn2⟩ := List.nodup_cons.mp h2
        refine ⟨by simpa using h1, hn2, ?_, ?_⟩
        · intro x hx hm
          rcases List.mem_cons.mp hm with rfl | hm
          · exact hn1 hx
          · exact h3 x (List.mem_cons_of_mem _ hx) hm
        · intro k hk
          simpa using h4 (k + 1) (by simp; omega)

theorem rowsOf_getD (bits : List Nat) (no ni k i : Nat) (h : ((rowsOf bits no ni).getD k []).getD i false = true) :
    k < no ∧ i < ni ∧ relAt bits ni k i = true := by
  unfold rowsOf at h
  by_cases hk : k < no
  · by_cases hi : i < ni
    · simp only [List.getD_eq_getElem?_getD, List.getElem?_map, List.getElem?_range hk,
        List.getElem?_range hi, Option.map_some', Option.getD_some] at h
      exact ⟨hk, hi, h⟩
    · simp only [List.getD_eq_getElem?_getD, List.getElem?_map, List.getElem?_range hk,
        Option.map_some', Option.getD_some] at h
      rw [List.getElem?_eq_none (by simp; omega)] at h
      simp at h
  · have hn : (List.range no)[k]? = none := List.getElem?_eq_none (by simp; omega)
    simp [List.getD_eq_getElem?_getD, List.getElem?_map, hn] at h

/-- l without a (core's erase lemmas use choice) -/
def rm (a : Nat) : List Nat → List Nat
  | [] => []
  | x :: l => if x = a then rm a l else x :: rm a l

theorem mem_rm {a x : Nat} : ∀ {l : List Nat}, x ∈ rm a l ↔ x ∈ l ∧ x ≠ a
  | [] => by simp [rm]
  | y :: l => by
    unfold rm
    by_cases h : y = a
    · rw [if_pos h, mem_rm]
      constructor
      · intro ⟨h1, h2⟩; exact ⟨List.mem_cons_of_mem _ h1, h2⟩
      · intro ⟨h1, h2⟩
        rcases List.mem_cons.mp h1 with h1 | h1
        · exact absurd (h1.trans h) h2
        · exact ⟨h1, h2⟩
    · rw [if_neg h, List.mem_cons, List.mem_cons, mem_rm]
      constructor
      · intro h1
        rcases h1 with h1 | ⟨h1, h2⟩
        · exact ⟨Or.inl h1, fun he => h (h1 ▸ he)⟩
        · exact ⟨Or.inr h1, h2⟩
      · intro ⟨h1, h2⟩
        rcases h1 with h1 | h1
        · exact Or.inl h1
        · exact Or.inr ⟨h1, h2⟩

theorem rm_le (a : Nat) : ∀ (l : List Nat), (rm a l).length ≤ l.length
  | [] => Nat.le_refl _
  | x :: l => by
    unfold rm
    by_cases h : x = a
    · rw [if_pos h]; exact Nat.le_succ_of_le (rm_le a l)
    · rw [if_neg h]; exact Nat.succ_le_succ (rm_le a l)

theorem rm_lt {a : Nat} : ∀ {l : List Nat}, a ∈ l → (rm a l).length < l.length
  | [], h => nomatch h
  | x :: l, h => by
    unfold rm
    by_cases hx : x = a
    · rw [if_pos hx]; exact Nat.lt_succ_of_le (rm_le a l)
    · rw [if_neg hx]
      rcases List.mem_cons.mp h with h | h
      · exact absurd h.symm hx
      · exact Nat.succ_lt_succ (rm_lt h)

theorem nodup_sub_length : ∀ {l m : List Nat}, l.Nodup → (∀ x ∈ l, x ∈ m) → l.length ≤ m.length
  | [], _, _, _ => Nat.zero_le _
  | a :: l, m, hn, hs => by
    obtain ⟨ha, hl⟩ := List.nodup_cons.mp hn
    have ham : a ∈ m := hs a (List.mem_cons_self ..)
    have h1 := nodup_sub_length hl (fun x hx =>
      mem_rm.mpr ⟨hs x (List.mem_cons_of_mem _ hx), fun (h : x = a) => ha (h ▸ hx)⟩)
    have h2 := rm_lt ham
    exact Nat.succ_le_of_lt (Nat.lt_of_le_of_lt h1 h2)

/-- With as many items as obligations, a perfect matching is a bijection: every obligation
has a related item, no item twice, every item used. -/
theorem perfect_bijection {bits : List Nat} {n : Nat} {f : List Nat} (h : Assign (rowsOf bits n n) [] f) :
    f.length = n ∧ f.Nodup ∧ (∀ k (hk : k < f.length), f[k] < n ∧ relAt bits n k f[k] = true) ∧
      ∀ y < n, y ∈ f := by
  obtain ⟨h1, h2, _, h4⟩ := (assign_iff _ _ _).mp h
  have hlen : f.length = n := by simpa [rowsOf] using h1
  have hk : ∀ k (hk : k < f.length), f[k] < n ∧ relAt bits n k f[k] = true := by
    intro k hk
    have := rowsOf_getD bits n n k f[k] (h4 k hk)
    exact ⟨this.2.1, this.2.2⟩
  refine ⟨hlen, h2, hk, ?_⟩
  intro y hy
  by_cases hm : y ∈ f
  · exact hm
  · have hsub : ∀ x ∈ f, x ∈ rm y (List.range n) := by
      intro x hx
      obtain ⟨k, hk', rfl⟩ := List.getElem_of_mem hx
      have hne : f[k] ≠ y := fun he => hm (he ▸ List.getElem_mem hk')
      exact mem_rm.mpr ⟨List.mem_range.mpr (hk k hk').1, hne⟩
    have h1 := nodup_sub_length h2 hsub
    have h3 := rm_lt (List.mem_range.mpr hy)
    rw [List.length_range] at h3
    omega

theorem le_maxl : ∀ {l : List Nat} {x : Nat}, x ∈ l → x ≤ maxl l
  | a :: l, x, h => by
    simp only [maxl]
    rcases List.mem_cons.mp h with rfl | h
    · exact Nat.le_max_left _ _
    · exact Nat.le_trans (le_maxl h) (Nat.le_max_right _ _)

/-- No matching is larger than `best`. -/
theorem assign_le_best : ∀ (rows : List (List Bool)) (used : List Nat) (f : List (Option Nat)),
    PAssign rows used f → size f ≤ best rows used
  | [], _, f, h => by simp only [PAssign] at h; subst h; simp [size]
  | r :: rs, used, f, h => by
    rcases h with ⟨f', rfl, h'⟩ | ⟨i, f', rfl, hr, hu, h'⟩
    · simp only [size, best]
      exact Nat.le_trans (assign_le_best rs used f' h') (Nat.le_max_left _ _)
    · simp only [size, best]
      have h1 := assign_le_best rs (i :: used) f' h'
      have hmem : (1 + best rs (i :: used)) ∈ (List.range r.length).map (fun i' =>
          if r.getD i' false && !used.contains i' then 1 + best rs (i' :: used) else 0) := by
        apply List.mem_map.mpr
        refine ⟨i, List.mem_range.mpr (getD_true_lt hr), ?_⟩
        have : (!used.contains i) = true := not_contains.mpr hu
        simp only [hr, this, Bool.and_self, if_true]
      have := le_maxl hmem
      exact Nat.le_trans (by omega) (Nat.le_trans this (Nat.le_max_right _ _))

/-! ## F3: the C's matching on every row -/

/-- What the C's matching on a row must be: sound (each matched pair agrees, no item and no
obligation twice), maximum, and perfect exactly when a perfect matching exists. -/
def MatchSpec (row : List Nat) : Prop :=
  ∀ no ni bits sz met owner, parseMatch row = some (no, ni, bits, sz, met, owner) →
    (∀ i < ni, owner.getD i 0 ≠ 0 → owner.getD i 0 ≤ no ∧ relAt bits ni (owner.getD i 0 - 1) i = true) ∧
    (∀ i < ni, ∀ j < ni, i ≠ j → owner.getD i 0 ≠ 0 → owner.getD i 0 ≠ owner.getD j 0) ∧
    (∀ o < no, met.getD o 0 = 1 ↔ ∃ i < ni, owner.getD i 0 = o + 1) ∧
    (∀ f, PAssign (rowsOf bits no ni) [] f → size f ≤ sz) ∧
    ((sz = no ∧ no = ni) ↔ (no = ni ∧ ∃ f, Assign (rowsOf bits no ni) [] f))

theorem checkMatch_spec {row : List Nat} (h : checkMatch row = true) : MatchSpec row := by
  intro no ni bits sz met owner hp
  unfold checkMatch at h
  rw [hp] at h
  simp only [Bool.and_eq_true] at h
  obtain ⟨⟨⟨⟨⟨⟨⟨h1, h2⟩, h3⟩, _⟩, _⟩, _⟩, h6⟩, h7⟩ := h
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro i hi hne
    have := List.all_eq_true.mp h1 i (List.mem_range.mpr hi)
    simp only [Bool.or_eq_true, beq_iff_eq, Bool.and_eq_true, decide_eq_true_eq] at this
    rcases this with h | h
    · exact absurd h hne
    · exact h
  · intro i hi j hj hij hne
    have := List.all_eq_true.mp (List.all_eq_true.mp h2 i (List.mem_range.mpr hi)) j (List.mem_range.mpr hj)
    simp only [Bool.or_eq_true, beq_iff_eq, bne_iff_ne, ne_eq] at this
    rcases this with (h | h) | h
    · exact absurd h hij
    · exact absurd h hne
    · exact h
  · intro o ho
    have := List.all_eq_true.mp h3 o (List.mem_range.mpr ho)
    rw [beq_iff_eq, Bool.eq_iff_iff] at this
    simpa only [beq_iff_eq, List.any_eq_true, List.mem_range] using this
  · intro f hf
    simp only [beq_iff_eq] at h6
    rw [h6]
    exact assign_le_best _ _ f hf
  · rw [← perfect_iff]
    rw [beq_iff_eq, Bool.eq_iff_iff] at h7
    simpa only [Bool.and_eq_true, beq_iff_eq] using h7

/-- F3 on every relation of the table: the C's matching is sound, maximum, and complete. -/
theorem correspondence : ∀ row ∈ matchRows, MatchSpec row := by
  intro row hr
  exact checkMatch_spec (List.all_eq_true.mp matchTable row hr)

/-- Non-vacuity: rows of the C's table. A greedy first fit would match obligation 0 to item 0
and leave obligation 1 unmatched; the augmenting path finds the perfect matching. Duplicated
obligations against one item leave one missing; an obligation with no item (a zero-output
instruction) is missing; a surplus item stays unmatched. -/
theorem witness_rows :
    (matchRows.contains [2, 2, 1, 1, 1, 0, 2, 1, 1, 2, 1] && matchRows.contains [2, 1, 1, 1, 1, 1, 0, 1] &&
      matchRows.contains [1, 0, 0, 0] && matchRows.contains [1, 2, 1, 1, 1, 1, 1, 0]) = true := by
  decide +kernel

/-! ## F6, F7: the decision -/

theorem decide_zero {f : Facts} (h : semDecide f = 0) :
    granularity f = 0 ∧ operation f = 0 ∧ scope f = 0 := by
  unfold semDecide at h
  exact ⟨by omega, by omega, by omega⟩

theorem bif_eq {b : Bool} {x y : Nat} : (bif b then x else y) = if b = true then x else y := cond_eq_if

theorem granularity_sound {f : Facts} (hop : f.op = 3 ∨ f.op = 2) (hs : f.sentences = false)
    (hn : f.hasNew = true) (hsc : f.scope = 0) (hk : labelled f.targetKind = true) (h : semDecide f = 0) :
    f.leadKind = f.targetKind ∧ f.labelEqual = true := by
  have hg := (decide_zero h).1
  have hop' : (Nat.beq f.op 3 || Nat.beq f.op 2) = true := by rcases hop with h | h <;> simp [h, Nat.beq_eq]
  unfold granularity at hg
  simp only [hop', hs, hn, hsc, hk, Bool.not_true, Bool.false_or, Bool.not_false, cond_false, cond_true,
    show Nat.beq 0 0 = true from rfl] at hg
  cases hc : (Nat.beq f.leadKind f.targetKind && f.labelEqual)
  · rw [hc] at hg
    cases hh : f.heading <;> rw [hh] at hg <;> simp [HEADING, GRANULARITY] at hg
  · simp only [Bool.and_eq_true, Nat.beq_eq] at hc; exact hc

theorem subtitle_sound {f : Facts} (hop : f.op = 3 ∨ f.op = 2) (hs : f.sentences = false)
    (hn : f.hasNew = true) (hsc : f.scope = 0) (hk : f.targetKind = 4) (h : semDecide f = 0) :
    (f.leadKind = 0 ∧ f.heading = false) ∨ f.labelEqual = true := by
  have hg := (decide_zero h).1
  have hop' : (Nat.beq f.op 3 || Nat.beq f.op 2) = true := by rcases hop with h | h <;> simp [h, Nat.beq_eq]
  unfold granularity at hg
  simp only [hop', hs, hn, hsc, hk, Bool.not_true, Bool.false_or, Bool.not_false, cond_false, cond_true,
    show Nat.beq 0 0 = true from rfl, show labelled 4 = false from rfl, show Nat.beq 4 4 = true from rfl] at hg
  cases hc : ((Nat.beq f.leadKind 0 && !f.heading) || f.labelEqual)
  · rw [hc] at hg; simp [GRANULARITY] at hg
  · simp only [Bool.or_eq_true, Bool.and_eq_true, Nat.beq_eq, Bool.not_eq_true'] at hc; exact hc

/-- A heading before a unit's label (the reading finds no label at the payload's start, a
section label on a later line) never passes. -/
theorem heading_refused {f : Facts} (hop : f.op = 3 ∨ f.op = 2) (hs : f.sentences = false)
    (hn : f.hasNew = true) (hsc : f.scope = 0) (hk : labelled f.targetKind = true)
    (hh : f.heading = true) (hl : f.leadKind = 0) : granularity f = HEADING ∧ semDecide f ≠ 0 := by
  have hk0 : f.targetKind ≠ 0 := by intro h0; rw [h0] at hk; simp [labelled] at hk
  have hop' : (Nat.beq f.op 3 || Nat.beq f.op 2) = true := by rcases hop with h | h <;> simp [h, Nat.beq_eq]
  have hne : (Nat.beq f.leadKind f.targetKind && f.labelEqual) = false := by
    have : Nat.beq f.leadKind f.targetKind = false := by
      rw [hl]; cases h : Nat.beq 0 f.targetKind
      · rfl
      · simp only [Nat.beq_eq] at h; exact absurd h.symm hk0
    simp [this]
  have hg : granularity f = HEADING := by
    unfold granularity
    simp only [hop', hs, hn, hsc, hk, hne, hh, Bool.not_true, Bool.false_or, Bool.not_false, cond_false,
      cond_true, show Nat.beq 0 0 = true from rfl]
  exact ⟨hg, by unfold semDecide; rw [hg]; simp [HEADING]⟩

theorem unitLevel_not_commencement {op : Nat} (h : unitLevel op = true) : commencement op = false := by
  simp only [unitLevel, Bool.or_eq_true, Nat.beq_eq] at h
  rcases h with (h | h) | h <;> subst h <;> rfl

theorem unitLevel_not_phrase {op : Nat} (h : unitLevel op = true) : phraseOp op = false := by
  simp only [unitLevel, Bool.or_eq_true, Nat.beq_eq] at h
  rcases h with (h | h) | h <;> subst h <;> rfl

/-- A phrase replaced or deleted in the opening or closing words, or in a table's row or
column, is accepted only when the record holds that part: never as the whole unit's phrase. -/
theorem phrase_part {f : Facts} (hop : phraseOp f.op = true) (h : semDecide f = 0) :
    (bit f.words 2 = true → f.scope = 1) ∧ (bit f.words 3 = true → f.scope = 2) ∧
    bit f.words 4 = false := by
  have hs := (decide_zero h).2.2
  have hc : commencement f.op = false := by
    simp only [phraseOp, Bool.or_eq_true, Nat.beq_eq] at hop
    rcases hop with h | h <;> rw [h] <;> rfl
  unfold scope at hs
  simp only [hc, hop, cond_false, cond_true] at hs
  have c2 : (bit f.words 2 && !Nat.beq f.scope 1) = false := by
    cases hx : (bit f.words 2 && !Nat.beq f.scope 1) <;> simp_all [SCOPE]
  simp only [c2, cond_false] at hs
  have c3 : (bit f.words 3 && !Nat.beq f.scope 2) = false := by
    cases hx : (bit f.words 3 && !Nat.beq f.scope 2) <;> simp_all [SCOPE]
  simp only [c3, cond_false] at hs
  refine ⟨fun hb => by simpa [hb, Nat.beq_eq] using c2, fun hb => by simpa [hb, Nat.beq_eq] using c3, ?_⟩
  cases hx : bit f.words 4 <;> simp_all [SCOPE]

theorem part_never_whole {f : Facts} (hop : unitLevel f.op = true) (hw : f.whole = false)
    (hsc : f.scope = 0) (hs : f.sentences = false) (hp : parts f.words = true) :
    scope f = SCOPE ∧ semDecide f ≠ 0 := by
  have hc := unitLevel_not_commencement hop
  have hph := unitLevel_not_phrase hop
  have hsc' : scope f = SCOPE := by
    unfold scope
    simp only [parts, Bool.or_eq_true] at hp
    simp only [hc, hph, hop, hw, hsc, hs, Bool.not_true, Bool.not_false, cond_false, cond_true, Bool.and_true,
      show Nat.beq 0 0 = true from rfl, show Nat.beq 0 1 = false from rfl, show Nat.beq 0 2 = false from rfl]
    rcases hp with (((h | h) | h) | h) | h <;> simp [h]
  exact ⟨hsc', by unfold semDecide; rw [hsc']; simp [SCOPE]⟩

/-- F7: an accepted unit-level operation acts on what its clause names: a sentence only as
sentences, the opening or closing words only as that scope, a phrase or a table's part never
as the whole unit, words inserted "szöveggel" never as a new unit. -/
theorem no_broadening {f : Facts} (hop : unitLevel f.op = true) (hw : f.whole = false)
    (h : semDecide f = 0) :
    (bit f.words 0 = true → f.sentences = true) ∧
    (bit f.words 2 = true → f.scope = 1) ∧
    (bit f.words 3 = true → f.scope = 2) ∧
    ((bit f.words 1 = true ∨ bit f.words 4 = true) → f.scope ≠ 0 ∨ f.sentences = true) ∧
    ((bit f.words 5 = true ∧ f.op = 3) → f.scope ≠ 0 ∨ f.sentences = true) := by
  have hs := (decide_zero h).2.2
  have hc := unitLevel_not_commencement hop
  have hph := unitLevel_not_phrase hop
  unfold scope at hs
  simp only [hc, hph, hop, hw, Bool.not_true, cond_false] at hs
  -- each condition of the C's chain is false
  have c0 : (bit f.words 0 && !f.sentences) = false := by
    cases hx : (bit f.words 0 && !f.sentences) <;> simp_all [SCOPE]
  simp only [c0, cond_false] at hs
  have c2 : (bit f.words 2 && !Nat.beq f.scope 1) = false := by
    cases hx : (bit f.words 2 && !Nat.beq f.scope 1) <;> simp_all [SCOPE]
  simp only [c2, cond_false] at hs
  have c3 : (bit f.words 3 && !Nat.beq f.scope 2) = false := by
    cases hx : (bit f.words 3 && !Nat.beq f.scope 2) <;> simp_all [SCOPE]
  simp only [c3, cond_false] at hs
  have c4 : ((bit f.words 1 || bit f.words 4) && Nat.beq f.scope 0 && !f.sentences) = false := by
    cases hx : ((bit f.words 1 || bit f.words 4) && Nat.beq f.scope 0 && !f.sentences) <;> simp_all [SCOPE]
  simp only [c4, cond_false] at hs
  have c5 : (bit f.words 5 && Nat.beq f.op 3 && Nat.beq f.scope 0 && !f.sentences) = false := by
    cases hx : (bit f.words 5 && Nat.beq f.op 3 && Nat.beq f.scope 0 && !f.sentences) <;> simp_all [SCOPE]
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro hb; simpa [hb] using c0
  · intro hb; simpa [hb, Nat.beq_eq] using c2
  · intro hb; simpa [hb, Nat.beq_eq] using c3
  · intro hb
    have : (bit f.words 1 || bit f.words 4) = true := by rcases hb with hb | hb <;> simp [hb]
    simp only [this, Bool.true_and, Bool.and_eq_false_iff, Nat.beq_eq, Bool.not_eq_false'] at c4
    rcases c4 with h0 | h0
    · left; intro hz; rw [hz] at h0; exact absurd h0 (by decide)
    · right; exact h0
  · intro ⟨hb, ho⟩
    have h3 : Nat.beq f.op 3 = true := by simp [ho, Nat.beq_eq]
    simp only [hb, h3, Bool.true_and, Bool.and_eq_false_iff, Nat.beq_eq, Bool.not_eq_false'] at c5
    rcases c5 with h0 | h0
    · left; intro hz; rw [hz] at h0; exact absurd h0 (by decide)
    · right; exact h0

theorem whole_instrument_refused {f : Facts} (hop : unitLevel f.op = true) (hw : f.whole = true)
    (hu : f.unitNamed = true ∨ parts f.words = true) : scope f = SCOPE ∧ semDecide f ≠ 0 := by
  have hc := unitLevel_not_commencement hop
  have hph := unitLevel_not_phrase hop
  have hsc : scope f = SCOPE := by
    unfold scope
    rcases hu with h | h <;> simp [hc, hph, hop, hw, h]
  exact ⟨hsc, by unfold semDecide; rw [hsc]; simp [SCOPE]⟩

theorem whole_instrument_sound {f : Facts} (hop : unitLevel f.op = true) (hw : f.whole = true)
    (h : semDecide f = 0) : f.unitNamed = false ∧ parts f.words = false := by
  have hs := (decide_zero h).2.2
  cases hu : f.unitNamed <;> cases hp : parts f.words
  · exact ⟨rfl, rfl⟩
  all_goals (have := (whole_instrument_refused hop hw (by simp [hu, hp])).1; simp [SCOPE] at this; omega)

theorem commencement_words {f : Facts} (hop : commencement f.op = true)
    (hw : bit f.words 1 = true ∨ bit f.words 0 = true) (ho : f.hasOld = false) (hs : f.sentences = false) :
    scope f = SCOPE ∧ semDecide f ≠ 0 := by
  have hsc : scope f = SCOPE := by
    unfold scope
    rcases hw with h | h <;> simp [hop, h, ho, hs]
  exact ⟨hsc, by unfold semDecide; rw [hsc]; simp [SCOPE]⟩

theorem insert_with_text {f : Facts} (hop : f.op = 3) (hw : f.whole = false) (hb : bit f.words 5 = true)
    (hsc : f.scope = 0) (hs : f.sentences = false) : semDecide f ≠ 0 := by
  intro h
  have := (no_broadening (by simp [unitLevel, hop]) hw h).2.2.2.2 ⟨hb, hop⟩
  simp_all

/-- S1: an accepted record's operation is its clause's verb. -/
theorem operation_sound {f : Facts} (hv : f.verbs ≠ 0) (h : semDecide f = 0) :
    (f.op = 5 → bit f.verbs 0 = true) ∧
    (f.op = 6 → bit f.verbs 0 = true ∨ bit f.verbs 1 = true ∨ bit f.verbs 3 = true) ∧
    (f.op = 3 → bit f.verbs 2 = true ∨ bit f.verbs 3 = true) ∧
    (f.op = 2 → bit f.verbs 3 = true) ∧
    (f.op = 4 → bit f.verbs 3 = true) := by
  have ho := (decide_zero h).2.1
  have hv' : Nat.beq f.verbs 0 = false := by
    cases hb : Nat.beq f.verbs 0
    · rfl
    · simp only [Nat.beq_eq] at hb; exact absurd hb hv
  unfold operation at ho
  simp only [hv', cond_false] at ho
  have e : ∀ a b : Nat, Nat.beq a b = (a == b) := fun a b => by
    cases h : Nat.beq a b <;> cases h2 : (a == b) <;> simp_all [Nat.beq_eq]
  simp only [e] at ho
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · intro h5; rw [h5] at ho
    cases hb : bit f.verbs 0 <;> simp_all [OPERATION]
  · intro h6; rw [h6] at ho
    cases hb : (bit f.verbs 0 || bit f.verbs 1 || bit f.verbs 3) <;> simp_all [OPERATION, or_assoc]
  · intro h3; rw [h3] at ho
    cases hb : (bit f.verbs 2 || bit f.verbs 3) <;> simp_all [OPERATION]
  · intro h2; rw [h2] at ho
    cases hb : bit f.verbs 3 <;> simp_all [OPERATION]
  · intro h4; rw [h4] at ho
    cases hb : bit f.verbs 3 <;> simp_all [OPERATION]

/-! ## Witnesses (decide, no axioms) -/

/-- An insertion of § 63/A whose payload opens with its label; the same after a heading line
("Mulasztási bírság 63/A. §"); a point "7a." recorded as a paragraph; a numbered subtitle
opened by its number "17."; an unnumbered one by its title. -/
theorem witness_granularity :
    semDecide { neutral with op := 3, hasNew := true, targetKind := 5, leadKind := 5, labelEqual := true } = 0 ∧
    semDecide { neutral with op := 3, hasNew := true, targetKind := 5, heading := true } = HEADING ∧
    semDecide { neutral with op := 3, hasNew := true, targetKind := 8, leadKind := 9 } = GRANULARITY ∧
    semDecide { neutral with op := 2, hasNew := true, targetKind := 4, leadKind := 9, labelEqual := true } = 0 ∧
    semDecide { neutral with op := 2, hasNew := true, targetKind := 4 } = 0 := by
  decide

/-- A repeal of "the second sentence" recorded as the paragraph; the same recorded as its
sentences; a re-enactment of the opening words recorded as the point; the instrument repealed
where the instruction names a unit; a deferred commencement of words recorded as the unit's;
a repeal recorded as a replacement ("helyébe … lép"). -/
theorem witness_scope :
    semDecide { neutral with op := 5, targetKind := 8, verbs := 1, words := 1 } = SCOPE ∧
    semDecide { neutral with op := 5, targetKind := 8, sentences := true, verbs := 1, words := 1 } = 0 ∧
    semDecide { neutral with op := 2, targetKind := 9, verbs := 8, words := 4 } = SCOPE ∧
    semDecide { neutral with op := 2, targetKind := 9, scope := 1, verbs := 8, words := 4 } = 0 ∧
    semDecide { neutral with op := 5, whole := true, verbs := 1, unitNamed := true } = SCOPE ∧
    semDecide { neutral with op := 8, words := 2 } = SCOPE ∧
    semDecide { neutral with op := 5, verbs := 8 } = OPERATION := by
  decide

end CikCompleteness
