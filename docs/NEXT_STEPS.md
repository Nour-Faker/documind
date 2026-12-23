# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Session list polish** (best next step)
  - Why: sessions work, but long lists are hard to scan.
  - Learn: small UI state + timestamps/sorting.
  - Scope: show last-updated time, sort by recency, optional session search/filter.
- **Document metadata view**
  - Show upload time, file type, OCR used, and original-file availability.
- **Streaming UX polish**
  - Auto-scroll toggle, copy answer button, and clearer partial-answer state after Stop.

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

## Suggested next implementation (Step 20)

**Session list polish (recency + metadata)**

Why this is a strong next step:
- Chat sessions are now persistent and manageable, but usability drops as sessions accumulate.
- It?s a low-risk UI/API refinement that improves daily use.

Suggested scope:
- Show `updated_at` / ?last used? in the session dropdown or list.
- Sort sessions by most recently updated.
- Add a small filter/search box for session titles.
- Add tests only if API shape changes; otherwise keep it UI-focused.
