# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Keyboard shortcuts** (best next step)
  - Why: frequent ask/upload actions benefit from quick keyboard access.
  - Learn: keyboard event handling, focus management, avoiding conflicts with inputs.
  - Scope: Ctrl/Cmd+Enter to ask, Escape to stop, focus question input after upload.
- **Real server-side upload progress**
  - Evolve stage feedback to real progress via SSE/polling for large files.
- **Eval dashboard polish**
  - Add trend charts/history filters for eval runs.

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

## Suggested next implementation (Step 29)

**Keyboard shortcuts**

Why this is a strong next step:
- Small, low-risk UX improvement for daily use.
- No API contract change; easy to verify.

Suggested scope:
- Ctrl/Cmd+Enter in the question box (or anywhere on the page) triggers Ask when not in flight.
- Escape triggers Stop when a request is in flight.
- Focus the question input after a successful upload.
- Show a short hint in the UI/footer documenting the shortcuts.
