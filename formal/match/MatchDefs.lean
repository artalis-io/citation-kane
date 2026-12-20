/-
Definitions of the layout-equivalence model (Match.lean has the documentation and the
theorems; docs/a3/mt-p23-ws.md is the specification). Imported by the generated table and by
MatchRun.lean. Lean core only.

A text is its bytes (UTF-8). Two evidenced formatting transformations of the gazette's
layout are admitted, and nothing else:
- rule 1 (line wrapping): a single line break where the source has an inter-word space. The
  break must stand between a character that can end a word or clause (a letter or digit,
  closing punctuation, `§`, a closing quote) and one that can start one (a letter or digit,
  an opening bracket, `§`, an opening quote). Never next to a hyphen, dash, slash, soft hyphen
  or other white space, so no hyphen or dash loses or gains a space, and a blank line or a
  page break is never a word space;
- rule 2 (end-of-line hyphenation): a hyphen followed by a line break inside a word is removed
  with the break only where the evidence (a list of the hyphens' byte offsets) shows a soft
  wrap hyphen, and only between two letters. Every other hyphen is meaningful and kept.
-/
namespace CikMatch

/-! ## Bytes and characters -/

def isWs (b : Nat) : Bool := b == 32 || b == 10 || b == 9 || b == 13

def isCont (b : Nat) : Bool := 0x80 ≤ b && b < 0xC0

def isDigit (b : Nat) : Bool := 48 ≤ b && b ≤ 57

def asciiLetter (b : Nat) : Bool := (65 ≤ b && b ≤ 90) || (97 ≤ b && b ≤ 122)

/-- A two-byte Latin letter (U+00C0-U+017F: the Hungarian accented letters among them). -/
def latinLead (b : Nat) : Bool := b == 0xC3 || b == 0xC4 || b == 0xC5

/-- The character that ends a reversed prefix (nearest byte first) is a letter. -/
def letterL : List Nat → Bool
  | b :: r => if b < 0x80 then asciiLetter b
              else isCont b && (match r with | l :: _ => latinLead l | [] => false)
  | [] => false

/-- ... a letter or a digit. -/
def wordL : List Nat → Bool
  | b :: r => letterL (b :: r) || isDigit b
  | [] => false

/-- ... a character after which a line break stands for an inter-word space: a letter or
digit, `.` `,` `;` `:` `)` `]` `?` `!` `%`, `§` (C2 A7), `”` (E2 80 9D) or `’` (E2 80 99). -/
def safeL : List Nat → Bool
  | b :: r => wordL (b :: r) || (b < 0x80 && [46, 44, 59, 58, 41, 93, 63, 33, 37].contains b)
              || (b == 0xA7 && r.take 1 == [0xC2])
              || ((b == 0x9D || b == 0x99) && r.take 2 == [0x80, 0xE2])
  | [] => false

/-- The character that starts a suffix is a letter. -/
def letterR : List Nat → Bool
  | b :: r => if b < 0x80 then asciiLetter b
              else latinLead b && (match r with | c :: _ => isCont c | [] => false)
  | [] => false

def wordR : List Nat → Bool
  | b :: r => letterR (b :: r) || isDigit b
  | [] => false

/-- ... a character before which a line break stands for an inter-word space: a letter or
digit, `(` `[`, `§`, `„` (E2 80 9E) or `“` (E2 80 9C). -/
def safeR : List Nat → Bool
  | b :: r => wordR (b :: r) || b == 40 || b == 91
              || (b == 0xC2 && r.take 1 == [0xA7])
              || (b == 0xE2 && (r.take 2 == [0x80, 0x9E] || r.take 2 == [0x80, 0x9C]))
  | [] => false

/-! ## Rule 1: the canonical form of a text -/

/-- Position `k` of `s` is a line wrap that stands for an inter-word space. -/
def brk (s : List Nat) (k : Nat) : Bool :=
  safeL (s.take k).reverse && safeR (s.drop (k + 1))

def canonAt (s : List Nat) (k : Nat) : Nat :=
  if s.getD k 0 == 10 && brk s k then 32 else s.getD k 0

/-- Every rule-1 line break becomes a space; every other byte stays. -/
def canon (s : List Nat) : List Nat := (List.range s.length).map (canonAt s)

/-- The layout equivalence of two texts. -/
def lay (a b : List Nat) : Prop := canon a = canon b

/-! ## Rule 2: evidenced soft wrap hyphens, with the coordinate map -/

/-- A hyphen at `p`, a line break after it, letters on both sides. -/
def softAt (s : List Nat) (p : Nat) : Bool :=
  s.getD p 0 == 45 && s.getD (p + 1) 0 == 10 && letterL (s.take p).reverse && letterR (s.drop (p + 2))

/-- Byte `i` is removed: an evidenced soft wrap hyphen, or the line break after one. -/
def removed (E s : List Nat) (i : Nat) : Bool :=
  (E.contains i && softAt s i) || (0 < i && E.contains (i - 1) && softAt s (i - 1))

/-- The original offsets of the bytes that stay, in order: the coordinate map. -/
def kept (E s : List Nat) : List Nat := (List.range s.length).filter (fun i => !removed E s i)

def unwrap (E s : List Nat) : List Nat := (kept E s).map (fun i => s.getD i 0)

/-! ## Occurrences -/

def win (t : List Nat) (i n : Nat) : List Nat := (t.drop i).take n

def exactAt (o t : List Nat) (i : Nat) : Bool :=
  decide (i + o.length ≤ t.length) && win t i o.length == o

def layAt (o t : List Nat) (i : Nat) : Bool :=
  decide (i + o.length ≤ t.length) && canon (win t i o.length) == canon o

/-- Every position where `p` holds (overlapping matches included). -/
def positions (p : Nat → Bool) (L : Nat) : List Nat := (List.range (L + 1)).filter p

/-- Non-overlapping matches of length `n`, left to right (the engine's count; fuel `f`). -/
def gcount (p : Nat → Bool) (n L : Nat) : Nat → Nat → Nat
  | 0, _ => 0
  | f + 1, i => if i + n ≤ L then (if p i then 1 + gcount p n L f (i + n) else gcount p n L f (i + 1)) else 0

def gpos (p : Nat → Bool) (n L : Nat) : Nat → Nat → List Nat
  | 0, _ => []
  | f + 1, i => if i + n ≤ L then (if p i then i :: gpos p n L f (i + n) else gpos p n L f (i + 1)) else []

def overlapping : List Nat → Nat → Bool
  | a :: b :: r, n => decide (b < a + n) || overlapping (b :: r) n
  | _, _ => false

/-- What the matcher reports: the byte-exact count (non-overlapping, the legacy count), the
byte-exact and the layout-equivalent match positions, and whether two of the latter overlap. -/
structure Occ where
  ex : Nat
  exPos : List Nat
  eqPos : List Nat
  overlap : Bool
deriving DecidableEq, Repr

def occ (o t : List Nat) : Occ :=
  ⟨gcount (exactAt o t) o.length t.length (t.length + 1) 0, positions (exactAt o t) t.length,
   positions (layAt o t) t.length, overlapping (positions (layAt o t) t.length) o.length⟩

/-- Some match exists only under the layout equivalence. -/
def layoutPath (r : Occ) : Bool := r.eqPos.length != r.exPos.length

/-- The legacy (byte-exact) precondition. -/
def legacyOk (r : Occ) (all : Bool) : Bool := if all then decide (1 ≤ r.ex) else r.ex == 1

/-- The precondition: byte-exact as before when every match is byte-exact; otherwise a
single-occurrence operation needs exactly one admissible match (byte-exact or not), and an
every-occurrence operation needs at least one and no two that overlap. -/
def occOk (r : Occ) (all : Bool) : Bool :=
  if layoutPath r then (if all then decide (1 ≤ r.eqPos.length) && !r.overlap else r.eqPos.length == 1)
  else legacyOk r all

def legacyStarts (o t : List Nat) : List Nat := gpos (exactAt o t) o.length t.length (t.length + 1) 0

/-- The match starts an applied operation replaces (in the matched text's coordinates). -/
def starts (o t : List Nat) : List Nat :=
  if layoutPath (occ o t) then (occ o t).eqPos else legacyStarts o t

/-- A match's span in the original text: from its first byte's offset to past its last's. -/
def origSpan (kp : List Nat) (i n : Nat) : Nat × Nat := (kp.getD i 0, kp.getD (i + n - 1) 0 + 1)

/-- The matcher: text `t` with soft-wrap evidence `E`, old words `o`. Its report, whether
the operation applies, and the spans it replaces in `t`'s own coordinates. -/
def matchE (E o t : List Nat) (all : Bool) : Occ × Bool × List (Nat × Nat) :=
  let t' := unwrap E t
  let r := occ o t'
  (r, !o.isEmpty && occOk r all, (starts o t').map (fun i => origSpan (kept E t) i o.length))

/-! ## The exported rows -/

def numsGo : List Char → Nat → Bool → List Nat → List Nat
  | [], cur, inN, acc => (if inN then cur :: acc else acc).reverse
  | c :: cs, cur, inN, acc =>
    if '0' ≤ c && c ≤ '9' then numsGo cs (cur * 10 + (c.toNat - 48)) true acc
    else numsGo cs 0 false (if inN then cur :: acc else acc)

def nums (s : String) : List Nat := numsGo s.data 0 false []

/-- A length-prefixed list. -/
def takeL : List Nat → Option (List Nat × List Nat)
  | n :: r => if n ≤ r.length then some (r.take n, r.drop n) else none
  | [] => none

def pairs : List Nat → List (Nat × Nat)
  | a :: b :: r => (a, b) :: pairs r
  | _ => []

/-- A row: E, old, text, all, then the C's report: the byte-exact count, the numbers of
byte-exact and layout-equivalent positions, the latter positions, overlap, the decision and the
replaced spans (pairs of original offsets). -/
def check (xs : List Nat) : Bool :=
  match takeL xs with
  | none => false
  | some (E, r1) => match takeL r1 with
    | none => false
    | some (o, r2) => match takeL r2 with
      | none => false
      | some (t, r3) => match r3 with
        | all :: ex :: nx :: nq :: r4 => match takeL r4 with
          | none => false
          | some (qp, r5) => match r5 with
            | ov :: ok :: r6 => match takeL r6 with
              | none => false
              | some (sp, r7) =>
                let (rep, okM, spM) := matchE E o t (all == 1)
                r7.isEmpty && rep.ex == ex && rep.exPos.length == nx && rep.eqPos.length == nq &&
                rep.eqPos == qp && rep.overlap == (ov == 1) && okM == (ok == 1) && spM == pairs sp
            | _ => false
        | _ => false

def checkLine (s : String) : Bool := check (nums s)

/-- A row's class under the model (non-vacuity): 0 no occurrence; 1 byte-exact, applied;
2 byte-exact, refused (several); 3 layout, single, applied; 4 layout, every, applied;
5 layout, single, refused (several admissible); 6 layout, every, refused (overlap);
+10 when the evidence removed a soft wrap. -/
def rowClass (xs : List Nat) : Nat :=
  match takeL xs with
  | none => 99
  | some (E, r1) => match takeL r1 with
    | none => 99
    | some (o, r2) => match takeL r2 with
      | none => 99
      | some (t, r3) => match r3 with
        | all :: _ =>
          let t' := unwrap E t
          let r := occ o t'
          let ok := !o.isEmpty && occOk r (all == 1)
          let base :=
            if r.eqPos.isEmpty then 0
            else if !layoutPath r then (if ok then 1 else 2)
            else if all == 1 then (if ok then 4 else 6)
            else (if ok then 3 else 5)
          base + (if (kept E t).length != t.length then 10 else 0)
        | _ => 99

def classCount (rows : List String) (c : Nat) : Nat := (rows.filter (fun s => rowClass (nums s) == c)).length

end CikMatch
