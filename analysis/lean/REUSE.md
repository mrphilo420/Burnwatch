# Reusable Lean modules for the detection mathematics

**Source inspected:** `/Users/macbookprom4/Documents/formal-papers/PaperLib`
**Secondary source:** `/Users/macbookprom4/Documents/riemann-hypothesis-lean/grh-lean` (no
directly relevant conformal/detection modules found in the initial pass)
**Toolchain:** both projects pin `leanprover/lean4:v4.36.0`. The PaperLib project also
requires Mathlib `v4.36.0`, TauCeti `v4.36.0`, `cslib`, and `cslib-frontier`.

Status labels follow the mathematical-prover evidence standard. These files were inspected
source-level; they were **not** built in this session. No `PROVED` claim is made for them here.

## Direct reuse candidates

| PaperLib module | Key declarations | Maps to Burnwatch | Reuse mode |
|---|---|---|---|
| `Statistics/Conformal/WeightedPValue.lean` | `weightedConformalPValue`, `unweightedConformalPValue`, `measureReal_unweightedConformalPValue_le_of_isExchangeable`, `weighted_rank_superUniform_sum_le` | Lemma 3.1 / `conformal_p`: tie-aware upper-tail rank, weighted and unweighted super-uniformity | Import or copy; this is the canonical rank-p-value module |
| `Statistics/MultipleTesting/Bonferroni.lean` | `bonferroniThreshold`, `bonferroniRejectionSet`, `fwer_bonferroniRejectionSet_le`, `fwer_eq_measureReal_exists_trueNulls` | Construction A union bound / `constructionA_superuniform` | Import; use `fwer_bonferroniRejectionSet_le` as the canonical FWER theorem |
| `Statistics/MultipleTesting/SimesHommel.lean` and `MultipleTesting/PRDS.lean` | `simesRefSet`, `simesBound`, `simes_inequality_of_isPRDSOn`, `stepDownSimes_inequality_of_isPRDSOn` | Simes path / Proposition 4.8 | Import; this is the missing formal Simes theorem. Note it requires `IsPRDSOn`, not exchangeability alone |
| `Statistics/Nonparametric/MondrianConformal.lean` | `mondrianConformalQuantile`, `mondrianConformalSet`, `mondrian_conformal_coverage_ge`, `mondrian_conformal_symmetric_coverage_ge` | Opt-in Mondrian length-stratified Construction B | Import; this is the missing formal group-conditional coverage theorem |
| `Statistics/Nonparametric/ActiveSubsetConformal.lean` | `activeSubsetFullThreshold`, `activeSubsetSplitThreshold`, `activeSubsetFull_conformal_coverage`, `activeSubsetSplit_conformal_coverage` | Construction A active-subset selection / sparse allocation | Import or adapt; closest formal treatment of selective active subsets |
| `Statistics/Nonparametric/SplitConformalRank.lean` | `splitConformalRank`, `split_conformal_coverage_ge_rank`, `split_conformal_coverage_eq_of_injective_ae`, `exists_tied_scores_split_conformal_overcoverage` | Rank-grid arithmetic, tie behaviour, finite-sample coverage | Import; replaces ad hoc rank arithmetic and documents tie sharpness |
| `Statistics/ClopperPearson/Basic.lean` | `clopperPearsonUpper`, `clopperPearsonLower`, `clopperPearsonUpper_coverage`, `binomial_real_Iic_clopperPearsonUpper` | Audit bound `U_0.95 = 1 - 0.05^(1/N0)` | Import; canonical exact binomial audit |
| `Probability/Concentration/DvoretzkyKieferWolfowitz.lean` and `DkwQuantile.lean` | DKW empirical-CDF bounds, quantile consequences | Development reference-set uniformity table | Import or reference |
| `Probability/Concentration/StratifiedPairwisePAC.lean` | stratified PAC bounds | Subgroup/stratum calibration counts | Import or reference |
| `Probability/Exchangeability/Randomization.lean`, `HewittSavage.lean`, `FiniteExtendability.lean` | exchangeability, randomization, finite extendability | Assumption 2.1 / freezing lemma | Import or reference; our `Exchangeable` is a score-level specialization |
| `Statistics/DecisionTheory/ConformalEValueKnockoff/ExchangeableConformal.lean` | `conformalRankCount`, `conformalRankPValue`, `splitConformal_miscoverageRisk_le`, `exchangeableRank_conformalCoverage_bounds` | Rank p-values and split coverage | Alternative canonical formalization; choose one rank module |
| `Statistics/Nonparametric/ThresholdConformal.lean`, `ConformalQuantile.lean`, `ConformalOrderStatistic.lean` | threshold/quantile/order-statistic conformal constructions | B path, threshold calibration, order-statistic rank grid | Import or reference |
| `Statistics/Nonparametric/EConformal.lean` | e-conformal constructions | Scope statement: Burnwatch does not construct an e-process | Reference only; not used in the deployed paths |
| `Probability/OptimalStopping/RelativeRanks.lean` | rank-based stopping/relative ranks | Early-stopping/attestation discussion | Reference only; not a replacement for the complete-path containment |
| `Statistics/Robust/FiniteHypothesisSelection.lean` | finite hypothesis selection | Multiple-testing alternative | Reference only |
| `Probability/Concentration/Hoeffding.lean`, `BoundedHoeffding.lean` | Hoeffding bounds | Oracle evidence budgets (Section 4) | Import or reference |
| `Probability/Concentration/AndersonSidak.lean` | Anderson–Sidak multiple-comparison bound | Alternative to Bonferroni/Simes | Reference only |

## What this means for Burnwatch

1. **Rank lemma:** PaperLib `WeightedPValue` already proves the tie-aware upper-tail rank and
   exchangeable super-uniformity. Our `Rank.lean` is a self-contained duplicate. The canonical
   choice is to import PaperLib and keep our module as a compatibility wrapper, or to keep ours
   and cite PaperLib in the paper.
2. **Construction A:** PaperLib `Bonferroni` proves the FWER union bound. Our
   `constructionA_superuniform` is the same result for weighted action families. No new
   probability is needed; the active-subset module is the closest formal treatment of the
   selection issue.
3. **Construction B:** Our `pathwise_rank_superuniform` and `pathwise_runningMax_superuniform`
   are not duplicated in the files inspected. Keep them; PaperLib `ThresholdConformal`/
   `SplitConformalRank` supply the rank/order-statistic ingredients.
4. **Simes:** PaperLib `SimesHommel` proves the Simes inequality under PRDS, not under arbitrary
   exchangeability. This matches the manuscript's caveat: the corrected `α/H_K` path is the
   exchangeability-safe reading, while the PRDS form needs its own dependence assumption.
5. **Mondrian:** PaperLib `MondrianConformal` proves group-conditional coverage. This is the
   formal justification for the opt-in length-stratified path; our code's pooled fallback is a
   separate, weaker statement and must not be described as group-conditional.
6. **Audit:** PaperLib `ClopperPearson` proves the exact binomial bound used by the audit table.

## Integration options

**Option A (recommended for a paper artifact): add a dependency.**
Add `formal-papers`/`PaperLib` as a Lake dependency (or vendor the minimal modules) and import
the canonical theorems. This changes the trust base: the audit must cover the imported
declarations and the TauCeti/cslib dependencies. It avoids duplicating proofs.

**Option B (minimal, current repository): keep the self-contained core and cite PaperLib.**
Keep `analysis/lean/Rank.lean`, `Pathwise.lean`, and `Main.lean` unchanged. Cite the PaperLib
module names as external formalizations in the manuscript and in `analysis/README.md`. Do not
claim they are part of this project's axiom audit.

**Option C (copy the minimal files).** Copy `WeightedPValue.lean`, `Bonferroni.lean`,
`SimesHommel.lean`, and `MondrianConformal.lean` into a vendored `PaperLib` subtree with
attribution and their dependencies. This is the most work and is only worth it if the paper must
be self-contained.

## Proof-check status

- This repository's Lean core: `./build.sh` passes with 14 audited declarations, all on
  `[propext, Classical.choice, Quot.sound]`.
- PaperLib modules above: **not built in this session**. Source-level inspection only. They are
  strong reuse candidates; they are not evidence until their project is built and audited.
- The `grh-lean` tree was inspected at the directory level; no conformal/detection modules were
  found in the initial pass. It is not a source for this task.
