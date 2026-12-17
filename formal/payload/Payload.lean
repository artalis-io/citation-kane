/-
Payload fidelity (A2c.6 A1-A3; docs/design/a2c6-transformation-integrity.md § 7, F1 and F2):
cik_pl_read and cik_pl_render (src/payload/payload.c) against PayloadDefs.lean.

The C is tied to the model by PayloadData.lean (`decide`, no axioms): every left token,
separator and right token of a small synthetic vocabulary, with and without the synthetic
lexicon (loaded by the real cik_pl_lexicon_load), two spans around a footnote, several
breaks, spans that split tokens, gaps, absent fields, a span past the text, overlapping spans,
and fields past the 64-join bound (`pairTable1`, `pairTable2`, `fieldTable`, `overflowTable`,
with `coverage`); and by PayloadRun.lean (100,000 random fields run against the model).

Proved for every text, field and lexicon:
  * F1, payload conservation: undoing the joins of the rendering, each join's view bytes
    inserted at its offset (as test_recovery does), gives the view's tokens with every stored
    join's bytes between them and a single space at every other break (`conservation`), for
    every field whose spans are in order; the C refuses any other field as ambiguous
    (`unordered_ambiguous`), and `overlap_witness` shows why: read without that check,
    rendering meets a join at another break with the same offsets;
    the rendering is a function of the bytes inside the field's spans and the joins
    (`render_local`);
  * F2, join justification: every stored join is the classification of its break
    (`join_classified`); KEEP_HYPHEN only with a hyphen before the break and digits on both
    sides, or the lexicon's hyphenated form in at least 2 issues and the joined form in none
    (`keep_justified`, `join_keep`); DROP_HYPHEN only with the joined form in at least 2 issues,
    the hyphenated one in none, and a lower-case continuation (`drop_justified`, `join_drop`);
    NONE only for a slash between alphanumerics (`none_justified`, `join_none`); a suspended
    hyphen only before a comma or a coordinating word (`suspended_justified`); when both forms
    are attested, frequency does not decide (`both_attested_undecided`, `join_frequency`);
    without a lexicon nothing is dropped and nothing kept but by the characters
    (`no_lexicon`); an undecided join or a passed bound makes the payload ambiguous
    (`ambiguous_iff`, `undecided_ambiguous`), an exact payload has only suspended hyphens
    (`exact_source`). That an ambiguous payload is never applied is formal/qualify's
    (`payload_blocks`).

Trust assumptions (README.md): the lexicon's counts are data; the models prove the reading's
logic, not that its rules read every hyphen as the law means it.
-/
import PayloadData
namespace CikPayload

set_option maxHeartbeats 0
set_option maxRecDepth 100000

/-! ## The tables (decide, no axioms) -/

theorem pairTable1 : pairRows1.all (checkRowWith lexicon) = true := by decide +kernel
theorem pairTable2 : pairRows2.all (checkRowWith lexicon) = true := by decide +kernel
theorem fieldTable : fieldRows.all (checkRowWith lexicon) = true := by decide +kernel
theorem overflowTable : overflowRows.all (checkRowWith lexicon) = true := by decide +kernel

def rowPayload (r : List Nat) : Option Payload :=
  match parseRow r with
  | some (_, _, _, p, _) => some p
  | none => none

def reaches (rows : List (List Nat)) (f : Payload → Bool) : Bool :=
  rows.any (fun r => match rowPayload r with | some p => f p | none => false)

/-- The tables reach every reason, both deciders, every class and the bound. -/
theorem coverage :
    pairRows1.length + pairRows2.length + fieldRows.length + overflowRows.length = 1191 ∧
    [SUSPENDED, KEEP, DROP, NONE, UNDECIDED].all (fun r =>
      reaches (pairRows1 ++ fieldRows) (fun p => p.joins.any (fun j => j.reason == r))) = true ∧
    [0, 1].all (fun b => reaches pairRows1 (fun p => p.joins.any (fun j => j.reason == KEEP && j.by_ == b))) = true ∧
    [EXACT, VERIFIED, AMBIGUOUS].all (fun c => reaches pairRows1 (fun p => p.cls == c)) = true ∧
    reaches overflowRows (fun p => p.overflow) = true := by
  decide +kernel

/-! ## F2: the classification of a break -/

theorem keep_justified {t : Bytes} {lx : Lexicon} {lb le rb re : Nat}
    (h : (classify t lx lb le rb re).reason = KEEP) :
    2 ≤ le - lb ∧ at' t (le - 1) = 45 ∧
    (((classify t lx lb le rb re).by_ = 0 ∧ isDigit (at' t (le - 2)) = true ∧
        sLead t rb re < re ∧ isDigit (at' t (sLead t rb re)) = true) ∨
     ((classify t lx lb le rb re).by_ = 1 ∧
        (classify t lx lb le rb re).kept =
          issues lx (slice t (sLead t lb (le - 1)) (le - 1) ++ [45] ++ slice t rb (sTail t rb re)) ∧
        (classify t lx lb le rb re).dropped =
          issues lx (slice t (sLead t lb (le - 1)) (le - 1) ++ slice t rb (sTail t rb re)) ∧
        MIN_ISSUES ≤ (classify t lx lb le rb re).kept ∧ (classify t lx lb le rb re).dropped = 0)) := by
  have e2 : le - 1 - 1 = le - 2 := by omega
  revert h
  unfold classify
  simp only []
  repeat' split
  all_goals intro h
  all_goals simp_all [KEEP, DROP, NONE, SPACE, SUSPENDED, UNDECIDED]

theorem drop_justified {t : Bytes} {lx : Lexicon} {lb le rb re : Nat}
    (h : (classify t lx lb le rb re).reason = DROP) :
    2 ≤ le - lb ∧ at' t (le - 1) = 45 ∧ (classify t lx lb le rb re).by_ = 1 ∧
    (classify t lx lb le rb re).kept =
      issues lx (slice t (sLead t lb (le - 1)) (le - 1) ++ [45] ++ slice t rb (sTail t rb re)) ∧
    (classify t lx lb le rb re).dropped =
      issues lx (slice t (sLead t lb (le - 1)) (le - 1) ++ slice t rb (sTail t rb re)) ∧
    MIN_ISSUES ≤ (classify t lx lb le rb re).dropped ∧ (classify t lx lb le rb re).kept = 0 ∧
    lowerStart t rb (sTail t rb re) = true := by
  revert h
  unfold classify
  simp only []
  repeat' split
  all_goals intro h
  all_goals simp_all [KEEP, DROP, NONE, SPACE, SUSPENDED, UNDECIDED]

theorem none_justified {t : Bytes} {lx : Lexicon} {lb le rb re : Nat}
    (h : (classify t lx lb le rb re).reason = NONE) :
    2 ≤ le - lb ∧ at' t (le - 1) = 47 ∧ alnum (at' t (le - 2)) = true ∧ alnum (at' t rb) = true := by
  have e2 : le - 1 - 1 = le - 2 := by omega
  revert h
  unfold classify
  simp only []
  repeat' split
  all_goals intro h
  all_goals simp_all [KEEP, DROP, NONE, SPACE, SUSPENDED, UNDECIDED]

theorem suspended_justified {t : Bytes} {lx : Lexicon} {lb le rb re : Nat}
    (h : (classify t lx lb le rb re).reason = SUSPENDED) :
    2 ≤ le - lb ∧ at' t (le - 1) = 45 ∧ (at' t rb = 44 ∨ coordinating t rb re = true) := by
  revert h
  unfold classify
  simp only []
  repeat' split
  all_goals intro h
  all_goals simp_all [KEEP, DROP, NONE, SPACE, SUSPENDED, UNDECIDED]

theorem both_attested_undecided {t : Bytes} {lx : Lexicon} {lb le rb re : Nat}
    (hb : (classify t lx lb le rb re).by_ = 1) (hk : 0 < (classify t lx lb le rb re).kept)
    (hd : 0 < (classify t lx lb le rb re).dropped) :
    (classify t lx lb le rb re).reason = UNDECIDED := by
  revert hb hk hd
  unfold classify
  simp only []
  repeat' split
  all_goals intro hb hk hd
  all_goals simp_all [KEEP, DROP, NONE, SPACE, SUSPENDED, UNDECIDED]
  all_goals omega

theorem classify_reason (t : Bytes) (lx : Lexicon) (lb le rb re : Nat) :
    (classify t lx lb le rb re).reason = SPACE ∨ (classify t lx lb le rb re).reason = SUSPENDED ∨
    (classify t lx lb le rb re).reason = KEEP ∨ (classify t lx lb le rb re).reason = DROP ∨
    (classify t lx lb le rb re).reason = NONE ∨ (classify t lx lb le rb re).reason = UNDECIDED := by
  unfold classify
  simp only []
  repeat' split
  all_goals simp [KEEP, DROP, NONE, SPACE, SUSPENDED, UNDECIDED]

theorem no_lexicon {t : Bytes} {lb le rb re : Nat} :
    (classify t [] lb le rb re).reason ≠ DROP ∧
    ((classify t [] lb le rb re).reason = KEEP → (classify t [] lb le rb re).by_ = 0) := by
  have hi : ∀ f, issues [] f = 0 := by intro f; unfold issues; split <;> simp
  unfold classify
  simp only []
  repeat' split
  all_goals simp_all [KEEP, DROP, NONE, SPACE, SUSPENDED, UNDECIDED, MIN_ISSUES]


/-! ## The walk's tokens are in order -/

/-- tokens in text order from lo, each non-empty -/
def Chain : Nat → List Tk → Prop
  | _, [] => True
  | lo, k :: ks => lo ≤ k.b ∧ k.b < k.e ∧ Chain k.e ks

/-- spans in order from lo, none reversed -/
def Ordered : Nat → List (Nat × Nat) → Prop
  | _, [] => True
  | lo, (b, e) :: sp => lo ≤ b ∧ b ≤ e ∧ Ordered e sp

theorem chain_mono {lo lo' : Nat} (h : lo' ≤ lo) : ∀ {ks : List Tk}, Chain lo ks → Chain lo' ks
  | [], _ => trivial
  | _ :: _, ⟨h1, h2, h3⟩ => ⟨Nat.le_trans h h1, h2, h3⟩

theorem chain_append {m : Nat} : ∀ {lo : Nat} {xs ys : List Tk}, lo ≤ m → Chain lo xs →
    (∀ k ∈ xs, k.e ≤ m) → Chain m ys → Chain lo (xs ++ ys)
  | _, [], _, hl, _, _, hy => chain_mono hl hy
  | _, x :: _, _, _, ⟨h1, h2, h3⟩, hb, hy =>
    ⟨h1, h2, chain_append (hb x (List.mem_cons_self ..)) h3
      (fun k hk => hb k (List.mem_cons_of_mem _ hk)) hy⟩

theorem tokEnd_ge (t : Bytes) (e : Nat) : ∀ (f q : Nat), q ≤ tokEnd t e f q
  | 0, _ => Nat.le_refl _
  | f + 1, q => by
    unfold tokEnd
    split
    · exact Nat.le_trans (Nat.le_succ q) (tokEnd_ge t e f (q + 1))
    · exact Nat.le_refl _

theorem tokEnd_le (t : Bytes) (e : Nat) : ∀ (f q : Nat), q ≤ e → tokEnd t e f q ≤ e
  | 0, _, h => h
  | f + 1, q, h => by
    unfold tokEnd
    split
    · rename_i hc
      simp only [Bool.and_eq_true, decide_eq_true_eq] at hc
      exact tokEnd_le t e f (q + 1) hc.1
    · exact h

theorem tokEnd_gt (t : Bytes) (e f q : Nat) (hq : q < e) (hw : isWs (at' t q) = false) :
    q < tokEnd t e (f + 1) q := by
  unfold tokEnd
  have : (decide (q < e) && !isWs (at' t q)) = true := by simp [hq, hw]
  simp only [this, if_true]
  exact Nat.lt_of_lt_of_le (Nat.lt_succ_self q) (tokEnd_ge t e f (q + 1))

theorem spanToks_chain (t : Bytes) (e : Nat) : ∀ (f p : Nat) (l : Bool),
    Chain p (spanToks t e f p l) ∧ ∀ k ∈ spanToks t e f p l, k.e ≤ e
  | 0, _, _ => ⟨trivial, by simp [spanToks]⟩
  | f + 1, p, l => by
    unfold spanToks
    by_cases hp : p < e
    · simp only [hp, if_true]
      split
      · obtain ⟨h1, h2⟩ := spanToks_chain t e f (p + 1) (l || isLine (at' t p))
        exact ⟨chain_mono (Nat.le_succ p) h1, h2⟩
      · rename_i hw
        have hw' : isWs (at' t p) = false := by simpa using hw
        have hfuel : e - p = (e - p - 1) + 1 := by omega
        have hgt : p < tokEnd t e (e - p) p := by
          rw [hfuel]; exact tokEnd_gt t e _ p hp hw'
        have hle : tokEnd t e (e - p) p ≤ e := tokEnd_le t e _ p (Nat.le_of_lt hp)
        obtain ⟨h1, h2⟩ := spanToks_chain t e f (tokEnd t e (e - p) p) false
        refine ⟨⟨Nat.le_refl p, hgt, h1⟩, ?_⟩
        intro k hk
        simp only [List.mem_cons] at hk
        rcases hk with hk | hk
        · subst hk; exact hle
        · exact h2 k hk
    · simp only [hp, if_false]
      exact ⟨trivial, by simp⟩

theorem walkGo_chain (t : Bytes) (n : Nat) : ∀ (sp : List (Nat × Nat)) (lo : Nat) (s : Bool),
    Ordered lo sp → Chain lo (walkGo t n sp s) ∧ ∀ k ∈ walkGo t n sp s, k.e ≤ n
  | [], _, _, _ => ⟨trivial, by simp [walkGo]⟩
  | (b, e) :: sp, lo, s, ⟨h1, h2, h3⟩ => by
    unfold walkGo
    simp only []
    obtain ⟨c1, c2⟩ := spanToks_chain t (min e n) (min e n - b + 1) b s
    obtain ⟨c3, c4⟩ := walkGo_chain t n sp e (s || !(spanToks t (min e n) (min e n - b + 1) b s).isEmpty) h3
    refine ⟨chain_append (Nat.le_trans h1 h2) (chain_mono h1 c1)
      (fun k hk => Nat.le_trans (c2 k hk) (Nat.min_le_left e n)) c3, ?_⟩
    intro k hk
    rcases List.mem_append.mp hk with hk | hk
    · exact Nat.le_trans (c2 k hk) (Nat.min_le_right e n)
    · exact c4 k hk

theorem walk_chain (t : Bytes) (n : Nat) (sp : List (Nat × Nat)) (h : Ordered 0 sp) :
    Chain 0 (walk t n sp) ∧ ∀ k ∈ walk t n sp, k.e ≤ n :=
  walkGo_chain t n sp 0 false h


/-! ## Render meets the stored joins in order -/

/-- the rendering by decisions: a stored join's step, or a space -/
def renderD (t : Bytes) : Tk → List Tk → List (Option Join) → Bytes → Bytes
  | _, [], _, acc => acc
  | _, k :: ks, some j :: ds, acc => renderD t k ks ds (joinStep acc j.reason ++ tok t k)
  | _, k :: ks, none :: ds, acc => renderD t k ks ds (acc ++ [32] ++ tok t k)
  | _, k :: ks, [], acc => renderD t k ks [] (acc ++ [32] ++ tok t k)

theorem decide1_line {t : Bytes} {lx : Lexicon} {p k : Tk} (h : (decide1 t lx p k).reason ≠ SPACE) :
    k.line = true := by
  unfold decide1 at h
  cases hk : k.line
  · simp [hk] at h
  · rfl

theorem readD_left (t : Bytes) (lx : Lexicon) : ∀ (ks : List Tk) (p : Tk) (len cnt : Nat) (ovf : Bool),
    Chain p.e ks → ∀ j ∈ (readD t lx p ks len cnt ovf).filterMap id, p.e ≤ j.left
  | [], _, _, _, _, _ => by simp [readD]
  | k :: ks, p, len, cnt, ovf, ⟨h1, h2, h3⟩ => by
    intro j hj
    unfold readD at hj
    simp only [] at hj
    split at hj
    · simp only [List.filterMap_cons, id] at hj
      have := readD_left t lx ks k _ _ _ h3 j hj
      omega
    · simp only [List.filterMap_cons, id, List.mem_cons] at hj
      rcases hj with hj | hj
      · subst hj; exact Nat.le_refl _
      · have := readD_left t lx ks k _ _ _ h3 j hj
        omega

theorem render_matches (t : Bytes) (lx : Lexicon) : ∀ (ks : List Tk) (p : Tk) (len cnt : Nat) (ovf : Bool)
    (acc : Bytes), Chain p.e ks →
    renderGo t p ks ((readD t lx p ks len cnt ovf).filterMap id) acc =
      renderD t p ks (readD t lx p ks len cnt ovf) acc
  | [], _, _, _, _, _, _ => by simp [readD, renderGo, renderD]
  | k :: ks, p, len, cnt, ovf, acc, ⟨h1, h2, h3⟩ => by
    unfold readD
    simp only []
    split
    · simp only [List.filterMap_cons, id]
      rw [renderD]
      rw [← render_matches t lx ks k _ _ _ _ h3]
      generalize hjs : (readD t lx k ks (len + 1 + (k.e - k.b)) cnt _).filterMap id = js
      have hl : ∀ j ∈ js, k.e ≤ j.left := by
        rw [← hjs]; exact readD_left t lx ks k _ _ _ h3
      cases js with
      | nil => rfl
      | cons j js' =>
        have := hl j (List.mem_cons_self ..)
        have hne : (k.line && j.left == p.e && j.right == k.b) = false := by
          have : j.left ≠ p.e := by omega
          simp [this]
        simp only [renderGo, hne, Bool.false_eq_true, if_false]
    · rename_i hc
      simp only [List.filterMap_cons, id]
      rw [renderD]
      have hsp : (decide1 t lx p k).reason ≠ SPACE := by
        intro hs; simp [hs] at hc
      have hline := decide1_line hsp
      simp only [renderGo, hline, beq_self_eq_true, Bool.and_self, if_true]
      exact render_matches t lx ks k _ _ _ _ h3



theorem at'_eq {t : Bytes} {i : Nat} (h : i < t.length) : at' t i = t[i] := by
  simp [at', List.getD_eq_getElem?_getD, h]

theorem slice_prefix {X Y : Bytes} {pos : Nat} (h : pos ≤ X.length) :
    slice (X ++ Y) pos X.length = X.drop pos := by
  unfold slice
  rw [List.drop_append_of_le_length h]
  exact List.take_left' (by simp)

theorem slice_length {t : Bytes} {b e : Nat} (h : e ≤ t.length) : (slice t b e).length = e - b := by
  unfold slice; simp; omega

theorem slice_cons {t : Bytes} {b e : Nat} (hb : b < t.length) (he : b < e) :
    slice t b e = at' t b :: slice t (b + 1) e := by
  unfold slice
  have : e - b = (e - (b + 1)) + 1 := by omega
  rw [this, List.drop_eq_getElem_cons hb, List.take_succ_cons, at'_eq hb]

theorem slice_snoc {t : Bytes} {b e : Nat} (hb : b < e) (he : e ≤ t.length) :
    slice t b e = slice t b (e - 1) ++ [at' t (e - 1)] := by
  unfold slice
  have h1 : e - b = (e - 1 - b) + 1 := by omega
  rw [h1, List.take_succ]
  congr
  have hi : e - 1 - b < (t.drop b).length := by simp; omega
  rw [List.getElem?_eq_getElem hi]
  simp only [List.getElem_drop, Option.toList_some]
  rw [at'_eq (by omega)]
  congr 2
  omega


/-! ## Undoing the joins -/

theorem origD_append (t : Bytes) : ∀ (ks : List Tk) (p : Tk) (ds : List (Option Join)) (X Y : Bytes),
    origD t p ks ds (X ++ Y) = X ++ origD t p ks ds Y
  | [], _, _, _, _ => by simp [origD]
  | k :: ks, p, ds, X, Y => by
    cases ds with
    | nil => simp only [origD]; rw [← origD_append t ks k [] X]; simp
    | cons d ds =>
      cases d with
      | none => simp only [origD]; rw [← origD_append t ks k ds X]; simp
      | some j => simp only [origD]; rw [← origD_append t ks k ds X]; simp

theorem joinStep_prefix (X Z : Bytes) (r : Nat) (hz : Z ≠ []) :
    ∃ Z', joinStep (X ++ Z) r = X ++ Z' := by
  unfold joinStep
  split
  · exact ⟨Z, rfl⟩
  · split
    · exact ⟨Z.dropLast, List.dropLast_append_of_ne_nil hz⟩
    · exact ⟨Z ++ [32], by simp⟩

theorem renderD_prefix (t : Bytes) : ∀ (ks : List Tk) (p : Tk) (ds : List (Option Join)) (X Z : Bytes),
    Z ≠ [] → (∀ k ∈ ks, tok t k ≠ []) → ∃ Y, renderD t p ks ds (X ++ Z) = X ++ Y
  | [], _, _, X, Z, _, _ => ⟨Z, by simp [renderD]⟩
  | k :: ks, _, ds, X, Z, hz, ht => by
    have htk : tok t k ≠ [] := ht k (List.mem_cons_self ..)
    have ht' : ∀ k ∈ ks, tok t k ≠ [] := fun k' hk => ht k' (List.mem_cons_of_mem _ hk)
    cases ds with
    | nil =>
      simp only [renderD]
      rw [show X ++ Z ++ [32] ++ tok t k = X ++ (Z ++ [32] ++ tok t k) by simp]
      exact renderD_prefix t ks k [] X _ (by simp [htk]) ht'
    | cons d ds =>
      cases d with
      | none =>
        simp only [renderD]
        rw [show X ++ Z ++ [32] ++ tok t k = X ++ (Z ++ [32] ++ tok t k) by simp]
        exact renderD_prefix t ks k ds X _ (by simp [htk]) ht'
      | some j =>
        simp only [renderD]
        obtain ⟨Z', hz'⟩ := joinStep_prefix X Z j.reason hz
        rw [hz', List.append_assoc]
        exact renderD_prefix t ks k ds X _ (by simp [htk]) ht'

theorem decide1_reason (t : Bytes) (lx : Lexicon) (p k : Tk) :
    (decide1 t lx p k).reason = SPACE ∨ (decide1 t lx p k).reason = SUSPENDED ∨
    (decide1 t lx p k).reason = KEEP ∨ (decide1 t lx p k).reason = DROP ∨
    (decide1 t lx p k).reason = NONE ∨ (decide1 t lx p k).reason = UNDECIDED := by
  unfold decide1
  split
  · unfold classify
    simp only []
    repeat' split
    all_goals simp [KEEP, DROP, NONE, SPACE, SUSPENDED, UNDECIDED]
  · simp

theorem decide1_drop {t : Bytes} {lx : Lexicon} {p k : Tk} (h : (decide1 t lx p k).reason = DROP) :
    2 ≤ p.e - p.b ∧ at' t (p.e - 1) = 45 := by
  revert h
  unfold decide1
  split
  · unfold classify
    simp only []
    repeat' split
    all_goals intro h
    all_goals simp_all [KEEP, DROP, NONE, SPACE, SUSPENDED, UNDECIDED]
  · simp [SPACE, DROP]

/-- tokens inside the text -/
def Inside (t : Bytes) (ks : List Tk) : Prop := ∀ k ∈ ks, k.e ≤ t.length

theorem tok_ne_nil {t : Bytes} {k : Tk} (h1 : k.b < k.e) (h2 : k.e ≤ t.length) : tok t k ≠ [] := by
  intro h
  have := slice_length (b := k.b) h2
  unfold tok at h
  rw [h] at this
  simp at this
  omega

theorem chain_tok_ne_nil {t : Bytes} : ∀ {lo : Nat} {ks : List Tk}, Chain lo ks → Inside t ks →
    ∀ k ∈ ks, tok t k ≠ []
  | _, [], _, _ => by simp
  | _, k :: ks, ⟨_, h2, h3⟩, hi => by
    intro k' hk'
    rcases List.mem_cons.mp hk' with hk | hk
    · subst hk; exact tok_ne_nil h2 (hi _ (List.mem_cons_self ..))
    · exact chain_tok_ne_nil h3 (fun k hk => hi k (List.mem_cons_of_mem _ hk)) k' hk

theorem undo_main (t : Bytes) (lx : Lexicon) : ∀ (ks : List Tk) (p : Tk) (A : Bytes) (pos len cnt : Nat)
    (ovf : Bool), Chain p.e ks → Inside t ks → p.b < p.e → p.e ≤ t.length →
    len = A.length + (p.e - p.b) → pos ≤ A.length →
    undoGo t (renderD t p ks (readD t lx p ks len cnt ovf) (A ++ tok t p)) pos
        ((readD t lx p ks len cnt ovf).filterMap id) =
      A.drop pos ++ origD t p ks (readD t lx p ks len cnt ovf) (tok t p)
  | [], p, A, pos, _, _, _, _, _, _, _, _, hpos => by
    simp [readD, renderD, undoGo, origD, List.drop_append_of_le_length hpos]
  | k :: ks, p, A, pos, len, cnt, ovf, ⟨h1, h2, h3⟩, hin, hp1, hp2, hlen, hpos => by
    have hin' : Inside t ks := fun k' hk => hin k' (List.mem_cons_of_mem _ hk)
    have hk2 : k.e ≤ t.length := hin k (List.mem_cons_self ..)
    have hktok : (tok t k).length = k.e - k.b := slice_length hk2
    have hptok : (tok t p).length = p.e - p.b := slice_length hp2
    have hall : ∀ k' ∈ ks, tok t k' ≠ [] := chain_tok_ne_nil h3 hin'
    have hkne : tok t k ≠ [] := tok_ne_nil h2 hk2
    unfold readD
    simp only []
    split
    · -- a single space
      simp only [List.filterMap_cons, id, renderD, origD]
      have := undo_main t lx ks k (A ++ tok t p ++ [32]) pos (len + 1 + (k.e - k.b)) cnt
        (ovf || (decide1 t lx p k).reason != SPACE) h3 hin' h2 hk2 (by simp; omega) (by simp; omega)
      rw [this, origD_append t ks k _ (tok t p ++ [32]) (tok t k)]
      simp [List.drop_append_of_le_length hpos]
    · rename_i hc
      have hsp : (decide1 t lx p k).reason ≠ SPACE := by intro hs; simp [hs] at hc
      simp only [List.filterMap_cons, id, renderD, origD, undoGo]
      rw [origD_append t ks k _ (tok t p ++ slice t p.e k.b) (tok t k)]
      rcases decide1_reason t lx p k with hr | hr | hr | hr | hr | hr
      · exact absurd hr hsp
      · -- SUSPENDED: one space
        subst hlen
        have ih := undo_main t lx ks k (A ++ tok t p ++ [32]) (A ++ tok t p ++ [32]).length
          ((A ++ tok t p ++ [32]).length + (k.e - k.b)) (cnt + 1) ovf h3 hin' h2 hk2 rfl (Nat.le_refl _)
        obtain ⟨Y, hY⟩ := renderD_prefix t ks k (readD t lx k ks ((A ++ tok t p ++ [32]).length + (k.e - k.b)) (cnt + 1) ovf)
          (A ++ tok t p) ([32] ++ tok t k) (by simp) hall
        simp only [hr, SUSPENDED, KEEP, DROP, NONE, UNDECIDED, joinStep, joinWidth, joinFrom] at ih hY ⊢
        simp at ih hY ⊢
        rw [hptok] at ih hY
        simp only [Nat.add_assoc] at ih hY ⊢
        rw [ih, hY]
        have hs := slice_prefix (X := A ++ tok t p) (Y := Y) (pos := pos) (by simp; omega)
        simp only [List.append_assoc, List.length_append, hptok] at hs
        rw [hs]
        simp [List.drop_append_of_le_length hpos]
      · -- KEEP: nothing between the tokens
        subst hlen
        have ih := undo_main t lx ks k (A ++ tok t p) (A ++ tok t p).length
          ((A ++ tok t p).length + (k.e - k.b)) (cnt + 1) ovf h3 hin' h2 hk2 rfl (Nat.le_refl _)
        obtain ⟨Y, hY⟩ := renderD_prefix t ks k (readD t lx k ks ((A ++ tok t p).length + (k.e - k.b)) (cnt + 1) ovf)
          (A ++ tok t p) (tok t k) hkne hall
        simp only [hr, SUSPENDED, KEEP, DROP, NONE, UNDECIDED, joinStep, joinWidth, joinFrom] at ih hY ⊢
        simp at ih hY ⊢
        rw [hptok] at ih hY
        simp only [Nat.add_assoc] at ih hY ⊢
        rw [ih, hY]
        have hs := slice_prefix (X := A ++ tok t p) (Y := Y) (pos := pos) (by simp; omega)
        simp only [List.append_assoc, List.length_append, hptok] at hs
        rw [hs]
        simp [List.drop_append_of_le_length hpos]
      · -- DROP: the hyphen removed
        obtain ⟨hd1, hd2⟩ := decide1_drop hr
        have htp : tok t p = slice t p.b (p.e - 1) ++ [45] := by
          unfold tok; rw [slice_snoc hp1 hp2, hd2]
        have hP : (slice t p.b (p.e - 1)).length = p.e - 1 - p.b := slice_length (by omega)
        have hcons : slice t (p.e - 1) k.b = 45 :: slice t p.e k.b := by
          rw [slice_cons (by omega) (by omega), hd2]
          congr 2
          omega
        subst hlen
        have ih := undo_main t lx ks k (A ++ slice t p.b (p.e - 1)) (A ++ slice t p.b (p.e - 1)).length
          ((A ++ slice t p.b (p.e - 1)).length + (k.e - k.b)) (cnt + 1) ovf h3 hin' h2 hk2 rfl (Nat.le_refl _)
        obtain ⟨Y, hY⟩ := renderD_prefix t ks k
          (readD t lx k ks ((A ++ slice t p.b (p.e - 1)).length + (k.e - k.b)) (cnt + 1) ovf)
          (A ++ slice t p.b (p.e - 1)) (tok t k) hkne hall
        have e3 : A.length + (p.e - p.b) - 1 = (A ++ slice t p.b (p.e - 1)).length := by simp [hP]; omega
        simp only [hr, SUSPENDED, KEEP, DROP, NONE, UNDECIDED, joinStep, joinWidth, joinFrom] at ih hY ⊢
        simp only [show ((4 : Nat) == 3 || 4 == 5) = false from rfl, show ((4 : Nat) == 2 || 4 == 6) = false from rfl,
          Bool.false_eq_true, if_false, Nat.add_zero] at ⊢
        have hdl : (A ++ tok t p).dropLast = A ++ slice t p.b (p.e - 1) := by
          rw [htp, ← List.append_assoc, List.dropLast_concat]
        rw [hdl, e3]
        simp only [show ((4 : Nat) == 4) = true from rfl, if_true]
        rw [ih, hY, hcons]
        have hs := slice_prefix (X := A ++ slice t p.b (p.e - 1)) (Y := Y) (pos := pos) (by simp; omega)
        rw [hs, htp]
        simp [List.drop_append_of_le_length hpos]
      · -- NONE: nothing between the tokens
        subst hlen
        have ih := undo_main t lx ks k (A ++ tok t p) (A ++ tok t p).length
          ((A ++ tok t p).length + (k.e - k.b)) (cnt + 1) ovf h3 hin' h2 hk2 rfl (Nat.le_refl _)
        obtain ⟨Y, hY⟩ := renderD_prefix t ks k (readD t lx k ks ((A ++ tok t p).length + (k.e - k.b)) (cnt + 1) ovf)
          (A ++ tok t p) (tok t k) hkne hall
        simp only [hr, SUSPENDED, KEEP, DROP, NONE, UNDECIDED, joinStep, joinWidth, joinFrom] at ih hY ⊢
        simp at ih hY ⊢
        rw [hptok] at ih hY
        simp only [Nat.add_assoc] at ih hY ⊢
        rw [ih, hY]
        have hs := slice_prefix (X := A ++ tok t p) (Y := Y) (pos := pos) (by simp; omega)
        simp only [List.append_assoc, List.length_append, hptok] at hs
        rw [hs]
        simp [List.drop_append_of_le_length hpos]
      · -- UNDECIDED: one space
        subst hlen
        have ih := undo_main t lx ks k (A ++ tok t p ++ [32]) (A ++ tok t p ++ [32]).length
          ((A ++ tok t p ++ [32]).length + (k.e - k.b)) (cnt + 1) ovf h3 hin' h2 hk2 rfl (Nat.le_refl _)
        obtain ⟨Y, hY⟩ := renderD_prefix t ks k (readD t lx k ks ((A ++ tok t p ++ [32]).length + (k.e - k.b)) (cnt + 1) ovf)
          (A ++ tok t p) ([32] ++ tok t k) (by simp) hall
        simp only [hr, SUSPENDED, KEEP, DROP, NONE, UNDECIDED, joinStep, joinWidth, joinFrom] at ih hY ⊢
        simp at ih hY ⊢
        rw [hptok] at ih hY
        simp only [Nat.add_assoc] at ih hY ⊢
        rw [ih, hY]
        have hs := slice_prefix (X := A ++ tok t p) (Y := Y) (pos := pos) (by simp; omega)
        simp only [List.append_assoc, List.length_append, hptok] at hs
        rw [hs]
        simp [List.drop_append_of_le_length hpos]


/-! ## F1, payload conservation -/

theorem orderedB_iff : ∀ {lo : Nat} {sp : List (Nat × Nat)}, orderedB lo sp = true ↔ Ordered lo sp
  | _, [] => by simp [orderedB, Ordered]
  | lo, (b, e) :: sp => by
    simp only [orderedB, Ordered, Bool.and_eq_true, decide_eq_true_eq]
    rw [orderedB_iff]
    constructor
    · rintro ⟨⟨h1, h2⟩, h3⟩; exact ⟨h1, h2, h3⟩
    · rintro ⟨h1, h2, h3⟩; exact ⟨⟨h1, h2⟩, h3⟩

theorem read_ordered {t : Bytes} {n : Nat} {sp : List (Nat × Nat)} {lx : Lexicon} (h : orderedB 0 sp = true) :
    read t n sp lx = readRaw t n sp lx := by
  simp [read, h]

/-- The C refuses a field whose spans are out of order or overlap: the order `conservation`
needs (`overlap_witness`) is enforced, not assumed. -/
theorem unordered_ambiguous (t : Bytes) (n : Nat) (sp : List (Nat × Nat)) (lx : Lexicon) (h : ¬ Ordered 0 sp) :
    (read t n sp lx).cls = AMBIGUOUS ∧ (read t n sp lx).joins = [] := by
  have : orderedB 0 sp = false := by
    cases hb : orderedB 0 sp
    · rfl
    · exact absurd (orderedB_iff.mp hb) h
  simp [read, this]

theorem read_cls (t : Bytes) (n : Nat) (sp : List (Nat × Nat)) (lx : Lexicon) :
    (read t n sp lx).cls = classOf (read t n sp lx).overflow (read t n sp lx).joins := by
  unfold read
  split
  · rfl
  · rfl


/-- Undoing the joins of the rendering (inserting each join's view bytes at its offset) gives
the view's tokens with each stored join's bytes between them and a single space at every other
break, for every text and every field whose spans are in order. -/
theorem conservation (t : Bytes) (n : Nat) (sp : List (Nat × Nat)) (lx : Lexicon) (hn : n ≤ t.length)
    (ho : Ordered 0 sp) :
    undo t (render t n sp (read t n sp lx).joins) (read t n sp lx).joins = orig t n sp lx := by
  obtain ⟨hc, hb⟩ := walk_chain t n sp ho
  rw [read_ordered (orderedB_iff.mpr ho)]
  unfold undo render readRaw orig decisions
  simp only []
  revert hc hb
  cases walk t n sp with
  | nil => intro _ _; simp [undoGo]
  | cons k ks =>
    intro hc hb
    obtain ⟨_, h2, h3⟩ := hc
    have hin : Inside t ks := fun k' hk => Nat.le_trans (hb k' (List.mem_cons_of_mem _ hk)) hn
    have hk : k.e ≤ t.length := Nat.le_trans (hb k (List.mem_cons_self ..)) hn
    simp only []
    rw [render_matches t lx ks k _ _ _ _ h3]
    have := undo_main t lx ks k [] 0 (k.e - k.b) 0 false h3 hin h2 hk (by simp) (Nat.le_refl _)
    simpa using this

/-! ## The rendering is a function of the view bytes and the joins -/

def InSpans (n : Nat) (sp : List (Nat × Nat)) (i : Nat) : Prop :=
  ∃ b e, (b, e) ∈ sp ∧ b ≤ i ∧ i < min e n

theorem tokEnd_congr {t t' : Bytes} {e : Nat} : ∀ (f q : Nat),
    (∀ i, q ≤ i → i < e → at' t i = at' t' i) → tokEnd t e f q = tokEnd t' e f q
  | 0, _, _ => rfl
  | f + 1, q, h => by
    unfold tokEnd
    by_cases hq : q < e
    · rw [h q (Nat.le_refl _) hq]
      split
      · exact tokEnd_congr f (q + 1) (fun i h1 h2 => h i (by omega) h2)
      · rfl
    · simp [hq]

theorem spanToks_congr {t t' : Bytes} {e : Nat} : ∀ (f p : Nat) (l : Bool),
    (∀ i, p ≤ i → i < e → at' t i = at' t' i) → spanToks t e f p l = spanToks t' e f p l
  | 0, _, _, _ => rfl
  | f + 1, p, l, h => by
    unfold spanToks
    by_cases hp : p < e
    · simp only [hp, if_true]
      rw [h p (Nat.le_refl _) hp]
      split
      · exact spanToks_congr f (p + 1) _ (fun i h1 h2 => h i (by omega) h2)
      · rw [tokEnd_congr (e - p) p h]
        have hge := tokEnd_ge t' e (e - p) p
        rw [spanToks_congr f _ false (fun i h1 h2 => h i (by omega) h2)]
    · simp [hp]

theorem chain_mem {lo : Nat} : ∀ {ks : List Tk}, Chain lo ks → ∀ k ∈ ks, lo ≤ k.b ∧ k.b < k.e
  | [], _ => by simp
  | k :: ks, ⟨h1, h2, h3⟩ => by
    intro k' hk'
    rcases List.mem_cons.mp hk' with hk | hk
    · subst hk; exact ⟨h1, h2⟩
    · have := chain_mem h3 k' hk; exact ⟨by omega, by omega⟩

theorem walkGo_congr {t t' : Bytes} {n : Nat} : ∀ (sp : List (Nat × Nat)) (s : Bool),
    (∀ i, InSpans n sp i → at' t i = at' t' i) →
    walkGo t n sp s = walkGo t' n sp s ∧
      ∀ k ∈ walkGo t n sp s, ∃ b e, (b, e) ∈ sp ∧ b ≤ k.b ∧ k.e ≤ min e n
  | [], _, _ => ⟨rfl, by simp [walkGo]⟩
  | (b, e) :: sp, s, h => by
    have hs : spanToks t (min e n) (min e n - b + 1) b s = spanToks t' (min e n) (min e n - b + 1) b s :=
      spanToks_congr _ _ _ (fun i h1 h2 => h i ⟨b, e, List.mem_cons_self .., h1, h2⟩)
    obtain ⟨ih1, ih2⟩ := walkGo_congr sp (s || !(spanToks t (min e n) (min e n - b + 1) b s).isEmpty)
      (fun i ⟨b', e', hm, h1, h2⟩ => h i ⟨b', e', List.mem_cons_of_mem _ hm, h1, h2⟩)
    unfold walkGo
    simp only []
    refine ⟨by rw [ih1, hs], ?_⟩
    intro k hk
    rcases List.mem_append.mp hk with hk | hk
    · obtain ⟨c1, c2⟩ := spanToks_chain t (min e n) (min e n - b + 1) b s
      exact ⟨b, e, List.mem_cons_self .., (chain_mem c1 k hk).1, c2 k hk⟩
    · obtain ⟨b', e', hm, h1, h2⟩ := ih2 k hk
      exact ⟨b', e', List.mem_cons_of_mem _ hm, h1, h2⟩

theorem slice_congr {t t' : Bytes} {b e : Nat} (h : ∀ i, b ≤ i → i < e → at' t i = at' t' i)
    (ht : e ≤ t.length) (ht' : e ≤ t'.length) : slice t b e = slice t' b e := by
  apply List.ext_getElem
  · rw [slice_length ht, slice_length ht']
  · intro m h1 h2
    have hl := slice_length (b := b) ht
    unfold slice at h1 h2 ⊢
    simp only [List.getElem_take, List.getElem_drop]
    have hm : m < e - b := by rw [← hl]; exact h1
    rw [← at'_eq (by omega), ← at'_eq (by omega)]
    exact h _ (by omega) (by omega)

theorem renderGo_congr {t t' : Bytes} : ∀ (ks : List Tk) (p : Tk) (js : List Join) (acc : Bytes),
    (∀ k ∈ ks, tok t k = tok t' k) → renderGo t p ks js acc = renderGo t' p ks js acc
  | [], _, _, _, _ => rfl
  | k :: ks, p, js, acc, h => by
    have hk := h k (List.mem_cons_self ..)
    have h' : ∀ k ∈ ks, tok t k = tok t' k := fun k' hm => h k' (List.mem_cons_of_mem _ hm)
    cases js with
    | nil => simp only [renderGo, hk]; exact renderGo_congr ks k [] _ h'
    | cons j js =>
      simp only [renderGo, hk]
      split
      · exact renderGo_congr ks k js _ h'
      · exact renderGo_congr ks k (j :: js) _ h'

/-- The rendering reads only the bytes inside the field's spans: two texts that agree there
render every join list alike. -/
theorem render_local (t t' : Bytes) (n : Nat) (sp : List (Nat × Nat)) (js : List Join)
    (hn : n ≤ t.length) (hn' : n ≤ t'.length) (h : ∀ i, InSpans n sp i → at' t i = at' t' i) :
    render t n sp js = render t' n sp js := by
  obtain ⟨hw, hin⟩ := walkGo_congr (t := t) (t' := t') sp false h
  have htok : ∀ k ∈ walk t n sp, tok t k = tok t' k := by
    intro k hk
    obtain ⟨b, e, hm, h1, h2⟩ := hin k hk
    exact slice_congr (fun i hi1 hi2 => h i ⟨b, e, hm, by omega, by omega⟩)
      (by have := Nat.min_le_right e n; omega) (by have := Nat.min_le_right e n; omega)
  unfold render
  rw [show walk t' n sp = walk t n sp from hw.symm]
  revert htok
  cases walk t n sp with
  | nil => intro _; rfl
  | cons k ks =>
    intro htok
    simp only []
    rw [htok k (List.mem_cons_self ..)]
    exact renderGo_congr ks k js _ (fun k' hm => htok k' (List.mem_cons_of_mem _ hm))


/-! ## F2: the joins of a payload -/

theorem readD_classified (t : Bytes) (lx : Lexicon) : ∀ (ks : List Tk) (p : Tk) (len cnt : Nat) (ovf : Bool),
    ∀ j ∈ (readD t lx p ks len cnt ovf).filterMap id,
      ∃ lb re, classify t lx lb j.left j.right re = ⟨j.reason, j.by_, j.kept, j.dropped⟩ ∧
        j.reason ≠ SPACE
  | [], _, _, _, _ => by simp [readD]
  | k :: ks, p, len, cnt, ovf => by
    intro j hj
    unfold readD at hj
    simp only [] at hj
    split at hj
    · simp only [List.filterMap_cons, id] at hj
      exact readD_classified t lx ks k _ _ _ j hj
    · rename_i hc
      have hsp : (decide1 t lx p k).reason ≠ SPACE := by intro hs; simp [hs] at hc
      simp only [List.filterMap_cons, id, List.mem_cons] at hj
      rcases hj with hj | hj
      · subst hj
        have hl := decide1_line hsp
        refine ⟨p.b, k.e, ?_, hsp⟩
        simp only [decide1, hl, if_true] at hsp ⊢
      · exact readD_classified t lx ks k _ _ _ j hj

/-- Every stored join is the classification of its break, and never a word break. -/
theorem join_classified {t : Bytes} {n : Nat} {sp : List (Nat × Nat)} {lx : Lexicon} {j : Join}
    (hj : j ∈ (read t n sp lx).joins) :
    ∃ lb re, classify t lx lb j.left j.right re = ⟨j.reason, j.by_, j.kept, j.dropped⟩ ∧
      j.reason ≠ SPACE := by
  cases ho : orderedB 0 sp
  · simp [read, ho] at hj
  rw [read_ordered ho] at hj
  unfold readRaw decisions at hj
  simp only [] at hj
  revert hj
  cases walk t n sp with
  | nil => simp
  | cons k ks => intro hj; exact readD_classified t lx ks k _ _ _ j hj

theorem join_keep {t : Bytes} {n : Nat} {sp : List (Nat × Nat)} {lx : Lexicon} {j : Join}
    (hj : j ∈ (read t n sp lx).joins) (hk : j.reason = KEEP) :
    at' t (j.left - 1) = 45 ∧
    ((j.by_ = 0 ∧ isDigit (at' t (j.left - 2)) = true ∧
        ∃ re, sLead t j.right re < re ∧ isDigit (at' t (sLead t j.right re)) = true) ∨
     (j.by_ = 1 ∧ MIN_ISSUES ≤ j.kept ∧ j.dropped = 0)) := by
  obtain ⟨lb, re, hc, _⟩ := join_classified hj
  have h := keep_justified (t := t) (lx := lx) (lb := lb) (le := j.left) (rb := j.right) (re := re)
    (by rw [hc]; exact hk)
  rw [hc] at h
  obtain ⟨_, h2, h3⟩ := h
  refine ⟨h2, ?_⟩
  rcases h3 with ⟨a, b, c, d⟩ | ⟨a, _, _, d, e⟩
  · exact Or.inl ⟨a, b, re, c, d⟩
  · exact Or.inr ⟨a, d, e⟩

theorem join_drop {t : Bytes} {n : Nat} {sp : List (Nat × Nat)} {lx : Lexicon} {j : Join}
    (hj : j ∈ (read t n sp lx).joins) (hd : j.reason = DROP) :
    at' t (j.left - 1) = 45 ∧ j.by_ = 1 ∧ MIN_ISSUES ≤ j.dropped ∧ j.kept = 0 ∧
    ∃ re, lowerStart t j.right (sTail t j.right re) = true := by
  obtain ⟨lb, re, hc, _⟩ := join_classified hj
  have h := drop_justified (t := t) (lx := lx) (lb := lb) (le := j.left) (rb := j.right) (re := re)
    (by rw [hc]; exact hd)
  rw [hc] at h
  obtain ⟨_, h2, h3, _, _, h6, h7, h8⟩ := h
  exact ⟨h2, h3, h6, h7, re, h8⟩

theorem join_none {t : Bytes} {n : Nat} {sp : List (Nat × Nat)} {lx : Lexicon} {j : Join}
    (hj : j ∈ (read t n sp lx).joins) (hn : j.reason = NONE) :
    at' t (j.left - 1) = 47 ∧ alnum (at' t (j.left - 2)) = true ∧ alnum (at' t j.right) = true := by
  obtain ⟨lb, re, hc, _⟩ := join_classified hj
  have h := none_justified (t := t) (lx := lx) (lb := lb) (le := j.left) (rb := j.right) (re := re)
    (by rw [hc]; exact hn)
  exact h.2

/-- Corpus frequency alone never decides: a join the lexicon was asked about, with both forms
attested, is undecided. -/
theorem join_frequency {t : Bytes} {n : Nat} {sp : List (Nat × Nat)} {lx : Lexicon} {j : Join}
    (hj : j ∈ (read t n sp lx).joins) (hb : j.by_ = 1) (hk : 0 < j.kept) (hd : 0 < j.dropped) :
    j.reason = UNDECIDED := by
  obtain ⟨lb, re, hc, _⟩ := join_classified hj
  have h := both_attested_undecided (t := t) (lx := lx) (lb := lb) (le := j.left) (rb := j.right)
    (re := re) (by rw [hc]; exact hb) (by rw [hc]; exact hk) (by rw [hc]; exact hd)
  rw [hc] at h
  exact h

theorem classOf_ambiguous (ovf : Bool) (js : List Join) :
    classOf ovf js = AMBIGUOUS ↔ ovf = true ∨ ∃ j ∈ js, j.reason = UNDECIDED := by
  unfold classOf
  by_cases h : (ovf || js.any (fun j => j.reason == UNDECIDED)) = true
  · rw [if_pos h]
    simp only [Bool.or_eq_true, List.any_eq_true, beq_iff_eq] at h
    simpa using h
  · rw [if_neg h]
    simp only [Bool.or_eq_true, List.any_eq_true, beq_iff_eq, not_or, not_exists, not_and] at h
    have : ¬ (ovf = true ∨ ∃ j ∈ js, j.reason = UNDECIDED) := by
      rintro (h1 | ⟨j, hj, hu⟩)
      · exact h.1 h1
      · exact h.2 j hj hu
    split <;> simp [EXACT, VERIFIED, AMBIGUOUS, this]

theorem classOf_exact {ovf : Bool} {js : List Join} (h : classOf ovf js = EXACT) :
    ovf = false ∧ ∀ j ∈ js, j.reason ≠ KEEP ∧ j.reason ≠ DROP ∧ j.reason ≠ NONE ∧ j.reason ≠ UNDECIDED := by
  unfold classOf at h
  by_cases h1 : (ovf || js.any (fun j => j.reason == UNDECIDED)) = true
  · rw [if_pos h1] at h; simp [EXACT, AMBIGUOUS] at h
  · rw [if_neg h1] at h
    by_cases h2 : js.any (fun j => j.reason == KEEP || j.reason == DROP || j.reason == NONE) = true
    · rw [if_pos h2] at h; simp [EXACT, VERIFIED] at h
    · simp only [Bool.or_eq_true, List.any_eq_true, beq_iff_eq, not_or, not_exists, not_and] at h1 h2
      refine ⟨by simpa using h1.1, fun j hj => ?_⟩
      have := h2 j hj
      simp only [Bool.or_eq_true, beq_iff_eq, not_or] at this
      exact ⟨this.1.1, this.1.2, this.2, h1.2 j hj⟩

theorem ambiguous_iff (t : Bytes) (n : Nat) (sp : List (Nat × Nat)) (lx : Lexicon) :
    (read t n sp lx).cls = AMBIGUOUS ↔
      (read t n sp lx).overflow = true ∨ ∃ j ∈ (read t n sp lx).joins, j.reason = UNDECIDED := by
  rw [read_cls]; exact classOf_ambiguous _ _

theorem undecided_ambiguous {t : Bytes} {n : Nat} {sp : List (Nat × Nat)} {lx : Lexicon} {j : Join}
    (hj : j ∈ (read t n sp lx).joins) (hu : j.reason = UNDECIDED) :
    (read t n sp lx).cls = AMBIGUOUS :=
  (ambiguous_iff t n sp lx).mpr (Or.inr ⟨j, hj, hu⟩)

/-- An exact payload: within the bound, and every stored join a suspended hyphen, so the
rendering is the view's tokens with single spaces. -/
theorem exact_source {t : Bytes} {n : Nat} {sp : List (Nat × Nat)} {lx : Lexicon}
    (h : (read t n sp lx).cls = EXACT) :
    (read t n sp lx).overflow = false ∧ ∀ j ∈ (read t n sp lx).joins, j.reason = SUSPENDED := by
  rw [read_cls] at h
  obtain ⟨h1, h2⟩ := classOf_exact h
  refine ⟨h1, fun j hj => ?_⟩
  obtain ⟨lb, re, hc, hs⟩ := join_classified hj
  have := classify_reason t lx lb j.left j.right re
  rw [hc] at this
  have h3 := h2 j hj
  simp only [] at this
  omega

/-! ## Witnesses (decide, no axioms) -/

/-- "ab-\nbc 1-\n2 2007/\nEK a-\nés x\ny a-\nbc" -/
def wAll : Bytes := [97, 98, 45, 10, 98, 99, 32, 49, 45, 10, 50, 32, 50, 48, 48, 55, 47, 10, 69, 75, 32, 97, 45, 10, 195, 169, 115, 32, 120, 10, 121, 32, 97, 45, 10, 98, 99]
/-- "ab-\nbc 1-\n2" -/
def wNorm : Bytes := [97, 98, 45, 10, 98, 99, 32, 49, 45, 10, 50]
/-- "a\nb c- és" -/
def wExact : Bytes := [97, 10, 98, 32, 99, 45, 32, 195, 169, 115]
/-- "1-\n2" -/
def wOverlap : Bytes := [49, 45, 10, 50]

/-- One field of every decision: a hyphenation point dropped (the lexicon), a hard hyphen kept
(digits), an EU act number joined (a slash), a suspended hyphen, a word break, and a
hyphen both of whose forms are attested (undecided). -/
theorem witness_joins :
    ((read wAll wAll.length [(0, wAll.length)] lexicon).joins.map (·.reason)) =
      [DROP, KEEP, NONE, SUSPENDED, UNDECIDED] ∧
    (read wAll wAll.length [(0, wAll.length)] lexicon).cls = AMBIGUOUS ∧
    render wAll wAll.length [(0, wAll.length)] (read wAll wAll.length [(0, wAll.length)] lexicon).joins =
      [97, 98, 98, 99, 32, 49, 45, 50, 32, 50, 48, 48, 55, 47, 69, 75, 32, 97, 45, 32, 195, 169, 115, 32, 120, 32, 121, 32, 97, 45, 32, 98, 99] := by
  decide +kernel

/-- Without its undecided join a field is a verified normalisation; without a lexicon its
hyphenation point is undecided; word breaks and a suspended hyphen are exact. -/
theorem witness_classes :
    (read wNorm wNorm.length [(0, wNorm.length)] lexicon).cls = VERIFIED ∧
    (read wNorm wNorm.length [(0, wNorm.length)] []).cls = AMBIGUOUS ∧
    (read wExact wExact.length [(0, wExact.length)] lexicon).cls = EXACT := by
  decide +kernel

/-- Why the C refuses overlapping spans: read without the check, a line break inside the first
span has the offsets of the join stored for the second, rendering meets the join at the first,
and undoing the joins does not give the view. The C now gives such a field AMBIGUOUS
(`unordered_ambiguous`, and the table's row). -/
theorem overlap_witness :
    undo wOverlap (render wOverlap 4 [(1, 4), (0, 4)] (readRaw wOverlap 4 [(1, 4), (0, 4)] lexicon).joins)
      (readRaw wOverlap 4 [(1, 4), (0, 4)] lexicon).joins ≠ orig wOverlap 4 [(1, 4), (0, 4)] lexicon ∧
    (read wOverlap 4 [(1, 4), (0, 4)] lexicon).cls = AMBIGUOUS := by
  decide +kernel

end CikPayload
