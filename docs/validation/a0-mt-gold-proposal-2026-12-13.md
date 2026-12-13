# A0 proposal: the Labour Code amending-provision gold set (review item 4)

Date: 2026-12-13. Branch `feat/v2-design`. Format:
[gold-amendments.md](../gold-amendments.md). This is a proposal for
review. No record has entered `test/gold/amendments.jsonl` yet.

## Sample

- **The Labour Code slice (`mt-`): every carrier the NJT's corrected
  inventory names**, with 327 carrier units across 45 amenders, 2012–2026.
  The NJT selects the units only (decision 8). Every field is read from
  the gazette.
- **The general slice (`gen-`): 100 amending units from issues drawn at
  random** across 2012–2026 (seed recorded) and read in full. That slice
  depends on neither the NJT nor any finder.

The full Labour Code slice is proposed rather than a sample of it. The
replay needs every edit anyway (A4), and the operation mix below is too
skewed for a small sample to cover.

## Drafts

`tools/amend_draft.py` drafted the 327 carriers into data outside the
repository (`eval/mt-gold-draft-2026-12-13/drafts.jsonl`):

| | Count |
| --- | ---: |
| drafted | 322 |
| not drafted: Constitutional Court decision points (`H/2014/AB/17`, `H/2023/AB/8 1.`, `H/2023/AB/22 1.`, `H/2025/AB/1`), which the segmenter does not address | 4 |
| not drafted: an NJT address with paragraph "(0)" (`TV/2017/197 § 321 (0) c)`), to resolve by reading | 1 |

Operations drafted:
- REENACT 168;
- PRE_COMMENCEMENT_CHANGE 47;
- INSERT 46;
- REPLACE_TEXT 42;
- UNRESOLVED 14;
- REPEAL 5.

Known draft defects, each to be corrected in review:
- **List items without their opening clause:** 31 drafts have no Labour
  Code target, and most repeals are drafted as UNRESOLVED. An item
  (`TV/2013/252 § 175 (34) b)`) holds "9. § (3) bekezdés … szövegrész
  helyébe …", while the act ("A Mt.") and the formula's verb ("… lép")
  are in its parent. The drafter must read the parent's opening and the
  list's closing.
- **A missing operation: replacing a title.** "Az Mt. 5. alcímének címe
  helyébe a következő cím lép" (`TV/2013/252 § 175 (3)`, (20)) replaces
  a subtitle's or chapter's title. It is not one of design § 5's
  operations. **Proposed:** add `REPLACE_TITLE` to § 5.
- **Commencement:**
  - 69 drafts are unresolved;
  - 47 are pre-commencement changes made by `TV/2012/86` § 85, which take
    effect "a következő szöveggel" when the Labour Code itself commences
    (2012-07-01), not on the carrier's own date;
  - 14 are general commencement provisions with exceptions ("– a (2) és
    (3) bekezdésben meghatározott kivétellel –"), which the drafter reads
    as the general date.
- **Anomalies:** two carriers lie in a section the anomaly report flags,
  `TV/2022/74` § 139 (1) and (2), with unbalanced quotation marks. Their
  spans are checked against the gazette before acceptance.

## Review procedure

1. Every field is read against the gazette text. The draft is only a
   starting point, and every change is recorded in `note`.
2. A second, independent review, as in C0. Disagreements are settled by
   reading again and recorded.
3. A record is accepted only when its carrier span is anomaly-free or was
   checked by hand.
4. The NJT is not consulted for any field. A record that disagrees with
   the NJT is noted for the replay comparison, not changed.
5. The format gains `REPLACE_TITLE` if the proposal above is accepted.

## Decisions (2026-12-13)

- **Accepted:** the full Labour Code slice and a 100-unit random general
  slice (design decision 15).
- **Accepted:** `REPLACE_TITLE` (decision 16).
- **Proposed by Claude, confirmed by the user on 2026-12-14:** text-changing
  Constitutional Court decisions are `ANNUL` records in this set; the
  others go in a separate set of court events (decision 17). Of the four
  decision points, `H/2014/AB/17` (annuls a phrase of § 65(5)) belongs
  here and `H/2023/AB/8` goes to the court events. `H/2023/AB/22` and
  `H/2025/AB/1` are classified by reading them.

## Decisions requested (as proposed)

- Accept the full Labour Code slice (327 units) plus a 100-unit random
  general slice.
- Add `REPLACE_TITLE` to the event model's operations.
- Whether the Constitutional Court decision points (4) belong in the
  amendment gold set, or in a separate set of `ANNUL` and
  unconstitutionality events, given `H/2023/AB/8` (finding on a repealed
  provision, with no text change; see the held-out receipt).
