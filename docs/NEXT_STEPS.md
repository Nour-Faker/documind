# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Real server-side upload progress** (best next step)
  - Why: large/scanned files still show coarse stage feedback; real progress is more trustworthy.
  - Learn: SSE/polling for ingestion status, server-side stage reporting.
  - Scope: optional progress events from upload pipeline; keep `/upload` backward-compatible.
- **Eval dashboard polish**
  - Add trend charts/history filters for eval runs.
- **Question templates / prompt starters**
  - Quick buttons for common grounded questions (summarize, key dates, policy).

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

## Suggested next implementation (Step 30)

**Question templates / prompt starters**

Why this is a strong next step:
- Low-risk UI addition that helps new users ask useful grounded questions immediately.
- No backend/API changes required.

Suggested scope:
- Add a few clickable prompt chips (e.g. "Summarize this document", "List key dates", "What are the main rules?").
- Clicking fills the question box and focuses it (does not auto-ask).
- Keep answers grounded; templates are only question starters.
