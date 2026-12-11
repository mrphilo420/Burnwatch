# arXiv research for benchmark fixes — 2026-12-10

**Mode:** targeted literature scan (deep-research / three-way scan), not a
systematic review. Search source: arXiv API. Query themes: conformal
calibration for AI-text detection, machine-generated-text benchmarks, detector
families, length-conditional calibration, multiple testing, and e-values.

## Research question

What should the Burnwatch benchmark measure, and which published designs should
it follow, so that the reported false-alert rate, power, and cost are
comparable across A, Simes, B, and the fixed `ll@1024` comparator?

## Core papers

| Paper | arXiv | Why it matters for Burnwatch |
|---|---|---|
| **Two Conformal Constructions for Adaptive Within-Document AI-Text Screening** | [2609.31547](https://arxiv.org/abs/2609.31547) | The paper this repository implements. It defines A, B, the pathwise guarantee, and the calibration-count questions. |
| **Reliably Bounding False Positives: A Zero-Shot MGT Detection Framework via Multiscaled Conformal Prediction** | [2505.05084](https://arxiv.org/abs/2505.05084) | Directly applies conformal prediction to machine-generated text and introduces **RealDet**. It makes FPR control the primary endpoint, not accuracy. This is the closest external benchmark design to Burnwatch. |
| **How Short Is Too Short? Length-Conditional Calibration and Abstention for Detecting AI-Generated Text** | [2611.10901](https://arxiv.org/abs/2611.10901) | Gives a closed form for how a threshold’s FPR changes with passage length and calibrates thresholds **within length bins**. It reports 5.0% FPR in every detector–length cell, whereas a single 200-token threshold gives 29% for Binoculars at 10 tokens. This directly supports the opt-in Mondrian/length-stratified path. |
| **Testing for Outliers with Conformal p-values** | [2104.08279](https://arxiv.org/abs/2104.08279) | The canonical conformal p-value / multiple-testing reference. It shows marginal validity and dependence across test points, and gives stronger FDR control under additional constructions. Burnwatch’s single-document global-null reading should cite this line. |
| **A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification** | [2107.07511](https://arxiv.org/abs/2107.07511) | Reference for the conformal rank, exchangeability, distribution shift, outliers, and abstention. Useful for explaining why a conformal p-value is not a posterior probability. |
| **Beyond Neyman-Pearson: e-values enable hypothesis testing with a data-driven alpha** | [2205.00901](https://arxiv.org/abs/2205.00901) | Explains the e-value alternative and why Burnwatch deliberately does **not** multiply conformal ranks into an e-process. Useful for the “no e-process” scope statement. |
| **Axioms for validity: from tests, e-values and p-values to decisions** | [2605.28429](https://arxiv.org/abs/2605.28429) | Recent formal treatment of data-dependent levels; relevant to any future sequential/anytime-valid extension. |
| **Localized Conformal Prediction** | [2106.08460](https://arxiv.org/abs/2106.08460) | A test-adaptive local conformal construction. Relevant as a future alternative to fixed Mondrian strata. |
| **Spotting LLMs With Binoculars** | [2401.12070](https://arxiv.org/abs/2401.12070) | Contrasting-model detector and the source of the cc_news / cnn / pubmed evaluation corpora. |
| **Fast-DetectGPT** | [2310.05130](https://arxiv.org/abs/2310.05130) | Conditional-probability-curvature detector; one of the optional registered actions. |
| **DetectGPT** | [2301.11305](https://arxiv.org/abs/2301.11305) | Probability-curvature baseline; the expensive comparator outside the default family. |
| **DetectLLM** | [2306.05540](https://arxiv.org/abs/2306.05540) | Log-rank and likelihood–rank detectors; supports the rank/log-rank actions. |
| **RAID: A Shared Benchmark for Robust Evaluation of MGT Detectors** | [2405.07940](https://arxiv.org/abs/2405.07940) | 6M+ generations, 11 models, 8 domains, 11 attacks, 4 decoding strategies. Shows detectors are easily fooled by attacks, sampling variation, and unseen models. Required for an adversarial-robustness claim. |
| **DetectRL: Benchmarking LLM-Generated Text Detection in Real-World Scenarios** | [2410.23746](https://arxiv.org/abs/2410.23746) | Real-world domains, human revisions, spelling noise, writing-style shifts, and length effects. Required for a real-world robustness claim. |
| **Rethinking AI-Generated Text Detection: A Strong Baseline and the Distribution-Shift Problem That Remains** | [2607.03680](https://arxiv.org/abs/2607.03680) | A plain fine-tuned RoBERTa matches specialized detectors in-distribution; the remaining problem is distribution shift. Important negative control: benchmark in-distribution and shifted settings separately. |
| **Paraphrasing evades detectors of AI-generated text, but retrieval is an effective defense** | [2303.13408](https://arxiv.org/abs/2303.13408) | Paraphrase attack baseline. Mixed-authorship and paraphrase cells need this. |
| **SilverSpeak: Evading AI-Generated Text Detectors using Homoglyphs** | [2406.11239](https://arxiv.org/abs/2406.11239) | Homoglyph/Unicode evasion. Supports the turnitout layer’s Unicode checks as an attack-robustness component. |

## What the literature implies for the benchmark

1. **FPR control is the primary endpoint, not accuracy.** MCP (2505.05084) and
   the length paper (2611.10901) both calibrate the false-positive rate. The
   benchmark should report human alert counts with binomial confidence
   intervals, not only point estimates.
2. **Calibrate within length strata.** A single threshold’s FPR can move from
   ~1% to ~29% as length falls (2611.10901). Burnwatch’s pooled benchmark can
   hide this. Report per-length-bin human/AI rates and include the Mondrian
   path in the benchmark, not only in the CLI.
3. **Separate in-distribution from shifted evaluation.** 2607.03680 shows
   strong in-distribution detectors degrade under domain/generator shift.
   The benchmark should label `matched` vs `cross-domain` cells and not pool
   them into one average.
4. **Use the same cost basis for every construction.** The benchmark must
   report actual tokenizer tokens, not words, and A’s cost must reflect its
   early exit. Otherwise B-vs-A savings are biased.
5. **Include the fixed comparator and Simes.** The manuscript’s primary
   comparison is B vs `ll@1024`; the benchmark currently defaults to A/B only.
   Add `fixed` and `Simes` rows so the table matches the paper’s claims.
6. **Report family size and sparse-A plans.** Simes/Bonferroni power depends
   on K. The benchmark should report `n_actions`, `a_n_active`, and whether
   sparse A is active. The exact cutoff arithmetic in
   `analysis/power-review-2026-12-10.md` should be visible beside the rates.
7. **Use paired tests for power differences.** The paired AI-document
   difference with a one-sided lower bound is the right design; keep it, but
   label the cost basis (AI-side vs all-document) explicitly.
8. **Treat attacks as cells, not averages.** RAID (2405.07940) and DetectRL
   (2410.23746) show attacks and human revisions change rankings. Report
   clean, paraphrased, homoglyph, and mixed-authorship cells separately.
9. **Do not claim “state of the art.”** The benchmark is a validity/power
   diagnostic for Burnwatch’s constructions, not a leaderboard entry. The
   baseline-first result (2607.03680) argues against leaderboard-style claims.

## Concrete benchmark protocol for Burnwatch

For each corpus and model:

1. **Split:** development / calibration / held-out evaluation; human
   evaluation documents must be disjoint from calibration.
2. **Cells:** matched vs cross-domain; clean vs paraphrased/homoglyph/mixed;
   length bins (`<=128`, `129–512`, `>512` words).
3. **Constructions:** A (equal-weight and sparse), Simes, B (pooled and
   Mondrian), fixed `ll@1024`.
4. **Levels:** α = 0.001, 0.01, 0.05, 0.1.
5. **Endpoints:**
   - human alert rate with Clopper–Pearson upper bound;
   - AI alert rate / power;
   - paired AI power difference with one-sided 95% lower bound;
   - actual tokens inspected (not words), actions executed, early-decision
     and futility rates;
   - resolution status (`m_required`, `first_viable_step` for Simes).
6. **Report:** one row per construction × α × cell, with `matched`,
   `cost_basis`, `n_actions`, `a_n_active`, and `sparse_a`.

## Gaps / caveats

- The arXiv scan is targeted, not exhaustive. A PRISMA-style review would need
  database search, inclusion criteria, and risk-of-bias assessment.
- The two most directly relevant external papers (2505.05084 and 2611.10901)
  are recent and have not been independently replicated in this repository.
- RealDet is introduced by 2505.05084; its exact license and split should be
  checked before publication.
- The e-value literature is cited only to delimit scope; Burnwatch does not
  implement an e-process.

## Source verification notes

All arXiv IDs above were resolved through the arXiv API on 2026-12-10 and
their titles/abstracts were read. No claim in this note depends on a paper
that was not retrieved. The benchmark recommendations are design implications,
not empirical results from this repository.
