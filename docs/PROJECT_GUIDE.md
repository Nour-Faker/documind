# Project Guide: RAG PDF Q&A (Learn Every Tool)

This document explains **how this project works**, **what every tool does**, and **how to extend it**. It’s written so you can use the codebase as a RAG learning project.

---

## 1) What this project is

This is a local **RAG (Retrieval-Augmented Generation)** app.

- You upload a PDF.
- The app extracts text, splits it into chunks, converts chunks into embeddings, and stores them in a vector database.
- You ask a question.
- The app retrieves the most relevant chunks, reranks them, then asks a local LLM to answer **using only that context**.
- It returns the answer + the source chunks (page/chunk/scores) so a human can verify it.

### Real human-world problem it targets
**Document overload / information access.** People often have long PDFs (course notes, NGO reports, policies, manuals, medical/benefits leaflets) and need a specific answer quickly. This project helps them *find and understand* information faster, while showing citations to reduce hallucination risk.

> Important: this is a learning/demo assistant, not a medical/legal authority.

---

## 2) The RAG pipeline (the core concept)

RAG has two phases:

### A. Indexing phase (when you upload a PDF)
```text
PDF file
  -> extract text (page-aware)
  -> split into chunks
  -> embed each chunk (text -> vector)
  -> store vectors + metadata in ChromaDB
```

### B. Query phase (when you ask a question)
```text
User question
  -> embed question (question -> vector)
  -> vector search in ChromaDB (top candidates)
  -> rerank candidates with cross-encoder (better relevance)
  -> build a grounded prompt (context + rules)
  -> LLM generates answer from context only
  -> return answer + cited sources + grounded flag
```

### Why RAG instead of “just ask an LLM”?
A plain LLM may guess or hallucinate. RAG gives the LLM **your document’s actual text** as context and asks it to answer from that context. The citations let a person verify.

---

## 3) Code map (read in this order)

| File | Responsibility |
|---|---|
| `app/main.py` | Creates FastAPI app, mounts routers/UI, health/debug endpoints. |
| `app/routers/upload.py` | Upload endpoint: validates PDF, runs indexing pipeline, lists/deletes docs. |
| `app/services/pdf.py` | Extracts text from PDF pages and adds page markers. |
| `app/services/chunker.py` | Splits text into chunks while keeping page/chunk metadata. |
| `app/services/embedder.py` | Calls Ollama to create embeddings for chunks/questions. |
| `app/services/retriever.py` | Stores/searches chunks in ChromaDB; lists/deletes documents. |
| `app/services/reranker.py` | Re-scores retrieved chunks with a cross-encoder. |
| `app/routers/ask.py` | Question endpoint: retrieve -> rerank -> prompt LLM -> return grounded answer. |
| `app/models.py` | Pydantic schemas (request/response validation and docs). |
| `app/static/index.html` | Small web UI that calls the API. |
| `Dockerfile` / `docker-compose.yml` | Containerized run setup. |
| `.env.example` | Configuration template. |

---

## 4) Every tool/library explained

## Python / runtime
- **Python 3.11**: the project/runtime target (also used in Docker). Use 3.11/3.13 for best dependency wheel support.
- **venv**: isolates project dependencies from your system Python.

## Web API
- **FastAPI** (`fastapi`): web framework for the API. Gives you typed endpoints, validation, and automatic docs.
- **Uvicorn** (`uvicorn`): ASGI server that runs the FastAPI app (`uvicorn app.main:app --reload`).
- **python-multipart**: required by FastAPI to handle file uploads (`UploadFile` / form-data).
- **Pydantic** (`pydantic`): validates request/response data models (e.g., `AskRequest`, `AskResponse`). If a request is malformed, FastAPI returns a clear error.

## PDF + chunking
- **pypdf** (`pypdf`): reads PDF files and extracts text from pages. Works well for text-based PDFs.
- **pypdfium2** (`pypdfium2`): renders PDF pages to images when OCR fallback is needed (for scanned/image-only PDFs).
- **rapidocr-onnxruntime** (`rapidocr-onnxruntime`): runs OCR on rendered page images locally (ONNX Runtime). This lets scanned PDFs be indexed.
- **Pillow** (`Pillow`): image handling support used in the rendering/OCR path.
- **langchain-text-splitters**: used only for `RecursiveCharacterTextSplitter`. It splits long text into chunks while trying to respect natural boundaries (paragraphs/newlines/sentences/spaces).
  - Why not “the whole LangChain framework”? This project keeps the RAG logic explicit so you can learn each step.

## Embeddings + LLM (local)
- **Ollama** (the app) + **ollama** (Python client): runs local models and exposes an API (default `http://localhost:11434`).
- **`nomic-embed-text`** (embedding model): converts text into a numeric vector (embedding). Similar meanings -> vectors close together.
- **`tinyllama`** (chat model, default): generates the final answer. It’s small/fast but limited; you can swap to a stronger model via `CHAT_MODEL`.
- **Environment variables**:
  - `OLLAMA_HOST` – where Ollama is reachable.
  - `EMBED_MODEL` – embedding model name.
  - `CHAT_MODEL` – chat/answer model name.

## Vector database
- **ChromaDB** (`chromadb`): local vector database. Stores chunk text + embedding + metadata and performs similarity search.
  - This project uses a persistent local DB at `CHROMA_PATH` (default `./chroma_db`).
  - We configure collections with `hnsw:space: cosine` so similarity is cosine-based.
  - Metadata stored per chunk: `doc_id`, `source`, `chunk_index`, `page_number`, `created_at`.

## Retrieval & reranking
- **BM25 (in-project implementation, pp/services/bm25.py)**: keyword-based retrieval. Good for exact words, names, numbers.
- **Hybrid retrieval** (pp/services/retriever.py): combines vector similarity (semantic) + BM25 (keyword), then returns top candidates.
- **sentence-transformers** (`sentence-transformers`): loads the cross-encoder reranker model.
- **Cross-encoder model** (`cross-encoder/ms-marco-MiniLM-L-6-v2`): scores *(question, chunk)* pairs together. This is usually more accurate for relevance than vector similarity alone.
- **PyTorch** (`torch`): backend required by sentence-transformers. Docker installs CPU-only torch to keep image lighter.

## DevOps / config
- **Docker**: packages the app and dependencies into a runnable container.
- **docker-compose**: runs the app with the right ports/env/volume. The compose file mounts a volume for Chroma and points to host Ollama via `host.docker.internal`.
- **.env / .env.example**: config values. `.env` should stay local (never commit secrets).

## Frontend
- **Static HTML/CSS/JS** (`app/static/index.html`): simple no-build UI. It calls the API with `fetch()` for upload, listing docs, asking questions, and delete.

---

## 5) What happens on each request

## `POST /api/v1/upload`
1. Validate file is a PDF.
2. `pdf.extract_text()` reads pages and returns page-marked text. If a page has little/no extractable text, it renders the page and uses OCR (when `OCR_ENABLED=true`).
3. `chunker.chunk_text()` splits into chunks with `page_number` and `chunk_index`.
4. `embedder.embed_texts()` embeds every chunk via Ollama.
5. `retriever.store_chunks()` stores documents + embeddings + metadata in Chroma.
6. Returns `doc_id` (you need this to ask questions) and notes when OCR was used.

## `POST /api/v1/ask`
1. Validate request (`doc_id`, `question`, `top_k`, optional `language`/`answer_style`).
2. `retriever.retrieve_chunks()` embeds the question and finds similar chunks in Chroma.
3. `reranker.rerank()` re-scores candidates and keeps top `top_k`.
4. `ask.py` builds a **grounded prompt** (rules: use only context; cite sources; say “not found” when missing).
5. Ollama chat model generates the answer.
6. Response includes `answer`, `grounded`, and `sources` (text/page/chunk/similarity/rerank score).

## Other endpoints
- `GET /api/v1/documents` – list indexed docs.
- `DELETE /api/v1/documents/{doc_id}` – delete indexed doc.
- `GET /health` – config/status sanity check.
- `GET /debug/{doc_id}` – inspect stored chunks (dev helper).
- `GET /` – web UI.

---

## 6) How to run (local)

```powershell
# from project root
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt

# make sure Ollama is running
ollama pull nomic-embed-text
ollama pull tinyllama

.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open:
- UI: http://localhost:8000/
- API docs: http://localhost:8000/docs

## 7) How to run (Docker)

```bash
docker compose up --build
```

Make sure Ollama is running on the host and models are pulled.

---

## 7.1) Switch to Hugging Face (optional)

Set in .env:

`env
LLM_PROVIDER=huggingface
EMBED_PROVIDER=huggingface
HF_EMBED_MODEL=sentence-transformers/all-MiniLM-L6-v2
HF_CHAT_MODEL=Qwen/Qwen2.5-0.5B-Instruct
`

Then restart the API and re-upload/re-index your documents.

## 8) How to verify it works

Quick checks:
```powershell
# API health
curl http://localhost:8000/health

# list indexed docs
curl http://localhost:8000/api/v1/documents
```

Manual test:
1. Upload `sample-clinic-guide.pdf`.
2. Ask: “What are the clinic hours?” (should be grounded, cite page 1).
3. Ask: “How much does a standard visit cost, and what if I can’t pay?” (page 2).
4. Ask: “What should I do if I miss a medication dose?” (page 3).
5. Ask: “Does the clinic offer dental surgery?” (should be **not found / grounded=false**).

What I verified in this environment (automated smoke check via FastAPI TestClient):
- `GET /health` -> 200 OK with expected config.
- `GET /` -> 200 OK and serves the HTML UI.
- `GET /api/v1/documents` -> 200 OK and returns indexed documents.
- `GET /debug/{doc_id}` -> 200 OK, collection exists, chunk count returned.

Note: this smoke check does not call Ollama generation; asking a question requires Ollama running with the chat+embed models pulled.

---

## 9) What to add next (best improvements)

### High-impact product features
1. **OCR for scanned PDFs** (Tesseract / OCRmyPDF) – big real-world improvement.
2. **Chat history per document** – follow-up questions with conversation context.
3. **Multi-document search** – ask across a folder/collection (useful for policies/research).
4. **Auth + per-user document isolation** – needed for real deployment.
5. **Better upload UX** – progress, file size/page count, delete confirmation, error details.

### RAG quality improvements
6. **Hybrid retrieval (BM25 + vectors)** – better keyword + semantic recall.
7. **Evaluation set + metrics (RAGAS/TruLens-style)** – measure faithfulness, retrieval relevance, answer relevance.
8. **Better chunking strategies** – heading-aware chunking, page/section titles, chunk overlap tuning.
9. **Citations in answer text mapped to source IDs** – stronger traceability.
10. **Query rewriting / rerank tuning** – improve retrieval for vague questions.

### Engineering improvements
11. **Tests** (unit tests for chunker/retriever/ask prompt; integration tests).
12. **Logging/observability** – structured logs, timings per stage.
13. **Streaming responses** – better UX for long answers.
14. **Persist document metadata in SQLite/Postgres** – instead of inferring from Chroma metadata.
15. **Background indexing queue** – for large PDFs.

### Security/cleanup
16. **Remove/rotate any secrets from local `.env`** (do not commit secrets).
17. **Add rate limiting and upload size limits**.

---

## 10) Common issues

- **`No module named ...` / launcher path error**: recreate venv with `py -3.11 -m venv venv` and install deps.
- **Upload works but ask fails**: Ollama not running or models not pulled (`ollama pull nomic-embed-text`, `ollama pull tinyllama`).
- **Scanned PDF gives poor/no results**: no OCR yet; use text-based PDF.
- **“Could not load documents” in UI**: check `/api/v1/documents` and server logs; old Chroma DBs may contain legacy collections (the retriever now skips broken ones).
- **Weak answers**: use a stronger `CHAT_MODEL` (e.g. `llama3.2`, `qwen2.5`) and keep prompts grounded.

---

## 11) One-sentence mental model

> RAG = *search the right document chunks first, then ask the LLM to explain only what those chunks support.*





