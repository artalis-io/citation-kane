# Gold set format

Every evaluation set is JSON Lines: one record per text, UTF-8.
`tools/check_gold.py` validates a file against this description.

## Record

```json
{
  "id": "edge-0007",
  "source": "hand",
  "text": "Az Mt. 68. § (2) bekezdés b) pontja szerint a felmondási idő később kezdődik.",
  "context": {"instrument": null, "date": "2024-05-10"},
  "citations": [
    {"start": 3, "end": 37, "status": "resolved",
     "targets": [{"addr": "TV/2012/1 § 68 (2) b)"}]}
  ],
  "short_titles": []
}
```

| Field | Meaning |
| --- | --- |
| `id` | unique within the file |
| `source` | `hand`, `synthetic`, or `mk:<year>/<issue>` for Magyar Közlöny text |
| `text` | the text exactly as the library receives it |
| `context.instrument` | the instrument the text belongs to (for `e törvény` and bare unit references), or `null` |
| `context.date` | the document date `YYYY-MM-DD` used to resolve abbreviations, or `null` |
| `context.abbreviations` | optional, synthetic sets only: `{"Ptk.": "TV/2013/5"}`, replacing the abbreviation table for this record so the case does not depend on it |
| `citations` | every citation in `text`, in order, not overlapping |
| `short_titles` | every short-title definition, `(a továbbiakban: X)` |
| `note` | optional, free text explaining the case |

A record with an empty `citations` list is a negative: nothing in it may be
reported.

A record without `context.abbreviations` is evaluated with the shipped
abbreviation table. Its gold marks a citation `resolved` through an
abbreviation only when that abbreviation is a common one the table carries
with a recorded source (`Ptk.`, `Mt.`, `Kp.`, `Mttv.`); a document-local short
title defined outside the record's text is `partial`.

## Spans

`start` and `end` are **byte offsets** into the UTF-8 encoding of `text`,
`end` exclusive. The span:

- starts at the instrument's identifier: the year of an act or decree
  (`2013. évi V. törvény`, `338/2011. (XII. 29.) Korm. rendelet`), the
  abbreviation (`Ptk.`), the self-reference (`e törvény`), or the first unit
  when no instrument is named;
- excludes the leading article (`a`, `az`) and a title before the identifier
  (`a Polgári Törvénykönyvről szóló`);
- ends after the last unit, including its suffix and unit word
  (`§-a`, `bekezdése`, `pontjában`);
- covers a whole list or range written as one expression
  (`68. §-a és 69. §-a`) as one citation with several targets.

A short-title definition is `{"start", "end", "abbr", "instrument"}`: the span
covers the abbreviation inside the parentheses, and `instrument` is the key of
the instrument it names (or `?` if the definition names something else, such
as a body or a document).

## Status

| Status | Meaning |
| --- | --- |
| `resolved` | every target has a known instrument and units |
| `partial` | the units are known but the instrument is not; the instrument is written `?` |
| `ambiguous` | several readings; `alternatives` lists them, each a `targets` list |
| `unresolved` | recognised as a citation, but it cannot be turned into an address |

## Addresses

A target is `{"addr": A}` for one provision or `{"from": A, "to": B}` for a
range, kept as a range: the scanner does not know which units lie between.

```text
address     = instrument [ " " units ]
instrument  = "TV/" year "/" number                 ; act
            | "R/" year "/" issuer "/" number       ; decree, issuer code e.g. KORM, IM
            | "ALAPTV"                              ; the Fundamental Law
            | "EU/" celex                           ; EU act, e.g. EU/32016R0679
            | "?"                                   ; unknown (status partial)
units       = [ structure " " ] section tail
            | article tail
            | structure
            | annex
structure   = ("konyv:" | "resz:" | "fejezet:" | "alcim:") label
section     = "§ " [ book ":" ] number [ "/" letters ]   ; § 68, § 6:519, § 12/A
article     = "cikk:" label                              ; Alaptörvény and EU acts: cikk:XV, cikk:B, cikk:6
annex       = "melleklet:" number                        ; 2. melléklet
paragraph   = "(" number [ letters ] ")"                 ; (2), inserted (6a)
point       = letters ")" | number "."                   ; b)  or  3.
subpoint    = letters ")" | number "."                   ; ba), or a) under a numbered point, or 24.
tail        = [ " " paragraph ] [ " " point [ " " subpoint ] ]   ; a point may follow the section directly
```

Numbers are written in Arabic digits without leading zeros. Labels keep their
written form (Roman numerals, letters).

A paragraph or point cited without its section (`a (2) bekezdésben`,
`a szerződés 3. pontja`) is not reported: it refers to the surrounding
section or to the document itself, which the scanner cannot know. A section
heading at the start of a line in statute text (`68. § (1) A munkavállaló…`)
is structure, not a citation. The address
format is provisional until the NJT ELI type and issuer codes are confirmed
(design § 12).
