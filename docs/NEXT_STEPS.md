# What to Add Next (Prioritized)

This roadmap focuses on making DocuMind more useful in the real world and better for learning RAG.

## Priority 1 - Demo & UX polish (recommended next)
- **Modern UI/UX redesign**
  - Why: the interface is functional but visually plain; a polished design system makes the grounded RAG workflow clear and demo-ready.
  - Learn: design tokens, responsive layouts, accessible controls, empty/loading states, light/dark theme.
  - Scope: CSS/HTML/UI-only; keep all API contracts and JS behavior intact.
- **Demo kit + repo presentation**
  - Curated sample documents, scripted 5-minute walkthrough, screenshots, polished README with badges and architecture diagram.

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

## Suggested next implementation (Step 34)

**Modern UI/UX redesign**

Why this is a strong next step:
- The backend, evaluation, and demo workflow are complete; presentation is now the highest-impact improvement for a GitHub portfolio project.
- Pure front-end work with no API/RAG contract risk.

Suggested scope:
- Design tokens (color, typography, radius, spacing, shadows) + light/dark themes.
- Responsive two-column workspace, clear step hierarchy, feature chips, stats bar, toasts, improved empty/loading states.
- Accessibility (focus rings, labels, aria-live status) and keyboard shortcut legend.
