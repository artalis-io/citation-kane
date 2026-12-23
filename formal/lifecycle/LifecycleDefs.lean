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

/-- `a` lies in the subtree of one of `ts`. -/
def covers (ts : List Addr) (a : Addr) : Bool := ts.any (fun t => isPre t a)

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

/-! ## Structural ownership (notes of 2026-12-18)

A split text is its fragments in document order. Each fragment is a run of
tokens with the units that may own it: one when the evidence establishes its
owner, several when it does not (closing words that may be the last point's
own words or its parent's closing words). A unit's own text (the C's text and
closing words) is the fragments it owns, in order; its full text the
fragments its subtree owns, in order (the C's rendering: own words, then the
children, then the closing words, which is document order). -/

structure Frag where
  toks : List Nat
  owners : List Addr
deriving DecidableEq, Repr

/-- A resolution of a split: one owner per fragment, among its possible owners. -/
def resolves : List Frag → List Addr → Bool
  | [], [] => true
  | f :: fs, o :: os => f.owners.contains o && resolves fs os
  | _, _ => false

def ownText : List Frag → List Addr → Addr → List Nat
  | f :: fs, o :: os, u => (if o == u then f.toks else []) ++ ownText fs os u
  | _, _, _ => []

def fullText : List Frag → List Addr → Addr → List Nat
  | f :: fs, o :: os, u => (if isPre u o then f.toks else []) ++ fullText fs os u
  | _, _, _ => []

/-- A fragment is disputed: it has words and two different possible owners. -/
def fragDisputed (f : Frag) : Bool := !f.toks.isEmpty && f.owners.any (fun o => f.owners.any (· != o))

/-- `u` may own a disputed fragment. -/
def disputed (sp : List Frag) (u : Addr) : Bool := sp.any (fun f => fragDisputed f && f.owners.contains u)

/-- The engine's rule for own texts: established unless the unit may own a
disputed fragment. -/
def ownDet (sp : List Frag) (u : Addr) : Bool := !disputed sp u

/-- The condition for full texts: every disputed fragment's possible owners
lie all in `u`'s subtree or all outside it. -/
def fullFixed (sp : List Frag) (u : Addr) : Bool :=
  sp.all (fun f => !fragDisputed f || f.owners.all (isPre u) || f.owners.all (fun o => !isPre u o))

/-- The engine's ownership input from a split: every possible owner of a
disputed fragment, with the fragment's outermost possible owner (its top, by
convention the first) and the number of its possible owners. -/
def ambOf (sp : List Frag) : List (Addr × (Addr × Nat)) :=
  sp.flatMap (fun f => if fragDisputed f then f.owners.map (fun o => (o, (f.owners.headD [], f.owners.length))) else [])

/-! ## Operations and events -/

/-- A payload entry: an address relative to the target (`[]` is the target
itself), its text and title, and its ownership: `some r` when the payload's
split does not establish which unit owns some of its words (closing words read
with the last point, notes of 2026-12-18), `r` the relative address of the
outermost possible owner (the chain's top) and the number of possible owners;
`none` when established. -/
structure PE where
  rel : Addr
  text : List Nat
  title : Option (List Nat)
  own : Option (Addr × Nat)
deriving DecidableEq, Repr

/-! ## Simultaneous text replacement (A3 Phase 2.3, simul)

R/2009/IRM/61 § 100 (2) a) defines a text replacement (szövegcserés
módosítás) as the text that takes the place of a part of a unit's text *in
force* ("valamely hatályos szövegrésze helyébe lépő szöveg"). The replacements
one instruction makes in one unit are therefore all read against the text in
force before the instruction, never against what another of them wrote, and
take effect together (§ 101 (2): at the provision's entry into force). They are
modelled as one simultaneous substitution (`Op.simText`, formed by `items` in
the instruction's step): every replacement is matched against the original
text, the matches are applied at once, and the words outside them are kept.

* A site is one occurrence of a replacement's old words (every position,
  overlapping occurrences included) in a live unit of its scope (`sites`).
* An assignment chooses the sites that are replaced. It is admissible
  (`admB`) when the chosen spans are pairwise disjoint (`indep`: no two
  replacements claim overlapping words, and no occurrence is claimed twice),
  every site is chosen or overlaps a chosen one (`dom`: an occurrence left
  alone lies inside words another replacement takes), and each replacement has
  exactly one chosen site, or at least one when it replaces every occurrence
  (`card`: the exactly-once rule against the original text, with another
  replacement's words excluded).
* A replacement whose own occurrences overlap has no admissible assignment
  (`selfOvl`: where its words begin is not established).
* A site that overlaps no other is chosen in every admissible assignment
  (`iso_forced`), so the assignments enumerated are the uncontested sites with
  any sublist of the contested ones (`cands`). More than `SMAX` contested sites
  are not enumerated: the substitution is refused (`order`, fail closed).
* The result is determined only when an admissible assignment exists and every
  admissible assignment gives the same text (`simRes`); otherwise it is refused
  (`occurrence`). No assignment is ever picked among several that differ.
* The replacements are read in a canonical order (`sortK` by `rkey`), so the
  order in which they are listed never matters (`simul_perm`). -/

/-- One text replacement of a simultaneous substitution: its event, position,
target, old and new words, the every-occurrence flag and whether it is a
pre-commencement change. -/
structure Rep where
  id : Nat
  pos : Nat
  t : Addr
  old : List Nat
  new : List Nat
  all : Bool
  pre : Bool
deriving DecidableEq, Repr

def bn (b : Bool) : Nat := if b then 1 else 0

def aK (a : Addr) : List Nat := a.length :: a.flatMap (fun p => [p.1, p.2])
def lK (l : List Nat) : List Nat := l.length :: l

def lexLe : List Nat → List Nat → Bool
  | [], _ => true
  | _ :: _, [] => false
  | x :: xs, y :: ys => decide (x < y) || (x == y && lexLe xs ys)

/-- A replacement's content key (every field, each list prefixed by its length). -/
def rkey (r : Rep) : List Nat := [r.id, r.pos, bn r.all, bn r.pre] ++ lK r.old ++ lK r.new ++ aK r.t

/-- Insertion of `x` by the key `k`, stable. -/
def insK {α : Type} (k : α → List Nat) (x : α) : List α → List α
  | [] => [x]
  | y :: ys => if lexLe (k x) (k y) then x :: y :: ys else y :: insK k x ys

def sortK {α : Type} (k : α → List Nat) : List α → List α
  | [] => []
  | x :: xs => insK k x (sortK k xs)

/-- Adjacent duplicates removed (on a sorted list: every duplicate). -/
def dedupA {α : Type} [BEq α] : List α → List α
  | [] => []
  | [x] => [x]
  | x :: y :: ys => if x == y then dedupA (y :: ys) else x :: dedupA (y :: ys)

/-- Every position of `o` in `t`, overlapping occurrences included. -/
def occs (o t : List Nat) : List Nat := (List.range t.length).filter (fun p => startsWith o (t.drop p))

/-- An occurrence of a replacement's old words in a unit's text at a position. -/
structure Site where
  r : Rep
  a : Addr
  p : Nat
deriving DecidableEq, Repr

/-- A replacement's sites in the original state: the live units of the
universe `us` in its target's subtree. -/
def sitesR (s : St) (us : List Addr) (r : Rep) : List Site :=
  if r.old.isEmpty then [] else
  us.flatMap (fun a => if isPre r.t a && live (s a).life then (occs r.old (s a).text).map (fun p => ⟨r, a, p⟩) else [])

def sites (s : St) (us : List Addr) (rs : List Rep) : List Site := rs.flatMap (sitesR s us)

/-- Two sites' spans overlap (in one unit). -/
def ovl (x y : Site) : Bool :=
  x.a == y.a && decide (x.p < y.p + y.r.old.length) && decide (y.p < x.p + x.r.old.length)

/-- Pairwise disjoint spans. -/
def indep : List Site → Bool
  | [] => true
  | x :: xs => xs.all (fun y => !ovl x y) && indep xs

/-- Every site of `O` is chosen or overlaps a chosen one. -/
def dom (O X : List Site) : Bool := O.all (fun y => X.any (ovl y))

/-- Exactly one chosen site per replacement, at least one for every occurrence. -/
def card (rs : List Rep) (X : List Site) : Bool :=
  rs.all (fun r => let n := X.countP (fun x => x.r == r); if r.all then decide (1 ≤ n) else n == 1)

def admB (rs : List Rep) (O X : List Site) : Bool := indep X && dom O X && card rs X

/-- A site overlapping another site. -/
def contestedB (O : List Site) (x : Site) : Bool := O.any (fun y => y != x && ovl x y)

def contested (O : List Site) : List Site := O.filter (contestedB O)
def iso (O : List Site) : List Site := O.filter (fun x => !contestedB O x)

/-- Every sublist (each element taken or not). -/
def subs {α : Type} : List α → List (List α)
  | [] => [[]]
  | x :: xs => (subs xs).map (x :: ·) ++ subs xs

/-- The contested sites enumerated at most (the C's AP_SIM_MAX). -/
def SMAX : Nat := 12

/-- A replacement whose own occurrences overlap ("a a" in "a a a"): where its
words begin is not established, so the exactly-once rule cannot be read. -/
def selfOvl (O : List Site) : Bool := O.any (fun x => O.any (fun y => y != x && y.r == x.r && ovl x y))

/-- The admissible assignments: the uncontested sites with any sublist of the
contested ones, filtered by `admB`; none when a replacement's own occurrences
overlap. -/
def cands (s : St) (rs : List Rep) (us : List Addr) : List (List Site) :=
  let O := sites s us rs
  if selfOvl O then [] else ((subs (contested O)).map (fun Y => iso O ++ Y)).filter (admB rs O)

/-- The chosen sites in a unit, by position. -/
def insP (x : Site) : List Site → List Site
  | [] => [x]
  | y :: ys => if x.p ≤ y.p then x :: y :: ys else y :: insP x ys

def sortP : List Site → List Site
  | [] => []
  | x :: xs => insP x (sortP xs)

/-- The text from absolute position `k` with the sites (in position order)
replaced: the words before a site, its new words, then the rest after its old
words. -/
def splice (t : List Nat) (k : Nat) : List Site → List Nat
  | [] => t
  | x :: xs => t.take (x.p - k) ++ x.r.new ++ splice (t.drop (x.p - k + x.r.old.length)) (x.p + x.r.old.length) xs

/-- The units after an assignment: every unit with a chosen site gets its text
spliced; all else is kept. -/
def outU (s : St) (X : List Site) (a : Addr) : UV :=
  if X.any (fun x => x.a == a) then { s a with text := splice (s a).text 0 (sortP (X.filter (fun x => x.a == a))) }
  else s a

def simSame (us : List Addr) (s : St) (X Y : List Site) : Bool := us.all (fun a => outU s X a == outU s Y a)

/-- The determined assignment: an admissible one exists and every admissible
one gives the same units (none: refused). The replacements are read in their
canonical order. -/
def simRes (s : St) (rs : List Rep) (us : List Addr) : Option (List Site) :=
  match cands s (sortK rkey rs) us with
  | [] => none
  | X :: Xs => if Xs.all (simSame us s X) then some X else none

/-- More contested sites than are enumerated. -/
def simBig (s : St) (rs : List Rep) (us : List Addr) : Bool :=
  decide (SMAX < (contested (sites s us (sortK rkey rs))).length)

/-- The effect of a simultaneous substitution on the state. -/
def simEff (s : St) (rs : List Rep) (us : List Addr) : St :=
  match simRes s rs us with
  | some X => outU s X
  | none => s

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
  | commence (ex : List Addr)
  | annulText (old : List Nat) (all : Bool)
  | unitWithOld (annul : Bool) (old : List Nat)
  | unplacedEnd (annul : Bool)
  | simText (rs : List Rep) (us : List Addr)  -- one instruction's replacements in one unit, at once
deriving DecidableEq, Repr

inductive Refusal where
  | absent | exists_ | occurrence | label | state | anchor | uncertainInput | scope | membership | order
deriving DecidableEq, Repr

/-- A unit-level end of a container whose membership is not established for
some unit (`unplacedEnd`, design § 13): never guessed, refused `membership`. -/
def unplaced : Op → Bool
  | .unplacedEnd _ => true
  | _ => false

/-- The text-level types: they change words of live texts, never a unit's
existence or lifecycle (`text_existence_frame`). -/
def textOp : Op → Bool
  | .replaceText .. => true
  | .simText .. => true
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
  | .commence _ => true
  | _ => false

/-- A type that disagrees with its texts: a text type without old words, or
an untyped unit-level end with words. Refused before anything else. -/
def illScoped : Op → Bool
  | .replaceText old _ _ => old.isEmpty
  | .repealText old _ => old.isEmpty
  | .annulText old _ => old.isEmpty
  | .unitWithOld .. => true
  | .simText rs _ => rs.any (fun r => r.old.isEmpty)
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
  co : Bool           -- held with a content-only doubt (correction 7: the driver's evidence rule)
  aft : List Nat      -- the instructions this one must follow on its date (A3 Phase 2.3: an
                      -- established precedence, the driver's evidence; never the order key)
deriving DecidableEq, Repr

/-! ## The order key (design § 3, with the phase of the model notes) -/

def date (e : Event) : Nat := e.eff.getD e.prom

def isCommence : Op → Bool
  | .commence _ => true
  | _ => false

/-- Phase 0: pre-commencement changes; 1: commencement; 2: everything else. -/
def phase (e : Event) : Nat := if e.pre then 0 else if isCommence e.op then 1 else 2

def key (e : Event) : List Nat := [date e, phase e, e.prom, e.inst, e.pos]

def keyLe (a b : Event) : Bool := lexLe (key a) (key b)

/-- Insertion sort by the key (structural, so `decide` evaluates it). -/
def insE (e : Event) : List Event → List Event
  | [] => [e]
  | x :: xs => if keyLe e x then e :: x :: xs else x :: insE e xs

def sortE : List Event → List Event
  | [] => []
  | e :: es => insE e (sortE es)

/-- Two events of one instruction, date and phase. -/
def sameE (f e : Event) : Bool := f.instr == e.instr && date f == date e && phase f == phase e

/-- Consecutive events of one instruction (date and phase) form one atomic group. -/
def groupGo : List Event → List (List Event) → List (List Event)
  | [], acc => acc.reverse
  | e :: es, [] => groupGo es [[e]]
  | e :: es, g :: acc =>
    match g with
    | f :: _ => if sameE f e then groupGo es ((g ++ [e]) :: acc) else groupGo es ([e] :: g :: acc)
    | [] => groupGo es ([e] :: acc)

/-- Two runs of one instruction, date and phase. -/
def sameG (g h : List Event) : Bool :=
  match g, h with
  | f :: _, e :: _ => sameE f e
  | _, _ => false

/-- One instruction is one group per date and phase (A3 Phase 2.3, iorder): its
later runs join its first, whatever other instructions' events lie between
them in the order key (their carrier positions). -/
def gatherGo : Nat → List (List Event) → List (List Event)
  | 0, l => l
  | _ + 1, [] => []
  | n + 1, g :: gs => (g ++ (gs.filter (sameG g)).flatten) :: gatherGo n (gs.filter (fun h => !sameG g h))

def groups (es : List Event) : List (List Event) := gatherGo (groupGo es []).length (groupGo es [])

/-! ## Preconditions (design § 4) -/

/-- The payload's entry at a relative address; the target itself always has
one (empty when the payload names none). -/
def payAt (pay : List PE) (r : Addr) : Option (List Nat × Option (List Nat)) :=
  match pay.find? (fun p => p.rel == r) with
  | some p => some (p.text, p.title)
  | none => if r == [] then some ([], none) else none

/-- The payload entry's ownership at a relative address (`payAt`'s entry). -/
def payOwn (pay : List PE) (r : Addr) : Option (Addr × Nat) :=
  match pay.find? (fun p => p.rel == r) with
  | some p => p.own
  | none => none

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
  if unplaced e.op then some .membership else
  match e.op with
  | .insert lbl _ anc =>
    if (s e.target).life != .absent then some .exists_
    else if !live (s (parent e.target)).life then some .absent
    else if e.pre && (s (parent e.target)).life != .awaiting then some .state
    else if lastLabel e.target != some lbl then some .label
    else match anc with
      | some x => if (s x).life == .absent then some .anchor else none
      | none => none
  | .commence _ =>
    if (s e.target).life == .absent then some .absent
    else if (s e.target).life != .awaiting && (s e.target).life != .never then some .state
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
      | .simText rs us =>
        if rs.any (fun r => (s r.t).life == .absent) then some .absent
        else if rs.any (fun r => !live (s r.t).life) then some .state
        else if rs.any (fun r => r.pre && (s r.t).life != .awaiting) then some .state
        else if simBig s rs us then some .order
        else if (simRes s rs us).isSome then none else some .occurrence
      | _ => none

/-- The units whose values the precondition and the effect read besides the
unit itself. -/
def reads (U : List Addr) (e : Event) : List Addr :=
  match e.op with
  | .insert _ _ anc => e.target :: parent e.target :: anc.toList
  | .replaceText .. => e.target :: subtree U e.target
  | .repealText .. => e.target :: subtree U e.target
  | .annulText .. => e.target :: subtree U e.target
  | .simText rs us => e.target :: rs.map (·.t) ++ us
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
  | .unplacedEnd _ => s a
  | .simText rs us => if isPre e.target a then simEff s rs us a else s a
  | .replaceTitle new => if a == e.target then { s a with title := some new } else s a
  | .repeal => if isPre e.target a then endV (s a) else s a
  | .annul => if isPre e.target a then endV (s a) else s a
  | .commence ex =>
    if isPre e.target a && !covers ex a && (s a).life == .awaiting then { s a with life := .inForce } else s a

/-- The effect overwrites `a`: its new value does not depend on `a`'s old one
(a re-enacted or inserted unit of the payload). -/
def ow (e : Event) (a : Addr) : Bool :=
  match e.op with
  | .reenact _ pay => isPre e.target a && (payAt pay (a.drop e.target.length)).isSome
  | .insert _ pay _ => isPre e.target a && (payAt pay (a.drop e.target.length)).isSome
  | _ => false

/-- The payload's ownership at `a`: the (absolute) top of the chain and the
number of possible owners, when the payload's split does not establish `a`'s
own text. -/
def owTop (e : Event) (a : Addr) : Option (Addr × Nat) :=
  match e.op with
  | .reenact _ pay => (payOwn pay (a.drop e.target.length)).map (fun p => (e.target ++ p.1, p.2))
  | .insert _ pay _ => (payOwn pay (a.drop e.target.length)).map (fun p => (e.target ++ p.1, p.2))
  | _ => none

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
  | owner (top : Addr) (n : Nat)  -- a possible owner of disputed words: the chain's outermost, its size
  | iorder (ev : Nat)  -- orders of one instruction's operations disagree (A3 Phase 2.3): its first event
deriving DecidableEq, Repr

def isOwnerB : Blk → Bool
  | .owner .. => true
  | _ => false

/-- A resolved interval: from, to, the resolving event, its blockers. -/
structure Iv where
  fr : Nat
  to : Nat
  by_ : Nat
  blk : List Blk
deriving DecidableEq, Repr

/-- A unit as the engine reports it: its value; `det`, the value is
determined; `ex`, its lifecycle and title are (only the text may be open:
disputed ownership, notes of 2026-12-18); its blockers, the date it became
uncertain and its resolved intervals. -/
structure AU where
  v : UV
  det : Bool
  ex : Bool
  wd : Bool
  blk : List Blk
  since : Nat
  hist : List Iv
deriving DecidableEq, Repr

structure Eng where
  u : Addr → AU
  sticky : List Addr
  applied : List Nat
  fsticky : List (Addr × List Addr)

/-- An unresolved commencement whose doubt is the date only covers the unit:
its target's subtree, outside its exceptions (A3 Phase 2.2). -/
def fcov (E : Eng) (a : Addr) : Bool := E.fsticky.any (fun p => isPre p.1 a && !covers p.2 a)

/-- The same engine state, its universe's units tabulated (so evaluation
does not recompute earlier steps; `norm_u`: nothing changes). -/
def norm (U : List Addr) (E : Eng) : Eng :=
  let tbl := U.map (fun a => (a, E.u a))
  { E with u := fun a => match tbl.find? (fun p => p.1 == a) with
      | some p => p.2
      | none => E.u a }

def vals (E : Eng) : St := fun a => (E.u a).v

def addB (bs : List Blk) (b : Blk) : List Blk := if bs.contains b then bs else bs ++ [b]

/-- Every unit in a target's subtree becomes uncertain, with the blockers. -/
def markU (E : Eng) (ts : List Addr) (bs : List Blk) (d : Nat) : Eng :=
  { E with u := fun a =>
      let x := E.u a
      if covers ts a then { x with det := false, ex := false, wd := false, blk := bs.foldl addB x.blk, since := if x.det then d else x.since }
      else x }

/-- Every unit in a target's subtree loses its determined value; its
existence stays determined where `kp` says the doubt cannot reach it (typed
uncertainty, correction 7) and no unresolved time covers it. `markU` is the
operation-level case (`kp` false everywhere). -/
def markK (E : Eng) (ts : List Addr) (kp : Addr → Bool) (bs : List Blk) (d : Nat) : Eng :=
  { E with u := fun a =>
      let x := E.u a
      if covers ts a then { x with det := false, ex := x.ex && kp a && !covers E.sticky a, wd := false, blk := bs.foldl addB x.blk, since := if x.det then d else x.since }
      else x }

/-- One applied event: values by the effect; a unit stays determined, or
becomes determined when the effect overwrites it with a payload unit whose own
text the payload establishes (resolution, kept in its history), unless an
unresolved time covers it. A unit the effect overwrites with a disputed
payload unit has its lifecycle and title determined, not its text, and the
blocker `owner`; an overwritten unit drops its earlier owner blockers. Its
wording (`wd`: text, title and whether it is live) follows the same rule,
except that an unresolved commencement (`fcov`) does not reach it: it may
change only whether the unit is in force (A3 Phase 2.2). -/
def aApply (E : Eng) (e : Event) (d : Nat) : Eng :=
  let v' := effOp (vals E) e
  { E with u := fun a =>
      let x := E.u a
      if isPre e.target a then
        let sk := covers E.sticky a
        let fk := fcov E a
        let w := ow e a
        let ot := if w then owTop e a else none
        let nd := (if w then ot.isNone else x.det) && !sk && !fk
        let ne := (w || x.ex) && !sk && !fk
        let nw := (if w then ot.isNone else x.wd) && !sk
        let kept := if w then x.blk.filter (fun k => !isOwnerB k) else x.blk
        { v := v' a, det := nd, ex := ne, wd := nw,
          blk := if nd then [] else match ot with | some t => addB kept (.owner t.1 t.2) | none => kept,
          since := if x.det && !nd then d else x.since,
          hist := if nd && !x.det then x.hist ++ [⟨x.since, d, e.id, x.blk⟩] else x.hist }
      else x }

/-- Operations whose preconditions and effects read only lifecycles and
titles: their target need only exist determinedly (`ex`). The untyped
`unitWithOld` is the engine's ANNUL or REPEAL carrying words, which the C
classes by its operation number (an end): it needs its target's existence,
then is refused `scope` (integration, 2026-12-18). -/
def lifeOp : Op → Bool
  | .reenact .. => true
  | .repeal => true
  | .annul => true
  | .commence _ => true
  | .replaceTitle _ => true
  | .unitWithOld .. => true
  | .unplacedEnd _ => true
  | _ => false

/-- The engine can decide the event's precondition and effect: a text
operation or an insertion needs what it reads determined, an operation of
`lifeOp` only its target's existence. -/
def ready (U : List Addr) (E : Eng) (e : Event) : Bool :=
  if lifeOp e.op then (E.u e.target).ex else (reads U e).all (fun a => (E.u a).det)

inductive Outcome where
  | ok (E : Eng)
  | refused (ev : Nat) (r : Refusal)
  | input (ev : Nat)

def tryG (U : List Addr) (d : Nat) : Eng → List Event → Outcome
  | E, [] => .ok E
  | E, e :: es =>
    if !ready U E e then .input e.id
    else match preOp U (vals E) e with
      | some r => .refused e.id r
      | none => tryG U d (aApply E e d) es

def uncertainE (e : Event) : Bool := !e.certain || e.eff.isNone

def gUnc (g : List Event) : Bool := g.any uncertainE

def targets (g : List Event) : List Addr := g.map (·.target)

def heldBlk (g : List Event) : List Blk :=
  g.flatMap (fun e => (if e.certain then [] else [Blk.held e.id]) ++ (if e.eff.isNone then [Blk.time e.id] else []))

/-! ### Typed uncertainty (correction 7, docs/design/mt-p21-typed-uncertainty.md)

A held event's doubt is content only when the driver's evidence says so
(`co`: the record's operation, target and time verified and only payload
reasons hold it; in mode C a ledger operation with a payload blocker) and
its operation cannot change existence: a text operation, or a re-enactment
whose payload keeps its target's title. Its completions keep the lifecycle
and title of every unit `coKeep` names (a text operation: its whole
subtree; a re-enactment: its target, whose descendants the payload may
restructure). Everything else is operation-level (Phase 2's rule). A refused
text operation whose occurrence check failed raises only content: it was not
applied, and none of its completions changes a lifecycle. -/

/-- An operation on words (ReplaceText, DeleteText, AnnulText): its content
completions and refusals keep lifecycles. (`textOp` of the destructive-scope
rules also counts ReplaceTitle, which changes a title, so existence.) -/
def wordOp : Op → Bool
  | .replaceText .. => true
  | .simText .. => true
  | .repealText .. => true
  | .annulText .. => true
  | _ => false

/-- The title a re-enactment's payload gives its target (none: it keeps its own). -/
def rootTitle (pay : List PE) : Option (List Nat) :=
  match payAt pay [] with
  | some (_, ti) => ti
  | none => none

def coOp : Op → Bool
  | .reenact _ pay => (rootTitle pay).isNone
  | .replaceText .. => true
  | .repealText .. => true
  | .annulText .. => true
  | _ => false

/-- A held event whose doubt is content only (dated: an unresolved time is T). -/
def coEv (e : Event) : Bool := !e.certain && e.co && e.eff.isSome && coOp e.op

/-- The units whose lifecycle and title a content completion of `e` keeps. -/
def coKeep (e : Event) (a : Addr) : Bool := if wordOp e.op then true else a == e.target

/-- A held group keeps `a`'s existence: no unresolved time, and every event
of the group over `a` is content-only and keeps it. -/
def keepG (g : List Event) (a : Addr) : Bool :=
  g.all (fun e => e.eff.isSome) && g.all (fun e => !isPre e.target a || (coEv e && coKeep e a))

/-- A refused group keeps `a`'s existence: the refusal is an occurrence and
every event of the group over `a` is a text operation. -/
def refKeep (g : List Event) (r : Refusal) (a : Addr) : Bool :=
  r == .occurrence && g.all (fun e => !isPre e.target a || wordOp e.op)

/-! ### Commencement whose date is unresolved (A3 Phase 2.2)

A commencement read from a commencement clause whose operation and scope
are established and only the date is not (`co` on a COMMENCE of unresolved
time: the driver's evidence; conflicting clauses are such a commencement,
from the earliest date any of them gives). It may make its scope (the
target's subtree outside its exceptions) enter into force at any later step,
or never; it changes no wording. The engine marks exactly that scope:
lifecycle undetermined (in force or not), wording kept, and the scope stays
covered (`fsticky`) so no later step determines the lifecycle again. -/

/-- The exceptions of a commencement (none for any other operation). -/
def exOf : Op → List Addr
  | .commence ex => ex
  | _ => []

/-- An unresolved commencement whose doubt is its date only. -/
def foEv (e : Event) : Bool := e.co && isCommence e.op && e.eff.isNone

/-- A group of such commencements only. -/
def foG (g : List Event) : Bool := !g.isEmpty && g.all foEv

/-- The scope of a group of commencements: the targets' subtrees outside
their exceptions. -/
def fScope (g : List Event) (a : Addr) : Bool := g.any (fun e => isPre e.target a && !covers (exOf e.op) a)

def markF (E : Eng) (g : List Event) (d : Nat) : Eng :=
  { E with u := fun a =>
      let x := E.u a
      if fScope g a then { x with det := false, ex := false, blk := (heldBlk g).foldl addB x.blk, since := if x.det then d else x.since }
      else x, fsticky := E.fsticky ++ g.map (fun e => (e.target, exOf e.op)) }

def estepG (U : List Addr) (d : Nat) (E : Eng) (g : List Event) : Eng :=
  if gUnc g then
    if foG g then markF E g d else
    let E1 := markK E (targets g) (keepG g) (heldBlk g) d
    if g.any (fun e => e.eff.isNone) then { E1 with sticky := E1.sticky ++ targets g } else E1
  else match tryG U d E g with
    | .ok E' => { E' with applied := E'.applied ++ g.map (·.id) }
    | .refused ev r => markK E (targets g) (refKeep g r) [.refused ev r] d
    | .input ev => markU E (targets g) [.input ev] d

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

/-- `x` inserted at every place of a list (first in front). -/
def insAll {α : Type} (x : α) : List α → List (List α)
  | [] => [[x]]
  | y :: ys => (x :: y :: ys) :: (insAll x ys).map (y :: ·)

/-- Every order of a list (the list itself first). -/
def perms {α : Type} : List α → List (List α)
  | [] => [[]]
  | x :: xs => (perms xs).flatMap (insAll x)

/-- Two reports with one determination and value. -/
def sameAU (x y : AU) : Bool := x.det == y.det && x.ex == y.ex && x.wd == y.wd && x.v == y.v

/-- An order's unit `r` against the canonical unit `x`: its determined value,
its determined lifecycle and title, its determined wording. -/
def disD (r x : AU) : Bool := x.det && !(r.det && r.v == x.v)
def disX (r x : AU) : Bool := x.ex && !(r.ex && r.v.life == x.v.life && r.v.title == x.v.title)
def disW (r x : AU) : Bool :=
  x.wd && !(r.wd && r.v.text == x.v.text && r.v.title == x.v.title && live r.v.life == live x.v.life)

/-! ## The orders of one instruction's operations (A3 Phase 2.3, iorder)

The operations of one instruction carry no execution order of their own. The
engine applies them in turn, each to the text the earlier ones left (a text
operation checks its occurrences there), so the order can matter; but an
amending provision takes effect at one time and its text lists its changes
without sequencing them, so neither the textual position nor the input order
is evidence of an order. Every order of the operations is admissible (`perms`).
The engine applies one representative, the canonical order (`icanon`: by
position, then content, `ekey`; never the input index), and keeps a unit's
value, lifecycle and wording determined only when every order gives the same
(`mergeI`); any disagreement adds the blocker `iorder` naming the instruction
(its canonical first event). When the orders of the interaction components
(`iInt`) number more than `IMAX`, the admissible set is not established and
the instruction is refused (`order`, fail closed). A held instruction applies
nothing; an instruction of one operation has one order. -/

/-- The C's operation numbers (src/apply/apply.h, the driver's mapping). -/
def opc : Op → Nat
  | .reenact .. => 0 | .insert .. => 1 | .replaceText .. => 2 | .repealText .. => 3
  | .replaceTitle _ => 4 | .repeal => 5 | .annul => 6 | .commence _ => 7 | .annulText .. => 8
  | .unitWithOld an _ => if an then 6 else 5
  | .unplacedEnd an => if an then 6 else 5
  | .simText .. => 10

def oldOf : Op → List Nat
  | .replaceText o _ _ => o | .repealText o _ => o | .annulText o _ => o | .unitWithOld _ o => o
  | _ => []

def newOf : Op → List Nat
  | .replaceText _ n _ => n | .replaceTitle n => n
  | _ => []

def allOf : Op → Nat
  | .replaceText _ _ a => if a then 1 else 0
  | .repealText _ a => if a then 1 else 0
  | .annulText _ a => if a then 1 else 0
  | _ => 0

def peK (p : PE) : List Nat :=
  aK p.rel ++ lK p.text ++ (match p.title with | none => [0] | some t => 1 :: lK t)

def payK : Op → List Nat
  | .reenact _ pay => pay.length :: pay.flatMap peK
  | .insert _ pay _ => pay.length :: pay.flatMap peK
  | _ => [0]

def ancK : Op → List Nat
  | .insert _ _ (some x) => 1 :: aK x
  | _ => [0]

/-- The content key of an operation (the C's `iop_cmp`): position, type, target
(from, range, to), old words, new words, all, payload units, anchor, a
commencement's exceptions; every list prefixed by its length. -/
def ekey (e : Event) : List Nat :=
  [e.pos, opc e.op, 1] ++ aK e.target ++ [0] ++ aK e.target ++ lK (oldOf e.op) ++ lK (newOf e.op) ++
    [allOf e.op] ++ payK e.op ++ ancK e.op ++ ((exOf e.op).length :: (exOf e.op).flatMap aK)

/-- The operations of a group: consecutive events with one id are one
operation of the C (the model's expansion of a container end into copies,
`trEv`). -/
def glueStep (e : Event) : List (List Event) → List (List Event)
  | (f :: fs) :: bs => if e.id == f.id then (e :: f :: fs) :: bs else [e] :: (f :: fs) :: bs
  | bs => [e] :: bs

def glue (g : List Event) : List (List Event) := g.foldr glueStep []

def bkey (b : List Event) : List Nat := match b with | e :: _ => ekey e | [] => []

/-- Insertion of an operation by its content key, stable. -/
def insB (b : List Event) : List (List Event) → List (List Event)
  | [] => [b]
  | x :: xs => if lexLe (bkey b) (bkey x) then b :: x :: xs else x :: insB b xs

def sortB : List (List Event) → List (List Event)
  | [] => []
  | b :: bs => insB b (sortB bs)

/-- The canonical order of an instruction's operations. -/
def icanon (g : List Event) : List Event := (sortB (glue g)).flatten

/-- A title change and an operation strictly inside its target commute (the
title change alters the title only; the C's `title_apart`). -/
def titleApart (e f : Event) : Bool :=
  (match e.op with | .replaceTitle _ => true | _ => false) &&
    isPre e.target f.target && f.target != e.target &&
    (match f.op with | .insert _ _ (some x) => isPre e.target x && x != e.target | _ => true)

/-- Two operations interact (the block's relation on single operations, but for
a title change and an operation strictly inside its target). -/
def iInt (U : List Addr) (e f : Event) : Bool := interact U [e] [f] && !titleApart e f && !titleApart f e

def iStep (U : List Addr) (g : List Event) (s : List Nat) : List Nat :=
  (List.range g.length).filter (fun j => s.contains j || s.any (fun i =>
    match g[i]?, g[j]? with
    | some x, some y => iInt U x y
    | _, _ => false))

def iReach (U : List Addr) (g : List Event) : Nat → List Nat → List Nat
  | 0, s => s
  | n + 1, s => iReach U g n (iStep U g s)

/-- The sizes of the interaction components, each counted at its first operation. -/
def iComps (U : List Addr) (g : List Event) : List Nat :=
  (List.range g.length).filterMap (fun i =>
    let c := iReach U g g.length [i]
    if c.head? == some i then some c.length else none)

def fact : Nat → Nat
  | 0 => 1
  | n + 1 => (n + 1) * fact n

/-- The orders the engine enumerates: the product of its components' orders. -/
def iOrders (U : List Addr) (g : List Event) : Nat := (iComps U g).foldl (fun p m => p * fact m) 1

/-- The bound (the C's AP_IORDER_MAX, 7!). -/
def IMAX : Nat := 5040

def iBig (U : List Addr) (g : List Event) : Bool := decide (IMAX < iOrders U g)

/-- The consensus of the orders `rs` of one instruction on its canonical run
`C`: as `mergeU`, the disagreeing units naming the instruction (`n`). -/
def mergeI (rs : List Eng) (C : Eng) (n : Nat) (d : Nat) : Eng :=
  { C with u := fun a =>
      let x := C.u a
      if rs.any (fun r => !sameAU (r.u a) x) then
        { x with det := x.det && !rs.any (fun r => disD (r.u a) x),
                 ex := x.ex && !rs.any (fun r => disX (r.u a) x),
                 wd := x.wd && !rs.any (fun r => disW (r.u a) x),
                 blk := addB x.blk (.iorder n),
                 since := if x.det && rs.any (fun r => disD (r.u a) x) then d else x.since }
      else x }

/-! ### The items of an instruction (A3 Phase 2.3, simul)

An instruction's text replacements (ReplaceText, R/2009/IRM/61 § 100 (2) a))
of one target take effect together against the text in force: they form one
simultaneous substitution (`simEv`, `Op.simText`), which the order enumeration
treats as one item. Every other operation (insertion, re-enactment, repeal,
annulment, title change, commencement, and the repeal or annulment of words,
which § 116 (1) keeps out of a replacement provision) is an item of its own and
keeps the order treatment. A target with one replacement keeps it as is. The
substitution's replacements are in their canonical order, and its other fields
are functions of them, so the items do not depend on the input order
(`items_perm`). -/

def isRep (e : Event) : Bool :=
  match e.op with
  | .replaceText .. => true
  | _ => false

def repOf (e : Event) : Rep := ⟨e.id, e.pos, e.target, oldOf e.op, newOf e.op, allOf e.op == 1, e.pre⟩

/-- The replacements of a target. -/
def atT (g : List Event) (t : Addr) : List Event := g.filter (fun e => isRep e && e.target == t)

/-- A replacement that shares its target with another. -/
def inSim (g : List Event) (e : Event) : Bool := isRep e && decide (2 ≤ (atT g e.target).length)

/-- The targets of the simultaneous substitutions, in canonical order. -/
def simTs (g : List Event) : List Addr := dedupA (sortK aK ((g.filter (inSim g)).map (·.target)))

def minPos : List Rep → Nat
  | [] => 0
  | r :: rs => rs.foldl (fun m x => min m x.pos) r.pos

def rep0 : Rep := ⟨0, 0, [], [], [], false, false⟩

/-- A replacement's content key, then its event (A3 Phase 2.3, prov): the C's
`iop_cmp` on the fields one target's replacements can differ in (position, old
words, new words, every-occurrence), the event id last. -/
def ckey (r : Rep) : List Nat := [r.pos] ++ lK r.old ++ lK r.new ++ [bn r.all, r.id]

/-- The simultaneous substitution of a target: its replacements in canonical
order over the target's subtree; the first of them by content (`ckey`) names
it, so the name never depends on event ids alone (ids are input positions);
its position is the replacements' first. -/
def simEv (U : List Addr) (g : List Event) (t : Addr) : Event :=
  let rs := sortK rkey ((atT g t).map repOf)
  ⟨((sortK ckey rs).headD rep0).id, 0, .simText rs (subtree U t), t, rs.any (·.pre), some 0, 0, 0, minPos rs,
    true, false, []⟩

/-- The items of an instruction: the operations that are not part of a
simultaneous substitution, then the substitutions. -/
def items (U : List Addr) (g : List Event) : List Event :=
  g.filter (fun e => !inSim g e) ++ (simTs g).map (simEv U g)

/-- The applied events of an instruction's canonical run, recorded as the
instruction's own events in canonical order `g` (a simultaneous substitution
stands for its replacements' events). -/
def fixA (E : Eng) (g : List Event) (C : Eng) : Eng :=
  { C with applied := if C.applied.length == E.applied.length then C.applied else E.applied ++ g.map (·.id) }

/-- One instruction: held, refused above the bound, or the canonical order of its
items with the consensus of every order. -/
def estepI (U : List Addr) (d : Nat) (E : Eng) (g : List Event) : Eng :=
  if g.length ≤ 1 then estepG U d E g
  else if gUnc g then estepG U d E (icanon g)
  else if iBig U (items U g) then markU E (targets (items U g)) [.refused (gId (icanon (items U g))) .order] d
  else mergeI ((perms (items U g)).map (estepG U d E)) (fixA E (icanon g) (estepG U d E (icanon (items U g))))
    (gId (icanon (items U g))) d

def stepN (U : List Addr) (d : Nat) (E : Eng) (g : List Event) : Eng := norm U (estepI U d E g)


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

/-! ## The admissible orders of a block (A3 Phase 2.3)

The groups of a block (one date and phase) carry no order of their own: the
order key's promulgation, instrument and position are never evidence of the
order in which same-day instructions take effect. An order of the block is
admissible when it respects every precedence the events state (`aft`: an
instruction a group must follow, established by the driver with its
provenance); when no order respects them all (contradictory precedence),
every order is. The engine applies one admissible order (`canon`) and keeps a
unit's value, lifecycle or wording determined only when every admissible order
gives the same (`mergeU`): incomparable instructions that commute may be
applied in either order, a consensus of every admissible order is accepted,
and where admissible orders differ the uncertainty is kept, with the block's
groups as blockers (`conflict`). -/

/-- A group's instruction. -/
def gIns (g : List Event) : Nat := match g with | e :: _ => e.instr | [] => 0

/-- `g` names `h`'s (other) instruction as one it must follow. -/
def req (g h : List Event) : Bool := gIns g != gIns h && g.any (fun e => e.aft.contains (gIns h))

/-- No group comes before one it must follow. -/
def resp : List (List Event) → Bool
  | [] => true
  | g :: gs => gs.all (fun h => !req g h) && resp gs

/-- The admissible orders of a block. -/
def adm (b : List (List Event)) : List (List (List Event)) :=
  if ((perms b).filter resp).isEmpty then perms b else (perms b).filter resp

/-- The first element satisfying `p`, and the others in order. -/
def pick {α : Type} (p : α → Bool) : List α → Option (α × List α)
  | [] => none
  | x :: xs => if p x then some (x, xs) else (pick p xs).map (fun q => (q.1, x :: q.2))

/-- Repeatedly the first remaining group that follows no other remaining one;
when none does, the rest as they stand. -/
def topo : Nat → List (List Event) → List (List Event)
  | 0, l => l
  | n + 1, l => match pick (fun g => l.all (fun h => !req g h)) l with
    | some q => q.1 :: topo n q.2
    | none => l

/-- The order the engine applies: `topo` when it is admissible, otherwise the
first admissible order (the block itself when the precedence is contradictory). -/
def canon (b : List (List Event)) : List (List Event) :=
  if resp (topo b.length b) then topo b.length b else (adm b).headD b

/-- A block's groups in one order, from `E`. -/
def runB (U : List Addr) (d : Nat) (E : Eng) (o : List (List Event)) : Eng := o.foldl (stepN U d) E

/-- The blockers of a unit admissible orders differ on: the groups whose
targets cover it (all of the block's when none does), in the applied order. -/
def cBlk (c : List (List Event)) (a : Addr) : List Blk :=
  (if (c.filter (fun g => covers (targets g) a)).isEmpty then c
   else c.filter (fun g => covers (targets g) a)).map (fun g => Blk.conflict (gId g))

/-- The consensus of the runs `rs` (every admissible order) on the canonical
run `C`: a unit keeps a determined dimension only when every run determines it
the same. -/
def mergeU (rs : List Eng) (C : Eng) (c : List (List Event)) (d : Nat) : Eng :=
  { C with u := fun a =>
      let x := C.u a
      if rs.any (fun r => !sameAU (r.u a) x) then
        { x with det := x.det && !rs.any (fun r => disD (r.u a) x),
                 ex := x.ex && !rs.any (fun r => disX (r.u a) x),
                 wd := x.wd && !rs.any (fun r => disW (r.u a) x),
                 blk := (cBlk c a).foldl addB x.blk,
                 since := if x.det && rs.any (fun r => disD (r.u a) x) then d else x.since }
      else x }

def stepBlock (U : List Addr) (E : Eng) (b : List (List Event)) : Eng :=
  norm U (mergeU ((adm b).map (runB U (bDate b) E)) (runB U (bDate b) E (canon b)) (canon b) (bDate b))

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

/-- The owner blockers of a unit from the split's ownership input. -/
def ownB (amb : List (Addr × (Addr × Nat))) (a : Addr) : List Blk :=
  (amb.filter (fun p => p.1 == a)).map (fun p => Blk.owner p.2.1 p.2.2)

/-- The engine's initial state: every unit determined, except the possible
owners of disputed words, whose existence is determined and text is not. -/
def initO (s : St) (amb : List (Addr × (Addr × Nat))) : Eng :=
  ⟨fun a => ⟨s a, (ownB amb a).isEmpty, true, (ownB amb a).isEmpty, ownB amb a, 0, []⟩, [], [], []⟩

def initE (s : St) : Eng := initO s []

def runFrom (U : List Addr) (E : Eng) (es : List Event) (t : Nat) : Eng :=
  (blocks (schedule es t)).foldl (stepBlock U) E

def runO (U : List Addr) (s : St) (amb : List (Addr × (Addr × Nat))) (es : List Event) (t : Nat) : Eng :=
  runFrom U (initO s amb) es t

def run (U : List Addr) (s : St) (es : List Event) (t : Nat) : Eng := runFrom U (initE s) es t

/-- The units of the universe that still carry an owner blocker. -/
def carriers (U : List Addr) (E : Eng) (k : Blk) : List Addr := U.filter (fun u => (E.u u).blk.contains k)

/-- A chain of disputed ownership is intact and inside `a`: its top lies in
`a`'s subtree, every possible owner still carries its blocker (none was
overwritten), and all have one lifecycle (none was repealed or commenced
alone). Text operations and insertions never touch it (they need what they
read determined). -/
def chainIn (U : List Addr) (E : Eng) (a : Addr) (l : Life) (k : Blk) : Bool :=
  match k with
  | .owner top n => isPre a top && (carriers U E k).length == n &&
      (carriers U E k).all (fun c => (E.u c).v.life == l)
  | _ => false

/-- The engine's full-text determination: every unit of `a`'s subtree is
determined, or has its existence determined and only blockers of intact
chains inside `a` (`fullFixed`: the full text does not depend on which
possible owner holds the disputed words). -/
def fullDet (U : List Addr) (E : Eng) (a : Addr) : Bool :=
  (subtree U a).all (fun b => (E.u b).det ||
    ((E.u b).ex && !(E.u b).blk.isEmpty && (E.u b).blk.all (chainIn U E a (E.u b).v.life)))

/-! ## The typed status (design § 2 and § 7)

A unit's status: existence (E), content (C), structure (S), time (T), each
known or not, and completeness (K) as a label. C is known when the value is,
or when the existence is and only structural blockers stand (disputed
ownership, a refused label): its words are fixed, their owner is not. S is
unknown exactly when a structural blocker stands. T is unknown under an
unresolved time. K lists the missing issues and open items published by the
date (`kOf`): it is computed from them alone, never from the events. -/

def isSB : Blk → Bool
  | .owner .. => true
  | .refused _ .label => true
  | _ => false

structure TS where
  e : Bool
  c : Bool
  s : Bool
  t : Bool
deriving DecidableEq, Repr

def tstatus (E : Eng) (a : Addr) : TS :=
  let x := E.u a
  ⟨x.ex, x.det || (x.ex && !x.blk.isEmpty && x.blk.all isSB), x.blk.all (fun k => !isSB k),
    !covers E.sticky a && !fcov E a⟩

/-! ## The three dimensions of a unit (A3 Phase 2.2)

Existence (enacted or inserted and not removed: `live`), wording (its text
and title) and entry into force (not yet, in force, no longer, never) are
tracked separately: a unit can have its wording determined while awaiting
commencement, or while the date of its commencement is unresolved. -/

inductive Force where
  | notEnacted | notYet | inForce | noLonger | never
deriving DecidableEq, Repr

def forceOf : Life → Force
  | .absent => .notEnacted
  | .awaiting => .notYet
  | .inForce => .inForce
  | .repealed => .noLonger
  | .never => .never

/-- What the engine knows of a unit: its existence, its wording, its entry
into force. -/
structure Dims where
  existence : Bool
  wording : Bool
  force : Bool
deriving DecidableEq, Repr

def dims (E : Eng) (a : Addr) : Dims := ⟨(E.u a).ex || (E.u a).wd, (E.u a).wd, (E.u a).ex⟩

/-- The completeness label: the missing issues and open items (id, date of
earliest possible publication) that could reach a unit at `t`. -/
def kOf (ks : List (Nat × Nat)) (t : Nat) : List Nat := (ks.filter (fun k => decide (k.2 ≤ t))).map (·.1)

/-- The engine's report for one unit: its typed status and its K label. -/
def report (E : Eng) (ks : List (Nat × Nat)) (t : Nat) (a : Addr) : TS × List Nat := (tstatus E a, kOf ks t)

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

def optOwn (xs : List Nat) : Option (Option (Addr × Nat) × List Nat) := do
  let (f, r) ← take xs
  if f == 0 then pure (none, r) else do
    let (a, r) ← addr r
    let (n, r) ← take r
    pure (some (a, n), r)

def pe (xs : List Nat) : Option (PE × List Nat) := do
  let (a, r) ← addr xs
  let (t, r) ← nList r
  let (ti, r) ← optList r
  let (ow, r) ← optOwn r
  pure (⟨a, t, ti, ow⟩, r)

/-! ### Ownership shapes (the `own` rows)

Small acts with a list whose closing words the split may or may not give an
owner. driver.c composes a shape's text from numbered words (its `vocab`) and
splits it with the real splitter; the model derives the base from the shape by
the evidence rules of the notes of 2026-12-18:
- a unit's opening words, and every word the split reads before a child's
  label, are its own (established);
- words after the first line of a list's last descendant may be closing
  words of every unit above it on its chain of last children (its point, the
  paragraph), up to the outermost one with opening words of its own;
- the last unit owns them when it has one line, or no unit above it has
  opening words; a short line, then a line in lower case, is a block break
  (not a wrapped line), so the last unit does not own them; otherwise
  (a long line, or an upper-case next line) every unit on the chain may.
Words: 1 "1.", 2 "§", 3 "2.", 4 "(1)", 5 "(2)", 6 "a)", 7 "b)", 8 "c)",
9 "ca)", 10 "cb)", 11 "d)", 12 opening words, 13-15 a), b), c)'s words,
16 c)'s opening words, 17 ca)'s words, 18 "zaro", 19 "Zaro", 20 "szo",
21 "masodik", 22 a long word, 23-24 replacement words, 25 "cc)", 26 "(3)". -/

structure Shape where
  top : Nat      -- 0: § 1 (1) with points, then (2); 1: § 1 with points; 2: § 1 with paragraphs
  open_ : Bool   -- the list's unit has opening words
  nest : Bool    -- the last point has subpoints ca), cb) (tops 0 and 1)
  copen : Bool   -- point c) has opening words (with nest)
  line : Nat     -- the last unit: 0 one line; 1 short line, lower-case line; 2 long line,
                 -- lower-case line; 3 short line, upper-case line
deriving DecidableEq, Repr

/-- The unit whose children form the list. -/
def shList (sh : Shape) : Addr := if sh.top == 0 then [(4, 1), (5, 1)] else [(4, 1)]
def shPt (sh : Shape) (l : Nat) : Addr := shList sh ++ [(6, l)]
def shSub (sh : Shape) (k : Nat) : Addr := shPt sh 3 ++ [(7, k)]

/-- The list's last descendant. -/
def shLeaf (sh : Shape) : Addr :=
  if sh.top == 2 then [(4, 1), (5, 2)] else if sh.nest then shSub sh 2 else shPt sh 3

/-- The units above the last descendant on its chain of last children, up to
the outermost with opening words, innermost first. -/
def shClosers (sh : Shape) : List Addr :=
  if sh.open_ then (if sh.top != 2 && sh.nest then [shPt sh 3] else []) ++ [shList sh]
  else if sh.top != 2 && sh.nest && sh.copen then [shPt sh 3] else []

/-- The words after the last unit's first line. -/
def shFrag (sh : Shape) : List Nat :=
  if sh.line == 0 then [] else if sh.line == 3 then [19, 20] else [18, 20]

/-- Their possible owners, outermost first (the chain's top is the head). -/
def shOwners (sh : Shape) : List Addr :=
  let cs := shClosers sh
  if sh.line == 0 || cs.isEmpty then [shLeaf sh]
  else if sh.line == 1 then cs.reverse
  else (shLeaf sh :: cs).reverse

/-- Where the split puts them: the last unit, or (a block break) the
innermost unit with opening words. -/
def shPlace (sh : Shape) : Addr :=
  let cs := shClosers sh
  if sh.line == 0 || cs.isEmpty || sh.line != 1 then shLeaf sh else cs.headD []

def shLong (sh : Shape) : List Nat := if sh.line == 2 then [22] else []

/-- The shape's text as fragments with their possible owners. -/
def shSplit (sh : Shape) : List Frag :=
  let op := if sh.open_ then [12] else []
  let pts : List Frag :=
    [⟨[6, 13], [shPt sh 1]⟩, ⟨[7, 14], [shPt sh 2]⟩] ++
    (if sh.nest then
      [⟨[8] ++ (if sh.copen then [16] else []), [shPt sh 3]⟩, ⟨[9, 17], [shSub sh 1]⟩,
       ⟨[10, 15] ++ shLong sh, [shSub sh 2]⟩]
    else [⟨[8, 15] ++ shLong sh, [shPt sh 3]⟩])
  let fr : Frag := ⟨shFrag sh, shOwners sh⟩
  let s2 : Frag := ⟨[3, 2, 21], [[(4, 2)]]⟩
  if sh.top == 0 then
    [⟨[1, 2], [[(4, 1)]]⟩, ⟨[4] ++ op, [[(4, 1), (5, 1)]]⟩] ++ pts ++
      [fr, ⟨[5, 21], [[(4, 1), (5, 2)]]⟩, s2]
  else if sh.top == 1 then [⟨[1, 2] ++ op, [[(4, 1)]]⟩] ++ pts ++ [fr, s2]
  else [⟨[1, 2] ++ op, [[(4, 1)]]⟩, ⟨[4, 13], [[(4, 1), (5, 1)]]⟩, ⟨[5, 15] ++ shLong sh, [[(4, 1), (5, 2)]]⟩, fr, s2]

/-- The split's own reading: the disputed words where the split puts them. -/
def shCanon (sh : Shape) : List Addr :=
  (shSplit sh).map (fun f => if f.owners.length ≥ 2 then shPlace sh else f.owners.headD [])

def shUnits (sh : Shape) : List Addr :=
  let pts := [shPt sh 1, shPt sh 2, shPt sh 3] ++ (if sh.nest then [shSub sh 1, shSub sh 2] else [])
  if sh.top == 0 then [[], [(4, 1)], [(4, 1), (5, 1)]] ++ pts ++ [[(4, 1), (5, 2)], [(4, 2)]]
  else if sh.top == 1 then [[], [(4, 1)]] ++ pts ++ [[(4, 2)]]
  else [[], [(4, 1)], [(4, 1), (5, 1)], [(4, 1), (5, 2)], [(4, 2)]]

/-- The base: every unit awaiting, with its own text in the split's reading. -/
def shapeBase (sh : Shape) : List (Addr × UV) :=
  (shUnits sh).map (fun a => (a, ⟨.awaiting, ownText (shSplit sh) (shCanon sh) a, none⟩))

/-- A one-line payload re-enacting the list's unit (opening words, points or
paragraphs a)/(1), b), c)/(2)); `pw` 1: the last unit has one word (its own);
2: three, the last two possibly closing words (every unit with opening words
above it may own them). -/
def shPay (top pw : Nat) : List PE :=
  let own : Option (Addr × Nat) := if pw == 2 then some ([], 2) else none
  let tail : List Nat := if pw == 2 then [18, 20] else []
  if top == 2 then
    [⟨[], [1, 2, 12], none, own⟩, ⟨[(5, 1)], [4, 13], none, none⟩, ⟨[(5, 2)], [5, 15] ++ tail, none, own⟩]
  else
    [⟨[], (if top == 0 then [4, 12] else [1, 2, 12]), none, own⟩, ⟨[(6, 1)], [6, 13], none, none⟩,
     ⟨[(6, 2)], [7, 14], none, none⟩, ⟨[(6, 3)], [8, 15] ++ tail, none, own⟩]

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
  | 10 => do
    let (l, r) ← take r
    let (tp, r) ← take r
    let (pw, r) ← take r
    pure (.reenact l (shPay tp pw), r)
  | 7 => do
    let (n, r) ← take r
    let (ex, r) ← many addr n r
    pure (.commence ex, r)
  | _ => pure (.commence [], r)

def event (xs : List Nat) : Option (Event × List Nat) := do
  let (v, r) ← takeN 2 xs
  let (o, r) ← op r
  let (t, r) ← addr r
  let (w, r) ← takeN 8 r
  let (af, r) ← nList r
  match v, w with
  | [id, ins], [pr, hasEff, ef, pm, it, ps, ce, co] =>
    pure (⟨id, ins, o, t, pr == 1, if hasEff == 1 then some ef else none, pm, it, ps, ce == 1, co == 1, af⟩, r)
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
  | .uncertainInput => 6 | .scope => 8 | .membership => 11 | .order => 12

def blkN : Blk → List Nat
  | .held e => [0, e, 0]
  | .time e => [1, e, 0]
  | .refused e r => [2, e, refN r]
  | .input e => [3, e, 0]
  | .conflict e => [4, e, 0]
  | .owner t n => [5, n, t.length] ++ t.flatMap (fun p => [p.1, p.2])
  | .iorder e => [6, e, 0]

def encOpt : Option (List Nat) → List Nat
  | none => [0]
  | some l => [1, l.length] ++ l

/-- What the engine reports for one unit, as numbers: lifecycle, text, title,
determined, existence determined, blockers, resolved intervals. -/
def encAU (x : AU) : List Nat :=
  [lifeN x.v.life, x.v.text.length] ++ x.v.text ++ encOpt x.v.title ++ [if x.det then 1 else 0] ++
    [if x.ex then 1 else 0] ++ [if x.wd then 1 else 0] ++
    [x.blk.length] ++ x.blk.flatMap blkN ++
    [x.hist.length] ++ x.hist.flatMap (fun i => [i.fr, i.to, i.by_, i.blk.length] ++ i.blk.flatMap blkN)

def bN (b : Bool) : Nat := if b then 1 else 0

/-- The typed status and the K label's size. -/
def encTS (E : Eng) (ks : List (Nat × Nat)) (t : Nat) (a : Addr) : List Nat :=
  let r := report E ks t a
  [bN r.1.e, bN r.1.c, bN r.1.s, bN r.1.t, r.2.length]

/-- The engine's applied events, then per universe unit its report, its
full-text determination and its typed status. -/
def encRun (U : List Addr) (E : Eng) (ks : List (Nat × Nat)) (t : Nat) : List Nat :=
  [E.applied.length] ++ E.applied ++
    U.flatMap (fun a => encAU (E.u a) ++ [if fullDet U E a then 1 else 0] ++ encTS E ks t a)

def kItem (xs : List Nat) : Option ((Nat × Nat) × List Nat) := do
  let (i, r) ← take xs
  let (f, r) ← take r
  pure ((i, f), r)

/-- A case: universe, base units, events, date, K items; the C's report follows. -/
def parseCase (xs : List Nat) :
    Option (List Addr × List (Addr × UV) × List Event × Nat × List (Nat × Nat) × List Nat) := do
  let (nu, r) ← take xs
  let (U, r) ← many addr nu r
  let (nb, r) ← take r
  let (bs, r) ← many unitEntry nb r
  let (ne, r) ← take r
  let (es, r) ← many event ne r
  let (t, r) ← take r
  let (nk, r) ← take r
  let (ks, r) ← many kItem nk r
  pure (U, bs, es, t, ks, r)

/-- A row: true when the model's report equals the C's. -/
def check (xs : List Nat) : Bool :=
  match parseCase xs with
  | some (U, bs, es, t, ks, out) => encRun U (run U (baseSt bs) es t) ks t == out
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

/-- An ownership case: universe, shape, events, date; the C's report follows. -/
def parseOwn (xs : List Nat) : Option (List Addr × Shape × List Event × Nat × List (Nat × Nat) × List Nat) := do
  let (nu, r) ← take xs
  let (U, r) ← many addr nu r
  let (sv, r) ← takeN 5 r
  let (ne, r) ← take r
  let (es, r) ← many event ne r
  let (t, r) ← take r
  let (nk, r) ← take r
  let (ks, r) ← many kItem nk r
  match sv with
  | [a, b, c, d, e] => pure (U, ⟨a, b == 1, c == 1, d == 1, e⟩, es, t, ks, r)
  | _ => none

/-- An ownership row: the model's report from the shape's base and ownership
(`ambOf` of its split) equals the C's from the real splitter's. -/
def checkOwn (xs : List Nat) : Bool :=
  match parseOwn xs with
  | some (U, sh, es, t, ks, out) =>
    encRun U (runO U (baseSt (shapeBase sh)) (ambOf (shSplit sh)) es t) ks t == out
  | none => false

def checkOwnRow (s : String) : Bool := checkOwn (nums s)

/-! ## Container membership (A3 Phase 2.1 integration, design § 13)

The C keeps containers (part 1, chapter 2, subtitle 3) and sections (4) as flat
top-level addresses. The model places every unit under the containers it lies
in, so that a container's subtree is its members' subtrees (`nest`) and the
model's ends, markings and full texts reach them. Membership comes from the
base's document order (`Lay`: each base top-level unit's position), never its
list order: a base unit lies in the last container of a kind before it with no
container of a higher level between them (`contAt`). A unit the base does not
have lies in a container when its label neighbours of its kind in the base both
do, outside when neither does, and is not established otherwise (`memI`); a
container the base does not have contains no base unit and no established added
one. An end of a container with a unit of unestablished membership is refused
`membership`, and the unit is covered like the container (the event's copies
`unplacedEnd`, `trEv`): never guessed. The C's further rule for an added heading
(cik_ap_member) is not modelled: the `mem` rows have no added containers. -/

/-- A layout: the base's top-level units and their document positions. -/
abbrev Lay := List (Addr × Nat)

def topKind : Addr → Nat
  | [(k, _)] => k
  | _ => 0

def topLabel : Addr → Nat
  | [(_, l)] => l
  | _ => 0

def isCont (a : Addr) : Bool := topKind a == 1 || topKind a == 2 || topKind a == 3

def posIn (lay : Lay) (x : Addr) : Option Nat := (lay.find? (fun p => p.1 == x)).map Prod.snd

/-- The entry with the largest number (`lastBy`), the smallest (`firstBy`). -/
def lastBy : List (Addr × Nat) → Option (Addr × Nat)
  | [] => none
  | p :: ps => match lastBy ps with
    | none => some p
    | some q => if p.2 > q.2 then some p else some q

def firstBy : List (Addr × Nat) → Option (Addr × Nat)
  | [] => none
  | p :: ps => match firstBy ps with
    | none => some p
    | some q => if p.2 < q.2 then some p else some q

/-- The base container of kind `k` of a base top-level unit of kind `kx` at
position `p`, by document order. -/
def contAt (lay : Lay) (k kx p : Nat) : Option Addr :=
  if k ≥ kx then none else
  match lastBy (lay.filter (fun c => topKind c.1 == k && decide (c.2 < p))) with
  | none => none
  | some c =>
    if lay.any (fun d => isCont d.1 && decide (topKind d.1 < k) && decide (c.2 < d.2) && decide (d.2 < p)) then none
    else some c.1

/-- A base top-level unit lies in a container. -/
def membB (lay : Lay) (c x : Addr) : Bool :=
  match posIn lay x with
  | some p => contAt lay (topKind c) (topKind x) p == some c
  | none => false

def labOf (lay : Lay) (x : Addr) (lt : Bool) : List (Addr × Nat) :=
  (lay.filter (fun y => topKind y.1 == topKind x &&
    (if lt then decide (topLabel y.1 < topLabel x) else decide (topLabel x < topLabel y.1)))).map
    (fun y => (y.1, topLabel y.1))

/-- Membership of a top-level unit in a container: established (`some b`) or
not (`none`). -/
def memI (lay : Lay) (c x : Addr) : Option Bool :=
  if !isCont c || x == c || x.length != 1 || decide (topKind x ≤ topKind c) then some false
  else if (posIn lay c).isNone then (if (posIn lay x).isSome then some false else none)
  else if (posIn lay x).isSome then some (membB lay c x)
  else
    let mp := match lastBy (labOf lay x true) with | some y => membB lay c y.1 | none => false
    let mq := match firstBy (labOf lay x false) with | some y => membB lay c y.1 | none => false
    if mp && mq then some true else if !mp && !mq then some false else none

/-- The steps of the containers a top-level unit is established in, outermost first. -/
def chainOf (lay : Lay) (U : List Addr) (x : Addr) : List (Nat × Nat) :=
  [1, 2, 3].flatMap (fun k =>
    match U.find? (fun c => c.length == 1 && topKind c == k && memI lay c x == some true) with
    | some c => c
    | none => [])

/-- A unit's address under its containers. -/
def nest (lay : Lay) (U : List Addr) : Addr → Addr
  | [] => []
  | s :: rest => chainOf lay U [s] ++ s :: rest

/-! ### Historical membership (A3 Phase 2.2, design § 15)

A structural repeal (of a part, chapter or subtitle) ends the units that are its
members **at its effective date**. A unit the base does not have can exist at a
date only once an insertion or re-enactment that can create it has taken
effect (`creates`; an unresolved time counts from its promulgation, its
earliest possible step). Such a unit of unestablished membership is a possible
member of an end only when it may exist at the end's date (`mayExist`): a unit
created after the date was never a member, one created by it is. An end of
unresolved time may take effect at any later step: every unit is read. -/

/-- An insertion or re-enactment can create the top-level unit `x`: its target
lies in `x`'s subtree or is an ancestor of `x`. -/
def creates (f : Event) (x : Addr) : Bool :=
  (match f.op with
   | .insert .. => true
   | .reenact .. => true
   | _ => false) && (isPre x f.target || isPre f.target x)

/-- May the top-level unit `x` exist when the end `e` takes effect? -/
def mayExist (lay : Lay) (es : List Event) (e : Event) (x : Addr) : Bool :=
  (posIn lay x).isSome ||
    match e.eff with
    | none => true
    | some d => es.any (fun f => creates f x && decide (date f ≤ d))

/-- The possible members of an end: units of unestablished membership in its
target that may exist at its date (historical membership). -/
def possD (lay : Lay) (U : List Addr) (es : List Event) (e : Event) : List Addr :=
  U.filter (fun x => x.length == 1 && memI lay e.target x == none && mayExist lay es e x)

/-! ### Membership-changing replacement (A3 Phase 2.3, docs/a3/mt-p23-struct.md)

A re-enactment of a container whose payload holds units of its members (a
subtitle's heading with its sections: the C's compound) replaces the nested
container's subtree: each member the payload holds takes its payload value, and
each member it omits ends with its subordinate structure (`effOp`, `.reenact`,
on the nested addresses). Units outside the container keep their values
(`frame`). Membership is read at the replacement's date as for an end: a
possible member (`possD`) the payload does not name could be an omitted member
or not, so the replacement is refused `membership`, with a copy on each such
unit (never guessed; the copies mark them uncertain). A possible member the
payload names is placed by the instrument's own words; the C applies that case
and the model does not represent it (the `rep` rows have none). -/

/-- The payload holds units of members (entries below the container's own). -/
def compoundPay (pay : List PE) : Bool := pay.any (fun q => q.rel != [])

/-- The payload names a top-level unit: an entry lies in it. -/
def payNames (pay : List PE) (x : Addr) : Bool := pay.any (fun q => q.rel.take 1 == x)

/-- The possible members a replacement omits. -/
def possR (lay : Lay) (U : List Addr) (es : List Event) (e : Event) (pay : List PE) : List Addr :=
  (possD lay U es e).filter (fun x => !payNames pay x)

/-- An event under the layout: a container end with possible members (`possD`)
becomes `unplacedEnd` (when typed), with a copy for each of them; every address
is nested, a commencement's exceptions too (A3 Phase 2.2 integration: the C
reads them in its flat addresses; an exception of a container is refused by
the C, so the nesting of an exception adds only the section's containers). `es` is the run's event list, read for historical membership. -/
def trEv (lay : Lay) (U : List Addr) (es : List Event) (e : Event) : List Event :=
  let t := nest lay U e.target
  let D := possD lay U es e
  let endOp : Option Op := match e.op with
    | .repeal => some (.unplacedEnd false)
    | .annul => some (.unplacedEnd true)
    | .unitWithOld _ _ => some e.op
    | _ => none
  match endOp with
  | some o =>
    if isCont e.target && !D.isEmpty then
      { e with op := o, target := t } :: D.map (fun x => { e with op := .unplacedEnd (o == .unplacedEnd true), target := nest lay U x })
    else [{ e with target := t }]
  | none =>
    match e.op with
    | .insert l p anc => [{ e with op := .insert l p (anc.map (nest lay U)), target := t }]
    | .commence ex => [{ e with op := .commence (ex.map (nest lay U)), target := t }]
    | .reenact _ p =>
      let R := possR lay U es e p
      if isCont e.target && compoundPay p && !R.isEmpty then
        { e with op := .unplacedEnd false, target := t } ::
          R.map (fun x => { e with op := .unplacedEnd false, target := nest lay U x })
      else [{ e with target := t }]
    | _ => [{ e with target := t }]

def memEntry (xs : List Nat) : Option ((Addr × UV × Nat) × List Nat) := do
  let (a, r) ← addr xs
  let (v, r) ← uv r
  let (d, r) ← take r
  pure ((a, v, d), r)

/-- A membership case: universe, base units with document positions (listed
nested), events, date; the C's report follows. -/
def parseMem (xs : List Nat) :
    Option (List Addr × List (Addr × UV × Nat) × List Event × Nat × List (Nat × Nat) × List Nat) := do
  let (nu, r) ← take xs
  let (U, r) ← many addr nu r
  let (nb, r) ← take r
  let (bs, r) ← many memEntry nb r
  let (ne, r) ← take r
  let (es, r) ← many event ne r
  let (t, r) ← take r
  let (nk, r) ← take r
  let (ks, r) ← many kItem nk r
  pure (U, bs, es, t, ks, r)

/-- The report of a membership row: per unit its report, and its full text
determined over its subtree in the C's flat addresses (a container's reported
full text is its heading; its members report their own). -/
def encRunMem (U nU : List Addr) (E : Eng) (ks : List (Nat × Nat)) (t : Nat) : List Nat :=
  let P := U.zip nU
  [E.applied.length] ++ E.applied ++ P.flatMap (fun p => encAU (E.u p.2) ++
    [if (P.filter (fun q => isPre p.1 q.1)).all (fun q => (E.u q.2).det ||
        ((E.u q.2).ex && !(E.u q.2).blk.isEmpty && (E.u q.2).blk.all (chainIn nU E p.2 (E.u q.2).v.life)))
     then 1 else 0] ++ encTS E ks t p.2)

/-- A membership row: the model, run on the nested addresses its layout gives,
reports for each unit what the C reports for the flat one. -/
def checkMem (xs : List Nat) : Bool :=
  match parseMem xs with
  | some (U, bs, es, t, ks, out) =>
    let lay : Lay := (bs.filter (fun b => b.1.length == 1)).map (fun b => (b.1, b.2.2))
    let nU := U.map (nest lay U)
    encRunMem U nU (run nU (baseSt (bs.map (fun b => (nest lay U b.1, b.2.1)))) (es.flatMap (trEv lay U es)) t) ks t == out
  | none => false

def checkMemRow (s : String) : Bool := checkMem (nums s)

/-! ## The instruction inventory (A3 Phase 2.2, docs/a3/mt-p22-mth.md)

An inventory of an amending act reads every provision that mentions the act
reconstructed and gives it exactly one class: an amendment of its wording, a
transitional applicability provision (which law applies to which
relationships or time: the text is not changed), a reference to an existing
provision, a commencement instruction, a repeal, or unclassified. For a
transformation it establishes, each from the provision's own text, four
components: the operation type, the target, the payload and the timing. An
event read from a provision carries the class and the components established
(`InvR`; `noInv`, class `none`: no inventory, the event as given).

The gate (`gate`): a transitional or reference provision changes no text, so
its events are inert, whatever their type: a reference is never evidence of a
destructive operation. An amendment or commencement instruction applies only a
non-destructive type and only with all four components; a repeal only a
destructive type with all four; an unclassified provision is held. A held
event is uncertain (operation-level, `co` false), and without its timing
component its time is unresolved, never "immediate" (`prepI`). "Apply" leaves
the event's own certainty to decide: the gate never makes an event certain.
`runI` runs the events the gate leaves. -/

inductive Cls where
  | none | amend | transit | ref | commence | repeal | unclassified
deriving DecidableEq, Repr

structure InvR where
  cls : Cls
  op : Bool
  tgt : Bool
  pay : Bool
  time : Bool
deriving DecidableEq, Repr

def noInv : InvR := ⟨.none, false, false, false, false⟩

inductive Gate where
  | apply | inert | hold
deriving DecidableEq, Repr

/-- The destructive types: they end a unit or remove words. -/
def destructive : Op → Bool
  | .repeal => true
  | .annul => true
  | .repealText .. => true
  | .annulText .. => true
  | .unitWithOld .. => true
  | .unplacedEnd _ => true
  | _ => false

def all4 (i : InvR) : Bool := i.op && i.tgt && i.pay && i.time

def gate (i : InvR) (o : Op) : Gate :=
  match i.cls with
  | .none => .apply
  | .transit => .inert
  | .ref => .inert
  | .amend => if all4 i && !destructive o then .apply else .hold
  | .commence => if all4 i && !destructive o then .apply else .hold
  | .repeal => if all4 i && destructive o then .apply else .hold
  | .unclassified => .hold

/-- One event through the gate: dropped (inert), as given, or held. -/
def prepI (i : InvR) (e : Event) : Option Event :=
  match gate i e.op with
  | .inert => none
  | .apply => some e
  | .hold => some { e with certain := false, co := false, eff := if i.time then e.eff else none }

def invPrep (es : List (Event × InvR)) : List Event := es.filterMap (fun p => prepI p.2 p.1)

def runI (U : List Addr) (s : St) (es : List (Event × InvR)) (t : Nat) : Eng := run U s (invPrep es) t

/-- The class and evidence numbers (src/apply/apply.h: ap_inv_class, AP_EV_*;
a class number the C does not know is unclassified). -/
def clsOf (n : Nat) : Cls :=
  match n with
  | 0 => .none | 1 => .amend | 2 => .transit | 3 => .ref | 4 => .commence | 5 => .repeal
  | _ => .unclassified

def invOf (c b : Nat) : InvR := ⟨clsOf c, b % 2 == 1, b / 2 % 2 == 1, b / 4 % 2 == 1, b / 8 % 2 == 1⟩

def gateN : Gate → Nat
  | .apply => 0 | .inert => 1 | .hold => 2

/-- A representative of each of the C's type numbers 0-8 (ap_op). -/
def opOfCode (k : Nat) : Op :=
  match k with
  | 0 => .reenact 0 [] | 1 => .insert 0 [] none | 2 => .replaceText [1] [2] false
  | 3 => .repealText [1] false | 4 => .replaceTitle [1] | 5 => .repeal | 6 => .annul
  | 7 => .commence [] | _ => .annulText [1] false

/-- The model's gate on every class number 0-7, evidence pattern 0-15 and type
0-8, in that order (`gateRows` is the C's). -/
def gateSpec : List Nat :=
  (List.range 8).flatMap (fun c => (List.range 16).flatMap (fun b =>
    (List.range 9).map (fun k => gateN (gate (invOf c b) (opOfCode k)))))

/-- An event with its inventory: the event, then its class and evidence bits. -/
def eventI (xs : List Nat) : Option ((Event × InvR) × List Nat) := do
  let (e, r) ← event xs
  let (c, r) ← take r
  let (b, r) ← take r
  pure ((e, invOf c b), r)

/-- An inventory case: universe, base units, events with their inventory,
date, K items; the C's report follows. -/
def parseInv (xs : List Nat) :
    Option (List Addr × List (Addr × UV) × List (Event × InvR) × Nat × List (Nat × Nat) × List Nat) := do
  let (nu, r) ← take xs
  let (U, r) ← many addr nu r
  let (nb, r) ← take r
  let (bs, r) ← many unitEntry nb r
  let (ne, r) ← take r
  let (es, r) ← many eventI ne r
  let (t, r) ← take r
  let (nk, r) ← take r
  let (ks, r) ← many kItem nk r
  pure (U, bs, es, t, ks, r)

/-- An inventory row: the model's report through the gate equals the C's. -/
def checkInv (xs : List Nat) : Bool :=
  match parseInv xs with
  | some (U, bs, es, t, ks, out) => encRun U (runI U (baseSt bs) es t) ks t == out
  | none => false

def checkInvRow (s : String) : Bool := checkInv (nums s)

/-- A membership case whose events carry the inventory (A3 Phase 2.2
integration): the gate first (`invPrep`), then the layout's translation, which
reads the gated events for historical membership (an inert insertion creates
nothing). -/
def parseMemI (xs : List Nat) :
    Option (List Addr × List (Addr × UV × Nat) × List (Event × InvR) × Nat × List (Nat × Nat) × List Nat) := do
  let (nu, r) ← take xs
  let (U, r) ← many addr nu r
  let (nb, r) ← take r
  let (bs, r) ← many memEntry nb r
  let (ne, r) ← take r
  let (es, r) ← many eventI ne r
  let (t, r) ← take r
  let (nk, r) ← take r
  let (ks, r) ← many kItem nk r
  pure (U, bs, es, t, ks, r)

def checkMemI (xs : List Nat) : Bool :=
  match parseMemI xs with
  | some (U, bs, esI, t, ks, out) =>
    let es := invPrep esI
    let lay : Lay := (bs.filter (fun b => b.1.length == 1)).map (fun b => (b.1, b.2.2))
    let nU := U.map (nest lay U)
    encRunMem U nU (run nU (baseSt (bs.map (fun b => (nest lay U b.1, b.2.1)))) (es.flatMap (trEv lay U es)) t) ks t == out
  | none => false

def checkMemIRow (s : String) : Bool := checkMemI (nums s)

end CikLifecycle
