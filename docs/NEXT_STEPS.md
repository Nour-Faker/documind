# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Chat history / follow-up questions per document** (best next step)
  - Why: real users ask follow-ups ("what about weekends?", "and the price?").
  - Learn: conversation state, query rewriting, retrieval with chat context.
- **Streaming answers**
  - Why: better UX, especially with local models.
  - Learn: FastAPI streaming responses + incremental UI updates.
- **Better source UX**
  - Click-to-expand/copy sources, highlight cited page/chunk, show "why this chunk was selected".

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

## Suggested next implementation (Step 13)

**Chat history per document (session-based)**

Why this is the best next step:
- High user impact (natural conversation)
- Teaches an important RAG concept: follow-up questions need context
- Fits the existing architecture without a rewrite

Suggested scope:
- Add a session/chat ID per document
- Store recent turns (in memory first, then SQLite)
- Add a "rewrite question using chat history" step before retrieval
- Show chat history in the UI and API responses
