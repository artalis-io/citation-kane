import StructureData
set_option maxHeartbeats 0
namespace CikStructure

/-!
# The label sequence and payload line evidence (A3 Phase 2.3, docs/a3/mt-p23-struct.md)

The reference semantics of two rules of the structural splitter (src/apply/split.c) and the
engine's payload reading (src/apply/apply.c), written before the C:

* **the label-sequence gap**: a list of lettered points read at line starts may skip q or w
  (p → r, v → x), the drafting convention the corpus's gazette views evidence (a "p)" line is
  followed by "r)" in 21 of 992 lists, 2.1%, and "v)" by "x)" in 12 of 227, 5.3%; for every
  other letter at most 0.7%); never in single-line text, never any other letter;
* **payload line evidence**: a payload's gazette line starts are candidate evidence of where
  its units start. The line reading is used only where the flat one is refused; readings that
  disagree are refused (`boundary`), never one chosen.

Proved for every input, with at most `propext` and `Quot.sound`:
* `no_gap_single_line`: without line evidence the relation is the one before (`base`);
* `gap_monotone`: line evidence never removes a successor;
* `gap_only_qw`: a successor admitted only with line evidence is p → r or v → x after a common
  prefix; `seqGap_skips`: each skips exactly one letter, q or w;
* `combine_*`: the line reading is used only when the flat one is refused and it reads
  (`combine_lines_only`), never over a flat reading (`combine_no_override`); readings that
  disagree are refused (`combine_disagree`); with no line evidence, or both refused, nothing
  changes (`combine_flat_unchanged`, `combine_both_refused`); agreeing readings are the flat one.

By `decide`, no axioms: `succ_increasing` (every successor on the vocabulary rises in the
Hungarian alphabetical order, so a list's labels never repeat and a reading is unique),
`witness_gap`, and the correspondence tables exported from the C: `succTable0`-`succTable7` (every pair of
the vocabulary, with and without line evidence), `combTable` (all 16 inputs), `splitTable` and
`pbTable` (line starts given to the splitter and to the payload boundaries).

Configuration (docs/a3/mt-p23-cfg.md): line evidence requires the date context
(`cfg_lines_need_date`, `cfg_refuses_iff`, `cfg_without_lines`, `read_lines_only_with_date`,
`read_refused_whole`, `read_valid_unchanged`); by `decide`, `cfgTable` (`cik_ap_config_check` on
all four inputs) and `probeTable` (the build's date-context probe).
-/

theorem no_gap_single_line (a b : Lab) (k : Nat) : succ a b k false = base a b k := by
  simp [succ]

theorem gap_monotone (a b : Lab) (k : Nat) (h : succ a b k false = true) : succ a b k true = true := by
  simp [succ] at h ⊢; exact Or.inl h

theorem gap_only_qw (a b : Lab) (k : Nat) (h : succ a b k true = true) (hb : base a b k = false) :
    a.take k = b.take k ∧ seqGap (a.drop k) (b.drop k) = true := by
  simp only [succ, hb, Bool.false_or, Bool.true_and] at h
  unfold gapRel at h
  cases a with
  | nil => simp at h
  | cons c cs =>
    simp only [Bool.and_eq_true, beq_iff_eq] at h
    exact ⟨h.1.2, h.2⟩

theorem seqGap_skips (x y : Lab) (h : seqGap x y = true) :
    (x = [112] ∧ y = [114]) ∨ (x = [118] ∧ y = [120]) := by
  unfold seqGap at h
  simp only [Bool.or_eq_true, Bool.and_eq_true, beq_iff_eq] at h
  exact h

/-- p, q, r and v, w, x are consecutive bytes: the gap skips exactly q (113) or w (119). -/
theorem gap_letter : (112 + 1 = 113 ∧ 112 + 2 = 114) ∧ (118 + 1 = 119 ∧ 118 + 2 = 120) := by decide

theorem combine_flat_unchanged (f l s : Bool) : combine false f l s = .flat := by
  simp [combine]

theorem combine_lines_only (h f l s : Bool) (hc : combine h f l s = .lines) :
    h = true ∧ f = false ∧ l = true := by
  cases h <;> cases f <;> cases l <;> cases s <;> simp_all [combine]

theorem combine_no_override (h l s : Bool) : combine h true l s ≠ .lines := by
  cases h <;> cases l <;> cases s <;> simp [combine]

theorem combine_disagree (l s : Bool) (hd : l = false ∨ s = false) : combine true true l s = .refuse := by
  cases l <;> cases s <;> simp_all [combine]

theorem combine_agree : combine true true true true = .flat := by decide

theorem combine_both_refused (s : Bool) : combine true false false s = .flat := by
  cases s <;> simp [combine]

/-- The vocabulary of the `succ` rows (letters, digraphs). -/
def letters : List Lab := alphabet

/-- On the letters and digraphs, every successor (with line evidence, so with the gap) rises in
the alphabetical order: a list read by the relation never repeats a label. -/
theorem succ_increasing :
    letters.all (fun a => letters.all (fun b => !succ a b 0 true || decide (rank a < rank b))) = true := by
  decide

/-- Non-vacuity: the TV/2018/116 § 11 list (p) r) s)) reads with line evidence and not on one
line; q) still follows p); no other letter may be skipped (o → q, q → s, u → w); a digraph's
own successors are unchanged; a subpoint of p) skips q only after its prefix. -/
theorem witness_gap :
    succ [112] [114] 0 true = true ∧ succ [112] [114] 0 false = false ∧
    succ [114] [115] 0 true = true ∧ succ [112] [113] 0 true = true ∧
    succ [111] [113] 0 true = false ∧ succ [113] [115] 0 true = false ∧
    succ [117] [119] 0 true = false ∧ succ [118] [120] 0 true = true ∧
    succ [99] [99, 115] 0 true = true ∧ succ [99] [101] 0 true = false ∧
    succ [112, 112] [112, 114] 1 true = true ∧ succ [112, 112] [112, 114] 0 true = false ∧
    succ [49, 53] [49, 55] 0 true = false := by
  decide

set_option maxRecDepth 100000 in
theorem succTable0 : succRows0.all checkSuccRow = true := by decide
set_option maxRecDepth 100000 in
theorem succTable1 : succRows1.all checkSuccRow = true := by decide
set_option maxRecDepth 100000 in
theorem succTable2 : succRows2.all checkSuccRow = true := by decide
set_option maxRecDepth 100000 in
theorem succTable3 : succRows3.all checkSuccRow = true := by decide
set_option maxRecDepth 100000 in
theorem succTable4 : succRows4.all checkSuccRow = true := by decide
set_option maxRecDepth 100000 in
theorem succTable5 : succRows5.all checkSuccRow = true := by decide
set_option maxRecDepth 100000 in
theorem succTable6 : succRows6.all checkSuccRow = true := by decide
set_option maxRecDepth 100000 in
theorem succTable7 : succRows7.all checkSuccRow = true := by decide

theorem combTable : combRows.all checkCombRow = true := by decide

theorem splitTable : splitRows.all checkSplitRow = true := by decide

theorem pbTable : pbRows.all checkSplitRow = true := by decide

/-- **A label candidate preceded by a month name on its line is never a label** (an ordinal
day: "július 1. napján", "november 1. és"). -/
theorem date_never_label (w : Lab) (h : isMonth w = true) : labelAllowed w false = false := by
  simp [labelAllowed, dateCtx, h]

/-- At a line start after a month the split abstains (refused, never a guess). -/
theorem date_line_abstains (w : Lab) (h : isMonth w = true) : dateCtx w true = .ambiguous := by
  simp [dateCtx, h]

/-- Without a month name before it nothing changes. -/
theorem date_other_unchanged (w : Lab) (l : Bool) (h : isMonth w = false) : labelAllowed w l = true := by
  simp [labelAllowed, dateCtx, h]

theorem dateTable : dateRows.all checkDateRow = true := by decide

theorem dateSplitTable : dateSplitRows.all checkDateSplitRow = true := by decide

/-! ### Configuration (docs/a3/mt-p23-cfg.md): line evidence requires the date context -/

/-- **An accepted configuration with line evidence has the date context.** -/
theorem cfg_lines_need_date (l d : Bool) (h : cfgCheck l d = .ok) (hl : l = true) : d = true := by
  subst hl; cases d <;> simp_all [cfgCheck]

/-- The configuration is refused exactly for line evidence without the date context. -/
theorem cfg_refuses_iff (l d : Bool) : cfgCheck l d = .linesWithoutDate ↔ (l = true ∧ d = false) := by
  cases l <;> cases d <;> simp [cfgCheck]

/-- Without line evidence the date context is free (the p22 engine and the date-off scratch
builds stay admissible). -/
theorem cfg_without_lines (d : Bool) : cfgCheck false d = .ok := by
  simp [cfgCheck]

/-- The line reading is used only under the date context. -/
theorem read_lines_only_with_date (l d f lo s : Bool) (h : readCfg l d f lo s = some .lines) : d = true := by
  cases l <;> cases d <;> cases f <;> cases lo <;> cases s <;> simp_all [readCfg, cfgCheck, combine]

/-- A refused configuration reads nothing: no payload is refused or applied one at a time. -/
theorem read_refused_whole (f lo s : Bool) : readCfg true false f lo s = none := by
  simp [readCfg, cfgCheck]

/-- Under a valid configuration the reading is `combine`'s, unchanged. -/
theorem read_valid_unchanged (l d f lo s : Bool) (h : cfgCheck l d = .ok) :
    readCfg l d f lo s = some (combine l f lo s) := by
  simp [readCfg, h]

/-- The rule on all four inputs, exported from `cik_ap_config_check`. -/
theorem cfgTable : cfgRows.all checkCfgRow = true := by decide

/-- This build's probe finds the date context (`cik_ap_date_context_effective`; its paragraph is
`dateSplitRows`' first case). -/
theorem probeTable : probeRows = ["1"] := by decide

end CikStructure
