# Cite Swayze

Finds citations of Hungarian law in text, resolves them to canonical provision
addresses, and checks them against a dated legislation source: does the
provision exist, was it in force on the date, does the quote match.

Part of the Artalis stack, beside Inkleberry Finn (generation), Jev Bush
(decisions) and Xlm Rose (retrieval).

Status: milestone C2 of C6. The library finds instrument identifiers (acts,
decrees, resolutions, the Fundamental Law, EU acts) and their units:
sections, paragraphs, points, articles, annexes, lists and ranges, also
without an instrument. Abbreviations, short titles and the check API follow. See [scope and design](docs/design/scope-and-design.md)
and the [receipts](docs/validation/).

```sh
make check          # build, unit tests, gold-set validation
make score          # score the scanner on the gold sets
build/csw-scan FILE # one JSON line per citation
```
