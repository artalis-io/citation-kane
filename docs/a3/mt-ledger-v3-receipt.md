# Ledger v3 and the evaluation correction receipt (A3 Phase 2.1)

Date: 2026-12-18. Ledger v2 (`1a669e19…`) and every registered Phase 2 output, metric, variant
and deviation are unchanged. This receipt reports the corrected-ledger evaluation separately.

## 1. Independent adjudication

**Packet:** `eval/a3/p21/ledger-adjudication/packet.json`. It holds three questions, answered
from the gazette PDFs alone.

**Adjudicators:** two fresh readers, J1 (`answers-J1.json`, `7a4ef99b…`) and J2
(`answers-J2.json`, `18ecb96b…`). Each worked independently, and neither saw the other's
answers, the ledger, or any reconstruction.

| Question | J1 | J2 | Verdict |
| --- | --- | --- | --- |
| 2013/252 175. § (34) a), Mt. 9. § (2) (p.156) | two substitutions: „személyhez fűződő joga” → „személyiségi joga”; „személyhez fűződő jog” → „személyiségi jog” | the same | **ledger:136 is wrong in v2**: it has „személyiségi joga” for the second |
| 2020/135 40. § c), Mt. 297. § (4) (pp.139–140) | ca) „munkaügyi hatósággal” → „foglalkoztatás-felügyeleti hatósággal”; cb) „munkaügyi hatóságot” → „foglalkoztatás-felügyeleti hatóságot” | the same | **ledger:244 is wrong in v2**: it has „…hatósággal” for cb) |
| 2022/74 151. § (p.134) | f) repeals Mt. 295. § (4), in force 2023-01-01 (255. § (1)) | the same | **not an omission**: ledger:351 already holds it. The Phase 2 reader did not see it because § 295 (4) was not in their packet's unit chain |

## 2. Cause

The raw reader answers (packets L-716 and L-630) record both substitutions correctly.
- The error was introduced by the v2 consolidation (`tools/mt_ledger_consolidate.py --v2`,
  `regroup_v2`).
- When it splits a group into several substitutions by (carrier, old text), it reset `carrier`
  and `old_text`.
- It copied every other per-operation field from the group's first member: `new_text_head`,
  `new_text_tail`, `scope`, `commences`, `count`, `where` and `evidence`.
- Ledger v2 has 4 split entries, and the defect changed 2 of them.

The defect is in my consolidation code, not in the readers.

## 3. Ledger v3

`tools/mt_ledger_v3.py` re-derives each split entry's per-operation fields from its raw answer
operation, which it finds by packet, carrier, old text and unit.
- **Output:** `eval/a3/mt-ledger/consolidated/mt-ledger.v3.json`, SHA-256
  `352ec249cfe40b19bb669991c2cd7ee3d4c341b1aa707b148536615fe7daf4c4`.
- **Receipt:** `mt-ledger.v3-receipt.json` (`0d8c0d3a…`).

**Contents:**
- 4 split entries, 2 corrected (ledger:136 and ledger:244), 0 unresolved.
- Each corrected entry is marked `v3_corrected`.
- Both corrections match the adjudicated gazette text.
- No other entry differs from v2.

## 4. Corrected-ledger evaluation (separate from the registered results)

| Measure | C (ledger v2, registered) | C-v3 (ledger v3) |
| --- | --- | --- |
| Events changed | – | 2 (ledger:136, ledger:244 payloads) |
| T: the two affected payloads against the adjudicated text | 0 / 2 equal | **2 / 2 equal** |
| U, unflagged incorrect, changed (Hajek) | 6.5% (8 of 158) | 6.5% (8 of 158) |
| Final-date determination, changed | 68.6% | 68.6% |
| Silent omissions | 0 | 0 |

**U does not move** because the registered C run held both affected units: one sits in the
2013/252 § 175 atomic group, the other is downstream of a refusal.
- The three ledger:244 errors in the post-hoc `C-carrier` variant are the ones v3 removes.
- A and B do not read the ledger. Their deterministic scores against v3 equal those against v2.

## 5. Recurring against independent defects

The registered Phase 2 counts treat each unit-date as an item, so one defect seen at several
dates counts several times. Grouped by defect instance:

| Defect instance | A/B unit-dates | C unit-dates | C-carrier unit-dates |
| --- | ---: | ---: | ---: |
| Closing words, § 85 (1) c) | 1 | 2 | 2 |
| Closing words, § 88 (1) a) | 1 | 1 | 1 |
| Closing words, § 101 (1) i) | – | 1 | 1 |
| Closing words, § 113 (1) c) | 1 | 1 | 1 |
| Closing words, § 135 (2) l) | – | 1 | 1 |
| Closing words, § 205 (1) b) | – | 2 | 2 |
| Closing words, § 287 (2) b) | 1 | 1 | 1 |
| Closing words, § 295 (1) i) | – | – | 3 |
| Payload split at a reference, § 43 (3)–(4) | 1 | – | – |
| Payload split at a reference, § 64 (3)–(4) | 1 | – | – |
| Subtitle 87 title absorbs § 196 | – | 1 | 1 |
| Base: „ahelyben” (§ 17 (2)) | 1 | 1 | 1 |
| Base: missing space (§ 229 (7)) | 1 | 1 | 1 |
| Ledger:244 (v2 consolidation) | – | – | 3 |
| **Unit-dates** | **8** | **12** | **18** |
| **Independent instances** | **8** | **10** | **12** |

Grouped by defect class, the independent classes are:
- closing-words ownership;
- payload label against reference;
- subtitle compound;
- base extraction;
- ledger consolidation.

That makes 3 engine classes, 1 base class and 1 ledger class.

## 6. Snapshot dates

The 2026-12-31 snapshot is a **prospective reconstruction from the publications available
now**. The actual corpus cutoff is issue 2026/194, whose latest instrument is dated 2026-12-12.
Phase 2.1 evaluations add a snapshot at 2026-12-12 beside 2026-12-31.
