# Experimental A3, Phase 2: design of the reconstruction engine and experiment

Status: **experimental, authorised 2026-12-17** (subject to green CI on the three signed heads).
This refines the reviewed [proposal](mt-phase2-proposal.md) to the review's priorities:
- a typed legislative lifecycle;
- pre-commencement amendments;
- deterministic event ordering;
- exact application preconditions;
- atomic transformations;
- provision-level uncertainty propagation, which a later complete replacement may resolve.

The proposal's modes A, B and C, isolation rules, dates and measures stand unless changed here.
The reference is ledger v2 ([reconciliation](../a3/mt-reconciliation.md)).

**Not in scope:** merge, A2c.2b, a general qualification freeze, a fresh reserve, production
publication, and external publication. Phase 0b is reported separately and is not one of modes A
and B.

## 1. Order of work

1. **Reference semantics in Lean** (`formal/lifecycle`), executable, before any C:
   - the lifecycle;
   - ordering;
   - preconditions;
   - atomic application;
   - uncertainty.
2. **The C engine** (`src/apply/`, internal; no public header, no ABI change). It is checked
   against the Lean model by exported tables and a random executable differential, as the
   `commence` and `qualify` areas are.
3. **The promulgated Mt. as a unit tree** (`tools/mt_base.py`), with original-text accounting.
4. **Pre-registration** (signed commit): dates, samples, seeds, strata, normalisation,
   thresholds, blocker codes.
5. **Modes A and B.** Run, then seal.
6. **Mode C.** Run, then seal.
7. **Scoring** against ledger v2. Then blind reading, then the report.

## 2. The typed lifecycle

Every provision has its own lifecycle, including provisions inserted after promulgation. A
provision is a unit at an address: part, chapter, subtitle, section, paragraph, point,
subpoint.

```mermaid
flowchart TD
    A["Absent"] -->|promulgated in the base act| N["Awaiting commencement"]
    A -->|inserted by a promulgated amendment| N
    N -->|amended before commencement| N
    N -->|the act or the inserting amendment commences| E["In force (version k)"]
    N -->|repealed before commencement, or the condition fails| C["Never commenced"]
    E -->|amended| E
    E -->|repealed or annulled| R["Repealed"]
```

**State of a unit at a date.**
- **Lifecycle:** Absent, Awaiting(commencement), InForce, Repealed or NeverCommenced.
- **Text:** a value or *uncertain*.
- **History:** the list of events applied to the unit, with provenance.

**Pre-commencement amendment ("a következő szöveggel lép hatályba").**
- It acts on a unit that is Awaiting.
- It changes the text the unit will have when it commences, and leaves it Awaiting.
- The Mth.'s 85. § is this case for the Mt. before 2012-07-01.

**"Amended" is not a separate state.** It is InForce at a later version. Versions are kept in
the history.

**Annulment** by the Constitutional Court ends a unit or removes words, from the date the
decision names.

**An application ban** (8/2023 AB) is an annotation on a unit. It does not change its text.

## 3. Events and their deterministic order

**An event.** One operation of one instruction, with:
- the operation;
- the target address;
- the scope;
- the old text;
- the new text;
- its effective date;
- the promulgation date of its instrument;
- the instrument;
- its position in the instrument.

**Total order.** Events are ordered by this key:
1. effective date;
2. promulgation date of the instrument;
3. instrument identifier;
4. position in the instrument (carrier order, then operation order within the carrier).

The key is total because the instrument and position are unique. The Lean model proves that the
result does not depend on the order in which events are presented (`order_independent`).

**Same-date conflicts.** Two events from different instruments on the same unit with the same
effective date are ordered by promulgation. The result is *uncertain* unless the two events
commute on that unit. They commute if applying them in either order gives the same text and
structure. The model proves that when they commute, the order is immaterial
(`commute_irrelevant`). The engine checks commutation by applying both orders. There is no
legal default to fall back on, so a guessed order would be a silent assumption.

## 4. Exact application preconditions

An operation applies only if all of its preconditions hold in the state just before it.
Otherwise it is **refused**, with its own code. Nothing is applied in part.

| Operation | Preconditions |
| --- | --- |
| REENACT (whole unit "helyébe") | the unit exists (Awaiting or InForce); the new text's leading label is the unit's label |
| INSERT | the address is Absent; its parent exists; the anchor (if given) exists |
| REPLACE_TEXT | the unit exists, with certain text; the old text occurs in the scope exactly as many times as the instruction requires (once, or every occurrence for "szövegrészek"/"szövegek") |
| REPEAL_TEXT | as REPLACE_TEXT, with an empty replacement |
| REPEAL, ANNUL | the unit exists and is not already Repealed |
| REPLACE_TITLE | the title exists |
| pre-commencement change | the unit is Awaiting, not InForce |

**Refusal codes:**

| Code | Meaning |
| --- | --- |
| `absent` | the unit does not exist |
| `exists` | an insertion target already exists |
| `occurrence` | the old text was found 0 or too many times |
| `label` | the new text's leading label is not the unit's label |
| `state` | the unit's lifecycle state does not allow the operation |
| `anchor` | the anchor is missing |
| `uncertain_input` | the unit's text is uncertain, so the precondition cannot be decided |

## 5. Atomic transformations

**An instruction** is the operations of one carrier, as the parser groups them (`cik_q_atomic`).
It applies **all or nothing**:
- If any operation is refused or uncertain, no operation of the instruction is applied.
- Every unit it targets becomes uncertain, with the blocking operation as evidence.

The model proves that the applied set is always a union of whole instructions
(`atomic_union`).

## 6. Provision-level uncertainty

**Definition (semantic).** A unit's text at date *t* is **determined** when it is the same under
every completion of the uncertain events. A completion is any choice of outcome for each
uncertain event:
- applied as read;
- not applied;
- applied with any other text.

**The engine's rule is a sound under-approximation of this definition.** The engine reports
determined only for units the definition counts as determined (`uncertainty_sound`). It may
report uncertain for some units the definition counts as determined.

**Rules:**

1. **Origin.** An uncertain event on unit *u* makes *u* uncertain from its effective date. A
   held record, a refused precondition, an unresolved time and a missing issue are each an
   uncertain event, with its evidence.
2. **Locality.** It does not reach siblings. If an event on 77. § (2) is uncertain, 77. § (1)
   stays determined unless a structural event makes it uncertain. Rule 4 covers structural
   events.
3. **Ancestors.** A section containing an uncertain paragraph is *partly determined*. Its
   determined children are reported; its own full text is not.
4. **Structure.** An uncertain INSERT or REPEAL makes the *existence* of its unit uncertain, not
   its siblings' texts. Hungarian amendment uses suffixed numbers (/A) rather than renumbering,
   so sibling addresses are stable. A renumbering event, if one occurs, carries uncertainty to
   the moved addresses.
5. **Dependency in time.** A later text substitution on an uncertain unit is itself uncertain
   (`uncertain_input`). Its exactly-once precondition cannot be decided.
6. **Resolution.** A later whole-unit replacement or repeal of *u* resolves *u*'s uncertainty
   when all of these hold:
   - it is independently established: an application-qualified record in modes A and B, or a
     ledger operation in mode C;
   - its effective date is determined;
   - the unit's existence at that date is determined, so the replacement's precondition is
     decided.

   From then on *u* is determined, with text independent of every earlier completion. The
   model proves this (`replacement_resolves`).
7. **History.** Resolution does not rewrite history. The interval during which *u* was
   uncertain stays in the output, with its blockers and the event that resolved it (`resolved_by`).

**Every uncertain unit lists every blocker that reaches it.** Each blocker is one of:
- the record id, level and reason bits;
- the refusal code with the operation;
- the issue number of a missing issue;
- the upstream unit whose uncertainty it inherits.

## 7. The Lean reference semantics (`formal/lifecycle`)

**Executable model and proofs:**
- `LifecycleDefs.lean`: units, states, events, the order key, preconditions, `step` (one
  instruction, atomically), `run` (all events up to *t*), uncertainty as a set of blockers per
  unit.
- `Lifecycle.lean`, theorems for every event list:
  - `order_independent`: a permutation of the input gives the same result;
  - `atomic_union`: the applied set is a union of whole instructions;
  - `frame`: an event changes only its target unit and its parent's child set;
  - `precondition_exact`: an applied operation's precondition held in the state just before it;
  - `uncertainty_sound`: a determined unit's text is the same under every completion of the
    uncertain events;
  - `replacement_resolves`: a qualifying replacement makes the text independent of earlier
    completions;
  - `uncertainty_monotone`: adding a blocker never makes a unit determined;
  - `commute_irrelevant`: commuting same-date events give the same result in either order;
  - `lifecycle_wf`: only the transitions of §2 occur.

**Executable comparison with the C engine:**
- `LifecycleRun.lean` runs the model against the C engine on 100,000 random event lists over a
  small synthetic act.
- `driver.c` exports exhaustive tables over small acts (`decide`, no axioms).

**C mutants, each of which must make a check fail:**
- partial application of an instruction;
- the exactly-once check removed;
- a resolution without its prerequisites;
- same-date order ignored;
- pre-commencement applied to an InForce unit.

**Limit.** The model covers the engine. Whether the records the engine is given read the law
correctly is measured by the experiment, not proved.

## 8. Reporting (additions to the proposal's §5)

**Changed provisions and overall.**
- Changed-provision accuracy is the headline, reported separately from overall accuracy. Its
  denominator is the units that at least one ledger v2 operation touches.
- Never-amended units are reported separately. They test only base-text fidelity.

**Precision includes the surplus.**
- An application-qualified operation with no ledger operation is in the precision denominator.
- At every unit-date where its effect is visible, it is an unflagged incorrect unit.

**Available corpus and history.**
- Every result is "reconstruction over the available corpus".
- Unit-dates after a missing issue are labelled conditional ([reconciliation §7](../a3/mt-reconciliation.md)).
- No unconditional historical-completeness claim is made.

**Uncertainty over time.** For each mode:
- unit-dates uncertain;
- uncertainty intervals opened and resolved, with the event that resolved each;
- units uncertain at the final date because nothing resolved them.

**Ledger sensitivity.** The headline measures are also reported against ledger v1.

## 9. Model notes (2026-12-17)

Changes and precisions made while proving `formal/lifecycle` (§ 7). Each is a rule of both the
Lean model and the C engine.

1. **Completions range over every operation on the target, so an uncertain event leaves the
   target's existence uncertain.** A completion may repeal the unit. Counterexample to resolving
   the unit itself: a held text change on 1. § (1), then a certain re-enactment of 1. § (1). In
   the completion that repeals (1), the re-enactment is refused (`state`) and (1) stays repealed;
   in the completion that skips it, (1) has the new text. Rule 6's prerequisite "the unit's
   existence is determined" therefore fails for the unit itself: its re-enactment is
   `uncertain_input`, and its instruction is held. Resolution comes from a re-enactment of a unit
   whose existence is determined: an ancestor (1. § re-enacted with its paragraphs), or the unit
   when the uncertain event was on a descendant (`witness_existence`). Narrowing completions to the
   read operation with any other text (§ 6's wording) would let the unit itself resolve; that is a
   change of the theorem's quantifier, not made here.
2. **An unresolved time is never resolved.** Its completion may take effect at any later step,
   after any replacement. The target's subtree is uncertain from promulgation on, and no later
   re-enactment determines it (`deferred_allowed`, `witness_unresolved`).
3. **Phase in the order key.** On one effective date, pre-commencement changes come before
   commencements, and commencements before everything else: the key is (date, phase,
   promulgation, instrument, position), phase 0, 1, 2. The Mth.'s changes effective on
   2012-07-01 thus apply to the awaiting Mt. before it commences. A pre-commencement change
   effective after its target's commencement is refused (`state`), never applied as an ordinary
   amendment (`witness_precommence`). The key stays total and `order_independent` holds.
4. **Same-date conflicts.** The reference order is the key's (promulgation decides). The
   conflict check only adds uncertainty: it compares two instructions of one date and phase from
   different instruments when one touches (reads or targets) a unit in the other's targets'
   subtrees. On the state before the block it applies both orders; they commute when every unit
   of either subtree is determined, with the same value, in both. Comparing the values as read
   regardless of certainty would make the check non-monotone in certainty, and
   `uncertainty_monotone` false.
5. **Lifecycle transitions.** Two transitions are added to § 2's: an insertion into a unit in
   force is inserted and commenced at once (absent → in force); a re-enactment of an ancestor
   re-occupies a repealed or never-commenced address (→ awaiting or in force, as the ancestor).
   `lifecycle_wf` holds on coherent states (nothing in force under an awaiting unit, nothing under
   an absent one); that runs keep states coherent is not proved.
6. **Frame.** Re-enactment, repeal, annulment and commencement act on the target's subtree (a
   re-enacted section's paragraphs are replaced; those the new text omits end: in force →
   repealed, awaiting → never commenced). `frame` is stated for the target's subtree.
7. **Text operations** count the occurrences in the own texts of the live units of the target's
   subtree, never across a unit boundary.
8. **Atomic groups.** Consecutive events of one instruction in the order form one group. The C
   groups by instruction and effective date; an instruction whose operations have different
   dates is one group per date.
9. **The context check is outside the model.** A point-level record's printed opening and closing
   words are checked against the parent's own text when the parent is determined (refusal
   `context`), and skipped, with a history note, when it is not. Modelled, this breaks
   `uncertainty_monotone`: holding an event on the parent turns a refusal (child uncertain) into a
   skipped check (child determined). The reference semantics does not check context, so the
   check only adds uncertainty and `uncertainty_sound` is unaffected; the monotonicity theorem
   covers records without context.

## 10. Engine notes (the C beyond the model)

`src/apply` (internal, no ABI) and its driver `build/amend-apply` (`test/amend_apply.c`).

- **Scopes.** `whole` searches the own texts of the live units of the target's subtree; `opening`
  the target's own words before its first child; `closing` its words after its last child;
  `sentence` n the n-th sentence of its own words after the label (a full stop before white
  space and an upper-case letter, not after a number or a short capitalised abbreviation);
  `title` its title. `all_occurrences: false` requires exactly one occurrence in the scope.
- **Ranges and target lists** expand when applied: a range is every live sibling between its
  endpoints in label order (endpoints missing or under different parents: `absent`); an
  insertion range is the payload's units from `from` to `to`. A list's operations form one
  instruction. A re-enactment's or insertion's payload is split at the targets' level and its
  units assigned by label, one to one and in order, or the instruction is refused (`label`).
  An unreadable payload is refused `label` too; an ambiguous unit boundary `boundary`.
- **Payload boundaries** (2026-12-18, Phase 2.1 correction 2). A label of the targets' kind in a
  payload is a unit start only on the evidence:
  - *position*: at a line start in a multi-line payload, after white space in a single-line one,
    outside „…”;
  - *not a reference*: the word before is not an article or "§" ("a (4) bekezdésben", "az a)
    pont", "61. § (2)"), for paragraphs and sections not a conjunction, a dash or "szerinti" ("(2)
    és (4) bekezdése", "(2)–(4)"; a point may follow "és"/"vagy"), for points not "bekezdés…";
    the words after are not reference words ("bekezdés…", "pont…", "alpont", "§"…, also after
    joined labels); and for paragraphs and sections they do not go on in lower case ("(4)
    bekezdésben", "53. § szerinti", "148. § (1) bekezdés a) pont"), since their own words start
    in upper case;
  - *sequence*: it is the next expected label: the next target of a list, or the successor of the
    previous unit up to a range's end; a subpoint of the current point is not a unit.

  A candidate that is a reference by these tests but follows the end of a sentence or clause
  (".", ":", ";"; not the full stop of a number or of a short capitalised word, an abbreviation
  such as "Btk.") has two readings and is refused `boundary`, as is a label that could start a
  unit at two places. Any other label that is neither a reference nor the next expected is
  refused `label`, so the number of targets always equals the number of structural boundaries
  found; one target with a second unit start in its payload is refused too. The rule is
  `cik_ap_payload_bounds` (split.c); inside each unit the splitter works as before.
- **Subtitle compounds** (2026-12-18, Phase 2.1 correction 3). A container payload holding
  section headings ("87. A távmunkavégzés 196. § (1) …", headings found by the same rule) is a
  compound: the subtitle's title ends where its first section begins, and each section is
  applied to its own address in the same atomic group. It is applied only when
  - the instruction names the sections as its further targets, in order (an insertion such as
    "24/A. … 44/A. § …"), or
  - it re-enacts a subtitle with one target, and the sections are exactly the live sections the
    subtitle heads in the current state: section labels from its first section in the base's
    document order (each base unit's text position, `spans.text[0]`; never the base's nested
    unit list) to the first section after the next container; every section read must be
    determined (else `uncertain_input`), and no container added since the base may fall inside
    that range.

  Otherwise it is refused `compound`: a part or chapter with sections, a range or list of
  containers, an inserted subtitle with unnamed sections, or sections other than those the
  subtitle heads (a re-enactment that would end a section it omits is not supported). A refused
  or held compound leaves uncertain the sections in its payload and those its subtitle heads; an
  unresolved time keeps them uncertain. Compounds and the codes `boundary` and `compound` are C
  only, beyond the model; the model's operations are what a compound expands into.
- **Context.** `context.opening` and `context.closing` are checked against the parent's text
  after its label, white space normalised (closing words against the parent's full text), when
  the parent and its subtree are determined; otherwise skipped and noted in the unit's
  `context_unchecked`.
- **Atomic groups** are an instruction's operations with one effective date.
- **The splitter** finds units at line starts (multi-line texts) or after white space
  (payloads), in sequence, never inside „…” and not where the label is a reference ("a (2)
  bekezdés", "a) és b) pontja"); a second place where a unit of the same kind could start is
  refused as ambiguous. Containers: parts ("ELSŐ RÉSZ"), chapters ("I. FEJEZET") and numbered
  subtitles ("12. Title"), each with its title; unnumbered subtitles are not recognised.
  Named matter: `front`, `footnote_marker`, `signature`.
- **Ownership of a list's end** (§ 11). Every chain ending a list gets an established owner or
  the set of its possible owners (`ap_frag`, with its evidence); every possible owner's own text
  is undetermined (`cik_ap_state_own` for a base, the payload part's `own` for a re-enactment or
  insertion), and `cik_ap_full_det` reports a unit's full text. `amend-apply --split` writes
  each unit's `own` and the `fragments`; `determined` in its output is the full-text
  determination.

## 11. Model notes (2026-12-18): structural ownership of opening and closing words

Correction 1 of Phase 2.1 ([report](../a3/mt-phase2-report.md) §§ 2 and 9.1). The splitter read a
list's closing words as the last point's own words, and the engine reported that point
determined. Each note is a rule of both the Lean model (`formal/lifecycle`) and the C engine,
and was made in the model first.

1. **Fragments and owners.** A split is its fragments in document order, each with the units
   that may own it (`Frag`): one when the evidence establishes the owner, several when it does
   not. A unit's own text (in the C its text and its closing words) is the fragments it owns; its
   full text is the fragments its subtree owns, in document order (`ownText`, `fullText`). A
   unit's opening words, every word before its first child's label, are its own: the split
   establishes them. Only the words after a list's last descendant can be disputed.
2. **Own texts** (`own_text_sound`, `own_text_tight`). Two resolutions give a unit the same own
   text unless it may own a disputed fragment, and such a unit always has two resolutions with
   different own texts. So "every possible owner of disputed words is undetermined" is the sound
   rule, and loses nothing.
3. **Full texts** (`full_text_sound`, `full_text_tight`). A unit's full text is the same under
   every resolution exactly when each disputed fragment's possible owners lie all inside its
   subtree or all outside it (`fullFixed`). The top of a list's chain keeps its full text
   determined while its own text and its last point's are not.
4. **The engine** (`initO`, `ownership_sound`). The possible owners start undetermined, with
   their existence determined (`ex`) and the blocker `owner` (the chain's top and its number of
   owners). `ownership_sound`: for every resolution of the split and every completion, a unit
   reported determined has its reported value. Existence is now tracked apart from the value:
   the soundness relation `R` gains `RX` (a unit with determined existence carries the concrete
   lifecycle and title), and marking a unit uncertain clears both.
5. **Readiness** (`ready`). Re-enactment, repeal, annulment, commencement and title replacement
   read only their target's lifecycle and title (`lifeOp`): they need its existence determined,
   not its text. Text operations and insertions still need everything they read determined. A
   disputed parent can therefore be re-enacted. Changed statements:
   - `replacement_resolves` requires the target's existence (`ex`, previously `det`) and the
     payload unit's own text established; it also proves the value independent of how the
     payload's disputed words are resolved;
   - `refusal_named` takes `ready` as its hypothesis.
6. **Payload ownership** (`PE.own`). A payload unit records its ownership. An overwrite with a
   disputed unit leaves the target unit with its existence determined, not its text, blocker
   `owner`; an overwrite drops earlier owner blockers. `Allowed` admits every resolution of a
   certain group's payloads (`payload_resolution_allowed`), so `uncertainty_sound` covers them.
7. **Re-enacting an owner resolves only what it overwrites.** Re-enacting the last point alone
   determines its own text (both resolutions give it the payload), not its parent's own text.
   The parent's full text is then undetermined: in one resolution the closing words went with
   the point (`witness_owner_events`).
8. **Full-text determination** (`fullDet`, C `cik_ap_full_det`). A unit's full text is
   determined when every unit of its subtree is determined, or has its existence determined and
   only owner blockers of intact chains inside the unit:
   - the chain's top lies in the unit's subtree;
   - every possible owner still carries the blocker (none was overwritten);
   - all have one lifecycle (none was repealed or commenced alone).

   Text operations and insertions never touch a possible owner or insert under one, because
   they need determined input. `full_det_sound` proves the rule at the split. That it stays
   sound after events rests on the conditions above: argued here, not proved, because the
   model's values do not separate a unit's closing words from its opening words.
9. **Generalised statements.** `order_independent`, `atomic_union` and `uncertainty_monotone`
   are stated for `runO` (with the ownership input); `run` is `runO` with none.
   `uncertainty_monotone`'s order `Le` also relates existence. Every other theorem keeps its
   statement.
10. **A design the proofs rejected.** A first rule refused any operation whose target lies
    strictly inside a disputed chain, to protect the parent's full text. That rule decides
    application by blockers, which the monotonicity order does not relate: holding an earlier
    disputed re-enactment leaves out owner blockers that the unheld run has. The proof of
    `uncertainty_monotone` does not carry over to it, and no replacement was attempted. The
    guard moved into `fullDet` (chain integrity), which reads blockers but decides no
    application.
11. **Evidence** (C, `own_pass` in `src/apply/split.c`; checked against the model's shapes
    `shSplit` by the `own` tables).
    - **The chain:** the list's last descendant (the leaf), then each unit whose last child it
      lies in, up to the outermost one with opening words of its own (never the act). The words
      in question are those after the leaf's first line (one-line texts: after its first word).
    - **Established:**
      - the leaf has one line, or one word: it owns its words;
      - no unit above it has opening words (a section's paragraphs): the leaf owns them;
      - a block break: a line of at most 80 code points with the next word, then a line
        starting in lower case and not like a label. The leaf does not own the words; with one
        possible closer, that closer owns them as its closing words.
    - **Disputed:** after a block break, among the closers; otherwise among the leaf and the
      closers. The split's own reading keeps them with the leaf (after a block break, the
      innermost closer).
    - **The width:** the base view's full lines are 100 to 131 code points; in it, wrapped lines
      reach down to about 95, and every break of 80 or less is a block break. A wrapped line of
      80 or less would be an established error, so the receipt checks such cases against the
      gazette.
12. **Not used as evidence:** a later re-enactment of the last point without the words. A point's
    re-enactment never repeats its list's closing words, so the omission is what both owners
    predict: if the words were the point's, the re-enactment removes them; if the parent's, it
    leaves them. It decides nothing. A re-enactment of the parent resolves through the engine
    (note 5) when its own split establishes the owner.

## 12. Operation types and destructive scope (A3 Phase 2.1, 2026-12-18)

Receipt: [a3-p21-scope](../validation/a3-p21-scope-2026-12-18.md).

- **Typed operations.** The engine has one type per legal operation and one event-file name per
  type: ReEnactUnit (`REENACT`), Insert (`INSERT`), ReplaceText (`REPLACE_TEXT`), DeleteText
  (`REPEAL_TEXT`), AnnulText (`ANNUL_TEXT`), ReplaceTitle (`REPLACE_TITLE`), RepealUnit
  (`REPEAL`), AnnulUnit (`ANNUL`), Commence (`COMMENCE`), and Unknown (`UNKNOWN`, held only).
  AnnulText and DeleteText have the same textual effect and stay distinct; the type that changed
  a unit is reported (`DATE.changes.jsonl`).
- **No conversion.** A unit-level type with old text or a scope other than whole, a text type
  without old text, and a certain UNKNOWN are refused with the code `scope` before any other
  precondition, and never applied. The event parser stops on an unknown op or scope kind (a
  scope is never read as whole).
- **Drivers.** `--types typed` converts by an explicit, total table (source operation x scope
  -> type); anything else is an UNKNOWN event with the blocker `conversion_refused`. The
  registered default reproduces Phase 2's events byte for byte.
- **Model.** `formal/lifecycle` has AnnulText, the untyped boundary event, the `scope` refusal,
  and the destructive-scope theorems (`text_existence_frame`, `run_scope_attributed`, ...).
- **Containers.** Containers (part, chapter, subtitle) were flat addresses, not ancestors of
  their sections, so a container's repeal ended the container unit only (the census's
  `container_end_members_live`). Corrected by container membership (§ 13).

## 13. Container membership (A3 Phase 2.1 integration, 2026-12-18)

The defect (found by the scope census): the engine kept containers as flat addresses, so 2016/49's
repeal of chapter XVII (ledger:151) ended only `fejezet:XVII`, and §§ 223–227 stayed in force and
determined (150 silent unit-dates in mode C). Made in the model first (`formal/lifecycle`, the
`mem` rows), then in the C.

1. **Membership from document order** (`cik_ap_member`, the model's `memI`). A base top-level unit
   (section or container) lies in the last container of a kind before it, by the base's document
   order (`ap_node.doc`, set from `spans.text[0]`), with no container of a higher level between
   them. Never the base JSON's unit list, which is nested. Checked against the independent
   gazette reference (`tools/a3_members_check.py`): every section's part, chapter and subtitle,
   every subtitle's chapter and part, every chapter's part.
2. **Units added after the base.** An added section (or container) lies in a container when its
   label neighbours of its kind in the base both do (position evidence), outside when neither
   does, and its membership is **not established** otherwise (a section at a container's
   boundary). An added container contains no base unit and no established added one. A base
   member is not established when an added container of its container's level or higher, not
   absent, follows the container's heading (it may have taken the member; C only, not in the
   model's rows).
3. **Ends reach the members** (`container_end_local`). A RepealUnit or AnnulUnit of a container
   ends its own subtree and every established member's subtree, and nothing else (existence
   frame). Held, refused and unresolved ends cover the members and the units of unestablished
   membership. A container's reported full text stays its heading (its own flat subtree); each
   member reports its own determination.
4. **Never guessed** (`membership_refused`). An end of a container with a unit of unestablished
   membership is refused with the new code `membership`; the container, its members and those
   units become uncertain.
5. **Not changed.** A re-enactment of a container with sections stays governed by the compound
   rule (§ 10): its payload's sections, or the sections a subtitle heads. Text and title operations
   on a container act on the container's own words only (beyond the model).
6. **Model.** The C keeps flat addresses; the model nests them by the layout (`nest`): each unit
   under the containers it is established in, so a container's subtree is its members' subtrees.
   An end with units of unestablished membership is the refused `unplacedEnd`, with a copy for each
   such unit in the same instruction (`trEv`), so the refusal covers them atomically. The `mem`
   rows (`memTable0`) run the real C on a base listed nested with document positions: chapter and
   subtitle ends, part ends, held and unresolved ends, an added section inside a chapter and at its
   boundary, an untyped end carrying words, title and text changes.
7. **Census.** `tools/mt_scope_census.py` attributes a member's end to its container's unit-level
   end (membership by the base's byte order; an added section when both its label neighbours lie
   in the container), so these ends are neither unattributed nor without a source (controls N10).

## 14. Model notes (2026-12-18): typed uncertainty (correction 7)

Correction 7 of Phase 2.1 (the approved design `mt-p21-typed-uncertainty.md` on
`fix/a3-p21-design`, with its correction of 2026-12-18: the "replace or create" row is inactive).
Each note is a rule of both the Lean model (`formal/lifecycle`) and the C engine, made in the model
first.

1. **The status** (`tstatus`, C `cik_ap_status`). Every unit reports five components:
   - **E**, existence: the engine's `ex` (§ 11 note 4);
   - **C**, content: the value is determined, or the existence is and only structural blockers
     stand (its words are fixed, their owner is not);
   - **S**, structure: no structural blocker (a possible owner of disputed words, a refused label);
   - **T**, time: no unresolved time covers the unit;
   - **K**, completeness: a label, the missing issues and open items whose earliest publication
     is by the date (`kOf`). It is computed from those items alone.

   `determined` keeps its meaning (C and S known for the unit and its subtree, `fullDet`), so the
   Phase 2 scorers still run. C and S known together are the determined value (`cs_det`).
2. **Content-only doubt** (`coEv`). A held event's doubt is content only when both hold:
   - **its evidence says so** (design § 3; C `cik_ap_content_only`, read by `amend-apply --typed`):
     - its record's verifier verdicts are all `confirmed`, it has no refusal, and only payload
       reasons hold it (`pre_payload_join`, `pre_payload_repair`); or
     - in mode C, its blocker is a payload blocker (`payload_join`, `payload_head`);
   - **its operation cannot change existence**:
     - a dated text operation (in the C, not of a title);
     - or a dated re-enactment whose payload keeps its target's title (in the C, also one target,
       no range, a readable one-unit payload).

   Everything else is operation-level, Phase 2's rule. That includes an insertion, repeal,
   annulment, title replacement or commencement with a payload doubt, and any undated event.
3. **Typed completions** (`coAlt`, `typed_completion_allowed`). A content completion of a text
   operation is any text operation on its target, or skipping it. A content completion of a
   re-enactment is a re-enactment with any payload that keeps the target's title, or skipping it.
   - Such a completion keeps the lifecycle and title of `coKeep`'s units. For a text operation
     these are its whole subtree. For a re-enactment, its target only: the payload may restructure
     the descendants, so their existence becomes unknown.
   - A held group marks its targets with `markK`. Their existence is kept where every event of the
     group over the unit keeps it, no event of the group is undated (`keepG`), and no unresolved
     time covers the unit.
   - `Allowed` (the concrete steps the engine stands for) gains this conjunct: an uncertain
     group's concrete step keeps the lifecycle and title of `keepG`'s units.
   - **Changed statement:** `completion_allowed` (Phase 2's completions, any operation on the
     target) now assumes the group's doubts are operation-level (`∀ e ∈ g, coEv e = false`).
     Without that hypothesis it is false: a completion may repeal a unit whose existence a
     content-only doubt keeps.
4. **Typed refusals** (`refKeep`). A refused instruction is not applied, in the model and in the
   C. Its marking is policy. It decides which components the engine claims to doubt.
   - An `occurrence` refusal of an instruction whose every operation over the unit is a text
     operation raises only C. In the C, a `context` refusal does the same (the model has no
     context check).
   - `absent`, `exists`, `state` and `anchor` refusals raise E and C, as before.
   - A `label` refusal raises E, C and S: the S label is added to the operation-level marking.
   - *Deviation from design § 5.* The design's row "context → C" is restricted to text
     operations. A re-enactment, insertion or repeal refused on context stays operation-level,
     since a context failure can mean a wrong parent.
5. **`uncertain_input` stays operation-level** (E and C raised; `uncertainty_propagates`).
   Readiness was already split by correction 1 (`ready_needs`): a text operation needs C, a
   re-enactment needs E. A design the proofs reject: keeping E for an `input`-held instruction
   of text operations.
   - It breaks `uncertainty_monotone`. With one more event held, the same text change can be
     `input` (and would keep E), while in the run with more certainty it is refused `absent` (and
     raises E).
   - A typing of refusals and inputs by operation family alone would avoid that, but it would
     contradict "absent → E". It is not made.
6. **Monotonicity.** `flipE` holds the event with an operation-level doubt (`co := false`).
   - `uncertainty_monotone` keeps its statement. It now reads: holding one more event, or
     turning a content-only doubt into an operation-level one, never makes a unit determined.
   - `typed_monotone` states this component by component, for E, the value (C and S together)
     and T.
   - The order `Le` relates no blocker lists, so C and S are not ordered separately.
7. **Recovery** (design § 4).
   - A content-only hold leaves the unit's existence known. A later certain, dated
     re-enactment of the unit itself then determines it (`content_recovery`, the § 140 shape,
     `witness_content_recovery`).
   - With E unknown, a re-enactment of the unit resolves neither E nor C
     (`existence_not_recovered_by_replace`).
   - A text substitution never resolves C (`replace_text_no_recovery`).
   - Only an applied certain group that overwrites a unit clears its components
     (`recovery_sound`).
   - "Replace or create" stays inactive (the design's correction of 2026-12-18).
   - *Deviation from design § 4.* A repeal or annulment of a unit whose existence is unknown does
     not make it "known absent". Its precondition (the unit exists) is undecided, so it is held
     `input`, as before.
8. **The other properties.**
   - **History** (`history_preserved`): later blocks only append resolved intervals.
   - **Idempotence**: re-marking the same uncertainty changes nothing (`idempotent_mark`).
     Re-applying an applied re-enactment, on any date, leaves every unit as it was
     (`idempotent_reenact`).
   - **Frame** (`typed_frame`): a step changes nothing outside its targets' subtrees.
   - **Dependency closure** (`dependency_closure`): a determined full text has E, C and T known
     throughout its subtree. It rests on two run invariants, `Inv` and `DX` (`run_IX`).
   - **Ownership** (`ownership_common_ancestor`): the possible owners' common ancestor keeps a
     fixed full text, while each owner's own text varies.
   - **Completeness** (`k_label_only`, `k_monotone`): K changes no other component and never
     shrinks with the date.
9. **Completeness items** (`amend-apply --conditional`).
   - **The four missing issues**, each from the date of the issue before it in the views index:
     - 2019/100 from 2019-06-13;
     - 2022/1 from 2022-01-01;
     - 2026/120 from 2026-08-27;
     - 2026/142 from 2026-09-29.
   - **In modes A and B, the drivers' open items**, one per instrument, from the instrument's
     publication date.
   - The Phase 2 pre-registration labelled 2026/120 and 2026/142 only at 2026-12-31. By the
     issues' neighbours, they could reach 2026-09-27, 2026-10-01 and 2026-11-14 too. The new
     label is wider. The registered one is unchanged.

## 15. Structural repeals over historical membership (A3 Phase 2.2, 2026-12-18)

The defect (Phase 2.1 report § 4.1, silent): the automatic path has no event for TV/2016/49 § 10
b), "Hatályát veszti a munka törvénykönyvéről szóló 2012. évi I. törvény … b) XVII. Fejezete".
The pipeline's record for that item is refused with no target (`no_target`), and the driver drops
records without an Mt. target, so modes A and B keep chapter XVII (§§ 223–227) in force. Made in
the model first (`formal/lifecycle`, the `hist` rows), then in the C and the drivers.

1. **Historical membership** (`cik_ap_may_exist`, the model's `mayExist`, `possD`). A part,
   chapter or subtitle end at date d ends its heading and its members **at d**, with all their
   subordinate structure. A unit the base does not have can exist at d only once an INSERT or
   REENACT that can create it (its target lies in the unit's subtree or is its ancestor; the
   model's `creates`) has taken effect: `ap_node.made` is the earliest such date (an unresolved
   time counts from promulgation, its earliest possible step). A unit of unestablished membership
   (§ 13) is a possible member of the end only when it may exist at d; a unit created after d was
   never a member and neither refuses nor is covered by the end. An end of unresolved time may
   take effect at any later step and reads every unit. Established members stay as in § 13; a
   unit created after d that § 13 places in the container is absent at d, and the end leaves it
   absent.
2. **Unknown membership ⇒ uncertainty on the full candidate set** (`struct_end_unknown`): with a
   possible member at d, the end is refused `membership` and covers the container, every
   established member and every possible member.
3. **Any held change of a container covers its established members.** A held, refused or
   unresolved event of any type on one container (a title change, an UNKNOWN) now marks the
   container's established members too, as the model's nesting always did: a completion of the
   held event may be the container's end. Before, only ends did (C only, a soundness gap; found by
   the `hist` row of a held heading change). Possible members are covered by ends only (the model's
   copies).
4. **No resurrection** (`end_idempotent`): an end of a repealed, never-commenced or absent unit
   changes nothing, and no end makes a unit live. A second end of an ended container is refused
   `state` (§ 4) and its members stay ended, uncertain.
5. **Renumbering.** The engine has no renumbering operation. A renumbering of a container is not
   a typed operation in the automatic path: it can only reach the engine as a held or UNKNOWN
   event on the container, which (3) makes cover its members, and an end of the container after it
   is refused (`uncertainInput`). Membership is never transferred to a new label by guess.
6. **Model.** `trEv` reads the run's event list for `possD`; the `hist` rows (`memTable1`, 24
   rows) run the real C on the § 13 base with insertions before, on and after the end's date, held
   and unresolved insertions and ends, an already repealed member, a repeal twice, adjacent
   chapters, the part and a subtitle, a held heading change, an annulment, and a run before the
   end's date. Theorems: `hist_later_irrelevant`, `hist_later_trEv`, `hist_earlier_member`,
   `hist_after_excluded`, `struct_end_exact`, `struct_end_local`, `struct_end_unknown`,
   `end_idempotent`, `witness_hist`. Not modelled: an insertion into the label range of a container
   after the container's end (the model nests it under the ended container and refuses it; the C,
   with flat addresses, inserts it): no `hist` row has one.
7. **Extraction** (`tools/a3_structural.py records`, gazette text only). Structural repeals of
   parts, chapters (also ranges and a chapter inside a part) and subtitles are read from repeal
   clauses and become supplementary records (`tools/mt_reconstruct_auto.py --supplement`); the
   frozen records files are never changed. A chapter or part designation with one act and an
   absolute time from the pipeline's own record of the item is certain; anything else is held.
8. **Completeness guard** (`tools/mt_reconstruct_auto.py --guard`). Every amending instruction of
   an act or Constitutional Court decision whose words cite the Mt. outside quoted payloads and
   context words must overlap a record with an Mt. target; an uncovered one becomes an UNKNOWN on
   the whole act, always uncertain (blocker `completeness_unextracted`), from the time the
   pipeline read for it, else unresolved. It needs no extraction.
