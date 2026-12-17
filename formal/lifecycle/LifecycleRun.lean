/-
The executable differential for the reconstruction engine: reads the random
cases formal/lifecycle/driver.c prints ("driver random N"), runs the model's
`run` on each and compares its report with the C's on the same line. Prints
the number of cases and of disagreements; exits 1 on any.
  lean --run LifecycleRun.lean < cases.txt   (LEAN_PATH holding LifecycleDefs.olean)
-/
import LifecycleDefs

open CikLifecycle in
def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let mut n := 0
  let mut bad := 0
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    let nums := (line.trim.splitOn " ").filterMap String.toNat?
    n := n + 1
    if !check nums then
      bad := bad + 1
      if bad ≤ 5 then IO.println s!"disagree: {line.trim}"
  IO.println s!"lifecycle differential: {n} cases, {bad} disagreements"
  return (if bad == 0 && n > 0 then 0 else 1)
