import os
from typing import List

import ollama
from fastapi import APIRouter, HTTPException

from app.models import AskRequest, AskResponse, SourceChunk
from app.services.reranker import rerank
from app.services.retriever import get_collection, retrieve_chunks

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
if not OLLAMA_HOST.startswith("http"):
    OLLAMA_HOST = f"http://{OLLAMA_HOST}"
CHAT_MODEL = os.getenv("CHAT_MODEL", "tinyllama")

client = ollama.Client(host=OLLAMA_HOST)
router = APIRouter()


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

    candidates = retrieve_chunks(
        doc_id=request.doc_id,
        question=request.question,
        top_k=max(request.top_k * 3, 10),
        score_threshold=0.15,
        mode=request.retrieval_mode,
    )

    if not candidates:
        return AskResponse(
            answer=(
                "I cannot find this information in the document. "
                "Try rephrasing the question, asking a more specific question, or uploading a text-based/OCR'd PDF."
            ),
            sources=[],
            doc_id=request.doc_id,
            question=request.question,
            grounded=False,
            retrieval_mode=request.retrieval_mode,
        )

    top_results = rerank(query=request.question, chunks=candidates, top_n=request.top_k)
    context = _build_context(top_results)

    language_hint = (
        f"Answer in {request.language}." if request.language else "Answer in the same language as the question."
    )
    style_hint = _style_instruction(request.answer_style)

    prompt = f"""You are a careful document assistant for a RAG (Retrieval-Augmented Generation) system.
Your job is to help a person understand a document by answering their question using ONLY the context below.

Rules:
- Use only facts present in the context. Do not use outside knowledge.
- If the context does not contain the answer, say exactly: "I cannot find this information in the document."
- When you give an answer, cite the supporting source labels in parentheses, e.g. (page 2, chunk 5).
- {style_hint} {language_hint}

Context:
{context}

Question: {request.question}

Answer:"""

    try:
        response = client.chat(
            model=CHAT_MODEL,
            messages=[{"role": "user", "content": prompt}],
            options={"temperature": 0.1},
        )
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=(
                f"LLM request failed ({e}). "
                f"Make sure Ollama is running and the model '{CHAT_MODEL}' is pulled."
            ),
        )

    answer = (response.get("message", {}) or {}).get("content", "").strip()
    if not answer:
        answer = "I cannot find this information in the document."

    grounded = _is_grounded(answer)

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
    )
