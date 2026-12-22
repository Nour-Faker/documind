from pathlib import Path

import pytest

from app.services import file_store


def test_save_find_and_delete_upload(tmp_path, monkeypatch):
    monkeypatch.setattr(file_store, "UPLOADS_DIR", tmp_path)
    monkeypatch.setattr(file_store, "MAX_UPLOAD_MB", 1)

    path = file_store.save_upload("doc-123", "report.PDF", b"%PDF-1.4 fake")

    assert path.exists()
    assert path.name == "doc-123.pdf"
    found = file_store.find_upload("doc-123")
    assert found == path
    assert file_store.content_type_for(path) == "application/pdf"

    assert file_store.delete_upload("doc-123") is True
    assert file_store.find_upload("doc-123") is None


def test_save_upload_rejects_large_file(tmp_path, monkeypatch):
    monkeypatch.setattr(file_store, "UPLOADS_DIR", tmp_path)
    monkeypatch.setattr(file_store, "MAX_UPLOAD_MB", 0.000001)  # ~1 byte

    with pytest.raises(ValueError) as err:
        file_store.save_upload("doc-1", "a.txt", b"hello")
    assert "too large" in str(err.value).lower()


def test_save_upload_rejects_bad_extension(tmp_path, monkeypatch):
    monkeypatch.setattr(file_store, "UPLOADS_DIR", tmp_path)

    with pytest.raises(ValueError):
        file_store.save_upload("doc-1", "malware.exe", b"boom")
