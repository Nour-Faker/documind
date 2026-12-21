from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Dict, List, Optional
from uuid import uuid4


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ChatMessage:
    role: str  # "user" | "assistant"
    content: str
    created_at: str = field(default_factory=_now)
    grounded: Optional[bool] = None


@dataclass
class ChatSession:
    session_id: str
    doc_id: str
    title: str
    created_at: str
    updated_at: str
    messages: List[ChatMessage] = field(default_factory=list)


class ChatStore:
    """Simple in-memory chat session store.

    Good enough for local/demo use. For multi-user or persistent deployments,
    replace with SQLite/Postgres.
    """

    def __init__(self):
        self._sessions: Dict[str, ChatSession] = {}
        self._lock = Lock()

    def create_session(self, doc_id: str, title: str = "New chat") -> ChatSession:
        now = _now()
        session = ChatSession(
            session_id=str(uuid4()),
            doc_id=doc_id,
            title=title.strip() or "New chat",
            created_at=now,
            updated_at=now,
            messages=[],
        )
        with self._lock:
            self._sessions[session.session_id] = session
        return session

    def get_session(self, session_id: str) -> Optional[ChatSession]:
        with self._lock:
            session = self._sessions.get(session_id)
            if not session:
                return None
            # return a shallow copy with copied message list to avoid accidental mutation
            return ChatSession(
                session_id=session.session_id,
                doc_id=session.doc_id,
                title=session.title,
                created_at=session.created_at,
                updated_at=session.updated_at,
                messages=list(session.messages),
            )

    def list_sessions(self, doc_id: Optional[str] = None) -> List[ChatSession]:
        with self._lock:
            sessions = list(self._sessions.values())
        if doc_id:
            sessions = [s for s in sessions if s.doc_id == doc_id]
        sessions.sort(key=lambda s: s.updated_at, reverse=True)
        return [
            ChatSession(
                session_id=s.session_id,
                doc_id=s.doc_id,
                title=s.title,
                created_at=s.created_at,
                updated_at=s.updated_at,
                messages=list(s.messages),
            )
            for s in sessions
        ]

    def delete_session(self, session_id: str) -> bool:
        with self._lock:
            if session_id not in self._sessions:
                return False
            del self._sessions[session_id]
            return True

    def append_message(self, session_id: str, role: str, content: str, grounded: Optional[bool] = None, max_messages: int = 40) -> Optional[ChatSession]:
        with self._lock:
            session = self._sessions.get(session_id)
            if not session:
                return None
            session.messages.append(ChatMessage(role=role, content=content, grounded=grounded))
            if len(session.messages) > max_messages:
                session.messages = session.messages[-max_messages:]
            session.updated_at = _now()
            # Auto-title from first user message.
            if session.title == "New chat":
                for m in session.messages:
                    if m.role == "user" and m.content.strip():
                        session.title = (m.content.strip()[:60] + ("..." if len(m.content.strip()) > 60 else ""))
                        break
            return ChatSession(
                session_id=session.session_id,
                doc_id=session.doc_id,
                title=session.title,
                created_at=session.created_at,
                updated_at=session.updated_at,
                messages=list(session.messages),
            )

    def get_recent_messages(self, session_id: str, limit: int = 6) -> List[ChatMessage]:
        session = self.get_session(session_id)
        if not session:
            return []
        return session.messages[-limit:]


chat_store = ChatStore()
