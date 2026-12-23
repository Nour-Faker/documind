# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Answer export (Markdown + citations)** (best next step)
  - Why: users often want to save/share grounded answers.
  - Learn: formatting structured answers/citations, safe export.
  - Scope: copy/download answer as Markdown including citations and source metadata.
- **Document detail drawer**
  - Show per-document details (chunks/pages/OCR/original-file) in a compact panel.
- **Multi-document chat selection guardrails**
  - Clearer UX when switching docs/sessions to avoid mixing context.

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

## Suggested next implementation (Step 23)

**Answer export (copy/download Markdown with citations)**

Why this is a strong next step:
- The app already produces grounded answers and citations; export makes the output usable outside the UI.
- Low risk, no RAG behavior change.

Suggested scope:
- Add "Copy Markdown" / "Download .md" for the latest answer.
- Include question, answer, grounded status, and cited sources (page + source name/link when available).
- Handle partial/stopped answers clearly in export.
- Keep it UI-only (no API contract change).
