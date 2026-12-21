import app.routers.ask as ask
from app.models import AskRequest


def test_sse_event_format():
    event = ask._sse_event("token", {"type": "token", "text": "hello"})
    assert event == 'event: token\ndata: {"type": "token", "text": "hello"}\n\n'


def test_iter_answer_chunks_ollama_stream(monkeypatch):
    class FakeClient:
        def __init__(self):
            self.kwargs = None

        def chat(self, **kwargs):
            self.kwargs = kwargs
            return [
                {"message": {"content": "Hel"}},
                {"message": {"content": "lo"}},
                {"message": {"content": ""}},
            ]

    fake = FakeClient()
    monkeypatch.setattr(ask, "LLM_PROVIDER", "ollama")
    monkeypatch.setattr(ask, "_get_ollama_client", lambda: fake)

    chunks = list(ask._iter_answer_chunks("prompt"))

    assert chunks == ["Hel", "lo"]
    assert fake.kwargs["stream"] is True
    assert fake.kwargs["model"] == ask.CHAT_MODEL


def test_iter_answer_chunks_delegates_to_hf_stream(monkeypatch):
    monkeypatch.setattr(ask, "LLM_PROVIDER", "huggingface")
    monkeypatch.setattr(ask, "_iter_hf_answer_chunks", lambda prompt: iter(["A", "B"]))

    assert list(ask._iter_answer_chunks("prompt")) == ["A", "B"]


def test_stream_events_emits_meta_tokens_and_done():
    request = AskRequest(doc_id="doc1", question="What are the clinic hours?")
    prepared = ask.PreparedAsk(prompt="prompt", top_results=[], history=[])

    events = list(
        ask._stream_events(
            request,
            prepared,
            chunk_iterator=lambda prompt: iter(["The clinic ", "opens at 9."]),
        )
    )

    assert events[0].startswith("event: meta")
    assert any(e.startswith("event: token") for e in events[1:-1])
    assert events[-1].startswith("event: done")
    assert '"answer": "The clinic opens at 9."' in events[-1]
    assert '"grounded": true' in events[-1]
    assert '"source_count": 0' in events[0]


def test_stream_events_uses_direct_answer_without_llm():
    request = AskRequest(doc_id="doc1", question="What are the clinic hours?")
    prepared = ask.PreparedAsk(
        prompt="prompt",
        top_results=[],
        history=[],
        direct_answer=ask._NO_CONTEXT_ANSWER,
    )
    called = []

    def _should_not_run(prompt):
        called.append(prompt)
        return iter([])

    events = list(ask._stream_events(request, prepared, chunk_iterator=_should_not_run))

    assert called == []
    assert '"grounded": false' in events[-1]
    assert ask._NO_CONTEXT_ANSWER in events[-1]


def test_stream_events_emits_error_event_on_provider_failure():
    request = AskRequest(doc_id="doc1", question="What are the clinic hours?")
    prepared = ask.PreparedAsk(prompt="prompt", top_results=[], history=[])

    def _broken(prompt):
        raise RuntimeError("provider unavailable")

    events = list(ask._stream_events(request, prepared, chunk_iterator=_broken))

    assert events[0].startswith("event: meta")
    assert events[-1].startswith("event: error")
    assert "provider unavailable" in events[-1]


def test_ask_stream_endpoint_returns_sse_response(monkeypatch):
    request = AskRequest(doc_id="doc1", question="What are the clinic hours?")
    monkeypatch.setattr(
        ask,
        "_prepare_ask",
        lambda req: ask.PreparedAsk(prompt="prompt", top_results=[], history=[]),
    )

    response = ask.ask_question_stream(request)

    assert response.media_type == "text/event-stream"
    assert response.headers["cache-control"] == "no-cache"
