# A3 Phase 2.3 `isol` addendum: the lead's settings, final runs and rechecks

Status: **experimental development result.** Dated 2026-12-23. Addendum to docs/a3/mt-p23-isol.md (not
rewritten). Branch `fix/a3-p23-isol`; code at 54b7e45 (signed). Data (not in Git):
`~/artalis.io/data/citation-kane/eval/a3/p23/isol/` (`runs/isolf-*`, `controls-final/`,
`faults/C-final.json`). No evaluation truth was opened and nothing was scored. **A determination is not a
correctness claim.**

## 1. The lead's decisions (2026-12-23) and what changed

1. **A and B judge points only.** `tools/mt_p23_isol.py regroup` defaults to `--scope points`: only the
   records whose carriers are points (lettered or numbered) of one formula unit are judged, by the same
   `pair_criteria` (parts and points) as C. TV/2020/135 § 40 c) ca)+cb) are one instruction; TV/2019/34
   § 100 and TV/2013/245 § 71 are no longer joined in A and B. `--scope sections` stays as an option.
   **Why C still joins at section level:** C's parts are the ledger's carrier provisions. Where C keeps a
   section's paragraphs together (§ 71, § 100) it is because a criterion fails between ledger carriers (an
   inserted unit the base does not resolve: C2, C7), not because of a dependency between points. At point
   level A, B and C apply one criterion and decide alike (receipt § 2.3).
2. **A part with missing introductory words is held, not absorbed.** In the driver (parts and points), a
   located, corroborated carrier whose own formula (a point's with the shared words distributed) lacks the
   amended act or a finite predicate is held: every event uncertain with the typed blocker
   `formula_incomplete` (`hold_incomplete`). C9 no longer joins it to its siblings (it still joins an
   unlocated carrier); correction 10's C5 no longer refuses points for it. A and B records get the same
   hold. On the real inputs no carrier is held (0 in C, 0 in A, 0 in B), and C's events are byte-identical
   to the isol-C run of the receipt.
   - Fixture (driver self-test): a paragraph without "Az Mt." is held with `formula_incomplete` (missing
     `act`), its sibling stays a separate, certain instruction, under parts and points; 3. § (1), whose
     closing "lép" is (2)'s, is held and (2) applied; the points of a unit without the act or the
     predicate are all held and not joined.
   - Mutants (`tools/grp_mutants.py`, 23 in all, **23 rejected**): the hold without its predicate half,
     without its act half, the hold off, and C9 joining on an incomplete formula again.
3. **Point-level ledger attribution in C (ledger v3.3): deferred.** Open gap: C cannot split TV/2013/252
   § 175 (34), TV/2022/74 § 150 and § 151 into points, because the ledger records one carrier for each;
   A splits them. No ledger was changed.

## 2. Results at 2026-12-31 (fixed denominators 510 A / 513 C; registered in brackets)

| Run | Determined | grp | int2 |
| --- | --- | --- | --- |
| isolf-A (= isolf-B) | **405/510 = 79.4%** (397/502) | 405/510 | 405/510 |
| isolf-C | **435/513 = 84.8%** (416/494) | 429/513 | 416/513 |
| before consensus | A 399/510, C 429/513 | A 399/510, C 429/513 | A 399/510, C 410/513 |

Events: isolf-A 695493ef…, isolf-B 7932f6d7…, isolf-C 17c319fd… (equal to isol-C). Consensus seconds
5,587 / 5,608 / 5,058 (host load 130–180).

## 3. Collateral

| Against | Newly determined | Newly undetermined | Changed value | Unsafe |
| --- | --- | ---: | ---: | ---: |
| grp, A and B (consensus and plain) | 0 | 0 | **0** | **0** |
| int2, A and B | 0 | 0 | **0** | **0** |
| grp, C (consensus) | 145 unit-dates, 6 units: § 130, § 188, § 295 (6), § 297, § 297 (4), § 66 (6) | 0 | **0** | **0** |
| grp, C (plain) | 153, the same and § 209 (2) a) | 0 | 0 | 0 |
| int2, C (consensus) | 1,040 unit-dates (iorder's recovered 895 and the 145) | 0 | **0** | **0** |

- isolf-A and isolf-B states are **byte-identical** to grp-A and grp-B (144 files each, consensus and plain):
  the only event difference is § 40 c)'s instruction name (2 events).
- Unsafe recovery: 0 in A, B and C against grp, int2, p23int and p22int.
- A/C census: 383 common units, 16,740 unit-dates, **0 value disagreements**; A only 14, C only 33
  (grp 19, 32).

## 4. Rechecks (final runs, `controls-final/rechecks/`, `controls-final/permute/`)

| Check | A (= B), consensus and plain | C, consensus and plain |
| --- | --- | --- |
| conservation | **0 unaccounted** (applied 290, held 49; plain 283, 56) | – |
| pre-commencement | 275 changes, 4 resurrections, **0 violations** | 277, 4, **0** |
| held force | 10 held events, 1,765 unit-dates, **0 violations** | 2, 43, **0** |
| commencement boundary (41 boundary dates, against p22int-noconsensus) | **0 violations** (exit 1 by design: 1,659 lifecycle and 7,207 wording changed unit-dates, as grp) | **0 violations** (3,092 and 8,091) |
| silent-omission substitute | **437 present, 8 superseded, 0 absent** | no items |
| permutation (seeds 1–8, plain) | **0 in every seed** | **0 in every seed** |

## 5. Fault matrix, mode C (final, `faults/C-final.json`)

Inputs isol-C-plain (correction 10, points), the `intro` fault through the driver's hold on its recorded
evidence (act removed from the faulted part's formula unit).

| Grouping | Parts eligible at baseline | Faulted part held / expected | Siblings eligible (expected) | Siblings held (expected) | Mismatches |
| --- | ---: | ---: | ---: | ---: | ---: |
| isol (as run) | 164/192 | 642/642 | 16,375 | 172 | **0** |
| grp (alternative) | 158/192 | 621/621 | 16,338 | 163 | **0** |
| atomic section | 112/192 | 437/437 | 3,238 | 8,895 | **0** |

- `intro`: in every injection the driver holds exactly the parts of the faulted formula unit (one part in
  173, two in 12, three in 3, four in 4) and **never regroups** (0 of 192); independent siblings stay
  eligible. The receipt's finding (§ 3.3: C9 joined the whole section in 173 of 192) no longer holds.
- 20 injections not applicable (a repeal has no payload or replacement).

## 6. Checks

| Check (macOS arm64, Apple clang 17) | Result |
| --- | --- |
| `make -j8 check` at 54b7e45 | **pass** (`grp_mutants` 23/23, `mt_ledger_records`, `mt_p23_isol` self-tests) |
| `make lint` | **pass** |

Not run: formal jobs (no C file of any formal area changed), sanitizers (no C changed), Linux GCC and
Windows (CI only). Open: ledger v3.3 point attribution (§ 1.3). The A/B fault matrix was not rerun at point
scope; the receipt's § 3.2 row "isol grouping" (0 mismatches) used the section-scope regrouping, which
differs from the final one by § 71's and § 100's joins (both outside the 13 points-apart provisions the
matrix covers), and joins § 40 c) alike.
