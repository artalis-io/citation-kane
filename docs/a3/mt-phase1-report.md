# Experimental A3, Phase 1: the independent Mt. ledger and the discovery differential

Status: **experimental, internal.** No qualification claim, no production claim, and no
external publication. The procedure, seals and digests are in [mt-ledger-log.md](mt-ledger-log.md).

> **Superseded counts.** The counts below are as first reported: ledger v1, matching rules v1. The
> reconciliation ([mt-reconciliation.md](mt-reconciliation.md)) corrects the ledger consolidation
> and the matching rules. Ledger v2 has **384** operations: 276 applied (71.9%), 104 held, 1
> visible but unsupported, 3 silent. Frozen and Phase 0 are still identical. This section is kept
> as reported.

**Target.** The Labour Code, *2012. évi I. törvény a munka törvénykönyvéről* (`TV/2012/1`,
"the Mt."). It was promulgated in MK 2012/2 and took effect on 2012-07-01.

## 1. The ledger

**How it was built.**
- **Discovery.** Plain text search of the raw gazette text from 2012 onwards: 3,156 issues.
  Six routes:
  - the number citation;
  - the title, in any inflection;
  - declared aliases and the bare `Mt.`;
  - amendment and commencement wording near a hit;
  - citations of established Mt. amenders (round 2);
  - correction sections.
- **Reading.** 1,031 packets in all:

  | Packets | Readers |
  | --- | --- |
  | Round 1: 616 candidates plus 100 negative controls | 79 |
  | Round 2: 208 | 16 |
  | Second-order adjudication: 27 | 9 |

  Every reader was fresh and worked from the PDF. Each answer set was sealed read-only before
  the next step.
- **Consolidation.** `tools/mt_ledger_consolidate.py`.
- **Final ledger.** `consolidated/mt-ledger.json`, SHA-256 `27f74b24…5804dbd`. It was
  committed (cc68382) before any pipeline output was compared.
- **Independence.** The parser's records, inventory and account were never read. The ledger is
  never fed to the automatic path.

**What it contains.**

| Item | Count |
| --- | ---: |
| First-order operations on the Mt. | 390 |
| Instruments | 45: 41 acts, 4 Constitutional Court decisions |
| Mt. sections touched | 151 (70 once, 81 two or more times) |
| Second-order instructions read | 356 |
| … that reach the Mt. | 2 events, both commencement determinations |
| Corrections (Helyesbítés) of the Mt. | 0 in the holdings |

**Operations:**

| Operation | Count |
| --- | ---: |
| REENACT | 174 |
| REPLACE_TEXT | 118 |
| INSERT | 69 |
| REPEAL | 15 |
| ANNUL | 7 |
| REPEAL_TEXT | 4 |
| REPLACE_TITLE | 2 |
| other | 1 |

**By year:**

| 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 50 | 83 | 8 | 9 | 15 | 16 | 24 | 38 | 11 | 8 | 95 | 7 | 21 | 2 | 3 |

The 2012 operations are the Mth. (*2012. évi LXXXVI. törvény*), which amended the Mt. before
it took effect.

**Commencement.**
- 379 of 390 operations have a computed calendar date.
- The other 11 are:
  - Constitutional Court decisions (the date of publication, or the day after);
  - two conditional commencements, "on the end of the emergency".

  The two conditional commencements are fixed by **30/2022. (VI. 7.) ME határozat** at
  2022-06-01. They are:
  - *2021. évi CXXX. törvény* 74. § (Mt. 87. alcím, 196. §);
  - *2022. évi V. törvény* 63.–64. § (Mt. 214. § (1) f), 298. § (5)).

**Controls.**
- **Negative sample.** 99 of the 100 regions no route hit were unrelated. The one exception
  was a second-order amendment, which adjudication found does not reach the Mt.
- **Decree control.** All 30 sampled decrees were mentions only. A decree cannot amend an act.
- **Round 2** found no new direct amender. Its three direct hits were unsegmented copies of
  round-1 acts.

**Limits.**
- **Holdings gaps.** Four issues are missing: 2019/100, 2022/1, 2026/120 and 2026/142. An Mt.
  change printed only there would be absent from the ledger.
- **A shared assumption.** The ledger and the pipeline both assume that an amending
  instrument names the Mt. The negative sample bounds how often that fails, but does not
  exclude it.
- **Reader error** is controlled by the PDF-first rule, the second-order adjudication and
  third reading of disputes. It is not double-read throughout.

## 2. Discovery differential: frozen A2c.6 (66fd684 records)

**Method.** `tools/mt_discovery_differential.py`, matching rules v1. They were refined after
the first run, and every earlier result is kept:

| Result file | SHA-256 |
| --- | --- |
| `differential/frozen-a2c6.v0.json` | `98ea22f7…` |
| `differential/frozen-a2c6.v1a.json` | kept |
| `differential/frozen-a2c6.json` | final |

The refinements:
- subtitle units;
- range targets `{from, to}`;
- unit comparison down to point and subpoint;
- one count for an instrument and its unsegmented copy;
- re-enactment wording labelled REPLACE_TEXT by readers compared as REENACT.

**Each ledger operation ends in exactly one class.** After 7 copies are merged, 385
operations remain:

| Class | Operations | Share |
| --- | ---: | ---: |
| applied (an application-qualified record on the unit) | 276 | 71.7% |
| held (a record exists, not application-qualified) | 105 | 27.3% |
| visible but unsupported (instrument flagged, no record on the unit) | 1 | 0.3% |
| silent (nothing in the run) | 3 | 0.8% |
| instrument absent | 0 | 0 |

**Instrument discovery.**
- The run finds 44 of the 45 ledger instruments. It names no Mt.-amending instrument outside
  the ledger.
- The missing instrument is 8/2023. (VI. 20.) AB határozat. It declares a provision that had
  already been repealed unconstitutional and bans its application. It changes no text.

**The three silent operations:**
- the 8/2023 AB decision above;
- the two determinations by 30/2022. (VI. 7.) ME határozat. That is an individual decision
  outside the parser's instrument grammar.

**The visible but unsupported operation.**
- *2016. évi XLIX. törvény* 10. § b) repeals **chapter XVII** of the Mt.
- The run has a record for the same section's point a), but it cannot target a whole chapter.

**Pipeline-only records** (no ledger operation): 2, both application-qualified.
- Both come from *2012. évi LXXXVI. törvény* 15. § (1), recorded as REPEAL of Mt. 276. § (2)
  and (3).
- A third reader decided from the PDF (`differential/third-reader-mth.json`). 15. § (1) is a
  transitional rule. The subject of "hatályát veszti" is *a collective agreement*, and Mt.
  276. § (2)–(3) is only the criterion it cross-refers to. Nothing in the Mth. repeals
  276. § (2) or (3).
- **So these are two wrong application-qualified records.** Applied, they would delete two
  paragraphs of the Mt. on 2012-07-01.
- This is a new mechanism, not covered by Phase 0: a cross-reference read as the target of a
  "hatályát veszti" clause whose subject is not a legal unit.

## 3. Remaining blockers

Every non-applied ledger operation, with its specific evidence; the full list is in
`differential/frozen-a2c6.json` under `rows`.

| Blocker | Operations | Where |
| --- | ---: | --- |
| Pre-commencement change: identity verified, waiting on the target's commencement (`pre_target_commencement`, with inventory unresolved; 8 also with payload repair) | 50 | Mth. 85. §: every Mt. re-enactment before 2012-07-01 |
| Instruction and inventory holds (`pre_instruction` with `pre_inv_missing` and `pre_inv_surplus`) | 23 | 2013/103, 2024/57, 2013/252, 2019/126, 2020/65 |
| Inventory unresolved (`pre_inv_unresolved`) | 10 | 2019/126, 2013/252, single others |
| Inventory missing | 4 | 2022/74, 2014/99, 2017/159 |
| Refused: time not verified (`verify_time`) | 6 | 2013/245, 2019/110, 2021/101, 2026/34 |
| Refused: time unresolved (`time_unresolved`) | 4 | 2022/5, 2021/130, the conditional commencements the ME határozat resolves |
| Refused: address not verified | 2 | 2013/252, H/2025/AB/1 |
| Instruction with inventory unresolved | 2 | 2024/28 |
| Payload join, payload repair, source not established | 1 each | 2018/116, 2019/34, 2023/109 |
| Inventory missing and surplus | 1 | 2019/34 |
| No record: chapter target | 1 | 2016/49 |
| Silent | 3 | the AB decision and the ME determination |

**What the blockers say.**
- **Discovery is not the Mt.'s problem.** The pipeline sees every amending instrument and,
  under these matching rules, almost every operation. Only four ledger operations have no
  record.
- **The gap is qualification and time:**
  - the whole pre-commencement history (50 operations);
  - inventory-driven holds (about 40);
  - conditional commencement.
- The audit showed about 61% of policy-3 holds are collateral. These are the operations
  ledger-assisted reconstruction (mode C) would recover.
- **The one correctness failure found so far is not a discovery failure:** two applied
  records that should not exist. Phase 2 measures the correctness of applied records directly.

**Operation labels.**
- 51 matched pairs differ in operation:
  - 50 are the Mth.'s pre-commencement re-enactments, which the run types
    PRE_COMMENCEMENT_CHANGE;
  - 1 is a commencement clause of 2024/29, which the ledger lists as OTHER and the run as part
    of the INSERT it times.
- They are listed on the rows (`op_mismatch`) for Phase 2 reconciliation.

## 4. Phase 0 differential (mode B)

**Run.** `fix/a2c6-phase0` at a006b4a (binding dd749cd), on the frozen inputs, with witnesses
re-issued. Records: `eval/a3/phase0/run/records.jsonl`, SHA-256 `77215a85…d6e2d6`. The
same tool, matching rules (v1) and sealed ledger (`27f74b24…`) were used. The output is
`differential/phase0.json`.

**Result: identical to the frozen run.**
- 385 operations: applied 276, held 105, visible but unsupported 1, silent 3.
- Every row has the same class, record and blockers as in the frozen run.
- The same 2 pipeline-only records remain.

**Why there is no difference.** Phase 0 changed 7,856 records across the corpus
(`eval/a3/phase0/differential-records.jsonl`), and none of them targets the Mt. This was
checked on the changed-record list, not inferred. Which property of the Mt.'s amending
instructions keeps them clear of the corrected mechanisms has not been analysed.

**Consequences.**
- Phase 0 is a corpus-level correction. For the Mt., modes A and B start from the same records.
  Phase 2 still runs both modes, since the experiment design requires it. This result predicts
  they will agree on the Mt.
- **The false repeal from Mth. 15. § (1) persists in mode B.** It is outside Phase 0's scope,
  which was limited to scope binding and typography.
- **The Mt.'s remaining blocker distribution is unchanged** (§ 3). Phase 0's own open issues
  (semantics holds on list instructions, bare "(2) bekezdés" after a qualifier, lists over
  eight designations) do not appear on Mt. operations.
