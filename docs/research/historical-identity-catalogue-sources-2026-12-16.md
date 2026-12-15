# Historical identity catalogue: sources, reuse terms and first targets, 2026-12-16

Status: **research track, authorised 2026-12-16.** No bulk historical acquisition
starts until source terms and provenance are established. NJT is excluded.

**The catalogue's purpose.** For each instrument it establishes:
- **existence and canonical identity:** designation, kind, issuer, number and
  promulgation date;
- **publication evidence:** gazette issue, page, and the digest of the issue
  document.

Full texts are a later, separate objective.

**Evidence:**
- the full matrix, with URLs, quotations and statute texts:
  `eval/catalogue/source-matrix-2026-12-16.md` (data directory);
- the ranking: `eval/catalogue/catalogue-top500.json`.

**How the facts below were established.** They were checked on 2026-12-16:
- by reading the sites' listing, imprint, help and robots pages;
- by about 330 listing-page requests, one per second;
- by 3 sample files, kept in scratch only.

Anything a site would not show to an automated client is marked as unverified.

## Year-by-year availability

| Years | Official, free, digital | What it is | Authenticity | Other sources |
| --- | --- | --- | --- | --- |
| 1945–1989 | **none** | | | Arcanum ADT: scans of the printed gazette, subscription only, terms unreadable to automated clients. Hungaricana: parliamentary papers giving acts' promulgation references, for educational and scientific use only, commercial use forbidden. Tanácsok Közlönye 1953–89 at the Parliament Library, whose legal notice forbids database creation. National Archives: probably holds signed originals; not investigated. |
| 1990–1997 | **none** | | | Arcanum ADT (as above); the printed gazette in libraries |
| 1998 – June 2008 | **magyarkozlony.hu** | The publisher's own text PDFs, not scans. Every Magyar Közlöny issue is listed except **2002 No. 67**. | **None.** No signature exists; the anchors are the HTTPS origin and our own digest. | |
| July 2008 – November 2011 | **magyarkozlony.hu** | PDF, plus a separate signature container from issue 2008/97 onwards | **Qualified electronic signature and time stamp** (XAdES), with the exact PDF embedded. The sample's embedded PDF is byte-identical to the download. The signature has not yet been validated cryptographically: it uses SHA-1 and an expired chain. | |

## Reuse terms, as the texts state them (not legal advice)

**magyarkozlony.hu:**
- its robots.txt allows everything;
- it publishes no terms of use, reuse licence or statement on automated access;
- its imprint names the Miniszterelnökség as publisher and MKIFK Zrt. as operator;
- its help page warns that full downloads generate heavy traffic.

**Copyright Act (Szjt.):**
- **§ 1 (4)** excludes legislation and official communications from copyright.
- **§§ 84/A–84/F** nevertheless give a database maker a sui generis right. It applies
  even when the contents are not copyrighted (§ 84/A (7)), it covers extraction of the
  whole or a substantial part, and it lasts 15 years, renewed by substantial new
  investment.
- **Exceptions** exist for insubstantial parts (§ 84/B), for non-profit scientific
  research (§ 84/C (2)), and for text and data mining where the owner has not reserved
  it machine-readably (§ 84/D, § 35/A).
- Whether the publisher claims a database right in the archive is **open**.

**The 2023. évi CI. törvény** (national data assets) governs public-data reuse requests.
- The 2012 public-data reuse act no longer appears among the laws in force; formal
  repeal was not confirmed.
- Whether the gazette archive or its metadata count as public data under the 2023 act
  is **open**.

**The Parliament Library's legal notice** forbids copying, building a database from its
content, and linking without written consent. Hungaricana forbids commercial use.

## The first 500 instruments

**How they are chosen:** greedy marginal coverage over the records with designation-only
targets.
- **What a record needs:** all of its designation-only targets confirmed. In this run,
  every such record depends on exactly one designation-only instrument, so the greedy
  order is exact.
- **The result:** the 500 instruments cover 116,644 of the 148,028 records.

| Era of the instrument | Instruments | Records they would confirm | Free official source |
| --- | ---: | ---: | --- |
| 2008–2011 | 156 | 29,835 | yes; signed from July 2008 |
| 1998–2007 | 237 | 49,960 | yes; unsigned |
| 1990–1997 | 102 | 35,184 | **no** |
| before 1990 | 5 | 1,665 | **no** |

**Where the official archive reaches.** It can confirm 393 of the 500 instruments,
which would cover 79,795 records (54% of the 148,028). Confirming the other 107 needs a
licensed or permitted pre-1998 source.

**The potential application population** under strict identity rises from 140,808 to
at most about 220,600 with the 393 confirmed. That is an upper bound: it assumes
every other qualification condition holds and the boundary exclusions are separate.

## Plan

1. **Contact the owners before any systematic download** (public channels only):
   - **The Miniszterelnökség** (Pf. 6, 1357 Budapest) and its operator MKIFK Zrt.:
     - Do they claim a database right?
     - On what terms may the 1998–2011 PDFs and signature files be fetched
       systematically (rate, identification, time window)?
     - Is there a bulk export or API?
     - Is 2002 No. 67 missing or never issued?
     - Did Határozatok Tára continue after 2008?
     - Are pre-1998 issues held digitally?
   - **Arcanum:** MK 1945–1997 completeness, and licence terms for extracting
     metadata only.
   - **The Parliament Library and Hungaricana:** permission to extract acts'
     designations and promulgation references.
2. **Then, for 1998–2011, within the agreed terms:**
   - acquire each issue PDF and, from July 2008, its signature container;
   - record the digests;
   - validate signatures where possible, archiving the validation evidence;
   - run the A2c.5 boundary verifier on the issue text. Its contents reconciliation
     gives designation, date and page.
   - A catalogue entry is then `external_confirmed` identity evidence (A2c.5 § 4D),
     bound to the issue digest and the entry's span.
3. **Before 1998:** only after a licence or permission. Until then, those 107
   instruments stay `designation_only`.
4. **The catalogue is a first-class asset.** It has its own receipts, coverage
   metrics, and blind audit of entries against the page images.

## Open questions

1. **The publisher's database-right position** and terms for systematic access to
   1998–2011. This is the gate for step 2.
2. **The licence terms and completeness of a pre-1998 source**, Arcanum or another.
3. **Validating pre-2013 signatures** (SHA-1, expired NetLock/KGYHSZ chain): what
   evidence to archive.
