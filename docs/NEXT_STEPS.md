# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Better source UX** (best next step)
  - Why: citations are the trust layer; users should inspect them quickly.
  - Learn: progressive disclosure, copy-to-clipboard, highlighting retrieved text.
- **Session management polish**
  - Rename chat sessions, clear chat, show last updated time in UI.
- **Streaming controls**
  - Add stop/regenerate buttons and show token count/latency in the UI.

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

## Suggested next implementation (Step 16)

**Better source UX (inspectable citations)**

Why this is a strong next step:
- Grounded answers are only useful when people can verify them.
- Current sources are readable but flat; users need faster navigation.

Suggested scope:
- Click-to-expand/collapse source chunks.
- Copy source text and jump to the cited page/chunk.
- Show why a chunk was selected (hybrid/rerank scores explained in plain language).
- Add tests for any new API/UI-facing metadata.
