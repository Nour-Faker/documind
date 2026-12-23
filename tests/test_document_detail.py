from fastapi.testclient import TestClient

from app.main import app
import app.routers.upload as upload
import app.services.file_store as file_store
import app.services.retriever as retriever


class FakeCollection:
    def __init__(self, docs, metas):
        self._docs = docs
        self._metas = metas

    def count(self):
        return len(self._docs)

    def get(self, include=None):
        return {"documents": self._docs, "metadatas": self._metas}


def test_get_document_detail_returns_metadata_and_chunk_previews(tmp_path, monkeypatch):
    monkeypatch.setattr(file_store, "UPLOADS_DIR", tmp_path)
    file_store.save_upload("doc1", "guide.pdf", b"%PDF-1.4 fake")

    meta = {
        "doc_id": "doc1",
        "source": "guide.pdf",
        "file_type": "pdf",
        "pages": 2,
        "ocr_used": True,
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    docs = ["First chunk text that is long enough to truncate.", "Second chunk.", "Third chunk."]
    metas = [
        {**meta, "chunk_index": 0, "page_number": 1},
        {**meta, "chunk_index": 1, "page_number": 2},
        {**meta, "chunk_index": 2, "page_number": 2},
    ]
    monkeypatch.setattr(retriever, "get_collection", lambda doc_id: FakeCollection(docs, metas))

    detail = retriever.get_document_detail("doc1", preview_limit=2, preview_chars=20)
    assert detail["filename"] == "guide.pdf"
    assert detail["file_type"] == "pdf"
    assert detail["pages"] == 2
    assert detail["ocr_used"] is True
    assert detail["chunks_stored"] == 3
    assert detail["has_original_file"] is True
    assert detail["original_file_url"] == "/api/v1/documents/doc1/file"
    assert len(detail["chunk_previews"]) == 2
    assert detail["chunk_previews"][0]["text_preview"].endswith("...")
    assert detail["chunk_previews"][1]["page_number"] == 2


def test_get_document_detail_returns_none_for_missing_collection(monkeypatch):
    def raise_missing(doc_id):
        raise Exception("missing")

    monkeypatch.setattr(retriever, "get_collection", raise_missing)
    assert retriever.get_document_detail("missing") is None


def test_document_details_endpoint(monkeypatch):
    detail = {
        "doc_id": "doc1",
        "filename": "guide.pdf",
        "chunks_stored": 2,
        "created_at": "2026-01-01T00:00:00+00:00",
        "file_type": "pdf",
        "pages": 1,
        "ocr_used": False,
        "has_original_file": True,
        "original_file_url": "/api/v1/documents/doc1/file",
        "chunk_previews": [{"chunk_index": 0, "page_number": 1, "text_preview": "Hello"}],
    }
    monkeypatch.setattr(upload, "get_document_detail", lambda doc_id: detail)

    with TestClient(app) as client:
        resp = client.get("/api/v1/documents/doc1/details")
        assert resp.status_code == 200
        data = resp.json()
        assert data["original_file_url"] == "/api/v1/documents/doc1/file"
        assert data["chunk_previews"][0]["text_preview"] == "Hello"

        monkeypatch.setattr(upload, "get_document_detail", lambda doc_id: None)
        assert client.get("/api/v1/documents/missing/details").status_code == 404
