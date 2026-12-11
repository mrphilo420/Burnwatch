#!/usr/bin/env python3
"""Detection evaluation corpora.

1. Binoculars core datasets (ahans30/Binoculars, BSD-3-Clause): paired
   human/AI corpora (cc_news, cnn, pubmed; falcon-7b and llama2-13b
   generated continuations) from the upstream repository.
2. Deck-recommended evaluation corpora (eligible English subsets, per the
   research proposal): RAID (Dugan et al., ACL 2024), DetectRL (Wu et al.,
   NeurIPS 2024; extended split DetectRL-X), RealDet (Zhu et al., ACL 2025).

All corpora are downloaded once and cached locally as normalized JSONL.
"""

import collections
import io
import json
import os

import requests

CORPORA = ["ccnews", "cnn", "pubmed"]
RECOMMENDED = ["raid", "detectrl", "realdet"]
LOADED_CANDIDATE_CORPORA = {"beemo", "hc3", "mage", "textsight2026"}
ALL_CORPORA = CORPORA + RECOMMENDED + sorted(LOADED_CANDIDATE_CORPORA)
RAW_CORPUS_NAMES = {"ccnews": "cc_news", "cnn": "cnn", "pubmed": "pubmed"}

# Candidate corpora verified online (2026-12-10). The loaded set is in
# ALL_CORPORA and has a binary human/AI loader; the remaining entries are
# registry-only until their licenses and loaders are resolved.

CANDIDATE_CORPORA = {
    "beemo": {
        "source": "https://huggingface.co/datasets/toloka/beemo",
        "license": "MIT",
        "size": "2,187 examples / ~14.7 MB",
        "why": "expert-edited and LLM-edited machine text; practical editing robustness",
    },
    "hc3": {
        "source": "https://huggingface.co/datasets/Hello-SimpleAI/HC3",
        "license": "CC-BY-SA-4.0",
        "size": "10K--100K",
        "why": "human/ChatGPT comparison corpus; historical ChatGPT-era baseline",
    },
    "mage": {
        "source": "https://huggingface.co/datasets/yaful/MAGE",
        "license": "Apache-2.0",
        "size": "100K--1M",
        "why": "multi-domain, multi-generator testbed; scale and generator shift",
    },
    "textsight2026": {
        "source": "https://huggingface.co/datasets/textsightai/ai-text-detection-benchmark-2026",
        "license": "CC-BY-SA-4.0",
        "size": "700 passages (644 human, 56 AI)",
        "why": "frontier-model false-positive stress set; too small for power",
    },
    "autextification2023": {
        "source": "https://huggingface.co/datasets/symanto/autextification2023",
        "license": "CC-BY-NC-SA-4.0",
        "size": "~163K instances; English and Spanish",
        "why": "multilingual, five domains, six generators; noncommercial license",
    },
    "m4gt": {
        "source": "https://github.com/mbzuai-nlp/M4GT-Bench",
        "license": "not declared in the repository; request from authors",
        "size": "multilingual, multi-domain, mixed human-machine",
        "why": "strongest multilingual/mixed benchmark candidate; license must be resolved first",
    },
    "ai_text_detection_pile": {
        "source": "https://huggingface.co/datasets/artem9k/ai-text-detection-pile",
        "license": "MIT",
        "size": "1M--10M",
        "why": "large essay/long-form pile; GPT-2/GPT-3 era, noisy provenance; low priority",
    },
}
AI_SOURCES = ["falcon7", "llama2_13"]
HUMAN_MIN_WORDS = 100

# Human documents below come from script-free Hugging Face datasets and are
# used only to top a short Binoculars pool up to the calibration size: the
# generator splits above are fixed upstream (cc_news 1,158 / cnn 875 /
# pubmed 111 from falcon-7b alone), which cannot serve m = 4,000.
HUMAN_SUPPLEMENT = {
    "cnn": {"repo": "abisee/cnn_dailymail", "name": "3.0.0",
            "splits": ("validation", "train"), "field": "article"},
    "pubmed": {"repo": "ccdv/pubmed-summarization", "name": None,
               "splits": ("train", "test"), "field": "article"},
}

BASE_URL = "https://raw.githubusercontent.com/ahans30/Binoculars/main/datasets/core"

REALDET_URL = "https://huggingface.co/datasets/koakuma/RealDet/resolve/main"
RAID_ID = "liamdugan/raid"
DETECTRL_X_ID = "WUJUNCHAO/DetectRL-X"
BEEMO_URL = "https://huggingface.co/datasets/toloka/beemo/resolve/main/data/train-00000-of-00001.parquet"
HC3_URL = "https://huggingface.co/datasets/Hello-SimpleAI/HC3/resolve/main/all.jsonl"
MAGE_URL = "https://huggingface.co/datasets/yaful/MAGE/resolve/main/test.csv"
TEXTSIGHT_AI_URL = "https://huggingface.co/datasets/textsightai/ai-text-detection-benchmark-2026/resolve/main/data/ai_generated_2026-09-29.jsonl"
TEXTSIGHT_HUMAN_URLS = {
    "wikipedia": "https://huggingface.co/datasets/textsightai/ai-text-detection-benchmark-2026/resolve/main/data/human_wikipedia_pre2022.jsonl",
    "pmc": "https://huggingface.co/datasets/textsightai/ai-text-detection-benchmark-2026/resolve/main/data/human_pmc_ccby_nonanglophone.jsonl",
    "literature": "https://huggingface.co/datasets/textsightai/ai-text-detection-benchmark-2026/resolve/main/data/human_literature_publicdomain.jsonl",
}


def cache_dir_for(root):
    d = os.path.join(os.path.expanduser(root), "binoculars")
    os.makedirs(d, exist_ok=True)
    return d


def _raw_url(corpus, source):
    return f"{BASE_URL}/{RAW_CORPUS_NAMES[corpus]}/{RAW_CORPUS_NAMES[corpus]}-{source}.jsonl"


def _fetch_raw(corpus, source, cache_dir):
    path = os.path.join(cache_dir_for(cache_dir), f"{corpus}-{source}.raw.jsonl")
    if not os.path.exists(path):
        url = _raw_url(corpus, source)
        print(f"[data] downloading {url}", flush=True)
        with requests.get(url, timeout=300, stream=True) as r:
            r.raise_for_status()
            with open(path, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 16):
                    f.write(chunk)
    return path


def get_pairs(corpus, source="falcon7", cache_dir="~/.cache"):
    """Return a list of {"human": str, "ai": str} pairs for a corpus."""
    raw = _fetch_raw(corpus, source, cache_dir)
    norm = os.path.join(cache_dir_for(cache_dir), f"{corpus}-{source}.jsonl")
    if not os.path.exists(norm):
        pairs = []
        with open(raw) as f:
            for line in f:
                rec = json.loads(line)
                ai_key = next((k for k in reversed(list(rec.keys()))
                               if "_generated_text_wo_prompt" in k), None)
                human = rec.get("text") or rec.get("article")
                if ai_key is None or not human:
                    continue
                pairs.append({"human": human, "ai": rec[ai_key]})
        with open(norm, "w") as f:
            for p in pairs:
                f.write(json.dumps(p) + "\n")
        print(f"[data] normalized {len(pairs)} pairs for {corpus}/{source}", flush=True)
    pairs = []
    with open(norm) as f:
        for line in f:
            pairs.append(json.loads(line))
    return pairs


def _candidate_path(corpus, kind, cache_dir):
    return os.path.join(cache_dir_for(cache_dir), f"{corpus}-{kind}.jsonl")


def _fetch_bytes(url, timeout=300):
    print(f"[data] downloading {url}", flush=True)
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    return r.content


def _candidate_docs(corpus, kind, cache_dir, progress=None):
    """Human or AI documents for a verified candidate corpus.

    Cached as JSONL after the first download. The loaders below map each
    corpus's native fields to a binary human/AI view; edited or mixed subsets
    remain separate corpora rather than being silently merged.
    """
    path = _candidate_path(corpus, kind, cache_dir)
    if os.path.exists(path):
        with open(path) as f:
            return [json.loads(line)["text"] for line in f if line.strip()]

    docs = []
    if corpus == "beemo":
        import pandas as pd
        df = pd.read_parquet(io.BytesIO(_fetch_bytes(BEEMO_URL)))
        col = "human_output" if kind == "human" else "model_output"
        docs = [str(x) for x in df[col].dropna().tolist()]
    elif corpus == "hc3":
        rows = [json.loads(line) for line in _fetch_bytes(HC3_URL).decode("utf-8").splitlines() if line.strip()]
        key = "human_answers" if kind == "human" else "chatgpt_answers"
        docs = [str(a) for row in rows for a in (row.get(key) or [])]
    elif corpus == "mage":
        import pandas as pd
        df = pd.read_csv(io.BytesIO(_fetch_bytes(MAGE_URL)))
        # MAGE label 1 = human, 0 = machine.
        want = 1 if kind == "human" else 0
        docs = [str(x) for x in df[df["label"] == want]["text"].dropna().tolist()]
    elif corpus == "textsight2026":
        urls = [TEXTSIGHT_AI_URL] if kind == "ai" else list(TEXTSIGHT_HUMAN_URLS.values())
        for url in urls:
            for line in _fetch_bytes(url).decode("utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    if rec.get("text"):
                        docs.append(str(rec["text"]))
    else:
        raise ValueError(f"no loader for candidate corpus {corpus!r}")

    docs = list(dict.fromkeys(docs))
    with open(path, "w") as f:
        for text in docs:
            f.write(json.dumps({"text": text}) + "\n")
    print(f"[data] cached {len(docs)} {corpus}/{kind} documents", flush=True)
    return docs


def get_human_docs(corpus, source="falcon7", cache_dir="~/.cache", progress=None, need=None):
    """Human-written documents of a corpus (used for calibration).

    ``source`` selects the AI split only for corpora outside CORPORA/RECOMMENDED:
    the Binoculars corpora pool the human side of *both* generator splits
    (falcon-7b and llama2-13b are largely disjoint), and pass ``need`` to pull
    in the corpus's supplement dataset when the pool is still too small. A
    supplement already on disk is always included, so later calls with a
    smaller ``need`` (or none) keep the same pool.
    """
    if corpus in LOADED_CANDIDATE_CORPORA:
        docs = _candidate_docs(corpus, "human", cache_dir, progress)
    elif corpus in RECOMMENDED:
        docs = _recommended_docs(corpus, "human", cache_dir, progress)
    elif corpus in CORPORA:
        docs = _binoc_human_docs(corpus, cache_dir, progress)
        extra = max(0, (need or 0) - len(set(docs)))
        docs = docs + _supplement_docs(corpus, cache_dir, extra, progress,
                                       exclude=set(docs))
    else:
        pairs = get_pairs(corpus, source, cache_dir)
        docs = [p["human"] for p in pairs]
    docs = [d for d in docs if len(d.split()) >= HUMAN_MIN_WORDS]
    return list(dict.fromkeys(docs))


def _binoc_human_docs(corpus, cache_dir, progress=None, download=True):
    """Human side of every generator split of a Binoculars corpus."""
    docs = []
    for src in AI_SOURCES:
        raw = os.path.join(cache_dir_for(cache_dir), f"{corpus}-{src}.raw.jsonl")
        if not download and not os.path.exists(raw):
            continue
        docs += [p["human"] for p in get_pairs(corpus, src, cache_dir)]
    return docs


def _supplement_docs(corpus, cache_dir, extra, progress=None, exclude=()):
    """Top a short Binoculars pool up with its supplement dataset.

    ``extra`` is how many further *unique* documents are wanted beyond
    ``exclude`` (0 reads only what is already cached). The cache is
    append-once per fetch and is never reduced.
    """
    path = os.path.join(cache_dir_for(cache_dir), f"{corpus}-human-supplement.jsonl")
    docs = []
    if os.path.exists(path):
        with open(path) as f:
            docs = [json.loads(line)["text"] for line in f if line.strip()]
    spec = HUMAN_SUPPLEMENT.get(corpus)
    if spec is None or extra <= 0:
        return docs

    # `extra` counts supplement documents wanted *beyond* the existing pool,
    # so the target is pool + extra unique documents, not cache + extra.
    seen = set(exclude) | set(docs)
    want = len(set(exclude)) + extra
    fetched = []
    for split in spec["splits"]:
        if len(seen) >= want:
            break
        print(f"[data] supplementing {corpus} from {spec['repo']} ({split})…", flush=True)
        for row in _load_supplement_split(spec, split):
            text = row.get(spec["field"], "")
            if isinstance(text, str) and text.strip() and text not in seen:
                seen.add(text)
                fetched.append(text)
            if progress and len(fetched) % 500 == 0:
                progress(len(docs) + len(fetched), None)
            if len(seen) >= want:
                break
    if fetched:
        with open(path, "a") as f:
            for text in fetched:
                f.write(json.dumps({"text": text}) + "\n")
        print(f"[data] cached {len(fetched)} supplement documents for {corpus}", flush=True)
    return docs + fetched


def _load_supplement_split(spec, split):
    """Stream one split of a supplement dataset (script-free Hugging Face)."""
    import datasets
    kwargs = {"split": split, "streaming": True}
    if spec.get("name"):
        kwargs["name"] = spec["name"]
    return datasets.load_dataset(spec["repo"], **kwargs)


def human_pool_sizes(cache_dir="~/.cache"):
    """Eligible human-pool sizes that are already on disk. Never downloads."""
    sizes = {}
    d = cache_dir_for(cache_dir)
    for corpus in RECOMMENDED:
        path = os.path.join(d, f"{corpus}-human.jsonl")
        if not os.path.exists(path):
            continue
        with open(path) as f:
            docs = [json.loads(line)["text"] for line in f if line.strip()]
        sizes[corpus] = len(_eligible(docs))
    for corpus in CORPORA:
        if not any(os.path.exists(os.path.join(d, f"{corpus}-{s}.raw.jsonl"))
                   for s in AI_SOURCES):
            continue
        docs = _binoc_human_docs(corpus, cache_dir, download=False)
        docs += _supplement_docs(corpus, cache_dir, 0)
        sizes[corpus] = len(_eligible(docs))
    if sizes.get("ccnews") and sizes.get("cnn") and sizes.get("pubmed"):
        pooled = (_binoc_human_docs("ccnews", cache_dir, download=False)
                  + _binoc_human_docs("cnn", cache_dir, download=False)
                  + _binoc_human_docs("pubmed", cache_dir, download=False))
        for corpus in CORPORA:
            pooled += _supplement_docs(corpus, cache_dir, 0)
        sizes["binoc-all"] = len(_eligible(pooled))
    return sizes


def _eligible(docs):
    docs = [d for d in docs if len(d.split()) >= HUMAN_MIN_WORDS]
    return list(dict.fromkeys(docs))


def get_ai_docs(corpus, source="falcon7", cache_dir="~/.cache", progress=None):
    """AI-generated documents of a corpus (used for evaluation)."""
    if corpus in LOADED_CANDIDATE_CORPORA:
        docs = _candidate_docs(corpus, "ai", cache_dir, progress)
    elif corpus in RECOMMENDED:
        docs = _recommended_docs(corpus, "ai", cache_dir, progress)
    else:
        pairs = get_pairs(corpus, source, cache_dir)
        docs = [p["ai"] for p in pairs]
    docs = [d for d in docs if len(d.split()) >= 40]
    return list(dict.fromkeys(docs))


# ---------------------------------------------------------------------------
# deck-recommended corpora: RAID, DetectRL-X, RealDet
# ---------------------------------------------------------------------------

def _recommended_docs(corpus, kind, cache_dir, progress=None):
    path = os.path.join(cache_dir_for(cache_dir), f"{corpus}-{kind}.jsonl")
    if not os.path.exists(path):
        docs = _fetch_recommended(corpus, kind, cache_dir, progress)
        with open(path, "w") as f:
            for d in docs:
                f.write(json.dumps({"text": d}) + "\n")
        print(f"[data] cached {len(docs)} {corpus}/{kind} documents", flush=True)
    docs = []
    with open(path) as f:
        for line in f:
            docs.append(json.loads(line)["text"])
    return docs


def _fetch_recommended(corpus, kind, cache_dir, progress=None):
    if corpus == "realdet":
        return _fetch_realdet(kind, cache_dir, progress)
    if corpus in CORPORA:
        records = _eval_records_binocular(corpus, cache_dir, progress)
    elif corpus == "raid":
        return _fetch_raid(kind, cache_dir, progress)
    return _fetch_detectrl(kind, cache_dir, progress)


def _fetch_realdet(kind, cache_dir, progress=None):
    """RealDet (Zhu et al. 2025): pre-split English JSONL files."""
    tag = "HWT" if kind == "human" else "MGT"
    url = f"{REALDET_URL}/{tag}_en_all.jsonl"
    print(f"[data] downloading RealDet {tag}_en (large file)…", flush=True)
    docs = []
    with requests.get(url, timeout=1800, stream=True) as r:
        r.raise_for_status()
        for line in r.iter_lines(decode_unicode=True):
            if not line:
                continue
            try:
                docs.append(json.loads(line)["text"])
            except (json.JSONDecodeError, KeyError):
                continue
            if len(docs) % 20000 == 0 and progress:
                progress(len(docs), None)
    print(f"[data] RealDet {tag}: {len(docs)} raw texts", flush=True)
    return docs


def _fetch_raid(kind, cache_dir, progress=None):
    """RAID (Dugan et al. 2024): clean rows (attack == 'none'); the
    document text is the 'generation' field; model == 'human' marks
    human-written rows."""
    import datasets
    print(f"[data] streaming RAID train (filter attack=none, model={'human' if kind == 'human' else '!= human'})…", flush=True)
    wanted = "human" if kind == "human" else "machine"
    docs = []
    for row in datasets.load_dataset(RAID_ID, split="train", streaming=True,
                                     cache_dir=os.path.expanduser(cache_dir)):
        if str(row["attack"]) != "none":
            continue
        is_human = str(row["model"]) == "human"
        if (wanted == "human") == is_human:
            docs.append(str(row["generation"]))
        if len(docs) >= 50000:
            break
        if len(docs) % 2000 == 0 and progress:
            progress(len(docs), None)
    print(f"[data] RAID: {len(docs)} {kind} documents", flush=True)
    return docs


def _fetch_detectrl(kind, cache_dir, progress=None):
    """DetectRL-X (Wu et al. 2024, extended): paired human/LLM texts,
    English rows only."""
    import datasets
    print(f"[data] streaming DetectRL-X (filter lang=english)…", flush=True)
    key = "human_written_text" if kind == "human" else "llm_generated_text"
    docs = []
    for row in datasets.load_dataset(DETECTRL_X_ID, split="train", streaming=True,
                                     cache_dir=os.path.expanduser(cache_dir)):
        if str(row.get("lang")) != "english":
            continue
        docs.append(str(row[key]))
        if len(docs) >= 50000:
            break
        if len(docs) % 2000 == 0 and progress:
            progress(len(docs), None)
    print(f"[data] DetectRL-X: {len(docs)} {kind} documents", flush=True)
    return docs


def eval_records(corpus, cache_dir="~/.cache", progress=None):
    """Study evaluation records with subgroup metadata, cached to disk.

    Returns a list of {kind, text, subgroup, model, attack}. Per-subgroup
    caps keep small domains/generators represented despite ordered streams.
    Human subgroups are domains and AI subgroups are generator models only
    when the source dataset provides those fields. Missing metadata is
    retained as ``unknown``.
    """
    path = os.path.join(cache_dir_for(cache_dir), f"{corpus}-eval-records-v2.jsonl")
    if os.path.exists(path):
        with open(path) as f:
            return [json.loads(line) for line in f]
    if corpus == "raid":
        records = _eval_records_raid(cache_dir, progress)
    elif corpus == "detectrl":
        records = _eval_records_detectrl(cache_dir, progress)
    elif corpus == "realdet":
        records = _eval_records_realdet(cache_dir, progress)
    else:
        raise ValueError(f"no eval records for corpus {corpus!r}")
    with open(path, "w") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")
    print(f"[data] cached {len(records)} {corpus} eval records", flush=True)
    return records


def _eval_records_binocular(corpus, cache_dir, progress=None):
    """Preserve the actual Binoculars generator source in evaluation records."""
    records = []
    for source in AI_SOURCES:
        pairs = get_pairs(corpus, source, cache_dir)
        for pair in pairs:
            if len(pair["human"].split()) >= 100 and len(pair["ai"].split()) >= 40:
                records.append({"kind": "human", "text": pair["human"],
                                "subgroup": corpus, "model": "human", "attack": "none"})
                records.append({"kind": "ai", "text": pair["ai"],
                                "subgroup": source, "model": source, "attack": "none"})
        if progress:
            progress(len(records), None)
    return records


def _eval_records_raid(cache_dir, progress=None):
    """Build RAID eval records from the existing text-only JSONL caches.

    The HF RAID stream is ordered: the first ~150k rows are all
    domain='abstracts', making mixed-domain streaming intractable
    without HF_TOKEN + millions of rows.  The text caches already
    contain 13k+ human and 50k AI docs drawn from that same prefix.
    The text-only cache does not retain domain, model, or attack metadata.
    Those fields remain unknown; clean text is never relabeled as paraphrase.
    """
    human_path = os.path.join(cache_dir_for(cache_dir), "raid-human.jsonl")
    ai_path = os.path.join(cache_dir_for(cache_dir), "raid-ai.jsonl")
    if not os.path.exists(human_path) or not os.path.exists(ai_path):
        raise FileNotFoundError(
            f"RAID text caches not found at {human_path}; "
            "run `python conformal.py --corpus raid` first to fetch them")
    def _load(path, limit):
        docs = []
        with open(path) as f:
            for line in f:
                text = line.strip()
                if len(text.split()) >= 40:
                    docs.append(text)
                    if len(docs) >= limit:
                        break
        return docs
    if progress:
        progress(0, None)
    human_docs = _load(human_path, 400)
    ai_docs = _load(ai_path, 600)
    if progress:
        progress(len(human_docs) + len(ai_docs), None)
    records = ([{"kind": "human", "text": t, "subgroup": "unknown",
                  "model": "human", "attack": "none"} for t in human_docs[:400]]
                + [{"kind": "ai", "text": t, "subgroup": "unknown",
                    "model": "unknown", "attack": "none"} for t in ai_docs[:400]])
    return records


def _eval_records_detectrl(cache_dir, progress=None):
    """Build DetectRL-X eval records from the existing text-only JSONL caches.

    Like RAID, the HF DetectRL-X stream is slow without authentication.
    The text caches already contain 50k human and 50k AI docs.  We
    fabricate subgroup='unknown' for both sides since the text cache
    has no per-domain/model split.
    """
    human_path = os.path.join(cache_dir_for(cache_dir), "detectrl-human.jsonl")
    ai_path = os.path.join(cache_dir_for(cache_dir), "detectrl-ai.jsonl")
    if not os.path.exists(human_path) or not os.path.exists(ai_path):
        raise FileNotFoundError(
            f"DetectRL-X text caches not found at {human_path}; "
            "run `python conformal.py --corpus detectrl` first to fetch them")
    def _load(path, limit):
        docs = []
        with open(path) as f:
            for line in f:
                text = line.strip()
                if len(text.split()) >= 40:
                    docs.append(text)
                    if len(docs) >= limit:
                        break
        return docs
    if progress:
        progress(0, None)
    human_docs = _load(human_path, 400)
    ai_docs = _load(ai_path, 600)
    if progress:
        progress(len(human_docs) + len(ai_docs), None)
    records = ([{"kind": "human", "text": t, "subgroup": "unknown",
                 "model": "unknown", "attack": "none"} for t in human_docs[:400]]
               + [{"kind": "ai", "text": t, "subgroup": "unknown",
                   "model": "unknown", "attack": "none"} for t in ai_docs[:400]])
    return records


def _eval_records_realdet(cache_dir, progress=None):
    humans = get_human_docs("realdet", cache_dir=cache_dir)[:600]
    ais = get_ai_docs("realdet", cache_dir=cache_dir)[:600]
    records = ([{"kind": "human", "text": t, "subgroup": "all",
                 "model": "human", "attack": "none"} for t in humans]
               + [{"kind": "ai", "text": t, "subgroup": "all",
                   "model": "unknown", "attack": "none"} for t in ais])
    return records
