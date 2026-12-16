/-
Issue segmentation (A2c.5 stage 4): the partition, the instrument view and its map.

The C is tied to IngestDefs.lean by the tables of IngestData.lean (`decide`, no axioms):
on every row the C's view is `view`'s, its map meets `wf`, cik_ing_view_source is
`srcBegin`/`srcEnd` (the one-line rows), every isolation pair agrees, and every partition
meets `partWf`. IngestRun.lean does the same on random cases (`lean --run`).

Proved here, for every text, region and map:
  * source conservation: a partition's regions hold every byte of the text exactly once
    (`partition_conservation`), each with its class's evidence (`partition_classes`) and
    boundaries at line starts (`partition_boundaries`); a view's segments and removed
    intervals hold every byte of the region exactly once (`conservation`);
  * view correspondence: every view byte lies in exactly one segment (`view_tiling`); a
    copied byte is the issue's byte at its source (`copy_exact`, `view_byte_source`); a
    normalised byte is a fold of one character, a line terminator, the final LF or the
    garbled-page marker, each with its evidence (`fold_rule`, `line_end_rule`,
    `final_rule`, `marker_rule`, `segment_kinds`); a removed interval is one line or one
    terminator with a reason whose evidence it carries (`removed_provenance`);
  * ownership: every source offset of every view offset lies inside the region
    (`ownership`), so a span read from the view (a commencement clause, a target's
    evidence) belongs to the region's instrument;
  * isolation: the view's text and map depend on the lines inside the region alone
    (`assemble_local`); a line's cleaning depends on its page alone (`annotate_pages`);
  * semantic stability under re-segmentation: a region's view is a function of its
    interval, whatever the rest of the partition (`region_view_stable`). Whether the
    witnesses bound to the partition stay valid is formal/qualify's (`stale_after_resegmentation`).
-/
import IngestData
namespace CikIngest

set_option maxHeartbeats 0
set_option maxRecDepth 100000

/-! ## The tables (decide, no axioms) -/

theorem viewTable :
    (viewRows.take 200).all checkRow = true ∧ ((viewRows.drop 200).take 200).all checkRow = true ∧
    ((viewRows.drop 400).take 200).all checkRow = true ∧
    ((viewRows.drop 600).take 200).all checkRow = true ∧ (viewRows.drop 800).all checkRow = true :=
  ⟨by decide +kernel, by decide +kernel, by decide +kernel, by decide +kernel, by decide +kernel⟩

theorem pairTable : pairRows.all checkRow = true := by decide +kernel

theorem partTable : partRows.all checkRow = true := by decide +kernel

/-- The tables reach every segment kind and removal reason, regions the C refuses, and the
partition's classes (contents, parts, furniture, the imprint, established instruments and
unresolved regions): the theorems below are not vacuous on the C's output. -/
theorem coverage :
    [1, 2, 3, 4, 5].all (fun k => viewRows.any (rowHasKind k)) = true ∧
    [1, 2, 3, 4, 5, 6].all (fun k => viewRows.any (rowHasReason k)) = true ∧
    viewRows.any rowRefused = true ∧
    [1, 2, 3, 4, 5, 7].all (fun k => partRows.any (fun r => (rowClasses r).contains k)) = true ∧
    viewRows.length = 914 ∧ pairRows.length = 16 ∧ partRows.length = 49 :=
  ⟨by decide +kernel, by decide +kernel, by decide +kernel, by decide +kernel, by decide +kernel,
   by decide +kernel, by decide +kernel⟩

/-! ## Tiling -/

section tiling
variable {α : Type} (r : α → Nat × Nat)

theorem tiles_le : ∀ (xs : List α) (a b : Nat), tiles r a b xs = true → a ≤ b
  | [], a, b, h => by simp [tiles] at h; omega
  | x :: xs, a, b, h => by
    simp only [tiles, Bool.and_eq_true, beq_iff_eq] at h
    have := tiles_le xs _ _ h.2
    omega

theorem tiles_within : ∀ (xs : List α) (a b : Nat), tiles r a b xs = true →
    ∀ x ∈ xs, a ≤ (r x).1 ∧ (r x).1 + (r x).2 ≤ b
  | [], _, _, _, _, hx => by simp at hx
  | y :: ys, a, b, h, x, hx => by
    simp only [tiles, Bool.and_eq_true, beq_iff_eq] at h
    cases hx with
    | head => have := tiles_le r ys _ _ h.2; exact ⟨by omega, by omega⟩
    | tail _ hx => have := tiles_within ys _ _ h.2 x hx; exact ⟨by omega, by omega⟩

theorem tiles_none : ∀ (xs : List α) (a b : Nat), tiles r a b xs = true →
    ∀ p, p < a → (xs.filter (covers r p)).length = 0
  | [], _, _, _, _, _ => rfl
  | y :: ys, a, b, h, p, hp => by
    simp only [tiles, Bool.and_eq_true, beq_iff_eq] at h
    have ih := tiles_none ys _ _ h.2 p (by omega)
    have : covers r p y = false := by simp [covers]; omega
    simp [List.filter_cons, this, ih]

/-- A tiling holds every position of [a, b) in exactly one element. -/
theorem tiles_unique : ∀ (xs : List α) (a b : Nat), tiles r a b xs = true →
    ∀ p, a ≤ p → p < b → (xs.filter (covers r p)).length = 1
  | [], a, b, h, p, h1, h2 => by simp [tiles] at h; omega
  | y :: ys, a, b, h, p, h1, h2 => by
    simp only [tiles, Bool.and_eq_true, beq_iff_eq] at h
    if hc : p < a + (r y).2 then
      have hy : covers r p y = true := by simp only [covers, Bool.and_eq_true, decide_eq_true_eq]; exact ⟨by omega, by omega⟩
      have := tiles_none r ys _ _ h.2 p hc
      simp [List.filter_cons, hy, this]
    else
      have hy : covers r p y = false := by simp [covers]; omega
      have := tiles_unique ys _ _ h.2 p (by omega) h2
      simp [List.filter_cons, hy, this]

end tiling

/-! ## Unpacking `wf` -/

structure WfParts (tb : List Nat) (start stop : Nat) (y : Bool) (v : View) : Prop where
  segs : (merged v).filterMap Item.seg? = v.segs
  rms : (merged v).filterMap Item.rm? = v.rms
  issue : tiles Item.rng start stop (merged v) = true
  viewT : tiles segRng 0 v.text.length v.segs = true
  segOk : ∀ s ∈ v.segs, segOk tb v.text y s = true
  rmOk : ∀ r ∈ v.rms, rmOk tb y r = true

theorem wf_parts {tb start stop y v} (h : wf tb start stop y v = true) : WfParts tb start stop y v := by
  simp only [wf, Bool.and_eq_true, decide_eq_true_eq, List.all_eq_true] at h
  obtain ⟨⟨⟨⟨⟨h1, h2⟩, h3⟩, h4⟩, h5⟩, h6⟩ := h
  exact ⟨h1, h2, h3, h4, h5, h6⟩

/-- Counting an item list by kind. -/
theorem count_split (p : Nat) : ∀ xs : List Item,
    (xs.filter (covers Item.rng p)).length =
      ((xs.filterMap Item.seg?).filter (covers segIRng p)).length +
      ((xs.filterMap Item.rm?).filter (covers rmRng p)).length
  | [] => rfl
  | .seg s :: xs => by
    have ih := count_split p xs
    by_cases h : covers segIRng p s = true
    · have h' : covers Item.rng p (.seg s) = true := h
      simp [List.filter_cons, List.filterMap_cons, Item.seg?, Item.rm?, h, h', ih]; omega
    · have h' : covers Item.rng p (.seg s) = false := by simpa using h
      simp [List.filter_cons, List.filterMap_cons, Item.seg?, Item.rm?, h, h', ih]
  | .rm r :: xs => by
    have ih := count_split p xs
    by_cases h : covers rmRng p r = true
    · have h' : covers Item.rng p (.rm r) = true := h
      simp [List.filter_cons, List.filterMap_cons, Item.seg?, Item.rm?, h, h', ih]; omega
    · have h' : covers Item.rng p (.rm r) = false := by simpa using h
      simp [List.filter_cons, List.filterMap_cons, Item.seg?, Item.rm?, h, h', ih]

/-! ## Source conservation -/

/-- Every byte of the region is accounted for exactly once: in one segment of the view
(copied or normalised) or in one removed interval, never both, never neither. -/
theorem conservation {tb start stop y v} (h : wf tb start stop y v = true) (p : Nat)
    (h1 : start ≤ p) (h2 : p < stop) :
    (v.segs.filter (covers segIRng p)).length + (v.rms.filter (covers rmRng p)).length = 1 := by
  have w := wf_parts h
  have := tiles_unique Item.rng (merged v) start stop w.issue p h1 h2
  rw [count_split, w.segs, w.rms] at this
  exact this

/-- Every byte of the view lies in exactly one segment. -/
theorem view_tiling {tb start stop y v} (h : wf tb start stop y v = true) (o : Nat)
    (ho : o < v.text.length) : (v.segs.filter (covers segRng o)).length = 1 :=
  tiles_unique segRng v.segs 0 v.text.length (wf_parts h).viewT o (Nat.zero_le _) ho

theorem partition_conservation {n starts rs} (h : partWf n starts rs = true) (p : Nat)
    (hp : p < n) : (rs.filter (covers regRng p)).length = 1 := by
  simp only [partWf, Bool.and_eq_true] at h
  exact tiles_unique regRng rs 0 n h.1 p (Nat.zero_le _) hp

/-! ## View correspondence -/

theorem seg_merged {tb start stop y v} (h : wf tb start stop y v = true) {s : Seg} (hs : s ∈ v.segs) :
    Item.seg s ∈ merged v := by
  rw [← (wf_parts h).segs, List.mem_filterMap] at hs
  obtain ⟨it, hit, he⟩ := hs
  cases it with
  | seg s' => simp [Item.seg?] at he; subst he; exact hit
  | rm _ => simp [Item.seg?] at he

theorem rm_merged {tb start stop y v} (h : wf tb start stop y v = true) {r : Rm} (hr : r ∈ v.rms) :
    Item.rm r ∈ merged v := by
  rw [← (wf_parts h).rms, List.mem_filterMap] at hr
  obtain ⟨it, hit, he⟩ := hr
  cases it with
  | rm r' => simp [Item.rm?] at he; subst he; exact hit
  | seg _ => simp [Item.rm?] at he

/-- Every segment's source lies inside the region. -/
theorem seg_inside {tb start stop y v} (h : wf tb start stop y v = true) {s : Seg} (hs : s ∈ v.segs) :
    start ≤ s.istart ∧ s.istart + s.ilen ≤ stop :=
  tiles_within Item.rng (merged v) start stop (wf_parts h).issue _ (seg_merged h hs)

/-- Every removed interval lies inside the region. -/
theorem rm_inside {tb start stop y v} (h : wf tb start stop y v = true) {r : Rm} (hr : r ∈ v.rms) :
    start ≤ r.istart ∧ r.istart + r.ilen ≤ stop :=
  tiles_within Item.rng (merged v) start stop (wf_parts h).issue _ (rm_merged h hr)

theorem segAt_mem : ∀ (ss : List Seg) (o : Nat) (s : Seg), segAt ss o = some s →
    s ∈ ss ∧ s.vstart ≤ o ∧ o < s.vstart + s.vlen
  | [], _, _, h => by simp [segAt] at h
  | x :: xs, o, s, h => by
    unfold segAt at h
    split at h
    · rename_i hc
      simp only [Bool.and_eq_true, decide_eq_true_eq] at hc
      simp only [Option.some.injEq] at h
      subst h
      exact ⟨List.mem_cons_self .., hc.1, hc.2⟩
    · have := segAt_mem xs o s h
      exact ⟨List.mem_cons_of_mem _ this.1, this.2⟩

/-- A copy is the issue's bytes, byte for byte. -/
theorem copy_exact {tb start stop y v} (h : wf tb start stop y v = true) {s : Seg} (hs : s ∈ v.segs)
    (hk : s.kind = 1) :
    s.vlen = s.ilen ∧ ∀ k < s.vlen, v.text.getD (s.vstart + k) 0 = tb.getD (s.istart + k) 0 := by
  have := (wf_parts h).segOk s hs
  simp only [segOk, hk, Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq, if_true,
    List.all_eq_true, List.mem_range] at this
  exact ⟨this.2.1, fun k hk' => this.2.2 k hk'⟩

/-- A copied view byte is the issue's byte at its source offset. -/
theorem view_byte_source {tb start stop y v} (h : wf tb start stop y v = true) {o : Nat}
    (ho : o < v.text.length) {s : Seg} (hs : segAt v.segs o = some s) (hk : s.kind = 1) :
    v.text.getD o 0 = tb.getD (srcBegin v start o) 0 := by
  obtain ⟨hm, h1, h2⟩ := segAt_mem _ _ _ hs
  have hc := (copy_exact h hm hk).2 (o - s.vstart) (by omega)
  have hne : v.segs.isEmpty = false := by
    cases hv : v.segs with
    | nil => rw [hv] at hm; simp at hm
    | cons _ _ => rfl
  have hl : (v.text.length == 0) = false := beq_false_of_ne (by omega)
  have hmin : clampTo v.text.length o = o := if_neg (by omega)
  have ho' : (o == v.text.length) = false := beq_false_of_ne (by omega)
  simp only [srcBegin, hne, hl, Bool.or_false, Bool.false_eq_true, if_false, hmin, ho', hs, hk,
    beq_self_eq_true, if_true]
  rw [← hc]
  congr 1
  omega

/-- A fold is one character of the issue, folded: its source decodes to one character `c`,
the view to `fold c`, which differs. -/
theorem fold_rule {tb start stop y v} (h : wf tb start stop y v = true) {s : Seg} (hs : s ∈ v.segs)
    (hk : s.kind = 2) :
    ∃ c f, decode (slice tb s.istart s.ilen) = [c] ∧ decode (slice v.text s.vstart s.vlen) = [f] ∧
      fold y c = f ∧ f ≠ c := by
  have := (wf_parts h).segOk s hs
  simp only [segOk, hk, Bool.and_eq_true] at this
  have h2 := this.2
  simp only [show ((2 : Nat) == 1) = false from rfl, show ((2 : Nat) == 2) = true from rfl,
    Bool.false_eq_true, if_false, if_true] at h2
  split at h2
  · rename_i c f hc hf
    simp only [Bool.and_eq_true, bne_iff_ne, ne_eq, beq_iff_eq] at h2
    exact ⟨c, f, hc, hf, h2.1.1.2, h2.1.1.1⟩
  · simp at h2

/-- A line end is one LF for one line terminator of the issue. -/
theorem line_end_rule {tb start stop y v} (h : wf tb start stop y v = true) {s : Seg}
    (hs : s ∈ v.segs) (hk : s.kind = 3) :
    slice v.text s.vstart s.vlen = [10] ∧ isTerm (slice tb s.istart s.ilen) = true := by
  have := (wf_parts h).segOk s hs
  simp only [segOk, hk, Bool.and_eq_true] at this
  have h2 := this.2
  simp only [show ((3 : Nat) == 1) = false from rfl, show ((3 : Nat) == 2) = false from rfl,
    show ((3 : Nat) == 3) = true from rfl, Bool.false_eq_true, if_false, if_true, Bool.and_eq_true,
    beq_iff_eq] at h2
  exact h2

/-- The final LF is inserted: it derives from no byte, and ends the view. -/
theorem final_rule {tb start stop y v} (h : wf tb start stop y v = true) {s : Seg} (hs : s ∈ v.segs)
    (hk : s.kind = 4) :
    slice v.text s.vstart s.vlen = [10] ∧ s.ilen = 0 ∧ s.vstart + 1 = v.text.length := by
  have := (wf_parts h).segOk s hs
  simp only [segOk, hk, Bool.and_eq_true] at this
  have h2 := this.2
  simp only [show ((4 : Nat) == 1) = false from rfl, show ((4 : Nat) == 2) = false from rfl,
    show ((4 : Nat) == 3) = false from rfl, show ((4 : Nat) == 4) = true from rfl,
    Bool.false_eq_true, if_false, if_true, Bool.and_eq_true, beq_iff_eq] at h2
  exact ⟨h2.1.1, h2.1.2, h2.2⟩

/-- A garbled page's marker derives from some of the region's bytes. -/
theorem marker_rule {tb start stop y v} (h : wf tb start stop y v = true) {s : Seg}
    (hs : s ∈ v.segs) (hk : s.kind = 5) :
    slice v.text s.vstart s.vlen = marker ∧ 0 < s.ilen := by
  have := (wf_parts h).segOk s hs
  simp only [segOk, hk, Bool.and_eq_true] at this
  have h2 := this.2
  simp only [show ((5 : Nat) == 1) = false from rfl, show ((5 : Nat) == 2) = false from rfl,
    show ((5 : Nat) == 3) = false from rfl, show ((5 : Nat) == 4) = false from rfl,
    show ((5 : Nat) == 5) = true from rfl, Bool.false_eq_true, if_false, if_true,
    Bool.and_eq_true, beq_iff_eq, decide_eq_true_eq] at h2
  exact h2

/-- There are no other kinds of segment, and none is empty. -/
theorem segment_kinds {tb start stop y v} (h : wf tb start stop y v = true) {s : Seg}
    (hs : s ∈ v.segs) : 1 ≤ s.kind ∧ s.kind ≤ 5 ∧ 0 < s.vlen := by
  have := (wf_parts h).segOk s hs
  simp only [segOk, Bool.and_eq_true, decide_eq_true_eq] at this
  refine ⟨?_, ?_, this.1.1.1⟩ <;>
  · have h2 := this.2
    by_cases k1 : s.kind = 1
    · omega
    by_cases k2 : s.kind = 2
    · omega
    by_cases k3 : s.kind = 3
    · omega
    by_cases k4 : s.kind = 4
    · omega
    by_cases k5 : s.kind = 5
    · omega
    simp [k1, k2, k3, k4, k5] at h2

/-- A removed interval is one line with its terminator, or one terminator, non-empty, and
its content is what its reason says: a running header (1), a bare page number (2), a
footnote's text (3), nothing (4), a line of a garbled page (5), a terminator (6). -/
theorem removed_provenance {tb start stop y v} (h : wf tb start stop y v = true) {r : Rm}
    (hr : r ∈ v.rms) :
    let ib := slice tb r.istart r.ilen
    let atEnd := r.istart + r.ilen == tb.length
    let cps := (decode (lineContent ib)).map (fold y)
    0 < r.ilen ∧
    ((r.reason = 1 ∧ wholeLine ib atEnd = true ∧ headerLine cps = true) ∨
     (r.reason = 2 ∧ wholeLine ib atEnd = true ∧ pageNumberLine cps = true) ∨
     (r.reason = 3 ∧ wholeLine ib atEnd = true ∧ (!cps.all pySpace) = true) ∨
     (r.reason = 4 ∧ wholeLine ib atEnd = true ∧ cps.isEmpty = true) ∨
     (r.reason = 5 ∧ wholeLine ib atEnd = true) ∨
     (r.reason = 6 ∧ isTerm ib = true)) := by
  have := (wf_parts h).rmOk r hr
  simp only [rmOk, Bool.and_eq_true, decide_eq_true_eq] at this
  refine ⟨this.1.1, ?_⟩
  have h2 := this.2
  by_cases k1 : r.reason = 1
  · simp only [(beq_iff_eq.mpr k1 : (r.reason == 1) = true), if_true, Bool.and_eq_true] at h2
    exact Or.inl ⟨k1, h2⟩
  have n1 : (r.reason == 1) = false := beq_false_of_ne k1
  by_cases k2 : r.reason = 2
  · simp only [n1, (beq_iff_eq.mpr k2 : (r.reason == 2) = true), Bool.false_eq_true, if_false,
      if_true, Bool.and_eq_true] at h2
    exact Or.inr (Or.inl ⟨k2, h2⟩)
  have n2 : (r.reason == 2) = false := beq_false_of_ne k2
  by_cases k3 : r.reason = 3
  · simp only [n1, n2, (beq_iff_eq.mpr k3 : (r.reason == 3) = true), Bool.false_eq_true, if_false,
      if_true, Bool.and_eq_true] at h2
    exact Or.inr (Or.inr (Or.inl ⟨k3, h2⟩))
  have n3 : (r.reason == 3) = false := beq_false_of_ne k3
  by_cases k4 : r.reason = 4
  · simp only [n1, n2, n3, (beq_iff_eq.mpr k4 : (r.reason == 4) = true), Bool.false_eq_true,
      if_false, if_true, Bool.and_eq_true] at h2
    exact Or.inr (Or.inr (Or.inr (Or.inl ⟨k4, h2⟩)))
  have n4 : (r.reason == 4) = false := beq_false_of_ne k4
  by_cases k5 : r.reason = 5
  · simp only [n1, n2, n3, n4, (beq_iff_eq.mpr k5 : (r.reason == 5) = true), Bool.false_eq_true,
      if_false, if_true] at h2
    exact Or.inr (Or.inr (Or.inr (Or.inr (Or.inl ⟨k5, h2⟩))))
  have n5 : (r.reason == 5) = false := beq_false_of_ne k5
  by_cases k6 : r.reason = 6
  · simp only [n1, n2, n3, n4, n5, (beq_iff_eq.mpr k6 : (r.reason == 6) = true), Bool.false_eq_true,
      if_false, if_true] at h2
    exact Or.inr (Or.inr (Or.inr (Or.inr (Or.inr ⟨k6, h2⟩))))
  have n6 : (r.reason == 6) = false := beq_false_of_ne k6
  simp only [n1, n2, n3, n4, n5, n6, Bool.false_eq_true, if_false] at h2

/-! ## Ownership -/

theorem region_ordered {tb start stop y v} (h : wf tb start stop y v = true) : start ≤ stop :=
  tiles_le Item.rng (merged v) start stop (wf_parts h).issue

/-- Every view offset maps, as a start or as an end, to an issue offset inside the region:
whatever span is read from the view (a commencement clause, a target's evidence, the
carrier), its source belongs to the region's instrument. -/
theorem ownership {tb start stop y v} (h : wf tb start stop y v = true) (off : Nat) :
    (start ≤ srcBegin v start off ∧ srcBegin v start off ≤ stop) ∧
    (start ≤ srcEnd v start off ∧ srcEnd v start off ≤ stop) := by
  have hss := region_ordered h
  constructor
  · unfold srcBegin
    split
    · exact ⟨Nat.le_refl _, hss⟩
    · split
      · split
        · rename_i s hl
          have := seg_inside h (List.mem_of_getLast? hl)
          exact ⟨by omega, by omega⟩
        · exact ⟨Nat.le_refl _, hss⟩
      · split
        · rename_i s hs
          obtain ⟨hm, h1, h2⟩ := segAt_mem _ _ _ hs
          have hin := seg_inside h hm
          split
          · rename_i hk
            have := (copy_exact h hm (by simpa using hk)).1
            exact ⟨by omega, by omega⟩
          · exact ⟨by omega, by omega⟩
        · exact ⟨Nat.le_refl _, hss⟩
  · unfold srcEnd
    split
    · exact ⟨Nat.le_refl _, hss⟩
    · split
      · split
        · rename_i s hl
          have := seg_inside h (List.mem_of_mem_head? hl)
          exact ⟨by omega, by omega⟩
        · exact ⟨Nat.le_refl _, hss⟩
      · split
        · rename_i s hs
          obtain ⟨hm, h1, h2⟩ := segAt_mem _ _ _ hs
          have hin := seg_inside h hm
          split
          · rename_i hk
            have := (copy_exact h hm (by simpa using hk)).1
            exact ⟨by omega, by omega⟩
          · exact ⟨by omega, by omega⟩
        · exact ⟨Nat.le_refl _, hss⟩

/-! ## Isolation -/

theorem step_outside {y whole len start stop st a}
    (h : inRegion whole len start stop a.ln = false) : step y whole len start stop st a = st := by
  simp [step, h]

theorem foldl_inRegion (y whole : Bool) (len start stop : Nat) :
    ∀ (al : List ALine) (st : St),
      al.foldl (step y whole len start stop) st =
        (al.filter (fun a => inRegion whole len start stop a.ln)).foldl (step y whole len start stop) st
  | [], _ => rfl
  | a :: al, st => by
    cases ha : inRegion whole len start stop a.ln with
    | false => simp [List.filter_cons, ha, step_outside ha, foldl_inRegion y whole len start stop al st]
    | true => simp [List.filter_cons, ha, foldl_inRegion y whole len start stop al]

/-- The view's text and map are a function of the annotated lines inside the region: no line
outside it, of another instrument or of none, can change them. -/
theorem assemble_local (y whole : Bool) (len start stop : Nat) (al al' : List ALine)
    (h : al.filter (fun a => inRegion whole len start stop a.ln) =
         al'.filter (fun a => inRegion whole len start stop a.ln)) :
    assemble y whole len start stop al = assemble y whole len start stop al' := by
  unfold assemble
  rw [foldl_inRegion y whole len start stop al, foldl_inRegion y whole len start stop al', h]

/-- A line's cleaning is decided on its page alone. -/
theorem annotate_pages (t : List Nat) (y : Bool) :
    annotate t y = (pages (lines t)).flatMap (classifyPage y) := rfl

/-! ## Semantic stability under re-segmentation -/

/-- A region's view is a function of the text, its interval and the year: re-segmenting
the rest of the issue (refining an unresolved region, say) leaves it unchanged. -/
theorem region_view_stable (t : List Nat) (rs rs' : List Region) (i j : Nat) (y : Bool)
    (r r' : Region) (h : rs[i]? = some r) (h' : rs'[j]? = some r') (hs : r.start = r'.start)
    (he : r.stop = r'.stop) : regionView t rs i y = regionView t rs' j y := by
  simp [regionView, h, h', hs, he]

/-! ## The partition -/

theorem partition_classes {n starts rs} (h : partWf n starts rs = true) {r : Region}
    (hr : r ∈ rs) :
    1 ≤ r.cls ∧ r.cls ≤ 7 ∧
    (r.cls = 1 → r.key = true ∧ bit r.ev 0 = true ∧ bit r.ev 1 = true ∧
                 (bit r.ev 2 || bit r.ev 3 || bit r.ev 4) = true ∧ r.why = 0) ∧
    (r.cls = 7 → r.why ≠ 0) ∧
    (r.cls ≠ 1 → r.cls ≠ 7 → r.ev = 0 ∧ r.why = 0) := by
  simp only [partWf, Bool.and_eq_true, List.all_eq_true] at h
  have hc := (h.2 r hr).1.1.2
  simp only [classOk, Bool.and_eq_true, decide_eq_true_eq] at hc
  refine ⟨hc.1.1, hc.1.2, fun h1 => ?_, fun h7 => ?_, fun h1 h7 => ?_⟩
  · have := hc.2; simp [h1] at this; exact ⟨this.1.1.1.1, this.1.1.1.2, this.1.1.2, by simpa using this.1.2, this.2⟩
  · have := hc.2; simp [h7] at this; exact this
  · have := hc.2; simp [h1, h7] at this; exact this

theorem partition_boundaries {n starts rs} (h : partWf n starts rs = true) {r : Region}
    (hr : r ∈ rs) :
    r.start ≤ r.stop ∧ (r.start = n ∨ r.start ∈ starts) ∧ (r.stop = n ∨ r.stop ∈ starts) := by
  simp only [partWf, Bool.and_eq_true, List.all_eq_true] at h
  have := h.2 r hr
  simp only [Bool.and_eq_true, decide_eq_true_eq, Bool.or_eq_true, beq_iff_eq,
    List.elem_eq_mem] at this
  exact ⟨this.1.1.1, this.1.2, this.2⟩

end CikIngest
