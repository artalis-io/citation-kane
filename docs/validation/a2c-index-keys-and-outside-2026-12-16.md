# A2c audit: the 19 missing index keys, embedded instruments, and OUTSIDE targets, 2026-12-16

Part of the comprehensive qualification audit
([design](a2c-qualification-audit-design-2026-12-15.md)). The implementation is
unchanged at **decbefe**; this receipt only investigates. Run: `run-step4c`,
witnesses `witness-step4c`. Data: `eval/a2c-audit/qualification/index-keys-19.json` and
`embedded-census.json` (data directory).

## A new reconstruction-critical defect

**Five records qualified for application have the wrong commencement.** They are
TV/2012/17 § 5, re-wording five provisions of the stability act (TV/2011/194 § 13
(1) a), c), h), § 17, § 34 b)).
- **The source:** TV/2012/17 § 8 says it commences the day after promulgation,
  2012-03-31.
- **The records:** they carry 2012-10-01.
- **The cause:** the index never split TV/2012/18 from TV/2012/17. TV/2012/18's
  heading is printed "A 2012. évi XVIII. törvény", with a leading article.
  - Its text stays in TV/2012/17's file, so the kernel read TV/2012/18 § 45 (2),
    "Az 5. § 2012. október 1-jén lép hatályba", as a special rule for TV/2012/17's
    own § 5.

They join the audit's reconstruction-critical list. As the audit requires, the fix is
deferred.

## The 19 keys

All 19 keys sit inside the index's coverage, so none is `OUTSIDE`. They account for 982
target references in the 962 structurally verified records. Classified against the
gazette text:

| Class | Keys | References | Status |
| --- | ---: | ---: | --- |
| **A.** The issue was never acquired. The archive manifest records it missing: 2019-100, 2022-001, 2026-120. | R/2019/MVM/9, R/2022/MK/1, R/2026/KORM/133 | 27 | expected but missing |
| **B.** Published in an acquired issue, but not split out. | TV/2011/209, R/2018/AM/8, R/2011/NGM/55, R/2011/NFM/92, R/2012/NEFMI/22, R/2012/KIM/50, TV/2012/18, R/2021/PTNM/1, TV/2012/7 | 918 | expected but missing |
| **C.** Misprinted in the instrument's own heading, and corrected by a corrigendum. | TV/2011/200 ("CXCX."; a keyless row), R/2018/NVTNM/9 ("9/208.") | 26 | expected but missing |
| **D.** The citing text misprints the issuer. The number and date identify exactly one instrument. | R/2013/FVM/66 → VM/66, R/2013/FVM/108 → VM/108, R/2015/VM/35 → FM/35, R/2019/FM/47 → AM/47 | 9 | unique under another designation |
| **E.** The citation identifies no instrument. | R/2012/FVM/22 "(III. 30.)" | 2 | ambiguous, unresolved |

**Class B in detail:**
- **Missed heading forms:**
  - an act's heading with a leading article ("A 2012. évi …");
  - a date printed "(VI. 29. )", with a stray space;
  - an issuer printed over two lines.
- **Where the text went:** in eight of the nine, it stays in the previous instrument's
  file (for example, TV/2011/209 inside TV/2011/208's). TV/2012/7 is its issue's
  first instrument, and its text is in no file.

**Class E in detail:** the citation is in R/2013/VM/8 § 8 (3) and (4).
- Paragraphs (1), (2), (5) and (6) of the same section amend "22/2012. (III. 9.)
  VM".
- The context points to R/2012/VM/22, but the citation alone does not.

**A correction to my preliminary account.** It called the class-D and class-E keys
"likely misread". The parser read every one of them exactly as printed: the
misprints are in the gazette. It also called the class-B instruments "absent from
fully indexed issues". In fact, all but TV/2012/7 are present, inside another
instrument's file.

**Current treatment is correct.** No record targeting any of the 19 keys is above
`structurally_verified`.
- **Classes A–C** wait for the index.
- **Class D** could be resolved by number and date, but only by an explicit,
  witnessed rule.
- **Class E** stays refused.

**The other five structurally verified records** are held by the witness check, and
correctly so:
- **3 records on R/2026/EUM/1:** the index folds "EüM" (health) and "EUM" (EU
  affairs) to one key, so the key is `AMBIGUOUS`.
- **2 records on R/2013/EMMI/49:** the heading prints (VII. 10.) and the index says
  2013-06-10, so the date disagrees.

So 962 = 957 `UNKNOWN` + 3 ambiguous own key + 2 date disagreements.

## Embedded instruments across the corpus

The 19 keys reveal a merge only when someone cites the embedded instrument.
`tools/index_embedded_census.py` looks for one in every indexed file. It finds 44
embedded headings in 43 files. It is a lower bound: it misses NGM/55, whose heading
follows an unclosed annex quotation. A few hits are false, for example a quoted
amendment in R/2022/PM/27.

**Records after an embedded heading:**
- **None from a genuine embedded instrument.** Its provisions yield no records,
  accepted or refused.
- **So no record carries the wrong instrument.** The cost is coverage: for
  example, TV/2012/18's 45 sections amending the food-chain act are absent.

**Records before an embedded heading:** 170 qualified for application, plus NGM/55's
129. Each was checked against both parts' commencement clauses.
- **Five are wrong:** TV/2012/17 § 5, above.
- **The rest are right by coincidence.** The embedded instrument's rule gives the
  same date, so a date taken from it would match anyway.
  - The common cases are "a kihirdetését követő napon" on both sides, and both
    instruments commencing 2012-01-01.

**The guard this needs:** a commencement must come from the instrument's own closing
provisions, never from text after another instrument's heading. That belongs with
the fixes the audit holds back.

## Pre-November-2011 targets in the totals

A target before the index's complete coverage is `OUTSIDE`. It is identified by its
designation alone, and identity does not block on it.

| Level | Records | Of which with an `OUTSIDE` target | Target references: pre-2011 | 2011, before coverage | `UNIQUE` |
| --- | ---: | ---: | ---: | ---: | ---: |
| qualified_for_application | 288,836 | 148,028 (51.2%) | 139,854 | 11,272 | 145,364 |
| identity_verified | 9,523 | 4,939 | 4,580 | 382 | 4,725 |
| structurally_verified | 962 | 2 | 3 | 0 | 3 (+982 `UNKNOWN`) |

**What this means.** About half of the application-qualified records name an
instrument that no index entry confirms.
- **Their binding rests on:**
  - the designation as printed;
  - the verifier's checks;
  - the audit's instrument field.
- **The comprehensive audit's estimate** scored the instrument field on these
  records, along with the rest.

**The 2011 rule tested against the source.** Of the 305 distinct 2011 keys counted as
`OUTSIDE`:
- none has its heading in any of the 39 acquired 2011 issues (issue 128 onwards);
- the two textual hits, TV/2011/75 and TV/2011/113, are wrapped citations.

**The rule's weakness.** It assumes the lowest number the index holds for an issuer
and year is the first instrument covered. A missed instrument below that number
would read as `OUTSIDE` rather than `UNKNOWN`. None was found.

## Further index observations (no record affected)

- **R/2012/NFM/94:** published 2011-12-30. The heading itself prints "94/2012.",
  and the index follows it.
- **Issue 2026-142:** also missing; no cited key reveals it.

## Not changed

The implementation, the index and the witness provider are all unchanged. These are
for review together with the audit's other findings:
- the five records above;
- the index's splitting faults;
- the commencement-boundary guard;
- any number-and-date resolution rule for class D.

## Correction, 2026-12-16

**"Plus NGM/55's 129"** is the count of non-refused records in R/2011/KIM/41's file.
113 of them are application-qualified and 16 are identity-verified. The checked
application-qualified records before an embedded heading are therefore:
- 160 in the genuine host files;
- 113 in KIM/41's file;
- 273 in all: 5 wrong (TV/2012/17), 268 correct.

The census's 170 includes 10 from R/2022/PM/27, whose "embedded heading" is a false
positive.

See [the A2c.5 design](../design/a2c5-source-integrity.md).
