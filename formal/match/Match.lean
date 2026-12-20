/-
Layout-equivalent occurrence matching (A3 Phase 2.3, workstream `ws`; docs/a3/mt-p23-ws.md):
the reference semantics of the engine's text-operation matcher (`cik_ap_occ`, `cik_ap_occ_ok`,
`cik_ap_occ_starts`, `cik_ap_unwrap` in src/apply/apply.c), written before the C.
MatchDefs.lean holds the definitions.

Gazette texts keep their line breaks; amending words do not, so an operation whose old words
span a line wrap was refused (TV/2013/252 § 175 (34) b) on Mt. § 9 (3)). The relation admits
exactly two evidenced formatting transformations (MatchDefs.lean's header): rule 1, a single
line break where the source has an inter-word space, between characters that can end and start
a word; rule 2, a soft wrap hyphen and its line break, only where the evidence names it and
only between letters. No unrestricted white-space insensitivity, no white-space deletion.

Proved for every input, with at most `propext` and `Quot.sound`:
* `lay_equivalence`: the relation is an equivalence (the kernel of `canon`);
* `lay_length`, `lay_tokens`: equivalent texts have the same length and white space at the
  same offsets, so the same tokens at the same coordinates: no token is joined or split;
* `lay_bytes`: every non-white-space byte is the same: numbers, labels, punctuation, hyphens
  and dashes; `lay_differ`: where they differ, one has a rule-1 line break, the other a space;
* `safeL_*`, `safeR_*`: a hyphen, dash, slash, soft hyphen or white space never flanks a
  rule-1 break, so no hyphen or dash gains or loses a space and no blank line is a word space;
* `unwrap_nil`: without evidence the text and its coordinates are unchanged; `hyphen_kept`: a
  hyphen without evidence (or not between letters before a line break) is never removed;
  `removed_soft`: a removed byte is an evidenced soft wrap hyphen or its line break;
* `kept_sorted`, `unwrap_get`, `span_recover`, `span_identity`: coordinates: a match's
  reported span in the original text holds its bytes at their offsets, in order, and nothing
  else but evidenced soft-wrap bytes; without evidence the span is the match's own offsets;
* `exact_lay`, `exPos_sub`: every byte-exact match is a layout-equivalent one; `count_mono`,
  `ex_le_lay`: the engine's non-overlapping count never falls under the relation
  (multiplicity under the relation is at least the exact count; left-greedy is optimal for
  matches of one length: `G_shape`);
* `unique_required`: a single-occurrence operation applied through the relation has exactly
  one admissible match and no byte-exact one; `ambiguous_refused`: two or more admissible
  matches refuse it (the content stays uncertain); `legacy_same`: when every admissible match
  is byte-exact, decision and spans are the byte-exact matcher's; `span_stable`: a
  single-occurrence operation the byte-exact matcher applied is applied at the same span or
  refused, never at another; `all_superset`: an every-occurrence operation replaces at least
  the byte-exact spans.

Witnesses by `decide`: the W5 case, a dash, a hyphen, a blank line, a deleted space, an
ambiguous pair, evidence and its absence.

Correspondence: 9,960 rows exported by driver.c from the real C (`ruleTable`, `flankTable`,
`softTable`, `multTable`, in parts; `coverage` with the rows' classes; `decide`, no axioms),
and 100,000 random cases (`MatchRun.lean`). The C mutants of checks.json each fail a table.
-/
import MatchData
set_option maxHeartbeats 0
set_option maxRecDepth 100000
-- one theorem at a time: the table chunks' `decide`s would otherwise run in parallel
set_option Elab.async false
namespace CikMatch

theorem canon_length (s : List Nat) : (canon s).length = s.length := by
  simp [canon]

theorem canon_getD (s : List Nat) (k : Nat) :
    (canon s).getD k 0 = if k < s.length then canonAt s k else 0 := by
  unfold canon
  by_cases h : k < s.length
  · simp [h, List.getD_eq_getElem?_getD, List.getElem?_map, List.getElem?_range]
  · have : (List.range s.length)[k]? = none := List.getElem?_eq_none (by simp; omega)
    simp [h, List.getD_eq_getElem?_getD, List.getElem?_map, this]

theorem canonAt_ws (s : List Nat) (k : Nat) : isWs (canonAt s k) = isWs (s.getD k 0) := by
  unfold canonAt
  split
  · rename_i h
    simp only [Bool.and_eq_true, beq_iff_eq] at h
    rw [h.1]; rfl
  · rfl

theorem canonAt_nonws (s : List Nat) (k : Nat) (h : isWs (s.getD k 0) = false) :
    canonAt s k = s.getD k 0 := by
  unfold canonAt
  split
  · rename_i h2
    simp only [Bool.and_eq_true, beq_iff_eq] at h2
    rw [h2.1] at h; simp [isWs] at h
  · rfl

/-- The only change: a rule-1 line break becomes a space. -/
theorem canonAt_change (s : List Nat) (k : Nat) (h : canonAt s k ≠ s.getD k 0) :
    s.getD k 0 = 10 ∧ canonAt s k = 32 ∧ brk s k = true := by
  unfold canonAt at *
  by_cases hc : (s.getD k 0 == 10 && brk s k) = true
  · have h2 := hc
    simp only [Bool.and_eq_true, beq_iff_eq] at h2
    exact ⟨h2.1, by rw [if_pos hc], h2.2⟩
  · rw [if_neg hc] at h; exact absurd rfl h

theorem lay_refl (a : List Nat) : lay a a := rfl
theorem lay_symm {a b : List Nat} (h : lay a b) : lay b a := h.symm
theorem lay_trans {a b c : List Nat} (h1 : lay a b) (h2 : lay b c) : lay a c := h1.trans h2

theorem lay_equivalence : Equivalence lay := ⟨lay_refl, lay_symm, lay_trans⟩

theorem lay_length {a b : List Nat} (h : lay a b) : a.length = b.length := by
  have := congrArg List.length h
  simpa [canon_length] using this

/-- Token boundaries: equivalent texts have white space at exactly the same offsets, so the
same tokens at the same coordinates. -/
theorem lay_tokens {a b : List Nat} (h : lay a b) (k : Nat) :
    isWs (a.getD k 0) = isWs (b.getD k 0) := by
  have hl := lay_length h
  have e := congrArg (fun l => l.getD k 0) h
  simp only [canon_getD] at e
  by_cases hk : k < a.length
  · have hk' : k < b.length := hl ▸ hk
    simp [hk, hk'] at e
    rw [← canonAt_ws a k, ← canonAt_ws b k, e]
  · have hk' : ¬ k < b.length := hl ▸ hk
    simp [List.getD_eq_getElem?_getD, List.getElem?_eq_none (Nat.le_of_not_lt hk),
      List.getElem?_eq_none (Nat.le_of_not_lt hk')]

/-- Every byte that is not white space is the same: numbers, labels, letters, punctuation,
hyphens and dashes. -/
theorem lay_bytes {a b : List Nat} (h : lay a b) (k : Nat) (hw : isWs (a.getD k 0) = false) :
    a.getD k 0 = b.getD k 0 := by
  have hl := lay_length h
  have hw' : isWs (b.getD k 0) = false := (lay_tokens h k) ▸ hw
  have e := congrArg (fun l => l.getD k 0) h
  simp only [canon_getD] at e
  by_cases hk : k < a.length
  · have hk' : k < b.length := hl ▸ hk
    simp [hk, hk'] at e
    rw [← canonAt_nonws a k hw, ← canonAt_nonws b k hw', e]
  · have hk' : ¬ k < b.length := hl ▸ hk
    simp [List.getD_eq_getElem?_getD, List.getElem?_eq_none (Nat.le_of_not_lt hk),
      List.getElem?_eq_none (Nat.le_of_not_lt hk')]

/-- Where equivalent texts differ, one has a rule-1 line break and the other a space. -/
theorem lay_differ {a b : List Nat} (h : lay a b) (k : Nat) (hd : a.getD k 0 ≠ b.getD k 0) :
    (a.getD k 0 = 10 ∧ brk a k = true ∧ b.getD k 0 = 32) ∨
    (b.getD k 0 = 10 ∧ brk b k = true ∧ a.getD k 0 = 32) := by
  have hl := lay_length h
  have e := congrArg (fun l => l.getD k 0) h
  simp only [canon_getD] at e
  by_cases hk : k < a.length
  · have hk' : k < b.length := hl ▸ hk
    simp [hk, hk'] at e
    by_cases ha : canonAt a k = a.getD k 0
    · have hb : canonAt b k ≠ b.getD k 0 := by
        intro hb; exact hd (by rw [← ha, ← hb, e])
      obtain ⟨b1, b2, b3⟩ := canonAt_change b k hb
      right; exact ⟨b1, b3, by rw [← ha, e, b2]⟩
    · obtain ⟨a1, a2, a3⟩ := canonAt_change a k ha
      left
      refine ⟨a1, a3, ?_⟩
      by_cases hb : canonAt b k = b.getD k 0
      · rw [← hb, ← e, a2]
      · obtain ⟨b1, _, _⟩ := canonAt_change b k hb
        exact absurd (a1.trans b1.symm) hd
  · have hk' : ¬ k < b.length := hl ▸ hk
    exfalso; apply hd
    simp [List.getD_eq_getElem?_getD, List.getElem?_eq_none (Nat.le_of_not_lt hk),
      List.getElem?_eq_none (Nat.le_of_not_lt hk')]

/-! Hyphens, dashes, slashes and white space never flank a rule-1 break. -/
theorem safeL_hyphen (r : List Nat) : safeL (45 :: r) = false := by
  simp [safeL, wordL, letterL, asciiLetter, isDigit]
theorem safeL_slash (r : List Nat) : safeL (47 :: r) = false := by
  simp [safeL, wordL, letterL, asciiLetter, isDigit]
theorem safeL_dash (r : List Nat) (x : Nat) (hx : 0x90 ≤ x ∧ x ≤ 0x95) :
    safeL (x :: 0x80 :: 0xE2 :: r) = false := by
  obtain ⟨h1, h2⟩ := hx
  simp [safeL, wordL, letterL, isCont, latinLead, isDigit]
  omega
theorem safeL_soft (r : List Nat) : safeL (0xAD :: 0xC2 :: r) = false := by
  simp [safeL, wordL, letterL, isCont, latinLead, isDigit]
theorem safeL_ws (b : Nat) (r : List Nat) (h : isWs b = true) : safeL (b :: r) = false := by
  simp [isWs] at h
  rcases h with ((h | h) | h) | h <;> subst h <;> simp [safeL, wordL, letterL, asciiLetter, isDigit]
theorem safeR_hyphen (r : List Nat) : safeR (45 :: r) = false := by
  simp [safeR, wordR, letterR, asciiLetter, isDigit]
theorem safeR_slash (r : List Nat) : safeR (47 :: r) = false := by
  simp [safeR, wordR, letterR, asciiLetter, isDigit]
theorem safeR_dash (x : Nat) (r : List Nat) (hx : 0x90 ≤ x ∧ x ≤ 0x95) :
    safeR (0xE2 :: 0x80 :: x :: r) = false := by
  obtain ⟨h1, h2⟩ := hx
  simp [safeR, wordR, letterR, latinLead, isDigit]
  omega
theorem safeR_soft (r : List Nat) : safeR (0xC2 :: 0xAD :: r) = false := by
  simp [safeR, wordR, letterR, latinLead, isDigit]
theorem safeR_ws (b : Nat) (r : List Nat) (h : isWs b = true) : safeR (b :: r) = false := by
  simp [isWs] at h
  rcases h with ((h | h) | h) | h <;> subst h <;> simp [safeR, wordR, letterR, asciiLetter, isDigit]

/-! ## Rule 2 and coordinates -/

theorem removed_nil (s : List Nat) (i : Nat) : removed [] s i = false := by
  simp [removed]

theorem kept_nil (s : List Nat) : kept [] s = List.range s.length := by
  simp [kept, removed_nil]

/-- Without evidence the text is unchanged. -/
theorem unwrap_nil (s : List Nat) : unwrap [] s = s := by
  rw [unwrap, kept_nil]
  apply List.ext_getElem
  · simp
  · intro i h1 h2
    simp [List.getD_eq_getElem?_getD, List.getElem?_eq_getElem h2]

theorem kept_sorted (E s : List Nat) : (kept E s).Pairwise (· < ·) :=
  List.Pairwise.filter _ List.pairwise_lt_range

theorem mem_kept {E s : List Nat} {i : Nat} : i ∈ kept E s ↔ i < s.length ∧ removed E s i = false := by
  simp [kept, List.mem_filter]

theorem unwrap_length (E s : List Nat) : (unwrap E s).length = (kept E s).length := by
  simp [unwrap]

/-- Every byte of the unwrapped text is the original byte at its mapped offset. -/
theorem unwrap_get (E s : List Nat) (k : Nat) (h : k < (kept E s).length) :
    (unwrap E s).getD k 0 = s.getD ((kept E s).getD k 0) 0 := by
  simp [unwrap, List.getD_eq_getElem?_getD, List.getElem?_map, List.getElem?_eq_getElem h]

/-- A byte the map leaves out is an evidenced soft wrap hyphen or the line break after it. -/
theorem removed_soft {E s : List Nat} {i : Nat} (hi : i < s.length) (hn : i ∉ kept E s) :
    (s.getD i 0 = 45 ∧ E.contains i = true ∧ softAt s i = true) ∨
    (s.getD i 0 = 10 ∧ E.contains (i - 1) = true ∧ softAt s (i - 1) = true) := by
  have hr : removed E s i = true := by
    cases h : removed E s i
    · exact absurd (mem_kept.mpr ⟨hi, h⟩) hn
    · rfl
  unfold removed at hr
  simp only [Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq] at hr
  rcases hr with ⟨h1, h2⟩ | ⟨⟨h0, h1⟩, h2⟩
  · left
    have := h2; unfold softAt at this
    simp only [Bool.and_eq_true, beq_iff_eq] at this
    exact ⟨this.1.1.1, h1, h2⟩
  · right
    have := h2; unfold softAt at this
    simp only [Bool.and_eq_true, beq_iff_eq] at this
    have e : i - 1 + 1 = i := by omega
    rw [e] at this
    exact ⟨this.1.1.2, h1, h2⟩

/-- A meaningful hyphen (no evidence, or not a soft wrap) is never removed. -/
theorem hyphen_kept {E s : List Nat} {p : Nat} (hp : p < s.length) (h45 : s.getD p 0 = 45)
    (hm : E.contains p = false ∨ softAt s p = false) : p ∈ kept E s := by
  apply mem_kept.mpr
  refine ⟨hp, ?_⟩
  unfold removed
  have h2 : (0 < p && E.contains (p - 1) && softAt s (p - 1)) = false := by
    cases hp0 : decide (0 < p)
    · simp_all
    · have hp1 : p - 1 + 1 = p := by simp at hp0; omega
      have : softAt s (p - 1) = false := by
        unfold softAt; rw [hp1, h45]; simp
      simp [this]
  rw [h2, Bool.or_false]
  rcases hm with hm | hm <;> rw [hm] <;> simp only [Bool.false_and, Bool.and_false]

theorem kept_lt {E s : List Nat} {i j : Nat} (hj : j < (kept E s).length) (hij : i < j) :
    (kept E s).getD i 0 < (kept E s).getD j 0 := by
  have hi : i < (kept E s).length := by omega
  have := List.pairwise_iff_getElem.mp (kept_sorted E s) i j hi hj hij
  simpa [List.getD_eq_getElem?_getD, List.getElem?_eq_getElem hi, List.getElem?_eq_getElem hj] using this

theorem kept_le {E s : List Nat} {i j : Nat} (hj : j < (kept E s).length) (hij : i ≤ j) :
    (kept E s).getD i 0 ≤ (kept E s).getD j 0 := by
  rcases Nat.lt_or_eq_of_le hij with h | h
  · exact Nat.le_of_lt (kept_lt hj h)
  · rw [h]; exact Nat.le_refl _

theorem kept_bound {E s : List Nat} {i : Nat} (hi : i < (kept E s).length) :
    (kept E s).getD i 0 < s.length := by
  have hm : (kept E s)[i] ∈ kept E s := List.getElem_mem hi
  have := (mem_kept.mp hm).1
  simpa [List.getD_eq_getElem?_getD, List.getElem?_eq_getElem hi] using this

/-- Coordinates: the span a match at `i` of length `n` reports in the original text holds the
match's bytes at their mapped offsets, in order, and every other byte inside it is an
evidenced soft wrap hyphen or its line break. -/
theorem span_recover (E s : List Nat) (i n : Nat) (hn : 0 < n) (hb : i + n ≤ (kept E s).length) :
    let sp := origSpan (kept E s) i n
    (∀ k, k < n → sp.1 ≤ (kept E s).getD (i + k) 0 ∧ (kept E s).getD (i + k) 0 < sp.2 ∧
        (unwrap E s).getD (i + k) 0 = s.getD ((kept E s).getD (i + k) 0) 0) ∧
    (∀ j, sp.1 ≤ j → j < sp.2 → j ∉ kept E s →
        (s.getD j 0 = 45 ∧ E.contains j = true ∧ softAt s j = true) ∨
        (s.getD j 0 = 10 ∧ E.contains (j - 1) = true ∧ softAt s (j - 1) = true)) := by
  intro sp
  have hlast : i + n - 1 < (kept E s).length := by omega
  constructor
  · intro k hk
    have hk' : i + k < (kept E s).length := by omega
    refine ⟨kept_le hk' (by omega), ?_, unwrap_get E s (i + k) hk'⟩
    show (kept E s).getD (i + k) 0 < (kept E s).getD (i + n - 1) 0 + 1
    have := kept_le (E := E) (s := s) hlast (show i + k ≤ i + n - 1 by omega)
    omega
  · intro j h1 h2 hj
    have hjl : j < s.length := by
      have := kept_bound (E := E) (s := s) hlast
      show j < s.length
      have : j < (kept E s).getD (i + n - 1) 0 + 1 := h2
      omega
    exact removed_soft hjl hj

/-- Without evidence a match's span is its own offsets. -/
theorem span_identity (s : List Nat) (i n : Nat) (hn : 0 < n) (hb : i + n ≤ s.length) :
    origSpan (kept [] s) i n = (i, i + n) := by
  rw [kept_nil]
  simp only [origSpan, List.getD_eq_getElem?_getD, List.getElem?_range (by omega : i < s.length),
    List.getElem?_range (by omega : i + n - 1 < s.length), Option.getD_some]
  congr 1; omega

/-! ## Multiplicity -/

/-- A byte-exact match is a layout-equivalent one. -/
theorem exact_lay (o t : List Nat) (i : Nat) (h : exactAt o t i = true) : layAt o t i = true := by
  unfold exactAt at h; unfold layAt
  simp only [Bool.and_eq_true, beq_iff_eq] at h ⊢
  exact ⟨h.1, by rw [h.2]⟩

theorem positions_sub {p q : Nat → Bool} (hpq : ∀ i, p i = true → q i = true) (L : Nat) :
    (positions p L).Sublist (positions q L) := by
  unfold positions
  have : (List.range (L + 1)).filter p = ((List.range (L + 1)).filter q).filter p := by
    rw [List.filter_filter]
    congr 1; funext i
    cases hp : p i <;> simp [hp, hpq i]
  rw [this]; exact List.filter_sublist

theorem mem_positions {p : Nat → Bool} {L i : Nat} : i ∈ positions p L ↔ i ≤ L ∧ p i = true := by
  simp [positions, List.mem_filter]; omega

/-- Every byte-exact match position is a layout-equivalent one. -/
theorem exPos_sub (o t : List Nat) : ((occ o t).exPos).Sublist (occ o t).eqPos :=
  positions_sub (exact_lay o t) t.length

section Greedy
variable (p : Nat → Bool) (n L : Nat)

theorem gcount_fuel (hn : 0 < n) : ∀ f g i, L + 1 ≤ i + f → L + 1 ≤ i + g →
    gcount p n L f i = gcount p n L g i := by
  intro f
  induction f with
  | zero =>
    intro g i h1 _
    cases g with
    | zero => rfl
    | succ g => simp only [gcount]; rw [if_neg (by omega)]
  | succ f ih =>
    intro g i h1 h2
    cases g with
    | zero => simp only [gcount]; rw [if_neg (by omega)]
    | succ g =>
      simp only [gcount]
      split
      · split
        · rw [ih g (i + n) (by omega) (by omega)]
        · rw [ih g (i + 1) (by omega) (by omega)]
      · rfl

/-- The count from `i` with enough fuel. -/
def G (i : Nat) : Nat := gcount p n L (L + 1) i

theorem G_eq (hn : 0 < n) (i : Nat) :
    G p n L i = if i + n ≤ L then (if p i then 1 + G p n L (i + n) else G p n L (i + 1)) else 0 := by
  unfold G
  conv => lhs; rw [show L + 1 = L + 1 from rfl]; unfold gcount
  split
  · split
    · rw [gcount_fuel p n L hn L (L + 1) (i + n) (by omega) (by omega)]
    · rw [gcount_fuel p n L hn L (L + 1) (i + 1) (by omega) (by omega)]
  · rfl

theorem G_chain (a : Nat) (hA : ∀ m, a ≤ m → G p n L (m + 1) ≤ G p n L m) :
    ∀ d, G p n L (a + d) ≤ G p n L a := by
  intro d
  induction d with
  | zero => exact Nat.le_refl _
  | succ d ih =>
    have := hA (a + d) (by omega)
    rw [← Nat.add_assoc]; omega

/-- Antitone in the start, and skipping at most `n` positions loses at most one match. -/
theorem G_shape (hn : 0 < n) : ∀ d i, L + 1 - i ≤ d →
    G p n L (i + 1) ≤ G p n L i ∧ (∀ j, i ≤ j → j ≤ i + n → G p n L i ≤ G p n L j + 1) := by
  intro d
  induction d with
  | zero =>
    intro i hi
    have e1 : G p n L i = 0 := by rw [G_eq p n L hn]; simp; omega
    have e2 : G p n L (i + 1) = 0 := by rw [G_eq p n L hn]; simp; omega
    exact ⟨by omega, fun j _ _ => by omega⟩
  | succ d ih =>
    intro i hi
    have ih1 := ih (i + 1) (by omega)
    have hA : ∀ m, i + 1 ≤ m → G p n L (m + 1) ≤ G p n L m := fun m hm => (ih m (by omega)).1
    constructor
    · rw [G_eq p n L hn i]
      split
      · split
        · have := ih1.2 (i + n) (by omega) (by omega); omega
        · exact Nat.le_refl _
      · rw [G_eq p n L hn (i + 1)]; simp; omega
    · intro j hj1 hj2
      rw [G_eq p n L hn i]
      split
      · split
        · rcases Nat.lt_or_eq_of_le hj1 with hlt | heq
          · have := G_chain p n L j (fun m hm => hA m (by omega)) (i + n - j)
            rw [show j + (i + n - j) = i + n by omega] at this
            omega
          · subst heq
            rw [G_eq p n L hn i]
            simp_all
        · rcases Nat.lt_or_eq_of_le hj1 with hlt | heq
          · exact ih1.2 j (by omega) (by omega)
          · subst heq
            rw [G_eq p n L hn i]
            simp_all
      · omega

end Greedy

/-- Multiplicity: under a weaker match predicate the engine's non-overlapping count never
falls (leftmost-greedy is optimal for matches of one length). -/
theorem count_mono (p q : Nat → Bool) (n L : Nat) (hn : 0 < n) (hpq : ∀ i, p i = true → q i = true) :
    ∀ d i, L + 1 - i ≤ d → G p n L i ≤ G q n L i := by
  intro d
  induction d with
  | zero =>
    intro i hi
    rw [G_eq p n L hn i, if_neg (by omega)]; exact Nat.zero_le _
  | succ d ih =>
    intro i hi
    rw [G_eq p n L hn i, G_eq q n L hn i]
    split
    · cases hp : p i
      · cases hq : q i
        · simp; exact ih (i + 1) (by omega)
        · simp
          have h1 := (G_shape p n L hn d (i + 1) (by omega)).2 (i + n) (by omega) (by omega)
          have h2 := ih (i + n) (by omega)
          omega
      · have hq := hpq i hp
        simp [hq]
        exact ih (i + n) (by omega)
    · exact Nat.le_refl _

/-- The byte-exact count never exceeds the layout-equivalent count. -/
theorem ex_le_lay (o t : List Nat) (hn : 0 < o.length) :
    (occ o t).ex ≤ gcount (layAt o t) o.length t.length (t.length + 1) 0 :=
  count_mono (exactAt o t) (layAt o t) o.length t.length hn (exact_lay o t) (t.length + 1) 0 (by omega)

theorem gpos_sound (p : Nat → Bool) (n L : Nat) : ∀ f i x, x ∈ gpos p n L f i → p x = true ∧ x + n ≤ L := by
  intro f
  induction f with
  | zero => intro i x h; simp [gpos] at h
  | succ f ih =>
    intro i x h
    simp only [gpos] at h
    split at h
    · split at h
      · rcases List.mem_cons.mp h with h | h
        · subst h; exact ⟨by assumption, by assumption⟩
        · exact ih _ x h
      · exact ih _ x h
    · simp at h

theorem gpos_length (p : Nat → Bool) (n L : Nat) : ∀ f i, (gpos p n L f i).length = gcount p n L f i := by
  intro f
  induction f with
  | zero => intro i; rfl
  | succ f ih =>
    intro i
    simp only [gpos, gcount]
    split
    · split
      · simp [ih]; omega
      · exact ih _
    · rfl

/-- The legacy match starts are byte-exact match positions. -/
theorem legacy_sub (o t : List Nat) (x : Nat) (h : x ∈ legacyStarts o t) : x ∈ (occ o t).exPos := by
  have := gpos_sound _ _ _ _ _ x h
  exact mem_positions.mpr ⟨by omega, this.1⟩

/-! ## Application -/

/-- A single-occurrence operation applied through the layout equivalence has exactly one
admissible match, and no byte-exact one. -/
theorem unique_required (r : Occ) (hs : r.exPos.Sublist r.eqPos) (hl : layoutPath r = true)
    (h : occOk r false = true) : r.eqPos.length = 1 ∧ r.exPos = [] := by
  unfold occOk at h; rw [if_pos hl] at h
  simp only [Bool.false_eq_true, if_false, beq_iff_eq] at h
  refine ⟨h, ?_⟩
  unfold layoutPath at hl
  have hle := hs.length_le
  simp only [bne_iff_ne, ne_eq] at hl
  have : r.exPos.length = 0 := by omega
  exact List.eq_nil_of_length_eq_zero this

/-- More than one admissible match for a single-occurrence operation: refused (the content
stays uncertain). -/
theorem ambiguous_refused (r : Occ) (hl : layoutPath r = true) (h2 : 2 ≤ r.eqPos.length) :
    occOk r false = false := by
  unfold occOk; rw [if_pos hl]
  simp; omega

/-- When every admissible match is byte-exact, the decision and the spans are the legacy ones. -/
theorem legacy_same (o t : List Nat) (all : Bool) (hl : layoutPath (occ o t) = false) :
    occOk (occ o t) all = legacyOk (occ o t) all ∧ starts o t = legacyStarts o t := by
  unfold occOk starts; rw [hl]; simp

/-- A single-occurrence operation the legacy matcher applied is applied at the same span, or
refused; never at another. -/
theorem span_stable (o t : List Nat) (hlg : legacyOk (occ o t) false = true) (hnew : occOk (occ o t) false = true) :
    starts o t = legacyStarts o t := by
  cases hl : layoutPath (occ o t)
  · exact (legacy_same o t false hl).2
  · exfalso
    have ⟨_, hnil⟩ := unique_required _ (exPos_sub o t) hl hnew
    unfold legacyOk at hlg
    simp only [Bool.false_eq_true, if_false, beq_iff_eq] at hlg
    have hlen : (legacyStarts o t).length = 1 := by
      unfold legacyStarts; rw [gpos_length]; exact hlg
    match hx : legacyStarts o t with
    | [] => rw [hx] at hlen; simp at hlen
    | x :: _ =>
      have := legacy_sub o t x (by rw [hx]; simp)
      rw [hnil] at this; simp at this

/-- An every-occurrence operation replaces at least the spans the legacy matcher replaced; the
others are layout-equivalent matches. -/
theorem all_superset (o t : List Nat) (x : Nat) (h : x ∈ legacyStarts o t) : x ∈ starts o t := by
  unfold starts
  split
  · exact (exPos_sub o t).subset (legacy_sub o t x h)
  · exact h

/-! ## Witnesses -/

/-- UTF-8 bytes of a character (by code point; `String.toUTF8` does not reduce in the kernel). -/
def enc (c : Char) : List Nat :=
  let n := c.toNat
  if n < 0x80 then [n]
  else if n < 0x800 then [0xC0 + n / 64, 0x80 + n % 64]
  else if n < 0x10000 then [0xE0 + n / 4096, 0x80 + (n / 64) % 64, 0x80 + n % 64]
  else [0xF0 + n / 262144, 0x80 + (n / 4096) % 64, 0x80 + (n / 64) % 64, 0x80 + n % 64]

def u8 (x : String) : List Nat := x.data.flatMap enc

/-- The W5 case: the old words of TV/2013/252 § 175 (34) b) across the base's line break. -/
theorem witness_w5 :
    (matchE [] (u8 "személyhez fűződő jogáról") (u8 "a személyhez\nfűződő jogáról")
      false).2.1 = true := by decide
theorem witness_dash : (matchE [] (u8 "x – a") (u8 "x –\na") false).2.1 = false := by decide
theorem witness_hyphen : (matchE [] (u8 "a- b") (u8 "a-\nb") false).2.1 = false := by decide
theorem witness_blank : (matchE [] (u8 "a b") (u8 "a\n\nb") false).2.1 = false := by decide
theorem witness_join : (matchE [] (u8 "a b") (u8 "ab") false).2.1 = false := by decide
theorem witness_split : (matchE [] (u8 "ab") (u8 "a\nb") false).2.1 = false := by decide
theorem witness_ambiguous :
    matchE [] (u8 "a b") (u8 "a b a\nb") false = (⟨1, [0], [0, 4], false⟩, false, [(0, 3), (4, 7)]) := by
  decide
theorem witness_every :
    (matchE [] (u8 "a b") (u8 "a b a\nb") true).2 = (true, [(0, 3), (4, 7)]) := by decide
theorem witness_soft : matchE [1] (u8 "ab") (u8 "a-\nb") false = (⟨1, [0], [0], false⟩, true, [(0, 4)]) := by
  decide
theorem witness_no_evidence : (matchE [] (u8 "ab") (u8 "a-\nb") false).2.1 = false := by decide
theorem witness_digits : (matchE [1] (u8 "12") (u8 "1-\n2") false).2.1 = false := by decide

/-! ## Correspondence -/

theorem coverage : ruleRows.length = 3905 ∧ flankRows.length = 1943 ∧ softRows.length = 1200 ∧
    multRows.length = 2912 ∧
    -- layout, single, applied; every, applied; single refused (ambiguous); every refused (overlap)
    classCount flankRows 3 = 432 ∧ classCount ruleRows 3 = 11 ∧ classCount multRows 4 = 33 ∧
    classCount multRows 5 = 3 ∧ classCount multRows 6 = 3 ∧
    -- byte-exact applied and refused; evidence used
    classCount multRows 1 = 698 ∧ classCount multRows 2 = 180 ∧ classCount softRows 11 = 102 ∧
    classCount softRows 12 = 36 := by decide

namespace T0
theorem ruleTable : ((ruleRows.drop 0).take 500).all checkLine = true := by decide
end T0

namespace T1
theorem ruleTable : ((ruleRows.drop 500).take 500).all checkLine = true := by decide
end T1

namespace T2
theorem ruleTable : ((ruleRows.drop 1000).take 500).all checkLine = true := by decide
end T2

namespace T3
theorem ruleTable : ((ruleRows.drop 1500).take 500).all checkLine = true := by decide
end T3

namespace T4
theorem ruleTable : ((ruleRows.drop 2000).take 500).all checkLine = true := by decide
end T4

namespace T5
theorem ruleTable : ((ruleRows.drop 2500).take 500).all checkLine = true := by decide
end T5

namespace T6
theorem ruleTable : ((ruleRows.drop 3000).take 500).all checkLine = true := by decide
end T6

namespace T7
theorem ruleTable : ((ruleRows.drop 3500).take 500).all checkLine = true := by decide
end T7

namespace T8
theorem flankTable : ((flankRows.drop 0).take 500).all checkLine = true := by decide
end T8

namespace T9
theorem flankTable : ((flankRows.drop 500).take 500).all checkLine = true := by decide
end T9

namespace T10
theorem flankTable : ((flankRows.drop 1000).take 500).all checkLine = true := by decide
end T10

namespace T11
theorem flankTable : ((flankRows.drop 1500).take 500).all checkLine = true := by decide
end T11

namespace T12
theorem softTable : ((softRows.drop 0).take 500).all checkLine = true := by decide
end T12

namespace T13
theorem softTable : ((softRows.drop 500).take 500).all checkLine = true := by decide
end T13

namespace T14
theorem softTable : ((softRows.drop 1000).take 500).all checkLine = true := by decide
end T14

namespace T15
theorem multTable : ((multRows.drop 0).take 500).all checkLine = true := by decide
end T15

namespace T16
theorem multTable : ((multRows.drop 500).take 500).all checkLine = true := by decide
end T16

namespace T17
theorem multTable : ((multRows.drop 1000).take 500).all checkLine = true := by decide
end T17

namespace T18
theorem multTable : ((multRows.drop 1500).take 500).all checkLine = true := by decide
end T18

namespace T19
theorem multTable : ((multRows.drop 2000).take 500).all checkLine = true := by decide
end T19

namespace T20
theorem multTable : ((multRows.drop 2500).take 500).all checkLine = true := by decide
end T20

/- Each table is checked in chunks of 500 rows; a chunk's theorem carries its table's name, in
the namespace of the chunk, and the table's theorem is the conjunction of its chunks. -/
theorem ruleTable :
    ((ruleRows.drop 0).take 500).all checkLine = true ∧
    ((ruleRows.drop 500).take 500).all checkLine = true ∧
    ((ruleRows.drop 1000).take 500).all checkLine = true ∧
    ((ruleRows.drop 1500).take 500).all checkLine = true ∧
    ((ruleRows.drop 2000).take 500).all checkLine = true ∧
    ((ruleRows.drop 2500).take 500).all checkLine = true ∧
    ((ruleRows.drop 3000).take 500).all checkLine = true ∧
    ((ruleRows.drop 3500).take 500).all checkLine = true :=
  ⟨T0.ruleTable, T1.ruleTable, T2.ruleTable, T3.ruleTable, T4.ruleTable, T5.ruleTable, T6.ruleTable, T7.ruleTable⟩

theorem flankTable :
    ((flankRows.drop 0).take 500).all checkLine = true ∧
    ((flankRows.drop 500).take 500).all checkLine = true ∧
    ((flankRows.drop 1000).take 500).all checkLine = true ∧
    ((flankRows.drop 1500).take 500).all checkLine = true :=
  ⟨T8.flankTable, T9.flankTable, T10.flankTable, T11.flankTable⟩

theorem softTable :
    ((softRows.drop 0).take 500).all checkLine = true ∧
    ((softRows.drop 500).take 500).all checkLine = true ∧
    ((softRows.drop 1000).take 500).all checkLine = true :=
  ⟨T12.softTable, T13.softTable, T14.softTable⟩

theorem multTable :
    ((multRows.drop 0).take 500).all checkLine = true ∧
    ((multRows.drop 500).take 500).all checkLine = true ∧
    ((multRows.drop 1000).take 500).all checkLine = true ∧
    ((multRows.drop 1500).take 500).all checkLine = true ∧
    ((multRows.drop 2000).take 500).all checkLine = true ∧
    ((multRows.drop 2500).take 500).all checkLine = true :=
  ⟨T15.multTable, T16.multTable, T17.multTable, T18.multTable, T19.multTable, T20.multTable⟩

end CikMatch
