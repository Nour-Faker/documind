from pathlib import Path

from fastapi.testclient import TestClient

import app.routers.upload as upload
from app.main import app
from app.services import chunker, file_store
from eval import compare_chunking


SAMPLE = """[[PAGE 1]]
Clinic Hours:
Monday to Friday: 8:00 AM to 6:00 PM.
Saturday: 9:00 AM to 1:00 PM.
Sunday: Closed.

Location:
12 River Road, Tunis.
Phone: +216 71 000 000.

[[PAGE 2]]
# Fees
A standard visit costs 20 TND. Patients who cannot pay should tell the front desk; a fee waiver is available.
"""


def test_recursive_chunking_is_unchanged_default():
    chunks = chunker.chunk_text(SAMPLE)
    assert chunks
    assert all(set(c) == {"text", "page_number", "chunk_index"} for c in chunks)
    assert [c["chunk_index"] for c in chunks] == list(range(len(chunks)))
    assert {c["page_number"] for c in chunks} == {1, 2}


def test_heading_chunking_keeps_page_numbers_and_heading_context():
    chunks = chunker.chunk_text(SAMPLE, strategy="headings")
    assert chunks
    assert [c["chunk_index"] for c in chunks] == list(range(len(chunks)))
    assert {c["page_number"] for c in chunks} == {1, 2}
    assert any(c.get("heading") == "Clinic Hours" and "8:00 AM" in c["text"] for c in chunks)
    assert any(c.get("heading") == "Fees" and "20 TND" in c["text"] for c in chunks)
    assert all(len(c["text"]) <= 520 for c in chunks)


def test_heading_chunking_accepts_plain_text_without_headings():
    text = "This is a plain paragraph without any heading markers at all. " * 8
    recursive = chunker.chunk_text(text)
    headings = chunker.chunk_text(text, strategy="headings")
    assert headings and recursive
    assert all(c.get("heading") is None for c in headings)


def test_unknown_chunk_strategy_raises():
    import pytest
    with pytest.raises(ValueError):
        chunker.chunk_text(SAMPLE, strategy="magic")


def test_upload_chunk_strategy_is_persisted_and_validated(tmp_path, monkeypatch):
    monkeypatch.setattr(file_store, "UPLOADS_DIR", tmp_path)
    monkeypatch.setattr(file_store, "MAX_UPLOAD_MB", 25)
    stored_meta = {}

    def fake_store(doc_id, chunks, source_filename="", **kwargs):
        stored_meta.update(kwargs)
        return len(chunks)

    monkeypatch.setattr(upload, "extract_text_from_bytes", lambda content, filename="x.pdf": (SAMPLE, 2, False))
    monkeypatch.setattr(upload, "store_chunks", fake_store)

    with TestClient(app) as client:
        bad = client.post(
            "/api/v1/upload?chunk_strategy=invalid",
            files={"file": ("guide.txt", b"hello world", "text/plain")},
        )
        assert bad.status_code == 400

        ok = client.post(
            "/api/v1/upload?chunk_strategy=headings",
            files={"file": ("guide.txt", SAMPLE.encode("utf-8"), "text/plain")},
        )
        assert ok.status_code == 201
        assert stored_meta["chunk_strategy"] == "headings"


def test_compare_chunking_computes_delta(monkeypatch, tmp_path):
    gold = tmp_path / "gold.json"
    gold.write_text(
        '[{"id":"q1","question":"What are the hours?","expected_grounded":true,'
        '"expected_pages":[1],"expected_answer_keywords":["8:00"]}]',
        encoding="utf-8",
    )
    counter = {"n": 0}

    def fake_upload(url, pdf_path, chunk_strategy=None):
        counter["n"] += 1
        return {"doc_id": f"doc-{counter['n']}", "chunks_stored": 5 if chunk_strategy == "headings" else 4}

    def fake_eval(base_url, doc_id, case, mode):
        return {
            "id": case["id"],
            "expected_pages": case["expected_pages"],
            "pages": [1] if doc_id == "doc-2" else [2],
            "top_k": 5,
            "grounded_ok": True,
            "keyword_ok": True,
            "passed": doc_id == "doc-2",
        }

    monkeypatch.setattr(compare_chunking, "_upload_pdf", fake_upload)
    monkeypatch.setattr(compare_chunking, "evaluate_case", fake_eval)

    report = compare_chunking.compare_chunking("http://fake", Path("demo/sample-clinic-guide.pdf"), gold)
    assert report["runs"]["recursive"]["metrics"]["retrieval_hit_at_k_pct"] == 0.0
    assert report["runs"]["headings"]["metrics"]["retrieval_hit_at_k_pct"] == 100.0
    assert report["delta_headings_minus_recursive"]["retrieval_hit_at_k_pct"] == 100.0
    assert report["delta_headings_minus_recursive"]["overall_pass_rate"] == 100.0
