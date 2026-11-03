"""Standalone job worker for the multi-process deployment.

Run the web tier with ``BURNWATCH_NO_WORKER=1`` and one worker process:

    python -m burnwatch.worker

Jobs are claimed from SQLite and payloads are read from the transient spool.
The worker never serves HTTP and the web process never loads model weights.
"""

from __future__ import annotations

import argparse
import os
import time
import traceback

import app as web
import conformal as C
from burnwatch import payloads
from burnwatch.jobs import JobStore


def _apply_config(job: dict) -> None:
    cfg = job.get("config") or {}
    web.CFG.update(web.DEFAULT_APP_CONFIG)
    web.CFG["base_model"] = cfg.get("model", web.DEFAULT_APP_CONFIG["base_model"])
    web.CFG["corpus"] = cfg.get("corpus", web.DEFAULT_APP_CONFIG["corpus"])
    web.CFG["binoculars"] = bool(cfg.get("binoculars", False))
    web.CFG["fastdetect"] = bool(cfg.get("fastdetect", False))
    C.BASE_MODEL = web.CFG["base_model"]
    C.CORPUS = web.CFG["corpus"]
    C.USE_BINOCULARS = web.effective_binoculars(C.BASE_MODEL, web.CFG["binoculars"])
    C.USE_FASTDETECT = web.effective_fastdetect(C.BASE_MODEL, web.CFG["fastdetect"])


def run_one(store: JobStore) -> bool:
    job = store.claim_next()
    if job is None:
        return False
    payload_path = job.get("payload_path")
    try:
        payload = payloads.read_payload(payload_path) if payload_path else {}
        merged = dict(payload)
        merged.update({k: v for k, v in job.items() if k != "payload_path"})
        job = merged
        _apply_config(job)
        kind = job.get("kind")
        if kind == "screen":
            web.run_screen(job)
        elif kind == "file":
            web.run_file_screen(job)
        elif kind == "benchmark":
            web.run_benchmark(job)
        elif kind == "model":
            web.run_model_switch(job)
        else:
            raise ValueError(f"unknown job kind {kind!r}")
        store.finish(job["id"], "done", result=job.get("result"))
        web._audit_safely(job, status="done")
        print(f"[worker:{job['id']}] {kind} done", flush=True)
    except Exception as exc:
        store.finish(job["id"], "error", error=str(exc))
        try:
            web._audit_safely(job, status="error", error=exc)
        finally:
            print(f"[worker:{job['id']}] FAILED\n{traceback.format_exc()}", flush=True)
    finally:
        payloads.delete_payload(payload_path)
        store.prune(20)
    return True


def main(argv=None):
    parser = argparse.ArgumentParser(description="Burnwatch standalone job worker")
    parser.add_argument("--db", default=os.environ.get("BURNWATCH_JOBS_DB", "burnwatch_jobs.sqlite3"))
    parser.add_argument("--spool", default=payloads.DEFAULT_SPOOL)
    parser.add_argument("--audit-log", default=os.environ.get("BURNWATCH_AUDIT_LOG", "audit_log.jsonl"))
    parser.add_argument("--m", type=int, default=4000)
    parser.add_argument("--n-dev", type=int, default=50)
    parser.add_argument("--device", default="auto", choices=["auto", "cuda", "mps", "cpu"])
    parser.add_argument("--cache-dir", default=os.path.expanduser("~/.cache"))
    parser.add_argument("--once", action="store_true", help="process at most one job and exit")
    args = parser.parse_args(argv)

    web.DEFAULT_APP_CONFIG.update({"m": args.m, "n_dev": args.n_dev,
                                   "device": args.device,
                                   "cache_dir": args.cache_dir,
                                   "audit_log": args.audit_log})
    web.CFG.update(web.DEFAULT_APP_CONFIG)
    C.DEVICE = C.get_device(args.device)
    C.CACHE_DIR = args.cache_dir
    store = JobStore(args.db, memory=web.jobs)
    store.fail_orphans()
    payloads.DEFAULT_SPOOL = args.spool
    print(f"[worker] polling {args.db}", flush=True)
    while True:
        if run_one(store):
            if args.once:
                return
            continue
        if args.once:
            return
        time.sleep(1.0)


if __name__ == "__main__":
    main()
