# A3 Phase 2.1, correction 7: typed uncertainty (design)

Status: **design, for review.**
- It is not implemented yet.
- It extends `mt-phase2-design.md` §6 and the Lean model `formal/lifecycle` (§§7, 9).
- It is the last correction to be built, after ownership (1), payload labels (2), subtitles (3)
  and base fidelity (4). The order matters because 1 adds the structure dimension that this
  design generalises.

## 1. Why

Phase 2 has one bit per unit, determined or not. That bit lumps together five kinds of doubt.
Each has its own propagation and its own way back:

| Dimension | Question | Example from Phase 2 |
| --- | --- | --- |
| **E** existence | does the unit exist at *t*? | a held INSERT of § 64 (4); a held repeal of § 276 (2) |
| **C** content | given that it exists, what are its exact words? | a held text substitution on § 22 (2) |
| **S** structure | which unit owns a fragment? what are the unit's boundaries? | closing words after § 85 (1) c); a payload boundary at "(4) bekezdésben" |
| **T** time | when does a change take effect? | 2022/5 § 214 (1) f): the end of the emergency is not fixed by any decision in the corpus |
| **K** completeness | could an undiscovered or unavailable amendment act on it? | units after a missing issue (2019/100, 2022/1, 2026/120, 2026/142); open items |

The one-bit rule is sound, as `uncertainty_sound` shows, but too coarse in two directions:
- **It over-holds.** A complete replacement of a unit that independently establishes new
  content is not allowed to fix the content when only the earlier content (C) was uncertain.
  That is §9 note 1's quantifier: completions include a repeal, so E is uncertain too.
- **It under-explains.** A reader cannot tell "we don't know the words" from "we don't know
  whether this exists" or "we don't know when".

## 2. The state

Each unit *u* at date *t* carries a **status vector** `(E, C, S, T, K)`.
- **Values.** Each component is `known`, or `unknown` with a non-empty blocker set: the events or
  evidence that make it unknown.
- **Determined text.** The text is reported when `E = known(exists)`, and C and S are known for
  *u* and all its live descendants.
- **What T and K do.** T and K never stop a text from being reported on their own.
  - T makes the *date* at which the text holds uncertain. The engine expresses that by raising E
    and C over the interval where an unresolved-time event might apply.
  - K is a **label**. It marks "conditional on the corpus", with the missing issue or open item
    as its evidence.
  - Neither is silent, and neither is turned into determinacy by any later event.
- **Partial existence.** `E = known(absent)` is a determined absence. The unit is reported as
  absent, not as uncertain.

## 3. Semantics (the Lean extension)

Completions become typed.

**What a completion of an uncertain event *e* may do,** by the kind of doubt that *e* carries:

| Doubt | Completion may |
| --- | --- |
| held content: a REPLACE_TEXT or REENACT whose payload is untrusted | apply as read, skip, or apply other words. The target's existence is unchanged |
| held structure: INSERT, REPEAL, ANNUL, or a REENACT whose label is unestablished | change existence |
| held operation: a record below application whose operation kind itself is untrusted | do any operation on the target (Phase 2's rule) |
| ownership: an ambiguous fragment | assign the fragment to any of its possible owners |
| time: unresolved | take effect at any step from promulgation on |

**The claim.** A component is `known` exactly when it has the same value in every typed
completion. The engine's rule must be a sound under-approximation of that, component by
component. This replaces `uncertainty_sound`, and the old theorem follows as the conjunction.

**The evidence that decides the kind.** A held event's doubt is "content only" when:
- the record's operation, target and time are verified (`verify` all `confirmed`), and only
  payload reasons hold it, for example `pre_payload_join`;
- or, in mode C, a ledger operation with a payload blocker.

Otherwise the event is "operation", the Phase 2 default. This is conservative. Nothing is made
content-only without that evidence.

## 4. Recovery rules: what a later event can resolve

A later event *r* on unit *u* at date *d* can resolve some components and not others:

| Later event *r* (independently established: an application-qualified record, or a ledger operation in C; effective date determined) | Resolves C | Resolves E | Resolves S |
| --- | --- | --- | --- |
| REENACT of *u* | yes, if E(*u*) is known at *d*, or the event's own precondition is "replace or create" (see below) | only if *r* is "replace or create" | yes, for *u*'s subtree boundaries, which come from *r*'s payload |
| REENACT of an ancestor | yes, for the whole subtree | yes, for the subtree | yes, for the subtree |
| REPEAL or ANNUL of *u* or an ancestor | n/a | yes: known absent | yes |
| REPLACE_TEXT on *u* | no: it needs exactly one prior occurrence, so the prior content must be known | no | no |
| INSERT of *u* | no, because it presupposes absence | only if E(*u*) is known absent | yes for *u*'s own boundaries |

**"Replace or create."**
- No re-enactment formula in the Mt.'s corpus is known to create a missing unit.
- *Correction, 2026-12-18:* an earlier draft named the pre-commencement formula "… a következő
  szöveggel lép hatályba" as one that does not presuppose existence. That is wrong.
  - The Mth. timing investigation (docs/validation/a3-p21-mth-timing-2026-12-18.md) read all 47
    uses from the gazette.
  - It presupposes an existing target that is awaiting commencement.
- So this row is inactive. A re-enactment resolves E only through an ancestor whose existence is
  determined, as in Phase 2.
- Any future "replace or create" reading needs its own pre-registered rule with controls.

**Content recovery without existence recovery** is the gain over Phase 2.
- Take a held content-only change on § 140 (1), then a certain re-enactment of § 140 (1)
  whose E is known.
- The re-enactment's precondition, that the unit exists, holds in every typed completion,
  because content-only completions cannot repeal.
- So C resolves at that date, with no need for the 2015 ancestor re-enactment.

**History.** A resolution never rewrites history. Each component's intervals are reported with
their blockers and the resolving event, as `resolved_by` is today.

## 5. Propagation

| Origin | Raises | Reaches |
| --- | --- | --- |
| held content-only on *u* | C(*u*) | *u*; the ancestors' full text (partly determined); not siblings |
| held structure or operation on *u* | E(*u*), C(*u*) | as above, plus a parent's full text, which includes the child |
| ambiguous ownership of fragment *f* | S on every possible owner | the possible owners' own texts; **not** their common ancestor's full text, which is the same under every assignment |
| unresolved time on *u* | E and C over the window | as held structure, over the interval |
| missing issue or open item | K | every unit the issue could reach, which is all units after its date, as a label |
| refused precondition | C or E, per the refusal (`absent` and `exists` → E; `occurrence` and `context` → C; `label` → S) | as above |

**`uncertain_input` is split.** A text substitution needs a known C. A re-enactment needs a
known E only. This removes the Phase 2 over-hold of a certain re-enactment of a unit whose
earlier content was doubted.

## 6. Proof obligations (the Lean model)

1. **`typed_sound`:** each reported `known` component agrees across all typed completions.
2. **`content_recovery`:** a qualifying re-enactment of *u* with E(*u*) known resolves C(*u*).
   A witness: the § 140 shape.
3. **`existence_not_recovered_by_replace`:** with E unknown, a "helyébe" re-enactment does not
   resolve E. A witness: the §9 note 1 counterexample.
4. **`ownership_common_ancestor`:** the possible owners' common ancestor's full text is known
   when its other components are. This is shared with correction 1.
5. **`k_label_only`:** K never changes any other component.
6. **`typed_monotone`:** more certainty in, more certainty out, component by component.
7. The existing theorems keep holding, with `uncertainty_sound` derived.

**Mutants** (C and Lean tables) that must each be rejected:
- content-only treated as operation-free when `verify` is not all confirmed;
- a REPLACE_TEXT resolving C;
- K raising C;
- an ownership ambiguity reaching a sibling;
- E resolved by "helyébe" with E unknown.

## 7. Output

Each unit line gains:
- `status: {"existence", "content", "structure", "time", "completeness"}`, each `"known"` or
  `{"unknown": [blockers]}`;
- `conditional_on: [issues]` for K.

`determined` stays, defined as in §2, so Phase 2 scorers still run.

## 8. What it is expected to change, and what not

**Expected change: determination rises.**
- Determination of changed provisions should rise where Phase 2 held a certain re-enactment
  behind a content-only doubt. In A and B that is the 59 `uncertain_input` operations.
- The size is not predicted here. It is measured in the Phase 2.1 evaluation.

**No expected change: unflagged errors.**
- Typed uncertainty adds no determinacy without a proof that every completion agrees, so
  unflagged errors must not rise.
- Any new unflagged error found in the evaluation is a soundness bug.

## 9. Risks

- **Classification risk.** Misclassifying a held event as content-only makes text determined
  that should not be. The guard is the `verify` evidence rule (§3) plus the mutant that removes
  it.
- **Completeness (K).** K stays a label, by policy. Making it gate determinacy would make
  everything after 2020-01-01 undetermined, since the missing issue 2019/100 lies before it,
  without any evidence that the issue matters. The report keeps "available corpus" separate
  from "historically complete".
