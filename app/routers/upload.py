import asyncio
import json
import traceback
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

from app.models import DocumentDetail, DocumentInfo, DocumentListResponse, UploadResponse
from app.services.chunker import chunk_text
from app.services.file_store import (
    content_type_for,
    delete_upload,
    find_upload,
    max_upload_bytes,
    save_upload,
)
from app.services.pdf import extract_text_from_bytes
from app.services.retriever import delete_collection, get_document_detail, list_documents, store_chunks
from app.services.upload_progress import get_progress, list_progress, set_progress

router = APIRouter()

_upload_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="documind-upload")


class _UploadError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _decode_text_upload(content: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return content.decode(enc)
        except Exception:
            continue
    return content.decode("utf-8", errors="ignore")


def _progress(upload_id: str | None, stage: str, message: str, status: str = "running", **extra):
    if upload_id:
        set_progress(upload_id, stage=stage, message=message, status=status, **extra)


def _process_upload(
    filename: str,
    content: bytes,
    upload_id: str | None = None,
    chunk_strategy: str = "recursive",
) -> UploadResponse:
    """Shared ingestion pipeline for synchronous and background uploads."""
    lower = filename.lower()
    try:
        _progress(upload_id, "received", f"Received {filename}. Reading file...")
        if lower.endswith(".pdf"):
            _progress(upload_id, "extracting", "Extracting text (OCR may run for scanned PDFs)...")
            text, page_count, ocr_used = extract_text_from_bytes(content, filename=filename)
        else:
            text = _decode_text_upload(content).strip()
            if not text:
                raise ValueError("The uploaded text file is empty.")
            page_count = 1
            ocr_used = False

        _progress(upload_id, "chunking", f"Chunking ({chunk_strategy}) and embedding document...")
        chunks = chunk_text(text, strategy=chunk_strategy)
        if not chunks:
            raise _UploadError(422, "No usable text chunks could be extracted from this file.")

        doc_id = str(uuid4())
        file_type = lower.rsplit(".", 1)[-1]
        _progress(upload_id, "storing", "Saving original file and indexing chunks...")
        try:
            save_upload(doc_id, filename, content)
            stored = store_chunks(
                doc_id,
                chunks,
                source_filename=filename,
                file_type=file_type,
                pages=page_count,
                ocr_used=ocr_used,
                chunk_strategy=chunk_strategy,
            )
        except ValueError as e:
            delete_upload(doc_id)
            raise _UploadError(400, str(e)) from e
        except Exception:
            delete_upload(doc_id)
            raise
    except _UploadError as e:
        _progress(upload_id, "error", e.detail, status="error")
        raise
    except ValueError as e:
        _progress(upload_id, "error", str(e), status="error")
        raise _UploadError(422, str(e)) from e
    except Exception as e:
        detail = str(e) or "Upload failed."
        _progress(upload_id, "error", detail, status="error")
        raise

    print(f"[upload] {filename}: pages={page_count} chars={len(text)} chunks={stored} ocr={ocr_used} doc_id={doc_id}")

    ocr_note = " OCR was used for scanned pages." if ocr_used else ""
    kind = "PDF" if lower.endswith(".pdf") else "text file"
    message = f"Indexed {kind} {filename} ({page_count} pages, {stored} chunks).{ocr_note}"
    _progress(upload_id, "done", message, status="done", doc_id=doc_id, chunks_stored=stored)
    return UploadResponse(
        doc_id=doc_id,
        chunks_stored=stored,
        filename=filename,
        message=message,
    )


def _run_background_upload(job_id: str, filename: str, content: bytes, chunk_strategy: str = "recursive") -> None:
    try:
        _process_upload(filename, content, job_id, chunk_strategy=chunk_strategy)
    except _UploadError as e:
        _progress(job_id, "error", e.detail, status="error")
    except Exception as e:
        traceback.print_exc()
        _progress(job_id, "error", str(e) or "Upload failed.", status="error")


def _validate_upload_request(file: UploadFile, content: bytes) -> str:
    filename = (file.filename or "").strip()
    lower = filename.lower()
    if not (lower.endswith(".pdf") or lower.endswith(".txt") or lower.endswith(".md")):
        raise HTTPException(status_code=400, detail="Only PDF, TXT, and MD files are supported.")
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")
    size_limit = max_upload_bytes()
    if len(content) > size_limit:
        mb = len(content) / (1024 * 1024)
        limit_mb = size_limit / (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"File is too large ({mb:.2f} MB). Maximum allowed size is {limit_mb:.2f} MB.",
        )
    return filename


@router.post(
    "/upload",
    status_code=201,
    responses={
        201: {"model": UploadResponse},
        202: {"description": "Upload accepted for background ingestion; follow progress via stream_url."},
    },
)
async def upload_pdf(
    file: UploadFile = File(...),
    upload_id: str | None = None,
    background: bool = False,
    chunk_strategy: str = "recursive",
):
    if chunk_strategy not in ("recursive", "headings"):
        raise HTTPException(status_code=400, detail="chunk_strategy must be 'recursive' or 'headings'.")
    job_id = (upload_id or "").strip() or str(uuid4())
    content = await file.read()
    try:
        filename = _validate_upload_request(file, content)
    except HTTPException as e:
        if upload_id:
            _progress(upload_id, "error", str(e.detail), status="error")
        raise

    if background:
        _progress(
            job_id,
            "queued",
            f"Queued {filename} for indexing...",
            status="running",
            filename=filename,
            background=True,
        )
        _upload_executor.submit(_run_background_upload, job_id, filename, content, chunk_strategy)
        return JSONResponse(
            status_code=202,
            content={
                "job_id": job_id,
                "status": "running",
                "message": f"Queued {filename} for background indexing.",
                "progress_url": f"/api/v1/upload/progress/{job_id}",
                "stream_url": f"/api/v1/upload/progress/{job_id}/stream",
            },
        )

    return _process_upload(filename, content, upload_id or None, chunk_strategy=chunk_strategy)


def _sse(payload: dict, revision: int) -> str:
    return f"id: {revision}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.get("/upload/jobs")
def get_upload_jobs(limit: int = 25):
    return {"jobs": list_progress(limit)}


@router.get("/upload/progress/{upload_id}")
def get_upload_progress(upload_id: str):
    payload = get_progress(upload_id)
    if not payload:
        raise HTTPException(status_code=404, detail="Upload progress not found.")
    return payload


@router.get("/upload/progress/{upload_id}/stream")
async def stream_upload_progress(upload_id: str, request: Request):
    last_event_id = request.headers.get("last-event-id")
    try:
        last_seen = int(last_event_id) if last_event_id else 0
    except ValueError:
        last_seen = 0

    async def gen():
        last_rev = last_seen
        missing_checks = 0
        # Give the client a short window to start the POST if it connected first.
        while True:
            payload = get_progress(upload_id)
            if payload is None:
                missing_checks += 1
                await asyncio.sleep(0.25)
                if missing_checks >= 40:
                    return
                continue
            missing_checks = 0
            rev = int(payload.get("revision", 0))
            if rev > last_rev:
                last_rev = rev
                yield _sse(payload, rev)
            if payload.get("status") in {"done", "error"}:
                return
            await asyncio.sleep(0.25)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/documents", response_model=DocumentListResponse)
def get_documents():
    return DocumentListResponse(documents=[DocumentInfo(**d) for d in list_documents()])


@router.get("/documents/{doc_id}/file")
def get_document_file(doc_id: str):
    path = find_upload(doc_id)
    if not path:
        raise HTTPException(status_code=404, detail="Original file not found for this document.")
    return FileResponse(
        path=path,
        media_type=content_type_for(path),
        filename=path.name,
        content_disposition_type="inline",
    )


@router.get("/documents/{doc_id}/details", response_model=DocumentDetail)
def get_document_details(doc_id: str):
    detail = get_document_detail(doc_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DocumentDetail(**detail)


@router.delete("/documents/{doc_id}")
def remove_document(doc_id: str):
    deleted = delete_collection(doc_id)
    file_deleted = delete_upload(doc_id)
    if not deleted and not file_deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"status": "deleted", "doc_id": doc_id}
