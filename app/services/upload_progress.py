"""Compatibility facade for durable upload progress.

All job state lives in ``app.services.job_store`` (SQLite), so progress
survives reconnects and server restarts.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.services import job_store


def set_progress(job_id: str, *, stage: str, message: str, status: str = "running", **extra: Any) -> None:
    if not job_id:
        return
    payload: Dict[str, Any] = {
        "stage": stage,
        "message": message,
        "status": status,
    }
    payload.update(extra)
    job_store.save_progress(job_id, payload)


def get_progress(job_id: str) -> Optional[Dict[str, Any]]:
    return job_store.get_job(job_id)


def list_progress(limit: int = 25) -> List[Dict[str, Any]]:
    return job_store.list_jobs(limit)


def clear_progress(job_id: str) -> None:
    job_store.clear_job(job_id)
