from __future__ import annotations

import threading
import time
from typing import Any, Dict, Optional

_lock = threading.Lock()
_jobs: Dict[str, Dict[str, Any]] = {}
_TTL_SECONDS = 60 * 30


def _now() -> float:
    return time.time()


def _cleanup_locked() -> None:
    cutoff = _now() - _TTL_SECONDS
    stale = [jid for jid, job in _jobs.items() if float(job.get("updated_at_ts", 0)) < cutoff]
    for jid in stale:
        _jobs.pop(jid, None)


def set_progress(job_id: str, *, stage: str, message: str, status: str = "running", **extra: Any) -> None:
    if not job_id:
        return
    now = _now()
    with _lock:
        _cleanup_locked()
        current = _jobs.get(job_id, {})
        current.update({
            "job_id": job_id,
            "stage": stage,
            "message": message,
            "status": status,
            "updated_at_ts": now,
        })
        current.update(extra)
        _jobs[job_id] = current


def get_progress(job_id: str) -> Optional[Dict[str, Any]]:
    with _lock:
        _cleanup_locked()
        job = _jobs.get(job_id)
        if not job:
            return None
        out = dict(job)
        out["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(out.pop("updated_at_ts", _now())))
        return out


def clear_progress(job_id: str) -> None:
    with _lock:
        _jobs.pop(job_id, None)
