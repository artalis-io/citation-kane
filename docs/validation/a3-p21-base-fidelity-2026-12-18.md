# A3 Phase 2.1, correction 4: base-text extraction fidelity, 2026-12-18

Experimental. This receipt covers correction 4 of the [Phase 2.1 plan](../a3/mt-p21-plan.md),
branch `fix/a3-p21-base` from f5254f8. It corrects the base text by a separate, evidenced layer.
The frozen A2c.6 pipeline, its views, `src/ingest` and modes A and B are unchanged. Measured
on 2026-12-18 on macOS arm64 with Poppler `pdftotext` 25.01.0 and Python 3.15. No evaluation truth was opened:
nothing under `eval/a3/phase2/readers/`, `eval/a3/phase2/score*`, `eval/a3/p21/eval/` or
`eval/a3/mt-ledger/`.

## 1. The defect and its cause

The base is the frozen A2c.6 view of the Mt. (`eval/a2c6/devq/views/mk/instruments/2012-002/01.txt`,
SHA-256 `a2494c2b…`), taken from `mk/pdf/2012-002.pdf` (SHA-256 `ece103fb…`). On tightly
justified pages `pdftotext -raw` drops word spaces (`nemhaladjameganyolcnapot,…`).
`mk_text.py --respace` puts them back from the default-mode text, but it never splits a lone letter
from a lower-case continuation. That rule is meant for a kerned capital ("F orint"), but it also
keeps the article *a* glued to the next word. The result is "anyolc" for "a nyolc" in 296. § (2).
The same rule produced the glue in mode C payloads, such as "amunkáltató".

## 2. Method (`tools/mt_base_fidelity.py`)

**The only edit is inserting one space** between two characters of a view token. Nothing is
removed, reordered or re-encoded. õ/û are never introduced, because the tool adds no character
other than U+0020. Removing spaces and rejoining hyphens are out of scope. Removal candidates are
counted but never applied: there were 0 in the Mt.

**Evidence 1, the PDF's geometry.** `pdftotext -bbox-layout` gives the page words with their boxes.
- **Alignment.** Each view line is located in the PDF's word stream, character by character.
  Whitespace and hyphens are ignored on both sides, and õ/û are folded to ő/ű, because the views
  carry ő/ű and rejoined hyphenation.
  - A line is placed at its unique occurrence in the document.
  - If it has none, it goes at the first occurrence within 4,000 characters after the previous
    line's match.
  - If that also fails, it is retried without up to 4 leading tokens, for a label printed in a
    block of its own.
- **Geometric break.** Two characters that the view keeps in one token end and start different
  words of one PDF text line, with a gap of at least 0.10 × the line height.
- **Logged** for every break: the page, both word boxes, the gap, the height and the line's median
  word gap.

**Evidence 2, the lexicons.** T is the token, and L and R are its parts on either side of the
break. Each part is cut at the neighbouring breaks, and quotes, brackets and punctuation are
stripped from both ends. The lexicon **agrees** when:
- the glued segment L+R and the whole token T are unattested: count 0 in the word lexicon, and
  absent from the frozen A2c.6 lexicon (`eval/a2c6/devq/lexicon.txt`);
- L and R are each attested in at least 2 issues of the word lexicon.

**The rule.** A space is inserted only where the geometry shows a break **and** the lexicon agrees.
Everything else is listed as `candidate, unconfirmed`, with its evidence and reason:
- a geometric break the lexicon rejects;
- a lexicon-only split with no geometric break. This is a count-0 token that splits into a part of
  at most 3 characters and a remainder, both attested in at least 2 issues.

**Deviation: the word lexicon.** The frozen A2c.6 lexicon only holds forms on either side of a
line-end hyphen (19,331 forms). It does not attest "a", "nyolc" or "munkáltató". It is still
consulted as a veto on the glued form, but the attestation comes from a new, derived lexicon,
`cik-a3-wordlex/1` (`eval/a3/p21/base/wordlex.txt`, 1,488,567 forms, SHA-256 `758a6219…`).
- It counts, for every token of every `mk/text-source` issue (3,206 issues, untouched
  `pdftotext -raw`, newline-normalised), the number of distinct issues printing it.
- It counts only lines that `--respace` left unchanged and that look normally spaced: no token
  over 30 characters, and a mean token length of at most 12.
- The respaced and unrepaired tight lines, where the glue comes from, are excluded. For example,
  "anyolc" and "amunkáltató" have count 0, while "amely" has 2,544 and "aszerint" 144.

**Byte accounting and provenance.** The corrected text is the view plus the logged spaces. The
evidence file (`map.inserted_at`) lists each insertion as an original byte offset. A corrected
offset maps back by subtracting the insertions before it, and an inserted space has no original
byte.
- `verify` rebuilds the corrected text from the view and the map and checks every byte's mapping.
- `tree` checks the split of the corrected text:
  - every byte is owned exactly once, by a unit's text, close or title span or by named matter;
  - each unit's strings are byte-identical to its spans;
  - every span, mapped to original offsets, equals the frozen tree's span for the same unit.

## 3. Independent positive and negative controls

**Material.** Four instrument views from 2012 that are not Mt. material, each with its PDF:
2012-039/03, 2012-180/09, 2012-183/05 and 2012-160/02.

**The pool** (`sample`). It is built from the views and the word lexicon only, never from detector
output. A pool item is a token that splits into a one-letter word or article (a, az, e, s, or their
capitals) plus a remainder of at least 3 characters attested in at least 2 issues.
- Stratum Z: 58 occurrences whose token has count 0.
- Stratum A: 107 distinct forms with count > 0.
- Seed `20261218/a3-p21/base-controls`; the first 40 of each stratum after a SHA-256 shuffle.

**Truth.** A separate checker read every item on the page image (Read tool, `pages`) and judged
whether the print has a word space at the split. It did not know the detector's decisions or the
stratum. There were no unclear verdicts.
- 41 positives: 40 Z, and 1 A ("akövetkező", printed "a következő").
- 39 negatives: all A, for example amelyet, alapján, emiatt, acél, anyag, Atipikus, aszexuális,
  ENSZ.

**Result** (`score`, `controls/score.json`):

| | Print: separate | Print: one word |
| --- | ---: | ---: |
| corrected | 40 | 0 |
| not corrected | 1 | 39 |

- **Precision 40/40 = 1.00. Recall 40/41 = 0.976.**
- **The miss is "akövetkező"** (2012-180/09).
  - The geometry shows the break.
  - The lexicon vetoes it: the glued form has count 1 in the word lexicon, from a line that passed
    the clean-line filter.
  - It is listed as `candidate, unconfirmed (lexicon disagrees)`, 3 occurrences.

**Outside the pool.** The detector made 70 corrections in the four control views. Twelve of them
are outside the article class, in tight lines that `--respace` could not repair. I checked all 12
on the page images (2012-039 p. 60, 2012-160 pp. 138 and 159, 2012-183 p. 50), and all are
separate in print:
- "2.3.1. Klinikai" and "2.3.2. Járványügyi", 2 each;
- "lőfegyverekről és", "lőszerekről szóló", "nyilvántartásában szereplő", "szereplő valamennyi",
  "szóló 2001.";
- "kérelmezőnek csatolnia", "csatolnia kell", "kell az".

Every control correction checked on an image, 52 of 52, is right. The 18 Z occurrences not drawn
were not image-checked.

**What the controls do not test.** The positive pool uses the lexicon's attestation of the
remainder. Its Z stratum shares the detector's count-0 condition, so it tests the geometry leg
independently but not the lexicon leg. Stratum A measures the lexicon veto: 39 true negatives and
1 lost positive. Glue outside the article class has no recall figure.

## 4. The Mt. base

**Alignment.** 2,745 view lines:
- 2,406 aligned uniquely;
- 252 in the window;
- 23 after a label;
- 0 unaligned;
- 64 shorter than 6 characters, which are labels and not compared.

**38 corrections**, all the article *a* glued to the next word. They are in 23 units, among them
§ 295 (1) g) and § 296 (2). Each entry is in `eval/a3/p21/base/mt-base-fidelity.json` with its
original byte span, replacement, word boxes, gap and lexicon counts. The digest of the insertion
list (`json.dumps(map.inserted_at)`) is `0b8f781b…`.

Gap / median is the gap in points over the line's median word gap. "Checked" is the image check
(§ 5).

| # | Offset | Page | View | Corrected | Gap / median (pt) | Checked |
| ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | 4223 | 4 | amunkáltatóra | a munkáltatóra | 1.331 / 1.319 | separate |
| 2 | 4328 | 4 | aközérdekű | a közérdekű | 1.331 / 1.319 | – |
| 3 | 10723 | 6 | ahelyben | a helyben | 1.326 / 1.302 | – |
| 4 | 15918 | 7 | afelek | a felek | 1.326 / 1.284 | separate |
| 5 | 15943 | 7 | amegállapodás | a megállapodás | 1.326 / 1.284 | separate |
| 6 | 46986 | 16 | amunkavállaló | a munkavállaló | 1.339 / 1.276 | separate |
| 7 | 68126 | 21 | afelek | a felek | 1.326 / 1.298 | – |
| 8 | 68210 | 21 | amunkavállaló | a munkavállaló | 1.326 / 1.298 | – |
| 9 | 81042 | 25 | amunkavállaló | a munkavállaló | 1.333 / 1.277 | separate |
| 10 | 90826 | 28 | amunkavállalóval | a munkavállalóval | 1.326 / 1.282 | – |
| 11 | 90857 | 28 | aszabadság | a szabadság | 1.326 / 1.282 | – |
| 12 | 91254 | 28 | amunkavállaló | a munkavállaló | 1.335 / 1.323 | separate |
| 13 | 92506 | 28 | amunkahelyre | a munkahelyre | 1.326 / 1.305 | – |
| 14 | 92523 | 28 | avisszautazással | a visszautazással | 1.326 / 1.305 | separate |
| 15 | 92551 | 28 | amunkával | a munkával | 1.326 / 1.305 | separate |
| 16 | 92577 | 28 | aszabadságba | a szabadságba | 1.326 / 1.305 | separate |
| 17 | 96417 | 29 | atényleges | a tényleges | 1.326 / 1.266 | separate |
| 18 | 122245 | 36 | amunkavállaló | a munkavállaló | 1.326 / 1.305 | separate |
| 19 | 122282 | 36 | akárokozással | a károkozással | 1.326 / 1.305 | separate |
| 20 | 123943 | 36 | akörülményekben | a körülményekben | 1.326 / 1.278 | separate |
| 21 | 123999 | 36 | amegállapított | a megállapított | 1.326 / 1.278 | – |
| 22 | 131523 | 38 | aleltári | a leltári | 1.326 / 1.313 | – |
| 23 | 131549 | 38 | akörét | a körét | 1.326 / 1.313 | separate |
| 24 | 131569 | 38 | amunkavállaló | a munkavállaló | 1.326 / 1.313 | separate |
| 25 | 134780 | 39 | amunkavállaló | a munkavállaló | 1.336 / 1.282 | separate |
| 26 | 134836 | 39 | abiztonságos | a biztonságos | 1.336 / 1.282 | – |
| 27 | 139918 | 41 | amunkavállalók | a munkavállalók | 1.34 / 1.304 | separate |
| 28 | 139979 | 41 | amunkáltató | a munkáltató | 1.34 / 1.304 | – |
| 29 | 172032 | 49 | afél | a fél | 1.344 / 1.304 | – |
| 30 | 175413 | 50 | amunkáltató | a munkáltató | 1.326 / 1.299 | – |
| 31 | 186620 | 53 | aválasztásra | a választásra | 1.331 / 1.29 | – |
| 32 | 194507 | 55 | ahátrányos | a hátrányos | 1.327 / 1.273 | separate |
| 33 | 196491 | 56 | amunkáltatónál | a munkáltatónál | 1.326 / 1.27 | – |
| 34 | 214502 | 61 | afelekre | a felekre | 1.326 / 1.287 | – |
| 35 | 214563 | 61 | adöntőbírót | a döntőbírót | 1.326 / 1.287 | – |
| 36 | 214579 | 61 | afelek | a felek | 1.326 / 1.287 | separate |
| 37 | 218270 | 62 | amunkaviszonyra | a munkaviszonyra | 1.326 / 1.266 | – |
| 38 | 220251 | 62 | anyolc | a nyolc | 1.326 / 1.309 | separate |

**5 unconfirmed candidates**, all lexicon-only with no geometric break, so not corrected. On the
image every one is one word:

| Offset | View | Proposed | Print |
| ---: | --- | --- | --- |
| 53 | törvénykönyvéről* | törvénykönyvéről * | marker attached |
| 24868 | BEKÖVETKEZŐ | BE KÖVETKEZŐ | one word |
| 99731 | időbérben | idő bérben | one word |
| 100469 | munkaszerződésbe | munkaszerződés be | one word |
| 162044 | munkaerőpiactól | munkaerőpiac tól | one word |

No geometric break was rejected by the lexicon in the Mt.

**Tree.** `build/amend-apply --split` on the corrected text:
- no diagnostics;
- 1,851 units, the same addresses in the same order as the frozen tree;
- accounting 100%: 223,760 bytes, 0 unowned, 0 owned twice;
- named matter: front, footnote marker and signature;
- every unit span maps to exactly the frozen tree's original span (`mt-base-p21-map.json`).

| Artefact (`eval/a3/p21/base/`) | SHA-256 |
| --- | --- |
| `mt-base-corrected.txt` (corrected base) | `3548e55b7533f9e346c135420ebb45a71a7c3251eb81c1a5d0880dfa0883e6c3` |
| `mt-base-p21.json` (tree, `cik-apply-base/1`) | `4aeec2a486c20aac2acbcc8ccd517ae6f9d68947c63143fd272848023fe20265` |
| `mt-base-fidelity.json` (evidence and byte map) | `d67ca4b08e14fbc200c865c9e3b2e43215dbe7a796b724f7410033f7009e61c3` |
| `mt-base-p21-map.json` (tree accounting, original spans) | `e631f1a459ae687327f3e59237d8307c0db0faca9f9a1169912a3048d272e928` |
| `wordlex.txt` | `758a6219bbd7d4f7d80fbea95d2c212102f71588f00770439be436e40065a5a2` |
| frozen tree `eval/a3/phase2/base/mt-base.json` (unchanged) | `a25cf38defffbe2ed4b57075519bdbd2117e8f759f02957c955d5a7b88052c8e` |

## 5. Mt. image checks

The checker was the same kind of separate checker as in § 3, given 40 items in shuffled order,
without kinds:
- 20 corrections, the first 20 by seeded hash;
- the 5 unconfirmed candidates;
- 15 non-corrected glued-looking tokens: stratum A of the same pool on the Mt. view (60 forms; Z
  had 38, exactly the 38 corrections).

**Result:**
- all 20 corrections are separate in print;
- all 20 non-corrected items are one word, among them amelyet, alapvető, adat, alappal and
  időbérben;
- no item was unclear.

The checker flagged 7 corrections on the tightest lines as the weakest calls: pp. 4, 7 and 28. On
those lines the gap after *a* is narrower than an ordinary space but visible.

Verdicts: `mt-verdicts.jsonl` and `controls/verdicts.jsonl`. Items: `mt-check-items.json` and
`controls/check-items.json`.

## 6. Mode C payloads (optional, off by default)

`tools/mt_ledger_records.py --fidelity WORDLEX --fidelity-log LOG [--pdf-dir DIR]` corrects each
payload view with the same rule before the payload is read:
- the log holds every view's corrections and unconfirmed candidates;
- the manifest binds the word lexicon, the log and each view's original and corrected digests;
- each event's provenance gains `payload` with the span in corrected and original view offsets.

Without the flag the code path and the output are unchanged, so the registered driver stands.

Checked on a synthetic one-operation ledger over 2012-160/02, not the evaluation ledger, which
stays unopened:
- With the flag, the payload reads "a figyelmeztető", and its `span_original` slices back to the
  glued original.
- A ledger head or tail transcribed with the glue ("afigyelmeztető") no longer matches the
  corrected view, and the event becomes uncertain (payload not found).
- So the flag is only sound with head and tail words read from the print.

## 7. Limits

- **Recall in the Mt.** is measured only inside the pool class: an article or one-letter word
  plus an attested remainder.
  - Within it, the count-0 occurrences are exactly the 38 corrections.
  - A glue whose glued form is attested in the word lexicon would be vetoed, as "akövetkező" was
    in the controls. In the Mt., 15 of the 60 such forms were checked, using each form's first
    occurrence only.
- **Unchecked on images.** 18 of the 38 Mt. corrections are covered by the evidence rule only.
- **The word lexicon is a heuristic.** Its clean-line filter admits some glued lines (count 1 for
  "akövetkező"). Raising the veto threshold would trade precision for recall, and nothing here
  measures that trade.
- **Partly corrected tight lines.** In tight lines that `--respace` left unrepaired, a correction
  inserts only the spaces both legs confirm. A run can stay partly glued: "lőszerekről
  szólótörvény" keeps "szólótörvény", which is unconfirmed.
- **Short lines.** Lines under 6 compared characters (labels) and leading label tokens are never
  corrected.
- **Geometry.** The geometry is Poppler's word segmentation and boxes, not glyph-level positions.
  The image is the authority, and it was checked by eye at page resolution.
- **No evaluation run.** No mode was re-run on the corrected base here. The plan's evaluation step
  does that.
