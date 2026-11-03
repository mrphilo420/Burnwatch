"""Durable job state for the single-worker Burnwatch service.

The in-memory dict remains the hot path; SQLite is the durable journal used
for immediate polling, restart/orphan recovery, and pruning. Document text is
never written to SQLite.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from contextlib import closing
from typing import Any


TERMINAL = ("done", "error", "cancelled", "timed_out")


class JobStore:
    def __init__(self, path: str = "burnwatch_jobs.sqlite3", memory: dict | None = None):
        self.path = path
        self.memory = memory if memory is not None else {}
        self._lock = threading.Lock()
        directory = os.path.dirname(os.path.abspath(path))
        if directory:
            os.makedirs(directory, exist_ok=True)
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    status TEXT NOT NULL,
                    detail TEXT,
                    created REAL,
                    updated REAL,
                    alpha REAL,
                    construction TEXT,
                    config_json TEXT,
                    result_json TEXT,
                    error TEXT,
                    payload_path TEXT,
                    user_id TEXT
                )
                """
            )
            for column in ("payload_path", "user_id"):
                try:
                    conn.execute(f"ALTER TABLE jobs ADD COLUMN {column} TEXT")
                except sqlite3.OperationalError:
                    pass

    def register(self, job: dict) -> dict:
        """Persist a job before it is enqueued; it is immediately pollable."""
        now = time.time()
        job.setdefault("created", now)
        job["updated"] = now
        with self._lock:
            self.memory[job["id"]] = job
            with closing(self._connect()) as conn, conn:
                conn.execute(
                    "INSERT OR REPLACE INTO jobs "
                    "(id, kind, status, detail, created, updated, alpha, construction, config_json, result_json, error, payload_path, user_id) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        job["id"], job.get("kind"), job.get("status", "queued"),
                        job.get("detail"), job.get("created"), now,
                        job.get("alpha"), job.get("construction"),
                        json.dumps(job.get("config") or {}, sort_keys=True),
                        None, job.get("error"), job.get("payload_path"),
                        job.get("user_id"),
                    ),
                )
        return job

    def update(self, job: dict) -> dict:
        job["updated"] = time.time()
        result = job.get("result")
        # Persist a text-free result copy.
        result_copy = None
        if isinstance(result, dict):
            result_copy = {k: v for k, v in result.items() if k != "text"}
        with self._lock:
            self.memory[job["id"]] = job
            with closing(self._connect()) as conn, conn:
                conn.execute(
                    "UPDATE jobs SET status=?, detail=?, updated=?, result_json=?, error=?, payload_path=? WHERE id=?",
                    (job.get("status"), job.get("detail"), job["updated"],
                     json.dumps(result_copy, sort_keys=True, default=str) if result_copy else None,
                     job.get("error"), job.get("payload_path"), job["id"]),
                )
        return job

    def get(self, job_id: str, user_id: str | None = None) -> dict | None:
        with closing(self._connect()) as conn, conn:
            row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        mem = self.memory.get(job_id)
        if row is not None:
            if user_id is not None and row["user_id"] not in (None, user_id):
                return None
            job = dict(row)
            if job.get("result_json"):
                try:
                    job["result"] = json.loads(job["result_json"])
                except ValueError:
                    pass
            job.pop("result_json", None)
            job.pop("config_json", None)
            # In-process progress updates live in memory; prefer them only when
            # they are newer than the durable row.
            if mem is not None and mem.get("updated", 0) >= row["updated"]:
                return mem
            return job
        if mem is not None:
            if user_id is not None and mem.get("user_id") not in (None, user_id):
                return None
            return mem
        return None

    def claim_next(self) -> dict | None:
        """Atomically claim the oldest queued job for a worker process."""
        now = time.time()
        with closing(self._connect()) as conn, conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1"
            ).fetchone()
            if row is None:
                return None
            cur = conn.execute(
                "UPDATE jobs SET status='running', updated=? WHERE id=? AND status='queued'",
                (now, row["id"]),
            )
            if cur.rowcount != 1:
                return None
            job = dict(row)
            job["status"] = "running"
            job["updated"] = now
        return job

    def finish(self, job_id: str, status: str, result=None, error=None) -> None:
        now = time.time()
        result_copy = {k: v for k, v in (result or {}).items() if k != "text"} if isinstance(result, dict) else None
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "UPDATE jobs SET status=?, updated=?, result_json=?, error=?, payload_path=NULL WHERE id=?",
                (status, now,
                 json.dumps(result_copy, sort_keys=True, default=str) if result_copy else None,
                 error, job_id),
            )

    def active(self) -> list[dict]:
        with closing(self._connect()) as conn, conn:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE status NOT IN ('done','error','cancelled','timed_out')"
            ).fetchall()
        return [dict(r) for r in rows]

    def fail_orphans(self) -> int:
        """Mark queued/running rows failed after a process restart."""
        now = time.time()
        with closing(self._connect()) as conn, conn:
            cur = conn.execute(
                "UPDATE jobs SET status='error', detail='interrupted by server restart', "
                "error='interrupted by server restart', updated=? "
                "WHERE status='running'",
                (now,),
            )
            return cur.rowcount

    def list_recent(self, limit: int = 20, user_id: str | None = None) -> list[dict]:
        limit = max(1, min(int(limit), 100))
        with closing(self._connect()) as conn, conn:
            if user_id is None:
                rows = conn.execute(
                    "SELECT id, kind, status, detail, created, updated, alpha, construction, result_json "
                    "FROM jobs ORDER BY created DESC LIMIT ?", (limit,)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT id, kind, status, detail, created, updated, alpha, construction, result_json "
                    "FROM jobs WHERE user_id IN (NULL, ?) ORDER BY created DESC LIMIT ?",
                    (user_id, limit)
                ).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            result = None
            if item.get("result_json"):
                try:
                    result = json.loads(item.pop("result_json"))
                except ValueError:
                    result = None
            item.pop("result_json", None)
            item["summary"] = _result_summary(result)
            out.append(item)
        return out

    def prune(self, keep: int = 20) -> None:
        with self._lock:
            terminal = [(j.get("updated", j.get("created", 0)), jid)
                        for jid, j in self.memory.items()
                        if j.get("status") in TERMINAL]
            terminal.sort()
            for _, jid in terminal[: max(0, len(terminal) - keep)]:
                self.memory.pop(jid, None)
            with closing(self._connect()) as conn, conn:
                conn.execute(
                    "DELETE FROM jobs WHERE id IN ("
                    "SELECT id FROM jobs WHERE status IN ('done','error','cancelled','timed_out') "
                    "ORDER BY updated ASC LIMIT ?)",
                    (max(0, len(terminal) - keep),),
                )


def _result_summary(result):
    if not isinstance(result, dict):
        return None
    summary = {
        "construction": result.get("construction"),
        "alpha": result.get("alpha"),
        "m": result.get("m"),
        "model": result.get("model"),
        "corpus": result.get("corpus"),
        "fingerprint": result.get("fingerprint"),
    }
    for key in ("A", "S", "B"):
        panel = result.get(key)
        if isinstance(panel, dict):
            summary[key] = {
                "alert": panel.get("alert"),
                "unprocessable": panel.get("unprocessable", False),
                "tokens_inspected": panel.get("tokens_inspected"),
            }
    return summary
