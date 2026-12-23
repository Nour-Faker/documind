import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.routers import ask, sessions, upload

app = FastAPI(
    title="DocuMind RAG API",
    description=(
        "Upload documents (PDF/TXT/MD), ask questions, and get grounded answers "
        "with cited source chunks. Supports persistent chat sessions for follow-up questions (SQLite) "
        "and streaming answers (SSE) with stop/regenerate and timing. Sources include expandable text and plain-language selection explanations. "
        "Chat sessions can be renamed, cleared, and filtered by recency. Original uploads are stored locally so citations can open the cited PDF page. "
        "Runs locally with Ollama or Hugging Face models."
    ),
    version="1.12.0",
)

app.include_router(upload.router, prefix="/api/v1", tags=["documents"])
app.include_router(ask.router, prefix="/api/v1", tags=["ask"])
app.include_router(sessions.router, prefix="/api/v1", tags=["sessions"])

STATIC_DIR = Path(__file__).resolve().parent / "static"
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def home():
    index = STATIC_DIR / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"message": "RAG PDF Q&A API. See /docs"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "llm_provider": os.getenv("LLM_PROVIDER", "ollama"),
        "embed_provider": os.getenv("EMBED_PROVIDER", "ollama"),
        "ollama_host": os.getenv("OLLAMA_HOST", "http://localhost:11434"),
        "chat_model": os.getenv("CHAT_MODEL", "tinyllama"),
        "embed_model": os.getenv("EMBED_MODEL", "nomic-embed-text"),
        "hf_chat_model": os.getenv("HF_CHAT_MODEL", "Qwen/Qwen2.5-0.5B-Instruct"),
        "hf_embed_model": os.getenv("HF_EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
    }


@app.get("/debug/{doc_id}")
def debug_collection(doc_id: str):
    """Dev helper: inspect indexed chunks for a document."""
    from app.services.retriever import get_collection

    try:
        collection = get_collection(doc_id)
        count = collection.count()
        sample = collection.get(limit=2, include=["documents", "metadatas"])
        docs = sample.get("documents") or []
        metas = sample.get("metadatas") or []
        return {
            "collection_exists": True,
            "doc_id": doc_id,
            "chunk_count": count,
            "sample": [
                {
                    "text_preview": (d or "")[:160],
                    "metadata": m,
                }
                for d, m in zip(docs, metas)
            ],
        }
    except Exception as e:
        return {"collection_exists": False, "doc_id": doc_id, "error": str(e)}

