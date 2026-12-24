"""A/B evaluation of chunking strategies against a live DocuMind API.

Uploads the same document twice (``chunk_strategy=recursive`` and
``chunk_strategy=headings``), runs the same gold questions on both document IDs,
and compares retrieval metrics (hit@5, mean recall@5, MRR) and answer checks.

Usage:
    python eval/compare_chunking.py
    python eval/compare_chunking.py --pdf demo/sample-clinic-guide.pdf --mode hybrid
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

try:
    from eval.metrics import summarize_metrics
    from eval.run_eval import _upload_pdf, evaluate_case
except ImportError:  # running as `python eval/compare_chunking.py`
    from metrics import summarize_metrics
    from run_eval import _upload_pdf, evaluate_case


STRATEGIES = ("recursive", "headings")
METRIC_KEYS = ("retrieval_hit_at_k_pct", "mean_recall_at_k", "mrr", "grounded_accuracy_pct", "overall_pass_rate")


def compare_chunking(base_url: str, pdf_path: Path, gold_path: Path, mode: str = "hybrid") -> Dict[str, Any]:
    gold: List[Dict] = json.loads(gold_path.read_text(encoding="utf-8-sig"))
    runs: Dict[str, Dict[str, Any]] = {}

    for strategy in STRATEGIES:
        uploaded = _upload_pdf(f"{base_url}/api/v1/upload", pdf_path, chunk_strategy=strategy)
        doc_id = uploaded["doc_id"]
        results = [evaluate_case(base_url, doc_id, case, mode) for case in gold]
        runs[strategy] = {
            "doc_id": doc_id,
            "chunks_stored": uploaded.get("chunks_stored"),
            "metrics": summarize_metrics(results),
            "results": results,
        }

    delta: Dict[str, float] = {}
    for key in METRIC_KEYS:
        a = runs["recursive"]["metrics"].get(key)
        b = runs["headings"]["metrics"].get(key)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            delta[key] = round(float(b) - float(a), 3)

    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "pdf": str(pdf_path),
        "gold": str(gold_path),
        "retrieval_mode": mode,
        "runs": runs,
        "delta_headings_minus_recursive": delta,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="A/B compare recursive vs heading-aware chunking")
    parser.add_argument("--api", default="http://localhost:8000", help="Base URL of the running API")
    parser.add_argument("--pdf", default="demo/sample-clinic-guide.pdf", help="Document to index twice")
    parser.add_argument("--gold", default="eval/gold_clinic_extended.json", help="Gold Q&A JSON file")
    parser.add_argument("--mode", default="hybrid", choices=["hybrid", "vector"], help="Retrieval mode")
    parser.add_argument("--out", default="eval/reports/chunking-ab.json", help="Output report path")
    args = parser.parse_args()

    report = compare_chunking(args.api, Path(args.pdf), Path(args.gold), args.mode)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"A/B chunking comparison: {args.pdf} ({args.mode}, {len(report['runs']['recursive']['results'])} cases)")
    for strategy in STRATEGIES:
        run = report["runs"][strategy]
        m = run["metrics"]
        print(
            f"  {strategy:<10} chunks={run['chunks_stored']} "
            f"hit@5={m.get('retrieval_hit_at_k_pct')}% recall@5={m.get('mean_recall_at_k')} "
            f"MRR={m.get('mrr')} grounded={m.get('grounded_accuracy_pct')}% "
            f"pass={m.get('overall_pass_rate')}%"
        )
    print(f"  delta (headings - recursive): {report['delta_headings_minus_recursive']}")
    print(f"Report saved to {out}")


if __name__ == "__main__":
    main()
