from app.services.chat_store import ChatStore


def test_chat_store_create_append_and_recent():
    store = ChatStore()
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


def test_chat_store_list_and_delete_by_doc():
    store = ChatStore()
    s1 = store.create_session(doc_id="doc1")
    s2 = store.create_session(doc_id="doc2")

    doc1_sessions = store.list_sessions(doc_id="doc1")
    assert [s.session_id for s in doc1_sessions] == [s1.session_id]

    assert store.delete_session(s1.session_id) is True
    assert store.get_session(s1.session_id) is None
    assert store.get_session(s2.session_id) is not None
