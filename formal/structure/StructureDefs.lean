/-
Definitions of the structure model (A3 Phase 2.3, docs/a3/mt-p23-struct.md): the structural
splitter's label sequence with the drafting-convention gap, and how a payload's flat reading
and its gazette line reading combine. Structure.lean has the theorems; StructureData.lean the
rows formal/structure/driver.c exports from the real C. Lean core only.

Labels are byte strings (List Nat): lettered points ("a", "cs", "dzs"), a point's subpoints
(the point's letter, then their own: "pa", "pr"), numbers ("2", "2a", "10").
-/
namespace CikStructure

abbrev Lab := List Nat

def isDigit (c : Nat) : Bool := 48 ≤ c && c ≤ 57
def isLower (c : Nat) : Bool := 97 ≤ c && c ≤ 122

/-- The Hungarian digraphs may follow their first letter: the successors a letter or digraph
admits (c → cs or d, cs → d, ...). Letters outside the table take the next letter. -/
def huNext : List (Lab × List Lab) :=
  [([99], [[99, 115], [100]]), ([99, 115], [[100]]),
   ([100], [[100, 122], [101]]), ([100, 122], [[100, 122, 115], [101]]), ([100, 122, 115], [[101]]),
   ([103], [[103, 121], [104]]), ([103, 121], [[104]]),
   ([108], [[108, 121], [109]]), ([108, 121], [[109]]),
   ([110], [[110, 121], [111]]), ([110, 121], [[111]]),
   ([115], [[115, 122], [116]]), ([115, 122], [[116]]),
   ([116], [[116, 121], [117]]), ([116, 121], [[117]]),
   ([122], [[122, 115]]), ([122, 115], [])]

/-- A number label: its leading digits' value and the rest (its suffix). -/
def numGo : List Nat → Nat → Nat × List Nat
  | [], v => (v, [])
  | c :: cs, v => if isDigit c then numGo cs (v * 10 + (c - 48)) else (v, c :: cs)

def numPart (l : Lab) : Nat × List Nat := numGo l 0

/-- Byte order of suffixes, as strcmp: a proper prefix is smaller. -/
def lexLt : List Nat → List Nat → Bool
  | [], [] => false
  | [], _ :: _ => true
  | _ :: _, [] => false
  | x :: xs, y :: ys => if x == y then lexLt xs ys else decide (x < y)

/-- The letter successor of single letters and digraphs (the part after a subpoint's prefix). -/
def letterNext (a b : Lab) : Bool :=
  match huNext.find? (fun p => p.1 == a) with
  | some p => p.2.contains b
  | none =>
    match a, b with
    | [x], [y] => y == x + 1 && isLower y
    | _, _ => false

/-- **The label-sequence gap** (the drafting convention): a list of lettered points may omit q
or w. Only p → r and v → x, single letters. -/
def seqGap (a b : Lab) : Bool := (a == [112] && b == [114]) || (a == [118] && b == [120])

/-- The successor relation without the gap: numbers n → n+1 (no suffix) or n with a later
suffix; letters the next letter or digraph after a common prefix of `keep` bytes. -/
def base (a b : Lab) (keep : Nat) : Bool :=
  match a with
  | [] => false
  | c :: _ =>
    if isDigit c then
      (match b with | d :: _ => isDigit d | [] => false) &&
        (let (va, ra) := numPart a
         let (vb, rb) := numPart b
         (vb == va + 1 && rb == []) || (vb == va && rb != [] && lexLt ra rb))
    else
      decide (keep ≤ a.length) && decide (keep ≤ b.length) && a.take keep == b.take keep &&
        letterNext (a.drop keep) (b.drop keep)

/-- The gap part: letters only, a common prefix, then p → r or v → x. -/
def gapRel (a b : Lab) (keep : Nat) : Bool :=
  match a with
  | [] => false
  | c :: _ =>
    !isDigit c && decide (keep ≤ a.length) && decide (keep ≤ b.length) &&
      a.take keep == b.take keep && seqGap (a.drop keep) (b.drop keep)

/-- The splitter's successor: `gap` when the labels are read at line starts (the text's own line
breaks, or the line starts of the payload's gazette layout). -/
def succ (a b : Lab) (keep : Nat) (gap : Bool) : Bool := base a b keep || (gap && gapRel a b keep)

/-- The Hungarian alphabetical order of the vocabulary's letters and digraphs (rank). -/
def alphabet : List Lab :=
  [[97], [98], [99], [99, 115], [100], [100, 122], [100, 122, 115], [101], [102], [103], [103, 121],
   [104], [105], [106], [107], [108], [108, 121], [109], [110], [110, 121], [111], [112], [113],
   [114], [115], [115, 122], [116], [116, 121], [117], [118], [119], [120], [121], [122], [122, 115]]

def rankGo : List Lab → Lab → Nat → Nat
  | [], _, n => n
  | x :: xs, l, n => if x == l then n else rankGo xs l (n + 1)

def rank (l : Lab) : Nat := rankGo alphabet l 0

/-! ## Combining the flat and the line reading -/

inductive Choice where
  | flat | lines | refuse
deriving DecidableEq, Repr

def choiceN : Choice → Nat
  | .flat => 0 | .lines => 1 | .refuse => 2

/-- The line reading is candidate evidence: it is used only where the flat reading is refused
and it reads; readings that disagree (one reads and the other refuses, or both read other units)
are refused; without line evidence, or when both are refused, the flat reading stands. -/
def combine (have_ flat lines same : Bool) : Choice :=
  if !have_ then .flat
  else if flat && lines then (if same then .flat else .refuse)
  else if flat then .refuse
  else if lines then .lines
  else .flat

/-! ## Line starts on a list (the split and payload rows)

Four units (1)-(4) with words of their own and no references; (1) always starts (at the
parent's label, or at the payload's start); `m`'s bit k says that (k+2) starts a line. With
line starts given, a unit starts only at one: the units read are (1)-(j) when (2)..(j) start
lines and no later one does; a later label at a line start after a gap is out of sequence
(refused). Without them (mask 8: the flat text), all four. -/
def maskUnits (m : Nat) : Option Nat :=
  if m == 8 then some 4
  else if m == 0 then some 1 else if m == 1 then some 2 else if m == 3 then some 3
  else if m == 7 then some 4 else none

/-! ## Rows -/

def numsGo : List Char → Nat → Bool → List Nat → List Nat
  | [], cur, inN, acc => (if inN then cur :: acc else acc).reverse
  | c :: cs, cur, inN, acc =>
    if '0' ≤ c && c ≤ '9' then numsGo cs (cur * 10 + (c.toNat - 48)) true acc
    else numsGo cs 0 false (if inN then cur :: acc else acc)

def nums (s : String) : List Nat := numsGo s.data 0 false []

def labAt : List Nat → Option (Lab × List Nat)
  | [] => none
  | n :: r => if n ≤ r.length then some (r.take n, r.drop n) else none

def checkSucc (xs : List Nat) : Bool :=
  match labAt xs with
  | none => false
  | some (a, r) =>
    match labAt r with
    | some (b, [keep, gap, res]) => succ a b keep (gap == 1) == (res == 1)
    | _ => false

def checkSuccRow (s : String) : Bool := checkSucc (nums s)

def checkComb (xs : List Nat) : Bool :=
  match xs with
  | [h, f, l, s, c] => choiceN (combine (h == 1) (f == 1) (l == 1) (s == 1)) == c
  | _ => false

def checkCombRow (s : String) : Bool := checkComb (nums s)

/-- A split row: the mask, the C's status (0 read, else refused) and the children it read. -/
def checkSplit (xs : List Nat) : Bool :=
  match xs with
  | [m, st, k] => match maskUnits m with
    | some j => st == 0 && k == j
    | none => st != 0 && k == 0
  | _ => false

def checkSplitRow (s : String) : Bool := checkSplit (nums s)

/-! ## Date context (A3 Phase 2.3)

A numbered point's label ("1.") after a month name is an ordinal day when it does not start a
line ("2012. július 1. napján", "november 1. és"): never a label. At a line start after a month
that ends the line before it may be a day or a numbered point: the split abstains. In the
corpus's gazette views a month followed on the same line by "N." occurs 54,511 times, all dates;
after a line break 1,481 times, numbered points among them. Month names: lower case, or with a
capital first letter. -/

def monthsLower : List Lab :=
  [[106, 97, 110, 117, 195, 161, 114],
   [102, 101, 98, 114, 117, 195, 161, 114],
   [109, 195, 161, 114, 99, 105, 117, 115],
   [195, 161, 112, 114, 105, 108, 105, 115],
   [109, 195, 161, 106, 117, 115],
   [106, 195, 186, 110, 105, 117, 115],
   [106, 195, 186, 108, 105, 117, 115],
   [97, 117, 103, 117, 115, 122, 116, 117, 115],
   [115, 122, 101, 112, 116, 101, 109, 98, 101, 114],
   [111, 107, 116, 195, 179, 98, 101, 114],
   [110, 111, 118, 101, 109, 98, 101, 114],
   [100, 101, 99, 101, 109, 98, 101, 114]]

def monthsCap : List Lab :=
  [[74, 97, 110, 117, 195, 161, 114],
   [70, 101, 98, 114, 117, 195, 161, 114],
   [77, 195, 161, 114, 99, 105, 117, 115],
   [195, 129, 112, 114, 105, 108, 105, 115],
   [77, 195, 161, 106, 117, 115],
   [74, 195, 186, 110, 105, 117, 115],
   [74, 195, 186, 108, 105, 117, 115],
   [65, 117, 103, 117, 115, 122, 116, 117, 115],
   [83, 122, 101, 112, 116, 101, 109, 98, 101, 114],
   [79, 107, 116, 195, 179, 98, 101, 114],
   [78, 111, 118, 101, 109, 98, 101, 114],
   [68, 101, 99, 101, 109, 98, 101, 114]]

def isMonth (w : Lab) : Bool := monthsLower.contains w || monthsCap.contains w

inductive DateCtx where
  | none | day | ambiguous
deriving DecidableEq, Repr

def dateN : DateCtx → Nat
  | .none => 0 | .day => 1 | .ambiguous => 2

/-- The date context of a numbered label whose preceding word is `w`. -/
def dateCtx (w : Lab) (lineStart : Bool) : DateCtx :=
  if !isMonth w then .none else if lineStart then .ambiguous else .day

/-- A numbered label is a label candidate only outside date context. -/
def labelAllowed (w : Lab) (lineStart : Bool) : Bool := dateCtx w lineStart == .none

def checkDate (xs : List Nat) : Bool :=
  match labAt xs with
  | some (w, [line, res]) => dateN (dateCtx w (line == 1)) == res
  | _ => false

def checkDateRow (s : String) : Bool := checkDate (nums s)

/-- The split cases: 0, 1 a day after a month on the same line (no numbered point), 2 a label at
a line start after a month (abstain: refused), 3 numbered points without a month (two). -/
def checkDateSplit (xs : List Nat) : Bool :=
  match xs with
  | [k, st, c] =>
    if k == 0 || k == 1 then st == 0 && c == 0
    else if k == 2 then st != 0 && c == 0
    else st == 0 && c == 2
  | _ => false

def checkDateSplitRow (s : String) : Bool := checkDateSplit (nums s)

/-! ## Configuration (A3 Phase 2.3, docs/a3/mt-p23-cfg.md)

Line evidence requires the date context. Without it the flat reading takes an ordinal day for a
numbered point, the line reading does not, and `combine` refuses payloads the flat reading alone
applied. The engine refuses the configuration as a whole (no run), never a payload at a time. -/

inductive CfgStatus where
  | ok | linesWithoutDate
deriving DecidableEq, Repr

def cfgN : CfgStatus → Nat
  | .ok => 0 | .linesWithoutDate => 1

/-- The rule (`cik_ap_config_check`). -/
def cfgCheck (lines date : Bool) : CfgStatus :=
  if lines && !date then .linesWithoutDate else .ok

/-- A payload's reading under a configuration: `none` when the configuration is refused (the
run does not start), else the combination of the flat and line readings. -/
def readCfg (lines date flat linesOk same : Bool) : Option Choice :=
  if cfgCheck lines date == .ok then some (combine lines flat linesOk same) else none

def checkCfg (xs : List Nat) : Bool :=
  match xs with
  | [l, d, r] => cfgN (cfgCheck (l == 1) (d == 1)) == r
  | _ => false

def checkCfgRow (s : String) : Bool := checkCfg (nums s)

end CikStructure
