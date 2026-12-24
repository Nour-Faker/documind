# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.
Steps 1-35 are complete and pushed; the items below are future enhancements.

## Priority 1 - RAG quality
- **Chunking experiments**
  - Tune chunk size/overlap per file type; try heading-aware chunking.
  - Measure impact with `eval/run_eval.py --compare` and `eval/metrics.py`.
- **Retrieval tuning**
  - Tune BM25/vector hybrid weights, top-k candidate sizes, rerank thresholds.
- **Stronger evaluation**
  - Add multi-document gold cases and more tricky negatives/paraphrases.

## Priority 2 - Product/engineering
- **Auth + per-user document isolation** (required before any shared deployment)
- **Persistent metadata DB** (SQLite/Postgres) for doc metadata, jobs, and eval history
- **Observability**: structured logs + per-stage timing (extract/chunk/embed/retrieve/rerank/generate)

## Priority 3 - Safety and operations
- **Rate limiting / abuse protection**
- **PII warning / deployment guidance**
- **Secret hygiene** (keep `.env` local, rotate exposed keys)

## Completed (Steps 36-37)
- Step 36: per-stage pipeline timing in API, SSE, and UI.
- Step 37: heading-aware chunking + `eval/compare_chunking.py` A/B evaluation.

## Previously suggested next implementation (Step 36 - done)


**Heading-aware chunking + A/B retrieval evaluation**

Why: chunk boundaries directly affect citation precision and rerank quality, and the
eval harness now reports retrieval (`hit@5`, `mean recall@5`, `MRR`) separately from
answer wording — so improvements are measurable rather than anecdotal.

Suggested scope:
- Add a Markdown/heading-aware chunking strategy in `app/services/chunker.py` (optional).
- Add unit tests for boundary behavior and run `eval/run_eval.py --compare` on both strategies.
- Document trade-offs in `docs/ARCHITECTURE.md` and `docs/LEARNING.md`.
