import argparse
import json
import mimetypes
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List
from uuid import uuid4

try:
    from eval.metrics import case_metrics, summarize_metrics
except ImportError:  # running as `python eval/run_eval.py`
    from metrics import case_metrics, summarize_metrics


def _post_json(url: str, payload: Dict) -> Dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _upload_pdf(url: str, pdf_path: Path, chunk_strategy: str | None = None) -> Dict:
    if chunk_strategy:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}chunk_strategy={chunk_strategy}"
    boundary = f"----rag-eval-{uuid4().hex}"
    filename = pdf_path.name
    pdf_bytes = pdf_path.read_bytes()
    content_type = mimetypes.guess_type(filename)[0] or "application/pdf"

    body = []
    body.append(f"--{boundary}\r\n".encode())
    body.append(
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode()
    )
    body.append(f"Content-Type: {content_type}\r\n\r\n".encode())
    body.append(pdf_bytes)
    body.append(b"\r\n")
    body.append(f"--{boundary}--\r\n".encode())
    payload = b"".join(body)

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _contains_any_keyword(text: str, keywords: List[str]) -> bool:
    t = (text or "").lower()
    return any(k.lower() in t for k in keywords)


def evaluate_case(base_url: str, doc_id: str, case: Dict, retrieval_mode: str) -> Dict:
    payload = {
        "doc_id": doc_id,
        "question": case["question"],
        "top_k": case.get("top_k", 5),
        "retrieval_mode": retrieval_mode,
        "answer_style": "clear",
    }
    try:
        resp = _post_json(f"{base_url}/api/v1/ask", payload)
    except Exception as e:
        return {
            "id": case.get("id"),
            "question": case.get("question"),
            "retrieval_mode": retrieval_mode,
            "error": str(e),
            "passed": False,
        }

    answer = resp.get("answer", "")
    grounded = bool(resp.get("grounded"))
    sources = resp.get("sources", []) or []
    pages = [s.get("page_number") for s in sources if s.get("page_number") is not None]

    expected_grounded = bool(case.get("expected_grounded"))
    expected_pages = case.get("expected_pages", []) or []
    expected_keywords = case.get("expected_answer_keywords", []) or []
    top_k = int(case.get("top_k", 5))

    grounded_ok = grounded == expected_grounded
    page_ok = True
    if expected_pages:
        page_ok = any(p in pages for p in expected_pages)
    keyword_ok = True
    if expected_keywords:
        keyword_ok = _contains_any_keyword(answer, expected_keywords)

    passed = grounded_ok and page_ok and keyword_ok

    return {
        "id": case.get("id"),
        "question": case.get("question"),
        "retrieval_mode": retrieval_mode,
        "passed": passed,
        "grounded": grounded,
        "expected_grounded": expected_grounded,
        "grounded_ok": grounded_ok,
        "pages": pages,
        "expected_pages": expected_pages,
        "top_k": top_k,
        "page_ok": page_ok,
        "keyword_ok": keyword_ok,
        "metrics": case_metrics(pages, expected_pages, k=top_k),
        "answer_preview": answer[:220],
        "source_count": len(sources),
    }


def run_mode(base_url: str, doc_id: str, cases: List[Dict], mode: str) -> Dict:
    results = [evaluate_case(base_url, doc_id, case, mode) for case in cases]
    passed = sum(1 for r in results if r.get("passed"))
    total = len(results)
    return {
        "retrieval_mode": mode,
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round((passed / total) * 100, 2) if total else 0.0,
        "metrics": summarize_metrics(results),
        "results": results,
    }


def _append_history(history_path: Path, summary: Dict) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if history_path.exists():
        try:
            rows = json.loads(history_path.read_text(encoding="utf-8"))
            if not isinstance(rows, list):
                rows = []
        except Exception:
            rows = []

    ts = summary.get("timestamp")
    base_row = {
        "timestamp": ts,
        "base_url": summary.get("base_url"),
        "doc_id": summary.get("doc_id"),
        "gold": summary.get("gold"),
        "compare": summary.get("compare"),
    }
    for run in summary.get("runs", []):
        rows.append({
            **base_row,
            "retrieval_mode": run.get("retrieval_mode"),
            "total": run.get("total"),
            "passed": run.get("passed"),
            "failed": run.get("failed"),
            "pass_rate": run.get("pass_rate"),
            "metrics": run.get("metrics", {}),
        })

    history_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Run a small RAG evaluation against the running API.")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Base URL of the running API")
    parser.add_argument("--gold", default="eval/gold_clinic.json", help="Path to gold JSON file")
    parser.add_argument("--pdf", default="eval/sample-clinic-guide.pdf", help="PDF to upload before evaluation")
    parser.add_argument("--doc-id", default=None, help="Use existing doc_id instead of uploading PDF")
    parser.add_argument("--out", default="eval/reports/latest-report.json", help="Where to write JSON report")
    parser.add_argument("--retrieval-mode", default="hybrid", choices=["hybrid", "vector"], help="Retrieval mode")
    parser.add_argument("--compare", action="store_true", help="Run both hybrid and vector and compare")
    parser.add_argument("--history", default="eval/reports/history.json", help="Append run summary to this history file")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    gold_path = Path(args.gold)
    cases = json.loads(gold_path.read_text(encoding="utf-8-sig"))

    doc_id = args.doc_id
    upload_info = None
    if not doc_id:
        pdf_path = Path(args.pdf)
        if not pdf_path.exists():
            print(f"ERROR: PDF not found: {pdf_path}", file=sys.stderr)
            sys.exit(2)
        upload_info = _upload_pdf(f"{base_url}/api/v1/upload", pdf_path)
        doc_id = upload_info.get("doc_id")
        if not doc_id:
            print(f"ERROR: upload did not return doc_id: {upload_info}", file=sys.stderr)
            sys.exit(2)
        print(f"Uploaded {pdf_path.name} -> doc_id={doc_id}")

    modes = ["hybrid", "vector"] if args.compare else [args.retrieval_mode]
    runs = [run_mode(base_url, doc_id, cases, mode) for mode in modes]

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "base_url": base_url,
        "doc_id": doc_id,
        "gold": str(gold_path),
        "upload": upload_info,
        "compare": args.compare,
        "runs": runs,
    }
    # convenience top-level when single run
    if len(runs) == 1:
        summary.update({k: v for k, v in runs[0].items() if k != "results"})
        summary["results"] = runs[0]["results"]

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    history_path = Path(args.history)
    _append_history(history_path, summary)

    print(json.dumps({k: v for k, v in summary.items() if k not in ("results", "runs")}, indent=2))
    for run in runs:
        m = run.get("metrics", {})
        print(f"\nMode: {run['retrieval_mode']}  pass_rate={run['pass_rate']}% ({run['passed']}/{run['total']})")
        print(
            f"  retrieval: hit@{5}={m.get('retrieval_hit_at_k_pct')}% "
            f"mean_recall@{5}={m.get('mean_recall_at_k')} MRR={m.get('mrr')} "
            f"grounded_accuracy={m.get('grounded_accuracy_pct')}%"
        )
        for r in run["results"]:
            status = "PASS" if r.get("passed") else "FAIL"
            print(f"[{status}] {r.get('id')}: grounded={r.get('grounded')} pages={r.get('pages')} keyword_ok={r.get('keyword_ok')}")
            if not r.get("passed"):
                print(f"  answer: {r.get('answer_preview','')}")
    print(f"\nReport written to {out_path}")
    print(f"History updated: {history_path}")

    # exit success only if all selected runs pass
    all_ok = all(run["failed"] == 0 for run in runs)
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
