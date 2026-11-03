# Goldfish context — round 1

## Ground rules

You are a fresh-context Goldfish reviewer in the Elephant–Goldfish Model. You
have no conversation history and you do not see other reviewers' findings.
Judge the artifact as written. Do not edit the artifact. Write your findings to
the file named in your prompt and return a short summary.

Lead with the weakest point. Do not praise. Do not invent a finding to appear
useful; an empty report is informative. Do not lower severity to keep the set
looking strong. If a claim is unverified, say "unverified", not "likely true".

## Reading list

Primary artifact:

- `analysis/pathwise_conformal_proof.tex` (or `.pdf`)
- `analysis/lean/Rank.lean`
- `analysis/lean/Pathwise.lean`
- `analysis/lean/Main.lean`
- `analysis/lean/README.md`
- `analysis/lean/build.sh`
- `analysis/README.md`

Reference manuscript:

- `paper/main.tex` (especially §5, Propositions 1–2, Appendix A.1–A.5, §7)
- `paper/main.pdf` if useful

Review artifacts (secondary):

- `Project SteinGate/paper-reviews/review-2026-11-03-164202.tex`
- `Project SteinGate/paper-reviews/hourglass-review-2026-11-03-164202.md`

Pilot evidence (for the evidence lens):

- `study_report.md`
- `study_report_realdet.md`
- `study_report.json`
- `study_report_realdet.json`
- `data.py` (`_eval_records_raid`, `_eval_records_detectrl`, `_eval_records_realdet`)
- `study.py` (`variant_docs`, `evaluate_criterion`)
- `conformal.py` (`build_calibration`, `max_equal_actions`, `screen_a`, `evaluate_cells`)

## Finding schema

Return a Markdown table with one row per finding:

| ID | Severity | Location | Problem | Evidence | Proposed fix |
|---|---|---|---|---|---|
| `<lens>-r1-01` | blocker/major/nit | file:line / section | one paragraph | quote or reasoning | concrete repair, or "contest" |

Stable ID format: `<lens>-r1-<nn>`. Severity:

- `blocker`: the claim may be false, unprovable as stated, or outside the
  artifact's stated scope.
- `major`: a material weakness that changes the proof, the Lean plan, or the
  review's verdict.
- `nit`: clarity, naming, or presentation only.

## Constraints

- Do not run the Lean build; the build was already verified. You may read the
  Lean source and the audit output in `Main.lean` / the note.
- Do not edit the paper, the proof, the Lean files, or the reviews. Only write
  your own findings file.
- Do not assume the artifact's claims are correct. Check the load-bearing step.
- If you find no blocker or major issue in your lens, say so explicitly.
