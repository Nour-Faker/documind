import asyncio
import json
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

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
from app.services.upload_progress import get_progress, set_progress

router = APIRouter()


def _decode_text_upload(content: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return content.decode(enc)
        except Exception:
            continue
    return content.decode("utf-8", errors="ignore")


@router.post("/upload", response_model=UploadResponse, status_code=201)
async def upload_pdf(file: UploadFile = File(...), upload_id: str | None = None):
    filename = (file.filename or "").strip()
    lower = filename.lower()
    if not (lower.endswith(".pdf") or lower.endswith(".txt") or lower.endswith(".md")):
        if upload_id:
            set_progress(upload_id, stage="error", message="Unsupported file type.", status="error")
        raise HTTPException(status_code=400, detail="Only PDF, TXT, and MD files are supported.")

    if upload_id:
        set_progress(upload_id, stage="received", message=f"Received {filename}. Reading file...", status="running", filename=filename)

    content = await file.read()
    if not content:
        if upload_id:
            set_progress(upload_id, stage="error", message="The uploaded file is empty.", status="error")
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")
    size_limit = max_upload_bytes()
    if len(content) > size_limit:
        mb = len(content) / (1024 * 1024)
        limit_mb = size_limit / (1024 * 1024)
        detail = f"File is too large ({mb:.2f} MB). Maximum allowed size is {limit_mb:.2f} MB."
        if upload_id:
            set_progress(upload_id, stage="error", message=detail, status="error")
        raise HTTPException(status_code=413, detail=detail)

    try:
        if upload_id:
            set_progress(upload_id, stage="extracting", message="Extracting text (OCR may run for scanned PDFs)...", status="running")
        if lower.endswith(".pdf"):
            text, page_count, ocr_used = extract_text_from_bytes(content, filename=filename)
        else:
            text = _decode_text_upload(content).strip()
            if not text:
                raise ValueError("The uploaded text file is empty.")
            page_count = 1
            ocr_used = False
    except ValueError as e:
        if upload_id:
            set_progress(upload_id, stage="error", message=str(e), status="error")
        raise HTTPException(status_code=422, detail=str(e))

    if upload_id:
        set_progress(upload_id, stage="chunking", message="Chunking and embedding document...", status="running")
    chunks = chunk_text(text)
    if not chunks:
        detail = "No usable text chunks could be extracted from this file."
        if upload_id:
            set_progress(upload_id, stage="error", message=detail, status="error")
        raise HTTPException(status_code=422, detail=detail)

    doc_id = str(uuid4())
    file_type = lower.rsplit(".", 1)[-1]
    try:
        if upload_id:
            set_progress(upload_id, stage="storing", message="Saving original file and indexing chunks...", status="running")
        save_upload(doc_id, filename, content)
        stored = store_chunks(
            doc_id,
            chunks,
            source_filename=filename,
            file_type=file_type,
            pages=page_count,
            ocr_used=ocr_used,
        )
    except ValueError as e:
        delete_upload(doc_id)
        if upload_id:
            set_progress(upload_id, stage="error", message=str(e), status="error")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        delete_upload(doc_id)
        if upload_id:
            set_progress(upload_id, stage="error", message=str(e) or "Upload failed.", status="error")
        raise

    print(f"[upload] {filename}: pages={page_count} chars={len(text)} chunks={stored} ocr={ocr_used} doc_id={doc_id}")

    ocr_note = " OCR was used for scanned pages." if ocr_used else ""
    kind = "PDF" if lower.endswith(".pdf") else "text file"
    message = f"Indexed {kind} {filename} ({page_count} pages, {stored} chunks).{ocr_note}"
    if upload_id:
        set_progress(upload_id, stage="done", message=message, status="done", doc_id=doc_id, chunks_stored=stored)
    return UploadResponse(
        doc_id=doc_id,
        chunks_stored=stored,
        filename=filename,
        message=message,
    )


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.get("/upload/progress/{upload_id}")
def get_upload_progress(upload_id: str):
    payload = get_progress(upload_id)
    if not payload:
        raise HTTPException(status_code=404, detail="Upload progress not found.")
    return payload


@router.get("/upload/progress/{upload_id}/stream")
async def stream_upload_progress(upload_id: str):
    async def gen():
        last = None
        # wait briefly for job to appear (client may connect before POST starts)
        for _ in range(40):
            payload = get_progress(upload_id)
            if payload is not None:
                last = json.dumps(payload, sort_keys=True)
                yield _sse(payload)
                if payload.get("status") in {"done", "error"}:
                    return
                break
            await asyncio.sleep(0.25)
        # if never appeared, keep checking for a short window then end
        missing_checks = 0
        while True:
            await asyncio.sleep(0.5)
            payload = get_progress(upload_id)
            if payload is None:
                missing_checks += 1
                if last is not None or missing_checks >= 20:
                    return
                continue
            missing_checks = 0
            cur = json.dumps(payload, sort_keys=True)
            if cur != last:
                last = cur
                yield _sse(payload)
            if payload.get("status") in {"done", "error"}:
                return

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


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
