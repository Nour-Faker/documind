from fastapi.testclient import TestClient

from app.main import app
from app.services import upload_progress


def test_upload_progress_status_endpoint_returns_job(monkeypatch):
    upload_progress.clear_progress("job-123")
    upload_progress.set_progress("job-123", stage="extracting", message="Extracting...", status="running")
    with TestClient(app) as client:
        resp = client.get("/api/v1/upload/progress/job-123")
        assert resp.status_code == 200
        data = resp.json()
        assert data["job_id"] == "job-123"
        assert data["stage"] == "extracting"
        assert data["status"] == "running"
        assert "updated_at" in data

        missing = client.get("/api/v1/upload/progress/nope")
        assert missing.status_code == 404


def test_upload_progress_stream_emits_done_event(monkeypatch):
    upload_progress.clear_progress("job-stream")
    upload_progress.set_progress("job-stream", stage="done", message="Indexed.", status="done", doc_id="d1")
    with TestClient(app) as client:
        with client.stream("GET", "/api/v1/upload/progress/job-stream/stream") as resp:
            assert resp.status_code == 200
            body = "".join(resp.iter_text())
    assert "data:" in body
    assert '"stage": "done"' in body
    assert '"doc_id": "d1"' in body
