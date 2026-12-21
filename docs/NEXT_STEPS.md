# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Session management polish** (best next step)
  - Why: chat sessions exist but users cannot rename or clear them.
  - Learn: small CRUD additions, UI state refresh, safe destructive actions.
- **Streaming controls**
  - Add stop/regenerate buttons and show token count/latency in the UI.
- **Open the cited page in a PDF viewer**
  - Store uploaded files locally and pass `page_number` to a viewer fragment.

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

## Suggested next implementation (Step 17)

**Session management polish (rename + clear chat)**

Why this is a strong next step:
- Sessions persist, but the current UI only supports create/select/delete.
- Rename and clear are everyday actions that make the chat feature feel complete.
- It is low-risk and teaches careful state refresh after mutations.

Suggested scope:
- `PATCH /api/v1/sessions/{id}` to rename a session.
- `DELETE /api/v1/sessions/{id}/messages` to clear chat history while keeping the session.
- Add rename/clear buttons in the UI with confirmation for clear.
- Add tests for store methods and API behavior.
