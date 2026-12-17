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
