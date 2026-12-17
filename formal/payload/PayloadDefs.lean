/-
Reference semantics of payload reading and rendering (cik_pl_read, cik_pl_render,
src/payload/payload.c; A2c.6 A1-A3, docs/design/a2c6-transformation-integrity.md § 3 and § 7,
F1 and F2).

A text is a list of bytes (numbers). A field is up to four spans of it; the walk reads the
spans' tokens (maximal runs of non-whitespace) and the breaks between them. A break is a line
break when its whitespace holds LF, CR or FF or it crosses a span boundary; only a line break
is classified (`classify`), every other break is a word break, one space. `readD` makes the
decision of every break in text order: a stored join (`some j`), or a single space (`none`):
a word break, a line break the rules read as a word break, and every join past the bound of
64 (the payload then overflows and is ambiguous). `read` is the payload the C returns (a field
whose spans are out of order is refused as ambiguous before it is read), `render`
the C's rendering, which meets the stored joins again by their (left, right) offsets.

The lexicon is data: each word form with the number of issues printing it unbroken; a lookup
of an absent form is 0, as is every lookup without a lexicon.
-/
namespace CikPayload

abbrev Bytes := List Nat

/-- t[i], 0 past the end -/
def at' (t : Bytes) (i : Nat) : Nat := t.getD i 0

/-- t[b, e) -/
def slice (t : Bytes) (b e : Nat) : Bytes := (t.drop b).take (e - b)

def isWs (c : Nat) : Bool := c == 32 || c == 9 || c == 10 || c == 13 || c == 12
def isLine (c : Nat) : Bool := c == 10 || c == 13 || c == 12
def isDigit (c : Nat) : Bool := 48 ≤ c && c ≤ 57
/-- an ASCII letter or digit, or the lead byte of a Latin-1 Supplement or Latin Extended-A
letter -/
def alnum (c : Nat) : Bool :=
  isDigit c || (97 ≤ c && c ≤ 122) || (65 ≤ c && c ≤ 90) || (0xC3 ≤ c && c ≤ 0xC5)

/-! ## Token rules -/

/-- the leading quotation marks and bracket: „ ” " ' ( -/
def leadMarks : List Bytes := [[0xE2, 0x80, 0x9E], [0xE2, 0x80, 0x9D], [34], [39], [40]]
/-- the trailing punctuation and quotation marks: , ; . : ) ” " ' -/
def tailMarks : List Bytes := [[44], [59], [46], [58], [41], [0xE2, 0x80, 0x9D], [34], [39]]

/-- strips the leading marks from [b, e): the new begin -/
def stripLead (t : Bytes) (e : Nat) : Nat → Nat → Nat
  | 0, b => b
  | f + 1, b =>
    match leadMarks.find? (fun m => m.length ≤ e - b && slice t b (b + m.length) == m) with
    | some m => stripLead t e f (b + m.length)
    | none => b

/-- strips the trailing marks from [b, e): the new end -/
def stripTail (t : Bytes) (b : Nat) : Nat → Nat → Nat
  | 0, e => e
  | f + 1, e =>
    match tailMarks.find? (fun m => m.length ≤ e - b && slice t (e - m.length) e == m) with
    | some m => stripTail t b f (e - m.length)
    | none => e

def sLead (t : Bytes) (b e : Nat) : Nat := stripLead t e (e - b + 1) b
def sTail (t : Bytes) (b e : Nat) : Nat := stripTail t b (e - b + 1) e

/-- a lower-case letter opens t[b, e): ASCII, or á é í ó ö ú ü ő ű -/
def lowerStart (t : Bytes) (b e : Nat) : Bool :=
  if e ≤ b then false
  else if 97 ≤ at' t b && at' t b ≤ 122 then true
  else if e - b < 2 then false
  else
    let c := at' t (b + 1)
    if at' t b == 0xC3 then c == 0xA1 || c == 0xA9 || c == 0xAD || c == 0xB3 || c == 0xB6 ||
      c == 0xBA || c == 0xBC
    else if at' t b == 0xC5 then c == 0x91 || c == 0xB1
    else false

/-- és vagy illetve valamint továbbá ill avagy sem s -/
def coordWords : List Bytes :=
  [[0xC3, 0xA9, 115], [118, 97, 103, 121], [105, 108, 108, 101, 116, 118, 101],
   [118, 97, 108, 97, 109, 105, 110, 116], [116, 111, 118, 0xC3, 0xA1, 98, 98, 0xC3, 0xA1],
   [105, 108, 108], [97, 118, 97, 103, 121], [115, 101, 109], [115]]

def coordinating (t : Bytes) (b e : Nat) : Bool :=
  let b' := sLead t b e
  let e' := sTail t b' e
  coordWords.any (fun w => w.length == e' - b' && slice t b' e' == w)

/-! ## The lexicon (data) -/

abbrev Lexicon := List (Bytes × Nat)

def issues (lx : Lexicon) (form : Bytes) : Nat :=
  if form.isEmpty then 0
  else match lx.find? (fun p => p.1 == form) with
    | some p => p.2
    | none => 0

def MIN_ISSUES : Nat := 2
def FORM_MAX : Nat := 256

/-! ## Joins -/

/-- Reasons, as pl_reason: 1 SPACE, 2 SUSPENDED, 3 KEEP_HYPHEN, 4 DROP_HYPHEN, 5 NONE,
6 UNDECIDED. `by`: 0 the characters, 1 the lexicon. -/
def SPACE := 1
def SUSPENDED := 2
def KEEP := 3
def DROP := 4
def NONE := 5
def UNDECIDED := 6

structure Dec where
  reason : Nat
  by_ : Nat
  kept : Nat
  dropped : Nat
deriving DecidableEq, Repr

/-- The decision of the break between the left token t[lb, le) and the right token t[rb, re)
(classify in payload.c). -/
def classify (t : Bytes) (lx : Lexicon) (lb le rb re : Nat) : Dec :=
  if 2 ≤ le - lb && at' t (le - 1) == 45 then
    let ce := le - 1
    let cb := sLead t lb ce
    let te := sTail t rb re
    let rlb := sLead t rb re
    if at' t rb == 44 || coordinating t rb re then ⟨SUSPENDED, 0, 0, 0⟩
    else if ce ≤ cb || te ≤ rb then ⟨UNDECIDED, 0, 0, 0⟩
    else if isDigit (at' t (ce - 1)) && rlb < re && isDigit (at' t rlb) then ⟨KEEP, 0, 0, 0⟩
    else if FORM_MAX < (ce - cb) + (te - rb) + 1 then ⟨UNDECIDED, 0, 0, 0⟩
    else
      let kept := issues lx (slice t cb ce ++ [45] ++ slice t rb te)
      let dropped := issues lx (slice t cb ce ++ slice t rb te)
      if MIN_ISSUES ≤ kept && dropped == 0 then ⟨KEEP, 1, kept, dropped⟩
      else if MIN_ISSUES ≤ dropped && kept == 0 && lowerStart t rb te then ⟨DROP, 1, kept, dropped⟩
      else ⟨UNDECIDED, 1, kept, dropped⟩
  else if 2 ≤ le - lb && at' t (le - 1) == 47 && alnum (at' t (le - 2)) && alnum (at' t rb) then
    ⟨NONE, 0, 0, 0⟩
  else ⟨SPACE, 0, 0, 0⟩

/-! ## The walk -/

/-- a token t[b, e); `line`: a line break (or a span boundary) precedes it -/
structure Tk where
  b : Nat
  e : Nat
  line : Bool
deriving DecidableEq, Repr

def tok (t : Bytes) (k : Tk) : Bytes := slice t k.b k.e

def tokEnd (t : Bytes) (e : Nat) : Nat → Nat → Nat
  | 0, q => q
  | f + 1, q => if q < e && !isWs (at' t q) then tokEnd t e f (q + 1) else q

/-- the tokens of the span [p, e) -/
def spanToks (t : Bytes) (e : Nat) : Nat → Nat → Bool → List Tk
  | 0, _, _ => []
  | f + 1, p, line =>
    if p < e then
      if isWs (at' t p) then spanToks t e f (p + 1) (line || isLine (at' t p))
      else
        let q := tokEnd t e (e - p) p
        ⟨p, q, line⟩ :: spanToks t e f q false
    else []

/-- every token of the spans, a span's end clamped to n; the first token of a span after a
token follows a boundary (a line break) -/
def walkGo (t : Bytes) (n : Nat) : List (Nat × Nat) → Bool → List Tk
  | [], _ => []
  | (b, e) :: sp, seen =>
    let e' := min e n
    let ts := spanToks t e' (e' - b + 1) b seen
    ts ++ walkGo t n sp (seen || !ts.isEmpty)

def walk (t : Bytes) (n : Nat) (spans : List (Nat × Nat)) : List Tk := walkGo t n spans false

/-! ## Reading -/

/-- a stored join: the break [left, right), its offset in the rendering, its decision -/
structure Join where
  left : Nat
  right : Nat
  at_ : Nat
  reason : Nat
  by_ : Nat
  kept : Nat
  dropped : Nat
deriving DecidableEq, Repr

def JOINS_MAX : Nat := 64

/-- the break's decision before the bound: SPACE for a break inside a line -/
def decide1 (t : Bytes) (lx : Lexicon) (p k : Tk) : Dec :=
  if k.line then classify t lx p.b p.e k.b k.e else ⟨SPACE, 0, 0, 0⟩

/-- The decision of every break after the token p, in text order: `len` is the rendering's
length so far (it ends with p), `cnt` the joins stored, `ovf` the bound passed. -/
def readD (t : Bytes) (lx : Lexicon) : Tk → List Tk → Nat → Nat → Bool → List (Option Join)
  | _, [], _, _, _ => []
  | p, k :: ks, len, cnt, ovf =>
    let d := decide1 t lx p k
    if d.reason == SPACE || ovf || cnt == JOINS_MAX then
      none :: readD t lx k ks (len + 1 + (k.e - k.b)) cnt (ovf || d.reason != SPACE)
    else
      let a := if d.reason == DROP then len - 1 else len
      let len' := if d.reason == KEEP || d.reason == NONE then len
                  else if d.reason == DROP then len - 1 else len + 1
      some ⟨p.e, k.b, a, d.reason, d.by_, d.kept, d.dropped⟩ ::
        readD t lx k ks (len' + (k.e - k.b)) (cnt + 1) ovf

/-- whether the bound was passed -/
def readOvf (t : Bytes) (lx : Lexicon) : Tk → List Tk → Nat → Bool → Bool
  | _, [], _, ovf => ovf
  | p, k :: ks, cnt, ovf =>
    let d := decide1 t lx p k
    if d.reason == SPACE then readOvf t lx k ks cnt ovf
    else if ovf || cnt == JOINS_MAX then readOvf t lx k ks cnt true
    else readOvf t lx k ks (cnt + 1) ovf

def decisions (t : Bytes) (n : Nat) (spans : List (Nat × Nat)) (lx : Lexicon) :
    List (Option Join) :=
  match walk t n spans with
  | [] => []
  | k :: ks => readD t lx k ks (k.e - k.b) 0 false

def countLines : List Tk → Nat
  | [] => 0
  | [_] => 0
  | _ :: k :: ks => (if k.line then 1 else 0) + countLines (k :: ks)

/-- pl_payload -/
structure Payload where
  breaks : Nat
  overflow : Bool
  cls : Nat
  lexicon : Bool
  joins : List Join
deriving DecidableEq, Repr

def EXACT := 0
def VERIFIED := 1
def AMBIGUOUS := 2

def classOf (ovf : Bool) (js : List Join) : Nat :=
  if ovf || js.any (fun j => j.reason == UNDECIDED) then AMBIGUOUS
  else if js.any (fun j => j.reason == KEEP || j.reason == DROP || j.reason == NONE) then VERIFIED
  else EXACT

/-- the reading of a field whose spans are in order -/
def readRaw (t : Bytes) (n : Nat) (spans : List (Nat × Nat)) (lx : Lexicon) : Payload :=
  let ks := walk t n spans
  let js := (decisions t n spans lx).filterMap id
  let ovf := match ks with
    | [] => false
    | k :: ks => readOvf t lx k ks 0 false
  ⟨countLines ks, ovf, classOf ovf js, js.any (fun j => j.by_ == 1), js⟩

/-- the spans in order from lo, none reversed (am_text_ref's contract) -/
def orderedB : Nat → List (Nat × Nat) → Bool
  | _, [] => true
  | lo, (b, e) :: sp => lo ≤ b && b ≤ e && orderedB e sp

/-- cik_pl_read: a field whose spans are out of order or overlap is not established: ambiguous,
with no joins -/
def read (t : Bytes) (n : Nat) (spans : List (Nat × Nat)) (lx : Lexicon) : Payload :=
  if orderedB 0 spans then readRaw t n spans lx else ⟨0, true, AMBIGUOUS, false, []⟩

/-! ## Rendering -/

/-- what a join leaves of the rendering so far: KEEP_HYPHEN and NONE nothing, DROP_HYPHEN the
hyphen removed, anything else a space -/
def joinStep (acc : Bytes) (r : Nat) : Bytes :=
  if r == KEEP || r == NONE then acc
  else if r == DROP then acc.dropLast
  else acc ++ [32]

/-- cik_pl_render: the joins met again in order by their offsets -/
def renderGo (t : Bytes) : Tk → List Tk → List Join → Bytes → Bytes
  | _, [], _, acc => acc
  | p, k :: ks, js, acc =>
    match js with
    | j :: js' =>
      if k.line && j.left == p.e && j.right == k.b then
        renderGo t k ks js' (joinStep acc j.reason ++ tok t k)
      else renderGo t k ks js (acc ++ [32] ++ tok t k)
    | [] => renderGo t k ks [] (acc ++ [32] ++ tok t k)

def render (t : Bytes) (n : Nat) (spans : List (Nat × Nat)) (js : List Join) : Bytes :=
  match walk t n spans with
  | [] => []
  | k :: ks => renderGo t k ks js (tok t k)

/-! ## F1: what undoing the joins gives -/

/-- The view with every stored join's bytes and a single space at every other break. -/
def origD (t : Bytes) : Tk → List Tk → List (Option Join) → Bytes → Bytes
  | _, [], _, acc => acc
  | p, k :: ks, some _ :: ds, acc => origD t k ks ds (acc ++ slice t p.e k.b ++ tok t k)
  | _, k :: ks, none :: ds, acc => origD t k ks ds (acc ++ [32] ++ tok t k)
  | _, k :: ks, [], acc => origD t k ks [] (acc ++ [32] ++ tok t k)

def orig (t : Bytes) (n : Nat) (spans : List (Nat × Nat)) (lx : Lexicon) : Bytes :=
  match walk t n spans with
  | [] => []
  | k :: ks => origD t k ks (readD t lx k ks (k.e - k.b) 0 false) (tok t k)

/-- the view bytes a join replaced: [left, right), with the hyphen before it when dropped -/
def joinFrom (j : Join) : Nat := if j.reason == DROP then j.left - 1 else j.left
/-- the bytes the join left in the rendering: one space for a suspended or undecided join -/
def joinWidth (j : Join) : Nat := if j.reason == SUSPENDED || j.reason == UNDECIDED then 1 else 0

/-- Undoing the joins of a rendering r, in order (test_recovery in test/test_integrity.c). -/
def undoGo (t r : Bytes) : Nat → List Join → Bytes
  | pos, [] => r.drop pos
  | pos, j :: js => slice r pos j.at_ ++ slice t (joinFrom j) j.right ++ undoGo t r (j.at_ + joinWidth j) js

def undo (t r : Bytes) (js : List Join) : Bytes := undoGo t r 0 js

/-! ## Rows: the C's payloads and renderings, as exported by driver.c -/

def readSpans : Nat → List Nat → Option (List (Nat × Nat) × List Nat)
  | 0, l => some ([], l)
  | k + 1, b :: e :: l =>
    match readSpans k l with
    | some (s, r) => some ((b, e) :: s, r)
    | none => none
  | _ + 1, _ => none

def readJoins : Nat → List Nat → Option (List Join × List Nat)
  | 0, l => some ([], l)
  | k + 1, a :: b :: c :: d :: e :: f :: g :: l =>
    match readJoins k l with
    | some (js, r) => some (⟨a, b, c, d, e, f, g⟩ :: js, r)
    | none => none
  | _ + 1, _ => none

/-- A row: lexicon present, n, the text's bytes, the spans; the C's breaks, joins, overflow,
class, lexicon flag, joins, and rendering. -/
def parseRow (row : List Nat) :
    Option (Bool × Bytes × List (Nat × Nat) × Payload × Bytes) :=
  match row with
  | lx :: n :: r =>
    let t := r.take n
    match r.drop n with
    | ns :: r2 =>
      match readSpans ns r2 with
      | some (sp, br :: nj :: ov :: cl :: lf :: r3) =>
        match readJoins nj r3 with
        | some (js, rl :: r4) =>
          if r4.length == rl && t.length == n then
            some (lx == 1, t, sp, ⟨br, ov == 1, cl, lf == 1, js⟩, r4)
          else none
        | _ => none
      | _ => none
    | _ => none
  | _ => none

def checkRowWith (lexicon : Lexicon) (row : List Nat) : Bool :=
  match parseRow row with
  | some (hasLx, t, sp, p, r) =>
    let lx := if hasLx then lexicon else []
    let q := read t t.length sp lx
    q == p && render t t.length sp q.joins == r
  | none => false

end CikPayload
