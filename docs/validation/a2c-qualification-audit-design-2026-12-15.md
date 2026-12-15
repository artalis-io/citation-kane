# A2c comprehensive qualification audit: design and sampling manifest, 2026-12-15

Pre-registered before adjudication. The implementation under audit is frozen at
**decbefe** (step 4). No fix is made until the first results are preserved.

## Findings established before the audit

**Do the remaining incorrect development records reach application?** Labelled
sets, joined to the qualified corpus run (`tools/qualification_metrics.py`):

| Set | Level | Accepted | Incorrect | Precision |
| --- | --- | ---: | --- | ---: |
| A2b reserve | qualified_for_application | 250 | 1 major | 0.996 |
| | identity_verified | 11 | 1 major | 0.909 |
| | structurally_verified | 4 | 0 | 1.0 |
| challenge | qualified_for_application | 260 | 16 critical, 2 major | 0.931 |
| | identity_verified | 123 | 2 critical, 2 major | 0.968 |
| A2 reserve | qualified_for_application | 50 | 0 | 1.0 |
| | identity_verified | 6 | 0 | 1.0 |

**Reconstruction-critical defects** are incorrect records that reach
`qualified_for_application`:
- **A2b reserve, res-0263-b.** A re-enactment of R/1998/NM/15 § 126/A whose new
  wording begins with the subtitle heading ("A gyermek személyes
  szabadságának korlátozása …") printed before "126/A. § (1)". Applying it
  would write the heading into the section.
- **res-0199-a** (an extraction defect) stops at `identity_verified`, held by
  its target-commencement precondition.
- **Challenge, 18 records:**
  - 11 wrong only in support: the gold judges the change not representable (a
    title, table or division scope, or a policy refusal), and the pipeline
    accepted it;
  - 7 with content errors: targets, operation, new text, or a division
    (`within`).

These are recorded and not fixed until the audit's first results are
preserved.

**Overlapping preconditions.** 9,523 records are blocked at
`identity_verified`, carrying 9,694 reasons. 171 records carry two: 170 a
target's commencement with a second-order amendment, and 1 a target's
commencement with an incomplete group. The single reasons are: incomplete
group 7,573, target commencement 1,766, second order 13.

## Populations and strata

`tools/qualification_audit_sample.py`, seed 20261216, from the qualified run
(`run-step4c`) against step 3 (`run-step3d`).

**Excluded:** 1,007 instruments used for guard development:
- every earlier audit sample;
- every labelled set;
- every regression fixture.

| Stratum | Records | Design |
| --- | ---: | --- |
| estimate | 1,000 | The independent estimate of complete transformation correctness. `qualified_for_application` records outside the excluded instruments: 191,745 records in 12,348 instruments. PPS systematic sampling of instruments (size = their qualified records), then uniform within each. The design is self-weighting: inclusion probability n/N per record, recorded. |
| corrected_dates | 300 | one per instrument, accepted after a date correction |
| rebound | 200 | one per instrument, the instrument rebound |
| newly_accepted | 216 | all records refused at step 3 and accepted now, including the 42 carrier corrections |
| carrier_other | 4 | all other carrier corrections |
| groups | 181 | every record of 150 incomplete groups (one group per instrument) |
| collateral | 200 | one per instrument, accepted at step 3 and refused now |

- **Totals:** 2,100 records from 1,585 instruments; a record may belong to
  several strata.
- **Separation:** the targeted strata exclude the development instruments
  where they can. They are reported apart and never pooled into the estimate.
- **The manifest:** `eval/a2c-audit/qualification/manifest.json` (data
  directory) holds every record's identities, its strata, its inclusion
  probability and the step-3 record. Its SHA-256 is
  `fdd7a34a95f7d74f76b01f940044682bca2107a157c4fc305d821f4f5e31dd16`.

## Blindness and adjudication

Packets give only:
- the instrument's text file and promulgation date;
- the carrier's line and opening words.

They never give the candidate's address, target, texts or time. Auditors derive
everything the provision does from the source before they see any candidate
output (`eval/a2c-audit/qualification/INSTRUCTIONS.md`). Auditors work in batches
of 60, one batch each, with no access to other batches or to the repository's
programs.

## Scoring, fixed in advance

**Field level.** The record is matched to the best-fitting auditor edit. Each of
these fields is scored separately:
- carrier;
- instrument (the target's key);
- target address, including scope;
- operation;
- old text;
- new text (head and tail);
- commencement.

**Complete record.** Every field right.

**Group completeness.** For the groups stratum, the auditor's edits for the
instruction are compared with the group's records: missing records, extra
records, and whether the record set is exactly right.

**Collateral.** A refused record whose step-3 version matches the auditor in
every field is collateral. Otherwise its refusal prevented an error.

**Destructive scope and preconditions.**
- **Scope:** an auditor `scope` finer than the record's target is a scope error.
- **Time:** an auditor date of `target_commencement` or `event` on a record
  qualified for application is a precondition error.

**The estimate:**
- the weighted correctness (self-weighting: the plain proportion) with Wilson
  95% intervals;
- a cluster bootstrap by instrument (2,000 resamples), since a certainty unit
  may contribute more than one record;
- the instrument-level count of instruments with any error.

**The targeted strata:** their own proportions, intervals and
reconstruction-critical counts. A record qualified for application with any
wrong field is reconstruction-critical.

## Also in this phase (no change to the implementation)

- **The 19 missing index keys:** each investigated and classified as outside
  the supported interval, expected but missing, ambiguous, or known and unique.
- **Incomplete groups:** classified by cause, as missing parser output,
  unsupported designations, segmentation, safety refusals, group boundaries,
  or genuine ambiguity.
- **The long designation-list cases** (R/2001/FVM/7 and the like):
  adjudicated.
- **Pre-November-2011 targets:** how they appear in the qualification totals
  (`OUTSIDE`, identified by designation).

## Amendments (disclosed; made before any adjudication)

1. **Operation vocabulary.** The first instructions listed the operations
   without defining them. Batches 01–12 were issued under those, and their
   auditors wrote a whole-unit replacement ("… helyébe a következő rendelkezés
   lép") as `REPLACE` (46 edits), or as `REPLACE_TEXT` with no old text (24
   edits). The 914 `REPLACE_TEXT` edits carrying old text are text
   replacements.
   - **Scoring:** both of these forms count as `REENACT`.
   - **Instructions:** from batch 13 on, they define each operation.

   Nothing else in the scoring changed.
