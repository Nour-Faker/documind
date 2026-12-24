# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Demo & repo presentation (recommended next)
- **Demo kit**
  - Curated sample documents with a scripted 5-minute walkthrough, expected grounded/ungrounded outputs, and troubleshooting.
  - Screenshots/readme preview so GitHub visitors understand the app in 10 seconds.
- **GitHub polish**
  - README badges, quick-start, architecture diagram, API reference, limitations, `LICENSE`, `CONTRIBUTING.md`, `CHANGELOG.md`.

## Priority 2 - RAG quality
- **Stronger evaluation**
  - Add gold cases for multiple documents and more tricky negatives.
- **Chunking experiments**
  - Tune chunk size/overlap per file type; try heading-aware chunking.
- **Retrieval tuning**
  - Tune hybrid weights (`vector` vs `BM25`), top-k candidate sizes, thresholds.

## Priority 3 - Product/engineering
- **Auth + per-user document isolation**
- **Persistent metadata DB** (SQLite/Postgres) for docs/users/eval metadata
- **Observability**: structured logs + timing per stage (extract/chunk/embed/retrieve/rerank/generate)

## Priority 4 - Safety and polish
- **Rate limiting / abuse protection**
- **PII warning / deployment guidance**
- **Secret hygiene** (keep `.env` local, rotate exposed keys)

## Suggested next implementation (Step 35)

**Demo kit + polished GitHub presentation**

Why this is a strong next step:
- The backend, retrieval, evaluation, and UI are complete; the remaining gap is making the project immediately understandable and demoable from GitHub.

Suggested scope:
- `docs/DEMO.md`, `demo/` with curated sample docs and a scripted Q&A flow.
- `docs/images/` screenshots referenced from `README.md`.
- `LICENSE`, `CONTRIBUTING.md`, `CHANGELOG.md`, README badges and architecture overview.
