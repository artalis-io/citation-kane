/-
The acceptance validator (src/accept/accept.c; docs/design/a2b-acceptance.md).

* Model. Each invariant group of the design is a function of the abstract
  case: targets, texts, labels, time, recognition's markers, and the class
  of a refusal set. The model follows the design's tables, not the C.
* Tables (`decide`, no axioms). AcceptData.lean is exported from the real C
  clauses by formal/accept/driver.c over finite grids of cases (every
  operation, unit, evidence kind and time kind, past their ranges too). On
  every row the C equals the model.
* A2c: the independent verifier's confirmations (`verified`,
  `verifiedTable`): a required check left unconfirmed refuses with a target
  bit (`verified_required`).
* General theorems: a refusal set is accepted exactly when it is empty
  (`class_supported_iff`); adding any refusal bit never gives acceptance
  (`refusal_monotone`); evidence outside the carrier, the parent's opening
  words or the new text is never local, so no target is evidenced by a
  sibling's text (`no_inheritance`); a time is accepted only as a
  well-formed date with its clause, not before promulgation (except a
  court's annulment), or as a target's commencement for a pre-commencement
  change (`time_accepted`).
-/
import AcceptData
set_option maxRecDepth 100000
set_option maxHeartbeats 4000000
namespace CikAccept

/-! Codes (accept.h) -/
def opReplaceText := 1
def opReenact := 2
def opInsert := 3
def opReplaceTitle := 4
def opRepeal := 5
def opRepealText := 6
def opPre := 7
def opCancel := 8
def opChange := 9
def opAnnul := 10
def opUnresolved := 11

def bNoTarget := 1
def bSelf := 2
def bEvidence := 4
def bOutside := 8
def bMixed := 16
def bWhole := 32
def bTitle := 64
def bTooMany := 128
def bNoOld := 256
def bNoNew := 512
def bNotAllowed := 1024
def bTextOutside := 2048
def bInContext := 4096
def bLabel := 8192
def bAddress := 16384
def bScope := 32768
def bTimeUnresolved := 65536
def bTimeKind := 131072
def bTimeEvidence := 262144
def bTimeBefore := 524288
def bHour := 1048576
def bVfAddress := 2097152
def bVfCarrier := 4194304
def bVfTime := 8388608
def bUnaddressable := 16777216
def bUnrecognized := 33554432
def bAmbiguous := 67108864
def bBad := 1073741824

def targetBits := [bNoTarget, bSelf, bEvidence, bOutside, bMixed, bWhole, bTitle, bTooMany, bAddress, bScope,
  bVfAddress, bVfCarrier]
def textBits := [bNoOld, bNoNew, bNotAllowed, bTextOutside, bInContext, bLabel]
def timeBits := [bTimeUnresolved, bTimeKind, bTimeEvidence, bTimeBefore, bHour, bVfTime]

/-- The model builds refusal sets by adding distinct bits (each bit at most
once per sum), and tests a bit by division: no bitwise operation, whose
definition would bring `propext` into the table proofs. -/
def bit (c : Bool) (b : Nat) : Nat := if c then b else 0
def has (r b : Nat) : Bool := (r / b) % 2 == 1
def hasAny (r : Nat) (bs : List Nat) : Bool := bs.any (has r)

/-! Targets -/

/-- Locations (driver.c): 0 in the carrier, 1 in the parent's opening words,
2 in the new text (which lies in the carrier), 3 elsewhere. -/
def inCarrier (loc : Nat) : Bool := loc == 0 || loc == 2

/-- Where a target's evidence must lie (design: "local evidence"). -/
def isLocal (ev loc : Nat) (opening newText valid : Bool) : Bool :=
  valid &&
    (if ev == 1 || ev == 2 || ev == 5 then inCarrier loc
     else if ev == 3 then opening && loc == 1
     else if ev == 4 then newText && loc == 2
     else false)

def wholeOp (op : Nat) : Bool := op == opRepeal || op == opCancel || op == opChange || op == opReplaceTitle
def titleBearing (u : Nat) : Bool := u == 1 || u == 2 || u == 3 || u == 4 || u == 5 || u == 6

/-- One target with its evidence where its kind requires (driver.c). -/
def targetOne (op unit ev : Nat) (withinTitle self empty : Bool) : Nat :=
  if empty || unit == 0 || unit ≥ 9 || ev == 0 || ev ≥ 6 then bEvidence
  else
    let whole := unit == 1
    bit self bSelf +
      bit ((whole != (ev == 5)) || (whole && !wholeOp op)) bWhole +
      bit (op == opReplaceTitle && !titleBearing unit && !withinTitle) bTitle

/-- Scopes: 0 the unit, 1 opening words, 2 closing words, 3 the title
(design: "Structural scope"); its words must lie in the carrier. -/
def scopeOk (op unit scope : Nat) (words : Bool) : Bool :=
  if scope == 0 then true
  else if scope == 1 || scope == 2 then
    (unit == 6 || unit == 7 || unit == 8) &&
      (op == opReplaceText || op == opRepealText || op == opReenact || op == opRepeal) && words
  else if scope == 3 then titleBearing unit && (op == opReplaceText || op == opRepealText) && words
  else false

/-- One target cited in the carrier, with a scope (driver.c, scopeRows); the
scope's words lie elsewhere (0), in the carrier (1) or in the parent's
opening words (2). -/
def targetScoped (op unit scope words : Nat) : Nat :=
  if unit == 0 || unit ≥ 9 then bEvidence
  else targetOne op unit 1 false false false + bit (!scopeOk op unit scope (words != 0)) bScope

def targetCount (n : Nat) (differ : Bool) : Nat :=
  if n == 0 then bNoTarget else if n > 8 then bTooMany else bit (differ && n ≥ 2) bMixed

/-! Texts -/

def needsOld (op : Nat) (helyett : Bool) : Bool :=
  op == opReplaceText || op == opRepealText || (op == opPre && helyett)
def needsNew (op : Nat) : Bool :=
  op == opReplaceText || op == opReenact || op == opInsert || op == opReplaceTitle || op == opPre

/-- driver.c: the old text past the carrier's end when `outside`; opening
words over the new text when `ctx`. -/
def texts (op : Nat) (old new helyett outside ctx : Bool) : Nat :=
  bit (needsOld op helyett && !old) bNoOld +
    bit (needsNew op && !new) bNoNew +
    bit (((op == opRepeal || op == opCancel) && (old || new)) || (op == opRepealText && new)) bNotAllowed +
    bit (old && outside) bTextOutside +
    bit (ctx && new) bInContext

def numbered (u : Nat) : Bool := u == 6 || u == 7 || u == 8

/-- driver.c gives every row a non-empty new label; a new title's label must
be the unit's own. -/
def label (op tu lu : Nat) (equal : Bool) : Nat :=
  bit ((op == opReplaceTitle && !equal) ||
       ((op == opInsert || op == opReenact) &&
        ((numbered tu && lu == tu && !equal) || (lu == 3 && (tu != 3 || !equal))))) bLabel

/-! Time: hour code 0 not given, 1 valid, 2 invalid -/

def time (op kind : Nat) (dateOk clauseOk before : Bool) (hour : Nat) : Nat :=
  let h := bit (hour == 2) bHour
  if kind == 3 then h + bit (op != opPre) bTimeKind
  else if kind == 0 || kind == 4 then h + bTimeUnresolved
  else if kind == 1 || kind == 2 || kind == 5 then
    let k := bit (op == opPre || (kind == 5 && op != opAnnul)) bTimeKind
    if !dateOk then h + k + bTimeUnresolved
    else h + k + bit (kind != 5 && !clauseOk) bTimeEvidence + bit (op != opAnnul && before) bTimeBefore
  else h + bBad

/-! Recognition's markers: 1 unaddressable, 2 unrecognised, 4 ambiguous, 8 and 16 time -/

def markers (op m : Nat) : Nat :=
  bit (op < 1 || op > 11) bBad +
    bit (op == opUnresolved || has m 2) bUnrecognized +
    bit (has m 1) bUnaddressable +
    bit (has m 4) bAmbiguous +
    bit (has m 8 || has m 16) bTimeUnresolved +
    bit (has m 32) bAddress

/-! The verifier's confirmations (A2c): 1 address (C5), 2 carrier (item S),
4 time (C1); every required check unconfirmed refuses with its own bit. The
time is required for a clause's calendar time (absolute 1, relative 2), not
for a court's annulment or a pre-commencement change. -/

def timeRequired (op kind : Nat) : Bool :=
  (kind == 1 || kind == 2) && op != opAnnul && op != opPre

def verified (op kind c : Nat) : Nat :=
  bit (!has c 1) bVfAddress + bit (!has c 2) bVfCarrier + bit (timeRequired op kind && !has c 4) bVfTime

/-! The class: 1 supported, 2 unsupported target, 3 unresolved temporal,
4 ambiguous, 5 unrecognised, 6 refused -/

def cls (r : Nat) : Nat :=
  if r == 0 then 1
  else if has r bUnaddressable then 2
  else if has r bUnrecognized || has r bBad then 5
  else if has r bAmbiguous then 4
  else if hasAny r timeBits && !hasAny r (targetBits ++ textBits) then 3
  else 6

/-! Tables: the C equals the model on every row -/

def b (n : Nat) : Bool := n != 0

theorem localTable :
    localRows.all (fun r => (if isLocal r[0]! r[1]! (b r[2]!) (b r[3]!) (b r[4]!) then 1 else 0) == r[5]!) = true := by
  decide

theorem targetTable :
    targetRows.all (fun r => targetOne r[0]! r[1]! r[2]! (b r[3]!) (b r[4]!) (b r[5]!) == r[6]!) = true := by
  decide

theorem countTable : countRows.all (fun r => targetCount r[0]! (b r[1]!) == r[2]!) = true := by
  decide

theorem scopeTable :
    scopeRows.all (fun r => targetScoped r[0]! r[1]! r[2]! r[3]! == r[4]!) = true := by
  decide

theorem textTable :
    textRows.all (fun r => texts r[0]! (b r[1]!) (b r[2]!) (b r[3]!) (b r[4]!) (b r[5]!) == r[6]!) = true := by
  decide

theorem labelTable : labelRows.all (fun r => label r[0]! r[1]! r[2]! (b r[3]!) == r[4]!) = true := by
  decide

theorem timeTable :
    timeRows.all (fun r => time r[0]! r[1]! (b r[2]!) (b r[3]!) (b r[4]!) r[5]! == r[6]!) = true := by
  decide

theorem markerTable : markerRows.all (fun r => markers r[0]! r[1]! == r[2]!) = true := by
  decide

theorem verifiedTable : verifiedRows.all (fun r => verified r[0]! r[1]! r[2]! == r[3]!) = true := by
  decide

theorem classTable : classRows.all (fun r => cls r[0]! == r[1]!) = true := by
  decide

/-- The grids cover what they claim. -/
theorem coverage :
    localRows.length = 224 ∧ countRows.length = 20 ∧ textRows.length = 416 ∧ labelRows.length = 2600 ∧
      timeRows.length = 2184 ∧ markerRows.length = 832 ∧ classRows.length = 8192 ∧
      verifiedRows.length = 1456 ∧
      targetRows.length = 1898 ∧ scopeRows.length = 2340 := by
  decide

/-! General theorems -/

theorem class_supported_iff (r : Nat) : cls r = 1 ↔ r = 0 := by
  unfold cls
  by_cases h : r = 0
  · simp [h]
  · simp only [h, beq_iff_eq, if_false]
    constructor
    · intro hc
      split at hc <;> (try split at hc) <;> (try split at hc) <;> (try split at hc) <;> simp_all
    · intro hr; simp_all

theorem lor_ne_zero (r x : Nat) (hx : x ≠ 0) : r ||| x ≠ 0 := by
  intro h
  apply hx
  apply Nat.eq_of_testBit_eq
  intro i
  have := congrArg (fun n => n.testBit i) h
  simp [Nat.testBit_or] at this
  simp [this.2]

/-- Monotone refusal: adding any refusal bit to any set never gives acceptance. -/
theorem refusal_monotone (r x : Nat) (hx : x ≠ 0) : cls (r ||| x) ≠ 1 := by
  rw [Ne, class_supported_iff]
  exact lor_ne_zero r x hx

/-- No inheritance: evidence elsewhere, or no evidence kind, is never local. -/
theorem no_inheritance :
    ∀ ev : Fin 7, ∀ o n v : Bool, isLocal ev.val 3 o n v = false ∧ isLocal 0 0 o n v = false := by
  decide

/-- A parent's evidence counts only inside the parent's opening words, a label
only inside the new text. -/
theorem local_kinds :
    ∀ loc : Fin 4, ∀ o n v : Bool,
      (isLocal 3 loc.val o n v = true → o = true ∧ loc.val = 1) ∧
        (isLocal 4 loc.val o n v = true → n = true ∧ loc.val = 2) := by
  decide

/-- A target-less edit or an unevidenced target always carries a target bit. -/
theorem targets_required :
    targetCount 0 false ≠ 0 ∧
      ∀ op : Fin 13, ∀ u : Fin 10, ∀ w s e : Bool, targetOne op.val u.val 0 w s e ≠ 0 := by
  decide

/-- An accepted time: no time bit exactly when the time is a well-formed date
with its clause (a court's statutory default needs none), not before
promulgation unless a court annuls, and of the operation's kind; or a
target's commencement for a pre-commencement change. -/
theorem time_accepted :
    ∀ op : Fin 13, ∀ kind : Fin 7, ∀ d c bf : Bool, ∀ h : Fin 3,
      time op.val kind.val d c bf h.val = 0 ↔
        (h.val != 2 &&
          ((kind.val == 3 && op.val == opPre) ||
           ((kind.val == 1 || kind.val == 2) && op.val != opPre && d && c && (op.val == opAnnul || !bf)) ||
           (kind.val == 5 && op.val == opAnnul && d))) = true := by
  decide

/-- A2c: no verifier bit exactly when the address and the carrier are
confirmed, and the time too wherever a clause's calendar time is required
(other bits of the confirmation set are irrelevant). -/
theorem verified_required :
    ∀ op : Fin 13, ∀ kind : Fin 7, ∀ c : Fin 16,
      verified op.val kind.val c.val = 0 ↔
        (has c.val 1 && has c.val 2 && (!timeRequired op.val kind.val || has c.val 4)) = true := by
  decide

/-- Non-vacuity of `verified_required`: every side is reached, the time
requirement both applied and waived. -/
example : verified opRepeal 1 7 = 0 ∧ verified opRepeal 1 3 ≠ 0 ∧ verified opAnnul 1 3 = 0 ∧
    verified opPre 3 3 = 0 ∧ verified opRepeal 1 1 ≠ 0 ∧ verified opRepeal 1 2 ≠ 0 := by decide

end CikAccept
