# A2c step 2b: the corrected-date audit, and the guards it led to, 2026-12-15

The review of step 2 asked for a corrected-date audit of at least 300 records,
the 3,046 newly accepted audited apart, and complete-record correctness as
well as the date. This receipt reports that audit on the step-2 build
(3333d83 + 69e143e), the faults it found, the guards added for them, and the
same measures on the guarded build.

**Headline.** On the step-2 build, **17 of 372** audited records accepted
after correction were incorrect: **8** in the date and **9** in another field.
That is 4.6%, with a Wilson 95% interval of 2.9–7.2%. Weighted by stratum
over the 17,179 corrected records, the estimate is 5.4% for the whole record
and 3.7% for the date. Step 2's 34-of-34 audit was too small to see this.
After the guards:
- all 8 date errors are refused, or accepted with the audited date;
- 5 of the 9 field errors are refused;
- **4 remain accepted**. They are operation and quotation faults, assurance
  items Q and C4 of step 4, and are now negative fixtures that step 4 must
  refuse.

The guards were made from these cases, so the re-score below is not an
independent estimate. A fresh sample is needed for that (*What remains*).

## Sampling

`tools/correction_sample.py`, seeded, from the step-2 corpus run.

- **Population:** the 17,179 records accepted after correction.
- **Strata:** six, by correction mechanism, defined from the verifier's own
  clause list (the docstring gives the definitions).

| Stratum | Records | Instruments | Sampled |
| --- | ---: | ---: | ---: |
| to_general: a specific date replaced by the general one | 7,257 | 641 | 60 |
| to_specific: the general date replaced by a specific one | 4,772 | 110 | 60 |
| unresolved: the parser gave no date (the newly accepted) | 3,038 | 270 | 60 |
| specific_change: one specific date replaced by another | 1,274 | 205 | 60 |
| container: the date of a subtitle or chapter | 766 | 45 | 60 |
| other: the proposed date matches no clause | 72 | 11 | 60 |
| newly accepted, special (before promulgation 8, conditional 4) | 12 | | 12 |

- **Draw:** 60 per stratum, at most one record per instrument while
  instruments last, so distinct instruments are maximised: 372 records from
  **260 instruments**. All 12 special newly accepted records are included.
- **Blindness:**
  - *Commencement:* six auditors, 62 cases each, got only the instrument,
    its text file, the promulgation date and the carrier's address. They did
    not see the proposed date, the corrected date or the mechanism. They
    answered with a date, an event, a split or unclear.
  - *Fields:* a second pass by six fresh auditors, given the same packets,
    listed every amendment the carrier makes (operation, target, old text,
    first and last words of the new text). They followed
    `eval/a2c-audit/fields/INSTRUCTIONS.md` and never saw the record.
- **Scoring:**
  - `tools/correction_audit.py` scores the commencement answers and
    `tools/field_audit.py` scores the fields.
  - The field scorer normalises notation only: annex and subtitle forms,
    issuer case and accents, and a quotation over several units, whose new
    text runs from the first unit's head to the last unit's tail.
  - Every remaining mismatch was adjudicated against the text by hand. Ten
    were notation, with the record right: a range inside an unexpanded range
    (cor-019); unit labels left out of the auditor's text (cor-254,
    cor-258); a record naming both the new subtitle and the new section
    (cor-147).
  - Intervals are Wilson 95%.
- **Uncertainty:** the strata are sampled at equal size, so the overall 4.6%
  is unweighted. The weighted estimate above uses the stratum sizes. With
  60 per stratum, a stratum with no errors bounds its rate at 6.0%.

## Results on the step-2 build

| Stratum | n | Wrong date | Wrong other field | Incorrect record | Rate (95%) |
| --- | ---: | ---: | ---: | ---: | --- |
| to_general | 60 | 4 | 1 | 5 | 8.3% (3.6–18.1) |
| to_specific | 60 | 1 | 0 | 1 | 1.7% (0.3–8.9) |
| unresolved (newly accepted) | 60 | 1 | 2 | 3 | 5.0% (1.7–13.7) |
| specific_change | 60 | 0 | 3 | 3 | 5.0% (1.7–13.7) |
| container | 60 | 1 | 1 | 2 | 3.3% (0.9–11.4) |
| other | 60 | 0 | 2 | 2 | 3.3% (0.9–11.4) |
| newly accepted, special | 12 | 1 | 0 | 1 | 8.3% (1.5–35.4) |
| **all** | **372** | **8** | **9** | **17** | **4.6% (2.9–7.2)** |

Field-level, on 372 (errors per field, before adjudicating notation):

| Field | Wrong |
| --- | ---: |
| operation | 5 |
| target | 7 |
| old text | 1 |
| new text | 6 |
| commencement | 8 |

After adjudication: 3 operation errors, 3 target errors, 3 scope or text
errors and 8 date errors, each counted once per record.

**The newly accepted population** (unresolved plus special, 72 records) has
4 incorrect, 5.6% (2.2–13.4):
- cor-049: a split commencement;
- cor-368: an event read as a date;
- cor-196: a change before commencement read as a replacement;
- cor-203: an insertion read as a repeal.

## The 17 faults and what was done

Every record is in `test/regress/a2c-audit-negatives.json`. `tools/fixture_check.py --forbid`
fails if any of them is accepted, unless it is a date case accepted with the
audited date.

| Case | Fault | Guard | Now |
| --- | --- | --- | --- |
| cor-059 | reversed quotation marks hid subtitle heading 4; dated by subtitle 3 | subtitle and chapter headings must follow in sequence around the carrier, or the placement is unknown | refused |
| cor-194 | the extracted file also holds the next act (TV/2015/129) | a second instrument heading after a signature: every date unconfirmed (item E) | refused |
| cor-126 | the list goes on after "…-sal megállapított Eht. 149/A. § (2)–(11)" | a partial-dating phrase followed by more units: unreadable | refused |
| cor-179 | the units listed after "…-sal megállapított …" in clause (2) were taken for the amended act's, so § 149 (2) fell to the general date | as cor-126: the clause is unreadable | refused |
| cor-181 | "15. § c)–i)" names points without their paragraph | a selector that skips a level the carrier has: unread | refused |
| cor-317 | an exception inside one item of a specific clause | unreadable | refused |
| cor-049 | split commencement of § 60 ("a 60. §-nak … megállapító rendelkezése") | a partial dating applies to the last unit named before the phrase, the others keep the clause's date | refused (partial) |
| cor-368 | "2008. június 23-i határozat … közleményében meghatározott napot követő napon" | "-i" (an adjective) is not a commencement; the clause reads as an event | refused |
| cor-196 | 26 points sharing "… szöveggel lép hatályba": a change before commencement | such a section dates no record but a pre-commencement one | refused |
| cor-203 | "9.§" without its space; the carrier ran into the commencement section | a carrier that contains the instrument's own commencement: unconfirmed | refused |
| cor-306 | "2. § (1) bekezdés 36g. pontjában" cut to § 2 (1) | C5: a designator after the verifier's chain, before the instruction words: address unread | refused |
| cor-264 | "1. számú melléklet „A változat” rész F. pont III/1. sor" cut to the annex | the same | refused |
| cor-106 | only the second sentence of (4) repealed | refused by the C5 guard ("mondata") | refused |
| cor-066 | a provision amending nothing read as CANCEL_COMMENCEMENT | operation (C4), step 4 | **accepted** |
| cor-287 | point a) given point e)'s texts | the pairing of locations and quotations (item Q), step 4 | **accepted** |
| cor-290 | `a„honvéd”` with no space before the mark: REPEAL_TEXT read as REPEAL | quotation (item Q), step 4 | **accepted** |
| cor-265 | a stray closing mark cut "pontjában" from the new text | quotation (item Q), step 4 | **accepted** |

Each guard has a control in `test/test_verify.c`, and each refusal has a
mutant in `tools/verify_mutants.py` (61 of 61 rejected).

**A guard that over-reached, found on the corpus.** The first version of the
level guard (cor-181) also compared a bare point selector ("A 2. pont",
which names no section) with every carrier's section. That refused nearly
every record of several omnibus acts: 648 in TV/2016/125, 533 in TV/2018/41.
It now applies only to selectors anchored at a section. A control and a
mutant cover it. One mutant,
reading an exception embedded in a list, is equivalent: the level guard
refuses the same records. It is recorded and not counted.

## Measures on the guarded build

**Audit sample re-scored** (not independent):
- 348 accepted, with 0 wrong dates. 4 of them are wrong in another field
  (the table's four).
- 2 refused correctly (the event and the split).
- 22 refused where the auditors found a definite date. This is the coverage
  cost.

**Labelled sets**, frozen measure, against A2b's output:

| Set | Incorrect accepted, A2b → step 2 → 2b | Exact, A2b → step 2 → 2b | Corrections | Introduced |
| --- | --- | --- | --- | ---: |
| A2b reserve | 47 → 16 → **15** | 232 → 243 → 243 | 22, all correct | 0 |
| challenge | 37 → 32 → **29** | 315 → 316 → 308 | 1, correct | 0 |
| A2 reserve | 0 → 0 → 0 | 55 → 55 → 55 | 0 | 0 |

Held-out critical errors prevented: 32 of 45 (step 2: 31). Partial set:
organic wrong 1 (pc-24-a, a labelling convention; see the step-2 receipt's
corrections), synthetic 0.

**Corpus.** `tools/corpus_run.py`, 42,238 index rows and 377,898 records:

| | A2b | Step 2 | Step 2b |
| --- | ---: | ---: | ---: |
| accepted | 323,123 | 306,073 | **300,748** |
| of which accepted after correction | | 17,179 | 16,367 |
| newly refused against A2b | | 20,096 | 25,164 |
| newly accepted against A2b | | 3,046 | 2,789 |

Step 2b against step 2: **5,326 newly refused** (in 975 instruments) and 1
newly accepted.
- **Time, 3,733:** unreadable clauses, mostly in a few instruments. The top
  ones are TV/2011/176 (383, the list after a partial phrase), TV/2010/130
  (281) and TV/2012/217 (275, an embedded exception).
- **Address, 1,464:** the C5 designation guard.
- **Change before commencement, 257.**
- **Before promulgation, 1.**

**The address refusals, audited.** One record from each of 25 instruments,
seeded, read against the text:
- **About 12 were plainly wrong.** Most are letter-suffixed point labels the
  chain does not read ("3. § 48a. pontja helyébe a következő rendelkezés
  lép" accepted as a re-enactment of the whole § 3; likewise "2. § 5a.",
  "2. § (1) bekezdés 7a.", "4. § (2) bekezdés 49a."). Others are sentence
  designations ("2. § (1) bekezdés második mondata" accepted as the repeal
  of the whole paragraph).
- **About 11 named a coarser unit** than the text designates: an annex for a
  point or row of it, or a paragraph for its second sentence. A text
  replacement in a coarser unit often has the right effect, but the target
  is not the one designated.
- **2 were false refusals:** a nested quotation
  („e rendelet 1. mellékletének „B” része”), and one the sample does not
  explain.
- So the guard removes a class of wrong acceptance that A2b and step 2 both
  had and no earlier audit sampled. Reading suffixed point labels in the
  chain grammar would recover the right ones (step 4, item Q, or C5
  follow-up).

The 17 negative fixtures on this run: 13 refused, 4 wrongly accepted
(cor-066, cor-265, cor-287, cor-290). The step-4 quotation fixtures: 5 of 16
are already accepted.

## CI

| Commit | Run | Result |
| --- | --- | --- |
| 3333d83 step 2 | 49516776789 | **failure**: GCC hosts and both Windows jobs (GCC 14 `-Wsign-compare` and `-Wformat-truncation` in `clauses.c`); macOS and formal **cancelled** |
| 69e143e follow-up | 49517995352 | **failure**: the same GCC errors on ubuntu gcc, ubuntu-arm gcc and Windows gcc; clang hosts, macOS, sanitizers, TSan, lint and **formal passed** |

The GCC errors were not caught locally because the Mac builds with clang.
They are fixed in this commit, and the whole tree now builds and passes
`make check` under Homebrew GCC 14 with CI's flags. That run is now part of
the local pre-push checks. **Step 2 is not qualified:** CI on 69e143e is red.
This commit's CI result is reported when it completes. The cancelled formal
run on 3333d83 is discharged by the green formal job on 69e143e, which
covers the same formal sources.

## What remains

- **An independent re-audit.** The guards were built from this sample. The
  next audit draws a fresh seeded sample from the guarded build's
  corrections, excluding these 260 instruments.
- **The four accepted field errors** belong to step 4 (items Q and C4).
  They are refused there or the step fails `--forbid`.
- **Field errors are not specific to corrections.** These are parser faults
  that the verifier did not catch. Records accepted as proposed share them,
  and this audit did not sample those. Step 4's audit covers both outcomes.
