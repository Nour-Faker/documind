import math
import os
import sqlite3
from datetime import datetime, timezone
from typing import Dict, List, Optional

from app.services.embedder import embed_query, embed_texts

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
COLLECTION_PREFIX = "doc_"

_chroma_client = None


def _get_chroma_client():
    global _chroma_client
    if _chroma_client is None:
        import chromadb  # lazy import for lightweight test/CI environments

        _chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
    return _chroma_client


def _collection_name(doc_id: str) -> str:
    # Chroma collection names must be 3-63 chars, start/end alphanum, and contain only [a-zA-Z0-9_-].
    safe = "".join(c for c in doc_id if c.isalnum() or c in ("-", "_"))
    name = f"{COLLECTION_PREFIX}{safe}"
    return name[:63]


def get_or_create_collection(doc_id: str):
    return _get_chroma_client().get_or_create_collection(
        name=_collection_name(doc_id),
        metadata={"hnsw:space": "cosine"},
    )


def get_collection(doc_id: str):
    """Return an existing collection. Supports both new (doc_<id>) and legacy (<id>) names."""
    # New naming
    try:
        return _get_chroma_client().get_collection(name=_collection_name(doc_id))
    except Exception:
        pass
    # Legacy naming (raw uuid as collection name)
    legacy = "".join(c for c in doc_id if c.isalnum() or c in ("-", "_"))[:63]
    return _get_chroma_client().get_collection(name=legacy)


def store_chunks(
    doc_id: str,
    chunks: List[Dict],
    source_filename: str = "",
    *,
    file_type: str = "",
    pages: int | None = None,
    ocr_used: bool | None = None,
    chunk_strategy: str = "",
) -> int:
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
        if file_type:
            meta["file_type"] = file_type
        if pages is not None:
            meta["pages"] = int(pages)
        if ocr_used is not None:
            meta["ocr_used"] = bool(ocr_used)
        if chunk_strategy:
            meta["chunk_strategy"] = chunk_strategy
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


def _get_all_chunks_for_doc(collection) -> List[Dict]:
    """Load all chunks for BM25 keyword scoring."""
    count = collection.count()
    if count == 0:
        return []
    data = collection.get(include=["documents", "metadatas"])
    docs = data.get("documents") or []
    metas = data.get("metadatas") or []
    out: List[Dict] = []
    for text, meta in zip(docs, metas):
        out.append({"text": text or "", "metadata": meta or {}})
    return out


def _minmax_norm(values: List[float]) -> List[float]:
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi - lo < 1e-9:
        return [1.0 for _ in values]
    return [(v - lo) / (hi - lo) for v in values]


def retrieve_chunks(
    doc_id: str,
    question: str,
    top_k: int = 10,
    score_threshold: float = 0.2,
    mode: str = "hybrid",
) -> List[Dict]:
    """Retrieve relevant chunks.

    mode:
      - "vector": Chroma vector similarity only
      - "hybrid": vector candidates + BM25 keyword scoring fused together
    """
    try:
        collection = get_collection(doc_id)
    except Exception:
        return []

    query_embedding = embed_query(question)
    # Don't request more than exist (Chroma errors on n_results > count in some cases).
    count = collection.count()
    if count == 0:
        return []
    # In hybrid mode, fetch more vector candidates then fuse with BM25.
    vector_k = min(max(top_k * (3 if mode == "hybrid" else 1), 1), count)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=vector_k,
        include=["documents", "metadatas", "distances"],
    )

    docs = (results.get("documents") or [[]])[0]
    metas = (results.get("metadatas") or [[]])[0]
    dists = (results.get("distances") or [[]])[0]

    candidates: Dict[tuple, Dict] = {}
    for text, meta, distance in zip(docs, metas, dists):
        meta = meta or {}
        # For cosine distance, similarity = 1 - distance (clamped for safety).
        similarity = max(0.0, min(1.0, 1.0 - float(distance)))
        key = (meta.get("doc_id", doc_id), meta.get("chunk_index"))
        candidates[key] = {
            "text": text,
            "metadata": meta,
            "similarity": round(similarity, 4),
            "vector_score": similarity,
            "bm25_score": 0.0,
        }

    # BM25 keyword scoring (hybrid) over all chunks in the document.
    if mode == "hybrid":
        try:
            from app.services.bm25 import BM25Index

            all_chunks = _get_all_chunks_for_doc(collection)
            if all_chunks:
                bm25 = BM25Index(all_chunks)
                bm25_ranked = bm25.top_k(question, top_k=max(top_k * 4, 20))
                # Add BM25-only hits not in vector candidates.
                for idx, bscore in bm25_ranked:
                    item = all_chunks[idx]
                    meta = item.get("metadata") or {}
                    key = (meta.get("doc_id", doc_id), meta.get("chunk_index"))
                    if key in candidates:
                        candidates[key]["bm25_score"] = float(bscore)
                    else:
                        candidates[key] = {
                            "text": item.get("text", ""),
                            "metadata": meta,
                            "similarity": 0.0,
                            "vector_score": 0.0,
                            "bm25_score": float(bscore),
                        }
        except Exception as e:
            print(f"[retrieve] BM25 failed, falling back to vector-only: {e}")
            mode = "vector"

    items = list(candidates.values())
    if not items:
        return []

    if mode == "hybrid":
        v_norm = _minmax_norm([it["vector_score"] for it in items])
        b_norm = _minmax_norm([it["bm25_score"] for it in items])
        # Weighted fusion: favor semantic similarity, but reward keyword matches.
        for it, vn, bn in zip(items, v_norm, b_norm):
            it["hybrid_score"] = round((0.7 * vn) + (0.3 * bn), 4)
            # Keep "similarity" as vector similarity for UI; expose hybrid score too.
            it["similarity"] = round(it["vector_score"], 4)
        # Filter by either a decent vector similarity OR a strong keyword match.
        filtered = [
            it for it in items
            if it["vector_score"] >= score_threshold or it["bm25_score"] > 0
        ]
        filtered.sort(key=lambda x: (x.get("hybrid_score", 0.0), x.get("vector_score", 0.0)), reverse=True)
    else:
        for it in items:
            it["hybrid_score"] = round(it["vector_score"], 4)
            it["similarity"] = round(it["vector_score"], 4)
        filtered = [it for it in items if it["vector_score"] >= score_threshold]
        filtered.sort(key=lambda x: x["vector_score"], reverse=True)

    out = filtered[: max(top_k, 1)]
    # Trim internal-only fields but keep useful debug scores.
    for it in out:
        it.pop("vector_score", None)
        it.pop("bm25_score", None)

    print(f"[retrieve] doc_id={doc_id} mode={mode} returned={len(out)} candidates={len(items)} threshold={score_threshold}")
    return out


def _doc_id_from_collection_name(name: str) -> str:
    if name.startswith(COLLECTION_PREFIX):
        return name[len(COLLECTION_PREFIX):]
    return name


def _list_collection_names() -> List[str]:
    """List collection names, with a SQLite fallback for legacy/broken config entries."""
    try:
        cols = _get_chroma_client().list_collections()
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


def _doc_info_from_meta(doc_id: str, count: int, m: Dict) -> Dict:
    from app.services.file_store import find_upload

    m = m or {}
    filename = m.get("source") or "unknown"
    file_type = m.get("file_type")
    if not file_type and isinstance(filename, str) and "." in filename:
        file_type = filename.rsplit(".", 1)[-1].lower()
    pages = m.get("pages")
    ocr_used = m.get("ocr_used")
    return {
        "doc_id": doc_id,
        "filename": filename,
        "chunks_stored": count,
        "created_at": m.get("created_at", ""),
        "file_type": file_type,
        "pages": int(pages) if pages is not None and str(pages).strip() != "" else None,
        "ocr_used": bool(ocr_used) if ocr_used is not None else None,
        "chunk_strategy": m.get("chunk_strategy") or None,
        "has_original_file": find_upload(doc_id) is not None,
    }


def list_documents() -> List[Dict]:
    docs: Dict[str, Dict] = {}
    for name in _list_collection_names():
        try:
            collection = _get_chroma_client().get_collection(name=name)
            count = collection.count()
            meta = collection.get(limit=1, include=["metadatas"])
            metadatas = (meta.get("metadatas") or [])
            m = metadatas[0] if metadatas else {}
            doc_id = m.get("doc_id") or _doc_id_from_collection_name(name)
            docs[doc_id] = _doc_info_from_meta(doc_id, count, m)
        except Exception as e:
            # Don't let one broken/legacy collection break the whole list.
            print(f"[list_documents] skipping collection {name!r}: {e}")
            continue

    # newest first when timestamps are present
    return sorted(docs.values(), key=lambda d: d.get("created_at", ""), reverse=True)


def get_document_detail(doc_id: str, preview_limit: int = 6, preview_chars: int = 260) -> Optional[Dict]:
    """Return document metadata plus a small preview of stored chunks, or None if missing."""
    try:
        collection = get_collection(doc_id)
    except Exception:
        return None

    count = collection.count()
    data = collection.get(include=["documents", "metadatas"])
    texts = data.get("documents") or []
    metas = data.get("metadatas") or []
    first_meta = metas[0] if metas else {}
    info = _doc_info_from_meta(doc_id, count, first_meta)
    if info["has_original_file"]:
        info["original_file_url"] = f"/api/v1/documents/{doc_id}/file"
    else:
        info["original_file_url"] = None

    pairs = []
    for text, meta in zip(texts, metas):
        meta = meta or {}
        pairs.append((meta.get("chunk_index", 0), meta.get("page_number"), text or ""))
    pairs.sort(key=lambda item: int(item[0] or 0))
    info["chunk_previews"] = [
        {
            "chunk_index": int(idx or 0),
            "page_number": int(page) if page is not None and str(page).strip() != "" else None,
            "text_preview": (text[:preview_chars] + ("..." if len(text) > preview_chars else "")).strip(),
        }
        for idx, page, text in pairs[: max(preview_limit, 0)]
    ]
    return info


def delete_collection(doc_id: str) -> bool:
    # Try new name then legacy name.
    for name in (_collection_name(doc_id), "".join(c for c in doc_id if c.isalnum() or c in ("-", "_"))[:63]):
        try:
            _get_chroma_client().get_collection(name=name)
            _get_chroma_client().delete_collection(name=name)
            print(f"[delete] doc_id={doc_id} collection={name}")
            return True
        except Exception:
            continue
    return False
