# A2c step 4: quotation accounting, operation consistency, destructive scope, and identity qualification, 2026-12-15

Step 4 started after CI on d443ad1 was fully green (step 3). The step-3 receipt
commit a3f544c is green as well.

## What was built

**Identity as a library-level qualification contract.** Design:
`docs/design/a2c-qualification.md`. Code: `src/qualify`, `src/core/sha256.c`.
- **Levels:** `refused`, `structurally_verified`, `identity_verified`,
  `qualified_for_application`. One function decides them,
  `cik_q_qualify`.
- **Identities:**
  - *source occurrence:* the text's SHA-256 and the carrier's span;
  - *amendment group:* the occurrence and its instruction;
  - *amendment record:* the group, the record's member position and the
    record digest, a SHA-256 over every field acceptance decided on.

  Siblings share the occurrence and the group, never the record.
- **Witnesses** are bound to the text digest, the span, group and member, the
  instrument key, the index digest, each target's key and status, and the
  record digest. A reused, mismatched or stale witness qualifies nothing.
- **Identity is kept apart from application.** These preconditions withhold
  `qualified_for_application`:
  - a target's commencement;
  - a second-order amendment;
  - a division the grammar cannot hold;
  - no calendar time;
  - an incomplete amendment group (below).
- **The witness provider** (`tools/identity_witness.py`) lists its trusted
  responsibilities, and the design document states the Hull integration.
  The index's complete coverage starts in November 2011: issues before that
  are sparse. Target keys before that coverage are `OUTSIDE` (identified by
  designation alone), and keys the index should hold but does not are
  `UNKNOWN`. There are 19 such keys, led by TV/2011/209.
- **The corpus pipeline is the reference integration.**
  `tools/corpus_run.py --witnesses` supersedes step 3's pipeline-only
  `--identity` gate.

**Quotations in three layers** (`src/verify/verify.c`, `cik_vf_prepare`).
- **Lexical.** Every mark with its position. Closing marks at depth 0 are
  recorded as orphans.
- **Structural recovery.** Every recovery is recorded as [the quotation's
  opening, the recovery point], and the source bytes are never changed. The
  rules:
  - **Resyncs (from step 1):** the own next section, list item or paragraph,
    by sequence.
  - **Instruction line:** the own next paragraph or section on a line that is
    itself an own instruction.
  - **Inline quotation:** an inline quotation, a text operand opened
    mid-line, never swallows the own next paragraph, item or section.
  - **Orphan at a line's end** before an own unit's line, either:
    - a block quotation closed too early on an inner mark, extended to that
      orphan when no own instruction lies between; or
    - a missing opening mark: the quotation runs from the last own
      instruction's ":".
- **Semantic consequence.**
  - The operation whose quotation never closed is unread, so it is refused.
  - A recovery followed by an orphan before the next own section is doubtful,
    and everything in its region is unread.

**Operation consistency.** A fifth verifier check, VF_OPERATION, gates the
kernel's carrier confirmation. The C is split in two: fact extraction in
`check_operation`, and the pure decision `cik_vf_op_decide` in
`src/verify/opdecide.c`. The decision covers:
- a quoted deletion payload in the target's item is no unit repeal (a
  quotation naming a unit, "„…” alcím címe", is no payload);
- a text operation's old text belongs to its designation's own chain of pairs,
  and its new text to that pair;
- the verb decides insertion against re-enactment;
- no target is read from quoted text;
- a stray closing mark leaves the operation unread;
- only a court annuls.

**Carrier correction.** The verifier builds the carrier's address from its own
unit lines (`cik_vf_carrier_of`). When it differs from the proposal's, the
record is rebound and passes every check and the whole kernel again
(`AM_CORR_CARRIER`, keeping `proposed_carrier`).

**Operation-specific completeness.** A group is incomplete when a sibling was
refused, or when a unit the instruction designates is the target of no record
(`cik_amend_complete_groups`). Its records keep `Q_PRE_GROUP` and are never
applied in part.

## Formal

`formal/destructive`, for every combination of facts:

| Theorem | Statement |
| --- | --- |
| `contained` | AffectedScope ⊆ AuthorisedScope |
| `repeal_exact` | equality for a repeal: no quoted payload, the whole unit |
| `text_paired` | text operations use their designation's own pair |
| `insert_verb`, `reenact_verb` | the verb decides the operation |
| `no_quoted_target` | no target read from quoted text |
| `annul_court` | only a court annuls |
| `stray_unread` | a stray closing mark leaves it unread |

- **Witnesses:** one per prohibited reading.
- **Correspondence with the C:** all 2,816 fact combinations exported by the
  driver, checked by `decide` with no axioms.
- **C mutants:** 4, each rejected.
- **Assumption:** the facts are read correctly. Their extraction is checked by
  110 verifier mutants and the controls, not proved.
- **Scope cases:** a sentence read as a paragraph, and a point read as a
  section, are `formal/scope`'s (`no_broadening`, `inexact_never_confirms`).
- **The other areas** were re-run on the changed header and still pass:
  scope, commence, accept and civil.

## Fixtures

**The 16 positive quotation fixtures from step 1.** Read against the source,
five are not correct as recorded.

| Fixture as recorded | What the source says | Now |
| --- | --- | --- |
| R/2013/VM/45 § 21 (6) e), f) | The carrier is § 1 (3) e), f): the parser took the "(6)" of R1.'s quoted § 21. | accepted after carrier correction |
| R/2011/NGM/44 § 8 (7) b) | The carrier is § 8 (10) b): "(8 )" is printed with a space. | accepted after carrier correction |
| TV/2016/121 § 73 (4) b) | The proposed date is wrong: § 74 (2) names it for 2017-05-01, and the instrument has an unreadable commencement sentence. | moved to the negative fixtures (q-121), refused |
| TV/2011/179 § 223 h) | It is § 224 (1) h) of TV/2010/185: the parser missed "224.§". | Rebound correctly, but blocked by the kept instrument-wide refusal of an unreadable commencement sentence. Moved to `test/regress/a2c2b-positive.json`, the A2c.2b gate. |

- **Positive:** 14 of 14 accepted (11 as recorded, 3 after carrier
  correction).
- **Negative:** 23 of 23 refused. These include the four step-4 gates
  (cor-265, cor-287, cor-290, bind-130), cor-066 (a permanent regression),
  the bind-057 repeal, and q-121.
- **Identity:** `test/regress/step4-identity.json`, checked with
  `tools/identity_fixtures.py`:
  - **sn-033 (chained):** both levels kept, the immediate target R1. § 57 and
    the ultimate provision R. § 218 (3); never `qualified_for_application`.
  - **sn-122/sn-144 (one-to-many):** one occurrence and group, distinct
    members and record digests.

**Adversarial controls** (`test/test_verify.c`, `test_step4` and `test_c2`):
- a quoted deletion payload, including the no-space `a„honvéd”`;
- one designation with two pairs, against another designation's pair;
- re-enactment against insertion;
- an embedded or historical amendment inside new wording;
- nested quotations;
- a stray closing mark;
- annulments;
- each recovery rule on a control only it can recover;
- a doubtful recovery;
- the carrier's own address;
- a short name re-declared inside a quoted insertion;
- a subtitle named by a quotation.

`test/test_qualify.c` covers:
- the SHA-256 FIPS vectors;
- identities, including twins alike in every field but their member;
- every witness rejection;
- the preconditions, including the incomplete group.

`test/test_amend.c` covers:
- a complete three-point group;
- a refused sibling;
- a designated unit left uncovered.

**Mutation suites:**

| Suite | Rejected |
| --- | ---: |
| `tools/verify_mutants.py` | 110 / 110 |
| `tools/amend_mutants.py` | 41 / 41, plus 4 / 4 overflow mutants |
| `tools/accept_mutants.py` | 52 / 52 |
| `tools/qualify_mutants.py` (new) | 21 / 21 |

## Results

**Labelled sets.** Frozen measure, against A2b's output:

| Set | Incorrect accepted, A2b → step 3 → **4** | Exact, A2b → 3 → **4** | After correction | Introduced |
| --- | --- | --- | --- | ---: |
| A2b reserve | 47 → 4 → **2** | 232 → 253 → **253** | 33, all correct | 0 |
| challenge | 37 → 22 → **22** | 315 → 323 → **322** | 8, all correct | 0 |
| A2 reserve | 0 → 0 → 0 | 55 → 55 → 55 | 0 | 0 |

- **Held-out critical errors:** 45 of 45 prevented. The last was a ministerial
  decree's "megsemmisíti" (it destroys documents) read as an annulment.
- **Remaining, both major:** res-0263-b (a new-text quotation) and res-0199-a
  (extraction).

**Corpus.** Two-pass run (`tools/corpus_run.py`, then `tools/identity_witness.py`, then
`corpus_run --witnesses`); 42,238 index rows; 377,898 records.

| | A2b | Step 3 | **Step 4** |
| --- | ---: | ---: | ---: |
| accepted | 323,123 | 301,139 | **299,321** |
| qualified_for_application | | | 288,836 |
| identity_verified (a precondition open) | | | 9,523 |
| structurally_verified (no valid witness) | | | 962 |

**Against step 3,** by record position: 299,105 accepted in both, 2,034 newly
refused, 216 newly accepted (42 of them after carrier correction).
301,139 − 2,034 + 216 = 299,321.

**The 2,034 newly refused** carry these reasons. A record may carry more than
one, so they sum to more than the records:

| Reason | Records |
| --- | ---: |
| operation | 1,594 |
| carrier (quotation boundary uncertain) | 532 |
| time | 180 |
| instrument | 1 |

A sample of 12 operation refusals, one per instrument, read against the
source:
- **8 were wrong records:**
  - a quoted word's deletion read as a unit repeal;
  - another designation's pair given to a point;
  - a re-enactment read as an insertion;
  - a subtitle title's repeal read as a section's repeal;
  - a target read from quoted text.
- **1 was conservative:** a stray closing mark.
- **1 was a false refusal,** now fixed (a quotation naming a subtitle).
- **2 are open:** long designation lists; see Remaining.

**The 9,523 identity-verified records waiting on a precondition:**

| Precondition | Records |
| --- | ---: |
| an incomplete group | 7,574 |
| a target's commencement | 1,937 |
| a second-order amendment | 183 |

**The 962 structurally verified records** have a target key that the index
should hold and does not (`UNKNOWN`; 19 keys, led by TV/2011/209). They wait
for the index.

**Fixtures on this run:** negative 0 of 23 wrongly accepted; positive 14 of 14
accepted; identity 2 of 2.

## Remaining

- **Records accepted after carrier correction need a blind audit**, as part of
  the comprehensive audit.
- **Refusals in long designation lists.** In R/2001/FVM/7 § 36/G (2), one
  REPLACE_TEXT record's old text lies after a long annex list. The pair-chain
  rule stops at the designations, so whether the refusal is collateral is
  open. Records in such lists form their own stratum in the audit.
- **The comprehensive independent audit is next.** It covers:
  - confirmed bindings and rebound bindings;
  - corrected dates and corrected carriers;
  - records accepted as proposed;
  - newly accepted records;
  - collateral refusals.

  It excludes the instruments used to develop the guards.
