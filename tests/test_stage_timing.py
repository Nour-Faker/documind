import json

from fastapi.testclient import TestClient

import app.routers.ask as ask
from app.main import app
from app.services.timing import StageTimer, format_timing


def test_stage_timer_records_stages_and_first_token():
    timer = StageTimer()
    with timer.stage("retrieve"):
        pass
    with timer.stage("generate"):
        timer.mark_first_token()
    data = timer.to_dict(include_first_token=True)
    assert [s["stage"] for s in data["stages"]] == ["retrieve", "generate"]
    assert all(s["ms"] >= 0 for s in data["stages"])
    assert data["first_token_ms"] is not None
    assert data["total_ms"] >= 0
    line = format_timing(data)
    assert "retrieve" in line and "generate" in line and "first token" in line and "total" in line
    assert format_timing(None) == ""


def _patch_pipeline(monkeypatch):
    monkeypatch.setattr(ask, "_validate_document", lambda doc_id: None)
    monkeypatch.setattr(
        ask,
        "retrieve_chunks",
        lambda **kwargs: [{"text": "Clinic open 9 AM", "metadata": {"chunk_index": 0, "page_number": 1, "source": "g.pdf"}}],
    )
    monkeypatch.setattr(
        ask,
        "rerank",
        lambda query, chunks, top_n: [{**chunks[0], "similarity": 0.8, "rerank_score": 2.1}],
    )
    monkeypatch.setattr(ask, "_generate_answer", lambda prompt: "Open at 9 AM (page 1, chunk 0).")


def test_ask_response_includes_additive_timing(monkeypatch):
    _patch_pipeline(monkeypatch)
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/ask",
            json={"doc_id": "doc-1", "question": "When does it open?"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["answer"] == "Open at 9 AM (page 1, chunk 0)."
    assert data["grounded"] is True
    stages = [s["stage"] for s in data["timing"]["stages"]]
    assert stages == ["validate", "retrieve", "rerank", "generate"]
    assert data["timing"]["total_ms"] >= 0


def test_ask_stream_meta_and_done_include_timing(monkeypatch):
    _patch_pipeline(monkeypatch)
    monkeypatch.setattr(ask, "_iter_answer_chunks", lambda prompt: iter(["Open at ", "9 AM."]))

    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/ask/stream",
            json={"doc_id": "doc-1", "question": "When does it open?"},
        )
    assert resp.status_code == 200
    events = {}
    for block in resp.text.strip().split("\n\n"):
        ev = block.splitlines()[0].replace("event: ", "").strip()
        payload = json.loads(block.splitlines()[1].replace("data: ", ""))
        events[ev] = payload

    assert "meta" in events and "timing" in events["meta"]
    final = events["done"]
    assert final["answer"] == "Open at 9 AM."
    assert final["grounded"] is True
    stages = [s["stage"] for s in final["timing"]["stages"]]
    assert stages == ["validate", "retrieve", "rerank", "generate"]
    assert final["timing"]["first_token_ms"] is not None
