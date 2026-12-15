# A2c step 3: the governing instrument (C2) and index identity (item I), 2026-12-15

Step 3 started after CI on a053545 was fully green. Its macOS job needed two
re-runs because it never got a runner (attempts 1–2 cancelled, attempt 3
passed). CI on ca979bc, the scope invariant, is green.

## What was built

**The verifier's own designation reader** (`src/verify/bind.c`). It is
independent of the citation scanner the proposer binds with (`src/scan`).
Only the canonical key format is shared.
- **Designations:** acts ("2011. évi LXXXV. törvény", "törvénnyel"), decrees
  and resolutions ("343/2011. (XII. 29.) Korm. rendelet",
  "57/2009. (X. 30.) IRM–ÖM–PTNM együttes rendelet", "OGY határozat"), and
  self-references ("e törvény 5. §-a", only when units follow).
- **Not keyed:** "törvényerejű rendelet", and a joint decree without
  "együttes".
- **Short names:** declared "(a továbbiakban: X)", "(továbbiakban: X)" or
  "[a továbbiakban: X]" right after a designation, in force from the
  declaration. A later declaration of the same name overrides the earlier
  one.
- **Name matching:**
  - letter case is ignored ("Hvt.vhr." / "Hvt.Vhr.");
  - a whitespace run matches any whitespace ("221/2004.⏎Korm. rendelet");
  - a name must start a word: "6/2013. Korm. r." is not a name inside
    "246/2013. Korm. r.".
- **Not used:** declarations inside quotations, and the words of a
  declaration itself.

**The governing instrument of a unit designation.** The reader tries, in
order:
1. a designation or name opening the evidence itself;
2. else the last designation or name before the units in the carrier's own
   text;
3. else the last one in the list parent's opening words.

A nested title ("… szóló 2011. évi LXXXV. törvény végrehajtásáról szóló
343/2011. (XII. 29.) Korm. rendelet") is governed by its last designation:
the act is part of the decree's title.

The instrument is unread in these cases:
- an undeclared abbreviation stands right before the units ("a Pp.");
- no instrument is named at all;
- an establishing reference stands between the instrument found and the
  units ("a 2011. évi CXCVIII. törvény 16. §-ával megállapított 17. § (2)",
  "… törvénnyel megállapított⏎a) …").

There is no conventional-name table and no guess of the instrument's own.

**The fourth check, VF_INSTRUMENT.** For each target, the governing
instrument is compared with the proposal's: confirmed, contradicted or
unread. The kernel's address confirmation now requires the instrument as
well (`cik_vf_confirmed`). The kernel and its formal model are unchanged.

**Correction.** If every target's instrument is read, it differs from the
proposal and it is not the instrument itself, the record is rebound:
- the targets are rewritten, keeping the units;
- every check and the whole kernel run again;
- the record is `accepted_after_correction`, keeping `proposed_instrument`.

A time correction may follow on the rebound record.

**Address (C5) additions:**
- a chain followed by "megállapított / módosított / beiktatott" is the
  provision that set the wording, not a target: unread (a spurious repeal
  of "159. § (22) bekezdésével megállapított …");
- the C5 controls cover it.

**Item I, index identity:**
- **Own date (verifier).** When the instrument's first line is its heading
  and prints a date or year other than the index's, no time is counted from
  promulgation: relative times are unread. R/2013/EMMI/49 is indexed
  2013-06-10 but prints (VII. 10.); R/2012/NFM/94 is indexed 2011-12-30
  but is a 2012 decree. A2b had accepted their relative dates, counted from
  the wrong day.
- **Collisions (pipeline).** `tools/index_check.py` (committed) checks the
  index's grammar, headings, dates, files and uniqueness.
  `tools/corpus_run.py --identity` refuses every record of an instrument
  whose key is ambiguous (identity_own_key), and every record binding a
  target to such a key (identity_target_key). The three distinct-instrument
  collisions are H/2017/KORM/1010, H/2025/KORM/1033 and R/2026/EUM/1. The
  library has no index, so a production pipeline must apply the same gate.
  This is recorded as an integration obligation for Hull.

## Controls and mutants

- `test/test_verify.c` (`test_c2`):
  - every designation form, and the forms that are not keyed;
  - nested titles; names with and without the article, by case, across a
    line;
  - redeclaration; a suffix name; evidence opening inside a designation;
  - self-references only before units; undeclared abbreviations; nothing
    named; quoted designations;
  - list parents; establishing references; the own-date check;
  - the kernel's address bit.
- `test/test_amend.c`:
  - **Rebinding:** the res-0249 list form rebound, and nested titles.
  - **Short names:** an undeclared "Mt." refused, and a bracketed short name.
  - **The parser's own binding:** `expect_edit` now fails if the verifier had
    to rebind. Parser tests check the parser's reading, not the corrected
    record.
  - **Mt. fixtures:** they now carry the enacting preamble that declares
    "Mt.", as real acts do.
- **Mutation suites:**

| Suite | Rejected |
| --- | ---: |
| `tools/verify_mutants.py` | 87 / 87 |
| `tools/amend_mutants.py` | 39 / 39, plus 4 / 4 overflow mutants |
| `tools/accept_mutants.py` | 52 / 52 |

## Results

**Labelled sets.** Frozen measure, against A2b's output:

| Set | Incorrect accepted, A2b → step 2c → **3** | Exact, A2b → 2c → **3** | Accepted after correction | Introduced |
| --- | --- | --- | --- | ---: |
| A2b reserve | 47 → 15 → **4** | 232 → 243 → **253** | 33, all correct | 0 |
| challenge | 37 → 29 → **22** | 315 → 316 → **323** | 8, all correct | 0 |
| A2 reserve | 0 → 0 → 0 | 55 → 55 → 55 | 0 | 0 |

- **Held-out critical errors prevented:** 43 of 45 (step 2c: 32), including
  all 11 governing-instrument errors.
- **Remaining, all step 4:**
  - res-0070-h: quotation, critical;
  - a spurious ANNUL in R/2025/IM/12: operation, critical;
  - res-0263-b: quotation, major;
  - res-0199-a: extraction, major.

**The blind binding audit** (`tools/binding_sample.py`, seed 20261217).
- **Strata:** 40 records each, one per instrument, from the corpus run before
  the last two guards.
- **Packets:** three blind auditors got the carrier and the unit as printed,
  never a key (`eval/a2c-audit/binding/INSTRUCTIONS.md`).
- **Scoring:** against the current build; 4 unclear answers excluded (a
  law-decree, the Fundamental Law).

| Stratum (population) | Audited | Outcome |
| --- | ---: | --- |
| confirmed, nested title (50,175) | 40 | 40 right |
| confirmed, other (249,043) | 40 | 40 right |
| rebound and accepted (2,089) | 40 | 35 repaired (the proposal wrong, the rebinding right); 1 kept right; 3 refused (collateral); **1 persistent** (bind-130); **0 introduced** |
| refused, instrument unread (451) | 36 | 22 prevented a wrong binding; 14 collateral |

- **Two corrections to the first scoring:**
  - **Four introduced errors** were found on the build before the guards:
    bind-025, -054, -057 and -061, all establishing references. The guards
    above were made from them, so the "0 introduced" is not an independent
    figure.
  - **bind-130** is an operation error, a re-enactment read as an insertion,
    so it belongs to step 4. It and the spurious repeal from bind-057 are in
    the negative fixtures.
- **Packet defects:**
  - Of the unread refusals that prevented errors, 14 are records whose
    evidence is the carrier's own section heading: parser errors the
    instrument check now catches.
  - The auditors answered "own" there. Read as the instrument the note names,
    these were counted as prevented errors.

**Corpus.** `tools/corpus_run.py --identity`, 42,238 index rows, 377,898 records:

| | A2b | Step 2c | **Step 3** |
| --- | ---: | ---: | ---: |
| accepted | 323,123 | 301,683 | **301,139** |
| of which after correction | | 16,451 | 18,321 |
| of which with the instrument rebound | | | 1,995 |

Step 3 against step 2c, by record position:
- **Kept:** 299,144 accepted with the instrument confirmed as proposed.
- **Rebound:** 1,775 accepted with the instrument rebound. Before step 3 they
  were accepted with the wrong instrument (in the audit's stratum, 35 of 36
  resolvable were repaired). Another 220 previously refused records are now
  accepted after the rebinding.
- **Newly refused, 764:**
  - 589 with the instrument unread (the audit: 22 of 36 prevented errors, 14
    collateral);
  - 136 by time, mostly the two misdated instruments (relative times no
    longer counted from a wrong index date);
  - 32 with the instrument contradicted;
  - 7 rebound but refused by another check.
- **The identity gate:** 5 records refused (identity_own_key).

Negative fixtures: 18 of 22 refused. Still wrongly accepted, all step-4
gates: cor-265, cor-287, cor-290 (quotation and pairing) and bind-130
(operation). cor-066 is now refused. Step-4 quotation fixtures: 5 of 16
accepted.

## What remains

- **An independent binding audit.** A fresh sample from the final build,
  excluding these 160 instruments, ideally with the step-4 audit.
- **Conventional short names.** "Pp.", "Mt." and "Ptk." are used
  undeclared, and are refused for now. Any table for them must come from a
  source independent of the scanner's.
- **Correction coverage.** A correction needs every target's instrument read.
  Mixed-instrument records are refused.
