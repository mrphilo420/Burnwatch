# Candidate corpora — online check (2026-12-10)

Checked via the Hugging Face datasets API and GitHub. None of these is in
`ALL_CORPORA` yet; each needs a loader, license review, and deduplication audit.

| Corpus | Source | License | Size | Why consider | Blocker |
|---|---|---|---|---|---|
| Beemo | `toloka/beemo`; arXiv:2411.04032 | MIT | 2,187 examples / ~14.7 MB | expert-edited and LLM-edited machine text; editing robustness | loader and pair mapping |
| HC3 | `Hello-SimpleAI/HC3`; arXiv:2301.07597 | CC-BY-SA-4.0 | 10K–100K | human/ChatGPT comparison baseline | ChatGPT-era only |
| MAGE | `yaful/MAGE`; arXiv:2305.13242 | Apache-2.0 | 100K–1M | multi-domain, multi-generator scale | CSV label/source normalization |
| TextSight 2026 | `textsightai/ai-text-detection-benchmark-2026` | CC-BY-SA-4.0 | 700 passages (644 human, 56 AI) | frontier-model false-positive stress | too small for power |
| AuTexTification 2023 | `symanto/autextification2023`; arXiv:2309.11285 | CC-BY-NC-SA-4.0 | ~163K | English/Spanish, five domains, six generators | noncommercial |
| M4GT-Bench | `mbzuai-nlp/M4GT-Bench`; arXiv:2402.11175 | not declared | multilingual/mixed | strongest multilingual/mixed candidate | license must be requested |
| AI Text Detection Pile | `artem9k/ai-text-detection-pile` | MIT | 1M–10M | large long-form pile | GPT-2/GPT-3 era, noisy provenance |

**Recommendation.** Add Beemo first (small, MIT, editing-focused), then MAGE
(scale and generator shift), then TextSight 2026 as a false-positive stress
set. Treat M4GT-Bench as the multilingual target once its license is resolved.
Do not add the AI Text Detection Pile without provenance cleanup.


## Cross-domain spot check (RealDet calibration, α=0.05)

These are stress probes, not matched-calibration validity checks. Rates are
alerts per class at α=0.05.

| Corpus | n/class | A human/AI | A_sparse human/AI | B human/AI | fixed human/AI |
|---|---:|---:|---:|---:|---:|
| Beemo | 25 | 2/3 | 4/5 | 2/7 | 5/6 |
| TextSight 2026 | 20 | 0/7 | 1/11 | 1/10 | 2/11 |
| MAGE | 20 | 0/2 | 0/2 | 3/2 | 0/2 |
| HC3 | 20 | 0/18 | 0/20 | 0/19 | 0/20 |

HC3 and TextSight show the strongest separation; MAGE is weak under a RealDet
calibration. A matched test requires calibrating on each corpus first.


## Benchmark verdict check (2026-12-10)

The benchmark verdict card now distinguishes matched from cross-domain runs
instead of treating every human-rate deviation as a validity failure. Checked
against the saved RealDet n=50 result and live n=10 runs on the other corpora
under the current RealDet calibration:

| Corpus | n/class | Verdict badge | B separation at alpha=0.05 |
|---|---:|---|---:|
| RealDet (matched) | 50 | mixed | 64.0pts |
| Beemo | 25 | cross-domain | 20.0pts |
| HC3 | 20 | cross-domain | 95.0pts |
| TextSight 2026 | 20 | cross-domain | 45.0pts |
| MAGE | 20 | cross-domain | -5.0pts |
| ccnews | 10 | cross-domain | 30.0pts |
| CNN | 10 | cross-domain | 10.0pts |
| PubMed | 10 | cross-domain | 30.0pts |
| binoc-all (first 10) | 10 | cross-domain | 30.0pts |
| RAID | 10 | cross-domain | 60.0pts |
| DetectRL-X | 10 | cross-domain | 70.0pts |

The RealDet run is the only matched run because the active calibration is
RealDet. Its verdict is "mixed" for the correct reason: B-vs-fixed passes at
alpha=0.05 and 0.10 but fails the 20% cost limb at alpha=0.01. The other runs
are labelled cross-domain and are descriptive only. The n=10 rows are too
small for a rate comparison; they check the verdict plumbing, not corpus
quality.
