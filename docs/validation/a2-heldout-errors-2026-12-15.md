# A2 held-out evaluation: failure inventory, 2026-12-15

Written after the first-result receipt (`a2-heldout-2026-12-15.md`,
committed first). Every failure in the 74 reserve sections was read
against the gazette. **Nothing has been changed:** no implementation, no
scoring rule, no label.

**Reserve annotation errors found: none.** Every failing label checked
agrees with the gazette text. The one schema gap was decided before the
run and is scored both ways.

## Every failure, all 74 sections

Outcome classes are the runner's, defined before the run.

### Supported gold edits (60): 45 exact

| Record | Outcome | Failing fields | Root cause |
| --- | --- | --- | --- |
| 183-a | incorrect accepted | operation | A title replacement worded 'XIV. Fejezet **címének** helyébe a következő **rendelkezés** lép'. The parser knows title replacement only as '… cím lép' and gives REENACT. The target is right. |
| 199-b | incorrect accepted | targets, new text, after | One insertion (chapter III/A, §§ 28/A–28/K) whose 28/B. § (2) commences later. The parser gives one record (no date split, no chapter target). The matching paired that record with 199-b. |
| 201-b, f, g, h, i | incorrect accepted | `old_text` | **The schema gap**: word-level 'helyett … szöveggel lép hatályba'. The parser keeps the old text; the format's text has none. All correct under the alternative reading. |
| 201-e | incorrect accepted | targets, `old_text` | One instruction naming three units (2. § (1) 12., 15. § (1) and (4)). The parser gives one record with three targets; the format gives one record per unit. A grouping convention, plus the schema gap. |
| 232 | incorrect accepted | targets, new text | 'A … együttes rendelet **„Jármű” alcíme** a következő 72/A. §-sal egészül ki': the quoted subtitle name is taken as the new text, and no target is read. **Accepted as supported with no target.** |
| 234 | incorrect accepted | targets, new text, opening | A quotation inside the bracketed opening words ('[Ha a „Felzárkózó települések” programterület …]') is taken as the new text. The target falls back to the parent paragraph. Accepted. |
| 235 | incorrect accepted | targets | The repeal of a whole decree ('Hatályát veszti a … 19/2022. (XII. 23.) GFM rendelet.'). The parser reads no target. **Accepted as supported with no target.** |
| 240 | explicit unresolved | commences, support | A commencement at an hour ('… 18 órakor'). The parser marks it unresolved: correctly refused. |
| 199-a | silent omission (by the runner's definition) | none | A grouping effect, not lost content: the parser's single record for the insertion carries 199-a's §§ 28/A–28/K. The matching gave that record to 199-b. |
| 201-c, 201-d | silent omission (by the runner's definition) | none | A grouping effect, not lost content: their targets are in the parser's one three-target record (201-e). |

### Unsupported, unresolved-temporal or ambiguous gold edits (13)

| Record | Outcome | Note |
| --- | --- | --- |
| 213-d, 213-e (overlapping sections) | **incorrect accepted** | Items '4. „…” alcíme', '5. „…” alcíme' repeal subtitles named only by their titles. **The parser carries the previous item's target (`§ 2 (4)`) and accepts it as supported.** |
| 169 | explicit unresolved | Annex table row; `within` less detailed ('táblázat' against 'II. pont, táblázat, 7. sor'). |
| 175 | explicit unresolved | The repeal of a whole act on a conditional date: no target read, the date refused. |
| 188 | explicit unresolved | Annex-carried re-enactment: UNRESOLVED against REENACT. Both unsupported. |
| 201-a, o, p | explicit unresolved | Conditional date, correctly refused; the expression is not reproduced. |
| 201-j, k, m | explicit unresolved | 'címében' in one list item is applied to every item ('cím' in `within`, `unsupported_target` against `unresolved_temporal`). Refused either way. |
| 201-l | explicit unresolved | The same list: the annex title item gets the wrong target (6. § (1) for `melleklet:1`). Refused. |
| 201-n | silent omission (by definition) | Grouping: the parser's `melleklet:3` record was matched to another gold record. |

### Spurious accepted (1)

| Record | Note |
| --- | --- |
| 236-p1 | 'Ez a rendelet 2025. december 31-én hatályát veszti': the decree's own sunset clause. The parser emits a REPEAL with no target and accepts it. |

## The principal metric: incorrect accepted results, by cause

All 74 sections; the 14 accepted-and-wrong results (13 edits and 1
spurious), counted once each:

| Cause | Records | Kind |
| --- | --- | --- |
| **Accepted as supported with no target** | 232, 235, 236 (spurious) | **failure semantics**: the support class does not demote a missing target |
| **Wrong target accepted** | 213-d, 213-e (previous item's target carried); 234 (parent, after a quotation in opening words) | grammar, and failure semantics |
| One insertion with a later-commencing unit, no chapter target | 199-b | grammar |
| Title replacement worded '… rendelkezés lép' | 183-a | grammar |
| Several targets in one record | 201-e | grouping convention |
| Schema gap (`old_text`) | 201-b, f, g, h, i (and 201-e) | format, not the parser |

**Wrong temporal expressions among accepted edits: 0.** Every temporal
failure (175, 201-a/j/k/m/o/p, 240) is an explicit refusal.

**Silent omissions:** 4 by the runner's definition (199-a, 201-c, 201-d,
201-n). All 4 are grouping effects of the one-to-one matching, and the
content is in the parser's output. **No gold edit's content is missing
from the parser's output.**

## What this says

- **Failure semantics.** 3 results are accepted with no target at all,
  and 2 with a target carried over from a neighbouring item. The
  semantics of failure the review set as the priority would refuse all
  five:
  - an edit with no target, or a carried target, is never `supported`;
  - a sunset clause of the instrument itself is no amendment.

  With those refusals alone the incorrect accepted results fall:

  | Scope | From | To |
  | --- | ---: | ---: |
  | Primary (disjoint) | 12 | 9 |
  | Sensitivity (disjoint) | 7 | 4 |
  | All 74 | 14 | 9 |

  On the primary, sensitivity reading: 39 exact, 4 incorrect accepted,
  the rest refused or grouped.
- **Grammar gaps** seen only once each in 74 sections:
  - '… címének helyébe a következő rendelkezés lép';
  - an insertion into a subtitle named by its title;
  - a quotation inside bracketed opening words;
  - the repeal of a whole instrument;
  - a commencement at an hour.

  They are not systematic in this sample.
- **Grouping.** One instruction naming several units in a
  pre-commencement change gives one parser record against the format's
  one record per unit. As with REPLACE_TEXT, where the parser already
  expands per unit, this costs exact matches (199-a, 201-c, 201-d, 201-n)
  without losing content.

No tuning against the reserve has been done; none is proposed here
without review.

## Correction (2026-12-15, after review; the text above is left as written)

Two lines above were described from a diagnostic listing that showed the
**best-agreeing** prediction in each section, not the prediction the
runner actually matched. Recomputed with the runner's matching:

- **213-d, 213-e: no inherited target.** The parser's records for items 4
  and 5 of § 53 ('4. „…” alcíme', '5. „…” alcíme') have **no target at
  all** (`REPEAL []`), and are accepted as supported. They belong with
  232, 235 and 236: **accepted with no target**, 5 results in all. No
  case of a target carried from a neighbouring item occurs in the
  reserve. The cause table above should read:
  - accepted with no target: 213-d, 213-e, 232, 235, 236 (spurious);
  - wrong target accepted: 234 only.
- **201-l:** the annex-title item ('1. melléklet címében') gets no
  record of its own. The matching paired the gold record with the
  parser's `melleklet:3` record (which is also why 201-n is unmatched).
  It does not get § 6 (1).

The counts are unchanged: every outcome, field and total in this receipt
and in the first-result receipt was computed by the runner, not by the
diagnostic listing.
