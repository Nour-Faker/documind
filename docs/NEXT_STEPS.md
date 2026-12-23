# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Session export** (best next step)
  - Why: users often want to save/share an entire grounded conversation.
  - Learn: formatting structured chat history, reusing Markdown export helpers.
  - Scope: copy/download a session's messages (and citations where available) as Markdown.
- **Keyboard shortcuts**
  - Ctrl/Cmd+Enter to ask, focus question input after upload.
- **Real server-side upload progress**
  - Evolve stage feedback to real progress via SSE/polling for large files.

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
- **Upload limits** (size/pages) and clearer error messages (partially done: file size limit)
- **Rate limiting / abuse protection**
- **PII warning / deployment guidance**
- **Secret hygiene** (keep `.env` local, rotate exposed keys)

## Suggested next implementation (Step 28)

**Session export (Markdown)**

Why this is a strong next step:
- Chat sessions are persistent and manageable; exporting one makes them portable.
- Reuses the Markdown export pattern from Step 23, low risk.

Suggested scope:
- Add a "Export chat" button in the session controls.
- Fetch `GET /api/v1/sessions/{id}` and format messages with roles/timestamps/grounded flags as Markdown.
- Offer Copy Markdown and Download .md (or a single download action with status).
- Keep UI-only (no API contract change).
