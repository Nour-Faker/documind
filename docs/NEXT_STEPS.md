# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Drag-and-drop upload** (best next step)
  - Why: uploading is the first action in the app and should feel effortless.
  - Learn: browser drag/drop events, file validation, feedback states.
  - Scope: drop zone on the upload card, reuse existing upload logic, clear status.
- **Upload progress / ingestion feedback**
  - Show step-by-step extraction/OCR/embedding status during upload.
- **Session export**
  - Copy/download an entire chat session as Markdown.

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

## Suggested next implementation (Step 26)

**Drag-and-drop upload**

Why this is a strong next step:
- Small, self-contained UI improvement with immediate user value.
- Reuses existing `/api/v1/upload` endpoint and validation; no API change needed.

Suggested scope:
- Add a drop zone to the upload card with highlight on drag-over.
- Accept a single PDF/TXT/MD file and trigger the existing upload flow.
- Show clear error messages for unsupported/dropped multiple files.
- Keep UI-only (tests remain focused on existing upload API).
