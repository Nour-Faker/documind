# Project Guide (Practical)

This guide is the practical "how to run and understand" companion to:
- `README.md` (overview)
- `docs/DEMO.md` (scripted 5-minute demo walkthrough)
- `docs/ARCHITECTURE.md` (system design)
- `docs/LEARNING.md` (tool-by-tool learning guide)
- `docs/TRACEABILITY.md` (step-by-step milestone log)

## 1) What this project is

DocuMind is a local-first **RAG (Retrieval-Augmented Generation)** app for asking questions about your own documents.

Supported uploads:
- PDF (`.pdf`) with OCR fallback for scanned/image-only pages
- Text files (`.txt`)
- Markdown (`.md`, `.markdown`)

The API returns:
- an answer
- `grounded` (whether the answer is supported by retrieved context)
- cited source chunks (page/chunk/similarity/rerank/hybrid scores)
- plain-language source explanations (`rank`, `selection_reasons[]`, `score_summary`)

## 2) Why it is useful

Real-world problem: people have long documents and need quick, trustworthy answers.

Examples:
- clinic/HR policy documents
- course notes and handouts
- manuals and procedures
- reports and briefs

RAG helps by retrieving relevant passages first, then generating an answer from those passages (instead of guessing).

## 3) How to run

### Prerequisites
- Python 3.11+ recommended
- Ollama running locally (default provider)

Pull default models:

```bash
ollama pull nomic-embed-text
ollama pull tinyllama
```

### Start the app

```bash
python -m venv venv
# Windows
.\venv\Scripts\activate
# macOS/Linux
# source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env   # optional
uvicorn app.main:app --reload
```

Open:
- UI: `http://localhost:8000/`
- Swagger: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

## 4) How to use the API

### Open original source file
- `GET /api/v1/documents/{doc_id}/file` serves the original uploaded PDF/TXT/MD.
- PDF citations in the UI open this endpoint with `#page=<n>` to jump to the cited page.

### Chat sessions (follow-up questions)
- `POST /api/v1/sessions` with `{ "doc_id": "...", "title": "optional" }`
- Use returned `session_id` in `/api/v1/ask` or `/api/v1/ask/stream` to keep follow-up context.
- `GET /api/v1/sessions?doc_id=...` lists sessions (most recently updated first); `GET /api/v1/sessions/{id}` returns messages.
- The UI can copy or download a selected session's chat as Markdown via **Copy chat** / **Export .md**.
- The web UI shows session update time, session-document association, and can filter sessions by title.
- Switching documents clears a selected chat session if it belongs to another document; the API also rejects mismatched `session_id`/`doc_id` with HTTP 400.
- `PATCH /api/v1/sessions/{id}` with `{ "title": "New name" }` renames a session.
- `DELETE /api/v1/sessions/{id}/messages` clears chat history but keeps the session and its title.
- Sessions/messages are persisted locally in SQLite (`CHAT_DB_PATH`, default `./chat_history.db`).


### Upload a document
`POST /api/v1/upload` (multipart form field: `file`)

- Supports PDF, TXT, and MD uploads.
- PDFs use pypdf text extraction first, then OCR fallback for scanned/image-only pages (requires Tesseract + Poppler installed).
- Optional `upload_id` query param enables progress tracking: `POST /api/v1/upload?upload_id=<id>`.
- Progress endpoints (for UI/SSE clients): `GET /api/v1/upload/progress/{upload_id}`, `GET /api/v1/upload/progress/{upload_id}/stream` (supports `Last-Event-ID`), and `GET /api/v1/upload/jobs`.
- Add `?background=true` to return `202 Accepted` immediately with `job_id`, `progress_url`, and `stream_url` while ingestion runs in a worker thread. Omit it for the original synchronous `201` behavior.

Returns a `doc_id` used for questions.

### Ask a question
`POST /api/v1/ask` (supports optional `session_id`)

In the web UI you can stop an in-flight request and regenerate the last question; elapsed time and streamed chunk/char counts are shown. You can also copy the answer, copy/download it as Markdown with citations, and toggle auto-scroll during streaming; stopped requests keep any partial answer visible. Shortcuts: Ctrl/Cmd+Enter asks, Esc stops; the question box is focused after a successful upload. Prompt-starter chips can prefill common grounded questions.

For incremental answers, use `POST /api/v1/ask/stream` with the **same JSON body**. It returns `text/event-stream` events:
- `meta`: request ids + source count
- `token`: answer text chunk
- `done`: final answer/citations (same fields as `/ask`)
- `error`: provider failure detail

Each returned source can be expanded/copied in the UI, opened at its original PDF page, or shared via **Copy page link**. Answer citations such as `(page 2, chunk 4)` are clickable and jump to the matching source card.

Example:

```json
{
  "doc_id": "<doc_id>",
  "question": "What are the clinic hours?",
  "top_k": 5,
  "retrieval_mode": "hybrid",
  "answer_style": "clear"
}
```

Options:
- `retrieval_mode`: `hybrid` (default, BM25 + vector) or `vector`
- `answer_style`: `clear`, `simple`, `detailed`
- `language`: optional response language hint

### Other endpoints
- `GET /api/v1/documents`
- `GET /api/v1/documents/{doc_id}/details` -> document metadata, original-file URL, and a short preview of stored chunks.

Returns document metadata including filename, file type, page count (when known), OCR usage, chunk count, original-file availability, and created timestamp. (list indexed docs)
- `DELETE /api/v1/documents/{doc_id}` (delete doc)
- `GET /debug/{doc_id}` (inspect chunks)

## 5) RAG pipeline in this codebase

### Upload/indexing path
1. `app/routers/upload.py` validates the file and orchestrates indexing.
2. `app/services/pdf.py` extracts PDF text page-by-page and uses OCR fallback when needed.
3. `app/services/chunker.py` splits text into chunks and preserves page/chunk metadata.
4. `app/services/embedder.py` creates embeddings.
5. `app/services/retriever.py` stores chunks + vectors + metadata in ChromaDB.

### Ask/query path
1. `app/routers/ask.py` validates the request and checks the document exists.
2. `app/services/retriever.py` embeds the question and retrieves candidates (vector or hybrid).
3. `app/services/bm25.py` provides keyword scoring for hybrid mode.
4. `app/services/reranker.py` reranks candidates with a cross-encoder.
5. `app/routers/ask.py` builds a grounded prompt and calls the configured LLM.
   - `/api/v1/ask` returns the completed answer as JSON.
   - `/api/v1/ask/stream` streams tokens as SSE and ends with a final `done` event.
6. Response includes answer + citations + `grounded` (+ session history when `session_id` is used), plus why each source was selected.

## 6) Configuration (important)

See `.env.example`.

- `LLM_PROVIDER` / `EMBED_PROVIDER`: `ollama` or `huggingface`
- `CHAT_MODEL` / `EMBED_MODEL`: Ollama model names
- `HF_CHAT_MODEL` / `HF_EMBED_MODEL`: Hugging Face model names
- `RERANKER_MODEL`: cross-encoder reranker
- `CHROMA_PATH`: local Chroma persistence path
- `OCR_ENABLED`: enable/disable OCR fallback for scanned PDFs
- `CHAT_DB_PATH`: local SQLite file for chat sessions/messages
- `JOBS_DB_PATH`: local SQLite file for durable background upload jobs
- `UPLOADS_DIR`: local folder for original uploaded files
- `MAX_UPLOAD_MB`: max upload size in MB

If you change the embedding model/provider, re-index your documents.

## 7) Evaluation (quality checks)

With the API running:

```bash
.\venv\Scripts\python.exe eval\run_eval.py
.\venv\Scripts\python.exe eval\run_eval.py --compare
.\venv\Scripts\python.exe eval\make_dashboard.py
```

This produces:
- `eval/reports/latest-report.json`
- `eval/reports/history.json`
- `eval/reports/dashboard.md`

The eval is a lightweight sanity check (grounding, expected page, keyword signals), not a full benchmark.

## 8) Tests / CI

Local unit tests:

```bash
.\venv\Scripts\python.exe -m pytest -q
```

GitHub Actions runs the same tests on push/PR (`.github/workflows/ci.yml`).

## 9) Common issues

- **`/ask` returns 503 / stream emits `error`**: LLM provider not ready (Ollama not running/model missing, or HF model load issue).
- **Weak answers**: use a stronger chat model than `tinyllama`.
- **Scanned PDF gives poor/no text**: OCR fallback may produce low-quality text on bad scans.
- **Changed embedding model**: re-upload/re-index docs.
- **"Could not load documents" / Chroma legacy issue**: retriever includes a fallback for broken legacy collections.

## 10) Where to learn more

- **Complete concept/model/logic reference**: `docs/DEEP_DIVE.md`
- **Model math and worked examples**: `docs/MODELS.md`
- **Full API & SSE reference**: `docs/API_REFERENCE.md`
- **Plain-English glossary**: `docs/GLOSSARY.md`
- Architecture and data flow: `docs/ARCHITECTURE.md`
- Tool-by-tool explanation: `docs/LEARNING.md`
- Milestone history: `docs/TRACEABILITY.md`
- Eval usage: `eval/README.md`

