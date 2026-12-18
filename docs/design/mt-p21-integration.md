# A3 Phase 2.1 integration: combining the corrections (2026-12-18)

Branch `feat/a3-p21-integration`, from `fix/a3-p21-ledger` (2b937fc). Merged in the plan's order:
base (correction 4), ownership (1), payload (2-3), mode C driver (5-6), destructive scope (typed
operations), Mth. timing (investigation), design. `fix/a3-p21-typed` is not merged yet.

This note records every place where the combination needed a decision, and every statement of
the model that had to change. The rule was to combine the branches' semantics, never to drop
one side.

## 1. The model (`formal/lifecycle`)

The combined model holds ownership (`Frag`, `initO`, `ex`, `fullDet`, `PE.own`), the typed
operations (`annulText`, the untyped `unitWithOld`, the refusal `scope`) and, engine-side only,
the payload boundaries and compounds (the driver builds its payloads itself; no Lean change).

| Point | Ownership branch | Scope branch | Combined |
| --- | --- | --- | --- |
| Encoding of op 8 in the tables | a re-enactment with a shape payload (`shPay`) | AnnulText | AnnulText is 8 and the untyped end 9 (they are `ap_op` numbers, fixed); the shape re-enactment, a driver-only encoding, is 10 |
| `lifeOp` | reenact, repeal, annul, commence, replaceTitle | (no `lifeOp`) | also `unitWithOld`: the C classes an ANNUL or REPEAL carrying words by its operation number, an end, so it needs only its target's existence; it is then refused `scope`. Without this the `own` rows of an ANNUL with words on a disputed unit would disagree (model `input`, C `scope`) |
| `preOp` | | refuses `illScoped` first | unchanged: `ready` (ownership) comes before `preOp`, in the model and in the C |
| Refusal codes (C) | | `scope` = 8 (fixed by the model) | `context` 7, `scope` 8, then the payload branch's C-only `boundary` 9 and `compound` 10 (they were 8 and 9 on their branch; they are reported by name, so no output changes) |

**Statements restated** (each only syntactically, for the combined structures):
- `witness_scope`: the engine's unit report `AU` has the field `ex` and a payload entry `PE` the
  field `own` (ownership); the witness values gain `ex` (true where `det` is) and `own := none`.
  The facts witnessed are unchanged.
- `eff_life_local`, `eff_x_self`, `pre_local`, `replacement_resolves`: their case splits gain the
  constructors `annulText` and `unitWithOld`, and the `simp` sets the definition `illScoped`
  (and, after the container correction, `unplacedEnd` and `unplaced`). No hypothesis or
  conclusion changed.
- `run_scope_attributed`, `run_text_life`: stated, as on the scope branch, for `run`, which is
  `runO` with no ownership input on the combined model.

Every other theorem of both branches is proved over the combined model with its statement
unchanged.

**New in the combination.** The `own` rows gain five templates per shape (840 rows, were 560):
AnnulText and DeleteText of the words in question on the chain's last descendant, AnnulText of
them on the list's unit (the whole subtree), AnnulUnit of the last descendant, and an ANNUL
carrying the words (untyped). The witness `witness_scope_owner` states the outcomes.

## 2. The C engine

- **Payload parts carry ownership.** The payload branch's `add_unit` (one unit found by
  `cik_ap_payload_bounds`, split by `cik_ap_split`) sets each part's `own`/`own_n` from the
  splitter's ownership, as ownership's `split_payload` did.
- **Compounds read existence.** `compound_heads` reads the subtitle's and the headed sections'
  existence (`ex`), not their values: a re-enactment reads only lifecycles (`lifeOp`), and a
  section that only may own disputed closing words has a known lifecycle.
- **One `lower_at`.** Both branches added the same helper to `split.c`; one copy is kept.
- **Outputs.** `amend-apply` states gain `existence_determined` (ownership's `ex`), which the
  scope census reads (below). `--payloads` prints each part's ownership.

## 3. Tools

- **Mode C driver.** The modec branch's `build()` carries the base branch's fidelity layer and the
  scope branch's typed conversion. `--types typed` and `--annul-words text` are two mappings of
  one annulment of words and are refused together. A recovered label's byte span is always in the
  original view file (mapped back through the fidelity layer's insertion map and checked against
  the file), with the corrected view's character span beside it.
- **The scope census and ownership.** The census's uncertainty-clearing rule (rule 6) read "the
  target's existence was determined" from `own_determined`. A possible owner of disputed words
  has its existence determined and its own text not, so every re-enactment resolving one was
  flagged `clearing_unqualified` (7 in A and B, 8 in C on the ownership engine's runs). It now
  reads `existence_determined`, falling back to `own_determined` for states without the field.
  Control N9 in the self-test.

## 4. Status at the merge commit

The C side is checked (make check, the 53 apply mutants, the scope mutants 14/14 on real data,
the registered event digests A `4f39f8e7…`, B `54bdcabf…`, C `72540d86…` and the typed ones
`8085d82a…`, `ff653745…`, `5a850307…`). The combined table (2,215 rows) is exported; its Lean
check, the differential and the C mutants are run one job at a time under the shared lock and
recorded in the integration receipt, with the interaction checks.

## 5. The typed-uncertainty merge (correction 7, `fix/a3-p21-typed` b3c00f6)

Merged last, after the container correction. The branch starts from ownership (ade692e); every
other branch's semantics is kept.

| Point | Typed branch | Combined |
| --- | --- | --- |
| `textOp` | its own `textOp`: ReplaceText, DeleteText (content completions and occurrence refusals keep lifecycles) | renamed `wordOp` and extended with AnnulText (an operation on words); the scope branch's `textOp` (also ReplaceTitle, for `text_existence_frame`) keeps its name. `coOp`, `coKeep`, `refKeep`, `coAlt` use `wordOp` |
| C `text_op` | REPLACE_TEXT or REPEAL_TEXT, not of a title | every type of class `AP_CL_TEXT` (with ANNUL_TEXT), not of a title |
| `mark_group` | `ev_covers` with the keep rule (`markK`) | `st_covers` (compounds, container members) with the keep rule; `keep_held` and `keep_refused` read the units an event covers through `st_covers` too |
| Event, report | `co`, typed status, K items | kept; the `mem` rows print and check them (`encRunMem` gains `encTS`, `parseMem` the K items) |
| Typed rows | pairs of 14 templates | pairs of 15, with AnnulText (225 and 60 rows) |
| Design doc | its notes as § 12 | § 14 here (§ 12 is the typed operations, § 13 container membership); the dated typed receipt keeps its own numbering |

Proof changes for the combination (no statement changed): `eff_text_x`, `coAlt_self`,
`coKeep_x` gained the AnnulText case; `scope_attributed` reads `markK_v` where the typed
`estepG` marks held and refused groups with `markK`.

