# Analytical proof and review package

This directory contains the standalone analytical proof for the paper
`paper/main.tex` (the AI-text-detection proposal). The proof is a tie-tolerant
version of the paper's two validity constructions, with the Lean 4 core
described in the PDF.

## Files

| File | What it is |
|---|---|
| `pathwise_conformal_proof.tex` | Analytical proof source |
| `pathwise_conformal_proof.pdf` | Compiled proof (11 pages) |
| `website-audit-2026-11-03.md` | Burnwatch UI/API audit (navigation, gates, Simes, audit log) |
| `architecture-review-2026-11-04.md` | Goldfish architecture review and implemented modular-monolith hardening |
| `power-review-2026-12-10.md` | Power review, Turnitout/Mondrian additions, and Lean proof audit |
| `lean/REUSE.md` | Reusable PaperLib Lean modules for conformal rank, Simes, Mondrian, Bonferroni, and audit bounds |
| `arxiv-benchmark-research-2026-12-10.md` | Targeted arXiv scan for benchmark design and calibration |
| `corpus-candidates-2026-12-10.md` | Online availability/license check for candidate corpora |
| `website-screenshots/` | Screenshots from the UI audit |

The reviews cover the pre-revision `paper/main.tex` (before the 4 November
2026 revision). The revision is now in `paper/main.tex`/`paper/main.pdf`; it
retitles the paper, corrects the Lemma A.1 proof, adds the data-integrity audit,
and adds the Simes refinement. `Conformal_v2.pdf` is the authoritative 36-page
manuscript and includes a Simes path (Proposition 4.8) and a different section
structure; the website audit flags that divergence (W6). Re-run the reviews
against the revised `paper/main.tex` and `Conformal_v2.pdf` before treating them
as a review of the current authoritative version.

The paper reviews are in the SteinGate project, following that project's
`paper-review` and `hourglass-paper-writer` conventions. Paths below are
relative to this project's parent directory:

| File | What it is |
|---|---|
| `../Project SteinGate/paper-reviews/review-2026-11-03-164202.tex` | Technical/editorial review (compileable) |
| `../Project SteinGate/paper-reviews/review-2026-11-03-164202.pdf` | Compiled review |
| `../Project SteinGate/paper-reviews/hourglass-review-2026-11-03-164202.md` | Hourglass structure review |

## Lean 4 sources

The Lean files live in this paper project:

```
analysis/lean/
  Rank.lean        -- tie-tolerant rank lemma, exact p-value identity,
                      freezing lemma, necessity example
  Pathwise.lean    -- finite measurable path containment, outer-measure form,
                      running maximum, weighted union bound, Construction A
  Main.lean        -- #print axioms audit
  lean-toolchain   -- pinned Lean toolchain
  build.sh         -- build, provenance check, and audit gate
```

The original compile environment remains the gitignored SteinGate scratch
(`../Project SteinGate/tmp_scratch/aidetector/`); the local `build.sh` borrows
that toolchain and Mathlib, so it does not create a second Mathlib build.

Build and audit:

```bash
cd analysis/lean
./build.sh
```

Set `STEINGATE_ROOT` if the SteinGate checkout is not at the default sibling
path. The build pins the Lean toolchain (`leanprover/lean4:v4.34.0-rc2`), the
SteinGate commit (`b0da94c811c671bd2ced564ef30f87ab7c808e40`), and the Mathlib
revision (`bbcd1968ee6950abe88b85dba6995da346c4b2a8`), and fails on drift. The
audit gate asserts that every audited declaration depends only on
`[propext, Classical.choice, Quot.sound]` and that no `sorry`, `admit`,
`native_decide`, `sorryAx`, or new `axiom` appears.

## What the proof establishes

1. **Tie-tolerant rank lemma.** For exchangeable \(V_0,\ldots,V_m\) and
   \(R_i=\#\{j:V_j\ge V_i\}\), \(\mathbb P(R_0\le k)\le k/(m+1)\) for
   \(0\le k\le m+1\), hence \(\mathbb P(R_0/(m+1)\le\alpha)\le\alpha\) for
   \(\alpha\in[0,1]\).
2. **Construction A.** Weighted Bonferroni over a fixed registered family of
   conformal ranks controls the any-alert probability at \(\alpha\in[0,1]\),
   with arbitrary dependence between actions. The executed subset may be
   data-dependent; the family and weights are development-frozen.
3. **Construction B.** If every partial maximum is pointwise below the terminal
   complete-path maximum, the pathwise p-value is super-uniform over a finite
   measurable inspection path; the any-prefix alert probability is at most
   \(\alpha\).

The proof also diagnoses the manuscript's Lemma A.1. It has **two** proof-level
gaps, not one: (a) the fixed-threshold uniformity claim is false—the uniform
rank is that of the random test value \(V_0\), not of a fixed \(z\); and (b) the
tie argument is asserted, not proved. In addition, the lemma's "for every real
\(u\)" must be restricted to \(u\in[0,1]\). The counting argument in Theorem 1
replaces both the false sentence and the missing tie step.

Proposition 2's freezing condition is a presentation gap: the proposition
statement already includes the measurable complete-path score, the finite
horizon, and the development-frozen policy, but the proof does not spell out the
conditional exchangeability sentence. The note supplies it and proves the
deterministic half in Lean.

## What the proof does not cover

The Lean code takes score-level exchangeability as a hypothesis: it does not
formalize the text-sampling design, the specific detector scores, the
calibration split, the conditional-on-development mixture, or the empirical
claims. The Lean path theorem is real-valued and finite; the manuscript's
\(-\infty\) failure, empty-route, and all-failure conventions are boundary cases
handled in the paper's Appendix A.3 and are not formalized.

The proof is a validity audit of the core. It is not a validation of the
detector or the pilot. The pilot's RAID/DetectRL evaluation texts are
JSON-wrapped by the loader, the human evaluation set overlaps the
development/calibration pool, and the cost endpoint is AI-side; the 14/18 count
is not a measurement on the intended corpora and should not be cited until the
pilot is regenerated. Those defects are the technical review's subject, not this
proof's.
