# A3 Phase 2.3: proposal (read-only; nothing implemented)

Input: the final Phase 2.2 report ([mt-p22-report.md](mt-p22-report.md)) and its blocker
breakdown (`eval/a3/p22/blockers-final/`). All figures are mode A (automatic) at 2026-12-31 over the
510 changed provisions unless stated; recoverable counts are static ceilings, not forecasts, and
overlapping causes must not be added.

## 1. Where the remaining determination is

| Root-cause set (traced) | A units | C units |
| --- | ---: | ---: |
| Non-Mth. inventory holds only | 39 | 0 |
| Mth. holds only | 35 | 0 |
| Structural refusals only | 30 | 57 |
| Ownership only | 28 | 46 |
| Mth. + non-Mth. inventory (± ownership) | 18 | 0 |
| Mth. + ownership | 6 | 0 |
| Ownership + structural | 3 | 8 |
| Commencement-identity + non-Mth. inventory (± payload, application) | 36 | 0 |
| Payload (C), alone or with structural/ownership | 2 | 89 |
| Other (application, same-date, source) | 5 | 2 |
| **Total undetermined** | **202** | **202** |

Union of the four candidate causes below: **159 units in A** (static ceiling 91.6%) and 111 in C
(82.3%); C's remaining loss is payload text.

## 2. Priorities

### P1. Structural refusals (A +26/+30, C +37/+57)

Label and compound refusals in the splitter and addressing (the breakdown's `structural` class;
a per-refusal inventory is the first step, before any rule is proposed). **General:** the same refusals occur in
every amended act; fixes belong to the splitter/addressing layer, with Lean-first changes to the
structure model and the exhaustive structural census as the control. Risk: a structural decision
that is wrong is silent everywhere downstream, so every new rule needs independent evidence (the
heading/operative-expression principle) and must widen uncertainty when it cannot decide.

### P2. Holds from other amending Acts (A +25/+39)

Generalise the Mth. inventory to every amending act citing the Mt.: classify each provision
(wording amendment, transitional applicability, reference, commencement, repeal, unclassified)
with four-component evidence. **General:** this is the instrument-level inventory every act needs.
Must be qualified jointly with structural repeal extraction and the completeness guard: the Mth.
inventory alone produced an unsafe recovery (§ 227 (1) b)), so coverage gains are admitted only
in configurations that include the destructive-operation sources.

### P3. Remaining Mth. holds (A +17/+35)

Mostly the seven payload-repair changes and 85. § (10). **Mt.-specific;** the payload-repair
mechanism (quotation boundaries in the gazette view) is the general part. Lower priority because
most of its value overlaps P2.

### P4. Ownership disputes (A +23/+28, C +26/+46)

Consensus recovers only downstream units; the disputed units need a narrowing constraint, and
calibrated typography failed. Two options need their own pre-registration: a one-sided typography
rule on fresh calibration data, and an engine input fixing owners inside re-enacted text (most of
C's loss). **General** (closing words occur in every act), but the evidence question is open.

### Cross-cutting (not a coverage priority)

- **Set of admissible effects** for uncertain operations (bounded effect sets S_i; p stays
  determined w.r.t. instruction i when p ∉ S_i, with propagation through dependent operations;
  whole-act fallback when no sound bound exists). Replaces the coarse container rule and the
  whole-act partial-extraction policy; the 23 partial instructions and the container cases are
  its regression material. Lean first.
- **Evidence-aware omission scorer**, separately versioned, recognising inventory and
  supplementary evidence; run with the registered scorer on every frozen output (Phase 2, 2.1,
  2.2) for comparability.
- **Missing corpus issues:** no marginal recovery in this evaluation; not prioritised.

## 3. Proposed order and gates

1. Register the held-out audit design (report § 8.2) before further development touches new
   provisions.
2. P1 structural refusals, then P2 inventory generalisation (with structural repeals and the guard
   as mandatory companions), each on its own branch with the Phase 2.2 controls: Lean first,
   mutants, conservation pass, exhaustive pre-commencement / held-force / silent recheck, no
   unsafe recovery against Phase 2.2 final.
3. Admissible-effects semantics as the next architectural milestone.
4. P3 and P4 only after review of P1/P2 results.

Nothing here is authorised; implementation waits for review of the Phase 2.2 report.
