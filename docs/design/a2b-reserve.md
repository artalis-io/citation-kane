# A2b reserve design (for review; the reserve is unopened)

Review of 2026-12-15, item 7: promote the A2 reserve to a permanent
regression suite, and prepare a fresh, blind, instrument-disjoint reserve of
at least 300 supported edits and 100 negatives, with a separate challenge
suite. **Nothing in the new reserve has been read, labelled or parsed.** It
is not opened before the A2b development results, the validator invariants
and this design have been reviewed.

## 1. The A2 reserve becomes a regression suite

The 74 sections (`eval/reserve-a2/`) are development data from now on.
- Their labels stay frozen: `labels-final.jsonl` (schema 1) and
  `labels-final-alt-old-text.jsonl` (schema 2).
- Both A2 measurements are kept as they were made
  (`a2-heldout-2026-12-15.md`).
- A2b's rules were written from their failures, so every later figure on
  them is a development figure, never a held-out one.

`tools/reserve_eval.py` runs them unchanged; `tools/a2b_measure.py` adds the
A2b measures.

## 2. The fresh reserve: `eval/reserve-a2b/` (drawn, sealed, unread)

`tools/reserve_b_sample.py`, seed 20261215, drawn 2026-12-15.

| Item | Value |
| --- | --- |
| Population | every section of every act and decree of 2012-2026 in the units snapshot, as for the A2 sample, less the excluded instruments: 199,551 sections |
| Excluded | 1,102 instruments already read, by carrier: the development gold, the finder inventories, the A2 reserve, all 800 sections of the earlier general sample, the A0 held-out Labour Code set, the gold-review packets, the Labour Code drafts, the A2b audit sample, and the 91 instruments whose text was printed while developing A2b (`excluded-keys.txt`) |
| Drawn | 1,200 sections in a fixed shuffled order, **at most one per instrument** (instrument-disjoint within the reserve too) |
| Stored | identities only (key, address, file, span, section SHA-256); no text was printed or returned |

Hashes (read-only directory):

| File | SHA-256 |
| --- | --- |
| `identities.json` | `a596c2ed215c6fe225af5ebfe41bc8bf88405fdfb7b8545be23c00349448d535` |
| `challenge.json` | `92677271a2d4d5dccf5ba45c4cd5c4c243a865ee6544c3c62766ce91eb2d8fa0` |
| `excluded-keys.txt` | `3393f1a0719072bd08d7f76dfd51b2c26419c35c68fd23f4aa9dd3e48eca2010` |
| `MANIFEST.json` | `335e8299567ef5f3277356e80ce948a49f600b84585d2cf2050413a4d645dfe7` |

**Two earlier draws were discarded before use.** In both, no section was
read and no identity was looked at.
- The first excluded every instrument cited anywhere in the source files
  (amended acts too: 28,977 instruments).
- The second still counted the A0 directory's copy of the corpus index
  (28,746).

Either would have biased the population. The exclusion now counts only the
instruments whose text was read (record carriers).

**Size and stopping rule, fixed before reading.** The A2 reserve gave 60
supported edits and 32 negative sections in 74 sections. On that rate:
- 300 supported edits need about 370 sections;
- 100 negatives need about 230;
- 1,200 drawn leaves a margin.

Labellers take sections in rank order until **at least 300 supported gold
edits and at least 100 negative sections** are labelled, and finish the
section in hand. The unread remainder stays sealed.

## 3. The challenge suite: `challenge.json` (reported apart, never pooled)

For each pattern the A2 evaluation or the A2b differential showed hard, up
to 12 sections whose own text matches it. They come from instruments outside
the 1,200 and outside every exclusion. The script matches the patterns; no
one reads the sections. 132 sections:

| Pattern | Sections |
| --- | ---: |
| whole-instrument repeal | 12 |
| unit named by its title | 12 |
| bracketed opening words with a quotation | 12 |
| chapter insertion | 12 |
| title replacement ('címe/címének helyébe') | 12 |
| commencement at an hour | 12 |
| table, column or header row | 12 |
| word-level pre-commencement change | 12 |
| listed units with a title among them | 12 |
| joint decree | 12 |
| annex-carried edit | 12 |
| clause dating part of a carrier | 0 (see below) |

The clause that dates part of a carrier lies in the commencement section, not
in the carrier, so a section pattern cannot find it. Selecting it needs
instrument-level selection: the carrier together with its commencement
clause. That is proposed for review, not drawn.

The challenge suite is selected for difficulty, not at random. Its figures
estimate nothing about the population. They show whether each failure class
is handled.

## 4. Labelling (as for the A2 reserve, schema 2)

1. Packets cut from the current extraction by the frozen spans, with section
   hashes checked. No parser, finder or scanner output is shown.
2. Two independent labellers, half each, under the development briefs and
   the schema-2 format (`docs/gold-amendments.md`).
3. A blind second pass on a random quarter (a seed fixed before reading).
4. Adjudication from the gazette text, recorded per record.
5. Labels frozen and hashed **before** A2b runs on them.

## 5. The run, pre-registered

1. Freeze A2b: a signed tag and a reproducibility manifest.
2. `tools/reserve_eval.py` (unchanged) and `tools/a2b_measure.py` run once.
   The raw predictions and the first report are kept before any failure is
   inspected.
3. **Primary measure:** incorrect accepted results by severity, above all
   critical ones (targets, operations, temporal expressions, spurious
   acceptances); and selective risk (incorrect accepted / accepted), on the
   random reserve.
4. **Secondary measures:**
   - acceptance coverage;
   - end-to-end coverage;
   - atomic precision and recall;
   - grouping against genuine omission;
   - temporal and target correctness;
   - unsupported recognition;
   - gap incidence;
   - entirely correct sections and instruments.
5. The challenge suite is scored after the random reserve and reported apart.
6. Annotation errors found later are recorded and scored separately; nothing
   changes in the frozen labels or results.

## 6. Open points for the review

- **Self-amendment.** A2b refuses an instrument amending itself
  (`target_self`). Corpus-wide that turns 14,301 accepted A2 results into
  explicit refusals. The development gold has none, so the labels must say
  whether such a provision is labelled as an amendment. The schema-2 briefs
  will ask for it to be labelled (with `support` as the labeller judges), so
  that the policy can be measured.
- **Challenge selection** for a clause dating part of a carrier
  (instrument-level).
- Whether the 300-supported stopping rule should be raised for tighter
  bounds on rare critical errors. At 0 critical errors in 300, the 95% upper
  bound on the critical-error rate is about 1%.
