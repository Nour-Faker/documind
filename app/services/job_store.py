"""Durable storage for upload progress/jobs (SQLite).

Keeps upload status across requests and server restarts. A job recorded as
``running`` by a different process is marked as failed on read, so clients
reconnecting after a restart get a clear error instead of waiting forever.
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from typing import Any, Dict, List, Optional

DB_PATH = os.getenv("JOBS_DB_PATH", "./upload_jobs.db")
_lock = threading.Lock()
_TTL_SECONDS = 60 * 60 * 24  # keep job history for a day


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    parent = os.path.dirname(os.path.abspath(DB_PATH))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with _lock, _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS upload_jobs (
                job_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                stage TEXT NOT NULL,
                message TEXT NOT NULL,
                payload TEXT NOT NULL,
                revision INTEGER NOT NULL DEFAULT 0,
                pid INTEGER,
                created_ts REAL NOT NULL,
                updated_ts REAL NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_upload_jobs_updated ON upload_jobs(updated_ts)")


def _ensure_db() -> None:
    init_db()


def cleanup_old_jobs() -> None:
    cutoff = time.time() - _TTL_SECONDS
    with _lock, _connect() as conn:
        conn.execute("DELETE FROM upload_jobs WHERE updated_ts < ?", (cutoff,))


def save_progress(job_id: str, payload: Dict[str, Any]) -> None:
    if not job_id:
        return
    _ensure_db()
    now = time.time()
    with _lock, _connect() as conn:
        row = conn.execute("SELECT revision, created_ts, payload FROM upload_jobs WHERE job_id = ?", (job_id,)).fetchone()
        revision = (int(row["revision"]) if row else 0) + 1
        created_ts = float(row["created_ts"]) if row else now
        merged = dict(json.loads(row["payload"])) if row else {}
        merged.update(payload)
        merged.pop("updated_at_ts", None)
        merged["job_id"] = job_id
        merged["revision"] = revision
        merged["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))
        status = str(merged.get("status", "running"))
        stage = str(merged.get("stage", "queued"))
        message = str(merged.get("message", ""))
        conn.execute(
            """
            INSERT INTO upload_jobs (job_id, status, stage, message, payload, revision, pid, created_ts, updated_ts)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                status=excluded.status,
                stage=excluded.stage,
                message=excluded.message,
                payload=excluded.payload,
                revision=excluded.revision,
                pid=excluded.pid,
                updated_ts=excluded.updated_ts
            """,
            (
                job_id,
                status,
                stage,
                message,
                json.dumps(merged, ensure_ascii=False),
                revision,
                os.getpid(),
                created_ts,
                now,
            ),
        )


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    _ensure_db()
    with _lock, _connect() as conn:
        row = conn.execute("SELECT * FROM upload_jobs WHERE job_id = ?", (job_id,)).fetchone()
        if not row:
            return None
        data = json.loads(row["payload"])
        # If a different process owns a seemingly running job, the worker died.
        if data.get("status") == "running" and row["pid"] not in (None, os.getpid()):
            data["status"] = "error"
            data["stage"] = "error"
            data["message"] = "Server restarted while this upload was running. Please upload the file again."
            data["revision"] = int(row["revision"]) + 1
            data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time()))
            conn.execute(
                "UPDATE upload_jobs SET status='error', stage='error', message=?, payload=?, revision=?, updated_ts=? WHERE job_id=?",
                (
                    data["message"],
                    json.dumps(data, ensure_ascii=False),
                    data["revision"],
                    time.time(),
                    job_id,
                ),
            )
        return data


def list_jobs(limit: int = 25) -> List[Dict[str, Any]]:
    _ensure_db()
    with _lock, _connect() as conn:
        rows = conn.execute(
            "SELECT job_id FROM upload_jobs ORDER BY updated_ts DESC LIMIT ?", (max(1, min(limit, 100)),)
        ).fetchall()
    out = []
    for r in rows:
        job = get_job(r["job_id"])
        if job:
            out.append(job)
    return out


def clear_job(job_id: str) -> None:
    _ensure_db()
    with _lock, _connect() as conn:
        conn.execute("DELETE FROM upload_jobs WHERE job_id = ?", (job_id,))
