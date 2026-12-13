# Tools

Development tools: Python standard library only (plus Poppler's `pdftotext`
for `mk_text.py`), never a runtime dependency. Data they download or derive
lives outside the repository, by default in `~/artalis.io/data/citation-kane`.

| Tool | Purpose |
| --- | --- |
| `check_gold.py` | Validate gold files against [docs/gold-format.md](../docs/gold-format.md) |
| `synth_citations.py` | Generate the synthetic gold set from the citation grammar (deterministic seed) |
| `mark_gold.py` | Turn hand cases written with ⟦…⟧ / ⟪…⟫ markers into gold records |
| `mk_fetch.py` | Fetch Magyar Közlöny issues from the official RSS feed, politely, with a manifest |
| `mk_text.py` | Extract text from the fetched PDFs with `pdftotext` |
| `label_mk.py` | Build gold records from labelled Magyar Közlöny excerpts (by exact substring) |
| `harvest_short_titles.py` | Collect `(a továbbiakban: …)` definitions of laws as abbreviation-table candidates |
| `score.py` | Score `cik-scan` on gold sets: full level (the 0.1.0 gates) or instrument level (C1) |
| `build_abbrev_table.py` | Build `data/abbreviations.json` from the candidates and `data/abbreviations.hand.json` by fixed review rules |
| `gen_abbrev_builtin.py` | Generate `src/scan/abbrev_builtin.h`, the compiled-in table, from `data/abbreviations.json` (`make abbrev-table`; `make check` verifies it is current) |

`make gold-check` builds the generated sets into `build/gold/` and validates
them with the committed `test/gold/mk_sample.jsonl`.
