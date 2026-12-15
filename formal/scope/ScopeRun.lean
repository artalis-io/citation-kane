/-
The executable differential for the scope check: reads the random cases
formal/scope/driver.c prints ("driver random N"), evaluates `scope` on each,
and compares with the C's result on the same line. Prints the number of cases
and of disagreements; exits 1 on any.
  lean --run ScopeRun.lean < cases.txt   (LEAN_PATH holding ScopeDefs.olean)
-/
import ScopeDefs

open CikScope in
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
  IO.println s!"scope differential: {n} cases, {bad} disagreements"
  return (if bad == 0 && n > 0 then 0 else 1)
