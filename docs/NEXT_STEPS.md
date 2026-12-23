# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Document metadata view** (best next step)
  - Why: users need to understand what was indexed and whether OCR/original file is available.
  - Learn: metadata persistence, API shape evolution, UI display.
  - Scope: show upload time, file type, OCR used, page/chunk counts, original-file availability.
- **Streaming UX polish**
  - Auto-scroll toggle, copy answer button, and clearer partial-answer state after Stop.
- **Answer export**
  - Copy/download answer + citations as Markdown.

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

## Suggested next implementation (Step 21)

**Document metadata view (index details)**

Why this is a strong next step:
- The system now stores original files and supports OCR, but users cannot see those details.
- It makes debugging and trust easier ("was OCR used?", "is the original file available?").

Suggested scope:
- Persist document metadata (filename, type, pages, OCR used, created_at, has_original_file).
- Extend `GET /api/v1/documents` (or add a detail endpoint) to return that metadata.
- Show metadata in the document list/cards in the UI.
- Add tests for metadata persistence and API response.
