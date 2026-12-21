from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models import DocumentInfo, DocumentListResponse, UploadResponse
from app.services.chunker import chunk_text
from app.services.pdf import extract_text
from app.services.retriever import delete_collection, list_documents, store_chunks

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

    try:
        if lower.endswith(".pdf"):
            text, page_count, ocr_used = await extract_text(file)
        else:
            content = await file.read()
            if not content:
                raise ValueError("The uploaded file is empty.")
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

    import uuid
    doc_id = str(uuid.uuid4())
    stored = store_chunks(doc_id, chunks, source_filename=filename)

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


@router.delete("/documents/{doc_id}")
def remove_document(doc_id: str):
    deleted = delete_collection(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"status": "deleted", "doc_id": doc_id}
