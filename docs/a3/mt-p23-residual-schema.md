# Residual inventory schema (`cik-a3-residual/2`)

The residual inventory is written by `tools/mt_p23_residual.py build`. It holds no gazette text: only
provision addresses, instrument and carrier designations, blocker codes, issue ids, digests, and the
registry's own wording of the evidence required. Receipt: [mt-p23-residual.md](mt-p23-residual.md).

**Versions and compatibility.**
- `cik-a3-residual/1`: the first int4 build (2026-12-25), published in the data tree only.
- `cik-a3-residual/2`: adds `statute`, `provenance.profile_sha256` and `cause_view`, and takes the date,
  denominators and population rule from a statute profile. Every `/1` field keeps its name and
  meaning.
- `diff` and `check` read both versions. A `/1` inventory has no cause view. `diff` of the `/1` and
  `/2` int4 builds: 0 failures.
- A future change that renames or removes a field, or changes a field's meaning, takes a new major
  version, and `diff` must keep reading the previous one.
- The registry (`cik-a3-residual-registry/1`) and the profile (`cik-a3-residual-profile/1`) are
  versioned separately.

**Framing.** A counterfactual level is *the current defensible ceiling under the identified mechanisms
and available evidence*. It is not a measurement, and no intrinsic ceiling on reconstruction from the
gazette has been established.

## Inputs

| Input | What it is |
| --- | --- |
| `--a`, `--c` | the final (consensus) runs of modes A and C, opened through the run validator (`tools/a3_engine_config.py`); `--engine` also checks the consuming engine's digest |
| `--data` | the data tree; the profile's paths are relative to it |
| `--profile` | the statute profile (`cik-a3-residual-profile/1`, below) |
| `--index` | overrides the profile's instrument index (instrument -> issue id, source receipt) |
| `--fixed MODE=FILE` | overrides the profile's reference population of the fixed denominator (key `pop`: its changed units that are `det` or `undet`). With neither, the fixed population is the run's own changed live units |
| `--registry` | `docs/a3/mt-p23-residual-registry.json` (`cik-a3-residual-registry/1`, below) |
| `--check-static MODE=FILE` | optional: a static attribution (`ceil_static.py`, `mt_p23_dep` stage `att`); the build stops unless every provision's roots equal it |
| `--previous FILE` | optional: a previous inventory; the build then runs `diff` and exits 1 on a failure |

## The statute profile (`cik-a3-residual-profile/1`)

The tool names no statute. The profile does:

| Field | Meaning |
| --- | --- |
| `statute`, `name` | the consolidated instrument (Mt.: `TV/2012/1`) |
| `base_text_sha256` | the base texts accepted. Every run's manifest (`base.text.sha256`) must record one, or the build stops, so a profile cannot be applied to another statute's runs |
| `date` | the snapshot date (Mt.: 2026-12-31) |
| `population.rule` | `w5-ledger-v2` (the registered Mt. rule, `mt_p23_dep.population`), or `reference` (statute-agnostic: the reference population's changed flags, statuses from the run) |
| `index` | the gazette views' instrument index, relative to the data tree |
| `modes.M.fixed`, `modes.M.denominator` | the reference population file and its declared size. The build stops if they differ |

The Mt. profile is `docs/a3/mt-p23-residual-profile-mt.json`. A new statute (e.g. the Pp.) needs its
own profile and registry. It needs new code only if neither population rule fits.

## The blocker graph

Built with `mt_p22_own_breakdown`'s tracer at 2026-12-31, its edges recorded (`--graph-out`):

- **Nodes.** `U:<provision>` (a unit; `#title` for a title unit), `E:<event id>` (an event whose input was
  uncertain, i.e. a propagation), and roots: `H:` held event, `R:<event>:<refusal>` refused event,
  `Q:` same-date pair, `O:<top>@<origin>:<event>` ownership dispute (origin `payload` or `base`),
  `X:` untraced or unexplained.
- **Edges.** `[from, to, blocker code]`. A root has no outgoing edge.
- **Invariants (checked at every build, `GraphError` otherwise).** Every node is known, no edge leaves a
  root, the graph is acyclic, and every undetermined provision reaches at least one root. Its reached
  roots equal the tracer's own roots for it.

## Top level

| Field | Meaning |
| --- | --- |
| `schema` | `cik-a3-residual/2` (`/1` accepted by `diff` and `check`) |
| `label` | free label of the build (e.g. `int4-d3f3d02`) |
| `date` | 2026-12-31 |
| `framing` | the sentence above, from the registry |
| `statute` | (`/2`) the profile's instrument, name, accepted base texts, population rule and declared denominators |
| `registry` | the registry's schema and source |
| `routes` | the registry's routes (name, status, category, reason, evidence) as used for this build |
| `levels_defined` | the registry's counterfactual levels: level -> routes |
| `provenance.runs.{A,C}` | run name, `qualified`, manifest version and config, mechanisms, ledger (no paths), engine commit and tree, engine binary sha256, configuration record, manifest sha256, events sha256 |
| `provenance.registry_sha256`, `tool_sha256`, `validator` | digests of the registry and the tool; the validator's label (`qualified` or `legacy, not qualified`) |
| `modes.{A,C}` | below |
| `common` | the union of the fixed populations (520 at int4): per provision, each mode's status and fixed membership; `determined` per mode, `either`, `undetermined` per mode, `undetermined_outside_fixed` |
| `root_view` | per semantic root key, across modes: route, status, category, evidence required, issue; per mode its root ids (`rids`) and downstream provisions |
| `cause_view` | (`/2`) residual provisions by category and by independent root cause (below): `binding`, and `outside:<level>` for each level |

## `modes.M`

| Field | Meaning |
| --- | --- |
| `summary` | fixed denominator and determined count; undetermined; counts by category, status and binding route; `multi_root_earliest`; root counts; `unclassified_roots`; each level's resolved / determined / of |
| `population` | every changed provision -> status at 2026-12-31 (`det`, `undet`, `dead`, `absent`) |
| `fixed_population`, `fixed_source` | the fixed denominator's provisions; the reference file's name and sha256 |
| `provisions` | per undetermined changed provision (below) |
| `roots` | per root id (below) |
| `events` | the propagation events of the graph: instrument, carrier, date, issue, semantic key `E|instrument|carrier` |
| `levels` | per level: routes, resolved provisions of the fixed population, count |
| `untraced` | events whose propagation had no traceable root (empty at int4) |

**A provision** (`provisions[u]`):

| Field | Meaning |
| --- | --- |
| `provision`, `mode`, `in_fixed_population` | |
| `undetermined_dates` | `[from, to]` spans of consecutive grid dates at which its state is undetermined |
| `chains` | up to 8 shortest paths `U:u -> (E:...)* -> root` |
| `roots` | every root it reaches (the transitive closure) |
| `earliest_root` / `earliest_roots` / `earliest_date` | the earliest unresolved dependency: the reached root whose date comes first (an event's effective date, else its promulgation; a base dispute is dated `0000-00-00`). With several at that date, `earliest_root` is null and `earliest_roots` lists them all. There is never a silent choice |
| `requirements` | one item per reached root, plus revealed items (below). Each item has `root`, `root_key`, `via` (`root`, `cut` or `revealed`), `route`, `status`, `category`, `reason`, `evidence_required`; a cut item also has `cut_event` and `alternative` (the root's own item). A revealed item has `behind` and `revealed_by` |
| `status` | the worst status among its requirements (the order is implemented, approved-unimplemented, deferred, none-known) |
| `category` | the category of the binding items (those of the worst status); if they differ, the hardest wins: source_acquisition, legal_interpretation, evidence, engineering. `categories` lists all |

**A root** (`roots[r]`): `rid`, semantic `key`, `kind`, tracer `code`, `refusal`, instrument, carrier, op,
top, origin, event, `date`, `issue`, `source_receipt`, `hold`, tracer `classes`; the registry's default
`route`, `status`, `category`, `evidence_required`, `reason` and per-provision `unit_routes`;
`downstream` (every undetermined provision that reaches it) and `downstream_n`; `earliest_for`, the
provisions for which it is (one of) the earliest.

**Semantic keys** are stable across heads and modes, unlike event ids:
`kind|instrument|carrier` (carrier normalised to `§ N ...`), plus `|top` for an ownership root and
`|refusal` for a refusal. A base dispute is `O|base|top`. A propagation event is `E|instrument|carrier`.

## `cause_view` (`/2`)

`cause_view.binding` counts each provision's binding items, those of its worst status.
`cause_view["outside:<level>"]` counts the items whose route is outside the level; a provision with none
is resolved there and left out. For each scope:

- `provisions`: per mode, the provisions counted.
- `causes`: the number of independent root causes over all categories. A cause is a semantic root key,
  or the cut event for a cut item.
- `joint`: per mode, the provisions with more than one cause, and their causes.
- `categories.CAT`:
  - `provisions` per mode;
  - `causes`, `shared_causes` (binding more than one provision in a mode) and
    `single_provision_causes`;
  - `by_cause[]`, each with `cause`, `route`, `status`, `via`, `evidence_required`, `provisions` per
    mode, `n`, `shared` and `both_modes`.

A jointly caused provision is counted under each of its causes' categories, so category provision
counts can sum to more than the residual. Roots are counted as well as provisions, which shows
whether a residual is one cause with many provisions or many single-provision causes.

## The registry (`cik-a3-residual-registry/1`)

| Field | Meaning |
| --- | --- |
| `routes.NAME` | `status` (implemented, approved-unimplemented, deferred, none-known), `category` (engineering, evidence, legal_interpretation, source_acquisition), `reason`, `evidence` (the general evidence required), `name` |
| `roots[]` | `key`, optional `modes`, `route`, optional `unit_routes` (provision -> route: a property measured per provision, e.g. value invariance across owners), `evidence` (the specific evidence for this root) |
| `cuts[]` | a propagation event (`E|...` key, `modes`, `route`) whose resolution breaks every path through it. A root reached only through cuttable events takes the cheaper of the cut and its own route (status first, then category, engineering cheapest) |
| `revealed[]` | a root that a counterfactual replay exposed behind a static root (`behind`), for the listed `units`: `key`, `modes`, `route`, `unit_routes`, `source`, `evidence`. It is added to those provisions' requirements, marked `via: revealed` |
| `levels` | level -> routes. A provision of the fixed population counts at a level when every requirement's route is in it |

A root the registry does not name is **unclassified**: route null, status none-known, category
`unclassified`. It is listed in `summary.unclassified_roots` and never guessed.

## `diff` (`cik-a3-residual/1/diff`): residual conservation

`mt_p23_residual.py diff --previous P --new N` (or `build ... --previous P`), per mode:

| Field | Meaning |
| --- | --- |
| `newly_determined` | count of provisions `det`/`dead` in N and not in P (changed population) |
| (output schema) | `cik-a3-residual/2/diff` |
| `reconciled[]` | each newly determined provision of P's residual, every one of whose P requirements has a route with status `implemented` in N's `routes`: `previous_earliest_roots`, `previous_root_keys`, `downstream_recovery` (true when one of its roots had more than one downstream provision), `requirements` with `new_status` |
| `unreconciled[]` | the rest, with `why`: not in P's residual (or not in P's population), or a required route not implemented in N (named) |
| `newly_undetermined` | `undet` in N, determined in P |
| `left_population`, `entered_population` | changed-population membership changes |
| `roots_resolved`, `roots_new` | semantic root keys in P only, in N only |
| `roots_changed_classification` | keys whose route, status or category changed |
| `failures` | unreconciled + newly undetermined, over the modes. Exit 1 when non-zero |

## `check`

`mt_p23_residual.py check INV` re-checks an inventory's invariants: the schema; provisions equal the
undetermined fixed population; every provision has a root; exactly one earliest root or an explicit
list; earliest roots among its roots; each provision in its roots' downstream sets; statuses and
categories from the vocabularies; no local path anywhere.
