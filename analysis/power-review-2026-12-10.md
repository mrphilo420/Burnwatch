# Power review and proof check — 2026-12-10

**Scope.** Improve the power of Constructions A, B, and Simes without changing
the exchangeability assumptions; check the Lean core with the mathematical-prover
discipline.

## Implemented changes

### 0. Focused Construction A (opt-in)
`--sparse-a` (or `C.USE_SPARSE_A=True`) replaces the equal-weight maximal
active subset with one development-frozen action, `ll@1024`, at weight 1. The
rank cutoff becomes `floor(alpha*(m+1))` instead of
`floor(alpha*(m+1)/k)`. This is the exact arithmetic improvement the review
identified; validity is the existing single-action union-bound case and needs
no new theorem. The default remains equal-weight until a paired benchmark is
run. Tests cover the plan and weight vector.

### 1. Turnitout evasion layer (new detector)
`turnitout_layer.py` inverts the public rule catalog of Turnitout Humanizer:
unedited AI/business phrases, rare-synonym substitutions, hedge/discourse
clusters, determiner and structural rewrites, invisible/look-alike Unicode, and
supporting rhythm/compression metrics. It is registered as a separate
`turnitout` action in `conformal.DETECTORS` and `DEFAULT_ROUTE`, so it joins
A/Simes/B. The base stop-slop score and `SLOP_VERSION` are unchanged.

**Assessment.** The layer is an additional surface signal, not a calibrated
authorship probability. In the current gpt2/realdet calibration its max-share
contribution is **0.85%** (`turnitout@1024`), so it is rarely the bottleneck for
Construction B. It grows the family from K=16 to K=20, which increases the
multiple-testing burden for A/Simes. A paired power benchmark is still needed
before claiming a net power gain; the action is best treated as an optional
extension until that benchmark exists.

### 2. Mondrian length-stratified Construction B (opt-in)
`build_calibration(..., mondrian=True)` stores word-count strata (`<=128`,
`129–512`, `>512`) for the calibration documents. `screen_b(..., mondrian=True)`
uses the within-stratum conformal rank and reports `stratum`, `m_stratum`, and
`stratum_fallback`; sparse strata fall back to the pooled table with an explicit
flag. Validity is the standard group-conditional (Mondrian) conformal statement
under within-stratum exchangeability. The default remains pooled.

**Assessment.** This is the most defensible power/coverage improvement for
length-shifted data: it conditions the reference set on a pre-score stratum and
can restore coverage where the pooled table is dominated by a different length
regime. It requires a bundle built with `--mondrian`; the current production
cache is pooled.

### 3. Simes refinement in the manuscript
`paper/main.tex` now states the Simes/Benjamini–Yekutieli refinement, its
single-document global-null reading, and the corrected resolution floor. The
code path already existed; the manuscript now matches it.

### 4. Manuscript corrections
The paper revision includes the corrected Lemma A.1 quantifier (`u in [0,1]`),
the conditional-exchangeability sentence in Construction B, a data-integrity
audit of the historical pilot, and the RQ1–RQ4 closure. These are textual and
proof-exposition changes; they do not alter the deployed score map except for
the new turnitout action.

## Measured variant check (held-out RealDet, n=50/class)

Matched RealDet benchmark, GPT-2, m=4000, held-out human and AI documents.
Rates are alerts/50; 95% Wilson intervals are in the paper's Table 3.

| Construction | α | Human | AI | Mean tokens | Savings |
|---|---:|---:|---:|---:|---:|
| A | 0.01 | 0/50 | 6/50 | 299 | 1% |
| A_sparse | 0.01 | 0/50 | 9/50 | 303 | 0% |
| A | 0.05 | 0/50 | 11/50 | 288 | 4% |
| A_sparse | 0.05 | 0/50 | 22/50 | 303 | 0% |
| A | 0.10 | 1/50 | 15/50 | 284 | 5% |
| A_sparse | 0.10 | 0/50 | 33/50 | 303 | 0% |
| B | 0.01 | 0/50 | 24/50 | 247 | 15% |
| B_full | 0.01 | 0/50 | 7/50 | 247 | 15% |
| B | 0.05 | 2/50 | 34/50 | 239 | 17% |
| B_full | 0.05 | 0/50 | 27/50 | 247 | 15% |
| B | 0.10 | 3/50 | 42/50 | 203 | 26% |
| B_full | 0.10 | 1/50 | 31/50 | 247 | 15% |

Paired B-vs-fixed: cost ratios 0.816/0.790/0.669 and power differences
+0.18/+0.14/+0.08 with lower bounds +0.034/+0.007/−0.012 at α=.01/.05/.10.
B meets the joint criterion at α=.05 and .10; at α=.01 the cost saving is
18.4%, below the 20% limb. Focused A improves power by +0.06/+0.22/+0.36
(lower bounds −0.013/+0.112/+0.238) at cost ratios 1.01/1.05/1.06.
The B human counts exceed nominal at α=.05 and .10; intervals include α, so
this is a warning, not a validity failure.

## Proof check

Command:

```bash
cd analysis/lean
./build.sh
```

Result after updating the pins to the current SteinGate/Mathlib checkout and
replacing the deprecated `measurable_pi_lambda` with `Measurable.of_eval`:

- Lean toolchain: `leanprover/lean4:v4.36.0`
- SteinGate: `a80957bc2ee31fc4687393513dfc06767c8e2d6a`
- Mathlib: `fc4f59e577feb1a4956671bc04ac18aaaf8cd842`
- **14 audited declarations** depend only on
  `[propext, Classical.choice, Quot.sound]`.
- **Axiom audit passed.**

Verified declarations include the tie-tolerant rank lemma, the weighted union
bound, Construction A, the path containment, the running maximum, the exact
paper p-value identity, the freezing lemma, and the sharpness example.

**Not formalized.** The Simes/Benjamini–Yekutieli refinement and the Mondrian
stratum theorem are paper-level/standard results, not new Lean declarations.
No claim of kernel verification is made for them. The pilot's empirical claims
remain unverified and are explicitly labeled a dry run in the manuscript.

## Open item

Run a paired A/Simes/B benchmark with and without the turnitout action, and
with pooled versus Mondrian calibration, before claiming a measured power gain.
