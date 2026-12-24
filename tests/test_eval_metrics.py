import json

import eval.metrics as metrics
import eval.run_eval as run_eval


def test_recall_and_mrr():
    assert metrics.recall_at_k([2, 1, 3], [1, 3], k=2) == 0.5
    assert metrics.recall_at_k([2, 1, 3], [1, 3], k=3) == 1.0
    assert metrics.recall_at_k([2, 3], [], k=5) == 1.0
    assert metrics.reciprocal_rank([3, 1, 2], [1]) == 0.5
    assert metrics.reciprocal_rank([3, 2], [1]) == 0.0
    assert metrics.case_metrics([3, 2], [1], k=5) == {"recall_at_k": 0.0, "page_hit": 0.0, "rr": 0.0}


def test_summarize_metrics_separates_retrieval_and_answer():
    results = [
        {"id": "a", "expected_pages": [1], "pages": [2, 1], "top_k": 5, "grounded_ok": True, "keyword_ok": True, "passed": True},
        {"id": "b", "expected_pages": [3], "pages": [4, 2], "top_k": 5, "grounded_ok": True, "keyword_ok": False, "passed": False},
        {"id": "neg", "expected_pages": [], "pages": [2], "top_k": 5, "grounded_ok": True, "keyword_ok": True, "passed": True},
    ]
    summary = metrics.summarize_metrics(results)
    assert summary["positive_cases"] == 2
    assert summary["negative_cases"] == 1
    assert summary["retrieval_hit_at_k_pct"] == 50.0
    assert summary["grounded_accuracy_pct"] == 100.0
    assert summary["keyword_pass_pct"] == 66.67
    assert summary["mrr"] == 0.25  # (0.5 + 0.0) / 2
    assert summary["overall_pass_rate"] == 66.67


def test_evaluate_case_includes_retrieval_metrics(monkeypatch):
    def fake_post_json(url, payload):
        return {
            "answer": "The visit costs 20 TND and a waiver is available.",
            "grounded": True,
            "sources": [{"page_number": 2, "chunk_index": 1}, {"page_number": 1, "chunk_index": 0}],
        }

    monkeypatch.setattr(run_eval, "_post_json", fake_post_json)
    case = {
        "id": "cost",
        "question": "How much is a visit?",
        "expected_grounded": True,
        "expected_pages": [2],
        "expected_answer_keywords": ["20", "waiver"],
    }
    out = run_eval.evaluate_case("http://fake", "doc-1", case, "hybrid")
    assert out["passed"] is True
    assert out["metrics"]["page_hit"] == 1.0
    assert out["metrics"]["rr"] == 1.0


def test_extended_gold_set_is_valid():
    cases = json.loads(open("eval/gold_clinic_extended.json", encoding="utf-8").read())
    assert len(cases) >= 8
    assert any(c["expected_grounded"] is False for c in cases)
    assert all("question" in c and "expected_pages" in c for c in cases)
