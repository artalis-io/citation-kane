# A2c step 2c: the no-broadening invariant, the accounting, and a focused to_general audit, 2026-12-15

This receipt answers the review of step 2b. It covers three things:
- **The invariant:** silent scope broadening is now a general acceptance
  invariant. It is formalised in Lean and tied to the C by tables, a
  differential and mutants.
- **The accounting:** the two discrepancies the review raised are
  reconciled.
- **The audit:** a focused, independent audit of the to_general correction
  mechanism, with paired outcomes.

Step 2 stays provisionally open for independent requalification.

## 1. The invariant

> An accepted operation never acts on a broader legislative unit than the
> source designates. An unsupported fine-grained designator never degrades
> into an accepted operation on its parent unit.

**In the C.** Address confirmation (C5) now goes through one pure function,
`cik_vf_scope` (`src/verify/scope.c`).
- **Its inputs:** the paths of the verifier's own reading of the designation,
  each with an exactness flag, and the target by level.
- **When a path is inexact:** if the designation goes on in a form the
  grammar does not hold, such as a sentence ("második mondata"), a
  letter-suffixed point ("48a. pontja"), a row, or a named part ("„A változat”
  rész", "„I. …” fejezet").
- **Exact path naming the target:** confirmed.
- **Only an inexact path names it:** unread, so the record is refused and its
  evidence kept.
- **No path names it:** contradicted.
- **Replaced heuristic:** step 2b's version asked whether the chain's last top
  unit held the target. The new rule marks only the path where the
  designation goes on. A named part marks the path it follows.

The invariant covers every operation that goes through address confirmation:
replacements, repeals, insertions, re-enactments, text repeals, title
replacements and commencement changes. For **commencement selectors**, the
level guard of step 2b is the same principle on the time side. A selector
that names points without their paragraph ("15. § c)–i)") leaves the
carrier's time unread.

**In Lean** (`formal/scope`), the reference semantics is `ScopeDefs.lean`.
These hold for every set of paths and every target:

| Theorem | Statement |
| --- | --- |
| `sound` | a confirmed target is named by an exact path |
| `no_broadening` | at every level the path designates, the target has a unit inside the designated range: it never stops above the designation |
| `no_narrowing` | from the path's first level down, the target has no level the path does not designate |
| `inexact_never_confirms` | if every path naming the target is inexact, it is never confirmed |
| `confirmed_exact` | the three together |

- **Witnesses** reach every result: exact, a unit of a range, an exact path
  beside an inexact one.
- **Counterexamples** are never confirmed: the parent (§ 2 for "2. § (1)"),
  a child, a sibling, the inexact parent ("3. § 48a. pontja" as § 3), and a
  title.
- **Correspondence with the C:**
  - 2,610 rows exported by the driver from the real C, all agreeing under
    `decide` with no axioms (exact 1,134; inexact 648; pairs 450; titles 378);
  - 100,000 random cases including subpoints, with 0 disagreements
    (`ScopeRun.lean`, `lean --run`).
- **C mutants:** three, each failing a table: an inexact path confirming, a
  parent named by a deeper path, a range ignored.
- `tools/formal.py --area scope` passes in 167 s at 1.3 GB peak. The commence,
  civil and accept areas were re-run on the changed header and still pass.

**Separate obligations, not proved:**
- that the verifier's chain reads the source correctly;
- that the exactness flag is set wherever the designation goes on.

Those are carried by `tools/verify_mutants.py` (65 of 65 rejected; the C5
mutants cover the flag, the named-part rule, an inexact path confirming, and
a deeper path naming its ancestor), the C5 controls in
`test/test_verify.c`, and the audits.

## 2. Accounting

**5,455 reasons against 5,326 records.** 129 newly refused records carry two
new reasons each:
- 119: address and time;
- 9: an unresolved time and address;
- 1: before promulgation and time.

5,326 + 129 = 5,455. Step 2b's receipt listed reasons, not records; the
counts below are records, with overlaps stated.

**All 372 records of the step-2b audit, on a053545:**

| Outcome | Records |
| --- | ---: |
| accepted, date and every other field correct | 344 |
| accepted, date correct, another field wrong (cor-066, -265, -287, -290) | 4 |
| refused, correctly (cor-049 split, cor-368 event) | 2 |
| refused, though the auditors gave a definite date | 22 |
| **total** | **372** |

Step 2b reported the 348 accepted without splitting off the 4. On this
commit's build, the 22 fall to 19 and the accepted to 351. The 4 field
errors are unchanged: negative fixtures for step 4.

## 3. The focused to_general audit

**Sampling:** `tools/correction_sample.py --strata to_general --exclude
corrections/sample.json`, seed 20261216.
- **Population:** step 2's (unguarded) to_general corrections outside the 260
  instruments of the first audit, 3,910 records.
- **Draw:** 120 records from **120 distinct instruments**.
- **Gold:** two blind auditors of 60 each. They had the instrument,
  promulgation date and carrier only, and followed
  `eval/a2c-audit/to-general/INSTRUCTIONS.md`.
- **Result:** 120 dates; no events, splits or unclear answers; one with an
  hour (tg-050, 18:00).
- **Scope:** the audit is of the date.

**Paired outcomes** against the gold:

| | A2b | Step 2 (unguarded) | a053545 (2b) | This commit (2c) |
| --- | ---: | ---: | ---: | ---: |
| accepted, date correct | 0 | 120 | 118 | 118 |
| accepted, date wrong | 120 | 0 | 0 | 0 |
| refused | 0 | 0 | 2 | 2 |

**Repaired, introduced, persistent, collateral:**
- **Repaired:** 120 of 120. A2b's proposed date was wrong in every case.
  That holds by construction: a record is in this population only because
  the verifier changed its date.
- **Introduced:** 0. Step 2's wrong-date rate in this stratum is 0 of 120
  (Wilson 95%: 0–3.1%). The first audit's to_general stratum had 4 of 60,
  all in instruments excluded here and all now refused.
- **Persistent:** 0.
- **Refused:** 2, both now refused **by the scope invariant**. Their dates
  are right but their targets broaden scope, so they are correct refusals,
  not collateral:
  - tg-098 repeals "111. § (1) bekezdés utolsó mondata" and was read as the
    whole paragraph;
  - tg-031 names "15. melléklet „I. …” fejezet" and was read as the whole
    annex.
- **Collateral:** at a053545 one correct record was refused: tg-080, an
  ordinary replacement in a list whose other items are pre-commencement
  changes ("helyett … szöveggel lép hatályba"). The pre-commencement guard
  now requires the carrier's own words to take that form. tg-080 is accepted
  here, with a control and a mutant.

## Corpus, this commit

| | A2b | Step 2 | 2b (a053545) | **2c** |
| --- | ---: | ---: | ---: | ---: |
| accepted | 323,123 | 306,073 | 300,748 | **301,683** |
| of which after correction | | 17,179 | 16,367 | 16,451 |

**2c against 2b:** 1,008 newly accepted and 73 newly refused.

The 1,008, by their 2b refusal reason:

| 2b reason | Records | Why now accepted |
| --- | ---: | --- |
| time | 925 | ordinary amendments in sections that also hold "Nem lép hatályba" or a mixed list (the narrowed pre-commencement guard) |
| unresolved time | 58 | |
| address | 25 | confirmed by an exact path beside an inexact one |

A sample of 14 instruments was all correct.

The **73 newly refused** are annex targets cut from a named part ("1. számú
melléklet „III. program” alcím", "„Kitöltési útmutató” rész 9. pontja"). A
sample of 14 was all genuine scope broadening.

**2c against step 2:** 4,391 newly refused records, which carry 4,520
reasons:

| Reason | Records |
| --- | ---: |
| time | 2,806 |
| address | 1,512 |
| unresolved time | 201 |
| before promulgation | 1 |

There is 1 newly accepted record.

**Labelled sets:**

| Set | Incorrect accepted | Supported exact | Errors introduced |
| --- | ---: | ---: | ---: |
| A2b reserve | 15 | 243 | 0 |
| challenge | 29 | **316** (2b: 308; A2b: 315) | 0 |

The refactor recovers the challenge set's coverage cost without adding an
error. 32 of 45 critical held-out errors are prevented.

The 17 negative fixtures: 13 refused, 4 wrongly accepted (the step-4
gates).

## CI

| Commit | Run | Result |
| --- | --- | --- |
| a053545 (2b) | 49541249913 | GCC hosts, Windows gcc, ubuntu clang, lint, TSan: pass. **macOS: cancelled.** It never got a runner (queued 20 minutes, no steps), so it must be re-run. Formal and the remaining jobs were still running when this receipt was written. |

This commit's CI is reported when it completes. Step 3 starts only when
a053545's run is green, the macOS job included.

## Deferred, as agreed

- **The comprehensive fresh audit** comes after step 4. It covers
  accepted-as-proposed, accepted-after-correction and newly accepted
  records, with stratified weighting and instrument-aware uncertainty.
- **The 1,000-edit reserve** comes after development qualification.
- The three populations stay distinct.
