# Elephant B — round 1 change ledger

**Date:** 2026-11-03
**Role:** Elephant B (persistent context; review/evidence artifact)
**Scope:** resolve the six Goldfish lenses against the technical review
(`../Project SteinGate/paper-reviews/review-2026-11-03-164202.tex`) and the
hourglass review (`../Project SteinGate/paper-reviews/hourglass-review-2026-11-03-164202.md`).
No proof or Lean file was edited; the proof-side status is in
`analysis/egm/elephant-b-handoff.md`.

## Disposition vocabulary

| Disposition | Meaning |
|---|---|
| `fixed` | The review artifact now reflects the finding. |
| `contested` | The finding is wrong or overstated; the counterargument is given. |
| `accepted_risk` | The issue is real but outside this artifact's ownership (paper side or a round snapshot); the reason and any handoff item are given. |
| `settled` | The finding is resolved in the current artifact (including Elephant A's concurrent note/Lean update); no review change was needed beyond the cross-reference. |

## What changed

### Technical review

- Rewrote **T6** as a two-defect finding: (a) the fixed-threshold rank claim is
  false; the uniform object is the rank of \(V_0\); (b) the tie argument is
  missing and needs minimal-element counting; (c) the lemma's ``every real
  \(u\)'' is false for \(u<0\) and should be \(u\in[0,1]\). The proposed fix now
  ranks \(V_0\), uses \(R_i=\#\{j:V_j\ge V_i\}\), and includes the counting
  proof.
- Split **T8** into a title finding and an abstract note. The abstract is
  faithful to the body; the title overclaims. The abstract note says the 14/18
  sentence is not citable until regeneration and keeps the near-zero-power
  caveat.
- Updated **T7** to treat the Proposition 2 freezing sentence as an exposition
  gap, not a proof gap, and to reflect the note's finite/measurable Theorem 4
  and its arbitrary-index outer-measure remark.
- Added **T12**: the detail-record overwrite corrupts `alerts` as well as
  `tokens`; the ``Human FPR by subgroup'' lines are AI-side (the `rows` human
  counters used for §7.4 are correct). The paper's ``legacy labels''
  explanation is incomplete. Fix: separate human/AI records, regenerate subgroup
  and length lines, add a side-consistency test.
- Added **T13**: NaN handling can alert at the minimum p-value
  (`conformal_p` sees every `scores >= NaN` comparison as false;
  `np.isneginf` does not catch NaN; `selfcheck` uses `equal_nan=True`). Fix:
  normalize all non-finite scores to failure, gate on `np.isfinite`, and remove
  `equal_nan=True`.
- Added **T14**: `screen_a(actions=subset, weights=None)` renormalizes weights
  over the subset via `default_a_weights`, violating the fixed-weight union
  bound. Fix: require explicit weights for a proper subset, or allocate over the
  full registered family and zero the rest.
- Added **T15**: fairness, base-rate/PPV, privacy, and dual-use scope. The
  paper's §8 covers much of this at paragraph level, but the pilot has no valid
  subgroup evidence, no PPV analysis, and no privacy/dual-use assessment for
  screening documents. The finding recommends explicit scope statements and
  does not invent empirical results.
- Corrected stale references: Eq. (2)→(3) for the target, Eq. (6)→(7) for the
  objective, §6.1→§6.4/Table 3 for the independent audit, §7.7→§7.8 for the
  pilot-limits paragraph, and T4's §7.1/§7.5 comparator location → §6.1 (the
  phrase) and §7.1/Table 4 (the label).
- Added the T2 overlap counts: every cell's first 150 human evaluation documents
  are 100 development + 50 calibration; full overlap is 396/400 RAID, 400/400
  DetectRL, 600/600 RealDet.
- Added the 14/18 impact-safety qualification to T1 and T8: ten of fourteen
  passes are on RAID/DetectRL rows affected by the JSON wrapper; the only B
  cell reaching \(1-\beta=0.80\) is RAID clean at \(\alpha=0.05\), also
  affected; the count should not be cited as validation.
- Reordered the highest-priority fixes: (1) regenerate/withdraw empirical
  claims, (2) repair implementation hazards, (3) proof fixes, (4) scope
  statements, (5) structural, (6) prose.
- Fixed the E2 ``abstract'' attribution, E3 cross-reference, E5 capitalisation
  location, and the proofing-sweep §7.7→§7.1 location.
- Recompiled cleanly with `tectonic`: no overfull or underfull boxes.

### Hourglass review

- Replaced the 9/16 score with **5/16** and the 6–9 band with **0–5,
  return to outline**. Each anchor is now justified in the rubric table.
- Explained that the 0–5 band's ``contribution not identifiable'' label
  overstates the paper: the contribution is identifiable (protocol, two
  constructions, power–cost evaluation); the score reflects frame discipline,
  an unannounced waist, unverified citations, and non-citable evidence.
- Rewrote the waist sentence to include the within-document protocol and the
  power–cost evaluation, not just the two constructions.
- Corrected the level trace: Eq. (3), Eqs. (4)–(7), Figs. 4–9; narrowed §8's
  evidence to §8 text plus App. A.5 for the shift bound.
- Updated F3 and F9 for the 14/18 withdrawal and the AI-side subgroup lines;
  F6 now says six screenshots and 1,501 words.
- Reordered the fix order to evidentiary → proof/implementation → structural →
  prose.
- Marked the claim-calibration row for 14/18 as
  ``UNSUPPORTED / NOT A MEASUREMENT ON THE INTENDED CORPORA.''
- Added the note that the drop from 9/16 is an anchor correction, not a change
  in the manuscript.

## Review-artifact dispositions

### hg-evidence

| ID | Severity | Disposition | Change / reason |
|---|---|---|---|
| `hg-evidence-r1-01` | blocker | `fixed` | Hourglass rescored 9/16→5/16 with explicit anchors. Shape 0, Waist 1, Closure 0, Calibration 0, Evidence trace 1, Section hygiene 1, Abstract fidelity 2, Citation integrity 0. The Section hygiene 0 sub-point is **contested**: the anchor's triggers are ``methods creep, results re-run, or new-claim conclusion''; the paper has a new-claim discussion and an oversized artifact appendix, not a results re-run or a new-claim Conclusion. With Section hygiene 0 the total is 4/16; either way the band is 0–5. |
| `hg-evidence-r1-02` | major | `fixed` | T6 now states both defects: the fixed-\(z\) rank is not uniform; the uniform object is \(R_0\); the tie count is supplied; \(u\in[0,1]\). |
| `hg-evidence-r1-03` | major | `fixed` | T8 split: title finding only; abstract note says the abstract is faithful and does not overclaim, but the 14/18 sentence must be removed/caveated until regeneration. |
| `hg-evidence-r1-04` | major | `fixed` | Corrected Eq. (6)→(7) in T3/T9, Eq. (2)→(3) in T9, T2's §6.1→§6.4/Table 3, T4's location, T10's §7.7→§7.8, E5's §7.7→§7.1. |
| `hg-evidence-r1-05` | major | `fixed` | Hourglass level trace now uses Eq. (3), Eqs. (4)–(7), Figs. 4–9; §8's evidence is narrowed; F6 says six screenshots (Figs. 4–9). |
| `hg-evidence-r1-06` | major | `fixed` | T12 added: `alerts` is overwritten by the AI pass; `summarize_subgroups` (and `summarize_conditions`) report AI alert rates on the human side. Examples: RAID clean B α=0.01 75.3% = AI power, human FPR 0%; RealDet clean B α=0.01 14.7% = AI power, human FPR 0%. The `rows` human counters are correct. |
| `hg-evidence-r1-07` | nit | `fixed` | T5 now says the paper's ``whereas'' wording implies the 16-action allocation but does not state it explicitly or compare it with the §5.1 default. |
| `hg-evidence-r1-08` | nit | `settled` | The note now lists all modules and thirteen declarations; `Main.lean` audits thirteen; the Lean README documents the gate. |
| `hg-evidence-r1-09` | nit | `settled` | The note now uses Eq. (3) in the relation table. |
| `hg-evidence-r1-10` | nit | `fixed` | E2 no longer says the abstract uses ``mean online cost''; it says the main criterion does. |
| `hg-evidence-r1-11` | nit | `fixed` | T2 says ``first 400 eligible (≥40-word) lines'' and explains the 100-word calibration floor. |

### hg-falsification

| ID | Severity | Disposition | Change / reason |
|---|---|---|---|
| `hg-falsification-r1-01` | major | `settled` | The note's Theorem 4 is finite with measurable \(M_t\), the measurability remark (`rem:meas`) gives the arbitrary-index outer-measure form, and Lean has both `pathwise_rank_superuniform` and `pathwise_rank_superuniform_outer`. Technical review T7 now says so; the paper's finite path is safe. |
| `hg-falsification-r1-02` | major | `fixed` | T6 rewritten as two defects plus the \(u<0\) domain error. |
| `hg-falsification-r1-03` | major | `settled` | The note's failure/empty/all-failure remark (`rem:inf`) scopes the real-valued theorem and explains the \(-\infty\), empty-route, all-failure, and \(\alpha<1\) cases; the paper's App. A.3 handles them. |
| `hg-falsification-r1-04` | major | `fixed` | T13 added (NaN/+inf alert at the minimum p; calibration NaN silently not counted; `equal_nan=True` hides it). |
| `hg-falsification-r1-05` | major | `fixed` | T14 added (subset renormalization; two-action 0.75 > 0.5 example; fix requires explicit fixed weights). |
| `hg-falsification-r1-06` | major | `settled` | The note's Theorem 2 now states \(\alpha\in[0,1]\); Corollary A inherits it; Lean has `hα`. |
| `hg-falsification-r1-07` | nit | `settled` | The note's Corollary 2 now includes the conditional-to-unconditional mixture. |
| `hg-falsification-r1-08` | nit | `settled` | The note's necessity remark (`rem:necessary`) has the Dirac example; Lean has `rank_superuniform_hypothesis_necessary`. |
| `hg-falsification-r1-09` | nit | `accepted_risk` | The paper's App. A.3 prose still says alerts never fire on fully failed routes; at \(\alpha=1\) a nonempty fully failed route has \(p=1\le\alpha\). The note's failure/empty/all-failure remark (`rem:inf`) flags it. Paper-side one-line fix (handoff HB-03). |
| `hg-falsification-r1-10` | nit | `accepted_risk` | `analysis/README.md` now uses `../Project SteinGate/...`; `analysis/egm/ARTIFACT.md` remains a round-1 snapshot. Handoff HB-02. |

### hg-novelty

| ID | Severity | Disposition | Change / reason |
|---|---|---|---|
| `hg-novelty-r1-01` | major | `settled` | The note's §6 is now ``Two containments, not a new principle'' and says the paper already uses both containments; it is an observation, not a theorem. |
| `hg-novelty-r1-02` | major | `settled` | The note cites Bates et al. (2023) for the standard rank bound and states that the contribution is the corrected proof and audit. |
| `hg-novelty-r1-03` | major | `settled` | The note's ``Prior formalization'' paragraph cites `SteinGate.Spatial.ExchangeableTupleTieRobust` and states the delta. |
| `hg-novelty-r1-04` | major | `fixed` | T6 now states ``for every real \(u\)'' is false for \(u<0\) and restricts to \(u\in[0,1]\). |
| `hg-novelty-r1-05` | major | `fixed` | T7 now calls Proposition 2 an exposition gap, not a proof gap, and adds the freezing sentence; the note's Theorem 4 is finite/measurable with an outer-measure remark. |
| `hg-novelty-r1-06` | major | `fixed` | Hourglass waist sentence now includes the within-document protocol and the power–cost evaluation; Waist scored 1. |
| `hg-novelty-r1-07` | nit | `settled` | The note distinguishes action scores (A) from complete-path maxima (B) when stating the exchangeability hypothesis. |
| `hg-novelty-r1-08` | nit | `settled` | The note frames the two-step argument as an observation about the paper's proofs, not a correction. |
| `hg-novelty-r1-09` | nit | `settled` | The note's failure/empty/all-failure remark (`rem:inf`) and the Lean README scope the real-valued theorem away from the \(-\infty\) cases. |
| `hg-novelty-r1-10` | nit | `fixed` | Hourglass score is anchored and the fix order is reordered (evidentiary first). |

### hg-tractability

| ID | Severity | Disposition | Change / reason |
|---|---|---|---|
| `hg-tractability-r1-01` | blocker | `settled` | `analysis/lean/lean-toolchain` exists; `build.sh` pins the toolchain, SteinGate commit, and Mathlib revision, and fails on drift. Fresh-run verification remains (handoff HB-01). |
| `hg-tractability-r1-02` | major | `accepted_risk` | `build.sh` now tees `.build/audit.log`, asserts the six headline declarations, and rejects non-standard axiom sets and the usual proof escapes. Residual: the count check is `≥6`, not `≥13`, so deleting an auxiliary `#print axioms` line still passes; `Lean.trustCompiler` is grepped only in the audit log, not the sources. Handoff HB-01. |
| `hg-tractability-r1-03` | major | `settled` | Lean `upperRank_eq_one_add_calibration`, `paperPValue`, `paperPValue_eq_upperRank_div`; note Lemma 3.2. |
| `hg-tractability-r1-04` | major | `settled` | Lean `runningMax` and `pathwise_runningMax_superuniform`; the note's running-maximum remark (`rem:running`). |
| `hg-tractability-r1-05` | major | `settled` | Lean `Exchangeable.comp_real`; note Lemma 3.1; the conditional mixture is prose and scoped as such. |
| `hg-tractability-r1-06` | major | `settled` | The note's relation table now says ``fixed-design core; conditional-on-\(D_{\rm dev}\) by the mixture; fixed family and weights.'' No kernel model, by design. |
| `hg-tractability-r1-07` | nit | `settled` | The note's prior-formalization paragraph cites the duplicate SteinGate theorem and explains the self-contained choice. |
| `hg-tractability-r1-08` | nit | `fixed` | T6 restricts \(u\) to \([0,1]\) (or \(u\ge0\)). |
| `hg-tractability-r1-09` | nit | `settled` | The note's failure/empty/all-failure remark (`rem:inf`) and the Lean README scope the real-valued theorem away from the \(-\infty\) cases. |
| `hg-tractability-r1-10` | nit | `settled` | The note now says two Lemma A.1 gaps plus the quantifier, not ``only the tie argument.'' |
| `hg-tractability-r1-11` | major | `fixed` | T6 now states the fixed-\(z\) defect, not only ties. |

### hg-rigor

| ID | Severity | Disposition | Change / reason |
|---|---|---|---|
| `hg-rigor-r1-01` | major | `fixed` | T6 states the fixed-\(z\) uniformity claim is false and that the sorted-position sentence is false under adversarial tie-breaking; the counting proof replaces it. |
| `hg-rigor-r1-02` | major | `fixed` | T6 restates the lemma for \(u\in[0,1]\) and notes the used instances \(\alpha w_a\in[0,1]\). |
| `hg-rigor-r1-03` | major | `settled` | The note's Theorem 2 has \(\alpha\in[0,1]\); Lean has `hα`. |
| `hg-rigor-r1-04` | major | `settled` | The note's failure/empty/all-failure remark (`rem:inf`) scopes the \(-\infty\) conventions; Lean is real-valued by design. |
| `hg-rigor-r1-05` | major | `settled` | The note's Theorem 4 and the measurability remark (`rem:meas`) cover measurability and the outer-measure form; Lean has both. |
| `hg-rigor-r1-06` | major | `settled` | The note's Corollary 2 includes the conditional-to-unconditional mixture. |
| `hg-rigor-r1-07` | nit | `settled` | The note's relation table now says ``corrected and restricted,'' ``fixed-design core,'' and ``same target, different terminal events.'' |
| `hg-rigor-r1-08` | nit | `settled` | Lean uses `[Fintype ι]` and no `[Nonempty ι]`; the outer version drops finiteness. |
| `hg-rigor-r1-09` | nit | `fixed` | T14 states the fixed-family/fixed-weight requirement and the data-dependent executed subset; T7 states the frozen-family condition. |
| `hg-rigor-r1-10` | nit | `settled` | The note's notation paragraph explicitly restricts \(p(x)\) to \(x\le V_0\) and says the path theorem never uses \(x>V_0\). |

### hg-impact-safety

| ID | Severity | Disposition | Change / reason |
|---|---|---|---|
| `hg-impact-safety-r1-01` | blocker | `settled` | The note's abstract and boxed scope paragraph state marginal/one-document/frozen, not calibration-conditional, posterior, e-process, or deployment-wide multiplicity. |
| `hg-impact-safety-r1-02` | blocker | `settled` | The note's scope box states the fixed-calibration-sample caveat and that deployment-conditional claims need calibration-conditional methods or larger \(m\). |
| `hg-impact-safety-r1-03` | major | `settled` | The note's conclusion separates the mathematical result from the empirical claims and says the note is not a validation of the detector or pilot. |
| `hg-impact-safety-r1-04` | major | `settled` | `analysis/lean/README.md` opens with ``What this does not verify'' and the ``Lean-checked core under Assumption 1'' phrasing. |
| `hg-impact-safety-r1-05` | blocker | `fixed` | T1 and T8 note require withdrawing/caveating 14/18; T1 says 10/14 passes are affected and the only B high-power cell is RAID clean α=0.05; hourglass F3/F9 and the fix order say the same. |
| `hg-impact-safety-r1-06` | major | `fixed` | T15 added: fairness/subgroup evidence, base-rate/PPV, privacy, dual use, and frozen-score-family qualification; recommendations only, no invented results. |
| `hg-impact-safety-r1-07` | major | `fixed` | T15 recommends the base-rate paragraph, the current-subgroup-evidence sentence, and the abstract caveat. |
| `hg-impact-safety-r1-08` | major | `fixed` | Hourglass score separated from validity; fix order starts with evidence; band label overstatement explained. |
| `hg-impact-safety-r1-09` | major | `fixed` | T15 changes ``any enabled score'' to ``development-frozen, exchangeable score family'' and adds the assumption footnote. |
| `hg-impact-safety-r1-10` | nit | `settled` | The note's Theorem 4 is finite and measurable; the outer-measure remark covers the arbitrary-index reading. |
| `hg-impact-safety-r1-11` | major | `fixed` | T1/T2 require §7.1/§7.8 to disclose the JSON wrapper, in-sample overlap, and derived numbers. |
| `hg-impact-safety-r1-12` | major | `fixed` | T15 covers filename retention, unauthenticated `/api/audit` (with the localhost default caveat), retention/access control, and ``verdict'' language. |
| `hg-impact-safety-r1-13` | major | `fixed` | T1 explicitly lists the RAID/DetectRL RQ1 FPR counts, 73% futility, DetectRL length/token comparison, subgroup lines, and 14/18 as affected. |

## Contested points and reasons

1. **Hourglass Section hygiene = 1, not 0.** The Goldfish's literal reading
   gives 0 because the paper has three hygiene findings (F4 TV bound in §8, F6
   oversized App. B, F8 results-internal discussion). The rubric anchor quoted
   in the finding is narrower: ``methods creep, results re-run, or new-claim
   conclusion.'' F4 is a new-claim *discussion*, F6 is an orphan artifact rather
   than methods creep, and F8 is a discussion inside results, not a re-run. A
   score of 1 is therefore defensible; with 0 the total is 4/16, still in the
   0–5 band. This is the only one of the four anchors named in the score-audit
   finding where the review does not adopt the Goldfish's 0.
2. **Evidence trace 1 and Abstract fidelity 2 are retained.** The impact-safety
   finding suggested evidence trace 0 and abstract fidelity 1 (or 0). Evidence
   trace 1 reflects that every claim has a locatable artifact; the defect is the
   artifact's validity (T1/T2/T12), which the rubric note records. Abstract
   fidelity measures whether the abstract matches the body; it does (the
   abstract even carries the near-zero-power caveat), so 2 is the fidelity
   score, and F9 charges the 14/18 evidence problem separately. Lowering either
   would conflate fidelity with validity, which is exactly the distinction the
   review is trying to preserve.
3. **The abstract is not an overclaim.** T8's original title/abstract framing
   implied drift. The abstract says ``marginal control,'' ``the designed
   multi-corpus study has not been completed,'' and ``most of those passes
   occurred where both policies had near-zero power.'' It is faithful to the
   body. The defect is the 14/18 number's evidentiary basis, not the abstract's
   wording; T8 now says so.
4. **T7 is an exposition gap, not a proof gap.** The proposition statement
   already includes the measurable complete-path score, the finite horizon, and
   the development-frozen policy. The missing step is the conditional
   exchangeability sentence; the review's recommendation no longer calls T7 a
   proof gap.
5. **The 14/18 count is arithmetically correct but not citable.** The committed
   JSON supports 14/18 and 12/14 near-zero passes, nine B cells at 0/150 power,
   and the single high-power RAID clean α=0.05 cell. Those counts are retained
   as arithmetic facts about the historical run. They are not measurements on
   the intended corpora because 10/14 passes are on JSON-wrapped rows and the
   human FPR is in-sample.

## Evidence checks performed

- `study_report.json` + `study_report_realdet.json`: 6 unique cells, 18
  cell-level rows; 14 passes; 12 of 14 passes have B and fixed power ≤2.7%;
  nine B cells have power 0/150; only RAID clean α=0.05 reaches 139/150
  (92.67%).
- Detail records: keys `hs`, `as`, `alerts`, `futility`; no `tokens`;
  `alerts` counts match the AI-side row counts. `study_report_realdet.json` and
  `study_report.json` show `human_fpr_by_subgroup` and `ai_power_by_model` with
  the same alert counts for the affected cells (keys differ on mixed cells:
  `abstracts` vs `mixed:abstracts`).
- Evaluation caches: RAID 800 records (400 human + 400 AI), DetectRL 800
  (400 + 400), RealDet 1200 (600 + 600); all 800 RAID and 800 DetectRL records
  start with `{"text"`; RealDet has no wrapper.
- Human overlap using the 100-word calibration floor: every cell's first 150
  evaluation humans = 100 development + 50 calibration; full sets 396/400 RAID
  (four 40–99-word exceptions), 400/400 DetectRL, 600/600 RealDet.
- `conformal_p` with NaN test score returns `1/(m+1)`; `np.isneginf(NaN)` is
  false; `selfcheck` uses `equal_nan=True`.
- `screen_a(actions=subset, weights=None)` calls `default_a_weights` on the
  subset; production call sites pass the full family or explicit weights.
- Audit log keeps `file.name` and drops `bytes`; `/api/audit` has no auth
  (default bind 127.0.0.1).
- Technical review compiles with `tectonic` and no overfull/underfull warnings.

## Verification

```
cd "/Users/macbookprom4/Documents/Project SteinGate/paper-reviews"
tectonic review-2026-11-03-164202.tex
```

Result: clean compile, `review-2026-11-03-164202.pdf` written, no overfull or
underfull boxes. The hourglass review is Markdown and needs no compile.

## Round-boundary note

`analysis/egm/ARTIFACT.md` still describes the round-1 artifact as T1–T11 and
9/16. It is left unchanged as the round-1 snapshot; the live review artifact is
T1–T15 and 5/16. `analysis/README.md` and `analysis/lean/README.md` are current.

## Open items handed to Elephant A

See `analysis/egm/elephant-b-handoff.md`. Most proof/Lean findings are already
resolved in the current note and Lean sources (T6, T7, path measurability,
\(-\infty\) scope, \(\alpha\) domain, freezing lemma, exact p-value, running
maximum, build pins, audit gate, prior art). The remaining items are a fresh
build/audit-log verification, the audit-gate coverage residual (HB-01), the
stale `ARTIFACT.md` snapshot, and the paper-side one-line fixes that depend on
the proof diagnosis. No proof or Lean file was edited by Elephant B.
