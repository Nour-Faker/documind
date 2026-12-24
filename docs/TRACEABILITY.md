# Traceability & Project Steps

This repo is intentionally built step by step so you can follow how a simple RAG demo becomes a fuller project.

## How to read this

- Each **step** has a goal, what changed, and the matching Git commit/branch.
- Use `git log --oneline --decorate --graph --all` to see the full history.
- Branches named `step/*` mark milestones (so you can checkout a specific stage).

## Step log

| Step | Goal | Branch | Commit | Status |
|---|---|---|---|---|
| 1. MVP RAG pipeline | Upload PDF, chunk, embed, store in Chroma, ask with Ollama, rerank | `step/01-mvp-rag-pipeline` | `2c3c2f1` | Done |
| 2. README / project explanation | Explain the pipeline and architecture | `step/02-docs-readme` | `daa6f7b` | Done |
| 3. Grounded RAG app + UI | Fix core bugs, add citations/grounded flag, document list/delete, small web UI, learning docs | `step/03-grounded-rag-ui` | `9d3dfc3` | Done |
| 4. OCR fallback | Index scanned/image-only PDFs via local OCR | `step/04-ocr-fallback` | `34e5102` | Done |
| 5. Hybrid retrieval | Combine BM25 (keyword) + vector search for better retrieval | `step/05-hybrid-retrieval` | `f59a86d` | Done |
| 6. Tests + CI | Add unit tests and GitHub Actions CI for core RAG logic | `step/06-tests-ci` | `0bd1382` | Done |
| 7. Hugging Face provider | Add HF embedding/LLM provider option alongside Ollama | `step/07-hf-provider-option` | `b26c245` | Done |
| 8. Evaluation starter | Add gold Q&A set and API evaluation runner | `step/08-evaluation-starter` | `cc40759` | Done |
| 9. Eval compare + branding + TXT/MD | Compare hybrid vs vector, improve branding, support TXT/MD ingestion | `step/09-eval-compare-and-branding` | `3b95521` | Done |
| 11. Eval dashboard/history | Save eval run history and generate a markdown dashboard for comparisons | `step/11-eval-dashboard-history` | `6dfe88f` | Done |
| 12. Documentation architecture guide | Document full architecture, tools, logic, and learning path | `step/12-documentation-architecture-guide` | `55d8fae` | Done |
| 13. Chat history sessions | Add per-document chat sessions for follow-up questions | `step/13-chat-history-sessions` | `8f31980` | Done |
| 14. Persist chat sessions (SQLite) | Persist chat sessions/messages across restarts with local SQLite | `step/14-persist-sessions-streaming` | `5a9e7a2` | Done |
| 15. Streaming answers (SSE) | Stream answer tokens via `/ask/stream`, render partial answers in the UI, keep final grounded+citations contract | `step/15-streaming-answers` | `ba19ba1` | Done |
| 16. Better source UX | Expandable/copyable source chunks, clickable citations, and plain-language source selection explanations | `step/16-source-ux` | `594f76a` | Done |
| 17. Session management polish | Rename chat sessions and clear messages while keeping the session | `step/17-session-management` | `397cc6e` | Done |
| 18. Open cited PDF page | Store original uploads locally and link source cards to the original file/page | `step/18-pdf-page-viewer` | `dd5b075` | Done |
| 19. Streaming controls | Stop/regenerate ask requests and show elapsed/stream progress in the UI | `step/19-streaming-controls` | `691ddb6` | Done |
| 20. Session list polish | Show session recency metadata and filter sessions by title in the UI | `step/20-session-list-polish` | `f1f6712` | Done |
| 21. Document metadata view | Expose and show document indexing metadata in API/UI | `step/21-document-metadata-view` | `c419985` | Done |
| 22. Streaming UX polish | Improve streaming usability with copy, auto-scroll, and clearer partial/stopped state | `step/22-streaming-ux-polish` | `c902e36` | Done |
| 23. Answer export | Copy/download latest answer as Markdown with citations | `step/23-answer-export` | `3ce3624` | Done |
| 24. Document detail panel | Expandable per-document metadata + chunk preview panel with original-file link | `step/24-document-detail-panel` | `3e265bd` | Done |
| 25. Multi-document chat selection guardrails | Show session doc association and clear mismatched sessions on doc switch/ask | `step/25-chat-doc-guardrails` | `869fd05` | Done |
| 26. Drag-and-drop upload | Drop a single PDF/TXT/MD file onto the upload zone | `step/26-drag-drop-upload` | `43fc30a` | Done |
| 27. Upload stage feedback | Show upload stage checklist and elapsed time during indexing | `step/27-upload-stage-feedback` | `0c85b2c` | Done |
| 28. Session export | Copy/download a chat session as Markdown | `step/28-session-export` | `69bea5c` | Done |
| 29. Keyboard shortcuts | Ctrl/Cmd+Enter to ask, Esc to stop, focus question after upload | `step/29-keyboard-shortcuts` | `fdefcd8` | Done |
| 30. Question templates | Clickable prompt starters that prefill common grounded questions | `step/30-prompt-starters` | `3b461e5` | Done |
| 31. Real upload progress | Server-side upload stage progress via SSE/status endpoint (backward-compatible) | `step/31-upload-progress-sse` | `c414f65` | Done |
| 32. Background ingestion | Durable SQLite upload jobs, 202 background mode, reconnect-safe SSE | `step/32-background-upload-jobs` | `1db2e78` | Done |
| 33. Eval metrics & source link | Retrieval-aware metrics (recall@k/MRR), extended gold set, copy source page link | `step/33-eval-metrics-source-link` | `f517de8` | Done |
| 34. UI/UX redesign | Responsive design system, light/dark themes, stats bar, toasts, accessible controls | `step/34-ui-ux-redesign` | `5f4acff` | Done |
| 35. Demo kit & repo polish | Scripted demo, curated samples, screenshots, LICENSE/CONTRIBUTING/CHANGELOG, badges, CI JS check | `step/35-demo-kit-github-polish` | `f9f7e10` | Done |
| 36. Stage timing | Request-scoped timing for validate/retrieve/rerank/generate in API, SSE meta/done, and UI | `step/36-stage-timing` | `edfc0e3` | Done |
| 37. Heading-aware chunking & A/B eval | Optional `chunk_strategy=headings`, metadata, `eval/compare_chunking.py`, UI selector | `step/37-heading-chunking-ab` | `ef683a0` | Done |
| 38. Complete documentation suite | Deep dive, model math, full API reference, glossary, doc map, config/doc accuracy pass | `step/38-complete-documentation` | _pending_ | In progress |

## What each step means (learning)

### Step 1 - MVP RAG pipeline
**Human problem:** "I have a PDF and need answers from it."
**RAG concepts:** ingestion, chunking, embeddings, vector store, retrieval, reranking, generation.
**Key code:** `app/services/*`, `app/routers/upload.py`, `app/routers/ask.py`.

### Step 2 - README / project explanation
**Human problem:** others (and future you) need to understand the project.
**RAG concepts:** pipeline explanation, architecture, tradeoffs.

### Step 3 - Grounded RAG app + UI
**Human problem:** users need trustworthy, verifiable answers (not hallucinations).
**RAG concepts:** grounding, citations, page provenance, retrieval/rerank visibility, "not found" behavior.
**Key additions:** `grounded` response, page/chunk citations, `/` web UI, docs list/delete, `docs/PROJECT_GUIDE.md`.

### Step 4 - OCR fallback
**Human problem:** many real PDFs are scanned (no text layer).
**RAG concepts:** ingestion robustness; OCR quality affects downstream chunking/retrieval.
**Key additions:** `pypdfium2` rendering + `rapidocr-onnxruntime` OCR fallback in `app/services/pdf.py`.

### Step 5 - Hybrid retrieval
**Human problem:** semantic search misses exact keywords/names/numbers; keyword search misses paraphrases.
**RAG concepts:** BM25 keyword retrieval + vector semantic retrieval, score fusion, better recall.
**Key additions:** `app/services/bm25.py`, hybrid mode in `app/services/retriever.py`, `retrieval_mode` in API/UI.

### Step 6 - Tests + CI
**Human problem:** code changes can silently break retrieval logic.
**RAG/engineering concepts:** regression tests for chunking/retrieval fusion; CI automation.
**Key additions:** `tests/`, `.github/workflows/ci.yml`.

### Step 7 - Hugging Face provider
**Human problem:** users may not want Ollama-only setup.
**RAG concepts:** provider abstraction; embeddings/generation backends are swappable.
**Key additions:** provider settings in `embedder.py` and `ask.py`.

### Step 8 - Evaluation starter
**Human problem:** "seems to work" is not enough; we need repeatable checks.
**RAG concepts:** groundedness checks, retrieval signal (expected pages), answer signal (keywords).
**Key additions:** `eval/gold_clinic.json`, `eval/run_eval.py`.

### Step 9 - Eval compare + branding + TXT/MD
**Human problem:** prove hybrid retrieval helps and support common non-PDF notes.
**RAG concepts:** A/B retrieval comparison (hybrid vs vector), broader ingestion formats.
**Key additions:** eval compare mode, TXT/MD upload support, DocuMind branding.

### Step 11 - Eval dashboard/history
**Human problem:** one-off eval results are hard to track over time.
**RAG/engineering concepts:** experiment history, lightweight reporting dashboard.
**Key additions:** `eval/reports/history.json` append + `eval/make_dashboard.py`.

### Step 12 - Documentation architecture guide
**Human problem:** the project needs to be understandable by humans (and future you), not just runnable.
**Learning concepts:** architecture, data flow, tool choices, RAG logic, debugging mental model.
**Key additions:** `docs/ARCHITECTURE.md`, `docs/LEARNING.md`, refreshed README/project guide.

### Step 13 - Chat history sessions
**Human problem:** real users ask follow-up questions ("what about Saturday?", "and the price?").
**RAG concepts:** conversational context, follow-up-aware retrieval query, session state.
**Key additions:** `app/services/chat_store.py`, `app/routers/sessions.py`, session-aware `/ask`, chat UI.

### Step 14 - Persist chat sessions (SQLite)
**Human problem:** chat history should survive API restarts.
**RAG/engineering concepts:** local persistence layer, session/message schema, DB-backed state.
**Key additions:** SQLite-backed `app/services/chat_store.py`, `CHAT_DB_PATH` config, persistence test.

### Step 15 - Streaming answers (SSE)
**Human problem:** local LLM answers feel slow when the UI waits for the full response.
**RAG/engineering concepts:** shared retrieval/prompt preparation, incremental generation, SSE event protocol, final-answer contract.
**Key additions:** `/api/v1/ask/stream`, Ollama `stream=True`, Hugging Face `TextIteratorStreamer`, UI token rendering, streaming unit tests.

### Step 16 - Better source UX
**Human problem:** citations are only useful if a person can inspect and understand them quickly.
**RAG concepts:** evidence inspection, explainable retrieval, rank/selection signals, citation-to-evidence navigation.
**Key additions:** `rank` + `selection_reasons[]` + `score_summary` in `SourceChunk`, expandable/copyable source cards, clickable citations, source UX tests.

### Step 17 - Session management polish
**Human problem:** long-lived chats need readable names and a way to start over without deleting the session.
**RAG/engineering concepts:** session metadata mutation, destructive-action safety (clear vs delete), DB-backed state refresh.
**Key additions:** `PATCH /sessions/{id}` rename, `DELETE /sessions/{id}/messages` clear, UI buttons, store/router tests.

### Step 18 - Open cited PDF page
**Human problem:** users need to verify an answer in the original document, not just the extracted chunk.
**RAG/engineering concepts:** original-file storage, safe file serving, citation deep links (`#page=n`), upload size limits.
**Key additions:** `app/services/file_store.py`, `UPLOADS_DIR`/`MAX_UPLOAD_MB`, `GET /documents/{doc_id}/file`, UI "Open page" links, file-store tests.

### Step 19 - Streaming controls
**Human problem:** long local-model answers need a way to stop, retry, and understand progress.
**RAG/engineering concepts:** SSE/client cancellation (`AbortController`), request state management, UX for latency.
**Key additions:** Stop/Regenerate buttons, elapsed time + streamed chunk/char counts, last-question rerun; no API contract change.

### Step 20 - Session list polish
**Human problem:** as chat sessions accumulate, users need to find and resume the right one quickly.
**RAG/engineering concepts:** session metadata UX, client-side filtering/sorting, recency (`updated_at`).
**Key additions:** session title filter, updated-time labels in session picker, recency sorting in UI, session status shows last update.

### Step 21 - Document metadata view
**Human problem:** users need to know what was indexed (type/pages/OCR/original file) to trust and debug answers.
**RAG/engineering concepts:** metadata persistence, API response evolution, UI transparency.
**Key additions:** file type/pages/OCR metadata stored at upload, `/documents` returns metadata + `has_original_file`, UI shows metadata per document.

### Step 22 - Streaming UX polish
**Human problem:** streaming answers were controllable but still awkward to use during/after stop.
**RAG/engineering concepts:** UI state handling for partial async results, non-destructive cancellation UX.
**Key additions:** copy-answer button, auto-scroll toggle, preserved partial answer with explicit stopped/partial banner; no API contract change.

### Step 23 - Answer export
**Human problem:** grounded answers are useful beyond the browser, but users need a portable format that keeps citations.
**RAG/engineering concepts:** exporting structured answers + provenance, client-side file/blob download.
**Key additions:** Copy Markdown / Download .md, source metadata + original links, clear partial-answer export state; no API contract change.

### Step 24 - Document detail panel
**Human problem:** users need to inspect what was actually indexed before trusting an answer.
**RAG/engineering concepts:** chunk-level introspection, detail endpoints, preview/limit design.
**Key additions:** `GET /documents/{doc_id}/details` (`DocumentDetail`, `DocumentChunkPreview`), `get_document_detail()` service, expandable Details panel in document cards, tests.

### Step 25 - Multi-document chat selection guardrails
**Human problem:** switching documents with an active chat could mix one document's session with another document's questions.
**RAG/engineering concepts:** request validation, UI state consistency, defensive clearing of stale context.
**Key additions:** session-document hint in UI, auto-clear mismatched session on doc switch/ask, API mismatch test; no API contract change.

### Step 26 - Drag-and-drop upload
**Human problem:** selecting files through a picker adds friction for the most common action.
**RAG/engineering concepts:** browser drag/drop events, client-side validation reusing existing API.
**Key additions:** drop-zone UI, shared upload handler, single-file/extension validation; no API contract change.

### Step 27 - Upload stage feedback
**Human problem:** OCR/embedding can take a while; users need clear progress cues without misleading fake percentages.
**RAG/engineering concepts:** request lifecycle states, honest progress UX, elapsed-time feedback.
**Key additions:** 3-stage upload checklist tied to real request lifecycle, elapsed counter during server processing, final/failure elapsed time; no API contract change.

### Step 28 - Session export
**Human problem:** useful grounded conversations should be portable for saving/sharing.
**RAG/engineering concepts:** reusing structured Markdown formatting, client-side blob/file download.
**Key additions:** Copy chat / Export .md buttons, session Markdown builder (role/timestamp/grounded status + doc association), shared download helper; no API contract change.

### Step 29 - Keyboard shortcuts
**Human problem:** repeated ask/stop interactions are faster with keyboard control.
**RAG/engineering concepts:** document-level keydown handling, state-aware shortcut gating, focus management.
**Key additions:** Ctrl/Cmd+Enter to ask, Escape to stop in-flight request, auto-focus question after upload, footer shortcut hint; no API contract change.

### Step 30 - Question templates / prompt starters
**Human problem:** new users often don't know what to ask first.
**RAG/engineering concepts:** UX affordances for grounded questioning (templates as input hints, not model behavior changes).
**Key additions:** clickable prompt chips that prefill and focus the question box (no auto-ask, no API contract change).

### Step 31 - Real server-side upload progress
**Human problem:** OCR/embedding uploads are slow and users need trustworthy stage feedback.
**RAG/engineering concepts:** server-side progress tracking, SSE, backward-compatible API evolution.
**Key additions:** optional `upload_id` on `POST /upload`, in-memory progress tracker, progress status + SSE endpoints, UI consumes real stage events; existing upload contract preserved.

### Step 32 - Background ingestion + durable upload jobs
**Human problem:** slow OCR/embedding uploads block the request and progress is lost on reconnect/restart.
**RAG/engineering concepts:** background workers, SQLite job persistence, SSE revisions (`Last-Event-ID`), restart-safe failure detection.
**Key additions:** `app/services/job_store.py`, optional `background=true` (`202`) on `POST /upload`, `/upload/jobs`, reconnect-safe SSE, UI polling fallback; synchronous `201` contract preserved.

### Step 33 - Retrieval-aware evaluation + source link copy
**Human problem:** pass/fail scores hide whether retrieval or generation failed, and users want a shareable link to the exact cited page.
**RAG/engineering concepts:** recall@k, hit@k, MRR, negative test cases, provenance links.
**Key additions:** `eval/metrics.py`, `eval/gold_clinic_extended.json`, metrics in eval reports/history, "Copy page link" button on source cards; no API contract change.

### Step 34 - Modern UI/UX redesign
**Human problem:** the demo interface looked dated and did not make the grounded workflow obvious at a glance.
**RAG/engineering concepts:** design tokens, visual hierarchy, responsive layout, light/dark theming, accessible status announcements.
**Key additions:** redesigned `app/static/index.html` with hero, live stats, two-step workspace, dropzone, stage checklist, toasts, theme toggle, and accessible focus styles; all existing DOM IDs, JS handlers, and API contracts preserved.

### Step 35 - Demo kit & GitHub presentation polish
**Human problem:** a strong local-first project needs a clear story, reproducible demo, and polished repository presentation for GitHub visitors.
**RAG/engineering concepts:** demo scripting, negative grounding cases, visual documentation, CI hygiene, open-source repo conventions.
**Key additions:** `docs/DEMO.md`, `demo/` sample documents, `docs/images/` screenshots, `LICENSE`, `CONTRIBUTING.md`, `CHANGELOG.md`, README badges/preview/Docker notes, and UI JS syntax check in CI.

### Step 36 - Per-stage pipeline timing
**Human problem:** slow local LLM/OCR answers gave no clue whether time was spent retrieving, reranking, or generating.
**RAG/engineering concepts:** request-scoped observability, `ContextVar`-based instrumentation, additive API evolution, time-to-first-token.
**Key additions:** `app/services/timing.py`, optional `timing` on `AskResponse`, SSE `meta.timing`, UI pipeline timing line + Markdown export line; no behavioral or contract changes.

### Step 37 - Heading-aware chunking & A/B evaluation
**Human problem:** fixed-size recursive splits can separate a section title from its content, hurting retrieval on structured documents.
**RAG/engineering concepts:** chunk boundary strategies, heading-prefix context enrichment, controlled A/B evaluation, retrieval metric deltas.
**Key additions:** `strategy` in `app/services/chunker.py`, `chunk_strategy` upload parameter + stored metadata, `eval/compare_chunking.py`, UI chunking selector; default behavior unchanged.

### Step 38 - Complete documentation suite
**Human problem:** the project had grown to 37 steps of RAG logic, models, APIs, storage, and UI behavior, but a newcomer had to read the source to understand *why* each piece exists.
**RAG/engineering concepts:** grounding and refusal heuristics, embeddings + cosine similarity, Okapi BM25 (IDF/saturation/length normalization), min-max hybrid fusion, cross-encoder vs bi-encoder, SSE framing and reconnect tokens, SQLite job/session schemas, retrieval-vs-answer metrics, local-first privacy boundaries.
**Key additions:** `docs/DEEP_DIVE.md` (concept-by-concept and module-by-module logic, exact constants, data flows, schemas, failure modes, trade-offs), `docs/MODELS.md` (every model with formulas and worked examples), `docs/API_REFERENCE.md` (all endpoints, payloads, SSE frames, error matrix), `docs/GLOSSARY.md` (plain-English term map), plus documentation map, config (`JOBS_DB_PATH`), link, and accuracy updates across README, ARCHITECTURE, LEARNING, PROJECT_GUIDE, DEMO, CONTRIBUTING, eval/README, `.env.example`; no runtime/API behavior changes.

## Branch / milestone convention

- `main` = latest working state.
- `step/0X-*` = milestone branch for a step (remarkable checkpoints).
- Commits use conventional messages (`feat:`, `docs:`, `fix:`) so history is readable.

## Useful commands

```bash
# see all milestones
git branch --list "step/*"

# see history as a graph
git log --oneline --decorate --graph --all

# jump to a milestone
git checkout step/03-grounded-rag-ui
```

