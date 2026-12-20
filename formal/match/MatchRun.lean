/-
The executable differential for the layout-equivalent matcher: reads the random cases
formal/match/driver.c prints ("driver random N"), runs the model's `matchE` on each and compares
its report with the C's on the same line. Prints the number of cases and of disagreements;
exits 1 on any.
  lean --run MatchRun.lean < cases.txt   (LEAN_PATH holding MatchDefs.olean)
-/
import MatchDefs

open CikMatch in
def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let mut n := 0
  let mut bad := 0
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    n := n + 1
    if !checkLine line then
      bad := bad + 1
      if bad ≤ 5 then IO.println s!"disagree: {line.trim}"
  IO.println s!"match differential: {n} cases, {bad} disagreements"
  return (if bad == 0 && n > 0 then 0 else 1)
