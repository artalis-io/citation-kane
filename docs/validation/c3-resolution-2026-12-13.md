# C3 receipt: resolution

Date: 2026-12-13. Host: macOS 26.6.2 (M1 Max), Apple clang 17.0.0,
Python 3. Branch `feat/c0-gold-sets`, on top of `73a1afe`.

## What exists

- **Abbreviation table, compiled in** (design § 12, decision 6):
  - `tools/gen_abbrev_builtin.py` turns the sourced entries of
    `data/abbreviations.json` into `src/scan/abbrev_builtin.h` (347
    entries); `make check` fails when the two differ;
  - `src/scan/abbrev.c` merges the built-in table with the caller's
    `csw_abbreviation` entries from `csw_options`. A caller entry replaces
    every built-in entry for its abbreviation, and
    `CSW_ABBREVIATIONS_NO_BUILTIN` drops the built-in table. Entries are
    validated: UTF-8 under 64 bytes, an instrument key, dates `YYYY-MM-DD`,
    from ≤ to;
  - lookups take the entries valid on `csw_scan_options.date` (validated), or
    every entry without a date. One reading resolves; several make the
    citation `ambiguous` (`Szt.`: four acts in 2026); an abbreviation the
    table has but not on the date is partial;
  - the units narrow the readings: only the 2013 Ptk. numbers sections
    `book:section`, so `Ptk. 6:519. §` without a date is the 2013 Ptk. and
    `Ptk. 339. §` the 1959 one;
  - the table rules now also exclude generic and document-local forms: `R`,
    `Tv.`, `Korm.r.`, `Rend.`, `Vr.`, `Kr.`, and amending acts (`Szktmód.`,
    `Ket-módtv.`). That took it from 359 to 347 entries.
- **Short titles the text defines**, `(a továbbiakban: Mttv.)`:
  - collected in one pass into a hash map, the latest definition before a
    use winning;
  - a definition right after a recognised instrument names it. One after
    anything else (`a Polgári Törvénykönyv (a továbbiakban: Ptk.)`) makes
    the name unknown, not the table's;
  - `(a továbbiakban együtt: …)` is not recorded;
  - numbered short titles (`232/1996. Korm. rendelet`) are recognised when
    defined.
- **Abbreviation citations:**
  - names of up to three tokens, the longest known first: `Áfa tv.`,
    `Tao. törvény`, `OGY határozat`;
  - with units, or alone. Alone, it is reported only when it resolves and
    is dotted or several words long (`Art.-vel`, `a Tpt. módosításával`);
  - an unknown abbreviation is reported partial only with units after an
    article (`a GDPR 6. cikke`, `a TÉKA 11. §`);
  - Roman numerals are never abbreviations (`a XV. cikk`).
- **Self-references:**
  - `e`/`ezen`/`jelen` + `törvény`/`rendelet`/`határozat` with units
    resolve to the context instrument when its type matches; otherwise they
    are partial;
  - without units they are not citations (`Ez a törvény … lép hatályba`).
- **Carrying within a sentence** (decision 7): a bare unit takes the
  nearest instrument named earlier in its clause that has such units, with
  these limits:
  - a section is carried only across list material: labels, conjunctions,
    other units;
  - an article is carried across free text;
  - nothing is carried past an unknown or amending instrument, amendment or
    empowerment words, a quote, or before `tekintetében`;
  - annexes and structure units are never carried;
  - a capitalised name or treaty word right before the unit makes it
    partial (`az Alkotmány 59. §`, `szóló szerződés 107. cikke`);
  - if the context instrument differs and also fits, both are readings.
- **API** (`include/csw.h`):
  - `csw_abbreviation`, the `abbreviations`, `abbreviation_count` and
    `abbreviation_flags` fields of `csw_options`;
  - `reading_count` and `basis` (`written`, `table`, `definition`,
    `context`, `carried`) appended to `csw_citation`;
  - options ending before the C3 fields (the C2 layout) are still accepted.
- **CLI:**
  - `--date` and `--instrument`;
  - output gains `basis`, and `alternatives` for an ambiguous citation;
  - frames can carry a record's own abbreviations, which `tools/score.py`
    uses for the synthetic set's `context.abbreviations`.

## Checks run

| Check | Result |
| --- | --- |
| `make check`: 111 positive cases (C1–C3: abbreviations by date, alone, unknown; short titles; self-references; carrying and its limits; ambiguity), 29 negatives, 6 basis checks, caller entries and invalid ones, a pre-C3 `struct_size`, bad dates, an allocation-failure sweep through the table copy and the short-title map; gold validation; the generated table is current | pass |
| `make sanitize` (UBSan on macOS) | pass, same scores |
| `make fuzz-smoke`: 200,000 mutated inputs, with and without context and date, the caller's entries over the built-in table, redzone allocator. New invariants: a basis exactly when an instrument is known; ambiguous readings of equal length differing only in the instrument | pass |
| Fuzzing seeded from 40,375 corpus lines, 300,000 inputs | pass |
| Adversarial inputs: 200,000 articles carried in one sentence (5.6 MB), 100,000 short-title definitions (8.1 MB), 600,000 abbreviations (9.3 MB), 400,000 unfinished self-references (4.8 MB) | linear: 0.27–1.57 s each |
| All 41 fetched issues as one 16.5 MB text, one process | 32,839 citations in 1.08 s user time (C2: 0.71 s for 24,838) |

**Corpus by issue**, each issue's own date, no context instrument (32,767
citations):

| Status | Basis | Count |
| --- | --- | --- |
| resolved | written | 12,512 (unchanged from C2) |
| resolved | definition | 6,891 |
| resolved | carried | 935 |
| resolved | table | 535 |
| ambiguous | table / carried | 26 / 2 |
| partial | none | 11,671 |
| unresolved | none | 195 |

**Hand review on the corpus:**

| Sample | Result |
| --- | --- |
| 25 table resolutions | all correct; the dates pick the 1959 Ptk., the 1978 Btk. and the 1952 Pp. in 2011–2012 issues |
| 25 definition resolutions, each checked against its definition | all correct |
| All 28 ambiguous citations | genuine: `Hvt.`, `Szt.`, `Áht.`, `Tvt.`, `Abtv.` have several acts valid on the date |
| Partial and unresolved citations, by lead | as designed: unknown abbreviations (`Ör.`, `EUMSZ`), self-references without context, names defined for something unrecognised, decimal annex points after an abbreviation |
| Carried citations | see below |

**Carrying.** The first rule, carrying to the nearest fitting instrument
across any text, failed the review in three rounds:
- Round one: 38 of 40 random carries were correct. The failures were a
  preamble (`feladatkörömben eljárva, az 1. § (2) bekezdése … tekintetében`)
  and a unit inside quoted new wording.
- Round two looked at the hard cases, those not right after an item label:
  9 of 40 were wrong.
  - `az Alkotmány 59. §` and `az Ügyrend 36. §` went to an instrument named
    earlier. The name right before the unit was not recognised.
  - A treaty article went to an EU regulation.
  - Sections across free text, such as `az MRP tv. szerinti … szervezetében
    … a 15. § (3)`, are the text's own.

These led to decision 7. After it, a new sample of 40 hard cases (30
sections, 10 articles) was all correct. It covers:
- amendment wording (`A Szaktv. a 4/A. §-t követően`);
- repeal lists;
- Alaptörvény articles in a court decision;
- EU articles.

Carrying fell from 1,259 resolved citations to 935.

## Scores (`make score`, full level)

| Set | Gold | Reported | Matched | Span precision | Span recall | Resolution accuracy | Wrong confident |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Synthetic | 2,000 | 2,000 | 2,000 | 1.000 | 1.000 | 1.000 | 0 |
| Edge cases | 34 | 34 | 34 | 1.000 | 1.000 | 1.000 | 0 |
| Magyar Közlöny sample | 113 | 113 | 113 | 1.000 | 1.000 | 0.991 | 0 |

C2 had span recall 0.567, 0.382 and 0.850 on these sets; every miss was an
abbreviation or a self-reference. Every edge case now passes, all through
sourced table entries; none waits for a source (C0 receipt).

The one resolution difference is mk-0097. In `az 1. mellékletben`, the
annex comes after another act in the same sentence. The gold resolves it to
the context instrument; the scanner reports partial, because annexes are
never carried and a named instrument keeps the context out. This is
deliberate and was already the C2 behaviour. It is a cautious answer, not a
wrong one.

Against the 0.1.0 gates (design § 10), all three sets already pass. C5 still
gates on them.

## Not done

- The check API (C4).
- Units inside quoted new wording are read as text of the sentence around
  them. Carrying stops at the quote, but a context instrument still applies
  to a bare unit inside the quote, as in C2.
- Short titles defined outside the scanned text (in an earlier part of the
  document) are unknown. The caller can pass them as `csw_abbreviation`
  entries.
- The table's validity dates are mostly inferred from the act's year
  (`dates: inferred`). Abbreviations shared by successive acts can therefore
  be ambiguous where a lawyer would know the answer. Lawyers review the list
  before production use (decision 3).
- Decimal annex points, joint EU forms, and very long lists split at the
  limits, as in C2.
- No ABI fixture, lint or CI (C5).
