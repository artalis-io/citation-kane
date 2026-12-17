# A3 phase 0b: the destructive predicate's subject, 2026-12-17

The frozen A2c.6 run (`eval/a2c6/final/run`, control 66fd684, binary identical at 9b45c4a)
qualified two records for application that would delete two paragraphs of the Labour Code:
REPEAL, carrier TV/2012/86 § 15 (1) (Mth.), targets TV/2012/1 § 276 (2) and § 276 (3). The
provision reads „A kollektív szerződés – ha a kollektív szerződést kötő szakszervezet vagy a
szakszervezeti szövetség az Mt. 276. § (2)–(3) bekezdése alapján nem jogosult kollektív
szerződés kötésére – 2013. január 1. napján hatályát veszti." The subject of „hatályát veszti" is a
collective agreement; Mt. 276. § (2)–(3) is only its criterion. A third reader confirmed this from
the PDF (`eval/a3/mt-ledger/differential/third-reader-mth.json`, the one file of the sealed ledger
read for this phase; no ledger fact entered a fixture, lexicon or rule).

Phase 0b corrects the general mechanism, not the sentence. Branch `fix/a3-phase0b` from 9b45c4a;
the frozen control and the phase 0 and A3 branches are untouched. Measured on 2026-12-17 on macOS
arm64 (Apple clang; gcc-14 build checked).

## 1. The invariant

> No destructive operation may be qualified solely from a reference to a provision plus
> language governing its applicability.

The destructive operations are REPEAL, REPEAL_TEXT, CANCEL_COMMENCEMENT („nem lép hatályba") and
ANNUL. (The parser recognises no other destructive predicate: „hatályon kívül helyezi" and
„elhagyja" produce no record.) A destructive record is accepted only when the verifier reads each
of its targets as the destructive predicate's subject (or a court's object): the unit itself, not
a provision cited as a criterion („alapján", „szerinti"), a locator („a 47. §-t megelőző alcím"),
a time („… bekezdésével egyidejűleg") or a ground („… bekezdésére tekintettel"). Where the reading
cannot establish the subject, the record is refused, never guessed.

## 2. The mechanism

**Where the defect came from.** Recognition (src/amend/amend.c, `recognise`) reads the verb
anywhere in the carrier's unquoted words („atályát veszti" → REPEAL) and every unit the carrier
cites becomes a target. Nothing asked what the cited unit is to the verb. The independent
verifier's operation check (src/verify/verify.c, `check_operation`, decided by
src/verify/opdecide.c) checked a quoted payload in the item, the pairing of text operations, the
insertion and replacement verbs and quoted targets, but not the subject; it confirmed the record,
and the kernel accepted it on that confirmation.

**The rule (src/verify/verify.c, `target_subject`, `subject_of`; src/verify/verify.h,
`vf_subject`).** For every target of a destructive record with cited, context or instrument
evidence, the verifier reads, in the evidence's span, each designation that names the target (its
own designator chain, read up to that designation's end, matched to the target's address with
`cik_vf_names`), and classifies what follows the designation's head noun:

| Reading | When | Decision |
| --- | --- | --- |
| `VD_UNIT` (the subject) | the head is unmarked („bekezdése", „§-a", „pontja", „melléklet", an act) and what follows is list material (a comma or coordinator, then the list's last conjunct read the same way), the predicate („hatályát", „nem lép"), a time before it („2013. január 1-jén", „a hatálybalépését követő"), the next item's label, a proviso („azzal, hogy"), or the words of a part („második mondata", „nyitó szövegrésze", „5. sora"); a possessor („bekezdésének") followed by its part, its quotation, or „…-t megállapító rendelkezése"; a locative („bekezdésében") whose quotation follows before any criterion word; a court's „… alaptörvény-ellenes / alkotmányellenes / sérti …, ezért azt megsemmisíti", or the accusative object of „megsemmisíti" | confirmed |
| `VD_CRITERION` | a criterion, locator or time word follows the designation („alapján", „szerint", „szerinti", „értelmében", „tekintetében", „vonatkozásában", „tekintettel", „alapuló", „foglalt(ak)", „meghatározott", „megjelölt", „említett", „előírt", „rögzített", „felsorolt", „kivételével", „alkalmazásában/-akor/-áról", „alkalmazása", „alkalmazni", „alkalmazandó", „rendelkezéseit", „rendelkezéseinek", „előtti", „utáni", „megelőző(en)", „követő(en)", „tartozó", „kapcsolódó", „magában", „megállapított", „megállapító", „módosított", „módosító", „hatálya", „hatályán", „hatálybalépésével/-kor", „hatályvesztésével", „egyidejűleg", „foglaltaktól", „eltérően"), or the head is in an oblique case („bekezdésére", „§-ával", „§-ához", „§-ától", „§-áig") | contradicted |
| `VD_UNREAD` | anything else (an unknown word follows), or the evidence lies outside the carrier's words | unread |

A record's reading is its worst target's (criterion over unread over unit). A target is the
subject when any designation naming it is („R5. 47–50. §-a és a 47. §-t megelőző alcím": § 47 is
named by the range, a subject, and by the locator). Designations coordinated in the same case
share their last conjunct's reading („az Átmtv. 2. § (1) bekezdése, 6. § (1) bekezdése, valamint
7. § (1) bekezdése alapján megtett nyilatkozatok": all three are criteria), unless the next
conjunct only locates another unit („az R. 15. §-a és a § előtti alcím") or is in another case. A
criterion word governs the list it follows, not a designation after the list has ended („… 44. §
(1) bekezdésében a … törvény 207. §-ával megállapított „…” szövegrész": a subject). As the address check
does, the reading starts from the parser's evidence spans; it then reads the text with the
verifier's own designator chain and word lists, never the parser's readers.

**The decision (src/verify/opdecide.c).** `vf_op_facts` gains `subject`. For a destructive
operation, `VD_CRITERION` contradicts it (after the court and quotation checks) and anything but
`VD_UNIT` leaves it unread (after every contradiction). The verifier then does not confirm the
carrier (`cik_vf_confirmed`), and the kernel refuses the record with `verify_carrier` (the
existing mechanism: no new qualification reason bit, so no decoder changed). `amend-dump` prints
the reading as `"destructive_subject": "criterion"` or `"unread"` on the record (am_edit.subject),
beside `"verify": {"operation": "contradicted" | "unread"}`.

## 3. Fixtures and controls

**Unit tests (test/test_verify.c, `test_phase0b`): 35 real-text fixtures, 11 further checks and the decision for each destructive operation.**
Each fixture is a carrier as the views of its issue hold it (`eval/a2c6/devq/views`), with its issue
and its bytes in the issue text (`mk/text-raw`); the expected operation status and reading are
fixed. Positive controls: 19 from 18 instruments, including repeals with transitional language,
list repeals, „nem lép hatályba", a court's annulment and a whole act. Negative controls: 16 from 15
instruments, Mth. 15. § (1) first. Further checks: Mth. 15. § (2) (no destructive verb, so no record;
were one proposed, the paragraph is a criterion), the Kbt. 181. § (1) repeal with transitional
language quoted as new wording in 2011-157 („A közbeszerzésekrõl szóló 2003. évi CXXIX. törvény 2012.
január 1-jén hatályát veszti, rendelkezéseit … alkalmazni kell": confirmed), a court's ground beside
its object in one record (H/2011/AB/165 5.: contradicted; the object alone: confirmed), an oblique
case alone (H/2011/AB/165 1.), two unknown continuations (R/2021/BM/12 § 4, TV/2011/193 § 184), an
evidence span outside the carrier, a non-destructive operation, and the decision for each
destructive operation and for an insertion.

**Corpus regression class (test/regress/a3-phase0b-destructive.json, `phase0b_destructive_subject`
of tools/a2c6_regress.py, gated by `--strict 3`).** The same carriers in the full pipeline:
negative cases must have no accepted record of the operation and target and an unconfirmed
operation; positive cases must keep their record with its operation confirmed, the frozen run's
support and, with witnesses, at least the frozen run's level; Mth. 15. § (2) must yield no
destructive record.

Negative (19 cases, 17 instruments; level in the frozen run):

| Case | Issue | Carrier | Operation | Target | Issue bytes | Frozen | What the unit is |
| --- | --- | --- | --- | --- | --- | --- | --- |
| p0b-neg-01 | 2012-080 | TV/2012/86 § 15 (1) | REPEAL | TV/2012/1 § 276 (2) | 10684–11041 | application | Mth. 15. § (1): a collective agreement loses effect; Mt. 276. § (2)–(3) is its criterion |
| p0b-neg-02 | 2012-080 | TV/2012/86 § 15 (1) | REPEAL | TV/2012/1 § 276 (3) | 10684–11041 | application | Mth. 15. § (1), the range's second paragraph |
| p0b-neg-03 | 2019-119 | TV/2019/61 § 2 | REPEAL | TV/2018/131 § 2 (1) | 3771–3916 | application | declarations made under three provisions lose effect: coordinated criteria |
| p0b-neg-04 | 2020-263 | R/2020/KORM/530 § 6 | REPEAL | TV/2020/100 § 19 (17) | 102007–102125 | application | "… bekezdése szerinti kollektív szerződések … hatályukat vesztik" |
| p0b-neg-05 | 2024-069 | R/2024/KORM/137 § 32 (10) | REPEAL | TV/2012/205 § 44/A | 143315–143564 | application | "A Hjt. 44/A. §-a alapján megkötött … megállapodás hatályát veszti" |
| p0b-neg-06 | 2016-060 | R/2016/NGM/12 § 10 (1) | REPEAL | R/2011/NGM/18 § 2 | 307835–308052 | structural | "2. §-a alapján megadottnak tekintett engedélyek … hatályukat vesztik" |
| p0b-neg-07 | 2026-135 | TV/2026/51 § 18 (1) | REPEAL | TV/2003/3 § 6 | 47053–47373 | structural | "6. §-a alapján tett … nyilatkozatok … hatályukat vesztik" |
| p0b-neg-08 | 2023-123 | R/2023/MK/22 § 11 (2) | REPEAL | R/2013/KORM/131 § 6 | 607970–608494 | identity | "6. §-a és … 2. § (7) bekezdése alapján kiállított igazolványok": coordinated across an instrument title |
| p0b-neg-09 | 2014-077 | R/2014/MNB/18 § 14 (4) | REPEAL | TV/2014/16 § 122 (2) | 44632–44761 | identity | "a Kbftv. 122. § (2) bekezdésével egyidejűleg hatályát veszti": a time |
| p0b-neg-10 | 2023-090 | R/2023/KORM/245 § 3 (9) | REPEAL | TV/2013/140 § 3 (7b) | 514789–515560 | identity | "… bekezdésében foglaltaktól eltérően": applicability |
| p0b-neg-11 | 2016-130 | R/2016/KORM/257 § 17 | CANCEL_COMMENCEMENT | TV/2011/189 § 132 (1) e) | 23906–24237 | identity | a contract "nem lép hatályba"; "… e) pontjára tekintettel" |
| p0b-neg-12 | 2012-182 | R/2012/VM/150 § 29 a) | REPEAL | R/2009/FVM/67 § 7 (1) | 934903–935471 | structural | transitional applicability: "… rendelkezéseit 2013. június 30-ig alkalmazni kell" |
| p0b-neg-13 | 2024-117 | R/2024/KKM/15 § 1 | REPEAL | TV/2022/5 § 5 (7) | 91471–91706 | application | a decree repealed by its title, which cites "5. § (7) bekezdése szerinti országok" |
| p0b-neg-14 | 2020-282 | TV/2020/150 § 23 1. | REPEAL | TV/2013/240 § 10/A | 374475–374511 | application | a locator: "10/A. §-át megelőző alcíme" |
| p0b-neg-15 | 2022-122 | R/2022/KORM/260 § 7 (2) | REPEAL | TV/2022/6 § 6 | 12647–13205 | refused | "a 6. § szerinti rendeletben dönt …": the decree itself loses effect |
| p0b-neg-16 | 2011-155 | H/2011/AB/165 5. | ANNUL | TV/2010/185 § 61 (2) | 344780–346800 | structural | a court: the ground of the decision ("az Alkotmány 61. § (2) bekezdésére tekintettel") |
| p0b-neg-17 | 2011-155 | H/2011/AB/165 1. | ANNUL | TV/2010/104 § 14 (1) | 342425–346800 | structural | a court's grounds in an oblique case ("a 14. § (1) bekezdésére, … tekintettel") |
| p0b-neg-18 | 2021-085 | R/2021/BM/12 § 4 | REPEAL | R/2013/NFM/7 § 2 | 7998–8676 | identity | the whole section recorded where its point r), established by another decree, is repealed: not established, held |
| p0b-neg-19 | 2011-163 | TV/2011/193 § 184 | CANCEL_COMMENCEMENT | TV/1995/117 § 84/T | 461991–462213 | structural | the whole section recorded where two paragraphs established by another act do not commence: not established, held |

Positive (19 cases, 17 instruments):

| Case | Issue | Carrier | Operation | Target | Issue bytes | Frozen | Form |
| --- | --- | --- | --- | --- | --- | --- | --- |
| p0b-pos-01 | 2009-184 | TV/2009/141 § 77 (2) | REPEAL | TV/1996/43 § 325 (2) | 87279–87355 | structural | subject first, a date before the predicate |
| p0b-pos-02 | 2011-165 | TV/2011/202 § 33 (3) | CANCEL_COMMENCEMENT | TV/2011/172 § 35 | 690590–690925 | identity | nem lép hatályba, a second-order provision ("…-t megállapító rendelkezésében") |
| p0b-pos-03 | 2012-024 | R/2012/KORM/22 § 32 (4) | REPEAL | R/2012/KORM/22 § 4 (5) | 180332–180558 | refused | a repeal with transitional language ("azzal, hogy … alkalmazni kell") |
| p0b-pos-04 | 2012-036 | TV/2012/18 § 46 (3) | REPEAL | TV/2004/18 § 57 (1) l) | 84393–84679 | structural | a list repeal with a proviso ("azzal, hogy") |
| p0b-pos-05 | 2012-036 | TV/2012/18 § 46 (3) | REPEAL | TV/2004/18 § 24/A (3) | 84393–84679 | structural | the list's first conjunct inherits the last one's reading |
| p0b-pos-06 | 2012-118 | R/2012/NFM/52 § 11 (2) | REPEAL | R/2006/GKM/72 melleklet:2 19. | 134197–134281 | structural | coordinated labels, a date before the predicate |
| p0b-pos-07 | 2012-182 | R/2012/BM/81 § 26 (3) | REPEAL | R/2011/BM/64 § 47–§ 50 | 191022–191099 | application | a range beside a locator ("a 47. §-t megelőző alcím") |
| p0b-pos-08 | 2012-182 | R/2012/BM/81 § 26 (3) | REPEAL | R/2011/BM/64 § 47 | 191022–191099 | application | a unit named both in the range and as a locator |
| p0b-pos-09 | 2013-120 | TV/2013/132 § 2 | REPEAL_TEXT | TV/2011/203 melleklet:2 | 40581–40974 | application | words in an annex, other words before the quotation |
| p0b-pos-10 | 2015-060 | R/2015/EMMI/24 § 18 | REPEAL_TEXT | R/2015/EMMI/1 § 38 (3) | 115094–115453 | identity | a long locative list sharing one quotation |
| p0b-pos-11 | 2015-177 | H/2015/AB/32 2. | ANNUL | TV/2015/39 § 6 d) | 117766–118623 | identity | a court: "alaptörvény- ellenesek, ezért azokat megsemmisíti" |
| p0b-pos-12 | 2026-080 | TV/2026/18 § 142 | REPEAL | TV/2021/19 | 209190–209354 | application | a whole act, a dash in its title ("MOL – Új Európa Alapítvány") |
| p0b-pos-13 | 2009-181 | TV/2009/134 § 22 (6) | CANCEL_COMMENCEMENT | TV/2009/77 § 225 (1) | 124811–125019 | refused | a list, subject first, "nem lép hatályba" |
| p0b-pos-14 | 2011-141 | R/2011/NFM/66 § 5 (4) | CANCEL_COMMENCEMENT | R/2011/NFM/50 § 7 | 321736–321783 | structural | "Nem lép hatályba az Árrendelet 7. §-a." |
| p0b-pos-15 | 2012-182 | R/2012/NFM/82 § 19 b) | REPEAL | R/2010/KHEM/10 § 15 | 808791–808834 | structural | "az R. 15. §-a és a § előtti alcím": the next conjunct only locates the subtitle |
| p0b-pos-16 | 2013-190 | TV/2013/186 § 86 | REPEAL_TEXT | TV/2009/47 § 44 (1) | 85961–86319 | structural | a criterion word after the list has ended ("… 207. §-ával megállapított „…” szövegrész") |
| p0b-pos-17 | 2014-093 | TV/2014/30 § 9 (4) | REPEAL_TEXT | TV/2010/1 § 73/A (4) b) bd) | 12389–12646 | structural | designations continued by labels ("b) pont bd) alpontjában") |
| p0b-pos-18 | 2015-043 | R/2015/KORM/70 § 140 (2) b) | REPEAL | R/2009/KORM/194 § 11 | 443267–443546 | structural | "11. §-a és az azt megelőző alcím megjelölése": a noun without a label is no designation |
| p0b-pos-19 | 2019-109 | R/2019/KORM/152 § 21 | CANCEL_COMMENCEMENT | R/2019/KORM/46 § 1 | 44845–45302 | identity | a title's words ("… vásárlásához kapcsolódó …") govern no designation |

Several negative cases are the same defect as the Mth. record and were qualified for application in
the frozen run: TV/2019/61 § 2, R/2020/KORM/530 § 6, R/2024/KORM/137 § 32 (10), R/2024/KKM/15 § 1,
TV/2020/150 § 23 1. (and § 23 5., 8., 10.). Their search used only the issue texts and the frozen
run, no other source.

## 4. Mutation controls

`tools/subject_mutants.py` (new, in `make check`): each one-line mutant of src/verify/verify.c or
src/verify/opdecide.c that weakens the rule is applied to a copy of the tree, rebuilt, and must
fail test_verify. 23/23 rejected: a criterion confirmed; an unestablished subject confirmed;
CANCEL_COMMENCEMENT or ANNUL not destructive; the subject not read; only the first target read;
criterion words ignored; an oblique case read as the subject; coordinated criteria not shared; a
locator's conjunct inherited; the designation not matched to its target; any designation in the
span sufficing; an unnamed target taken as the subject; an unknown continuation accepted; a
locative's look-ahead off; a criterion after the list counted; the possessor's second-order
provision not read; a court's declaration unread; an unlabelled noun read as a designation; a
lower-case word after a full stop ending the clause; labels not continuing a designation; the head
noun after a span not read; evidence outside the carrier read as the subject. Mutants that only
make the reading stricter (one more refusal) are not listed: they cannot let a destructive record
through. `tools/verify_mutants.py`: 110/110 (two court-gate mutants survived the first run, because
the court gate's old example, „megsemmisíti a Ve. 267/A. §-a szerinti jegyzéket", is now also a
criterion; a control with the unit as the object was added). In `formal/destructive` three C mutants
were added (below).

## 5. Corpus differential

**Inputs: exactly phase 0's** (`eval/a3/phase0/summary.json`): the views and index of
`eval/a2c6/devq/views` (index sha256 bb959d8f…), the lexicon `devq/lexicon.txt` (9c19f4f1…), every
issue's repair map (`corpus_run.py --policy 3`), the partitions `devq/ingest/partitions.jsonl`
(6f9a263e…). The witnesses were re-issued with `tools/identity_witness.py --v2` from the new run
without witnesses; the re-issued `partitions.txt` and `index.sha256` are byte-identical to
`final/witness`'s. Binary `eval/a3/phase0b/amend-dump` sha256 c25d1c7a…, built by `make check` from
the clean tree of 5a760a1. `--jobs 6`, nothing else heavy alongside. Output `eval/a3/phase0b/run`,
`records.jsonl` sha256 b2692e7e75067b9e1285b6853b3b4f580e33ca3e41e2c49202c964bceaa4da22 (summary
`summary.json`, differential `differential.json`, every changed record `differential-records.jsonl`).

| | Frozen (a2c6/final) | Phase 0b |
| --- | ---: | ---: |
| Records | 378,018 | 378,018 |
| Accepted | 299,612 | 299,314 |
| Structurally verified | 153,398 | 153,151 |
| Identity verified | 22,097 | 22,079 |
| Qualified for application | 124,117 | 124,084 |

**Every changed record, by mechanism** (`tools/a3_phase0b_differential.py`, adapted from phase 0's
tool; a record changes when its level, support, scope, sentences, a text field or the verifier's
operation check changes, or it exists in one run only):

| Mechanism | Records | Left application | Entered application |
| --- | ---: | ---: | ---: |
| destructive_subject (a destructive record whose target is no longer read as the subject) | 2,147 | 33 | 0 |
| instruction_atomicity, instruction_dependency | 0 | 0 | 0 |
| **unexplained** | **0** | | |

| Operation | Transition | Records |
| --- | --- | ---: |
| REPEAL | application → refused | 32 |
| REPEAL_TEXT | application → refused | 1 |
| REPEAL | identity → refused | 14 |
| ANNUL, CANCEL_COMMENCEMENT | identity → refused | 2 + 2 |
| REPEAL | structural → refused | 203 |
| REPEAL_TEXT | structural → refused | 30 |
| ANNUL, CANCEL_COMMENCEMENT | structural → refused | 8 + 6 |
| all four | refused → refused, operation check now contradicted or unread | 1,849 |

Destructive records leaving application: 33; entering: 0. Destructive records newly refused: 298
(33 from application, 18 from identity, 247 structural). Every changed record is a destructive
record carrying the new reading: no record of another operation changed, and no sibling's level
moved by atomicity (the records whose instruction a newly refused record left incomplete were all
below application already). In the whole run the
verifier reads 2,419 destructive records as not the subject (criterion 1,296: REPEAL 988,
REPEAL_TEXT 262, CANCEL_COMMENCEMENT 23, ANNUL 23; unread 1,123: REPEAL 847, REPEAL_TEXT 248,
ANNUL 17, CANCEL_COMMENCEMENT 11); for 272 of them the operation check was already contradicted or unread
for another reason, so they do not count as changed.

**Regression classes** (`tools/a2c6_regress.py --strict 3` with the phase 0b witnesses, exit 0;
`eval/a3/phase0b/regress.json`):

| Class | Frozen (a2c6/final/regress.json) | Phase 0b |
| --- | --- | --- |
| critical_defects | 19/19 | 19/19 |
| incomplete_carriers | 30/30 (1 vacuous) | 30/30 (1 vacuous) |
| complete_across_groups | 44/44 | 44/44 |
| payload_provenance | 2/2 | 2/2 |
| retrospective_policy3 | 14/14 | 14/14 |
| known_collateral_policy3 (informational) | 0/24 | 0/24 |
| phase0b_destructive_subject | 20/39 (frozen binary and witnesses: every negative fails) | 39/39 |

## 6. Spot checks

All 33 records that left application and a seeded sample (seed 20261217) of 12 of the 265 other
records that changed level, each read against its carrier in the issue text
(`eval/a3/phase0b/spotcheck.json`, with the issue bytes); no record entered application.

| Records | Finding |
| ---: | --- |
| 2 | Mth. 15. § (1), Mt. 276. § (2), (3): a criterion („alapján"). Right |
| 3 + 1 + 1 | TV/2019/61 § 2 (three paragraphs „… alapján megtett nyilatkozatok"), R/2020/KORM/530 § 6 („… szerinti kollektív szerződések"), R/2024/KORM/137 § 32 (10) („… alapján megkötött … megállapodás"): the same defect as the Mth. record. Right |
| 3 | R/2024/KKM/15 § 1, R/2021/KORM/80 § 3 71., R/2021/KORM/647 § 13 31.: a provision cited in the repealed decree's title („… 49. §-a szerinti szünetelésre vonatkozó … szóló 31/2021. Korm. rendelet"); the whole decree is the subject. Right |
| 7 + 1 | TV/2020/150 § 23 1., 5., 8., 10., TV/2020/43 § 59 c), TV/2015/76 § 37 e), g): „N. §-át megelőző alcím(e)" recorded as a repeal of § N; R/2017/BM/44 § 88 a) („27. §-át megelőzően az „…” szövegrész" as words of § 27). A locator. Right |
| 3 + 3 + 8 | R/2014/KORM/42 § 19 (5) a)–c), R/2014/KORM/292 § 38 (3) 1., 3., 4., R/2015/BM/52 § 4 (2) 1.–4., 9.: list items whose closing words hold the quotation („… d) 6. § (1) bekezdésében az „önállóan működő és gazdálkodó” szövegrész"; „… a „szakigazgatási” szövegrész"; „… az „NNI” szövegrész") recorded as repeals of the whole units. Unread (a locative without its quotation in the item). Right: the frozen run applied the deletion of whole points where only words go |
| 1 | R/2024/KORM/468 § 3 b): „b) 6. §- a, valamint" (the text layer splits „§-a"): a genuine repeal of § 6, unread. **A false refusal** (held; its siblings a) and c) stay applied as separate carriers) |
| 12 | structural or identity → refused: seven locators („2., 3., és 5. §-át megelőző alcím", „20. §-át megelőző … fejezetcíme", „108. §-át megelőző alcím cím", „64. §-át megelőző alcím címe", „4., 5., … 29. §-át megelőző alcím", „15. §-át megelőző „A jogerő” alcím cím", „68. §-át, 69. §-át és 70. §-át megelőző alcím címek"), a title citation (TV/2017/179 § 41 (7) f)), two whole sections recorded for parts (R/2021/BM/12 § 4, TV/2011/193 § 184), words in a table cell recorded on the whole annex (R/2013/KORM/86 § 5, „2. számú melléklet (B:5) mezőjében"; unread), and TV/2018/125 § 292 (9) 13. („20. §-át megelőző alcím címe és 20–25. §-a": the § 20 record read from the locator is refused; the range record 20–25 stays structural). Right |

44 of 45 right, 1 false refusal. Of the 33 records that left application, 32 were wrong (they
would have repealed a unit that the instruction only cites, locates or deletes words from) and 1
is a correct repeal now held.

## 7. Formal models

`src/verify/opdecide.c` is in `formal/destructive/source-map.json`; nothing else changed is in any
source map (`src/verify/verify.c`, `src/amend/amend.c` and `amend.h`, `test/amend_dump.c` are outside
every map; every other mapped file is unchanged, hashes checked). The model was reviewed and its
semantics extended: `Facts.subject`, `destructive`, the two new branches of `decide`; new theorems
`subject_established` (a confirmed destructive operation has subject 0) and `criterion_contradicted`
(a criterion contradicts unless a stray mark leaves the facts unread), witnesses for a criterion
repeal, cancellation and text deletion, an unread subject and an insertion. `driver.c` exports all
8,448 combinations (subject 0–2). Run with Lean 4.19.0 under `tools/formal.py --area destructive`,
alone, with the shared formal lock held: table pass (132 s, peak 1.97 GB), main file pass (17.6 s),
axioms pass, 7/7 C mutants rejected (the four earlier ones and „criterion-confirmed",
„subject-unread-confirmed", „cancel-not-destructive"); 1,515 s in all. `tools/formal.py --review`
updated the map. CBMC was not run (the area has no CBMC check). The subject's extraction is not
proved; it is tested by the fixtures and mutants above.

## 8. Limits and open issues

- **A false refusal on a split suffix.** „6. §- a" (R/2024/KORM/468 § 3 b)) is not read as „§-a"; the
  record is held. One record in the corpus; the reading refuses, it does not guess.
- **The first evidence wins in a deduplicated target.** A unit named first as a locator and then
  as the subject in different citations („Nem lép hatályba az R7. 5. § e) pontja, a 8. §-t megelőző
  cím, a 8. §-a …", R/2012/KORM/414 § 16) keeps the locator's evidence (recognition's `add_target`),
  so the genuine cancellation of § 8 is refused (it was identity verified). A designation in the
  same span is read (R/2012/BM/81 § 26 (3) stays applied); one in another citation is not.
- **One record, several targets.** A record whose targets include a criterion is refused whole
  (H/2011/AB/165 5.: the annulled § 175 and the Constitution's ground share a record), so the
  genuine part is lost with it. Splitting records is recognition's, outside this phase.
- **Subordinate clauses.** A dash-delimited subordinate clause („– ha … –") is handled through what
  follows the designation (a criterion word, an oblique case, an unknown word), not by a clause
  rule: no text in the corpus has a destructive carrier with a designation in such a clause
  followed only by list material, so a guard for it could not be tested on real text and was not
  kept. A designation in a subordinate clause followed by a comma and more list material would be
  read as the list's.
- **What the reading does not check.** A list parent's citation (`AC_EV_PARENT`) is not read for a
  subject; the instrument of a target is the address check's (R/2014/MNB/18 § 14 (4) binds the
  decree's own „8. § (1) bekezdés i) pontja" to the Kbftv.; refused here as unread, for another
  reason); table parts („2. melléklet 5. sora") are left to the scope check.
- **Defects found and not fixed (outside this phase).**
  - Recognition takes the verb from a replaced provision's bracketed context („… pontja helyébe a
    következő rendelkezés lép: (Hatályát veszti) „d) …”", R/2013/KORM/500 § 14, R/2021/NMHH/5 § 3,
    TV/2023/77 § 4 (3), TV/2025/83 § 30 (1), TV/2011/201 § 375 (5)): REPEAL records of re-enactments.
    Now refused (unread); the re-enactment records are missing.
  - List items whose closing words hold the quotation (R/2014/KORM/42 § 19 (5), R/2014/KORM/292 § 38
    (3), R/2015/BM/52 § 4 (2)) become unit repeals; now refused, the text deletions are missing.
  - „N. §-át megelőző alcím" becomes a repeal of § N; now refused, the subtitle's repeal is not
    recorded (a subtitle is not addressable).
  - „N. melléklet M. sora" is recorded on the whole annex (R/2021/PM/22 § 3, structural; R/2013/
    KORM/266 § 55 i), TV/2018/121 § 110 and TV/2025/93 § 23 are now refused as unread, R/2021/PM/22 § 3
    is not): a whole-annex repeal for a table row. This is an address-scope defect.
  - A possessor's established parts („84/T. §-ának … törvénnyel megállapított (5) és (7) bekezdése",
    „2. §-ának … rendelettel megállapított r) pontja") are recorded as the whole section; now
    refused as unread, the parts are missing.
- **The sealed ledger.** Only `eval/a3/mt-ledger/differential/third-reader-mth.json` was read; no
  other ledger file was opened.

## 9. Checks (macOS arm64)

Before each commit (5a760a1 and the receipt commit), on the tree of that commit:

| Check | Result |
| --- | --- |
| `make check` (incl. subject_mutants 23/23, verify_mutants 110/110, accept 52/52, qualify 34/34, amend 41/41 + 4/4) | pass |
| `make lint` (clang-format 22.1.8) | pass |
| `make abi-check` | pass |
| `make abbrev-check` | pass |
| `make CC=gcc-14 BUILD=build/gcc14` | pass |
| `tools/formal.py --area destructive` (Lean 4.19.0, lock held) | pass, 7/7 C mutants |
| `tools/a2c6_regress.py --strict 3` with the phase 0b witnesses | pass (above) |

Not run: sanitizers, fuzzing, the other formal areas (no file of theirs changed), CI (not
pushed).
