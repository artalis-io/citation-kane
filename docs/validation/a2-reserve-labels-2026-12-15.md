# A2 reserve labels completed blind, 2026-12-15

The 2026-12-14 reserve receipt required the reserve's first-pass labels
to have the same blind check as the development set before scoring. They
were also in the format before decision 18: no support class, `within`,
sentence limits, stated result, source annex or text references.
Completed by the user's decision of 2026-12-15, **before any reserve
result existed**: the parser has not been run on the reserve.

## Procedure (as for the development gold)

1. **Packets** (`eval/gold-review/reserve_packets.py`, data directory).
   Each section was cut from the repaired extraction by its frozen span in
   `identities.json`; all 74 section hashes matched. No parser, finder or
   scanner output was used or shown.
2. **Completion.** Two independent labellers (subagents) took 37 sections
   each, with their first-pass labels and the development briefs. They
   brought every record to the frozen format, checked every field against
   the gazette, and recorded each change and its reason in `review`. They
   were forbidden to run or read any amendment parser, finder or scanner,
   the web, the NJT, or each other's work.
3. **Blind second pass.** A third labeller relabelled a random quarter
   (seed 20261214: ranks 169, 170, 171, 174, 176, 177, 178, 188, 197, 203,
   205, 206, 210, 213, 225, 226, 228, 231, 239) from scratch, with no
   sight of any earlier label, under the same rules.
4. **Adjudication**, from the gazette text: every doubt, and the
   substantive corrections to the first pass.

## Agreement: completion against the blind second pass (19 sections)

| Measure | Agreement |
| --- | ---: |
| amending or not | 19 / 19 |
| edits per section | 19 / 19 |
| edits matched by operation and target | 14 / 14 |
| every A2 field of the matched edits, dates and support class included | 14 / 14 each |

The development caveat holds: both passes take quoted texts from the same
packets, so text agreement is expected. The judgement-bearing fields
(operations, targets, splitting, dates and support) agree too.

## Changes to the first pass

| Change | Records |
| --- | ---: |
| frozen-format fields added | all 72 edits |
| date as amended: 'helyett … szöveggel lép hatályba' changes to the Metár Kr. take 2017-01-01 (26. § of 393/2016. Korm. rendelet re-enacts its 21. § (2), in force 2016-12-06; all eight targets are in the 2017-01-01 group) | 8 |
| split by commencement date (199) | 1 → 2 |
| range for consecutive new units | 2 |
| joint-decree issuer form (`IM-BM-PM`) | 1 |
| subtitle named only by its title: target the instrument, title in `within`, `unsupported_target` | 2 |
| annex-carried edit (`source_annex`) | 1 |
| annex division or title in `within` | 2 |

No operation, quoted text or date had to change except as listed.

## Adjudication

- `gen-rank-172`: the instruction's form is 'szövegrész helyébe …
  szöveg lép', so the operation is `REPLACE_TEXT`. The target (29/2025.
  BM rendelet 17. § (3)) and both texts are addressable: **supported**,
  doubt removed. That the clause governs another provision's
  commencement, and the order on the same day, are the replay engine's
  concern.
- `gen-rank-201-b` … `-i`: the 2017-01-01 commencement is confirmed.
  **Schema gap:** the frozen format gives `old_text` only for
  `REPLACE_TEXT`, `REPEAL_TEXT` and `ANNUL`. It has no rule for a
  word-level `PRE_COMMENCEMENT_CHANGE` ('a „X” szövegrész helyett az „Y”
  szöveggel lép hatályba'), and the development gold has no example. The
  primary labels follow the format's text: `old_text` is null. The
  alternative reading, with `old_text` kept, is frozen beside them and
  scored as a sensitivity line.

## Frozen (data directory, read-only)

| File | Records | SHA-256 |
| --- | ---: | --- |
| `eval/reserve-a2/labels-final.jsonl` (primary) | 105 | `9bc97f4bf7a308a2d8d81cc4d2db4ccea20c8de9ef310fabebf27e1f01e5b961` |
| `eval/reserve-a2/labels-final-alt-old-text.jsonl` (sensitivity) | 105 | `c47edf290ec226f81a393ce960acb47c6b56e0a707abd274d703bd751e85691e` |

The first-pass file and the identities are unchanged, with the hashes of
2026-12-14.

Support classes:

| Support | Records |
| --- | ---: |
| supported | 60 |
| non_amending | 32 |
| unresolved_temporal | 8 |
| unsupported_target | 5 |

`amend_gold.py`: 105 lines, 0 failures; every quoted text verbatim in
its instrument.

## Note on the packets

The labellers found several section texts cut short in their packets
(for example 171, 188, 213), so they read those sections in full in
their instruments. The frozen spans in `identities.json` come from the
segmenter of 2026-12-14, which ended some sections early inside quoted
wording (the fault the shared quotation analysis later fixed). The
evaluation assigns edits to sections by address, not by span, so it is
unaffected.
