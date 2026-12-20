import os
import sqlite3
from datetime import datetime, timezone
from typing import Dict, List

import chromadb

from app.services.embedder import embed_query, embed_texts

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
COLLECTION_PREFIX = "doc_"

chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)


def _collection_name(doc_id: str) -> str:
    # Chroma collection names must be 3-63 chars, start/end alphanum, and contain only [a-zA-Z0-9_-].
    safe = "".join(c for c in doc_id if c.isalnum() or c in ("-", "_"))
    name = f"{COLLECTION_PREFIX}{safe}"
    return name[:63]


def get_or_create_collection(doc_id: str):
    return chroma_client.get_or_create_collection(
        name=_collection_name(doc_id),
        metadata={"hnsw:space": "cosine"},
    )


def get_collection(doc_id: str):
    """Return an existing collection. Supports both new (doc_<id>) and legacy (<id>) names."""
    # New naming
    try:
        return chroma_client.get_collection(name=_collection_name(doc_id))
    except Exception:
        pass
    # Legacy naming (raw uuid as collection name)
    legacy = "".join(c for c in doc_id if c.isalnum() or c in ("-", "_"))[:63]
    return chroma_client.get_collection(name=legacy)


def store_chunks(doc_id: str, chunks: List[Dict], source_filename: str = "") -> int:
    if not chunks:
        return 0

    collection = get_or_create_collection(doc_id)
    texts = [c["text"] for c in chunks]
    embeddings = embed_texts(texts)
    now = datetime.now(timezone.utc).isoformat()

    metadatas = []
    ids = []
    for c in chunks:
        idx = c["chunk_index"]
        meta = {
            "doc_id": doc_id,
            "source": source_filename,
            "chunk_index": idx,
            "created_at": now,
        }
        if c.get("page_number") is not None:
            meta["page_number"] = int(c["page_number"])
        metadatas.append(meta)
        ids.append(f"{doc_id}_{idx}")

    collection.add(
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
        ids=ids,
    )
    print(f"[store] doc_id={doc_id} chunks={len(chunks)}")
    return len(chunks)


def retrieve_chunks(
    doc_id: str,
    question: str,
    top_k: int = 10,
    score_threshold: float = 0.2,
) -> List[Dict]:
    try:
        collection = get_collection(doc_id)
    except Exception:
        return []

    query_embedding = embed_query(question)
    # Don't request more than exist (Chroma errors on n_results > count in some cases).
    count = collection.count()
    if count == 0:
        return []
    n_results = min(max(top_k, 1), count)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        include=["documents", "metadatas", "distances"],
    )

    docs = (results.get("documents") or [[]])[0]
    metas = (results.get("metadatas") or [[]])[0]
    dists = (results.get("distances") or [[]])[0]

    out: List[Dict] = []
    for text, meta, distance in zip(docs, metas, dists):
        # For cosine distance, similarity = 1 - distance (clamped for safety).
        similarity = max(0.0, min(1.0, 1.0 - float(distance)))
        if similarity >= score_threshold:
            out.append(
                {
                    "text": text,
                    "metadata": meta or {},
                    "similarity": round(similarity, 4),
                }
            )

    out.sort(key=lambda x: x["similarity"], reverse=True)
    print(f"[retrieve] doc_id={doc_id} returned={len(out)}/{n_results} threshold={score_threshold}")
    return out


def _doc_id_from_collection_name(name: str) -> str:
    if name.startswith(COLLECTION_PREFIX):
        return name[len(COLLECTION_PREFIX):]
    return name


def _list_collection_names() -> List[str]:
    """List collection names, with a SQLite fallback for legacy/broken config entries."""
    try:
        cols = chroma_client.list_collections()
        names: List[str] = []
        for c in cols:
            names.append(c.name if hasattr(c, "name") else str(c))
        return names
    except Exception as e:
        print(f"[list_documents] list_collections failed ({e}); falling back to sqlite")
    # Fallback: read names directly from Chroma's sqlite DB.
    db = os.path.join(CHROMA_PATH, "chroma.sqlite3")
    if not os.path.exists(db):
        return []
    try:
        con = sqlite3.connect(db)
        cur = con.cursor()
        cur.execute("SELECT name FROM collections")
        names = [r[0] for r in cur.fetchall() if r and r[0]]
        con.close()
        return names
    except Exception as e:
        print(f"[list_documents] sqlite fallback failed: {e}")
        return []


def list_documents() -> List[Dict]:
    docs: Dict[str, Dict] = {}
    for name in _list_collection_names():
        try:
            collection = chroma_client.get_collection(name=name)
            count = collection.count()
            meta = collection.get(limit=1, include=["metadatas"])
            metadatas = (meta.get("metadatas") or [])
            m = metadatas[0] if metadatas else {}
            m = m or {}
            doc_id = m.get("doc_id") or _doc_id_from_collection_name(name)
            docs[doc_id] = {
                "doc_id": doc_id,
                "filename": m.get("source") or "unknown",
                "chunks_stored": count,
                "created_at": m.get("created_at", ""),
            }
        except Exception as e:
            # Don't let one broken/legacy collection break the whole list.
            print(f"[list_documents] skipping collection {name!r}: {e}")
            continue

    # newest first when timestamps are present
    return sorted(docs.values(), key=lambda d: d.get("created_at", ""), reverse=True)


def delete_collection(doc_id: str) -> bool:
    # Try new name then legacy name.
    for name in (_collection_name(doc_id), "".join(c for c in doc_id if c.isalnum() or c in ("-", "_"))[:63]):
        try:
            chroma_client.get_collection(name=name)
            chroma_client.delete_collection(name=name)
            print(f"[delete] doc_id={doc_id} collection={name}")
            return True
        except Exception:
            continue
    return False
