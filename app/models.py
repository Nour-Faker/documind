from typing import List, Optional

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    doc_id: str = Field(..., description="Document ID returned by /upload")
    question: str = Field(..., min_length=3, description="Natural-language question about the document")
    top_k: int = Field(5, ge=1, le=10, description="How many source chunks to return")
    language: Optional[str] = Field(
        None,
        description="Optional response language hint (e.g. 'en', 'fr'). Defaults to the question/document language.",
    )
    answer_style: str = Field(
        "clear",
        description="How to answer: 'clear' (default), 'simple' (plain language), or 'detailed'.",
        pattern="^(clear|simple|detailed)$",
    )
    retrieval_mode: str = Field(
        "hybrid",
        description="Retrieval strategy: 'hybrid' (BM25 + vector, default) or 'vector' (semantic only).",
        pattern="^(hybrid|vector)$",
    )


class SourceChunk(BaseModel):
    text: str
    chunk_index: int
    page_number: Optional[int] = None
    similarity: Optional[float] = None
    rerank_score: Optional[float] = None
    hybrid_score: Optional[float] = None
    source: Optional[str] = None


class AskResponse(BaseModel):
    answer: str
    sources: List[SourceChunk]
    doc_id: str
    question: str
    grounded: bool = Field(
        ...,
        description="False when the answer could not be supported by the retrieved document context.",
    )
    retrieval_mode: str = "hybrid"


class UploadResponse(BaseModel):
    doc_id: str
    chunks_stored: int
    filename: str
    message: str


class DocumentInfo(BaseModel):
    doc_id: str
    filename: str
    chunks_stored: int
    created_at: str


class DocumentListResponse(BaseModel):
    documents: List[DocumentInfo]
