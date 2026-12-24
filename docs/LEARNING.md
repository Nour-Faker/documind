# Learning Guide (Tools, Logic, and RAG Concepts)

This guide explains DocuMind as a learning project: what each tool does, how the RAG logic works, and where to read the code.

## 1. Mental model

**RAG (Retrieval-Augmented Generation)** = retrieve relevant document evidence first, then ask an LLM to answer using that evidence.

Why this matters:
- LLMs can hallucinate when answering from memory.
- RAG reduces that risk by giving the model the actual document chunks.
- Returning citations lets a human verify the answer.

DocuMind is intentionally explicit so you can see every step.

## 2. End-to-end logic

## A) Indexing pipeline (when a file is uploaded)

```text
File (PDF/TXT/MD)
  -> extract/read text
  -> split into chunks (+ page/chunk metadata)
  -> embed chunks (text -> vectors)
  -> store vectors + metadata in ChromaDB
```

Code path:
- `app/routers/upload.py` orchestrates the flow.
- `app/services/pdf.py` extracts PDF text (and OCR fallback).
- `app/services/chunker.py` splits text into chunks.
- `app/services/embedder.py` creates embeddings.
- `app/services/retriever.py` stores chunks in Chroma.

## B) Query pipeline (when a question is asked)

```text
Question (+ optional session history)
  -> build follow-up-aware retrieval query
  -> embed question
  -> retrieve candidates (vector or hybrid BM25+vector)
  -> rerank candidates (cross-encoder)
  -> build grounded prompt (context + rules + recent chat)
  -> LLM generates answer
  -> stream tokens (optional: /ask/stream)
  -> save turn to session (optional)
  -> explain why each source chunk was selected
  -> return answer + grounded flag + citations (+ session history)
```

Code path:
- `app/routers/ask.py` orchestrates the flow.
- `app/services/chat_store.py` loads/saves recent chat turns (optional).
- `app/services/embedder.py` embeds the question.
- `app/services/retriever.py` retrieves candidates from Chroma (+ BM25 fusion).
- `app/services/bm25.py` scores keyword relevance.
- `app/services/reranker.py` reranks with a cross-encoder.
- `app/routers/ask.py` builds the prompt, calls the LLM, and exposes both JSON (`/ask`) and SSE streaming (`/ask/stream`) paths.

## 3. Code map (recommended reading order)

1. `app/routers/upload.py` - indexing entry point
2. `app/services/pdf.py` - PDF extraction + OCR fallback
3. `app/services/chunker.py` - chunking strategy and metadata
4. `app/services/embedder.py` - embedding providers/models
5. `app/services/retriever.py` - vector DB storage + retrieval modes
6. `app/services/bm25.py` - keyword scoring (hybrid half)
7. `app/services/reranker.py` - second-stage relevance ranking
8. `app/routers/ask.py` - grounded prompting, answer generation, streaming, and source explanations
9. `app/models.py` - API contract (what clients send/receive)
10. `app/main.py` - app wiring, UI, health/debug
11. `app/routers/sessions.py` + `app/services/chat_store.py` - follow-up chat sessions
12. `eval/run_eval.py` - how quality is measured

## 4. Tools/libraries (what each one does)

## Runtime / API
- **Python**: project runtime.
- **FastAPI** (`app/main.py`, routers): defines HTTP endpoints, request validation, OpenAPI docs, and file responses for original uploads.
- **FastAPI `StreamingResponse` + Server-Sent Events** (`app/routers/ask.py`): sends incremental answer tokens followed by one final JSON-style event.
- **Uvicorn**: ASGI server used to run FastAPI (`uvicorn app.main:app --reload`).
- **Pydantic** (`app/models.py`): schema validation for requests/responses (e.g. `top_k` bounds, allowed `retrieval_mode`, source explanation fields).

## Ingestion / parsing
- **pypdf** (`app/services/pdf.py`): extracts text from digital PDFs page by page.
- **pypdfium2** (`app/services/pdf.py`): renders PDF pages to images when OCR fallback is needed.
- **rapidocr-onnxruntime** (`app/services/pdf.py`): performs OCR locally on rendered pages.
- **Pillow**: image object support in the OCR/render path.

## Chunking
- **langchain-text-splitters** (`RecursiveCharacterTextSplitter` in `app/services/chunker.py`): splits long text into smaller chunks using natural boundaries.
  - We only use the splitter utility, not a full LangChain RAG framework.

## Embeddings and generation
- **Ollama** (local server) + `ollama` Python client (`embedder.py`, `ask.py`): local embedding and chat model inference; chat supports `stream=True`.
- **sentence-transformers** (`embedder.py`, `reranker.py`): Hugging Face embedding model support and cross-encoder reranker.
- **transformers** (`ask.py`): Hugging Face text-generation pipeline for LLM answers (optional provider); `TextIteratorStreamer` enables incremental output.
- **torch**: model runtime backend used by transformer models.

## Retrieval / storage
- **ChromaDB** (`app/services/retriever.py`): persistent local vector database.
  - Stores chunk text + embedding + metadata.
  - Uses cosine distance (`hnsw:space: cosine`).
- **Custom BM25** (`app/services/bm25.py`): lightweight keyword scorer for hybrid retrieval.

## Quality / engineering
- **pytest** (`tests/`): unit tests for core logic (chunker, BM25, hybrid fusion).
- **GitHub Actions** (`.github/workflows/ci.yml`): runs tests on push/PR.
- **Browser DOM / Clipboard APIs** (`app/static/index.html`): expand/collapse evidence, copy source text, and jump from answer citations to source cards.
- **Docker / docker-compose**: containerized run and persistent Chroma volume.

## 5. What each service does (logic details)

## `app/services/pdf.py` (extraction + OCR fallback)
- Reads PDF bytes and extracts text per page with `pypdf`.
- Marks pages with `[[PAGE N]]` so later chunks keep page provenance.
- If text is too short / pages look empty:
  - renders pages with `pypdfium2`
  - OCRs them with `RapidOCR`
  - uses OCR text for weak pages, keeps native text for good pages
- Controlled by `OCR_ENABLED`.

Why this matters: RAG quality starts at ingestion. Bad extraction = bad retrieval.

## `app/services/chunker.py` (chunking)
- Splits page sections using recursive separators (`\n\n`, `\n`, sentences, spaces...).
- Default chunking: `chunk_size=500`, `chunk_overlap=80` (function defaults in code).
- Skips very small chunks (< 50 chars).
- Attaches metadata: `page_number`, `chunk_index`.

Why this matters: chunks are the retrieval unit. Too big = noisy; too small = missing context.

## `app/services/embedder.py` (embeddings)
- Provider selected by `EMBED_PROVIDER` (`ollama` or `huggingface`).
- `embed_texts()` embeds document chunks during indexing.
- `embed_query()` embeds the user question during retrieval.
- Uses lazy imports so only the selected provider's heavy deps are needed.

Why this matters: embeddings map meaning into vectors so semantic search can work.

## `app/services/retriever.py` (storage + retrieval)
- Stores chunks in a per-document Chroma collection (`doc_<id>`).
- Supports listing/deleting documents and legacy collection-name compatibility.
- Retrieval modes:
  - `vector`: cosine-similarity search only
  - `hybrid`: vector candidates + BM25 scores, then fused ranking
- Hybrid fusion formula:
  - normalize vector and BM25 scores (min-max)
  - `hybrid_score = 0.7 * vector_norm + 0.3 * bm25_norm`
- Falls back to vector-only if BM25 fails.

Why this matters: semantic search is good for paraphrases; BM25 is good for exact words/numbers.

## `app/services/bm25.py` (keyword retrieval)
- Tokenizes text with a simple regex (`\w+`).
- Computes BM25 (Okapi) scores over in-memory chunks for one document.
- Returns top keyword-matching chunks.

Why this matters: exact terms (IDs, names, doses, amounts) are often missed by semantic-only retrieval.

## `app/services/reranker.py` (relevance reranking)
- Uses a cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2` by default).
- Scores each `(question, chunk)` pair directly (more accurate than vector distance alone).
- Sorts by rerank score and keeps top `top_k`.

Why this matters: "nearest vector" is not always the best answer evidence.

## `app/routers/ask.py` (grounded generation)
- Retrieves candidates, reranks them, builds a context block with citations.
- Prompt rules enforce grounding:
  - use only provided context
  - say exact "not found" message if missing
  - cite sources (page/chunk)
- Calls LLM provider (Ollama chat or Hugging Face pipeline), either all at once or as a stream of tokens.
- Sets `grounded=false` when the answer looks like a refusal/"not found" response.
- Adds `rank`, `selection_reasons[]`, and `score_summary` to each source so retrieval decisions can be inspected.

Why this matters: this is the safety/trust layer that turns retrieval into a useful assistant.

## 5.1 Chat sessions (follow-up questions)

`app/services/chat_store.py` stores chat sessions per document in SQLite. `app/routers/sessions.py` exposes create/list/read/rename/clear/delete endpoints, and `app/routers/ask.py` can use  `session_id` to:
- load recent messages
- build a follow-up-aware retrieval query (helps with "what about Saturday?")
- include recent chat history in the prompt (for understanding only, not as evidence)
- save the new user/assistant turn

This is a practical RAG lesson: retrieval should stay grounded in document evidence, but the system still needs conversation context. Persisting sessions makes the feature usable across restarts. Renaming and clearing messages keep long-lived sessions organized without losing the session itself.

## 6. API contract (what the frontend/clients use)

Main endpoints:
- `POST /api/v1/upload` -> index a document, returns `doc_id`
- `POST /api/v1/ask` -> grounded answer + citations (optional `session_id`)
- `POST /api/v1/ask/stream` -> same request, SSE stream (`meta`, `token`*, `done`/`error`)
- `POST /api/v1/sessions` -> create chat session
- `GET /api/v1/sessions?doc_id=...` -> list chat sessions
- `GET /api/v1/sessions/{session_id}` -> get session details/messages
- `PATCH /api/v1/sessions/{session_id}` -> rename a session
- `DELETE /api/v1/sessions/{session_id}/messages` -> clear messages, keep the session
- `DELETE /api/v1/sessions/{session_id}` -> delete chat session
- `GET /api/v1/documents` -> list indexed docs
- `GET /api/v1/documents/{doc_id}/details` -> doc metadata + chunk previews
- `GET /api/v1/documents/{doc_id}/file` -> open/download the original uploaded file
- `DELETE /api/v1/documents/{doc_id}` -> delete indexed doc + stored original file
- `GET /health` -> config/provider status
- `GET /debug/{doc_id}` -> inspect stored chunks (dev)

Important request fields (`AskRequest`):
- `question`
- `top_k`
- `retrieval_mode` = `hybrid` or `vector`
- `answer_style` = `clear`, `simple`, `detailed`
- `language` (optional)
- `session_id` (optional, for follow-up chat context)

Important response fields (`AskResponse`):
- `answer`
- `grounded`
- `sources[]` (text, page, chunk, similarity, rerank_score, hybrid_score, rank, selection_reasons, score_summary)
- `session_id` (optional)
- `chat_history[]` (when using sessions)
- SSE `done` event carries the same fields as `AskResponse`.

## 7. Evaluation logic (how we check quality)

`eval/run_eval.py` runs end-to-end tests against a running API using `eval/gold_clinic.json` or the extended set `eval/gold_clinic_extended.json` (paraphrases + negative cases). `eval/compare_chunking.py` A/B compares `recursive` vs `headings` chunking.

Per case it checks:
- **Grounding**: did the API return expected `grounded`?
- **Page signal**: did retrieved sources include an expected page?
- **Answer signal**: does the answer contain expected keywords?

`eval/metrics.py` separates retrieval metrics (`recall@k`, `hit@k`, `MRR`) from answer metrics (`grounded accuracy`, `keyword pass`, overall pass rate).

It can compare `hybrid` vs `vector` (`--compare`) and stores:
- `eval/reports/latest-report.json` (latest run)
- `eval/reports/history.json` (run history)
- `eval/reports/dashboard.md` (summary via `eval/make_dashboard.py`)

This is a lightweight sanity eval, useful for regression checks and learning.

## 8. Common debugging tips

- Upload works but `/ask` fails: check Ollama is running and models are pulled (or HF provider config is valid).
- Weak answers: try a stronger chat model; keep grounding on.
- Wrong/missing retrieval: test `hybrid` vs `vector`, inspect `/debug/{doc_id}`, adjust chunking/retrieval later.
- Streaming shows no tokens: check provider logs; SSE emits an `error` event if the LLM call fails after retrieval.
- Changed embedding model/provider: re-index documents (old vectors are not comparable).
- Scanned PDF issues: confirm `OCR_ENABLED=true` and OCR deps installed.

## 9. Design tradeoffs (current)

- **Simple and transparent** over heavily abstracted frameworks.
- **Local-first** over hosted convenience.
- **Grounded answers** over fluent but unverified answers.
- **Small eval set** over no eval at all (good start, not final benchmark).

## 10. Where to go deeper (and what is next)

Now implemented in Steps 32-37: durable background upload jobs with reconnect-safe SSE, retrieval-vs-answer metrics, responsive design tokens with light/dark themes, extended positive/paraphrase/negative gold set, pipeline stage timing, and optional heading-aware chunking with A/B evaluation.

For deeper study:
- [`DEEP_DIVE.md`](DEEP_DIVE.md) — every concept, module, and line of logic explained
- [`MODELS.md`](MODELS.md) — the math behind embeddings, BM25, fusion, cross-encoder, and generation
- [`API_REFERENCE.md`](API_REFERENCE.md) — full HTTP/SSE contract
- [`GLOSSARY.md`](GLOSSARY.md) — plain-English term definitions

Still open for a future step (see [`NEXT_STEPS.md`](NEXT_STEPS.md)): auth + per-user isolation, multi-document Q&A, observability dashboard, rate limiting, and larger evaluation suites.
- Metadata DB for documents/users


