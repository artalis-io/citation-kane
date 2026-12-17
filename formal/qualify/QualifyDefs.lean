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

/-! ## Policy 3 (cik_q_qualify3, cik_q_atomic, cik_q_instructions, cik_q_ids3,
cik_q_payload_pre; src/qualify/qualify3.c, A2c.6) -/

def hasBit (v k : Nat) : Bool := v / 2 ^ k % 2 == 1

/-- Q_PRE_INSTRUCTION, bit 23: atomicity's alone -/
def INSTRUCTION := 23
/-- the integrity preconditions a caller sets (qualify3.h): 24 a payload join, 25 the
semantics, 26 a missing obligation, 27 a surplus target, 28 an unresolved inventory, 29 a
payload repair the policy does not accept -/
def callerBits : List Nat := [24, 25, 26, 27, 28, 29]

/-- the integrity preconditions a caller's bits hold; every other bit is ignored -/
def intFails (integ : Nat) : List Nat := callerBits.filter (hasBit integ)

/-- the C's bits of a list of reasons, up to the integrity preconditions -/
def maskW (l : List Nat) : Nat := sumR ((List.range 30).map (fun k => if l.contains k then 2 ^ k else 0))

/-- Policy 3: policy 2, then the integrity preconditions, which hold a record qualified for
application or identity at identity; a refused or structural record keeps identity's reasons,
and every failing precondition is counted in `all` (policy 2's reasons are bits 0-22). -/
def qualify3 (e : Edit) (own : Nat) (ids : Ids) (w : Option Wit) (x : Expect) (source integ : Nat) :
    Verdict :=
  let v := qualify2 e own ids w x source
  let b := intFails integ
  if b.isEmpty || v.level == 0 || v.level == 1 then ⟨v.level, v.reasons, v.all + maskW b⟩
  else ⟨2, (if v.level == 3 then 0 else v.reasons) + maskW b, v.all + maskW b⟩

/-- a policy-3 row: the integrity bits and the C's policy-3 verdict, then a policy-2 row -/
def check3 (row : List Nat) : Bool :=
  match row with
  | integ :: lv :: rsn :: al :: r =>
    match parseRow r with
    | some (e, own, ids, w, x, src, v) =>
      decide (qualify2 e own ids w x src = v) && decide (qualify3 e own ids w x src integ = ⟨lv, rsn, al⟩)
    | none => false
  | _ => false

/-! ### Atomicity -/

def vz : Verdict := ⟨0, 0, 0⟩

/-- the bits with Q_PRE_INSTRUCTION set -/
def orI (x : Nat) : Nat := if hasBit x INSTRUCTION then x else x + 2 ^ INSTRUCTION

/-- another record of record i's instruction (the same instruction index) is below
application -/
def other (vs : List Verdict) (inst : List Nat) (i : Nat) : Bool :=
  (List.range vs.length).any (fun j =>
    j != i && inst.getD j 0 == inst.getD i 0 && (vs.getD j vz).level != 3)

def atomic1 (vs : List Verdict) (inst : List Nat) (i : Nat) : Verdict :=
  let v := vs.getD i vz
  if other vs inst i then
    if v.level == 3 then ⟨2, 2 ^ INSTRUCTION, orI v.all⟩
    else if v.level == 2 then ⟨2, orI v.reasons, orI v.all⟩
    else ⟨v.level, v.reasons, orI v.all⟩
  else v

/-- cik_q_atomic over an instrument's verdicts -/
def atomic (vs : List Verdict) (inst : List Nat) : List Verdict :=
  (List.range vs.length).map (atomic1 vs inst)

def readVs : Nat → List Nat → Option (List Verdict × List Nat)
  | 0, l => some ([], l)
  | k + 1, a :: b :: c :: l =>
    match readVs k l with
    | some (vs, r) => some (⟨a, b, c⟩ :: vs, r)
    | none => none
  | _ + 1, _ => none

/-- an atomicity row: n, the instruction indexes, the verdicts in, the C's verdicts out -/
def checkAtomic (row : List Nat) : Bool :=
  match row with
  | n :: r =>
    let inst := r.take n
    match readVs n (r.drop n) with
    | some (vs, r2) =>
      match readVs n r2 with
      | some (out, []) => inst.length == n && decide (atomic vs inst = out)
      | _ => false
    | none => false
  | [] => false

/-- cik_q_dependent's step for record i: a record qualified for application whose dependency
(the first record of the instruction it depends on; any index past the records: none) has a
record of its instruction below application, in the verdicts as they stand, is held at
identity with Q_PRE_INSTRUCTION -/
def depStep (inst dep : List Nat) (vs : List Verdict) (i : Nat) : List Verdict :=
  let d := dep.getD i 0
  if vs.length ≤ d || (vs.getD i vz).level != 3 then vs
  else if (List.range vs.length).any (fun j => inst.getD j 0 == inst.getD d 0 && (vs.getD j vz).level != 3) then
    vs.set i ⟨2, 2 ^ INSTRUCTION, orI (vs.getD i vz).all⟩
  else vs

/-- cik_q_dependent: one pass over the records in order, in place -/
def dependent (vs : List Verdict) (inst dep : List Nat) : List Verdict :=
  (List.range vs.length).foldl (depStep inst dep) vs

/-- a dependency row: n, the instruction indexes, the dependencies, the verdicts in, the C's
verdicts out -/
def checkDep (row : List Nat) : Bool :=
  match row with
  | n :: r =>
    let inst := r.take n
    let dep := (r.drop n).take n
    match readVs n ((r.drop n).drop n) with
    | some (vs, r2) =>
      match readVs n r2 with
      | some (out, []) => inst.length == n && dep.length == n && decide (dependent vs inst dep = out)
      | _ => false
    | none => false
  | [] => false

/-- cik_q_instructions: each record's instruction is the first record with its carrier -/
def instructions (sp : List (Nat × Nat)) : List Nat :=
  (List.range sp.length).map (fun i =>
    ((List.range i).find? (fun k => sp.getD k (0, 0) == sp.getD i (0, 0))).getD i)

def readSpans : Nat → List Nat → Option (List (Nat × Nat) × List Nat)
  | 0, l => some ([], l)
  | k + 1, b :: e :: l =>
    match readSpans k l with
    | some (s, r) => some ((b, e) :: s, r)
    | none => none
  | _ + 1, _ => none

def checkInst (row : List Nat) : Bool :=
  match row with
  | n :: r =>
    match readSpans n r with
    | some (sp, inst) => decide (instructions sp = inst)
    | none => false
  | [] => false

/-! ### The record-3 identity -/

/-- a payload field as cik-record/3 binds it: class, overflow, and each join's (left, right,
reason, by) -/
structure PField where
  cls : Nat
  ovf : Nat
  joins : List (Nat × Nat × Nat × Nat)
deriving DecidableEq, Repr

/-- some join was decided by the lexicon (by = 1) -/
def lexJoin (fs : List PField) : Bool := fs.any (fun f => f.joins.any (fun j => j.2.2.2 == 1))

/-- a field's repair provenance as cik-record/3 binds it: the overflow flag and each insertion's
(view offset, class, safe); its count is the list's length -/
structure PProv where
  ovf : Nat
  ins : List (Nat × Nat × Nat)
deriving DecidableEq, Repr

/-- some field has an inserted space in its envelope (cik_q_payload_repaired) -/
def repaired (ps : List PProv) : Bool := ps.any (fun p => !p.ins.isEmpty)

/-- What cik-record/3 binds, as an injective encoding: the policy-1 record digest, the
instruction's carrier, the fields' joins, the lexicon's digest only when a lexicon entry
decided a join (0: none), and the repair map's digest with every insertion only when a field
has one. The C hashes exactly these fields, length-prefixed, with SHA-256; equal digests stand
for equal encodings (collision resistance, assumed). -/
structure Rec3 where
  record : Nat
  cb : Nat
  ce : Nat
  fields : List PField
  lexicon : Bool
  digest : Nat
  repaired : Bool
  repairDigest : Nat
  provs : List PProv
deriving DecidableEq, Repr

/-- the lexicon's digest bound only under a lexicon join; the repair policy (one version), the
repair map's digest and the insertions only for a record with an insertion -/
def enc3 (r cb ce d : Nat) (fs : List PField) (rd : Nat) (ps : List PProv) : Rec3 :=
  ⟨r, cb, ce, fs, lexJoin fs, if lexJoin fs then d else 0,
   repaired ps, if repaired ps then rd else 0, if repaired ps then ps else []⟩

def readJ4 : Nat → List Nat → Option (List (Nat × Nat × Nat × Nat) × List Nat)
  | 0, l => some ([], l)
  | k + 1, a :: b :: c :: d :: l =>
    match readJ4 k l with
    | some (js, r) => some ((a, b, c, d) :: js, r)
    | none => none
  | _ + 1, _ => none

def readFields : Nat → List Nat → Option (List PField × List Nat)
  | 0, l => some ([], l)
  | k + 1, c :: o :: n :: l =>
    match readJ4 n l with
    | some (js, r) =>
      match readFields k r with
      | some (fs, r2) => some (⟨c, o, js⟩ :: fs, r2)
      | none => none
    | none => none
  | _ + 1, _ => none

def readIns : Nat → List Nat → Option (List (Nat × Nat × Nat) × List Nat)
  | 0, l => some ([], l)
  | k + 1, a :: b :: c :: l =>
    match readIns k l with
    | some (is, r) => some ((a, b, c) :: is, r)
    | none => none
  | _ + 1, _ => none

def readProvs : Nat → List Nat → Option (List PProv × List Nat)
  | 0, l => some ([], l)
  | k + 1, n :: o :: l =>
    match readIns n l with
    | some (is, r) =>
      match readProvs k r with
      | some (ps, r2) => some (⟨o, is⟩ :: ps, r2)
      | none => none
    | none => none
  | _ + 1, _ => none

def readEnc (l : List Nat) : Option (Rec3 × List Nat) :=
  match l with
  | r :: cb :: ce :: d :: l2 =>
    match readFields 4 l2 with
    | some (fs, rd :: rest) =>
      match readProvs 4 rest with
      | some (ps, rest2) => some (enc3 r cb ce d fs rd ps, rest2)
      | none => none
    | _ => none
  | _ => none

/-- an identity row: the C's digests equal, then the two records' bound fields -/
def checkIds (row : List Nat) : Bool :=
  match row with
  | eq :: l =>
    match readEnc l with
    | some (a, l2) =>
      match readEnc l2 with
      | some (b, []) => decide (a = b) == (eq == 1)
      | _ => false
    | none => false
  | [] => false

/-! ### The payload precondition -/

/-- cik_q_payload_pre: Q_PRE_PAYLOAD_JOIN when a field is ambiguous (class 2),
Q_PRE_PAYLOAD_REPAIR when a field rests on an insertion the repair policy does not accept -/
def payloadPre (cls : List Nat) (uns : List Nat) : Nat :=
  (if cls.any (· == 2) then 2 ^ 24 else 0) + (if uns.any (· == 1) then 2 ^ 29 else 0)

/-- cik_q_payload_lexicon: some field rests on the lexicon -/
def payloadLex (lex : List Nat) : Bool := lex.any (· == 1)

/-- cik_q_payload_repaired: some field has an insertion -/
def payloadRepaired (n : List Nat) : Bool := n.any (· != 0)

def checkPayload : List Nat → Bool
  | [c0, c1, c2, c3, l0, l1, l2, l3, u0, u1, u2, u3, n0, n1, n2, n3, pre, lx, rp] =>
    payloadPre [c0, c1, c2, c3] [u0, u1, u2, u3] == pre && payloadLex [l0, l1, l2, l3] == (lx == 1) &&
      payloadRepaired [n0, n1, n2, n3] == (rp == 1)
  | _ => false

/-- The integrity preconditions test/amend_dump.c composes for a record: an ambiguous field
or an unsafe repair (cik_q_payload_pre), a disagreement of the operation reading (its
SEM_DISAGREE bits), and the inventory's result (INV_MISSING, INV_SURPLUS, INV_UNRESOLVED: bits
0-2). Modelled from the source; amend_dump is a tool, not exported to a table. -/
def integrityOf (cls uns : List Nat) (sem inv : Nat) : Nat :=
  payloadPre cls uns + (if sem != 0 then 2 ^ 25 else 0) + (if hasBit inv 0 then 2 ^ 26 else 0) +
    (if hasBit inv 1 then 2 ^ 27 else 0) + (if hasBit inv 2 then 2 ^ 28 else 0)

/-! ### Closure (cik_q_close) -/

def appCount (vs : List Verdict) : Nat :=
  (List.range vs.length).countP (fun i => (vs.getD i vz).level == 3)

/-- one round: atomicity, then the dependency pass when there are dependencies -/
def round (inst : List Nat) (dep : Option (List Nat)) (vs : List Verdict) : List Verdict :=
  match dep with
  | some d => dependent (atomic vs inst) inst d
  | none => atomic vs inst

/-- rounds until one leaves the number of records qualified for application unchanged, at
most `fuel` -/
def closeGo (inst : List Nat) (dep : Option (List Nat)) : Nat → List Verdict → List Verdict
  | 0, vs => vs
  | k + 1, vs =>
    let r := round inst dep vs
    if appCount r == appCount vs then r else closeGo inst dep k r

/-- cik_q_close: at most n + 1 rounds -/
def closeQ (vs : List Verdict) (inst : List Nat) (dep : Option (List Nat)) : List Verdict :=
  closeGo inst dep (vs.length + 1) vs

/-- a closure row: has dependencies, n, the instruction indexes, the dependencies (when it
has), the verdicts in, the C's verdicts out -/
def checkClose (row : List Nat) : Bool :=
  match row with
  | hd :: n :: r =>
    let inst := r.take n
    let r1 := r.drop n
    let dep := if hd == 1 then some (r1.take n) else none
    let r2 := if hd == 1 then r1.drop n else r1
    match readVs n r2 with
    | some (vs, r3) =>
      match readVs n r3 with
      | some (out, []) => inst.length == n && decide (closeQ vs inst dep = out)
      | _ => false
    | none => false
  | _ => false

/-- a random line of QualifyRun.lean: 7 a policy-3 row, 8 an atomicity row, 9 an identity
row, 10 a dependency row, 11 a closure row; anything else a policy-2 row -/
def checkTagged (row : List Nat) : Bool :=
  match row with
  | 7 :: r => check3 r
  | 8 :: r => checkAtomic r
  | 9 :: r => checkIds r
  | 10 :: r => checkDep r
  | 11 :: r => checkClose r
  | r => checkRow r

end CikQualify
