# Evaluation (RAG quality check)

This folder contains a small **gold evaluation set** to measure basic RAG behavior.

## What it checks

For each question in `gold_clinic.json`:
- **Grounding**: did the API return `grounded=true/false` as expected?
- **Retrieval signal**: did returned source chunks include the expected page?
- **Answer signal**: does the answer contain expected keywords/phrases?

This is a lightweight sanity evaluation (not a full benchmark).

## Files

- `gold_clinic.json` — gold questions/expectations
- `sample-clinic-guide.pdf` — sample document used for the eval
- `run_eval.py` — runs eval against a running API
- `reports/latest-report.json` — output report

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
# Use an already indexed document
.\venv\Scripts\python.exe eval\run_eval.py --doc-id <DOC_ID>

# Custom API URL / output
.\venv\Scripts\python.exe eval\run_eval.py --base-url http://localhost:8000 --out eval/reports/latest-report.json
```

## Notes

- This eval calls the real `/ask` endpoint (LLM generation included), so results depend on the selected model/provider.
- If your model is weak (e.g. tinyllama), keyword checks may fail even when retrieval is correct.
- Use this to compare changes (before/after hybrid retrieval, prompt changes, model changes).
