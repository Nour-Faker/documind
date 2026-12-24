# Evaluation (RAG quality check)

This folder contains a small **gold evaluation set** to measure basic RAG behavior.

## What it checks

For each question in `gold_clinic.json`:
- **Grounding**: did the API return `grounded=true/false` as expected?
- **Retrieval signal**: did returned source chunks include the expected page?
- **Answer signal**: does the answer contain expected keywords/phrases?
- **Retrieval metrics** (`eval/metrics.py`): `recall@k`, `page_hit`, `reciprocal_rank` per case; `hit@5`, `mean_recall@5`, `MRR`, `grounded_accuracy_pct` per run.
- **Extended gold set**: `eval/gold_clinic_extended.json` adds paraphrases and negative cases.

This is a lightweight sanity evaluation (not a full benchmark).

For the exact metric formulas, diagnostic interpretation, and gold-case schema, see
[`docs/MODELS.md` §8](../docs/MODELS.md) and [`docs/DEEP_DIVE.md` §10](../docs/DEEP_DIVE.md).

## Files

- `gold_clinic.json` — base gold questions/expectations
- `gold_clinic_extended.json` — extended gold set (paraphrases + negative cases)
- `metrics.py` — retrieval-aware metrics helpers
- `sample-clinic-guide.pdf` — sample document used for the eval
- `run_eval.py` — runs eval against a running API
- `compare_chunking.py` — A/B compares `recursive` vs `headings` chunking on the same document
- `make_dashboard.py` — builds a Markdown dashboard from history
- `reports/latest-report.json` — latest run report
- `reports/history.json` — run history (appended per run)
- `reports/dashboard.md` — generated dashboard

## Run

1. Start the API (and Ollama/models if using Ollama provider):
   ```powershell
   .\venv\Scripts\python.exe -m uvicorn app.main:app --reload
   ```
2. In another terminal:
   ```powershell
   .\venv\Scripts\python.exe eval\run_eval.py
   ```

Optional:
```powershell
# Compare hybrid vs vector (recommended)
.\venv\Scripts\python.exe eval\run_eval.py --compare
.\venv\Scripts\python.exe eval\compare_chunking.py

# Use an already indexed document
.\venv\Scripts\python.exe eval\run_eval.py --doc-id <DOC_ID>

# Generate dashboard
.\venv\Scripts\python.exe eval\make_dashboard.py
```

## Notes

- This eval calls the real `/ask` endpoint (LLM generation included), so results depend on the selected model/provider.
- If your model is weak (e.g. tinyllama), keyword checks may fail even when retrieval is correct.
- Use compare mode to measure whether `hybrid` retrieval is better than `vector` for your cases.
