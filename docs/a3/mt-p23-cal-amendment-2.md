# A3 Phase 2.3: per-issue layout calibration, amendment 2 and planning report (before the draw)

Status: **amendment and planning report; the draw stays sealed and no budget is registered.**
Dated 2026-12-22. Branch `fix/a3-p23-cal`, on top of amendment 1 (926a690). This note records
the project lead's decisions on amendment 1, the seedless planning run, the exposure mechanisms
the lead approved, and the statistical account. The final registration (scope, caps, budget,
admissibility criterion) follows this report and is the lead's decision.

Nothing here reads the seed, splits, samples, computes a signal, or opens a reader packet.
Registered text is never edited. The registration gains an appended § 16 that points here, and
amendment 1 stands where this note does not change it.

| Object | SHA-256 |
| --- | --- |
| `tools/mt_p23_cal_sample.py` (`VERSION = cik-a3-p23-cal/3`) | `fcd8853ca7007160513ad2bd67cf35a5bb8fb9c14d087d8c9914bed164e19dc1` |
| `tools/mt_p23_exposure.py` (new) | `7559f22a735270e395bc41c7c24aaaeff781825896a1bc733c5aff0f44a18cd6` |
| `eval/a3/p23/cal/plan/plan-strata.json` (machine-readable rows) | `2a2fa4a8f4efe78026bfe337977c096685b1f661bf87abc2fe617850e8fa94a7` |
| `eval/a3/p23/cal/plan/plan.json` | `62e1f06e8bf453660999c829fb8f679a232823d1fa176ea93254e217265e75c1` |
| `eval/a3/p23/cal/exposure/exposure.json` | `aa3404f1ea7fdbfb593e74531b99dd71060de14734a9833c748d6fba1c456aaf` |
| `eval/a3/p23/cal/inspected.supplement.jsonl` (companion log) | `a75c51d4c075521415805af18d3de1d8222480a0a53339cfd7e7b8e398e2167a` |
| Seed commitment (unchanged, unread) | `e3f74cf182d5155f7143d60108cb6d6c4ec06a83270e74a4fd217f961a849a56` |

## B1. Summary

- **The calibration can serve at most 6 of the 37 (A) / 33 (C) payload-line roots.** Only two
  target strata can reach any signal's count minima after every exposure exclusion: the Act body
  of 2014-186 (1 root) and of 2022-211 (5 roots). All six roots are W5 `theoretical`: the view
  layout does not decide them, so only the hyphen (H) could, and by amendment 1 (default 4) only
  with independent structural corroboration. The indent signal (I) cannot qualify anywhere: no
  qualifying stratum has opening-words items left.
- **Ceilings** (every eligible stratum qualifies, every served root resolves; bounds, not
  projections), against the int2 reference 405/510 (A) and 416/513 (C):
  - Option A or B: **A 409–410/510 (80.2–80.4%), C 426/513 (83.0%)**;
  - every P4-payload-lines root, for comparison (not reachable by this calibration):
    A 429–448/510, C 457–483/513.
- **Cost.** Option A reads 2 strata: 273 items under the amendment 1 caps (H only) or 400 under
  the adaptive allocation proposed here (F and H), that is 546 or 800 readings before third
  readers, far below the provisionally approved 2,385. Option B adds one stratum that serves no
  root (2013-222 decree text).
- **Statistics.** A zero-error result on the registered minimum (59 held-out at-risk items per
  signal) bounds each decision at 4.95% only under independence. Items share quotations, pages
  and, above all, host instruments: a qualifying stratum's frame comes from **5 to 9 instruments**.
  Bounded by distinct instruments, zero errors establish no better than 28–45%. With multiplicity
  over the decisions the item-level bound is 7.8% (6 decisions). **213 drawn items per stratum do
  not suffice for a 5% claim that is both simultaneous and clustered; in this population no
  sample size could, because the clusters do not exist** (§ B6).
- **Exposure.** The § 99 log is resolved by a general companion-log mechanism (no new provision
  beyond other logs). The A2c.6 re-adjudication pages are reconstructed for all 158 packets with
  no untraceable residue; they remove TV/2013/252 (2013-222 pp. 3–175) and 2014-186 pp. 39–48.

## B2. Decisions recorded

| Item | Decision (project lead) | Where |
| --- | --- | --- |
| Root count | accepted: A 22 / 15 / 37, C 19 / 14 / 33; used from now on. The W5 receipt ([mt-p23-dep.md](mt-p23-dep.md) § 5) is unchanged; its correction is amendment 1 § A2 | – |
| Option | A favoured; 2,385 items provisionally approved, at most 265 per stratum, two independent readers plus a third on disagreements; **not registered** | § B4 |
| Unused capacity | **never transfers between strata**, before or after results | § B4 |
| § 99 log | general mechanism for incomplete exposure metadata, used here first | § B3.1 |
| Re-adjudication | page identities reconstructed before any draw; unidentified pages never fresh | § B3.2 |

## B3. Exposure

### B3.1 Incomplete inspection logs (general mechanism; § 99 first)

`tools/mt_p23_exposure.py` (`resolve_logs`), used by `plan` and `draw` through
`exclusion_sources`:

- A log line is **complete** when it names `unit`, `section` and `instrument` and has a
  `carrier` key (empty for an inspection of the base text; 46 `ws` lines are such).
- An incomplete line is **never edited**. A companion log `eval/a3/p23/<d>/inspected.supplement.jsonl`
  (any directory but the sealed one) holds a supplemental entry bound to it by
  `binds: {log, line, sha256}`, the SHA-256 of the original line's exact bytes without its
  newline.
- The entry names structured references only; exposure is **derived mechanically**:
  - `events` (a run's `events.jsonl`, event-id prefixes, `ledger:N` and ranges): the events'
    target units; their carriers; and every unit of any event with the same instrument and
    instruction (shared instruction);
  - `packet` (a reader packet and item ids): the items' units (an item without a unit exposes
    every unit of the packet), the ledger entries' units and carriers, and the PDF pages named;
  - `code` (paths under `src/`, `tools/`, `include/`, `test/`): no legal text.
- Every event id, ledger number and packet item that the original line names must be covered by
  the references.
- Propagation: provision → section (`§ N`) → shared instruction, the held-out registration's
  three exposure levels. Carriers feed E4 (their segments are excluded); pages feed **E4p**
  (excluded whole).
- **Refusal** (plan and draw): any line that is incomplete and not bound by exactly one valid
  entry; an entry without a binding; an entry that binds no line (orphan); a reference that does
  not resolve; a named id not covered; a non-source code path.
- Negative controls in the self-test: a tampered original (one byte), a missing binding (on the
  entry; on the line), an unresolved entry (missing event beside valid ones; uncovered ledger
  number; uncovered packet item), a non-source code path, an orphan, a double binding, an entry
  without references, a line without a section. Mutation check: 11 of 11 planted mutants of the
  mechanism rejected.

**The § 99 log.** `eval/a3/p23/s99/inspected.jsonl` (5 lines) is preserved byte for byte. Its
companion is `eval/a3/p23/cal/inspected.supplement.jsonl`:

| Line | References | Derived exposure |
| --- | --- | --- |
| 1 | p23int-A-plain events c288449e, 7140b04c, be85db05, f29e85e1, 0ae6924b, 66dbe1fb; p23int-C-plain ledger:053, 208, 242–245, 337–346, 367–370 | 16 units in 11 sections (§ 65, 77, 98, 99, 121, 127, 135, 195, 295, 297, 298), 9 carriers of 6 instruments |
| 2 | A-plain be85db05, f29e85e1, 66dbe1fb; C-plain ledger:208, 367, 053 | § 99, § 99 (3); shared instruction § 99 (3a)–(3c) |
| 3 | A-plain be85db05, f29e85e1 | § 99 (3); shared § 99 (3a), (3c) |
| 4 | code: `src/apply/apply.c`, `src/apply/split.c` | none (no legal text) |
| 5 | packets `adj/packets/S99-R1.json`, `S99-R2.json`, items S99-00..16 | § 99 (3), (3a)–(3c), (7); pages 2012-002 p. 23, 2018-207 p. 81, 2019-210 p. 22, 2020-275 p. 139, 2022-211 p. 133, 2024-119 p. 97 |

Union: 17 provisions, 11 sections, 10 carriers. **Every provision and section is already named
by another log** (`adj`, `cgran` and others), so the held-out exposure count gains nothing; the
calibration gains carriers and two population pages (2019-210 p. 22, 2022-211 p. 133, both
already Mt.-directed). All 790 log lines resolve: 785 complete, 5 supplemented.

### B3.2 A2c.6 re-adjudication pages: exclusion E7

`readjudication_pages` reads, from `packets.json` and `packets-d.json` only, `packet`,
`instrument`, `record_as_audited.file` and `carrier_span`, `source.file`, and the same of
`current_records[].record` / `source`. It never opens `verdict-*.json`, `synthesis.json`,
`internal/` or any answer field. The batch files duplicate the packets.

Readers were allowed to read "the source files the packets name", that is the whole instrument
view, so the plausible exposure is **every page of the instrument**:
1. the instrument's byte range in `mk/text-raw/ISSUE.txt` from the view index (devq or A2c.5
   stage 5; `start`/`end` are byte offsets, verified on 300 instruments), pages by form feeds
   (form-feed count equals the PDF page count, checked on 2013-222 and 2014-186);
2. else anchors of the view (normalised text, unique match) locate its first and last pages,
   widened by one page when the first or last anchor is not at the view's edge;
3. else every page of the issue.

The carrier's own page is located from its span text (characters, else bytes) and must lie in
the range; otherwise the range is widened to include it.

| Result | Count |
| --- | ---: |
| Packets / sources (with current records) | 158 / 170 |
| Instrument range from the index | 166 |
| Instrument range from anchors (widened) | 4 (R-040, R-059, R-093, R-120: R/2011/NGM/44, 2011-153 pp. 23–26) |
| Whole issue (range not reconstructed) | **0** |
| Carrier page located | 155 (15 not located; all 15 lie inside a reconstructed instrument range) |
| Pages excluded | 3,220 in 140 issues; page-set digest `d394c8de…4808b` (`READJ_PAGES_SHA256`) |
| In population issues | 2013-222 pp. 3–175 (TV/2013/252, R-133 and R-138); 2014-186 pp. 39–48 (TV/2014/105, R-033) |

**Remaining untraceable exposure.** None at the instrument level. Two residues are stated, not
quantifiable from the packets: reading outside the named source file (forbidden by the
re-adjudication instructions), and the 4 anchor-located ranges, which rest on unique anchors
within 4,000 characters of the view's ends plus a one-page margin (none in a population issue).

### B3.3 Exposure exclusions in the plan

| Issue | Pages | Mt.-text pages (E3) | + logged carriers (E4) | E6 | E7 | E4p | Named-only pages | Phase 2.2 lines (E2) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2012-080 | 76 | 73 | 73 | 1 | 0 | 0 | 0 | 700 |
| 2013-103 | 32 | 18 | 20 | 1 | 0 | 0 | 0 | 207 |
| 2013-222 | 414 | 26 | 26 | 174 | 173 | 0 | 148 | 2,646 |
| 2014-186 | 242 | 8 | 18 | 5 | 10 | 0 | 11 | 1,110 |
| 2015-041 | 146 | 5 | 141 | 0 | 0 | 0 | 0 | 1,851 |
| 2016-053 | 44 | 2 | 10 | 1 | 0 | 0 | 0 | 712 |
| 2019-210 | 51 | 9 | 12 | 1 | 0 | 1 | 0 | 230 |
| 2021-118 | 23 | 3 | 3 | 1 | 0 | 0 | 0 | 0 |
| 2022-211 | 262 | 185 | 191 | 4 | 0 | 1 | 2 | 1,273 |

2015-041 loses 136 pages to E4: logged carriers of other instruments share section numbers with
segments of this issue's Acts (37 detector misses). That over-excludes, which is conservative.

## B4. Planning: per issue and stratum

Run: `tools/mt_p23_cal_sample.py plan --data … --out …/cal/plan --reference-a …/int2/runs/p23int2-A
--reference-c …/int2/runs/p23int2-C` (seedless). The reference runs reproduce 405/510 and
416/513, or the plan refuses. Machine-readable rows: `cal/plan/plan-strata.json` (fields per row:
`issue`, `stratum`, `option_A`, `option_B`, `eligible`, `remaining`, `can_qualify`,
`can_qualify_signals`, `adaptive_caps`, `adaptive_can_qualify_signals`, `expected_sample`,
`reading_cost`, `adaptive_sample`, `adaptive_reading_cost`, and `served.{A,C}` with `roots`,
`roots_layout_decided`, `provisions_strict`, `provisions_loose`).

Definitions:
- **Eligible**: frame items of quoted text of other laws (E1, E3 by the text detector), before
  any exposure exclusion.
- **Remaining**: after E2, E4, E4p, E6 and E7.
- **Can qualify**: the seedless expectation (half the remaining frame per split, capped) meets a
  signal's count minima under the registered thresholds (§ 8), that is, passes the size gate. A
  stratum that cannot is refused unread and costs nothing.
- **Served**: P4-payload-lines roots whose carrier segment lies in the stratum (both modes), and
  the provisions undetermined in the int2 reference that they could release: *strict*, a
  sufficient set made only of these roots; *loose*, a sufficient set containing one of them (the
  others assumed resolved).
- **Option A**: target strata (those holding a root carrier segment). **Option B**: every
  stratum, read only if it passes the size gate.

Signals: amendment-1 caps → adaptive allocation. Roots A / C (of which layout-decided).
Provisions strict / loose.

| Issue | Stratum | Pp. | A | Eligible (W-item/W-para/O/B) | Remaining | Signals, sample | Roots A / C | Prov. A | Prov. C |
| --- | --- | ---: | --- | --- | --- | --- | --- | --- | --- |
| 2012-080 | act, 1 col, 595×842 | 65 | yes | 0 | 0 | none | 21 (17) / 19 (15) | 14/26 | 26/49 |
| 2012-080 | decree | 10 | – | 12 (1/0/0/11) | 2 | none | – | – | – |
| 2013-103 | act | 32 | yes | 132 (33/31/0/68) | 63 (2/31/0/30) | none | 4 (3) / 3 (2) | 2/2 | 2/2 |
| 2013-222 | act-annex | 6 | – | 42 | 0 | none | – | – | – |
| 2013-222 | act | 170 | yes | 1,194 (128/472/0/594) | 0 | none | 2 (0) / 2 (0) | 2/2 | 0/2 |
| 2013-222 | decree-annex | 78 | – | 46 | 11 | none | – | – | – |
| 2013-222 | decree | 115 | – | 769 (119/239/0/411) | 458 (7/236/0/215) | H, 142 → F H, 200 | – | – | – |
| 2014-186 | act-annex | 14 | – | 43 | 29 | none | – | – | – |
| **2014-186** | **act** | 139 | **yes** | 1,800 (327/569/0/904) | 963 (3/516/0/444) | **H, 138 → F H, 200** | **1 (0) / 1 (0)** | 1/1 | 1/1 |
| 2014-186 | decree | 9 | – | 36 | 23 | none | – | – | – |
| 2015-041 | act | 146 | yes | 621 (374/6/0/241) | 0 | none | 1 (1) / 1 (1) | 1/1 | 1/1 |
| 2016-053 | act | 4 | yes | 0 | 0 | none | 1 (0) / 1 (0) | 1/1 | 1/1 |
| 2016-053 | decree, decree-annex, resolution, resolution-annex (842×595) | 46 | – | 172 | 47 | none | – | – | – |
| 2019-210 | act | 27 | yes | 124 (15/36/0/73) | 73 (0/28/0/45) | none | 1 (1) / 1 (1) | 0/3 | 1/4 |
| 2019-210 | decree | 22 | – | 77 | 22 | none | – | – | – |
| 2021-118 | act | 13 | yes | 109 (18/19/0/72) | 109 (18/19/0/72) | none | 1 (0) / 0 | 0/3 | – |
| 2022-211 | act-annex | 97 | – | 29 | 0 | none | – | – | – |
| **2022-211** | **act** | 136 | **yes** | 871 (71/370/0/430) | 600 (0/354/0/246) | **H, 135 → F H, 200** | **5 (0) / 5 (0)** | 3/4 | 9/9 |

All pages are one column; every stratum is A4 portrait except the 2016-053 resolution annex
(landscape).

**What the qualifying target strata could resolve.**
- 2014-186: root § 101 (1) (A and C), releasing § 101 (1) j).
- 2022-211: roots § 83 (1), § 113 (1), § 115 (2), § 123 (5), § 295 (1). In A they release § 113
  (1) c), § 115 (2) f), § 123 (5) c) (strict) and § 295 (1) i) (loose). In C they release also
  § 118 (4), § 135 (7), § 143 (5), § 146 (1), § 146 (1) b) (9 in all, strict).

All six are `theoretical`: the gazette view's lines do not decide them, so F (which the engine's
view rule already approximates) adds nothing, and only H could decide, at a disputed boundary with
a hyphenated line end, and then only with structural corroboration (amendment 1 § A6).

**Ceilings and cost.**

| | Option A | Option B |
| --- | --- | --- |
| Strata in scope / passing the size gate | 9 / 2 | 21 / 3 |
| Expected sample, amendment-1 caps (signal H only) | 273 (546 readings) | 415 (830) |
| Expected sample, adaptive allocation (F and H) | 400 (800 readings) | 600 (1,200) |
| Roots served | 6 | 6 (the extra stratum serves none) |
| Ceiling A (strict–loose) | 409–410/510 (+4 to +5) | same |
| Ceiling C | 426/513 (+10) | same |

**Ceilings, not projections.** They assume that every qualifying stratum admits its signals,
that every served root's boundary is decided and corroborated, and (loose) that the other roots
in a sufficient set are resolved too.

**Strata that cannot qualify under the registered thresholds** (refused unread): every stratum
in the table except the three marked with signals. The main causes:
- 2012-080 (TV/2012/86, 21 roots): 73 of 76 pages are Mt.-directed; nothing else is quoted.
- 2013-222: TV/2013/252 was read whole by A2c.6 auditors (E6, E7).
- 2015-041: E4 removes 141 of 146 pages.
- 2016-053: 4 pages.
- 2013-103, 2019-210, 2021-118: under 59 held-out break items.

**Capacity rule (registered now).** Each (issue, stratum) has its own caps, fixed from its frame
before the seed is read. A stratum's unused capacity is never given to another stratum, before
or after any result: not by the sampler, not by a re-draw, not by a later amendment. `max_items`
is a ceiling on the sum, never a pool. The sampler already draws each stratum independently
(planted mutant "strata pooled in the sampler" rejected).

**Proposed for the final registration (not registered).** The adaptive allocation (`allocate`):
per stratum, the drawn minima of every signal the remaining frame could support (÷ 0.9 for the
10% unconfirmed allowance), continuation minima filled W-item, then W-para, then O; at most 265.
In 2014-186 and 2022-211 it gives calibration 34 W-para + 34 B (plus 1 W-item in 2014-186) and
held-out 65–66 W-para + 66 B: F and H both reach their minima, where the amendment-1 caps
(W-para 10/15) block F.

## B5. What changed in the tools (all before the draw, none from an outcome)

- `mt_p23_exposure.py` (new): § B3. It is in `make check`.
- `mt_p23_cal_sample.py`:
  - `exclusion_sources` resolves every log through the exposure mechanism; an unresolved line
    refuses `plan` and `draw`. E4p, E7 (`READJ_PAGES_SHA256`) are added to the excluded pages.
  - Items carry their host instrument (`doc`).
  - `score` reports, per signal and stratum, the held-out at-risk items as items, distinct
    quotations, pages and instruments, with a zero-error 95% bound for each, plus simultaneous
    (Bonferroni over K = 3 × scored strata) bounds by items and by quotations.
  - `plan` writes `plan-strata.json` and the ceilings.
  - Host-instrument detection, found wrong by the planning run on structure alone:
    - headings are now read on every line outside a *kept* quotation, so an unclosed quotation
      mark can no longer hide the headings after it (2022-211);
    - a line "YYYY. évi N. törvény" is a citation, not a heading, when the previous line ends in
      "szóló" or the next starts with a list label (it had made TV/2011/164 the host of
      TV/2013/103 § 8, TV/2019/126 § 82 and TV/2022/74 §§ 122–133);
    - an annex heading is the whole line "N. [számú] melléklet [a … -hoz/-hez/-höz]", where it
      had accepted a body line starting with "5. számú melléklet …" (2012-080).
  - These changed stratum labels only; no reader class, coordinate signal or decision was
    computed. They are disclosed in § B8.
- Self-tests pass in `make check`. Planted mutants: **43 of 43** for the calibration tool (the
  34 of amendment 1, re-applied, plus 9 new) and **11 of 11** for the exposure tool, from a scratch
  run outside the repository. The 9 new are:
  - an Act citation taken as a heading;
  - a body line taken as an annex heading;
  - E7 digest unchecked;
  - E7 pages not excluded;
  - evidence counting items as quotations;
  - the simultaneous bound ignoring K;
  - an allocation over the total;
  - strict downstream counted as loose;
  - unresolved exposure metadata tolerated.

## B6. Statistical adequacy

**What zero observed errors establish** (exact one-sided 95% upper bound, 1 − 0.05^(1/n);
verified):

| n | 95% bound | Simultaneous, K = 6 | Simultaneous, K = 27 |
| ---: | ---: | ---: | ---: |
| 5 | 45.07% | 61.61% | 71.59% |
| 9 | 28.31% | 41.25% | 50.29% |
| 30 | 9.50% | 14.75% | 18.92% |
| 50 | **5.82%** | 9.13% | 11.82% |
| 59 | 4.95% | 7.79% | 10.11% |
| 100 | **2.95%** | 4.67% | 6.10% |
| 149 | **1.99%** | 3.16% | 4.13% |
| 213 | **1.40%** | 2.22% | 2.91% |
| 265 | **1.12%** | 1.79% | 2.35% |

The lead's figures (bold) are confirmed. The simultaneous columns are Bonferroni at level
1 − 0.05/K.

**These assume independent observations.** Calibration items are not independent:
- lines of one quotation share its typesetting;
- quotations of one page share the page;
- all pages of one instrument share its typesetter and template.

A typographic convention that misleads a signal would mislead it on every line of that instrument
at once. The receipt therefore reports the evidence separately by signal, stratum, quotation,
page and instrument (`evidence` in `verdicts.json`), each with its own zero-error bound. A cluster
bound counts each cluster as one observation. That is valid when errors cluster and conservative
when they do not. The remaining frames of the qualifying strata hold:

| Stratum | Continuations: items / quotations / pages / instruments | Breaks (B): items / quotations / pages / instruments |
| --- | --- | --- |
| 2014-186 act | 519 / 91 / 72 / 9 | 444 / 116 / 80 / 9 |
| 2022-211 act | 354 / 46 / 36 / 5 | 246 / 67 / 45 / 5 |
| 2013-222 decree (B only) | 243 / 42 / 40 / 7 | 215 / 59 / 50 / 7 |

The split is by quotation, so a held-out sample sees about half the quotations and at most all
the instruments. For H on 2014-186, 66 held-out break items come from at most about 58 held-out
quotations, at least 17 (4 per quotation), and at most 9 instruments. Zero errors then bound H's
error rate at:
- 4.4% by items;
- about 5–16% by quotations;
- 9.5% by pages, if about 30 distinct;
- **at least 28% by instruments (9), 45% for 2022-211 (5)**.

**Multiple decisions.** Under Option A, 2 strata are scored, so K = 3 signals × 2 = 6
qualification decisions (K = 27 if 9 strata were scored). The registered rule controls each
decision at 5% but not the family:
- a signal whose true error is 5% passes 59 clean items with probability 4.85%;
- with K independent such decisions, the chance that at least one is admitted is up to
  1 − (1 − 0.0485)^K: **26% for K = 6** and **74% for K = 27**.

Correction proposed for the final registration: **Bonferroni over every decision scored,**
reported in `simultaneous95`. A 5% simultaneous item-level bound then needs this many held-out
at-risk items per signal: 94 (K = 6), 86 (K = 4, if I is not counted where it cannot qualify), or
123 (K = 27).

**Do 213 drawn items per stratum suffice?** Under the registered procedure (item level, per
decision), yes. 213 gives every signal its minimum count (amendment 1 § A8), and zero errors then
establish 4.95% per decision. **It does not establish 1.40%.** That figure would need 213 at-risk
items for one signal, whereas a stratum's 213 are spread over four classes and three signals.

It does not suffice for any stronger claim:
- **Simultaneous, item level:** 94 held-out at-risk items per signal ÷ 0.9 is 105 each. F and H
  together need about 2 × 105 held-out plus 68 calibration, about 278 per stratum. That is over
  265, so only one signal per stratum fits within 265.
- **Clustered by quotation and simultaneous:** about 94 distinct held-out quotations per signal.
  The qualifying frames have only 58 (2014-186) and 34 (2022-211) held-out break quotations, so
  no sample size can reach it.
- **Clustered by instrument:** 59 or more instruments per stratum. The frames have 5 to 9.

So the generalisation that a per-stratum admissibility claim would carry rests, at the
instrument level, on 5 to 9 typesetting units. That cannot be substantiated at a 5% level from
this population, whatever the reading budget.

## B7. What blocks the final registration

1. **The admissibility criterion** (lead's decision; § B6). The choices are:
   - (a) keep the registered per-decision, item-level rule, with the family-wise error and the
     cluster bounds reported as stated limits;
   - (b) Bonferroni over decisions (≥ 94 held-out at-risk items per signal), within 265 for one
     signal per stratum;
   - (c) a quotation- or instrument-level criterion, under which no stratum here can qualify.

   Under (c), and plausibly under (b), the calibration resolves nothing, and the 6 roots stay
   undecided with this account.
2. **Scope, caps and budget:** Option A (2 strata read), amendment-1 caps or the adaptive
   allocation, and `max_items` ≥ 400 under the adaptive allocation. `BUDGET` stays `None` and
   `draw` refuses.
3. **Expected yield against cost.** The best case is +4 to +5 (A) and +10 (C) provisions, all
   through H on `theoretical` roots and conditional on corroboration. The lead's framing is to
   prefer a rigorous account of the remaining uncertainty. My recommendation is therefore to
   decide whether to run the draw at all before registering it. Not running it leaves the
   P4-payload-lines roots undecided, with this report as the account of why.
4. CI on this branch (run id in the commit report).

## B8. Disclosures

- **The planning run computed the frames** of the nine population issues (structural classes
  and counts only). The designer has now seen frame sizes. No seed, split, sample, coordinate
  signal, reader packet or decision exists.
- The host-instrument fixes (§ B5) were made **after** seeing the planning output: carriers not
  located, and one issue's annex label. They change stratum labels only, never on an outcome. The
  frame classes, signals, thresholds and exclusions are unchanged.
- To diagnose them I printed lines **outside quotations** (never calibration items):
  - Act headings and contents entries in 2012-080, 2013-103, 2019-210 and 2022-211 (pp. 1–3,
    96, 116);
  - annex-heading candidates (50 characters each) in 2012-080 pp. 13, 65, 66; 2019-210 pp. 29,
    37–39; 2022-211 pp. 8, 83, 84;
  - 2012-080 p. 13 and p. 66 are Mt.-directed pages. The two fragments ("5. számú melléklet V.
    pontjában …", "3. számú melléklet táblázat 4. sora …") address other laws' annexes, not an
    Mt. unit.
- Read for the exposure work:
  - the § 99 log's 5 lines, and the event identity fields of the events it names (`id`,
    `instrument`, `instruction`, `target(s)`, `provenance.carrier`);
  - S99 packet item ids and units, and ledger-entry identifiers;
  - re-adjudication packet identifier and span fields;
  - the re-adjudication `INSTRUCTIONS.md`.

  No answer, verdict, key or synthesis file was opened.
- `exclusion_sources` lists `eval/a3/p23` one level deep and skips `heldout` without opening it.
  Nothing under `heldout/` was listed, walked or opened.
- The int2 reference status was recomputed read-only, with W5's population rule, from
  `int2/runs/p23int2-{A,C}`.
