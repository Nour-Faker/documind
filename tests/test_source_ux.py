import app.routers.ask as ask


def test_explain_source_hybrid_ranked_first():
    reasons, summary = ask._explain_source(
        {"similarity": 0.82, "hybrid_score": 0.91, "rerank_score": 3.4},
        rank=1,
        retrieval_mode="hybrid",
    )

    assert any("hybrid" in r.lower() for r in reasons)
    assert any("#1" in r for r in reasons)
    assert any("strongest" in r.lower() for r in reasons)
    assert "#1" in summary
    assert "hybrid" in summary.lower()


def test_explain_source_vector_not_ranked_first():
    reasons, summary = ask._explain_source(
        {"similarity": 0.61, "rerank_score": 0.4},
        rank=3,
        retrieval_mode="vector",
    )

    assert any("semantic" in r.lower() for r in reasons)
    assert any("#3" in r for r in reasons)
    assert not any("strongest" in r.lower() for r in reasons)
    assert "semantic" in summary.lower()


def test_build_source_models_includes_rank_and_explanation():
    results = [
        {
            "text": "Saturday hours are 9:00 AM to 1:00 PM.",
            "metadata": {"chunk_index": 7, "page_number": 2, "source": "clinic.pdf"},
            "similarity": 0.8,
            "hybrid_score": 0.9,
            "rerank_score": 2.5,
        }
    ]

    sources = ask._build_source_models(results, retrieval_mode="hybrid")

    assert len(sources) == 1
    assert sources[0].rank == 1
    assert sources[0].chunk_index == 7
    assert sources[0].page_number == 2
    assert sources[0].source == "clinic.pdf"
    assert sources[0].selection_reasons
    assert "hybrid" in sources[0].score_summary.lower()
