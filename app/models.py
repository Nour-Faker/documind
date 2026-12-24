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
    session_id: Optional[str] = Field(
        None,
        description="Optional chat session ID for follow-up questions. Create one via POST /api/v1/sessions.",
    )


class SourceChunk(BaseModel):
    text: str
    chunk_index: int
    page_number: Optional[int] = None
    similarity: Optional[float] = None
    rerank_score: Optional[float] = None
    hybrid_score: Optional[float] = None
    source: Optional[str] = None
    rank: Optional[int] = Field(
        None,
        description="1-based position after reranking (why this chunk appears in this order).",
    )
    selection_reasons: List[str] = Field(
        default_factory=list,
        description="Plain-language reasons this chunk was selected from the document.",
    )
    score_summary: Optional[str] = Field(
        None,
        description="Human-readable summary of the retrieval/rerank signals.",
    )


class ChatMessageModel(BaseModel):
    role: str
    content: str
    created_at: str
    grounded: Optional[bool] = None


class ChatSessionModel(BaseModel):
    session_id: str
    doc_id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int = 0


class ChatSessionDetail(BaseModel):
    session_id: str
    doc_id: str
    title: str
    created_at: str
    updated_at: str
    messages: List[ChatMessageModel] = Field(default_factory=list)


class CreateSessionRequest(BaseModel):
    doc_id: str = Field(..., description="Document ID this chat session belongs to")
    title: Optional[str] = Field(None, description="Optional session title")


class RenameSessionRequest(BaseModel):
    title: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="New chat session title (1-120 characters).",
    )


class SessionListResponse(BaseModel):
    sessions: List[ChatSessionModel]


class StageTiming(BaseModel):
    stage: str = Field(..., description="Pipeline stage name (e.g. validate, retrieve, rerank, generate).")
    ms: float = Field(..., description="Elapsed wall-clock time for this stage in milliseconds.")


class AskTiming(BaseModel):
    stages: List[StageTiming] = Field(default_factory=list)
    first_token_ms: Optional[float] = Field(None, description="Time to first streamed token in milliseconds.")
    total_ms: float = Field(0.0, description="Total measured pipeline time in milliseconds.")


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
    session_id: Optional[str] = None
    chat_history: List[ChatMessageModel] = Field(default_factory=list)
    timing: Optional[AskTiming] = Field(
        None,
        description="Optional additive per-stage timing breakdown for observability.",
    )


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
    file_type: Optional[str] = None
    pages: Optional[int] = None
    ocr_used: Optional[bool] = None
    chunk_strategy: Optional[str] = None
    has_original_file: bool = False


class DocumentListResponse(BaseModel):
    documents: List[DocumentInfo]


class DocumentChunkPreview(BaseModel):
    chunk_index: int
    page_number: Optional[int] = None
    text_preview: str


class DocumentDetail(BaseModel):
    doc_id: str
    filename: str
    chunks_stored: int
    created_at: str
    file_type: Optional[str] = None
    pages: Optional[int] = None
    ocr_used: Optional[bool] = None
    chunk_strategy: Optional[str] = None
    has_original_file: bool = False
    original_file_url: Optional[str] = None
    chunk_previews: List[DocumentChunkPreview] = Field(default_factory=list)

