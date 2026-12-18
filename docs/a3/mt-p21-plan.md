# A3 Phase 2.1: corrective plan and evaluation protocol

Authorised 2026-12-18. Phase 2 is an accepted experimental result. Its registered outputs,
ledger v2, metrics, post-hoc variants and deviations stay unchanged.

## 1. Branches

All branches start from f5254f8, the Phase 2 report head, unless noted.

| # | Correction | Branch | Lean | State |
| --- | --- | --- | --- | --- |
| 0 | Ledger v3 by independent adjudication; evaluation correction receipt | `fix/a3-p21-ledger` (0d715db) | – | done |
| 1 | Opening and closing words ownership; uncertainty to every possible owner | `fix/a3-p21-ownership` | model first | in progress |
| 2 | Structural labels vs cross-references in payloads; refuse ambiguity | `fix/a3-p21-payload` | if the refusal semantics change | in progress |
| 3 | Subtitle headings vs contained sections; refuse unsupported compounds | `fix/a3-p21-payload` | as 2 | in progress |
| 4 | Base-text fidelity, with source-preserving evidence and independent controls | `fix/a3-p21-base` | – | in progress |
| 5 | Mode C: recover printed labels from the views | `fix/a3-p21-modec` (from 0d715db) | – | in progress |
| 6 | Instruction-level atomicity, only with demonstrated independence | `fix/a3-p21-modec` | – | in progress |
| 7 | Typed uncertainty (E, C, S, T, K) | `fix/a3-p21-design`, then an implementation branch | model first | design: [mt-p21-typed-uncertainty.md](../design/mt-p21-typed-uncertainty.md) |

**What each engine branch carries:**
- formal properties, with non-vacuity witnesses;
- C mutants, each rejected by a named check;
- a corpus differential receipt, in `docs/validation/a3-p21-*`.

## 2. Evaluation protocol

**Development truth.** The Phase 2 readers' adjudicated answers, 625 readings, are now
**development data**.
- Every correction has been designed after their findings were known.
- Results on them are **development results**, not qualification evidence.
- The development agents do not read the answers. Only the evaluation step does.

**Runs.** Each correction is evaluated:
- **independently:** frozen A, B and C, each plus that one correction;
- **cumulatively:** all corrections merged in the order 0, 4, 1, 2, 3, 5, 6, 7.

The automatic modes (A, B) and the ledger-assisted mode (C) stay separate.
- Corrections 5 and 6 are mode C only.
- The ledger never enters A or B.

**Measures,** for every run against its own baseline (frozen A, B or C):

| Measure | Definition |
| --- | --- |
| Errors repaired | an unflagged incorrect item that becomes correct |
| Errors converted to uncertainty | an unflagged incorrect item that becomes uncertain |
| New errors | a correct or uncertain item that becomes unflagged incorrect |
| Collateral holds | a correct item that becomes uncertain |
| Newly determined | an uncertain item that becomes determined, split into correct and incorrect |
| Registered measures | all §7 measures of the Phase 2 pre-registration, with the same thresholds, on ledger v2 (the registered reference) and on ledger v3, reported separately |

**Defect counting.** Recurring instances of one defect across dates are reported both as
unit-dates and as independent instances (ledger v3 receipt, §5).

**Snapshot dates.**
- **Added:** the corpus cutoff, 2026-12-12, the latest instrument in the corpus (issue 2026/194).
- **2026-12-31** is labelled a **prospective reconstruction** from the publications available
  on 2026-12-18.

**Thresholds,** unchanged:
- unflagged incorrect ≤ 1%, with the upper 95% bound ≤ 2%;
- final-date determination ≥ 95%;
- silent omissions 0.

**Development targets:**
- < 1% unflagged errors at ≥ 80% determination of changed provisions;
- then ≥ 95% determination at the same accuracy.

Soundness comes first.

## 3. After development

When the corrections are complete and evaluated, propose a **fresh blind evaluation** on
provision histories not examined in Phase 2:
- units and dates outside the Phase 2 U, T, F and P samples;
- drawn by a new pre-registered seed;
- read by new readers.

Its design is pre-registered before any run. No reserve, qualification freeze, merge or
publication is implied.
