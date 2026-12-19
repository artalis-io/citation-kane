/-
The operation's decision (src/verify/opdecide.c), and destructive scope.

* Operations, as am_operation: 1 REPLACE_TEXT, 2 REENACT, 3 INSERT, 4 REPLACE_TITLE,
  5 REPEAL, 6 REPEAL_TEXT, 7 PRE_COMMENCEMENT_CHANGE, 8 CANCEL_COMMENCEMENT,
  9 CHANGE_COMMENCEMENT, 10 ANNUL.
* Facts the verifier reads about the instruction (assumption: they are read correctly;
  their extraction is tested by tools/verify_mutants.py and the controls, not proved):
  the instrument is a court; a stray closing mark in the carrier; a cited target inside a
  quotation; a quoted payload in the target's own item; the pairing of a text operation's
  texts (0 none, 1 its designation's own, 2 another designation's old text, 3 another pair's
  new text); the verbs outside quotations; for a destructive operation (repeal, text
  deletion, cancelled commencement, annulment), what its targets are to the destructive
  predicate (A3 phase 0b: 0 the subject, 1 a criterion or locator, 2 not established).
* `decide`: 1 confirmed, 0 unread, 2 contradicted.
* Scope: an operation affects words (a text replacement or deletion) or a unit (a repeal);
  the source authorises only words when a quoted payload stands in the item, else the
  designated unit.
-/
namespace CikDestructive

structure Facts where
  op : Nat
  court : Bool
  orphan : Bool
  targetQuoted : Bool
  payload : Bool
  pairing : Nat
  verbInsert : Bool
  verbReplace : Bool
  subject : Nat
deriving DecidableEq, Repr

/-- the destructive operations: a repeal, a text deletion, a cancelled commencement, an
annulment -/
def destructive (op : Nat) : Bool := op == 5 || op == 6 || op == 8 || op == 10

def decide (f : Facts) : Nat :=
  if f.op == 10 && !f.court then 2
  else if f.orphan then 0
  else if f.targetQuoted then 2
  else if destructive f.op && f.subject == 1 then 2
  else if f.op == 5 && f.payload then 2
  else if (f.op == 1 || f.op == 6) && (f.pairing == 2 || f.pairing == 3) then 2
  else if f.op == 3 && !f.verbInsert && f.verbReplace then 2
  else if f.op == 2 && !f.verbReplace && f.verbInsert then 2
  else if destructive f.op && f.subject != 0 then 0
  else 1

inductive Scope where
  | words
  | unit
deriving DecidableEq, Repr

/-- what a destructive operation affects: words for a text replacement or deletion, the
designated unit for a repeal -/
def affected (op : Nat) : Option Scope :=
  if op == 1 || op == 6 then some .words
  else if op == 5 then some .unit
  else none

/-- what the source authorises: only words when a quoted payload stands in the item -/
def authorised (f : Facts) : Scope := if f.payload then .words else .unit

def within : Scope → Scope → Bool
  | .words, _ => true
  | .unit, .unit => true
  | .unit, .words => false

def ofRow (r : List Nat) : Option (Facts × Nat) :=
  match r with
  | [op, c, o, t, p, pr, vi, vr, su, res] =>
    some (⟨op, c == 1, o == 1, t == 1, p == 1, pr, vi == 1, vr == 1, su⟩, res)
  | _ => none

def check (r : List Nat) : Bool :=
  match ofRow r with
  | some (f, res) => decide f == res
  | none => false

end CikDestructive
