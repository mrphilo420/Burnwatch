# Architecture review — 2026-11-04

**Method:** fresh-context Goldfish review (rigor, tractability, impact/safety,
zoom-out) followed by implementation of the approved core-hardening scope.

## Decision

Adopt a **modular monolith**: one Flask web tier, one supervised worker process,
filesystem calibration bundles, and SQLite for job state. No React/SPA, Redis,
Celery, Postgres, or microservices.

Ranking:

1. **B — modular monolith** (recommended).
2. A — current monolith (acceptable only as a local demo; structural risks).
3. D — local-first HTMX (presentation idea, does not fix backend contracts).
4. C — API-first SPA (premature; adds auth, CORS, queue, storage, and more
   copies of sensitive text before the core is sound).

## Critical findings

- Calibration identity was recomputed at load time, so a stale bundle always
  appeared to match.
- A single worker could die on an audit-write failure.
- Jobs were registered only after dequeue, so immediate polling could 404 and
  two submissions could both pass the busy check.
- Model/configuration state was process-global.
- `/api/job` returned document text; job IDs were 32-bit.
- Cost fields were computed from words, not tokenizer tokens.
- Audit records omitted model, corpus, calibration identity, versions, and
  device.
- Clean install was broken (`requirements.txt` omitted Flask, pypdf, and
  python-docx).
- The template duplicated conformal math in JavaScript.
- The test suite had one failing test after the 32-word gate change.

## Implemented

- `burnwatch/` package: domain math, service, jobs, payloads, worker, auth,
  config.
- Calibration manifest v2 with fingerprint, provenance, and npz checksum;
  fail-closed verification; legacy caches unverified.
- SQLite job journal with atomic claim, immediate polling, restart recovery,
  and separate-worker support.
- Unified `screen_document` for paste and upload.
- Tokenizer-based cost reporting; words remain a separate metadata field.
- 128-bit job IDs; `/api/job` and audit records exclude text and raw filenames.
- Audit records include model, corpus, calibration fingerprint, versions, and
  device.
- Optional session auth with scrypt passwords, CSRF tokens, per-user job
  ownership, and optional bearer-token API access.
- `create_app`/`wsgi.py`; single-process deployment constraint documented.
- Static assets extracted to `static/app.css`, `static/app.js`, and
  `static/store.js`; `JobClient` owns polling.
- Dependencies pinned; 106 tests green.

## Remaining boundaries

- The deployment model is still single-owner: one web process and one worker.
- No TLS termination is built in; put the service behind a reverse proxy if it
  leaves loopback.
- The full multi-corpus evaluation study remains incomplete.
- `paper/main.tex` still presents A and B only; `Conformal_v2.pdf` remains the
  authoritative manuscript for the Simes path.
