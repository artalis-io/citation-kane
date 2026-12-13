/-
The quote matcher of cik_check (src/check/check.c find_parts): the parts of
a normalised quote, split at its ellipses, must occur in the provision's
text in order; on failure it reports the longest prefix of the failing part
it found and where.

* Table (`decide`): QuoteData.lean is exported from the C by
  formal/quote/driver.c over the alphabet {a, b}: every quote of 1-4 letters
  as one part against every text of 0-7 letters, and every quote of 2-3
  letters split into two parts at every cut against every text of 0-6
  letters (10,190 rows). On every row (`matchTable1`..`matchTable6`):
  - find_parts reports a match exactly when leftmost greedy matching
    (`greedy`) succeeds;
  - on a mismatch, its quote offset is the failing part's start plus the
    longest proper prefix of that part occurring at or after where the
    search resumed, and its text offset is the earliest end of such an
    occurrence (`walk`, `best`).
* General theorem, for texts and quotes of any length (`greedy_complete`):
  leftmost greedy matching succeeds exactly when the parts occur in the text
  in order without overlapping (`Embeds`). So scanning once, part after
  part, from the end of the previous leftmost match, as find_parts does, is
  a complete search.
-/
import QuoteData
set_option maxRecDepth 100000
set_option maxHeartbeats 40000000
namespace CikQuote

/-! ## Specification -/

/-- The text after the leftmost occurrence of p in t. -/
def find (p : List Nat) : List Nat → Option (List Nat)
  | [] => if p = [] then some [] else none
  | a :: rest => if p.isPrefixOf (a :: rest) then some ((a :: rest).drop p.length) else find p rest

/-- Leftmost greedy matching: each part from the end of the previous one. -/
def greedy : List (List Nat) → List Nat → Option (List Nat)
  | [], t => some t
  | p :: ps, t =>
    match find p t with
    | some r => greedy ps r
    | none => none

/-- The parts occur in t in order, without overlapping. -/
def Embeds : List (List Nat) → List Nat → Prop
  | [], _ => True
  | p :: ps, t => ∃ a b, t = a ++ p ++ b ∧ Embeds ps b

/-! ## General theorems -/

theorem find_some (p t r : List Nat) (h : find p t = some r) : ∃ a, t = a ++ p ++ r := by
  induction t with
  | nil =>
    simp only [find] at h
    split at h
    · rename_i hp
      cases h
      exact ⟨[], by simp [hp]⟩
    · cases h
  | cons x rest ih =>
    simp only [find] at h
    split at h
    · rename_i hp
      cases h
      rw [List.isPrefixOf_iff_prefix] at hp
      obtain ⟨c, hc⟩ := hp
      refine ⟨[], ?_⟩
      rw [← hc]
      simp
    · obtain ⟨a, ha⟩ := ih h
      exact ⟨x :: a, by simp [ha]⟩

/-- The leftmost occurrence leaves at least as much text after it as any other. -/
theorem find_leftmost (p a b : List Nat) : ∃ c, find p (a ++ p ++ b) = some (c ++ b) := by
  induction a with
  | nil =>
    cases p with
    | nil =>
      cases b with
      | nil => exact ⟨[], by simp [find]⟩
      | cons y ys => exact ⟨[], by simp [find]⟩
    | cons y ys => exact ⟨[], by simp [find, List.isPrefixOf]⟩
  | cons x a ih =>
    simp only [List.cons_append, find]
    split
    · refine ⟨((x :: a) ++ p).drop p.length, ?_⟩
      have hle : p.length ≤ ((x :: a) ++ p).length := by simp; omega
      rw [show x :: (a ++ p ++ b) = ((x :: a) ++ p) ++ b by simp]
      rw [List.drop_append_of_le_length hle]
    · exact ih

theorem embeds_mono (ps : List (List Nat)) (b c : List Nat) (h : Embeds ps b) :
    Embeds ps (c ++ b) := by
  cases ps with
  | nil => trivial
  | cons p ps =>
    obtain ⟨a, b', hb, hrest⟩ := h
    exact ⟨c ++ a, b', by simp [hb], hrest⟩

theorem greedy_sound (ps : List (List Nat)) (t r : List Nat) (h : greedy ps t = some r) :
    Embeds ps t := by
  induction ps generalizing t with
  | nil => trivial
  | cons p ps ih =>
    simp only [greedy] at h
    split at h
    · rename_i r' hr'
      obtain ⟨a, ha⟩ := find_some p t r' hr'
      exact ⟨a, r', ha, ih r' h⟩
    · cases h

theorem greedy_of_embeds (ps : List (List Nat)) (t : List Nat) (h : Embeds ps t) :
    (greedy ps t).isSome := by
  induction ps generalizing t with
  | nil => simp [greedy]
  | cons p ps ih =>
    obtain ⟨a, b, hb, hrest⟩ := h
    obtain ⟨c, hc⟩ := find_leftmost p a b
    subst hb
    simp only [greedy, hc]
    exact ih (c ++ b) (embeds_mono ps b c hrest)

/-- Greedy leftmost matching is complete, for texts and parts of any length. -/
theorem greedy_complete (ps : List (List Nat)) (t : List Nat) :
    (greedy ps t).isSome ↔ Embeds ps t := by
  constructor
  · intro h
    obtain ⟨r, hr⟩ := Option.isSome_iff_exists.mp h
    exact greedy_sound ps t r hr
  · exact greedy_of_embeds ps t

/-! ## The mismatch report, by index -/

/-- Ends of the occurrences of p in t starting at or after `start`, in order. -/
def ends (t p : List Nat) (start : Nat) : List Nat :=
  ((List.range (t.length + 1)).filter fun i => start ≤ i && p.isPrefixOf (t.drop i)).map
    (· + p.length)

/-- The longest proper prefix of p occurring at or after `start`, and the
earliest end of such an occurrence. -/
def best (t p : List Nat) (start : Nat) : Nat × Nat :=
  let l := ((List.range p.length).filter fun l => !(ends t (p.take l) start).isEmpty).foldl max 0
  (l, ((ends t (p.take l) start).head?).getD start)

/-- Parts with their offsets in the quote, matched leftmost in turn: `none`
when all are found, else the quote and text offsets of the mismatch. -/
def walk (t : List Nat) : List (Nat × List Nat) → Nat → Option (Nat × Nat)
  | [], _ => none
  | (s, p) :: ps, start =>
    match (ends t p start).head? with
    | some e => walk t ps e
    | none => some (s + (best t p start).1, (best t p start).2)

/-- A quote split as the C split it: one part, or two at `cut`. -/
def partsOf (q : List Nat) (cut : Nat) : List (Nat × List Nat) :=
  if cut = 0 then [(0, q)] else [(0, q.take cut), (cut, q.drop cut)]

/-- A word packed as the driver packs it: 2^length plus its letters as
binary, first letter highest. -/
def enc (w : List Nat) : Nat := w.foldl (fun acc b => 2 * acc + b) 1

/-- Every word of k letters over {a, b}, first letter slowest. -/
def words : Nat → List (List Nat)
  | 0 => [[]]
  | k + 1 => [0, 1].flatMap fun x => (words k).map (x :: ·)

/-- The driver's inputs, in its order: (quote, cut, text). -/
def domain : List (List Nat × Nat × List Nat) :=
  ((List.range 4).flatMap fun i => (words (i + 1)).flatMap fun q => (List.range 8).flatMap fun tn =>
      (words tn).map fun t => (q, 0, t)) ++
    ([2, 3].flatMap fun qn => (words qn).flatMap fun q => (List.range (qn - 1)).flatMap fun c =>
      (List.range 7).flatMap fun tn => (words tn).map fun t => (q, c + 1, t))

/-- One row's result against the specification: found + 2 * qpos + 32 * tpos. -/
def rowOk (q : List Nat) (cut : Nat) (t : List Nat) (res : Nat) : Bool :=
  let ps := partsOf q cut
  let found := res % 2
  (found == 1) == (greedy (ps.map (·.2)) t).isSome &&
    match walk t ps 0 with
    | none => res == 1
    | some (qo, to) => res == 2 * qo + 32 * to

/-- A row against its domain entry: the inputs it records are the entry's,
and its result agrees with the specification. -/
def rowAt (q : List Nat) (c : Nat) (t : List Nat) (r : List Nat) : Bool :=
  r[0]! == enc q * 4 + c && r[1]! == enc t && rowOk q c t r[2]!

theorem matchCoverage : rows.length = domain.length := by
  decide

/-! The table is checked in six parts of 1,700 rows: one `decide` over all of
it passes 6 GB in the kernel. Each part also checks that its rows record the
domain's inputs, so with `matchCoverage` the parts cover the domain exactly. -/

theorem matchTable1 :
    (((domain.zip rows).drop 0).take 1700).all (fun ((q, c, t), r) => rowAt q c t r) = true := by
  decide

theorem matchTable2 :
    (((domain.zip rows).drop 1700).take 1700).all (fun ((q, c, t), r) => rowAt q c t r) = true := by
  decide

theorem matchTable3 :
    (((domain.zip rows).drop 3400).take 1700).all (fun ((q, c, t), r) => rowAt q c t r) = true := by
  decide

theorem matchTable4 :
    (((domain.zip rows).drop 5100).take 1700).all (fun ((q, c, t), r) => rowAt q c t r) = true := by
  decide

theorem matchTable5 :
    (((domain.zip rows).drop 6800).take 1700).all (fun ((q, c, t), r) => rowAt q c t r) = true := by
  decide

theorem matchTable6 :
    (((domain.zip rows).drop 8500).take 1700).all (fun ((q, c, t), r) => rowAt q c t r) = true := by
  decide

end CikQuote
