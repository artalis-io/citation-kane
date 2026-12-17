# A2c.6 independent audit: execution log

This log records how the pre-registered audit ([pre-registration](../design/a2c6-audit-preregistration.md))
was executed. It is written while the audit runs, before any answer is inspected.

## Preconditions

- **Final signed snapshot.** 0d28e0e on `feat/a2c`, CI run 50044487713. All 13 jobs passed,
  including the 4 formal jobs.
- **Registration verified before any packet was handed out.** All 248 digests in
  `registered-2.sha256` matched:
  - manifest-2 `80483586…`;
  - freeze `817bfd88…`.

## Assignment

`eval/a2c6/audit/assignment.json`, SHA-256
`6d71565465dcf15274e6b228dd3fdecf401ec4f5d886b8d308e13f38d7f20e29`, written before any packet
was opened. The assignment used seed `20261220/assignment`.

**Record batches.**
- 64 auditors (R01–R64), one batch of 25 packets each.
- Batches were assigned in seeded random order, without regard to batch number.

**Instrument packets.**
- 61 auditor groups (I01–I61).
- Packets were grouped by first-fit decreasing on view lines, with a cap of 3,500 lines and at
  most 8 packets per group.
- The groups were then shuffled.
- No instrument auditor worked any record packet.

**Briefing.** Each auditor got only:
- the instruction file;
- the packet path or paths;
- the answer path.

Auditors reported back only a one-line completion count, never verdicts.

## Sealing of first results

Each answer file is sealed as soon as its auditor reports:
- it must parse as JSON;
- its SHA-256 is appended to `answers/sealed.jsonl`;
- it is made read-only.

Nothing is opened before then, and a sealed file is never re-sealed.

**Record level: complete.** All 64 batches are sealed, holding 1,600 answers and no unopenable
source. No reserve was used.
- `answers/records-first-results.sha256` (SHA-256
  `0179f3b55a111979348a3b2962b298edb559248b4166e12d569e142767b5d780`) lists every batch's
  digest.
- That list was written and made read-only before any record answer was read.

## Deviations, recorded as they arose

**1. Instrument brief strengthened.**
- From group I13 on, the brief adds: "read every page of the view; do not rely on searching
  for formulas alone". This restates "be exhaustive"; it changes no standard.
- Groups I01–I12 had the original brief.

**2. Re-enumeration rule, fixed before any instrument answer was read.**
- **Trigger.** An instrument packet is enumerated again by a fresh auditor when its first
  auditor's total token use is below the view's estimated token size (bytes ÷ 3). Such an
  auditor cannot have read the view.
- **Brief.** The new auditor gets the strengthened brief.
- **Storage.** The answer is written to `answers/instruments-2/`. The first answer stays
  sealed and is reported beside the second.
- **Use.** In matching, the full-read enumeration is primary for these packets. The first
  answer is a sensitivity analysis.

**Applied to:**

| Packet | First auditor's tokens | Estimated view size |
| --- | ---: | ---: |
| I-159 | 64k | 93k |
| I-130 | 46k | 107k |
| I-068 | 86k | 268k |

I-026 did not trigger (145k used, 114k estimated).

**3. Very long views split by line range.**
- **Why.** Views over about 9,000 lines exceed one auditor's working context.
- **How each part is defined.**
  - Each part enumerates the instructions whose carrier *begins* in its range, finishing one
    that runs past its end.
  - The next part starts at the first carrier at or after its start line, after reading the
    100 preceding lines for context.
- **Merge.** Parts are concatenated mechanically.

**Applied to:**

| Packet | View lines | Parts |
| --- | ---: | ---: |
| I-068 (re-enumeration) | 16,642 | 2 |
| I-101 | 12,626 | 2 |
| I-085 | 22,723 | 3 |
| I-093 | 12,986 | 2 |
| I-005 | 11,660 | 2 |

**Instrument level: complete.** All 180 instrument packets have sealed answers, with no
unopenable source.
- The answers are 189 files in all:
  - one per packet;
  - the parts of the five split views;
  - the two re-enumerations in `instruments-2/`.
- `answers/instruments-first-results.sha256` (SHA-256
  `9945c3a29cf7d470369bc27999d8a3d820f98add9cb822caf3078babcc7e34f4`) lists every file's
  digest. It was written before any enumeration was read.

## Record-level primary analysis, run once on the sealed first results

`tools/a2c6_audit_analyse.py` re-hashes every sealed file before reading it. Its output,
`analysis/records-primary.json` (SHA-256
`06049df6539e84fdf5494db4b83b235a63e5cb5e98fe468642284aa893503d65`), is read-only. It was
produced and sealed before any failure was inspected.

## Instrument matching, fixed before any enumeration was read

**Instructions.** The matching brief is `INSTRUCTIONS-matching.md` (SHA-256
`d7753f0819aa57a3b5e3223dee9f669d3b94c812a0cac6c7fa3dad4c101e7c34`).

**Packets.** `tools/a2c6_match_packets.py` builds the 180 packets (`matching/M-NNN.json`).
Each packet holds:
- every record the frozen run produced from the view, at any level, with its view line;
- the view's uncovered-formula lines, with their accounting class.

**Readers.**
- The matchers are fresh readers, not enumerators or record auditors.
- Their disagreements go to a third reader, who reads the source.

## Third-reader triage, fixed before any third reader was briefed

`tools/a2c6_third_packets.py` builds the third-reader packets from the matching answers. The
reader's brief is `INSTRUCTIONS-third-reader.md`.

**How the rule was fixed.** I ran the tool once to see volumes, on the first 146 matching
answers. That run printed only counts, by kind and by record level; no item's content was
read. Then I fixed the rule and deleted the dry-run packets.

**The rule** (the tool's docstring states it):

| Treatment | What it covers |
| --- | --- |
| **Read, all of them** | `recorded_wrong` when a matched record is application-qualified. `inventory` disagreements where the instruction has an application-qualified record. Every `pipeline_only` record. Every `uncovered_outside` formula. Every `not_recorded` operation of a *silent* instruction: no pipeline record at any level, and no uncovered formula inside it |
| **Read as a seeded 1-in-10 sample, weighted ×10** (seed `20261220/third`) | `not_recorded` operations of a *visible* instruction: the pipeline has a held record or an uncovered formula there. `inventory` disagreements where every record is held |
| **Counted, not read** | `recorded_wrong` where every matched record is held |

**Why the counted case is not read.** A held record is never applied, so it does not change
the applied law. Holds are measured at record level (stratum R).

**Why the rule was refined.**
- 1,048 of the 2,549 dry-run items were `recorded_wrong` against held records: 882 refused,
  and 164 structurally or identity verified. Only 2 involved an application-qualified record.
- 812 of the 854 inventory disagreements involved only held records.
- Reading all of them would measure the pipeline's holds, which the record level already
  measures, not its applied output.

**Matcher protocol note.** Matcher M51 displayed `matching/M-121.json` through a Python
one-liner instead of the Read tool. It changed how the file was shown, not what was read.

## Matching complete; third reader briefed

**Matching answers.**
- All 180 matching answers are sealed and read-only.
- Digest list: `matching/answers.sha256`, SHA-256
  `dff54a51c79f117832335ed8baf27902955b194060ee517d3841c3ce504c00bd`.
- Matcher assignment: `matching/assignment.json` (`68f47480…`), 62 groups.

**Protocol deviations by matchers.** These are display only; no file was modified and none
changes what was read.

| Matcher | Packet | Deviation |
| --- | --- | --- |
| M51 | M-121 | Displayed with a Python one-liner |
| M46 | M-099 | Displayed with a Python one-liner |
| M45 | I-136 | Trimmed grep output and printed ranges with sed, tr, cut, awk and paste |
| M36 | I-093 | Same as M45 |

M45 also recorded inserts that target only the parent unit inconsistently: `recorded_wrong`
in range 1 and `recorded` in range 2. Any such item that touches an application-qualified
record goes to the third reader.

**Third-reader packets** were built once, after all matching, by the committed triage tool.
- 153 packets and 1,608 items. Summary: `thirdreader/summary.json`, SHA-256
  `ebbbe885357a0836731e6338e4eb328109e8c52e3b4f8a7077fb736dec10619b`.

| Kind | Read | Not read |
| --- | ---: | ---: |
| Silent `not_recorded` | 613, all | — |
| Visible `not_recorded` | 226 sampled of 2,283 | the rest |
| `pipeline_only` | 279 | — |
| `inventory`, application-qualified | 164 | — |
| `inventory`, held only | sampled of 2,612 | the rest |
| `uncovered_outside` | 41 | — |
| `recorded_wrong`, application-qualified | 17 | — |
| `recorded_wrong`, held | — | 2,875, counted |

**Readers.**
- Reader assignment: `thirdreader/assignment.json`, SHA-256
  `782e84bd179efffaed0f91451e767a97d5536d5300db78f85dcd285332fa8aff`. 43 fresh readers,
  seed `20261220/thirdreader`.
- Brief: `INSTRUCTIONS-third-reader.md`, SHA-256 `0f64fbc0f4953cfd35823ed97f2e6d2a100dc7c22cb036a4804079b2ac81ff12`.

## Third readers complete; instrument analysis run once

**Third-reader answers.**
- 153 answer files, every one of the 1,608 items decided.
- Sealed and read-only: `thirdreader/answers.sha256`, SHA-256
  `9f8d3cb1d4ef7ffbe7bfe79b098711bf4695903771f5d59fcd37dc13cb6f43d4`.

**Instrument analysis.**
- `tools/a2c6_instrument_analyse.py` was run once on the sealed matching and third-reader
  answers. Output: `analysis/instruments-primary.json`, SHA-256
  `787eccdd366f45b4e4a44db4d33d5bcb1d9afe2c0d3f4e0a52359a3503ebfe86`, read-only.
- An earlier debug run on partial third-reader answers wrote only to the scratchpad. It is
  not a result.

The receipt is [a2c6-independent-audit-2026-12-18.md](a2c6-independent-audit-2026-12-18.md).
