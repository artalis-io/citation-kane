/-
Reference semantics of the correspondence's matching (cik_inv_bijection,
src/integrity/inventory.c; F3) and of the operation reading's decision (cik_sem_decide,
src/integrity/semantics.c; F6, F7), A2c.6 (docs/design/a2c6-transformation-integrity.md § 7).

The matching: no obligations, ni items (the instruction's obligations and its records'
targets), and a relation `rel o i` (they agree on operation, unit and quoted words). The
relation is the C's to compute (the agreement of the inventory and the records); the model
holds the matching to it. A perfect matching is an assignment of a distinct related item to
every obligation, with as many items as obligations (`Assign`); a partial matching may leave
obligations unmatched (`PAssign`). `perfect` and `best` search them (every assignment, by
backtracking).

The decision: what the record says (operation, scope, texts, target) against what the
independent reading found (the payload's leading label, the clause's verbs and words), as
the bits of integrity.h: 1 operation, 2 granularity, 4 scope, 8 heading.
-/
namespace CikCompleteness

/-! ## Matching -/

/-- the relation's bits, obligation by obligation -/
def relAt (bits : List Nat) (ni o i : Nat) : Bool := bits.getD (o * ni + i) 0 == 1

def rowsOf (bits : List Nat) (no ni : Nat) : List (List Bool) :=
  (List.range no).map (fun o => (List.range ni).map (fun i => relAt bits ni o i))

def maxl : List Nat → Nat
  | [] => 0
  | a :: l => max a (maxl l)

/-- the size of a maximum matching of the rows' obligations to items outside `used` -/
def best : List (List Bool) → List Nat → Nat
  | [], _ => 0
  | r :: rs, used =>
    max (best rs used)
      (maxl ((List.range r.length).map (fun i =>
        if r.getD i false && !used.contains i then 1 + best rs (i :: used) else 0)))

/-- whether every obligation can be matched to a distinct item outside `used` -/
def perfect : List (List Bool) → List Nat → Bool
  | [], _ => true
  | r :: rs, used =>
    (List.range r.length).any (fun i => r.getD i false && !used.contains i && perfect rs (i :: used))

/-- f matches every obligation to a related item, all distinct and outside `used` -/
def Assign : List (List Bool) → List Nat → List Nat → Prop
  | [], _, f => f = []
  | r :: rs, used, f =>
    ∃ i f', f = i :: f' ∧ r.getD i false = true ∧ i ∉ used ∧ Assign rs (i :: used) f'

/-- f matches some obligations (none: unmatched) to related items, all distinct and outside
`used` -/
def PAssign : List (List Bool) → List Nat → List (Option Nat) → Prop
  | [], _, f => f = []
  | r :: rs, used, f =>
    (∃ f', f = none :: f' ∧ PAssign rs used f') ∨
    (∃ i f', f = some i :: f' ∧ r.getD i false = true ∧ i ∉ used ∧ PAssign rs (i :: used) f')

def size : List (Option Nat) → Nat
  | [] => 0
  | none :: f => size f
  | some _ :: f => 1 + size f

/-! ## The C's matching, as exported -/

/-- A row: no, ni, the relation's bits, the C's size, met[no], owner[ni] (0 unmatched,
o + 1 matched to o). -/
def parseMatch (row : List Nat) : Option (Nat × Nat × List Nat × Nat × List Nat × List Nat) :=
  match row with
  | no :: ni :: r =>
    let bits := r.take (no * ni)
    match r.drop (no * ni) with
    | sz :: r2 =>
      if r2.length == no + ni && bits.length == no * ni then
        some (no, ni, bits, sz, r2.take no, r2.drop no)
      else none
    | [] => none
  | _ => none

def countNZ (l : List Nat) : Nat := (l.filter (· != 0)).length

/-- The C's output is a matching (each matched pair related, no item or obligation twice, met
exactly the matched obligations, its size their number), of maximum size, and it is perfect
exactly when a perfect matching exists. -/
def checkMatch (row : List Nat) : Bool :=
  match parseMatch row with
  | some (no, ni, bits, sz, met, owner) =>
    let rows := rowsOf bits no ni
    (List.range ni).all (fun i => owner.getD i 0 == 0 ||
        (owner.getD i 0 ≤ no && relAt bits ni (owner.getD i 0 - 1) i)) &&
    (List.range ni).all (fun i => (List.range ni).all (fun j =>
        i == j || owner.getD i 0 == 0 || owner.getD i 0 != owner.getD j 0)) &&
    (List.range no).all (fun o => (met.getD o 0 == 1) ==
        (List.range ni).any (fun i => owner.getD i 0 == o + 1)) &&
    met.all (fun m => m ≤ 1) &&
    sz == countNZ met && sz == countNZ owner &&
    sz == best rows [] &&
    ((sz == no && no == ni) == (no == ni && perfect rows []))
  | none => false

/-! ## The decision (cik_sem_decide) -/

/-- sem_facts. `op`: am_operation (1 REPLACE_TEXT, 2 REENACT, 3 INSERT, 4 REPLACE_TITLE,
5 REPEAL, 6 REPEAL_TEXT, 7 PRE_COMMENCEMENT_CHANGE, 8 CANCEL_COMMENCEMENT,
9 CHANGE_COMMENCEMENT, 10 ANNUL, 11 UNRESOLVED); `scope`: ac_scope (0 the unit, 1 opening,
2 closing, 3 title); kinds: ca_kind (0 none, 1 book, 2 part, 3 chapter, 4 subtitle, 5 section,
6 article, 7 annex, 8 paragraph, 9 point); `verbs`: bits 0 repeal, 1 delete, 2 insert,
3 replace; `words`: bits 0 sentence, 1 phrase, 2 opening, 3 closing, 4 table, 5 with text. -/
structure Facts where
  op : Nat
  sentences : Bool
  scope : Nat
  hasOld : Bool
  hasNew : Bool
  targetKind : Nat
  whole : Bool
  labelEqual : Bool
  leadKind : Nat
  heading : Bool
  verbs : Nat
  words : Nat
  unitNamed : Bool
deriving DecidableEq, Repr

/- The decision is written with `bif` and `Nat.beq`, which the kernel evaluates directly: the
tables run it on 190,000 combinations. -/

def bit (v k : Nat) : Bool := Nat.beq (v / 2 ^ k % 2) 1

def OPERATION := 1
def GRANULARITY := 2
def SCOPE := 4
def HEADING := 8

/-- the kinds whose payload opens with their own label: section, paragraph, point, chapter,
annex, article -/
def labelled (k : Nat) : Bool :=
  Nat.beq k 5 || Nat.beq k 8 || Nat.beq k 9 || Nat.beq k 3 || Nat.beq k 7 || Nat.beq k 6

/-- S2, S5: an insertion's or re-enactment's payload opens with the target's deepest unit -/
def granularity (f : Facts) : Nat :=
  bif !(Nat.beq f.op 3 || Nat.beq f.op 2) then 0
  else bif f.sentences || !f.hasNew || !Nat.beq f.scope 0 then 0
  else bif labelled f.targetKind then
    (bif Nat.beq f.leadKind f.targetKind && f.labelEqual then 0
     else bif f.heading then HEADING else GRANULARITY)
  else bif Nat.beq f.targetKind 4 then
    (bif (Nat.beq f.leadKind 0 && !f.heading) || f.labelEqual then 0 else GRANULARITY)
  else 0

/-- S1: the clause's verbs against the operation -/
def operation (f : Facts) : Nat :=
  bif Nat.beq f.verbs 0 then 0
  else bif Nat.beq f.op 5 then (bif bit f.verbs 0 then 0 else OPERATION)
  else bif Nat.beq f.op 6 then (bif bit f.verbs 0 || bit f.verbs 1 || bit f.verbs 3 then 0 else OPERATION)
  else bif Nat.beq f.op 3 then (bif bit f.verbs 2 || bit f.verbs 3 then 0 else OPERATION)
  else bif Nat.beq f.op 2 || Nat.beq f.op 1 || Nat.beq f.op 4 then
    (bif bit f.verbs 3 then 0
     else bif bit f.verbs 2 && (bit f.words 1 || bit f.words 5) && Nat.beq f.op 1 then 0
     else OPERATION)
  else 0

def commencement (op : Nat) : Bool := Nat.beq op 7 || Nat.beq op 8 || Nat.beq op 9
def unitLevel (op : Nat) : Bool := Nat.beq op 2 || Nat.beq op 5 || Nat.beq op 3
/-- a phrase's replacement or deletion -/
def phraseOp (op : Nat) : Bool := Nat.beq op 1 || Nat.beq op 6
/-- a sentence, a phrase, the opening or closing words, a table's part -/
def parts (w : Nat) : Bool := bit w 0 || bit w 1 || bit w 2 || bit w 3 || bit w 4

/-- S3: a part of a unit, recorded as the whole unit; a phrase changed only in a part of its
location (the opening or closing words, a table's row or column) recorded without that part -/
def scope (f : Facts) : Nat :=
  bif commencement f.op then
    (bif (bit f.words 1 || bit f.words 0) && !f.hasOld && !f.sentences then SCOPE else 0)
  else bif phraseOp f.op then
    (bif bit f.words 2 && !Nat.beq f.scope 1 then SCOPE
     else bif bit f.words 3 && !Nat.beq f.scope 2 then SCOPE
     else bif bit f.words 4 then SCOPE else 0)
  else bif !unitLevel f.op then 0
  else bif f.whole then (bif f.unitNamed || parts f.words then SCOPE else 0)
  else bif bit f.words 0 && !f.sentences then SCOPE
  else bif bit f.words 2 && !Nat.beq f.scope 1 then SCOPE
  else bif bit f.words 3 && !Nat.beq f.scope 2 then SCOPE
  else bif (bit f.words 1 || bit f.words 4) && Nat.beq f.scope 0 && !f.sentences then SCOPE
  else bif bit f.words 5 && Nat.beq f.op 3 && Nat.beq f.scope 0 && !f.sentences then SCOPE
  else 0

/-- the decision: granularity, operation and scope, each its own bit -/
def semDecide (f : Facts) : Nat := granularity f + operation f + scope f

/-! ## The C's decisions, as exported -/

/-- the results r 0, r 1, ..., r (k - 1), packed: r 0 the least significant base-16 digit -/
def pack : Nat → (Nat → Nat) → Nat
  | 0, _ => 0
  | k + 1, r => r 0 + 16 * pack k (fun i => r (i + 1))

def nb (b : Nat) : Bool := Nat.beq b 1

/-- granularity rows: combination c = 4 lk + 2 le + hd, the C's loop order -/
def granPack (op se hn sc tk : Nat) : Nat :=
  pack 44 (fun c => semDecide ⟨op, nb se, sc, false, nb hn, tk, false, nb (c / 2 % 2), c / 4, nb (c % 2),
    0, 0, false⟩)

def opPack (op v : Nat) : Nat :=
  pack 64 (fun w => semDecide ⟨op, false, 0, false, false, 0, false, false, 0, false, v, w, false⟩)

def scopePack (op se sc ho wh un : Nat) : Nat :=
  pack 64 (fun w => semDecide ⟨op, nb se, sc, nb ho, false, 0, nb wh, false, 0, false, 0, w, nb un⟩)

def checkGran : List Nat → Bool
  | [op, se, hn, sc, tk, p] => Nat.beq (granPack op se hn sc tk) p
  | _ => false

def checkOp : List Nat → Bool
  | [op, v, p] => Nat.beq (opPack op v) p
  | _ => false

def checkScope : List Nat → Bool
  | [op, se, sc, ho, wh, un, p] => Nat.beq (scopePack op se sc ho wh un) p
  | _ => false

/-- a random fact line: the thirteen facts, then the C's result -/
def checkFacts : List Nat → Bool
  | [op, se, sc, ho, hn, tk, wh, le, lk, hd, v, w, un, res] =>
    Nat.beq (semDecide ⟨op, nb se, sc, nb ho, nb hn, tk, nb wh, nb le, lk, nb hd, v, w, nb un⟩) res
  | _ => false

def neutral : Facts := ⟨0, false, 0, false, false, 0, false, false, 0, false, 0, 0, false⟩

end CikCompleteness
