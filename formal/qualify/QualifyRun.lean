/-
The executable differential for qualification policies 2 and 3: reads the random cases
formal/qualify/driver.c prints ("driver random N"), evaluates `qualify2` on each policy-2 line,
and on each tagged line `qualify3` (7), `atomic` (8), the record-3 identity (9), `dependent`
(10) or `closeQ` (11), and compares with the C's result on the same line. Prints the number of cases
and of disagreements; exits 1 on any.
  lean --run QualifyRun.lean < cases.txt   (LEAN_PATH holding QualifyDefs.olean)
-/
import QualifyDefs

open CikQualify in
def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let mut n := 0
  let mut bad := 0
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    let nums := (line.trim.splitOn " ").filterMap String.toNat?
    n := n + 1
    if !checkTagged nums then
      bad := bad + 1
      if bad ≤ 5 then IO.println s!"disagree: {line.trim}"
  IO.println s!"qualify differential: {n} cases (policies 2 and 3, atomicity, dependencies, closure, identity), {bad} disagreements"
  return (if bad == 0 && n > 0 then 0 else 1)
