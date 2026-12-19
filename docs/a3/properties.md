# A3: four properties of a reconstruction

Experimental A3 work reports four properties separately. They are independent: a run can have
any one without the others, and no measure of one stands in for another.

| Property | Definition | Checked by (without truth) | Not established without truth |
| --- | --- | --- | --- |
| **Conservation** | Nothing discovered disappears silently: every record and every recognised instruction that could affect the act reaches exactly one accounted fate (applied, held with typed uncertainty, guarded, superseded, inert by an independent classification, or irrelevant with a stated reason). | `tools/a3_conservation.py check` (exit 0, `unaccounted` 0) | – |
| **Completeness** | Everything relevant was discovered: every amending instruction of the corpus that acts on the act is recognised and covered by a record, or held by the completeness guard. | the guard's census (`tools/a3_structural.py census`, `mt_reconstruct_auto.py --guard`), the independent recognition scan (`a3_conservation.py scan`) | instructions in forms neither the census nor the scan reads; the four missing gazette issues |
| **Correctness** | Each discovered operation was interpreted correctly: its type, target, payload and time are the ones the instrument states. | internal consistency only: the verifier's checks, Phase 0b's destructive-subject rule, an instruction inventory's four components, independent extractors compared, the engine's refusals | whether a bound unit, text or date is the true one (the scored evaluation measures it) |
| **Sound reconstruction** | Every determined historical state is justified by sufficient evidence: a unit-date the engine reports determined (in each dimension: existence, wording, entry into force) holds in every completion of the uncertainty the run carries. | the Lean model (`formal/lifecycle`: `uncertainty_sound`, `typed_sound`, `dims_sound`, …), its correspondence tables exported from the C, the C mutants | soundness is relative to the inputs: an incorrect certain operation yields a determined but wrong state |

Corpus completeness and local determination stay separate: a unit can be determined from the
records available while the corpus misses an instrument.
