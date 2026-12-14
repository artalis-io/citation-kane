# A2 development measurements, 2026-12-14

Development-set measurements of the amending-provision parser (A2) at
commit `8e2fce6`, under the corrected gold (`test/gold/amendments.jsonl`
with the three corrections of `test/gold/corrections.jsonl`) and the A2
contract. The reserve (`eval/reserve-a2`, ranks 167–240) has not been
read; it stays closed until the user approves the freeze.

Reproduce:

```
make check
python3 -I tools/amend_predict.py --out pred.jsonl
python3 -I tools/amend_score.py pred.jsonl
```

## Contract

- **A2 temporal contract.** An edit whose time is the target's own
  commencement is right when the parser states that symbolically
  (`target_commencement`); it doesn't have to resolve the date, which
  is A4's job. The resolved-dates measure is kept beside it, unchanged
  in definition.
- **Supported** is the gold's support class: an edit the library can
  address. The unsupported classes (`unsupported_target`,
  `unresolved_temporal`, `ambiguous`) are reported as coverage.
- **Complete-record exact** means every field agrees: operation,
  targets, old and new text, opening and closing words, after, within,
  sentences, stated result, source annex, support and the temporal
  expression.

## Measurements

| | Labour Code slice | General slice |
|---|---|---|
| Packets | 326 | 166 |
| Gold edits (all classes) | 341 | 256 |
| Edit recall / precision | 0.994 / 1.000 | 0.984 / 1.000 |
| Classification P / R (amending or not) | 1.000 / 0.997 | 1.000 / 1.000 |
| **Unconditional** complete-record exact, A2 contract (of gold) | 337/341 = **0.988** | 230/256 = **0.898** |
| Unconditional complete-record exact, resolved dates (of gold) | 290/341 = 0.850 | 230/256 = 0.898 |
| **Supported** edits | 338 | 234 |
| **Supported complete-record exact**, A2 contract (objective ≥ 0.95) | 334/338 = **0.988** | 226/234 = **0.966** |
| **Supported target resolution** (objective ≥ 0.98) | **0.997** | **0.987** |
| Unsupported, unresolved or ambiguous gold edits: recognised / same class | 3: 3 / 3 | 22: 21 / 17 |

Both development objectives hold on both slices. On the Labour Code,
the gap between the A2 contract and resolved dates (337 − 290 = 47) is
exactly the 47 target-commencement edits. All 47 are right under the
A2 contract, and their temporal expressions are right.

**These are development measurements.** Every rule since `0027a1d` was
found by reading development-set failures, so these numbers overstate
what the parser does on unseen text. The reserve is the honest measure.
Each rule added here is general (a drafting form, not an instance), has
a unit test that fails on the previous parser, and was checked against
the other slice for regressions.

## Progression

Every saved prediction set, re-scored with the current scorer and the
corrected gold (so earlier rows differ from the numbers in their
commit messages). v14 onwards follow the review of 2026-12-14.

| Predictions | LC exact /341 | LC supported /338 | LC supported targets | Gen exact /256 | Gen supported /234 | Gen supported targets |
|---|---|---|---|---|---|---|
| v0 | 0 | 0 | 0.792 | 0 | 0 | 0.557 |
| v1 | 178 | 178 | 0.792 | 106 | 106 | 0.551 |
| v2 | 194 | 194 | 0.858 | 134 | 134 | 0.664 |
| v3 | 231 | 231 | 0.981 | 162 | 162 | 0.794 |
| v4 | 242 | 242 | 0.973 | 167 | 165 | 0.797 |
| v6 | 270 | 270 | 0.973 | 168 | 165 | 0.800 |
| v8 | 270 | 270 | 0.973 | 175 | 172 | 0.831 |
| v10 | 321 | 318 | 0.976 | 175 | 172 | 0.831 |
| v11 | 321 | 318 | 0.976 | 197 | 194 | 0.929 |
| v12 | 322 | 319 | 0.979 | 205 | 202 | 0.952 |
| v13 (`0027a1d`) | 326 | 323 | 0.979 | 207 | 204 | 0.952 |
| v15 (`848d564`, annex references) | 326 | 323 | 0.979 | 210 | 206 | 0.961 |
| v16 (`d25a155`, openings, siblings) | 335 | 332 | 0.997 | 218 | 214 | 0.965 |
| v18 (`50e59fc`, broken references) | 335 | 332 | 0.997 | 220 | 216 | 0.965 |
| v19 (`5536c98`, 'nyitó szövegrészében') | 337 | 334 | 0.997 | 222 | 218 | 0.965 |
| v20 (`eb99a91`, declaration brackets, 'veszíti') | 337 | 334 | 0.997 | 225 | 221 | 0.974 |
| v21 (`97411ec`, 'helyébe következő') | 337 | 334 | 0.997 | 227 | 223 | 0.974 |
| v22 (`d0a52db`, titles, numbered references) | 337 | 334 | 0.997 | 229 | 225 | 0.983 |
| v23 (`8e2fce6`, annex repeals) | 337 | 334 | 0.997 | 230 | 226 | 0.987 |

Rows with no change from the row above are omitted (v5, v7, v9, v14, v17).
The three gold corrections each raised the measured score. They are
logged with evidence in `test/gold/corrections.jsonl`, and that bias
risk is recorded there.

## Error decomposition

### By failed-field combination (matched edits not exact)

| Combination | General | Labour Code |
|---|---|---|
| targets | 6 | 1 |
| operation | 4 | 0 |
| within | 3 | 0 |
| targets + within | 2 | 0 |
| new_text | 1 | 1 |
| opening | 1 | 0 |
| operation + targets | 1 | 0 |
| targets + source_annex + support | 1 | 0 |
| within + support | 1 | 0 |
| source_annex + support | 1 | 0 |
| commences + executes + support | 1 | 0 |
| **Total** | 22 (16 unsupported, 1 unresolved-temporal, 5 supported) | 2 (supported) |
| Missed edits | 4 (3 supported, 1 unsupported) | 2 (supported) |

The supported shortfall is exactly failures plus misses: general
234 − 226 = 5 + 3, Labour Code 338 − 334 = 2 + 2.

### By root cause: the 12 supported edits not exact

| Root cause | Edits | Stage |
|---|---|---|
| Joint decree resolved to the wrong instrument (PM-SZMM) | gen-134 | scanner |
| Long list carrier: a target attributed to the wrong item; one item classed unsupported | gen-076-b, gen-076-x | targets, support |
| Point inserted with a suffix inside a re-enacted range ((4a) within (4)–(12)) | gen-119-b, gen-119-c | expansion |
| Chapter (fejezet) as target of an insertion or a repeal | gen-157, mt-0142 | targets |
| Annex hierarchy deeper than annex and point (melleklet:21 3. 3.1.) | gen-071-b | targets |
| Opening words not set off in brackets | gen-111 | instruction |
| Sub-items 'ca)', 'cb)' of a list item not taken as carriers | mt-0215-a, mt-0215-b | carriers |
| Page furniture inside a quotation (the adoption footnote "* A törvényt az Országgyűlés … fogadta el." in the re-enacted text; the gold excludes it as a discontinuous span) | mt-0129 | quotations |

### Unsupported classes (coverage, not the objective)

Of 22 general-slice gold edits the library cannot address yet, the
parser recognises 21 as amendments and puts 17 in the right class. The
16 matched unsupported edits that aren't exact fail mostly on fields
the library doesn't execute yet: `within` (annex divisions, tables),
the operation of title and table changes, and chapter and annex
targets. These are A3/A4 scope, recorded and not worked on in A2.

## Scanner gaps found (recorded, not fixed in the scanner)

The parser works around three citation-scanner gaps with bounded
fallbacks. Each belongs in the scanner, with its own evaluation, since
v1 citation output misses them too:

1. A unit cited after a short-name declaration bracket
   (`… rendelet [a továbbiakban: …] 1. § (4) bekezdése`): the 2025–26
   gazette form.
2. Old-style annex references (`3. számú melléklete`,
   `2. számú melléklet B részének`).
3. A joint-decree designation resolved to the wrong instrument
   (gen-134).

## Validation

- `make check`: all suites pass; `find_amendments` self-test 11/11;
  `amend_score` self-test, gold against itself 1.0, 12/12 mutants
  rejected.
- `make sanitize` with Homebrew LLVM clang (ASan and UBSan): all
  suites pass.
- Every new parser rule has a test in `test/test_amend.c`, checked to
  fail on the previous parser.
