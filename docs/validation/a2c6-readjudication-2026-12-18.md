# A2c.6 independent re-adjudication after the scope-scorer correction, 2026-12-18

**The scorer defect.** The scope comparison of `tools/qualification_audit_score.py`
(corrected in ea0104d, [scorer correction](a2c6-scorer-correction-2026-12-18.md)) faulted
records whose own scope matched the auditor's.

**What was re-adjudicated.** These sets, by blind adjudicators who saw neither the scorer's
verdicts nor which set a packet belonged to:
- the twelve retrospective failures;
- every case the corrected scorer changes;
- every case whose scope it still faults;
- a control sample.

**Preserved:**
- the original audits, their reports and the provisional re-scoring;
- the verdicts, in `eval/a2c6/readjudication/verdict-01.json` … `verdict-07.json`;
- the synthesis, in `synthesis.json`.

**Registration before adjudication:**

| Sets | Registration | SHA-256 |
| --- | --- | --- |
| (a)–(c) | `registered.sha256` | `2fc2a933…` |
| (d) | `registered-d.sha256` | `f384327a…` |

## Results

| Set | Packets | Finding |
| --- | ---: | --- |
| (a) The 12 retrospective failures of the development qualification | 12 | **All 12 current policy-3 records are correct.** See the breakdown below |
| (b) Cases the corrected scorer changes | 18 | 17 correct as audited. qa-0745 is wrong (old text keeps a closing mark), as the provisional rule said |
| (c) Controls: cases the original scorer judged right in every field | 40 | 39 correct. **1 scorer false negative: qa-1460** |
| (d) Cases whose scope the corrected scorer still faults | 95 | 53 correct, 42 wrong. Policy 3 holds 39 of the 42 and 1 has no record; **2 stayed qualified: qa-0992 and rc-0233** |

**Set (a), the 12 retrospective failures:**
- **The 7 scorer cases are correct as audited.** Their scope equals the auditor's.
- **The 5 payload cases were wrong as audited.** Their policy-3 records render exactly the
  wording the adjudicators established independently, before comparing.

**Set (d), the 42 wrong records:**
- they are sub-unit scope faults: table rows and cells, marked parts of annexes, words cancelled
  or repealed;
- plus two payloads and two UNRESOLVED operations.

## The remaining escapes, and the rule added

**One mechanism.** qa-1460, qa-0992 and rc-0233 share it: **one quoted phrase with the plural
"szövegrészek"**, meaning every occurrence, recorded as one exactly-once replacement.

**The inventory now records such a phrase as an every-occurrence obligation** (`every`), which
no exactly-once record meets. All three are held, and they are regression cases.

**The cost.** With several locations the plural is ambiguous between one occurrence per
location and several. Two re-adjudicated correct records are therefore held:
- qa-1555;
- the positive control qa-1804.

They move to known collateral with that reason. The rule is not narrowed to recover them.

## What this establishes, and what it does not

**Established:**
- **On the development sample,** every genuine critical error the audits and this
  re-adjudication found is now held or repaired by policy 3.
- **The scorer.** Its correction is confirmed. Its false-negative rate on a control sample is
  1/40 (2.5%, Wilson 95% 0.4–12.9%).

**Not established:**
- **Generalisation.** These cases shaped the rules, so this is development evidence, not an
  independent estimate.
- **The baseline itself:** its records as audited still contain the 42 set-(d) faults and the
  payload faults. Its corrected critical rate is reported in the scorer-correction receipt and
  stays provisional for the cases outside these sets.
