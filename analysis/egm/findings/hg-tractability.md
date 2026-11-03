# hg-tractability findings — round 1

**Lens:** feasibility, scope, and critical path for strengthening the Lean artifact.

**Verdict.** The verification is not reproducible from the artifact alone, and the axiom audit is printed rather than enforced; those are the first things to fix. Beyond that, the scratch is a *fixed-design* formalization of the rank / union-bound / containment core, not a formalization of Propositions 1–2 as stated: the conditional-on-development quantifier, the exact paper p-value, the frozen-policy composition, and the running maximum are all outside the Lean code. The missing pieces are mostly easy; the one genuinely hard piece (a conditional-law model) is not worth building. The paper's Lemma A.1 also has a second proof-level error that the note's "only gap" claim misses: a fixed-threshold rank is not uniform, only the rank of the random test coordinate is.

## Findings

| ID | Severity | Location | Problem | Evidence | Proposed fix |
|---|---|---|---|---|---|
| `hg-tractability-r1-01` | blocker | `analysis/lean/build.sh:13-21`; `analysis/lean/README.md:19-31`; `analysis/pathwise_conformal_proof.tex:386-393` | The build is not reproducible from the artifact alone. `build.sh` resolves a sibling `Project SteinGate` checkout, and neither the SteinGate commit nor the Mathlib commit is pinned anywhere under `analysis/lean/`. There is no `lean-toolchain`, `lakefile.toml`, or `lake-manifest.json` in the artifact. The note calls the environment "the project's pinned Mathlib (`leanprover/lean4:v4.34.0-rc2`)", but that string is the Lean toolchain, not a Mathlib revision. A reader with a different SteinGate checkout compiles against a different Mathlib, and `build.sh` will not notice. | `build.sh:14` defaults `STEINGATE_ROOT` to `$(cd "$LEAN_DIR/../../.." && pwd)/Project SteinGate`; `:17` only checks that `lakefile.toml` exists. `README.md:19-20` says "borrows the Lean toolchain and Mathlib oleans from the SteinGate checkout" but names no revision. The actual sibling checkout is SteinGate commit `b0da94c811c671bd2ced564ef30f87ab7c808e40`, with `lean-toolchain` `leanprover/lean4:v4.34.0-rc2` and `lake-manifest.json` Mathlib `rev = bbcd1968ee6950abe88b85dba6995da346c4b2a8`; none of these hashes appears under `analysis/lean/`. | Minimal: add `analysis/lean/lean-toolchain` with `leanprover/lean4:v4.34.0-rc2`; record `STEINGATE_REV` and `MATHLIB_REV` in `README.md`; make `build.sh` parse `lake-manifest.json`, compare the Mathlib `rev`, and fail on mismatch. Robust: add a standalone `lakefile.toml` plus `lake-manifest.json` pinned to `bbcd1968...` and a `lake exe cache get` step; only do this if you accept a second Mathlib build. Do not add a `lakefile.toml` without a manifest — it will silently resolve a newer Mathlib. |
| `hg-tractability-r1-02` | major | `analysis/lean/build.sh:27-33`; `analysis/lean/Main.lean:14-19`; `analysis/lean/README.md:33-40` | The axiom audit is informational, not a gate. `build.sh` compiles `Main.lean` and exits on Lean's return code; the `#print axioms` output is not parsed. A proof that introduced `sorryAx`, `native_decide`, or an extra axiom would still exit 0, and the pasted transcript in the note would be the only evidence. The README's "Each must depend only on ..." is a human instruction, not a check. | `build.sh:30-32` runs `lean ... Main.lean` under `set -e`; there is no `grep` or parser over the output. `Main.lean` has six `#print axioms` commands but no assertion. `prefix_alert_imp_terminal_alert` (`Pathwise.lean:38-44`) is not used by any headline theorem, so a `sorry` there would not appear in the six audits; the README's "no `sorry`" claim is therefore not established by the audit. The transcript at `pathwise_conformal_proof.tex:394-409` is a static block, not a build log with an exit code. | Tee the build output to `$BUILD_DIR/audit.log`; for each of the six names, assert the exact line `'SteinGate.AIDetector.<name>' depends on axioms: [propext, Classical.choice, Quot.sound]`; assert `sorryAx` is absent; fail otherwise. Add a pre-check for `sorry`, `admit`, and `native_decide` in the three `.lean` files. |
| `hg-tractability-r1-03` | major | `analysis/lean/Rank.lean:24-38`; `analysis/lean/Pathwise.lean:23-24`; `analysis/pathwise_conformal_proof.tex:431-439` | The paper's exact p-value `p_a = (1 + sum_{i=1}^m 1{S_a(H_i) ≥ S_a(X)}) / (m+1)` is not a Lean object. `upperRank` is the rank in an abstract `Fin n`-tuple; `n = m+1` and "the test coordinate is counted once" are prose. There is no lemma splitting `Fin (m+1)` into coordinate `0` and the `m` calibration coordinates, so the artifact verifies a rank lemma, not the paper's p-value identity. The same definitional gap affects `pathP`: `rankAt v x` counts every coordinate at least `x`, so for `x > V_0` it omits the test coordinate, while the paper's formula always adds 1. The theorem only uses `x ≤ V_0`, so no false result, but the definition is narrower than its name. | `Rank.lean:24-26` defines `upperRank` as `(univ.filter (fun j => v j ≥ v i)).card`; `Rank.lean:32-34` defines `rankAt` the same way for a threshold. No `Fin.sum_univ_succ` or `Fin (m+1)` lemma appears. `Pathwise.lean:23-24` defines `pathP v x = rankAt v x / n`. The only bridge is the prose at `pathwise_conformal_proof.tex:431-439`. | Add `upperRank_eq_one_add_calibration` (next section) and a `paperPValue` definition; prove `paperPValue V = upperRank V 0 / (m+1)`. Either restrict `pathP` with `(hx : x ≤ V 0)` or define it from the calibration-only count. Add a docstring that `rankAt` is not the paper p-value above `V 0`. |
| `hg-tractability-r1-04` | major | `analysis/lean/Pathwise.lean:51-74`; `paper/main.tex:424-430`; `analysis/pathwise_conformal_proof.tex:279-292` | The paper's `M_{π,t} = max_{s≤t} g_{a_s}(S_{a_s})` is not defined in Lean. `pathwise_rank_superuniform` takes an arbitrary `M : ι → Ω → ℝ` and assumes `∀ t ω, M t ω ≤ V 0 ω`; it proves the containment for any such family, which is stronger than the paper's running-max case, but a reader cannot see that the paper's `M_{π,t}` satisfies the hypothesis. The `[Nonempty ι]` argument is unused; the theorem would also cover the empty index set. | `Pathwise.lean:56` has `(M : ι → Ω → ℝ) (hM : ∀ t ω, M t ω ≤ V 0 ω)`; there is no `Finset.sup'`, no prefix restriction, and no `M_{π,t}`. `Pathwise.lean:55` `[Nonempty ι]` is not used in the proof. | Add `runningMax` and `pathwise_runningMax_superuniform` (next section). Drop `[Nonempty ι]` or use it in a remark. If the paper's all-failure `-∞` convention is in scope, use `WithBot ℝ`; otherwise state the real-valued restriction explicitly. |
| `hg-tractability-r1-05` | major | `analysis/lean/Rank.lean:120-156`; `paper/main.tex:335-337`, `432-437`; `analysis/pathwise_conformal_proof.tex:279-292` | The artifact assumes score-level exchangeability `Exchangeable P V` in every theorem; it does not derive it from the paper's document-level Assumption 1 plus a development-frozen score map. The missing step is exactly the freezing lemma: if `H : Fin n → Ω → D` is exchangeable and `f : D → ℝ` is a fixed measurable score, then `fun i ω => f (H i ω)` is exchangeable. Without it, the Lean theorems take the conclusion of the freezing argument as a hypothesis. The note says the policy-freezing condition is "one way to guarantee" exchangeability, but the Lean code has no such guarantee. | `Rank.lean:120-123` defines `Exchangeable P V` for a real-valued `V`; all headline theorems (`:162`, `:231`, `Pathwise.lean:51`, `:116`) take `h_exch` as an argument. There is no composition lemma. The paper's Assumption 1 (`main.tex:335-337`) is about documents, not scores; Proposition 2's proof (`main.tex:435-437`) asserts the complete-path scores are exchangeable. | Add `exchangeable_comp` (next section) for the deterministic frozen-score case. For the full conditional-on-`D_dev` version, a `ProbabilityTheory.Kernel` model is needed; that is medium effort and probably not worth it. At minimum, state in the note that the Lean `h_exch` is the *output* of the freezing argument, not Assumption 1 itself. |
| `hg-tractability-r1-06` | major | `analysis/lean/Pathwise.lean:116-130`; `paper/main.tex:397-402`, `717-727`; `analysis/pathwise_conformal_proof.tex:225-236`, `317-335` | `constructionA_superuniform` is the marginal/fixed-design theorem: one probability measure `P`, one fixed weight function `w`, and `h_exch : ∀ a, Exchangeable P (V a)`. The paper's Proposition 1 and Appendix A.2 are conditional on `D_dev`: `P(alert \| D_dev) ≤ sum_a α w_a ≤ α`, where `w_a` may be a development-frozen function of `D_dev`. The Lean theorem does not model `D_dev`, conditional laws, or random weights. The note's mapping table says "Proposition 1 ... Same result", which is true for the fixed-design core but not for the conditional quantifier. | `Pathwise.lean:116-130` has `(P : Measure Ω) ... (w : A → ℝ) ... (h_exch : ∀ a, Exchangeable P (V a))`; no `D_dev`, no `∀ᵐ d`, no kernel. `paper/main.tex:717-727` states `Prob_{P_0}{alert \| D_dev} ≤ ...`; `paper/main.tex:336` says weights may depend on development information. The note's table (`pathwise_conformal_proof.tex:317-329`) lists "Proposition 1 (Construction A)" as "Same result". | Add a scope sentence: "The Lean theorem is the fixed-design/marginal form; the conditional-on-`D_dev` form follows by applying it to the conditional law and is not formalized." Alternatively, formalize a kernel `κ : Dev → Measure Ω` with `∀ᵐ d ∂Pdev, Exchangeable (κ d) (V d)`; this is the medium/hard item. Do not claim the Lean theorem is Proposition 1 as stated until one of these is done. |
| `hg-tractability-r1-07` | nit | `analysis/lean/Rank.lean:53-228`; `Project SteinGate/lean/SteinGate/Spatial/ExchangeableTupleTieRobust.lean:125-299`; `.../BlockPermutationRankUniformity.lean:223-334`; `.../ToroidalShiftBootstrap.lean:1545-1685` | The scratch's rank proof (`rank_superuniform_nat`, with `card_filter_upperRank_le` and `upperRank_event_prob_eq`) duplicates an existing tie-robust SteinGate theorem, `tuplePValue_size_control_of_swap_invariant` (same upper-rank p-value, same first-moment argument, no no-ties hypothesis). The two theorems named in the review brief are **not** replacements: `rank_uniform_of_group_exchangeable` requires a finite group `G`, translation invariance, a.s. no ties, measurability, and `k < \|G\|`, and concludes exact uniformity; `rank_uniform_of_exchangeable_continuous` is `Fin (B+1)`-indexed, requires swap invariance, a.s. no ties, `B > 0`, and concludes `ToroidallyExchangeable` (exact uniformity). Both would lose the tie tolerance that is the point of the scratch. Reuse of the tie-robust theorem is feasible because `build.sh` already runs in SteinGate's `lake env`, but it couples the paper artifact to `SteinGate.Spatial` and its import graph. | `ExchangeableTupleTieRobust.lean:58-79` is the same `card_tupleUpperRankFn_le_K_bound`; `:125-299` is the same swap-invariance/first-moment proof, with `tuplePValue T 0 ω = upperRank / m`. `BlockPermutationRankUniformity.lean:228-334` has `h_no_ties`; `ToroidalShiftBootstrap.lean:1545-1685` has `h_no_ties` and `hBpos`. The scratch's `Exchangeable` (full permutation invariance) implies the library's `hSwap` (transpositions), so a wrapper is straightforward. | Preferred: keep `card_filter_upperRank_le` as the paper-facing counting proof, replace the main proof with a short wrapper around `tuplePValue_size_control_of_swap_invariant`, and cite the library theorem. If self-containment is required, say so explicitly and add a drift check between the scratch copy and the SteinGate source. Do not try to replace the tie-tolerant core with either `rank_uniform_*` theorem; they are no-ties only. |
| `hg-tractability-r1-08` | nit | `paper/main.tex:688-691`; `analysis/lean/Rank.lean:230-236`; `analysis/pathwise_conformal_proof.tex:94-103`, `317-329` | The paper's Lemma A.1 says `P{p_a(X) ≤ u} ≤ u` for **every real** `u`. That is false for `u < 0` (the left side is 0, the right side is negative). The Lean theorem correctly assumes `0 ≤ α`; the note's table calls it "Same result". A literal formalization of the paper's statement would fail, so the paper's domain should be corrected. | `paper/main.tex:688-691`: "Then for every real \(u\), ... ≤ \(u\)." `Rank.lean:230-236`: `(α : ℝ) (hα : 0 ≤ α)`. The note's theorem (`pathwise_conformal_proof.tex:94-103`) is stated for `k ∈ {0,...,n}` and `α ∈ [0,1]`. | Change the paper to "for every `u ≥ 0`" (or `u ∈ [0,1]`); update the note's table to "same for `u ≥ 0`". This is a one-line paper fix, not a Lean change. |
| `hg-tractability-r1-09` | nit | `paper/main.tex:740-745`; `analysis/lean/Pathwise.lean:20-24`; `analysis/pathwise_conformal_proof.tex:424-429` | The paper's `-∞` conventions (empty route, all-failure route, calibration paths that are all-failure) are not modeled. The Lean `pathP` is `ℝ`-valued and `n`-coordinate; it cannot represent `M_π = -∞` or the `p = 1` edge case. The note's "What is formalized, and what is not" mentions "the policy path `M_t`" but not this specific convention. This is a definitional edge case, not a probabilistic gap; the core containment is unaffected when all scores are real. | `paper/main.tex:740-745` defines `M_π = -∞`, `p^{path} = 1` for all-failure routes, and the `ind{-∞ ≥ -∞} = 1` case. `Pathwise.lean:23-24` uses `ℝ`; there is no `WithBot ℝ` or `EReal` definition. | Do not formalize `WithBot ℝ` unless the all-failure claim is load-bearing; add one sentence to the note: "The Lean model is real-valued; the `-∞`/empty-route conventions of Appendix A.3 are handled by the paper's definitions and are not formalized." If desired, a small `WithBot ℝ` version of `rankAt`/`pathP` is a medium-effort extension. |
| `hg-tractability-r1-10` | nit | `analysis/pathwise_conformal_proof.tex:331-335`; `analysis/README.md:65-67`; `paper/main.tex:432-437` | The note says "The only proof-level gap is the tie argument in Lemma A.1", but Proposition 2's proof also needs the freezing/conditional-exchangeability justification; the note's own Remark 5.2 (`:279-292`) and the technical review's T7 call this out. The note classifies the freezing as "presentation-level", which understates a missing step in the proof of the terminal rank's super-uniformity. The Lean artifact has no freezing lemma, so this is not merely editorial. | `pathwise_conformal_proof.tex:331-335`: "The only proof-level gap is the tie argument in Lemma A.1. The only presentation-level gap is that Proposition 2's proof does not spell out the conditional exchangeability..." `paper/main.tex:435-437`: "The complete-path scores ... are exchangeable." Technical review T7 (`review-2026-11-03-164202.tex:209-228`) says the proof does not connect the freezing to Assumption 1. | Change to: "The only gap in Lemma A.1 is the tie argument; Proposition 2 additionally needs the freezing sentence supplied in Remark 5.2, which the Lean artifact does not yet formalize." This aligns the note with T7 and the Lean scope. |
| `hg-tractability-r1-11` | major | `paper/main.tex:695-708`; `analysis/pathwise_conformal_proof.tex:167-176`, `331-335` | The paper's Lemma A.1 proof has a second gap, independent of ties: it says "for any fixed real z, the rank of z ... is uniformly distributed". That is false. For a fixed threshold `z`, `R(z) = 1 + sum_i 1{V_i > z}` is a binomial-type count, not uniform; as `z → +∞`, `R(z) = 1` almost surely. The uniform object is the rank of the random test coordinate `V_0`, which is what the note's `R_0` and the Lean `upperRank V 0` formalize. The note's Remark 2.1 only flags the tie argument, and the later summary (`pathwise_conformal_proof.tex:331-335`) says "the only proof-level gap is the tie argument", so both miss this quantifier error. The technical review's T6 (`review-2026-11-03-164202.tex:185-208`) repeats the tie-only framing. | `paper/main.tex:696`: "For any fixed real z, the rank of z ... is a uniformly distributed element of {1,...,m+1} whenever the V_i are almost surely distinct." `paper/main.tex:695-699` defines `R(z) = 1 + sum_{i=0}^m 1{V_i > z}`. The note's Theorem 1 (`pathwise_conformal_proof.tex:94-103`) defines `R_i = #{j : V_j ≥ V_i}` and proves the coordinate-rank bound; it never states the fixed-`z` claim. The Lean `upperRank V 0` is the coordinate rank. | Add a sentence to Remark 2.1: "The manuscript's 'for any fixed z' is also a quantifier error: the uniform rank is the rank of the random test coordinate `V_0`, not of an arbitrary fixed threshold. The proof above uses the coordinate rank." Update the paper's Lemma A.1 proof accordingly. The Lean theorem already states the correct version; no Lean change is needed. |

## Three next lemmas

The three highest-leverage additions, in order. Each is a small, self-contained file or a short addition to the current scratch.

### P1 — `upperRank_eq_one_add_calibration` (easy, ~10 lines)

Closes the exact p-value identity. This is the cheapest finding in the report and the one a referee will look for first.

```lean
/-- The paper's p-value identity: with `n = m + 1`, the upper rank of the
test coordinate is one plus the number of calibration scores at least as
large as the test score. -/
theorem upperRank_eq_one_add_calibration {m : ℕ} (V : Fin (m + 1) → ℝ) :
    upperRank V 0
      = 1 + (Finset.univ.filter (fun i : Fin m => V i.succ ≥ V 0)).card := by
  rw [upperRank, Finset.card_eq_sum_ones, Finset.sum_filter, Fin.sum_univ_succ]
  simp [Finset.sum_boole]
```

*Sketch:* write the filtered cardinality as a sum of indicators over `Fin (m+1)`, split off coordinate `0` with `Fin.sum_univ_succ`, simplify the `0` term to `1`, and identify the `succ` sum with the calibration filter. If `simp` does not close the last step, `rw [Finset.sum_boole]` after `Fin.sum_univ_succ` is the fallback.

### P2 — `exchangeable_comp` (easy, ~15 lines)

Closes the deterministic half of the freezing lemma. This is the mathematical bridge from the paper's document-level Assumption 1 to the score-level `h_exch` that every Lean theorem currently assumes.

```lean
/-- Freezing, deterministic form: a fixed measurable score map applied
coordinatewise to an exchangeable document tuple is exchangeable. -/
theorem exchangeable_comp
    {D : Type*} [MeasurableSpace D]
    (P : Measure Ω) [IsProbabilityMeasure P]
    (H : Fin n → Ω → D) (hH : ∀ i, Measurable (H i))
    (h_exch : ∀ π : Equiv.Perm (Fin n),
      P.map (fun ω => fun i => H (π i) ω) = P.map (fun ω => fun i => H i ω))
    (f : D → ℝ) (hf : Measurable f) :
    Exchangeable P (fun i ω => f (H i ω)) := by
  intro π
  have hF : Measurable (fun h : Fin n → D => fun i => f (h i)) :=
    measurable_pi_lambda _ (fun i => hf.comp (measurable_pi_apply i))
  calc
    P.map (fun ω => fun i => f (H (π i) ω))
        = (P.map (fun ω => fun i => H (π i) ω)).map
            (fun h : Fin n → D => fun i => f (h i)) := by
          rw [Measure.map_map hF (measurable_pi_lambda _ (fun i => hH (π i)))]
          rfl
    _ = (P.map (fun ω => fun i => H i ω)).map
            (fun h : Fin n → D => fun i => f (h i)) := by rw [h_exch π]
    _ = P.map (fun ω => fun i => f (H i ω)) := by
          rw [Measure.map_map hF (measurable_pi_lambda _ hH)]
          rfl
```

*Sketch:* push the exchangeable document law through the measurable coordinatewise map `h ↦ fun i => f (h i)` using `Measure.map_map`, rewrite the middle map with `h_exch π`, and fold the composition back. The full conditional-on-`D_dev` version needs a `ProbabilityTheory.Kernel` model; the deterministic statement above is the part that carries the mathematical content.

### P3 — `runningMax` + `pathwise_runningMax_superuniform` (easy, ~30 lines)

Closes the paper's actual `M_{π,t}` object. The existing `pathwise_rank_superuniform` is more general, so this is a definitional wrapper plus one `Finset.sup'_le` application; no new probability.

```lean
/-- The running maximum of a finite score path through index `t`. -/
noncomputable def runningMax {Ω : Type*} {T : ℕ} (g : Fin T → Ω → ℝ)
    (t : Fin T) (ω : Ω) : ℝ :=
  Finset.sup' (Finset.univ.filter (fun s : Fin T => s ≤ t)) ⟨t, by simp⟩
    (fun s => g s ω)

/-- Construction B with the paper's actual running maximum: if the terminal
score dominates every path score, the running-max p-value controls the
any-prefix alert probability. -/
theorem pathwise_runningMax_superuniform
    {T : ℕ} [NeZero T]
    (P : Measure Ω) [IsProbabilityMeasure P]
    (V : Fin n → Ω → ℝ) (hV : ∀ i, Measurable (V i))
    (h_exch : Exchangeable P V)
    (g : Fin T → Ω → ℝ) (hg : ∀ t ω, g t ω ≤ V 0 ω)
    (α : ℝ) (hα : 0 ≤ α) :
    P {ω | ∃ t : Fin T, pathP (fun j => V j ω) (runningMax g t ω) ≤ α}
      ≤ ENNReal.ofReal α := by
  apply pathwise_rank_superuniform P V hV h_exch
    (fun t ω => runningMax g t ω) ?_ α hα
  intro t ω
  exact Finset.sup'_le ⟨t, by simp⟩ (fun s => g s ω) (fun s _ => hg s ω)
```

*Sketch:* define the prefix max with `Finset.sup'`, prove it is at most `V 0` by `Finset.sup'_le` and the pointwise hypothesis `hg`, then apply `pathwise_rank_superuniform`. `[NeZero T]` should supply `Nonempty (Fin T)`; if instance search does not find it, provide `⟨⟨0, Nat.pos_of_ne_zero (NeZero.ne T)⟩⟩`. For the paper's definitional identity `V 0 = M_π` (the full-path max), add a second lemma `runningMax_last_eq_sup` and instantiate `hg` with `Finset.le_sup'`; the validity theorem above does not need it.

### Optional P4 — `rank_superuniform_hypothesis_necessary` (easy, ~30 lines, low priority)

This is candidate 3 from the brief. It is easy, but it does not advance Propositions 1–2; it only shows the exchangeability hypothesis is not removable. Do it only if the note wants a sharpness remark.

```lean
/-- Exchangeability is not removable: a two-point Dirac law with the test
coordinate strictly largest violates the rank bound. -/
theorem rank_superuniform_hypothesis_necessary :
    ∃ (P : Measure Unit) (_ : IsProbabilityMeasure P) (V : Fin 2 → Unit → ℝ),
      (∀ i, Measurable (V i)) ∧ ¬ Exchangeable P V ∧
      ¬ P {ω | upperRank (fun j => V j ω) 0 ≤ 1} ≤ (1 : ENNReal) / 2 := by
  let V : Fin 2 → Unit → ℝ := fun i _ => if i = 0 then 1 else 0
  refine ⟨Measure.dirac (), inferInstance, V, ?_, ?_, ?_⟩
  · intro i; measurability
  · intro h
    have h1 := upperRank_event_prob_eq (Measure.dirac ()) V (by intro i; measurability) h 1 1
    simp [V, upperRank] at h1
  · simp [V, upperRank]
```

*Sketch:* on `Unit` with `P = dirac ()`, set `V 0 = 1` and `V 1 = 0`; then `R_0 = 1` and `R_1 = 2`, so the bound fails at `k = 1`, and exchangeability would force `P{R_1 ≤ 1} = P{R_0 ≤ 1}`, i.e. `0 = 1`.

## Critical path to Propositions 1–2

| Step | Paper object | Lean work | Effort | Needed for |
|---|---|---|---|---|
| 1 | Exact `p_a` identity | P1 | easy | Proposition 1, exact statement |
| 2 | Frozen score map | P2 | easy | Proposition 2, Assumption 1 bridge |
| 3 | `M_{π,t}` running max | P3 | easy | Proposition 2, exact statement |
| 4 | `M_π` complete-path max | treat `M_π` as a fixed measurable `D → ℝ`; apply P2 | easy | Proposition 2, validity |
| 4b | policy path / transformed scores | model the route and `g_a`; full-path `Finset.sup'` | medium | Proposition 2, faithful path model |
| 5 | Conditional-on-`D_dev` | `ProbabilityTheory.Kernel` / regular conditional probability | hard | Propositions 1–2 as literally stated |
| 6 | `-∞` / empty / all-failure | `WithBot ℝ` or `EReal` | medium | Proposition 2, edge cases |
| 7 | Score maps `S_a` | assume measurable; no detector formalization | out of scope | — |
| 8 | Empirical claims | none | out of scope | — |

The validity critical path is 1 → 2 → 3 → 4, and all four are easy if `M_π` is taken as a fixed measurable score of the document. Step 4b is a faithful model of the policy route and its transformed scores; it is medium effort, but the validity theorem does not need it. Step 5 is on the critical path only if "as stated" includes the conditional-on-`D_dev` quantifier; that is the expensive item and the one I would not build. Step 6 is a definitional edge case and can be handled by a scope sentence.

## What is not worth formalizing

- **Specific score functions / detector implementations.** The validity proof needs only measurability and the `≥` orientation. Formalizing the likelihood, rank, log-rank, or stylometric scores would add code, not validity.
- **The text-sampling design, tokenization, and document model.** Assumption 1 is the abstraction; a formal document model would be a data-pipeline project with no new probability.
- **The calibration split and development separation** beyond the exchangeability hypothesis. These are design assumptions, not theorems; the Lean code already takes their output as `h_exch`.
- **The empirical claims** (FPR, power, cost, the RAID/DetectRL/RealDet pilot). They are data-dependent and belong to the technical review, not to Lean.
- **The `-∞` conventions** in Appendix A.3. The math is trivial (`p = 1`, no alert); a scope sentence is cheaper than `WithBot ℝ`.
- **The conditional-on-`D_dev` quantifier.** The fixed-design theorem is the mathematical content; the conditional version is a routine disintegration that costs a kernel model. State the scope, do not build it.
- **The calibration-resolution arithmetic** (`m ≥ 1599`, `m ≥ 15999`). `norm_num` could check it, but it is not a validity theorem.
- **The Dirac counterexample (P4).** Easy, but it only demonstrates sharpness; it is not on the path to Propositions 1–2.
- **Adapting `rank_uniform_of_group_exchangeable` or `rank_uniform_of_exchangeable_continuous`.** Both require a.s. no ties and give exact uniformity; neither can replace the tie-tolerant core.

## Reuse analysis

`rank_uniform_of_group_exchangeable` (`BlockPermutationRankUniformity.lean:228-334`) requires a finite group `G`, translation invariance of the joint law, a.s. no ties, measurability of every coordinate, and `k < |G|`; it concludes `P(rank = k+1) = 1/|G|`. It is the right tool for a group-orbit permutation test, not for the paper's `m+1`-coordinate conformal rank. Instantiating `G := Equiv.Perm (Fin n)` with `Φ σ := V (σ 0)` would make each coordinate appear `(n-1)!` times, so the rank would be scaled by `(n-1)!`; that is not the paper's p-value. It also cannot handle ties. **Not a replacement.**

`rank_uniform_of_exchangeable_continuous` (`ToroidalShiftBootstrap.lean:1545-1685`) requires `Fin (B+1)`-indexed swap invariance, a.s. no ties, `B > 0`, and measurability; it concludes `ToroidallyExchangeable`, i.e. exact uniformity. It is closer in indexing but still no-ties only. **Not a replacement** for the tie-tolerant lemma; it could serve as a no-ties sanity check.

`tuplePValue_size_control_of_swap_invariant` (`ExchangeableTupleTieRobust.lean:125-299`) is the actual duplicate: same upper-rank p-value, same first-moment argument, tie-robust, swap-invariance (weaker than full permutation invariance), and `a ∈ [0,1]`. **This is the one to reuse** if you are willing to depend on `SteinGate.Spatial`. The scratch's `Exchangeable` implies the library's `hSwap`, so a wrapper is short. The trade-off is coupling: the paper artifact would inherit `SteinGate.Spatial`'s import graph, and its axiom audit would need to cover the imported theorem too. Since `build.sh` already depends on SteinGate's `lake env`, the coupling is not new; the duplication is the weaker choice for maintenance. If the artifact is meant to be a self-contained pedagogical scratch, keep the proof but say explicitly that it duplicates the library theorem and add a drift check.

## Reproducibility: minimal vs robust

**Minimal (recommended).** Add `analysis/lean/lean-toolchain` with `leanprover/lean4:v4.34.0-rc2`; add `STEINGATE_REV` and `MATHLIB_REV` to `README.md`; make `build.sh` read `lake-manifest.json`, compare the Mathlib `rev` to `bbcd1968ee6950abe88b85dba6995da346c4b2a8`, print both hashes, and fail on mismatch. Keep the borrowed build. Add the audit gate from finding 2.

**Robust.** Add a standalone `lakefile.toml`, `lake-manifest.json`, and `lean-toolchain` under `analysis/lean`, with Mathlib pinned to the same rev and a `lake exe cache get` step. This removes the sibling-path dependency but creates a second Lake package and a second Mathlib build; only worth it if the artifact is meant to be archived independently of SteinGate.

**What not to do.** Do not add a `lakefile.toml` without `lake-manifest.json`; Lake will resolve the newest Mathlib and the build will drift silently. Do not rely on the note's `v4.34.0-rc2` string as the Mathlib pin; it is the Lean toolchain.

**Provenance nit.** The `Rank.lean` header (`lines 1-8`) still says the file is "deliberately placed under `tmp_scratch/` (gitignored)", but this is the paper-project copy. Update the header to say it is the paper-project copy and that `Project SteinGate/tmp_scratch/aidetector/` is the original compile location.

## Scope honesty

The note's abstract and "What is formalized, and what is not" are accurate: the Lean code checks the combinatorial, measure-theoretic, and order-theoretic core, not the applied statistics. `ARTIFACT.md` "What the artifact does not claim" is also accurate. The paper does not mention Lean at all (no `Lean` or `formaliz` occurrence in `paper/main.tex`), so the manuscript itself does not overclaim.

The overclaim risk is confined to two places: (i) the note's mapping table says Proposition 1 is the "same result" as `constructionA_superuniform`, but the Lean theorem is marginal/fixed-design and the paper's proposition is conditional on `D_dev`; (ii) the note says the only proof-level gap is the tie argument, while the paper's fixed-threshold uniformity sentence is a second proof-level error (finding 11) and Proposition 2's freezing step is a missing justification (the note's Remark 5.2 supplies it in prose; the Lean code does not). The strongest honest phrasing is: "Lean verifies the fixed-design core — the tie-tolerant rank lemma, the weighted union bound, and the order-theoretic containment. It does not verify the conditional-on-development quantifier, the frozen-policy composition, the running-max definition, or the `-∞` conventions."
