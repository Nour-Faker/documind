from __future__ import annotations

import os
import sqlite3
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
    """SQLite-backed chat session store.

    Persists sessions/messages across API restarts. Uses a small local SQLite DB.
    """

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.getenv("CHAT_DB_PATH", "./chat_history.db")
        self._lock = Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self) -> None:
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS chat_sessions (
                        session_id TEXT PRIMARY KEY,
                        doc_id TEXT NOT NULL,
                        title TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS chat_messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        role TEXT NOT NULL,
                        content TEXT NOT NULL,
                        grounded INTEGER NULL,
                        created_at TEXT NOT NULL,
                        FOREIGN KEY(session_id) REFERENCES chat_sessions(session_id) ON DELETE CASCADE
                    );
                    CREATE INDEX IF NOT EXISTS idx_chat_sessions_doc_id ON chat_sessions(doc_id);
                    CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id ON chat_messages(session_id, id);
                    """
                )
                conn.commit()
            finally:
                conn.close()

    def _row_to_session(self, row: sqlite3.Row, messages: List[ChatMessage]) -> ChatSession:
        return ChatSession(
            session_id=row["session_id"],
            doc_id=row["doc_id"],
            title=row["title"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            messages=messages,
        )

    def create_session(self, doc_id: str, title: str = "New chat") -> ChatSession:
        now = _now()
        session = ChatSession(
            session_id=str(uuid4()),
            doc_id=doc_id,
            title=(title or "New chat").strip() or "New chat",
            created_at=now,
            updated_at=now,
            messages=[],
        )
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO chat_sessions (session_id, doc_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (session.session_id, session.doc_id, session.title, session.created_at, session.updated_at),
                )
                conn.commit()
            finally:
                conn.close()
        return session

    def get_session(self, session_id: str) -> Optional[ChatSession]:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT session_id, doc_id, title, created_at, updated_at FROM chat_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if not row:
                    return None
                msg_rows = conn.execute(
                    "SELECT role, content, grounded, created_at FROM chat_messages WHERE session_id = ? ORDER BY id ASC",
                    (session_id,),
                ).fetchall()
                messages = [
                    ChatMessage(
                        role=r["role"],
                        content=r["content"],
                        created_at=r["created_at"],
                        grounded=None if r["grounded"] is None else bool(r["grounded"]),
                    )
                    for r in msg_rows
                ]
                return self._row_to_session(row, messages)
            finally:
                conn.close()

    def list_sessions(self, doc_id: Optional[str] = None) -> List[ChatSession]:
        with self._lock:
            conn = self._connect()
            try:
                if doc_id:
                    rows = conn.execute(
                        """
                        SELECT s.session_id, s.doc_id, s.title, s.created_at, s.updated_at,
                               (SELECT COUNT(*) FROM chat_messages m WHERE m.session_id = s.session_id) AS msg_count
                        FROM chat_sessions s
                        WHERE s.doc_id = ?
                        ORDER BY s.updated_at DESC
                        """,
                        (doc_id,),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT s.session_id, s.doc_id, s.title, s.created_at, s.updated_at,
                               (SELECT COUNT(*) FROM chat_messages m WHERE m.session_id = s.session_id) AS msg_count
                        FROM chat_sessions s
                        ORDER BY s.updated_at DESC
                        """
                    ).fetchall()
                sessions: List[ChatSession] = []
                for row in rows:
                    # include lightweight placeholder messages so message_count works via len(messages)
                    msg_count = int(row["msg_count"] or 0)
                    sessions.append(
                        ChatSession(
                            session_id=row["session_id"],
                            doc_id=row["doc_id"],
                            title=row["title"],
                            created_at=row["created_at"],
                            updated_at=row["updated_at"],
                            messages=[ChatMessage(role="_", content="")] * msg_count,
                        )
                    )
                return sessions
            finally:
                conn.close()

    def delete_session(self, session_id: str) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM chat_sessions WHERE session_id = ?", (session_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    def rename_session(self, session_id: str, title: str) -> Optional[ChatSession]:
        clean_title = (title or "").strip()
        if not clean_title:
            return None
        clean_title = clean_title[:120]
        now = _now()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "UPDATE chat_sessions SET title = ?, updated_at = ? WHERE session_id = ?",
                    (clean_title, now, session_id),
                )
                conn.commit()
                if cur.rowcount == 0:
                    return None
            finally:
                conn.close()
        return self.get_session(session_id)

    def clear_messages(self, session_id: str) -> Optional[ChatSession]:
        """Delete messages but keep the session and its title."""
        now = _now()
        with self._lock:
            conn = self._connect()
            try:
                exists = conn.execute(
                    "SELECT 1 FROM chat_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if not exists:
                    return None
                conn.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
                conn.execute(
                    "UPDATE chat_sessions SET updated_at = ? WHERE session_id = ?",
                    (now, session_id),
                )
                conn.commit()
            finally:
                conn.close()
        return self.get_session(session_id)

    def append_message(self, session_id: str, role: str, content: str, grounded: Optional[bool] = None, max_messages: int = 40) -> Optional[ChatSession]:
        now = _now()
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT session_id, doc_id, title, created_at, updated_at FROM chat_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if not row:
                    return None
                grounded_db = None if grounded is None else (1 if grounded else 0)
                conn.execute(
                    "INSERT INTO chat_messages (session_id, role, content, grounded, created_at) VALUES (?, ?, ?, ?, ?)",
                    (session_id, role, content, grounded_db, now),
                )

                # Trim old messages beyond max_messages.
                old_ids = conn.execute(
                    "SELECT id FROM chat_messages WHERE session_id = ? ORDER BY id DESC LIMIT -1 OFFSET ?",
                    (session_id, max_messages),
                ).fetchall()
                if old_ids:
                    conn.executemany("DELETE FROM chat_messages WHERE id = ?", [(r["id"],) for r in old_ids])

                title = row["title"]
                if title == "New chat" and role == "user" and content.strip():
                    title = content.strip()[:60] + ("..." if len(content.strip()) > 60 else "")
                conn.execute(
                    "UPDATE chat_sessions SET updated_at = ?, title = ? WHERE session_id = ?",
                    (now, title, session_id),
                )
                conn.commit()
            finally:
                conn.close()
        return self.get_session(session_id)

    def get_recent_messages(self, session_id: str, limit: int = 6) -> List[ChatMessage]:
        session = self.get_session(session_id)
        if not session:
            return []
        return session.messages[-limit:]


chat_store = ChatStore()
