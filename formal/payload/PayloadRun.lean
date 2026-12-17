/-
The executable differential for payload reading and rendering: reads the lexicon (the first
line) and the random fields formal/payload/driver.c prints ("driver random N"), evaluates
`read` and `render` on each, and compares them with the C's payload and rendering on the same
line. Prints the number of cases and of disagreements; exits 1 on any.
  lean --run PayloadRun.lean < cases.txt   (LEAN_PATH holding PayloadDefs.olean)
-/
import PayloadDefs

open CikPayload in
def readLexicon : Nat → List Nat → Lexicon
  | 0, _ => []
  | k + 1, n :: l => (l.take n, (l.drop n).headD 0) :: readLexicon k ((l.drop n).drop 1)
  | _ + 1, [] => []

open CikPayload in
def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let nums (s : String) : List Nat := (s.trim.splitOn ",").filterMap String.toNat?
  let first ← stdin.getLine
  let lx := match nums first with
    | k :: l => readLexicon k l
    | [] => []
  let mut n := 0
  let mut bad := 0
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    n := n + 1
    if !checkRowWith lx (nums line) then
      bad := bad + 1
      if bad ≤ 5 then IO.println s!"disagree: {line.trim}"
  IO.println s!"payload differential: {n} cases, {bad} disagreements, lexicon of {lx.length} forms"
  return (if bad == 0 && n > 0 && lx.length > 0 then 0 else 1)
