# A3 Phase 2.3: pre-implementation comparisons

Engine states only (no reader truth). Script and output:
`eval/a3/p23/pre/popcompare.{py,json}`; it replicates the registered scorer's final-date
population rule per unit (ledger v2 "changed", 2026-12-31) and reproduces every registered
figure exactly.

Runs: Phase 2 frozen (`p21/runs/baseline-{A,C}`), Phase 2.1 cumulative (`p21/runs/int-all-{A,C}`),
Phase 2.2 final (`p22/runs-final/p22int-{A,C}`).

## 1. Registered per-run populations (each run's own population)

| Changed provisions | Phase 2 | Phase 2.1 | Phase 2.2 |
| --- | ---: | ---: | ---: |
| A | 49.9% (276/553) | 44.8% (251/560) | 60.4% (308/510) |
| C | 69.0% (372/539) | 60.3% (310/514) | 60.6% (311/513) |

The denominators differ because a unit determined dead (repealed, absent, never commenced) leaves
the population and a unit absent from a run's state is not counted.

## 2. Fixed populations

**(a) Live in all six runs** (present and not determined dead in every run):

| Population | Units | P2 A | P2 C | P2.1 A | P2.1 C | P2.2 A | P2.2 C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Changed | 492 | 48.8% | 68.5% | 43.7% | 62.6% | **62.6%** | **62.8%** |
| All | 1,460 | 82.7% | 89.4% | 79.3% | 85.7% | 85.8% | 85.8% |

**(b) Present in all runs and live in at least one** (determined dead counts as determined):

| Population | Units | P2 A | P2 C | P2.1 A | P2.1 C | P2.2 A | P2.2 C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Changed | 567 | 51.3% | 70.6% | 45.7% | 64.0% | 64.6% | 64.4% |
| All | 1,536 | 82.0% | 89.1% | 78.3% | 85.1% | 85.4% | 85.3% |

On both fixed populations the longitudinal picture matches the per-run one: A rises from Phase 2.1
to 2.2 by about 19 points, and C is flat from 2.1 to 2.2, below its Phase 2 level. Determination is
not correctness; Phase 2's higher C figure included the errors that Phase 2.1 removed.

## 3. Automatic vs ledger-assisted, provision by provision (changed, 2026-12-31)

States per provision as (A | C): det = determined live, undet = undetermined, dead = determined
dead, absent = not in the run's state.

| Pair | Phase 2 | Phase 2.1 | Phase 2.2 |
| --- | ---: | ---: | ---: |
| det \| det | 211 | 158 | **256** |
| undet \| undet | 93 | 137 | **140** |
| det \| undet | 64 | 59 | 52 |
| undet \| det | 161 | 152 | 55 |
| dead \| undet | 10 | 8 | 10 |
| undet \| dead | 22 | 19 | 6 |
| det \| dead | 1 | 34 | 0 |
| undet \| absent | 1 | 1 | 1 |

At Phase 2.2, **62 provisions are determined only in A and 61 only in C** (`P22_only_A`,
`P22_only_C` in the output). The 0.2-point aggregate gap hides 123 disagreements, about a quarter
of the changed population. The ledger's aggregate benefit has fallen to nothing, but the two modes
fail on different provisions, so the ledger still carries information that A lacks, and A has
recovered provisions that C's payload and ownership problems leave undetermined.

First attribution (blocker codes on the losing side): A's exclusive 62 are held (41) or uncertain
input (24) in C; C's exclusive 61 are held (58) or uncertain input (24) in A. Root causes are traced
in the dependency analysis ([mt-p23-dep.md](mt-p23-dep.md), workstream W5).

**Analytical union** (a provision determined by at least one mode; a ceiling, never automatic
coverage: C uses ledger evidence A does not have, and neither answer is trusted for being
determined):

| Population | Units | Both | A only | C only | Neither | Union |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Changed, live in A or C | 520 | 256 | 62 | 61 | 141 | 379 (72.9%) |
| Changed, live in all six runs | 492 | 256 | 52 | 53 | 131 | 361 (73.4%) |

## 4. Consequence for the plan

The bottleneck has shifted from discovering amendments to the semantics and evidence needed to
discharge uncertainty, but not uniformly: each mode resolves about 60 provisions the other cannot.
Phase 2.3 reports A and C on the same provision population, with the exclusive sets, for every
configuration.
