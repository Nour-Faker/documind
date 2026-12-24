# DocuMind Deep Dive — Every Concept, Model, and Line of Logic

> **Audience:** developers, reviewers, and anyone who wants to understand *why* DocuMind works the way it does — not just how to run it.
>
> Every statement below is tied to the actual implementation. When a value is a constant (threshold, weight, regex, prompt line), it is the value in the code today.

## Documentation map

| Document | What it gives you |
|---|---|
| [`README.md`](../README.md) | First impression, quick start, feature overview, config summary, milestone list |
| [`DEEP_DIVE.md`](DEEP_DIVE.md) | **This file.** Complete concept-by-concept, module-by-module explanation of the entire system |
| [`MODELS.md`](MODELS.md) | The models and math: embeddings, Okapi BM25, cross-encoder, chat LLM, OCR |
| [`API_REFERENCE.md`](API_REFERENCE.md) | Every HTTP endpoint, request/response schema, SSE frame, status code, and error |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | System boundaries, design decisions, failure modes |
| [`LEARNING.md`](LEARNING.md) | Beginner-friendly reading order and tool-by-tool primer |
| [`PROJECT_GUIDE.md`](PROJECT_GUIDE.md) | Practical usage and troubleshooting |
| [`DEMO.md`](DEMO.md) | Scripted 5-minute demo with curated sample documents |
| [`TRACEABILITY.md`](TRACEABILITY.md) | Full 37-step milestone/branch/commit history |
| [`GLOSSARY.md`](GLOSSARY.md) | Plain-English definitions of every RAG and system term |
| [`NEXT_STEPS.md`](NEXT_STEPS.md) | Honest roadmap of what is intentionally not built yet |

---

## Table of contents

1. [The problem and the contract](#1-the-problem-and-the-contract)
2. [Core concepts explained from first principles](#2-core-concepts-explained-from-first-principles)
3. [Architecture and system boundaries](#3-architecture-and-system-boundaries)
4. [Data flow A: indexing a document](#4-data-flow-a-indexing-a-document)
5. [Data flow B: answering a question](#5-data-flow-b-answering-a-question)
6. [Module-by-module logic](#6-module-by-module-logic)
7. [Storage formats and schemas](#7-storage-formats-and-schemas)
8. [Configuration reference](#8-configuration-reference)
9. [Web UI design and state machine](#9-web-ui-design-and-state-machine)
10. [Evaluation methodology](#10-evaluation-methodology)
11. [Failure modes, safeguards, and limitations](#11-failure-modes-safeguards-and-limitations)
12. [Design decisions and trade-offs](#12-design-decisions-and-trade-offs)
13. [Security and privacy model](#13-security-and-privacy-model)
14. [Recommended reading path](#14-recommended-reading-path)

---

## 1. The problem and the contract

### 1.1 Document overload and hallucination

A human has a long document (a clinic guide, a policy PDF, a scanned notice) and needs one specific fact. Reading the whole document is slow; asking a generic chat model is risky because it may invent an answer from pretraining memory instead of the document.

**Retrieval-Augmented Generation (RAG)** splits the job into two verifiable parts:

1. **Retrieval** — find the exact passages in *this* document that could contain the answer.
2. **Generation** — instruct a language model to answer using *only* those passages, and cite them.

The crucial property is **verifiability**: the system never asks you to trust an unsupported sentence. Every answer comes with the evidence chunks, their page numbers, and the scores/rules that selected them.

### 1.2 The product contract

DocuMind promises four things:

| Promise | Implementation |
|---|---|
| **Grounded** | The prompt forbids outside knowledge and requires an exact refusal string when evidence is missing; `grounded` reports whether the answer looks like a refusal. |
| **Citable** | Every answer carries `sources[]` with `text`, `page_number`, `chunk_index`, scores, `rank`, `selection_reasons[]`, and `score_summary`. Citations like `(page 2, chunk 4)` jump to the evidence card, and an original-file link opens the cited PDF page (`#page=N`). |
| **Local-first** | ChromaDB, SQLite, original uploads, OCR, embeddings, and (by default) the LLM all run on your machine via Ollama. Hugging Face is an opt-in alternative. |
| **Explicit, not magic** | No black-box RAG framework orchestrates the pipeline. Each concept lives in one small, readable file in `app/services/`. |

### 1.3 What DocuMind is *not*

- Not a legal/medical authority; the demo uses fictional sample documents.
- Not a multi-user SaaS: there is no authentication or per-user isolation (see [§13](#13-security-and-privacy-model)).
- Not a benchmark-grade evaluation harness: the gold set is a small, deliberate sanity/teaching set.

---

## 2. Core concepts explained from first principles

### 2.1 RAG (Retrieval-Augmented Generation)

A language model has a fixed context window and no built-in access to your files. RAG supplies relevant text at request time:

```text
offline: document -> extracted text -> chunks -> vectors -> vector store
online:  question  -> query vector  -> candidate chunks -> rerank -> prompt -> LLM -> answer + citations
```

The offline phase is called **indexing**; the online phase is called **querying**. Separating them is what makes answers fast and auditable.

### 2.2 Grounding and refusal

A *grounded* answer is one whose claims are supported by the retrieved context. DocuMind enforces this at three levels:

1. **Prompt level** (`app/routers/ask.py`, `_prepare_ask`): "Use only facts present in the context. Do not use outside knowledge. If the context does not contain the answer, say exactly: `I cannot find this information in the document.`"
2. **Retrieval level**: if no candidate passes the similarity/keyword filter, the LLM is bypassed completely and `_NO_CONTEXT_ANSWER` is returned directly, with an empty `sources` list.
3. **Reporting level** (`_is_grounded`): a case-insensitive check for refusal markers (`cannot find this information`, `can't find this information`, `not in the document`, `not in the provided context`, `context does not contain`, `i don't know`). If any marker appears, `grounded=false`.

> **Honest nuance:** `_is_grounded` is a *heuristic refusal detector*, not a formal entailment checker. It detects "the model admitted it doesn't know", not "every sentence is logically entailed by the sources". The citations are what let a human verify entailment.

### 2.3 Chunking

An embedding model represents one short passage as a vector. A whole 30-page PDF cannot be embedded meaningfully as one vector, so documents are split into **chunks** — the atomic retrieval unit.

DocuMind's chunker (`app/services/chunker.py`) makes three design choices:

- **Page provenance**: `pdf.py` inserts `[[PAGE 1]]`, `[[PAGE 2]]`, … markers before extraction; `_split_by_pages` uses those markers so no chunk can lose its page number.
- **Boundaries and overlap**: `RecursiveCharacterTextSplitter` tries paragraph (`\n\n`), line (`\n`), sentence (`. `, `? `, `! `), clause (`; `, `, `), then word boundaries. Default `chunk_size=500` characters with `chunk_overlap=80`, so a fact straddling a boundary appears in both neighbouring chunks.
- **Minimum size**: chunks shorter than 50 characters are dropped to avoid noise.

DocuMind offers two **chunk strategies**:

| Strategy | Behaviour | When to use |
|---|---|---|
| `recursive` (default) | Page-by-page recursive character splitting | General text, backwards-compatible default |
| `headings` | Splits each page on Markdown `#`, ALL-CAPS, and `Label:` headings, then splits long sections; prefixes every chunk with its heading | Structured guides/FAQs where a heading gives semantic context |

Heading-aware chunks store an extra `heading` field and are embedded *with* the heading prefix (e.g. `Clinic Hours: Monday to Friday...`), so a query about hours can match even if the body text never repeats the phrase "Clinic Hours".

### 2.4 Embeddings and vector similarity

An **embedding model** maps text to a fixed-length list of floats (a vector). Texts with similar meaning land close together. During indexing, every chunk is embedded; during querying, the question is embedded with the *same* model.

Chroma is configured with `hnsw:space: cosine`. Cosine *distance* `d` in `[0, 2]` becomes similarity:

```
similarity = clamp(1 - cosine_distance, 0, 1)
```

`1` = identical direction, `0` = orthogonal/unrelated. **Critical invariant:** query and document vectors must come from the same embedding model and dimension. Changing `EMBED_PROVIDER` or `EMBED_MODEL` requires deleting and re-uploading documents.

### 2.5 BM25 keyword retrieval

Vector search is strong on paraphrases but can miss exact identifiers, prices, phone numbers, or rare names. **Okapi BM25** is a classic lexical scoring function that rewards exact term overlap, with saturation for repeated terms and length normalization.

DocuMind implements a small in-memory BM25 (`app/services/bm25.py`) over all chunks of the queried document. Tokenization is Unicode `\w+` lowercased. The formula and constants are explained with a worked example in [`MODELS.md`](MODELS.md).

### 2.6 Hybrid retrieval (fusion)

`retrieval_mode=hybrid` (the default) combines both worlds:

1. Fetch `vector_k = min(max(top_k * 3, 1), collection_count)` nearest vector candidates (called with `top_k = max(user_top_k * 3, 10)` from `_prepare_ask`).
2. Score **all** chunks of the document with BM25 and take the top `max(top_k * 4, 20)` keyword hits; add any BM25-only hits to the candidate pool.
3. Min-max normalize both score families across the candidate pool:
   ```
   norm(x) = (x - min) / (max - min)     (all 1.0 if max - min < 1e-9)
   ```
4. Fuse with a semantic-weighted sum:
   ```
   hybrid_score = 0.7 * norm(vector_score) + 0.3 * norm(bm25_score)
   ```
5. Keep candidates where `vector_score >= 0.15` **OR** `bm25_score > 0`, sort by `(hybrid_score, vector_score)` descending, and truncate to `top_k`.

Why OR instead of AND? A question with an exact code/name but poor embedding should still surface via BM25; a paraphrased question with no exact lexical overlap should still surface via vectors. If BM25 raises an exception, retrieval degrades gracefully to vector-only.

### 2.7 Cross-encoder reranking

Vector similarity compares *two independent encodings* (bi-encoder). A **cross-encoder** reads the `(question, chunk)` pair *together* and outputs one relevance logit. It is slower but more accurate, so DocuMind uses it as a second stage over the small candidate set returned by hybrid retrieval.

Default model: `cross-encoder/ms-marco-MiniLM-L-6-v2`, loaded lazily on first query via `sentence_transformers.CrossEncoder`. It assigns `rerank_score` to each candidate and keeps the top `top_n = user_top_k`.

The two-stage funnel is a classic precision/latency trade-off:

```text
all chunks of doc (e.g. 120)
  -> vector + BM25 candidate union (~15-30)     [cheap]
  -> cross-encoder scores each (question, chunk) pair  [expensive but accurate]
  -> top_k (default 5) evidence chunks
```

### 2.8 Prompt construction and citations

`_build_context` formats each selected chunk as:

```text
[Source: <filename> | page <N> | chunk <I> | similarity=<S>]
<chunk text>
```

blocks joined by `\n\n---\n\n`. `_prepare_ask` wraps this in a strict system-style instruction with:
- the grounding/quotation/refusal rules,
- `answer_style` hint (`clear`, `simple`, `detailed`),
- `language` hint (or "same language as the question"),
- recent chat history (last 6 messages, each content truncated at 300 chars) **explicitly marked as follow-up understanding only, not evidence**,
- the current question.

The prompt asks for citations in parentheses like `(page 2, chunk 5)`. The UI turns those into clickable links that highlight the corresponding `SourceChunk` card.

### 2.9 Follow-up questions and session context

"What about Saturdays?" is meaningless without the previous turn. When `session_id` is supplied:

- `chat_store` loads the last 6 messages for that session, verifying the session exists and belongs to the same `doc_id`.
- `_build_retrieval_question` prepends the last 2 user questions to the current question with a `Follow-up question:` marker so the retrieval query itself carries the missing context.
- The same recent history is shown to the LLM (labelled as non-evidence) to resolve pronouns.
- After generation, both the user question and assistant answer are appended to the session (with `grounded` on the assistant message).

History is **never** treated as citable evidence and is capped (6 messages loaded, 40 stored per session).

### 2.10 Streaming (SSE) and timing

Server-Sent Events is a simple one-way stream over HTTP (`text/event-stream`). Retrieval and reranking finish *before* the stream opens; only token generation is incremental. Event sequence:

```text
event: meta    {"type":"meta", ..., "source_count":5, "timing":{...}}
event: token   {"type":"token", "text":"Clinic open "}
event: token   {"type":"token", "text":"Monday..."}
event: done    {"type":"done", ...full AskResponse including timing...}
```

`done` is a complete `AskResponse` — identical contract to `POST /api/v1/ask`, plus `timing.first_token_ms`. On provider failure, an `error` event carries a troubleshooting hint. The UI can cancel an in-flight stream with `AbortController` and regenerate the last question without changing the API.

`app/services/timing.py` provides a request-scoped `StageTimer` bound via `ContextVar` so `_prepare_ask` can record `validate`, `retrieve`, and `rerank` transparently while `/ask` and `/ask/stream` wrap `generate`. Timings are informational only and never influence retrieval or generation.

### 2.11 Durable upload jobs

Indexing a PDF with OCR can take many seconds. `POST /api/v1/upload?background=true` returns `202` immediately and runs `_process_upload` in a `ThreadPoolExecutor(max_workers=2)`. Progress is persisted to SQLite (`upload_jobs.db`) with a monotonically increasing `revision`; SSE emits `id: <revision>` so a reconnecting client can pass `Last-Event-ID` and receive only newer revisions. The DB also stores the worker `pid`: on read, any job still `running` from a *different* process is marked `error` with a "Server restarted" message, so clients never hang forever. Jobs older than 24 hours are pruned on cleanup.

Omitting `background=true` keeps the original synchronous `201` contract.

---

## 3. Architecture and system boundaries

### 3.1 Layers

```text
┌────────────────────────────────────────────────────────────────────────┐
│ Presentation: app/static/index.html (vanilla SPA), /docs Swagger       │
└────────────────────────────────┬───────────────────────────────────────┘
                                 │ HTTP / SSE
┌────────────────────────────────▼───────────────────────────────────────┐
│ API layer: app/main.py + app/routers/{upload,ask,sessions}.py          │
│ Validation: app/models.py (Pydantic)                                   │
└──────┬──────────────────────────┬───────────────────────────┬──────────┘
       │                          │                           │
┌──────▼─────────┐   ┌────────────▼─────────────┐   ┌─────────▼─────────┐
│ Ingestion      │   │ Query/Generation         │   │ Session & Job     │
│ pdf.py         │   │ retriever.py, bm25.py    │   │ chat_store.py     │
│ file_store.py  │   │ reranker.py, embedder.py │   │ job_store.py      │
│ chunker.py     │   │ timing.py                │   │ upload_progress.py│
└──────┬─────────┘   └────────────┬─────────────┘   └─────────┬─────────┘
       │                          │                           │
┌──────▼──────────────────────────▼───────────────────────────▼─────────┐
│ Local state: ChromaDB (./chroma_db) · SQLite (chat_history.db,          │
│ upload_jobs.db) · Original files (./uploads) · Eval reports             │
└──────┬──────────────────────────┬──────────────────────────────────────┘
       │                          │
┌──────▼─────────┐   ┌────────────▼──────────────────────────┐
│ Local OCR      │   │ Local models: Ollama (default) or     │
│ pypdfium2 +    │   │ Hugging Face transformers /           │
│ RapidOCR       │   │ sentence-transformers + cross-encoder│
└────────────────┘   └───────────────────────────────────────┘
```

### 3.2 Process and concurrency model

- **One Uvicorn/FastAPI process** in the default local setup.
- **Synchronous route handlers** (`def`, not `async def`) for `/ask` and most document endpoints: FastAPI runs them in its threadpool, so a slow LLM call does not block event-loop work.
- **Upload background worker**: a dedicated `ThreadPoolExecutor(max_workers=2)` inside `app/routers/upload.py`. Two uploads can be ingested concurrently; a third waits in the queue.
- **SSE generator** for upload progress is `async` and polls SQLite every 0.25 s; the answer SSE generator is synchronous and streams provider tokens as they arrive.
- **Lazy imports** for `ollama`, `chromadb`, `pypdfium2`, `rapidocr_onnxruntime`, `sentence_transformers`, and `transformers`: importing `app.main` stays fast and unit tests can monkeypatch pure functions without downloading models.
- **Singleton caches**: `_chroma_client`, `_ollama_client`, `_hf_model`, `_hf_pipe`, `_reranker` are module-level globals loaded on first use. They are intentionally process-local (no distributed coordination).

### 3.3 Trust and dependency direction

`routers` depend on `services` and `models`; `services` never import `routers`. All persistence is local files. There is no external network call except to the configured `OLLAMA_HOST` (or Hugging Face model downloads on first use).

---

## 4. Data flow A: indexing a document

Endpoint: `POST /api/v1/upload` (sync `201`, or `?background=true` → `202`).

### Step-by-step

| # | Function | Logic | Failure / note |
|---|---|---|---|
| 1 | `upload_pdf` | Validate `chunk_strategy in {"recursive", "headings"}`; generate `job_id = upload_id or uuid4()`; read uploaded bytes into memory | `400` for bad strategy |
| 2 | `_validate_upload_request` | Extension must be `.pdf`, `.txt`, `.md`; non-empty; `len(content) <= MAX_UPLOAD_MB * 1024*1024` | `400` unsupported, `422` empty, `413` too large |
| 3 | Branch | `background=true`: write `queued` progress to SQLite, submit `_run_background_upload` to executor, return `202` with `progress_url`/`stream_url`; otherwise call `_process_upload` directly and return `201 UploadResponse` | Same `_process_upload` for both paths |
| 4 | `_process_upload` → `_progress("received")` | Persist stage `received` | — |
| 5 | `extract_text_from_bytes` (PDF) or `_decode_text_upload` (TXT/MD) | PDF: `pypdf.PdfReader` page-by-page; OCR fallback when needed (see below). TXT/MD: try `utf-8`, `utf-8-sig`, `latin-1`, finally `errors="ignore"`; `page_count=1`, `ocr_used=False` | `422` on empty/unreadable PDF |
| 6 | `_progress("chunking")` | Persist stage message including the active strategy | — |
| 7 | `chunk_text(text, strategy=...)` | Split by `[[PAGE N]]` markers, then by chosen strategy, embed heading prefix if `headings`, drop chunks `< 50` chars, assign sequential `chunk_index` | `422` if no chunks |
| 8 | `save_upload` / `store_chunks` | Save original bytes as `<UPLOADS_DIR>/<safe_doc_id><ext>`; embed all chunk texts via `embed_texts`; add to Chroma collection `doc_<doc_id>` with metadata | On error, `delete_upload(doc_id)` cleans up the file |
| 9 | `_progress("done", doc_id=..., chunks_stored=...)` | Final revision with `status="done"` | SSE stream closes |
| 10 | `UploadResponse` | `doc_id`, `chunks_stored`, `filename`, human message (mentions OCR if used) | — |

### PDF extraction and OCR decision tree (`app/services/pdf.py`)

```text
native_pages, page_count = pypdf page-by-page extraction
ocr_enabled = OCR_ENABLED not in {"0","false","no","off"}

needs_ocr = (sum(len(page) for page in native_pages) < 120)
            OR (no page has >= 40 characters)

if ocr_enabled and needs_ocr:
    render each page at scale=2 with pypdfium2 -> PIL image
    run RapidOCR -> lines -> page text
    for each page i:
        if len(native[i]) >= 40: keep native
        elif ocr[i] non-empty: use OCR (ocr_used=True)
        else: keep native
    if OCR deps missing and total native text >= 120: keep native anyway
    if OCR deps missing and total native text < 120: raise ValueError

build "[[PAGE i]]\n<text>" blocks for non-empty pages, joined by "\n\n"
if no blocks: raise ValueError("Could not extract text...")
return (full_text, page_count, ocr_used)
```

The `40` and `120` character thresholds are `MIN_CHARS_PER_PAGE` and `MIN_TOTAL_CHARS`. Per-page merging matters: a mixed PDF with 2 text pages and 1 scanned page only runs OCR on the weak page.

### Progress stages and revisions

Stage sequence: `queued` → `received` → `extracting` → `chunking` → `storing` → `done` (or `error`). Each `set_progress` call increments `revision` in SQLite and stores the full merged JSON payload. `GET /api/v1/upload/progress/{upload_id}` returns the latest revision; `GET /…/stream` emits only revisions newer than `Last-Event-ID` and closes on `done`/`error`; `GET /api/v1/upload/jobs` lists the 25 most recently updated jobs.

---

## 5. Data flow B: answering a question

Endpoints: `POST /api/v1/ask` (JSON) and `POST /api/v1/ask/stream` (SSE).

### Step-by-step with timing stages

| Timing stage | Function | Logic |
|---|---|---|
| `validate` | `_load_history` → `_validate_document` | Confirm Chroma collection exists and `count() > 0` (`404` otherwise); if `session_id` given, confirm it exists (`404`) and `session.doc_id == request.doc_id` (`400`); load up to 6 recent messages |
| *(inside retrieve)* | `_build_retrieval_question` | If history exists, prepend last 2 user questions + `\nFollow-up question: <question>`, else use raw question |
| `retrieve` | `retrieve_chunks` | Embed retrieval question; query Chroma for `min(max(top_k*3, 10), count)` (`top_k` passed here = `max(user_top_k*3, 10)`); convert cosine distance → similarity; in hybrid mode build BM25 over all chunks, fuse `0.7*vector_norm + 0.3*bm25_norm`; filter; sort; return top `max(user_top_k*3, 10)` candidates with `hybrid_score` and `similarity`. **If empty**, skip rerank/LLM and return `_NO_CONTEXT_ANSWER` with `grounded=false` and `sources=[]` |
| `rerank` | `rerank` + `_build_context` | Cross-encoder scores `(retrieval_question, chunk["text"])` pairs; sort descending by `rerank_score`; take `top_n = user_top_k`; format labelled context blocks |
| *(prompt build)* | `_prepare_ask` | Assemble strict grounded prompt with style/language hints, history (non-evidence), context, and current question |
| `generate` | `_generate_answer` or `_iter_answer_chunks` | Ollama `client.chat` (`temperature=0.1`) or Hugging Face `text-generation` (`max_new_tokens=350`, `do_sample=False`); stream tokens for SSE; empty answer becomes `_NOT_FOUND_ANSWER` |
| *(post)* | `_is_grounded`, `_save_turn`, `_build_source_models` | Refusal-marker check; append user+assistant messages to session (if any); attach `rank`, `selection_reasons[]`, `score_summary` to each source |
| *(report)* | `AskTiming` | Add `total_ms` (and `first_token_ms` for streaming); log `[timing] ...` |

`_explain_source` converts numeric signals into human text:
- hybrid mode → "Matched both meaning and exact keywords (hybrid retrieval)."
- vector only → "Close in meaning to your question (semantic search)."
- rerank score present → "Reranker placed it #N among the selected chunks." plus "It was the strongest evidence for this answer." for rank 1.

### Two important asymmetries

1. **`/ask/stream` does retrieval before returning the `StreamingResponse`.** That means a missing document or mismatched `session_id` produces a normal HTTP `404`/`400` before any SSE bytes; LLM failures happen inside the stream and produce an `error` event.
2. **SQLite failures while saving a streamed turn never discard the answer** — the error is logged and the response still completes with the in-memory history.

---

## 6. Module-by-module logic

### 6.1 `app/main.py` — application wiring

- Constructs `FastAPI(title="DocuMind RAG API", version="1.27.0", description=...)`.
- Includes routers under `/api/v1` with tags `documents`, `ask`, `sessions`.
- Mounts `/static` from `app/static/` and serves `index.html` at `GET /` (`include_in_schema=False`).
- `GET /health` returns `status: "ok"` plus active provider/model/host configuration (no secrets).
- `GET /debug/{doc_id}` returns `collection_exists`, `chunk_count`, and 2 sample chunk previews + metadata for development.

### 6.2 `app/models.py` — Pydantic contracts

| Schema | Fields (defaults / constraints) |
|---|---|
| `AskRequest` | `doc_id: str`, `question: str (min_length=3)`, `top_k: int = 5 (1..10)`, `language: Optional[str] = None`, `answer_style: str = "clear"` (`clear\|simple\|detailed`), `retrieval_mode: str = "hybrid"` (`hybrid\|vector`), `session_id: Optional[str] = None` |
| `StageTiming` | `stage: str`, `ms: float` |
| `AskTiming` | `stages: List[StageTiming]`, `first_token_ms: Optional[float]`, `total_ms: float` |
| `SourceChunk` | `text`, `chunk_index`, `page_number?`, `similarity?`, `rerank_score?`, `hybrid_score?`, `source?`, `rank?`, `selection_reasons: List[str]`, `score_summary?` |
| `AskResponse` | `answer`, `sources`, `doc_id`, `question`, `grounded`, `retrieval_mode`, `session_id?`, `chat_history`, `timing?` |
| `UploadResponse` | `doc_id`, `chunks_stored`, `filename`, `message` |
| `DocumentInfo` | `doc_id`, `filename`, `chunks_stored`, `created_at`, `file_type?`, `pages?`, `ocr_used?`, `chunk_strategy?`, `has_original_file` |
| `DocumentDetail` | all `DocumentInfo` fields + `original_file_url?`, `chunk_previews: List[DocumentChunkPreview]` |
| `ChatMessageModel` | `role`, `content`, `created_at`, `grounded?` |
| `ChatSessionModel` | `session_id`, `doc_id`, `title`, `created_at`, `updated_at`, `message_count` |
| `ChatSessionDetail` | same as above minus `message_count`, plus `messages: List[ChatMessageModel]` |
| `CreateSessionRequest` | `doc_id`, `title?` |
| `RenameSessionRequest` | `title` (`1..120` chars) |
| `SessionListResponse` | `sessions: List[ChatSessionModel]` |

### 6.3 `app/routers/upload.py` — ingestion, jobs, documents

- `_upload_executor = ThreadPoolExecutor(max_workers=2)`.
- `_decode_text_upload`: tries `utf-8`, `utf-8-sig`, `latin-1`, then `utf-8` with `errors="ignore"`.
- `_process_upload`: the single shared ingestion pipeline for sync and background modes; maps `ValueError` → `422`, `_UploadError(status, detail)` → that status, unexpected exceptions → propagate (logged to job store as `error`).
- `_sse(payload, revision)` emits `id: <revision>\ndata: <json>\n\n`.
- `stream_upload_progress`: reads `Last-Event-ID`, allows up to 10 s (`40 × 0.25 s`) for the client to connect before the POST exists, then polls every 0.25 s and exits on terminal status.
- `get_document_file`: serves stored original with `content_disposition_type="inline"` and proper MIME (`application/pdf`, `text/markdown; charset=utf-8`, `text/plain; charset=utf-8`) so browser PDF viewers can honour `#page=N`.
- `remove_document`: deletes Chroma collection *and* stored original file; returns `404` only if neither existed.

### 6.4 `app/services/pdf.py` — extraction and OCR

See the decision tree in [§4](#4-data-flow-a-indexing-a-document). Constants: `MIN_CHARS_PER_PAGE = 40`, `MIN_TOTAL_CHARS = 120`, OCR render `scale = 2`. `extract_text(file)` is kept as an `async` wrapper for backwards compatibility.

### 6.5 `app/services/file_store.py` — original file storage

- `UPLOADS_DIR` default `./uploads`, `MAX_UPLOAD_MB = 25`, `ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}`.
- `stored_file_path(doc_id, filename)` sanitizes `doc_id` to `[A-Za-z0-9_-]` and uses `<safe_doc_id><ext>` — the original filename is *not* used in the filesystem path (prevents path traversal), while the original filename is preserved in Chroma metadata.
- `find_upload` checks the three allowed extensions for that `doc_id`; `delete_upload` unlinks if present.

### 6.6 `app/services/chunker.py` — page-aware + heading-aware splitting

- `_split_by_pages` parses `[[PAGE N]]` markers; if none exist, returns one section with `page_number=None`.
- `_is_heading` recognizes: Markdown headings `^#{1,6}\s+(.+?)\s*$`, ALL-CAPS short lines `^[A-Z0-9][A-Z0-9 ,\-:/()&']{2,60}$`, and label headings `^[A-Za-z][A-Za-z0-9 ,\-:/()&']{2,55}:$`. List items (`-`, `*`, `•`, `1.`) are explicitly excluded.
- `_split_sections_by_heading` groups lines under the most recent heading, preserving preamble as `heading=None`.
- Recursive splitter separators: `["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " ", ""]`, `chunk_size=500`, `chunk_overlap=80`.
- For `headings`, the heading is prefixed as `"<heading>: "` and `chunk_size` budget is reduced by `len(prefix)` (minimum 120). Whitespace is collapsed to single spaces via `_clean`; chunks shorter than 50 chars are skipped.
- Every chunk has `text`, `page_number`, `chunk_index`; `headings` chunks also carry `heading`.

### 6.7 `app/services/embedder.py` — embedding abstraction

- `EMBED_PROVIDER` (`ollama` | `huggingface`), `EMBED_MODEL` (`nomic-embed-text`), `HF_EMBED_MODEL` (`sentence-transformers/all-MiniLM-L6-v2`).
- HF path: `SentenceTransformer(...).encode(texts, normalize_embeddings=True)` (batched for documents, single-item for query).
- Ollama path: `client.embeddings(model=EMBED_MODEL, prompt=text)` one chunk at a time, logging every 10 chunks; `_extract_embedding` tolerates both object and dict response shapes (`embedding` or `embeddings[0]`).
- Both model clients are lazily instantiated singletons.

### 6.8 `app/services/retriever.py` — vector store and hybrid retrieval

- Collection naming: `doc_<sanitized doc_id>` truncated to 63 chars (Chroma constraint); `get_collection` falls back to legacy raw `<doc_id>` naming so older indexes still work.
- `store_chunks` generates IDs `<doc_id>_<chunk_index>`, embeds all texts, stores `documents`, `embeddings`, `metadatas` with `created_at` UTC ISO timestamp and document-level metadata (`source`, `file_type`, `pages`, `ocr_used`, `chunk_strategy`, `page_number`).
- `_minmax_norm` handles the all-equal edge case by returning `1.0` for all values.
- `retrieve_chunks` implements the fusion in [§2.6](#26-hybrid-retrieval-fusion); `_get_all_chunks_for_doc` loads every chunk's text + metadata for BM25.
- `list_documents` calls `_list_collection_names` with a SQLite fallback (`SELECT name FROM collections` on `chroma.sqlite3`) when Chroma's `list_collections()` fails, skips individual broken collections, derives `doc_id` from metadata or collection name, and sorts newest first.
- `get_document_detail` returns metadata, `original_file_url` (only when a local file exists), and up to 6 chunk previews of 260 chars sorted by `chunk_index`.
- `delete_collection` tries both modern and legacy names.

### 6.9 `app/services/bm25.py` — Okapi BM25

Constructor builds `doc_tokens` (`\w+` lowercased), `N`, `avgdl`, per-chunk term frequencies `tf`, and document frequency `df`. Methods: `_idf(term)`, `score(query, k1=1.5, b=0.75)`, `top_k(query, top_k=10)` (drops scores `<= 0`). Full math and example in [`MODELS.md`](MODELS.md).

### 6.10 `app/services/reranker.py` — cross-encoder

Lazy `CrossEncoder(RERANKER_MODEL)` singleton; `predict([(query, chunk["text"]), ...])`; attaches `rerank_score = round(float(score), 4)`, sorts descending, returns `[:top_n]`, and logs each selected chunk's rerank/similarity/page/chunk.

### 6.11 `app/services/upload_progress.py` + `job_store.py` — durable jobs

`upload_progress.py` is a thin facade (`set_progress`, `get_progress`, `list_progress`, `clear_progress`) over `job_store.py`.

`job_store.py`:
- SQLite table `upload_jobs(job_id PK, status, stage, message, payload JSON, revision, pid, created_ts, updated_ts)` with index on `updated_ts`.
- `save_progress` increments `revision`, merges JSON payload, records `os.getpid()`.
- `get_job` detects a `running` job owned by a different `pid`, marks it `error` with a restart message, and bumps `revision` so reconnects see the failure.
- `list_jobs(limit)` clamps to `1..100`, default 25.
- `cleanup_old_jobs()` deletes rows older than `_TTL_SECONDS = 86400`.
- All access is guarded by a module-level `threading.Lock`.

### 6.12 `app/routers/ask.py` — grounding, streaming, explanations

See [§5](#5-data-flow-b-answering-a-question) and [§2.8–2.10](#28-prompt-construction-and-citations). Provider details:

- **Ollama** (`LLM_PROVIDER=ollama`, default): `client.chat(model=CHAT_MODEL, messages=[{"role":"user","content":prompt}], options={"temperature":0.1})`; streaming passes `stream=True` and iterates `part["message"]["content"]` (with attribute-style fallback for newer client objects).
- **Hugging Face** (`LLM_PROVIDER=huggingface`): `pipeline("text-generation", model=HF_CHAT_MODEL, ...)` with `max_new_tokens=350`, `do_sample=False`, `return_full_text=False`; streaming uses `TextIteratorStreamer` in a daemon thread and re-raises worker errors after joining. If the pipeline has no tokenizer, it falls back to one final chunk.
- `_llm_error_detail` builds provider-specific guidance (pull the Ollama model vs check `HF_CHAT_MODEL` and `transformers`/`torch`).

### 6.13 `app/services/timing.py` — instrumentation

`StageTimer.stage(name)` is a context manager recording rounded elapsed milliseconds; `mark_first_token()` records time-to-first-token relative to timer creation; `active_timer()` / `stage_context(timer)` bind it to a request via `ContextVar`; `format_timing` produces lines like `validate 3ms · retrieve 42ms · rerank 180ms · generate 3.1s · first token 1.2s · total 3.4s`.

### 6.14 `app/services/chat_store.py` + `app/routers/sessions.py` — chat persistence

SQLite tables:
- `chat_sessions(session_id PK, doc_id, title, created_at, updated_at)` with index on `doc_id`.
- `chat_messages(id AUTOINCREMENT PK, session_id FK → chat_sessions ON DELETE CASCADE, role, content, grounded INTEGER NULL, created_at)` with index on `(session_id, id)`.
- `PRAGMA foreign_keys = ON`.

Behaviour: `create_session` generates a UUID and defaults title to `"New chat"`; `append_message` trims to `max_messages=40` per session and auto-titles a `"New chat"` from the first user question (60 chars); `rename_session` clamps title to 120 chars; `clear_messages` deletes messages but keeps the session; `delete_session` cascades; `list_sessions` returns lightweight placeholder messages purely so `len(messages)` equals the message count.

`sessions.py` enforces document existence on creation (`404`) and exposes create/list/get/rename/clear-messages/delete routes.

### 6.15 `app/static/index.html` — single-file web UI

Dependency-free HTML/CSS/JS SPA with CSS custom properties for light/dark themes. It consumes the exact APIs above: upload via `FormData` with `background=true`, `upload_id`, and `chunk_strategy`; SSE progress + polling fallback; `/ask/stream` with `AbortController`; `/documents`, `/documents/{id}/details`, `/sessions`, etc. All DOM IDs and JS handlers are preserved across redesigns; see [§9](#9-web-ui-design-and-state-machine).

### 6.16 `eval/` and `tests/` — verification

`eval/metrics.py` computes retrieval metrics from ranked source pages; `eval/run_eval.py` calls the live `/api/v1/ask` endpoint and writes reports/history; `eval/compare_chunking.py` indexes the same PDF twice (`recursive` vs `headings`) and computes metric deltas; `eval/make_dashboard.py` builds a Markdown dashboard from history. `tests/` holds 52 pytest unit/integration tests; `.github/workflows/ci.yml` runs pytest and `node --check` on extracted UI JavaScript.

---

## 7. Storage formats and schemas

| Store | Location | Contents | Lifecycle |
|---|---|---|---|
| Vector index | `CHROMA_PATH` (`./chroma_db`) | One Chroma collection per `doc_id`; HNSW cosine index over chunk embeddings + documents + metadata | Created on upload, deleted on document delete; persists across restarts |
| Chat DB | `CHAT_DB_PATH` (`./chat_history.db`) | `chat_sessions` + `chat_messages` tables | Created on startup; persists across restarts; capped at 40 messages/session |
| Job DB | `JOBS_DB_PATH` (`./upload_jobs.db`) | `upload_jobs` table with revision + pid | Created on first progress write; rows older than 24 h pruned on cleanup |
| Original files | `UPLOADS_DIR` (`./uploads`) | `<safe_doc_id>.pdf` / `.txt` / `.md` | Saved on upload, deleted on document delete; documents indexed before Step 18 lack a file |
| Eval outputs | `eval/reports/` | `latest-report.json`, `history.json`, `dashboard.md`, `chunking-ab.json` | Gitignored; regenerated by eval scripts |

### Chroma chunk metadata example

```json
{
  "doc_id": "3f9a...",
  "source": "sample-clinic-guide.pdf",
  "chunk_index": 4,
  "created_at": "2026-12-24T21:10:00+00:00",
  "file_type": "pdf",
  "pages": 3,
  "ocr_used": false,
  "chunk_strategy": "headings",
  "page_number": 2
}
```

`created_at`, `pages`, `ocr_used`, and `chunk_strategy` are *document-level* metadata repeated on each chunk so `/documents` can reconstruct document info without a separate metadata database.

---

## 8. Configuration reference

Read at module import (restart the API after changing):

| Variable | Default | Read in | Effect |
|---|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | `embedder.py`, `ask.py`, `main.py` | Ollama base URL (`http://` added if missing) |
| `CHAT_MODEL` | `tinyllama` | `ask.py`, `main.py` | Ollama chat model |
| `EMBED_MODEL` | `nomic-embed-text` | `embedder.py`, `main.py` | Ollama embedding model |
| `LLM_PROVIDER` | `ollama` | `ask.py`, `main.py` | `ollama` or `huggingface` |
| `EMBED_PROVIDER` | `ollama` | `embedder.py`, `main.py` | `ollama` or `huggingface` |
| `HF_CHAT_MODEL` | `Qwen/Qwen2.5-0.5B-Instruct` | `ask.py`, `main.py` | HF text-generation model |
| `HF_EMBED_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | `embedder.py`, `main.py` | HF sentence-transformer model |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | `reranker.py` | Cross-encoder reranker |
| `CHROMA_PATH` | `./chroma_db` | `retriever.py` | Persistent vector store directory |
| `OCR_ENABLED` | `true` | `pdf.py` | Disables OCR fallback when `0`/`false`/`no`/`off` |
| `CHAT_DB_PATH` | `./chat_history.db` | `chat_store.py` | SQLite chat DB path |
| `JOBS_DB_PATH` | `./upload_jobs.db` | `job_store.py` | SQLite upload-job DB path |
| `UPLOADS_DIR` | `./uploads` | `file_store.py` | Original files directory |
| `MAX_UPLOAD_MB` | `25` | `file_store.py` | Upload size limit in MB |

Per-request options (`AskRequest` / query params) are documented in [`API_REFERENCE.md`](API_REFERENCE.md).

> **Embedding model lock-in:** embeddings are only comparable within the same vector space. Switching `EMBED_PROVIDER` or `EMBED_MODEL` means you must delete and re-index existing documents (the chat/reranker/LLM models can be swapped without re-indexing).

---

## 9. Web UI design and state machine

`app/static/index.html` is a single file — no build step, no framework, no external CDN.

### 9.1 Visual system

- **Design tokens** as CSS custom properties (surface, text, accent, border, radius, shadow, spacing) with `[data-theme="light"]` / `[data-theme="dark"]` themes and persisted preference.
- **Two-step workspace**: `1. Knowledge base` (dropzone, chunking selector, upload stage checklist, document list/details) and `2. Ask & verify` (question composer, prompt chips, answer panel with grounding badge + pipeline timing line, source cards).
- **Live stats bar**: document count, total chunks, session count, elapsed timings.
- **Accessible regions**: `role="status"` / `aria-live="polite"` on upload and ask status, visible focus rings, keyboard shortcuts (`Ctrl/Cmd+Enter` ask, `Esc` stop), toast notifications.

### 9.2 Client-side state flow

```text
select document ──► loadDocs / loadSessions (clears mismatched sessions)
                 │
                 ▼
choose chunk strategy + file ──► POST /api/v1/upload?background=true
                                   ├─ 201: finalize immediately
                                   └─ 202: EventSource progress stream (Last-Event-ID auto)
                                           └─ onerror: polling fallback every 800ms
                                   ──► loadDocs(new doc_id) → focus question box

ask(question) ──► AbortController ──► POST /api/v1/ask/stream (or /ask)
                   ├─ meta: render source count + retrieval timing
                   ├─ token*: append text, update elapsed/chars
                   ├─ done: render grounded badge, clickable citations, source cards,
                   │        full timing line, chat history, Markdown export data
                   └─ error: show provider hint
                   Stop → abort(); Regenerate → replay last question
```

### 9.3 Citation interactions

`linkifyCitations` converts `(page N, chunk I)` patterns in the answer into anchors that scroll to and highlight the matching source card. Each source card offers **Show full text**, **Copy text**, **Copy page link** (`/api/v1/documents/{doc_id}/file#page=N`), and **Open original PDF page** when a stored original file exists.

---

## 10. Evaluation methodology

### 10.1 Gold set design

`eval/gold_clinic.json` and `eval/gold_clinic_extended.json` contain cases against the fictional `sample-clinic-guide.pdf`:

```json
{
  "id": "hours-weekday",
  "question": "What are the opening hours on weekdays?",
  "expected_grounded": true,
  "expected_pages": [1],
  "expected_answer_keywords": ["8:00"],
  "top_k": 5
}
```

The extended set adds **paraphrases** (same fact, different wording) and **negative cases** (`expected_grounded: false`, `expected_pages: []`) that must be refused rather than answered from model memory.

Case passes when all three hold:
- `grounded == expected_grounded`,
- if `expected_pages` is non-empty, at least one expected page appears in the retrieved `sources[].page_number`,
- if `expected_answer_keywords` is non-empty, the answer contains at least one keyword (case-insensitive substring).

### 10.2 Retrieval vs answer metrics (`eval/metrics.py`)

| Metric | Formula | What it isolates |
|---|---|---|
| `recall_at_k` | `|expected_pages ∩ retrieved_pages[:k]| / |expected_pages|` (1.0 for negative cases) | Did the right page make it into the top k? |
| `page_hit` / `hit@k` | `1` if any expected page is in retrieved pages, else `0` | Any-relevant-evidence success rate |
| `rr` / `MRR` | `1 / rank_of_first_relevant_page` (0 if none); averaged over positive cases | Ranking quality — is the right page near the top? |
| `grounded_accuracy_pct` | `100 × grounded_ok / evaluated` | Refusal vs answer classification |
| `keyword_pass_pct` | `100 × keyword_ok / evaluated` | Answer wording signal (model-dependent) |
| `overall_pass_rate` | `100 × passed / evaluated` | Combined end-to-end pass rate |

Keeping retrieval metrics separate from answer metrics is the key methodological choice: if `hit@5` is high but `keyword_pass` is low, retrieval worked and the **chat model** is the bottleneck (common with `tinyllama`).

### 10.3 Comparison workflows

- `eval/run_eval.py --compare` — same document & gold set, `hybrid` vs `vector` retrieval.
- `eval/compare_chunking.py` — uploads the same PDF twice (`?chunk_strategy=recursive` and `?chunk_strategy=headings`), runs both gold sets on the resulting `doc_id`s, and prints `delta_headings_minus_recursive` for hit@5, mean recall@5, MRR, grounded accuracy, and pass rate.
- `eval/make_dashboard.py` — aggregates `eval/reports/history.json` into `dashboard.md` to visualize trends.

Exit code is `0` only when all selected runs have zero failures, so the scripts can act as regression checks.

---

## 11. Failure modes, safeguards, and limitations

| Situation | Safeguard | Result |
|---|---|---|
| Unsupported extension / empty file / oversized file | `_validate_upload_request` | `400` / `422` / `413`, no indexing |
| Scanned PDF with no text layer | OCR fallback (`pypdfium2` + `RapidOCR`) | OCR text with per-page merge; clear error if unavailable |
| No chunks after extraction | `chunk_text` returns `[]` → `422` | "No usable text chunks could be extracted" |
| Embedding/index write fails | `delete_upload` rollback | No orphan original file; error surfaced |
| Server restarts during background upload | `job_store.get_job` PID check | Job marked `error`, SSE revision bumped |
| SSE client disconnects mid-upload | Revisions + `Last-Event-ID`, polling fallback | Client resumes without missing stages |
| Unknown `doc_id` on ask | `_validate_document` | `404` |
| `session_id` from another document | `_load_history` | `400`; UI also clears mismatched sessions |
| No retrieved candidates | Direct `_NO_CONTEXT_ANSWER` | `grounded=false`, `sources=[]`, no LLM call |
| LLM provider down | `/ask` → `503`; `/ask/stream` → `error` SSE event | Provider-specific troubleshooting message |
| Broken legacy Chroma collection | `list_documents` skips it | Other documents still list |
| BM25 exception | Retriever catches and falls back to `vector` | Degraded but functioning retrieval |
| Chat SQLite write fails during streaming | Caught in `_stream_events` | Answer is still delivered |

### Honest limitations

- **No authentication or per-user isolation**: Chroma collections, chat DB, job DB, and uploads are shared across all clients of one server instance.
- `grounded` is a refusal-marker heuristic, not a semantic entailment verifier.
- Small local chat models (`tinyllama`) may produce weak or imperfectly formatted answers even with perfect retrieval.
- Metadata is inferred from repeated Chroma chunk metadata (no separate metadata DB); document rename is not supported.
- OCR accuracy depends entirely on scan quality; there is no page-count quota or rate limiting.
- Documents indexed before Step 18 have no stored original file, so "Open original PDF page" is unavailable for them.
- Evaluation is a small sanity set for a single fictional guide, not a general benchmark.

---

## 12. Design decisions and trade-offs

| Decision | Chosen | Alternative rejected | Why |
|---|---|---|---|
| Orchestration | Explicit small modules | LangChain/LlamaIndex agent graph | Every RAG step is readable, debuggable, and testable |
| Retrieval | Hybrid BM25 + vector, `0.7/0.3` | Pure vector | Exact names/numbers/IDs are common in real documents |
| Reranking | Cross-encoder over candidates | More vector candidates only | Better precision on the final top 5 |
| Vector DB | Local ChromaDB | Cloud pinecone/weaviate | Local-first, zero external account |
| Keyword index | In-memory BM25 per document | Persistent search engine | Simple, dependency-light, fast for one document at a time |
| Chat persistence | SQLite | In-memory list | Survives restarts with zero infrastructure |
| Upload mode | Sync `201` default, `202` opt-in | Always async | Preserves original API contract while enabling long OCR jobs |
| Streaming | SSE with final `AskResponse` | WebSockets | Simple, works through proxies, final contract identical to `/ask` |
| Frontend | Vanilla single-file SPA | React/Vite build | Zero build step, instant local run, easy to audit |
| Grounding failure | Direct refusal, `grounded=false` | Let LLM guess | Trust and verifiability over always producing an answer |
| Provider | Ollama default, HF optional | Cloud LLM API | Private/local by default; opt-in alternative |

---

## 13. Security and privacy model

- **Local-first by default**: with Ollama + Chroma + SQLite, document text and embeddings stay on the host; no cloud API key is required.
- **No secrets in repo**: `.env` is gitignored; `.env.example` contains only local defaults.
- **Path hygiene**: uploaded originals are stored under a sanitized UUID-derived filename, not the user-supplied filename; Chroma collection names are sanitized to `[A-Za-z0-9_-]`.
- **Input validation**: Pydantic validates `question` length, `top_k` range, `answer_style`, `retrieval_mode`, session title length; upload validates extension and size.
- **Not hardened for shared deployment**: no auth, no rate limiting, no CORS allowlist, no per-user isolation, no content sanitization for answers beyond Markdown rendering. Use only on a trusted local machine or behind an authenticated gateway.

---

## 14. Recommended reading path

1. [`LEARNING.md`](LEARNING.md) — 15-minute conceptual primer.
2. [`MODELS.md`](MODELS.md) — the math behind embeddings, BM25, reranking, and generation.
3. This document, [§4](#4-data-flow-a-indexing-a-document) and [§5](#5-data-flow-b-answering-a-question) — exact execution flows.
4. `app/routers/upload.py` → `app/services/chunker.py` → `app/services/retriever.py` → `app/routers/ask.py` — the code in execution order.
5. [`API_REFERENCE.md`](API_REFERENCE.md) — build a client or inspect SSE frames.
6. [`DEMO.md`](DEMO.md) + [`TRACEABILITY.md`](TRACEABILITY.md) — see the system in action and how it evolved step by step.
