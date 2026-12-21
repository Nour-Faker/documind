# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Persist chat sessions (SQLite)** (best next step)
  - Why: current sessions are in-memory and disappear on restart.
  - Learn: simple persistence layer, session/message schema, migrations.
- **Streaming answers**
  - Why: better UX, especially with local models.
  - Learn: FastAPI streaming responses + incremental UI updates.
- **Better source UX**
  - Click-to-expand/copy sources, highlight cited page/chunk, show why this chunk was selected.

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

## Suggested next implementation (Step 14)

**Persist chat sessions + streaming answers**

Why this is a strong next step:
- Current chat sessions are in-memory only (lost on restart)
- Streaming improves UX for local LLMs
- Teaches production concerns (state persistence, incremental responses)

Suggested scope:
- Persist sessions/messages in SQLite
- Add streaming response mode for `/ask` (SSE or chunked streaming)
- Add clear chat / rename session UX
- Add tests for session persistence and ask-with-session API behavior
