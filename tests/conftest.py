import os
import sys

# Ensure project root is on sys.path for `import app...` in tests.
ROOT = os.path.dirname(os.path.dirname(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pytest

from app.services import job_store


@pytest.fixture(autouse=True)
def isolated_job_store(tmp_path, monkeypatch):
    """Keep upload job records in a temp SQLite file during tests."""
    monkeypatch.setattr(job_store, "DB_PATH", str(tmp_path / "upload_jobs.db"))
    job_store.init_db()
