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
| `old_text` | `REPLACE_TEXT`, `REPEAL_TEXT`, `ANNUL` of words: the quoted text, verbatim |
| `new_text` | `REPLACE_TITLE`: the quoted new title; `REPLACE_TEXT`: the quoted replacement; `REENACT`, `INSERT`, `PRE_COMMENCEMENT_CHANGE`: the quoted new wording with its labels, verbatim |
| `opening`, `closing` | a point's opening or closing text, given in parentheses (Jszr. § 107(1) c), e)) |
| `after` | `INSERT`: the unit named as the place, when the act names one (`a 12. §-t követően`) |
| `commences`, `executes` | `{"date": "YYYY-MM-DD"}`, with `"hour"` if given, or `{"unresolved": "<reason>"}` |
| `selected_by` | how the record came into the sample: `njt-inventory`, `random-section`, `finder` |
| `amending` | general slice only: `false` for a drawn section that amends nothing (a labelled negative), with a `note` saying what it is |
| `doubt` | `true` where the labeller was unsure; the doubt is in `note` |
| `note` | free text: anything unusual, and every judgement the labeller made |

Texts are verbatim from the gazette, after `mk_instruments.py`'s cleaning
(font folding, page furniture removed). Line breaks inside a text become
single spaces. A text-replacement list ("a) …-ban a „X” szövegrész
helyébe a „Y”, b) …") gives one record per item. Items that share one
replacement across several units give one record per unit.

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
