/-
The civil calendar's reference semantics (assurance item D;
docs/design/a2c-evidence.md § 7a), for the verifier's own date arithmetic
(cik_vf_days, cik_vf_civil, the relative times of src/verify/clauses.c).
Written from the Gregorian rule, not from the C.
-/
namespace CikCivil

def leap (y : Nat) : Bool := (y % 4 == 0 && y % 100 != 0) || y % 400 == 0

def monthDays (y m : Nat) : Nat :=
  if m == 2 then (if leap y then 29 else 28)
  else if m == 4 || m == 6 || m == 9 || m == 11 then 30
  else 31

def valid (y m d : Nat) : Bool := 1 ≤ m && m ≤ 12 && 1 ≤ d && d ≤ monthDays y m

def yearDays (y : Nat) : Nat := if leap y then 366 else 365

/-- Days from 1 January of year y0 to 1 January of y0 + n. -/
def yearsFrom (y0 : Nat) : Nat → Nat
  | 0 => 0
  | n + 1 => yearsFrom y0 n + yearDays (y0 + n)

def monthsBefore (y : Nat) : Nat → Nat
  | 0 => 0
  | m + 1 => monthsBefore y m + monthDays y (m + 1)

/-- Days since 1970-01-01, for years from 1970. -/
def days (y m d : Nat) : Nat := yearsFrom 1970 (y - 1970) + monthsBefore y (m - 1) + (d - 1)

/-- The first day of the n-th month after (y, m), as (year, month). -/
def monthsAfter (y m n : Nat) : Nat × Nat :=
  let k := (m - 1) + n
  (y + k / 12, k % 12 + 1)

/-- A row of the differential: "D y m d n y' m' d'" (the C's date n days
later) or "M y m n y' m'" (the C's month n months later) or "Z y m d k" (the
C's day count). True when the C agrees with the specification. -/
def check (r : List Nat) : Bool :=
  match r with
  | [0, y, m, d, n, y', m', d'] => valid y m d && valid y' m' d' && days y' m' d' == days y m d + n
  | [1, y, m, n, y', m'] => monthsAfter y m n == (y', m')
  | [2, y, m, d, k] => valid y m d && days y m d == k
  | _ => false

end CikCivil
