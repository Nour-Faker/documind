# 5-Minute Demo Walkthrough

A scripted demo you can run locally to show **grounded retrieval, inspectable citations,
follow-up sessions, OCR fallback, and evaluation** — without exposing real data.

For the underlying concepts, models, and exact logic behind every step of this demo, see
[`DEEP_DIVE.md`](DEEP_DIVE.md), [`MODELS.md`](MODELS.md), and [`GLOSSARY.md`](GLOSSARY.md).

![DocuMind dark UI](images/ui-preview.png)

<details>
<summary>Light theme screenshot</summary>

![DocuMind light UI](images/ui-light-full.png)

Full dark screenshot: ![DocuMind dark UI full page](images/ui-dark-full.png)

</details>

## Before you start

1. Install and start Ollama, then pull the default models:
   ```bash
   ollama pull nomic-embed-text
   ollama pull tinyllama
   ```
2. Start DocuMind:
   ```bash
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```
3. Open `http://localhost:8000/`. Health check: `http://localhost:8000/health`.
4. Sample files are in [`demo/`](../demo/README.md): a 3-page digital PDF, a 1-page
   scanned PDF (OCR), and a Markdown FAQ.

> First run downloads the cross-encoder reranker (`cross-encoder/ms-marco-MiniLM-L-6-v2`).
> A local CPU LLM such as `tinyllama` can take ~30-90 seconds per answer; that is normal
> for a local-first demo.

## Scripted flow (5 minutes)

### 1. Upload a digital PDF (~45s)
1. Drag `demo/sample-clinic-guide.pdf` onto the drop zone (or use the file picker).
2. Watch the stage checklist: **received / extracting / chunking / storing** (streamed via SSE).
3. Notice the document card metadata: `PDF • 3 pages • 5 chunks • original file available`.
4. Click **Use** (or select it in the Document dropdown).

**Ask:** `What are the clinic hours?`
- Expected: `grounded=true`, answer includes `Monday to Friday: 8:00 AM to 6:00 PM`,
  `Saturday: 9:00 AM to 1:00 PM`, `Sunday: Closed`, and a `(page 1, chunk ...)` citation.
- Click the citation in the answer → the matching source card is highlighted.
- Expand **Show full text**, click **Copy text**, or **Copy page link** to share
  `/api/v1/documents/{doc_id}/file#page=1`.
- Click **Open original PDF page** to verify the claim directly in the source PDF.

### 2. Follow-up chat session (~60s)
1. Click **New** to create a session for this document.
2. **Ask:** `What about Saturdays?`
   - The question is short and ambiguous on its own; session context + hybrid retrieval
     resolve it to the clinic hours on page 1.
3. **Ask:** `How much does a standard visit cost, and what if I can't pay?`
   - Expected: `20 TND` and a `fee waiver` (page 2).
4. Click **Export .md** to download the chat with citations, or **Copy** to copy it.
5. Try switching to `demo/sample-faq.md` while a session is selected: DocuMind clears the
   mismatched session to avoid mixing context across documents.

### 3. Prove grounding (negative test) (~30s)
**Ask:** `Does the clinic offer dental surgery?`
- Expected: `grounded=false` and a "cannot find this information" style answer.
- This is the key RAG safety demonstration: the model refuses instead of inventing a service.
- Optional: toggle **Retrieval mode** to `Vector only` in **Retrieval & answer options**
  and compare the ranked source cards against `Hybrid (BM25 + vector)`.

### 4. OCR fallback (~45s)
1. Upload `demo/sample-scanned-notice.pdf` (an image-only PDF).
2. Watch the stage checklist spend time in **extracting** (page rendering + OCR).
3. The document card shows `OCR used • 1 page • original file available`.
4. **Ask:** `What emergency number is listed?`
   - Expected: `190`, cited to page 1.
   - Honest caveat: small sample scans can produce OCR typos (e.g. merged words). This is
     a good moment to discuss OCR quality and why citations matter.

### 5. Evaluation & API (~60s)
With the API running, run the gold evaluation set from another terminal:

```bash
.\venv\Scripts\python.exe eval\run_eval.py --gold eval/gold_clinic_extended.json
.\venv\Scripts\python.exe eval\run_eval.py --compare
.\venv\Scripts\python.exe eval\compare_chunking.py
.\venv\Scripts\python.exe eval\make_dashboard.py
```

The report separates **retrieval metrics** (`hit@5`, `mean recall@5`, `MRR`) from
**answer metrics** (`grounded accuracy`, `keyword pass`, overall pass rate), so you can
tell whether a miss came from retrieval or generation.

For the API demo, open `http://localhost:8000/docs` and try:
- `GET /api/v1/documents` → list indexed docs
- `GET /api/v1/documents/{doc_id}/details` → metadata + chunk previews
- `POST /api/v1/ask` → grounded JSON response with `sources[]`
- `POST /api/v1/ask/stream` → SSE `meta`, `token`, `done` events

## Useful extras to show
- **Light/dark theme** toggle in the top bar (persisted in `localStorage`)
- **Keyboard shortcuts**: `Ctrl/Cmd+Enter` to ask, `Esc` to stop streaming
- **Prompt starters**: click `Summarize` or `Key dates` to prefill a grounded question
- **Answer export**: copy plain text, copy Markdown with citations, or download `.md`
- **Background upload**: `POST /api/v1/upload?background=true` returns `202` with
  `progress_url` / `stream_url`; follow `GET /api/v1/upload/progress/{upload_id}/stream`

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Connection refused` on `/health` | Start Uvicorn (`uvicorn app.main:app --reload`) and confirm port 8000 |
| Ollama connection error | Start Ollama and pull `nomic-embed-text` + `tinyllama` |
| Slow first answer | Reranker model downloads on first use; CPU LLMs are slow on first load |
| Embedding dimension mismatch | Re-index documents after switching embedding provider/model |
| OCR produces typos | Use higher-resolution/scanned-clear PDFs; citations let you verify the source |
| Citation link says original file not found | Documents indexed before original-file storage was added have no saved original; re-upload |
| Port 8000 already in use | Run Uvicorn on another port, e.g. `--port 8001`, and open `http://localhost:8001/` |

## Notes for recording a video/GIF
- Use the light or dark theme consistently; hide terminal secrets (`.env` is ignored by git).
- Clear old test documents first (`DELETE /api/v1/documents/{doc_id}` or the UI **Delete** button)
  so the stats bar starts at 0/0/0.
- Run the negative question last (or right after hours) to highlight `grounded=false`.
