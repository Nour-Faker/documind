# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Streaming controls** (best next step)
  - Why: long local generations need a way to stop/regenerate and show progress.
  - Learn: SSE cancellation, AbortController, UI state, latency/token metrics.
- **Session list polish**
  - Show last-updated time and sort sessions by recency.
- **Document metadata view**
  - Show upload time, file type, OCR used, and original-file availability.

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

## Suggested next implementation (Step 19)

**Streaming controls (stop + regenerate + timing)**

Why this is a strong next step:
- Streaming exists, but users cannot cancel a slow answer or retry it.
- It makes the UX feel responsive and teaches real-world SSE/client control.

Suggested scope:
- Add a Stop button that aborts the fetch stream (`AbortController`).
- Add Regenerate/retry for the last question.
- Show elapsed time and token/chunk count in the UI.
- Keep the final `done` response contract unchanged.
