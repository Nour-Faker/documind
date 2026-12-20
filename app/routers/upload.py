import uuid

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models import DocumentInfo, DocumentListResponse, UploadResponse
from app.services.chunker import chunk_text
from app.services.pdf import extract_text
from app.services.retriever import delete_collection, list_documents, store_chunks

router = APIRouter()


@router.post("/upload", response_model=UploadResponse, status_code=201)
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    try:
        text, page_count, ocr_used = await extract_text(file)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    chunks = chunk_text(text)
    if not chunks:
        raise HTTPException(status_code=422, detail="No usable text chunks could be extracted from this PDF.")

    doc_id = str(uuid.uuid4())
    stored = store_chunks(doc_id, chunks, source_filename=file.filename)

    print(f"[upload] {file.filename}: pages={page_count} chars={len(text)} chunks={stored} ocr={ocr_used} doc_id={doc_id}")

    ocr_note = " OCR was used for scanned pages." if ocr_used else ""
    return UploadResponse(
        doc_id=doc_id,
        chunks_stored=stored,
        filename=file.filename,
        message=f"Indexed {file.filename} ({page_count} pages, {stored} chunks).{ocr_note}",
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
