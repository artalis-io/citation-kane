# A2b reserve labels, frozen before any run, 2026-12-15

The fresh reserve (`docs/design/a2b-reserve.md`), labelled blind and
adjudicated after the freeze of A2b (`a2b-frozen-2026-12-15`). Its labels are
frozen here before the parser has been run on any reserve section.

## Procedure

1. **Packets.** `eval/reserve-a2b-labels/build_packets.py` (data directory)
   built them from the sealed identities, in rank order, in batches of 60.
   - Each section's frozen span was checked against its frozen hash.
   - The text given is the section as the current segmenter bounds it by
     address. The frozen spans come from the units snapshot of 2026-12-14,
     which ends some sections early inside quoted wording.
   - The act's own commencement and lapse clauses follow each section.
   - Only the segmenter was used: no parser, finder or scanner output was
     shown.
2. **Brief** (`BRIEF-A2B.md`, data directory, written before the freeze).
   It covers:
   - the development brief, schema 3 (`scope`), and schema 2 (`old_text`);
   - whole-instrument targets;
   - provisions about the instrument itself: its lifecycle is not an
     amendment; an internal provision is labelled with
     `self_reference: internal` and `unsupported_target`; a short name is
     resolved to its act.

   Labellers were forbidden every parser, tool, test, build output,
   prediction and result.
3. **First pass.** Six independent labellers, one batch of 60 each: ranks
   1–360 (the stopping rule's estimate, written before reading).
4. **Stopping rule**, applied to the labels' support field alone, in rank
   order:
   - On the first pass it reached ≥ 300 supported edits and ≥ 100 negative
     sections at rank 313.
   - Adjudication moved one record out of `supported`, so the rule, applied
     to the adjudicated labels, ends at **rank 314**.
   - Ranks 315–360 are labelled but excluded; they are kept sealed and never
     scored.
5. **Blind second pass.** A random quarter of ranks 1–313 (seed 20261218,
   79 sections), relabelled from scratch by two further labellers with no
   sight of the first pass.
   - One second-pass labeller reports that it once ran a check script it
     found in a shared working folder, which printed counts only.
   - It says it did not use them. It saw no labels.
6. **Adjudication** (after the freeze, from the gazette text): every
   disagreement and every recorded doubt. Each decision is recorded on its
   record (`adjudication`).

## Agreement: first pass against the blind second pass (79 sections)

| Measure | Agreement |
| --- | ---: |
| amending or not | 79 / 79 |
| edits per section | 79 / 79 |
| edits matched by operation and target | 93 / 96 |
| every field of the matched edits (schema 3) | 91 / 93 |

**Operation of an annex-carried change** (3 edits). "Az R. 2. melléklete az
1. melléklet szerint módosul": the first pass gave INSERT or REENACT, the
second UNRESOLVED. Adjudicated to the development gold's convention:
- "szerint módosul" is UNRESOLVED;
- "helyébe az N. melléklet lép" is REENACT;
- "N. melléklettel egészül ki" is INSERT;
- each with `source_annex`, `unsupported_target`.

Every annex-carried record in the reserve was checked against this by its
wording; only these three differed.

**Single fields** (2):
- 249-j: a change in an annex title is `unsupported_target`, by the
  format's convention; the second pass agreed.
- 307: `within` in the format's comma form.

**Doubts adjudicated** (first pass):
- "kiegészülve lép hatályba": a provision entering force with an added
  unit is a PRE_COMMENCEMENT_CHANGE of the added unit (convention
  adopted).
- A sole unnumbered annex is `melleklet:1`, unsupported, with its division
  in `within`.
- A sub-numbered point "7.1." under "7." follows the development gold's
  form.
- A preceding subtitle's title and the following section, replaced
  together, are two records.
- The annex-carried "szerint módosul" records were confirmed.

## Frozen (data directory `eval/reserve-a2b-labels/`, read-only)

| File | SHA-256 |
| --- | --- |
| `labels-final.jsonl`: ranks 1–314, 478 records | `c77b136bdfedb2ac6ef8a23db389eea76bebce84374e868a2420fbf25e317566` |
| `stopping.json` | `2967bc896208c521161a6a926a4c311986938fa96cb33fda2d8da7841bca33f3` |
| `pass2-sample.json` | `e00b93493bc8fe3a7f03cca68edab104bb76065808784ee8c76def64721a9728` |
| `packets.json` | `f159d6441d2372fe7e6b6fb1722d3a28c02ce9f1ef2333b9f1276a81d4a825b8` |
| `BRIEF-A2B.md` | `3ef9babcbbc9b6cba9a020a24504b14063bd561a7503500d74d059c96d07e78b` |
| `labels-batch-01` … `06.jsonl` (first pass, as returned) | `43663afa…`, `6c397a98…`, `f15fa6c9…`, `4ef75883…`, `6e702bda…`, `1121eddf…` |
| `pass2-labels-1`, `-2.jsonl` | `d423fcbe…`, `d3283f11…` |

**The reserve:** 314 sections; 300 supported gold edits; 144 negative
sections.

The challenge suites are labelled separately and scored apart:
- the 132 pattern-selected sections;
- the partial-commencement set, organic and synthetic.
