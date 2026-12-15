/-
The civil calendar (assurance item D): the verifier's date arithmetic
against the reference semantics CivilDefs.lean.

* Table (`decide`, no axioms): CivilData.lean, exported from the C by
  driver.c: day counts of the first day of every month 2000-2030, dates 1-400
  days after 2024-02-25 (across leap days), and months 0-24 after every month
  of 2024-2025 (814 rows).
* Executable differential (CivilRun.lean, `lean --run`): every date
  1990-01-01 to 2100-12-31, its day count and 23 day offsets from 0 to 400,
  and every month 1990-2100 with 0-24 months after.
* Theorems: the Gregorian rule's facts the arithmetic relies on, and
  non-vacuity examples.
-/
import CivilData
set_option maxRecDepth 100000
set_option maxHeartbeats 4000000
namespace CikCivil

theorem table : rows.all check = true := by decide
theorem coverage : rows.length = 814 := by decide

/-- Leap years: 2000 and 2024 are, 1900 and 2100 are not. -/
theorem leap_rule : leap 2000 = true ∧ leap 2024 = true ∧ leap 1900 = false ∧ leap 2100 = false := by
  decide

/-- A year has 365 or 366 days, and its months add up to it. -/
theorem months_sum : ∀ y : Fin 400, monthsBefore (2000 + y.val) 12 = yearDays (2000 + y.val) := by
  decide

/-- Non-vacuity: `check` rejects a wrong date and a wrong month. -/
example : check [0, 2024, 2, 28, 1, 2024, 3, 1] = false ∧ check [0, 2024, 2, 28, 1, 2024, 2, 29] = true ∧
    check [1, 2024, 12, 1, 2025, 1] = true ∧ check [1, 2024, 12, 1, 2024, 13] = false := by decide

end CikCivil
