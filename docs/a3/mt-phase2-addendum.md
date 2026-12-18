# Experimental A3, Phase 2: addendum (findings after the report)

Date: 2026-12-18. The registered Phase 2 outputs, metrics and report (f5254f8) are unchanged.
This addendum records defects found during Phase 2.1 development that bear on how the Phase 2
results should be read.

## 1. Silent errors in registered mode C outside the U sample

**The defect.**
- The registered mode C driver passes a Constitutional Court annulment of *words* as a
  whole-unit ANNUL. There are two:
  - **ledger:000.** H/2014/AB/17 annuls „a felmondás közlését megelőzően” in § 65 (5).
  - **ledger:001.** H/2023/AB/22 annuls „– tanácskozási joggal –” in § 276 (8).
- The engine ends the unit, although the unit stays in force without the annulled words.

**Census of the sealed C states (47 dates):**

| Unit | Wrongly "repealed, determined" | Main dates |
| --- | --- | --- |
| § 65 (5) | 7 unit-dates, 2014-05-31 → 2016-04-16 | none |
| § 276 (8) | 11 unit-dates, 2023-10-05 → 2026-12-31 | 2024-07-01, 2025-01-01, 2026-12-31 |

These are **unflagged errors** that none of the 300 U items covered.
- **Count:** 2 independent defects, 18 unit-dates.
- **Effect on the rate:** the U estimate does not include them. They add to registered C's
  unflagged errors, which already fail the threshold.
- **Not caught by the census:** the silent-omission census did not catch them, because the
  operation *was* applied, as the wrong operation.
- **A and B** are not affected: their annulment records were held.

**What follows.** Two census classes are now added to Phase 2.1 evaluation:
- **wrong-operation-semantics:** an applied operation whose engine effect differs from the
  ledger operation's scope;
- **end-of-unit:** every unit a run reports determined as repealed or absent, checked against a
  ledger repeal or annulment *of the unit* effective by then.

The fix is the mode C flag `--annul-words text` (fix/a3-p21-modec, 69f4c69), which is off by
default.

## 2. Structural defect in the base split

**The defect.** The sealed base tree (`mt-base.json`, produced by the f5254f8 splitter) places
subtitle headings 83–87 one section too early.
- For example, the tree has subtitle 87 heading §§ 195–196, while the gazette (MK 2012/2) prints
  it heading §§ 196–197.
- Found on fix/a3-p21-payload. Its subtitle-compound rule refuses the 2021 re-enactment of
  subtitle 87 either way. But the uncertainty it spreads lands on § 195 instead of § 197.

**Effect on Phase 2.**
- The registered measures score units by address, and the affected subtitles' titles are in the
  universe (C1).
- Title text and section texts are unaffected. Ownership of the headings is wrong.

The correction belongs to correction 1, structural ownership, as heading ownership.

## 3. Ledger v2 consolidation

See the [ledger v3 receipt](mt-ledger-v3-receipt.md):
- 2 entries were corrected after independent adjudication;
- an order dependence affecting 12 entries' representative wording is now made explicit.
