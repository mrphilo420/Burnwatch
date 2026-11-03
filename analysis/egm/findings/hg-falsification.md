# hg-falsification — round 1 findings

**Scope.** `analysis/pathwise_conformal_proof.tex`, `analysis/lean/Rank.lean`,
`analysis/lean/Pathwise.lean`, `analysis/lean/Main.lean`, `paper/main.tex` §5 and
Propositions 1–2 / Appendix A.1–A.5. I did not run the Lean build (per the
round instructions); I read the sources and the quoted `#print axioms` output.
The artifact's mathematical core is largely correct. The findings below are
ordered by severity, strongest first.

| ID | Severity | Location | Problem | Evidence | Proposed fix |
|---|---|---|---|---|---|
| `hg-falsification-r1-01` | major | `analysis/pathwise_conformal_proof.tex:240-276` (Thm 4); `analysis/lean/Pathwise.lean:51-74` | Theorem 4 is stated for an arbitrary index set and arbitrary (possibly non-measurable) thresholds. The event `{ω : ∃t, p_t(ω) ≤ α}` need not be measurable, so the proof's "taking probabilities" is not valid in a standard probability space. The Lean theorem has no measurability hypothesis on `M` and no countability restriction; Lean's total `Measure` proves an outer-measure bound, not the standard probability statement the note claims. | Thm 4: "Let `T` be any index set, and let `M_t : Ω → R` for `t ∈ T` be any (possibly random) thresholds." Lean: `M : ι → Ω → R`, only `[Nonempty ι]`, no `hM`. Example: `Ω = [0,1]` with Lebesgue measure, `N` non-measurable, `V_0,V_1` iid `U(0,1)`, `M_t = V_0` on `N` and `M_t = -1` on `N^c`. Then `M_t ≤ V_0`, but `{p_t ≤ α}` is a non-measurable subset of `{R_0/n ≤ α}`; the outer measure is `≤ α`, while the standard probability is undefined. The paper's `T` is finite, so the applied case is safe. | Restrict to finite (or countable) `T` and assume each `M_t` measurable; or state the containment `{∃t : p_t ≤ α} ⊆ {R_0/n ≤ α}` and conclude the outer measure. Add `[Countable ι]` and `∀t, Measurable (M t)` to the Lean theorem, or a hypothesis that the union event is measurable. Add a sentence that the paper's finite horizon is the intended case. |
| `hg-falsification-r1-02` | major | `paper/main.tex:695-708`; `analysis/pathwise_conformal_proof.tex:167-176, 331-335`; `Project SteinGate/paper-reviews/review-2026-11-03-164202.tex:185-207` (T6) | The note and T6 say the only proof-level gap in Lemma A.1 is the tie argument. The paper's proof also asserts that for any fixed real `z`, the rank of `z` among the `m+1` exchangeable values is uniform on `{1,…,m+1}`. That is false for fixed `z` not equal to a sampled value; the note's Theorem 1 repairs the result by using `R_0` and exchangeability, but the audit's characterization is incomplete. The paper's Lemma A.1 also says "for every real `u`"; the bound is false for `u < 0`. | Paper: "For any fixed real `z`, the rank of `z` among the `m+1` exchangeable values, `R(z)=1+Σ_{i=0}^m 1{V_i>z}`, … is a uniformly distributed element of `{1,…,m+1}` whenever the `V_i` are almost surely distinct." Counterexample: `V_i` iid `U(0,1)`, `z=-1` gives `R(z)=m+2`, outside the claimed range; `z=0.5` gives `1+Binomial(m,0.5)` for the tilde rank, not uniform. For `u=-0.5`, `P{p_a ≤ u}=0 ≤ u` is false. The note's proof itself is correct; the finding is about the audit/review verdict. | Add the fixed-`z` counterexample to Remark 1 and T6; state that the correct proof conditions on `z=V_0` (or uses the transposition/exchangeability of the `R_i`); restrict Lemma A.1 to `u ∈ [0,1]`; change "same result" to "same inequality with the domain/quantifier corrected." This changes the review's "only tie gap" verdict. |
| `hg-falsification-r1-03` | major | `paper/main.tex:418-430, 740-745`; `analysis/pathwise_conformal_proof.tex:240-256`; `analysis/lean/Pathwise.lean:23-24, 51-74` | The paper's Construction B uses extended-real scores: failure `= -∞`, empty route `M_π=-∞`, all-failure `p=1`. Theorem 4 assumes `M_t : Ω → R` and `V_i : Ω → R`; the Lean `pathP` uses `R`; neither covers `-∞`. The all-failure/empty-route case is true and handled in prose in Appendix A.3, but the artifact's claim that the Lean formalizes the "order-theoretic core" and the "same result" is overstated. `[Nonempty ι]` also excludes the empty route. | Paper: "On failure set `S_a(X)=-∞` … Set `M_π(X)=-∞` for an empty route … If all executed actions fail, the partial maximum is `-∞` and `p_t^path=1`." Appendix A.3: `p=1`, including the case where some calibration paths are all-failure. Lean: `pathP (v : Fin n → R) (x : R)`, `M : ι → Ω → R`, `[Nonempty ι]`. | Add an extended-real version (e.g., `WithBot R`/`EReal`) or a separate lemma: `M_t=-∞ ⇒ p_t=1` and no alert for `α<1`; `V_0=-∞ ⇒ R_0=n`. Or scope Theorem 4 to finite scores and cite Appendix A.3 for the failure case. Remove `[Nonempty ι]` or add an empty-route lemma. Update the "same result" table. |
| `hg-falsification-r1-04` | major | `conformal.py:279-284, 967, 393-404, 475-518, 570-581`; `paper/main.tex:386, 418` | The failure convention only handles `-∞`. A `NaN` test score makes every `scores >= test_score` comparison false, so `conformal_p` returns `1/(m+1)`, the minimum p-value; `np.isneginf(NaN)` is false, so `screen_a` calls `conformal_p` instead of setting `p=1`. A `NaN` test document is therefore flagged as maximally suspicious. `NaN` calibration scores are treated as below finite test scores; `build_calibration` propagates `NaN` into `futility_thr`/`cal_maxima`; `selfcheck` uses `equal_nan=True`, so a NaN-filled bundle passes. `+inf` is also not caught and yields the minimum p. `score_docs` has no try/except for detector exceptions. | `return (1.0 + float(np.sum(scores >= test_score))) / (len(scores) + 1.0)`; with `test_score=NaN`, sum `=0`, `p=1/(m+1)`. `p = 1.0 if np.isneginf(s) else conformal_p(...)`; `np.isneginf(NaN)` is `False`. Concrete: `m=260`, `α=0.01`, `k=2`, `α/k=0.005`; a `NaN` test score gives `p=1/261≈0.00383 ≤ 0.005`, so an alert fires. `selfcheck`: `np.allclose(..., equal_nan=True)`. | Normalize every non-finite score (`NaN`, `±∞`) to the failure value on both calibration and test sides before ranking; validate `np.isfinite` in `score_docs`/`build_calibration`; remove `equal_nan=True` from validity checks; wrap detector calls and map exceptions to failure; add tests with `NaN`/`+inf` test and calibration scores. |
| `hg-falsification-r1-05` | major | `conformal.py:911-937, 699-738, 1247-1254`; `paper/main.tex:395, 715-729` | A data-dependent execution subset is safe only if the weights remain fixed over the registered family. `screen_a` with `actions` (a subset) and no `weights` calls `default_a_weights(m, alpha, actions)`, which renormalizes to `1/k` over the selected subset. If the subset is chosen after seeing `X` (e.g., select the action with the smallest p), the threshold `α` can be applied to the minimum of several p-values, and the union bound over the random subset does not hold. The paper's Assumption 1/A.2 require development-frozen weights. The current production call sites pass the full family or explicit weights, so the pilot may not be affected; the API is a footgun for future subset ablations. | `eff_w = default_a_weights(bundle.m, alpha, actions)`; `default_a_weights` sets `w=1/k` over `(route+rest)[:k]`. Two-action example, `α=0.5`: `p_1,p_2` exchangeable continuous; select the smaller and alert if it `≤0.5`; `P(alert)=0.75 > 0.5` (independent uniform case). With fixed weights `1/2` each, the union bound gives `≤0.5`. | Allocate weights over the full registered family and zero out non-selected actions; or require an explicit fixed `weights` map whenever `actions` is a proper subset; validate that `weights`/`pre` are development-frozen; add a regression test for the two-action min-p selection. |
| `hg-falsification-r1-06` | major | `analysis/pathwise_conformal_proof.tex:195-223` (Thm 2) | Theorem 2 does not state `α ≥ 0`. For `α<0` and a zero-weight action with `p_a=1`, the hypothesis `P{p_a ≤ α w_a} = P{1 ≤ 0} = 0 ≤ 0` holds, but the conclusion `P{∃a : p_a ≤ α w_a} = 0 ≤ α` is false. The proof's last inequality `Σ α w_a ≤ α` uses `α ≥ 0`; the Lean `union_bound_weighted` has `hα : 0 ≤ α`. The intended domain is the nominal level `α ∈ [0,1]`; add it. | Counterexample: `A={1}`, `w_1=0`, `p_1=1`, `α=-1`. The note's Theorem 1 has `α∈[0,1]`; the paper's `α∈(0,1)`; the Lean has `hα`. | Add `0 ≤ α ≤ 1` (or `0 ≤ α`) to Theorem 2; state that weights are fixed constants (or condition on them); add the same domain to Corollary A. |
| `hg-falsification-r1-07` | nit | `analysis/pathwise_conformal_proof.tex:178-191, 225-236`; `paper/main.tex:335-337`; `review-2026-11-03-164202.tex:209-232` (T7) | The note's Corollary applies Theorem 1 under Assumption 1's conditional exchangeability (conditional on development-frozen choices) without spelling out the mixture over development. Theorem 1 assumes a fixed probability space/unconditional exchangeability; the Lean `rank_superuniform` is for a fixed `P`. The step "for each development realization `d`, `P_d` is exchangeable; `P=∫P_d dP_D` is exchangeable" is standard but missing. T7 asks the paper's Proposition 2 to add the conditional sentence; the note's own Corollary needs the same. | Corollary: "Under Assumption 1 (document-level exchangeability, conditional on the development-frozen choices)" then applies Theorem 1. Lean: `P` is a fixed measure; no conditioning. | Add the two-line mixture/conditioning argument: apply the rank lemma conditional on `D_dev`, get `P(p ≤ α | D_dev) ≤ α`, integrate; or state Theorem 1 in a conditional form and derive the unconditional. |
| `hg-falsification-r1-08` | nit | `analysis/pathwise_conformal_proof.tex:279-292`; `paper/main.tex:416-439` | The note correctly says the only probabilistic input is exchangeability and that policy freezing is needed for it, but the Remark's "The path may depend on the document in an arbitrary way" can be misread as allowing calibration-dependent terminal statistics. The theorem is conditional; a calibration-dependent policy can break exchangeability even though the containment survives. The note gives no necessity example. | (i) Dirac vector `V_0=1`, `V_i=0`, `P` Dirac: `R_0=1`, `p=1/n`, `P(R_0≤1)=1 > 1/n`. (ii) `m=2`, `H_1,H_2,X` iid `U(0,1)`, policy `g_H(x)=1{x ∉ {H_1,H_2}}` else `0`: `V_1=V_2=0`, `V_0=1` a.s., `R_0=1`, `p=1/3`, `P(p≤1/3)=1 > 1/3`; `M_t≤V_0` holds, exchangeability fails. The artifact survives because it states the assumption and the paper excludes calibration-dependent routing; the note should add the example. | Add a short "necessity" paragraph/remark with the Dirac and/or memorization example; state explicitly that `M_t` may depend on the document (and even calibration) only if `V_0` remains exchangeable and `M_t≤V_0`; distinguish "same policy" from "frozen policy" for calibration-estimated futility. |
| `hg-falsification-r1-09` | nit | `paper/main.tex:740-745` | "Alerts therefore never fire on empty or fully failed routes" is false at `α=1` for a nonempty fully failed route: `p=1` and the rule is `p ≤ α`, so `1 ≤ 1` triggers an alert. The theorem's bound at `α=1` is `1`, so this is consistent with the guarantee; the prose should say "for `α<1`." The empty route still never alerts (no action), so the sentence is true for empty routes at all `α`. | Paper: all-failure `p=1`; alert rule "Alert at the first action with `p_t^path ≤ α`"; `α=1`. The note's Theorem 4 at `α=1` gives the trivial bound. | Qualify: "for `α<1`, alerts never fire on fully failed routes; at `α=1` the procedure is trivial and may alert." Add a boundary test. |
| `hg-falsification-r1-10` | nit | `analysis/egm/ARTIFACT.md:57-58`; `analysis/pathwise_conformal_proof.tex:342`; `analysis/lean/build.sh:14` | The artifact's file manifest uses paths relative to the parent (`Project SteinGate/...`), but the working directory is `AI_Detector`; the files are at `../Project SteinGate/...`. A fresh reviewer following the manifest from the working directory will not find the technical/hourglass reviews or the scratch. The build script correctly resolves the sibling; the documentation should too. | `ARTIFACT.md` lists `Project SteinGate/paper-reviews/...`; the actual directory is `/Users/macbookprom4/Documents/Project SteinGate/...`; `build.sh` uses `$(cd "$LEAN_DIR/../../.." && pwd)/Project SteinGate`. | Use `../Project SteinGate/...` or absolute paths in `ARTIFACT.md` and the note; add a one-line "paths are relative to the parent" note. |

## Tests that did not yield a finding

These were checked against the artifact's stated assumptions; they either confirm
a load-bearing hypothesis or are handled correctly.

- **Non-exchangeable terminal vector (Dirac).** `V_0=1`, `V_i=0` for `i≥1`,
  `P` a Dirac. Then `R_0=1`, `p=1/n`, and `P(R_0≤1)=1 > 1/n`. This is a valid
  counterexample to the rank bound *without* exchangeability, and it shows the
  hypothesis is load-bearing. It is not a counterexample to Theorem 1, which
  assumes exchangeability. The note could use it as the necessity example
  (nit `-08`).
- **Ties / constant scores.** All `V_i` equal gives `R_0=n`, `p=1`; the theorem
  holds for every `k` (empty event for `k<n`, all of `Ω` for `k=n`), and
  `card_filter_upperRank_le` handles both cases in Lean. No defect.
- **`α` at the rank floor.** `m=1`, `n=2`, `α=1/2`: `k=1`; for continuous
  exchangeable `V`, `P(R_0≤1)=P(V_1<V_0)=1/2`, so the bound holds with
  equality; with ties it is strict. The Lean proof handles the real-level
  equivalence. No defect.
- **`m=0` (no calibration), `n=1`.** `R_0=1`, `p=1`; for `α<1` the event is
  empty and the theorem is vacuous but true; at `α=1` the event is all of `Ω`
  and the bound is `1`. The Lean `n=1` case works. No defect.
- **Empty route / all-failure path.** `p=1`; for `α<1` the event is empty, so
  the pathwise theorem holds in the extended-real sense. The paper's Appendix
  A.3 handles it; the real-valued Lean theorem does not (finding `-03`).
- **Calibration-dependent routing.** The theorem is conditional. A policy that
  memorizes `H_1,…,H_m` (see finding `-08`) breaks exchangeability but not the
  containment; the paper explicitly excludes calibration-based routing. The
  artifact survives, but the note's Remark should state the exclusion more
  sharply.
- **Calibration-estimated futility.** If the futility threshold changes the
  terminal complete-path maximum `M_π` used for both calibration and test, the
  function `M_π` is calibration-dependent and exchangeability fails; the
  containment still holds if the partial and terminal maxima come from the same
  policy path. If the threshold only selects a prefix of a *frozen full-route*
  path and `V_0` is the frozen full-route maximum, the guarantee can survive
  even with calibration-dependent stopping. The note's "policy freezing" is a
  sufficient condition for the paper's construction, not the only possible one;
  the paper's Proposition 2 is safe because it requires the frozen path.
- **Data-dependent execution order/subset with fixed weights.** The union bound
  over the fixed registered family covers any executed subset and order; no
  break. The code's default weight *reallocation* over a caller-supplied subset
  is the break (finding `-05`).
- **Zero-weight actions.** Threshold `0`; `p_a≥1/n>0`, so no alert; the union
  bound term is `0`. The Lean `constructionA_superuniform` handles `w_a=0`. No
  defect.
- **Detector failures (`-∞`).** `p=1`; no alert for `α<1`; the math holds. The
  Lean is real-valued, so this boundary is outside the formal theorem (finding
  `-03`).
- **NaN / undefined scores.** Breaks the intended failure convention (finding
  `-04`).
- **Actions added after seeing the test document.** If the action is outside the
  fixed registered family, the union bound does not cover it; the paper and the
  note assume a fixed family. The code's new-action path raises `KeyError`, but
  a changed `pre` for a registered action can silently use the old calibration
  column (finding `-05`).
- **Path index uncountable / `M_t` non-measurable.** The pointwise containment
  still holds and gives an outer-measure bound; the standard probability
  statement is not well-posed (finding `-01`). `M_t ≤ V_0` without being a
  prefix of a running maximum does not break the theorem: the theorem is a
  monotonicity consequence of the terminal rank and does not need the prefix
  structure. The paper's prefix construction is a special case; the theorem is
  not "too strong" in the false sense, only more general than the application.
- **Lean edge cases.** `n=1`, `k=0`, `k=n`, `α=0`, `α=1`, `P` a probability
  measure, `V` measurable: the Lean hypotheses are present and the proofs
  handle these. The missing hypothesis is measurability of `M` (finding `-01`);
  `[Nonempty ι]` unnecessarily excludes the empty route (finding `-03`).

## Bottom line

The mathematical core survives the concrete counterexamples I could construct.
The rank lemma is correct under exchangeability; the Dirac vector shows the
assumption is essential but the theorem is correctly conditional. Ties, the
rank-floor `α`, `m=0`, and the empty/all-failure `p=1` case do not break the
bounds. The path theorem is a monotonicity consequence of the terminal rank; it
does not need a prefix, which is a feature rather than a bug.

The real weaknesses are scope and formalization, not a false central theorem:
(1) the path theorem's measurability/uncountability statement, with the Lean
proving an outer-measure version; (2) the audit's claim that the only Lemma A.1
gap is ties—the paper also has a false fixed-`z` uniformity claim; (3) the
`-∞`/empty-route case is outside the real-valued Lean theorem; (4) the
implementation's `NaN`/`+inf` handling can invert the failure convention; (5)
the code's default weight reallocation over a caller-supplied action subset can
break the union bound; (6) the weighted theorem omits the `α≥0` domain.
