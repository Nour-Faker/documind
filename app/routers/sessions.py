from fastapi import APIRouter, HTTPException, Query

from app.models import (
    ChatSessionDetail,
    ChatSessionModel,
    CreateSessionRequest,
    SessionListResponse,
)
from app.services.chat_store import chat_store
from app.services.retriever import get_collection

router = APIRouter()


def _session_to_model(session) -> ChatSessionModel:
    return ChatSessionModel(
        session_id=session.session_id,
        doc_id=session.doc_id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=len(session.messages),
    )


@router.post("/sessions", response_model=ChatSessionModel, status_code=201)
def create_session(request: CreateSessionRequest):
    # Ensure doc exists.
    try:
        collection = get_collection(request.doc_id)
        if collection.count() == 0:
            raise HTTPException(status_code=404, detail="Document not found or has no indexed chunks.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="Document not found. Upload a document first.")

    session = chat_store.create_session(doc_id=request.doc_id, title=request.title or "New chat")
    return _session_to_model(session)


@router.get("/sessions", response_model=SessionListResponse)
def list_sessions(doc_id: str | None = Query(default=None)):
    sessions = chat_store.list_sessions(doc_id=doc_id)
    return SessionListResponse(sessions=[_session_to_model(s) for s in sessions])


@router.get("/sessions/{session_id}", response_model=ChatSessionDetail)
def get_session(session_id: str):
    session = chat_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return ChatSessionDetail(
        session_id=session.session_id,
        doc_id=session.doc_id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[
            {
                "role": m.role,
                "content": m.content,
                "created_at": m.created_at,
                "grounded": m.grounded,
            }
            for m in session.messages
        ],
    )


@router.delete("/sessions/{session_id}")
def delete_session(session_id: str):
    deleted = chat_store.delete_session(session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"status": "deleted", "session_id": session_id}
