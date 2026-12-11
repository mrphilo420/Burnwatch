#!/usr/bin/env python3
"""Project Burnwatch — adaptive within-document AI-text screening web interface.

Implements the two conformal constructions (registered family + union bound;
complete-path calibration with early stopping) per the reverse-aligned
manuscript in paper/main.tex. Calibration uses human-written documents and
is cached to disk.
"""

import argparse
import os
import random
import secrets
import threading
import time
import traceback
import uuid

from flask import Flask, has_request_context, jsonify, redirect, render_template, request, session

import audit
import conformal as C
import data
import docutils
from burnwatch.jobs import JobStore
from burnwatch import auth, payloads
from burnwatch.service import screen_document, verdict_for

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
AUTH_REQUIRED = os.environ.get("BURNWATCH_AUTH") == "1"
app.secret_key = os.environ.get("BURNWATCH_SECRET_KEY") or secrets.token_hex(32)
USERS_DB = os.environ.get("BURNWATCH_USERS_DB", "burnwatch_users.sqlite3")


API_TOKEN = os.environ.get("BURNWATCH_API_TOKEN")


@app.before_request
def _require_api_token():
    if API_TOKEN and request.path.startswith("/api/"):
        header = request.headers.get("Authorization", "")
        if header == f"Bearer {API_TOKEN}":
            return None
        return jsonify({"error": "unauthorized"}), 401
    if not AUTH_REQUIRED:
        return None
    if request.path.startswith("/static/") or request.path in ("/login", "/logout"):
        return None
    if not session.get("user"):
        if request.path.startswith("/api/"):
            return jsonify({"error": "authentication required"}), 401
        return redirect("/login")
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        supplied = request.headers.get("X-CSRF-Token") or request.form.get("_csrf")
        if not supplied or supplied != session.get("csrf"):
            return jsonify({"error": "invalid CSRF token"}), 403
    return None


@app.after_request
def _security_headers(response):
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response

CFG = {}
bundles = {}                      # {(model, corpus, binoculars): CalibrationBundle}
bundle_lock = threading.Lock()
calibration_state = {"status": "missing", "detail": "", "done": 0, "total": 0,
                     "model": None, "corpus": None}
job_store = JobStore(os.environ.get("BURNWATCH_JOBS_DB", "burnwatch_jobs.sqlite3"))

DEFAULT_APP_CONFIG = {
    "port": 5010,
    "host": "127.0.0.1",
    "m": 4000,
    "n_dev": 50,
    "base_model": "gpt2",
    "corpus": "realdet",
    "binoculars": False,
    "fastdetect": False,
    "device": "auto",
    "cache_dir": os.path.expanduser("~/.cache"),
    "audit_log": os.environ.get("BURNWATCH_AUDIT_LOG", "audit_log.jsonl"),
    "start_worker": os.environ.get("BURNWATCH_NO_WORKER") != "1",
    "sparse_a": False,
}
_initialized = False
_worker_started = False


def _parse_alpha(value):
    try:
        alpha = float(value)
    except (TypeError, ValueError):
        raise ValueError("alpha must be a number in (0, 1).")
    if not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1).")
    return alpha


def _parse_count(value, name="n", lo=5, hi=50):
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be an integer between {lo} and {hi}.")
    if not lo <= n <= hi:
        raise ValueError(f"{name} must be between {lo} and {hi}.")
    return n

MODELS = [
    "gpt2",
    "gpt2-medium",
    "gpt2-large",
    "Qwen/Qwen2.5-1.5B",
    "EleutherAI/pythia-1.4b",
    "HuggingFaceTB/SmolLM2-1.7B",
]

job_queue = []
queue_cond = threading.Condition()
jobs = job_store.memory

MIN_TEXT_WORDS = C.MIN_TOKENS
MAX_TEXT_CHARS = 10000
MAX_TEXT_WORDS = 2000          # sampling-window cap (words)
DEFAULT_SAMPLE_WINDOW_WORDS = 900
JOB_TIMEOUT = 3600


def active_job_detail():
    for j in job_store.active():
        if j["status"] not in ("done", "error", "cancelled", "timed_out"):
            return f"{j.get('kind', 'job')}: {j.get('detail') or j['status']}"
    return None


def _submit_job(job):
    """Register, check the single-active invariant, and enqueue atomically.

    The job is visible to /api/job immediately after this returns. Document
    text is kept only in the in-memory job; SQLite stores metadata/results.
    """
    with queue_cond:
        if job_store.active():
            return None
        job["id"] = uuid.uuid4().hex
        job["status"] = "queued"
        job["detail"] = job.get("detail") or "Queued…"
        job["created"] = time.time()
        job["config"] = {
            "model": C.BASE_MODEL, "corpus": CFG.get("corpus", C.CORPUS),
            "binoculars": C.USE_BINOCULARS, "fastdetect": C.USE_FASTDETECT,
        }
        job["user_id"] = session.get("user") if has_request_context() else None
        job["payload_path"] = payloads.write_payload(job["id"], job)
        job_store.register(job)
        job_queue.append(job)
        queue_cond.notify()
    return job["id"]


def effective_binoculars(model, requested):
    """The contrasting detector needs observer and performer to share a
    vocabulary (GPT-2 family), and observer != performer."""
    return bool(requested) and model in C.BINO_COMPATIBLE and model != C.PERFORMER_MODEL


def effective_fastdetect(model, requested):
    """Fast-DetectGPT needs the scorer to share the reference model's
    tokenizer (same constraint class as the contrasting detector)."""
    return bool(requested) and model in C.FAST_COMPATIBLE


def build_calibration_bg(model, corpus, progress_target):
    calibration_state.update(status="loading", model=model, corpus=corpus,
                             detail=f"Loading {model}…", done=0, total=0)

    def progress(done, total):
        if total is None:
            calibration_state.update(status="downloading", done=done, total=0,
                                     detail=f"Fetching {corpus} documents: {done} so far…")
        else:
            calibration_state.update(status="scoring", done=done, total=total,
                                     detail=f"Scoring documents {done}/{total}")

    try:
        b = C.build_calibration(CFG["m"], CFG["n_dev"], progress=progress)
        path = C.cache_path(model.replace("/", "_"), CFG["m"], CFG["n_dev"],
                            corpus, C.USE_BINOCULARS, C.USE_FASTDETECT)
        C.save_bundle(b, path)
        with bundle_lock:
            bundles[(model, corpus, C.USE_BINOCULARS, C.USE_FASTDETECT)] = b
        calibration_state.update(status="ready",
                                 detail=f"Ready: {CFG['m']} calibration + {CFG['n_dev']} development documents")
        print(f"[app] calibration ready: {path}", flush=True)
        return b
    except Exception as exc:
        calibration_state.update(status="error", detail=str(exc))
        print(f"[app] calibration FAILED\n{traceback.format_exc()}", flush=True)
        raise


def ensure_bundle(model, corpus, binoculars, fastdetect, build=True):
    global bundles
    with bundle_lock:
        if (model, corpus, binoculars, fastdetect) in bundles:
            return bundles[(model, corpus, binoculars, fastdetect)]
    path = C.cache_path(model.replace("/", "_"), CFG["m"], CFG["n_dev"], corpus, binoculars, fastdetect)
    if os.path.exists(path) and C.cache_compatible(path):
        b = C.load_bundle(path, require_manifest=True)
        with bundle_lock:
            bundles[(model, corpus, binoculars, fastdetect)] = b
        calibration_state.update(status="ready", model=model, corpus=corpus,
                                 detail=f"Loaded from cache: {b.m} calibration documents")
        return b
    if os.path.exists(path):
        # Fast path after adding a lexical detector: reuse the stored model
        # scores and recompute only the new columns plus the dev set.
        try:
            old = C.CalibrationBundle.load(path)
            b = C.upgrade_bundle_for_turnitout(path, old)
        except Exception as exc:
            print(f"[app] turnitout cache upgrade skipped: {exc}", flush=True)
            b = None
        if b is not None:
            with bundle_lock:
                bundles[(model, corpus, binoculars, fastdetect)] = b
            calibration_state.update(status="ready", model=model, corpus=corpus,
                                     detail=f"Upgraded cache with turnitout: {b.m} calibration documents")
            return b
    if build:
        return build_calibration_bg(model, corpus, None)
    raise ConnectionError(
        f"Calibration for {model}/{corpus} is not built yet. Select the model in the Screen tab "
        f"to build it (first use takes a few minutes).")


def sample_upload_text(text, mode="prefix", seed=None, window_words=DEFAULT_SAMPLE_WINDOW_WORDS):
    """Select the upload view and return text plus reproducibility metadata.

    Prefix sampling is the calibrated production path. Random windows are
    deliberately labeled exploratory until calibration uses the same policy.
    """
    words = text.split()
    if mode not in ("prefix", "random_window"):
        raise ValueError("sampling must be 'prefix' or 'random_window'.")
    if not 20 <= window_words <= MAX_TEXT_WORDS:
        raise ValueError(f"window_words must be between 20 and {MAX_TEXT_WORDS}.")
    if seed is None and mode == "random_window":
        seed = secrets.randbelow(2**32)
    if seed is not None and (not isinstance(seed, int) or not 0 <= seed < 2**32):
        raise ValueError("sampling seed must be an integer in [0, 4294967295].")
    if mode == "prefix" or len(words) <= window_words:
        start = 0
    else:
        start = random.Random(seed).randint(0, len(words) - window_words)
    selected = words[start:start + window_words]
    return " ".join(selected), {
        "mode": mode,
        "seed": seed,
        "start_word": start,
        "window_words": len(selected),
        "original_words": len(words),
        "calibrated": mode == "prefix",
    }


def run_file_screen(job):
    """Extract text from an uploaded file, then run the standard screen."""
    ok, err = docutils.validate(job["file_name"], job["file_bytes"])
    if not ok:
        raise ValueError(err)
    job["detail"] = f"Extracting text from {job['file_name']}…"
    text = docutils.extract_text(job["file_name"], job["file_bytes"])
    text = " ".join(text.split())
    original_words = len(text.split())
    sampling_mode = job.get("sampling", "prefix")
    truncated = sampling_mode == "prefix" and len(text) > MAX_TEXT_CHARS
    if truncated:
        text = text[:MAX_TEXT_CHARS]
    if sampling_mode == "prefix":
        # The 10,000-character cap is the prefix view; do not apply a second
        # word-window truncation to it.
        sampling = {
            "mode": "prefix", "seed": None, "start_word": 0,
            "window_words": len(text.split()),
            "original_words": original_words, "calibrated": True,
        }
    else:
        text, sampling = sample_upload_text(
            text, sampling_mode, job.get("sampling_seed"),
            job.get("window_words", DEFAULT_SAMPLE_WINDOW_WORDS))
    n_words = len(text.split())
    if n_words < MIN_TEXT_WORDS:
        raise ValueError(
            f"'{job['file_name']}' yielded only {n_words} words of text "
            f"(need at least {MIN_TEXT_WORDS}). It may be a scanned image or a non-text layout.")

    b = verified_bundle(build=False)
    if C._model is None:
        job["detail"] = f"Loading the scoring model ({C.BASE_MODEL}) — first request after a switch, ~10s…"
    else:
        job["detail"] = f"Scoring {job['file_name']} ({n_words} words)…"

    slop_report = C.slop.scan(text)
    pre = C.action_scores_for(text) if C.validity_gate(text)[0] else None
    n_tokens = C.count_tokens(text)
    res = screen_document(text, b, job["alpha"], construction="both", pre=pre,
                          n_tokens=n_tokens)
    res["slop"] = slop_report
    res["text"] = text
    res["file"] = {"name": job["file_name"], "n_words": n_words,
                   "original_words": original_words, "truncated": truncated}
    res["sampling"] = sampling
    res["elapsed_seconds"] = round(time.time() - job["created"], 1)
    job["result"] = _decorate_result(res, b)


def _decorate_result(res, bundle):
    res["model"] = C.BASE_MODEL
    res["corpus"] = CFG.get("corpus") or C.CORPUS
    res["fingerprint"] = bundle.stored_fingerprint or bundle.fingerprint
    res["versions"] = C.environment_provenance()
    return res


def verified_bundle(build=False):
    """Load the bundle for the current config and refuse to score against a
    mismatched calibration (the benchmark-vs-screen class of bug)."""
    b = ensure_bundle(C.BASE_MODEL, CFG["corpus"], C.USE_BINOCULARS, C.USE_FASTDETECT, build=build)
    if not b.verify_manifest():
        raise ConnectionError(
            "Calibration bundle is unverified or does not match the current configuration "
            "(score map or route changed after it was built). Reselect the model/corpus "
            "to rebuild it before screening.")
    return b


def run_screen(job):
    b = verified_bundle(build=False)
    if C._model is None:
        job["detail"] = f"Loading the scoring model ({C.BASE_MODEL}) — first request after a switch, ~10s…"
    else:
        job["detail"] = "Scoring document under the generative model…"
    slop_report = C.slop.scan(job["text"])
    # never spend a forward pass on a document the validity gate rejects
    pre = C.action_scores_for(job["text"]) if C.validity_gate(job["text"])[0] else None
    n_tokens = C.count_tokens(job["text"])
    res = screen_document(job["text"], b, job["alpha"],
                          construction=job.get("construction", "both"), pre=pre,
                          n_tokens=n_tokens)
    res["slop"] = slop_report
    res["elapsed_seconds"] = round(time.time() - job["created"], 1)
    job["result"] = _decorate_result(res, b)


def run_benchmark(job):
    b = verified_bundle(build=False)

    def progress(done, total):
        if total is None:
            job["detail"] = f"Fetching {job['corpus']} documents: {done} so far…"
        else:
            job["detail"] = f"Benchmarking documents {done}/{total}"

    res = C.benchmark(b, job["n"], job["corpus"], progress=progress)
    res["verdict"] = "benchmark"
    res["elapsed_seconds"] = round(time.time() - job["created"], 1)
    res["model"] = C.BASE_MODEL
    job["result"] = res


def run_model_switch(job):
    model = job["model"]
    requested_bino = job["binoculars"]
    requested_fast = job.get("fastdetect", False)
    bino = effective_binoculars(model, requested_bino)
    fast = effective_fastdetect(model, requested_fast)
    prev_model, prev_bino, prev_fast = C.BASE_MODEL, C.USE_BINOCULARS, C.USE_FASTDETECT
    C.set_model(model)
    C.USE_BINOCULARS = bino
    C.USE_FASTDETECT = fast
    job["detail"] = f"Switching scoring model to {model}…"
    try:
        b = ensure_bundle(model, CFG["corpus"], bino, fast, build=True)
    except Exception:
        # roll back globals so a failed switch cannot corrupt the runtime state
        C.set_model(prev_model)
        C.USE_BINOCULARS = prev_bino
        C.USE_FASTDETECT = prev_fast
        raise
    job["result"] = {
        "model": model,
        "corpus": CFG["corpus"],
        "binoculars": bino,
        "fastdetect": fast,
        "m": b.m,
        "n_actions": b.n_actions,
        "resolution": C.resolution_table(b.m, sparse=C.USE_SPARSE_A),
        "elapsed_seconds": round(time.time() - job["created"], 1),
    }


def _audit_safely(job, *, status, error=None):
    """Audit logging must never kill the only worker."""
    try:
        audit.record(job, status=status, error=error, path=CFG.get("audit_log"))
    except Exception:
        print(f"[job:{job.get('id')}] WARNING: audit write failed\n{traceback.format_exc()}",
              flush=True)


def worker():
    while True:
        with queue_cond:
            while not job_queue:
                queue_cond.wait()
            job = job_queue.pop(0)
        job["status"] = "running"
        job_store.update(job)
        try:
            if job["kind"] == "screen":
                run_screen(job)
            elif job["kind"] == "file":
                run_file_screen(job)
            elif job["kind"] == "benchmark":
                run_benchmark(job)
            elif job["kind"] == "model":
                run_model_switch(job)
            job["status"] = "done"
            job_store.update(job)
            _audit_safely(job, status="done")
            elapsed = (job.get("result") or {}).get("elapsed_seconds", 0)
            print(f"[job:{job['id']}] {job['kind']} done in {elapsed}s", flush=True)
        except Exception as exc:
            job["status"] = "error"
            job["error"] = str(exc)
            job_store.update(job)
            _audit_safely(job, status="error", error=exc)
            print(f"[job:{job['id']}] FAILED\n{traceback.format_exc()}", flush=True)
        job_store.prune(20)


@app.get("/")
def index():
    if AUTH_REQUIRED and "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return render_template("index.html", csrf_token=session.get("csrf", ""))


@app.route("/login", methods=["GET", "POST"])
def login():
    if not AUTH_REQUIRED:
        return redirect("/")
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    error = None
    if request.method == "POST":
        if request.form.get("_csrf") != session.get("csrf"):
            error = "Session expired. Try again."
        elif auth.verify(request.form.get("username", ""), request.form.get("password", ""), USERS_DB):
            session["user"] = request.form.get("username", "")
            session["csrf"] = secrets.token_hex(16)
            return redirect("/")
        else:
            error = "Invalid username or password."
    return render_template("login.html", csrf_token=session.get("csrf", ""), error=error)


@app.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    return redirect("/login")


@app.get("/api/status")
def api_status():
    cal = dict(calibration_state)
    cal["m"] = CFG["m"]
    cal["n_dev"] = CFG["n_dev"]
    cal["model"] = C.BASE_MODEL
    cal["corpus"] = C.CORPUS
    cal["budgets"] = C.BUDGETS
    cal["detectors"] = C.active_detectors()
    cal["route"] = C.DEFAULT_ROUTE
    cal["binoculars"] = C.USE_BINOCULARS
    cal["fastdetect"] = C.USE_FASTDETECT
    cal["n_actions"] = len(C.active_detectors()) * len(C.BUDGETS)
    cal["resolution"] = C.resolution_table(CFG["m"], sparse=C.USE_SPARSE_A)
    cal["sparse_a"] = C.USE_SPARSE_A
    cal["models"] = MODELS
    def _cache_ready(model, corpus, bino, fast):
        p = C.cache_path(model.replace("/", "_"), CFG["m"], CFG["n_dev"],
                         corpus, bino, fast)
        return os.path.exists(p) and C.cache_compatible(p)

    cal["models_ready"] = {
        m: _cache_ready(m, CFG["corpus"], effective_binoculars(m, True),
                        effective_fastdetect(m, True))
        for m in MODELS
    }
    cal["corpora"] = data.ALL_CORPORA
    _active = bundles.get((C.BASE_MODEL, CFG["corpus"], C.USE_BINOCULARS, C.USE_FASTDETECT))
    cal["fingerprint"] = _active.fingerprint if _active else None
    cal["diagnostics"] = _active.diagnostics() if _active else None
    cal["corpora_ready"] = {
        c: _cache_ready(C.BASE_MODEL, c, C.USE_BINOCULARS, C.USE_FASTDETECT)
        for c in data.ALL_CORPORA + ["imdb"]
    }
    return jsonify({
        "engine": "conformal",
        "device": C.DEVICE,
        "model": C.BASE_MODEL,
        "corpus": C.CORPUS,
        "calibration": cal,
        "busy": bool(job_store.active()),
    })


@app.get("/api/audit")
def api_audit():
    """Return recent decision metadata; source documents are never logged."""
    try:
        limit = max(1, min(500, int(request.args.get("limit", 100))))
    except (TypeError, ValueError):
        return jsonify({"error": "limit must be an integer between 1 and 500."}), 400
    records = audit.read_recent(limit, path=CFG.get("audit_log"))
    return jsonify({"schema_version": 1, "timing": audit.timing_summary(records),
                    "records": records})


@app.post("/api/detect")
def api_detect():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "JSON object body required."}), 400
    text = (payload.get("text") or "").strip()
    n_words = len(text.split())
    if n_words < MIN_TEXT_WORDS:
        return jsonify({"error": f"Text too short: please provide at least {MIN_TEXT_WORDS} words (currently {n_words})."}), 400
    if len(text) > MAX_TEXT_CHARS:
        return jsonify({"error": f"Text too long: maximum {MAX_TEXT_CHARS:,} characters "
                                 f"(currently {len(text):,})."}), 400

    construction = payload.get("construction") or "both"
    if construction not in ("A", "A_sparse", "A_sparse2", "B", "B_full",
                            "Simes", "Mondrian", "both"):
        return jsonify({"error": "construction must be 'A', 'A_sparse', 'A_sparse2', "
                                 "'B', 'B_full', 'Simes', 'Mondrian', or 'both'."}), 400
    try:
        alpha = _parse_alpha(payload.get("alpha", 0.05))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    with queue_cond:
        if job_store.active():
            return jsonify({"error": "Another screening is already running. Please wait."}), 409

    if calibration_state["status"] in ("loading", "scoring", "downloading"):
        return jsonify({"error": f"Calibration in progress: {calibration_state['detail']}"}), 409
    if calibration_state["status"] == "error":
        return jsonify({"error": f"Calibration failed: {calibration_state['detail']}"}), 503
    if calibration_state["status"] != "ready":
        return jsonify({"error": "Calibration not ready."}), 409

    job = {"kind": "screen", "text": text, "construction": construction,
           "alpha": alpha, "detail": "Queued…"}
    job_id = _submit_job(job)
    if job_id is None:
        return jsonify({"error": "Another screening is already running. Please wait."}), 409
    return jsonify({"job_id": job_id})


@app.post("/api/benchmark")
def api_benchmark():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "JSON object body required."}), 400
    corpus = (payload.get("corpus") or "").strip()
    if corpus not in data.ALL_CORPORA + ["binoc-all"]:
        return jsonify({"error": f"corpus must be one of {', '.join(data.ALL_CORPORA + ['binoc-all'])}."}), 400
    try:
        n = _parse_count(payload.get("n", 20))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    with queue_cond:
        if job_store.active():
            return jsonify({"error": "Another job is already running. Please wait.",
                            "active_job": active_job_detail()}), 409

    if calibration_state["status"] in ("loading", "scoring", "downloading"):
        return jsonify({"error": f"Calibration in progress: {calibration_state['detail']}"}), 409
    if calibration_state["status"] == "error":
        return jsonify({"error": f"Calibration failed: {calibration_state['detail']}"}), 503
    if calibration_state["status"] != "ready":
        return jsonify({"error": "Calibration not ready."}), 409

    job = {"kind": "benchmark", "corpus": corpus, "n": n, "detail": "Queued…"}
    job_id = _submit_job(job)
    if job_id is None:
        return jsonify({"error": "Another job is already running. Please wait.",
                        "active_job": active_job_detail()}), 409
    return jsonify({"job_id": job_id})


@app.post("/api/model")
def api_model():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "JSON object body required."}), 400
    model = (payload.get("model") or "").strip()
    if model not in MODELS:
        return jsonify({"error": f"Unknown model '{model}'."}), 400
    binoculars = bool(payload.get("binoculars", False))
    fastdetect = bool(payload.get("fastdetect", False))
    if (model == C.BASE_MODEL and binoculars == C.USE_BINOCULARS
            and fastdetect == C.USE_FASTDETECT):
        return jsonify({"job_id": "noop", "status": "done", "result": {
            "model": model, "corpus": CFG["corpus"], "binoculars": C.USE_BINOCULARS,
            "fastdetect": C.USE_FASTDETECT,
            "m": CFG["m"], "n_actions": len(C.active_detectors()) * len(C.BUDGETS)}})

    with queue_cond:
        if job_store.active():
            return jsonify({"error": "Another job is already running. Please wait.",
                            "active_job": active_job_detail()}), 409

    job = {"kind": "model", "model": model, "binoculars": binoculars,
           "fastdetect": fastdetect, "detail": "Queued…"}
    job_id = _submit_job(job)
    if job_id is None:
        return jsonify({"error": "Another job is already running. Please wait.",
                        "active_job": active_job_detail()}), 409
    return jsonify({"job_id": job_id})


@app.post("/api/upload")
def api_upload():
    if "file" not in request.files:
        return jsonify({"error": "No file received — the field must be named 'file'."}), 400
    f = request.files["file"]
    name = (f.filename or "").strip()
    # Reject clearly oversized bodies before materializing the upload. The
    # multipart envelope adds a little overhead, hence the 1 MB allowance.
    if request.content_length and request.content_length > docutils.MAX_FILE_BYTES + 1024 * 1024:
        return jsonify({"error": f"File too large (max {docutils.MAX_FILE_BYTES // (1024 * 1024)} MB)."}), 413
    data = f.read()
    ok, err = docutils.validate(name, data)
    if not ok:
        return jsonify({"error": err}), 400
    try:
        alpha = _parse_alpha(request.form.get("alpha", 0.05))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    sampling = (request.form.get("sampling") or "prefix").strip()
    try:
        sampling_seed_value = request.form.get("sampling_seed", "").strip()
        sampling_seed = int(sampling_seed_value) if sampling_seed_value else None
        window_words = int(request.form.get("window_words", DEFAULT_SAMPLE_WINDOW_WORDS))
        # Validate before queuing so malformed requests do not become worker errors.
        sample_upload_text("word " * max(MIN_TEXT_WORDS, window_words),
                           sampling, sampling_seed, window_words)
    except (TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400

    with queue_cond:
        if job_store.active():
            return jsonify({"error": "Another job is already running — please wait.",
                            "active_job": active_job_detail()}), 409
    if calibration_state["status"] in ("loading", "scoring", "downloading"):
        return jsonify({"error": f"Calibration in progress: {calibration_state['detail']}"}), 409
    if calibration_state["status"] == "error":
        return jsonify({"error": f"Calibration failed: {calibration_state['detail']}"}), 503
    if calibration_state["status"] != "ready":
        return jsonify({"error": "Calibration not ready."}), 409

    job = {"kind": "file", "file_name": name, "file_bytes": data,
           "alpha": alpha, "sampling": sampling, "sampling_seed": sampling_seed,
           "window_words": window_words, "detail": "Queued…"}
    job_id = _submit_job(job)
    if job_id is None:
        return jsonify({"error": "Another job is already running — please wait.",
                        "active_job": active_job_detail()}), 409
    return jsonify({"job_id": job_id})


def _public_result(result):
    """Strip document text and raw filenames from a job result."""
    if not isinstance(result, dict):
        return result
    out = dict(result)
    out.pop("text", None)
    for key in ("A", "S", "B"):
        if isinstance(out.get(key), dict):
            out[key] = {k: v for k, v in out[key].items() if k != "text"}
    file_meta = out.get("file")
    if isinstance(file_meta, dict):
        out["file"] = {k: file_meta.get(k) for k in
                       ("n_words", "original_words", "truncated") if k in file_meta}
    return out


@app.get("/api/jobs")
def api_jobs():
    try:
        limit = int(request.args.get("limit", 25))
    except (TypeError, ValueError):
        limit = 25
    user = session.get("user") if has_request_context() else None
    return jsonify({"jobs": job_store.list_recent(limit, user_id=user)})


@app.get("/api/job/<job_id>")
def api_job(job_id):
    job = job_store.get(job_id, user_id=session.get("user") if has_request_context() else None)
    if job is None:
        return jsonify({"error": "job not found"}), 404
    resp = {"status": job["status"], "detail": job.get("detail"), "created": job.get("created")}
    resp["elapsed"] = round(time.time() - job.get("created", time.time()))
    if job["status"] not in ("done", "error", "cancelled", "timed_out") and resp["elapsed"] > JOB_TIMEOUT:
        resp["status"] = "timed_out"
        resp["error"] = (f"Job exceeded the {JOB_TIMEOUT}s client wait limit; "
                         f"the worker may still be finishing. Retry after it completes.")
        return jsonify(resp), 504
    if job["status"] == "done":
        resp["result"] = _public_result(job.get("result"))
    if job["status"] in ("error", "timed_out"):
        resp["error"] = job.get("error")
    return jsonify(resp)


def create_app(config=None):
    """Configure the engine and start the single worker exactly once.

    This is the WSGI/deployment entry point. Tests that import ``app`` do not
    call it and therefore do not start a worker or load model weights.
    """
    global _initialized, _worker_started
    if _initialized:
        return app
    cfg = dict(DEFAULT_APP_CONFIG)
    cfg.update(config or {})
    CFG.clear()
    CFG.update(cfg)
    C.BASE_MODEL = cfg["base_model"]
    C.DEVICE = C.get_device(cfg["device"])
    C.CACHE_DIR = cfg["cache_dir"]
    C.CORPUS = cfg["corpus"]
    C.USE_BINOCULARS = effective_binoculars(cfg["base_model"], cfg["binoculars"])
    C.USE_FASTDETECT = effective_fastdetect(cfg["base_model"], cfg["fastdetect"])
    C.USE_SPARSE_A = bool(cfg.get("sparse_a", False))
    os.environ["XDG_CACHE_HOME"] = cfg["cache_dir"]

    print(f"[app] conformal engine · {C.BASE_MODEL} on {C.DEVICE} · corpus={C.CORPUS} "
          f"m={cfg['m']} dev={cfg['n_dev']} binoculars={C.USE_BINOCULARS} "
          f"fastdetect={C.USE_FASTDETECT}", flush=True)
    print("[app] models: " + ", ".join(MODELS), flush=True)
    try:
        ensure_bundle(C.BASE_MODEL, C.CORPUS, C.USE_BINOCULARS, C.USE_FASTDETECT, build=False)
        print("[app] calibration loaded from cache", flush=True)
    except (ConnectionError, ValueError):
        print("[app] no compatible calibration cache; building at startup", flush=True)
        _submit_job({
            "kind": "model",
            "model": C.BASE_MODEL,
            "binoculars": C.USE_BINOCULARS,
            "fastdetect": C.USE_FASTDETECT,
            "detail": "Building calibration at startup…",
        })
    if cfg.get("start_worker", True) and not _worker_started:
        job_store.fail_orphans()
        threading.Thread(target=worker, daemon=True).start()
        _worker_started = True
    _initialized = True
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Project Burnwatch — adaptive AI-text screening web interface")
    parser.add_argument("--port", type=int, default=5010)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--m", type=int, default=4000,
                        help="calibration documents; 4,000 fits every count in the "
                             "counts table (Simes at α=0.001 needs 3,775 at K=24)")
    parser.add_argument("--n-dev", type=int, default=50, help="development documents")
    parser.add_argument("--base-model", default="gpt2", help="initial scoring model")
    parser.add_argument("--corpus", default="realdet",
                        help="calibration corpus: imdb | ccnews | cnn | pubmed | binoc-all | raid | detectrl | realdet")
    parser.add_argument("--binoculars", action="store_true",
                        help="add the contrasting-model detector to the family")
    parser.add_argument("--fastdetect", action="store_true",
                        help="add the Fast-DetectGPT conditional-curvature detector to the family")
    parser.add_argument("--device", default="auto", choices=["auto", "cuda", "mps", "cpu"])
    parser.add_argument("--cache-dir", default=os.path.expanduser("~/.cache"))
    parser.add_argument("--audit-log", default=os.environ.get("BURNWATCH_AUDIT_LOG", "audit_log.jsonl"),
                        help="append-only JSONL audit log path")
    parser.add_argument("--no-worker", action="store_true",
                        help="web tier only; run python -m burnwatch.worker separately")
    parser.add_argument("--sparse-a", action="store_true",
                        help="focused Construction A: one fixed action at weight 1")
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost", "::1") and not os.environ.get("BURNWATCH_ALLOW_REMOTE"):
        parser.error("refusing non-loopback --host without BURNWATCH_ALLOW_REMOTE=1")

    cfg = vars(args)
    cfg["start_worker"] = not cfg.pop("no_worker", False)
    create_app(cfg)
    app.run(host=args.host, port=args.port, debug=False)
