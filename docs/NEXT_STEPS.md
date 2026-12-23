# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Upload progress / ingestion feedback** (best next step)
  - Why: PDF OCR/embedding can take time, and users need to know what stage is running.
  - Learn: client-side progress stages vs. server streaming status.
  - Scope: show extraction/OCR/indexing stages in the upload status, optional server progress events.
- **Session export**
  - Copy/download an entire chat session as Markdown.
- **Keyboard shortcuts**
  - Ctrl/Cmd+Enter to ask, focus question input after upload.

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

## Suggested next implementation (Step 27)

**Upload stage feedback**

Why this is a strong next step:
- Uploads (especially scanned PDFs with OCR) can be slow; clearer stage feedback reduces uncertainty.
- Can start UI-only with timed status updates and later evolve to real server progress.

Suggested scope:
- Show explicit "Reading file -> Extracting text / OCR -> Chunking & embedding -> Saving" stages in the upload status.
- Keep success/error behavior and the `/api/v1/upload` contract unchanged.
- Avoid misleading fake percentages; show stage labels only.
