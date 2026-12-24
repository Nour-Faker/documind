import json
import os
import time

from fastapi.testclient import TestClient

from app.main import app
from app.services import job_store, upload_progress
import app.routers.upload as upload
from app.services import file_store


def test_job_store_persists_across_reopen(tmp_path, monkeypatch):
    db = tmp_path / "jobs.db"
    monkeypatch.setattr(job_store, "DB_PATH", str(db))
    job_store.init_db()
    job_store.save_progress("persist-1", {"stage": "extracting", "message": "Extracting", "status": "running"})

    # Simulate a new process reading the same SQLite file.
    assert job_store.get_job("persist-1")["stage"] == "extracting"
    job_store.save_progress("persist-1", {"stage": "done", "message": "Indexed", "status": "done", "doc_id": "d1"})
    job = job_store.get_job("persist-1")
    assert job["status"] == "done"
    assert job["doc_id"] == "d1"
    assert job["revision"] == 2
    assert len(job_store.list_jobs()) == 1


def test_running_job_from_other_process_is_marked_error(tmp_path, monkeypatch):
    db = tmp_path / "jobs.db"
    monkeypatch.setattr(job_store, "DB_PATH", str(db))
    job_store.init_db()
    job_store.save_progress("orphan-1", {"stage": "extracting", "message": "Working", "status": "running"})
    # Rewrite pid to a dead process to simulate a server restart.
    import sqlite3
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE upload_jobs SET pid = ? WHERE job_id = ?", (os.getpid() + 99999, "orphan-1"))
    job = job_store.get_job("orphan-1")
    assert job["status"] == "error"
    assert "restarted" in job["message"].lower()


def test_sse_stream_revision_and_last_event_id():
    upload_progress.clear_progress("rev-job")
    upload_progress.set_progress("rev-job", stage="done", message="Indexed", status="done", doc_id="d9")
    with TestClient(app) as client:
        with client.stream("GET", "/api/v1/upload/progress/rev-job/stream") as resp:
            assert resp.status_code == 200
            body = "".join(resp.iter_text())
        assert "id: 1\n" in body
        assert '"doc_id": "d9"' in body

        # Reconnect with Last-Event-ID equal to current revision: no replay of old events.
        with client.stream(
            "GET", "/api/v1/upload/progress/rev-job/stream", headers={"Last-Event-ID": "1"}
        ) as resp:
            replay = "".join(resp.iter_text())
        assert "data:" not in replay


def test_background_upload_returns_202_and_reaches_done(tmp_path, monkeypatch):
    monkeypatch.setattr(file_store, "UPLOADS_DIR", tmp_path)
    monkeypatch.setattr(file_store, "MAX_UPLOAD_MB", 25)
    monkeypatch.setattr(upload, "extract_text_from_bytes", lambda content, filename="x.pdf": ("[[PAGE 1]]\nHello world", 1, False))
    monkeypatch.setattr(upload, "chunk_text", lambda text, **kwargs: [{"text": "Hello world", "chunk_index": 0, "page_number": 1}])
    stored = {}

    def fake_store(doc_id, chunks, source_filename="", **kwargs):
        stored[doc_id] = {"chunks": list(chunks), "source_filename": source_filename, "meta": kwargs}
        return len(chunks)

    monkeypatch.setattr(upload, "store_chunks", fake_store)
    monkeypatch.setattr(upload, "delete_collection", lambda doc_id: stored.pop(doc_id, None) is not None)

    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/upload?background=true",
            files={"file": ("guide.pdf", b"%PDF-1.4 fake", "application/pdf")},
        )
        assert resp.status_code == 202
        job = resp.json()
        assert job["job_id"]
        assert job["stream_url"].endswith(f"/api/v1/upload/progress/{job['job_id']}/stream")

        deadline = time.time() + 5
        final = None
        while time.time() < deadline:
            state = client.get(f"/api/v1/upload/progress/{job['job_id']}")
            assert state.status_code == 200
            final = state.json()
            if final["status"] in {"done", "error"}:
                break
            time.sleep(0.05)
        assert final is not None and final["status"] == "done", final
        assert final["doc_id"] in stored
        assert final["chunks_stored"] == 1

        jobs = client.get("/api/v1/upload/jobs").json()["jobs"]
        assert any(j["job_id"] == job["job_id"] for j in jobs)


def test_background_upload_invalid_type_still_returns_400():
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/upload?background=true",
            files={"file": ("bad.exe", b"nope", "application/octet-stream")},
        )
        assert resp.status_code == 400
