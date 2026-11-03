"""Transient job payloads for the separate worker process.

Payloads are written with owner-only permissions and deleted by the worker
after the job finishes. They are never stored in the audit record.
"""

from __future__ import annotations

import base64
import json
import os


DEFAULT_SPOOL = os.environ.get("BURNWATCH_SPOOL_DIR", "burnwatch_spool")


def _serialize(job: dict) -> dict:
    out = {k: v for k, v in job.items() if k not in ("result", "config")}
    if isinstance(out.get("file_bytes"), (bytes, bytearray)):
        out["file_bytes"] = base64.b64encode(bytes(out["file_bytes"])).decode("ascii")
    return out


def _deserialize(data: dict) -> dict:
    out = dict(data)
    if isinstance(out.get("file_bytes"), str):
        out["file_bytes"] = base64.b64decode(out["file_bytes"].encode("ascii"))
    return out


def write_payload(job_id: str, job: dict, root: str | None = None) -> str:
    root = root or DEFAULT_SPOOL
    os.makedirs(root, exist_ok=True)
    path = os.path.join(root, f"{job_id}.json")
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(_serialize(job), stream)
    os.replace(tmp, path)
    os.chmod(path, 0o600)
    return path


def read_payload(path: str) -> dict:
    with open(path, encoding="utf-8") as stream:
        return _deserialize(json.load(stream))


def delete_payload(path: str | None) -> None:
    if not path:
        return
    try:
        os.unlink(path)
    except OSError:
        pass
