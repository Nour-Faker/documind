# DocuMind (RAG Document Q&A)

[![CI](https://github.com/Nour-Faker/documind/actions/workflows/ci.yml/badge.svg)](https://github.com/Nour-Faker/documind/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Local-first](https://img.shields.io/badge/local--first-Ollama%20%2B%20ChromaDB-7c3aed.svg)](https://ollama.com/)

**Upload a document. Ask a question. Verify every answer against the exact source page.**

![DocuMind UI - grounded answer with inspectable citations](docs/images/ui-preview.png)

<details>
<summary>Preview the light theme</summary>

![DocuMind light theme](docs/images/ui-light-full.png)

</details>

DocuMind is a local-first **Retrieval-Augmented Generation (RAG)** project. You upload a document (PDF/TXT/MD), ask a question, and get a **grounded answer** with cited source chunks (page, chunk index, similarity, rerank score, hybrid score).

It is built to solve a real problem: **document overload**. Instead of reading long files end-to-end, a person can ask a question and verify the answer against the exact retrieved passages.

> This is a learning/demo assistant, not a legal/medical authority.

## What it does

- **Grounded Q&A**: answers are generated from retrieved document context only; if missing, the API returns a "not found" style answer and `grounded=false`.
- **Citations for verification**: each answer returns source chunks with page/chunk/similarity/rerank/hybrid scores.
- **Hybrid retrieval**: combines BM25 keyword search + vector semantic search, then reranks with a cross-encoder.
- **Chat sessions (follow-ups)**: create a session per document so follow-up questions can use recent chat context for retrieval/prompting; rename, clear, filter, reopen, and export recent chats as Markdown. Switching documents clears mismatched sessions to avoid mixing context.
- **Streaming answers (SSE)**: watch the answer appear token by token in the UI or through `/api/v1/ask/stream`, with stop/regenerate controls, elapsed time, auto-scroll, and copy-answer.
- **Inspectable citations**: expand/copy source chunks, click citations to jump to evidence, read why each chunk was selected, open the original PDF page, and copy a shareable page link.
- **Document ingestion**: PDF/TXT/MD upload (file picker or drag-and-drop). PDFs use native extraction first, then OCR fallback for scanned/image-only pages. Background ingestion with durable (SQLite) job status and reconnect-safe SSE progress; original files are stored locally so citations can link back to the source page.
- **Document metadata & details**: list file type, pages, OCR/original-file status, indexed time, and expand a Details panel to preview stored chunks.
- **Local/private by default**: runs with local ChromaDB and local models (Ollama by default; Hugging Face optional).
- **Simple interfaces**: web UI at `/`, Swagger docs at `/docs`, JSON API under `/api/v1`.
- **Traceable project**: built in milestone steps/branches (see `docs/TRACEABILITY.md`).

## Architecture (high level)

```text
User/UI (/ or /docs)
   |
   v
FastAPI (app/main.py)
   |-------------------------------|-------------------------------|
   v                               v                               v
POST /api/v1/upload           POST /api/v1/ask              /api/v1/sessions
(upload.py)                   POST /api/v1/ask/stream        (sessions.py)
   |                           (ask.py: JSON/SSE)                 |
   v                               v                               v
Extract text                  Load session history           SQLite chat store
(pdf.py / txt-md decode)      (chat_store.py, optional)      (chat_store.py)
   |                               |
   v                               v
Chunk + page metadata         Embed question (+ follow-up context)
(chunker.py)                  (embedder.py)
   |                               |
   v                               v
Embed chunks                  Retrieve candidates
(embedder.py)                 (retriever.py: vector + BM25 hybrid)
   |                               |
   v                               v
Store in ChromaDB ----------> Rerank top candidates
(retriever.py)                (reranker.py cross-encoder)
                                   |
                                   v
                              Build grounded prompt + call LLM
                              -> answer + citations + grounded flag
                              -> click citation -> source card / original PDF page
```

### Documentation map

| Want to understand… | Read |
|---|---|
| **Every concept, model, and line of logic** | [`docs/DEEP_DIVE.md`](docs/DEEP_DIVE.md) |
| **The models and the math** (embeddings, BM25, fusion, cross-encoder, LLM, OCR) | [`docs/MODELS.md`](docs/MODELS.md) |
| **Complete HTTP API, schemas, SSE frames, error codes** | [`docs/API_REFERENCE.md`](docs/API_REFERENCE.md) |
| **Plain-English RAG glossary** | [`docs/GLOSSARY.md`](docs/GLOSSARY.md) |
| System architecture & design decisions | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) |
| Beginner reading order & tool primer | [`docs/LEARNING.md`](docs/LEARNING.md) |
| Practical usage & troubleshooting | [`docs/PROJECT_GUIDE.md`](docs/PROJECT_GUIDE.md) |
| Scripted 5-minute demo | [`docs/DEMO.md`](docs/DEMO.md) |
| 37-step branch/commit history | [`docs/TRACEABILITY.md`](docs/TRACEABILITY.md) |

## RAG logic (how an answer is produced)

### Indexing (upload)
1. Validate file type (`.pdf`, `.txt`, `.md`).
2. Extract text.
   - PDF: `pypdf` page-by-page extraction.
   - If a PDF page looks scanned/empty, render it (`pypdfium2`) and OCR it (`rapidocr-onnxruntime`).
3. Split text into overlapping chunks and keep page/chunk metadata.
4. Embed each chunk (Ollama or Hugging Face embedding model).
5. Store chunks + vectors + metadata in a Chroma collection for that document.

### Query (ask)
1. Embed the user question (and include recent follow-up context when a `session_id` is used).
2. Retrieve candidates from the document collection.
   - `vector` mode: semantic similarity only.
   - `hybrid` mode (default): fuse vector similarity + BM25 keyword score.
3. Rerank candidates with a cross-encoder (`question, chunk` pair scoring).
4. Build a strict prompt: "use only this context; cite sources; say not found if missing".
5. Generate answer with configured LLM provider.
   - `/api/v1/ask` waits for the full answer and returns one JSON response.
   - `/api/v1/ask/stream` forwards tokens as SSE events, then sends the same final JSON.
6. Return answer + `grounded` + source citations (+ session history when using chat sessions).
   - Each source includes `rank`, `selection_reasons[]`, and `score_summary` so you can audit why it was retrieved.

## Tech stack / tools (and why)

| Tool | Used for | Why it is here |
|---|---|---|
| FastAPI | API framework | Typed endpoints, validation, auto docs (`/docs`) |
| FastAPI `StreamingResponse` + SSE | Streaming answers | Sends incremental tokens and a final JSON event over one HTTP response |
| Uvicorn | ASGI server | Runs FastAPI locally/dev |
| Pydantic | Request/response schemas | Validates inputs/outputs (`AskRequest`, `AskResponse`, etc.) |
| pypdf | PDF text extraction | Fast native extraction for digital PDFs |
| pypdfium2 | PDF page rendering | Renders scanned pages for OCR fallback |
| rapidocr-onnxruntime | OCR | Local OCR for image-only/scanned PDFs |
| Pillow | Image support | Used in OCR/rendering path |
| langchain-text-splitters | Chunking utility | Recursive text splitting (project keeps RAG logic explicit) |
| Ollama (+ `ollama` Python client) | Local LLM/embeddings | Local/private inference, easy model switching |
| Hugging Face (`sentence-transformers`, `transformers`) | Optional LLM/embeddings | Alternative provider when not using Ollama |
| ChromaDB | Vector database | Local persistent vector storage + similarity search |
| SQLite (chat_history.db) | Chat session persistence | Keeps follow-up chat history across API restarts |
| SQLite (upload_jobs.db) | Durable upload job state | Survives reconnects; detects jobs interrupted by a server restart |
| BM25 (custom `app/services/bm25.py`) | Keyword retrieval | Exact-term matching (names/numbers/IDs) |
| sentence-transformers CrossEncoder | Reranking | Better relevance scoring than vector similarity alone |
| PyTorch (`torch`) | Model runtime | Backend for transformer models/reranker |
| pytest | Tests | Unit tests for chunking/BM25/hybrid fusion/chat session logic |
| GitHub Actions | CI | Runs tests on push/PR (`.github/workflows/ci.yml`) |
| Browser DOM / Clipboard APIs | Source UX | Expand/collapse evidence, copy source text, jump from citation links |
| Docker / docker-compose | Container run | Reproducible local run + Chroma volume |

## Project structure

```text
app/
  main.py                 # FastAPI app, UI mount, health/debug
  models.py               # Pydantic schemas
  routers/
    upload.py             # upload/list/delete documents
    ask.py                # grounded Q&A (normal + SSE streaming, session-aware)
    sessions.py           # chat session CRUD + rename/clear endpoints
  services/
    pdf.py                # PDF extraction + OCR fallback
    file_store.py         # local original-file storage for citation links
    chunker.py            # page-aware + heading-aware chunking
    embedder.py           # embeddings (Ollama/HF)
    retriever.py          # Chroma storage + vector/BM25/hybrid retrieval
    bm25.py               # BM25 keyword scorer
    reranker.py           # cross-encoder reranker
    chat_store.py         # SQLite-backed chat session store
    job_store.py          # SQLite-backed durable upload jobs
    upload_progress.py    # progress facade over job_store
  static/
    index.html            # web UI: chat sessions, streaming, inspectable sources
docs/
  DEMO.md                 # scripted 5-minute demo + troubleshooting
  ARCHITECTURE.md         # system design and data flow
  LEARNING.md             # tool-by-tool and RAG learning guide
  PROJECT_GUIDE.md        # practical guide
  TRACEABILITY.md         # milestone/branch/commit log
  images/                 # UI screenshots for README and demo
demo/
  sample-clinic-guide.pdf # 3-page digital PDF (citations / page links)
  sample-scanned-notice.pdf # image-only PDF (OCR fallback)
  sample-faq.md           # Markdown document (multi-doc demo)
eval/
  run_eval.py             # API-level evaluation runner
  make_dashboard.py       # history dashboard generator
  gold_clinic.json        # sample gold questions
  gold_clinic_extended.json # paraphrases + negative cases
  metrics.py            # recall@k, hit@k, MRR, grounded accuracy
tests/                    # unit tests (CI)
```

## Live demo walkthrough

See [`docs/DEMO.md`](docs/DEMO.md) for a scripted 5-minute walkthrough using the curated
sample documents in [`demo/`](demo/):
- digital PDF extraction + page-level citations and original PDF page links
- follow-up chat sessions + Markdown export
- negative question showing `grounded=false` (no hallucinated answer)
- OCR fallback on a scanned/image-only PDF
- hybrid vs vector evaluation with retrieval metrics (`hit@5`, `mean recall@5`, `MRR`)

## Quick start (local)

### 1. Prerequisites
- Python 3.11+ recommended
- Ollama installed and running (default provider)

Pull models (Ollama default):

```bash
ollama pull nomic-embed-text
ollama pull tinyllama
```

### 2. Install and run

```bash
python -m venv venv
# Windows
.\venv\Scripts\activate
# macOS/Linux
# source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env   # optional (defaults work)

uvicorn app.main:app --reload
```

Open:
- UI: `http://localhost:8000/`
- API docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

## Configuration

Copy `.env.example` to `.env` as needed.

| Variable | Default | Description |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `CHAT_MODEL` | `tinyllama` | Ollama chat model |
| `EMBED_MODEL` | `nomic-embed-text` | Ollama embedding model |
| `LLM_PROVIDER` | `ollama` | `ollama` or `huggingface` |
| `EMBED_PROVIDER` | `ollama` | `ollama` or `huggingface` |
| `HF_CHAT_MODEL` | `Qwen/Qwen2.5-0.5B-Instruct` | Hugging Face chat model |
| `HF_EMBED_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Hugging Face embedding model |
| `RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Cross-encoder reranker model |
| `CHROMA_PATH` | `./chroma_db` | Chroma persistence directory |
| `OCR_ENABLED` | `true` | PDF OCR fallback on/off |
| `CHAT_DB_PATH` | `./chat_history.db` | SQLite file for chat sessions/messages |
| `UPLOADS_DIR` | `./uploads` | Local storage for original uploaded files (used by citation links) |
| `MAX_UPLOAD_MB` | `25` | Max upload size in MB |
| `JOBS_DB_PATH` | `./upload_jobs.db` | SQLite file for durable background upload jobs |

### Switch to Hugging Face (optional)

```env
LLM_PROVIDER=huggingface
EMBED_PROVIDER=huggingface
HF_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
HF_CHAT_MODEL=Qwen/Qwen2.5-0.5B-Instruct
```

Restart the API and **re-index documents** after changing embedding provider/model (vector dimensions/space change).

## Web UI

The single-page UI at `/` is built with vanilla HTML/CSS/JS (no frontend build step). It includes:
- A two-step workspace (**1. Knowledge base** / **2. Ask & verify**) with live workspace stats
- Drag-and-drop upload with real stage progress (SSE + polling fallback)
- Session management, streaming controls, grounding badge, and copy/export actions
- Expandable source cards with scoring explanations and page-level links
- Light/dark themes, responsive layout, focus rings, and keyboard shortcuts (`Ctrl/Cmd+Enter`, `Esc`)

## API endpoints

- `POST /api/v1/upload` - upload and index a PDF/TXT/MD file (optional `?upload_id=` and `?background=true`)
- `GET /api/v1/upload/jobs` - recent upload jobs and their status
- `GET /api/v1/upload/progress/{upload_id}` - current durable upload progress/status
- `GET /api/v1/upload/progress/{upload_id}/stream` - reconnect-safe SSE stream of upload progress (`Last-Event-ID`)
- `POST /api/v1/ask` - ask a grounded question about one indexed document (optionally with `session_id`)
- `POST /api/v1/ask/stream` - same request body, streamed answer as Server-Sent Events
- `GET /api/v1/documents` - list indexed documents
- `GET /api/v1/documents/{doc_id}/details` - document metadata + stored chunk previews + original-file link
- `GET /api/v1/documents/{doc_id}/file` - open/download the original uploaded file (PDF page links use this)
- `DELETE /api/v1/documents/{doc_id}` - delete an indexed document and its stored file
- `POST /api/v1/sessions` - create a chat session for a document
- `GET /api/v1/sessions?doc_id=...` - list chat sessions (optionally filter by document)
- `GET /api/v1/sessions/{session_id}` - get session details/messages
- `PATCH /api/v1/sessions/{session_id}` - rename a session
- `DELETE /api/v1/sessions/{session_id}/messages` - clear messages but keep the session
- `DELETE /api/v1/sessions/{session_id}` - delete a chat session
- `GET /health` - config/health info
- `GET /debug/{doc_id}` - dev helper to inspect stored chunks

### Ask request example

```json
{
  "doc_id": "<doc_id>",
  "question": "What about Saturdays?",
  "top_k": 5,
  "retrieval_mode": "hybrid",
  "answer_style": "clear",
  "session_id": "<session_id>"
}
```

`retrieval_mode` can be:
- `hybrid` (default): BM25 + vector fusion
- `vector`: semantic-only retrieval

### Streaming ask (SSE)

`POST /api/v1/ask/stream` accepts the same JSON body as `/api/v1/ask` and returns
`text/event-stream`. Event sequence:

- `meta`: request identifiers, source count, and retrieval-stage timings
- `token`: incremental answer text
- `done`: final response with `answer`, `grounded`, `sources`, `chat_history`, and `timing`
- `error`: provider/generation failure detail

Both `/api/v1/ask` and `/api/v1/ask/stream` return an additive `timing` object (`validate`, `retrieve`, `rerank`, `generate` in ms, plus `first_token_ms` for streaming and `total_ms`), rendered as a pipeline timing line in the UI and included in Markdown exports.

The web UI uses this endpoint by default; uncheck **Stream answer** to call the plain JSON endpoint.
Use **Stop** to cancel an in-flight request and **Regenerate** to rerun the last question. The UI shows elapsed time and streamed chunk/character counts, can auto-scroll while streaming, and can copy or export the latest answer (plain text or Markdown with citations). Shortcuts: **Ctrl/Cmd+Enter** to ask, **Esc** to stop.

### Source details (inspectable evidence)

Every `sources[]` item includes the original fields plus:
- `rank`: 1-based position after reranking
- `selection_reasons[]`: plain-language reasons the chunk was selected
- `score_summary`: one-line explanation of retrieval/rerank signals

In the web UI:
- click a citation such as `(page 2, chunk 4)` to jump to its source card
- use **Show full text** to expand long evidence chunks
- use **Copy text** to copy the exact retrieved passage
- use **Open original PDF page** or **Copy page link** to verify/share the cited page

## Evaluation

Run end-to-end evaluation against a running API:

```bash
# single run
.\venv\Scripts\python.exe eval\run_eval.py

# compare hybrid vs vector
.\venv\Scripts\python.exe eval\run_eval.py --compare

# extended gold set (paraphrases + negative cases)
.\venv\Scripts\python.exe eval\run_eval.py --gold eval/gold_clinic_extended.json
.\venv\Scripts\python.exe eval\compare_chunking.py  # A/B: recursive vs heading-aware

# generate markdown dashboard from history
.\venv\Scripts\python.exe eval\make_dashboard.py
```

Reports separate **retrieval metrics** (`hit@5`, `mean recall@5`, `MRR`) from **answer metrics** (`grounded accuracy`, `keyword pass`, overall pass rate).

Outputs:
- `eval/reports/latest-report.json`
- `eval/reports/history.json`
- `eval/reports/dashboard.md`

See `eval/README.md` for details.

## Tests and CI

Run local unit tests:

```bash
.\venv\Scripts\python.exe -m pytest -q
```

CI runs the unit tests and checks UI JavaScript syntax on push/PR via GitHub Actions (`.github/workflows/ci.yml`).

### Docker (optional)

```bash
docker compose up --build
```

Then open `http://localhost:8000/`. In Docker, point `OLLAMA_HOST` to your host Ollama
(`http://host.docker.internal:11434`) or run a local Ollama container and set the URL
accordingly. Data persists in the `chroma_db` volume; local uploads/chat DB are also
bind-mounted (see `docker-compose.yml`).

## Project traceability (step-by-step)

This repo is intentionally built as milestones (branches + commits):

- Step 1: MVP RAG pipeline
- Step 2: README/architecture explanation
- Step 3: grounded answers + citations + UI
- Step 4: OCR fallback for scanned PDFs
- Step 5: hybrid retrieval (BM25 + vector)
- Step 6: tests + CI
- Step 7: Hugging Face provider option
- Step 8: evaluation set + runner
- Step 9: eval compare + TXT/MD support + branding
- Step 11: eval history + dashboard
- Step 12: full documentation/architecture/learning guide
- Step 13: chat sessions for follow-up questions
- Step 14: persisted chat sessions (SQLite)
- Step 15: streaming answers (SSE) + incremental UI
- Step 16: inspectable citations + explainable source selection
- Step 17: session management polish (rename + clear chat)
- Step 18: original file storage + open cited PDF page
- Step 19: streaming controls (stop/regenerate + timing)
- Step 20: session list polish (recency metadata + title filter)
- Step 21: document metadata view (type/pages/OCR/original-file/indexed time)
- Step 22: streaming UX polish (copy answer, auto-scroll, clearer stopped/partial state)
- Step 23: answer export (copy/download Markdown with citations)
- Step 24: document detail panel (metadata + chunk previews)
- Step 25: multi-document chat selection guardrails
- Step 26: drag-and-drop upload
- Step 27: upload stage feedback (stage checklist + elapsed time)
- Step 28: session export (copy/download chat as Markdown)
- Step 29: keyboard shortcuts (Ctrl/Cmd+Enter ask, Esc stop, focus after upload)
- Step 30: question templates / prompt starters
- Step 31: real server-side upload progress (SSE + status endpoint)
- Step 32: background ingestion + durable upload jobs (SQLite, reconnect-safe SSE)
- Step 33: retrieval-aware evaluation metrics + copyable source page links
- Step 34: redesigned responsive UI/UX with light/dark themes and design tokens
- Step 35: demo kit, screenshots, and GitHub presentation polish
- Step 36: per-stage pipeline timing (API + UI observability)
- Step 37: optional heading-aware chunking + repeatable A/B evaluation
- Step 38: complete documentation suite (deep dive, model math, API reference, glossary)

See the full log in `docs/TRACEABILITY.md`. Also see [`CHANGELOG.md`](CHANGELOG.md) for the
release summary and [`CONTRIBUTING.md`](CONTRIBUTING.md) for the milestone workflow.

## Limitations (honest)

- OCR quality depends on scan quality.
- Small local models (e.g. `tinyllama`) can give weak wording even when retrieval is correct.
- Chat sessions are stored locally in SQLite (chat_history.db) but are not user-isolated (no auth).
- No authentication/multi-user isolation yet.
- Hugging Face streaming uses `TextIteratorStreamer`; unusual pipelines without a tokenizer fall back to a single final chunk.
- Evaluation is a small sanity set, not a full benchmark.
- If you change embedding model/provider, you must re-index documents.

## Safety note

- Do not commit `.env` or secrets.
- Keep API keys local; rotate any exposed key.
- Do not upload sensitive personal documents to shared deployments without auth/isolation.

