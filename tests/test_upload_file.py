from fastapi.testclient import TestClient

from app.main import app
import app.routers.upload as upload
from app.services import file_store


def test_upload_stores_and_serves_original_file(tmp_path, monkeypatch):
    monkeypatch.setattr(file_store, "UPLOADS_DIR", tmp_path)
    monkeypatch.setattr(file_store, "MAX_UPLOAD_MB", 25)

    monkeypatch.setattr(upload, "extract_text_from_bytes", lambda content, filename="x.pdf": ("[[PAGE 1]]\nHello world", 1, False))
    monkeypatch.setattr(upload, "chunk_text", lambda text: [{"text": "Hello world", "chunk_index": 0, "page_number": 1}])
    stored = {}

    def fake_store(doc_id, chunks, source_filename=""):
        stored[doc_id] = list(chunks)
        return len(chunks)

    monkeypatch.setattr(upload, "store_chunks", fake_store)
    monkeypatch.setattr(upload, "delete_collection", lambda doc_id: stored.pop(doc_id, None) is not None)

    with TestClient(app) as client:
        resp = client.post("/api/v1/upload", files={"file": ("guide.pdf", b"%PDF-1.4 fake", "application/pdf")})
        assert resp.status_code == 201
        doc_id = resp.json()["doc_id"]

        file_resp = client.get(f"/api/v1/documents/{doc_id}/file")
        assert file_resp.status_code == 200
        assert file_resp.headers["content-type"].startswith("application/pdf")
        assert b"%PDF-1.4 fake" in file_resp.content

        delete_resp = client.delete(f"/api/v1/documents/{doc_id}")
        assert delete_resp.status_code == 200
        assert client.get(f"/api/v1/documents/{doc_id}/file").status_code == 404


def test_upload_rejects_too_large_file(tmp_path, monkeypatch):
    monkeypatch.setattr(file_store, "UPLOADS_DIR", tmp_path)
    monkeypatch.setattr(file_store, "MAX_UPLOAD_MB", 0.000001)

    with TestClient(app) as client:
        resp = client.post("/api/v1/upload", files={"file": ("big.txt", b"hello world", "text/plain")})
    assert resp.status_code == 413
    assert "too large" in resp.json()["detail"].lower()
