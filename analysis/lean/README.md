# Lean 4 sources for the pathwise-conformal proof

> **What this does not verify.** The Lean code checks the rank lemma, the exact
> p-value identity, the deterministic half of the freezing lemma, the weighted
> union bound, the finite measurable path containment, and the running-max
> corollary under an assumed exchangeability hypothesis. It does **not** verify
> the text-sampling design, the detector scores, the calibration split, the
> conditional-on-development quantifier, the policy and its `-∞` conventions, or
> any empirical claim. Do not cite it as "Lean-verified AI detection"; cite it as
> "Lean-checked core under Assumption 1." The axiom audit is now a build gate
> (`build.sh` fails on a non-standard axiom set or a forbidden proof escape).

These are the sources for the analytical note `../pathwise_conformal_proof.tex`.
They were developed and compiled in the SteinGate scratch
(`Project SteinGate/tmp_scratch/aidetector/`) against the project's pinned
Mathlib; this directory is the paper-project copy.

## Files

| File | Contents |
|---|---|
| `Rank.lean` | Tie-tolerant rank lemma, exact p-value identity, freezing lemma, necessity example |
| `Pathwise.lean` | Finite measurable path containment, outer-measure form, running maximum, weighted union bound, Construction A, data-dependent executed-subset containment |
| `Main.lean` | `#print axioms` audit |
| `lean-toolchain` | Pinned Lean toolchain |
| `build.sh` | Build, provenance check, and audit gate |

## Reproducibility pins

| Item | Value |
|---|---|
| Lean toolchain | `leanprover/lean4:v4.36.0` |
| SteinGate commit | `a80957bc2ee31fc4687393513dfc06767c8e2d6a` |
| Mathlib revision | `fc4f59e577feb1a4956671bc04ac18aaaf8cd842` |

`build.sh` reads `lean-toolchain` and `lake-manifest.json` from the SteinGate
checkout, compares the toolchain, the SteinGate commit, and the Mathlib
revision against the values above, and fails on drift. Set
`ALLOW_MATHLIB_DRIFT=1` only after auditing a deliberate upgrade.

## Build

The script borrows the Lean toolchain and Mathlib oleans from the SteinGate
checkout, so it does not create a second Mathlib build.

```bash
cd analysis/lean
./build.sh
```

If SteinGate is not at the default sibling path, set `STEINGATE_ROOT`:

```bash
STEINGATE_ROOT="/path/to/Project SteinGate" ./build.sh
```

The script compiles the three modules, tees the audit to
`.build/audit.log`, asserts the six headline declarations and every other
audited declaration depend only on

```
[propext, Classical.choice, Quot.sound]
```

and fails if `sorryAx`, `Lean.trustCompiler`, `sorry`, `admit`,
`native_decide`, or a new `axiom` declaration appears. It also asserts that at
least fourteen audit lines were produced, so a deleted `#print axioms` is
caught.

## What is checked

The Lean code formalizes the fixed-design core:

- the deterministic counting bound \(|S|\le k\);
- the exchangeability-to-uniform-rank step;
- the first-moment identity \(n\,\mathbb P(R_0\le k)=\mathbb E|S|\le k\);
- the real-level p-value bound \(p=R_0/n\);
- the exact paper p-value identity
  `upperRank v 0 = 1 + #{calibration coordinates ≥ v 0}` for `Fin (m+1)`;
- the deterministic freezing lemma: a fixed measurable score map applied
  coordinatewise to an exchangeable document tuple is exchangeable;
- the Dirac necessity example (the bound fails without exchangeability);
- the finite-path containment with measurable thresholds, plus an explicit
  outer-measure form for arbitrary index sets;
- the manuscript's running maximum `M_{pi,t}` and its super-uniformity
  corollary;
- the weighted union bound and the Construction A combination.

The tie-tolerant counting proof and first-moment argument duplicate, in
self-contained form, the SteinGate library theorem
`SteinGate.Spatial.ExchangeableTupleTieRobust.tuplePValue_size_control_of_swap_invariant`
(the library version assumes only swap invariance). They are kept here so the
paper's audit is readable without importing `SteinGate.Spatial`; the new content
is the exact p-value identity, the freezing lemma, the path modules, and the
necessity example.

## What is not formalized

The code does not formalize the document/token model, the specific detector
scores, the calibration split, the conditional-on-\(D_{\rm dev}\) mixture
(proved in prose), the policy route beyond the running maximum, the
`-∞`/empty-route/all-failure conventions of the manuscript's Appendix A.3, or
the empirical claims. Those remain in the analytical note and the technical
review.
