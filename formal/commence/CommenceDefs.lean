/-
Definitions of the commencement model (Commence.lean has the documentation
and the theorems). Imported by the generated table and by CommenceRun.lean.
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
  exceptSels : List Sel   -- units it excepts by name ("– a 3. § kivételével –")
  excepts : List Nat      -- clauses whose units it excepts ("– a (2) bekezdésben foglalt kivétellel –")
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
  c.exceptSels.any (fun s => covers s x) ||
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

/-! The number encoding of a case (formal/commence/driver.c prints it; the
table and CommenceRun.lean both read it) -/

def take (xs : List Nat) : Option (Nat × List Nat) :=
  match xs with
  | [] => none
  | x :: r => some (x, r)

def takeN : Nat → List Nat → Option (List Nat × List Nat)
  | 0, xs => some ([], xs)
  | n + 1, xs => do
    let (a, r) ← take xs
    let (as, r2) ← takeN n r
    pure (a :: as, r2)

def selStep (xs : List Nat) : Option (SelStep × List Nat) := do
  let (v, r) ← takeN 4 xs
  match v with
  | [l, k, lo, hi] => pure (⟨l, k, lo, hi⟩, r)
  | _ => none

def selSteps : Nat → List Nat → Option (List SelStep × List Nat)
  | 0, xs => some ([], xs)
  | n + 1, xs => do
    let (a, r) ← selStep xs
    let (as, r2) ← selSteps n r
    pure (a :: as, r2)

def sel (xs : List Nat) : Option (Sel × List Nat) := do
  let (ty, r) ← take xs
  let (n, r) ← take r
  let (ss, r) ← selSteps n r
  match ty, ss with
  | 0, _ => pure (.whole, r)
  | 1, _ => pure (.units ss, r)
  | 2, [s] => pure (.container s.kind s.lo s.hi, r)
  | _, _ => none

def sels : Nat → List Nat → Option (List Sel × List Nat)
  | 0, xs => some ([], xs)
  | n + 1, xs => do
    let (a, r) ← sel xs
    let (as, r2) ← sels n r
    pure (a :: as, r2)

def clause (xs : List Nat) : Option (Clause × List Nat) := do
  let (ns, r) ← take xs
  let (ss, r) ← sels ns r
  let (v, r) ← takeN 5 r
  match v with
  | [tk, d, eu, pa, nes] =>
    let (es, r) ← sels nes r
    let (ne, r) ← take r
    let (ex, r) ← takeN ne r
    let t : Time := if tk == 1 then .date d else if tk == 2 then .event else .unread
    pure (⟨ss, t, es, ex, eu == 1, pa == 1⟩, r)
  | _ => none

def clauses : Nat → List Nat → Option (List Clause × List Nat)
  | 0, xs => some ([], xs)
  | n + 1, xs => do
    let (a, r) ← clause xs
    let (as, r2) ← clauses n r
    pure (a :: as, r2)

def pairs : Nat → List Nat → Option (List (Nat × Nat) × List Nat)
  | 0, xs => some ([], xs)
  | n + 1, xs => do
    let (v, r) ← takeN 2 xs
    let (as, r2) ← pairs n r
    match v with
    | [a, b] => pure ((a, b) :: as, r2)
    | _ => none

def steps : Nat → List Nat → Option (List Step × List Nat)
  | 0, xs => some ([], xs)
  | n + 1, xs => do
    let (v, r) ← takeN 3 xs
    let (as, r2) ← steps n r
    match v with
    | [l, k, lab] => pure (⟨l, k, lab⟩ :: as, r2)
    | _ => none

/-- A case line, and the C's result: status (0 a time, 1.. the refusals in
driver.c's order), clause, day. -/
def parseCase (xs : List Nat) : Option (List Clause × Loc × Nat × Nat × Nat) := do
  let (nc, r) ← take xs
  let (cs, r) ← clauses nc r
  let (ncont, r) ← take r
  let (cont, r) ← pairs ncont r
  let (nu, r) ← take r
  let (us, r) ← steps nu r
  let (v, _) ← takeN 3 r
  match v with
  | [st, cl, d] => pure (cs, ⟨cont, us⟩, st, cl, d)
  | _ => none

def encode : Result → Nat × Nat × Nat
  | .time d i => (0, i, d)
  | .refuse .noneCovers => (1, 0, 0)
  | .refuse .ambiguous => (2, 0, 0)
  | .refuse .event => (3, 0, 0)
  | .refuse .unread => (4, 0, 0)
  | .refuse .exceptionUnread => (5, 0, 0)
  | .refuse .partialDate => (6, 0, 0)
  | .refuse .split => (7, 0, 0)


/-- A row: a case and the C's result; true when `resolve` gives the same. -/
def check (r : List Nat) : Bool :=
  match parseCase r with
  | some (cs, x, st, cl, d) => encode (resolve cs x) == (st, cl, d)
  | none => false

end CikCommence
