# Citation Kane

![Citation Kane logo](logo.png)

**Finds every citation of Hungarian law in a text, resolves it to a canonical
provision address, and checks it against a dated legislation source. One
small C11 library with no dependencies. It never guesses: when the text does
not settle a citation, it says so.**

```text
„…a Ptk. 6:519. §-a és az Mt. 68. § (2) bekezdés b) pontja szerint…”
        │                    │
        ▼                    ▼
  TV/2013/5 § 6:519    TV/2012/1 § 68 (2) b)     resolved through the dated abbreviation table
        │                    │
        ▼                    ▼                   checked against your source on a date:
  valid · not in force · no such provision · quote mismatch · unchecked (with the reason)
```

Legal text cites law in a dense, inflected shorthand: `a 2013. évi V.
törvény 6:519. §-a`, `338/2011. (XII. 29.) Korm. rendelet`, `az Mt. 68. §
(2) bekezdés b) pontjában`, `e törvény 12–14. §-a`, `az Alaptörvény XV. cikk
(1) bekezdése`, `(EU) 2016/679 rendelet`. Citation Kane reads all of these:

- **Instruments:** acts, government and ministerial decrees, resolutions,
  the Fundamental Law, EU regulations and directives (mapped to CELEX).
- **Units:** sections (`6:519. §`, `12/A. §`), paragraphs, points and
  sub-points, articles, annexes, structural units, with their case suffixes
  (`§-ának`, `bekezdésében`, `pontjára`), lists and ranges.
- **Abbreviations:** a dated table of 347 sourced abbreviations (`Ptk.` is
  the 1959 code before 15 March 2014 and the 2013 code after), the document's
  own short titles (`(a továbbiakban: Mttv.)`), and your own entries.
- **Context:** self-references (`e törvény 5. §`) and bare units
  (`a 12. § (3) bekezdése`) resolve to the document's own instrument, or to
  one named earlier in the same sentence where the corpus showed that to be
  safe.
- **Checking:** for each resolved citation and a date, your source answers
  whether the provision exists, when it was in force, and its text then. The
  library judges the date and whether a quote matches, after a documented
  normalisation.

Every citation carries a status:
- `resolved`;
- `partial`: units known, instrument not;
- `ambiguous`: several readings, all returned;
- `unresolved`.

It also says how its instrument was found: written out, table, definition,
context or carried.

## Why Citation Kane

**It is measured, and it does not bluff.** Every number has a dated receipt
in [docs/validation](docs/validation/).

| Gold set | Citations | Span precision | Span recall | Resolution accuracy | Wrong confident answers |
| --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic (from the grammar) | 2,000 | 1.000 | 1.000 | 1.000 | **0** |
| Hand-written edge cases | 34 | 1.000 | 1.000 | 1.000 | **0** |
| Magyar Közlöny sample (independently reviewed) | 113 | 1.000 | 1.000 | 0.991 | **0** |

On 41 Magyar Közlöny issues (16.5 MB) it finds 32,839 citations in about a
second of CPU time. Its corpus review covered:
- 50 table and definition resolutions, all correct;
- all 28 ambiguous citations, all genuine;
- 120 carried citations over three rounds, which shaped the carrying rules
  (design § 12, decision 7).

A wrong confident answer is the one error a legal pipeline cannot absorb,
so the scanner reports `partial` or `ambiguous` instead of guessing.

**It holds no law.** The check API calls a source you implement: Hull's
dated provision store, or any other. The library compares the dates and the
quotes, so every source is judged by the same rules. No law text is
bundled, fetched or cached.

**It is built like infrastructure.**
- One versioned header.
- An injected allocator, recoverable errors, no global state.
- A context shared freely across threads.
- Linear work with documented bounds.
- Tested under ASan, UBSan, TSan and libFuzzer.
- CBMC bounds proofs and Lean models in `formal/`, tied to the C by exported
  tables. One theorem proves that the quote matcher's single forward pass is
  a complete search.

## Quick start

```sh
make -j8 check                 # library, CLI, tests
build/cik-scan --date 2024-05-10 decision.txt
```

```json
{"start":3,"end":37,"status":"resolved","basis":"table","targets":[{"addr":"TV/2012/1 § 68 (2) b)"}]}
```

`cik-scan --source FIXTURE` adds a verdict to every citation, from a
tab-separated source file (`cli/file_source.h`).

From C:

```c
#include <cik.h>

cik_options o = CIK_OPTIONS_INIT;              /* the built-in table; add your own entries here */
cik_context *ctx;
cik_context_create(&o, &ctx);                   /* immutable: share it across threads */

cik_scan_options so = CIK_SCAN_OPTIONS_INIT;
so.date = "2024-05-10";                         /* picks the abbreviations valid on that day */
so.instrument = "TV/2012/1";                    /* the document's own act: "e törvény", bare units */
cik_result *r;
cik_scan(ctx, text, strlen(text), &so, &r);

for (size_t i = 0; i < cik_result_count(r); i++) {
    const cik_citation *c = cik_result_get(r, i);
    /* c->start, c->end: the byte span; c->status; c->targets[k].from: "TV/2013/5 § 6:519" */
    cik_verdict v = {0};
    v.struct_size = sizeof v;
    cik_check(ctx, &my_source, c, "2024-05-10", quote, quote_len, &v);  /* quote may be NULL */
}
cik_result_free(r);
cik_context_free(ctx);
```

The source is one callback:

```c
static cik_status lookup(void *store, const char *address, const char *date, cik_provision *out) {
    /* out->existence: CIK_SOURCE_FOUND, CIK_SOURCE_NOT_FOUND or CIK_SOURCE_NO_DATA;
       out->in_force_from, out->in_force_to: "YYYY-MM-DD", or NULL for an open end;
       out->text, out->text_length: the provision as in force on `date`, or NULL */
    return CIK_OK;
}
cik_source my_source = {sizeof my_source, my_store, lookup};
```

Since API version 2, a whole gazette issue can be partitioned: every byte
belongs to exactly one region, and an instrument's region is established only
by its heading, its contents entry and structural evidence. Anything else is
unresolved, never merged into a neighbour.

```c
cik_ing_partition *p = NULL;
cik_ing_verify(ctx, issue, issue_len, &p);          /* the issue's extracted text */
for (size_t i = 0; i < cik_ing_region_count(p); i++) {
    const cik_ing_region *g = cik_ing_region_get(p, i);
    if (g->region_class != CIK_REGION_INSTRUMENT)
        continue;                                    /* g->key: "R/2014/KORM/87" */
    cik_ing_view *v = NULL;
    cik_ing_view_create(ctx, issue, issue_len, p, i, &v);
    /* cik_ing_view_text(v, &n): the instrument, page furniture removed;
       cik_ing_view_source(v, offset, 0): where a view offset lies in the issue */
    cik_ing_view_free(v);
}
cik_ing_free(p);
```

[`include/cik.h`](include/cik.h) is the contract. Ownership, limits, error
codes and thread safety are documented beside each declaration.

## Build and integrate

Requirements: a C11 compiler (GCC or clang; MinGW-w64 on Windows) and make.
Python 3 is used only by the development tools.

```sh
make                          # libcik.a, the shared library (libcik.so.2, libcik.2.dylib, libcik-2.dll), cik-scan
make install PREFIX=/usr/local
pkg-config --cflags --libs cik
```

The shared library exports exactly the 26 `cik_` functions of the header.
Options and results are `struct_size`-versioned, so later fields are
appended without breaking callers. `test/fixtures/abi-2.json` pins the ABI (API version 2; `abi-1.json` was version 1).

| Command | What it checks |
| --- | --- |
| `make check` | unit, boundary and allocation-failure tests; eight threads on one context; gold-set validation |
| `make gates` | the 0.1.0 gates on every gold set (design § 10) |
| `make sanitize`, `make thread-sanitize` | the tests and scores under ASan + UBSan, and the tests under TSan |
| `make fuzz-smoke`, `make fuzz` | both fuzz targets, under a mutation driver and under libFuzzer |
| `make abi-check install-check` | the ABI fixture, the export list, C and C++ consumers of an installed copy |
| `make lint` | library boundaries (no stdio, exit, environment or non-C11 calls) and formatting |
| `make formal-check` | the CBMC proofs and Lean models of `formal/`, one job at a time |

## Verified on every push

GitHub Actions runs:
- `check`, `gates`, `abi-check` and `install-check` on Linux x86-64 (GCC
  and clang), Linux arm64 (GCC) and macOS;
- the tests, the DLL, the installed consumers and the export check on
  Windows (MinGW-w64 GCC and clang);
- ASan + UBSan with leak detection, the mutation fuzzer and libFuzzer;
- TSan;
- lint;
- CBMC and Lean (`make formal-check`).

## Status

0.1.0, the first release: milestones C0–C5 of the
[design](docs/design/scope-and-design.md).

Known limits, from the receipts:
- **No verdicts against real law yet.** No clean, dated source of
  consolidated texts exists, so the check API is tested on a synthetic
  fixture.
- **Abbreviation dates:** the validity dates of most table entries are
  inferred from the act's year, pending a lawyers' review.
- **Quoted new wording:** units inside it read as text of the sentence
  around them.
- **Worst-case speed:** text made only of list labels scans up to about
  70 times slower than prose. The work stays linear, but untrusted input
  should be bounded.
- **MSVC** is not supported yet.

Next: C6, the integration into Hull, the Artalis document platform; then
version 2, the parser for amending provisions.

## Part of the Artalis stack

| Library | Role |
| --- | --- |
| Xlm Rose | retrieval |
| Inkleberry Finn | generation |
| Jev Bush | decisions |
| Citation Kane | the exact, model-free check that a cited provision exists, applied on the date, and says what the document claims |

## Project structure

| Path | Contents |
| --- | --- |
| `include/cik.h` | the public header |
| `src/core`, `src/scan`, `src/check` | foundation; scanner and abbreviation table; check API |
| `cli/` | `cik-scan` and the fixture source |
| `test/`, `fuzz/`, `formal//` | tests and fixtures, fuzz targets, CBMC harnesses |
| `data/` | the abbreviation table and its hand-made sources |
| `tools/` | Python development tools: corpus fetching, gold sets, scoring, table generation, checks |
| `docs/` | design, gold format, dated receipts |

Renamed from Cite Swayze (prefix `csw_`) on 2026-12-13. The dated receipts
keep the old name.

## Licence

Apache-2.0: see [LICENSE](LICENSE). Code adapted from Xlm Rose is listed in
[PROVENANCE.md](PROVENANCE.md).
