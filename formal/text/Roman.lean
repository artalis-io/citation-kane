/-
Roman numerals of the scanner (src/scan/scan.c: roman_write and read_roman),
which reads article and structure labels ("XV. cikk", "IV. Fejezet") and
rejects Roman numerals as abbreviations ("a XV. cikk").

* Tables (`decide`), exported from the C by formal/text/driver.c:
  - `writeTable1`, `writeTable2`: roman_write spells every value 1..3999 as
    `toRoman`;
  - `readTable1`, `readTable4`: on every string of 1-4 numeral letters
    (with `readCoverage`), read_roman accepts
    exactly what `parse` accepts, with the same value;
  - `canonTable`: read_roman reads back every canonical numeral 1..3999,
    so acceptance is tied to the C up to the longest spelling.
* General theorems:
  - `parse_canonical`: `parse` accepts only canonical spellings, on strings
    of any length;
  - `toRoman_length`: canonical spellings of 1..3999 are at most 15 letters,
    so read_roman's 15-letter scan and roman_write's 16-byte buffer
    (with its NUL) suffice.
  - `roundTrip1`..`roundTrip4` (`decide`): `parse` reads every canonical
    spelling back.
-/
import RomanData
set_option maxRecDepth 100000
set_option maxHeartbeats 40000000
namespace CikRoman

/-! Letters: I = 0, V = 1, X = 2, L = 3, C = 4, D = 5, M = 6. -/

/-- One decimal digit spelled with its group's one, five and ten letters. -/
def digit (d one five ten : Nat) : List Nat :=
  match d with
  | 1 => [one]
  | 2 => [one, one]
  | 3 => [one, one, one]
  | 4 => [one, five]
  | 5 => [five]
  | 6 => [five, one]
  | 7 => [five, one, one]
  | 8 => [five, one, one, one]
  | 9 => [one, ten]
  | _ => []

/-- The canonical spelling. -/
def toRoman (n : Nat) : List Nat :=
  List.replicate (n / 1000) 6 ++ digit (n / 100 % 10) 4 5 6 ++ digit (n / 10 % 10) 2 3 4 ++
    digit (n % 10) 0 1 2

/-- Leading Ms. -/
def thousands : List Nat → Nat × List Nat
  | 6 :: rest => ((thousands rest).1 + 1, (thousands rest).2)
  | w => (0, w)

/-- One digit group, the longest spelling first. -/
def parseDigit (one five ten : Nat) (w : List Nat) : Nat × List Nat :=
  match [9, 4, 8, 7, 6, 5, 3, 2, 1].find? (fun d => (digit d one five ten).isPrefixOf w) with
  | some d => (d, w.drop (digit d one five ten).length)
  | none => (0, w)

/-- A numeral read group by group; only a full parse of a value 1..3999 counts. -/
def parse (w : List Nat) : Option Nat :=
  let m := thousands w
  let h := parseDigit 4 5 6 m.2
  let t := parseDigit 2 3 4 h.2
  let o := parseDigit 0 1 2 t.2
  let n := 1000 * m.1 + 100 * h.1 + 10 * t.1 + o.1
  if o.2 = [] ∧ 1 ≤ n ∧ n ≤ 3999 then some n else none

/-! ## Tables -/

/-- A word packed as the driver packs it: first letter lowest, base 8. -/
def pack : List Nat → Nat
  | [] => 0
  | c :: w => (c + 1) + 8 * pack w

theorem writeCoverage : writeRows.map (·.head!) = (List.range 3999).map (· + 1) := by
  decide

/-! The larger tables are checked in parts: one `decide` over a whole table
needs up to 6.6 GB in the kernel, a part at most about 2.6 GB. -/

theorem writeTable1 : (writeRows.take 2000).all (fun r => r[1]! == pack (toRoman r.head!)) = true := by
  decide

theorem writeTable2 : (writeRows.drop 2000).all (fun r => r[1]! == pack (toRoman r.head!)) = true := by
  decide

/-- Every word of k letters over the seven numeral letters, first letter slowest. -/
def words : Nat → List (List Nat)
  | 0 => [[]]
  | k + 1 => (List.range 7).flatMap fun a => (words k).map (a :: ·)

/-- The driver's domain: every word of 1-4 letters, in its order. -/
def readDomain : List (List Nat) := (List.range 4).flatMap fun l => words (l + 1)

theorem readCoverage : readRows.map (·.head!) = readDomain.map pack := by
  decide

/-- The rows for the words of one length: 7, 49, 343 and 2401 of them, in turn. -/
def readPart (l : Nat) : List (List Nat) :=
  (readRows.drop ((List.range l).foldl (fun acc k => acc + 7 ^ (k + 1)) 0)).take (7 ^ (l + 1))

theorem readTable1 :
    ((words 1 ++ words 2 ++ words 3).zip (readPart 0 ++ readPart 1 ++ readPart 2)).all
      (fun (w, r) => (parse w).getD 0 == r[1]!) = true := by
  decide

theorem readTable4 :
    ((words 4).zip (readPart 3)).all (fun (w, r) => (parse w).getD 0 == r[1]!) = true := by
  decide

theorem canonTable :
    canonRows.map (·.head!) = (List.range 3999).map (· + 1) ∧
      canonRows.all (fun r => r[1]! == r.head!) = true := by
  decide

theorem roundTrip1 :
    ((List.range 1000).map (· + 1)).all (fun n => parse (toRoman n) == some n) = true := by
  decide

theorem roundTrip2 :
    ((List.range 1000).map (· + 1001)).all (fun n => parse (toRoman n) == some n) = true := by
  decide

theorem roundTrip3 :
    ((List.range 1000).map (· + 2001)).all (fun n => parse (toRoman n) == some n) = true := by
  decide

theorem roundTrip4 :
    ((List.range 999).map (· + 3001)).all (fun n => parse (toRoman n) == some n) = true := by
  decide

/-! ## General theorems -/

theorem digit_length (d one five ten : Nat) : (digit d one five ten).length ≤ 4 := by
  unfold digit
  split <;> simp

theorem toRoman_length (n : Nat) (h : n ≤ 3999) : (toRoman n).length ≤ 15 := by
  have h1 := digit_length (n / 100 % 10) 4 5 6
  have h2 := digit_length (n / 10 % 10) 2 3 4
  have h3 := digit_length (n % 10) 0 1 2
  simp only [toRoman, List.length_append, List.length_replicate]
  omega

theorem thousands_spec (w : List Nat) :
    w = List.replicate (thousands w).1 6 ++ (thousands w).2 := by
  induction w with
  | nil => rfl
  | cons a rest ih =>
    by_cases ha : a = 6
    · subst ha
      simp only [thousands, List.replicate_succ, List.cons_append]
      exact congrArg _ ih
    · have : thousands (a :: rest) = (0, a :: rest) := by
        unfold thousands
        split
        · rename_i r h
          cases h
          exact absurd rfl ha
        · rfl
      rw [this]
      rfl

theorem digit_none (one five ten : Nat) : digit 0 one five ten = [] := rfl

theorem parseDigit_spec (one five ten : Nat) (w : List Nat) :
    w = digit (parseDigit one five ten w).1 one five ten ++ (parseDigit one five ten w).2 ∧
      (parseDigit one five ten w).1 < 10 := by
  unfold parseDigit
  split
  · rename_i d hd
    have hmem := List.mem_of_find?_eq_some hd
    have hp := List.find?_some hd
    simp only [List.isPrefixOf_iff_prefix] at hp
    obtain ⟨rest, hrest⟩ := hp
    refine ⟨?_, ?_⟩
    · simp only
      rw [← hrest, List.drop_left]
    · have small : ∀ x ∈ [9, 4, 8, 7, 6, 5, 3, 2, 1], x < 10 := by decide
      exact small d hmem
  · exact ⟨by simp [digit_none], by simp⟩

theorem digit_value (d one five ten : Nat) (hd : d < 10) :
    digit d one five ten = digit (d % 10) one five ten := by
  rw [Nat.mod_eq_of_lt hd]

/-- `parse` accepts only canonical spellings: whatever it reads is exactly
`toRoman` of the value, for words of any length. -/
theorem parse_canonical (w : List Nat) (n : Nat) (hp : parse w = some n) : toRoman n = w := by
  unfold parse at hp
  simp only at hp
  split at hp
  · rename_i hc
    obtain ⟨hend, _, _⟩ := hc
    cases hp
    have hm := thousands_spec w
    have hh := parseDigit_spec 4 5 6 (thousands w).2
    have ht := parseDigit_spec 2 3 4 (parseDigit 4 5 6 (thousands w).2).2
    have ho := parseDigit_spec 0 1 2 (parseDigit 2 3 4 (parseDigit 4 5 6 (thousands w).2).2).2
    generalize (thousands w).1 = m at *
    generalize (parseDigit 4 5 6 (thousands w).2).1 = h at *
    generalize (parseDigit 2 3 4 (parseDigit 4 5 6 (thousands w).2).2).1 = t at *
    generalize (parseDigit 0 1 2 (parseDigit 2 3 4 (parseDigit 4 5 6 (thousands w).2).2).2).1 = o at *
    obtain ⟨hh, hh10⟩ := hh
    obtain ⟨ht, ht10⟩ := ht
    obtain ⟨ho, ho10⟩ := ho
    have e1 : (1000 * m + 100 * h + 10 * t + o) / 1000 = m := by omega
    have e2 : (1000 * m + 100 * h + 10 * t + o) / 100 % 10 = h := by omega
    have e3 : (1000 * m + 100 * h + 10 * t + o) / 10 % 10 = t := by omega
    have e4 : (1000 * m + 100 * h + 10 * t + o) % 10 = o := by omega
    simp only [toRoman, e1, e2, e3, e4]
    rw [hm, hh, ht, ho, hend]
    simp [List.append_assoc]
  · cases hp

end CikRoman
