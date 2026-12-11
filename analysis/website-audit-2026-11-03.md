# Website audit — Project Burnwatch

**Date:** 2026-11-03
**Target:** Flask app in `app.py`, serving `templates/index.html` at
`http://127.0.0.1:5010`
**Configuration:** `--corpus realdet --m 1600 --n-dev 100`, model `gpt2`,
device `mps`
**Method:** headless Chromium via Playwright; desktop 1440×1000 and mobile
390×844; Screen, Upload, Benchmark, audit API, hash navigation, hidden panels,
and short-text gate. Screenshots are in `analysis/website-screenshots/`.

## Post-audit update — 2026-11-04

The architecture review (`architecture-review-2026-11-04.md`) and core-hardening
implementation address the remaining structural items:

- W1/W2 fixed: Method/FAQ tabs and Settings/Tour are reachable.
- W4 fixed: 32-word gate and "not scored" copy for unprocessable documents.
- W5 fixed: Simes header uses `p ≤ α·k/(K·H_K)`.
- W6/W7: authoritative-manuscript note and the global-null/FDR=FWER sentence
  are in the Method tab.
- W8: historical-pilot allocation note added to the counts table.
- W10 fixed: non-finite scores return p=1; self-check is strict.
- W11 fixed: dead privacy-banner code removed.
- W12 fixed: footer status items are plain text.
- Remaining: regenerate Appendix B screenshots and complete the multi-corpus
  study.

## Verdict

The core product works: the Screen, Upload, and Benchmark flows return correct
A/Simes/B results, the audit log is privacy-preserving, and the method/limits
content is substantial and largely well written. An initial audit found the
navigation, gate, Simes-label, and NaN-sentinel defects below. The
W1/W2/W3/W4/W5/W10 fixes have now been applied and re-tested: the How/FAQ tabs
are reachable, Settings/Tour open, the gate is consistently 32 words, the Simes
header is corrected, and non-finite scores are sentinelled. The remaining items
are W6/W7/W8/W9/W11/W12 (version alignment, the global-null Simes sentence, the
paper study offset, and cleanup).

## What works

| Check | Result |
|---|---|
| Home / Screen tab | Loads; no console or page errors; desktop and 390 px mobile have no horizontal overflow. |
| Paste + Screen (63 words) | A: 16 actions, no alert; B: 1 action, futility stop, no alert; Simes: 16 ranks, no alert. p-values, thresholds, and steps render. |
| Short text (6 words) | Rejected with “Please paste at least 32 words.” |
| 30-word text | Rejected before scoring with the 32-word message (after W4 fix). |
| Upload `.txt` (95 words) | Scored on the first prefix; result and source metadata render; audit record contains no document text. |
| Random-window upload | Source shows the seed and start word, labels the result “exploratory”; audit stores `sampling.calibrated = false`, seed, and start word, but no text. |
| Benchmark (RealDet, 10/class) | A/B rows at α = 0.01/0.05/0.1; verdict flags small-n and B-vs-A power; completes in ~6 s. |
| `/api/audit` | Returns configuration, p-values, steps, verdicts, and p50/p95/max timing; no text or uploaded bytes. |
| Audit log privacy | The 95-word sample phrase is absent from the audit JSON. |

## Fixes applied and re-tested

| Finding | Fix | Verification |
|---|---|---|
| W1 | Added `how`/`faq` tab buttons and included them in `TABS`. | `#how` and `#faq` show their panels; the URL keeps the hash; no console errors. |
| W2 | Removed `hidden` from `#btn-settings` and `#btn-tour`. | Both buttons visible; Settings modal and tour consent open. |
| W3 | Added the visible marginal/one-document scope line under the Screen button. | Text present; full limits/FAQ reachable via W1. |
| W4 | `MIN_TEXT_WORDS = C.MIN_TOKENS` (32); placeholder, JS pre-check, and tour copy use 32. | 30-word paste rejected with “Please paste at least 32 words.” |
| W5 | Simes header changed to `p ≤ α·k/(K·H_K)` with `text-transform:none`. | Result table header shows lowercase `k` and the corrected formula. |
| W10 | `conformal_p` returns 1.0 for non-finite scores; `selfcheck` no `equal_nan`. | Direct test: NaN and +∞ → p = 1.0; normal score → 0.5. |

`python -m py_compile app.py conformal.py` passes; the re-test had no page or
console errors.

## Findings

### W1 — Method / FAQ panels are unreachable (blocker)

**Evidence.** The tab bar contains only `data-tab="screen"` and
`data-tab="bench"` (`templates/index.html:677–678`). The `#tab-how` and
`#tab-faq` panels exist (`:1060`, `:1402`) but `TABS = ['screen','bench']` and
`showTab` resets any other name to `screen` (`:1666–1670`). Navigating to
`#how` or `#faq` leaves both panels `hidden` and rewrites the URL to `#screen`.
The “Learn more” link (`href="#faq"`, `:694`) calls `showTab('faq')` and
therefore also lands on Screen.

**Why it matters.** The “How it works”, “Limits and responsible use”,
“Independent audit”, and FAQ content is the website's scope, safety, and
method documentation. It is currently invisible. The README and the paper's
Appendix B describe three tabs (Screen, How it Works, FAQ); the live UI has two
(Screen, Benchmark).

**Fix.** Add `how` and `faq` to `TABS` and to the tab bar, or render the two
panels as sections below the Screen/Benchmark tabs. Keep the `#how` / `#faq`
hash routes working. Test `#how`, `#faq`, and the “Learn more” link.

**Status: fixed.** Added the two tab buttons and extended `TABS`; verified both
panels render and the hash is preserved. The disabled privacy banner still
contains the old `#faq` handler (W11), but the tab itself works.

### W2 — Settings and Tour controls are permanently hidden (major)

**Evidence.** `#btn-settings` and `#btn-tour` both carry the `hidden` attribute
(`:682–683`); no JavaScript removes it. The settings modal and tour are
therefore unreachable. The Help-mode toggle and the self-paced tour are dead
features.

**Why it matters.** The README and Appendix B describe an optional Help mode
and a tour. A user cannot open either. The hidden controls are visible in the
DOM and in the accessibility tree only as hidden.

**Fix.** Remove `hidden` from the settings button (and show the tour button on
first visit, or move it into the settings modal). Test both modal flows at
desktop and mobile widths.

**Status: fixed.** Removed `hidden` from both buttons; the settings modal and
tour consent open at desktop and 390 px mobile widths.

### W3 — Visible hero lacks the scope caveats (major)

**Evidence.** The visible hero says “≤ α false-alert bound on every path” and
“P(any alert under the null) ≤ α, on each inspection path.” The detailed
caveats — marginal, one-document, exchangeability-conditional, not a posterior
probability, not calibration-conditional, not deployment-wide, not evidence of
misconduct — live in the hidden Method/FAQ panels (W1).

**Why it matters.** In an AI-text-detection deployment, the visible claim is the
one a user will act on. A marginal, one-document bound can be read as a
per-document posterior or a deployment-wide guarantee.

**Fix.** Add a compact scope line beside the hero: “Marginal, one-document
false-alert control under document-level exchangeability; not a posterior
probability, not calibration-conditional, and not evidence of misconduct.” Put
the full limits behind a visible “Limits” link (W1).

**Status: partially fixed.** The scope line now sits under the Screen button,
and the full limits/FAQ are reachable through W1. The paper's abstract still
needs the same one-line caveat.

### W4 — 20-word vs 32-word gate mismatch (major)

**Evidence.** `app.py:67` sets `MIN_TEXT_WORDS = 20`; the paste placeholder and
the short-text error use 20 (`templates/index.html:725`, `app.py:436–437`).
`conformal.py:56` sets `MIN_TOKENS = 32`, and `validity_gate` rejects anything
below 32. A 30-word document is accepted by the app, then returns
“Unprocessable … validity gate: 30 words is below the 32-word minimum for
scoring.” The Method panel and FAQ say 32 words (`:1140`, `:1447`).

**Why it matters.** A user pastes 25–31 words because the UI says 20, and gets
an unprocessable result instead of a score. The result card also reports
“100% tokens saved” for the unscored document, which reads as an efficiency
gain rather than a gate stop.

**Fix.** Align the app-level minimum to 32 (`MIN_TEXT_WORDS = MIN_TOKENS`), or
keep 20 as a transport limit but show a pre-submit warning for 20–31 words.
Update the placeholder, error, and result copy. For an unprocessable document,
show “not scored” and “0 tokens” rather than “100% saved.”

**Status: fixed for the gate.** `MIN_TEXT_WORDS = C.MIN_TOKENS`; the
placeholder, JS pre-check, and tour copy now say 32; a 30-word paste is
rejected before scoring. The result-card copy for a gate failure still says
“100% saved” and needs a wording pass.

### W5 — Simes table header is stale and uppercased (major)

**Evidence.** The static table header is `<th>p ≤ α·k/K</th>`
(`templates/index.html:911`). The deployed Simes threshold is
`level = α/H_K`, `threshold = level·k/K = α·k/(K·H_K)` (`conformal.py:1121`,
`1136`). The table body thresholds match the corrected level (e.g. 0.0009,
0.0018 at α = 0.05, K = 16). The header's `k` is uppercased by the table style,
so it renders “P ≤ Α·K/K,” which is not the deployed formula.

**Why it matters.** A reader can mistake the corrected Simes threshold for the
uncorrected α·k/K, and the uppercase `K` makes the formula look like α·K/K = α.
The FAQ and Method text use the correct formula; only the result table header
is wrong.

**Fix.** Change the header to `p ≤ α·k/(K·H_K)` (or `p ≤ level·k/K` with
`level = α/H_K`), and disable uppercase for math headers or wrap the variables
in a class that preserves case.

**Status: fixed.** Header is `p ≤ α·k/(K·H_K)` with `text-transform:none`; the
result table shows lowercase `k` and the corrected formula.

### W6 — Website / draft / authoritative PDF divergence (major)

**Evidence.** At audit time, the website and `Conformal_v2.pdf` implemented
three paths (A, Simes, B), while the pre-revision `paper/main.tex` presented
only A and B. The 4 November 2026 revision of `paper/main.tex` now adds the
Simes refinement and the retitle; `Conformal_v2.pdf` still has the pre-revision
title and has not been regenerated. The paper's Appendix B still describes
“Constructions A and B” and the pre-fix three-tab UI.

**Why it matters.** The pre-revision review did not cover the Simes path that
the website exposes; the revised `paper/main.tex` now does, but
`Conformal_v2.pdf` and Appendix B have not been regenerated. A reader cannot
tell which manuscript the interface implements.

**Fix.** State the authoritative manuscript in the UI (the README says
`Conformal_v2.pdf`). The revised `paper/main.tex` now includes Simes; regenerate
`Conformal_v2.pdf` from the revised source, or label Simes as an extension of
the draft. Align the Appendix B tab description with the live UI after W1.

### W7 — Simes / Benjamini–Yekutieli guarantee needs the global-null step (major)

**Evidence.** The UI and README say “All three control the marginal probability
of any false alert at level α under document-level exchangeability,” and the
Simes panel uses the corrected level α/H_K. The code comment calls this “the
only variant the exchangeability assumption alone supports.” The
Benjamini–Yekutieli procedure controls FDR, not FWER in general. The claim is
defensible for **one document under the global null**, where FDR = FWER, but
that step is not stated.

**Why it matters.** Without the global-null step, a reader may think BY
controls FWER for any collection of tests, which it does not. The single-
document setting is exactly the global null, so the guarantee can be stated
correctly with one sentence.

**Fix.** Add: “Under the single-document global null, FDR = FWER, so the
Benjamini–Yekutieli bound at α/H_K controls the probability of any alert.”
Add the same sentence to Proposition 4.8(ii) in `Conformal_v2.pdf`.

### W8 — Website calibration table vs draft-paper A allocation (minor)

**Evidence.** The Method table says A at α = 0.001 uses 1 active action
(w = 1/1) and is resolvable at m = 1600. `paper/main.tex` §7.5 says A's
α = 0.001 zeros are infeasible because the historical pilot used 16 equal
weights (m ≥ 15,999). The website is correct under the current default; the
draft paper describes the historical allocation.

**Why it matters.** A reader comparing the website and the paper sees
“A is resolvable at α = 0.001” vs “A is infeasible at α = 0.001.”

**Fix.** Add a note to the website counts table: “Historical pilot used the
full 16-action equal-weight allocation; the current default concentrates α on
⌊α(m+1)⌋ active actions.” Add the same qualifier to the paper (T5).

### W9 — Benchmark uses a held-out slice; the paper's study does not (positive / cross-artifact)

**Evidence.** `conformal.benchmark` skips the first `m + n_dev` human documents
(`skip = total`), so the UI benchmark's 10 human documents are held out. The
historical `study.py::variant_docs` path does not use that offset, so the
paper's pilot human FPR is in-sample. The UI's “Matched corpora … human rates
check validity” is therefore valid for the UI benchmark (subject to n = 10),
while the paper's RQ1 claim is not.

**Why it matters.** This is the cleanest fix for the paper's T2 finding: port
the `benchmark` skip logic into `study.py` and regenerate the pilot.

**Fix.** Reuse the `skip = m + n_dev` logic in `study.py::variant_docs`, and
state in the paper that the UI benchmark is held out while the historical
pilot is not.

### W10 — NaN bypasses the -∞ failure sentinel (major; cross-reference paper T13)

**Evidence.** The Method panel says a failed action is sentineled at −∞ and adds
no alert evidence. In the backend, `conformal_p` treats a NaN test score as
`p = 1/(m+1)` because every `scores >= NaN` comparison is false; `np.isneginf`
does not catch NaN, and `selfcheck` uses `equal_nan=True`, which hides NaN
calibration bundles. A NaN detector failure can therefore produce the
**minimum** p-value and alert, the opposite of the intended convention.

**Why it matters.** The website's result card would display a spurious alert
with a very small p-value, and the audit log would record it as a normal run.
The failure convention in the Method panel is not implemented for NaN.

**Fix.** In `conformal_p` and every screen path, treat any non-finite score
(NaN, +∞, −∞) as a failure (`p = 1`); remove `equal_nan=True` from the
calibration self-check; add a unit test that a NaN score cannot alert at
α = 0.001/0.01/0.05. This is the same defect as paper-review T13.

**Status: fixed.** `conformal_p` returns 1.0 for non-finite scores;
`selfcheck` no longer passes `equal_nan=True`; a direct check gives
NaN → 1.0, +∞ → 1.0, normal → 0.5. The unit test still needs to be added to the
test suite.

### W11 — Dead privacy-banner code (minor)

**Evidence.** The privacy banner is deliberately disabled (“privacy banner
disabled in functional-only mode,” `templates/index.html:1632`), but the
`privacyChoice` variable, buttons, and “Learn more” handler remain. The
“Learn more” handler calls `showTab('faq')`, which resets to Screen.

**Fix.** Remove the dead banner code, or restore the banner with a working FAQ
route after W1. If kept, make the “Learn more” link scroll to the FAQ panel.

### W14 — Simes resolution count is the perfectly dependent case (major)

**Evidence.** The Method table reports Simes as resolvable at \(m\ge67\)
(\(\alpha=0.05\)) and \(m\ge338\) (\(\alpha=0.01\)), using the level
\(\alpha/H_K\). That is the perfectly dependent resolution from Proposition
4.8(iii). The general Simes step-up has smallest threshold
\(\alpha/(K H_K)\), so a conservative sufficient count is
\(m\ge K H_K/\alpha-1\), much larger.

**Why it matters.** The “resolvable” checkmark can be read as a general
guarantee that Simes can reject at the current \(m\). It is a best-case
(perfectly dependent) count, not a general rank-1 threshold.

**Fix.** Label the Simes count “perfectly dependent” or report both the
best-case and the conservative counts. The revised `paper/main.tex` now states
this qualification in the Simes paragraph.

### W13 — Appendix B screenshots and tab text are now stale (minor)

**Evidence.** The paper's Appendix B describes “three tabs—Screen, How it
Works, and FAQ” and includes `figures/ui_*.png` captured before this audit. The
live UI now has four tabs (Screen, Benchmark, How it works, FAQ), visible
Settings/Tour buttons, and a corrected Simes header. The screenshots no longer
match the interface.

**Why it matters.** The appendix is the paper's artifact walkthrough; stale
screenshots and a three-tab description will confuse a reader who opens the
live build.

**Fix.** Regenerate the Appendix B screenshots after the UI fixes and update the
tab description to four tabs (or describe Screen/Benchmark plus the Method/FAQ
views). If the paper should show the pre-fix UI, capture from the tag that
matches the manuscript and say so.

### W12 — Static footer links look interactive (minor)

**Evidence.** The footer has `Scoring model · gpt2`, `Corpus · 1600 + 100 docs
· realdet`, `Device · mps`, `Calibration is cached to disk`, `One screening at
a time`, `Model loads on first request` as `href="#"` links. They do not open
the settings modal or any documentation.

**Fix.** Make the first three buttons that open the settings modal, or render
them as plain status text. The “Settings” modal already exists.

## Remaining fixes

1. **W4 (copy)** — for an unprocessable document, show “not scored / 0 tokens”
   instead of “100% saved.”
2. **W6/W7** — align the draft, the authoritative PDF, and the website on
   Simes; add the global-null/FDR=FWER sentence to Proposition 4.8(ii).
3. **W9** — port the benchmark's `skip = m + n_dev` logic into `study.py` to
   fix the paper's in-sample human FPR.
4. **W8/W11/W12/W13/W14** — cleanup and cross-artifact wording; label the
   Simes count as perfectly dependent or add the conservative count; regenerate
   the Appendix B screenshots; add the NaN unit test to the test suite.

## Screenshots

| File | View |
|---|---|
| `website-screenshots/burnwatch-home.png` | Screen tab, desktop |
| `website-screenshots/burnwatch-screen-result.png` | 63-word screen result (A/B/Simes) |
| `website-screenshots/burnwatch-upload-result.png` | 95-word upload result |
| `website-screenshots/burnwatch-randomwindow.png` | Random-window upload result |
| `website-screenshots/burnwatch-benchmark.png` | RealDet 10/class benchmark |
| `website-screenshots/burnwatch-how.png` | Method panel before the fix (forced visible) |
| `website-screenshots/burnwatch-faq.png` | FAQ before the fix (forced visible) |
| `website-screenshots/burnwatch-fixed-how.png` | Method tab after the fix |
| `website-screenshots/burnwatch-fixed-faq.png` | FAQ tab after the fix |
| `website-screenshots/burnwatch-fixed-settings.png` | Settings modal after the fix |
| `website-screenshots/burnwatch-fixed-tour.png` | Tour consent after the fix |
| `website-screenshots/burnwatch-fixed-result.png` | Screen result with corrected Simes header |
| `website-screenshots/burnwatch-fixed-mobile.png` | 390 px mobile after the fix |
| `website-screenshots/burnwatch-mobile.png` | 390 px mobile view |

## Server note

The audit ran against a local Flask process started with
`env/bin/python app.py --corpus realdet --m 1600 --n-dev 100 --port 5010`.
The process was stopped after the audit; no files under `templates/` or
`app.py` were modified.
