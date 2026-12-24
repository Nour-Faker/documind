# Architecture

This document explains how DocuMind is structured, how data flows through it, and the main design decisions.

> For a complete, line-by-line explanation of every concept, model, and formula, see [`DEEP_DIVE.md`](DEEP_DIVE.md), [`MODELS.md`](MODELS.md), [`API_REFERENCE.md`](API_REFERENCE.md), and [`GLOSSARY.md`](GLOSSARY.md).

## 1. System goal

DocuMind solves a practical "document overload" problem: a person has long documents (PDF/TXT/MD) and needs a trustworthy answer quickly.

The system is designed around **grounded RAG**:
- retrieve relevant document chunks first,
- generate an answer only from those chunks,
- return citations so a human can verify.

It is intentionally local-first and explicit (no black-box RAG framework orchestrating everything).

## 2. High-level architecture

```text
                    +-----------------------------+
                    |        User interfaces      |
                    |  - Web UI (/)               |
                    |  - Swagger (/docs)          |
                    |  - HTTP clients / scripts   |
                    +-------------+---------------+
                                  |
                                  v
                    +-----------------------------+
                    |        FastAPI app         |
                    | app/main.py                 |
                    | - mounts routers            |
                    | - serves static UI          |
                    | - health/debug endpoints    |
                    +-------------+---------------+
                                  |
          +-----------------------+------------------------+
          |                                                |
          v                                                v
+-------------------------+                    +---------------------------+
| Upload/index pipeline   |                    | Ask/query pipeline        |
| app/routers/upload.py   |                    | app/routers/ask.py        |
+-----------+-------------+                    +-------------+-------------+
            |                                                |
            v                                                v
+-------------------------+                    +---------------------------+
| Text extraction         |                    | Session history (optional) |
| services/pdf.py         |                    | services/chat_store.py    |
| - PDF text (pypdf)      |                    | - recent turns per doc    |
| - OCR fallback          |                    +-------------+-------------+
|   (pypdfium2+RapidOCR)  |                                  |
+-----------+-------------+                                  v
            |                                  +---------------------------+
            v                                  | Retriever                 |
+-------------------------+                    | services/retriever.py     |
| Chunking                |                    | - embed question          |
| services/chunker.py     |                    | - vector search (Chroma)  |
| - recursive split       |                    | - BM25 keyword search     |
| - overlap               |                    | - hybrid fusion           |
| - page/chunk metadata   |                    +-------------+-------------+
+-----------+-------------+                                  |
            |                                                v
            v                                  +---------------------------+
+-------------------------+                    | Reranker                  |
| Embeddings              |                    | services/reranker.py      |
| services/embedder.py    |                    | - cross-encoder scoring   |
| - Ollama or HuggingFace |                    +-------------+-------------+
+-----------+-------------+                                  |
            |                                                v
            v                                  +---------------------------+
+-------------------------+                    | LLM answer generation     |
| Vector store            |                    | app/routers/ask.py        |
| ChromaDB (local)        |                    | - grounded prompt         |
| services/retriever.py   |                    | - Ollama or HuggingFace   |
| - persistent collection  |                   | - answer + sources        |
+-------------------------+                    +---------------------------+
```

## 3. Components and responsibilities

| Component | File(s) | Responsibility |
|---|---|---|
| API entrypoint | `app/main.py` | Creates FastAPI app, mounts routers under `/api/v1`, serves UI at `/`, exposes `/health` and `/debug/{doc_id}`. |
| Upload router | `app/routers/upload.py` | Upload/index/list/delete/serve original files; validates file type/size, stores original upload, and reports real upload stages via progress endpoints/SSE. |
| Ask router | `app/routers/ask.py` | Validates question request, loads session history (optional), retrieves+ranks context, builds grounded prompt, calls LLM, returns answer/citations via JSON (`/ask`) or SSE (`/ask/stream`). |
| Sessions router | `app/routers/sessions.py` | Creates/lists/reads/renames/deletes chat sessions and clears messages for follow-up questions. |
| PDF/text extraction | `app/services/pdf.py` | Extracts PDF text page-by-page from bytes/file; detects scanned/empty pages and falls back to OCR. |
| Chunking | `app/services/chunker.py` | Splits text into overlapping chunks; preserves page provenance (`[[PAGE N]]` markers). |
| Embeddings | `app/services/embedder.py` | Converts text to vectors. Provider-swappable (`ollama` or `huggingface`), lazy imports. |
| Retrieval/storage | `app/services/retriever.py` | Stores chunks+embeddings in Chroma; performs vector, BM25, or hybrid retrieval; lists/deletes docs. |
| BM25 | `app/services/bm25.py` | Small in-project BM25 keyword scorer (no external search engine). |
| Reranker | `app/services/reranker.py` | Cross-encoder reranks candidate chunks by (question, chunk) relevance. |
| Chat store | `app/services/chat_store.py` | SQLite-backed per-document chat sessions/messages for follow-up context, with rename and clear-messages operations. |
| Schemas | `app/models.py` | Pydantic request/response contracts and API validation. |
| Web UI | `app/static/index.html` | Static UI for upload (picker + drag-and-drop + stage feedback)/list/ask/delete, chat sessions (create/rename/clear/delete/filter/export, recency-sorted, doc-mismatch guardrails), streaming answers (stop/regenerate/timing/copy/auto-scroll), inspectable sources with original-file links, document metadata/detail panel, and Markdown answer/session export, keyboard shortcuts, prompt starters. |
| Evaluation | `eval/run_eval.py`, `eval/compare_chunking.py`, `eval/metrics.py`, `eval/gold_clinic*.json`, `eval/make_dashboard.py` | Runs API-level eval cases, A/B chunking comparisons, metric summaries, reports/history, and a markdown dashboard. |
| Tests/CI | `tests/*`, `.github/workflows/ci.yml` | Unit tests for core retrieval/chunking/chat logic; CI runs pytest on push/PR. |

## 4. Indexing flow (upload)

Endpoint: `POST /api/v1/upload`

1. **Validate input** (`upload.py`)
   - Accepts `.pdf`, `.txt`, `.md`.
   - Rejects unsupported extensions.
2. **Read/decode text**
   - PDF: `extract_text()` in `services/pdf.py` (page-aware).
   - TXT/MD: UTF-8 decode (with latin-1 fallback).
3. **PDF extraction details** (`services/pdf.py`)
   - Native extraction first using `pypdf`.
   - If extracted text is too small / pages look empty, and `OCR_ENABLED=true`, render pages with `pypdfium2` and OCR with `RapidOCR` (`rapidocr-onnxruntime`).
   - Per page: keep native text when good; use OCR when native text is weak.
   - Emits page markers: `[[PAGE N]] ...`.
4. **Chunking** (`services/chunker.py`)
   - `RecursiveCharacterTextSplitter` splits on paragraph/line/sentence/word boundaries.
   - Default: `chunk_size=500`, `chunk_overlap=80` (configurable in code).
   - Each chunk carries metadata: `chunk_index`, `page_number`, `text`.
5. **Embedding** (`services/embedder.py`)
   - Embeds every chunk.
   - Default provider: Ollama `nomic-embed-text`.
   - Optional provider: Hugging Face sentence-transformers model.
6. **Store in Chroma** (`services/retriever.py`)
   - One collection per document (`doc_<doc_id>`; legacy names also supported).
   - Stores: document text, embedding vector, metadata (`doc_id`, `source`, `chunk_index`, `page_number`, `created_at`).
   - Collection configured with cosine space (`hnsw:space: cosine`).
7. **Response**
   - Returns `doc_id`, `chunks_stored`, filename, and a human message (includes OCR note when used).

## 5. Query flow (ask)

Endpoints: `POST /api/v1/ask` (JSON) and `POST /api/v1/ask/stream` (SSE)

1. **Validate request** (`models.py` / FastAPI)
   - `doc_id`, `question`, `top_k`, `answer_style`, `retrieval_mode`, optional `language`, optional `session_id`.
2. **Confirm document exists** (`retriever.get_collection`).
3. **Load chat history (optional)** (`chat_store.py`)
   - If `session_id` is provided, validate session exists and belongs to the same `doc_id`.
   - Load recent messages for follow-up context.
4. **Retrieve candidates** (`retriever.retrieve_chunks`)
   - Build a retrieval query using the current question + recent user follow-up context (session-aware).
   - Embed question.
   - Vector search in Chroma (`n_results` larger when hybrid).
   - Compute vector similarity as `1 - cosine_distance` (clamped to [0,1]).
   - If `retrieval_mode=hybrid`:
     - load all chunks for the doc,
     - score them with BM25 (`services/bm25.py`),
     - min-max normalize vector and BM25 scores,
     - fuse: `hybrid_score = 0.7 * vector + 0.3 * bm25`.
   - If BM25 fails, fall back to vector-only.
5. **Rerank** (`services/reranker.py`)
   - Cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2` by default) scores `(question, chunk)` pairs.
   - Returns top `top_k`.
6. **Build grounded prompt** (`ask.py`)
   - Context includes source/page/chunk/similarity labels.
   - Includes recent chat history only to interpret follow-up phrasing (not as evidence).
   - Rules: use only context; if missing answer say exactly "I cannot find this information in the document."; cite sources.
7. **Generate answer**
   - Ollama chat (`CHAT_MODEL`) or Hugging Face text-generation (`HF_CHAT_MODEL`).
   - `/ask` waits for the complete answer.
   - `/ask/stream` yields incremental tokens through Ollama `stream=True` or Hugging Face `TextIteratorStreamer`.
8. **Persist chat turn (optional)**
   - Append user question + assistant answer to the session store.
9. **Return response**
   - `/ask`: `answer`, `grounded` (heuristic refusal-marker check), `sources` (text/page/chunk/similarity/rerank/hybrid), `retrieval_mode`, `session_id`, `chat_history`.
   - `/ask/stream`: `meta` -> `token`* -> `done` (same final response) or `error`.
   - Each source also carries `rank`, `selection_reasons[]`, and a plain-language `score_summary`.

## 6. Data model

### Stored per chunk (Chroma metadata)
- `doc_id` (string)
- `source` (original filename)
- `chunk_index` (int)
- `page_number` (int, optional; mainly for PDFs)
- `created_at` (UTC ISO timestamp)

### Persisted chat session (SQLite chat_store)
- `session_id`, `doc_id`, `title`, timestamps
- `messages[]`: `role` (`user`/`assistant`), `content`, `created_at`, optional `grounded`

### API schemas (Pydantic)
- `AskRequest`: question + retrieval/generation options + optional `session_id`.
- `SourceChunk`: evidence returned to the user (text, page/chunk, raw scores, rank, selection reasons, score summary).
- `AskResponse`: answer + `grounded` + sources + optional session history.
- SSE events: `meta` (ids/source_count), `token` (`text`), `done` (`AskResponse`), `error` (`detail`).
- `CreateSessionRequest`, `RenameSessionRequest`, `ChatSessionModel`, `ChatSessionDetail`, `SessionListResponse`.
- `UploadResponse`, `DocumentInfo`, `DocumentListResponse`.

## 7. Key design decisions

- **Grounding over fluency**: prompt forbids outside knowledge and returns `grounded=false` when context is insufficient.
- **Citations are first-class**: page/chunk/scores are returned so answers can be audited.
- **Explainable retrieval**: raw scores are useful for debugging, but `selection_reasons[]` and `score_summary` make source choice understandable to humans.
- **Hybrid retrieval**: vectors handle paraphrases; BM25 handles exact terms/numbers/names.
- **Two-stage ranking**: cheap vector/BM25 candidate retrieval + more accurate cross-encoder reranking.
- **Session-aware follow-ups**: chat history is used for follow-up understanding, but document chunks remain the evidence.
- **Streaming without changing RAG**: retrieval/reranking happen before the stream; only generation is incremental. The final `done` event keeps the same contract as `/ask`.
- **Client-side stream control**: the UI uses `AbortController` to stop requests and can regenerate the last question without changing API contracts.
- **Observability**: `app/services/timing.py` provides a request-scoped `StageTimer` bound via a `ContextVar`; `/ask` and `/ask/stream` report additive `timing` (`validate`, `retrieve`, `rerank`, `generate`, `first_token_ms`, `total_ms`). Timings are informational only and never affect retrieval or generation.
- **Front-end design system**: `app/static/index.html` is a dependency-free single-file SPA styled with CSS custom properties (design tokens), light/dark themes, responsive grid, accessible focus/status regions, and UI-only toasts. All DOM IDs and API interactions are preserved.
- **Evaluation metrics**: `eval/metrics.py` separates retrieval quality (recall@k, hit@k, MRR from ranked source pages) from answer quality (grounded accuracy, keyword coverage), using extended gold cases in `eval/gold_clinic_extended.json`.
- **Upload progress & background jobs**: upload route records stages (`queued/received/extracting/chunking/storing/done|error`) in a SQLite job store (`app/services/job_store.py`). `POST /upload?background=true` returns `202` and runs ingestion in a thread-pool worker; SSE streams revisions (`id:` + `Last-Event-ID` reconnect) with polling fallback, and jobs interrupted by a server restart are marked as errors. Omit `background=true` for the original synchronous `201` contract.
- **Document metadata**: upload stores file type/pages/OCR metadata in Chroma chunk metadata; `/documents` combines it with local file-store presence (`has_original_file`), and `/documents/{doc_id}/details` adds a preview of stored chunks.
- **Session/document guardrails**: API rejects `session_id` from another `doc_id` (400); UI shows session-document association and clears mismatched sessions on document switch/ask.
- **Local-first**: Ollama + local Chroma keep data on-machine by default.
- **Provider abstraction by env vars**: swap Ollama/Hugging Face without changing API shape.
- **Lazy imports for heavy deps**: avoids import-time failures and keeps lightweight unit tests/CI possible.
- **Resilient document listing**: skips broken legacy Chroma collections (`_type`/metadata issues) instead of failing the whole endpoint.

## 8. Configuration (env vars)

See `.env.example`.

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `CHAT_MODEL` | `tinyllama` | Ollama chat model |
| `EMBED_MODEL` | `nomic-embed-text` | Ollama embedding model |
| `LLM_PROVIDER` | `ollama` | `ollama` or `huggingface` |
| `EMBED_PROVIDER` | `ollama` | `ollama` or `huggingface` |
| `HF_CHAT_MODEL` | `Qwen/Qwen2.5-0.5B-Instruct` | HF chat model |
| `HF_EMBED_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | HF embedding model |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Cross-encoder reranker |
| `CHROMA_PATH` | `./chroma_db` | Chroma persistence path |
| `OCR_ENABLED` | `true` | Enable OCR fallback for scanned PDFs |
| `CHAT_DB_PATH` | `./chat_history.db` | SQLite file for persisted chat sessions/messages |
| `UPLOADS_DIR` | `./uploads` | Local storage for original uploaded files |
| `MAX_UPLOAD_MB` | `25` | Upload size limit (MB) |
| `JOBS_DB_PATH` | `./upload_jobs.db` | SQLite file for durable background upload jobs |

## 9. Failure modes and safeguards

- **Scanned PDF with no text layer**: OCR fallback; clear error if OCR produces nothing/missing deps.
- **No relevant chunks**: API returns a grounded "not found" response (`grounded=false`, empty sources).
- **LLM unavailable**: `/ask` returns 503; `/ask/stream` emits an `error` SSE event with provider-specific troubleshooting hint.
- **Legacy/broken Chroma collections**: listing skips bad collections and logs a warning.
- **Embedding/provider change**: existing vectors may be incompatible; re-index documents.
- **Chat sessions are local SQLite files**: persisted across restarts, but still no auth/multi-user isolation.

## 10. Observability and evaluation

- Runtime logs use simple `[pdf]`, `[store]`, `[retrieve]`, `[rerank]`, `[delete]` prefixes.
- `/health` exposes active config/provider/model names.
- `/debug/{doc_id}` exposes collection/chunk inspection for development.
- `eval/run_eval.py` measures end-to-end behavior (grounded flag, expected page, keyword signals) and supports hybrid vs vector comparison.
- **Chunking strategies**: `POST /api/v1/upload?chunk_strategy=recursive|headings` (default `recursive`). The `headings` strategy splits each page on Markdown `#`, ALL-CAPS, and `Label:` headings, prefixes each chunk with its heading for retrieval context, and stores `chunk_strategy` in document metadata. `eval/compare_chunking.py` indexes the same document twice and compares hit@5, mean recall@5, MRR, grounded accuracy, and pass rate (delta = headings - recursive).
- `eval/make_dashboard.py` renders a markdown summary from accumulated history.

## 11. Known limitations

- No authentication/multi-user isolation (chat DB, job DB, Chroma, and uploads are shared on one server instance).
- `grounded` is a refusal-marker heuristic, not formal entailment verification.
- OCR quality depends on scan quality.
- Eval is lightweight (sanity checks), not a full benchmark suite.
- Small local models may produce weaker answers even when retrieval is correct.
- Document metadata is inferred from repeated Chroma chunk metadata (no separate metadata DB).
- Original files are stored locally in `UPLOADS_DIR` (no per-user isolation); documents indexed before Step 18 have no stored original file.
