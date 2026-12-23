from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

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

router = APIRouter()


def _decode_text_upload(content: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return content.decode(enc)
        except Exception:
            continue
    return content.decode("utf-8", errors="ignore")


@router.post("/upload", response_model=UploadResponse, status_code=201)
async def upload_pdf(file: UploadFile = File(...)):
    filename = (file.filename or "").strip()
    lower = filename.lower()
    if not (lower.endswith(".pdf") or lower.endswith(".txt") or lower.endswith(".md")):
        raise HTTPException(status_code=400, detail="Only PDF, TXT, and MD files are supported.")

    content = await file.read()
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

    try:
        if lower.endswith(".pdf"):
            text, page_count, ocr_used = extract_text_from_bytes(content, filename=filename)
        else:
            text = _decode_text_upload(content).strip()
            if not text:
                raise ValueError("The uploaded text file is empty.")
            page_count = 1
            ocr_used = False
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    chunks = chunk_text(text)
    if not chunks:
        raise HTTPException(status_code=422, detail="No usable text chunks could be extracted from this file.")

    doc_id = str(uuid4())
    file_type = lower.rsplit(".", 1)[-1]
    try:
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
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        delete_upload(doc_id)
        raise

    print(f"[upload] {filename}: pages={page_count} chars={len(text)} chunks={stored} ocr={ocr_used} doc_id={doc_id}")

    ocr_note = " OCR was used for scanned pages." if ocr_used else ""
    kind = "PDF" if lower.endswith(".pdf") else "text file"
    return UploadResponse(
        doc_id=doc_id,
        chunks_stored=stored,
        filename=filename,
        message=f"Indexed {kind} {filename} ({page_count} pages, {stored} chunks).{ocr_note}",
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
