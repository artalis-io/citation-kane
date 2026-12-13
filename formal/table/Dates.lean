/-
The calendar check of cik_date_parse (src/scan/abbrev.c), which validates
document dates, check dates, source intervals and abbreviation periods.

* Table (`decide`): DatesData.lean is exported from the C by
  formal/table/driver.c. For every year 1000..9999, the days of February the
  C accepts are exactly 1..`febDays` (`febTable`), so 29 February is
  accepted in exactly the leap years of the Gregorian calendar.
* CBMC (harness.c, `check_date_parse`) covers the rest for every input: the
  shape, years from 1000, and the other months' lengths.
* General theorems: the rule repeats every 400 years (`febDays_period`), and
  examples pin the century rule.
-/
import DatesData
set_option maxRecDepth 100000
set_option maxHeartbeats 4000000
namespace CikDates

def leap (y : Nat) : Bool := (y % 4 == 0 && y % 100 != 0) || y % 400 == 0

def febDays (y : Nat) : Nat := if leap y then 29 else 28

theorem febCoverage : febRows.map (·.head!) = (List.range 9000).map (· + 1000) := by
  decide

theorem febTable : febRows.all (fun r => r[1]! == febDays r.head!) = true := by
  decide

theorem leap_period (y : Nat) : leap (y + 400) = leap y := by
  have h4 : (y + 400) % 4 = y % 4 := by omega
  have h100 : (y + 400) % 100 = y % 100 := by omega
  have h400 : (y + 400) % 400 = y % 400 := by omega
  simp only [leap, h4, h100, h400]

theorem febDays_period (y : Nat) : febDays (y + 400) = febDays y := by
  simp only [febDays, leap_period]

theorem centuries : febDays 1900 = 28 ∧ febDays 2000 = 29 ∧ febDays 2023 = 28 ∧ febDays 2024 = 29 ∧
    febDays 2100 = 28 ∧ febDays 2400 = 29 := by
  decide

end CikDates
