# A3 Phase 2.3 `order`: same-day ordering (P1, conditional)

Status: **experimental development result.** Dated 2026-12-21. Branch `fix/a3-p23-order` from
`feat/a3-p23` at 4f4f45f. No registered output, ledger, scorer, threshold or earlier run
directory is changed; no evaluation truth was opened; no ledger reaches modes A or B. Data:
`~/artalis.io/data/citation-kane/eval/a3/p23/order/` (§ 10). Hand inspection:
`inspected.jsonl` (4 deliberate lines, § 128 family and two corroborating carriers, plus 28
incidental lines for payload snippets shown in an event listing).

## 1. Question and answer

W5 (`mt-p23-dep.md`) found two provisions blocked only by same-day order (§ 128 and § 128 (3) on
2020-01-01: TV/2018/117 § 95 re-enacts § 128 with (1) and (2); TV/2019/126 § 83 supplements
§ 128 with (3), both in force 2020-01-01) and no other same-date pair in any sufficient set.

| | p22int | order (this branch) | W5 projection |
| --- | ---: | ---: | ---: |
| A changed, 2026-12-31 | 308/510 (60.4%) | **310/510 (60.8%)** | +2 |
| B | 308/510 | **310/510** | +2 |
| C | 311/513 (60.6%) | **313/513 (61.0%)** | +2 |

Registered and fixed denominators coincide (no unit entered or left the population). Recovered:
exactly W5's two (§ 128, § 128 (3)) in every mode; no newly undetermined unit, no changed
determined value, no newly exposed blocker (both recovered provisions are fully determined to
the cutoff; nothing later acts on § 128).

## 2. Design

### 2.1 What was wrong in principle

Before this branch the engine applied a block's instructions (one date and phase) in the order
key's order (promulgation, instrument rank by identifier, position, input index) and marked only
**pairs from different instruments** that did not commute on the state before the block. Three
consequences: the instrument's own provision order was trusted without authority (same-instrument
pairs were never checked); pairwise commutation on the pre-block state does not imply that every
order of three or more instructions agrees; and the soundness theorem quantified only over the
key order (`Completes` followed `b` as sorted), so instrument numbering and promulgation order
were an implicit tie-breaker of the semantics itself.

### 2.2 The new semantics (Lean first, then C)

- **Admissible orders** (`adm`): every permutation of the block's instructions that respects the
  precedences the events state (`aft`, the driver's evidence); when none respects them all
  (contradictory precedence), every permutation. Same-instrument instructions are included.
- **Applied order** (`canon`): repeatedly the first remaining instruction (key order) that
  follows no remaining one; if that is not admissible (contradiction), the block as sorted. It is
  only a representative: the result does not depend on it (theorems below).
- **Consensus** (`mergeU`): a unit keeps its determined value (D), lifecycle and title (X) and
  wording (W), each separately, only if every admissible order determines it the same; any
  difference adds `same_date_conflict` blockers naming the instructions whose targets cover the
  unit (all of the block's if none does). Finer than before: only disagreeing units lose
  determination, not every unit the conflicting pair covers.
- **C** (`src/apply/apply.c`, `step_block`): the same, enumerated per interaction component
  (non-interacting instructions commute, `frame`), orders of a component checked against the
  transitive closure of the block's precedence; a component of more than 7 instructions is not
  enumerated and every unit it covers becomes uncertain (none occurred in any run). Events gain
  `after` (`test/amend_apply.c`: instruction identifiers, or objects with rule and provenance).

### 2.3 Ordering rules (only with established authority)

Searched for an authority for promulgation order as an application order: the Jat.
(TV/2010/130) and the drafting decree (R/2009/IRM/61) in the corpus. **None found**: § 113 (3) of
the decree orders the *placement* of amending provisions by the amended acts' promulgation, not
their application; § 101 (2) makes the time of an amendment its entry into force, so same-day
amendments take effect at one time. Promulgation order, instrument numbering, file and processing
order are therefore never used (mutants § 5).

`tools/mt_p23_order.py edges` derives precedences only from:

- **R1 supplement presupposes division** (authority: R/2009/IRM/61 § 108 (1) d) "nem egészíthető
  ki ... a tovább már nem tagolt szerkezeti egység új alacsonyabb szintű szerkezeti egységgel",
  § 106 (2) c) such a unit must be re-enacted, § 37 (1) continuous numbering). If an instruction
  inserts a child of P, P is undivided in the engine's own state the day before (determined,
  live, no live or possible child; and no pre-commencement change of that day touches P), and
  another instruction of the block re-enacts P (or an ancestor) with lower-level units of P (its
  payload split), the supplement follows the re-enactment. Direction comes from content, never
  from the key; the self-test includes the case where the supplement is promulgated first.
- **R2 express reference**: an instruction whose own words name another instrument of the block
  with "megállapított / módosított / beiktatott" follows it. Implemented and self-tested; it
  fired nowhere in the corpus.

Edges found (A, B, C): one each, the § 128 pair (TV/2018/117 § 95 before TV/2019/126 § 83; base
§ 128 is undivided). Corroboration read by hand: TV/2019/126 § 89 a), b) (same instrument, same
day) rewrites cross-references to "128. § (1) és (2) bekezdése", units that exist only through
TV/2018/117 § 95. Same-day interacting pairs reported (target-prefix proxy): A 3 (the § 128 pair;
two same-instrument pairs, TV/2019/126 on 2020-01-01 and TV/2020/135 on 2021-03-01, which agree in
every order), C 2; `order.json` in each run lists every pair and its decision.

## 3. Lean (`formal/lifecycle`)

New definitions: `Event.aft`, `gIns`, `req`, `resp`, `insAll`, `perms`, `adm`, `pick`, `topo`,
`canon`, `runB`, `sameAU`, `disD/X/W`, `cBlk`, `mergeU`, the new `stepBlock`, and `Completes`
over any admissible order of each block. New theorems (all in `checks.json`):

- `perms_mem`, `adm_exact` (admissible ⇔ permutation respecting every precedence, or any
  permutation when none does), `adm_resp`, `canon_mem`;
- `uncertainty_sound` (statement unchanged, now over every admissible order of every block, with
  `mergeU_sound`): a determined value is the value of every admissible linear extension;
- `consensus_accepted`, `consensus_value`, `stepBlock_det/ex/wd`: a block determines a unit
  exactly when every admissible order determines it with one value;
- `uncertainty_preserved`, `existence_preserved`: admissible orders that disagree leave it
  undetermined;
- `confluent_unit`, `pair_consensus`: commuting instructions may be applied in either order; two
  incomparable ones are accepted only when both orders agree;
- `precedence_applied`: a single admissible order is applied whatever the key;
- `block_order_free`: permuting a block's groups never changes what it determines nor a
  determined value (the permutation-invariance theorem; `order_independent` still gives
  identical runs for permuted input with unique keys);
- `witness_order` (`decide`): the § 128 shape with and without the precedence, the key putting
  the supplement first.

Re-proved for the new `stepBlock`: `atomic_union`, `uncertainty_monotone` (`stepBlock_weak` via
`canon_flip`, `adm_flip`), history preservation, `run_IX`, `completes_exists`,
`run_scope_attributed`. Correspondence: `ordTable0` (225 pairs from one instrument), `ordTable1`
(225 pairs with the precedence against the key, different promulgation days), `ordTable2` (192
triples of four templates: no precedence, one, contradictory), events now carry `aft` in every table row; the
random differential draws precedences.

**Checks** (`tools/formal.py --area lifecycle --no-mutants`, local, under the shared lock):
Defs, Data and `Lifecycle.lean` pass (every listed theorem; `ordTable0`-`ordTable2` and
`witness_order` axiom-free); `lean --run`: **100,000 random cases, 0 disagreements** (with random
precedences and multi-instruction, same-instrument blocks: the C's component enumeration agrees
with the model's whole-block enumeration). Mutants are run in CI's 12 shards; a local `#eval`
pre-check of every table under every one of the 59 C mutants found each new mutant failing its
named table (below) and no old mutant regressing.

## 4. C changes

`src/apply/apply.c` (ordering layer only: `step_block` and its helpers, and `touches_under`,
the interaction relation the components use, which now treats any operation on a container as
covering its members; occurrence matching and structure untouched), `src/apply/apply.h` (`ap_event.after`), `test/amend_apply.c` (`after`),
`test/test_apply.c` (`test_order`: § 128 shape with and without precedence, same-instrument
non-commuting pair, contradictory precedence), `formal/lifecycle/driver.c`.

## 5. Mutants

| Mutant (one-line C edit) | Fails | rows (pre-check) |
| --- | --- | ---: |
| same-instrument-order-trusted (the instrument's provision order taken as evidence) | `ordTable0` | 68 |
| instrument-rank-tie-break (the lower instrument number first) | `twoTable0` | 68 |
| promulgation-tie-break (the earlier promulgation first) | `ordTable1` | 177 |
| non-confluent-accepted (disagreeing orders ignored) | `twoTable0` | 68 |
| precedence-dropped (`after` ignored) | `ordTable1` | 177 |
| precedence-reversed (the closure read backwards) | `ordTable1` | 68 |
| canonical-order-from-key (precedence ignored for the applied order) | `ordTable1` | 177 |
| triples-not-enumerated (components above two instructions not enumerated) | `ordTable2` | 121 |
| same-date-order-ignored (kept from Phase 2: the key's tie-breaks dropped) | `twoTable0` | 177 |

The Phase 2 mutant `conflict-check-removed` targeted code that no longer exists and is replaced
by `non-confluent-accepted`. CI's shard runs are the authoritative rejection (§ 9).

## 6. Controls

All on the final runs (tree 5bc17db; `controls/`):

| Control | A | B | C |
| --- | --- | --- | --- |
| conservation (`a3_conservation.py check`) | **0 unaccounted**; applied 230, held 109, inert 2, supplementary 1, superseded 1; instructions 324 covered + 1 inert (= p22int) | the same | – |
| pre-commencement (`mt_p22_precommence_check.py`) | 215 changes, 4 resurrections, 0 violations | the same | 278, 3, 0 |
| held force (`mt_p22_held_force_check.py`) | 47 held events, 7,366 unit-dates, 7,324 undetermined, 42 settled later, **0 violations** | the same | 4, 123, 123, 0, 0 |
| commencement boundary vs p22int (`mt_p22_commencement_check.py`) | 0 violations, 0 lifecycle changes; 96 wording unit-dates differ = the § 128 family (exit 1 by design on any wording change) | the same | 0; 72 |
| silent omissions (`mt_p22_silent_recheck.py`, p22int's 473 registered items as in p23/mth) | **465 effect present, 8 superseded, 0 absent** (= p22int) | the same | no items |
| **permutation test** (`mt_p23_order.py permute`: shuffled lines, one promulgation day for every dated event, instruments renamed at random, carrier positions redrawn; 8 seeds) | **0 differences** in any determined value at any of the 48 dates, ordering engine with and without rules | the same | the same |
| positive controls | `test_order` (C), `witness_order` (Lean), the tool's self-test (R1 edge, its content direction against the key, no edge on a divided unit or two text changes, R2 match and non-match, permutation invariance) | | |

**A latent defect found by the permutation test (Phase 2.2 engine, reported, not a wrong value
in any registered run).** The Phase 2.2 engine (p22-int build) fails the same test on
`p22int-noconsensus-A`: 80 differences in 2 seeds, all § 56 and § 56 (2) at 10 dates from
2014-03-15. On that day TV/2013/252 holds a title change of subtitle 5 (the conservative
container rule makes its members, § 10 (1) among them, uncertain) and amends § 10 (1) and
§ 56 (2) in one instruction. Same instrument, so the old check never compared them, and the
old `interact` saw container members only for container ends. In key order the held change
comes first: the instruction is refused `uncertain_input` and § 56 (2) stays undetermined
(conservative); with the tie-breaks permuted it is applied first and § 56 (2) is determined.
Determination depended on the instrument's provision order. The first version of this branch
had the same gap (found by the same test); `interact` now treats any operation on a container
(not only an end) as covering its members. Under the consensus § 56 (2) is undetermined in
every order, as in p22int, so the census does not move.

## 7. Census against p22int (all 48 dates)

| Mode | config | newly determined (units) | newly undetermined | changed value |
| --- | --- | --- | ---: | ---: |
| A, B | order (consensus) | § 128, § 128 (1), § 128 (2), § 128 (3), each from 2020-01-01 (24 dates, 5 dimensions) | 0 | 0 |
| A, B | order-noedge (engine only) | § 128 (own text, existence, wording, force), § 128 (1), § 128 (2) | 0 | 0 |
| C | order | § 128, § 128 (1), § 128 (3) (C's payload of § 95 carries (1) only) | 0 | 0 |
| C | order-noedge | § 128 (own), § 128 (1) | 0 | 0 |

The same holds for the plain (no-consensus) configurations against `p22int-noconsensus-*`. At
2026-12-31 the changed population moves only § 128 and § 128 (3) (undet → det) in A, B and C.
Values: § 128 (3) in force with TV/2019/126 § 83's words, § 128 as TV/2018/117 § 95 re-enacted
plus (3); no later event of any mode acts on § 128, so no recovery contradicts a destructive or
later operation (**no unsafe recovery**). The engine-only effect (no rule) recovers § 128 (1),
(2) and § 128's own text but not the population units, which need (3): the rule is what moves
the registered measure.

## 8. Limits

- R1 is narrow by design (one parent, one inserted child, a re-enactment that divides it);
  everything else is left to the consensus. R2 fired nowhere. No authority for promulgation
  order was found in the corpus; if one is established later it can be added as a rule.
- The order within one instruction (its operations in sequence) is unchanged and not
  enumerated; the phase order within a day (pre-commencement, commencement, others) is the
  existing explicit rule.
- Components above 7 instructions are not enumerated (conservative uncertainty); none occurred.
  The C's component decomposition equals the model's whole-block enumeration when
  non-interacting instructions commute (argued, as `interact` was before; checked by the tables
  and the random differential), not proved.
- The `applied` list of a conflicting block is the canonical order's; only determined values
  are order-free.
- `block_order_free` is per block; across blocks the permutation test (§ 6) checks that no
  determined value changes (it found and now guards the container case above).
- The C's interaction relation (`interact`) is the engine's argued over-approximation of the
  model's frame; an under-approximation is an order dependence the tables, the random
  differential and the permutation test look for but cannot exclude in general.
- CI mutant shards run the whole main file per mutant; the added tables and the enumeration make
  it slower (local: 3,681 s under contention), so shard time is close to its limit (§ 9).

## 9. Commits and CI

Engine of every final run: tree 5bc17db, built at local commit 8ac08df, which was re-signed unchanged as fb2e0fa (same tree) before the push; this receipt and later commits change no
engine source (`git diff fb2e0fa -- src test/amend_apply.c` is empty). Pre-push checks on the
head: `make check`, `make lint`, `make abi-check`, `make abbrev-check`, `make CC=gcc-14
BUILD=build/gcc14`, all exit 0. A commit cannot carry its own CI run; run ids and results are
in the report to the coordinator.

## 10. Data

`runs/` (12 configurations: `order-{A,B,C}` main; `order-noconsensus-*` plain; `order-noedge-*`
and `order-noedge-noconsensus-*` the engine without rules; each with `order.json` and
`events-preorder.jsonl` where rules ran, `run-manifest.json` with digests), `controls/`,
`measure-ABC.json` (census, population, shares), `measure.py`, `run_controls.sh`,
`inspected.jsonl`.
