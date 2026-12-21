import os
from typing import List, Optional

from fastapi import APIRouter, HTTPException

from app.models import AskRequest, AskResponse, ChatMessageModel, SourceChunk
from app.services.chat_store import chat_store
from app.services.reranker import rerank
from app.services.retriever import get_collection, retrieve_chunks

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
if not OLLAMA_HOST.startswith("http"):
    OLLAMA_HOST = f"http://{OLLAMA_HOST}"
CHAT_MODEL = os.getenv("CHAT_MODEL", "tinyllama")
HF_CHAT_MODEL = os.getenv("HF_CHAT_MODEL", "Qwen/Qwen2.5-0.5B-Instruct")

_ollama_client = None
_hf_pipe = None
router = APIRouter()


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


@router.post("/ask", response_model=AskResponse)
def ask_question(request: AskRequest):
    # Confirm the document exists.
    try:
        collection = get_collection(request.doc_id)
        if collection.count() == 0:
            raise HTTPException(status_code=404, detail="Document not found or has no indexed chunks.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="Document not found. Upload a PDF first and use its doc_id.")

    # Load session history (optional).
    session = None
    history: List[dict] = []
    if request.session_id:
        session = chat_store.get_session(request.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found. Create a session first.")
        if session.doc_id != request.doc_id:
            raise HTTPException(status_code=400, detail="session_id does not belong to the provided doc_id.")
        history = [
            {"role": m.role, "content": m.content, "created_at": m.created_at, "grounded": m.grounded}
            for m in chat_store.get_recent_messages(request.session_id, limit=6)
        ]

    retrieval_question = _build_retrieval_question(request.question, history)

    candidates = retrieve_chunks(
        doc_id=request.doc_id,
        question=retrieval_question,
        top_k=max(request.top_k * 3, 10),
        score_threshold=0.15,
        mode=request.retrieval_mode,
    )

    if not candidates:
        answer = (
            "I cannot find this information in the document. "
            "Try rephrasing the question, asking a more specific question, or uploading a text-based/OCR'd PDF."
        )
        grounded = False
        if request.session_id:
            chat_store.append_message(request.session_id, "user", request.question)
            updated = chat_store.append_message(request.session_id, "assistant", answer, grounded=False)
            if updated:
                history = [
                    {"role": m.role, "content": m.content, "created_at": m.created_at, "grounded": m.grounded}
                    for m in updated.messages[-10:]
                ]
        return AskResponse(
            answer=answer,
            sources=[],
            doc_id=request.doc_id,
            question=request.question,
            grounded=grounded,
            retrieval_mode=request.retrieval_mode,
            session_id=request.session_id,
            chat_history=[ChatMessageModel(**m) for m in history],
        )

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

    try:
        answer = _generate_answer(prompt)
    except Exception as e:
        detail = (
            f"LLM request failed ({e}). "
            f"Provider={LLM_PROVIDER}. "
        )
        if LLM_PROVIDER == "huggingface":
            detail += f"Check HF_CHAT_MODEL='{HF_CHAT_MODEL}' and that transformers/torch are installed."
        else:
            detail += f"Make sure Ollama is running and the model '{CHAT_MODEL}' is pulled."
        raise HTTPException(status_code=503, detail=detail)

    if not answer:
        answer = "I cannot find this information in the document."

    grounded = _is_grounded(answer)

    if request.session_id:
        chat_store.append_message(request.session_id, "user", request.question)
        updated = chat_store.append_message(request.session_id, "assistant", answer, grounded=grounded)
        if updated:
            history = [
                {"role": m.role, "content": m.content, "created_at": m.created_at, "grounded": m.grounded}
                for m in updated.messages[-10:]
            ]

    return AskResponse(
        answer=answer,
        sources=[
            SourceChunk(
                text=r["text"],
                chunk_index=r.get("metadata", {}).get("chunk_index", i),
                page_number=r.get("metadata", {}).get("page_number"),
                similarity=r.get("similarity"),
                rerank_score=r.get("rerank_score"),
                hybrid_score=r.get("hybrid_score"),
                source=r.get("metadata", {}).get("source", "unknown"),
            )
            for i, r in enumerate(top_results)
        ],
        doc_id=request.doc_id,
        question=request.question,
        grounded=grounded,
        retrieval_mode=request.retrieval_mode,
        session_id=request.session_id,
        chat_history=[ChatMessageModel(**m) for m in history],
    )
