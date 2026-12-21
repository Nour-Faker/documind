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
| 5. Hybrid retrieval | Combine BM25 (keyword) + vector search for better retrieval | `step/05-hybrid-retrieval` | `pending` | Done (on step branch) |

## What each step means (learning)

### Step 1 — MVP RAG pipeline
**Human problem:** “I have a PDF and need answers from it.”
**RAG concepts:** ingestion, chunking, embeddings, vector store, retrieval, reranking, generation.
**Key code:** `app/services/*`, `app/routers/upload.py`, `app/routers/ask.py`.

### Step 2 — README / project explanation
**Human problem:** others (and future you) need to understand the project.
**RAG concepts:** pipeline explanation, architecture, tradeoffs.

### Step 3 — Grounded RAG app + UI
**Human problem:** users need trustworthy, verifiable answers (not hallucinations).
**RAG concepts:** grounding, citations, page provenance, retrieval/rerank visibility, “not found” behavior.
**Key additions:** `grounded` response, page/chunk citations, `/` web UI, docs list/delete, `docs/PROJECT_GUIDE.md`.

### Step 4 — OCR fallback
**Human problem:** many real PDFs are scanned (no text layer).
**RAG concepts:** ingestion robustness; OCR quality affects downstream chunking/retrieval.
**Key additions:** `pypdfium2` rendering + `rapidocr-onnxruntime` OCR fallback in `app/services/pdf.py`.

### Step 5 — Hybrid retrieval
**Human problem:** semantic search misses exact keywords/names/numbers; keyword search misses paraphrases.
**RAG concepts:** BM25 keyword retrieval + vector semantic retrieval, score fusion, better recall.
**Key additions:** `app/services/bm25.py`, hybrid mode in `app/services/retriever.py`, `retrieval_mode` in API/UI.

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









