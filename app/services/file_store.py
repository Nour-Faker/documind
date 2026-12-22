from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

UPLOADS_DIR = Path(os.getenv("UPLOADS_DIR", "./uploads"))
MAX_UPLOAD_MB = float(os.getenv("MAX_UPLOAD_MB", "25"))
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}


def uploads_dir() -> Path:
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    return UPLOADS_DIR


def max_upload_bytes() -> int:
    return int(MAX_UPLOAD_MB * 1024 * 1024)


def safe_extension(filename: str) -> str:
    ext = Path((filename or "").strip().lower()).suffix
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Only PDF, TXT, and MD files are supported.")
    return ext


def stored_file_path(doc_id: str, filename: str) -> Path:
    # doc_id is UUID from our code; sanitize defensively.
    safe_doc_id = "".join(c for c in doc_id if c.isalnum() or c in ("-", "_"))
    ext = safe_extension(filename)
    return uploads_dir() / f"{safe_doc_id}{ext}"


def save_upload(doc_id: str, filename: str, content: bytes) -> Path:
    if not content:
        raise ValueError("The uploaded file is empty.")
    limit = max_upload_bytes()
    if len(content) > limit:
        size_mb = len(content) / (1024 * 1024)
        limit_mb = limit / (1024 * 1024)
        raise ValueError(
            f"File is too large ({size_mb:.2f} MB). Maximum allowed size is {limit_mb:.2f} MB."
        )
    path = stored_file_path(doc_id, filename)
    path.write_bytes(content)
    return path


def find_upload(doc_id: str) -> Optional[Path]:
    safe_doc_id = "".join(c for c in doc_id if c.isalnum() or c in ("-", "_"))
    base = uploads_dir()
    for ext in sorted(ALLOWED_EXTENSIONS):
        candidate = base / f"{safe_doc_id}{ext}"
        if candidate.exists() and candidate.is_file():
            return candidate
    return None


def delete_upload(doc_id: str) -> bool:
    path = find_upload(doc_id)
    if not path:
        return False
    path.unlink(missing_ok=True)
    return True


def content_type_for(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".pdf":
        return "application/pdf"
    if ext == ".md":
        return "text/markdown; charset=utf-8"
    return "text/plain; charset=utf-8"
