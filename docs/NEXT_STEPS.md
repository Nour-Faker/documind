# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Streaming UX polish** (best next step)
  - Why: users can stop/regenerate now, but the interaction can be smoother.
  - Learn: UI state transitions, partial-result handling.
  - Scope: auto-scroll toggle, copy answer button, clearer partial-answer state after Stop.
- **Answer export**
  - Copy/download answer + citations as Markdown.
- **Document detail drawer**
  - Show per-document details (chunks/pages/OCR/original-file) in a compact panel.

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

## Suggested next implementation (Step 22)

**Streaming UX polish (copy/auto-scroll/partial state)**

Why this is a strong next step:
- Streaming is now functional; small UX improvements make it feel reliable and usable.
- Low risk and no API contract changes.

Suggested scope:
- Add a "Copy answer" button.
- Add an auto-scroll toggle for streaming answers.
- Make stopped/partial answers visually distinct and preserve the partial text clearly.
- Keep tests focused on existing API behavior (UI-only change).
