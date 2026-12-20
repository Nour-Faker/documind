from app.services.bm25 import BM25Index


def test_bm25_ranks_exact_keyword_match():
    chunks = [
        {"text": "The clinic is open on Monday and Tuesday."},
        {"text": "Saturday opening hours are 9:00 AM to 1:00 PM."},
        {"text": "Medication should be stored in a cool dry place."},
    ]
    bm25 = BM25Index(chunks)
    ranked = bm25.top_k("Saturday hours", top_k=2)

    assert ranked
    top_idx, top_score = ranked[0]
    assert top_idx == 1
    assert top_score > 0
