/-
The scope check's reference semantics (src/verify/scope.c): does a designation
name a target, and exactly? The no-broadening invariant of A2c.

* A step: a level (0 section, annex or container; 1 paragraph; 2, 3 points), a
  unit kind, and a label range lo..hi as order keys (lo = hi for one label).
* A path: the verifier's own reading of one designation, its steps, and
  whether it names a unit only by its title. A path is exact unless the
  designation goes on in a form the grammar does not hold (a sentence,
  "48a. pontja", a named part): that is the flag beside it.
* A target: per level 0-3, the unit's (kind, key), if it has that level.
* `names p t`: p's first step sets its lowest level; at every level from it,
  the target has a unit exactly where the path has a step, inside its range;
  levels above the path's first are the context's.
* `scope`: 1 (confirmed) when an exact path names the target; 0 (unread)
  when only an inexact one does; 2 (contradicted) when none does.
-/
namespace CikScope

structure Step where
  level : Nat
  kind : Nat
  lo : Nat
  hi : Nat
deriving DecidableEq, Repr

structure Path where
  steps : List Step
  title : Bool
deriving DecidableEq, Repr

abbrev Target := List (Option (Nat × Nat))

def tAt (t : Target) (l : Nat) : Option (Nat × Nat) :=
  match t[l]? with
  | some x => x
  | none => none

def stepHas (s : Step) (k key : Nat) : Bool :=
  s.kind == k && decide (s.lo ≤ key) && decide (key ≤ s.hi)

/-- The path's step at a level: the last one, as the C keeps it. -/
def atL (p : Path) (l : Nat) : Option Step :=
  (p.steps.filter (fun s => s.level == l)).getLast?

def levelOk (p : Path) (t : Target) (minl l : Nat) : Bool :=
  match atL p l, tAt t l with
  | some _, none => false
  | none, some _ => decide (l < minl)
  | none, none => true
  | some s, some (k, key) => stepHas s k key

def names (p : Path) (t : Target) : Bool :=
  match p.steps with
  | [] => false
  | s :: _ => !p.title && [0, 1, 2, 3].all (levelOk p t s.level)

def scope (ps : List (Path × Bool)) (t : Target) : Nat :=
  if ps.any (fun pe => pe.2 && names pe.1 t) then 1
  else if ps.any (fun pe => names pe.1 t) then 0
  else 2

/-! Rows: the C's result, the target (per level: present, kind, key), the number of
paths, then per path: exact, title, steps, and per step level, kind, lo, hi. -/

def takeTarget : List Nat → Option (Target × List Nat)
  | p0 :: k0 :: v0 :: p1 :: k1 :: v1 :: p2 :: k2 :: v2 :: p3 :: k3 :: v3 :: rest =>
    let f := fun (p k v : Nat) => if p == 1 then some (k, v) else none
    some ([f p0 k0 v0, f p1 k1 v1, f p2 k2 v2, f p3 k3 v3], rest)
  | _ => none

def takeSteps : Nat → List Nat → Option (List Step × List Nat)
  | 0, xs => some ([], xs)
  | n + 1, l :: k :: lo :: hi :: rest =>
    match takeSteps n rest with
    | some (ss, r) => some (⟨l, k, lo, hi⟩ :: ss, r)
    | none => none
  | _ + 1, _ => none

def takePaths : Nat → List Nat → Option (List (Path × Bool) × List Nat)
  | 0, xs => some ([], xs)
  | n + 1, e :: ti :: ns :: rest =>
    match takeSteps ns rest with
    | some (ss, r) =>
      match takePaths n r with
      | some (ps, r2) => some ((⟨ss, ti == 1⟩, e == 1) :: ps, r2)
      | none => none
    | none => none
  | _ + 1, _ => none

def check (r : List Nat) : Bool :=
  match r with
  | res :: rest =>
    match takeTarget rest with
    | some (t, np :: r3) =>
      match takePaths np r3 with
      | some (ps, []) => scope ps t == res
      | _ => false
    | _ => false
  | [] => false

end CikScope
