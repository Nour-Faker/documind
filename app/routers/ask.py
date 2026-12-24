import json
import os
import threading
from dataclasses import dataclass
from typing import Iterator, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.models import AskRequest, AskResponse, AskTiming, ChatMessageModel, SourceChunk
from app.services.chat_store import chat_store
from app.services.reranker import rerank
from app.services.retriever import get_collection, retrieve_chunks
from app.services.timing import StageTimer, active_timer, format_timing, stage_context

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
if not OLLAMA_HOST.startswith("http"):
    OLLAMA_HOST = f"http://{OLLAMA_HOST}"
CHAT_MODEL = os.getenv("CHAT_MODEL", "tinyllama")
HF_CHAT_MODEL = os.getenv("HF_CHAT_MODEL", "Qwen/Qwen2.5-0.5B-Instruct")

_NO_CONTEXT_ANSWER = (
    "I cannot find this information in the document. "
    "Try rephrasing the question, asking a more specific question, or uploading a text-based/OCR'd PDF."
)
_NOT_FOUND_ANSWER = "I cannot find this information in the document."

_ollama_client = None
_hf_pipe = None
router = APIRouter()


@dataclass
class PreparedAsk:
    """Everything both the normal and streaming ask endpoints share."""

    prompt: str
    top_results: List[dict]
    history: List[dict]
    direct_answer: Optional[str] = None  # Used when no relevant chunks were found.
    timing: Optional[dict] = None  # Additive retrieval-stage timings.


def _get_ollama_client():
    global _ollama_client
    if _ollama_client is None:
        import ollama  # lazy import

        _ollama_client = ollama.Client(host=OLLAMA_HOST)
    return _ollama_client


def _get_hf_pipe():
    global _hf_pipe
    if _hf_pipe is None:
        from transformers import pipeline  # lazy import

        print(f"[llm] loading Hugging Face chat model: {HF_CHAT_MODEL}")
        try:
            _hf_pipe = pipeline("text-generation", model=HF_CHAT_MODEL)
        except Exception:
            # Fallback for environments/models requiring explicit device mapping.
            _hf_pipe = pipeline("text-generation", model=HF_CHAT_MODEL, device_map="auto")
    return _hf_pipe


def _generate_answer(prompt: str) -> str:
    if LLM_PROVIDER == "huggingface":
        pipe = _get_hf_pipe()
        out = pipe(
            prompt,
            max_new_tokens=350,
            do_sample=False,
            return_full_text=False,
        )
        if out and isinstance(out, list):
            return str(out[0].get("generated_text", "")).strip()
        return ""

    client = _get_ollama_client()
    response = client.chat(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0.1},
    )
    return (response.get("message", {}) or {}).get("content", "").strip()


def _iter_hf_answer_chunks(prompt: str) -> Iterator[str]:
    """Stream Hugging Face text-generation output with transformers' streamer.

    If a pipeline has no tokenizer (unusual custom setups), fall back to one final chunk.
    """
    from transformers import TextIteratorStreamer  # lazy import

    pipe = _get_hf_pipe()
    tokenizer = getattr(pipe, "tokenizer", None)
    if tokenizer is None:
        answer = _generate_answer(prompt)
        if answer:
            yield answer
        return

    streamer = TextIteratorStreamer(
        tokenizer,
        skip_prompt=True,
        skip_special_tokens=True,
    )
    errors: List[Exception] = []

    def _run_pipe():
        try:
            pipe(
                prompt,
                max_new_tokens=350,
                do_sample=False,
                streamer=streamer,
            )
        except Exception as exc:
            errors.append(exc)
            try:
                streamer.end()
            except Exception:
                pass

    worker = threading.Thread(target=_run_pipe, daemon=True)
    worker.start()
    for text in streamer:
        if text:
            yield text
    worker.join()
    if errors:
        raise errors[0]


def _iter_answer_chunks(prompt: str) -> Iterator[str]:
    """Yield answer text chunks from the configured provider."""
    if LLM_PROVIDER == "huggingface":
        yield from _iter_hf_answer_chunks(prompt)
        return

    client = _get_ollama_client()
    response = client.chat(
        model=CHAT_MODEL,
        messages=[{"role": "user", "content": prompt}],
        options={"temperature": 0.1},
        stream=True,
    )
    for part in response:
        try:
            message = part.get("message", {}) or {}
            text = message.get("content", "") if hasattr(message, "get") else getattr(message, "content", "")
        except AttributeError:
            message = getattr(part, "message", None)
            text = getattr(message, "content", "") if message is not None else getattr(part, "content", "")
        if text:
            yield text


def _llm_error_detail(error: Exception) -> str:
    detail = f"LLM request failed ({error}). Provider={LLM_PROVIDER}. "
    if LLM_PROVIDER == "huggingface":
        detail += f"Check HF_CHAT_MODEL='{HF_CHAT_MODEL}' and that transformers/torch are installed."
    else:
        detail += f"Make sure Ollama is running and the model '{CHAT_MODEL}' is pulled."
    return detail


def _build_context(chunks: List[dict]) -> str:
    parts = []
    for c in chunks:
        meta = c.get("metadata", {})
        page = meta.get("page_number")
        page_label = f"page {page}" if page is not None else "page ?"
        source = meta.get("source", "unknown")
        idx = meta.get("chunk_index", "?")
        parts.append(
            f"[Source: {source} | {page_label} | chunk {idx} | similarity={c.get('similarity', 0):.3f}]\n{c['text']}"
        )
    return "\n\n---\n\n".join(parts)


def _is_grounded(answer: str) -> bool:
    a = answer.lower()
    refusal_markers = [
        "cannot find this information",
        "can't find this information",
        "not in the document",
        "not in the provided context",
        "context does not contain",
        "i don't know",
    ]
    return not any(m in a for m in refusal_markers)


def _style_instruction(style: str) -> str:
    if style == "simple":
        return "Explain in simple, plain language. Use short sentences and avoid jargon."
    if style == "detailed":
        return "Give a detailed, well-structured answer, but only include facts supported by the context."
    return "Be clear and concise."


def _build_retrieval_question(question: str, history: List[dict]) -> str:
    """Use recent user questions to make follow-ups retrieval-friendly."""
    if not history:
        return question
    recent_user = [m["content"] for m in history if m.get("role") == "user" and m.get("content")]
    # Keep it short to avoid noisy embeddings.
    tail = recent_user[-2:]
    if not tail:
        return question
    context = " | ".join(tail)
    return f"{context}\nFollow-up question: {question}"


def _build_chat_history_text(history: List[dict]) -> str:
    if not history:
        return "(no previous chat)"
    lines = []
    for m in history[-6:]:
        role = "User" if m.get("role") == "user" else "Assistant"
        content = (m.get("content") or "").strip().replace("\n", " ")
        if len(content) > 300:
            content = content[:300] + "..."
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def _validate_document(doc_id: str) -> None:
    try:
        collection = get_collection(doc_id)
        if collection.count() == 0:
            raise HTTPException(status_code=404, detail="Document not found or has no indexed chunks.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="Document not found. Upload a document first and use its doc_id.")


def _prepare_ask(request: AskRequest) -> PreparedAsk:
    """Validate doc/session, retrieve+rank evidence, and build the grounded prompt."""
    timer = active_timer()

    def _stage(name, fn):
        if timer is None:
            return fn()
        with timer.stage(name):
            return fn()

    history = _stage("validate", lambda: _load_history(request))
    retrieval_question = _build_retrieval_question(request.question, history)

    candidates = _stage(
        "retrieve",
        lambda: retrieve_chunks(
            doc_id=request.doc_id,
            question=retrieval_question,
            top_k=max(request.top_k * 3, 10),
            score_threshold=0.15,
            mode=request.retrieval_mode,
        ),
    )

    if not candidates:
        return PreparedAsk(
            prompt="",
            top_results=[],
            history=history,
            direct_answer=_NO_CONTEXT_ANSWER,
            timing=timer.to_dict() if timer else None,
        )

    def _rerank_and_prompt():
        top_results = rerank(query=retrieval_question, chunks=candidates, top_n=request.top_k)
        context = _build_context(top_results)

        language_hint = (
            f"Answer in {request.language}." if request.language else "Answer in the same language as the question."
        )
        style_hint = _style_instruction(request.answer_style)
        chat_history_text = _build_chat_history_text(history)

        prompt = f"""You are a careful document assistant for a RAG (Retrieval-Augmented Generation) system.
Your job is to help a person understand a document by answering their question using ONLY the context below.

Rules:
- Use only facts present in the context. Do not use outside knowledge.
- If the context does not contain the answer, say exactly: "I cannot find this information in the document."
- When you give an answer, cite the supporting source labels in parentheses, e.g. (page 2, chunk 5).
- Use the chat history only to understand follow-up questions (like pronouns or "what about..."). Do NOT treat chat history as evidence.
- {style_hint} {language_hint}

Recent chat history (for follow-up understanding only):
{chat_history_text}

Context from the document:
{context}

Current question: {request.question}

Answer:"""
        return prompt, top_results

    prompt, top_results = _stage("rerank", _rerank_and_prompt)
    return PreparedAsk(
        prompt=prompt,
        top_results=top_results,
        history=history,
        timing=timer.to_dict() if timer else None,
    )


def _load_history(request: AskRequest) -> List[dict]:
    """Validate the document/session pair and load recent chat history."""
    _validate_document(request.doc_id)
    if not request.session_id:
        return []
    session = chat_store.get_session(request.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found. Create a session first.")
    if session.doc_id != request.doc_id:
        raise HTTPException(status_code=400, detail="session_id does not belong to the provided doc_id.")
    return [
        {"role": m.role, "content": m.content, "created_at": m.created_at, "grounded": m.grounded}
        for m in chat_store.get_recent_messages(request.session_id, limit=6)
    ]


def _explain_source(result: dict, rank: int, retrieval_mode: str) -> tuple[List[str], str]:
    """Turn retrieval/rerank signals into plain-language 'why this chunk' text."""
    reasons: List[str] = []
    hybrid_score = result.get("hybrid_score")
    similarity = result.get("similarity")
    rerank_score = result.get("rerank_score")

    if retrieval_mode == "hybrid" and hybrid_score is not None:
        reasons.append("Matched both meaning and exact keywords (hybrid retrieval).")
    elif similarity is not None:
        reasons.append("Close in meaning to your question (semantic search).")
    else:
        reasons.append("Retrieved as candidate evidence for this question.")

    if rerank_score is not None:
        reasons.append(f"Reranker placed it #{rank} among the selected chunks.")
        if rank == 1:
            reasons.append("It was the strongest evidence for this answer.")
    elif rank == 1:
        reasons.append("It was the closest retrieved chunk.")

    return reasons, "; ".join(reasons)


def _build_source_models(top_results: List[dict], retrieval_mode: str = "hybrid") -> List[SourceChunk]:
    models: List[SourceChunk] = []
    for rank, r in enumerate(top_results, start=1):
        reasons, summary = _explain_source(r, rank, retrieval_mode)
        models.append(
            SourceChunk(
                text=r["text"],
                chunk_index=r.get("metadata", {}).get("chunk_index", rank - 1),
                page_number=r.get("metadata", {}).get("page_number"),
                similarity=r.get("similarity"),
                rerank_score=r.get("rerank_score"),
                hybrid_score=r.get("hybrid_score"),
                source=r.get("metadata", {}).get("source", "unknown"),
                rank=rank,
                selection_reasons=reasons,
                score_summary=summary,
            )
        )
    return models


def _save_turn(request: AskRequest, history: List[dict], answer: str, grounded: bool) -> List[dict]:
    if not request.session_id:
        return history
    chat_store.append_message(request.session_id, "user", request.question)
    updated = chat_store.append_message(request.session_id, "assistant", answer, grounded=grounded)
    if updated:
        history = [
            {"role": m.role, "content": m.content, "created_at": m.created_at, "grounded": m.grounded}
            for m in updated.messages[-10:]
        ]
    return history


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _stream_events(
    request: AskRequest,
    prepared: PreparedAsk,
    chunk_iterator=None,
    timer: Optional[StageTimer] = None,
) -> Iterator[str]:
    """Server-Sent Events stream: meta -> token* -> done (or error)."""
    source_models = _build_source_models(prepared.top_results, request.retrieval_mode)
    timer = timer or active_timer() or StageTimer()

    def emit(event: str, payload: dict) -> str:
        return _sse_event(event, {"type": event, **payload})

    try:
        yield emit(
            "meta",
            {
                "doc_id": request.doc_id,
                "question": request.question,
                "retrieval_mode": request.retrieval_mode,
                "session_id": request.session_id,
                "source_count": len(source_models),
                "timing": prepared.timing or timer.to_dict(),
            },
        )

        with timer.stage("generate"):
            if prepared.direct_answer is not None:
                answer = prepared.direct_answer
                timer.mark_first_token()
                yield emit("token", {"text": answer})
            else:
                get_chunks = chunk_iterator or _iter_answer_chunks
                parts: List[str] = []
                for piece in get_chunks(prepared.prompt):
                    if piece:
                        timer.mark_first_token()
                        parts.append(piece)
                        yield emit("token", {"text": piece})
                answer = "".join(parts).strip()
                if not answer:
                    answer = _NOT_FOUND_ANSWER

        grounded = _is_grounded(answer)
        try:
            history = _save_turn(request, prepared.history, answer, grounded)
        except Exception as e:
            # A DB issue should not discard an answer that was already streamed.
            print(f"[chat] could not save streamed turn: {e}")
            history = prepared.history

        final = AskResponse(
            answer=answer,
            sources=source_models,
            doc_id=request.doc_id,
            question=request.question,
            grounded=grounded,
            retrieval_mode=request.retrieval_mode,
            session_id=request.session_id,
            chat_history=[ChatMessageModel(**m) for m in history],
            timing=AskTiming(**timer.to_dict(include_first_token=True)),
        )
        yield emit("done", final.model_dump())
        print(f"[timing] stream {format_timing(final.timing.model_dump())}")
    except Exception as e:
        yield emit("error", {"detail": _llm_error_detail(e)})


@router.post("/ask", response_model=AskResponse)
def ask_question(request: AskRequest):
    timer = StageTimer()
    with stage_context(timer):
        prepared = _prepare_ask(request)

    if prepared.direct_answer is not None:
        answer = prepared.direct_answer
    else:
        try:
            with timer.stage("generate"):
                answer = _generate_answer(prepared.prompt)
        except Exception as e:
            raise HTTPException(status_code=503, detail=_llm_error_detail(e))
        if not answer:
            answer = _NOT_FOUND_ANSWER

    grounded = _is_grounded(answer)
    history = _save_turn(request, prepared.history, answer, grounded)
    timing = AskTiming(**timer.to_dict())
    print(f"[timing] ask {format_timing(timing.model_dump())}")

    return AskResponse(
        answer=answer,
        sources=_build_source_models(prepared.top_results, request.retrieval_mode),
        doc_id=request.doc_id,
        question=request.question,
        grounded=grounded,
        retrieval_mode=request.retrieval_mode,
        session_id=request.session_id,
        chat_history=[ChatMessageModel(**m) for m in history],
        timing=timing,
    )


@router.post("/ask/stream")
def ask_question_stream(request: AskRequest):
    """Stream a grounded answer as Server-Sent Events (SSE).

    Event sequence:
      - meta: request identifiers, source count, retrieval timing
      - token: incremental answer text from the LLM
      - done: final AskResponse (answer, grounded, sources, chat history, timing)
      - error: provider/generation failure detail
    """
    timer = StageTimer()
    with stage_context(timer):
        prepared = _prepare_ask(request)
    return StreamingResponse(
        _stream_events(request, prepared, timer=timer),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
