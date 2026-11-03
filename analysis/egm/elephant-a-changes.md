# Elephant A — round 1 disposition ledger

**Date:** 2026-11-03
**Artifact:** `analysis/pathwise_conformal_proof.tex` + `analysis/lean/{Rank,Pathwise,Main}.lean`
**Reference manuscript:** `paper/main.tex` §5, Propositions 1–2, Appendix A.1–A.5
**Inputs:** six goldfish findings in `analysis/egm/findings/`

## Verdict in one paragraph

The rank inequality, the weighted union bound, and the path containment are
mathematically sound for real-valued scores and the intended range of \(\alpha\).
The audit's original diagnosis was incomplete: the manuscript's Lemma A.1 has
**two** proof-level gaps (a false fixed-threshold uniformity claim and a missing
tie argument) plus a wrong quantifier (`u\in[0,1]`), not one tie gap. The note's
own path theorem also needed a finite-index/measurability restriction, its
weighted theorem needed `\alpha\ge0`, and its corollary needed the
conditional-to-unconditional mixture. All of those are now fixed in the note;
the Lean core has the corresponding hypotheses and five new declarations. The
remaining open items are code-level defects (`NaN`/`+inf`, weight reallocation),
paper claims outside the proof artifact, and review-file edits owned by
Elephant B.

## Disposition summary

| Disposition | Count (blockers + majors) |
|---|---|
| `fixed` | 27 |
| `contested` | 1 |
| `accepted_risk` | 15 |
| `settled` | 0 |

Total blockers + majors: 43 (5 blockers, 38 majors). `accepted_risk` means: the
finding is real, but it is outside this artifact's ownership or scope (code,
paper claims, review files); the ledger records the reason and
`elephant-a-handoff.md` carries the exact correction. `contested` means: I think
the finding's conclusion or severity is overstated, with the counterargument
given below. Several review-file items marked `accepted_risk` were subsequently
addressed by Elephant B (notably T6, T7, and the T8 abstract note); see
`elephant-b-changes.md` and the handoff.

## The twelve required fixes

| # | Required fix | Disposition | Where it landed |
|---|---|---|---|
| 1 | Diagnose Lemma A.1 correctly (fixed-threshold claim, tie argument, `u\in[0,1]`) | `fixed` | Abstract; Remark 3(a)–(c); table row "Lemma A.1"; conclusion. The note now says "two proof-level gaps, not one" in all four places. |
| 2 | Path theorem measurability | `fixed` | Theorem 10 is finite-index with measurable \(M_t\); Remark 11 states the outer-measure version for arbitrary index sets; Lean `pathwise_rank_superuniform` has `[Fintype ι]` and `∀ t, Measurable (M t)`; `pathwise_rank_superuniform_outer` is the arbitrary-index outer-measure form. |
| 3 | \(\alpha\ge0\) in the union bound | `fixed` | Theorem 7 and Corollary 8 state \(\alpha\in[0,1]\), which gives \(\alpha w_a\in[0,1]\); the proof explicitly uses \(\alpha\ge0\). Lean already had `hα`. |
| 4 | Freezing lemma | `fixed` | Lemma 4 (conditional form) and Corollary 5 proof (mixture); Lean `Exchangeable.comp_real` proves the deterministic score-transform half. The note says explicitly that the conditional mixture is prose, not Lean. |
| 5 | Exact paper p-value identity | `fixed` | Lemma 2; Lean `upperRank_eq_one_add_calibration` and `paperPValue_eq_upperRank_div` for `Fin (m+1)`. |
| 6 | Running-max wrapper | `fixed` | Remark 12; Lean `runningMax` and `pathwise_runningMax_superuniform`. |
| 7 | Necessity counterexample | `fixed` | Remark 6 (Dirac example + memorization sentence); Lean `rank_superuniform_hypothesis_necessary` on `Fin 2`/`Unit`. |
| 8 | Scope box | `fixed` | Boxed "Scope of the guarantee" and "Scope of the Lean core" after the abstract; repeated in the conclusion. Includes the paper's §5.3 disclaimer in the note's own words (no token-level e-process, no time-uniform guarantee). |
| 9 | Positioning / novelty | `fixed` | Title changed to "A proof audit, with a Lean 4 core"; abstract calls the rank inequality standard and cites Bates et al.; §2 has an explicit "Relation to existing work" paragraph (Bates et al., the manuscript's Lemma A.1, the SteinGate `ExchangeableTupleTieRobust` and `rank_uniform_*` modules); §6 renamed "Two containments, not a new principle" and demoted to an observation; the Lean section has a "Prior formalization" paragraph; bibliography added. |
| 10 | \(-\infty\) / empty-route scope | `fixed` | Remark 13; table row "Proposition 2"; §8 "What is formalized, and what is not"; Lean README. The note says the Lean code is real-valued and does not formalize Appendix A.3. |
| 11 | Reproducibility gate | `fixed` | `analysis/lean/lean-toolchain`; pins in `README.md`; `build.sh` checks toolchain/SteinGate/Mathlib revisions, tees the audit, asserts the six exact lines plus every other audited declaration, requires at least thirteen audit lines, and fails on `sorryAx`/`Lean.trustCompiler` and source `sorry`/`admit`/`native_decide`/`axiom`. |
| 12 | Comparison table and "only proof-level gap" | `fixed` | Table rewritten: "Corrected and restricted", "Same inequality for the fixed-design core", "Stronger order-theoretic core", "Same target, different terminal events"; Eq. (2) corrected to Eq. (3); two-gap diagnosis + T7 presentation gap replace "only gap". |

## Findings table — blockers and majors

| ID | Sev. | Disposition | What changed / reason |
|---|---|---|---|
| `hg-rigor-r1-01` | major | `fixed` | Remark 3(a) gives the fixed-\(z\) counterexample (\(m=1\), \(z=1/2\), probabilities \(1/4,1/2,1/4\); \(z=-1\) out of range; \(z\to\infty\) gives 1). Remark 3(b) gives the adversarial tie example (values \(\{1,2,2\}\),
\(V_0=2\)). Abstract, table, conclusion now say two gaps. |
| `hg-rigor-r1-02` | major | `fixed` | All statements are \(u\in[0,1]\) (or \(k\in\{0,\dots,n\}\)); Remark 3(c) explains \(u<0\) failure. Table no longer says "same result". |
| `hg-rigor-r1-03` | major | `fixed` | Theorem 7 and Corollary 8 add \(\alpha\in[0,1]\); the proof says the last step uses \(\alpha\ge0\). |
| `hg-rigor-r1-04` | major | `fixed` | Remark 13 states the real-valued Lean scope, the replacement of \(-\infty\) by a fixed real below all successful scores, the empty route, the all-failure \(p=1\), and the \(\alpha=1\) boundary. The note no longer claims Lean covers these. |
| `hg-rigor-r1-05` | major | `fixed` | Theorem 10 restricts to finite \(\calT\) and measurable \(M_t\); Remark 11 gives the outer-measure interpretation; Lean has both versions. |
| `hg-rigor-r1-06` | major | `fixed` | Lemma 4 supplies the freezing bridge; Corollary 5 proof conditions on \(\calD_{\rm dev}\), applies Theorem 1 to the conditional law, and integrates. Lean's `Exchangeable` remains an explicit score-level hypothesis; the note says so. |
| `hg-falsification-r1-01` | major | `fixed` | Same as `hg-rigor-r1-05`; the note explicitly says the paper's finite path is the intended instance. |
| `hg-falsification-r1-02` | major | `fixed` | Same as `hg-rigor-r1-01`/`-02`; T6 is corrected in the handoff. |
| `hg-falsification-r1-03` | major | `fixed` | Same as `hg-rigor-r1-04`; `[Nonempty ι]` removed from both Lean path theorems. |
| `hg-falsification-r1-04` | major | `accepted_risk` | `NaN`/`+inf` handling is a `conformal.py` defect, not a proof defect. It is outside this artifact and not fixed here; the handoff asks the paper owner/B to normalize non-finite scores and remove `equal_nan=True`. The note's scope box says the pilot is not validated. |
| `hg-falsification-r1-05` | major | `accepted_risk` | The code's `default_a_weights` reallocation over a caller-supplied subset is a real footgun. The note and Lean now require a fixed registered family and fixed weights (Theorem 7, Remark 9), so the theorem is not affected; the code path is out of scope and handed off. |
| `hg-falsification-r1-06` | major | `fixed` | Same as `hg-rigor-r1-03` (the finding's "Theorem 2" is the weighted union bound in the note's numbering). |
| `hg-novelty-r1-01` | major | `fixed` | §6 is now "Two containments, not a new principle"; it says the paper's Figure 2 and Appendix A.3 already state both containments and cites Koning & van Meer. No "unified principle" claim remains. |
| `hg-novelty-r1-02` | major | `fixed` | Title/subtitle no longer claim a tie-tolerant proof as a new result; abstract says the rank inequality is standard and cites Bates et al. (2023); bibliography added. |
| `hg-novelty-r1-03` | major | `fixed` | "Prior formalization" paragraph names `SteinGate.Spatial.ExchangeableTupleTieRobust.tuplePValue_size_control_of_swap_invariant`; Lean `Rank.lean` header says the counting/first-moment argument is a self-contained duplicate. The delta is stated: exact p-value identity, freezing, path modules, running max, necessity. |
| `hg-novelty-r1-04` | major | `fixed` | Same as `hg-rigor-r1-02`; T6 gets the \(u\in[0,1]\) correction in the handoff. |
| `hg-novelty-r1-05` | major | `fixed` | T7 is classified as a presentation gap in the note and handoff; the note's own measurability gap is fixed by Theorem 10/Remark 11. |
| `hg-novelty-r1-06` | major | `accepted_risk` | The hourglass waist sentence is a review-file issue owned by B. I agree the sentence should include the within-document protocol and power-cost evaluation; the handoff gives replacement wording. |
| `hg-tractability-r1-01` | blocker | `fixed` | `lean-toolchain` added; README records SteinGate commit `b0da94c8...` and Mathlib `bbcd1968...`; `build.sh` checks all three and fails on drift. |
| `hg-tractability-r1-02` | major | `fixed` | `build.sh` tees `.build/audit.log`, asserts the six exact lines, checks every audited declaration's set, requires at least six audits, and fails on `sorryAx`, `Lean.trustCompiler`, and source `sorry`/`admit`/`native_decide`/`axiom`. |
| `hg-tractability-r1-03` | major | `fixed` | Lemma 2 + Lean `upperRank_eq_one_add_calibration`, `paperPValue`, `paperPValue_eq_upperRank_div`; `pathP` docstring now says it matches the paper only for \(x\le V_0\). |
| `hg-tractability-r1-04` | major | `fixed` | Lean `runningMax` + `pathwise_runningMax_superuniform`; Remark 12 identifies it with \(M_{\pi,t}\). `[Nonempty ι]` removed. |
| `hg-tractability-r1-05` | major | `fixed` | Lemma 4 + `Exchangeable.comp_real`; the note states the deterministic/conditional split honestly. |
| `hg-tractability-r1-06` | major | `fixed` | The note now says the Lean theorem is the fixed-design core; the conditional-on-\(\calD_{\rm dev}\) form follows by the mixture (Corollary 5) and is not formalized. The table no longer says "same result". |
| `hg-tractability-r1-11` | major | `fixed` | Same as `hg-rigor-r1-01`; Remark 3 has the counterexample and the abstract/conclusion say two gaps. |
| `hg-impact-safety-r1-01` | blocker | `fixed` | Scope box after the abstract; conclusion repeats the marginal/one-document/development-frozen scope and the no-e-process/no-posterior/no-deployment-multiplicity list. |
| `hg-impact-safety-r1-02` | blocker | `fixed` | Scope box and abstract state the calibration-conditional caveat: a fixed calibration set can have conditional FPR above \(\alpha\); the theorem averages over draws. |
| `hg-impact-safety-r1-03` | major | `fixed` | Conclusion no longer leads with an unqualified endorsement; it separates the proof audit from the pilot defects (JSON-wrapped RAID/DetectRL, in-sample human evaluation, AI-side cost). |
| `hg-impact-safety-r1-04` | major | `fixed` | Lean README has a top "What this does not verify" box; the note's scope box and §8 say the same; `build.sh` now gates the audit. |
| `hg-impact-safety-r1-05` | blocker | `accepted_risk` | The 14/18 citation problem is in the review files and the paper's abstract, both outside this artifact. The note now refuses to validate the pilot. Handoff gives B the exact "remove 14/18 until regeneration" instruction. |
| `hg-impact-safety-r1-06` | major | `accepted_risk` | The missing T12 (risk/fairness/dual-use) is a review-scope issue; the note does not assess ethics. Handoff asks B to add T12 with the subitems listed in the finding. |
| `hg-impact-safety-r1-07` | major | `accepted_risk` | Base-rate/PPV and subgroup evidence are paper §8 issues, not proof-artifact issues. Handoff flags the paper paragraph; the note's "alert is a screening signal, not misconduct evidence" sentence carries the interpretive caveat. |
| `hg-impact-safety-r1-08` | major | `accepted_risk` | The hourglass score/fix order is B's file. I agree the 9/16 is a structure score, not validity; handoff records that and the evidence-first ordering. |
| `hg-impact-safety-r1-09` | major | `accepted_risk` | The paper's Table 2 "any enabled score" wording is a paper claim. The note states the fixed/frozen-score requirement; handoff gives replacement wording. |
| `hg-impact-safety-r1-11` | major | `accepted_risk` | Paper §7.1 provenance omissions are outside the proof artifact; handoff repeats the two defects that must be added. |
| `hg-impact-safety-r1-12` | major | `accepted_risk` | App privacy/audit-log issues are outside the proof artifact; handoff flags filename hashing, retention, and auth for B/paper owner. |
| `hg-impact-safety-r1-13` | major | `accepted_risk` | The "derived numbers" extension of T1 is review/paper scope. The note does not quote any pilot number as validated; handoff asks B to extend T1 to the RQ1 FPR, 73% futility, and DetectRL length claims. |
| `hg-evidence-r1-01` | blocker | `contested` | The 9/16 total is a holistic structure score, not an anchor sum; the finding's arithmetic (5–6/16) applies only if every 0-anchor is treated as mandatory, which the rubric does not say. I agree the review should publish anchors or the literal sum; handoff asks B to do that. I did not rescore B's file. |
| `hg-evidence-r1-02` | major | `fixed` | Same as `hg-rigor-r1-01`; Remark 3(a) is explicit. |
| `hg-evidence-r1-03` | major | `accepted_risk` | T8's abstract half is wrong; the paper's abstract is faithful. Handoff tells B to retitle T8 "Title overclaim" and drop the abstract location. |
| `hg-evidence-r1-04` | major | `accepted_risk` | The note fixes its own Eq. (2)→Eq. (3) reference; the review's stale Eq./section numbers are B's. Handoff lists the corrections (Eq. (3), Eq. (7), §6.4, §6.1). |
| `hg-evidence-r1-05` | major | `accepted_risk` | The hourglass level-trace errors are B's file; handoff gives the corrected counts (Eq. (3), §4 Eqs. (4)–(7), six figures). |
| `hg-evidence-r1-06` | major | `accepted_risk` | The AI-side subgroup-alert overwrite is a code/report defect; the note does not use those numbers. Handoff flags the structural correction. |

## Findings table — nits

| ID | Disposition | Note |
|---|---|---|
| `hg-rigor-r1-07` | `fixed` | Table language rewritten; "terminal events" distinguished; Eq. (3) target. |
| `hg-rigor-r1-08` | `fixed` | `[Nonempty ι]` removed; both Lean path theorems cover the empty index set. |
| `hg-rigor-r1-09` | `fixed` | Theorem 7 and Remark 9 state fixed family/weights; executed subset may be data-dependent. |
| `hg-rigor-r1-10` | `fixed` | Eq. (2) restricted to \(x\le V_0\); Lean `pathP` docstring says it is not the paper p-value above \(V_0\). |
| `hg-falsification-r1-07` | `fixed` | Corollary 5 proof has the conditional-to-unconditional mixture. |
| `hg-falsification-r1-08` | `fixed` | Remark 6 has the Dirac and memorization examples; "frozen policy" vs "same policy" distinction in Remark 14. |
| `hg-falsification-r1-09` | `fixed` | Remark 13 says all-failure alerts only at \(\alpha=1\). |
| `hg-falsification-r1-10` | `fixed` | `analysis/README.md` paths now use `../Project SteinGate/...`. |
| `hg-novelty-r1-07` | `fixed` | §1 says "action scores for A, complete-path maxima for B"; abstract avoids "terminal score vector" as a single object. |
| `hg-novelty-r1-08` | `fixed` | §6 acknowledges the paper's Figure 2 and Appendix A.3 already state both containments. |
| `hg-novelty-r1-09` | `fixed` | Remark 13 + scope box + Lean README state the real-valued/nonempty/\(-\infty\) scope. |
| `hg-novelty-r1-10` | `accepted_risk` | Hourglass rubric anchors are B's file; handoff requests anchors and a structure-vs-validity sentence. |
| `hg-tractability-r1-07` | `fixed` | Prior-formalization paragraph and `Rank.lean` header cite the SteinGate theorem. |
| `hg-tractability-r1-08` | `fixed` | Same as `hg-rigor-r1-02`. |
| `hg-tractability-r1-09` | `fixed` | Same as `hg-rigor-r1-04`. |
| `hg-tractability-r1-10` | `fixed` | Conclusion says Lemma A.1 has two gaps and Proposition 2 a presentation gap; no "only gap" claim. |
| `hg-impact-safety-r1-10` | `fixed` | Theorem 10 finite measurable; Remark 11 outer-measure; no "any index set" in the main statement. |
| `hg-evidence-r1-07` | `accepted_risk` | Review T5 wording is B's; handoff notes the "implies but does not state" correction. |
| `hg-evidence-r1-08` | `fixed` | Note now lists all thirteen declarations; audit block is complete. |
| `hg-evidence-r1-09` | `fixed` | Eq. (3) used in the table. |
| `hg-evidence-r1-10` | `accepted_risk` | Review E2 wording is B's; handoff notes "abstract" should be dropped. |
| `hg-evidence-r1-11` | `accepted_risk` | Review T2 wording is B's; handoff notes "first 400 eligible (≥40-word) lines". |

## Detailed change log

### Note (`analysis/pathwise_conformal_proof.tex`)

- **Title/abstract.** Retitled as a proof audit; abstract says the rank inequality
  is standard (Bates et al. 2023), states the two-gap diagnosis, the
  \(u\in[0,1]\) restriction, the thirteen Lean declarations, and the marginal
  scope.
- **Scope box.** Added after the abstract: one document at a time, marginal over
  calibration/test draws, conditional on development-frozen scores/routing/
  weights/allocation; not calibration-conditional, not a posterior, not an
  e-process, not deployment-wide multiplicity; Lean covers the real-valued
  successful-score core only.
- **§1.** Restricted \(p(x)\) to \(x\le V_0\); added the \(x>V_0\) warning;
  replaced "terminal score vector" with "calibrated values (action scores for A,
  complete-path maxima for B)".
- **§2.** Theorem 1 unchanged mathematically. Added Lemma 2 (exact p-value
  identity). Rewrote Remark 3 with (a) the fixed-\(z\) counterexample, (b) the
  tie-domination counterexample, (c) the \(u<0\) failure.
- **§3.** Added Lemma 4 (freezing), with the conditional form and proof; added
  the mixture in Corollary 5; added Remark 6 (Dirac necessity + memorization).
- **§4.** Theorem 7 adds \(\alpha\in[0,1]\), fixed finite family/weights;
  Corollary 8 adds the executed-subset containment and the fixed-family/weights
  condition; Remark 9 says what is not allowed.
- **§5.** Theorem 10 is finite-index with measurable thresholds; proof notes the
  alert event is a finite union of measurable sets; Remark 11 gives the
  outer-measure form; Remark 12 defines the running maximum; Remark 13 handles
  \(-\infty\)/empty/all-failure and the \(\alpha=1\) boundary; Remark 14
  distinguishes "containment survives" from "guarantee survives".
- **§6.** Demoted the "unified principle" to "Two containments, not a new
  principle"; says it is an observation about the paper's existing proofs.
- **§7.** Rewrote the comparison table with the corrected statuses and Eq. (3);
  replaced "only proof-level gap" with the two-gap diagnosis and the T7
  presentation gap.
- **§8.** Updated the module list, the thirteen-declaration audit transcript, the
  provenance pins, the prior-formalization paragraph, the "what is/is not
  formalized" list, and the notation correspondence.
- **§9.** Rewrote the conclusion with the two-gap diagnosis and the full scope
  caveat; removed the unqualified "validity claims survive" lead.
- **Bibliography.** Added Bates et al. (2023), Koning & van Meer (2026), and the
  SteinGate library entry.

### Lean (`analysis/lean/`)

- `Rank.lean`: added `upperRank_eq_one_add_calibration`,
  `paperPValue`, `paperPValue_eq_upperRank_div`, `Exchangeable.comp_real`,
  `rank_superuniform_hypothesis_necessary`; updated the header to state the
  paper-project provenance and the duplicate-library relationship.
- `Pathwise.lean`: added `measurable_pathP`, `measurableSet_pathAlert`; changed
  `pathwise_rank_superuniform` to `[Fintype ι]` + `∀ t, Measurable (M t)`;
  added `pathwise_rank_superuniform_outer`; added `runningMax` and
  `pathwise_runningMax_superuniform`; removed `[Nonempty ι]`; documented the
  `pathP` domain and the fixed-family/weights condition on
  `constructionA_superuniform`.
- `Main.lean`: audits all thirteen declarations.
- `build.sh`: provenance pins, drift checks, audit tee, exact-line assertions,
  source hygiene, `sorryAx`/`Lean.trustCompiler` checks.
- `lean-toolchain`: `leanprover/lean4:v4.34.0-rc2`.
- `README.md`: top "What this does not verify" box, pins table, new content,
  gate description, duplicate-library note.

### Documentation

- `analysis/README.md`: corrected review paths to `../Project SteinGate/...`,
  updated the Lean file list and the thirteen-declaration count, replaced the
  "only real proof gap" sentence with the two-gap diagnosis, added the Lean
  scope and the pilot "do not cite 14/18" note.

## Verification

### Lean

Command: `cd analysis/lean && ./build.sh`

Exact output (the log is also at `analysis/lean/.build/audit.log`):

```
SteinGate commit: b0da94c811c671bd2ced564ef30f87ab7c808e40
Mathlib revision: bbcd1968ee6950abe88b85dba6995da346c4b2a8
Lean toolchain:  leanprover/lean4:v4.34.0-rc2

'SteinGate.AIDetector.card_filter_upperRank_le' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.rank_superuniform_nat' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.rank_superuniform' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.pathwise_rank_superuniform' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.union_bound_weighted' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.constructionA_superuniform' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.upperRank_eq_one_add_calibration' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.paperPValue_eq_upperRank_div' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.Exchangeable.comp_real' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.rank_superuniform_hypothesis_necessary' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.measurableSet_pathAlert' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.pathwise_rank_superuniform_outer' depends on axioms: [propext, Classical.choice, Quot.sound]
'SteinGate.AIDetector.pathwise_runningMax_superuniform' depends on axioms: [propext, Classical.choice, Quot.sound]

Axiom audit passed: 13 declarations, all on [propext, Classical.choice, Quot.sound].
```

No `sorry`, `native_decide`, `sorryAx`, `Lean.trustCompiler`, or extra axiom.
The build exits 0. The gate was also tested negatively on throwaway copies:
adding `example : True := by sorry` made it exit 1 at the source check, and
deleting the last `#print axioms` line made it exit 1 with
"expected at least thirteen audits, found 12".

### Note

Command: `cd analysis && tectonic pathwise_conformal_proof.tex`

Result: compiled to an 11-page PDF. Warnings: 23 underfull hbox warnings
across the TeX reruns, all in the `\small` module list and two narrow
paragraphs; no overfull boxes, no errors, no undefined references, no missing
citations.

## What I did not do

- I did not edit `Project SteinGate/paper-reviews/*`; Elephant B owns those. The
  exact corrections are in `analysis/egm/elephant-a-handoff.md`.
- I did not change `conformal.py`, `study.py`, `data.py`, `app.py`, or
  `audit.py`. The code-level findings (`NaN`/`+inf`, weight reallocation,
  AI-side detail overwrite, audit-log filenames) are recorded as
  `accepted_risk` and handed off.
- I did not edit `paper/main.tex`. The paper-level corrections (Lemma A.1,
  Prop 2 proof sentence, Table 2 wording, §7.1 provenance, §8 base rates) are
  in the handoff.
- I did not commit or push; the SteinGate library is untouched.
