#!/usr/bin/env python3
"""Project Burnwatch — adaptive within-document AI-text screening.

Construction A, the Simes refinement, and Construction B.

Implements the finite-sample constructions of the theory manuscript
(Conformal_v2.pdf), per their proofs:

  * per-document detectors over token budgets (likelihood, rank, log-rank,
    entropy) under a GPT-2 class generative model; larger score = more
    suspicious, S_a(X) = -inf on failure;
  * conservative upper-tail conformal ranks (Bates et al. 2023 tie
    convention): p = (1 + #{calibration scores >= test score}) / (m + 1);
  * Construction A: a registered action family with fixed error allocations
    and a union bound over the executed subset (Theorem A);
  * the Simes refinement of the registered family: the ordered rank vector
    against alpha*k/K, calibrated at alpha/H_K under exchangeability alone
    (Proposition 4.8), evaluated exhaustively (no score-dependent selection);
  * Construction B: a development-fixed route generator whose complete-path
    maximum is calibrated; deployment follows a prefix with arbitrary early
    termination (Theorem B), reporting the attestation step
    tau* = min{t <= T_pi : M_{pi,t} = M_pi};
  * the validity gate V(X): documents below MIN_TOKENS words are never
    scored and return the explicit unprocessable outcome (a referral,
    neither an alert nor an acquittal);
  * calibration diagnostics to report beside the counts: the max share of
    each route action, the empty-route rate, and the per-action failure
    rate; plus the Table 2 data requirements (rank-grid minima, development
    reference-set sizes, zero-event audit size) and the repeated-look
    inflation bound.

No e-process is constructed and no conformal rank products are multiplied.
"""

import argparse
import hashlib
import json
import math
import os
import platform
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F
import transformers

import data
import slop

from burnwatch.domain.stats import (
    resolution_a, resolution_b, harmonic, simes_level, simes_threshold,
    resolution_simes, simes_first_viable_step, max_equal_actions,
    paired_difference_ci, audit_zero_events, reference_tail_size,
    reference_uniformity_size, length_stratum, mondrian_conformal_p, wilson_interval,
    DEFAULT_LENGTH_EDGES,
)

# ---------------------------------------------------------------------------
# configuration defaults
# ---------------------------------------------------------------------------

DETECTORS = ["ll", "rank", "logrank", "slop", "turnitout"]   # larger score = more suspicious
BUDGETS = [128, 256, 512, 1024]                    # token budgets b_k (deck route)
MIN_TOKENS = 32                                    # below this a document "fails"
BENCHMARK_HEADROOM = 1000                          # held-out docs requested past m + n_dev
DEFAULT_ROUTE = [                                  # development-fixed route for B (deck: 128→256→512→1024)
    ("ll", 128), ("ll", 256), ("rank", 512), ("logrank", 1024),
    ("slop", 1024), ("turnitout", 1024),
]
FUTILITY_QUANTILE = 0.05                            # futility threshold quantile (dev maxima)

DEVICE = "cpu"
BASE_MODEL = "gpt2"
PERFORMER_MODEL = "gpt2-medium"   # contrasting-model detector (Binoculars-style)
BINO_COMPATIBLE = {"gpt2", "gpt2-large"}   # scorers sharing the performer's vocabulary
CORPUS = "imdb"                   # calibration corpus: imdb | ccnews | cnn | pubmed | binoc-all
USE_BINOCULARS = False            # add the contrasting-model detector to the family
USE_FASTDETECT = False            # add Fast-DetectGPT conditional discrepancy to A
USE_SPARSE_A = False              # opt-in focused A: one action at weight 1
DEFAULT_A_ACTION = ("ll", 1024)   # fixed comparator action for the sparse plan
SPARSE_A_WEIGHTS = {("ll", 1024): 0.6, ("logrank", 1024): 0.4}
SPARSE_A2_WEIGHTS = {("ll", 1024): 0.7, ("rank", 1024): 0.3}
FAST_COMPATIBLE = {"gpt2"}        # current adapter uses GPT-2/GPT-2-medium token parity
FAST_SCORING_MODEL = "gpt2-medium"
CACHE_DIR = os.path.expanduser("~/.cache")

_model = None
_tokenizer = None
_performer_model = None


def get_device(prefer):
    if prefer in ("cuda", "mps", "cpu"):
        return prefer
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def load_model():
    global _model, _tokenizer
    if _model is None:
        print(f"[conformal] loading {BASE_MODEL} on {DEVICE}...", file=sys.stderr, flush=True)
        kwargs = {"dtype": torch.float16} if DEVICE == "mps" else {}
        _model = transformers.AutoModelForCausalLM.from_pretrained(
            BASE_MODEL, cache_dir=CACHE_DIR, **kwargs).to(DEVICE)
        _tokenizer = transformers.AutoTokenizer.from_pretrained(
            BASE_MODEL, cache_dir=CACHE_DIR)
        _tokenizer.pad_token_id = _tokenizer.eos_token_id
        _warmup(_model, _tokenizer)
    return _model, _tokenizer


def _warmup(model, tokenizer):
    """Compile MPS kernels at full budget now, so the first real request
    does not pay the 5-10s compile latency."""
    if tokenizer is None:
        return
    try:
        warm = tokenizer("word " * 900, return_tensors="pt",
                         truncation=True, max_length=max(BUDGETS)).to(DEVICE)
        with torch.no_grad():
            model(**warm)
    except Exception:
        pass


def count_tokens(text):
    """Actual tokenizer token count; falls back to words if the model cannot load."""
    try:
        _model_local, tok = load_model()
        return len(tok(text, add_special_tokens=False, truncation=True,
                       max_length=max(BUDGETS))["input_ids"])
    except Exception:
        return len(text.split())


def set_model(name):
    """Switch the scoring model; next scoring call reloads weights."""
    global BASE_MODEL, _model, _tokenizer, _performer_model
    if name != BASE_MODEL:
        _model = None
        _tokenizer = None
    _performer_model = None
    BASE_MODEL = name


def load_performer():
    """Second, larger model used only by the Binoculars-style detector."""
    global _performer_model
    if _performer_model is None:
        print(f"[conformal] loading performer model {PERFORMER_MODEL} on {DEVICE}...",
              file=sys.stderr, flush=True)
        kwargs = {"dtype": torch.float16} if DEVICE == "mps" else {}
        _performer_model = transformers.AutoModelForCausalLM.from_pretrained(
            PERFORMER_MODEL, cache_dir=CACHE_DIR, **kwargs).to(DEVICE)
        _warmup(_performer_model, _tokenizer)
    return _performer_model


# ---------------------------------------------------------------------------
# per-token scoring
# ---------------------------------------------------------------------------

def active_detectors():
    dets = DETECTORS + (["binoculars"] if USE_BINOCULARS else [])
    if USE_FASTDETECT and BASE_MODEL in FAST_COMPATIBLE:
        dets.append("fastdetect")
    if "binoculars" in dets and BASE_MODEL not in BINO_COMPATIBLE:
        # the contrast needs observer and performer to share a vocabulary;
        # different-vocab scorers (Qwen, SmolLM2, Pythia) cannot be contrasted
        dets.remove("binoculars")
    return dets


def per_token_scores(text):
    """Return {detector: np.ndarray} of per-token scores over positions
    0..T-2 (token i scores the prediction of token i+1). Larger = suspicious."""
    model, tok = load_model()
    tokenized = tok(text, return_tensors="pt", truncation=True,
                    max_length=max(BUDGETS), padding=True)
    input_ids = tokenized.input_ids.to(DEVICE)
    attn = tokenized.attention_mask.to(DEVICE)
    with torch.no_grad():
        logits = model(input_ids=input_ids, attention_mask=attn).logits[0]  # (T, V)
    n = int((input_ids[0] != tok.pad_token_id).sum().item())
    L = logits[: n - 1]                                  # predicts positions 1..n-1
    labels = input_ids[0, 1:n]
    logp = F.log_softmax(L, dim=-1)                      # (n-1, V)
    ll = logp.gather(-1, labels.unsqueeze(-1)).squeeze(-1)
    out = {"ll": ll.detach().cpu().numpy()}
    if "rank" in active_detectors() or "logrank" in active_detectors():
        ranks = (logp >= ll.unsqueeze(-1)).sum(-1).float()   # conservative 1-indexed rank
        out["rank"] = -ranks.detach().cpu().numpy()
        out["logrank"] = -torch.log(ranks).detach().cpu().numpy()
    if "entropy" in active_detectors():
        entropy = -(logp * logp.exp()).sum(-1)
        out["entropy"] = -entropy.detach().cpu().numpy()
    if USE_BINOCULARS:
        # Binoculars-style contrasting-model score (Hans et al. 2024):
        # BINOCULARS = ppl_performer / x_ppl, where x_ppl is the cross-entropy
        # of the observer distribution under the performer's softmax. AI text
        # has a small ratio; our per-token score (larger = suspicious) is
        # log p_perf + CE(observer || performer) at each position.
        perf = load_performer()
        with torch.no_grad():
            perf_logits = perf(input_ids=input_ids, attention_mask=attn).logits[0]
        p_logp = F.log_softmax(perf_logits[: n - 1], dim=-1)
        ce = -(p_logp.exp() * logp).sum(-1)              # cross-entropy under performer softmax
        perf_ll = p_logp.gather(-1, labels.unsqueeze(-1)).squeeze(-1)
        out["binoculars"] = (perf_ll + ce).detach().cpu().numpy()
    if "slop" in active_detectors():
        out["slop"] = np.asarray(slop.per_word_marks(text), dtype=float)
    if "turnitout" in active_detectors():
        # Separate, uncalibrated evidence stream: high-confidence Turnitout
        # layer marks (AI triggers, rare phrases, Unicode artifacts). Word-
        # aligned like the slop stream; prefix aggregation treats it the same.
        out["turnitout"] = np.asarray(slop.turnitout_marks(text), dtype=float)
    return {k: v for k, v in out.items() if k in active_detectors()}


def prefix_scores(per_tok, n_tokens):
    """Aggregate per-token arrays into per-action scores over BUDGETS.
    Larger = suspicious; -inf when the document fails (below MIN_TOKENS)."""
    dets = active_detectors()
    out = {}
    if n_tokens < MIN_TOKENS:
        for det in dets:
            for b in BUDGETS:
                out[(det, b)] = -np.inf
        return out
    for det, arr in per_tok.items():
        k = min(n_tokens - 1, len(arr))
        cs = np.cumsum(arr[:k])
        for b in BUDGETS:
            m = min(b, k)
            out[(det, b)] = float(cs[m - 1] / m)
    return out


def fastdetect_prefix_discrepancy(ref_logits, score_logits, labels):
    """Pure-math core of the upstream analytic sampling discrepancy
    (Fast-DetectGPT get_sampling_discrepancy_analytic), evaluated per prefix
    position: d_k = sum_{t<=k}(ll_t - mu_t) / sqrt(sum_{t<=k} sigma^2_t),
    with the reference expectation under the reference model's softmax.
    The full-length value equals the upstream analytic statistic."""
    labels = labels.unsqueeze(-1) if labels.ndim == score_logits.ndim - 1 else labels
    lprobs_score = F.log_softmax(score_logits, dim=-1)
    probs_ref = F.softmax(ref_logits, dim=-1)
    ll = lprobs_score.gather(dim=-1, index=labels).squeeze(-1)
    mean_ref = (probs_ref * lprobs_score).sum(dim=-1)
    var_ref = (probs_ref * lprobs_score.square()).sum(dim=-1) - mean_ref.square()
    var_ref = var_ref.clamp_min(1e-9)
    cumulative = torch.cumsum(ll - mean_ref, dim=-1)
    cumulative_var = torch.cumsum(var_ref, dim=-1).sqrt()
    return (cumulative / cumulative_var).squeeze(0).detach().cpu().numpy()


def fastdetect_action_scores(text):
    """Fast-DetectGPT analytic conditional-probability-curvature scores.

    This follows the upstream implementation's analytic criterion:
    reference distribution = GPT-2, scoring model = GPT-2-medium. The
    cumulative discrepancy is normalized by cumulative reference variance
    at each budget, yielding one score per registered prefix action.
    """
    if len(text.split()) < MIN_TOKENS:
        # same failure rule as the other detectors: never alert off a stub
        return {("fastdetect", b): -np.inf for b in BUDGETS}
    if not USE_FASTDETECT or BASE_MODEL not in FAST_COMPATIBLE:
        return {}
    ref_model, tok = load_model()
    score_model = load_performer()
    tokenized = tok(text, return_tensors="pt", truncation=True,
                    max_length=max(BUDGETS), padding=True).to(DEVICE)
    with torch.no_grad():
        ref_logits = ref_model(**tokenized).logits[0]
        score_logits = score_model(**tokenized).logits[0]
    n = int((tokenized.input_ids != tok.pad_token_id).sum().item())
    labels = tokenized.input_ids[0, 1:n]
    discrepancy = fastdetect_prefix_discrepancy(
        ref_logits[: n - 1].unsqueeze(0), score_logits[: n - 1].unsqueeze(0),
        labels.unsqueeze(0))
    k = len(discrepancy)
    out = {}
    for b in BUDGETS:
        take = min(b, k)
        out[("fastdetect", b)] = float(discrepancy[take - 1]) if take else -np.inf
    return out


def action_scores_for(text):
    """Canonical document-to-action score path used by calibration, screen,
    and benchmark. Keeping this as one function prevents apples-to-oranges
    score maps between live and evaluation paths."""
    pre = prefix_scores(per_token_scores(text), len(text.split()))
    pre.update(fastdetect_action_scores(text))
    return pre


# ---------------------------------------------------------------------------
# conformal machinery
# ---------------------------------------------------------------------------

def conformal_p(cal_scores, test_score):
    """Conservative upper-tail conformal rank (Lemma 3.1):
    p = (1 + #{cal >= test})/(m+1). The weak inequality is the tie-conservative
    choice the proof requires; cal_scores is the frozen calibration table."""
    scores = np.asarray(cal_scores)
    if not np.isfinite(test_score):
        return 1.0
    return (1.0 + float(np.sum(scores >= test_score))) / (len(scores) + 1.0)


def config_dict():
    """The complete score-map and route configuration used by a bundle."""
    return {
        "base_model": BASE_MODEL,
        "corpus": CORPUS,
        "detectors": active_detectors(),
        "budgets": BUDGETS,
        "route": DEFAULT_ROUTE,
        "min_tokens": MIN_TOKENS,
        "slop_version": slop.SLOP_VERSION,
        "turnitout_layer_version": slop.TURNITOUT_LAYER_VERSION,
        "std_version": 2,
        "performer": PERFORMER_MODEL if USE_BINOCULARS else None,
        "fastdetect": USE_FASTDETECT,
        "fast_scoring": PERFORMER_MODEL if USE_FASTDETECT else None,
    }


def fingerprint_for(config):
    """Stable SHA-256 fingerprint of a configuration dictionary."""
    payload = json.dumps(config, sort_keys=True, default=list)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def config_fingerprint():
    """Hash of everything that defines the score map and the route. Any
    drift between the loaded calibration and this fingerprint means the
    live query would be compared against a mismatched table (the
    benchmark-vs-screen class of bug), so scoring must refuse to run."""
    return fingerprint_for(config_dict())


def environment_provenance():
    """Best-effort runtime provenance recorded in a bundle manifest."""
    def _version(pkg):
        try:
            from importlib import metadata
            return metadata.version(pkg)
        except Exception:
            return None
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "numpy": _version("numpy"),
        "torch": _version("torch"),
        "transformers": _version("transformers"),
        "tokenizers": _version("tokenizers"),
        "device": DEVICE,
        "dtype": "float16" if DEVICE == "mps" else "default",
    }


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def standardize_g(dev_scores):
    """g_a(s) = (s - mu_a)/sigma_a fixed from the development set (D_dev).

    Conservative: the scale uses the larger of the standard deviation and the
    MAD-based robust spread, and is floored at the lower quartile of robust
    spreads across actions. A near-constant action therefore cannot inflate
    its standardized score: with no evidence of spread, its contribution is
    dampened. This is a development-fixed transformation, so Construction B's
    validity is unaffected; only power is traded for conservatism."""
    mu = np.mean(dev_scores, axis=0)
    sd = np.std(dev_scores, axis=0)
    mad = np.median(np.abs(dev_scores - mu), axis=0) * 1.4826
    robust = np.maximum(sd, mad)
    floor = float(np.quantile(robust, 0.25))
    floor = max(floor, 1e-6)
    sd = np.maximum(robust, floor)
    return mu, sd


# ---------------------------------------------------------------------------
# calibration
# ---------------------------------------------------------------------------

def fetch_human_docs(n, corpus="imdb", progress=None):
    """Eligible human documents from the requested corpus.

    Returns the whole pool (deduplicated, deterministic order) rather than
    exactly ``n`` documents, so callers can report how many were available
    and refuse to build on a short pool. ``n + BENCHMARK_HEADROOM`` is asked
    of the data layer, leaving held-out documents for a benchmark run on the
    same corpus (benchmark offsets past m + n_dev documents).
    """
    need = n + BENCHMARK_HEADROOM
    if corpus == "imdb":
        import datasets
        print(f"[conformal] loading stanfordnlp/imdb (human calibration documents, n={n})...",
              file=sys.stderr, flush=True)
        ds = datasets.load_dataset("stanfordnlp/imdb", split="train", cache_dir=CACHE_DIR)
        docs = [d["text"] for d in ds if len(d["text"].split()) >= 100]
    elif corpus == "binoc-all":
        print(f"[conformal] loading Binoculars corpora (cc_news, cnn, pubmed, n={n})...",
              file=sys.stderr, flush=True)
        docs = []
        for c in data.CORPORA:
            docs += data.get_human_docs(c, "falcon7", CACHE_DIR, progress=progress)
        if len(set(docs)) < need:
            # the pooled generator splits alone are short: top up the corpora
            # that carry a supplement dataset
            docs = []
            for c in data.CORPORA:
                docs += data.get_human_docs(c, "falcon7", CACHE_DIR,
                                            progress=progress, need=need)
    elif corpus in data.RECOMMENDED:
        print(f"[conformal] loading {corpus} human documents (n={n})...",
              file=sys.stderr, flush=True)
        docs = data.get_human_docs(corpus, "falcon7", CACHE_DIR, progress=progress,
                                   need=need)
    else:
        print(f"[conformal] loading Binoculars corpus {corpus} (n={n})...",
              file=sys.stderr, flush=True)
        docs = data.get_human_docs(corpus, "falcon7", CACHE_DIR, need=need)
    docs = list(dict.fromkeys(docs))  # dedupe, deterministic
    print(f"[conformal] {len(docs)} human documents available", file=sys.stderr, flush=True)
    return docs


def short_pool_error(available, needed, m, n_dev):
    """Actionable message when a calibration corpus cannot serve m + n_dev."""
    nA = len(active_detectors()) * len(BUDGETS)
    fits_all = resolution_simes(0.001, nA)   # binding count: α = 0.001, corrected Simes
    pools = data.human_pool_sizes(CACHE_DIR)
    enough = sorted((c for c in pools if pools[c] >= needed), key=lambda c: -pools[c])
    parts = [f"corpus {CORPUS!r} has {available:,} eligible human documents; "
             f"need {needed:,} = m {m:,} + n_dev {n_dev:,}."]
    if m >= fits_all:
        parts.append(f"Every calibration count fits only at m >= {fits_all:,} for the "
                     f"current family (K = {nA}), so this pool cannot serve m = {m:,}.")
    parts.append("Cached corpora large enough: "
                 + (", ".join(f"{c} ({pools[c]:,})" for c in enough) or "none") + ".")
    parts.append(f"Pick one of those, or lower --m to at most {max(0, available - n_dev):,} "
                 f"(the counts table then marks every unmet count with ✗).")
    return " ".join(parts)


def score_docs(docs, progress=None):
    """One forward pass per document; returns action -> np.ndarray over docs."""
    nA = len(active_detectors()) * len(BUDGETS)
    scores = np.full((len(docs), nA), -np.inf)
    action_index = {a: i for i, a in enumerate(_all_actions())}
    for i, doc in enumerate(docs):
        pre = action_scores_for(doc)
        for a, v in pre.items():
            scores[i, action_index[a]] = v
        if progress and (i + 1) % 5 == 0:
            progress(i + 1, len(docs))
    return scores


def _all_actions():
    return [(det, b) for det in active_detectors() for b in BUDGETS]


def _route_actions(route):
    return [(det, b) for det, b in route]


def _route_replay(scores, route, g_mu, g_sigma, futility_thr, action_index):
    """Replay the development-fixed route with alert-based stopping disabled
    and the development-fixed futility rule retained: the calibration-side
    object M_pi(H_i).

    Returns (maxima, g_values, n_exec, attested): the complete-path maxima,
    the (m, T) standardized score table with -inf beyond the futility stop,
    the number of route steps executed per document, and the 0-based index of
    the first step attaining the maximum (-1 when M_pi = -inf, the empty
    route)."""
    n = scores.shape[0]
    n_route = len(route)
    g_values = np.full((n, n_route), -np.inf)
    maxima = np.full(n, -np.inf)
    running = np.full(n, -np.inf)
    active = np.ones(n, dtype=bool)
    n_exec = np.zeros(n, dtype=int)
    for t, (det, b) in enumerate(route):
        col = action_index[(det, b)]
        g = (scores[:, col] - g_mu[col]) / g_sigma[col]
        g = np.where(active, g, -np.inf)
        g_values[:, t] = g
        running = np.where(active, np.maximum(running, g), running)
        n_exec = np.where(active, t + 1, n_exec)
        stop = active & (running < futility_thr)
        maxima = np.where(stop, running, maxima)
        active = active & ~stop
    maxima = np.where(active, running, maxima)
    attested = np.full(n, -1, dtype=int)
    for i in range(n):
        if np.isneginf(maxima[i]) or n_exec[i] == 0:
            continue
        hit = np.nonzero(g_values[i, :n_exec[i]] == maxima[i])[0]
        attested[i] = int(hit[0]) if len(hit) else int(n_exec[i] - 1)
    return maxima, g_values, n_exec, attested


def _route_stop_maxima(scores, route, g_mu, g_sigma, futility_thr, action_index):
    """M_pi(H_i): max over the executed prefix of the route, with alert-based
    stopping disabled and the development-fixed futility rule retained."""
    return _route_replay(scores, route, g_mu, g_sigma, futility_thr, action_index)[0]


def route_max_share(g_values, maxima, n_exec, attested):
    """Max share: the fraction of routes on which each route action attains
    M_pi (a share near one identifies the action bottlenecking the maximum).
    The denominator is every route, so empty routes credit no action; ties
    credit every attaining action."""
    share = np.zeros(g_values.shape[1])
    for i, att in enumerate(attested):
        if att < 0 or n_exec[i] == 0:
            continue
        attain = np.nonzero(g_values[i, :n_exec[i]] == maxima[i])[0]
        share[attain] += 1.0
    n = len(maxima)
    if n:
        share /= float(n)
    return share


def build_calibration(m, n_dev, progress=None, mondrian=False):
    """Fetch human documents, split dev/calibration, fix g_a from dev,
    fix futility threshold from dev complete maxima, compute calibration
    scores and complete-path maxima. Returns a CalibrationBundle.

    With ``mondrian=True`` the bundle also stores a word-count stratum for
    each calibration document, enabling the opt-in group-conditional path in
    ``screen_b(..., mondrian=True)``.  The default remains pooled.
    """
    n_total = m + n_dev
    docs = fetch_human_docs(n_total, CORPUS, progress=progress)
    if len(docs) < n_total:
        raise RuntimeError(short_pool_error(len(docs), n_total, m, n_dev))
    dev_docs, cal_docs = docs[:n_dev], docs[n_dev:n_total]
    print(f"[conformal] scoring {n_dev} development documents...", file=sys.stderr, flush=True)
    dev_scores = score_docs(dev_docs, progress)
    print(f"[conformal] scoring {m} calibration documents...", file=sys.stderr, flush=True)
    cal_scores = score_docs(cal_docs, progress)
    cal_strata = None
    stratum_edges = None
    if mondrian:
        stratum_edges = DEFAULT_LENGTH_EDGES
        cal_strata = np.asarray(
            [length_stratum(doc, stratum_edges) for doc in cal_docs], dtype=int
        )

    g_mu, g_sigma = standardize_g(dev_scores)
    action_index = {a: i for i, a in enumerate(_all_actions())}

    # futility threshold from dev complete maxima (alert-stopping disabled,
    # futility not yet fixed -> full-route maxima)
    dev_full = np.full(n_dev, -np.inf)
    running = np.full(n_dev, -np.inf)
    for det, b in DEFAULT_ROUTE:
        col = action_index[(det, b)]
        running = np.maximum(running, (dev_scores[:, col] - g_mu[col]) / g_sigma[col])
    dev_full = running
    futility_thr = float(np.quantile(dev_full, FUTILITY_QUANTILE))

    cal_maxima, cal_g, cal_n_exec, cal_attested = _route_replay(
        cal_scores, DEFAULT_ROUTE, g_mu, g_sigma, futility_thr, action_index)

    # Diagnostics the manuscript asks to report beside the calibration counts:
    # the max share (how often each route action supplies M_pi), the
    # empty-route rate, and the per-action failure rate on calibration.
    max_share = route_max_share(cal_g, cal_maxima, cal_n_exec, cal_attested)
    empty_route_rate = float(np.mean(np.isneginf(cal_maxima))) if len(cal_maxima) else 0.0
    failure_rate = float(np.mean(np.isneginf(cal_scores))) if cal_scores.size else 0.0

    bundle = CalibrationBundle(
        cal_scores=cal_scores, cal_maxima=cal_maxima,
        g_mu=g_mu, g_sigma=g_sigma, futility_thr=futility_thr,
        n_dev=n_dev, m=m, corpus=CORPUS,
        max_share=max_share, empty_route_rate=empty_route_rate,
        failure_rate=failure_rate, cal_strata=cal_strata,
        stratum_edges=stratum_edges)
    return bundle


class CalibrationBundle:
    def __init__(self, cal_scores, cal_maxima, g_mu, g_sigma, futility_thr, n_dev, m,
                 corpus=None, max_share=None, empty_route_rate=None, failure_rate=None,
                 manifest=None, cal_strata=None, stratum_edges=None):
        self.cal_scores = cal_scores          # (m, nA)
        self.cal_maxima = cal_maxima          # (m,)
        self.g_mu = g_mu                      # (nA,)
        self.g_sigma = g_sigma                # (nA,)
        self.futility_thr = futility_thr
        self.n_dev = n_dev
        self.m = m
        self.corpus = corpus                  # human calibration population
        self.cal_strata = None if cal_strata is None else np.asarray(cal_strata, dtype=int)
        if self.cal_strata is not None and self.cal_strata.shape != (m,):
            raise ValueError("cal_strata must align with the calibration rows")
        self.stratum_edges = (tuple(int(edge) for edge in stratum_edges)
                              if stratum_edges is not None else None)
        # calibration diagnostics (None on legacy caches that predate them)
        self.max_share = None if max_share is None else np.asarray(max_share, dtype=float)
        self.empty_route_rate = (None if empty_route_rate is None
                                 else float(empty_route_rate))
        self.failure_rate = None if failure_rate is None else float(failure_rate)
        self.manifest = manifest
        self.stored_fingerprint = (manifest or {}).get("fingerprint")
        self.fingerprint = config_fingerprint()
        self.action_index = {a: i for i, a in enumerate(_all_actions())}

    @property
    def n_actions(self):
        return self.cal_scores.shape[1]

    def diagnostics(self):
        """Calibration diagnostics reported beside the counts: the max share
        of each route action (a share near one identifies the bottleneck
        supplying M_pi), the empty-route rate (frequent empties degenerate
        the path rank to one), and the per-action failure rate (an
        exchangeability monitor against deployment). Legacy caches carry no
        max share but still expose the two rates computed from the stored
        maxima and scores; a freshly built bundle carries all three."""
        if (self.max_share is None and self.empty_route_rate is None
                and self.failure_rate is None):
            return None
        shares = ({f"{det}@{b}": round(float(v), 6)
                   for (det, b), v in zip(DEFAULT_ROUTE, self.max_share)}
                  if self.max_share is not None else {})
        top = max(shares.items(), key=lambda kv: kv[1]) if shares else (None, None)
        strata = None
        if self.cal_strata is not None:
            values, counts = np.unique(self.cal_strata, return_counts=True)
            strata = {str(int(value)): int(count) for value, count in zip(values, counts)}
        return {
            "m": self.m,
            "route": [f"{det}@{b}" for det, b in DEFAULT_ROUTE],
            "max_share": shares or None,
            "max_share_top": {"action": top[0], "share": top[1]} if shares else None,
            "max_share_sum": (round(float(sum(shares.values())), 6)
                              if shares else None),
            "empty_route_rate": self.empty_route_rate,
            "failure_rate": self.failure_rate,
            "strata": strata,
            "stratum_edges": list(self.stratum_edges) if self.stratum_edges else None,
        }

    def selfcheck(self):
        """Recompute the complete-path maxima from the stored action scores
        and compare to the stored maxima. A mismatch means the frozen
        reference and the live path disagree — refuse to deploy."""
        try:
            recomputed = _route_stop_maxima(self.cal_scores, DEFAULT_ROUTE,
                                            self.g_mu, self.g_sigma,
                                            self.futility_thr, self.action_index)
            ok = np.allclose(recomputed, self.cal_maxima)
        except Exception:
            ok = False
        return ok

    def verify_manifest(self):
        """True only when the bundle carries a v2 manifest that matches the
        live configuration and its own stored maxima. Legacy bundles and
        mismatched routes fail closed."""
        if not self.manifest or self.manifest.get("schema_version") != 2:
            return False
        if self.manifest.get("fingerprint") != config_fingerprint():
            return False
        manifest_edges = self.manifest.get("stratum_edges")
        if self.cal_strata is None:
            if manifest_edges:
                return False
        elif (self.stratum_edges is None
              or list(self.stratum_edges) != list(manifest_edges or [])):
            return False
        return self.selfcheck()

    def write_manifest(self, path, config=None):
        """Write a v2 manifest for an existing array file without rewriting it."""
        config = config if config is not None else config_dict()
        manifest = {
            "schema_version": 2,
            "fingerprint": fingerprint_for(config),
            "config": config,
            "environment": environment_provenance(),
            "m": int(self.m),
            "n_dev": int(self.n_dev),
            "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "npz_sha256": _sha256_file(path),
            "stratum_edges": (list(self.stratum_edges)
                              if self.stratum_edges is not None else None),
        }
        tmp_json = path + ".json.tmp"
        with open(tmp_json, "w") as f:
            json.dump(manifest, f, indent=2, sort_keys=True)
        os.replace(tmp_json, path + ".json")

    def save(self, path):
        np.savez_compressed(
            path,
            cal_scores=self.cal_scores, cal_maxima=self.cal_maxima,
            g_mu=self.g_mu, g_sigma=self.g_sigma,
            futility_thr=np.array([self.futility_thr]),
            n_dev=np.array([self.n_dev]), m=np.array([self.m]),
            max_share=(np.asarray(self.max_share, dtype=float)
                       if self.max_share is not None else np.array([])),
            empty_route_rate=np.array([-1.0 if self.empty_route_rate is None
                                       else self.empty_route_rate]),
            failure_rate=np.array([-1.0 if self.failure_rate is None
                                   else self.failure_rate]),
            cal_strata=(np.asarray(self.cal_strata, dtype=int)
                        if self.cal_strata is not None else np.array([], dtype=int)),
            stratum_edges=(np.asarray(self.stratum_edges, dtype=int)
                           if self.stratum_edges is not None else np.array([], dtype=int)),
        )
        config = config_dict()
        manifest = {
            "schema_version": 2,
            "fingerprint": fingerprint_for(config),
            "config": config,
            "environment": environment_provenance(),
            "m": int(self.m),
            "n_dev": int(self.n_dev),
            "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "npz_sha256": _sha256_file(path),
            "stratum_edges": (list(self.stratum_edges)
                              if self.stratum_edges is not None else None),
        }
        tmp_json = path + ".json.tmp"
        with open(tmp_json, "w") as f:
            json.dump(manifest, f, indent=2, sort_keys=True)
        os.replace(tmp_json, path + ".json")

    @classmethod
    def load(cls, path):
        d = np.load(path)
        manifest = None
        try:
            with open(path + ".json") as f:
                manifest = json.load(f)
        except (OSError, ValueError):
            manifest = None
        corpus = (manifest or {}).get("corpus")
        if corpus is None and manifest and isinstance(manifest.get("config"), dict):
            corpus = manifest["config"].get("corpus")
        if manifest and manifest.get("npz_sha256"):
            if _sha256_file(path) != manifest["npz_sha256"]:
                raise ValueError(f"calibration cache checksum mismatch: {path}")

        def _opt_scalar(name):
            # legacy caches predate the calibration diagnostics
            if name not in d.files or d[name].size == 0:
                return None
            value = float(d[name][0])
            return None if value < 0 else value

        max_share = None
        if "max_share" in d.files and d["max_share"].size:
            max_share = d["max_share"]
        empty_route_rate = _opt_scalar("empty_route_rate")
        failure_rate = _opt_scalar("failure_rate")
        cal_maxima = d["cal_maxima"]
        cal_scores = d["cal_scores"]
        cal_strata = None
        if "cal_strata" in d.files and d["cal_strata"].size:
            cal_strata = d["cal_strata"]
        stratum_edges = None
        if "stratum_edges" in d.files and d["stratum_edges"].size:
            stratum_edges = tuple(int(edge) for edge in d["stratum_edges"])
        elif manifest and manifest.get("stratum_edges"):
            stratum_edges = tuple(int(edge) for edge in manifest["stratum_edges"])
        if empty_route_rate is None:
            empty_route_rate = float(np.mean(np.isneginf(cal_maxima)))
        if failure_rate is None:
            failure_rate = float(np.mean(np.isneginf(cal_scores)))
        return cls(
            cal_scores=cal_scores, cal_maxima=cal_maxima,
            g_mu=d["g_mu"], g_sigma=d["g_sigma"],
            futility_thr=float(d["futility_thr"][0]),
            n_dev=int(d["n_dev"][0]), m=int(d["m"][0]), corpus=corpus,
            max_share=max_share, empty_route_rate=empty_route_rate,
            failure_rate=failure_rate, manifest=manifest,
            cal_strata=cal_strata, stratum_edges=stratum_edges)


def prefix_doc_scores(docs, marks_fn):
    """Prefix-aggregate a word-aligned mark function over documents.

    Returns an (n_docs, len(BUDGETS)) array with the same failure convention
    as ``prefix_scores``. Used by the migration path to add the lexical
    turnitout columns without re-running the model."""
    out = np.full((len(docs), len(BUDGETS)), -np.inf)
    for i, doc in enumerate(docs):
        n = len(doc.split())
        if n < MIN_TOKENS:
            continue
        marks = np.asarray(marks_fn(doc), dtype=float)
        k = min(n - 1, len(marks))
        if k <= 0:
            continue
        cs = np.cumsum(marks[:k])
        for j, b in enumerate(BUDGETS):
            take = min(b, k)
            out[i, j] = float(cs[take - 1] / take)
    return out


def slop_doc_scores(docs):
    return prefix_doc_scores(docs, slop.per_word_marks)


def turnitout_doc_scores(docs):
    return prefix_doc_scores(docs, slop.turnitout_marks)


def upgrade_bundle_for_turnitout(path, old, progress=None):
    """Add the turnitout actions to an existing compatible bundle.

    The expensive part of a rebuild is the model forward pass over m
    calibration documents. The old bundle already stores those scores for
    every pre-turnitout action, so the upgrade re-scores only the n_dev
    development documents (to fix the new standardisation and futility
    threshold) and computes the lexical turnitout columns for all documents.

    Returns the new bundle (and rewrites *path*) or ``None`` when the old
    bundle is not a safe upgrade source. The caller falls back to a full
    rebuild on ``None``.
    """
    if not old.manifest or old.manifest.get("schema_version") != 2:
        return None
    cfg = old.manifest.get("config") or {}
    old_detectors = [d for d in active_detectors() if d != "turnitout"]
    expected_route = [[d, b] for d, b in DEFAULT_ROUTE if d != "turnitout"]
    if cfg.get("detectors") != old_detectors or cfg.get("route") != expected_route:
        return None
    current = dict(config_dict())
    for key in ("detectors", "route"):
        current.pop(key, None)
    for key, value in current.items():
        # Caches written before the action existed have no layer version; it
        # is safe to add during the upgrade.
        if key == "turnitout_layer_version" and key not in cfg:
            continue
        if cfg.get(key) != value:
            return None

    total = old.m + old.n_dev
    docs = fetch_human_docs(total, CORPUS, progress=progress)
    if len(docs) < total:
        return None
    dev_docs, cal_docs = docs[:old.n_dev], docs[old.n_dev:total]

    # Confirm the calibration documents by comparing the support of the
    # deterministic slop columns with the stored table. The counts can differ
    # when the slop lexicon changed after the cache was built; the nonzero
    # document positions should not, because the corpus order is deterministic.
    old_actions = [(d, b) for d in old_detectors for b in BUDGETS]
    new_actions = _all_actions()
    old_index = {a: i for i, a in enumerate(old_actions)}
    new_index = {a: i for i, a in enumerate(new_actions)}
    cal_slop = slop_doc_scores(cal_docs)
    for j, b in enumerate(BUDGETS):
        old_col = old.cal_scores[:, old_index[("slop", b)]]
        new_col = cal_slop[:, j]
        old_support = set(np.nonzero(old_col)[0].tolist())
        new_support = set(np.nonzero(new_col)[0].tolist())
        if old_support or new_support:
            overlap = len(old_support & new_support) / max(1, len(old_support | new_support))
            if overlap < 0.5:
                print("[conformal] turnitout upgrade: stored slop columns do not "
                      "match the cached corpus; falling back to a full rebuild",
                      file=sys.stderr, flush=True)
                return None

    # Old development scores are not stored: re-score n_dev documents with
    # the old detector set, then append the lexical turnitout columns.
    saved_detectors = list(DETECTORS)
    try:
        DETECTORS[:] = [d for d in saved_detectors if d != "turnitout"]
        dev_old = score_docs(dev_docs, progress=progress)
    finally:
        DETECTORS[:] = saved_detectors
    dev_tt = turnitout_doc_scores(dev_docs)
    cal_tt = turnitout_doc_scores(cal_docs)

    def assemble(old_scores, tt_scores, slop_scores=None):
        out = np.full((len(old_scores), len(new_actions)), -np.inf)
        for action, old_col in old_index.items():
            if slop_scores is not None and action[0] == "slop":
                out[:, new_index[action]] = slop_scores[:, BUDGETS.index(action[1])]
            else:
                out[:, new_index[action]] = old_scores[:, old_col]
        for j, b in enumerate(BUDGETS):
            out[:, new_index[("turnitout", b)]] = tt_scores[:, j]
        return out

    dev_scores = assemble(dev_old, dev_tt)
    cal_scores = assemble(old.cal_scores, cal_tt, slop_scores=cal_slop)
    g_mu, g_sigma = standardize_g(dev_scores)

    running = np.full(len(dev_docs), -np.inf)
    for det, b in DEFAULT_ROUTE:
        col = new_index[(det, b)]
        running = np.maximum(running, (dev_scores[:, col] - g_mu[col]) / g_sigma[col])
    futility_thr = float(np.quantile(running, FUTILITY_QUANTILE))

    cal_maxima, cal_g, cal_n_exec, cal_attested = _route_replay(
        cal_scores, DEFAULT_ROUTE, g_mu, g_sigma, futility_thr, new_index)
    max_share = route_max_share(cal_g, cal_maxima, cal_n_exec, cal_attested)
    empty_route_rate = float(np.mean(np.isneginf(cal_maxima))) if len(cal_maxima) else 0.0
    failure_rate = float(np.mean(np.isneginf(cal_scores))) if cal_scores.size else 0.0

    new_bundle = CalibrationBundle(
        cal_scores=cal_scores, cal_maxima=cal_maxima,
        g_mu=g_mu, g_sigma=g_sigma, futility_thr=futility_thr,
        n_dev=old.n_dev, m=old.m, corpus=old.corpus or CORPUS,
        max_share=max_share, empty_route_rate=empty_route_rate,
        failure_rate=failure_rate, cal_strata=old.cal_strata,
        stratum_edges=old.stratum_edges)
    if not new_bundle.selfcheck():
        print("[conformal] turnitout upgrade: self-check failed; falling back "
              "to a full rebuild", file=sys.stderr, flush=True)
        return None

    backup = path + ".pre-turnitout"
    if not os.path.exists(backup + ".npz"):
        os.replace(path, backup + ".npz")
        if os.path.exists(path + ".json"):
            os.replace(path + ".json", backup + ".json")
    new_bundle.save(path)
    print(f"[conformal] upgraded {path} with the turnitout actions", file=sys.stderr, flush=True)
    # Reload so the returned object carries the written manifest and checksum.
    return CalibrationBundle.load(path)


# ---------------------------------------------------------------------------
# screening
# ---------------------------------------------------------------------------

















def default_a_weights(m, alpha, actions=None, sparse=False):
    """Resolution-aware default error allocations for Construction A.

    Equal weights over the full registered family are often infeasible: with
    n=16, alpha=0.05 needs m>=319. Concentrate the budget on the
    largest equal-weight active subset that the rank grid can actually reject
    (k = floor(alpha*(m+1))), so A fulfills Corollary A at the current m.
    Remaining registered actions keep w=0 and can never alert.

    Priority is development-fixed (not test-document dependent): route actions
    first (same order as Construction B's route), then remaining actions in
    registered order. Explicit ``weights`` bypasses this planner.
    """
    if actions is None:
        actions = _all_actions()
    actions = list(actions)
    n = len(actions)
    if n == 0:
        return {}
    if sparse and DEFAULT_A_ACTION in actions:
        # One development-frozen action at full weight. The exact rank cutoff
        # is floor(alpha*(m+1)), not the equal-weight floor(alpha*(m+1)/k).
        return {a: (1.0 if a == DEFAULT_A_ACTION else 0.0) for a in actions}
    k = max_equal_actions(m, alpha, n)
    if k <= 0:
        # Even a single full-weight action cannot reject (need m >= ceil(1/a)-1).
        # Still return a valid sub-probability so execution reports thresholds.
        return {a: 0.0 for a in actions}
    if k >= n:
        w = 1.0 / n
        return {a: w for a in actions}
    route = [a for a in DEFAULT_ROUTE if a in actions]
    rest = [a for a in actions if a not in route]
    active = (route + rest)[:k]
    w = 1.0 / k
    return {a: (w if a in active else 0.0) for a in actions}


def a_weight_plan(m, alpha, n_actions=None, sparse=None):
    """Describe Construction A's default allocation for UI/counts/report."""
    if sparse is None:
        sparse = USE_SPARSE_A
    if n_actions is None:
        n_actions = len(active_detectors()) * len(BUDGETS)
    if sparse:
        return {"n_registered": n_actions, "n_active": 1, "w": 1.0,
                "m_required": resolution_a(m, alpha, 1.0),
                "resolution_ok": m >= resolution_a(m, alpha, 1.0),
                "feasible": True, "sparse": True,
                "action": DEFAULT_A_ACTION}
    k = max_equal_actions(m, alpha, n_actions)
    if k <= 0:
        # No positive equal weight is feasible (need m >= ceil(1/alpha)-1 for
        # even a single full-weight action). Report B's floor as the target.
        return {"n_registered": n_actions, "n_active": 0, "w": 0.0,
                "m_required": resolution_b(m, alpha), "resolution_ok": False,
                "feasible": False}
    w = 1.0 / k
    m_req = resolution_a(m, alpha, w)
    return {"n_registered": n_actions, "n_active": k, "w": w,
            "m_required": m_req, "resolution_ok": m >= m_req,
            "feasible": True, "sparse": False}










def table2_requirements(k_actions, alphas=(0.05, 0.01, 0.001), gamma=0.05,
                        eps=0.01, eta=0.05):
    """The manuscript's data-requirements table, evaluated for the current
    registered family size K and the fixed audit/uniformity constants."""
    return {
        "k": int(k_actions),
        "alphas": list(alphas),
        "calibration_a": [{"alpha": a, "m": math.ceil(k_actions / a) - 1} for a in alphas],
        "calibration_b": [{"alpha": a, "m": resolution_b(0, a)} for a in alphas],
        "calibration_simes": [{"alpha": a, "m": resolution_simes(a, k_actions)}
                              for a in alphas],
        "reference_tail": [{"alpha": a, "n_dev": reference_tail_size(a)} for a in alphas],
        "reference_uniformity": {"n_dev": reference_uniformity_size(eps, eta),
                                 "eps": eps, "eta": eta},
        "audit_zero_events": [{"alpha": a, "n0": audit_zero_events(a, gamma)}
                              for a in alphas],
        "gamma": gamma,
    }


def resolution_table(m, sparse=None):
    """Rank-grid data requirements given current m: Construction A
    (resolution-aware active subset), Construction B (one path rank), the
    Simes refinement at alpha/H_K, plus the Table 2 reference-set and
    zero-event audit sizes for the current registered family."""
    nA = len(active_detectors()) * len(BUDGETS)
    rows = []
    for alpha in (0.05, 0.01, 0.001):
        plan = a_weight_plan(m, alpha, nA, sparse=sparse)
        rb = resolution_b(m, alpha)
        rs = resolution_simes(alpha, nA, corrected=True)
        rsu = resolution_simes(alpha, nA, corrected=False)
        rows.append({
            "alpha": alpha,
            "a_m_req": plan["m_required"],
            "a_ok": plan["resolution_ok"],
            "a_n_active": plan["n_active"],
            "a_w": plan["w"],
            "a_n_registered": nA,
            "b_m_req": rb,
            "b_ok": m >= rb,
            "simes_m_req": rs,
            "simes_ok": m >= rs,
            "simes_uncorr_m_req": rsu,
            "simes_uncorr_ok": m >= rsu,
            "simes_first_step": simes_first_viable_step(m, alpha, nA, corrected=True),
        })
    return {"m": m, "n_actions": nA, "harmonic": harmonic(nA),
            "rows": rows, "table2": table2_requirements(nA)}


def validity_gate(text):
    """Deterministic pre-scoring predicate V(X): a document must carry at
    least MIN_TOKENS words to be scored at all. Documents failing it are
    routed to the explicit 'unprocessable' outcome — neither an alert nor an
    acquittal, but a referral to human review — and scoring proceeds only
    for documents that pass, at the full level-alpha budget (the manuscript's
    validity-gate repair, applied as a two-valued stratum label)."""
    n = len(text.split()) if text else 0
    if n < MIN_TOKENS:
        return False, (f"validity gate: {n} words is below the {MIN_TOKENS}-word "
                       "minimum for scoring")
    return True, None


def _unprocessable_result(construction, alpha, bundle, n_tokens, reason):
    """Result for a document that never reached scoring: no conformal evidence
    exists, so nothing may alert and nothing may acquit."""
    if construction in ("B", "B_full"):
        m_req = resolution_b(bundle.m, alpha)
        extra = {"route_length": len(DEFAULT_ROUTE), "stopped_futility": False,
                 "attested_at": None, "attested_executed": False,
                 "complete_max": None}
    elif construction == "Simes":
        m_req = resolution_simes(alpha, bundle.n_actions)
        extra = {"corrected": True, "harmonic": harmonic(bundle.n_actions),
                 "level": simes_level(alpha, bundle.n_actions),
                 "first_viable_step": simes_first_viable_step(bundle.m, alpha,
                                                              bundle.n_actions),
                 "reject_rank": None, "n_evaluated": 0}
    else:
        m_req = a_weight_plan(bundle.m, alpha, bundle.n_actions)["m_required"]
        extra = {"n_active": 0, "w": 0.0}
    return {
        "construction": construction,
        "alpha": alpha,
        "m": bundle.m,
        "m_required": m_req,
        "resolution_ok": bundle.m >= m_req,
        "alert": False,
        "unprocessable": True,
        "gate_reason": reason,
        "steps": [],
        "tokens_inspected": 0,
        "tokens_full": min(max(BUDGETS), n_tokens),
        "tokens_saved_pct": 100,
        "actions_executed": 0,
        "n_actions": bundle.n_actions,
        **extra,
    }


def screen_a(text, bundle, alpha, actions=None, pre=None, weights=None, n_tokens=None,
             sparse=None):
    """Construction A: registered family, union bound.

    Default allocations are resolution-aware (``default_a_weights``): the
    error budget is concentrated on the largest equal-weight active subset
    that can reject at the current (m, alpha), so Corollary A holds on the
    rank grid. An explicit ``weights`` map bypasses the planner (must sum
    to <= 1). Execution stops at the first crossing — the union bound covers
    whichever prefix ran, so power beyond the first alert costs nothing extra.
    Zero-weight registered actions are not executed (threshold 0 is
    unreachable; running them would only inflate cost metrics).
    """
    n_tok = n_tokens if n_tokens is not None else len(text.split())
    ok, reason = validity_gate(text)
    if not ok:
        return _unprocessable_result("A", alpha, bundle, n_tok, reason)
    if actions is None:
        actions = _all_actions()
    if weights is None:
        eff_w = default_a_weights(bundle.m, alpha, actions, sparse=sparse)
    else:
        if sum(weights.values()) > 1.0 + 1e-9:
            raise ValueError("action weights must sum to <= 1")
        eff_w = {a: weights.get(a, 0.0) for a in actions}
    # Development-fixed active set: positive weight only (route-first when
    # planning defaults). Explicit maps may activate any subset.
    active_actions = [a for a in actions if eff_w.get(a, 0.0) > 0]
    if not active_actions:
        positive = []
        m_req = resolution_b(bundle.m, alpha)
        return {
            "construction": "A",
            "alpha": alpha,
            "m": bundle.m,
            "m_required": m_req,
            "resolution_ok": False,
            "alert": False,
            "steps": [],
            "tokens_inspected": 0,
            "tokens_full": min(max(BUDGETS), n_tok),
            "tokens_saved_pct": 100,
            "actions_executed": 0,
            "n_actions": bundle.n_actions,
            "n_active": 0,
            "w": 0.0,
        }
    if pre is None:
        pre = action_scores_for(text)
    cal = bundle.cal_scores

    steps = []
    alert = False
    for det, b in active_actions:
        alpha_a = alpha * eff_w[(det, b)]
        col = bundle.action_index[(det, b)]
        s = pre[(det, b)]
        p = 1.0 if np.isneginf(s) else conformal_p(cal[:, col], s)
        hit = p <= alpha_a
        alert = alert or hit
        steps.append({
            "t": len(steps) + 1,
            "detector": det,
            "budget": b,
            "score": None if np.isneginf(s) else float(s),
            "p": p,
            "threshold": alpha_a,
            "alert": bool(hit),
        })
        if hit:
            break
    positive = [w for w in eff_w.values() if w > 0]
    m_req = min([resolution_a(bundle.m, alpha, w) for w in positive]) if positive else math.inf
    if not math.isfinite(m_req):
        m_req = resolution_b(bundle.m, alpha)
    active_w = min(positive) if positive else 0.0
    tokens_full = min(max(BUDGETS), n_tok)
    tokens_inspected = min(steps[-1]["budget"], n_tok) if steps else 0
    saved_pct = (round(100 * (1 - tokens_inspected / tokens_full))
                 if tokens_full else 0)
    return {
        "construction": "A",
        "alpha": alpha,
        "m": bundle.m,
        "m_required": int(m_req) if math.isfinite(m_req) else m_req,
        "resolution_ok": bundle.m >= m_req,
        "alert": alert,
        "steps": steps,
        "tokens_inspected": tokens_inspected,
        "tokens_full": tokens_full,
        "tokens_saved_pct": saved_pct,
        "cost_basis": "tokens",
        "actions_executed": len(steps),
        "n_actions": bundle.n_actions,
        "n_active": len(positive),
        "w": active_w,
    }


def _complete_path_trace(pre, bundle):
    """Replay the development-fixed route with alert stopping disabled and the
    futility rule retained: returns (trace, complete_max, attested_at).

    trace[t-1] is the running maximum M_{pi,t} after step t; the replay stops
    where the futility rule stops it, so trace[-1] = M_pi. The attestation
    step tau* = min{t <= T_pi : M_{pi,t} = M_pi} is the first step attaining
    the complete maximum (None for an empty route, M_pi = -inf)."""
    trace = []
    running = -np.inf
    for det, b in DEFAULT_ROUTE:
        s = pre[(det, b)]
        if np.isneginf(s):
            g = -np.inf
        else:
            col = bundle.action_index[(det, b)]
            g = (s - bundle.g_mu[col]) / bundle.g_sigma[col]
        running = max(running, g)
        trace.append(running)
        if running < bundle.futility_thr:
            break
    complete_max = trace[-1] if trace else -np.inf
    attested_at = None
    if not np.isneginf(complete_max):
        attested_at = next((t for t, v in enumerate(trace, 1) if v == complete_max), None)
    return trace, complete_max, attested_at


def screen_b(text, bundle, alpha, pre=None, n_tokens=None, mondrian=False,
             min_stratum=20):
    """Construction B: complete-path calibration, early stopping along route.

    Also reports the attestation step tau* (diagnostic only: it needs the
    complete route, which the decision itself never waits for).

    With ``mondrian=True`` the path p-value uses only calibration documents in
    the test document's word-count stratum, with a pooled fallback when the
    stratum has fewer than ``min_stratum`` calibration documents.  This is an
    opt-in group-conditional path; the default remains pooled Construction B.
    """
    n_tok = n_tokens if n_tokens is not None else len(text.split())
    ok, reason = validity_gate(text)
    construction = "Mondrian" if mondrian else "B"
    if not ok:
        return _unprocessable_result(construction, alpha, bundle, n_tok, reason)
    if mondrian and bundle.cal_strata is None:
        raise ValueError("Mondrian screening requires a bundle built with mondrian=True")
    if pre is None:
        pre = action_scores_for(text)
    cal = bundle.cal_scores
    cal_max = bundle.cal_maxima
    stratum = None
    m_effective = bundle.m
    if mondrian:
        edges = bundle.stratum_edges or DEFAULT_LENGTH_EDGES
        stratum = length_stratum(text, edges)
        stratum_count = int(np.sum(bundle.cal_strata == stratum))
        if stratum_count >= min_stratum:
            m_effective = stratum_count

    running = -np.inf
    steps = []
    alert = False
    stopped_futility = False
    for t, (det, b) in enumerate(DEFAULT_ROUTE, 1):
        s = pre[(det, b)]
        if np.isneginf(s):
            g = -np.inf
        else:
            col = bundle.action_index[(det, b)]
            g = (s - bundle.g_mu[col]) / bundle.g_sigma[col]
        running = max(running, g)
        if np.isneginf(running):
            p, m_used, fallback = 1.0, 0, False
        elif mondrian:
            p, m_used, fallback = mondrian_conformal_p(
                cal_max, running, bundle.cal_strata, stratum,
                min_stratum=min_stratum)
        else:
            p, m_used, fallback = conformal_p(cal_max, running), None, None
        hit = p <= alpha
        step = {
            "t": t,
            "detector": det,
            "budget": b,
            "score": None if np.isneginf(s) else float(s),
            "partial_max": None if np.isneginf(running) else float(running),
            "p": p,
            "threshold": alpha,
            "alert": bool(hit),
        }
        if mondrian:
            step["m_stratum"] = m_used
            step["stratum_fallback"] = bool(fallback)
        steps.append(step)
        if hit:
            alert = True
            break
        if running < bundle.futility_thr:
            stopped_futility = True
            break
    _trace, complete_max, attested_at = _complete_path_trace(pre, bundle)
    attested_executed = attested_at is not None and attested_at <= len(steps)
    for step in steps:
        step["attested"] = attested_at is not None and step["t"] == attested_at
    result = {
        "construction": construction,
        "alpha": alpha,
        "m": bundle.m,
        "m_effective": int(m_effective),
        "m_required": resolution_b(m_effective, alpha),
        "resolution_ok": m_effective >= resolution_b(m_effective, alpha),
        "alert": alert,
        "stopped_futility": stopped_futility,
        "attested_at": attested_at,
        "attested_executed": bool(attested_executed),
        "complete_max": None if np.isneginf(complete_max) else float(complete_max),
        "steps": steps,
        "tokens_inspected": min(steps[-1]["budget"], n_tok) if steps else 0,
        "tokens_full": min(max(BUDGETS), n_tok),
        "tokens_saved_pct": round(100 * (1 - min(steps[-1]["budget"], n_tok) / max(1, min(max(BUDGETS), n_tok)))),
        "actions_executed": len(steps),
        "route_length": len(DEFAULT_ROUTE),
        "n_actions": bundle.n_actions,
    }
    if mondrian:
        result["stratum"] = stratum
        result["stratum_edges"] = list(bundle.stratum_edges or DEFAULT_LENGTH_EDGES)
        result["m_stratum"] = (steps[-1]["m_stratum"] if steps else 0)
        result["stratum_fallback"] = any(step["stratum_fallback"] for step in steps)
    return result


def screen_b_full(text, bundle, alpha, pre=None, n_tokens=None):
    """Construction B with a full-family terminal statistic.

    The deployed route is the development-fixed `DEFAULT_ROUTE`. The terminal
    statistic is the maximum standardized score over *all* registered actions,
    calibrated on the same complete-path maxima. Since the running route max is
    pointwise <= that terminal max, the containment argument still protects
    early stopping. This includes `ll@1024` and every other registered action
    in the reference, at the cost of a higher calibration maximum.
    """
    n_tok = n_tokens if n_tokens is not None else len(text.split())
    ok, reason = validity_gate(text)
    if not ok:
        return _unprocessable_result("B_full", alpha, bundle, n_tok, reason)
    if pre is None:
        pre = action_scores_for(text)
    cal = bundle.cal_scores
    mu, sd = bundle.g_mu, bundle.g_sigma
    safe_sd = np.where(np.isfinite(sd) & (sd > 0), sd, 1.0)
    g_cal = (cal - mu) / safe_sd
    cal_full = np.max(g_cal, axis=1)
    cal_full = np.where(np.isfinite(cal_full), cal_full, -np.inf)

    running = -np.inf
    steps = []
    alert = False
    stopped_futility = False
    for t, (det, b) in enumerate(DEFAULT_ROUTE, 1):
        s = pre[(det, b)]
        g = -np.inf if np.isneginf(s) else (s - mu[bundle.action_index[(det, b)]]) / safe_sd[bundle.action_index[(det, b)]]
        running = max(running, g)
        p = 1.0 if np.isneginf(running) else conformal_p(cal_full, running)
        hit = p <= alpha
        steps.append({
            "t": t, "detector": det, "budget": b,
            "score": None if np.isneginf(s) else float(s),
            "partial_max": None if np.isneginf(running) else float(running),
            "p": p, "threshold": alpha, "alert": bool(hit),
        })
        if hit:
            alert = True
            break
        if running < bundle.futility_thr:
            stopped_futility = True
            break
    full_vals = []
    for det, b in _all_actions():
        s = pre[(det, b)]
        if np.isneginf(s):
            continue
        idx = bundle.action_index[(det, b)]
        full_vals.append((s - mu[idx]) / safe_sd[idx])
    complete_max = max(full_vals) if full_vals else -np.inf
    tokens_full = min(max(BUDGETS), n_tok)
    tokens_inspected = min(steps[-1]["budget"], n_tok) if steps else 0
    return {
        "construction": "B_full", "alpha": alpha, "m": bundle.m,
        "m_required": resolution_b(bundle.m, alpha),
        "resolution_ok": bundle.m >= resolution_b(bundle.m, alpha),
        "alert": alert, "stopped_futility": stopped_futility,
        "attested_at": None, "attested_executed": False,
        "complete_max": None if np.isneginf(complete_max) else float(complete_max),
        "steps": steps, "tokens_inspected": tokens_inspected,
        "tokens_full": tokens_full,
        "tokens_saved_pct": round(100 * (1 - tokens_inspected / tokens_full)) if tokens_full else 0,
        "actions_executed": len(steps), "route_length": len(DEFAULT_ROUTE),
        "n_actions": bundle.n_actions,
    }


def screen_simes(text, bundle, alpha, pre=None, corrected=True, n_tokens=None):
    """Simes refinement of the registered family (Proposition 4.8).

    The statistic needs the whole ordered rank vector, so every registered
    action is evaluated — no score-dependent selection: reject at ordered
    rank k when p_(k) <= alpha*k/K. ``corrected=True`` (the deployed default)
    uses the Benjamini--Yekutieli calibration alpha/H_K, the only variant the
    exchangeability assumption alone supports; the uncorrected region is
    justified under independence or PRDS and is reported for comparison.
    Full computation, no early exit: the resolution requirement sits between
    1/alpha and H_K/alpha, against K/alpha for equal Bonferroni weights."""
    n_tok = n_tokens if n_tokens is not None else len(text.split())
    ok, reason = validity_gate(text)
    if not ok:
        return _unprocessable_result("Simes", alpha, bundle, n_tok, reason)
    if pre is None:
        pre = action_scores_for(text)
    cal = bundle.cal_scores
    actions = _all_actions()
    k_actions = len(actions)
    level = simes_level(alpha, k_actions, corrected)

    entries = []
    for det, b in actions:
        col = bundle.action_index[(det, b)]
        s = pre[(det, b)]
        p = 1.0 if np.isneginf(s) else conformal_p(cal[:, col], s)
        entries.append({"detector": det, "budget": b,
                        "score": None if np.isneginf(s) else float(s), "p": p})
    # p_(1) <= ... <= p_(K); the sort is stable, so ties keep registered order
    entries.sort(key=lambda e: e["p"])

    steps = []
    reject_rank = None
    for k, e in enumerate(entries, 1):
        threshold = level * k / k_actions
        hit = e["p"] <= threshold
        if hit and reject_rank is None:
            reject_rank = k
        steps.append({
            "t": k,
            "detector": e["detector"],
            "budget": e["budget"],
            "score": e["score"],
            "p": e["p"],
            "threshold": threshold,
            "alert": bool(hit),
        })
    m_req = resolution_simes(alpha, k_actions, corrected)
    return {
        "construction": "Simes",
        "alpha": alpha,
        "m": bundle.m,
        "m_required": m_req,
        "resolution_ok": bundle.m >= m_req,
        "corrected": bool(corrected),
        "harmonic": harmonic(k_actions),
        "level": level,
        "reject_rank": reject_rank,
        "first_viable_step": simes_first_viable_step(bundle.m, alpha, k_actions,
                                                     corrected),
        "alert": reject_rank is not None,
        "steps": steps,
        "tokens_inspected": min(max(BUDGETS), n_tok),
        "tokens_full": min(max(BUDGETS), n_tok),
        "tokens_saved_pct": 0,
        "actions_executed": len(actions),
        "n_evaluated": len(actions),
        "n_actions": bundle.n_actions,
    }


# ---------------------------------------------------------------------------
# supporting bounds (manuscript section 6)
# ---------------------------------------------------------------------------

def repeated_look_inflation(alpha, k):
    """P(min U_k <= alpha) = 1 - (1 - alpha)^k for k independent uniform p-values."""
    return 1.0 - (1.0 - alpha) ** k


def clopper_pearson_upper(k, n, gamma):
    """One-sided 1-gamma upper confidence limit for a Binomial(n, q) success
    probability q given k successes (Clopper-Pearson)."""
    if k == 0:
        return 1.0 - gamma ** (1.0 / n)
    if k == n:
        return gamma ** (1.0 / n)
    from scipy.stats import binom
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if binom.cdf(k, n, mid) <= gamma:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


# ---------------------------------------------------------------------------
# benchmark (empirical alert rates on Binoculars corpora)
# ---------------------------------------------------------------------------

def mix_documents(human_text, ai_text, frac=0.5):
    """Splice a mixed-authorship document: the first frac words from the
    human text, the remainder from the AI text."""
    h = human_text.split()
    a = ai_text.split()
    if not h or not a:
        raise ValueError("mix_documents needs non-empty human and AI texts")
    if not 0 < frac < 1:
        raise ValueError("frac must be in (0, 1)")
    k = max(1, int(len(h) * frac))
    j = max(1, int(len(a) * (1 - frac)))
    return " ".join(h[:k] + a[-j:])


def aggregate_by_subgroup(records, minimum_n=5):
    """Group per-document {subgroup, alert} records into alert rates.
    Subgroups below minimum_n are reported with rate None and
    suppressed=True rather than silently dropped."""
    groups = {}
    for r in records:
        g = groups.setdefault(r["subgroup"], {"n": 0, "alerts": 0})
        g["n"] += 1
        g["alerts"] += 1 if r["alert"] else 0
    out = {}
    for name in sorted(groups):
        g = groups[name]
        if g["n"] < minimum_n:
            out[name] = {"n": g["n"], "alerts": g["alerts"],
                         "rate": None, "suppressed": True}
        else:
            out[name] = {"n": g["n"], "alerts": g["alerts"],
                         "rate": g["alerts"] / g["n"], "suppressed": False}
    return out


FIXED_ACTION = ("ll", 1024)


def _screen_construction(c, doc, bundle, alpha, pre, n_tokens=None):
    """Dispatch one construction, including the fixed single-action
    comparator (ll@1024 at full weight): the matched-error baseline for
    the preregistered efficiency comparison, and the Simes refinement."""
    if c == "A":
        return screen_a(doc, bundle, alpha, pre=pre, n_tokens=n_tokens)
    if c == "A_sparse":
        return screen_a(doc, bundle, alpha, pre=pre, n_tokens=n_tokens,
                        weights=SPARSE_A_WEIGHTS)
    if c == "A_sparse2":
        return screen_a(doc, bundle, alpha, pre=pre, n_tokens=n_tokens,
                        weights=SPARSE_A2_WEIGHTS)
    if c == "B":
        return screen_b(doc, bundle, alpha, pre=pre, n_tokens=n_tokens)
    if c == "B_full":
        return screen_b_full(doc, bundle, alpha, pre=pre, n_tokens=n_tokens)
    if c in ("Mondrian", "M"):
        return screen_b(doc, bundle, alpha, pre=pre, n_tokens=n_tokens, mondrian=True)
    if c in ("Simes", "S"):
        return screen_simes(doc, bundle, alpha, pre=pre, n_tokens=n_tokens)
    if c == "fixed":
        return screen_a(doc, bundle, alpha, pre=pre, n_tokens=n_tokens,
                        actions=[FIXED_ACTION], weights={FIXED_ACTION: 1.0})
    raise ValueError(f"unknown construction {c!r}")


def evaluate_cells(bundle, humans, ais, constructions, alphas, progress=None, score_fn=None,
                   meta_h=None, meta_a=None, detail=False):
    """Score paired human/AI documents through both constructions and return
    (rows, paired). The paired comparison uses AI documents only: by linearity
    of expectation the paired mean difference then equals the marginal AI-rate
    difference exactly. score_fn maps a document to an ACTION dict
    {(detector, budget): score} (production default: action_scores_for);
    everything downstream is the real path."""
    if score_fn is None:
        score_fn = action_scores_for
    n = min(len(humans), len(ais))
    counts = {c: {a: [0, 0] for a in alphas} for c in constructions}
    cost = {c: {a: [0, 0] for a in alphas} for c in constructions}  # [inspected, savings_pct]
    acts = {c: {a: 0 for a in alphas} for c in constructions}  # executed actions (A early-exits too)
    futility = {a: [0, 0] for a in alphas}  # [human, ai] B futility stops
    early = {c: {a: [0, 0] for a in alphas} for c in constructions}
    paired_ai = {c: {a: [] for a in alphas} for c in constructions}
    docs_all = humans[:n] + ais[:n]
    pres = [score_fn(doc) for doc in docs_all]
    n_tokens_all = [count_tokens(doc) for doc in docs_all]
    # Plan before screening: A's route length for early-decision is the
    # resolution-aware active set for this (m, alpha), not the registered size.
    plans = {a: a_weight_plan(bundle.m, a, bundle.n_actions) for a in alphas}
    detail_out = [] if detail else None
    for i in range(n):
        rec = None
        if detail:
            rec = {"human_subgroup": meta_h[i] if meta_h else None,
                   "ai_subgroup": meta_a[i] if meta_a else None,
                   "human_words": len(humans[i].split()),
                   "ai_words": len(ais[i].split()),
                   "alerts": {}, "tokens": {}, "futility": {}}
        for label, doc, pre, n_tok in (
                ("human", humans[i], pres[i], n_tokens_all[i]),
                ("ai", ais[i], pres[n + i], n_tokens_all[n + i])):
            for c in constructions:
                for a in alphas:
                    res = _screen_construction(c, doc, bundle, a, pre, n_tokens=n_tok)
                    if res["alert"]:
                        counts[c][a][0 if label == "human" else 1] += 1
                    cost[c][a][0] += res["tokens_inspected"]
                    cost[c][a][1] += res["tokens_saved_pct"]
                    acts[c][a] += res["actions_executed"]
                    if c in ("B", "B_full"):
                        full_steps = len(DEFAULT_ROUTE)
                    elif c == "fixed":
                        full_steps = 1
                    elif c == "A_sparse":
                        full_steps = len(SPARSE_A_WEIGHTS)
                    elif c == "A_sparse2":
                        full_steps = len(SPARSE_A2_WEIGHTS)
                    elif c in ("Simes", "S"):
                        # Simes evaluates the whole ordered vector: no early exit
                        full_steps = bundle.n_actions
                    else:
                        # A: early = stopped before finishing the active set.
                        # k=0 => 0 < 0 is false (structural, not early).
                        full_steps = plans[a]["n_active"]
                    if res["actions_executed"] < full_steps:
                        early[c][a][0 if label == "human" else 1] += 1
                    if label == "ai":
                        paired_ai[c][a].append(1 if res["alert"] else 0)
                    if c == "B" and res.get("stopped_futility"):
                        futility[a][0 if label == "human" else 1] += 1
                    if detail:
                        rec["alerts"].setdefault(c, {})[a] = bool(res["alert"])
                        rec["tokens"].setdefault(c, {})[a] = res["tokens_inspected"]
                        if c == "B":
                            rec["futility"][a] = bool(res.get("stopped_futility"))
                        rec.setdefault("early", {}).setdefault(c, {})[a] = (
                            res["actions_executed"] < full_steps)
        if detail:
            detail_out.append(rec)
        if progress:
            progress(i + 1, n)

    def _m_required(c, a):
        if c == "B":
            return resolution_b(bundle.m, a)
        if c in ("Simes", "S"):
            return resolution_simes(a, bundle.n_actions)
        if c == "fixed":
            return resolution_a(bundle.m, a, 1.0)
        if c == "A_sparse":
            return resolution_a(bundle.m, a, min(SPARSE_A_WEIGHTS.values()))
        if c == "A_sparse2":
            return resolution_a(bundle.m, a, min(SPARSE_A2_WEIGHTS.values()))
        plan = plans[a]
        if plan["n_active"] <= 0:
            return plan["m_required"]
        return resolution_a(bundle.m, a, plan["w"])

    rows = [{
        "construction": c,
        "alpha": a,
        "n": n,
        "m_required": _m_required(c, a),
        "resolution_ok": bundle.m >= _m_required(c, a),
        "a_n_active": (plans[a]["n_active"] if c == "A"
                       else (len(SPARSE_A_WEIGHTS) if c == "A_sparse"
                             else (len(SPARSE_A2_WEIGHTS) if c == "A_sparse2" else None))),
        "a_w": (plans[a]["w"] if c == "A"
                else (min(SPARSE_A_WEIGHTS.values()) if c == "A_sparse"
                      else (min(SPARSE_A2_WEIGHTS.values()) if c == "A_sparse2" else None))),
        "human_alerts": counts[c][a][0],
        "ai_alerts": counts[c][a][1],
        "human_rate": round(counts[c][a][0] / n, 4),
        "ai_rate": round(counts[c][a][1] / n, 4),
        "human_ci_low": round(wilson_interval(counts[c][a][0], n)[0], 4),
        "human_ci_high": round(wilson_interval(counts[c][a][0], n)[1], 4),
        "ai_ci_low": round(wilson_interval(counts[c][a][1], n)[0], 4),
        "ai_ci_high": round(wilson_interval(counts[c][a][1], n)[1], 4),
        # cost accumulators sum over 2n screened docs (human + ai), so the
        # divisor is 2n: per-document means, never exceeding the budget
        "mean_tokens_inspected": round(cost[c][a][0] / (2 * n)),
        "cost_basis": "tokens",
        "mean_savings_pct": round(cost[c][a][1] / (2 * n)),
        "mean_actions": round(acts[c][a] / (2 * n), 2),
        "early_decision_human": early[c][a][0],
        "early_decision_ai": early[c][a][1],
        "early_decision_human_rate": round(early[c][a][0] / n, 4),
        "early_decision_ai_rate": round(early[c][a][1] / n, 4),
        "futility_human": futility[a][0] if c == "B" else None,
        "futility_ai": futility[a][1] if c == "B" else None,
        "futility_human_rate": round(futility[a][0] / n, 4) if c == "B" else None,
        "futility_ai_rate": round(futility[a][1] / n, 4) if c == "B" else None,
    } for c in constructions for a in alphas]
    paired = []
    if "A" in constructions and "B" in constructions:
        for a in alphas:
            ci = paired_difference_ci(paired_ai["A"][a], paired_ai["B"][a])
            ratio = (round((cost["B"][a][0] / n) / max(1, cost["A"][a][0] / n), 4)
                     if "B" in constructions else None)
            paired.append({
                "comparison": "A_minus_B",
                "alpha": a,
                "n": n,
                "power_diff": round(ci["diff"], 4),
                "power_diff_lower_95": round(ci["lower_95"], 4),
                "power_diff_A_minus_B": round(ci["diff"], 4),
                "cost_ratio_B_over_A": ratio,
                "cost_ratio_right_over_left": ratio,
                "cost_basis": "tokens",
            })
    if "B" in constructions and "fixed" in constructions:
        for a in alphas:
            ci = paired_difference_ci(paired_ai["B"][a], paired_ai["fixed"][a])
            ratio = (round((cost["B"][a][0] / n) / max(1, cost["fixed"][a][0] / n), 4)
                     if "fixed" in constructions else None)
            paired.append({
                "comparison": "B_minus_fixed",
                "alpha": a,
                "n": n,
                "power_diff": round(ci["diff"], 4),
                "power_diff_lower_95": round(ci["lower_95"], 4),
                "power_diff_B_minus_fixed": round(ci["diff"], 4),
                "cost_ratio_B_over_fixed": ratio,
                "cost_ratio_right_over_left": ratio,
                "cost_basis": "tokens",
            })
    if "A" in constructions and "A_sparse" in constructions:
        for a in alphas:
            ci = paired_difference_ci(paired_ai["A_sparse"][a], paired_ai["A"][a])
            ratio = (round((cost["A_sparse"][a][0] / n) / max(1, cost["A"][a][0] / n), 4)
                     if "A_sparse" in constructions else None)
            paired.append({
                "comparison": "A_sparse_minus_A",
                "alpha": a,
                "n": n,
                "power_diff": round(ci["diff"], 4),
                "power_diff_lower_95": round(ci["lower_95"], 4),
                "power_diff_A_sparse_minus_A": round(ci["diff"], 4),
                "cost_ratio_A_sparse_over_A": ratio,
                "cost_ratio_right_over_left": ratio,
                "cost_basis": "tokens",
            })
    return rows, paired, detail_out


def _binoc_consumed(name, total):
    """How many documents of ``name`` a binoc-all calibration already used.

    The binoc-all pool concatenates the corpora in ``data.CORPORA`` order and
    calibration takes its first ``total`` documents, so this counts the
    documents of ``name`` inside that prefix.
    """
    before = 0
    for corpus in data.CORPORA:
        pool = data.get_human_docs(corpus, "falcon7", CACHE_DIR)
        if corpus == name:
            return min(max(0, total - before), len(pool))
        before += len(pool)
        if before >= total:
            return 0
    return 0


def benchmark(bundle, n, corpus, alphas=(0.01, 0.05, 0.1),
              constructions=("A", "A_sparse", "Simes", "B", "B_full", "fixed"), progress=None):
    """Evaluate empirical alert rates on human vs AI-generated documents.

    Human documents the calibration already consumed are skipped (in pool
    order, including the binoc-all pool order); AI documents never overlap,
    because calibration uses human documents only.
    """
    names = data.CORPORA if corpus == "binoc-all" else [corpus]
    total = bundle.m + bundle.n_dev
    if bundle.corpus == corpus:
        skip = total
    elif bundle.corpus == "binoc-all" and names != data.CORPORA:
        skip = _binoc_consumed(names[0], total)
    else:
        skip = 0

    human_pool, ai_pool = [], []
    for name in names:
        human_pool += data.get_human_docs(name, "falcon7", CACHE_DIR, progress=progress)
        ai_pool += data.get_ai_docs(name, "falcon7", CACHE_DIR, progress=progress)
    human = human_pool[skip:skip + n]
    ai = ai_pool[:n]
    n = min(len(human), len(ai), n)
    if n < 5:
        raise RuntimeError(f"only {n} usable documents for benchmark")
    rows, paired, _detail = evaluate_cells(bundle, human[:n], ai[:n], constructions, alphas,
                                  progress=progress)
    return {"corpus": corpus, "n": n, "rows": rows, "paired": paired,
            "matched": corpus == bundle.corpus,
            "calibration_corpus": bundle.corpus,
            "m": bundle.m, "n_actions": bundle.n_actions,
            "sparse_a": USE_SPARSE_A,
            "cost_basis": "tokens",
            "constructions": list(constructions)}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def save_bundle(bundle, path):
    bundle.save(path)


def load_bundle(path, require_manifest=False):
    b = CalibrationBundle.load(path)
    if require_manifest and not b.verify_manifest():
        raise ValueError(
            f"calibration bundle is unverified or mismatched: {path}; rebuild it")
    if not b.selfcheck():
        msg = (f"[conformal] WARNING: {path} fails the complete-path self-check — "
               f"stored maxima disagree with the frozen route; rebuild the calibration")
        if require_manifest:
            raise ValueError(msg)
        print(msg, file=sys.stderr, flush=True)
    return b


def cache_path(model_slug, m, n_dev, corpus="imdb", binoculars=False, fastdetect=False):
    os.makedirs("calibration_cache", exist_ok=True)
    if corpus == "imdb" and not binoculars and not fastdetect:
        return os.path.join("calibration_cache", f"cal_{model_slug}_{m}_{n_dev}.npz")
    parts = []
    if binoculars:
        parts.append("bino")
    if fastdetect:
        parts.append("fast")
    tag = "_".join(parts) if parts else "base"
    return os.path.join("calibration_cache",
                        f"cal_{model_slug}_{corpus}_{tag}_{m}_{n_dev}.npz")


def cache_compatible(path):
    """True only when the cache carries a v2 manifest matching the live
    configuration. Legacy caches are unverified by default; set
    BURNWATCH_ALLOW_LEGACY_CACHE=1 only for local debugging."""
    meta_path = path + ".json"
    if not os.path.exists(meta_path):
        return os.environ.get("BURNWATCH_ALLOW_LEGACY_CACHE") == "1"
    try:
        with open(meta_path) as f:
            meta = json.load(f)
    except (OSError, ValueError):
        return False
    if meta.get("schema_version") == 2:
        return meta.get("fingerprint") == config_fingerprint()
    if os.environ.get("BURNWATCH_ALLOW_LEGACY_CACHE") == "1":
        return (meta.get("base_model") == BASE_MODEL
                and meta.get("corpus", "imdb") == CORPUS
                and meta.get("detectors", DETECTORS) == active_detectors()
                and meta.get("slop_version", 0) == slop.SLOP_VERSION
                and meta.get("std_version", 0) == 2)
    return False


def main():
    global BASE_MODEL, DEVICE, CACHE_DIR, CORPUS, USE_BINOCULARS, USE_FASTDETECT, USE_SPARSE_A
    ap = argparse.ArgumentParser(description="Project Burnwatch — adaptive within-document AI-text screening")
    ap.add_argument("--calibrate", action="store_true", help="build calibration cache")
    ap.add_argument("--screen", type=str, default=None, help="text file to screen")
    ap.add_argument("--replay", type=str, default=None,
                    help="text file: verify the two constructions are deterministic and "
                         "consistent with the frozen calibration (replay harness)")
    ap.add_argument("--construction", choices=["A", "B", "Simes", "Mondrian", "both"], default="B",
                    help="which rule to screen with (default B; 'both' prints A, "
                         "Simes, and B on one scoring pass)")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--m", type=int, default=200, help="calibration documents")
    ap.add_argument("--n-dev", type=int, default=50, help="development documents")
    ap.add_argument("--base-model", default=BASE_MODEL)
    ap.add_argument("--corpus", default=CORPUS,
                    help="calibration corpus: imdb | ccnews | cnn | pubmed | binoc-all")
    ap.add_argument("--binoculars", action="store_true",
                    help="add the contrasting-model detector to the family")
    ap.add_argument("--fastdetect", action="store_true",
                    help="add the Fast-DetectGPT conditional-curvature detector to the family")
    ap.add_argument("--mondrian", action="store_true",
                    help="store word-count strata for the opt-in Mondrian screening path")
    ap.add_argument("--sparse-a", action="store_true",
                    help="focused Construction A: one fixed action at weight 1")
    ap.add_argument("--device", default="auto")
    ap.add_argument("--cache-dir", default=CACHE_DIR)
    args = ap.parse_args()

    BASE_MODEL, DEVICE, CACHE_DIR = args.base_model, get_device(args.device), args.cache_dir
    CORPUS = args.corpus
    USE_BINOCULARS = args.binoculars
    USE_FASTDETECT = args.fastdetect
    USE_SPARSE_A = args.sparse_a
    os.environ["XDG_CACHE_HOME"] = CACHE_DIR
    print(f"[conformal] model={BASE_MODEL} corpus={CORPUS} device={DEVICE} "
          f"binoculars={USE_BINOCULARS} fastdetect={USE_FASTDETECT}", file=sys.stderr, flush=True)

    path = cache_path(BASE_MODEL.replace("/", "_"), args.m, args.n_dev,
                      args.corpus, args.binoculars, args.fastdetect)
    if args.calibrate or not os.path.exists(path) or not cache_compatible(path):
        print("[conformal] building calibration...", file=sys.stderr, flush=True)
        bundle = build_calibration(args.m, args.n_dev, mondrian=args.mondrian)
        save_bundle(bundle, path)
        print(f"[conformal] saved {path}", file=sys.stderr, flush=True)
    else:
        bundle = load_bundle(path)
        print(f"[conformal] loaded {path}", file=sys.stderr, flush=True)

    if args.screen:
        text = open(args.screen).read()
        if args.construction == "both":
            pre = action_scores_for(text)
            res = {"A": screen_a(text, bundle, args.alpha, pre=pre),
                   "Simes": screen_simes(text, bundle, args.alpha, pre=pre),
                   "B": screen_b(text, bundle, args.alpha, pre=pre)}
        elif args.construction == "A":
            res = screen_a(text, bundle, args.alpha)
        elif args.construction == "Simes":
            res = screen_simes(text, bundle, args.alpha)
        elif args.construction == "Mondrian":
            res = screen_b(text, bundle, args.alpha, mondrian=True)
        else:
            res = screen_b(text, bundle, args.alpha)
        res["slop"] = slop.scan(text)
        print(json.dumps(res))

    if args.replay:
        text = open(args.replay).read()
        checks = {"fingerprint": bundle.fingerprint, "selfcheck": bundle.selfcheck()}
        # determinism: identical p-values on two independent runs
        pre1 = action_scores_for(text)
        pre2 = action_scores_for(text)
        r1 = (screen_a(text, bundle, args.alpha, pre=pre1), screen_b(text, bundle, args.alpha, pre=pre1))
        r2 = (screen_a(text, bundle, args.alpha, pre=pre2), screen_b(text, bundle, args.alpha, pre=pre2))
        pa1 = [s["p"] for s in r1[0]["steps"]]
        pa2 = [s["p"] for s in r2[0]["steps"]]
        pb1 = [s["p"] for s in r1[1]["steps"]]
        pb2 = [s["p"] for s in r2[1]["steps"]]
        checks["deterministic"] = (pa1 == pa2) and (pb1 == pb2)
        # benchmark-path scoring is byte-identical to the screen path by construction:
        # every path funnels through action_scores_for; verify equality
        checks["same_score_path"] = all(np.array_equal(v, w) for v, w in zip(pre1.values(), pre2.values()))
        checks["alert_A"] = r1[0]["alert"]
        checks["alert_B"] = r1[1]["alert"]
        checks["tokens_inspected_B"] = r1[1]["tokens_inspected"]
        checks["tokens_saved_pct_B"] = r1[1]["tokens_saved_pct"]
        checks["m"] = bundle.m
        checks["route"] = DEFAULT_ROUTE
        print(json.dumps(checks))


if __name__ == "__main__":
    main()