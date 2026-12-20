import os
from typing import Dict, List

# Lazy-loaded to avoid import-time download/cost when not needed (e.g. tests).
_reranker = None
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")


def _get_reranker():
    global _reranker
    if _reranker is None:
        from sentence_transformers import CrossEncoder

        print(f"[rerank] loading model: {RERANKER_MODEL}")
        _reranker = CrossEncoder(RERANKER_MODEL)
    return _reranker


def rerank(query: str, chunks: List[Dict], top_n: int = 3) -> List[Dict]:
    if not chunks:
        return []

    reranker = _get_reranker()
    pairs = [(query, chunk["text"]) for chunk in chunks]
    scores = reranker.predict(pairs)

    for chunk, score in zip(chunks, scores):
        chunk["rerank_score"] = round(float(score), 4)

    reranked = sorted(chunks, key=lambda x: x["rerank_score"], reverse=True)
    selected = reranked[:top_n]

    print(f"[rerank] {len(chunks)} candidates -> top {len(selected)}")
    for i, chunk in enumerate(selected, start=1):
        meta = chunk.get("metadata", {})
        print(
            f"  {i}. rerank={chunk['rerank_score']:.4f} sim={chunk.get('similarity', 0):.4f} "
            f"page={meta.get('page_number')} chunk={meta.get('chunk_index')}"
        )

    return selected
