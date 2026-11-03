# Artifact under review — tie-tolerant pathwise conformal proof + Lean scratch

**Round:** 1
**Date:** 2026-11-03
**Owner:** the paper project (`AI_Detector`)

## What the artifact is

A standalone analytical note, a Lean 4 scratch formalization, and the
accompanying technical/hourglass reviews for the manuscript
`paper/main.tex` ("Sequential Testing for AI Text Detection: From
Sample-Complexity Bounds to Conformal Guarantees").

## Claims the artifact makes

1. **Tie-tolerant rank lemma.** If \(V_0,\ldots,V_m\) are exchangeable and
   \(R_i=\#\{j:V_j\ge V_i\}\), then
   \[
     \mathbb P(R_0\le k)\le \frac{k}{m+1}.
   \]
2. **Construction A.** Weighted Bonferroni over registered conformal action
   ranks controls the probability of any alert at \(\alpha\), with arbitrary
   dependence between actions.
3. **Construction B.** If every partial maximum satisfies
   \(M_t\le V_0\), then the path p-value \(p_t\) satisfies
   \[
     \mathbb P\{\exists t:p_t\le\alpha\}\le\alpha.
   \]
4. **Lean 4 core.** `analysis/lean/Rank.lean`, `Pathwise.lean`, `Main.lean`
   formalize the combinatorial, measure-theoretic, and order-theoretic core;
   all six headline declarations depend only on
   `[propext, Classical.choice, Quot.sound]`.
5. **Technical review.** T1–T11 in
   `Project SteinGate/paper-reviews/review-2026-11-03-164202.tex` identify
   empirical and proof-level issues in the manuscript.
6. **Hourglass review.** The structure review scores the manuscript 9/16 and
   recommends a restructure (RQ placement, closure, appendix weight, title).

## What the artifact does not claim

- It does not formalize the text-sampling design, the specific detector
  scores, the calibration split, or the empirical claims.
- It does not prove calibration-conditional validity, a posterior probability,
  deployment-wide multiplicity control, or a token-level e-process.
- The analytical note is a proof audit, not a new foundational theorem.

## Files

| Path | Role |
|---|---|
| `analysis/pathwise_conformal_proof.tex` / `.pdf` | Analytical note |
| `analysis/lean/Rank.lean` | Tie-tolerant rank lemma |
| `analysis/lean/Pathwise.lean` | Pathwise and weighted-Bonferroni consequences |
| `analysis/lean/Main.lean` | Axiom audit |
| `analysis/lean/build.sh` | Build against SteinGate's Mathlib |
| `paper/main.tex` | Manuscript under review |
| `Project SteinGate/paper-reviews/review-2026-11-03-164202.tex` / `.pdf` | Technical review |
| `Project SteinGate/paper-reviews/hourglass-review-2026-11-03-164202.md` | Structure review |

## Review target for this round

Primary: the analytical note and Lean scratch (claims 1–4).
Secondary: the technical and hourglass reviews (claims 5–6), especially whether
their empirical findings are evidence-backed and whether their fixes are
actionable.

## Known open questions

- Is the tie-tolerant first-moment proof already standard, and how should the
  note position it?
- Should the Lean artifact add the **freezing lemma** (development-frozen
  policy preserves exchangeability of complete-path scores)?
- Should it add the exact paper p-value identity with \(n=m+1\), a running-max
  corollary, or a necessity counterexample?
- Are the review's T1–T11 findings all supported by the committed code/data?
- Does the hourglass review's 9/16 score follow from the rubric anchors?
