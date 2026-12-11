# Response to reviewers — 2026-12-10

We thank both reviewers for unusually detailed and technically engaged reports.
We accept the central criticism: the present manuscript is a careful
methodological note with an applied motivation, not a validated applied
screening system, and several of its claims and numerical statements need
correction. We also accept that the manuscript is not a probability-theory
contribution and should not be positioned as one.

We are preparing a revision with four goals:

1. **Reposition the paper.** The title, abstract, keywords, and conclusion will
   present the work as *reference-population deviation screening with
   finite-sample pathwise false-alert control*, not as AI-authorship detection
   and not as a new probability theory.
2. **State the inferential scope plainly.** The abstract and introduction will
   say that the constructions buy valid stopping and computation, not
   additional power, and that selection cannot enlarge the alert event.
3. **Add the missing evaluation.** The revision will include (a) a real-text
   detector study with held-out calibration and matched error targets, and
   (b) a simulation that actually exercises document-dependent routing,
   futility, detector failure, the finite-development `g_a` transform, and a
   heterogeneous alternative.
4. **Correct the record.** Every numerical, notational, and citation error
   identified below will be corrected, and the revision will add a notation
   table, a data-role schematic, an operational exchangeability protocol, and
   a feasibility table.

## Revision status

Implemented in the present revision:

- repositioned title, subtitle, keywords, abstract, and opening scope box;
- added the theorem-to-literature map and notation table;
- added the operational exchangeability protocol;
- added failure, abstention, and validity-gate handling to the method;
- added the low-power deployment interpretation and corrected the
  \(17\) vs \(173.5\) per \(1{,}000\) arithmetic;
- added the calibration/audit feasibility table and detector-evaluation
  accounting;
- corrected the Simes/PRDS attribution to Sarkar (1998);
- replaced the SciPy KS citation with Massey (1951);
- rewrote the code-availability statement and linked the repository;
- added a held-out RealDet prototype test (50 documents per class, GPT-2,
  m=4000, six constructions, token-based cost, 95% Wilson intervals). B met the
  joint criterion at alpha=0.05 and 0.10 but not 0.01; focused A raised AI
  alerts at 0.05 and 0.10 with no additional human alerts;
- checked and registered seven candidate corpora (Beemo, HC3, MAGE, TextSight
  2026, AuTexTification 2023, M4GT-Bench, AI Text Detection Pile) with their
  licenses and loaders; Beemo, HC3, MAGE, and TextSight are available in the
  benchmark UI.

Still to be added in the next revision:

- multi-corpus real-text experiments with held-out calibration;
- document-dependent routing, futility, failure, finite-\(g_a\), and
  heterogeneous-alternative simulations;
- the leave-one-out diagnostic demonstration;
- the full notation/readability pass and figure-label corrections from the
  reviewed PDF.

We respond point by point below. Where we agree, we say so directly; where we
disagree, we state the reason.

---

## Review 1 — AI Review (xPeerd / DAReview)

### 1. Practical contribution is underdeveloped relative to the application framing

**We agree.** The current manuscript contains no detector experiment on text,
and the applied framing is therefore ahead of the evidence. We will add a
real-text section using at least two detector families (a GPT-2 likelihood /
rank family and a Binoculars-style contrasting-model family) on held-out human
and AI documents from RealDet, RAID, and DetectRL, with:

- matched false-alert targets and calibration diagnostics;
- held-out human evaluation disjoint from development and calibration;
- failure, abstention, and unprocessable rates reported separately;
- length-bin results;
- confidence intervals, not only point estimates.

If those experiments show low power, the paper will say so and will frame the
method as a conservative triage tool rather than a general detector.

### 2. Novelty claim needs sharpening

**We agree.** We will add a theorem-to-literature table that separates:

- results that are standard (conformal rank, weighted Bonferroni, maxT-style
  calibration, Beta law, Hoeffding, Clopper–Pearson);
- the application-specific composition (routing restrictions, calibration
  reuse, the complete-path containment, and the deployment arithmetic);
- what comparable constructions would fail to guarantee.

We will remove language that suggests a new general principle. The claimed
contribution will be the specification and its operational restrictions, not
the underlying probabilistic tools.

### 3. Exchangeability is the central vulnerability

**We agree.** We will add an explicit deployment protocol:

- required metadata (length band, discipline/domain, collection period,
  language, preprocessing version);
- mandatory diagnostics (leave-one-out rank uniformity, stratum counts,
  calibration/test score overlap, failure rates);
- rejection thresholds and the action to take when they fail;
- a worked “decline deployment” example.

We will also distinguish marginal, stratum-conditional, and
calibration-conditional claims throughout, and will not describe a pooled
diagnostic as a subgroup guarantee.

### 4. Low power needs a direct interpretation

**We agree.** We will add a deployment-regimes subsection explaining what power
of 0.17 (independence) and 0.09 (near-comonotone) implies: rare-alert triage,
review-capacity planning, prevalence-dependent positive predictive value, and
the conditions under which the method is not useful. We will state that
α is a policy parameter, not a statistical default.

### 5. Calibration and audit burden needs a feasibility analysis

**We agree.** We will add a feasibility section covering:

- `m`, `n_dev`, audit, and reference-set sizes for A, B, Simes, and the
  real-text study;
- the cost of subgroup/stratum calibration (counts must be met within each
  stratum);
- detector-evaluation counts, not only document counts;
- the difference between “statistically feasible” and “operationally
  affordable.”

### 6. Failure and adversarial formatting should be central

**We agree.** We will move the validity gate and failure sentinel from the
discussion into the method section, specify:

- when the gate is evaluated and how it is calibrated;
- how often unprocessable/failure outcomes occur before the screening system
  becomes uninterpretable;
- how the gate interacts with the conformal guarantee;
- adversarial formatting and paraphrase as explicit evaluation cells.

### 7. Authorship framing

**We agree.** We will revise the title, abstract, and keywords to say
“reference-population deviation screening.” The null is a human reference
population; rejection is not a provenance finding. We will repeat that in the
opening and conclusion.

### Minor points

- Duplicated/awkward phrases on pages 23 and 29 will be corrected.
- Long sentences in Sections 1.2, 6, and 8 will be split.
- A notation table and a development/calibration/audit/deployment schematic
  will be added.
- Table 2 and Table 4 will be referenced explicitly in the feasibility and
  assumption discussions.
- A compact comparison table against MCP, stream-level sequential testing,
  conformal outlier testing, Learn then Test, conformal risk control, and
  AdaDetectGPT will be added.
- The AI-assistance disclosure will remain; we will add the verification
  record and clarify that the authors are responsible for all claims.

### AI-content and paper-mill assessment

We appreciate the reviewer’s distinction between AI-assisted drafting and
fabricated content. AI tools assisted with literature synthesis, drafting,
editing, and mathematical review; the authors are responsible for the
manuscript. We will expand the disclosure and retain the dated verification
record. We will also remove any prose that reads as generic scope boilerplate.

---

## Review 2 — reviewer3.com

### 1. No probabilistic result is established

**We agree.** The manuscript does not prove a new probability theorem. We will
stop presenting the results as a probability-theory advance. The revision will:

- label the results accurately as a specification and assembly of established
  tools;
- add the theorem-to-literature mapping requested above;
- state that the contribution is the routing/calibration-reuse restriction and
  the deployment arithmetic, not a new inequality.

We accept the venue mismatch: the paper is not a JTP paper and will not be
positioned as one.

### 2. Adaptivity buys computation, not inferential power

**We agree.** Proposition 4.6 and the containment argument already imply this,
but the abstract and introduction do not say it plainly. The revision will say:

> Selection and early stopping are computational permissions, not additional
> evidence. Construction A’s alert event is the same under any selection rule;
> Construction B can only stay silent where the terminal test would speak.

We will remove any wording that implies otherwise.

### 3. Evaluation does not exercise the distinguishing features

**We agree.** The current simulation uses a fixed route, no futility, no
failures, and an oracle-scaled Gaussian score. The revision will add:

- a document-dependent route;
- an active futility rule;
- a nonzero detector-failure rate;
- the finite-development `g_a` transform with its reference-set size;
- a heterogeneous alternative (long-budget-only or one-detector shift);
- a real-text detector study as described above.

We will report the finite-`n_dev` transform separately so its cost is visible.

### 4. Arithmetic error in “For practitioners”

**We agree; this is a factual error.** The correct conversion is:

- 0.1735 ≈ 173.5 per 1,000 (17.35%), not 17 per 1,000;
- 0.0920 ≈ 92 per 1,000 (9.2%), not 9 per 1,000.

We will correct the box, the abstract, Table 3, Section 7, and the conclusion so
they all state the same numbers.

### 5. Figure 4(a) y-axis label

**We agree.** The y-axis is the number of executed actions τ, not the token
count N_τ. We will correct the label and caption.

### 6. Symbol drift for δ and K

**We agree.** We will add a notation table and rename the two uses:

- `δ_PAC` for the PAC failure probability;
- `δ_TV` for total variation distance;
- `K` for the registered family size;
- `K_aud` for the audit count.

We will remove the inconsistent sentence in Section 6.7.

### 7. Proposition 6.5 and the discrete transformed score

**We agree.** The exact Beta law requires the transformed path maximum to be
continuous; when `g_a` is discrete, the result is a conservative stochastic
dominance bound, not an exact Beta law. We will state both cases explicitly
and cite the standard conformal Beta result.

### 8. Equicorrelated simulation does not reflect nested prefixes

**We agree.** We will add a nested-prefix / autoregressive covariance design
and will not interpret the uniformity of τ* under equicorrelation as a
substantive finding. The current τ* result will be labelled a symmetry
artifact of the simulation.

### 9. Omission of the empirical tail-rank transform in Construction B

**We agree.** We will add a simulation arm that applies `g_a` against a finite
development reference set, including the saturation and atom effects described
in Section 5. The oracle-scaled arm will be retained only as a diagnostic
upper bound.

### 10. PRDS citation

**We agree.** The Simes/PRDS inequality should be attributed to Sarkar (1998),
not only to the Benjamini–Hochberg paper. We will correct the citation and
distinguish the Simes inequality from BH FDR control.

### 11. Remark 5.2 vs Corollary 5.4

**We agree.** We will add a cross-reference explaining that the checkpoint
variant pays a budget split and therefore does not recover the containment
argument.

### 12. Table 2, DKW row, and detector-evaluation counts

**We agree.** We will:

- label the DKW row as depending only on ε and η, not α;
- explain the blank cells;
- add detector-evaluation counts (actions × documents), which are the binding
  cost for DetectGPT/Binoculars-class scores.

### 13. Leave-one-out diagnostic

**We agree.** We will add a deliberately mismatched-calibration cell showing
that the diagnostic detects the departure it targets, and a matched cell as a
control.

### 14. Code availability and reference [35]

**We agree.** The code-availability paragraph will be rewritten and will name
the Burnwatch prototype repository and version. Reference [35] will be replaced
with the primary Kolmogorov–Smirnov literature.

### 15. Notation and readability

We will add the notation table and workflow schematic requested by Review 1,
and will simplify the dense sentences identified in both reports.

---

## Summary

We are grateful for the reviewers’ precision. The revision will not defend the
current framing. It will:

- reposition the paper as a methods/operational contribution;
- state clearly that the constructions buy computation and valid stopping,
  not power;
- correct the numerical and notational errors;
- add real-text experiments, adaptive simulation, failure/abstention analysis,
  and the finite-`g_a` transform;
- add the exchangeability protocol and feasibility analysis;
- add the novelty and literature comparison tables.

We believe these changes address the substantive concerns, and we will make the
revised manuscript and verification record available with the response.

