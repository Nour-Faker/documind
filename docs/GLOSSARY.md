# DocuMind Glossary — Every Concept in Plain English

Terms are ordered roughly from general RAG ideas to implementation-specific details. Each entry says what it is and **where it lives in DocuMind**.

## A

**ANSI / SSE framing** — Server-Sent Events format: `event: <name>\ndata: <json>\n\n` (and `id: <revision>` for resumable streams). Used by `/api/v1/ask/stream` and `/api/v1/upload/progress/{id}/stream`.

**ASGI** — Asynchronous Server Gateway Interface, the Python server protocol FastAPI speaks; Uvicorn is the ASGI server used here.

## B

**Bi-encoder** — A model that encodes query and document *separately* into vectors. Fast because document vectors can be precomputed; used for embeddings in `embedder.py`. Contrast with **cross-encoder** (below).

**BM25 (Okapi BM25)** — A classic keyword-ranking formula that scores exact term overlap with rare-term weighting (IDF), term-frequency saturation (`k1=1.5`), and length normalization (`b=0.75`). Implemented from scratch in `app/services/bm25.py`.

**Background ingestion** — `POST /api/v1/upload?background=true` returns `202` immediately and indexes the file in a thread-pool worker; progress is tracked in SQLite and via SSE.

## C

**ChromaDB** — Local persistent vector database. Stores one collection per document with HNSW cosine index over chunk embeddings, chunk text, and metadata (`CHROMA_PATH`, default `./chroma_db`).

**Chunk** — The atomic unit of indexing and retrieval: a ~500-character passage with `chunk_index`, optional `page_number`, and optional `heading`. Produced by `app/services/chunker.py`.

**Chunk overlap** — Repeated characters between consecutive chunks (default `80`) so a fact spanning a boundary is not lost.

**Chunk strategy** — How text is split: `recursive` (default recursive character splitting) or `headings` (split on Markdown/ALL-CAPS/label headings and prefix chunks with the heading). Selected via `?chunk_strategy=` on upload.

**Citation** — A reference in the answer such as `(page 2, chunk 4)` that maps to a `SourceChunk` card and, when an original file exists, to `/api/v1/documents/{doc_id}/file#page=2`.

**Context window** — The maximum text an LLM can consider at once; chunking and `top_k` keep the grounded prompt inside it.

**ContextVar** — Python's request/task-local variable mechanism; `app/services/timing.py` uses it to bind a `StageTimer` to a request without changing function signatures.

**Cosine distance / similarity** — Angle-based distance between two vectors. Chroma returns cosine distance `d`; DocuMind converts to `similarity = clamp(1 - d, 0, 1)`.

**Cross-encoder** — A model that reads `(question, chunk)` as a single pair and outputs a relevance logit. More accurate than vector search but slower, so it is used only to rerank the candidate pool (`app/services/reranker.py`).

## D

**Document ID (`doc_id`)** — UUIDv4 assigned at upload; maps to a Chroma collection `doc_<doc_id>`, a stored original file `<doc_id><ext>`, and metadata in chunk records.

**Durable job** — An upload progress record in `upload_jobs.db` with a monotonic `revision` and worker `pid`; survives reconnects and detects worker death after a server restart.

## E

**Embedding** — A float vector representing the meaning of a text; produced by `nomic-embed-text` (Ollama) or `all-MiniLM-L6-v2` (Hugging Face) via `app/services/embedder.py`.

**Evaluation gold set** — JSON list of questions with `expected_grounded`, `expected_pages`, and `expected_answer_keywords` (`eval/gold_clinic*.json`), used to measure retrieval and answer quality.

## F

**File store** — `app/services/file_store.py` saves original uploads under `UPLOADS_DIR` using a sanitized `<doc_id><ext>` path so citations can open the exact source file.

**Follow-up question** — A question that depends on earlier turns ("What about Saturdays?"). DocuMind rewrites the retrieval query with recent user questions and passes history to the prompt as *non-evidence*.

**Fusion (hybrid scoring)** — Combining normalized vector and BM25 scores: `0.7 * norm(vector) + 0.3 * norm(bm25)` in `app/services/retriever.py`.

## G

**Grounded answer** — An answer constrained to retrieved document evidence, returned with citations and a `grounded` boolean. `grounded=false` means the assistant refused (it could not find the answer in the document).

## H

**HNSW** — Hierarchical Navigable Small World graph index used by Chroma for fast approximate nearest-neighbor vector search (configured with cosine space).

**Hybrid retrieval** — `retrieval_mode=hybrid` (default): vector candidates + BM25 keyword candidates, min-max normalized and fused `0.7/0.3`, then cross-encoder reranked.

## I

**IDF (Inverse Document Frequency)** — `ln(1 + (N - df + 0.5)/(df + 0.5))`; gives rarer terms more weight in BM25.

**Indexing** — The offline upload pipeline: validate → extract (with OCR fallback) → chunk → embed → store in Chroma + original file.

**Inspectable source** — A `SourceChunk` with scores, `rank`, `selection_reasons[]`, `score_summary`, expandable text, copy actions, and page links so the user can audit retrieval.

## J

**Job revision** — A monotonically increasing integer in `upload_jobs.db`; SSE emits `id: <revision>` so clients can reconnect with `Last-Event-ID` without replaying old states.

## L

**Last-Event-ID** — Standard SSE HTTP header sent by browsers on reconnect; DocuMind's progress stream uses it to send only newer job revisions.

**Lazy import** — Importing a heavy library inside a function on first use rather than at module load; keeps startup fast and tests lightweight.

## M

**MARKER (`[[PAGE N]]`)** — Text sentinel inserted by `pdf.py` before chunking so `chunker.py` can attach the correct `page_number` to every chunk.

**Min-max normalization** — Rescaling a score list to `[0, 1]` via `(x - min)/(max - min)` (all `1.0` when constant) before fusing vector and BM25 scores.

**MRR (Mean Reciprocal Rank)** — Average of `1 / rank_of_first_relevant_page` across positive evaluation cases; measures how high the right evidence is ranked.

## O

**OCR fallback** — When native PDF text is too sparse (`< 120` total chars or no page with `>= 40`), render pages at 2× with `pypdfium2` and run `RapidOCR` (ONNX) locally. Controlled by `OCR_ENABLED`.

**Okapi BM25** — See **BM25 (Okapi BM25)** above.

## P

**Page provenance** — Knowing which PDF page a chunk came from; preserved via `[[PAGE N]]` markers and stored as `page_number` in Chroma metadata.

**Pipeline timing** — Additive `timing` object reporting `validate`, `retrieve`, `rerank`, `generate`, `first_token_ms`, and `total_ms` in milliseconds, collected by `app/services/timing.py`.

**Prompt grounding** — The strict instructions in the prompt: use only the provided context, cite `(page N, chunk I)`, and refuse with the exact "I cannot find this information in the document." string when evidence is missing.

**Pydantic** — Python validation library used by FastAPI for `app/models.py` schemas (`AskRequest`, `AskResponse`, etc.).

## R

**RAG (Retrieval-Augmented Generation)** — Retrieve relevant passages from a knowledge source, then generate an answer conditioned only on those passages. DocuMind's core architecture.

**Reranking** — Second-stage scoring of a small candidate set with a cross-encoder to select the final `top_k` evidence chunks (`app/services/reranker.py`).

**Retrieval mode** — `hybrid` (vector + BM25) or `vector` (semantic only), set per request via `AskRequest.retrieval_mode`.

**Recall@k / hit@k** — Retrieval metrics: fraction of expected pages present in the top `k` sources (`recall@k`), or whether at least one expected page is present (`hit@k`).

## S

**Selection reasons** — Plain-language explanations attached to each `SourceChunk` (`selection_reasons[]` and `score_summary`) describing why the hybrid retriever and reranker picked it.

**Session (`session_id`)** — A SQLite-backed conversation bound to one `doc_id`; stores up to 40 messages, loads 6 recent turns for follow-up context, and can be renamed/cleared/exported.

**SSE (Server-Sent Events)** — One-way streaming HTTP response (`text/event-stream`). Used for incremental answer tokens (`/ask/stream`) and durable upload progress (`/upload/progress/{id}/stream`).

**SQLite stores** — `chat_history.db` (sessions/messages) and `upload_jobs.db` (durable upload jobs), both local files with `foreign_keys = ON` / PID-based job checks.

**Stage checklist** — UI progress steps (`received`, `extracting`, `chunking`, `storing`, done/error) driven by real server-side job revisions.

## T

**Text-to-first-token** (`first_token_ms`) — Time from request start to the first streamed answer token; reported in `AskTiming` for streaming requests.

**ThreadPoolExecutor** — The 2-worker pool in `upload.py` that executes background ingestion without blocking the API event loop.

**Threshold (`score_threshold = 0.15`)** — Minimum vector similarity for a candidate to survive retrieval in `_prepare_ask` (hybrid mode also keeps any chunk with `bm25_score > 0`).

**Token** — A piece of text emitted incrementally by the LLM during streaming; SSE `token` events concatenate to the final `answer`.

## U

**Upload job** — See **Durable job** above.

## V

**Vector similarity** — Semantic closeness between query and chunk embeddings (`1 - cosine_distance`, clamped to `[0, 1]`); shown as `similarity` on source cards.

**Vector store** — ChromaDB collection holding embeddings + chunk text + metadata for one document.

---

## Quick concept map

```text
document ──extract/OCR──► text ──chunk──► chunks ──embed──► vectors ──► Chroma
question ──embed──► vector ──┬── vector search ──────────────────────┐
                             └── BM25 keyword search over chunks ────┤
                                                                     ▼
                                                          0.7/0.3 fusion
                                                                     ▼
                                                       cross-encoder rerank
                                                                     ▼
                                                       strict grounded prompt
                                                                     ▼
                                                       LLM answer + citations
```
