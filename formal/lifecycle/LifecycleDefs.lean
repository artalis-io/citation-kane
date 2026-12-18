/-
Definitions of the lifecycle model (Lifecycle.lean has the documentation and
the theorems; docs/design/mt-phase2-design.md § 7 is the specification).
Imported by the generated table and by LifecycleRun.lean. Lean core only.
-/
namespace CikLifecycle

/-! ## Units, states, texts -/

/-- An address: a path of (level, label) steps. The act itself is `[]`. -/
abbrev Addr := List (Nat × Nat)

/-- `p` is a prefix of `a`: `a` lies in `p`'s subtree (or is `p`). -/
def isPre : Addr → Addr → Bool
  | [], _ => true
  | _ :: _, [] => false
  | x :: xs, y :: ys => x == y && isPre xs ys

def parent (a : Addr) : Addr := a.dropLast

inductive Life where
  | absent | awaiting | inForce | repealed | never
deriving DecidableEq, Repr

/-- A unit's value: lifecycle, text (tokens), title. -/
structure UV where
  life : Life
  text : List Nat
  title : Option (List Nat)
deriving DecidableEq, Repr

def absentV : UV := ⟨.absent, [], none⟩

abbrev St := Addr → UV

def live : Life → Bool
  | .awaiting => true
  | .inForce => true
  | _ => false

/-- Repeal or annulment: in force → repealed, awaiting → never commenced. -/
def endL : Life → Life
  | .awaiting => .never
  | .inForce => .repealed
  | l => l

def endV (v : UV) : UV := { v with life := endL v.life }

/-! ## Texts: non-overlapping occurrences, left to right -/

def startsWith : List Nat → List Nat → Bool
  | [], _ => true
  | _ :: _, [] => false
  | x :: xs, y :: ys => x == y && startsWith xs ys

def countGo (old : List Nat) : Nat → List Nat → Nat
  | 0, _ => 0
  | _ + 1, [] => 0
  | f + 1, x :: xs =>
    if startsWith old (x :: xs) then 1 + countGo old f ((x :: xs).drop old.length)
    else countGo old f xs

def count (old t : List Nat) : Nat := countGo old (t.length + 1) t

def replGo (old new : List Nat) : Nat → List Nat → List Nat
  | 0, t => t
  | _ + 1, [] => []
  | f + 1, x :: xs =>
    if startsWith old (x :: xs) then new ++ replGo old new f ((x :: xs).drop old.length)
    else x :: replGo old new f xs

def replAll (old new t : List Nat) : List Nat := replGo old new (t.length + 1) t

/-! ## Operations and events -/

/-- A payload entry: an address relative to the target (`[]` is the target
itself), its text and title. -/
structure PE where
  rel : Addr
  text : List Nat
  title : Option (List Nat)
deriving DecidableEq, Repr

/-- The operation types (src/apply/apply.h). Each legal operation keeps its
own type: `repealText` (DeleteText) and `annulText` (AnnulText) have the same
textual effect and stay distinct; `repeal` (RepealUnit) and `annul`
(AnnulUnit) end a unit and carry no words. `unitWithOld` is an event at the
engine's boundary that is not typed: a unit-level end carrying old words (an
ANNUL or REPEAL with `old`, `annul` telling which). It is always refused
(`scope`), never executed at either level (A3 Phase 2.1). -/
inductive Op where
  | reenact (lbl : Nat) (pay : List PE)
  | insert (lbl : Nat) (pay : List PE) (anchor : Option Addr)
  | replaceText (old new : List Nat) (all : Bool)
  | repealText (old : List Nat) (all : Bool)
  | replaceTitle (new : List Nat)
  | repeal
  | annul
  | commence
  | annulText (old : List Nat) (all : Bool)
  | unitWithOld (annul : Bool) (old : List Nat)
deriving DecidableEq, Repr

inductive Refusal where
  | absent | exists_ | occurrence | label | state | anchor | uncertainInput | scope
deriving DecidableEq, Repr

/-- The text-level types: they change words of live texts, never a unit's
existence or lifecycle (`text_existence_frame`). -/
def textOp : Op → Bool
  | .replaceText .. => true
  | .repealText .. => true
  | .annulText .. => true
  | .replaceTitle _ => true
  | _ => false

/-- The unit-level types: the only ones that change a lifecycle
(`scope_attributed`). -/
def unitOp : Op → Bool
  | .reenact .. => true
  | .insert .. => true
  | .repeal => true
  | .annul => true
  | .commence => true
  | _ => false

/-- A type that disagrees with its texts: a text type without old words, or
an untyped unit-level end with words. Refused before anything else. -/
def illScoped : Op → Bool
  | .replaceText old _ _ => old.isEmpty
  | .repealText old _ => old.isEmpty
  | .annulText old _ => old.isEmpty
  | .unitWithOld .. => true
  | _ => false

structure Event where
  id : Nat
  instr : Nat
  op : Op
  target : Addr
  pre : Bool          -- a pre-commencement change
  eff : Option Nat    -- the effective date; none: unresolved
  prom : Nat
  inst : Nat
  pos : Nat
  certain : Bool
deriving DecidableEq, Repr

/-! ## The order key (design § 3, with the phase of the model notes) -/

def date (e : Event) : Nat := e.eff.getD e.prom

def isCommence : Op → Bool
  | .commence => true
  | _ => false

/-- Phase 0: pre-commencement changes; 1: commencement; 2: everything else. -/
def phase (e : Event) : Nat := if e.pre then 0 else if isCommence e.op then 1 else 2

def key (e : Event) : List Nat := [date e, phase e, e.prom, e.inst, e.pos]

def lexLe : List Nat → List Nat → Bool
  | [], _ => true
  | _ :: _, [] => false
  | x :: xs, y :: ys => decide (x < y) || (x == y && lexLe xs ys)

def keyLe (a b : Event) : Bool := lexLe (key a) (key b)

/-- Insertion sort by the key (structural, so `decide` evaluates it). -/
def insE (e : Event) : List Event → List Event
  | [] => [e]
  | x :: xs => if keyLe e x then e :: x :: xs else x :: insE e xs

def sortE : List Event → List Event
  | [] => []
  | e :: es => insE e (sortE es)

/-- Consecutive events of one instruction form one atomic group. -/
def groupGo : List Event → List (List Event) → List (List Event)
  | [], acc => acc.reverse
  | e :: es, [] => groupGo es [[e]]
  | e :: es, g :: acc =>
    match g with
    | f :: _ => if f.instr == e.instr then groupGo es ((g ++ [e]) :: acc) else groupGo es ([e] :: g :: acc)
    | [] => groupGo es ([e] :: acc)

def groups (es : List Event) : List (List Event) := groupGo es []

/-! ## Preconditions (design § 4) -/

/-- The payload's entry at a relative address; the target itself always has
one (empty when the payload names none). -/
def payAt (pay : List PE) (r : Addr) : Option (List Nat × Option (List Nat)) :=
  match pay.find? (fun p => p.rel == r) with
  | some p => some (p.text, p.title)
  | none => if r == [] then some ([], none) else none

def lastLabel (a : Addr) : Option Nat := a.getLast?.map Prod.snd

/-- The units a subtree text operation searches: the universe's units in the
target's subtree. -/
def subtree (U : List Addr) (t : Addr) : List Addr := U.filter (isPre t)

def total (U : List Addr) (s : St) (t : Addr) (old : List Nat) : Nat :=
  (subtree U t).foldl (fun n a => if live (s a).life then n + count old (s a).text else n) 0

def occOk (U : List Addr) (s : St) (t : Addr) (old : List Nat) (all : Bool) : Bool :=
  !old.isEmpty && (let n := total U s t old; if all then decide (1 ≤ n) else n == 1)

def preOp (U : List Addr) (s : St) (e : Event) : Option Refusal :=
  if illScoped e.op then some .scope else
  match e.op with
  | .insert lbl _ anc =>
    if (s e.target).life != .absent then some .exists_
    else if !live (s (parent e.target)).life then some .absent
    else if e.pre && (s (parent e.target)).life != .awaiting then some .state
    else if lastLabel e.target != some lbl then some .label
    else match anc with
      | some x => if (s x).life == .absent then some .anchor else none
      | none => none
  | .commence =>
    if (s e.target).life == .absent then some .absent
    else if (s e.target).life != .awaiting then some .state
    else none
  | op =>
    let l := (s e.target).life
    if l == .absent then some .absent
    else if !live l then some .state
    else if e.pre && l != .awaiting then some .state
    else match op with
      | .reenact lbl _ => if lastLabel e.target == some lbl then none else some .label
      | .replaceText old _ all => if occOk U s e.target old all then none else some .occurrence
      | .repealText old all => if occOk U s e.target old all then none else some .occurrence
      | .annulText old all => if occOk U s e.target old all then none else some .occurrence
      | .replaceTitle _ => if (s e.target).title.isSome then none else some .absent
      | _ => none

/-- The units whose values the precondition and the effect read besides the
unit itself. -/
def reads (U : List Addr) (e : Event) : List Addr :=
  match e.op with
  | .insert _ _ anc => e.target :: parent e.target :: anc.toList
  | .replaceText .. => e.target :: subtree U e.target
  | .repealText .. => e.target :: subtree U e.target
  | .annulText .. => e.target :: subtree U e.target
  | _ => [e.target]

/-! ## Effects -/

def effOp (s : St) (e : Event) : St := fun a =>
  match e.op with
  | .reenact _ pay =>
    if isPre e.target a then
      match payAt pay (a.drop e.target.length) with
      | some (t, ti) =>
        ⟨(s e.target).life, t, if a == e.target then (match ti with | some x => some x | none => (s e.target).title) else ti⟩
      | none => endV (s a)
    else s a
  | .insert _ pay _ =>
    if isPre e.target a then
      match payAt pay (a.drop e.target.length) with
      | some (t, ti) => ⟨(s (parent e.target)).life, t, ti⟩
      | none => s a
    else s a
  | .replaceText old new _ =>
    if isPre e.target a && live (s a).life then { s a with text := replAll old new (s a).text } else s a
  | .repealText old _ =>
    if isPre e.target a && live (s a).life then { s a with text := replAll old [] (s a).text } else s a
  | .annulText old _ =>
    if isPre e.target a && live (s a).life then { s a with text := replAll old [] (s a).text } else s a
  | .unitWithOld .. => s a
  | .replaceTitle new => if a == e.target then { s a with title := some new } else s a
  | .repeal => if isPre e.target a then endV (s a) else s a
  | .annul => if isPre e.target a then endV (s a) else s a
  | .commence =>
    if isPre e.target a && (s a).life == .awaiting then { s a with life := .inForce } else s a

/-- The effect overwrites `a`: its new value does not depend on `a`'s old one
(a re-enacted or inserted unit of the payload). -/
def ow (e : Event) (a : Addr) : Bool :=
  match e.op with
  | .reenact _ pay => isPre e.target a && (payAt pay (a.drop e.target.length)).isSome
  | .insert _ pay _ => isPre e.target a && (payAt pay (a.drop e.target.length)).isSome
  | _ => false

/-! ## The reference semantics: concrete runs -/

/-- One instruction, atomically: every precondition in turn, or nothing. -/
def applyAll (U : List Addr) : St → List Event → Option St
  | s, [] => some s
  | s, e :: es => match preOp U s e with
    | some _ => none
    | none => applyAll U (effOp s e) es

def cstepG (U : List Addr) (s : St) (g : List Event) : St := (applyAll U s g).getD s

/-! ## The engine: values with certainty -/

inductive Blk where
  | held (ev : Nat)
  | time (ev : Nat)
  | refused (ev : Nat) (r : Refusal)
  | input (ev : Nat)
  | conflict (ev : Nat)
deriving DecidableEq, Repr

/-- A resolved interval: from, to, the resolving event, its blockers. -/
structure Iv where
  fr : Nat
  to : Nat
  by_ : Nat
  blk : List Blk
deriving DecidableEq, Repr

structure AU where
  v : UV
  det : Bool
  blk : List Blk
  since : Nat
  hist : List Iv
deriving DecidableEq, Repr

structure Eng where
  u : Addr → AU
  sticky : List Addr
  applied : List Nat

/-- The same engine state, its universe's units tabulated (so evaluation
does not recompute earlier steps; `norm_u`: nothing changes). -/
def norm (U : List Addr) (E : Eng) : Eng :=
  let tbl := U.map (fun a => (a, E.u a))
  { E with u := fun a => match tbl.find? (fun p => p.1 == a) with
      | some p => p.2
      | none => E.u a }

def vals (E : Eng) : St := fun a => (E.u a).v

def covers (ts : List Addr) (a : Addr) : Bool := ts.any (fun t => isPre t a)

def addB (bs : List Blk) (b : Blk) : List Blk := if bs.contains b then bs else bs ++ [b]

/-- Every unit in a target's subtree becomes uncertain, with the blockers. -/
def markU (E : Eng) (ts : List Addr) (bs : List Blk) (d : Nat) : Eng :=
  { E with u := fun a =>
      let x := E.u a
      if covers ts a then { x with det := false, blk := bs.foldl addB x.blk, since := if x.det then d else x.since }
      else x }

/-- One applied event: values by the effect; a unit stays determined, or
becomes determined when the effect overwrites it (resolution, kept in its
history), unless an unresolved time covers it. -/
def aApply (E : Eng) (e : Event) (d : Nat) : Eng :=
  let v' := effOp (vals E) e
  { E with u := fun a =>
      let x := E.u a
      if isPre e.target a then
        let nd := (ow e a || x.det) && !covers E.sticky a
        { v := v' a, det := nd, blk := if nd then [] else x.blk, since := x.since,
          hist := if nd && !x.det then x.hist ++ [⟨x.since, d, e.id, x.blk⟩] else x.hist }
      else x }

inductive Outcome where
  | ok (E : Eng)
  | refused (ev : Nat) (r : Refusal)
  | input (ev : Nat)

def tryG (U : List Addr) (d : Nat) : Eng → List Event → Outcome
  | E, [] => .ok E
  | E, e :: es =>
    if !(reads U e).all (fun a => (E.u a).det) then .input e.id
    else match preOp U (vals E) e with
      | some r => .refused e.id r
      | none => tryG U d (aApply E e d) es

def uncertainE (e : Event) : Bool := !e.certain || e.eff.isNone

def gUnc (g : List Event) : Bool := g.any uncertainE

def targets (g : List Event) : List Addr := g.map (·.target)

def heldBlk (g : List Event) : List Blk :=
  g.flatMap (fun e => (if e.certain then [] else [Blk.held e.id]) ++ (if e.eff.isNone then [Blk.time e.id] else []))

def estepG (U : List Addr) (d : Nat) (E : Eng) (g : List Event) : Eng :=
  if gUnc g then
    let E1 := markU E (targets g) (heldBlk g) d
    if g.any (fun e => e.eff.isNone) then { E1 with sticky := E1.sticky ++ targets g } else E1
  else match tryG U d E g with
    | .ok E' => { E' with applied := E'.applied ++ g.map (·.id) }
    | .refused ev r => markU E (targets g) [.refused ev r] d
    | .input ev => markU E (targets g) [.input ev] d

def stepN (U : List Addr) (d : Nat) (E : Eng) (g : List Event) : Eng := norm U (estepG U d E g)

/-! ## Same-date conflicts (design § 3) -/

def gDate (g : List Event) : Nat := match g with | e :: _ => date e | [] => 0
def gPhase (g : List Event) : Nat := match g with | e :: _ => phase e | [] => 0
def gInst (g : List Event) : Nat := match g with | e :: _ => e.inst | [] => 0
def gId (g : List Event) : Nat := match g with | e :: _ => e.id | [] => 0

/-- The units a group touches: its targets and what it reads. -/
def touch (U : List Addr) (g : List Event) : List Addr := g.flatMap (fun e => reads U e)

/-- Two groups interact when a unit one touches lies in the subtree of a
target of the other (a group changes nothing outside its targets' subtrees,
`frame`, and reads nothing outside what it touches). -/
def interact (U : List Addr) (g h : List Event) : Bool :=
  (targets g).any (fun t => (touch U h).any (isPre t)) ||
  (targets h).any (fun t => (touch U g).any (isPre t))

/-- The engine's commutation check: in both orders every unit of either
subtree in the universe is determined, with the same value. -/
def commutes (U : List Addr) (d : Nat) (E : Eng) (g h : List Event) : Bool :=
  let x := stepN U d (stepN U d E g) h
  let y := stepN U d (stepN U d E h) g
  (U.filter (covers (targets g ++ targets h))).all (fun a =>
    (x.u a).det && (y.u a).det && (x.u a).v == (y.u a).v)

/-- The pairs of a block (one date and phase) from different instruments that
interact and do not commute on the state before the block. -/
def conflicts (U : List Addr) (d : Nat) (E : Eng) : List (List Event) → List (List Event × List Event)
  | [] => []
  | g :: gs =>
    (gs.filter (fun h => gInst g != gInst h && interact U g h && !commutes U d E g h)).map (fun h => (g, h)) ++
      conflicts U d E gs

def bDate (b : List (List Event)) : Nat := match b with | g :: _ => gDate g | [] => 0

def markPairs (d : Nat) (E : Eng) (ps : List (List Event × List Event)) : Eng :=
  ps.foldl (fun E p => markU E (targets p.1 ++ targets p.2) [.conflict (gId p.1), .conflict (gId p.2)] d) E

def stepBlock (U : List Addr) (E : Eng) (b : List (List Event)) : Eng :=
  let d := bDate b
  let E' := b.foldl (stepN U d) E
  norm U (markPairs d E' (conflicts U d E b))

/-- Maximal runs of groups with one date and phase. -/
def blockGo : List (List Event) → List (List (List Event)) → List (List (List Event))
  | [], acc => acc.reverse
  | g :: gs, [] => blockGo gs [[g]]
  | g :: gs, b :: acc =>
    match b with
    | h :: _ => if gDate h == gDate g && gPhase h == gPhase g then blockGo gs ((b ++ [g]) :: acc)
                else blockGo gs ([g] :: b :: acc)
    | [] => blockGo gs ([g] :: acc)

def blocks (gs : List (List Event)) : List (List (List Event)) := blockGo gs []

/-- The ordered groups of the events effective by `t` (an unresolved time
counts from promulgation). -/
def schedule (es : List Event) (t : Nat) : List (List Event) :=
  groups (sortE (es.filter (fun e => decide (date e ≤ t))))

def initE (s : St) : Eng := ⟨fun a => ⟨s a, true, [], 0, []⟩, [], []⟩

def runFrom (U : List Addr) (E : Eng) (es : List Event) (t : Nat) : Eng :=
  (blocks (schedule es t)).foldl (stepBlock U) E

def run (U : List Addr) (s : St) (es : List Event) (t : Nat) : Eng := runFrom U (initE s) es t

/-! ## The number encoding of a case (formal/lifecycle/driver.c prints it; the
tables and LifecycleRun.lean read it)

A case: the universe (addresses), the base units, the events, the date, then
the C's result for every address of the universe. -/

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

/-- A list of n items, each read by `f`. -/
def many {α : Type} (f : List Nat → Option (α × List Nat)) : Nat → List Nat → Option (List α × List Nat)
  | 0, xs => some ([], xs)
  | n + 1, xs => do
    let (a, r) ← f xs
    let (as, r2) ← many f n r
    pure (a :: as, r2)

def nList (xs : List Nat) : Option (List Nat × List Nat) := do
  let (n, r) ← take xs
  takeN n r

/-- An address: n, then n (level, label) pairs. -/
def addr (xs : List Nat) : Option (Addr × List Nat) := do
  let (n, r) ← take xs
  let (v, r) ← takeN (2 * n) r
  let rec pairs : List Nat → Addr
    | a :: b :: rest => (a, b) :: pairs rest
    | _ => []
  pure (pairs v, r)

def optList (xs : List Nat) : Option (Option (List Nat) × List Nat) := do
  let (f, r) ← take xs
  if f == 0 then pure (none, r) else do
    let (l, r) ← nList r
    pure (some l, r)

def life (n : Nat) : Life :=
  match n with
  | 0 => .absent | 1 => .awaiting | 2 => .inForce | 3 => .repealed | _ => .never

def lifeN : Life → Nat
  | .absent => 0 | .awaiting => 1 | .inForce => 2 | .repealed => 3 | .never => 4

def uv (xs : List Nat) : Option (UV × List Nat) := do
  let (l, r) ← take xs
  let (t, r) ← nList r
  let (ti, r) ← optList r
  pure (⟨life l, t, ti⟩, r)

def pe (xs : List Nat) : Option (PE × List Nat) := do
  let (a, r) ← addr xs
  let (t, r) ← nList r
  let (ti, r) ← optList r
  pure (⟨a, t, ti⟩, r)

def op (xs : List Nat) : Option (Op × List Nat) := do
  let (k, r) ← take xs
  match k with
  | 0 => do
    let (l, r) ← take r
    let (n, r) ← take r
    let (p, r) ← many pe n r
    pure (.reenact l p, r)
  | 1 => do
    let (l, r) ← take r
    let (n, r) ← take r
    let (p, r) ← many pe n r
    let (f, r) ← take r
    if f == 0 then pure (.insert l p none, r) else do
      let (an, r) ← addr r
      pure (.insert l p (some an), r)
  | 2 => do
    let (o, r) ← nList r
    let (n, r) ← nList r
    let (al, r) ← take r
    pure (.replaceText o n (al == 1), r)
  | 3 => do
    let (o, r) ← nList r
    let (al, r) ← take r
    pure (.repealText o (al == 1), r)
  | 4 => do
    let (n, r) ← nList r
    pure (.replaceTitle n, r)
  | 5 => pure (.repeal, r)
  | 6 => pure (.annul, r)
  | 8 => do
    let (o, r) ← nList r
    let (al, r) ← take r
    pure (.annulText o (al == 1), r)
  | 9 => do
    let (f, r) ← take r
    let (o, r) ← nList r
    pure (.unitWithOld (f == 1) o, r)
  | _ => pure (.commence, r)

def event (xs : List Nat) : Option (Event × List Nat) := do
  let (v, r) ← takeN 2 xs
  let (o, r) ← op r
  let (t, r) ← addr r
  let (w, r) ← takeN 7 r
  match v, w with
  | [id, ins], [pr, hasEff, ef, pm, it, ps, ce] =>
    pure (⟨id, ins, o, t, pr == 1, if hasEff == 1 then some ef else none, pm, it, ps, ce == 1⟩, r)
  | _, _ => none

def unitEntry (xs : List Nat) : Option ((Addr × UV) × List Nat) := do
  let (a, r) ← addr xs
  let (v, r) ← uv r
  pure ((a, v), r)

def baseSt (us : List (Addr × UV)) : St := fun a =>
  match us.find? (fun p => p.1 == a) with
  | some p => p.2
  | none => absentV

def lifeN' (l : Life) : Nat := lifeN l

def refN : Refusal → Nat
  | .absent => 0 | .exists_ => 1 | .occurrence => 2 | .label => 3 | .state => 4 | .anchor => 5
  | .uncertainInput => 6 | .scope => 8

def blkN : Blk → List Nat
  | .held e => [0, e, 0]
  | .time e => [1, e, 0]
  | .refused e r => [2, e, refN r]
  | .input e => [3, e, 0]
  | .conflict e => [4, e, 0]

def encOpt : Option (List Nat) → List Nat
  | none => [0]
  | some l => [1, l.length] ++ l

/-- What the engine reports for one unit, as numbers: lifecycle, text, title,
determined, blockers, resolved intervals. -/
def encAU (x : AU) : List Nat :=
  [lifeN x.v.life, x.v.text.length] ++ x.v.text ++ encOpt x.v.title ++ [if x.det then 1 else 0] ++
    [x.blk.length] ++ x.blk.flatMap blkN ++
    [x.hist.length] ++ x.hist.flatMap (fun i => [i.fr, i.to, i.by_, i.blk.length] ++ i.blk.flatMap blkN)

/-- The engine's applied events, then per universe unit its report. -/
def encRun (U : List Addr) (E : Eng) : List Nat :=
  [E.applied.length] ++ E.applied ++ U.flatMap (fun a => encAU (E.u a))

/-- A case: universe, base units, events, date; the C's report follows. -/
def parseCase (xs : List Nat) : Option (List Addr × List (Addr × UV) × List Event × Nat × List Nat) := do
  let (nu, r) ← take xs
  let (U, r) ← many addr nu r
  let (nb, r) ← take r
  let (bs, r) ← many unitEntry nb r
  let (ne, r) ← take r
  let (es, r) ← many event ne r
  let (t, r) ← take r
  pure (U, bs, es, t, r)

/-- A row: true when the model's report equals the C's. -/
def check (xs : List Nat) : Bool :=
  match parseCase xs with
  | some (U, bs, es, t, out) => encRun U (run U (baseSt bs) es t) == out
  | none => false

/-- The numbers of a table row, written as a string of decimal numbers (a
string literal elaborates far faster than a list of numerals). -/
def numsGo : List Char → Nat → Bool → List Nat → List Nat
  | [], cur, inN, acc => (if inN then cur :: acc else acc).reverse
  | c :: cs, cur, inN, acc =>
    if '0' ≤ c && c ≤ '9' then numsGo cs (cur * 10 + (c.toNat - 48)) true acc
    else numsGo cs 0 false (if inN then cur :: acc else acc)

def nums (s : String) : List Nat := numsGo s.data 0 false []

def checkRow (s : String) : Bool := check (nums s)

end CikLifecycle
