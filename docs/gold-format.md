# Gold set format

Every evaluation set is JSON Lines: one record per text, UTF-8.
`tools/check_gold.py` validates a file against this description.

## Record

```json
{
  "id": "edge-0007",
  "source": "hand",
  "text": "Az Áht. 33. § (2) bekezdése szerint a Kormány átcsoportosíthat.",
  "context": {"instrument": null, "date": "2024-05-10"},
  "citations": [
    {"start": 3, "end": 30, "status": "resolved",
     "targets": [{"addr": "TV/2011/195 § 33 (2)"}]}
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
table, `data/abbreviations.json`. An abbreviation resolves in this order:

1. a definition inside the record (`(a továbbiakban: X)`); if the record
   defines it more than once, the latest definition before the use wins;
2. otherwise the table: one `sourced` entry valid on `context.date` gives
   `resolved`; several sourced entries valid on that date give `ambiguous`
   (`Szt.`, `Vtv.`); without a date, entries whose periods together cover all
   time give `ambiguous`, unless the units rule one out (the 2013 `Ptk.`
   numbers every section `book:section`);
3. otherwise `partial`: an abbreviation the table lacks, or carries only as
   `unverified`.

Edge cases may expect `resolved` through an entry that is still
`unverified`. They state the intended behaviour; the receipt lists them as
waiting for a source.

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
  (`68. §-a és 69. §-a`) as one citation with several targets;
- without units, ends after the instrument's type word with its suffix
  (`Korm. rendeletben`, `rendeletnek`) or after the abbreviation with its
  suffix (`Art.-vel`).

An abbreviation alone is a citation of its instrument (`az Art.-vel együtt`).
Generic words are not (`a törvény`, `MNB rendeletek`, `kormányrendeleteknek`).

## What is not reported

- a paragraph or point without its section (`a (2) bekezdésben`,
  `a szerződés 3. pontja`), and a document's own internal numbering without
  an instrument (`I. D. 7. pont 7.3.2. alpont`, a treaty's
  `a jelen cikk 2. bekezdése`);
- a self-reference without a unit (`Ez a rendelet … lép hatályba`);
- headings and labels at the start of a line (`68. §`, `(1)`, `a)`, `[20] 3.`);
- units an amending clause is inserting (`a következő (3a)–(3d)
  bekezdéssel`, `m) ponttal`);
- paragraphs of a court's reasoning (`Indokolás [32]`), and budget chapters,
  titles and headings inside an annex of a budget act.

A section, article, annex or structure unit without an instrument
(`a 212. § (7) bekezdése`, `2. alcím`, `az 1. mellékletben`) **is**
reported: resolved to `context.instrument` when that is set, `partial`
otherwise.

## Context

`context.instrument` is set whenever the record holds such a bare unit and
the source identifies the instrument the excerpt belongs to (the act,
decree or resolution whose text it is). Otherwise it is `null`.

A unit whose instrument was named earlier in the same sentence, braced
asides included, takes the nearest such instrument that has that kind of
unit (an article: the Alaptörvény or an EU act; a section: an act or
decree), and carries the note `carried`
(`az Alaptörvény XV. cikk (1) bekezdése …, illetve a XV. cikk (2) bekezdése`).
The nearest instrument is not always the right one (`a Módtv.-vel
megállapított 3. § (4) bekezdése` is a section of the amended act), so the
scanner (C3) carries only where design § 12, decision 7 allows, and reports
the unit `partial` otherwise; where `context.instrument` also has such
units, the citation is `ambiguous` between the two. A gold record states
the intended reading; where the scanner stays more cautious, the receipt
lists it.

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
            | "H/" year "/" issuer "/" number       ; resolution or decision: Korm., ME, AB határozat
            | "ALAPTV"                              ; the Fundamental Law
            | "EU/" celex                           ; EU act, e.g. EU/32016R0679
            | "?"                                   ; unknown (status partial)
units       = [ structure " " ] section tail
            | article tail
            | point [ " " subpoint ]                  ; a resolution's numbered points: OGY határozat 1. pontja
            | structure
            | annex [ " " point [ " " subpoint ] ]   ; 5. melléklet 24. pontja
structure   = element { " " element }                     ; enclosing units where numbering restarts
element     = ("konyv:" | "resz:" | "fejezet:" | "alcim:") label  ; konyv:6 resz:1, fejezet:XIX alcim:2
section     = "§ " [ book ":" ] number [ "/" letters ]   ; § 68, § 6:519, § 12/A
article     = "cikk:" label                              ; Alaptörvény and EU acts: cikk:XV, cikk:B, cikk:6
annex       = "melleklet:" ( number | roman )             ; 2. melléklet; an EU act's I. melléklet
paragraph   = "(" number [ letters ] ")"                 ; (2), inserted (6a)
point       = letters ")" | number "."                   ; b)  or  3.
subpoint    = letters ")" | number "."                   ; ba), or a) under a numbered point, or 24.
tail        = [ " " paragraph ] [ " " point [ " " subpoint ] ]   ; a point may follow the section directly
```

Issuer codes are the written abbreviation folded to ASCII capitals without
the dot (`Korm.` → `KORM`, `EüM` → `EUM`), provisionally, until the NJT ELI
issuer codes are confirmed. A joint decree's issuers are joined by `-` in the order
printed: `R/2003/IM-BM-PM/11` (design decision 18).

`context.instrument` is the instrument the record's text belongs to. For an
excerpt of quoted new wording inside an amending act (`„(7) A magyar állam …”`),
that is the amended act, not the amending one.

Numbers are written in Arabic digits without leading zeros. Labels keep their
written form (Roman numerals, letters).

The address format is provisional until the NJT ELI type and issuer codes
are confirmed (design § 12).
