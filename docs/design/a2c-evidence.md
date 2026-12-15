# A2c: evidence-carrying amendment records (design, approved with amendments)

Review of 2026-12-15: A2b failed qualification. Its validator accepts
evidence that is internally consistent but read wrongly from the text, and
45 critical errors reached acceptance on unseen legislation
(`docs/validation/a2b-heldout-errors-2026-12-15.md`).

The objective of A2c is that **every accepted amendment carries
independently checkable source evidence for each material assertion**, and
that **an independent verifier re-reads that evidence from the original
text**. A record is accepted only when the verifier and the acceptance
kernel agree.

Coverage may fall: reconstructing 60–70% of legislation reliably, and
naming the rest, is acceptable. Silently introducing a wrong date or target
is not.

Not in A2c: legislative reconstruction (A3, postponed), apart from the
canonical addressing it needs, which is brought forward.

The failure-to-invariant matrix for all 47 held-out errors is
`docs/validation/a2c-failure-invariant-matrix-2026-12-15.md`.

## 1. Architecture

```
original text ─┬─► segmenter, quotation analysis  (trusted dependencies, § 7)
               │
               ├─► CANDIDATE PARSER (src/amend) ──► candidate record + evidence spans
               │        untrusted: may be wrong                        │
               │                                                       ▼
               └─► INDEPENDENT VERIFIER (src/verify, new) ◄────────────┘
                     re-reads every evidence span from the text with its own
                     small grammars; never calls the parser's readers
                         │
                         ├── target binding      (governing-instrument witness, § 4)
                         ├── address completeness (canonical address, § 2)
                         ├── commencement coverage (typed selectors, § 3)
                         ├── operation consistency (operative witness, § 5)
                         └── quotation accounting (roles, § 5)
                         ▼
               ACCEPTANCE KERNEL (src/accept) ── pure decision over verified facts
                         ▼
               accepted record, with its verified evidence ─ or an explicit refusal and its reasons
```

- **The parser proposes.** It records, for each material assertion, the
  span it read it from. It may be wrong.
- **The verifier re-derives each assertion** from that span and the text
  around it, independently.
  - It does not trust the parser's values. It checks that its own reading
    of the cited span yields the same value.
  - It shares no reading function with the parser, only the trusted
    dependencies of § 7.
  - A disagreement is a refusal with both readings recorded.
- **The acceptance kernel** (today's `src/accept`, extended) decides from
  the verified facts only. It stays small, pure and total, for Lean.

### What an accepted record carries

| Assertion | Evidence the record carries | What the verifier re-derives |
| --- | --- | --- |
| target instrument | the span of the governing phrase, and its witness kind (cited outright; a declared short name, with its declaration's span; a parent's or ancestor's opening words) | the governing instrument under the title grammar (§ 4), and the declaration when it is a short name |
| target provision | the canonical address (§ 2), and the span of each designator ("11. §", "(5) bekezdés", "b) pont", "„…” alcím") | that every designator in the operative phrase is in the address, or in `within`, and that the address is well formed |
| operation | the span of the operative expression ("helyébe … lép", "hatályát veszti", "szöveggel lép hatályba", "egészül ki") | the operation from the operative-expression lexicon (§ 5); its scope |
| original text | the quotation span with role `old`, or the structural operation that has none | the quotation's role (§ 5) |
| replacement or inserted text | the quotation span with role `new` or `inserted` | the role; for an insertion, that the text opens with the new unit's label |
| effective date | the commencement clause's span, its selector set, and the selector that applies | the clause's selectors, the coverage of the carrier, and the uniqueness of the applicable clause (§ 3) |
| completeness | the list of material quotations and designators in the operation's scope, each with a role | that nothing material is unaccounted for (§ 5) |

## 2. Canonical hierarchical addresses (A2c.0, brought forward from A3)

An address is a typed path, not a string:

```
Address = Instrument key
        · Container*        Part(n) | Chapter(n) | Subtitle(n) | Book(n)
        · Section(n)?       "28/B", "6:519"
        · Paragraph(n)?     "4a"
        · Point(l)*         "c", "cd", "12", "3.1"
        | Annex(n) · AnnexPart(l)* · AnnexPoint(l)*
```

| Relation | Definition |
| --- | --- |
| containment `a ⊑ b` | `a`'s path extends `b`'s |
| sibling | same parent, different last label |

The ordering of labels follows the existing numbering rules.

- **Canonical string.** The current gold address grammar
  (`docs/gold-format.md`) is kept unchanged. A bijection maps an `Address`
  to and from it. The Lean Hungarian Law key form (`2/(1)/a`) is
  documented as an alternative rendering for differential checks (§ 8).
- **Source of carrier addresses.** The segmenter is a trusted dependency
  (§ 7). Address construction already succeeds in full or fails explicitly
  (`SEG_ADDRESS_FAILED`, A2b).
- **Completeness** (C5). Every structural designator the operative phrase
  names must be represented in the target address, or in `within` with the
  record unsupported. "11. § (5) bekezdésében" never yields `§ 11`; "3.7."
  never yields "3."; a subtitle named by its title never disappears.

## 3. Commencement by typed selectors (A2c.1, the highest priority)

### Selectors

A commencement clause yields a set of typed selectors with one time:

```
Selector = Whole                      "Ez a rendelet …"
         | Unit(Address prefix)       "a 92. § c) pontja", "a 168. § (1) bekezdése"
         | Range(from, to)            "a 3–6. §", "a 36–46. alcím"
         | Annex(n) [· part]          "az 1. melléklet"
Clause   = { selectors, time, except: set of clause references, span }
Time     = Date(d, hour?) | Relative(n days, from promulgation) | Event(text)
```

The selector grammar covers:
- lists ("a 2. §, a 10. §, a 12. § (2) és (3) bekezdése");
- ranges with suffixes;
- points and sub-points;
- subtitles, chapters and annexes;
- the instrument itself in every form ("Ez a rendelet", "E törvény", "A
  rendelet");
- lists placed after the verb ("2013. szeptember 1-jén lép hatályba … h)
  a 69. § (1) bekezdése");
- the general clause's exceptions ("– a (2)–(4) bekezdésben foglalt
  kivétellel –").

### Coverage and the applicable clause

| Term | Meaning |
| --- | --- |
| a selector covers an address | the address lies inside it (`⊑`, or in the range) |
| `Whole` | covers everything |
| the applicable clause for carrier `c` | of the clauses whose selectors cover `c`, the one with the most specific covering selector |

**A general clause** applies only to units not covered by its declared
exceptions.

**Refusal is mandatory when the time is not uniquely established:**
1. two clauses cover `c` at the same specificity with different times;
2. a general clause declares exceptions and any excepting clause cannot be
   read into selectors;
3. no clause covers `c`;
4. the applicable time is an `Event`;
5. the carrier's own content commences in parts (a clause naming "a 19.
   §-nak az … megállapító rendelkezése", already refused in A2b);
6. the date token lies inside a quotation, or outside the clause's own
   sentence (C6).

**The isolation property:** a clause naming `92. § c) pontja` cannot
establish the time of `92. § a) pontja`, because neither address contains
the other. This is exactly the failure of 20 of the 47.

The verifier re-reads every clause of the instrument outside quotations,
builds the selector sets with its own grammar, and recomputes the
applicable clause for the carrier.

**As implemented in step 2** (`a2c-step2-commencement-2026-12-15.md`):
- **Discovery accounts for every "hatályba"** outside quotations: a verb, a
  known noun or narrative form, or unreadable. An unreadable sentence leaves
  every date of the instrument unconfirmed.
- **Four guards make misreadings refuse:**
  - a designator word left unread in a subject;
  - an overflowing list;
  - a set-aside sentence naming the carrier;
  - a container selector the verifier cannot place.
- **A unit an exception names must hold a clause** the verifier read.
- **A uniquely established other date** yields a corrected candidate that
  goes through the whole kernel again.

## 4. Governing-instrument binding (A2c.2)

An instrument designation is a noun phrase:

```
Designation = [ "a/az" Title ] Core [ "(a továbbiakban: Name)" | "[a továbbiakban: Name]" ]
Core        = "YYYY. évi ROMAN. törvény" | "N/YYYY. (date) ISSUER rendelet|határozat" | Name "."
Title       = words "…ról/…ről" "szóló"     (the title of the following Core)
```

Rules:
- **A `Core` inside the `Title` of a following `Core` is referenced, not
  governing.** In "a 2011. évi LXXXV. törvény végrehajtásáról szóló
  343/2011. … Korm. rendelet", the decree governs and the law is
  referenced. The grammar handles nested titles ("… törvény egyes
  rendelkezéseinek végrehajtásáról szóló …").
- **The governing designation is the last `Core` before the operative
  phrase's designator chain** ("2. § (2) bekezdésében …", "a) …"). For a
  list item, it may lie in its parent's or an ancestor provision's opening
  words, never in a heading.
- **The witness is that designation's span.** A short name's witness is
  the declaration, bound to the `Core` it follows.
- **Refuse** when two designations compete and neither the title grammar
  nor the position decides.

**Independence from the scanner.** The verifier parses the designation with
its own grammar and compares the instrument key with the parser's. The
key's construction (issuer, number, year) is its own small function, under
differential tests against the scanner over the corpus.

## 5. Operation consistency and quotation accounting (A2c.3)

### The operative-expression lexicon (C4)

Each operation has its witnesses, and each witness its operation:

| Witness | Operation |
| --- | --- |
| "szövegrész helyébe … szöveg lép" | REPLACE_TEXT |
| "helyébe a következő rendelkezés/… lép" | REENACT |
| "a következő …-val/-vel egészül ki" | INSERT |
| "címe/címének helyébe … lép" | REPLACE_TITLE |
| "hatályát veszti" + whole units | REPEAL |
| "hatályát veszti" + "… szövegrész", or an "az „X” szöveg" deletion | REPEAL_TEXT |
| "szövegrész helyett … szöveggel lép hatályba", "… kiegészülve lép hatályba" | PRE_COMMENCEMENT_CHANGE |
| "nem lép hatályba" | CANCEL_COMMENCEMENT |
| "megsemmisíti", in a court decision whose object is an act's provision | ANNUL |

**Acceptance needs the record's operation to equal its witness's.**
Conflicting witnesses in one scope refuse.

### Quotation roles (C3)

Every quotation in the operation's scope is material, unless it lies in a
reference, a short-name declaration, or bracketed context words. Each
material quotation needs exactly one role:
- `old`;
- `new`;
- `inserted`;
- `deleted`;
- `quoted_title` (a unit named by its title);
- `embedded_reference`;
- `context` (opening or closing words).

The roles must be consistent with the operation:

| Operation | Roles required |
| --- | --- |
| REPLACE_TEXT | exactly one `old` and one `new` per pair |
| REPEAL_TEXT | `deleted` only |
| REPEAL | none; **an unexplained material quotation under a whole-unit repeal refuses** (res-0070, res-0131) |
| INSERT, REENACT | one `new` or `inserted`. A quotation whose headings or labels exceed the record's targets (several chapters inserted, a subtitle and a section in one quotation) must be split by role, or refused |

## 6. Formal properties (Lean, with correspondence to C)

Each property is stated on an abstract model in Lean, proved there, and
then connected to the C by tables exported from the real functions
(`decide`, no axioms), CBMC bounds, and differential tests. This keeps
three claims apart, as for CRust:
1. the abstract property;
2. the model–C correspondence;
3. the truth of the evidence (tested and measured, not proved).

| Property | Statement on the model | Correspondence |
| --- | --- | --- |
| scope soundness | an accepted time's applicable clause has a selector covering the carrier | coverage table over a finite address alphabet; CBMC on `cik_cover` |
| scope isolation | if a clause's selectors cover only `x`, and `x` and `y` are disjoint, the clause never establishes `y`'s time (siblings never inherit) | the same tables; a general theorem over all addresses |
| exception soundness | a general clause never applies to a unit that a readable exception covers; an unreadable exception refuses | resolution table |
| uniqueness | two covering clauses of equal specificity with different times refuse | table |
| target binding | the accepted instrument equals the governing designation's key; a designation inside a title is never governing | table over designation-chain shapes |
| quotation conservation | every material quotation in scope has exactly one role, and the roles fit the operation | table over role assignments |
| operation consistency | the accepted operation equals its witness's; conflicting witnesses refuse | lexicon table |
| determinism | the decision is a function of the evidence (and the text) | by construction; CBMC: two runs agree |
| kernel monotonicity | adding a refusal reason never yields acceptance | kept from A2b |
| evidence non-monotonicity (deliberate) | acceptance is **not** monotone in the evidence: a newly read clause or exception can invalidate an accepted time. Stated precisely below | Lean theorems and witnesses |
| non-vacuity | every acceptance path is reachable, with one witness per operation, selector kind and role | CBMC cover goals, and Lean examples |

**Monotonicity, precisely** (review of 2026-12-15: general acceptance
monotonicity would be unsound here). For a clause set `C`, a carrier `x`
and `resolve C x ∈ {time t, refuse r}`:
- **Frame.** If `c` neither covers `x` nor declares an exception covering
  `x`, then `resolve (C ∪ {c}) x = resolve C x`. Unrelated clauses change
  nothing.
- **Invalidation.** If `resolve C x = time t` through clause `a`, and `c`
  covers `x` at a specificity of at least `a`'s with a time other than
  `t`, then `resolve (C ∪ {c}) x ≠ time t`. A conflicting clause is never
  ignored.
- **Exception invalidation.** If `resolve C x = time t` through a general
  clause, and `c` adds an exception covering `x`, the result is not `time
  t` unless the excepting clause establishes the same `t`.
- **Witnesses of non-monotonicity.** Concrete `C`, `c`, `x` with `resolve C
  x = time t` and `resolve (C ∪ {c}) x = refuse`, one for each of the two
  invalidations. These show the theorems are not vacuous.
- **Refusal monotonicity (kernel).** Kept from A2b: over refusal sets only.

**Non-vacuity** is required for every material theorem: a Lean example
satisfying its hypotheses, and its conclusion's alternative also reached.
This follows the CRust lesson that a theorem with unsatisfiable hypotheses
proves nothing.

**Lean before C** (review of 2026-12-15). The commencement semantics is
written in Lean first and made executable (`#eval`). The production C
resolver follows it, and differential tests compare the two on generated
clause sets.

The commencement model is the first to be written: addresses as label
paths, selectors, clauses, and the applicable-clause function. It is small
enough for `decide` on bounded alphabets, and for induction on general
statements (isolation over all paths).

## 7. Trusted dependencies and shared assumptions (stated, not hidden)

| Trusted | Why | How it is checked |
| --- | --- | --- |
| UTF-8 extraction of the gazette (`repaired_text`) | the text both sides read | the extraction's own receipts |
| segmenter: unit spans and addresses | carrier addresses; the verifier does not re-segment | segmentation gold (precision and recall 1.0), explicit address failure |
| quotation analysis (`src/quote`) | quotation boundaries | its tests, gaps, formal area `quote` |
| date arithmetic (`cik_date_parse`, relative days) | dates | formal area `table`, tests |
| the instrument index (keys and promulgation dates) | instrument keys | the corpus manifest |

**Shared assumptions,** listed in the verifier's header and in the
qualification receipt:
- an address grammar common to the parser, the verifier and the gold;
- one reading of "szóló" titles;
- the operative-expression lexicon.

The verifier implements its grammars from these documents, without the
parser's code. Differential tests compare the two over the corpus, and
every disagreement is triaged.

## 7a. Assurance plan for the trusted dependencies (review of 2026-12-15)

The aim is to shrink what is trusted. Each dependency gets an independent
check that refuses on disagreement, and a receipt.

| Item | Dependency | Priority | Assurance | Step |
| --- | --- | --- | --- | --- |
| **S** | segmenter addresses | critical | **Independent address reconstruction.** For every carrier the verifier uses, `src/verify` rebuilds the label path from the text alone. It reads the labels that open the enclosing units: "N. §", "(n)", "x)", "n.". It never reads `seg_units`' addresses. Disagreement refuses (`AC_ADDRESS_FAILED`). Corpus differential, triaged | 1 |
| **Q** | quotation analysis | critical | **Independent delimiter and nesting checks.** For each quotation used as evidence, the verifier checks from the bytes that it opens with „ and closes with its own ”. The inner „ ” and » « must be balanced and properly nested in between. The quotation must not continue a previous one. Disagreement refuses. A Lean model of the balance check with table correspondence. Corpus differential against `src/quote` | 4 |
| **D** | date arithmetic (step 2: done for the verifier, formal area `civil`) | high | **Lean reference semantics** of the civil calendar and of relative days and months. **Exhaustive bounded comparison** against the C: every date 1990–2100 against offsets 0–400 days and 0–24 months, and every ISO string the parser emits | 2 |
| **I** | instrument index (step 2 finding: 13 keys name two texts, three of them distinct instruments, R/2026/EUM/1 by issuer folding EüM to EUM) | high | **Identity and uniqueness invariants**, checked by a tool with a receipt: each key is unique, well formed and stable across rebuilds; each promulgation date matches its gazette issue's date; no two instruments share a key; every key the verifier binds is in the index | 3 |
| **E** | extracted text | high | **Source mapping:** every record carries the SHA-256 of the text its spans index, so evidence is tied to one extraction. **Anomaly detection:** page-footnote markers, replacement characters, a broken hyphenation or "11 . §" spacing inside an evidence span refuse the record. res-0199-a is the known case | 4 |

The shared assumptions of § 7 remain shared: one address grammar, one
reading of "szóló" titles, one lexicon. They are written down once, in the
design, and each side implements them separately.

## 8. Lean Hungarian Law and Lexifina (studied; outside production)

`szilagyipal/lean-hungarian-law` models the structure of 2,048 Acts in
Lean 4, from the Lexifina snapshot `b98b5f0` of the consolidated NJT text.
It has:
- provision keys (`2/(1)/a`, headings as structural paths);
- citation resolution, with a corrections log.

Studied for:
- **Addressing.** Its hierarchy matches § 2's. Two lessons are taken from
  its corrections log:
  - an act named in a parent's opening words governs the points below;
  - an act's name is not reused past "Fejezet", "Rész", "Könyv", "Cím",
    "cikk" or "melléklet".
- **Independent regression material.** Its unresolved and ambiguous
  citation lists are a source of hard address cases.
- **Future differential validation.** It could check that a target address
  exists in the amended Act at an edition date. That is a target-existence
  test, independent of the parser.

**Kept outside the production chain and outside Git.**
- The snapshot is consolidated NJT text. NJT's terms forbid bulk
  download and building databases from it, and this project's rule keeps
  no NJT-derived content in Git.
- It would be used only as a local, uncommitted cache in a separate
  evaluation tool, with counts and hashes reported.
- Its repository code is MIT; its license field is unasserted.
- It covers Acts only, not decrees.

## 9. Measurement and gates

**Data.** The development gold, the A2 reserve and the whole A2b reserve
(ranks 1–314, and the sealed 315–360) are development data from now on.
So are both challenge suites. Their original results stay as made.

**Every evaluation reports:**
- by edit, by section, by instrument and by gazette issue;
- by failure class (the matrix);
- cluster-aware uncertainty: a bootstrap over sections and over
  instruments;
- collateral refusals and coverage losses against A2b, with a stratified
  audit of newly refused records;
- positive and negative controls for every new check.

**Gates** for the fresh held-out reserve, as engineering targets. Zero
observed errors on a finite sample does not establish zero risk.

| Measure | A2b | A2c gate |
| --- | ---: | ---: |
| selective risk | 16.6% | ≤ 2% |
| supported exact | 77.3% | ≥ 80% |
| incorrect accepted dates | 25 | 0 |
| incorrect accepted targets | 19 | 0 |
| incorrect destructive operations (repeal, re-enactment, text deletion or replacement) | present | 0 |
| known critical regression cases accepted incorrectly | 45 | 0 |

**The next reserve:**
- at least **1,000 supported edits** (about 1,050–1,100 sections at the
  A2b rate);
- drawn after the whole pipeline, scorer, gates and sampling design are
  frozen;
- at most one section per instrument, with gazette issues reported;
- edit-weighted and section-weighted results.

The pattern challenges stay separate.

## 10. Implementation plan, in order

| Step | Deliverable | Done when |
| --- | --- | --- |
| 1 | **Canonical addresses**: the typed `Address`, containment, the bijection to the gold grammar, and address completeness (C5) | unit tests; the gold set round-trips; the regression receipts are unchanged except for C5's refusals, which are audited |
| 2 | **Commencement selectors**: the clause grammar, selectors, coverage, exceptions, uniqueness, events, and C6 | the 25 date cases of the matrix corrected or refused; partial-commencement suite: 0 wrong accepted; the Lean commencement model with isolation, soundness and non-vacuity |
| 3 | **Governing-instrument binding**: the designation grammar, nested titles, witnesses, and C2 | the 11 title-chain cases corrected; corpus differential of the 5,401 title-chain carriers audited |
| 4 | **Quotation accounting and operation consistency**: roles, the lexicon, C3 and C4 | the deletion and operation cases refused or corrected; the 872 quoted repeals audited |
| 5 | **The independent verifier** (`src/verify`): separate code reading the evidence spans; the acceptance kernel over verified facts | parser and verifier disagreements triaged corpus-wide; mutation tests per check; positive and negative controls |
| 6 | **Formal**: Lean models of coverage, binding, roles and lexicon; table correspondence; CBMC; non-vacuity | the formal receipt, three claims apart |
| 7 | **Qualification on development data**: all regression sets, both challenge suites, the corpus differential | the gates on development data; then the freeze, and only then the fresh reserve |

Each step ends with:
- its controls;
- mutation tests;
- the regression and challenge measures;
- a receipt.

None tunes against a fresh reserve.

## 11. Review decisions (2026-12-15)

| Question | Decision |
| --- | --- |
| correct or refuse | **Correct only through independently established evidence.** When the verifier establishes a different date or governing instrument uniquely, it emits a new candidate, and the whole acceptance kernel runs on it again |
| "az „X” szöveg" | supported as a text deletion (REPEAL_TEXT, witness `szöveg`) when the operative expression, the target address and the quoted payload are all unambiguous. An unresolved quotation never turns a text deletion into a whole-unit repeal |
| chapter insertions | one record keeps both representations: the declared chapter range, and the full hierarchy of inserted chapters and their provisions. The scorer judges the operation's scope and the payload's extraction apart. A missing chapter is a substantive error |
| reserve | at least 1,000 supported edits, one section per instrument. Clustering is also recorded by gazette issue and by recurring legislative template. The stopping rule and the minimum number of independent instruments are pre-registered. A separately sampled negative population is kept |
| Lexifina | deferred until a separate provenance and reuse review. Its published structural approach is studied; no external consolidated text enters the implementation or evaluation pipeline |

**Three outcomes for every record:**
- `accepted_as_proposed`;
- `accepted_after_correction`: the original proposal is kept in the record
  beside the correction and its evidence;
- `refused`.

Precision and coverage are reported apart for corrected records, to show
whether correction adds a failure mode of its own.

**Order of work** (amended): canonical addresses (with item S), then the
commencement semantics in Lean, then the C resolver and selector grammar
(with item D). Each phase ends with:
- a signed commit;
- regression results (`tools/a2c_regress.py` over the 47);
- a collateral-refusal analysis;
- a receipt.

**Not before review:** no merge, no A2c tag, no fresh reserve until
development qualification and the freeze proposal have been reviewed. The
A2b freeze stays immutable.

**Gates** as § 9, each with confidence intervals and effective sample
sizes, under the frozen scorer and the predeclared method.
