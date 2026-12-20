import app.services.retriever as retriever


class FakeCollection:
    def __init__(self, docs, metas):
        self._docs = docs
        self._metas = metas

    def count(self):
        return len(self._docs)

    def query(self, query_embeddings, n_results, include):
        # Return first n_results as vector candidates (simulating semantic search)
        docs = self._docs[:n_results]
        metas = self._metas[:n_results]
        distances = [0.1 for _ in docs]  # cosine distance -> similarity 0.9
        return {"documents": [docs], "metadatas": [metas], "distances": [distances]}

    def get(self, include):
        return {"documents": self._docs, "metadatas": self._metas}


def test_hybrid_retrieval_adds_bm25_keyword_match(monkeypatch):
    docs = [
        "General information about the clinic and services.",
        "Saturday opening hours are 9:00 AM to 1:00 PM.",
        "Medication instructions and follow up care.",
    ]
    metas = [
        {"doc_id": "doc1", "chunk_index": 0, "page_number": 1, "source": "a.pdf"},
        {"doc_id": "doc1", "chunk_index": 1, "page_number": 2, "source": "a.pdf"},
        {"doc_id": "doc1", "chunk_index": 2, "page_number": 3, "source": "a.pdf"},
    ]

    fake = FakeCollection(docs, metas)

    monkeypatch.setattr(retriever, "get_collection", lambda doc_id: fake)
    monkeypatch.setattr(retriever, "embed_query", lambda q: [0.0] * 10)

    results = retriever.retrieve_chunks(
        doc_id="doc1",
        question="Saturday hours",
        top_k=2,
        score_threshold=0.0,
        mode="hybrid",
    )

    assert results
    # The exact keyword match chunk should be present.
    assert any(r["metadata"]["chunk_index"] == 1 for r in results)
    assert all("hybrid_score" in r for r in results)
