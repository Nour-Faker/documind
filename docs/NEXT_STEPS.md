# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Streaming answers** (best next step)
  - Why: better UX, especially with local models.
  - Learn: FastAPI streaming responses + incremental UI updates.
- **Better source UX**
  - Click-to-expand/copy sources, highlight cited page/chunk, show why this chunk was selected.
- **Session management polish**
  - Rename chat sessions, clear chat, show last updated time in UI.

## Priority 2 - RAG quality
- **Stronger evaluation**
  - Add more gold cases (multi-doc, tricky negatives, paraphrases).
  - Track retrieval/rerank metrics separately (not just answer keywords).
- **Chunking experiments**
  - Tune chunk size/overlap per file type; try heading-aware chunking.
- **Retrieval tuning**
  - Tune hybrid weights (`vector` vs `BM25`), top-k candidate sizes, thresholds.

## Priority 3 - Product/engineering
- **Auth + per-user document isolation**
- **Persistent metadata DB** (SQLite/Postgres) for docs/users/eval metadata
- **Background ingestion** for large files
- **Observability**: structured logs + timing per stage (extract/chunk/embed/retrieve/rerank/generate)

## Priority 4 - Safety and polish
- **Upload limits** (size/pages) and clearer error messages
- **Rate limiting / abuse protection**
- **PII warning / deployment guidance**
- **Secret hygiene** (keep `.env` local, rotate exposed keys)

## Suggested next implementation (Step 15)

**Streaming answers (SSE)**

Why this is a strong next step:
- Local LLM responses can feel slow without streaming
- Teaches incremental API/UI patterns
- Improves perceived quality without changing RAG logic

Suggested scope:
- Add streaming mode for `/ask` (SSE endpoint or `stream=true`)
- Stream tokens from Ollama; fallback for HF provider
- Update UI to render partial answer text
- Keep final grounded answer + citations + session save behavior
