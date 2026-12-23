# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Document detail panel** (best next step)
  - Why: document metadata is visible in cards, but deeper drill-down helps debugging.
  - Learn: UI panel/detail view, reusing existing metadata.
  - Scope: expandable per-document view with chunks, pages, OCR/original-file status.
- **Multi-document chat selection guardrails**
  - Clearer UX when switching docs/sessions to avoid mixing context.
- **Drag-and-drop upload**
  - Make uploading feel faster and more natural.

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

## Suggested next implementation (Step 24)

**Document detail panel**

Why this is a strong next step:
- Index metadata is now exposed by the API and shown in the document list; users can drill into what was indexed.
- Low-risk UI refinement that supports trust/debugging without changing RAG behavior.

Suggested scope:
- Add an expandable "Details" button per document card in the UI.
- Show indexed metadata plus a sample of stored chunks (if available) and original-file link.
- Keep it UI-only if possible; add an API detail endpoint only if needed.
- Keep tests focused on existing API behavior.
