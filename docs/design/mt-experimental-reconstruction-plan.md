# Experimental reconstruction of the Mt.: proposed plan

Status: **proposal, for review.** Nothing here is implemented. A3 implementation, the A2c
qualification freeze, the fresh reserve and A2c.2b remain on hold.

**The target.** The Labour Code: *2012. évi I. törvény a munka törvénykönyvéről*, key
`TV/2012/1`. It was promulgated in Magyar Közlöny 2012/2 and took effect on 1 July 2012.

**The milestone.** An experiment, not a product: reconstruct the Mt.'s text at chosen dates
from the Magyar Közlöny alone, and **name every provision whose text the system cannot
vouch for**.

Success means a measured share of the Mt. reconstructed correctly, with every remaining
uncertainty listed. It is not a claim of complete historical reconstruction.

## 1. Where the Mt. stands in the frozen run (66fd684)

**Records.** 341 records target the Mt., from 44 amending instruments.

| Level | Records |
| --- | ---: |
| Application-qualified | 248, from 33 instruments |
| Identity-verified, held | 83 |
| Refused | 10 |

**Application-qualified operations.**

| Operation | Records |
| --- | ---: |
| REENACT | 146 |
| REPLACE_TEXT | 43 |
| INSERT | 39 |
| REPEAL | 16 |
| REPEAL_TEXT | 4 |

**By year.** Amending records are concentrated in 2012–2013 (127) and 2022 (81).

**The account.** No uncovered-formula line names the Mt. That is **not** evidence of
completeness. The independent audit found instructions that leave no trace: about 7% of
instructions overall and 11% in untouched instruments. They come mostly from annexes and
tables, which the Mt. has few of, but also from ordinary provisions (94 of the 605). The
pipeline's 44 instruments are a lower bound on the Mt.'s amendment history.

## 2. What the audit implies for the Mt.

| Audit finding | Consequence for the Mt. |
| --- | --- |
| A scope qualifier distributed over every listed location (10 of 13 wrong applied records at instrument level; 5 of 19 at record level) | Common in omnibus labour acts ("…§ (2) bekezdésében és … nyitó szövegrészében"). **Fix and re-qualify before the experiment** |
| Superscripts in payloads | Rare in the Mt.; a guard is enough |
| Silent instructions | A reconstruction that trusts the pipeline's instrument list would miss amendments. **The Mt.'s amendment ledger must be built independently of the pipeline** |
| Inventory faithfulness 75.8% | The inventory cannot certify completeness. The independent ledger does that |
| Holds are 61% collateral | Many held Mt. records are probably right. They become "uncertain", not "absent", until reviewed |

## 3. The plan

### Phase 0: prerequisites (engineering, needs approval)

- Fix the scope-qualifier distribution, and re-run the affected qualification checks.
- Guard superscript and subscript joins: hold, do not guess.
- Make instruction-level misses visible: any amendment formula in an instrument the
  inventory did not account for becomes an uncovered line naming its target where the clause
  allows.

**Phase 0 changes the qualification, so it reopens A2c work that is on hold.** It needs your
decision whether this happens before the experiment, or the experiment runs on 66fd684 and
records these as known failure modes.

### Phase 1: an independent Mt. amendment ledger (ground truth for discovery)

**1. A citation index over the whole MK corpus we hold.** It lists every instrument that
names the Mt. in any form:
- the full title;
- "Mt." under a local definition;
- "a munka törvénykönyvéről szóló törvény";
- second-order references.

The index is built with plain text search over the views. It does not use the pipeline's
records, and it uses no external source: NJT, the Parliament Library, Hungaricana and Arcanum
stay excluded.

**2. Source-first enumeration.** For each candidate instrument, blind readers enumerate every
instruction that acts on the Mt. They use the audit's instrument protocol and record the
operation, the target unit, the commencement and the carrier. Reading every page is
required, and very long instruments are split by line range.

The ledger also includes:
- Constitutional Court annulments (`H/…/AB`) of Mt. provisions;
- commencement changes;
- pre-commencement amendments made before 1 July 2012.

**3. Reconciliation.** Every ledger instruction is set against the pipeline's records. It
must end in exactly one class:

| Class | Meaning |
| --- | --- |
| applied | an application-qualified record |
| held | a record exists but is not applied |
| unsupported | no record |
| not an amendment of the Mt. | — |

Any ledger instruction the pipeline never saw is reported. That is the discovery measure for
a single act, with no sampling.

### Phase 2: the reconstruction (experimental, off the A3 path)

**1. Base text.** The promulgated text, parsed into its unit tree: parts, chapters, §,
paragraphs, points and subpoints.

**2. Application.** The applied records are applied in commencement order, with the existing
exactly-once rule for text operations.

**3. A unit becomes uncertain at a date when:**
- a held or unsupported ledger instruction acts on it;
- an applied edit fails its exactly-once condition;
- an annulment or commencement change cannot be placed;
- a dependency is uncertain: for example, a renumbering upstream of an edit.

Each uncertainty names its instruction and its reason. Nothing is silently skipped.

**4. Output.** The output covers every unit, in one of two states:
- the text at a date, with its provenance chain (base, then each applied record);
- marked uncertain, with the list of open instructions.

**5. Dates.**
- the day the Mt. took effect;
- each date on which an amendment took effect;
- a final date (2026-12-31).

### Phase 3: measurement

**1. Coverage.** The share of Mt. units, by count and by text length, that are *determined*
(not uncertain) at each date.

**2. Correctness of determined units.**
- **Sample.** Stratified over three strata:
  - units never amended;
  - units amended once;
  - units amended several times.
- **Reading.** Blind readers follow the amendment chain by hand from the ledger and the PDFs,
  without the pipeline's text, and state the unit's text at the date.
- **Comparison.** Character for character.

**3. Primary risk measure.** *Wrong but not flagged*: determined units whose text is wrong.
The pre-registration gives the decision rules for this measure.

**4. Uncertainty precision.** For a sample of uncertain units: how often the text the system
would have produced was in fact right. Too much caution costs coverage.

### Proposed success criteria (to pre-register before Phase 2 runs)

- **Coverage:** ≥ 95% of units determined at the final date.
- **Correctness:** wrong-but-not-flagged ≤ 1% of determined units, upper 95% bound ≤ 2%.
- **Visibility:** every ledger instruction is accounted for, and every uncertain unit is
  listed with its instruction and reason.

These criteria match "reconstructs 95% of the Mt. and identifies every remaining uncertain
provision". Missing them is a finding, not a reason to relax them.

## 4. Scale and order of work

**Scale.**

| Phase | Work |
| --- | --- |
| Phase 1 | A full-text index, run once; then source-first reading of the candidate instruments. Expect 100–250 instruments, from the size of the Mt.'s amendment history. Each costs about one audit instrument packet |
| Phase 2 | Deterministic code; no agents |
| Phase 3 | About 300 unit-date samples read by hand, plus an uncertainty sample |

**Order.** Phase 1 can start now. It reads only sources we hold and changes no code. Phases 0
and 2 need your decision.

**Recommendation.** Run Phase 1 first. The ledger is useful whatever the decision on
Phase 0, and its reconciliation tells us how much of the Mt.'s history the pipeline actually
sees before any reconstruction code is written.
