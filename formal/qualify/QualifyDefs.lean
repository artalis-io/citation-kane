/-
Reference semantics of qualification policy 2 (cik_q_qualify2, src/qualify/qualify.c,
`cik-qualify/2`; A2c.5 stage 3, modelled in stage 4).

The model is abstract where the C compares bytes: a digest is a number (0 the all-zero
digest), a key is a number, a record's place (its span, group and member) is a number.
Equal numbers stand for equal digests; that a different record, text, partition or index
gives a different digest is SHA-256's collision resistance, an assumption (README.md).

The verdict is computed as the lists of failing reasons (bit positions, as in qualify.h), so
that the theorems speak of reasons, not of bit arithmetic; `mask` turns a list into the C's
bits, and the table in QualifyData.lean holds the C to it (`decide`).
-/
namespace CikQualify

/-! ## Inputs -/

/-- What the verdict reads of a record (am_edit). `time`: am_time_kind (0 unresolved,
1 absolute, 2 relative, 3 a target's commencement, 4 conditional, 5 statutory default). -/
structure Edit where
  supported : Bool
  targets : List Nat -- each target's instrument key
  time : Nat
  preOp : Bool -- AM_PRE_COMMENCEMENT_CHANGE
  second : Bool -- it amends an amending provision
  division : Bool -- a division the grammar cannot hold
  group : Bool -- its group is incomplete
deriving DecidableEq, Repr

/-- The record's identities (q_ids). -/
structure Ids where
  record : Nat
  text : Nat
  place : Nat
deriving DecidableEq, Repr

/-- A witness's target: its key, evidence (q_evidence: 1 index-confirmed, 2 catalogue,
3 correction, 4 designation only, 5 ambiguous, 6 missing, 7 unestablished, 0 none), the
target's issue (0: none) and that issue's partition, and the evidence reference. -/
structure WT where
  key : Nat
  ev : Nat
  issue : Nat
  part : Nat
  ref : Nat
deriving DecidableEq, Repr

/-- A witness (q_witness). -/
structure Wit where
  version : Nat
  record : Nat
  text : Nat
  place : Nat
  instrument : Nat
  index : Nat
  dateAgrees : Bool
  ownEv : Nat
  ownRef : Nat
  part : Nat
  rstart : Nat
  rend : Nat
  targets : List WT
deriving DecidableEq, Repr

/-- What the consumer trusts (q_expect). `part`: the instrument's issue's partition digest,
`none` when the text is not a view of a verified partition. `issues`: the expected partition
of each target issue (the callback), `none` without a callback. -/
structure Expect where
  index : Option Nat
  part : Option Nat
  rstart : Nat
  rend : Nat
  issues : Option (List (Nat × Nat))
  catalogue : Bool
  corrections : Bool
deriving DecidableEq, Repr

/-! ## Reasons (bit positions of qualify.h) -/

def NO_WITNESS := 0
def W_RECORD := 1
def W_TEXT := 2
def W_PLACE := 3
def W_INSTRUMENT := 4
def W_STALE := 5
def OWN_NOT_UNIQUE := 6
def OWN_DATE := 7
def TARGETS_DIFFER := 8
def T_AMBIGUOUS := 9
def T_UNKNOWN := 10
def W_VERSION := 11
def W_PARTITION := 12
def W_INTERVAL := 13
def DESIGNATION_ONLY := 14
def T_UNESTABLISHED := 15
def P_TARGET_COMMENCEMENT := 16
def P_SECOND_ORDER := 17
def P_DIVISION := 18
def P_TIME := 19
def P_GROUP := 20
def P_SOURCE := 21
def UNTRUSTED := 22

def lookup (issue : Nat) : List (Nat × Nat) → Option Nat
  | [] => none
  | (i, p) :: r => if i == issue then some p else lookup issue r

/-- Why evidence of this kind does not qualify (none: it does, given its own checks). -/
def evReason (ev : Nat) : Option Nat :=
  if ev == 1 || ev == 2 || ev == 3 then none
  else if ev == 4 then some DESIGNATION_ONLY
  else if ev == 5 then some T_AMBIGUOUS
  else if ev == 7 then some T_UNESTABLISHED
  else some T_UNKNOWN

/-- A confirmed evidence's own checks: a reference digest; an index row in the expected
partition of its issue; catalogue or correction evidence the consumer trusts. -/
def confirmed (t : WT) (x : Expect) : List Nat :=
  (if t.ref == 0 then [T_UNKNOWN] else []) ++
  (if t.ev == 1 then
     (match x.issues with
      | some m => if t.issue != 0 && lookup t.issue m == some t.part then [] else [W_PARTITION]
      | none => [W_PARTITION])
   else if t.ev == 2 then (if x.catalogue then [] else [UNTRUSTED])
   else if t.ev == 3 then (if x.corrections then [] else [UNTRUSTED])
   else [])

def targetFails (x : Expect) (p : Nat × WT) : List Nat :=
  if p.2.key != p.1 then [TARGETS_DIFFER]
  else
    match evReason p.2.ev with
    | some r => [r]
    | none => confirmed p.2 x

def targetsFails (e : Edit) (w : Wit) (x : Expect) : List Nat :=
  if w.targets.length != e.targets.length || 8 < e.targets.length then [TARGETS_DIFFER]
  else (e.targets.zip w.targets).flatMap (targetFails x)

/-- The identity reasons. -/
def idFails (e : Edit) (own : Nat) (ids : Ids) (w : Option Wit) (x : Expect) : List Nat :=
  match w with
  | none => [NO_WITNESS]
  | some w =>
    if w.version != 2 then [W_VERSION]
    else
      (if w.record != ids.record then [W_RECORD] else []) ++
      (if w.text != ids.text then [W_TEXT] else []) ++
      (if w.place != ids.place then [W_PLACE] else []) ++
      (if w.instrument != own then [W_INSTRUMENT] else []) ++
      (if x.index != some w.index then [W_STALE] else []) ++
      (if !w.dateAgrees then [OWN_DATE] else []) ++
      (if x.part != some w.part then [W_PARTITION] else []) ++
      (if w.rstart != x.rstart || w.rend != x.rend then [W_INTERVAL] else []) ++
      (if w.ownEv != 1 || w.ownRef == 0 then [OWN_NOT_UNIQUE] else []) ++
      targetsFails e w x

/-- The application preconditions; a text that is not a view of a verified partition is a
source condition (Q_SRC_UNVERIFIED). -/
def preFails (e : Edit) (x : Expect) (source : Nat) : List Nat :=
  (if e.time == 3 || e.preOp then [P_TARGET_COMMENCEMENT] else []) ++
  (if e.second then [P_SECOND_ORDER] else []) ++
  (if e.division then [P_DIVISION] else []) ++
  (if !(e.time == 1 || e.time == 2 || e.time == 3 || e.time == 5) then [P_TIME] else []) ++
  (if e.group then [P_GROUP] else []) ++
  (if source != 0 || x.part == none then [P_SOURCE] else [])

def sumR : List Nat → Nat
  | [] => 0
  | a :: l => a + sumR l

/-- The C's bits of a list of reasons. -/
def mask (l : List Nat) : Nat := sumR ((List.range 23).map (fun k => if l.contains k then 2 ^ k else 0))

/-- Levels: 0 refused, 1 structural, 2 identity, 3 qualified for application. -/
structure Verdict where
  level : Nat
  reasons : Nat
  all : Nat
deriving DecidableEq, Repr

def qualify2 (e : Edit) (own : Nat) (ids : Ids) (w : Option Wit) (x : Expect) (source : Nat) :
    Verdict :=
  let i := idFails e own ids w x
  let p := preFails e x source
  if !e.supported then ⟨0, 0, mask (i ++ p)⟩
  else if !i.isEmpty then ⟨1, mask i, mask (i ++ p)⟩
  else if !p.isEmpty then ⟨2, mask p, mask (i ++ p)⟩
  else ⟨3, 0, mask (i ++ p)⟩

/-! ## Rows: the C's verdicts, as exported by driver.c -/

def readWTs : Nat → List Nat → Option (List WT × List Nat)
  | 0, l => some ([], l)
  | k + 1, a :: b :: c :: d :: f :: l =>
    match readWTs k l with
    | some (ts, r) => some (⟨a, b, c, d, f⟩ :: ts, r)
    | none => none
  | _ + 1, _ => none

def readPairs : Nat → List Nat → Option (List (Nat × Nat) × List Nat)
  | 0, l => some ([], l)
  | k + 1, a :: b :: l =>
    match readPairs k l with
    | some (ps, r) => some ((a, b) :: ps, r)
    | none => none
  | _ + 1, _ => none

/-- A row: the edit (supported, n, keys, time, preOp, second, division, group), the ids, own,
the witness (0, or 1 and its fields and targets), the expectation (index present and value,
partition present and value, region, callback present and its pairs, catalogue, corrections),
the source, then the C's level, reasons and all. -/
def parseRow (row : List Nat) : Option (Edit × Nat × Ids × Option Wit × Expect × Nat × Verdict) :=
  match row with
  | sup :: n :: r =>
    let keys := r.take n
    match r.drop n with
    | tm :: pre :: so :: dv :: gp :: ir :: it :: ip :: own :: hw :: r2 =>
      let e : Edit := ⟨sup == 1, keys, tm, pre == 1, so == 1, dv == 1, gp == 1⟩
      let ids : Ids := ⟨ir, it, ip⟩
      let rest : Option (Option Wit × List Nat) :=
        if hw == 0 then some (none, r2)
        else
          match r2 with
          | v :: wr :: wt :: wp :: wi :: wx :: da :: oe :: orf :: pt :: rs :: re :: nt :: r3 =>
            match readWTs nt r3 with
            | some (ts, r4) => some (some ⟨v, wr, wt, wp, wi, wx, da == 1, oe, orf, pt, rs, re, ts⟩, r4)
            | none => none
          | _ => none
      match rest with
      | some (w, hx :: xi :: hp :: xp :: xs :: xe :: hc :: np :: r5) =>
        match readPairs np r5 with
        | some (ps, ca :: co :: src :: lv :: rsn :: al :: []) =>
          let x : Expect := ⟨if hx == 1 then some xi else none, if hp == 1 then some xp else none,
                             xs, xe, if hc == 1 then some ps else none, ca == 1, co == 1⟩
          some (e, own, ids, w, x, src, ⟨lv, rsn, al⟩)
        | _ => none
      | _ => none
    | _ => none
  | _ => none

def checkRow (row : List Nat) : Bool :=
  match parseRow row with
  | some (e, own, ids, w, x, src, v) => decide (qualify2 e own ids w x src = v)
  | none => false

end CikQualify
