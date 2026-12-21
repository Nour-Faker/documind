# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Open the cited page in a PDF viewer** (best next step)
  - Why: citations are clickable inside the UI, but users still cannot see the original page.
  - Learn: storing uploaded files, deep-linking with page fragments, safe file serving.
- **Streaming controls**
  - Add stop/regenerate buttons and show token count/latency in the UI.
- **Session list polish**
  - Show last-updated time and sort sessions by recency.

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
- **Upload limits** (size/pages) and clearer error messages
- **Rate limiting / abuse protection**
- **PII warning / deployment guidance**
- **Secret hygiene** (keep `.env` local, rotate exposed keys)

## Suggested next implementation (Step 18)

**Open the cited page in a PDF viewer**

Why this is a strong next step:
- Citation-to-evidence navigation already works; the missing piece is the original document page.
- It completes the verification loop: answer -> source chunk -> original page.

Suggested scope:
- Persist uploaded files to a local uploads directory keyed by `doc_id` (with size limits).
- Add an endpoint to stream the original file for a document.
- Extend source cards with an "Open page" link using a PDF viewer page fragment.
- Add tests for file storage/serving and keep TXT/MD sources text-only.
