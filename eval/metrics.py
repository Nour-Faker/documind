"""Retrieval-aware evaluation helpers (pure functions, no API dependency).

Separating retrieval quality from answer wording makes it easier to see whether
a failure came from finding the right chunk or from generating the answer.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional


def _as_pages(pages: Optional[Iterable[Any]]) -> List[Any]:
    return [p for p in (pages or []) if p is not None]


def recall_at_k(retrieved_pages: Iterable[Any], expected_pages: Iterable[Any], k: Optional[int] = None) -> float:
    """Fraction of expected pages present in the first ``k`` retrieved pages.

    Negative cases with no expected pages return 1.0 (nothing relevant was
    required, so no relevant page was missed).
    """
    expected = _as_pages(expected_pages)
    if not expected:
        return 1.0
    got = _as_pages(retrieved_pages)
    if k is not None:
        got = got[:k]
    got_set = set(got)
    return sum(1 for p in expected if p in got_set) / len(expected)


def reciprocal_rank(retrieved_pages: Iterable[Any], expected_pages: Iterable[Any]) -> float:
    """1 / rank of the first relevant page in the ranked source list (0 if none)."""
    expected = set(_as_pages(expected_pages))
    if not expected:
        return 0.0
    for rank, page in enumerate(_as_pages(retrieved_pages), start=1):
        if page in expected:
            return 1.0 / rank
    return 0.0


def case_metrics(
    pages: Iterable[Any],
    expected_pages: Iterable[Any],
    k: int = 5,
) -> Dict[str, float]:
    expected = _as_pages(expected_pages)
    return {
        "recall_at_k": round(recall_at_k(pages, expected, k), 3),
        "page_hit": 1.0 if (not expected or recall_at_k(pages, expected) > 0) else 0.0,
        "rr": round(reciprocal_rank(pages, expected), 3),
    }


def summarize_metrics(results: List[Dict[str, Any]], default_k: int = 5) -> Dict[str, Any]:
    """Aggregate per-case retrieval and answer metrics into a report summary."""
    usable = [r for r in results if not r.get("error")]
    if not usable:
        return {
            "evaluated": 0,
            "positive_cases": 0,
            "negative_cases": 0,
            "grounded_accuracy_pct": 0.0,
            "keyword_pass_pct": 0.0,
            "retrieval_hit_at_k_pct": 0.0,
            "mean_recall_at_k": 0.0,
            "mrr": 0.0,
            "overall_pass_rate": 0.0,
        }

    positives = []
    per_case = []
    for r in usable:
        expected = _as_pages(r.get("expected_pages"))
        k = int(r.get("top_k") or default_k)
        m = case_metrics(r.get("pages", []), expected, k=k)
        per_case.append((r, m))
        if expected:
            positives.append((r, m))

    grounded_ok = sum(1 for r in usable if r.get("grounded_ok"))
    keyword_ok = sum(1 for r in usable if r.get("keyword_ok"))
    passed = sum(1 for r in usable if r.get("passed"))

    return {
        "evaluated": len(usable),
        "positive_cases": len(positives),
        "negative_cases": len(usable) - len(positives),
        "grounded_accuracy_pct": round(100 * grounded_ok / len(usable), 2),
        "keyword_pass_pct": round(100 * keyword_ok / len(usable), 2),
        "retrieval_hit_at_k_pct": (
            round(100 * sum(m["page_hit"] for _, m in positives) / len(positives), 2)
            if positives else None
        ),
        "mean_recall_at_k": (
            round(sum(m["recall_at_k"] for _, m in positives) / len(positives), 3)
            if positives else 1.0
        ),
        "mrr": round(sum(m["rr"] for _, m in positives) / len(positives), 3) if positives else 0.0,
        "overall_pass_rate": round(100 * passed / len(usable), 2),
    }
