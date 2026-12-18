# Experimental A3, Phase 2: addendum (findings after the report)

Date: 2026-12-18. The registered Phase 2 outputs, metrics and report (f5254f8) are unchanged.
This addendum records defects found during Phase 2.1 development that bear on how the Phase 2
results should be read.

## 1. Silent errors in registered mode C outside the U sample

**The defect.**
- The registered mode C driver passes a Constitutional Court annulment of *words* as a
  whole-unit ANNUL. There are two:
  - **ledger:000.** H/2014/AB/17 annuls „a felmondás közlését megelőzően” in § 65 (5).
  - **ledger:001.** H/2023/AB/22 annuls „– tanácskozási joggal –” in § 276 (8).
- The engine ends the unit, although the unit stays in force without the annulled words.

**Census of the sealed C states (47 dates):**

| Unit | Wrongly "repealed, determined" | Main dates |
| --- | --- | --- |
| § 65 (5) | 7 unit-dates, 2014-05-31 → 2016-04-16 | none |
| § 276 (8) | 11 unit-dates, 2023-10-05 → 2026-12-31 | 2024-07-01, 2025-01-01, 2026-12-31 |

These are **unflagged errors** that none of the 300 U items covered.
- **Count:** 2 independent defects, 18 unit-dates.
- **Effect on the rate:** the U estimate does not include them. They add to registered C's
  unflagged errors, which already fail the threshold.
- **Not caught by the census:** the silent-omission census did not catch them, because the
  operation *was* applied, as the wrong operation.
- **A and B** are not affected: their annulment records were held.

**What follows.** Two census classes are now added to Phase 2.1 evaluation:
- **wrong-operation-semantics:** an applied operation whose engine effect differs from the
  ledger operation's scope;
- **end-of-unit:** every unit a run reports determined as repealed or absent, checked against a
  ledger repeal or annulment *of the unit* effective by then.

The fix is the mode C flag `--annul-words text` (fix/a3-p21-modec, 69f4c69), which is off by
default.

## 2. Correction: the base split is right; tools read containment wrongly

**Retraction.** An earlier version of this section reported the base split placing subtitles
83–87 one section early. **That was wrong.**

**The actual defect is in tooling.** Three components took the base tree's unit *list* as document
order:
- the Phase 2 scorer's `containers()`;
- the Phase 2.1 payload branch's subtitle-heads rule;
- the mode C driver's independence rule.

The list is nested, not ordered: alcím:2, at byte 400, is listed before § 1, at byte 152.

**The independent check.** An independent reference of the promulgated hierarchy was built from
the gazette PDF alone, with every heading checked on the page images
(`eval/a3/p21/hierarchy/mt-hierarchy-reference.json`):
- 5 parts, 24 chapters, 118 subtitles and 299 sections, with nothing unresolved;
- ordered by byte position (`spans.text[0]`), the base tree matches it exactly: 0 mismatches in
  subtitle, chapter or part across all 299 sections.

**Erratum to the Phase 2 scores.** This only affects which units count as changed provisions,
through operations on subtitles and their sections.

| Run | Changed-provision determination: reported | Corrected |
| --- | ---: | ---: |
| A, B, B-phase0b | 49.3% (269/546) | 49.9% (276/553) |
| C | 68.6% (365/532) | 69.0% (372/539) |
| C-carrier | 79.1% | 79.4% |

**Unchanged by the erratum:**
- all-unit determination;
- U (unflagged incorrect, all and changed);
- P, T and F;
- silent omissions (v2 and v1);
- provenance and temporal ordering.

The recomputed scores are in `eval/a3/p21/eval/score-*-erratum.json`, and the registered score
files are unchanged. The two Phase 2.1 tools are corrected:
- **Mode C driver:** d31ee17. Its grouping decisions are unchanged.
- **Payload branch:** being fixed. Its compound refusal of subtitle 87 stands, because the payload
  holds only § 196 while the subtitle heads §§ 196–197.

## 3. Silent lifecycle error in every mode: the postponed commencement

Found by the Mth. timing investigation.
- **What the Mth. did.** 85. § (47) (MK 2012/80, p.63) re-enacts Mt. 298. § before the Mt. takes
  effect. It postpones the commencement of §§ 53, 115–131, 133 and 148–152 to 2013-01-01.
- **What the drivers did.** They read only the promulgated 298. § (1), so every mode reports those
  units **in force** from 2012-07-01 (determined: A 120 units, B 120, C 126).
- **What the law was.** They were awaiting commencement until 2013-01-01.

The texts are right. The lifecycle state is wrong, on every main or pair date in that window. Only
2012-07-01 falls in it.

**Why the measures missed it.**
- The registered measures compare texts, so the U sample does not see a state error.
- The silent-omission census does not either, because the ledger's 85. § (47) re-enactment is
  applied in C. Its commencement effect is not modelled.

**Next.** This is a new census class, the lifecycle state against established commencement. The
fix needs the base commencement read per section, as amended before it took effect. That is a
separately authorised corrective, not done here.

## 4. Further silent errors in registered mode C (destructive-scope census, fix/a3-p21-scope)

The exhaustive census (`tools/mt_scope_census.py`) adds the following.

**A third annulment of words.**
- H/2025/AB/1 (ledger:003) annuls only the last phrase of sentence 2 of § 146 (2). It went through
  the same wrong conversion, so the unit is "repealed, determined" at 5 unit-dates.
- Registered C therefore has **23 silent unit-dates** from words annulments: § 65 (5) 7,
  § 276 (8) 11, § 146 (2) 5. It also has 31 repealed-but-undetermined unit-dates for § 65 (5).

**A chapter repeal that does not reach its sections.**
- The engine keeps containers as flat addresses. So 2016/49's repeal of chapter XVII
  (ledger:151) ends only `fejezet:XVII`.
- §§ 223–227 stay in force **and determined**: **150 silent unit-dates** in every mode C run,
  registered or corrected. This is the largest silent-error source found so far.
- In A and B the repeal is not applied at all, which is the silent omission already reported.

**Neither class was visible to the 300-item U sample.** A permanent exhaustive census is
therefore part of every Phase 2.1 evaluation.

## 5. Ledger v2 consolidation

See the [ledger v3 receipt](mt-ledger-v3-receipt.md):
- 2 entries were corrected after independent adjudication;
- an order dependence affecting 12 entries' representative wording is now made explicit.
