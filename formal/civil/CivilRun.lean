/- The executable differential for the civil calendar: reads driver.c's rows
("driver random N" prints every row; numbers per line), checks each with
`check`, prints the count of rows and disagreements, exits 1 on any. -/
import CivilDefs
open CikCivil in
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
  IO.println s!"civil differential: {n} rows, {bad} disagreements"
  return (if bad == 0 && n > 0 then 0 else 1)
