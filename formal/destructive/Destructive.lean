/-
Destructive-scope conservation for the operation decision (DestructiveDefs.lean): the
production C (src/verify/opdecide.c) agrees with `decide` on every combination of facts
(`table`, `decide`). Proved for every combination:

* `contained`: a confirmed destructive operation affects no more than the source authorises
  (AffectedScope ⊆ AuthorisedScope);
* `repeal_exact`: a confirmed repeal affects exactly the authorised scope, the unit: no
  quoted payload stood in its item (a deletion of quoted words is never a repeal);
* `text_paired`: a confirmed text operation's texts are its designation's own pair;
* `insert_verb`, `reenact_verb`: the verb decides between insertion and re-enactment;
* `no_quoted_target`: no target read from quoted text is confirmed (a quoted historical
  amendment, or a footnote inside new wording, is no current operation);
* `annul_court`: only a court's annulment is confirmed;
* `stray_unread`: a stray closing mark leaves the operation unread;
* `subject_established` (A3 phase 0b): a confirmed destructive operation's targets are the
  destructive predicate's subject: no destructive operation is confirmed from a reference to a
  provision used as a criterion, a locator or a time ("A kollektív szerződés – ha … az Mt.
  276. § (2)–(3) bekezdése alapján … – hatályát veszti"); `criterion_contradicted`: such a
  reference contradicts it (unless the facts are unread for a stray mark).
Witnesses (decide): each prohibited interpretation of step 4 is contradicted, each
consistent one confirmed. A sentence read as a paragraph, or a point as a section, is
refused by the address scope check (formal/scope: `no_broadening`, `inexact_never_confirms`).
-/
import DestructiveData
set_option maxRecDepth 100000
set_option maxHeartbeats 4000000
namespace CikDestructive

theorem table : rows.all check = true := by decide
theorem coverage : rows.length = 8448 := by decide

theorem repeal_exact (f : Facts) (h : decide f = 1) (hop : f.op = 5) :
    f.payload = false ∧ authorised f = .unit := by
  unfold decide at h
  cases hp : f.payload
  · simp [authorised, hp]
  · simp [hop, hp] at h
    split at h <;> simp_all

theorem contained (f : Facts) (h : decide f = 1) (s : Scope) (ha : affected f.op = some s) :
    within s (authorised f) = true := by
  unfold affected at ha
  split at ha
  · injection ha with hs; subst hs; rfl
  · split at ha
    · rename_i h5
      injection ha with hs; subst hs
      have := repeal_exact f h (by simpa using h5)
      rw [this.2]; rfl
    · simp at ha

theorem text_paired (f : Facts) (h : decide f = 1) (hop : f.op = 1 ∨ f.op = 6) :
    f.pairing ≠ 2 ∧ f.pairing ≠ 3 := by
  unfold decide at h
  rcases hop with hop | hop <;>
  · constructor <;> intro hp <;> simp [hop, hp] at h <;> split at h <;> simp_all

theorem insert_verb (f : Facts) (h : decide f = 1) (hop : f.op = 3) :
    ¬ (f.verbInsert = false ∧ f.verbReplace = true) := by
  intro ⟨hi, hr⟩
  unfold decide at h
  simp [hop, hi, hr] at h
  split at h <;> simp_all

theorem reenact_verb (f : Facts) (h : decide f = 1) (hop : f.op = 2) :
    ¬ (f.verbReplace = false ∧ f.verbInsert = true) := by
  intro ⟨hr, hi⟩
  unfold decide at h
  simp [hop, hi, hr] at h
  split at h <;> simp_all

theorem no_quoted_target (f : Facts) (h : decide f = 1) : f.targetQuoted = false := by
  unfold decide at h
  cases ht : f.targetQuoted
  · rfl
  · cases ho : f.orphan <;> simp [ht, ho] at h <;> split at h <;> simp_all

theorem annul_court (f : Facts) (h : decide f = 1) (hop : f.op = 10) : f.court = true := by
  unfold decide at h
  cases hc : f.court
  · simp [hop, hc] at h
  · rfl

theorem stray_unread (f : Facts) (ho : f.orphan = true) (hop : ¬ (f.op = 10 ∧ f.court = false)) :
    decide f = 0 := by
  unfold decide
  have : ¬ (f.op == 10 && !f.court) = true := by
    intro h; apply hop; simp at h; exact ⟨h.1, by simpa using h.2⟩
  simp [this, ho]

theorem subject_established (f : Facts) (h : decide f = 1) (hd : destructive f.op = true) :
    f.subject = 0 := by
  unfold decide at h
  cases hs : f.subject with
  | zero => rfl
  | succ n =>
    exfalso
    simp [hd, hs] at h
    repeat' split at h
    all_goals simp_all

theorem criterion_contradicted (f : Facts) (hd : destructive f.op = true) (hs : f.subject = 1)
    (ho : f.orphan = false) (hc : ¬ (f.op = 10 ∧ f.court = false)) : decide f = 2 := by
  unfold decide
  have : ¬ (f.op == 10 && !f.court) = true := by
    intro h; apply hc; simp at h; exact ⟨h.1, by simpa using h.2⟩
  cases ht : f.targetQuoted <;> simp [this, ho, ht, hd, hs]

/-! Witnesses: the prohibited interpretations of step 4, and their consistent readings -/

def base : Facts := ⟨5, false, false, false, false, 0, false, false, 0⟩

/-- the deletion of quoted words read as the repeal of the unit (cor-290) -/
theorem witness_payload_repeal : decide { base with payload := true } = 2 := by decide
/-- … and the same as a text deletion -/
theorem witness_payload_text : decide { base with op := 6, payload := true, pairing := 1 } = 1 := by decide
/-- a quoted historical amendment, or a footnote in new wording, as a current operation -/
theorem witness_quoted_target : decide { base with targetQuoted := true } = 2 := by decide
/-- another point's texts given to a point (cor-287) -/
theorem witness_other_pair : decide { base with op := 1, pairing := 2 } = 2 := by decide
/-- a re-enactment read as an insertion (bind-130) -/
theorem witness_reenact_as_insert : decide { base with op := 3, verbReplace := true } = 2 := by decide
/-- … and read as what it is -/
theorem witness_reenact : decide { base with op := 2, verbReplace := true } = 1 := by decide
/-- an official destroying documents read as an annulment (R/2025/IM/12) -/
theorem witness_annul : decide { base with op := 10 } = 2 := by decide
theorem witness_court_annul : decide { base with op := 10, court := true } = 1 := by decide
/-- a provision cited as a criterion read as repealed (Mth. 15. § (1): "A kollektív szerződés
– ha … az Mt. 276. § (2)–(3) bekezdése alapján … – hatályát veszti") -/
theorem witness_criterion_repeal : decide { base with subject := 1 } = 2 := by decide
/-- … the same for a cancelled commencement and a text deletion -/
theorem witness_criterion_cancel : decide { base with op := 8, subject := 1 } = 2 := by decide
theorem witness_criterion_text : decide { base with op := 6, subject := 1, pairing := 1 } = 2 := by decide
/-- a target not established as the subject: unread, never confirmed -/
theorem witness_subject_unread : decide { base with subject := 2 } = 0 := by decide
/-- a non-destructive operation is not read for a subject -/
theorem witness_subject_insert : decide { base with op := 3, verbInsert := true, subject := 1 } = 1 := by decide
/-- a stray closing mark (cor-265) -/
theorem witness_stray : decide { base with op := 1, orphan := true, pairing := 1 } = 0 := by decide

end CikDestructive
