# Changelog

Milestone-based history. See `docs/TRACEABILITY.md` for the full branch/commit log.

## v1.27.0 - Heading-aware chunking & A/B evaluation (Step 37)
- Added optional `chunk_strategy=headings` on `POST /api/v1/upload` (sync and `background=true`); default `recursive` is unchanged.
- Heading-aware chunks carry section headings into the embedded text and expose `heading` + `chunk_strategy` metadata.
- Added `eval/compare_chunking.py` to A/B test recursive vs heading-aware chunking on identical gold questions.
- UI exposes a chunking selector and displays the indexed strategy; document detail reports `chunk_strategy`.

## v1.26.0 - Per-stage pipeline timing (Step 36)
- Added `app/services/timing.py` with a request-scoped `StageTimer` and `format_timing`.
- `AskResponse.timing` and SSE `meta.timing` now report `validate`, `retrieve`, `rerank`, `generate`, `first_token_ms`, and `total_ms` (additive).
- UI displays a pipeline timing line with tooltip and includes it in Markdown exports.

## v1.25.0 - Demo kit & GitHub presentation (Step 35)
- Added `docs/DEMO.md` with a scripted 5-minute walkthrough and troubleshooting table.
- Added curated sample files in `demo/` (digital PDF, scanned OCR PDF, Markdown FAQ).
- Added light/dark UI screenshots in `docs/images/`, referenced from `README.md`.
- Added `LICENSE` (MIT), `CONTRIBUTING.md`, `CHANGELOG.md`, README badges, Docker notes.
- CI also verifies UI JavaScript syntax.

## v1.24.0 - Modern UI/UX redesign (Step 34)
- Redesigned `app/static/index.html` with CSS design tokens, light/dark themes,
  hero, live stats bar, two-step workspace, toasts, and accessible status regions.
- Preserved all DOM IDs, JS handlers, and API contracts.

## v1.23.0 - Retrieval-aware evaluation & source links (Step 33)
- Added `eval/metrics.py` (`recall@k`, `page_hit`, `MRR`, `grounded_accuracy_pct`)
  and `eval/gold_clinic_extended.json` (paraphrases + negative cases).
- Reports now separate retrieval quality from answer quality.
- Added a **Copy page link** action to source cards.

## v1.22.0 - Background ingestion & durable upload jobs (Step 32)
- Added `app/services/job_store.py` (SQLite job persistence with restart detection).
- Added optional `background=true` (`202`) mode on `POST /api/v1/upload`,
  `/api/v1/upload/jobs`, and reconnect-safe SSE (`Last-Event-ID`).
- UI uses background ingestion with SSE + polling fallback.

## v1.21.0 - Real server-side upload progress (Step 31)
- Optional `upload_id` on `POST /api/v1/upload`, status + SSE progress endpoints,
  and real stage feedback in the UI.

## Earlier milestones (Steps 1-30)
- Grounded Q&A with citations, OCR fallback, hybrid BM25 + vector retrieval,
  cross-encoder reranking, SQLite chat sessions, SSE streaming with
  stop/regenerate/timing/export, inspectable citations, original PDF page links,
  document metadata & detail panels, drag-and-drop upload, keyboard shortcuts,
  prompt starters, Hugging Face provider option, evaluation runner & dashboard,
  tests and GitHub Actions CI.
