# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Multi-document chat selection guardrails** (best next step)
  - Why: users can accidentally mix a chat session from one document with another document's question.
  - Learn: UI state consistency, explicit validation.
  - Scope: clear or warn when switching docs with an active session; show doc association on sessions.
- **Drag-and-drop upload**
  - Make uploading feel faster and more natural.
- **Upload progress / ingestion feedback**
  - Show step-by-step extraction/OCR/embedding status during upload.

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

## Suggested next implementation (Step 25)

**Multi-document chat selection guardrails**

Why this is a strong next step:
- Sessions are scoped to a document in the API, but the UI can silently switch documents while keeping a stale session selection.
- Small, high-value fix that prevents confusing cross-document answers.

Suggested scope:
- Show each session's document association (or only allow sessions matching the selected doc).
- When switching documents, automatically clear/confirm mismatched session selection.
- Optionally include `doc_id` in the session status and warn on ask if a mismatch is detected.
