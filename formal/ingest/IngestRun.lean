/-
The executable differential for issue segmentation: reads the random cases
formal/ingest/driver.c prints ("driver random N": views, isolation pairs and partitions of
random texts), checks each with `checkRow` run as a program (the C's view is `view`'s, its
map meets `wf`, cik_ing_view_source is `srcBegin`/`srcEnd` at every offset, the pair's views
agree, the partition meets `partWf`), and prints the number of cases and of failures; exits 1
on any.
  lean --run IngestRun.lean < cases.txt   (LEAN_PATH holding IngestDefs.olean)
-/
import IngestDefs

open CikIngest in
def main : IO UInt32 := do
  let stdin ← IO.getStdin
  let mut n := 0
  let mut bad := 0
  repeat
    let line ← stdin.getLine
    if line.isEmpty then break
    let nums := (line.trim.splitOn " ").filterMap String.toNat?
    n := n + 1
    if !checkRow nums then
      bad := bad + 1
      if bad ≤ 5 then IO.println s!"disagree: {line.trim.take 300}"
  IO.println s!"ingest differential: {n} cases, {bad} disagreements"
  return (if bad == 0 && n > 0 then 0 else 1)
