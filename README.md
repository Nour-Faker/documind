# DocuMind (RAG Document Q&A)

A local-first **Retrieval-Augmented Generation (RAG)** project: upload documents (PDF/TXT/MD), ask questions in plain language, and get grounded answers with cited source chunks (page, chunk, similarity, rerank, hybrid score).

Built to understand the RAG pipeline end-to-end (not as a LangChain black box) and to be useful for a real human problem: **making long PDFs searchable and answerable without reading the whole thing**.

> Real-world use cases: student course packs / lecture notes, NGO reports, policy briefs, medical leaflets, product manuals, HR policies, legal/contract summaries, research papers.

## What makes this useful

- **Grounded answers**: the LLM is instructed to answer only from retrieved context and to say when the answer is not in the document.
- **Source citations**: every answer returns the exact chunks used (page number, chunk index, similarity/rerank/hybrid scores).
- **Hybrid retrieval**: combines BM25 keyword search + vector semantic search, then reranks results for better recall.
- **Local & private**: runs with Ollama + ChromaDB; your documents don't leave your machine.
- **Simple API + small web UI**: upload and ask from `/` or integrate via `/docs`.

## How it works (RAG pipeline)

```text
PDF
  -> text extraction (pypdf, page-aware)
  -> chunking (recursive, overlap, page metadata preserved)
  -> embeddings (nomic-embed-text via Ollama)
  -> vector store (ChromaDB, cosine distance)

Question
  -> embed question
  -> retrieve top candidates from Chroma
  -> rerank candidates with a cross-encoder (better relevance than vector-only)
  -> build grounded prompt with cited context
  -> local LLM answer (Ollama)
  -> answer + sources + grounded flag
```

## Tech stack

| Layer | Tool | Why |
|---|---|---|
| API | FastAPI | Typed, fast, auto-docs |
| PDF extraction | pypdf | Lightweight text extraction |
| Chunking | langchain-text-splitters | Recursive splitting respects boundaries |
| Embeddings | `nomic-embed-text` (Ollama) | Local, good quality |
| Vector DB | ChromaDB | Persistent local vector search (cosine) |
| Reranking | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Improves relevance over raw vector similarity |
| LLM | Ollama (default `tinyllama`) | Local inference, swappable model |
| UI | Small static HTML page | No frontend build step |

## Quick start

### 1) Prerequisites

- Python 3.11+ (for local run) or Docker
- [Ollama](https://ollama.com/) running locally

Pull the models:

```bash
ollama pull nomic-embed-text
ollama pull tinyllama
```

> You can swap `tinyllama` for a stronger local model (e.g. `llama3.2`, `mistral`, `qwen2.5`) by setting `CHAT_MODEL`.

### 2) Run locally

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
- Web UI: http://localhost:8000/
- Swagger: http://localhost:8000/docs
- Health: http://localhost:8000/health

### 3) Run with Docker

```bash
docker compose up --build
```

Notes:
- The compose file points the container to Ollama on your host via `host.docker.internal`.
- Chroma data is persisted in a Docker volume (`chroma_data`).
- The first build can take a while because it installs PyTorch (CPU) and downloads the reranker model.

## API

### Upload/index a PDF

```bash
curl -X POST http://localhost:8000/api/v1/upload \
  -F "file=@document.pdf"
```

Response:
```json
{
  "doc_id": "uuid",
  "chunks_stored": 87,
  "filename": "document.pdf",
  "message": "Indexed document.pdf (12 pages, 87 chunks)."
}
```

### Ask a question

```bash
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Content-Type: application/json" \
  -d '{
    "doc_id": "<doc_id>",
    "question": "What is the main conclusion?",
    "top_k": 5
  }'
```

Response (shape):
```json
{
  "answer": "...",
  "grounded": true,
  "question": "What is the main conclusion?",
  "doc_id": "...",
  "sources": [
    {
      "text": "...chunk text...",
      "chunk_index": 12,
      "page_number": 3,
      "similarity": 0.71,
      "rerank_score": 8.42,
      "source": "document.pdf"
    }
  ]
}
```

### Other endpoints

- `GET /api/v1/documents` �?" list indexed documents
- `DELETE /api/v1/documents/{doc_id}` �?" delete an indexed document
- `GET /debug/{doc_id}` �?" inspect stored chunks (dev helper)

## Configuration

Environment variables (see `.env.example`):

```env
OLLAMA_HOST=http://localhost:11434
CHAT_MODEL=tinyllama
EMBED_MODEL=nomic-embed-text
RERANKER_MODEL=cross-encoder/ms-marco-MiniLM-L-6-v2
CHROMA_PATH=./chroma_db
```

## Project structure

```text
app/
  main.py                 # FastAPI app + static UI mount
  models.py               # Pydantic request/response schemas
  routers/
    upload.py             # upload/list/delete documents
    ask.py                # grounded Q&A endpoint
  services/
    pdf.py                # PDF text extraction (page-aware)
    chunker.py            # recursive chunking with page metadata
    embedder.py           # Ollama embeddings
    retriever.py          # ChromaDB storage + vector retrieval
    reranker.py           # cross-encoder reranking
  static/
    index.html            # minimal web UI
Dockerfile
docker-compose.yml
requirements.txt
```

## Design decisions (and what I learned)

- **Page-aware chunking**: page markers are preserved during extraction so answers can point to pages, not just chunks.
- **OCR fallback**: when a PDF page has little/no extractable text, the app renders the page and runs OCR so scanned documents can still be indexed.
- **Cosine distance**: Chroma is configured with `hnsw:space: cosine` because embedding similarity is directional.
- **Retrieve more, rerank less**: vector search fetches candidates; a cross-encoder reranks them for actual question-chunk relevance before prompting the LLM.
- **Grounding over guessing**: the prompt explicitly forbids outside knowledge and returns a `grounded` flag so clients can detect "not found".
- **Local-first**: no external API keys required; good for private documents and learning the mechanics.

## Learn RAG by reading this code

If you want to understand RAG, follow the request path in this order:

1. `app/routers/upload.py` — entry point: receives a PDF and orchestrates indexing.
2. `app/services/pdf.py` — extraction: turns PDF pages into text (and shows why scanned PDFs are hard).
3. `app/services/chunker.py` — chunking: splits text into retrievable units while keeping page metadata.
4. `app/services/embedder.py` — embeddings: converts text/chunks into vectors.
5. `app/services/retriever.py` — vector store: stores vectors in Chroma and retrieves the nearest chunks by cosine similarity.
6. `app/services/reranker.py` — second-stage ranking: re-scores candidates using the question + chunk together.
7. `app/routers/ask.py` — generation: builds a grounded prompt, calls the LLM, returns answer + sources.

Key RAG concepts to notice:
- **Indexing vs querying** are different pipelines.
- **Chunking quality** controls what can be retrieved.
- **Similarity is not the same as relevance** (why reranking helps).
- **Grounding/citations** are what make RAG safer and more useful than plain chat.

## Limitations (honest)

- **Scanned PDFs / images**: OCR fallback is included (`rapidocr-onnxruntime` + `pypdfium2`), but OCR quality depends on scan quality.
- **Model quality depends on your local LLM**: `tinyllama` is fast/small but not the smartest; use a stronger model for better answers.
- **No auth / multi-user isolation**: intended as a local/dev project.
- **No evaluation harness yet**: next step is adding RAGAS-style evaluation.

## Hybrid retrieval (why)

- **Vector search** is good at meaning/paraphrases.
- **BM25 keyword search** is good at exact terms (names, numbers, IDs, rare words).
- This project fuses both (hybrid) then uses a cross-encoder reranker to pick the best chunks for the LLM.

You can choose mode per request:

`json
{
  "doc_id": "...",
  "question": "...",
  "retrieval_mode": "hybrid"
}
`

Use "vector" to compare behavior.

## Evaluation

Run a small end-to-end RAG evaluation (API must be running):

`ash
.\venv\Scripts\python.exe eval\run_eval.py
`

See eval/README.md for details.

## Tests

Run local tests (no Ollama/model download required for these unit tests):

`ash
.\venv\Scripts\python.exe -m pytest -q
`

## Project traceability (step-by-step)

This repo is documented as milestones so the evolution is clear:

- `step/01-mvp-rag-pipeline` (`2c3c2f1`) — MVP RAG pipeline
- `step/02-docs-readme` (`daa6f7b`) — README/architecture docs
- `step/03-grounded-rag-ui` (`9d3dfc3`) — grounded answers, citations, UI, doc management
- `step/04-ocr-fallback` (`34e5102`) — OCR fallback for scanned PDFs
- `step/05-hybrid-retrieval` (next) — BM25 + vector hybrid retrieval

See `docs/TRACEABILITY.md` for the full step log.

## Roadmap

- [x] OCR fallback for scanned PDFs
- [x] Hybrid retrieval (BM25 + vectors)
- [ ] Streaming responses
- [ ] RAG evaluation (faithfulness / relevance)
- [ ] Multi-document chat / collections
- [ ] Auth + deployment profile

## Safety note

Do not commit `.env` files or API keys. This repo includes `.env.example`; keep real secrets local.













