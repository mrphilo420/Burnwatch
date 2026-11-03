/-
Formalization for the AI-detector manuscript review: the paper-project copy.

Theme: tie-tolerant conformal rank calibration and pathwise false-alert
control.  This file isolates the combinatorial and measure-theoretic core.

Provenance: the sources were first compiled in the gitignored SteinGate
scratch `Project SteinGate/tmp_scratch/aidetector/`; this is the copy kept
with the paper.  The deterministic counting bound and the first-moment
argument duplicate, in self-contained form, the tie-robust tuple-rank theorem
`SteinGate.Spatial.ExchangeableTupleTieRobust.tuplePValue_size_control_of_swap_invariant`
(the latter assumes only swap invariance).  They are kept here so that the
paper's proof audit is readable without importing `SteinGate.Spatial`; the
new content relative to that library is the exact p-value identity, the
freezing lemma, and the path modules in `Pathwise.lean`.
-/
import Mathlib

set_option linter.unusedSectionVars false
set_option linter.unnecessarySimpa false

open MeasureTheory
open scoped ENNReal

namespace SteinGate.AIDetector

variable {n : ℕ} [NeZero n]

omit [NeZero n] in
/-- Upper rank of coordinate `i` in a real tuple, counting ties from above:
the number of coordinates `j` with `v j ≥ v i` (including `i` itself). -/
noncomputable def upperRank (v : Fin n → ℝ) (i : Fin n) : ℕ := by
  classical
  exact (Finset.univ.filter (fun j => v j ≥ v i)).card

/-- The upper rank of a threshold `x` in a real tuple: the number of
coordinates `j` with `v j ≥ x`.  For `x = v i` this is `upperRank v i`; for
`x ≤ v 0` it counts the test coordinate, matching the manuscript's
`1 + #{calibration scores ≥ x}`. -/
noncomputable def rankAt (v : Fin n → ℝ) (x : ℝ) : ℕ := by
  classical
  exact (Finset.univ.filter (fun j => v j ≥ x)).card

omit [NeZero n] in
lemma upperRank_eq_rankAt (v : Fin n → ℝ) (i : Fin n) :
    upperRank v i = rankAt v (v i) := rfl

/-- `rankAt` is antitone in the threshold. -/
lemma rankAt_le_rankAt_of_le {v : Fin n → ℝ} {x y : ℝ} (hxy : x ≤ y) :
    rankAt v y ≤ rankAt v x := by
  classical
  unfold rankAt
  apply Finset.card_le_card
  intro j hj
  simp only [Finset.mem_filter, Finset.mem_univ, true_and] at hj ⊢
  exact le_trans hxy hj

omit [NeZero n] in
/-- The deterministic counting bound behind the tie-tolerant rank lemma:
at most `k` coordinates can have upper rank at most `k`. -/
lemma card_filter_upperRank_le (v : Fin n → ℝ) (k : ℕ) :
    (Finset.univ.filter (fun i => upperRank v i ≤ k)).card ≤ k := by
  classical
  let S : Finset (Fin n) := Finset.univ.filter (fun i => upperRank v i ≤ k)
  by_cases hS : S.Nonempty
  · obtain ⟨i0, hi0S, hmin⟩ := Finset.exists_min_image S (fun i => v i) hS
    have hsub : S ⊆ Finset.univ.filter (fun j => v j ≥ v i0) := by
      intro i hi
      simp only [Finset.mem_filter, Finset.mem_univ, true_and] at hi ⊢
      exact hmin i hi
    have hi0 : upperRank v i0 ≤ k := by
      simpa [S] using hi0S
    calc
      S.card ≤ (Finset.univ.filter (fun j => v j ≥ v i0)).card :=
        Finset.card_le_card hsub
      _ = upperRank v i0 := rfl
      _ ≤ k := hi0
  · have hempty : S = ∅ := Finset.not_nonempty_iff_eq_empty.mp hS
    have hfilter : (Finset.univ.filter (fun i => upperRank v i ≤ k)) = ∅ := by
      simpa [S] using hempty
    simp [hfilter]

omit [NeZero n] in
/-- Rank is equivariant under reindexing a tuple. -/
lemma upperRank_comp_perm (v : Fin n → ℝ) (π : Equiv.Perm (Fin n)) (i : Fin n) :
    upperRank (fun j => v (π j)) i = upperRank v (π i) := by
  classical
  unfold upperRank
  apply Finset.card_bij (fun j _ => π j)
  · intro j hj
    simp only [Finset.mem_filter, Finset.mem_univ, true_and] at hj ⊢
    simpa using hj
  · intro j1 _ j2 _ heq
    exact π.injective heq
  · intro l hl
    refine ⟨π.symm l, ?_, by simp⟩
    simp only [Finset.mem_filter, Finset.mem_univ, true_and] at hl ⊢
    simpa using hl

omit [NeZero n] in
/-- Measurability of the upper rank as a function of the underlying
probability point. -/
lemma measurable_upperRank {Ω : Type*} [MeasurableSpace Ω]
    (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i)) (i : Fin n) :
    Measurable (fun ω => upperRank (fun j => V j ω) i) := by
  classical
  have h : (fun ω => upperRank (fun j => V j ω) i)
      = fun ω => ∑ j ∈ (Finset.univ : Finset (Fin n)),
          if V i ω ≤ V j ω then (1 : ℕ) else 0 := by
    funext ω
    rw [upperRank, Finset.card_eq_sum_ones, Finset.sum_filter]
  rw [h]
  exact Finset.measurable_sum (Finset.univ : Finset (Fin n))
    (fun j _ => Measurable.ite (measurableSet_le (hV i) (hV j)) measurable_const measurable_const)

/-- Measurability of the event that the upper rank is at most `k`. -/
lemma measurableSet_upperRank_le (k : ℕ) :
    MeasurableSet {v : Fin n → ℝ | upperRank v 0 ≤ k} := by
  have hm : Measurable (fun v : Fin n → ℝ => upperRank v 0) := by
    apply measurable_upperRank (Ω := Fin n → ℝ)
    · intro i
      exact measurable_pi_apply i
  exact measurableSet_le hm measurable_const

/-- The test statistic is the `0`-th coordinate; calibration coordinates are
the remaining ones.  `Exchangeable P V` says that the joint law of `V` is
invariant under every permutation of the coordinates. -/
def Exchangeable {Ω : Type*} [MeasurableSpace Ω]
    (P : Measure Ω) (V : Fin n → Ω → ℝ) : Prop :=
  ∀ π : Equiv.Perm (Fin n),
    P.map (fun ω => fun i => V (π i) ω) = P.map (fun ω => fun i => V i ω)

/-- Exchangeability gives equal probability to every coordinate's upper-rank
event. -/
lemma upperRank_event_prob_eq {Ω : Type*} [MeasurableSpace Ω]
    (P : Measure Ω) (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i))
    (h_exch : Exchangeable P V) (k : ℕ) (i : Fin n) :
    P {ω | upperRank (fun j => V j ω) i ≤ k}
      = P {ω | upperRank (fun j => V j ω) 0 ≤ k} := by
  classical
  let A0 : Set (Fin n → ℝ) := {v | upperRank v 0 ≤ k}
  have hA0 : MeasurableSet A0 := measurableSet_upperRank_le k
  let π : Equiv.Perm (Fin n) := Equiv.swap 0 i
  have hmap := h_exch π
  have hTi : Measurable (fun ω => fun j => V (π j) ω) :=
    measurable_pi_lambda _ (fun j => hV (π j))
  have hT0 : Measurable (fun ω => fun j => V j ω) :=
    measurable_pi_lambda _ hV
  have happly := congrArg (fun μ : Measure (Fin n → ℝ) => μ A0) hmap
  rw [Measure.map_apply_of_aemeasurable hTi.aemeasurable hA0,
      Measure.map_apply_of_aemeasurable hT0.aemeasurable hA0] at happly
  have hpre : (fun ω => fun j => V (π j) ω) ⁻¹' A0
      = {ω | upperRank (fun j => V j ω) i ≤ k} := by
    ext ω
    simp only [A0, Set.mem_preimage, Set.mem_ofPred_eq]
    have hrank : upperRank (fun j => V (π j) ω) 0
        = upperRank (fun j => V j ω) (π 0) :=
      upperRank_comp_perm (fun j => V j ω) π 0
    rw [hrank]
    simp [π, Equiv.swap_apply_left]
  have hpre0 : (fun ω => fun j => V j ω) ⁻¹' A0
      = {ω | upperRank (fun j => V j ω) 0 ≤ k} := rfl
  rw [hpre, hpre0] at happly
  exact happly

/-- **Tie-tolerant conformal rank lemma.**  For an exchangeable
`n`-tuple, the upper rank of the test coordinate is stochastically dominated
by the uniform law on `{1, …, n}`:
`P(upperRank V 0 ≤ k) ≤ k / n`. -/
theorem rank_superuniform_nat {Ω : Type*} [MeasurableSpace Ω]
    (P : Measure Ω) [IsProbabilityMeasure P]
    (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i))
    (h_exch : Exchangeable P V) (k : ℕ) :
    P {ω | upperRank (fun j => V j ω) 0 ≤ k} ≤ (k : ENNReal) / (n : ENNReal) := by
  classical
  let R : Ω → Fin n → ℕ := fun ω i => upperRank (fun j => V j ω) i
  let A : Fin n → Set Ω := fun i => {ω | R ω i ≤ k}
  have hA_meas : ∀ i, MeasurableSet (A i) := by
    intro i
    exact measurableSet_le (measurable_upperRank V hV i) measurable_const
  have hA_law : ∀ i, P (A i) = P (A 0) := by
    intro i
    exact upperRank_event_prob_eq P V hV h_exch k i
  have hcard : ∀ ω, (Finset.univ.filter (fun i : Fin n => R ω i ≤ k)).card ≤ k := by
    intro ω
    exact card_filter_upperRank_le (fun j => V j ω) k
  have hpoint : ∀ i : Fin n, P (A i)
      = ∫⁻ ω, (A i).indicator (1 : Ω → ENNReal) ω ∂P := by
    intro i
    rw [lintegral_indicator_one (hA_meas i)]
  have hind : ∀ (ω : Ω) (i : Fin n),
      (A i).indicator (1 : Ω → ENNReal) ω = if R ω i ≤ k then 1 else 0 := by
    intro ω i
    simp [A, Set.indicator]
  have hsum : (∑ i : Fin n, P (A i))
      = ∫⁻ ω, ((Finset.univ.filter (fun i : Fin n => R ω i ≤ k)).card : ENNReal) ∂P := by
    calc
      (∑ i : Fin n, P (A i))
          = ∑ i : Fin n, ∫⁻ ω, (A i).indicator (1 : Ω → ENNReal) ω ∂P := by
              exact Finset.sum_congr rfl (fun i _ => hpoint i)
      _ = ∫⁻ ω, ∑ i : Fin n, (A i).indicator (1 : Ω → ENNReal) ω ∂P := by
              rw [lintegral_finsetSum]
              intro i _
              exact Measurable.indicator measurable_const (hA_meas i)
      _ = ∫⁻ ω, ((Finset.univ.filter (fun i : Fin n => R ω i ≤ k)).card : ENNReal) ∂P := by
              congr 1
              funext ω
              simp_rw [hind ω]
              simpa using (Finset.sum_boole (fun i : Fin n => R ω i ≤ k)
                (Finset.univ : Finset (Fin n)))
  have hbound : ∫⁻ ω, ((Finset.univ.filter (fun i : Fin n => R ω i ≤ k)).card : ENNReal) ∂P
      ≤ (k : ENNReal) := by
    calc
      _ ≤ ∫⁻ _ : Ω, (k : ENNReal) ∂P := by
            apply lintegral_mono
            intro ω
            exact Nat.cast_le.mpr (hcard ω)
      _ = (k : ENNReal) * P Set.univ := lintegral_const k
      _ = (k : ENNReal) := by rw [measure_univ, mul_one]
  have hsum_law : (∑ i : Fin n, P (A i)) = (n : ENNReal) * P (A 0) := by
    calc
      (∑ i : Fin n, P (A i)) = ∑ _ : Fin n, P (A 0) := by
        apply Finset.sum_congr rfl
        intro i _
        rw [hA_law i]
      _ = (Fintype.card (Fin n) : ENNReal) * P (A 0) := by
        simp [Finset.sum_const, nsmul_eq_mul]
      _ = (n : ENNReal) * P (A 0) := by simp
  have hmain : (n : ENNReal) * P (A 0) ≤ (k : ENNReal) := by
    rw [← hsum_law, hsum]
    exact hbound
  have hn0 : (n : ENNReal) ≠ 0 := by exact_mod_cast (NeZero.ne n)
  have hntop : (n : ENNReal) ≠ ⊤ := ENNReal.natCast_ne_top n
  rw [show P {ω | upperRank (fun j => V j ω) 0 ≤ k} = P (A 0) from rfl]
  rw [ENNReal.le_div_iff_mul_le (Or.inl hn0) (Or.inl hntop)]
  simpa [mul_comm] using hmain

/-- Real-level form of the tie-tolerant rank lemma. -/
theorem rank_superuniform {Ω : Type*} [MeasurableSpace Ω]
    (P : Measure Ω) [IsProbabilityMeasure P]
    (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i))
    (h_exch : Exchangeable P V) (α : ℝ) (hα : 0 ≤ α) :
    P {ω | (upperRank (fun j => V j ω) 0 : ℝ) / n ≤ α}
      ≤ ENNReal.ofReal α := by
  classical
  let k : ℕ := ⌊α * n⌋₊
  have hnpos : (0 : ℝ) < n := by exact_mod_cast NeZero.pos n
  have hk_le : (k : ℝ) ≤ α * n :=
    Nat.floor_le (mul_nonneg hα (le_of_lt hnpos))
  have hk_div : (k : ℝ) / n ≤ α := by
    rw [div_le_iff₀ hnpos]
    exact hk_le
  have hset : {ω | (upperRank (fun j => V j ω) 0 : ℝ) / n ≤ α}
      = {ω | upperRank (fun j => V j ω) 0 ≤ k} := by
    ext ω
    simp only [Set.mem_ofPred_eq]
    constructor
    · intro h
      have hR : (upperRank (fun j => V j ω) 0 : ℝ) ≤ α * n := by
        rwa [div_le_iff₀ hnpos] at h
      exact Nat.le_floor hR
    · intro h
      have hR : (upperRank (fun j => V j ω) 0 : ℝ) ≤ α * n :=
        le_trans (Nat.cast_le.mpr h) hk_le
      rwa [div_le_iff₀ hnpos]
  rw [hset]
  calc
    P {ω | upperRank (fun j => V j ω) 0 ≤ k}
        ≤ (k : ENNReal) / (n : ENNReal) := rank_superuniform_nat P V hV h_exch k
    _ = ENNReal.ofReal ((k : ℝ) / n) := by
          rw [ENNReal.ofReal_div_of_pos hnpos]
          simp
    _ ≤ ENNReal.ofReal α := ENNReal.ofReal_le_ofReal hk_div

/-- **Exact paper p-value identity.**  With `n = m + 1`, the upper rank of the
test coordinate `0` is one plus the number of calibration coordinates whose
score is at least the test score.  This is the numerator of the manuscript's
`p_a`; the `1` counts the test coordinate exactly once. -/
theorem upperRank_eq_one_add_calibration {m : ℕ} (V : Fin (m + 1) → ℝ) :
    upperRank V 0
      = 1 + (Finset.univ.filter (fun i : Fin m => V i.succ ≥ V 0)).card := by
  classical
  rw [upperRank, Finset.card_eq_sum_ones, Finset.sum_filter, Fin.sum_univ_succ]
  rw [Finset.card_eq_sum_ones, Finset.sum_filter]
  simp [ge_iff_le]

/-- The manuscript's p-value as a real number, with the calibration set
`Fin m` and the test coordinate `0`. -/
noncomputable def paperPValue {m : ℕ} (V : Fin (m + 1) → ℝ) : ℝ :=
  (1 + (Finset.univ.filter (fun i : Fin m => V i.succ ≥ V 0)).card : ℝ) / (m + 1)

/-- The Lean definition of the paper's p-value equals the normalized upper rank
of the test coordinate. -/
theorem paperPValue_eq_upperRank_div {m : ℕ} (V : Fin (m + 1) → ℝ) :
    paperPValue V = (upperRank V 0 : ℝ) / (m + 1) := by
  rw [paperPValue, upperRank_eq_one_add_calibration]
  push_cast
  rfl

/-- **Freezing lemma, deterministic form.**  A fixed measurable score map
applied coordinatewise to an exchangeable document tuple is exchangeable.
This is the score-transform half of the manuscript's freezing condition; the
conditional-on-development mixture is not formalized here. -/
theorem Exchangeable.comp_real {Ω D : Type*} [MeasurableSpace Ω]
    [MeasurableSpace D]
    (P : Measure Ω) (H : Fin n → Ω → D) (hH : ∀ i, Measurable (H i))
    (h_exch : ∀ π : Equiv.Perm (Fin n),
      P.map (fun ω => fun i => H (π i) ω) = P.map (fun ω => fun i => H i ω))
    (f : D → ℝ) (hf : Measurable f) :
    Exchangeable P (fun i ω => f (H i ω)) := by
  classical
  intro π
  have hF : Measurable (fun h : Fin n → D => fun i => f (h i)) :=
    measurable_pi_lambda _ (fun i => hf.comp (measurable_pi_apply i))
  have hHπ : Measurable (fun ω => fun i => H (π i) ω) :=
    measurable_pi_lambda _ (fun i => hH (π i))
  have hH0 : Measurable (fun ω => fun i => H i ω) :=
    measurable_pi_lambda _ hH
  calc
    P.map (fun ω => fun i => f (H (π i) ω))
        = (P.map (fun ω => fun i => H (π i) ω)).map
            (fun h : Fin n → D => fun i => f (h i)) := by
          rw [Measure.map_map hF hHπ]
          rfl
    _ = (P.map (fun ω => fun i => H i ω)).map
            (fun h : Fin n → D => fun i => f (h i)) := by rw [h_exch π]
    _ = P.map (fun ω => fun i => f (H i ω)) := by
          rw [Measure.map_map hF hH0]
          rfl

/-- **Necessity of exchangeability.**  On a one-point probability space with
`V 0 = 1` and `V 1 = 0`, the upper rank of the test coordinate is `1` almost
surely, so the rank bound at `k = 1` fails; the vector is not exchangeable.
This is the Dirac counterexample in the note, formalized. -/
theorem rank_superuniform_hypothesis_necessary :
    ∃ (P : Measure Unit) (_ : IsProbabilityMeasure P) (V : Fin 2 → Unit → ℝ),
      (∀ i, Measurable (V i)) ∧ ¬ Exchangeable P V ∧
      ¬ P {ω | upperRank (fun j => V j ω) 0 ≤ 1} ≤ (1 : ENNReal) / 2 := by
  classical
  let P : Measure Unit := Measure.dirac ()
  let V : Fin 2 → Unit → ℝ := fun i _ => if i = 0 then 1 else 0
  have hV : ∀ i, Measurable (V i) := by
    intro i
    measurability
  refine ⟨P, inferInstance, V, hV, ?_, ?_⟩
  · intro h
    have hrank0 : ∀ ω : Unit, upperRank (fun j => V j ω) 0 = 1 := by
      intro ω
      rw [upperRank]
      have h : (Finset.univ.filter (fun j : Fin 2 => V j ω ≥ V 0 ω)) = {0} := by
        ext j
        fin_cases j <;> simp [V]
      simp [h]
    have hrank1 : ∀ ω : Unit, upperRank (fun j => V j ω) 1 = 2 := by
      intro ω
      rw [upperRank]
      have h : (Finset.univ.filter (fun j : Fin 2 => V j ω ≥ V 1 ω)) = Finset.univ := by
        ext j
        fin_cases j <;> simp [V]
      simp [h]
    have heq := upperRank_event_prob_eq P V hV h 1 1
    have h0 : P {ω | upperRank (fun j => V j ω) 0 ≤ 1} = 1 := by
      have hset : {ω : Unit | upperRank (fun j => V j ω) 0 ≤ 1} = Set.univ := by
        ext ω
        simp [hrank0 ω]
      rw [hset]
      simp
    have h1 : P {ω | upperRank (fun j => V j ω) 1 ≤ 1} = 0 := by
      have hset : {ω : Unit | upperRank (fun j => V j ω) 1 ≤ 1} = ∅ := by
        ext ω
        simp [hrank1 ω]
      rw [hset]
      simp
    rw [h1, h0] at heq
    exact zero_ne_one heq
  · have hset : {ω : Unit | upperRank (fun j => V j ω) 0 ≤ 1} = Set.univ := by
      ext ω
      have hrank0 : upperRank (fun j => V j ω) 0 = 1 := by
        rw [upperRank]
        have h : (Finset.univ.filter (fun j : Fin 2 => V j ω ≥ V 0 ω)) = {0} := by
          ext j
          fin_cases j <;> simp [V]
        simp [h]
      simp [hrank0]
    rw [hset]
    simp

end SteinGate.AIDetector
