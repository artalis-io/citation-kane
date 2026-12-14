# A2b: recognition, evidence, acceptance

Review of 2026-12-15. The held-out evaluation (`a2-heldout-2026-12-15.md`)
found results accepted that should have been refused:
- 5 with no target;
- a spurious repeal from the instrument's own sunset clause;
- a target and text taken from a quotation inside opening words.

The objective of A2b is that **no incorrect amendment is accepted**,
above all no wrong target and no wrong temporal expression. An explicit
refusal is always preferable to an incorrect acceptance.

## Three stages, kept apart

```
text ──► RECOGNITION (src/amend)  ──► proposed edit + EVIDENCE ──► ACCEPTANCE (src/accept) ──► verdict
          what the text seems to say    where each claim came from     invariants only, no parsing
```

1. **Recognition** proposes edits: operation, targets, texts, time. It
   may be wrong.
2. **Evidence** is recorded with every proposed edit, as byte spans into
   the text, at the point of recognition:

   | Evidence | Records |
   | --- | --- |
   | per target, `ev`: the span that names it | `ev_kind`: `CITED` (a citation in the carrier's own text), `PARENT` (in the list parent's opening words), `LABEL` (the label of new wording: an inserted or re-enacted unit), `INSTRUMENT` (the instrument cited alone: a whole-instrument target), `CONTEXT` (a bare unit given the instruction's act) |
   | per target, `whole` | the target is an instrument as a whole |
   | per edit, `carrier` | the carrier's own text |
   | per edit, `opening` | a list item's parent opening words, if any |
   | per edit, `helyett` | the instruction is the word-level 'szövegrész helyett … szöveggel lép hatályba' |
   | per edit, `commences.clause` | the span the date was read from |
   | per edit, texts | the existing quotation spans |
3. **Acceptance** (`cik_accept`, `src/accept/accept.{h,c}`) decides from
   the proposed edit, its evidence, the amending instrument's key and
   promulgation date, and the text's length. It reads no other text,
   allocates nothing, and is total: every input gets a verdict.

   The verdict is the edit's support class:
   - `supported` only when every invariant holds;
   - otherwise refused, with a bit set for every invariant that fails
     (`refusal`).

   Recognition's own unsupported markers (tables, titles, annex
   divisions, annex-carried edits, unknown formulas, two readings) are
   inputs to acceptance, never a way round it.

Nothing downstream may use an edit that acceptance refused.

## Structural scope (review decision 2)

A target is a canonical unit address plus a scope (`ac_scope`): the whole
unit, its opening words, its closing words (Jszr. § 47), or its title.

**Recognition** reads the scope from the words between the target's own
citation and the next listed target, or the quotation: 'nyitó/bevezető
szövegrészében', 'záró szövegrészében', 'címében/címéből'. It records those
words' span as the scope's evidence.

**Acceptance** (`AC_SCOPE`) checks:
- opening and closing words belong to a section, paragraph or point;
- they take a text change, a re-enactment or a repeal;
- a title belongs to a title-bearing unit and takes a text change;
- the scope's words lie in the carrier.

**Replay (A4) obligation.** Replay searches only inside the selected region.
If it cannot establish the region in the target's text (no enumerated parts,
so no opening words; no title), it refuses the edit. It never falls back to
the whole unit.

## Self-references (review decision 1)

A target in the amending instrument itself is recognised in one of three ways.

| Case | Recognition | Verdict |
| --- | --- | --- |
| the instrument's own sunset ("Ez a rendelet … hatályát veszti", no unit after it) | an explicit lifecycle event (`am_event`), not an edit | none (not an amendment) |
| an identified provision of the same instrument ("e rendelet 5. §-a", or a bare "a 13. §" with no other act designated), repealed or modified | `self_ref = internal` | `unsupported_target`: recognised, not yet supported (`AC_TARGET_SELF` and `AC_UNADDRESSABLE`) |
| another act designated but not bound ("Az R. 5. §-a", "a Tbj. VI. Fejezete", an act's designation word) | `self_ref = unbound` | `refused` (`AC_TARGET_SELF`) |

The instrument's identity alone never decides validity.

Before falling back, recognition looks for the act in the opening words of
every provision ancestor (a sub-point's act is often named in its section's
opening). It also reads short names declared in brackets ("[a
továbbiakban: …]") or without the article. Only the act comes from an
ancestor; targets stay the carrier's own citations.

## Address construction (review item 6)

An address is built in full or fails explicitly. On overflow it becomes
`SEG_ADDRESS_FAILED` (a byte no address holds), and every address built on
it inherits that byte. Acceptance refuses every edit holding one
(`AC_ADDRESS_FAILED`, a target refusal).
- `test/test_overflow.c` builds the library with a 24-byte buffer to prove
  it.
- `tools/amend_mutants.py` rejects four mutants that would lose the failure.

## The invariants

Each invariant is a predicate over the input, with the refusal bit it
sets. `T` is the set of targets, `C` the carrier span, `O` the opening
span, `K` the amending instrument's key, `P` its promulgation date.

**Targets:**

| Bit | Name | Invariant |
| --- | --- | --- |
| `AC_NO_TARGET` | a target | `|T| ≥ 1` |
| `AC_TARGET_SELF` | external | no target's instrument is `K`. The instrument's own provisions (its sunset clause, commencement) are not amendments. |
| `AC_TARGET_EVIDENCE` | evidenced | every target has `ev_kind ≠ NONE` and an evidence span inside the text |
| `AC_TARGET_OUTSIDE` | local evidence | a `CITED`, `CONTEXT` or `INSTRUMENT` target's span lies inside `C`; a `PARENT` target's inside `O`; a `LABEL` target's inside the edit's new text. **No target may be evidenced by a neighbouring item's text: no inheritance.** |
| `AC_TARGET_MIXED` | one act | every target names the same instrument |
| `AC_WHOLE_OPERATION` | whole instrument | a target is the instrument as a whole exactly when it is evidenced as `INSTRUMENT`, and only for `REPEAL`, `CANCEL_COMMENCEMENT`, `CHANGE_COMMENCEMENT` or `REPLACE_TITLE` |
| `AC_TOO_MANY_TARGETS` | bounded | at most 8 targets |
| `AC_TITLE_TARGET` | title-bearing | `REPLACE_TITLE`'s target is an instrument, part, chapter, subtitle, annex or section (a section's own title), or carries `within` "cím" |

**Texts, by operation:**

| Bit | Name | Invariant |
| --- | --- | --- |
| `AC_NO_OLD_TEXT` | old text | `REPLACE_TEXT`, `REPEAL_TEXT`, and a `helyett` `PRE_COMMENCEMENT_CHANGE` (schema v2), have an old text |
| `AC_NO_NEW_TEXT` | new text | `REPLACE_TEXT`, `REENACT`, `INSERT`, `REPLACE_TITLE` and `PRE_COMMENCEMENT_CHANGE` have a new text |
| `AC_TEXT_NOT_ALLOWED` | no stray texts | `REPEAL` and `CANCEL_COMMENCEMENT` have neither; `REPEAL_TEXT` has no new text |
| `AC_TEXT_OUTSIDE` | local texts | every text span lies inside `C` (the carrier's own text runs to the end of the quotations it opens) |
| `AC_TEXT_IN_CONTEXT` | not the context | the old and new texts do not overlap the opening or closing words |
| `AC_LABEL_MISMATCH` | labels agree | for `INSERT` and `REENACT`: a new text opening with the label of a numbered unit of the first target's kind (section, paragraph, point) opens with that target's own label; a new text opening with a chapter heading belongs to that chapter's own record |

**Time:**

| Bit | Name | Invariant |
| --- | --- | --- |
| `AC_TIME_UNRESOLVED` | a time | `commences` is `ABSOLUTE`, `RELATIVE` or `STATUTORY_DEFAULT` with a date; or `TARGET_COMMENCEMENT`, for a `PRE_COMMENCEMENT_CHANGE` only |
| `AC_TIME_KIND` | the right kind | `TARGET_COMMENCEMENT` for no other operation; `STATUTORY_DEFAULT` only for a court decision (`ANNUL`) |
| `AC_TIME_EVIDENCE` | evidenced | a dated `ABSOLUTE` or `RELATIVE` time has a clause span inside the text |
| `AC_TIME_BEFORE` | not before promulgation | the date is not before `P` (retroactive dates are refused, not guessed) |
| `AC_TIME_HOUR` | a valid hour | the hour is 0–23 or "not given" |

A court's annulment is exempt from `AC_TIME_BEFORE`: it may take effect in
the past. An operation or time kind out of range sets `AC_BAD_INPUT`.

**Recognition markers (carried in):**

| Bit | From |
| --- | --- |
| `AC_UNADDRESSABLE` | the target cannot be addressed by the grammar: table, title, annex division, annex-carried |
| `AC_UNRECOGNIZED` | unknown formula, or operation `UNRESOLVED` |
| `AC_AMBIGUOUS` | two readings |

**From refusal bits to the support class,** in this order (A2's order:
a recognised amendment the library cannot address is a positive first):
1. `UNADDRESSABLE` → `unsupported_target`;
2. `UNRECOGNIZED` or `BAD_INPUT` → `unrecognized`;
3. `AMBIGUOUS` → `ambiguous`;
4. any time bit, and no target bit → `unresolved_temporal`;
5. any other bit → `refused`, a new class for an edit refused for its
   targets or texts;
6. no bit → `supported`.

## Properties to prove (Lean, A5)

The validator is designed for a model in which:
- **Totality and determinism:** a verdict for every input, a function of
  the input alone.
- **Soundness of acceptance:** `supported` implies every invariant
  above. That is the definition, so the proof obligation falls on the C
  code agreeing with the model: the C mirrors the model clause by clause,
  each clause a separate function, as the quotation and scanner areas
  are checked.
- **Monotonicity of refusal:** adding a refusal reason never makes an
  edit `supported`.
- **No inheritance:** an accepted target's evidence lies inside its own
  carrier or opening words: never in a sibling's text.
- **Safety of temporal acceptance:** an accepted time is either a
  calendar date not before promulgation, with its clause span, or a
  target's commencement for a pre-commencement change.

The C mirrors the model:
- one function per invariant group (targets, texts, time, markers);
- fixed-size inputs (at most 8 targets);
- no allocation and no global state;
- spans compared as integers against the text's length only.

Built in `formal/accept/` (see `formal/README.md`):
- `Accept.lean` models each invariant group after this note;
- `driver.c` exports the real C clauses over finite grids
  (`AcceptData.lean`, 8 tables, 8,782 rows);
- the C equals the model on every row (`decide`, no axioms);
- general theorems: `class_supported_iff`, `refusal_monotone`,
  `no_inheritance`, `local_kinds`, `targets_required`, `time_accepted`;
- three C mutants each fail a named table;
- CBMC, on every input: `check_accept_total` (bounds, totality, the class
  and the union) and `check_accept_sound` (a supported edit satisfies
  every invariant, restated independently).

The validator calls no C library function: its string and date comparisons
are explicit bounded loops, which the model and CBMC read as written.

## Measurements added alongside the scorer

The existing metrics are kept unchanged:

| Measure | Definition |
| --- | --- |
| **Atomic edits** | every record expanded to one atom per target unit (ranges expanded): (operation, unit, old text, new text, time). Atomic precision, recall and exact match are invariant to grouping. |
| **Grouping versus omission** | a gold record not matched exactly is a *grouping error* when all its atoms occur among the accepted predictions' atoms, and a *genuine omission* when an atom is missing |
| **Selective risk** | incorrect accepted / accepted |
| **Acceptance coverage** | accepted / supported gold |
| **End-to-end coverage** | exact accepted / supported gold, and of all gold |

Incorrect accepted results, by severity:

| Severity | Fields |
| --- | --- |
| critical | a target, the operation, a temporal expression, or a spurious accepted edit |
| major | old or new text, `after`, sentence limits |
| minor | opening or closing words, `within`, source annex, stated result |
