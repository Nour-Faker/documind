import pytest
from fastapi import HTTPException

import app.routers.sessions as sessions
from app.models import RenameSessionRequest
from app.services.chat_store import ChatStore


def _store(tmp_path):
    return ChatStore(db_path=str(tmp_path / "chat.db"))


def test_rename_session_endpoint(tmp_path, monkeypatch):
    store = _store(tmp_path)
    session = store.create_session(doc_id="doc1", title="Old title")
    monkeypatch.setattr(sessions, "chat_store", store)

    result = sessions.rename_session(
        session.session_id,
        RenameSessionRequest(title="Policy Q&A"),
    )

    assert result.title == "Policy Q&A"
    assert store.get_session(session.session_id).title == "Policy Q&A"


def test_clear_session_messages_endpoint_keeps_session(tmp_path, monkeypatch):
    store = _store(tmp_path)
    session = store.create_session(doc_id="doc1", title="Clinic hours")
    store.append_message(session.session_id, "user", "What are the hours?")
    store.append_message(session.session_id, "assistant", "9-5", grounded=True)
    monkeypatch.setattr(sessions, "chat_store", store)

    result = sessions.clear_session_messages(session.session_id)

    assert result.session_id == session.session_id
    assert result.title == "Clinic hours"
    assert result.messages == []
    assert store.get_session(session.session_id).messages == []


def test_session_endpoints_return_404_for_missing_session(tmp_path, monkeypatch):
    store = _store(tmp_path)
    monkeypatch.setattr(sessions, "chat_store", store)

    with pytest.raises(HTTPException) as rename_error:
        sessions.rename_session("missing", RenameSessionRequest(title="New"))
    assert rename_error.value.status_code == 404

    with pytest.raises(HTTPException) as clear_error:
        sessions.clear_session_messages("missing")
    assert clear_error.value.status_code == 404
