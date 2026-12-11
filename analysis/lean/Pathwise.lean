/-
Pathwise and weighted-Bonferroni consequences of the tie-tolerant rank lemma.

This is the second scratch module for the AI-detector manuscript review.
-/
import Mathlib
import Rank

set_option linter.unusedSectionVars false
set_option linter.unnecessarySimpa false

open MeasureTheory
open scoped ENNReal

namespace SteinGate.AIDetector

variable {n : ℕ} [NeZero n]
variable {Ω : Type*} [MeasurableSpace Ω]

omit [MeasurableSpace Ω] in
/-- The manuscript's path p-value at a threshold `x`, written as a real
number in `[0,1]`: `rankAt v x / n`.

On the theorem's domain `x ≤ v 0` this is exactly
`(1 + #{calibration scores ≥ x}) / n`: the threshold is below the test score,
so `rankAt` counts the test coordinate plus the calibration coordinates.  For
`x > v 0` the test coordinate is not counted, so `pathP` is *not* the
manuscript's p-value there; the path theorem only uses `x ≤ v 0`. -/
noncomputable def pathP (v : Fin n → ℝ) (x : ℝ) : ℝ :=
  (rankAt v x : ℝ) / n

/-- `pathP` is antitone in the threshold. -/
lemma pathP_antitone (v : Fin n → ℝ) :
    ∀ ⦃x y : ℝ⦄, x ≤ y → pathP v y ≤ pathP v x := by
  intro x y hxy
  unfold pathP
  have h : rankAt v y ≤ rankAt v x := rankAt_le_rankAt_of_le hxy
  have h' : (rankAt v y : ℝ) ≤ (rankAt v x : ℝ) := Nat.cast_le.mpr h
  gcongr

/-- Pointwise prefix containment: if every partial maximum is below the
terminal complete-path statistic, an alert at any prefix forces an alert at
the terminal value. -/
lemma prefix_alert_imp_terminal_alert {ι : Type*}
    {p : ℝ → ℝ} (hp : ∀ ⦃x y : ℝ⦄, x ≤ y → p y ≤ p x)
    {C : Ω → ℝ} {M : ι → Ω → ℝ} (hM : ∀ t ω, M t ω ≤ C ω)
    {α : ℝ} :
    {ω | ∃ t : ι, p (M t ω) ≤ α} ⊆ {ω | p (C ω) ≤ α} := by
  rintro ω ⟨t, ht⟩
  exact le_trans (hp (hM t ω)) ht

/-- Measurability of the path p-value at a measurable random threshold. -/
lemma measurable_pathP (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i))
    (M : Ω → ℝ) (hM : Measurable M) :
    Measurable (fun ω => pathP (fun j => V j ω) (M ω)) := by
  classical
  have h : (fun ω => pathP (fun j => V j ω) (M ω))
      = fun ω => (∑ j : Fin n, if M ω ≤ V j ω then (1 : ℝ) else 0) / n := by
    funext ω
    rw [pathP, rankAt, Finset.card_eq_sum_ones, Finset.sum_filter]
    simp [ge_iff_le]
  rw [h]
  have hsum : Measurable
      (fun ω => ∑ j : Fin n, if M ω ≤ V j ω then (1 : ℝ) else 0) :=
    Finset.measurable_sum (Finset.univ : Finset (Fin n))
      (fun j _ =>
        Measurable.ite (measurableSet_le hM (hV j)) measurable_const measurable_const)
  exact Measurable.div_const hsum n

/-- The alert event of a finite path is measurable when every threshold is
measurable.  This is what makes the bound in `pathwise_rank_superuniform` a
statement about a probability rather than an outer measure. -/
lemma measurableSet_pathAlert {ι : Type*} [Fintype ι]
    (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i))
    (M : ι → Ω → ℝ) (hM : ∀ t, Measurable (M t)) (α : ℝ) :
    MeasurableSet {ω | ∃ t : ι, pathP (fun j => V j ω) (M t ω) ≤ α} := by
  classical
  have h : {ω | ∃ t : ι, pathP (fun j => V j ω) (M t ω) ≤ α}
      = ⋃ t : ι, {ω | pathP (fun j => V j ω) (M t ω) ≤ α} := by
    ext ω
    simp
  rw [h]
  exact MeasurableSet.iUnion (fun t =>
    measurableSet_le (measurable_pathP V hV (M t) (hM t)) measurable_const)

/-- **Complete-path conformal stopping.**  The terminal statistic is
exchangeable with the calibration statistics, and every partial maximum is
pointwise below the terminal statistic.  Then the probability that any
prefix crosses `α` is at most `α`, with no independence assumptions on the
path and no tie-free assumption on the scores.

The index set is finite and every threshold is measurable, so the alert event
is measurable and the conclusion is a probability bound.  The paper's
inspection path is finite, which is the intended instance.  For an arbitrary
(possibly uncountable) index set and non-measurable thresholds, see
`pathwise_rank_superuniform_outer`. -/
theorem pathwise_rank_superuniform
    (P : Measure Ω) [IsProbabilityMeasure P]
    (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i))
    (h_exch : Exchangeable P V)
    {ι : Type*} [Fintype ι]
    (M : ι → Ω → ℝ) (hM : ∀ t ω, M t ω ≤ V 0 ω)
    (hM_meas : ∀ t, Measurable (M t))
    (α : ℝ) (hα : 0 ≤ α) :
    P {ω | ∃ t : ι, pathP (fun j => V j ω) (M t ω) ≤ α}
      ≤ ENNReal.ofReal α := by
  have _hmeas : MeasurableSet
      {ω | ∃ t : ι, pathP (fun j => V j ω) (M t ω) ≤ α} :=
    measurableSet_pathAlert V hV M hM_meas α
  have hsub : {ω | ∃ t : ι, pathP (fun j => V j ω) (M t ω) ≤ α}
      ⊆ {ω | (upperRank (fun j => V j ω) 0 : ℝ) / n ≤ α} := by
    rintro ω ⟨t, ht⟩
    have hmono : pathP (fun j => V j ω) (V 0 ω)
        ≤ pathP (fun j => V j ω) (M t ω) :=
      pathP_antitone (fun j => V j ω) (hM t ω)
    have hterm : (upperRank (fun j => V j ω) 0 : ℝ) / n ≤ α := by
      calc
        (upperRank (fun j => V j ω) 0 : ℝ) / n
            = pathP (fun j => V j ω) (V 0 ω) := by
                simp [pathP, upperRank_eq_rankAt]
        _ ≤ pathP (fun j => V j ω) (M t ω) := hmono
        _ ≤ α := ht
    exact hterm
  exact le_trans (measure_mono hsub) (rank_superuniform P V hV h_exch α hα)

/-- **Outer-measure form.**  For an arbitrary index set and arbitrary (possibly
non-measurable) thresholds, the pointwise containment still bounds the outer
measure of the alert event.  `Lean`'s `Measure` is a total set function, so
`P s` for a non-measurable `s` is the outer measure.  If the alert event is
measurable, this is the usual probability bound; the finite measurable case is
`pathwise_rank_superuniform`. -/
theorem pathwise_rank_superuniform_outer
    (P : Measure Ω) [IsProbabilityMeasure P]
    (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i))
    (h_exch : Exchangeable P V)
    {ι : Type*}
    (M : ι → Ω → ℝ) (hM : ∀ t ω, M t ω ≤ V 0 ω)
    (α : ℝ) (hα : 0 ≤ α) :
    P {ω | ∃ t : ι, pathP (fun j => V j ω) (M t ω) ≤ α}
      ≤ ENNReal.ofReal α := by
  have hsub : {ω | ∃ t : ι, pathP (fun j => V j ω) (M t ω) ≤ α}
      ⊆ {ω | (upperRank (fun j => V j ω) 0 : ℝ) / n ≤ α} := by
    rintro ω ⟨t, ht⟩
    have hmono : pathP (fun j => V j ω) (V 0 ω)
        ≤ pathP (fun j => V j ω) (M t ω) :=
      pathP_antitone (fun j => V j ω) (hM t ω)
    have hterm : (upperRank (fun j => V j ω) 0 : ℝ) / n ≤ α := by
      calc
        (upperRank (fun j => V j ω) 0 : ℝ) / n
            = pathP (fun j => V j ω) (V 0 ω) := by
                simp [pathP, upperRank_eq_rankAt]
        _ ≤ pathP (fun j => V j ω) (M t ω) := hmono
        _ ≤ α := ht
    exact hterm
  exact le_trans (measure_mono hsub) (rank_superuniform P V hV h_exch α hα)

/-- The running maximum of a finite score path through index `t`, the
manuscript's `M_{pi,t}`. -/
noncomputable def runningMax {Ω : Type*} {T : ℕ} (g : Fin T → Ω → ℝ)
    (t : Fin T) (ω : Ω) : ℝ := by
  classical
  exact Finset.sup' (Finset.univ.filter (fun s : Fin T => s ≤ t))
    ⟨t, by simp⟩ (fun s => g s ω)

/-- **Construction B with the manuscript's running maximum.**  If the terminal
score dominates every path score pointwise, the running-max path p-value
controls the any-prefix alert probability at level `α`. -/
theorem pathwise_runningMax_superuniform
    {T : ℕ} [NeZero T]
    (P : Measure Ω) [IsProbabilityMeasure P]
    (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i))
    (h_exch : Exchangeable P V)
    (g : Fin T → Ω → ℝ) (hg : ∀ t, Measurable (g t))
    (hterm : ∀ t ω, g t ω ≤ V 0 ω)
    (α : ℝ) (hα : 0 ≤ α) :
    P {ω | ∃ t : Fin T, pathP (fun j => V j ω) (runningMax g t ω) ≤ α}
      ≤ ENNReal.ofReal α := by
  classical
  refine pathwise_rank_superuniform P V hV h_exch
    (fun t ω => runningMax g t ω) ?_ ?_ α hα
  · intro t ω
    exact Finset.sup'_le ⟨t, by simp⟩ (fun s => g s ω) (fun s _ => hterm s ω)
  · intro t
    convert! Finset.measurable_sup'
      (s := Finset.univ.filter (fun s : Fin T => s ≤ t))
      ⟨t, by simp⟩ (f := fun s (ω : Ω) => g s ω) (fun s _ => hg s) using 1
    ext ω
    exact (Finset.sup'_apply
      (s := Finset.univ.filter (fun s : Fin T => s ≤ t))
      (H := ⟨t, by simp⟩) (f := fun s (ω : Ω) => g s ω) ω).symm

/-- **Weighted finite union bound.**  If each action-level event has
probability at most `α w_a` and the nonnegative weights sum to at most one,
then the probability of any action-level alert is at most `α`.  No
independence between actions is used. -/
theorem union_bound_weighted
    {A : Type*} [Fintype A] [DecidableEq A]
    (P : Measure Ω) [IsProbabilityMeasure P]
    (E : A → Set Ω)
    (α : ℝ) (hα : 0 ≤ α)
    (w : A → ℝ) (hw : ∀ a, 0 ≤ w a) (hsum : ∑ a, w a ≤ 1)
    (h : ∀ a, P (E a) ≤ ENNReal.ofReal (α * w a)) :
    P (⋃ a, E a) ≤ ENNReal.ofReal α := by
  have hUnion : P (⋃ a, E a) ≤ ∑ a, P (E a) := by
    calc
      P (⋃ a, E a) ≤ ∑' a, P (E a) := measure_iUnion_le _
      _ = ∑ a, P (E a) := tsum_fintype _
  have hSum : (∑ a, P (E a)) ≤ ENNReal.ofReal α := by
    calc
      (∑ a, P (E a)) ≤ ∑ a, ENNReal.ofReal (α * w a) :=
        Finset.sum_le_sum (fun a _ => h a)
      _ = ENNReal.ofReal (∑ a, α * w a) := by
        have hnn : ∀ a ∈ (Finset.univ : Finset A), 0 ≤ α * w a := by
          intro a _
          exact mul_nonneg hα (hw a)
        rw [← ENNReal.ofReal_sum_of_nonneg hnn]
      _ = ENNReal.ofReal (α * ∑ a, w a) := by
        congr 1
        rw [Finset.mul_sum]
      _ ≤ ENNReal.ofReal α := by
        apply ENNReal.ofReal_le_ofReal
        calc
          α * ∑ a, w a ≤ α * 1 := by
            exact mul_le_mul_of_nonneg_left hsum hα
          _ = α := by ring
  exact le_trans hUnion hSum

/-- **Construction A.**  Weighted Bonferroni control over a finite registered
family of conformal action ranks.  The actions may share the same
calibration sample and may be arbitrarily dependent; only the per-action
exchangeability of the score vector is used.

The family and the weights are fixed (non-random) arguments; the executed
subset may be data-dependent, which is why the theorem bounds the union over
the whole registered family. -/
theorem constructionA_superuniform
    {A : Type*} [Fintype A] [DecidableEq A]
    (P : Measure Ω) [IsProbabilityMeasure P]
    (V : A → Fin n → Ω → ℝ) (hV : ∀ a i, Measurable (V a i))
    (h_exch : ∀ a, Exchangeable P (V a))
    (α : ℝ) (hα : 0 ≤ α)
    (w : A → ℝ) (hw : ∀ a, 0 ≤ w a) (hsum : ∑ a, w a ≤ 1) :
    P (⋃ a, {ω | (upperRank (fun j => V a j ω) 0 : ℝ) / n ≤ α * w a})
      ≤ ENNReal.ofReal α := by
  refine union_bound_weighted (P := P)
    (E := fun a => {ω | (upperRank (fun j => V a j ω) 0 : ℝ) / n ≤ α * w a})
    (α := α) (w := w) hα hw hsum ?_
  intro a
  exact rank_superuniform P (V a) (hV a) (h_exch a) (α * w a)
    (mul_nonneg hα (hw a))

/-- **Construction A with data-dependent execution.**  The executed subset may
be chosen from the observed scores; the union bound covers whichever registered
actions ran.  This is the formal counterpart of the prototype's early-exit
`screen_a`: no fixed execution order is required. -/
theorem constructionA_executed_superuniform
    {A : Type*} [Fintype A] [DecidableEq A]
    (P : Measure Ω) [IsProbabilityMeasure P]
    (V : A → Fin n → Ω → ℝ) (hV : ∀ a i, Measurable (V a i))
    (h_exch : ∀ a, Exchangeable P (V a))
    (α : ℝ) (hα : 0 ≤ α)
    (w : A → ℝ) (hw : ∀ a, 0 ≤ w a) (hsum : ∑ a, w a ≤ 1)
    (exec : Ω → Finset A) :
    P {ω | ∃ a ∈ exec ω, (upperRank (fun j => V a j ω) 0 : ℝ) / n ≤ α * w a}
      ≤ ENNReal.ofReal α := by
  have hsub :
      {ω | ∃ a ∈ exec ω, (upperRank (fun j => V a j ω) 0 : ℝ) / n ≤ α * w a}
        ⊆ ⋃ a, {ω | (upperRank (fun j => V a j ω) 0 : ℝ) / n ≤ α * w a} := by
    intro ω h
    rcases h with ⟨a, _ha, hle⟩
    exact Set.mem_iUnion.mpr ⟨a, hle⟩
  exact le_trans (measure_mono hsub)
    (constructionA_superuniform P V hV h_exch α hα w hw hsum)

end SteinGate.AIDetector
