# Contributing to DocuMind

Thanks for your interest in DocuMind! This project is intentionally built as a
traceable, local-first RAG learning/portfolio project.

## Development workflow (milestone steps)

1. Create a branch from `main` named `step/<number>-<short-name>`, e.g.
   `step/36-chunking-experiments`.
2. Make a focused change with tests where applicable.
3. Verify locally:
   ```bash
   .\venv\Scripts\python.exe -m pytest -q
   ```
   If you change `app/static/index.html`, also check the script block syntax:
   ```bash
   python -c "import re,pathlib; p=pathlib.Path('app/static/index.html'); pathlib.Path('ui_check.js').write_text(re.search(r'<script>(.*?)</script>',p.read_text(encoding='utf-8'),re.S).group(1),encoding='utf-8')"
   node --check ui_check.js
   ```
4. Update `docs/TRACEABILITY.md` with the step's problem, concepts, key additions,
   branch, commit hash, and status; update `docs/NEXT_STEPS.md` if priorities changed.
5. Push the step branch, then merge into `main` with `--no-ff` so the milestone history
   stays readable.

## API compatibility rules

- Keep `POST /api/v1/ask` and `POST /api/v1/ask/stream` response contracts
  (`answer`, `grounded`, `sources`, `chat_history`, and final SSE `done` event) stable.
- Add optional query/body parameters rather than changing existing field meanings.
- UI-only features should not alter retrieval, reranking, or grounding behavior.

## Style

- Python: follow PEP 8, use type hints on new service functions, keep RAG logic explicit.
- Front-end: vanilla HTML/CSS/JS in `app/static/index.html`; reuse CSS custom properties
  (design tokens) and preserve existing DOM IDs/handlers.
- Docs: keep `README.md` and the documentation suite in sync with behavior changes:
  `docs/DEEP_DIVE.md` (every concept, model, and line of logic), `docs/MODELS.md`
  (math and worked examples), `docs/API_REFERENCE.md` (HTTP/SSE contract),
  `docs/GLOSSARY.md` (plain-English terms), `docs/ARCHITECTURE.md`,
  `docs/PROJECT_GUIDE.md`, `docs/LEARNING.md`, `docs/DEMO.md`, `docs/TRACEABILITY.md`,
  `CHANGELOG.md`, and `eval/README.md`.

## Security & privacy

- Never commit `.env`, API keys, chat DBs (`chat_history.db`), uploaded files (`uploads/`),
  Chroma data (`chroma_db/`), or job DBs (`upload_jobs.db`).
- Do not upload sensitive personal documents to shared deployments; there is no auth or
  per-user isolation yet.
