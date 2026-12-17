# Experimental A3, Phase 1: independent Mt. ledger log

This log records how the independent ledger was built. It is written before any reader
output is compared with any implementation. The ledger is built from the gazette holdings
alone. It never uses the parser's records, inventory or uncovered-formula account, and it is
never fed into automatic discovery.

## Holdings

**Raw issue texts: `mk/text-raw`.**
- 2012 onwards, complete except four issues: 2019/100, 2022/1, 2026/120 and 2026/142.
- 2009–2011, sparse. The Mt. was promulgated in 2012/2.

**Missing issues.** Any Mt. change in a missing issue is an explicit holdings gap.

## Discovery, round 1

**Tool.** `tools/mt_ledger_discover.py`. It searches the raw issue text, not the segmented
views, so that hits outside segmented instruments are kept.

**Routes:**

| Route | What it matches |
| --- | --- |
| R1 | The number citation |
| R2 | The title, in any inflection |
| R3 | Declared aliases and their uses, and the bare `Mt.` |
| R4 | Amendment, commencement and lifecycle wording near a hit |
| R5 | Amenders, used in round 2 |
| R6 | Correction sections |

**Results** (`eval/a3/mt-ledger/discovery-r1`):
- 3,156 issues searched;
- 616 candidates, of which 22 are hits outside every segmented instrument and 1 is a
  correction section;
- 252 candidates have R4 wording near a hit.

**Digests** (sealed before any hit was read):

| File | SHA-256 |
| --- | --- |
| `hits.jsonl` | `ee9fef40…` |
| `candidates.jsonl` | `4ab37300…` |
| `summary.json` | `cc0af9b5…` |

## Packets and negative sample

**Tool.** `tools/mt_ledger_packets.py`.

**Packets.**
- 616 candidates, plus a negative sample of 100 instrument regions from 2012 onward that no
  route hit: 50 of the 2,080 acts and 50 of the 38,623 other instruments, with seed
  `20261218/mt-ledger/negative`.
- 716 packets in all; manifest `c3d36ee0…`.

**Readers.**
- Brief: `INSTRUCTIONS-ledger.md`, `29fc9a0b…`.
- Assignment: `ledger/assignment.json`, `4d64cbaa…`. 79 fresh readers, seed
  `20261218/mt-ledger/assignment`.

## Round 1 answers

**Coverage.** All 716 packets were answered; every answer parses and names its packet.

**Seal.** The answers were made read-only at 2026-12-17T17:13Z. Their digest list,
`ledger/answers-r1.sha256`, has SHA-256 `cd9a6b775c3929b3…`.

**Relations:**

| Relation | Packets |
| --- | ---: |
| mentions only | 556 |
| unrelated | 102 |
| amends the Mt. | 48 |
| the 1992 Code | 4 |
| lifecycle (Constitutional Court) | 3 |
| base text | 2 |
| amends an Mt. amender | 1 |

**Negative sample.**
- 99 of 100 were unrelated.
- One act, *2013. évi CXXXIV. törvény*, postpones the commencement of an Mt.-amending act,
  *2013. évi CIII. törvény*, without naming the Mt. Round 1's routes miss this second-order
  form by design; round 2 (R5) is the route meant for it.

## Discovery, round 2 (R5)

**Amenders.** `amenders-r2.txt` (`1be7c5e7…`), 42 acts. It lists:
- every act a round-1 answer classed as amending the Mt. or an Mt. amender;
- every act a round-1 reader named as having amended the Mt.

**Discovery.** `discovery-r2`. It was sealed read-only before any packet was built:

| File | SHA-256 |
| --- | --- |
| `candidates.jsonl` | `b2f02cea…` |
| `hits.jsonl` | `036101dd…` |
| `summary.json` | `3544bea1…` |

There were 1,191 candidates, of which 575 were new.

**Selection rule**, fixed before reading:
- every new act, Constitutional Court decision and unsegmented region (178);
- a seeded control sample of 30 of the 397 decrees, seed `20261218/mt-ledger/r2-decree-control`.
  A decree cannot amend an act, so the sample tests that rule.

**Packets and readers.**
- Packets: `packets-r2` (208), manifest `e8b4f432…`.
- Brief: addendum `INSTRUCTIONS-ledger-r2.md` (`68de1485…`).
- Assignment: `ledger/assignment-r2.json` (`1c2539c5…`), 16 fresh readers.

**Round 2 answers.**
- Seal: all 208 were answered; sealed at 17:30Z, `ledger/answers-r2.sha256`
  `c0555693…`.
- Relations:

  | Relation | Packets |
  | --- | ---: |
  | mentions only | 118 |
  | amends an Mt. amender | 84 |
  | amends the Mt. | 3 |
  | lifecycle | 3 |

- The three direct Mt. amendments are unsegmented issue copies of acts already in round 1.
  Round 2 found no new direct amender.
- All 30 decree controls are mentions only.

## Consolidation and second-order adjudication

**Consolidation.** `tools/mt_ledger_consolidate.py` merges both rounds on (instrument, carrier
section, Mt. unit, operation). The pre-adjudication consolidation
(`consolidated/pre-second-order.json`) has:
- 390 first-order operations, in 45 instruments: 41 acts and 4 Constitutional Court decisions;
- 356 second-order instructions.

**Second-order adjudication.** Whether a second-order instruction reaches the Mt. depends on:
- what it amends in the amending act;
- when it does so: an amending provision is spent once it has taken effect (Jat. 12. § (2)).

A mechanical section match is not enough: an amendment of the act's commencement clause, or
of a subtitle that contains the Mt. carrier, reaches the Mt. without naming it. So every
second-order instruction is decided by a reader.

**Adjudication materials.**
- `tools/mt_ledger_second_order.py` builds one packet per amended act: 27 packets, 356 items,
  manifest `73c5ddd3…`.
- Brief: `INSTRUCTIONS-second-order.md` (`d91723c1…`).
- Assignment: `second-order/assignment.json` (`fab629a8…`), 9 fresh adjudicators.

**Pipeline separation.** No pipeline output has been compared with any ledger answer.
`tools/mt_discovery_differential.py` was written before the final seal, from the record
format alone. It is not run until the final ledger digest is committed.

**Adjudication results.**
- All 27 packets and all 356 items were answered. They were sealed read-only:
  `second-order/answers.sha256` `abad0221…`.
- Decisions:

  | Decision | Items |
  | --- | ---: |
  | other unit of the amended act | 323 |
  | not an amendment | 21 |
  | spent | 8 |
  | reaches the Mt. | 4 |

- **Not an amendment** covers ministerial declarations that a condition was met, for acts
  whose Mt. provisions they do not govern.
- **Spent** covers repeals of whole Mt.-amending acts years after they took effect, and changes
  to an act's own self-repeal year.
- **Reaches the Mt.** The four items are two events, each reached through two packets. Both
  come from **30/2022. (VI. 7.) ME határozat**, which fixes 2022-06-01 as the day these Mt.
  changes took effect:
  - *2021. évi CXXX. törvény* 74. §, which replaces Mt. 87. alcím (196. §);
  - *2022. évi V. törvény* 63.–64. §, Mt. 214. § (1) f) and 298. § (5).
- **The negative-sample finding is corrected.** *2013. évi CXXXIV. törvény* 9. § postpones
  only 27., 30. and 36. § of *2013. évi CIII. törvény*, which are not its Mt. carriers. So the
  second-order form the negative sample raised does not, in this instance, reach the Mt.

**Final ledger.**
- File: `consolidated/mt-ledger.json`, built by `tools/mt_ledger_consolidate.py` with
  `--second-order`. It was sealed read-only at 2026-12-17T17:39Z.
- **SHA-256 `27f74b2442837a3d24d005047213d88034527105c4bbc4cb1ffc3ef2e5804dbd`.**
- Contents:
  - 390 first-order operations, in 45 instruments (41 acts and 4 Constitutional Court
    decisions): REENACT 174, REPLACE_TEXT 118, INSERT 69, REPEAL 15, ANNUL 7, REPEAL_TEXT 4,
    REPLACE_TITLE 2, other 1;
  - 2 commencement determinations, both by 30/2022. (VI. 7.) ME határozat;
  - no Helyesbítés of the Mt. in the holdings.
- The `resolution` field on second-order entries is the mechanical section match made before
  adjudication. `decision` is the adjudicated result and is the one that counts.

**This digest is committed before any comparison with pipeline output.**
