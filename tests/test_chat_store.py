from app.services.chat_store import ChatStore


def test_chat_store_create_append_and_recent(tmp_path):
    store = ChatStore(db_path=str(tmp_path / "chat.db"))
    s = store.create_session(doc_id="doc1", title="New chat")
    assert s.doc_id == "doc1"

    store.append_message(s.session_id, "user", "What are the clinic hours?")
    store.append_message(s.session_id, "assistant", "The clinic is open...", grounded=True)
    store.append_message(s.session_id, "user", "What about Saturday?")

    recent = store.get_recent_messages(s.session_id, limit=2)
    assert len(recent) == 2
    assert recent[0].role == "assistant"
    assert recent[1].content == "What about Saturday?"

    detail = store.get_session(s.session_id)
    assert detail is not None
    assert detail.title.startswith("What are the clinic hours")
    assert len(detail.messages) == 3


def test_chat_store_list_and_delete_by_doc(tmp_path):
    store = ChatStore(db_path=str(tmp_path / "chat.db"))
    s1 = store.create_session(doc_id="doc1")
    s2 = store.create_session(doc_id="doc2")

    doc1_sessions = store.list_sessions(doc_id="doc1")
    assert [s.session_id for s in doc1_sessions] == [s1.session_id]

    assert store.delete_session(s1.session_id) is True
    assert store.get_session(s1.session_id) is None
    assert store.get_session(s2.session_id) is not None


def test_chat_store_persists_across_instances(tmp_path):
    db = str(tmp_path / "chat.db")
    store1 = ChatStore(db_path=db)
    s = store1.create_session(doc_id="doc1", title="New chat")
    store1.append_message(s.session_id, "user", "Hello")
    store1.append_message(s.session_id, "assistant", "Hi", grounded=True)

    store2 = ChatStore(db_path=db)
    loaded = store2.get_session(s.session_id)
    assert loaded is not None
    assert loaded.doc_id == "doc1"
    assert len(loaded.messages) == 2
    assert loaded.messages[0].content == "Hello"


def test_chat_store_rename_and_clear_messages(tmp_path):
    db = str(tmp_path / "chat.db")
    store = ChatStore(db_path=db)
    s = store.create_session(doc_id="doc1", title="New chat")
    store.append_message(s.session_id, "user", "What are the hours?")

    renamed = store.rename_session(s.session_id, "  Clinic hours  ")
    assert renamed is not None
    assert renamed.title == "Clinic hours"

    cleared = store.clear_messages(s.session_id)
    assert cleared is not None
    assert cleared.title == "Clinic hours"
    assert cleared.messages == []

    reopened = ChatStore(db_path=db).get_session(s.session_id)
    assert reopened is not None
    assert reopened.title == "Clinic hours"
    assert reopened.messages == []


def test_chat_store_rejects_blank_rename(tmp_path):
    store = ChatStore(db_path=str(tmp_path / "chat.db"))
    s = store.create_session(doc_id="doc1")

    assert store.rename_session(s.session_id, "   ") is None
    assert store.get_session(s.session_id).title == "New chat"
