# A2b self-reference audit, 2026-12-15

Review decision 1: retain the conservative self-target refusal, and establish
by an independent stratified audit of at least 200 of the records A2 accepted
and A2b refuses how they divide between:
- lifecycle events;
- genuine internal operations;
- erroneous target resolution.

The audit is independent of the fresh reserve. None of its instruments is in
the reserve, and the reserve stays unopened.

## Design

**Population.** The final A2b corpus differential (`baeb7ce`, all 42,238
instruments). Records A2 accepted and A2b refuses:
- 4,536 refused for `target_self`;
- 10,401 for other reasons.

**Samples** (seed 20261216; data in the scratchpad, not in Git):
- **200 self-targets**, stratified by operation, instrument type (act or
  decree) and year band (2009–12, 2013–18, 2019–26). Allocation is
  proportional, at least 2 per stratum.
- **100 others**, stratified by refusal reason and operation.

**Readers.** Three independent agents, 100 records each, shuffled across the
two samples. Each read the record and the gazette text from 400 bytes before
its carrier. They saw no parser rule and no prediction beyond the record
itself. Categories:
- `LIFECYCLE`;
- `INTERNAL_REPEAL`;
- `INTERNAL_MODIFICATION`;
- `ERRONEOUS_SELF` (another act targeted, the amending instrument's key
  attached);
- `OTHER_MISSED` (another act's amendment whose target or text was not
  read);
- `OTHER`.

Each verdict carries a confidence.

## Results, weighted to the population by stratum

**Self-targets** (200 read; population 4,536):

| Category | Read | Weighted share | High / low confidence |
| --- | ---: | ---: | --- |
| erroneous self-reference | 167 | **0.836** | 96 / 71 |
| internal repeal | 18 | 0.089 | 13 / 5 |
| internal modification | 14 | 0.070 | 9 / 5 |
| lifecycle event | 0 | 0 | |
| other | 1 | 0.005 | |

**Other refusals** (100 read; population 10,401):

| Category | Read | Weighted share |
| --- | ---: | ---: |
| another act's amendment, target or text not read | 90 | **0.899** |
| other (correct refusals of non-instructions, court decisions) | 8 | 0.083 |
| erroneous self-reference | 1 | 0.008 |
| lifecycle event | 1 | 0.010 |

**What this says about A2.** About 84% of A2's accepted self-targets were
wrong: the instruction amended another act, cited by a short name ("R4.",
"Tbj.", "Nsztv.") or in an outer provision's opening words, and A2 put the
amending instrument's key on it. About 90% of A2's accepted targetless or
textless records were real amendments of another act whose target or text A2
never read. **A2b's refusals of both are correct.** The low-confidence
verdicts are mostly list items whose naming opener fell outside the excerpt.

## What changed from it (development, on this audit)

| Decision | Implemented |
| --- | --- |
| own sunset: an explicit lifecycle event | "Ez a rendelet … hatályát veszti" with no unit after it becomes an `am_event` (`{"event": …}` in the dump), not an edit |
| an identified internal provision: recognised, unsupported | `self_ref = internal` when the instrument names itself ("e rendelet 5. §-a"), or for a bare unit with no other act designated: `unsupported_target` |
| erroneous resolution: reject | `self_ref = unbound` when another act is designated but not bound (a short name before a number, Roman numeral or list label; an act's designation word): `refused` |
| the act is often in an outer provision's opening words | recognition looks for the act in every provision ancestor's opening words (never a heading), and reads declarations in brackets ("[a továbbiakban: 37/2011. (III. 22.) Korm. r.]") and without the article. Only the act is taken from an ancestor; targets stay the carrier's own citations |

The same 200 self-targets, re-parsed by the final A2b, against the auditors'
categories:

| Audit | A2b now: target resolved, accepted | internal (unsupported) | unbound (refused) | other refusal |
| --- | ---: | ---: | ---: | ---: |
| erroneous self-reference (167) | **76** | 39 | 50 | 2 |
| internal repeal (18) | | 16 | 1 | 1 |
| internal modification (14) | | 13 | 1 | |
| other (1) | | 1 | | |

**The 76 newly resolved targets are new acceptances, so each was checked.**
- **Instrument:** every one is cited in its section's text before the carrier
  (number and year, or a short name whose declaration cites it); **76 of 76**.
- **Unit:** of the 56 where the auditor named one, 55 agree, or agree on
  reading, as another unit of the same list. One (147) is uncertain because
  of an odd segmentation.

The rest are refused or unsupported, so no incorrect result is accepted.
- **Internal operations:** 29 of 32 are classed internal; 3 are refused.
- **Erroneous self-references:** 39 of 167 are classed internal. They are
  still not accepted, but the category is wrong. The designator is beyond
  the carrier and its provision ancestors (in a sibling paragraph or a
  heading).

These agreement figures are development figures: the rules were adjusted on
this audit. The fresh reserve labels self-provisions with the same
categories, so the policy is measured there blind.

## Limits

- The audit reads 400 bytes before the carrier. A third of the erroneous
  self-references were judged with low confidence for that reason.
- The resolution rule takes the act from a provision ancestor's opening
  words only. It never takes it from a heading, which names its subject,
  not the instruction's act.
