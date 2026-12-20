# What to Add Next (Prioritized)

This is a practical roadmap for making the project more useful in the real world and better for learning RAG.

## Priority 1 — Real-world usefulness
- **OCR for scanned PDFs**: support image PDFs using OCRmyPDF/Tesseract; detect “no extractable text” and suggest OCR.
- **Better source citations in UI**: click a source to expand/copy, show page prominently.
- **Upload safeguards**: max file size, PDF page limit, clear errors, loading state.
- **Document management**: rename docs, show upload date, confirm delete.
- **Stronger default model option**: document recommended models by RAM/CPU.

## Priority 2 — RAG quality
- **Hybrid retrieval (BM25 + vector)**: combine keyword and semantic search.
- **Evaluation**: build a small Q/A test set and measure faithfulness/relevance.
- **Chunking improvements**: heading-aware splits, tune chunk size/overlap per document type.
- **Better “not found” behavior**: show confidence/threshold and suggested rephrases.

## Priority 3 — Product/engineering
- **Auth & users**: isolate documents per user.
- **Persistent metadata DB**: SQLite/Postgres for document records.
- **Streaming answers**: token streaming from Ollama.
- **Tests**: unit tests for chunker/retriever and API integration tests.
- **Observability**: log timings for extract/embed/retrieve/rerank/generate.

## Priority 4 — Safety & polish
- **Secrets hygiene**: keep `.env` local, rotate any leaked keys.
- **Rate limiting**: protect endpoints.
- **PII warning**: remind users not to upload sensitive data to shared deployments.

## Suggested next feature to build (best learning + impact)
**Add OCR fallback for scanned PDFs.** It teaches a real ingestion problem and makes the app useful for many real documents.
