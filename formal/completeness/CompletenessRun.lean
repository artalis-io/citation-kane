/-
The executable differential for the correspondence's matching and the operation reading's
decision: reads the random relations ("M", the row of CompletenessData.lean's matchRows) and
fact sets ("F", the thirteen facts and the C's result) formal/completeness/driver.c prints
("driver random N"), checks each against CompletenessDefs.lean (`checkMatch`: a sound,
maximum matching, perfect exactly when a perfect matching exists; `checkFacts`: `semDecide`),
and prints the number of cases and of disagreements; exits 1 on any.
  lean --run CompletenessRun.lean < cases.txt   (LEAN_PATH holding CompletenessDefs.olean)
-/
import CompletenessDefs

open CikCompleteness in
def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let mut nm := 0
  let mut nf := 0
  let mut bad := 0
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    let parts := line.trim.splitOn ","
    let nums := (parts.drop 1).filterMap String.toNat?
    let ok ← match parts.head? with
      | some "M" => do nm := nm + 1; pure (checkMatch nums)
      | some "F" => do nf := nf + 1; pure (checkFacts nums)
      | _ => pure false
    if !ok then
      bad := bad + 1
      if bad ≤ 5 then IO.println s!"disagree: {line.trim}"
  IO.println s!"completeness differential: {nm} relations, {nf} fact sets, {bad} disagreements"
  return (if bad == 0 && nm > 0 && nf > 0 then 0 else 1)
