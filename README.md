# Project Burnwatch

Project Burnwatch is a Flask web platform for adaptive, conformal screening of
AI-generated text. It implements the three inspection paths and the protocol of
the manuscript (`Conformal_v2.pdf`; in-repo draft `paper/main.tex`, single file
with inlined appendix):

- Construction A: a registered detector/action family with a union-bound error budget.
  Default allocations are resolution-aware: the error budget is concentrated on
  the largest equal-weight active subset that can reject at the current
  calibration size m and level α (route actions first), so Construction A
  fulfills its rejection requirement instead of splitting α into unreachable
  equal shares. Early-decision rates for A are counted against that active-set
  size, not the full registered family.
- Simes rule: every registered action is scored, the p-values are sorted, and
  rejection happens at the first ordered rank crossing the corrected level
  α/H_K (H_K the K-th harmonic number — the reading that holds under
  exchangeability alone; plain α Simes is justified under independence/PRDS
  and is reported for comparison). Exhaustive by construction: no weights, no
  route, no early exit, so no token savings. Rank requirement
  m ≥ ⌈H_K/α⌉ − 1, between B's ⌈1/α⌉ − 1 and equal-Bonferroni A's ⌈K/α⌉ − 1.
- Construction B: a development-fixed route whose complete-path maximum is
  calibrated and may stop early. The result also reports the attestation step
  τ* — the first step where the executed prefix attains the complete maximum
  M_π, recomputed with alert stopping disabled. τ* is a diagnostic only; it
  never changes the decision.
- Mondrian/group-conditional calibration (opt-in): a B-style path whose
  p-value uses only calibration documents in the test document's word-count
  stratum (`<=128`, `129–512`, `>512` words), under within-stratum
  exchangeability, with a pooled fallback when a stratum has fewer than 20
  calibration documents. Build a compatible cache with
  `python conformal.py --calibrate --mondrian` and screen with
  `--construction Mondrian` (or `construction: "Mondrian"` in the API). The
  default paths remain pooled; the result reports `stratum`, `m_stratum`, and
  `stratum_fallback` so a sparse-stratum fallback is visible.
- Validity gate: a deterministic pre-scoring predicate (≥ 32 words). Documents
  below it return the explicit **unprocessable** outcome on all three paths —
  no score, no rank, so neither an alert nor an acquittal, just a referral to
  human review. The gate never consumes α and never fires on a scored document.
- Fixed comparison: `ll@1024` for preregistered cost and power studies.
  The primary efficiency criterion is B versus this fixed policy (≥20% lower
  mean online cost at the same α with a one-sided 95% lower bound for the
  paired power difference above −0.02); A versus B is a secondary paired
  comparison (RQ3).
- Human calibration from IMDB, Binoculars, RAID, DetectRL-X, and RealDet caches.
- Calibration diagnostics reported beside the counts: the max share (which
  route action supplies M_π, and how often), the empty-route rate, and the
  per-action failure rate. Bundles built before these fields existed still
  expose the two rates on load; the max share appears after the next
  recalibration.
- Structured benchmark reports for alert rates, power, cost, early decisions, futility, and subgroup conditions.

## Manuscript

`Conformal_v2.pdf` (repo root) is the authoritative manuscript; `paper/main.tex`
is the in-repo reverse-aligned draft (detector family, α grid, resolution floor
numbers, B-primary efficiency criterion, weight-rule clause, Simes rule,
validity gate). Build with `tectonic paper/main.tex` (pdflatex/latexmk also work when
`sn-jnl.cls` is available; the preamble falls back to a preview article class).

Revision of 4 November 2026: `paper/main.tex`/`paper/main.pdf` now include the
retitle, the corrected Lemma A.1 proof, the data-integrity audit of the
historical pilot, the Simes refinement, and the RQ1--RQ4 closure in the
Introduction and Conclusion. `Conformal_v2.pdf` is a separate 36-page PDF and
has not been regenerated from this revision; regenerate it from its source
before submission.

## Architecture

The app is organized as a **modular monolith**. New code lives under
`burnwatch/`:

- `burnwatch/domain/` — pure rank/resolution math with no Flask or torch imports.
- `burnwatch/service.py` — one `screen_document` entry point used by paste and upload.
- `burnwatch/jobs.py` — SQLite job journal with atomic claiming, restart/orphan recovery.
- `burnwatch/payloads.py` — owner-only transient spool for separate-worker payloads.
- `burnwatch/worker.py` — standalone worker process (`python -m burnwatch.worker`).
- `burnwatch/auth.py` — optional session users, scrypt password hashing, CSRF support.
- `burnwatch/config.py` — explicit configuration/report dataclasses.
- `static/store.js` — one `JobClient`/reactive store for the frontend; `static/app.js` and
  `static/app.css` are the extracted assets.

Calibration bundles now carry a v2 manifest with a configuration fingerprint,
runtime provenance, and an npz checksum. `verified_bundle` refuses to score
against a legacy or mismatched bundle. Job IDs are 128-bit, `/api/job` no longer
returns document text, and audit records include the model, corpus, calibration
fingerprint, library versions, and device.

The legacy top-level modules remain importable as compatibility shims while the
extraction continues. The template is now markup only.

### Layout

The Screen tab uses the familiar detector pattern: a compact top navigation
bar, a centered hero, a large paste/upload card with a quick strictness line and
the primary **Screen text** button inside it, then the full strictness and
advanced controls below. The result state starts with a plain-language verdict,
followed by the three construction panels and an optional style-marker
disclosure. Benchmark, History, Method, and FAQ are top-level tabs. Editing the
text or changing α, model, or detector options invalidates the current result so
an old verdict is never shown under a new setting. On phones the navigation
wraps, the evidence tables collapse behind a disclosure, and the layout uses a
single column.

### Interface modes (beta)

- **Clean, minimal UI** is on by default; it hides explanatory copy, hints, and
  panel footers. Turn it off in Settings to see the full prose.
- **Research language** is off by default. Turn it on in Settings to show
  formal definitions, formulas, and the full Method/FAQ material.
- **Help mode** is off by default. When enabled it adds contextual hotspots;
  the text follows the selected plain/research language.

### Beyond the Screen tab

- **History** lists recent runs from the SQLite journal, with model/corpus,
  alpha, outcome, and a View action that reopens a finished result. Document
  text is never stored in history.
- **Copy summary** and **Download JSON** export the current result.
- **Load sample** fills the editor with a short demonstration passage.
- **Clear** empties the editor; Cmd/Ctrl+Enter runs the screen.
- **Settings** shows the active calibration (model, corpus, m, n_dev, device,
  bottleneck action) in addition to the interface toggles.
- **Focused Construction A** (opt-in, `--sparse-a`): one development-frozen
  action (`ll@1024`) at weight 1 instead of equal weights over the maximal
  active subset. The per-action rank cutoff becomes `floor(alpha*(m+1))`
  rather than `floor(alpha*(m+1)/k)`, which is a large exact gain at low alpha
  and small m. Validity is the existing single-action case of the union bound;
  no new theorem is required. The default equal-weight plan is unchanged until
  a paired power benchmark is run.

### Turnitout evasion layer

`turnitout_layer.py` adds an evidence layer derived from the public
documentation of [Turnitout Humanizer](https://github.com/AhmadHassan-BTed/Turnitout-Humanizer)
(retrieved 8 November 2026; the repository documents the engine but does not
vendor it). The project does not call or bundle the humanizer; the layer only
encodes detection signals derived from its published rule catalog, inverting
that catalog rather than copying its transformations:

- AI/business trigger phrases that the engine's phrase table rewrites but the
  base stop-slop lexicon misses (`multifaceted`, `provides a robust framework`,
  `the interplay between`, `state-of-the-art`, `paradigm shift`, and similar);
- rare-synonym and rare-phrase substitutions, reported individually and as
  dense register clusters;
- injected hedge clusters and rotated discourse markers;
- uncommon determiner swaps, sentence-fusion connectors, nominalizations, and
  appositive definitions;
- invisible and look-alike Unicode: zero-width characters, bidi controls,
  variation selectors, soft hyphens, fullwidth/mathematical Latin, and
  mixed-script homoglyphs;
- supporting rhythm, lexical-diversity, and zlib/lzma compression metrics.

`slop.scan()` returns this report under `turnitout` and exposes
`combined_total`/`combined_density_per_100` for display. The layer's
high-confidence stream is also registered as the `turnitout` conformal action
(`conformal.DETECTORS`, route step `turnitout@1024`), so it participates in
the A/Simes/B decisions. That grows the registered family from K = 16 to
K = 20 (K = 28 with Binoculars + Fast-DetectGPT), so a calibration bundle
must match the new score map. `app.py` can upgrade an existing compatible
cache without re-scoring the model over the calibration corpus: it re-scores
only the development split, computes the lexical turnitout columns for every
document, and writes a new manifest. The previous cache is kept as
`*.pre-turnitout.npz`. `slop.per_word_marks` and `SLOP_VERSION` are unchanged.
The layer's 0–100 display score is a heuristic, not a calibrated probability.
It flags humanizer fingerprints; it does not establish AI authorship.

For a single-process deployment, use `wsgi.py`:

```bash
waitress-serve --listen=127.0.0.1:5010 wsgi:application
```

Do not run multiple *web* processes: the model runtime is single-owner and the
SQLite job journal is the coordination point. A separate worker process is
supported:

```bash
# Terminal 1: web tier only
python app.py --no-worker

# Terminal 2: one worker process
python -m burnwatch.worker
```

For a hosted/small-team deployment, enable session auth and create users:

```bash
export BURNWATCH_AUTH=1
export BURNWATCH_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
python -m burnwatch.auth alice 'choose-a-password'
python app.py
```

Session-authenticated POSTs require the CSRF token emitted in the page's
`csrf-token` meta tag. Service clients may instead set
`BURNWATCH_API_TOKEN` and send `Authorization: Bearer <token>`. Without
either, the launcher refuses a non-loopback bind.

## Accessibility

The interface targets WCAG 2.2 AA. It includes a skip link, landmarks, ARIA
tabs with arrow-key navigation, labelled inputs, live status regions, visible
focus styles, keyboard-operable help hotspots, focus-managed dialogs, and
reduced-motion handling. Automated axe-core checks against the WCAG 2.0/2.1/2.2
A/AA rule sets pass at desktop and mobile widths; automated checks are not a
substitute for manual assistive-technology testing.

## Construction variants

The prototype exposes two diagnostic variants beyond the manuscript defaults:

- **Focused A** (`A_sparse`): fixed weights 0.6 on `ll@1024` and 0.4 on
  `logrank@1024`. It trades family breadth for larger per-action rank cutoffs
  and uses the same union bound. On the held-out RealDet test (`n=50`/class,
  `m=4000`), it raised AI alerts from 6/50 to 9/50 at α=0.01, 11/50 to 22/50 at
  α=0.05, and 15/50 to 33/50 at α=0.10, with no additional human alerts; it did
  not save tokens. This is one corpus and one model, not multi-corpus validation.
- **Full-family B** (`B_full`): calibrates the terminal maximum over every
  registered action instead of the six-step route. It is valid by the same
  containment but more conservative. On the same held-out test it was weaker
  than route B (7/50, 27/50, 31/50 vs 24/50, 34/50, 42/50 at
  α=0.01/0.05/0.10), so it remains a diagnostic.

`A_sparse2` is a second sparse plan (0.7 `ll@1024`, 0.3 `rank@1024`) for
ablation. The default A/B paths are unchanged.

## Benchmarks

The web benchmark evaluates **A, focused A (`A_sparse`), Simes, B, full-family
B (`B_full`), and the fixed `ll@1024` comparator** in one run. Cost is measured
in actual tokenizer tokens, not words, and Construction A's cost reflects its
last executed budget rather than always charging the full 1,024-token budget.
Each row and paired comparison reports `cost_basis: "tokens"`; the result also
reports `n_actions`, `sparse_a`, and the matched/cross-domain flag. Human
evaluation documents are held out past the calibration pool when the corpus
matches. Length-stratified (Mondrian) calibration is available in the CLI; the
web benchmark currently reports pooled rows.

The benchmark verdict is computed per run, not from a fixed corpus label:
matched runs check human rates against nominal α, while cross-domain runs are
labelled **cross-domain** and their human and efficiency readings are
descriptive only. Separation is read from the primary B row nearest α=0.05;
the primary efficiency criterion is B vs fixed `ll@1024` (cost ≤80% and paired
power lower bound above −2pts), and B vs A is secondary. Every α is reported
separately, so a run that passes at one α and fails at another is shown as
mixed rather than averaged.

The paper's proper test is a held-out RealDet run with 50 documents per class,
GPT-2, `m=4000`, six constructions, token-based cost, and 95% Wilson intervals.
B met the joint ≥20% cost and power non-inferiority criterion at α=0.05 and
0.10 but not at 0.01 (18.4% saving); focused A improved AI alerts at α=0.05 and
0.10. This is a single-corpus test, not a multi-corpus validation.

### Candidate corpora checked online (2026-12-10)

Beemo, HC3, MAGE, and TextSight 2026 are wired into the benchmark loader and
`ALL_CORPORA`; AuTexTification 2023, M4GT-Bench, and AI Text Detection Pile
remain registry-only until their licenses and loaders are resolved.

| Corpus | License | Size | Best use |
|---|---|---|---|
| [Beemo](https://huggingface.co/datasets/toloka/beemo) | MIT | 2,187 examples | expert/LLM-edited text; editing robustness |
| [HC3](https://huggingface.co/datasets/Hello-SimpleAI/HC3) | CC-BY-SA-4.0 | 10K–100K | historical human/ChatGPT baseline |
| [MAGE](https://huggingface.co/datasets/yaful/MAGE) | Apache-2.0 | 100K–1M | multi-domain/generator scale |
| [TextSight 2026](https://huggingface.co/datasets/textsightai/ai-text-detection-benchmark-2026) | CC-BY-SA-4.0 | 700 passages | frontier-model false-positive stress; too small for power |
| [AuTexTification 2023](https://huggingface.co/datasets/symanto/autextification2023) | CC-BY-NC-SA-4.0 | ~163K | multilingual EN/ES; noncommercial |
| [M4GT-Bench](https://github.com/mbzuai-nlp/M4GT-Bench) | not declared | multilingual/mixed | strongest multilingual candidate; request license |
| [AI Text Detection Pile](https://huggingface.co/datasets/artem9k/ai-text-detection-pile) | MIT | 1M–10M | large long-form pile; GPT-2/GPT-3 era, low priority |

Cross-domain spot checks at α=0.05 with RealDet calibration (not validity checks; calibration corpus differs):

| Corpus | n/class | A human/AI | A_sparse human/AI | B human/AI | fixed human/AI |
|---|---:|---:|---:|---:|---:|
| Beemo | 25 | 2/3 | 4/5 | 2/7 | 5/6 |
| TextSight 2026 | 20 | 0/7 | 1/11 | 1/10 | 2/11 |
| MAGE | 20 | 0/2 | 0/2 | 3/2 | 0/2 |
| HC3 | 20 | 0/18 | 0/20 | 0/19 | 0/20 |

These are small cross-domain stress probes, not matched-calibration tests. HC3
and TextSight show the most separation; MAGE is weak under RealDet calibration.
A live n=10 check of the remaining benchmark corpora (ccnews, cnn, pubmed,
binoc-all, RAID, DetectRL-X) also returned **cross-domain** verdicts under the
current RealDet calibration; B separation ranged from weak (CNN, 10pts) to
strong (RAID and DetectRL-X, 60–70pts). These are plumbing checks, not validity
results.

The registry is in `data.CANDIDATE_CORPORA`.

The benchmark is a validity/power diagnostic, not a leaderboard entry. See
`analysis/arxiv-benchmark-research-2026-12-10.md` for the arXiv papers behind
the protocol and the remaining gaps (length bins, attack cells, independent
audit size).

## Run the Web App

```bash
python3 -m venv env
source env/bin/activate
pip install -r requirements.txt
python app.py --corpus realdet --m 4000 --n-dev 50
```

The default `--m 4000` is the smallest round size at which every cell of the
counts table fits: at K = 20 the binding count is the corrected Simes rule at
α = 0.001 (m ≥ 3,597), and at K = 28 (binoculars + Fast-DetectGPT) it is
m ≥ 3,927. Calibration needs `m + n_dev` human documents from the corpus, so
the Binoculars pools are built from both generator splits and topped up with a
documented supplement when short (`ccnews` 4,666 · `cnn` 2,271+ ·
`pubmed` 2,211+ · `binoc-all` 9,148 · `realdet` 62,972 · `raid` 13,148 ·
`detectrl` 15,594). A pool that still cannot serve the requested size fails
with the pool size, the maximum feasible `--m`, and the corpora that fit.

Open `http://127.0.0.1:5010`. A single scan accepts up to **10,000
characters** of pasted text; uploaded files are scored on the first 10,000
characters. Accepted uploads are PDF, DOCX, TXT, and MD, up to 20 MB; DOCX
paragraphs and tables are extracted, and a scanned PDF with no extractable
text is rejected with an informative error. Calibration is cached under
`calibration_cache/`.
The server writes privacy-preserving, append-only decision records to
`audit_log.jsonl`; configure another path with `--audit-log` or
`BURNWATCH_AUDIT_LOG`. Recent records are available at `/api/audit`.

Audit records contain configuration, p-values, steps, verdicts, timings, and
errors. They deliberately exclude document text and uploaded bytes. The schema
is versioned with `schema_version: 1`. `/api/audit` also reports job-level
p50/p95/max latency for completed jobs.

Uploaded files default to the calibrated first-prefix view. The upload panel
also supports a seeded random contiguous window for exploratory inspection;
the selected seed and word position are shown in the result and audit metadata.
Random-window results are not covered by the current prefix calibration bundle,
so they must not be used as calibrated error-rate evidence until calibration is
rebuilt with the same sampling policy.

## Run the Empirical Study

```bash
python study.py --corpora raid detectrl realdet --out study_report.json
```

The committed `study_report.md` is a **historical** run (generated before the
active-set early-decision fix); regenerate it before treating early-decision
or subgroup fields as current. The designed multi-corpus evaluation study
from the six-month plan is not complete.

The study compares A, B, and the fixed comparator across clean and synthetic
mixed-authorship conditions. Paraphrase cells run only when the source cache
contains explicit paraphrase/attack records; clean-text re-pairing is not
treated as paraphrasing. Reports include:

- mean inspected tokens and savings;
- human alert rate and AI detection power;
- early-decision rates and Construction B futility rates;
- paired B-versus-fixed power and cost criteria;
- observed length bins, explicit `plain_text` output type, and available source/domain labels.

For generator-shift analysis, run the study with `ccnews`, `cnn`, or `pubmed`;
their paired records preserve the Binoculars `falcon7` and `llama2_13` source
labels. Recommended RAID/DetectRL/RealDet caches expose only the metadata they
actually contain.

Unknown dataset metadata is reported as `unknown`, not inferred as a generator
or domain. Synthetic 50/50 mixed-authorship splices are labeled as synthetic.

## Tests

```bash
source env/bin/activate
python -m unittest discover -s tests -v
```

The suite currently has 142 tests. It covers conformal rank rules, all three
constructions (including the Simes region and its α/H_K correction), the
validity gate and the unprocessable outcome, Construction B attestation,
calibration diagnostics and bundle persistence (current and legacy caches),
manifest/checksum refusal, fixed-policy comparison, early stopping, document
extraction, data metadata handling, the audit API, SQLite job restart recovery,
session login/CSRF, the Turnitout evasion layer and its registered action,
cache upgrade path, and the privacy boundary that strips text from job results.
`tests/test_detection.py` additionally screens real human and AI documents
through the full path with the cached gpt2 calibration — human documents must
stay under the false-alert level while AI documents are flagged far more often —
and is skipped when no sufficiently large calibration is cached.

## CLI Screening

```bash
python conformal.py --screen document.txt --construction B --alpha 0.05
python conformal.py --screen document.txt --construction Simes --alpha 0.05
python conformal.py --screen document.txt --construction both --alpha 0.05
```

The printed JSON includes `slop`: the base stop-slop markers plus the
`turnitout` evasion layer. `--construction` accepts `A`, `B`, `Simes`, and
`both` (all three paths on one score table). The calibration counts printed by `resolution_table` now carry the
Simes column and the Table 2 reference sizes: equal-weight A (⌈K/α⌉ − 1), B
(⌈1/α⌉ − 1), Simes (⌈H_K/α⌉ − 1), the zero-error audit sizes (59 / 299 / 2,995
for α = 0.05 / 0.01 / 0.001 at γ = 0.05), the 10/α reference tail, and the
uniformity grid ⌈log(2/η)/(2ε²)⌉ = 18,445 at ε = 0.01, η = 0.05.

An alert flags a document for review; it does not establish AI authorship or
misconduct. A non-alert is insufficient evidence, not proof of human authorship.
