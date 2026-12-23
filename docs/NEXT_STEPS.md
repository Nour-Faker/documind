# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Upload progress polish / background ingestion**
  - Why: SSE progress is now real but coarse; very large files may still benefit from background jobs and resumable status.
  - Learn: background tasks/queues, job persistence, reconnect-safe progress.
  - Scope: keep `/upload` backward-compatible; optionally move heavy work off request thread.
- **Eval dashboard polish**
  - Add trend charts/history filters for eval runs.
- **Copy/share link for selected source**
  - Quick copy of original-file page link from source cards.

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

## Suggested next implementation (Step 32)

**Upload progress polish / background ingestion**

Why this is a strong next step:
- Real SSE progress exists now, but reconnect/resume and very large-file handling can be improved.
- Teaches background job patterns while preserving the simple upload API.

Suggested scope:
- Persist upload job status beyond in-memory TTL (or make reconnect-safe).
- Optionally run ingestion in a background task and return a job id immediately.
- Add richer stage timings/percent details where trustworthy.
- Keep existing `POST /api/v1/upload` working as-is (backward compatible).
