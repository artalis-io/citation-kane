# Amending-provision gold format (version 2, A0)

`test/gold/amendments.jsonl` holds reviewed amending provisions: one record
per edit, labelled from the Magyar Közlöny text of the amending
instrument. It qualifies the amendment parser (A2) and the commencement
parser (A3): operation, target, texts and dates, exactly. Discovery recall
is measured separately, against an independent inventory, never against
this set (design § 6).

## Record

```json
{
  "id": "mt-0042",
  "source": "mk:2013/229",
  "carrier": "TV/2013/252 § 175 (1)",
  "operation": "REENACT",
  "targets": ["TV/2012/1 § 6 (1)"],
  "old_text": null,
  "new_text": "(1) A munkaszerződés teljesítése során …",
  "opening": null,
  "closing": null,
  "after": null,
  "commences": {"date": "2014-03-15"},
  "executes": {"date": "2014-03-15"},
  "selected_by": "njt-inventory",
  "note": ""
}
```

| Field | Meaning |
| --- | --- |
| `id` | unique; prefixed by the target act (`mt-` for the Labour Code) |
| `source` | the issue the amending instrument was promulgated in |
| `carrier` | the amending unit, as the segmenter addresses it |
| `operation` | one of design § 5's operations: `REPLACE_TEXT`, `REENACT`, `INSERT`, `REPLACE_TITLE`, `REPEAL`, `REPEAL_TEXT`, `PRE_COMMENCEMENT_CHANGE`, `CANCEL_COMMENCEMENT`, `CHANGE_COMMENCEMENT`, `ANNUL`, or `UNRESOLVED` |
| `targets` | the units the edit acts on, as addresses; ranges as `{"from", "to"}`. For `INSERT`, the **new** unit's own address (`TV/2012/1 § 165 (3)`, a range for several), not its parent; the place it goes is `after` where the act names one, else label order (design § 5) |
| `old_text` | `REPLACE_TEXT`, `REPEAL_TEXT`, `ANNUL` of words: the quoted text, verbatim. **Schema 2** (A2b, 2026-12-15): also a word-level `PRE_COMMENCEMENT_CHANGE` ('a „X” szövegrész helyett az „Y” szöveggel lép hatályba'): the replaced words „X”, required whenever the instruction states them |
| `new_text` | `REPLACE_TITLE`: the quoted new title; `REPLACE_TEXT`: the quoted replacement; `REENACT`, `INSERT`, `PRE_COMMENCEMENT_CHANGE`: the quoted new wording with its labels, verbatim |
| `opening`, `closing` | a point's opening or closing text, given in parentheses (Jszr. § 107(1) c), e)) |
| `after` | `INSERT`: the unit named as the place, when the act names one (`a 12. §-t követően`) |
| `commences`, `executes` | `{"date": "YYYY-MM-DD"}`, with `"hour"` if given, or `{"unresolved": "<reason>"}` |
| `scope` | **schema 3**: the structural region of the target unit the edit acts in, when the instruction names one: `opening` ('nyitó/bevezető szövegrészében', Jszr. § 47), `closing` ('záró szövegrészében') or `title` ('címében'). The target stays the unit's canonical address; absent means the whole unit. Replay acts only inside that region and refuses when it cannot establish it |
| `within` | a division the address grammar cannot express yet: an annex's Roman division, a table, row, cell or column, a title, or a unit named only by its title (`"II. pont, táblázat, 7. sor"`). The record is `UNRESOLVED` for replay until the segmenter addresses it |
| `sentences` | a target limited to sentences of the unit ("első és második mondatában"): `[1, 2]` |
| `stated_result` | `ANNUL`: the text the decision says remains, verbatim; the replay checks it (design § 5) |
| `source_annex` | the edit is carried by the amending act's own annex ("helyébe az 1. melléklet lép", "az 1. melléklet szerint módosul"): that annex's address, `R/2013/NGM/1 melleklet:1`; `new_text` stays null |
| `not_verbatim` | the rare text field that is deliberately not a verbatim substring of the instrument, with the reason: `{"new_text": "a page footnote printed inside the quotation is left out"}` |
| `text_refs` | for a text that is not one contiguous run of the instrument (with `not_verbatim`): `{"new_text": {"instrument_sha256", "spans": [[start, end], …], "excluded": [{"span", "reason"}]}}`, byte offsets in the repaired instrument text, ordered and non-overlapping; the spans joined rebuild the text, and every gap is accounted for |
| `print_differs` | a text verbatim to the repaired extraction where the printed gazette still differs (an extraction residue): `[{"field", "repaired", "printed"}]`. Such a record will change when the extraction improves |
| `review` | how the record was checked: `pass1` (labelled), `pass2` (blind relabel agreed, differed by convention, or not sampled), `adjudicated` (confirmed, corrected, still doubtful) |
| `source_operation_id` | the legislative instruction an atomic edit comes from: records expanded from one instruction (one replacement over several units) share it |
| `support` | every line has one: `supported`; `unsupported_target` (a recognised amendment whose target or content the library cannot address yet, the reason in `unsupported`: table, title, annex division, carried by the amending instrument's own annex); `unresolved_temporal` (recognised, its time unresolved, as a conditional commencement); `ambiguous` (recognised, its reading still doubtful); `non_amending` (a confirmed negative). Parser output adds `unrecognized`. Unsupported, unresolved and ambiguous records are positives: they are never scored as negatives and never dropped from coverage |
| `unsupported` | with `unsupported_target`: why |
| `temporal_basis` | court decisions: `published` (date), `publication` (issue), `effect_date`, `basis` (`explicit`: the decision states it; `statutory`: the Abtv. default), `authority` (the provision and its historical version), `kind` (annulment of a provision in force, or prevention of commencement), `exceptional` (any departing temporal effect, such as an application ban in pending cases), `checked` |
| `selected_by` | how the record came into the sample: `njt-inventory`, `random-section`, `finder` |
| `amending` | general slice only: `false` for a drawn section that amends nothing (a labelled negative), with a `note` saying what it is |
| `doubt` | `true` where the labeller was unsure; the doubt is in `note` |
| `note` | free text: anything unusual, and every judgement the labeller made |

Texts are verbatim from the gazette, after `mk_instruments.py`'s cleaning
(font folding, page furniture removed). Line breaks inside a text become
single spaces. A text-replacement list ("a) …-ban a „X” szövegrész
helyébe a „Y”, b) …") gives one record per item. Items that share one
replacement across several units give one record per unit.

Conventions (design decision 18):
- Two replacements in one item whose old texts overlap are applied in the
  order printed, and the records keep that order.
- An edit whose parts commence on different dates gives one record per
  date.
- A `PRE_COMMENCEMENT_CHANGE` commences with its target, taking the
  target's commencement **as amended** (an act that also moves the
  target's commencement moves the change with it).
- A court decision that states no date takes the Abtv. § 45(1) default,
  the day after promulgation, marked `doubt` until open item 7 confirms
  it.

Constitutional Court decisions that change no text (a finding on an
already-repealed provision, a rejection, an omission finding) are not
amendment records. They go in `test/gold/court-events.jsonl` (design
decision 17).

## Sampling

- **The Labour Code slice** (`mt-`): amending units the NJT's inventory
  names (decision 8). The NJT only selects the sample; every field is read
  from the gazette.
- **The general slice** (`gen-`): sections drawn uniformly at random from
  every act and decree segmented in 2012–2026 (`tools/gold_sample.py`,
  seed 20261214), read in their drawn order until 100 contain an
  amendment. The stopping rule was fixed before reading. Every section
  read without an amendment is kept as a labelled negative. No finder or
  formula selects anything.

Every record is reviewed twice: once by the labeller, once independently,
as the C0 sample was.

## Corrections

Every correction to a frozen gold record is a separate commit, logged in
`test/gold/corrections.jsonl` (review of 2026-12-14):
- the record id;
- the commits before and after the correction;
- the SHA-256 of the record before and after;
- the reason, under an approved convention or by the text;
- the gazette evidence;
- what exposed it;
- its effect on the measured performance, scored with the then-current
  parser: improved, reduced or unchanged.

A correction made while developing a parser always exposes a risk of
bending the gold toward that parser. The log makes each one auditable,
and the parser's receipts re-score earlier baselines against the
corrected gold.

## Schema versions

| Version | From | Change |
| --- | --- | --- |
| 1 | A2 (decision 18) | the format frozen for A2 |
| 3 | A2b, 2026-12-15 (review decision 2) | `scope`: opening words, closing words or title of the target unit, beside its unchanged address. The development gold gains it on six records (`test/gold/corrections.jsonl`). The frozen scorer ignores it, so schema-1 and schema-2 measurements reproduce; `tools/a2b_measure.py --schema 3` compares it |
| 2 | A2b, 2026-12-15 | `old_text` required for a word-level `PRE_COMMENCEMENT_CHANGE` whenever the instruction states the replaced words. Schema 1 had no rule for it (the gap found while completing the A2 reserve, `docs/validation/a2-reserve-labels-2026-12-15.md`) |

A set of labels states its version where it is frozen. The development gold
(`test/gold/amendments.jsonl`) holds no word-level pre-commencement change, so
it reads the same under both. The A2 reserve's two frozen files are its
schema-1 labels (`labels-final.jsonl`) and its schema-2 labels
(`labels-final-alt-old-text.jsonl`, which differs only in the `old_text` of
201-b … 201-i). Both A2 measurements are kept as they were made.
