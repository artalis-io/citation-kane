# Citation Kane: scope and design

Draft, 2026-12-12. Status: proposed, not yet implemented.

Citation Kane is a C11 library that finds citations of Hungarian law in text,
resolves each one to a canonical provision address, and checks it against a
dated legislation source that the caller supplies: does the provision exist,
was it in force on a given date, and does a quoted text match. It holds no law
texts itself.

## 1. Why

Legal documents cite provisions constantly, and the citations go wrong in
predictable ways: a provision that does not exist, one repealed before the
document's date, a quote from an outdated wording. Catching these needs no
model and no judgement, only an exact parser and a dated source. That makes it
the most trustworthy first check in the Artalis legal pipeline, and the
provision addresses it produces are what retrieval (Xlm Rose), judgement
(Jev Bush) and synthesis (Inkleberry Finn) later cite.

## 2. Place in the stack

```text
document text ──► Citation Kane: find + resolve ──► citations with addresses
                          │
                          ▼ check (exists, in force on date, quote)
                  caller's source (Hull: dated provision store)
```

- **Citation Kane computes; the application stores.** As in Xlm Rose, storage,
  fetching, provenance and the user interface belong to Hull. The dated
  provision store is prototyped in `docintel-qualification` and lands in Hull
  as a shared read-only SQLite database.
- **Sources of law** (see `docintel-qualification/licences/legislation-sources-2026-12-12.md`):
  Magyar Közlöny and EUR-Lex. Not the Nemzeti Jogszabálytár, unless MKIFK
  grants permission.

## 3. Scope

### In scope for version 1

**Instruments cited**, in the forms set by the drafting decree,
61/2009. (XII. 14.) IRM rendelet (Jszr.), § 21:

| Instrument | Example |
| --- | --- |
| Fundamental Law | `az Alaptörvény` |
| Act | `a Polgári Törvénykönyvről szóló 2013. évi V. törvény` |
| Government decree | `338/2011. (XII. 29.) Korm. rendelet` |
| Ministerial and other decrees | `5/2019. (III. 13.) IM rendelet` |
| Resolution or decision | `1383/2026. (XI. 24.) Korm. határozat`, `14/2014. (V. 13.) AB határozat` |
| Local government decree | `…/2020. (….) önkormányzati rendelet`: recognised; resolution needs the issuer, so usually reported as partial |

**Short titles and abbreviations:**
- common abbreviations (`Ptk.`, `Mt.`, `Pp.`, `Btk.`, `Infotv.`, `Ákr.`) from a
  versioned table that carries **validity periods**: `Ptk.` meant 1959. évi IV.
  törvény before 15 March 2014 and 2013. évi V. törvény after. Resolution
  takes the document's date;
- short titles a document defines for itself: `(a továbbiakban: Vtv.)` and
  `(a továbbiakban együtt: …)` (Jszr. § 5).

**Self-references and context:**
- `e törvény`, `e rendelet`, `a jogszabály` (Jszr. § 18(4)) resolve to the
  instrument the text belongs to, when the caller says which;
- a bare unit reference such as `a 12. § (3) bekezdése` resolves within the
  current instrument (Jszr. § 18(3));
- one instrument applies across a list: `az Mt. 68. §-a és 69. §-a`.

**Units and their notation** (Jszr. §§ 36–49):

| Level | Notation |
| --- | --- |
| könyv, rész, fejezet, alcím | ordinal words, Roman or Arabic numerals |
| szakasz (§) | `12. §`, inserted `12/A. §`, book form `6:519. §` (Ptk.) |
| bekezdés | `(2) bekezdés` (never abbreviated, Jszr. § 45) |
| pont | `a) pont`, `3. pont` |
| alpont | `aa) alpont`, a letter under a numbered point, or a number (`a) pont 24. alpontja`) |
| cikk | the Alaptörvény and EU acts: `XV. cikk`, `B) cikk`, `6. cikk` |
| melléklet | annexes: `2. melléklet`, an EU act's `I. melléklete`, points under an annex (`5. mellékletének 24. pontja`), and an annex before its instrument (`1. melléklet az 1383/2026. (XI. 24.) Korm. határozathoz`) |

Real text adds forms the drafting decree does not list: a point directly
under a section (`116. § d) pontja`), inserted paragraphs (`(6a) bekezdés`),
and a suffix on a higher unit (`68. §-ának (2) bekezdése`). A paragraph or
point cited without its section (`a (2) bekezdésben`, `a szerződés 3. pontja`)
is not reported: it refers to the surrounding section or to the document
itself. Section headings and paragraph labels at the start of a line in
statute text are structure, not citations.

**Grammar around units:**
- Hungarian case and possessive suffixes on the last unit: `§-a`, `§-ának`,
  `§-ában`, `bekezdésének b) pontja`. Jszr. § 19(1) allows them only there, so
  they are a closed set;
- ranges with a hyphen or en dash: `a)–c) pontja`, `12–15. §` (Jszr. § 19(3));
- lists with `,`, `és`, `valamint`, `illetve`, `vagy`, on one level
  (`a), b) és d)–g) pontja`) or across chains (`27. § (1) bekezdése és 70. §
  (2) bekezdés d) pontja`, `96. § (3) bekezdés b) pontjában, valamint c)
  pontjában`). A list closes with a conjunction: a single unit after a bare
  comma is a new clause (`…n) pontjában, a 10. § tekintetében`).

**EU acts inside Hungarian text:** recognised and typed (`EUMSZ`, `EUSZ`,
`(EU) 2016/679 rendelet`, `2019/1024/EU irányelv`) and mapped to a CELEX
number where the form is unambiguous. Deeper resolution is version 2.

**The check API:** for each resolved citation and a date, ask the caller's
source whether the provision exists, whether it was in force on that date,
and whether a quote matches the text then in force (§ 7).

### Out of scope for version 1

- Storing, fetching or consolidating law texts (Hull and its ingestion).
- Court decisions (`BH 2020.123`, Kúria case numbers): after version 2.
- Parsing amending provisions (`helyébe a következő rendelkezés lép`,
  `hatályát veszti`): **version 2**, needed to build our own consolidation
  from Magyar Közlöny.
- Judging whether a clause complies with a provision (Jev Bush).
- OCR, PDF extraction, English-language citations, non-Hungarian national law.

## 4. Data model

### Instrument identifier

A canonical, ELI-shaped key, so it maps onto the NJT ELI scheme and onto
EUR-Lex:

| Instrument | Canonical key | ELI path (to verify) |
| --- | --- | --- |
| 2013. évi V. törvény | `TV/2013/5` | `eli/TV/2013/5` |
| 338/2011. (XII. 29.) Korm. rendelet | `R/2011/KORM/338` | `eli/R/2011/KORM/338` |
| 5/2019. (III. 13.) IM rendelet | `R/2019/IM/5` | `eli/R/2019/IM/5` |
| Alaptörvény | `ALAPTV` | `eli/Alaptv` |
| (EU) 2016/679 rendelet | `EU/32016R0679` | CELEX |

The forms come from the examples on the NJT ELI page. The type and issuer
codes still need checking against its code lists (`/eli/tipuskodok`,
`/eli/kibocsatokodok`) before they are fixed.

### Provision address

`instrument + unit path`, the path being levels from the section down:
`TV/2013/5 § 6:519 (1) b)` → section `6:519`, paragraph `1`, point `b`.
Section labels are normalised (`6:519`, `12/A`). Structural units above the
section (rész, fejezet) are kept when cited but are not needed to identify a
section (Jszr. § 20(2)).

### Citation result

One record per citation found:

- byte span in the caller's UTF-8 text, and the matched text;
- one address, or several for a range or list (ranges kept as ranges, not
  expanded, since the scanner does not know what lies between);
- status: `resolved`, `partial` (instrument unknown, units known),
  `ambiguous` (several readings, all returned), `unresolved`;
- diagnostics: which rule matched, which abbreviation or short title was used,
  what context was assumed.

The parser never guesses silently. When context is missing it reports
`partial` and says what it needs.

## 5. Processing pipeline

1. **Input:** UTF-8, validated. Spans always refer to the original bytes.
2. **Normalisation view:** a read-only view folding the variants seen in real
   text (non-breaking spaces, `§` spacing, hyphen, en dash, minus, typographic
   quotes, and `õ`/`û` for `ő`/`ű` in older PDFs), with a map back to
   original offsets.
3. **Lexer:** numbers, Roman numerals, `§`, parenthesised numbers, point
   labels `a)` / `aa)`, the date part `(XII. 29.)`, dotted abbreviations, words
   with their suffixes.
4. **Grammar:** a hand-written deterministic parser over tokens, one
   production per Jszr. form, with explicit limits on lookahead, list length
   and nesting. Linear in the input, with a stated bound.
5. **Resolver:** applies the abbreviation table (by date), the document's own
   short titles (a first pass collects `(a továbbiakban: …)` definitions),
   and the caller's context (current instrument, document date).
6. **Check** (optional): calls the caller's source for each address.

Unknown abbreviations are not errors: the parser reports the citation as
`partial` with the abbreviation, so the caller can extend the table.

## 6. Abbreviation table

- A data file (strict JSON), `data/abbreviations.json`, compiled into the
  library: `tools/gen_abbrev_builtin.py` turns its sourced entries into
  `src/scan/abbrev_builtin.h`, and `make check` fails when the two differ.
  Callers add entries, or replace the built-in table, as an array in
  `cik_options` (decision 6).
- Each entry: abbreviation, instrument key, valid-from, valid-to, source.
- Built and maintained by a `tools/` script from the acts' own
  `(a továbbiakban: …)` definitions in Magyar Közlöny, plus a reviewed
  hand-made list of generally known abbreviations (`Ptk.`, `Btk.`). Each entry
  records where it came from.

## 7. Check API

The caller implements a small source interface; Citation Kane calls it
(`include/cik.h`, C4):

```c
typedef struct {
    size_t struct_size;
    void *user;
    /* Look up one address ("TV/2013/5 § 6:519 (1)") as on date (YYYY-MM-DD).
       Fills *out and returns CIK_OK; any other status aborts the check. */
    cik_status (*lookup)(void *user, const char *address, const char *date,
                         cik_provision *out);
} cik_source;
```

`cik_provision` reports whether the provision exists (`FOUND`, `NOT_FOUND`,
or `NO_DATA` when the source cannot say), the in-force interval containing
the date or else the nearest one (inclusive ends, `NULL` for open), and a
borrowed span of its text as in force on that date. The library decides
whether the date lies in the interval, and validates every result: an
unknown existence value, a malformed or inverted interval, or text that is
not UTF-8 fails the call rather than producing a verdict. The verdicts:

| Verdict | Meaning |
| --- | --- |
| `CIK_VALID` | exists and in force on the date; quote, if any, matches |
| `CIK_NO_SUCH_PROVISION` | the instrument or unit does not exist |
| `CIK_NOT_IN_FORCE` | exists, but not in force on the date (with the interval) |
| `CIK_QUOTE_MISMATCH` | in force, but the quote differs (with the first difference) |
| `CIK_UNCHECKED` | the citation was not fully resolved, or the source lacks the data |

Quote comparison is exact after a documented normalisation: whitespace runs
(including no-break and thin spaces) are one space and trimmed at the ends,
quotation marks and dashes are unified, `õ`/`û` read as `ő`/`ű`, soft
hyphens and zero-width spaces are dropped. Anything else counts as a
difference, case included. A quote matches when it occurs in the provision's
text; an ellipsis in the quote (`…`, `...`, `[…]`, `(…)`) stands for omitted
text, and the parts around it must occur in order (decision 9). One pair of
quotation marks around the whole quote is ignored (`„…”` as cut from a
document); marks inside it count. A mismatch
reports the end of the longest part of the quote found, as byte offsets into
the quote and the text. Matching is linear (KMP per part, the text scanned
once); quotes are limited to 1 MiB (`CIK_MAX_QUOTE_BYTES`), texts to
`CIK_MAX_TEXT_BYTES`.

A citation's verdict combines its targets (both ends of a range), the most
definite finding first: `NO_SUCH_PROVISION`, then `NOT_IN_FORCE`, then
`UNCHECKED` (no data), then the quote. The verdict names the target it is
about. A quote is compared with each single-provision target and matches if
one contains it; it is not compared with a range (`UNCHECKED`, reason
`range`), and if a candidate target has no text the verdict is `UNCHECKED`
(`no_text`) rather than a mismatch. Partial, unresolved and ambiguous
citations are `UNCHECKED` without asking the source. `cik_check_address`
checks one address the caller already has.

Hull implements `lookup` over its SQLite store. The tests and
`cik-scan --source` implement it over a small tab-separated fixture
(`cli/file_source.h`, `test/fixtures/check_source.tsv`), whose instruments
and texts are invented.

## 8. Public API sketch

Prefix `cik_` / `CIK_`. `ck_` is taken by Concurrency Kit and `cs_` by the
Capstone disassembler.

```c
cik_status cik_context_create(const cik_options *opts,   /* allocator, abbreviations */
                              cik_context **out);
cik_status cik_scan(cik_context *ctx, const char *text, size_t len,
                    const cik_scan_options *opts,   /* instrument, date */
                    cik_result **out);
size_t     cik_result_count(const cik_result *r);
const cik_citation *cik_result_get(const cik_result *r, size_t i);
cik_status cik_check(const cik_context *ctx, const cik_source *src,
                     const cik_citation *c, const char *date,
                     const char *quote, size_t quote_len,  /* NULL, 0: none */
                     cik_verdict *out);
cik_status cik_check_address(const cik_context *ctx, const cik_source *src,
                             const char *address, const char *date,
                             const char *quote, size_t quote_len,
                             cik_verdict *out);
void       cik_result_free(cik_result *r);
void       cik_context_free(cik_context *ctx);
```

A context is immutable after creation and may be shared across threads. Each
scan owns its result. There is no global state.

## 9. Engineering contract

Inherited from Xlm Rose's `AGENTS.md`, adapted:

- C11, opaque handles, `struct_size`-versioned options, explicit status
  returns, thread-local error text.
- Injected allocator; checked arithmetic; no process exit, stdio, environment
  reads or assertions on input in `src/`.
- Bounded work: maximum input length per call, maximum citation length, list
  and nesting limits, all documented and tested at the boundary.
- No runtime dependencies. Python only in `tools/`, never at run time.
- Gates: `make check`, `gates`, `lint`, ASan + UBSan, TSan, libFuzzer on
  the scanner and the check (the abbreviation table is compiled in: decision
  6), ABI fixture, install check, CBMC; CI on Linux, macOS and Windows
  (MinGW-w64; MSVC not yet).
- Formal (`formal/`, `make formal-check`):
  - CBMC on the lexer and table bounds: UTF-8 validation, date parsing, the
    table search, the text view, quote normalisation and matching;
  - Lean models of the Roman numerals, the calendar check and the quote
    matcher, tied to the C by exported tables and C mutants
    ([receipt](../validation/formal-lean-2026-12-13.md));
  - a model of the suffix and range grammar waits for version 2's amendment
    grammar.
- No law texts, corpora or fixtures from restricted sources in Git. Test
  fixtures are synthetic or from Magyar Közlöny, with their source recorded.

## 10. Evaluation

| Set | Source | Measures |
| --- | --- | --- |
| Synthetic | generated from the grammar plus hand-written edge cases | every production, suffix, range and list form |
| Amending acts | Magyar Közlöny: amending provisions cite units exactly, so they label themselves | recall and resolution accuracy on real text |
| Negatives | text with `§`, years and numbers that are not citations (`2013. évi bevétel`) | false positives |
| Practitioner | the legal questions and answers in `docintel-qualification`, rebuilt on clean sources | end-to-end usefulness |
| Check | fixture source with known repealed and amended provisions | each verdict, including boundary dates |

### Measures

Scored per set by `tools/score.py` (C1), citation by citation:

- **Span precision and recall:** a reported citation matches a gold one when
  the byte spans are identical. Reports in negative records count against
  precision.
- **Resolution accuracy:** of the matched citations, the share whose status
  and targets (or alternatives) equal the gold exactly.
- **Wrong confident answers:** reported `resolved` with any target that
  differs from the gold, or `resolved` where the gold is `partial` or
  `ambiguous`. Counted over every reported citation, matched or not.

### Gates for version 0.1.0 (C5)

| Set | Span precision | Span recall | Resolution accuracy | Wrong confident answers |
| --- | --- | --- | --- | --- |
| Synthetic | 1.00 | 1.00 | 1.00 | 0 |
| Edge cases | every case passes, except those waiting for an abbreviation source (receipt) | | | 0 |
| Magyar Közlöny sample | ≥ 0.98 | ≥ 0.95 | ≥ 0.97 | **0** |

The synthetic set comes from the grammar, so anything short of perfect is a
bug. The Magyar Közlöny thresholds leave room for real-text oddities the
grammar has not met. Wrong confident answers have no allowance anywhere: a
wrong but confident answer is worse than `partial`. A gold set may be
corrected only with a recorded reason, never to make a gate pass.

Milestones before C5 measure and record these numbers in their receipts
without gating on them: C1 covers instrument identifiers only, so its
receipt reports the measures restricted to instrument keys.

## 11. Milestones

| # | Milestone | Done when |
| --- | --- | --- |
| C0 | Gold sets and corpus tools | **Done** 2026-12-13: synthetic generator, 35 edge cases, 115-record Magyar Közlöny sample, abbreviation table, gates ([receipt](../validation/c0-gold-sets-2026-12-13.md)) |
| C1 | Instrument citations | **Done** 2026-12-13: acts, decrees and resolutions, Alaptörvény, EU forms; precision 1.000 on every set, fuzzed ([receipt](../validation/c1-instruments-2026-12-13.md)) |
| C2 | Units | **Done** 2026-12-13: §, bekezdés, pont, alpont, cikk, melléklet, structure, book form, `/A`, suffixes, ranges, lists; bare units with the context instrument; span precision 1.000 and no wrong confident answers on every set ([receipt](../validation/c2-units-2026-12-13.md)) |
| C3 | Resolution | **Done** 2026-12-13: dated abbreviation table compiled in, caller entries, document short titles, self-references, carrying within a sentence, ambiguity; precision and recall 1.000 and no wrong confident answers on every set ([receipt](../validation/c3-resolution-2026-12-13.md)) |
| C4 | Check API | **Done** 2026-12-13: source interface, five verdicts with boundary dates, quote comparison with normalisation and ellipses, fixture source, `cik-scan --source`, fuzzed ([receipt](../validation/c4-check-2026-12-13.md)) |
| C5 | Hardening | **Done** 2026-12-13: version and shared library with an exact export list, ABI fixture, install with C/C++/pkg-config consumers, gates target, lint, ASan/UBSan/TSan/libFuzzer, CBMC bounds proofs, CI workflow, independent audit fixed; 0.1.0 ([receipt](../validation/c5-hardening-2026-12-13.md)) |
| C6 | Hull integration | in Hull: source over the provision store, check results in the pipeline |

## 12. Decisions and open questions

Decided on 2026-12-12:

1. **Licence:** Apache-2.0, like Xlm Rose.
2. **Shared code:** copy from Xlm Rose with the source recorded: strict UTF-8,
   strict JSON, the injected allocator and error handling. The code is renamed
   to `cik_`. `THIRD_PARTY.md` (or a `PROVENANCE.md`) records each copied file,
   the Xlm Rose commit and the changes made. The JSON parser's Lean and CBMC
   models come with it. A shared foundation library is not started yet:
   reconsider when a third sibling needs the same code.
3. **Known-abbreviation list:** maintained by Claude. Each entry cites a
   primary source, either the act's own `(a továbbiakban: …)` definition in
   Magyar Közlöny or another public text. An entry without one is marked
   unverified and never resolves to `resolved`. Lawyers review the list
   before any production use.
4. **Version 2:** the amending-provision parser (`helyébe a következő
   rendelkezés lép`, `hatályát veszti`, text replacements) comes before court
   decisions, because it unlocks building our own consolidated texts from
   Magyar Közlöny. Its design: [v2-amendments.md](v2-amendments.md).

Decided on 2026-12-13:

5. **No carrying in C2:** a bare unit after an instrument named earlier in
   the same sentence is reported `partial`, not resolved to that instrument.
   In the corpus the nearest instrument was wrong in three of about thirty
   sampled cases (`a Módtv.-vel megállapított 3. § (4) bekezdése`, a
   decree's preamble `…alapján; a 6. §`), so carrying needs C3's evidence
   (the abbreviation table, short titles, amendment patterns).

Decided on 2026-12-13, during C3:

6. **The table is compiled in, not loaded:** the library carries no JSON
   parser. The sourced entries of `data/abbreviations.json` are generated into
   a C array, and callers pass extra entries as `cik_abbreviation` structs in
   `cik_options` (an entry replaces every built-in one for its abbreviation;
   `CIK_ABBREVIATIONS_NO_BUILTIN` drops the built-in table). A caller with a
   JSON table parses it itself. This replaces the strict-JSON loader of
   decision 2, so the JSON parser and its models are not copied.
7. **Carrying** (gold format, "Context"): a bare unit takes the nearest
   instrument named earlier in its clause (the sentence, or the text after a
   `;` outside braces) that has such units, except:
   - a section only across list material (labels, conjunctions, other units).
     In legislative text a bare section is the text's own (Jszr. § 18(3)), and
     in the corpus every carry across other words that was checked was wrong
     (`az MRP tv. szerinti … a 15. § (3)`); articles carry across free text,
     as court decisions write them;
   - never past an unknown instrument, an amending one (instrumental case,
     `által`), amendment or empowerment words (`megállapított`, `helyébe`,
     `alapján`, `eljárva`, `következő`), a quote, or before `tekintetében`;
   - annexes and structure units are never carried;
   - a name right before the unit that the scanner does not resolve
     (`az Alkotmány 59. §`, `szóló szerződés 107. cikke`) makes the unit
     partial;
   - when `cik_scan_options.instrument` also has such units and differs, both
     are readings and the citation is ambiguous.
8. **Abbreviations:** the text's own definition first, the latest before the
   use; a definition after something that is not a recognised instrument
   makes the name unknown rather than falling back to the table. An unknown
   abbreviation is reported, partial, only with units and after an article
   (`a GDPR 6. cikke`). An abbreviation alone is a citation only when it
   resolves and is dotted or of several words (`Art.-vel`, `a Tpt.`).
   Generic and document-local forms are excluded from the table by rule
   (`R`, `Tv.`, `Korm.r.`, `Rend.`, `Vr.`, `Kr.`, amending acts).

Decided on 2026-12-13, during C4:

9. **Quotes are excerpts:** a quote matches when it occurs in the
   provision's text, not only when it equals the whole text, since documents
   quote parts of provisions. An ellipsis in the quote marks omitted text.
   With a list citation, one target containing the quote is enough; which
   one is not reported.
10. **Addresses are strings:** the source receives the address string the
    scanner produces (gold format, "Addresses"), not a parsed structure, so
    the source keys its store by the same canonical form. The format stays
    provisional until the ELI codes are confirmed (item 13).
11. **The source reports, the library judges:** the source gives existence,
    an interval and text; the library compares the date with the interval
    and the quote with the text, so every source applies the same rules.

Decided on 2026-12-13, after C4:

12. **Renamed to Citation Kane:** the project was Cite Swayze until
    2026-12-13, with the prefix `csw_`. It is now Citation Kane, prefix
    `cik_` / `CIK_`, header `cik.h`, `libcik`, `cik-scan`, abbreviation
    table format `citation-kane-abbreviations/1`. Dated receipts keep the
    old name and are not rewritten.

Open:

13. **ELI codes:** confirm the type and issuer codes on the NJT ELI pages
   before freezing the canonical key.
14. **Amendment rules:** read Jszr. §§ 98–125 in full before designing version 2.
    Done 2026-12-13 from Magyar Közlöny 2009/182; see
    [v2-amendments.md](v2-amendments.md) § 2.

## Sources

- [61/2009. (XII. 14.) IRM rendelet a jogszabályszerkesztésről](https://njt.jog.gov.hu/jogszabaly/2009-61-20-1U)
  (read for the drafting rules, not copied): §§ 5–6 short titles,
  §§ 17–22 references, § 21 citation forms, §§ 26–32 EU acts, §§ 36–49 units.
  §§ 98–125 (amendments) were not read in full.
- [NJT ELI URI scheme](https://njt.jog.gov.hu/eli/urisemak).
- `docintel-qualification/licences/legislation-sources-2026-12-12.md`.
