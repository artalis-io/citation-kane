# Citation Kane version 2: amending provisions

Status: design, 2026-12-13. Follows [scope and design](scope-and-design.md),
§ 12 decision 4: the amendment parser comes before court decisions.

## 1. Why

Magyar Közlöny publishes each law once, as promulgated. Every later change
appears as an amending provision in another act or decree, which says what
to change and when. The only published consolidated text, the wording in
force on a date, is the Nemzeti Jogszabálytár's. Its terms forbid automated
access and building a database from it.

Without a consolidated text:
- `cik_check` has no source of Hungarian law;
- quote checks and "in force on that date" checks cannot run against real
  law (C4 receipt, "No verdicts against real law").

Version 2 reads amending provisions as data, so the wording on any date can
be computed from the official gazette alone.

## 2. The legal basis

Jszr. (61/2009. (XII. 14.) IRM rendelet) §§ 100–125. Read from its
promulgated text, Magyar Közlöny 2009/182, pp. 44705–44711. Later
amendments to the Jszr. itself have not been checked (open item 6).

| Rule | Content | Consequence for the parser |
| --- | --- | --- |
| § 100(2) | Exactly four ways to amend: **text replacement** (szövegcserés), **re-enactment** of a unit (újraszabályozás), **insertion** of a new unit (kiegészítés), and **entry into force with different text** of a unit not yet in force | four operations, plus repeal (§§ 118–123) and non-entry (§§ 124–125) |
| § 101 | An amending provision states no date; the amendment takes effect when the amending provision does | every edit's date comes from the amending act's commencement provisions |
| § 102(2) | Only explicitly identified provisions can be amended | every edit has an exact target address: v1's scanner resolves it |
| § 103 | Not amendable: a law's title or the designation of units, preambles, amending provisions themselves, commencement provisions already in force | edits targeting these are errors to report, not to apply |
| § 105(4) | Text replacement, in order: unit reference with `-ban/-ben`, the old text in quotes, `szövegrész helyébe`, the new text in quotes, `szöveg lép` | a fixed grammar |
| § 105(3) | Never a whole sentence, a whole title, or text spanning units | the old text lies inside one unit |
| §§ 106–107 | Re-enactment: unit reference, `helyébe a következő rendelkezés(ek) lép(nek):`, for a point the opening text in parentheses, the new text in quotes with its label, then any closing text in parentheses | the label inside the quotes and the opening text are checkable against the current state |
| § 106(3) | A unit no longer in force cannot be re-enacted | a self-check |
| §§ 108–109 | Insertion: new units take the previous unit's number plus a letter, `(3a)` or `3a.` for paragraphs and numbered points, `12/A.` otherwise. Nothing is renumbered; a repealed unit's number may be reused | labels have a total order: 3 < 3a < 3b < 4, 12 < 12/A < 12/B < 13 |
| §§ 111–112 | A unit not yet in force may come into force with different text; commencement provisions may be re-enacted before their date | an edit can target a future state |
| §§ 113–117 | Re-enactments and insertions precede text replacements. Text replacements go in one section, one point per amended act, ordered by year, issuer and number | segmentation help, and a plausibility check |
| §§ 118–123 | Repeal: `Hatályát veszti` + reference, for a law, a unit, or a quoted piece of text (`-ban/-ben a „…” szövegrész`). It takes effect when the repealing provision does, unless a law repeals itself with a date | repeal is an edit with the same dating rule |
| §§ 124–125 | `Nem lép hatályba` + reference: a law, unit or text that never comes into force | removes a future state |

The Jat. (2010. évi CXXX. törvény a jogalkotásról, Magyar Közlöny 2010/181,
in force from 2011-01-01) sets the timing:

| Rule | Content | Consequence |
| --- | --- | --- |
| § 7(1), (7) | A law takes effect on a day after its promulgation, at the start of that day | an interval starts on that day |
| § 7(2) | Exceptionally on the day of promulgation, at a stated hour | dates may carry an hour; rare |
| § 7(3), § 11 | On a future condition; the day it is met is then published in Magyar Közlöny as a resolution (unless it is tied to another law's commencement) | the replay must read those resolutions, or leave the date open |
| § 7(5) | Provisions of one law may take effect on different days | dates per amending unit |
| § 8(1) | Amendment only by naming the provision amended | every edit has a target |
| § 9(1) | A provision not in force cannot be amended or repealed | a fourth oracle |
| § 9(2) | Before it takes effect, a provision may come into force with different text, or not at all | the different-text and non-entry operations |
| § 10(1), (7) | A provision ceases by repeal, replacement, the § 12(2) rule, or annulment by the Constitutional Court, at the start of the stated day | "hatályát veszti 2026. január 1-jén": in force until 2025-12-31 |
| § 10(8) | An annulled provision ceases at the start of the day, unless the decision says otherwise | annulment dates come from the decision |
| § 12(1) | An amending or repealing provision is executed when it takes effect, or, if it ties the change to a date or a future condition, when that comes | execution is its own event: it can follow commencement, and wait for a condition |
| § 12(2) | An executed provision lapses the day after its execution | lapse follows execution, not commencement; the change lives on in the amended law (non-revival) |

The Jat. has itself been amended since 2011. The changes to these rules,
read from the amending acts in the archive (`find_amendments.py
TV/2010/130`):

| From | Source | Change |
| --- | --- | --- |
| 2012-08-01 | 2012. évi LXXVI. törvény § 73 (MK 2012/77; § 92(17) dates § 73) | § 12(3): a law left with only executed provisions, commencement provisions or EU references lapses the day after its last provision is executed |
| 2019-03-15 | 2019. évi II. törvény (MK 2019/41; § 21) | § 12/A: a pre-commencement change or a cancelled commencement (§ 9(2)) is executed when the provision would have taken effect, and lapses the next day. § 12/B: a law left with only titles, preambles, commencement provisions, cardinality or EU references lapses after its last such lapse. § 9(3): such a change takes effect when the provision would have. § 14: a repeal or lapse of an amending provision does not affect the provision it amended (non-revival). The new § 36 excludes provisions that took effect before 2019-03-15. |

So the rules an event is replayed under depend on its date: decision
recorded per event (§ 5).

## 3. What the corpus shows

The 41 Magyar Közlöny issues of C0–C4 plus the 2009 issue that holds the
Jszr.: 46 issues and 17.2 million characters. The counts come from
patterns over the folded text, so they are approximate:

| Form | Count |
| --- | ---: |
| Re-enactment `helyébe a következő rendelkezés(ek) lép(nek)` | 3,137 |
| — of a point, with the opening text in parentheses | 572 |
| — with a closing text after the new wording | 207 |
| Insertion `a következő … egészül ki` | 2,099 |
| — with the opening text in parentheses | 391 |
| Text replacement, one pair | 1,077 |
| — list items sharing one `szöveg lép` (`…szöveg, b) …`) | 2,832 |
| — several units sharing one replacement (`szövegrészek helyébe`) | 203 |
| Address inside a table (`táblázat A:6 mezőjében`) | 502 |
| Repeal `Hatályát veszti` | 678 |
| — of a quoted piece of text | 674 |
| Commencement `Ez a törvény/rendelet … lép hatályba` | 397 |
| — with exceptions (`– a (2) bekezdésben foglalt kivétellel –`) | 24 |
| Self-repeal after commencement (`a hatálybalépését követő napon hatályát veszti`) | 28 |
| Non-entry `Nem lép hatályba` | 31 |
| Entry with different text (`eltérő szöveggel`) | 14 |
| Constitutional Court annulment (`megsemmisíti`) | 44 |

Observations:
- **The formulas are as rigid as the Jszr. says, but compound.** A single
  text-replacement section lists dozens of units, sharing one old/new pair
  or each with its own, and one `lép` closes the list (2011-157, 2018-205).
- **Commencement is per unit.** The usual form is `Ez a rendelet – a (2)
  bekezdésben foglalt kivétellel – a kihirdetését követő napon lép hatályba.
  (2) Az 1–3. alcím, valamint a 8. § 2027. január 20-án lép hatályba.`
  `A kihirdetését követő napon` needs the promulgation date, which is the
  issue's date.
- **Tables are addressed by cell**, in 502 places, so annex tables need an
  address form (`melleklet:3 tablazat:1 A:6`).
- **Text extraction differs by year.** 2011 issues decode `ő` as `Ę` in
  places, and older ones use `õ`/`û`, so the text step needs a per-font fold.
- **Pre-2010 texts** follow older drafting rules (the 1987 Jat. and its
  decree). Their amendment forms overlap but differ in details.
- **Annex changes are carried by the amending act's own annexes.** In
  18,740 instruments split by A0 (2009–2018 of the archive), forms of the
  kind "`X. melléklete az 1. melléklet szerint módosul`" appear 3,538 times,
  "`… melléklete helyébe az 1. melléklet lép`" 1,858 times, and "`… az 1.
  melléklet szerinti 3. melléklettel egészül ki`" 418 times. The edits
  themselves are in that annex, often as further formulas. Jszr. § 101(3),
  added in 2014, makes both take effect together.
- **The gazette does not always follow the Jszr.** "`… 2012. évi I. törvény
  204. §-a az alábbiak szerint módosul:`" with the new text in quotes (2013.
  évi CXCVI. törvény 27. §) re-enacts a section without § 107's formula. The
  parser must accept the non-canonical forms the gazette actually uses, and
  the discovery recall check below caught this one.
- **Commencement can be at an hour**: 168 times "`… órakor lép hatályba`",
  for example the Jszr.'s own 2014 amendment ("2014. február 25-én 19
  órakor").

### The Constitutional Court

Annulments come as decisions published in Magyar Közlöny. They are edits
with their own source and often their own expected result. For example,
17/2014. (V. 30.) AB határozat (MK 2014/75) annuls the words "a felmondás
közlését megelőzően" in Mt. § 65(5) and states the surviving paragraph
verbatim: "A (3) bekezdés a) és e) pontban meghatározott körülményre a
munkavállaló csak akkor hivatkozhat, ha erről a munkáltatót tájékoztatta."
That makes it a fixture with an expected result the gazette itself supplies.
The date an annulment takes effect is set by Abtv. § 45 (read from the
promulgated text, MK 2011/136; open item 7, closed 2026-12-14):
- **The rule, § 45 (1):** an annulled provision ceases to have effect, and
  may not be applied, from the day after the decision is published. A
  provision promulgated but not yet in force never commences. Under § 45
  (3) relations arising before the publication are untouched, and under
  § 45 (4) the Court may depart from (1)–(3).
- **Historical versions of (1):**
  - 2012-01-01 to 2022-03-20: the original text, publication "a hivatalos
    lapban", which § 44 (1) makes the Magyar Közlöny;
  - from 2022-03-21: as amended by 2022. évi I. törvény § 35, the Magyar
    Közlöny or the Alkotmánybíróság Határozatai, whichever publishes first;
  - from 2026-01-01: as amended by 2025. évi CXI. törvény § 9, the
    Alkotmánybíróság Határozatai.

  § 45 (6) changed in 2018 (reopening criminal proceedings) and in 2026,
  neither touching dates. The amendment finder missed the 2022 change. It
  was found by reading the amending act, so the finder's recall on the
  Abtv. is below 1.
- **Applied:**
  - 17/2014 AB: 2014-05-31, statutory;
  - 22/2023 AB: 2023-10-05, statutory, with an application ban in pending
    cases;
  - 1/2025 AB: 2025-02-28, stated by the decision.

  Each record's `temporal_basis` holds the derivation.

## 4. Scope

### In scope for version 2

1. **Segmenter.** An act's or decree's text becomes its unit tree:
   - structure units (rész, fejezet, alcím);
   - sections (§), paragraphs, points and sub-points;
   - annexes, and tables with cells.

   Each unit gets its address in v1's format and its byte span. It runs on
   base texts and on the amending acts themselves.
2. **Amendment parser.** The amending act's sections become a list of edits,
   including those carried by its annexes ("`az 1. melléklet szerint
   módosul`", "`helyébe az 1. melléklet lép`"):
   - the target address, resolved by v1's scanner;
   - the operation: replace text, re-enact, insert, repeal, repeal text,
     non-entry, or different-text entry;
   - the old text, the new text with its labels, and any opening or closing
     text;
   - the amending unit that carries the edit.
3. **Commencement parser.** The act's commencement provisions give each of
   its units a date:
   - absolute (`2027. január 1-jén`);
   - relative to promulgation (`a kihirdetését követő [8.] napon`);
   - relative to another event (`… hatálybalépésének napján`), which is
     reported as unresolved rather than guessed;
   - with self-repeal and exceptions.
4. **Applier.** A pure function applies one edit to a caller-owned unit tree
   and returns the new tree, or the reason it cannot. The checks:
   - the old text is not found exactly once;
   - the unit is missing;
   - the unit already exists;
   - the label is out of order;
   - the unit is not in force;
   - the opening text differs.

   The library still stores no law: the caller owns every text.
5. **Replay.** Applying an act's amendments in date order from its
   promulgated text gives its states, each with an interval. These are the
   intervals and texts `cik_provision` already carries.

### Out of scope, or elsewhere

- **The store and its orchestration**: fetching the full archive, indexing
  which acts amend which, keeping every state, serving `cik_source`. They
  belong to Hull. The design doc places the provision store in
  `docintel-qualification` first; Hatály Berry is the spare name kept for it.
- **Constitutional Court and Kúria decisions** that annul provisions.
  Version 2 recognises them as edits (`megsemmisíti`, with the date) but
  applies them only when the operation is plain. Pro-futuro annulments and
  "constitutional requirements" are reported, not applied.
- **Pre-2010 amendment forms**, until a pre-2010 act is chosen for a
  prototype.
- **Local government decrees.**
- **Consolidating EU law.** EUR-Lex publishes consolidated texts; a source
  over them is a separate, smaller project.

## 5. Data model

### Events

The replay works on an immutable log of legislative events. Every time is a
timestamp, a day with an optional hour (Jat. § 7(2); 168 hour-level
commencements so far), or **unresolved**: a condition (Jat. § 7(3), § 11)
or another act's commencement that the parser has not resolved. Each
instrument and each of its provisions carries times that are independent of
each other:

| Time | Meaning | Source |
| --- | --- | --- |
| promulgated | published in Magyar Közlöny | the issue date |
| commences | takes effect | its commencement provisions, per unit |
| executes | for an amending or repealing provision: when the change is made | commencement, or a date or condition the provision names (Jat. § 12(1)) |
| lapses | an executed amending provision leaves the statute book | the day after execution (§ 12(2)) |
| ceases | repealed, replaced or annulled | another event |
| condition | the condition a time waits for, and the resolution that announced it, if any | Jat. § 11 |

The rules themselves are versioned: the 1987 Jat. before 2011, the 2010
Jat. as promulgated, and each of its later amendments from their dates.
Each event records the rules applied.


### Operations

Operations are first-class: each carries its source, its target, its times,
the content it expects to find, and the content it puts:

| Operation | Basis | Expects | Puts |
| --- | --- | --- | --- |
| REPLACE_TEXT | Jszr. § 105 | the old text, once, in the unit in force | the new text |
| REENACT | §§ 106–107 | the unit, in force; its opening text, if quoted | the unit's new text |
| INSERT | §§ 108–109 | no unit with the label; its place in label order | the new unit |
| REPLACE_TITLE | none in the Jszr. as promulgated in 2009: its Annex 1 (14.1.1.2) only re-enacts a whole subtitle. Used in practice: "Az Mt. 5. alcímének címe helyébe a következő cím lép" (`TV/2013/252` § 175 (3)) | the structure unit (book, part, chapter, subtitle) or section title, in force | its new title; the units under it unchanged |
| REPEAL | §§ 118–121 | the unit, in force | nothing, from the time it ceases |
| REPEAL_TEXT | § 119(3) | the text, once, in the unit | the unit without it |
| PRE_COMMENCEMENT_CHANGE | Jat. § 9(2), Jszr. § 111 | the unit, promulgated but not in force | different text from its commencement |
| CANCEL_COMMENCEMENT | Jat. § 9(2), Jszr. §§ 124–125 | the same | the unit never in force |
| CHANGE_COMMENCEMENT | Jszr. § 112 | a commencement provision not yet in effect | a new time |
| ANNUL | Abtv.; Jat. § 10(1) d) | the unit or text | as REPEAL or REPEAL_TEXT; the decision's stated surviving text, if any, is checked |
| RENUMBER | (not provided for by the Jszr.; § 108(5)) | | recorded only: an unresolved obligation |

**Text representations and matching** (decided 2026-12-14). Three
representations are kept apart:
- **`source_text`:** the untouched extraction (`mk/text-source`).
- **`repaired_text`:** the source plus deterministic repairs, today only
  word spaces restored. It has a map of every inserted space, so offsets
  convert both ways, and `mk_text.py --verify` checks that it is exactly
  the source plus those spaces. Gold texts and the parser read it.
- **`match_text`:** what the applier compares old text with. It is the
  repaired text, with **one** permitted normalisation:
  - **M1, a quotation opening with punctuation.** The gazette sets
    „ , vagy …” with a space after the opening mark (3,381 times, against
    265 without). The space is typographic, not part of the text it
    names. When an old text begins with a space followed by `,` `.` `;` or
    `:`, the applier matches it without that space.
  - M1 resolves only if the result occurs **exactly once** in the
    addressed target unit, or in the sentences the record names.
  - Otherwise the edit is unresolved: never applied by guess, never
    matched elsewhere.
  - No other whitespace-, case- or punctuation-insensitive matching is
    allowed.

  Every use of M1 is recorded with the edit.

Anything the parser recognises as an amendment but cannot represent
becomes an **unresolved obligation**: kept, with its source and the reason.
It is never dropped. A state that depends on an unresolved obligation is
not qualified.

```text
Edit {
  carrier:   address of the amending unit ("R/2026/KORM/350 § 7 (2) b)")
  operation: (the table above)
  target:    address(es), ranges kept as ranges ("TV/2012/1 § 68 (2)")
  old_text:  replace_text / repeal_text: the quoted text, verbatim
  new_text:  replace_text: the quoted text; reenact / insert: the new
             units, each label + text, with opening and closing text
  after:     insert: the unit the new one follows, when the act says
             ("a 12. §-t követően", "a 3. alcímet követően")
  date:      from the commencement parser: a date, or relative + reason
}
```

A **state** of a unit is `(address, text, from, to)`: the same intervals
`cik_provision` returns. A unit's history is its states in order. A repeal
closes the last interval. A re-enactment closes it and opens a new one.

**Label order** (§ 109) is a total order on labels. Numbers come first; a
letter suffix sorts after its base (3 < 3a < 3b < 4). `/A`-style labels sort
the same way (12 < 12/A < 12/B < 13), and book form keeps the book first
(6:519 < 6:519/A). Insertion places a unit by this order, and the applier
rejects an insertion that does not fit it.

## 6. Qualification

### Three levels

| Level | Claim | Owner |
| --- | --- | --- |
| **Q1 Extraction** | the text and structure promulgated in Magyar Közlöny were extracted correctly | Citation Kane |
| **Q2 Reconstruction** | the text in force at a given instant was reconstructed correctly | Citation Kane |
| **Q3 Applicability** | which provisions govern given facts: a repealed provision can still govern an older legal relationship, a transitional rule can keep the old text | a separate layer, not Citation Kane |

Q2 rests on Q1 and Q3 on Q2. Each claim names its level, and a failure at
one level fails every claim above it that depends on the affected material.

### Completeness, conservation, anomalies (Q1)

Completeness has four dimensions, reported separately. Each needs its own
evidence:

| Dimension | Claim | Evidence |
| --- | --- | --- |
| Archive | every gazette issue is present, with its separately published annexes | serial numbers without gaps; running page numbers continuous across issues; annexes each issue announces, acquired |
| Extraction | every relevant page was extracted | text per page, garbled pages counted; page numbers continuous within the issue |
| Instrument | every instrument was identified and accounted for | acts and Government decrees numbered without gaps per year; every instrument the archive cites found in it; issues yielding none classified |
| Amendment | every relevant amendment was found and interpreted | the finder against an independent inventory; unresolved operations listed |

The last issue of a year cannot be shown present from serial numbers or
page numbers within the year. The instrument numbering is the
independent check: next year's texts cite late-December acts and decrees,
which must be in the archive. An issue yielding no instruments is
classified (consolidated Fundamental Law, election notices, court
decisions, resolutions only) and not assumed out of scope: the
consolidated Fundamental Law is legally significant, though outside the
current taxonomy.

- **The archive manifest** records, per issue:
  - expected and acquired;
  - number and publication date;
  - the PDF's SHA-256;
  - extraction status, with garbled pages;
  - the instruments split from it;
  - segmentation status.

  It also lists missing, duplicate and corrected issues, and known
  unsupported content. Expected issues come from the serial numbers, which
  run without gaps within a year. **A missing issue prevents any
  completeness claim for its period**: a replay over that period is not
  qualified.
- **Text conservation:** every byte of an instrument belongs to a unit, to
  recognised non-provision text (the heading and title, preamble, structure
  headings, section titles, signatures), or to an enumerated unsupported
  region (garbled pages, tables, treaty text). Nothing disappears silently;
  unclassified text between units is an anomaly.
- **Anomaly report, over the whole archive:** numbering gaps, duplicate
  addresses, abnormally long units, unbalanced quotation marks,
  unclassified text, and changes in segmentation between versions of the
  segmenter (each version's units are kept and diffed). The 94-to-24 fault
  in `TV/2015/223` is the kind this must catch.

### Evaluation discipline

- **Development and held-out data stay separate.** The amendment finder was
  frozen (tag `finder-frozen-2026-12-13`) before it saw the held-out
  amenders. The first held-out result keeps its own receipt, unchanged by
  later fixes.
- **Small samples prove little.** 11 of 11 held out gives an exact
  two-sided 95% interval of 71.5–100% recall (one-sided lower bound 76%);
  100 of 100 gives a one-sided bound of 97%. These assume independent,
  representative observations, which amenders of one act are not. Every
  receipt states the interval and that limit. Whole unseen statutes are the
  stronger test.
- **The NJT is a comparison source, not an infallible oracle.** A finding
  the NJT does not list is adjudicated against the published text before it
  is called a false positive; a state that differs from the NJT is
  adjudicated before it is called a replay error. The adjudication and its
  evidence go in the receipt.
- **Generalisation:** once the Labour Code reconstructs, the implementation
  is frozen and tried on an unseen statute before the parser is adapted
  further. The candidates are the Ptk. (deep hierarchy, book numbering), the
  Btk. (nested definitions), the Áfa and Szja tv. (temporal exceptions,
  annual amendments, annexes and numbers). The order is the Ptk. first,
  then the Áfa tv. as the harder stress test. The Ptk.'s evaluation
  material is not exposed to any component before the Labour Code's frozen
  finder evaluation is complete, and the implementation is frozen again
  before it is (decision 9).

### Targets

The first end-to-end target is the Labour Code: replayed from its
promulgated text (MK 2012/2) through 2026, checked at every historical
state that can be obtained independently.

| Measure | Target |
| --- | ---: |
| Unexplained differences from an independent state | 0 |
| Amendments skipped silently | 0 |
| Ambiguous targets accepted automatically | 0 |
| Unresolved times accepted silently | 0 |
| Text with a recorded origin (provenance) | 100% |
| Replay that reproduces itself (determinism) | 100% |

The replay writes machine-readable receipts: for each state, the events
applied with their sources, the origin of each unit's text, the oracle
checks passed, and every difference from an independent state.

### Measured separately

- **Discovery:** precision and recall of finding the amending provisions.
- **Target resolution:** the right unit for each edit.
- **Operation classification.**
- **Times:** commencement, execution and ceasing.
- **Reconstruction:** exact text per state.

**Discovery recall is not measured with the finder.** A gold set drawn from
`find_amendments.py` measures the parser, not the finder's recall. Recall
needs an inventory found another way:
- complete issues read by hand, listing every amendment of any act;
- differences between replayed and independent states;
- with permission, the NJT's list of an act's states and their amending
  acts (open item 8).

## 7. Correctness without the NJT

The gazette checks itself. Replaying an act from its promulgated text
gives four oracles that need no consolidated reference:
1. **Text replacement.** The old text quoted by every text replacement and
   text repeal must occur in the current state of its unit; § 105(3) says
   it always lies inside one unit. On the corpus scale, about 4,000 such
   checks exist per 46 issues.
2. **Opening text.** Every point re-enacted or inserted quotes its opening
   text (572 + 391 here), which must equal the current state's.
3. **Existence.** A re-enactment's target must exist and be in force
   (§ 106(3)); an insertion's label must be new and in order (§§ 108–109); a
   repeal's target must exist.
4. **In force.** A provision not in force cannot be amended or repealed
   (Jat. § 9(1)), except by the different-text and non-entry operations.

A replay that passes all four for an act's whole history is strong
evidence. A failure points at the exact edit. The causes so far: a
segmentation error, a parsing error, an annulment the replay did not know,
or a missing issue.

Human spot checks against the NJT website are reading, not automated
access. Whether even that is acceptable before MKIFK answers is open
item 2.

## 8. Evaluation

| Set | Source | Measures |
| --- | --- | --- |
| Segmentation | 20 acts and decrees from the corpus, units hand-checked | unit boundaries and addresses, exact |
| Amending provisions | 200 amending units sampled across 2011–2026, reviewed independently as the C0 sample was | edit precision and recall; operation, target and texts exact |
| Commencement | every commencement provision of the sample's acts | date per unit, exact; relative dates flagged |
| Replay | 3–5 acts replayed through their whole post-2010 history | share of edits that apply; oracle failures, each explained |
| Hostile | malformed quotes, unbalanced parentheses, label overflow | no crash, linear time (fuzzing), as in v1 |

Gates for 0.2.0: no wrong confident edit on the amending-provision sample.
An edit the parser is unsure of is reported as `partial`, like v1's
citations. On replay, every oracle failure must have an explanation in the
receipt.

## 9. Milestones

| # | Milestone | Done when |
| --- | --- | --- |
| A0 | Corpus and gold sets | the prototype acts chosen (open item 1); their promulgated texts and every issue that amends them fetched; segmentation and amending-provision samples labelled and reviewed |
| A1 | Segmenter | unit trees with addresses and spans on the sample, tables included; fuzzed |
| A2 | Amendment parser | edits from every form in § 3, list forms included; gates on the sample |
| A3 | Commencement | dates per amending unit, promulgation dates from the issues, relative forms flagged |
| A4 | Event log, applier and replay | the event model (§ 5); the pure applier with its checks; replay of the Labour Code with the four oracles, provenance and differential receipts, unresolved obligations explicit |
| A5 | Qualification and store prototype | the Labour Code against every independent state (§ 6 targets); its states as a `cik_source` in `docintel-qualification`; first real verdicts from `cik_check` |
| A5f | Formal | Lean models of the interpreter, small enough to prove: determinism, locality (an edit changes only its target), temporal isolation (no edit changes an earlier state without an explicit retroactive rule), exactly-once execution, non-revival (a lapse does not undo an execution), provenance completeness, replay equivalence (incremental equals complete), failure soundness (an unsupported operation yields no qualified state); label order; text replacement |
| A6 | Hardening, 0.2.0 | API and ABI additions, fuzzing, formal checks, CI, receipts |

**A0 closed** on 2026-12-14 as qualified with documented limitations
(receipts `docs/validation/a0-*.md`).

**A2 development targets** (review of 2026-12-14). Each is reported with
raw counts, per slice:

| Measure | Target |
| --- | ---: |
| amendment classification precision | ≥ 99% |
| amendment classification recall | ≥ 99% |
| operation classification | ≥ 99% |
| supported target resolution | ≥ 98% |
| exact quotation extraction | ≥ 99% |
| supported temporal resolution | ≥ 98% |
| complete supported-record exact match | ≥ 95% |
| silent drops of known candidate instructions | 0 |
| ambiguous matches accepted | 0 |
| provenance coverage | 100% |
| deterministic output | 100% |

The drafter's 64% complete-record match on the Labour Code is a progress
reference only, biased by annotation.

## 9a. A2: the amendment parser (design, 2026-12-14)

**Scope.** A2 parses legislative instructions into typed, immutable edit
records. It does not apply them: historical application and
reconstruction are A4. It is deterministic and uses no inference.

**Module.** `src/amend/`, internal until A6, like the segmenter:

```c
cik_status cik_amend_build(const cik_alloc *a, const unsigned char *text, size_t len,
                           const char *key, const char *promulgated,   /* "YYYY-MM-DD" */
                           const seg_units *units, const cik_result *citations,
                           am_edits *out);
```

**Inputs** are all derived from the same repaired text:
- its units (A1);
- its citations (`cik_scan` on the whole instrument, so its own short
  titles resolve: "(a továbbiakban: Mt.)").

**Output.** One `am_edit` per atomic edit:

| Field | Contents |
| --- | --- |
| operation | one of design § 5's operations, `REPLACE_TITLE` included |
| carrier | address and byte span |
| `source_operation` | index of the instruction the edit came from |
| targets | addresses or ranges |
| old text, new text, opening, closing | **text references into the caller's text**: never copies, so every field's provenance is an offset in `repaired_text` (and, through the repair map, in `source_text`). A reference is an ordered list of non-overlapping spans, usually one. Several spans are needed for a quotation interrupted by a footnote or by another edit's text, and every gap between them carries the reason it is excluded: <br>`typedef struct { uint64_t begin, end; } cik_span;` <br>`typedef struct { const cik_span *spans; uint32_t count; const cik_span *excluded; const uint8_t *excluded_reason; uint32_t excluded_count; } cik_text_ref;` |
| `after` | address |
| commencement, execution | a date, or an unresolved reason code with the clause's span |
| `support` | a class, with the unsupported reason |

Records are immutable once built.

**Stages,** each a pure function of its inputs, independently testable,
and each able to return a **partial result** with a machine-readable
reason for what is missing:

```text
repaired text → segmentation → recognition → instruction parsing → target resolution
             → atomic expansion → temporal resolution → immutable edit IR → validation receipt
```

`build/amend-dump --stages` prints each stage's output and its
incompleteness reasons, so a failure can be located at the stage that
produced it.

**Discovery is independent of the finder.** The parser reads every
provision of every instrument it is given. It does not wait for the
amendment finder to say that an instrument amends something. A provision
holding a formula word that no recogniser accepts becomes an
`unrecognized` record. End-to-end coverage is measured against the gold
set directly: an edit the finder would have missed still counts as
missed.

The steps:
1. **Carriers.** The body's provisions (sections, paragraphs, points)
   outside quoted wording.
2. **Recognition.** A closed set of formula recognisers: the Jszr.
   formulas of § 2 and the non-canonical forms the gold set shows ("…
   szerint módosul", "… címe helyébe … cím lép"). Each returns an
   operation and its slots: target citations, quoted texts, opening and
   closing words, place. A list item is read with its parent's opening
   and closing words.
3. **Targets.** Citations in the instruction outside quotation marks,
   resolved. Bare units ("9. § (3) bekezdés") take the act named in the
   parent's opening words. The target must be the formula's subject.
4. **Atomic expansion.**
   - A replacement or repeal naming several units gives one edit per
     unit, all sharing the `source_operation`.
   - A quotation re-enacting the cited units and adding others is split at
     the first new label: REENACT, then INSERT.
   - An insertion keeps one edit with an ordered target list, or a range.
5. **Commencement and execution.** From the act's own commencement
   clauses, read as the drafter reads them now, ported to C:
   - section and subtitle ranges, and qualified references;
   - relative and conditional forms;
   - pre-commencement changes taking their target's commencement as
     amended;
   - execution equal to commencement (Jat. § 12).
6. **Support.** `unsupported_target` for tables, titles, annex divisions
   and annex-carried content; `unresolved_temporal` for conditional or
   unreadable times; `ambiguous` where two readings remain; `unrecognized`
   for a carrier holding a formula word that no recogniser accepts.

**Failure semantics.** Nothing is dropped silently:
- every carrier with a formula word yields an edit or an `unrecognized`
  record carrying its span;
- an allocation failure leaves `out` empty and returns the error;
- a text the parser cannot place is never guessed: it becomes
  `unrecognized` or `ambiguous`.

**For the Lean models (A5f).** Each step is a total function over spans
and addresses, with no global state:
- the recognisers are a finite table;
- expansion is a function from one instruction to a list of edits, whose
  concatenation reproduces the instruction's targets.

The properties to state later: determinism, span containment (every
field lies inside its carrier or the act's own clauses), and coverage
(every formula occurrence is accounted for).

**Tools:**
- `build/amend-dump KEY FILE`: an instrument's edits in the gold format;
- `tools/amend_score.py`: the scorer, per slice.

**Evaluation.** The development set is the gold set. The reserve is
scored once, after the whole pipeline is frozen and tagged, and its first
receipt is kept before any failure is inspected.

## 9b. Amendments of pending amendment instructions (A2 recognises, A4 executes)

An amending provision can itself be amended before it is executed
("A Módtv. 31. § (2) bekezdésének az Abtv. 11. § (5) bekezdését
megállapító rendelkezése a „…” szövegrész helyett a „…” szöveggel lép
hatályba", 2026. évi XXXV. törvény § 57 (4)). Such an edit's target is
the instruction, not the unit that instruction acts on.

**A2** records it as an edit of the instruction's provision
(`TV/2026/18 § 31 (2)`), with the unit the instruction acts on kept
apart (`instruction_acts_on`: `TV/2011/151 § 11 (5)`). It is never
flattened onto that unit.

**A4** (review of 2026-12-14) treats amending instructions as objects of
the state:
- stable identities;
- versions, as their own wording is amended;
- dependencies between instructions;
- an execution status (pending, executed, lapsed with execution, cancelled);
- detection of unresolved dependencies and cycles;
- the original and the modified wording, both kept.

An instruction executes in its version as of its execution time. That is
a natural subject for the Lean models (A5f).

## 9c. Quotation analysis, shared (review of 2026-12-14)

The segmenter, the amending-provision parser and the amendment finder used
three copies of the quotation rules. In instruments where the gazette left
a quotation unbalanced, an instruction could disappear inside it: an
amendment silently missed, which is worse than one recognised and marked
unsupported. One component, `src/quote/quote.{h,c}`, now serves all three.
The segmenter and parser call it; the finder calls it through
`build/quote-dump`.

Evidence, in order:
1. explicit syntax: „…”, the repeated opening marks of a multi-paragraph
   block, nesting, stray marks;
2. the instrument's own structure: its tabbed section headings, its own
   annex headings (a decree's or an act's, by its own number or the
   gazette's placeholder), the next label of its own numbering (a section
   line's paragraph included);
3. amendment formula grammar: a strict frame ("helyébe a … lép",
   "szövegrész helyébe", "a következő …-val egészül ki", "hatályát veszti",
   "szerint módosul", "nem lép hatályba", "szöveggel lép hatályba") with an
   act named before it (a citation, "Az R2.", or a short name the
   instrument declares for an act);
4. PDF layout: not available in the text representation;
5. otherwise unresolved.

Every quotation records why it closes where it does: explicit,
alt_closer, frame, table_mark, own_heading, own_annex, own_section,
structural or unresolved. Every boundary but explicit is a recovered
boundary with that reason. The parser marks an edit whose texts come from
a recovered boundary (`AM_INC_QUOTE_RECOVERED`, provenance only).

**Gaps.** A quotation holding a line that may open an instruction (an own
label, or an article before any word, a stray mark ignored) and reads as
one is a gap. A period after an abbreviation ("Ksktv.") ends no clause. An explicit closing bounds that line's
clause; a recovered or unresolved one does not. The parser reports each
gap (`am_edits.g`, with the unit holding it), and an instrument with a
gap is not complete: its reconstruction must not be qualified
unconditionally over the gap's scope. The finder reports gap citations
instead of skipping them. No rule resynchronises broadly: each recovery
needs structural evidence, and the structural rule also needs the formula
grammar.

## 10. API sketch

The additions follow v1's conventions: struct_size, the injected allocator,
caller-owned texts.

```c
/* Units of one act or decree. */
cik_status cik_segment(const cik_context *ctx, const char *text, size_t len,
                       const cik_segment_options *opts,   /* the act's key, date */
                       cik_units **out);

/* Edits and commencement dates of one amending act. */
cik_status cik_amendments(const cik_context *ctx, const char *text, size_t len,
                          const cik_amend_options *opts,  /* its key, promulgation date */
                          cik_edits **out);

/* One edit applied to a caller-owned unit; the result, or the reason. */
cik_status cik_apply(const cik_context *ctx, const cik_edit *edit,
                     const cik_unit_text *current, cik_applied *out);
```

## 11. Decisions and open questions

Decided on 2026-12-13:

1. **Prototype act: the Labour Code** (Mt., 2012. évi I. törvény,
   promulgated in Magyar Közlöny 2012/2 on 6 January 2012). Its whole history
   falls under the 2009 Jszr. A small decree is added for debugging, and an
   act with annex tables when A1 reaches tables.
2. **NJT spot checks:** allowed, by reading, to compare a few replayed
   states with the NJT's consolidated text. Nothing from the NJT is copied
   into the repository, the gold sets or the store. Each check is recorded in
   the receipt by address and date only.
3. **Archive fetch:** every Magyar Közlöny issue from 2012 to 2026, politely
   (2.5 s between requests), into `~/artalis.io/data/citation-kane`, outside
   Git.
4. **Where replay lives:** edits and the applier in the library; replay
   across acts and the store in Hull or `docintel-qualification`.
5. **Annulments:** Constitutional Court annulments are parsed only once a
   replay shows they matter.

Decided on 2026-12-13, later the same day:

8. **The NJT as reconstruction oracle:** the Labour Code's replay is compared
   with every historical state the NJT publishes. The user chose this
   knowing the NJT's terms forbid automated retrieval and processing without
   MKIFK's permission. It replaces decision 2's reading-only limit for this
   purpose. The limits:
   - the Labour Code only;
   - fetched politely (2.5 s between requests) under an honest client name;
   - stored outside the repository (`~/artalis.io/data/citation-kane/njt/`,
     with a README of this decision);
   - used only as the comparison oracle;
   - nothing from it in the repository, the gold sets or the store; the
     receipts hold addresses, dates and differences only.

Decided on 2026-12-13, in the evening:

9. **The Ptk. as the first unseen statute**, its NJT states included, after
   the Labour Code's frozen finder evaluation and with the implementation
   frozen again first. The user authorised it **subject to permitted access
   and reuse conditions**. The NJT's terms forbid automated retrieval and
   processing without MKIFK's permission, so that condition is not yet met.
   A reviewer advised waiting for MKIFK's written permission. **The user
   then directed automated retrieval of the Ptk.'s NJT states** (later on
   2026-12-13), extending decision 8's exception to the Ptk. with the same
   limits. The states are stored outside the repository and not read by any
   component until the Labour Code's held-out evaluation is complete and the
   pipeline is frozen again. Seeking MKIFK's permission or a validation
   licence remains advisable. The primary corpus stays reconstructed from
   Magyar Közlöny alone.

   The Ptk. has shaped the segmenter (gold set, book addresses), so it is
   not an unseen end-to-end benchmark. It remains a held-out test of
   amendment discovery and reconstruction, with those frozen first. One
   statute is reserved untouched for end-to-end generalisation: no targeted
   development, inspection or gold records, only the corpus-wide runs every
   instrument passes through. The reservation is named before the Ptk.
   stage.
10. **Q3 is out of scope** for Citation Kane: no applicability semantics.
15. **The Labour Code gold set** (2026-12-13) is the full NJT-selected
    slice (327 carrier units) plus a 100-unit random general slice.
16. **`REPLACE_TITLE`** joins the operations (§ 5).
17. **Constitutional Court decisions:** a decision that changes the text
    (annulling a unit or words, as 17/2014 AB does to Mt. § 65(5)) is an
    `ANNUL` record in the amendment gold set. A decision that changes no
    text goes in a separate set of court events, `test/gold/court-events.jsonl`,
    as an event kind of its own. Examples: a finding that an already-repealed
    provision was unconstitutional, with an application ban (8/2023 AB), a
    rejection, an omission finding, a constitutional requirement. Those
    events matter for Q3 and are recorded, not replayed. (Proposed by
    Claude, confirmed by the user on 2026-12-14.)
18. **Gold-format answers 1–10** (2026-12-14, accepted as proposed in
    `docs/validation/a0-gold-pass1-2026-12-14.md`):
    - joint-decree issuer codes joined by `-`;
    - `within` for annex divisions, tables and titles that the grammar
      cannot address yet, and for units named only by their title (both
      `UNRESOLVED` for replay);
    - `sentences` for sentence-level targets;
    - `stated_result` for an annulment's stated surviving text;
    - `source_annex` for amendments carried by the amending act's own
      annex;
    - overlapping replacements applied in printed order;
    - one record per commencement date;
    - a pre-commencement change takes its target's commencement as
      amended;
    - an undated court decision takes the Abtv. § 45(1) default, marked
      `doubt` until open item 7 confirms it.
19. **The second labelling pass** is a blind relabelling of a random
    quarter of the packets, to measure agreement, plus adjudication of
    every `doubt` by reading the gazette (2026-12-14).
11. **Source authentication.** Issues after 2013-05-03 carry the
    publisher's digital signature in the PDF. Signature validation is
    recorded per issue, separately from the SHA-256: the hash establishes
    identity, the signature evidence of origin. On the roadmap, not yet
    built.
12. **Publication corrections are events.** `CORRECTS_PUBLICATION`:
    original issue, correcting issue, both content hashes, publication
    time, authority, and legal effect, which stays unresolved until an
    authority establishes it. Both publications are kept, so what was
    published at a time stays distinct from what a correction established.
    First instance: 2019/204 republishes the consolidated Fundamental Law
    that 2019/202 printed wrongly.
13. **Extraction evidence levels**, separate from Q1–Q3: E0 unreadable,
    E1 OCR candidate, E2 independently corroborated OCR, E3 native text
    with a validated mapping, E4 human-verified transcription. OCR is
    deferred. Extraction gaps are explicit and propagate to every claim
    resting on the affected pages.
14. **The whole pipeline is frozen before a held-out evaluation**
    (extraction, splitting, scanner, segmenter, finder: tag
    `pipeline-frozen-2026-12-13`, digests in
    `docs/validation/pipeline-freeze-2026-12-13.txt`). The first receipt is
    kept before any correction.

Open:

6. **Jszr. and Jat. amendments:** the Jat. was read from its promulgated
   text (§ 2) on 2026-12-13, and its amendments of §§ 9, 12, 12/A, 12/B and
   14 through 2021 (§ 2). `tools/find_amendments.py` finds two
   amendments of the Jszr. in 2009–2018:
   - `R/2013/KIM/25`, which changes only references to the financial
     supervisor;
   - `R/2014/KIM/10`, which adds § 101(3), a rule on commencement provisions
     (§ 79(1a)), and § 146 (the new rules apply from 2014-02-25).

   Neither changes the formulas of § 2. The search over 2019–2026, and over
   the Jat.'s own amendments, repeats when the archive fetch is complete.
7. ~~**Annulment dates:** read Abtv. § 45 (2011. évi CLI. törvény) from its
   promulgated text.~~ Closed 2026-12-14: see § 3, "The Constitutional
   Court".
