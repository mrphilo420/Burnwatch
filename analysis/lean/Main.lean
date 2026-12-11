import Mathlib
import Rank
import Pathwise

/-!
Axiom audit for the scratch formalization of the AI-detector manuscript's
core calibration claims.
-/

open MeasureTheory
open scoped ENNReal
open SteinGate.AIDetector

#print axioms SteinGate.AIDetector.card_filter_upperRank_le
#print axioms SteinGate.AIDetector.rank_superuniform_nat
#print axioms SteinGate.AIDetector.rank_superuniform
#print axioms SteinGate.AIDetector.pathwise_rank_superuniform
#print axioms SteinGate.AIDetector.union_bound_weighted
#print axioms SteinGate.AIDetector.constructionA_superuniform
#print axioms SteinGate.AIDetector.constructionA_executed_superuniform
#print axioms SteinGate.AIDetector.upperRank_eq_one_add_calibration
#print axioms SteinGate.AIDetector.paperPValue_eq_upperRank_div
#print axioms SteinGate.AIDetector.Exchangeable.comp_real
#print axioms SteinGate.AIDetector.rank_superuniform_hypothesis_necessary
#print axioms SteinGate.AIDetector.measurableSet_pathAlert
#print axioms SteinGate.AIDetector.pathwise_rank_superuniform_outer
#print axioms SteinGate.AIDetector.pathwise_runningMax_superuniform
