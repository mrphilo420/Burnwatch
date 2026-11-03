# Elephant A → Elephant B handoff

**Date:** 2026-11-03
**Scope:** exact corrections for the technical review T6/T8 and the hourglass
review, plus the theorem/scope changes in the revised note that affect the
review's claims. I did not edit the review files.

**Companion ledger:** `analysis/egm/elephant-a-changes.md`.
**Revised note:** `analysis/pathwise_conformal_proof.tex` (11 pages; Theorem 1,
Lemma 2, Remark 3, Lemma 4, Corollary 5, Remark 6, Theorem 7, Corollary 8,
Remark 9, Theorem 10, Remarks 11–14).

**Status note.** Elephant B's `elephant-b-changes.md` and
`elephant-b-handoff.md` report that T6, T7, and the abstract note in T8 are
already updated in the current review. This file records the canonical wording
and the residual constraints; if the review already matches, treat it as a
verification checklist rather than a request to re-edit. The two residual gate
items from `elephant-b-handoff.md` HB-01 are now closed (see §7 below).

---

## 1. T6 — the two-gap diagnosis

If the review still uses the tie-only framing, replace it with the following.
The current review already states the two defects and the \(u\in[0,1]\) fix;
keep that version.

The manuscript's Lemma A.1 has **two independent proof gaps** and a wrong
quantifier:

1. **False fixed-threshold uniformity.** The proof says: "For any fixed real
   \(z\), the rank of \(z\) among the \(m+1\) exchangeable values,
   \(R(z)=1+\sum_{i=0}^{m}\ind\{V_i>z\}\), is a uniformly distributed element of
   \(\{1,\ldots,m+1\}\) whenever the \(V_i\) are almost surely distinct." This is
   false. At a fixed \(z\), \(R(z)\) is a binomial-type count. Counterexample:
   \(m=1\), \(V_0,V_1\) i.i.d. \(U(0,1)\), \(z=1/2\); then
   \(R(z)=1+\ind\{V_0>1/2\}+\ind\{V_1>1/2\}\) takes values \(1,2,3\) with
   probabilities \(1/4,1/2,1/4\), not \(1/3\) each. Also \(z=-1\) gives \(m+2\)
   (outside the claimed range) and \(z\to+\infty\) gives \(1\) a.s. The uniform
   object is the rank of the random test coordinate \(V_0\), with ties counted
   from above: \(1+\sum_{j\ne0}\ind\{V_j>V_0\}\) in the no-ties case.
2. **Missing tie argument.** The sentence "\(\widetilde R(z)\) dominates the
   position in the sorted array" is false under adversarial tie-breaking, not
   merely unproved: \(V=(1,2,2)\), \(V_0=2\) gives \(\widetilde R=2\), but
   \(V_0\) can occupy position \(3\). The counting argument is needed.
3. **Wrong quantifier.** "For every real \(u\)" must be \(u\in[0,1]\) (or at
   least \(u\ge0\)). Since \(p_a(X)\ge1/(m+1)>0\), for \(u<0\) the left side is
   \(0\) and the inequality \(0\le u\) is false.

**Suggested replacement for the T6 item** (adapt to the review's style):

```latex
\item \textbf{Lemma~A.1 has two proof gaps: a false fixed-threshold claim and a
missing tie argument.}
\textbf{Location:} Appendix~A.1.

\textbf{Problem.} The proof asserts that for any fixed real \(z\),
\(R(z)=1+\sum_{i=0}^{m}\ind\{V_i>z\}\) is uniform on \(\{1,\dots,m+1\}\). At a
fixed \(z\), \(R(z)\) is a binomial-type count, not the rank of the random test
coordinate \(V_0\): with \(m=1\), \(V_0,V_1\) i.i.d.\ \(U(0,1)\), and \(z=1/2\),
the probabilities of \(R(z)=1,2,3\) are \(1/4,1/2,1/4\), not \(1/3\) each; \(z=-1\)
gives \(m+2\), outside the claimed range. The uniform object is the rank of
\(V_0\) with ties counted from above. Separately, the tie-domination sentence is
false under adversarial tie-breaking: \(V=(1,2,2)\), \(V_0=2\) gives
\(\widetilde R=2\), but \(V_0\) can occupy position \(3\). The proof needs the
counting argument. Finally, ``for every real \(u\)'' is false for \(u<0\); the
bound holds for \(u\in[0,1]\).

\textbf{Why it matters.} Lemma~A.1 is the foundation of both propositions. The
proof has two independent errors, not one tie gap, and the statement's
quantifier is too broad.

\textbf{Fix.} Replace the proof with the counting argument. Let
\(S=\{i:R_i\le k\}\). If \(S\ne\varnothing\), choose \(i_0\in S\) with minimal
\(V_{i_0}\); then \(S\subseteq\{j:V_j\ge V_{i_0}\}\), whose cardinality is
\(R_{i_0}\le k\), so \(|S|\le k\). Exchangeability gives
\(\Prob(R_i\le k)=\Prob(R_0\le k)\) for every \(i\), hence
\[
  n\,\Prob(R_0\le k)=\sum_i \Prob(R_i\le k)=\Expect|S|\le k.
\]
State the lemma for \(u\in[0,1]\). The accompanying note gives the full proof
and a Lean check.
```

**Do not** keep the sentence "the inequality is true" without the
\(u\in[0,1]\) restriction. The used instances \(\alpha_a=\alpha w_a\) are
unaffected because the paper's \(\alpha\in(0,1)\) and \(w_a\ge0\).

---

## 2. T8 — keep the title criticism, keep the abstract faithful

If T8 still says "Title/abstract overclaim," change the heading to title-only.
The current review already does this and adds a separate "Abstract note (not a
wording defect)" about the 14/18 sentence; that is the right structure.

The paper's abstract is faithful to the body:

- "Under document-level exchangeability, we prove marginal control of any false
  alert along the allowed inspection path" is exactly what Proposition 2 gives.
- "the designed multi-corpus study has not been completed" is honest.
- "most of those passes occurred where both policies had near-zero power" is a
  real caveat, not an overclaim.
- The abstract does not claim a sample-complexity bridge or a token-level
  e-process.

So T8 should be **title-only**. Change the heading to "Title overclaim:
'Sequential Testing' and 'From Sample-Complexity Bounds to Conformal
Guarantees'"; keep the body/fix about the title; delete the abstract from the
location and delete the "in the abstract, say ..." fix. Do **not** downgrade the
abstract-fidelity row in the hourglass review on T8's account.

The only abstract change I would make is the one already recommended elsewhere:
remove the 14/18 count until the pilot is regenerated (T1/T2). That is an
evidence change, not a title/abstract-claim change. If the count is removed,
re-check the abstract's "historical pilot" sentence for consistency.

**Suggested replacement heading and location:**

```latex
\item \textbf{Title overclaim: ``Sequential Testing'' and ``From
Sample-Complexity Bounds to Conformal Guarantees.''}
\textbf{Location:} Title.
```

Keep the existing title fixes. Add one sentence at the end of the item:

```latex
The abstract is faithful to the body: it claims marginal pathwise control under
document-level exchangeability, says the designed study is incomplete, and
includes the near-zero-power caveat. The title is the overclaim, not the
abstract.
```

---

## 3. Theorem and scope changes that affect the review's claims

These are changes in the revised note; the review's statements about the
guarantee should match them.

### 3.1 Path theorem is finite-index and measurable

The note's main path theorem (Theorem 10) now assumes a **finite** index set
\(\calT\) and **measurable** thresholds \(M_t\). The alert event is then a finite
union of measurable sets, so "taking probabilities" is justified. For an
arbitrary index set and non-measurable thresholds, the note states only an
**outer-measure** bound (Remark 11).

Consequences for the review:

- Do not describe the path guarantee as holding for "any index set" or as
  time-uniform/continuous-time. The paper's application is a finite inspection
  path, so the paper is unaffected.
- If T7 or the overall assessment says "pathwise guarantee," qualify it as
  "finite-path any-prefix guarantee."
- The Lean theorem `pathwise_rank_superuniform` has `[Fintype ι]` and
  `∀ t, Measurable (M t)`; `pathwise_rank_superuniform_outer` is the
  arbitrary-index outer-measure form. The audit covers both.

### 3.2 \(-\infty\) / empty / all-failure routes are outside the Lean core

The Lean code is real-valued. The manuscript's \(-\infty\) failure convention,
empty route, and all-failure route (`p=1`) are handled in Appendix A.3 and are
**not** formalized. The note says this explicitly in Remark 13 and in the Lean
section.

Consequences for the review:

- Do not say the Lean audit covers the \(-\infty\) boundary cases.
- The all-failure route has \(p=1\) and alerts at \(\alpha=1\); "alerts never
  fire on fully failed routes" should read "for \(\alpha<1\)." The empty route
  never alerts at any \(\alpha\).
- The paper's Proposition 2 statement is still correct; this is a scope
  statement, not a counterexample.

### 3.3 Freezing is a presentation gap in Proposition 2, not a missing hypothesis

The revised note classifies Proposition 2 as follows: the proposition statement
already contains the measurable complete-path score, the finite horizon, and
the development-frozen policy. The proof omits the sentence that connects
Assumption 1 to the terminal rank's super-uniformity. The note supplies it as
Lemma 4 (freezing) and uses it in Corollary 5.

Consequences for the review:

- T7 should be framed as a **presentation gap**, not a proof gap: "the proof
  does not spell out the conditional exchangeability sentence," not "the
  proposition is unproved."
- The recommendation line "after the proof gaps in T6–T7 are closed" should
  become "after the Lemma A.1 proof is replaced and the Proposition 2 sentence
  is added."
- T7's fix should quote the sentence: "Conditional on \(\calD_{\rm dev}\), the
  \(m+1\) complete-path scores are exchangeable by Assumption 1 and the freezing
  lemma; Lemma A.1 applied to the terminal statistic gives
  \(\Prob(p^{\rm path}_{T_\pi(X)}\le\alpha)\le\alpha\); the prefix containment
  gives the claim." State that \(M_\pi\) is measurable, the horizon is finite,
  and futility thresholds must be development-frozen, not calibration-estimated.

### 3.4 The exact p-value identity is now explicit

The note's Lemma 2 and Lean `upperRank_eq_one_add_calibration` show
\[
  R_0=1+\#\{j\in\{1,\ldots,m\}:V_j\ge V_0\}
\]
for \(n=m+1\). If the review says "the rank is the paper's p-value," it can now
cite this identity rather than treating \(n=m+1\) as prose. No paper change is
required.

### 3.5 Necessity

The note's Remark 6 gives the Dirac example: \(V_0=1\), \(V_i=0\), \(P\) Dirac;
\(R_0=1\), \(P(R_0\le1)=1>1/n\). Exchangeability is not removable. The Lean
theorem is `rank_superuniform_hypothesis_necessary`. If the review discusses
sharpness, this is the example to cite.

### 3.6 The "unified containment principle" is gone

The note now calls it "Two containments, not a new principle" and says the
paper's Figure 2 and Appendix A.3 already state both containments. If the
review's summary mentions a "unified principle," drop that phrase; the honest
description is "the two proofs share a two-step containment template."

---

## 4. Cross-reference corrections the evidence lens found

These are independent of the proof changes but should go into the same revision:

| Item | Current | Correct |
|---|---|---|
| T3, T9 workload objective | Eq. (6) | Eq. (7) (`eq:objective`) |
| T8, T9 any-alert target | Eq. (2) | Eq. (3) (`eq:target`) |
| T2 independent audit | §6.1 | §6.4 |
| T4 "development-selected" location | §7.1/§7.5 | §6.1 |
| T5 allocation wording | "does not say that the pilot used that allocation" | "implies the 16-action allocation but does not state it explicitly or compare it to the §5.1 default" |
| T2 RAID/DetectRL lines | "first 400 lines" | "first 400 eligible (≥40-word) lines" |
| E2 | "main criterion and abstract say 'mean online cost'" | drop "abstract"; the main criterion/table say it |
| T8 | "Title/abstract overclaim" | "Title overclaim" |

Also extend T1's "derived numbers" list: every number computed from the
JSON-wrapped RAID/DetectRL evaluation texts is affected, including the RQ1
human FPR counts, the 73% RAID futility rate, the DetectRL length/token
comparison, and the 14/18 pass count. The subgroup alert lines are structurally
AI-side because `evaluate_cells` overwrites `rec["alerts"]` in the AI pass; the
paper's "legacy labels" wording understates this.

---

## 5. Hourglass review

### 5.1 Abstract fidelity

Keep Abstract fidelity at **2**. The abstract is a faithful compression of the
body's claims and disclaimers. T8's abstract half is wrong (see §2 above). The
only reason to change the abstract is the 14/18 count, which is an evidence
problem, not an abstract-drift problem. If the count is removed, mark the row
"faithful after removing the uncitable 14/18 count," not "abstract overclaims."

### 5.2 9/16 and the rubric

The 9/16 total is arithmetically consistent with the eight row scores, but it is
not derivable from the rubric's own anchors. Under a literal anchor reading,
Shape, Calibration, Section hygiene, and Citation integrity each hit a 0 anchor
(the level trace has three non-monotone steps; the claim table has a hedge
mismatch and an UNSUPPORTED row; F4/F6/F8 are three hygiene findings; DOI
verification was not completed). That gives 5/16, or 6/16 if Section hygiene
stays at 1—the bottom of the 6–9 band, not 9/16.

Please either:

- publish one-line anchor justifications for the four 1s and explain why the 0
  anchors do not apply, or
- report the literal anchor sum (5–6/16) and adjust the band.

Either way, add: "9/16 is a **structure** score, not a validity score. The
empirical claims are blocker-level: the 14/18 count is based on JSON-wrapped
RAID/DetectRL texts and an in-sample human evaluation. Do not restructure for
submission until the count is withdrawn and the pilot is regenerated on clean,
disjoint data."

### 5.3 Fix order

Put the evidentiary fixes before the structural ones. The current order starts
with "Structural" while T1–T3 are blocking data defects. A retitled paper with
RQ1 in the Introduction still has an invalid 14/18 count; the data must come
first.

### 5.4 Waist sentence

The proposed waist sentence centers the two conformal constructions and omits
the within-document inspection protocol and the power-cost evaluation, which are
the paper's distinctive contributions. Suggested replacement:

> We formulate within-document adaptive inspection under a single
> document-level false-alert target, give two finite-sample conformal
> constructions that control the any-alert probability at level \(\alpha\) under
> document-level exchangeability, and evaluate their power-cost trade-off on
> public benchmarks.

This keeps the "marginal, per-document, conditional on a development-frozen
policy" qualifier in the surrounding sentence. Keep the retitle (drop
"Sequential Testing"/"From Sample-Complexity Bounds"), but keep the cost-aware
evaluation in the subtitle or abstract.

### 5.5 Level trace and claim labels

- Eq. (3), not Eq. (2), is the any-alert target; Eq. (2) is Fast-DetectGPT.
- §4 has Eqs. (4)–(7), not (10)–(12).
- Appendix B has six figures (Figs. 4–9), not five (Figs. 4–8).
- §8's evidence is not all Appendix A.5; A.5 proves only the distribution-shift
  bound. The fairness, adversarial, multiplicity, and oversight paragraphs are
  not in A.5.
- The 14/18 claim-calibration label should be "UNSUPPORTED / not a measurement
  on the intended corpora" until regeneration, not "MEASURED (historical) / OK
  with caveats." Add a "do not cite" note to the abstract table.
- The subgroup FPR lines are AI-side (the `evaluate_cells` overwrite), not
  merely mislabeled; say so.

### 5.6 Appendix B move

If Appendix B moves out, keep the prototype scope statements in §5.4 or the
Statements: \(m=260\) in the demo (not \(m=1600\)), the UI benchmark is a
descriptive pilot, the random-window view is not calibrated, and audit records
omit document text but retain filenames. Those are scope/privacy safeguards, not
UI documentation.

---

## 6. Short summary for the review's overall assessment

The technical review's overall assessment can keep "the theoretical core is
sound," but it should change the recommendation sentence to:

> The mathematical core can stand after the Lemma A.1 proof is replaced (the
> fixed-threshold claim is false and the tie step is missing) and Proposition 2's
> proof adds the conditional-exchangeability sentence. The latter is a
> presentation gap: the proposition statement already contains the measurable
> complete-path score, the finite horizon, and the development-frozen policy.

Do not say "after the proof gaps in T6–T7 are closed": T6 is a proof gap, T7 is
a presentation gap.

The review should also state the scope in its own words: marginal over
calibration draws, one document at a time, conditional on development-frozen
scores/routing/weights; not calibration-conditional, not a posterior, not an
e-process, not deployment-wide multiplicity control. The revised note's scope
box is a ready model.

---

## 7. Residual gate items from Elephant B's HB-01 — closed

Elephant B's `elephant-b-handoff.md` HB-01 asked for two hardening changes.
Both are now in `analysis/lean/build.sh`:

- The audit count check is now `AUDITED_COUNT -lt 13`, not `-lt 6`. Deleting
  any one of the thirteen `#print axioms` lines fails the gate.
- The source-hygiene loop now greps for `Lean.trustCompiler` as well as
  `sorry`, `admit`, `native_decide`, and a new `axiom`.

Also updated: `analysis/lean/README.md` says the gate requires at least thirteen
audit lines (not six). The fresh run is recorded in
`analysis/egm/elephant-a-changes.md`; all thirteen declarations are on
`[propext, Classical.choice, Quot.sound]`.

HB-02: `analysis/egm/ARTIFACT.md` remains the round-1 snapshot by design; I did
not rewrite the round description.

HB-04: the note uses \(m=1\) for the fixed-\(z\) counterexample
(probabilities \(1/4,1/2,1/4\)); the current review uses \(m=2\)
(\(1/8,3/8,3/8,1/8\), with \(R=4\) outside the claimed range). Both are correct;
no change is needed. The note's version is the smallest and is the one in
Remark 3.

## 8. What I did not touch

I did not edit any file under `Project SteinGate/paper-reviews/`, any `.py`
source, or `paper/main.tex`. The SteinGate library is unmodified. The
paper-side one-line fixes (Lemma A.1, the Appendix A.3 \(\alpha<1\)
qualification, Table 2's "any enabled score", the Proposition 2 sentence) are
for the paper owner; the review-side wording is B's.
