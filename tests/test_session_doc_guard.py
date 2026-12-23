import pytest
from fastapi import HTTPException

import app.routers.ask as ask
from app.models import AskRequest
from app.services.chat_store import ChatStore


def _install_store(monkeypatch, tmp_path):
    store = ChatStore(db_path=str(tmp_path / "chat.db"))
    monkeypatch.setattr(ask, "chat_store", store)
    return store


def test_prepare_ask_rejects_session_from_another_document(tmp_path, monkeypatch):
    store = _install_store(monkeypatch, tmp_path)
    session = store.create_session(doc_id="doc1", title="Doc 1 chat")
    monkeypatch.setattr(ask, "_validate_document", lambda doc_id: None)

    with pytest.raises(HTTPException) as err:
        ask._prepare_ask(AskRequest(doc_id="doc2", question="What are the hours?", session_id=session.session_id))

    assert err.value.status_code == 400
    assert "does not belong" in err.value.detail


def test_prepare_ask_allows_matching_session(tmp_path, monkeypatch):
    store = _install_store(monkeypatch, tmp_path)
    session = store.create_session(doc_id="doc1", title="Doc 1 chat")
    monkeypatch.setattr(ask, "_validate_document", lambda doc_id: None)
    monkeypatch.setattr(ask, "retrieve_chunks", lambda **kwargs: [])

    prepared = ask._prepare_ask(AskRequest(doc_id="doc1", question="What are the hours?", session_id=session.session_id))
    assert prepared.history == []
