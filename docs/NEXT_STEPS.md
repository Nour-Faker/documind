# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Real user value (recommended next)
- **Modern UI/UX redesign**
  - Why: the current interface is functional but visually plain; a polished design makes the grounded RAG workflow clear and demo-ready.
  - Learn: design systems (tokens, typography, spacing), responsive layouts, accessible controls, empty/loading states.
  - Scope: CSS/HTML/UI-only; keep all API contracts and JS behavior intact.
- **Copy/share link for selected source**
  - One-click copy of the original-file page link from source cards.
- **Eval dashboard polish**
  - Add trend charts/history filters for eval runs.

## Priority 2 - RAG quality
- **Stronger evaluation**
  - Add more gold cases (multi-doc, tricky negatives, paraphrases).
  - Track retrieval/rerank metrics separately (recall@k, MRR, hit rate), not just answer keywords.
- **Chunking experiments**
  - Tune chunk size/overlap per file type; try heading-aware chunking.
- **Retrieval tuning**
  - Tune hybrid weights (`vector` vs `BM25`), top-k candidate sizes, thresholds.

## Priority 3 - Product/engineering
- **Auth + per-user document isolation**
- **Persistent metadata DB** (SQLite/Postgres) for docs/users/eval metadata
- **Observability**: structured logs + timing per stage (extract/chunk/embed/retrieve/rerank/generate)

## Priority 4 - Safety and polish
- **Upload limits** (size/pages) and clearer error messages (partially done: file size limit + 25 MB cap)
- **Rate limiting / abuse protection**
- **PII warning / deployment guidance**
- **Secret hygiene** (keep `.env` local, rotate exposed keys)

## Suggested next implementation (Step 33)

**Retrieval-aware evaluation + source link copy**

Why this is a strong next step:
- DocuMind's key teaching point is *why* a chunk was selected; measuring retrieval separately from the final answer makes that concrete.
- Small, testable improvement with no API contract changes.

Suggested scope:
- Add `recall@k`, `MRR`, and `grounded accuracy` to `eval/run_eval.py` reports.
- Extend the gold set with paraphrases and negative cases.
- Add a one-click "Copy page link" button to source cards.
