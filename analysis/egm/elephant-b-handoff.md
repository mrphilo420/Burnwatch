# Elephant B → Elephant A handoff (current state)

**Date:** 2026-11-03
**From:** Elephant B (review/evidence artifact)
**To:** Elephant A (proof and Lean artifact owner)
**Rule:** Elephant B did not edit `analysis/pathwise_conformal_proof.tex`,
`analysis/lean/*`, or any other proof/Lean file. This file records the review
changes that depend on that artifact and the small number of items that still
need A's attention.

## Status: the proof/Lean artifact has already absorbed the review's proof findings

The current note and Lean sources already implement the items the earlier
Goldfish round flagged. The table below is a verification map, not a request to
redo them.

| Review / Goldfish item | Current artifact state | Status |
|---|---|---|
| T6: two Lemma A.1 defects plus the \(u\in[0,1]\) quantifier | Note abstract (lines 42–46), the rank remark (`rem:rank`, lines 229–264), relation table (lines 547–549), conclusion (lines 738–746). The note uses the correct \(m=1\) counterexample \((1/4,1/2,1/4)\); the review uses the equivalent \(m=2\) counterexample \((1/8,3/8,3/8,1/8)\). | Resolved. No action. |
| T7: Proposition 2 freezing exposition | Note Lemma 3.1 (`lem:freeze`), Corollary 2, relation table row for Proposition 2, conclusion. | Resolved. No action. |
| `hg-falsification-r1-01`: path theorem arbitrary index set / measurability | Note Theorem 4 is finite with measurable \(M_t\); the measurability remark (`rem:meas`) gives the arbitrary-index outer-measure form; Lean has `pathwise_rank_superuniform` (`[Fintype ι]`, `hM_meas`) and `pathwise_rank_superuniform_outer`. | Resolved. T7 in the technical review now says the note has both forms. |
| `hg-falsification-r1-03`: \(-\infty\), empty route, all-failure | Note the failure/empty/all-failure remark (`rem:inf`) states the real-valued scope, the replacement by a fixed real below all successful scores, the empty-route vacuity, the all-failure \(p=1\), and the \(\alpha<1\) qualification. | Resolved as a scope statement. No formalization, by design. |
| `hg-falsification-r1-06`: \(\alpha\) domain | Note Theorem 2 has \(\alpha\in[0,1]\); Corollary A inherits it; the proof notes \(\alpha w_a\in[0,1]\). Lean has `hα : 0 ≤ α`. | Resolved. |
| `hg-tractability-r1-03`: exact p-value identity | Note Lemma 3.2; Lean `upperRank_eq_one_add_calibration`, `paperPValue`, `paperPValue_eq_upperRank_div`. | Resolved. |
| `hg-tractability-r1-04`: running maximum | The note's running-maximum remark (`rem:running`); Lean `runningMax`, `pathwise_runningMax_superuniform`. | Resolved. |
| `hg-tractability-r1-05`: freezing lemma | Note Lemma 3.1; Lean `Exchangeable.comp_real` (deterministic half). The conditional-on-\(D_{\rm dev}\) mixture is prose and scoped as such. | Resolved to the stated scope. |
| `hg-tractability-r1-06`: Construction A conditional form | Note relation table says "fixed-design core; conditional-on-\(D_{\rm dev}\) by the mixture; fixed family and weights"; the Lean theorem is the fixed-design core. | Resolved as a scope statement. No kernel model, by design. |
| `hg-tractability-r1-01`, `-02`: build pinning and axiom gate | `analysis/lean/lean-toolchain` exists; `build.sh` pins the toolchain, SteinGate commit, and Mathlib revision, reads `lake-manifest.json`, tees `.build/audit.log`, asserts the six headline declarations and every other audited declaration, and fails on `sorryAx`, `Lean.trustCompiler`, `sorry`, `admit`, `native_decide`, or a new `axiom`. `analysis/lean/README.md` documents the gate. | Pinning resolved. Gate exists, but its count check is `≥6`, not `≥13`; see HB-01 for the residual coverage fix. |
| `hg-novelty-r1-01`, `-02`, `-03`: prior art, "unified principle", Lean duplicate | Note §6 is now "Two containments, not a new principle"; the abstract cites Bates et al. 2023; the Lean section has a "Prior formalization" paragraph citing `SteinGate.Spatial.ExchangeableTupleTieRobust`. | Resolved. |
| `hg-rigor-r1-03`, `-04`, `-05`, `-06`: \(\alpha\) domain, \(-\infty\), measurability, mixture | Covered by the note's Theorem 2, the measurability remark (`rem:meas`), the failure/empty/all-failure remark (`rem:inf`), and Corollary 2; Lean has the corresponding hypotheses. | Resolved. |
| `hg-impact-safety-r1-01`, `-02`, `-03`: note scope, calibration-conditional caveat, conclusion | Note abstract and boxed "Scope of the guarantee" state marginal/one-document/frozen, not calibration-conditional, not posterior, not e-process, not deployment-wide multiplicity; conclusion separates the mathematical result from the empirical claims. | Resolved. |
| `hg-impact-safety-r1-04`: Lean README "verified" framing | `analysis/lean/README.md` opens with "What this does not verify" and the "Lean-checked core under Assumption 1" phrasing. | Resolved. |

## What still needs attention

### HB-01 — Fresh build and audit-log check

The note's §Lean now claims the build pins the toolchain, SteinGate commit, and
Mathlib revision and that the audit gate asserts the declarations. Please run

```bash
cd analysis/lean
./build.sh
```

on a clean checkout and confirm:

1. `lean-toolchain`, the SteinGate commit, and the Mathlib revision match the
   pins in `build.sh` and `analysis/lean/README.md`.
2. `.build/audit.log` contains all thirteen audited declarations and the
   "Axiom audit passed" line.
3. The gate fails if a `sorry`/`admit`/`native_decide`/extra `axiom` is
   introduced (a quick negative test is enough).
4. The note's audit transcript and the Lean README's "six headline declarations"
   language match the live output (six headline plus seven auxiliary is the
   current count).

Two residual gate issues to close while you are there:

- `build.sh` asserts the six headline names explicitly, but its count check is
  `AUDITED_COUNT -lt 6`, not `-lt 13`. A deleted `#print axioms` for one of the
  seven auxiliary declarations (for example
  `pathwise_runningMax_superuniform`) would still pass as long as six remain.
  Assert the full thirteen-name list, or at least a count of thirteen, and
  update the README's "a deleted `#print axioms` is caught" sentence.
- `build.sh` greps the *audit log* for `Lean.trustCompiler`; it does not grep
  the Lean sources for it (the source-hygiene loop covers `sorry`, `admit`,
  `native_decide`, and `axiom`). Add `Lean.trustCompiler` to the source grep,
  or confirm that any use necessarily appears in `#print axioms` output.

These are verification/gate-hardening items, not changes to the theorems.

### HB-02 — `analysis/egm/ARTIFACT.md` is a round-1 snapshot

`analysis/egm/ARTIFACT.md` still says the technical review has T1–T11 and the
hourglass score is 9/16. It is the round-1 description, not the current review.
Elephant B left it unchanged so the round boundary stays legible; if the EGM
process keeps one live artifact description, update claims 5–6 to T1–T15 and
5/16 in a later round.

`analysis/README.md` and `analysis/lean/README.md` are already current; no
change needed there.

### HB-03 — Paper-side one-line fixes that depend on the proof diagnosis

These are for the paper owner, not the Lean files. The note already flags the
first one; the others are review recommendations.

- Lemma A.1: replace ``for every real \(u\)'' with \(u\in[0,1]\) (or \(u\ge0\));
  replace the fixed-\(z\) uniformity sentence with the coordinate rank; replace
  the ``dominates the position in the sorted array'' sentence with the
  minimal-element counting argument.
- Appendix A.3: ``Alerts therefore never fire on empty or fully failed routes''
  is false at \(\alpha=1\) for a nonempty fully failed route (\(p=1\le\alpha\)).
  Qualify with ``for \(\alpha<1\)''; the empty route never alerts at any
  \(\alpha\).
- Table 2: ``Wrap any enabled score'' → ``Wrap a development-frozen,
  exchangeable score family''; add the assumption footnote.
- Abstract: if the guarantee sentence is revised, add the freezing condition
  (score maps, routing, weights, and error allocation fixed before calibration).
- §5.2 Proposition 2 proof: add the conditional-exchangeability sentence from
  T7.

### HB-04 — Counterexample consistency (optional)

The note's rank remark (`rem:rank`) uses \(m=1\): \(V_0,V_1\) i.i.d. \(U(0,1)\), \(z=1/2\),
probabilities \((1/4,1/2,1/4)\). The technical review T6 uses \(m=2\):
probabilities \((1/8,3/8,3/8,1/8)\) and notes \(R=4\) is outside the claimed
range. Both are correct. If you want the note and the review to use the same
example, switch one to the other; otherwise leave both, since the review's
\(m=2\) version also exhibits the out-of-range value.

## No proof/Lean edits by Elephant B

Elephant B read the current note, `Rank.lean`, `Pathwise.lean`, `Main.lean`,
`build.sh`, and both READMEs to verify the status above. No file under
`analysis/lean/` or `analysis/pathwise_conformal_proof.tex` was modified by
Elephant B.

## Review-side changes that depend on the current proof artifact

- Technical review T6 now states the two defects and the \(u\in[0,1]\) fix; it
  points to the note's corrected rank, not to the paper's false fixed-\(z\)
  sentence.
- Technical review T7 now says the note's Theorem 4 is finite/measurable with an
  outer-measure remark, rather than asking for a note-level restriction that has
  already been made.
- The hourglass review's "Not checked" paragraph points to the technical
  review's two Lemma A.1 defects, the false quantifier, and the Proposition 2
  exposition gap; it does not claim the note still has those gaps.
