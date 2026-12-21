import argparse
import json
from pathlib import Path


def load_history(path: Path):
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def main():
    parser = argparse.ArgumentParser(description="Render a simple Markdown dashboard from eval history.")
    parser.add_argument("--history", default="eval/reports/history.json")
    parser.add_argument("--out", default="eval/reports/dashboard.md")
    args = parser.parse_args()

    rows = load_history(Path(args.history))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    lines = []
    lines.append("# RAG Evaluation Dashboard")
    lines.append("")
    lines.append("Generated from `eval/reports/history.json`.")
    lines.append("")

    if not rows:
        lines.append("No evaluation runs yet.")
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Wrote {out}")
        return

    # summary by mode
    by_mode = {}
    for r in rows:
        mode = r.get("retrieval_mode", "unknown")
        by_mode.setdefault(mode, []).append(r)

    lines.append("## Summary (by retrieval mode)")
    lines.append("")
    lines.append("| Mode | Runs | Avg pass rate | Last pass rate | Last run (UTC) |")
    lines.append("|---|---:|---:|---:|---|")
    for mode, items in sorted(by_mode.items()):
        avg = sum(float(i.get("pass_rate", 0)) for i in items) / len(items)
        last = items[-1]
        lines.append(
            f"| {mode} | {len(items)} | {avg:.2f}% | {float(last.get('pass_rate', 0)):.2f}% | {last.get('timestamp','')} |"
        )

    lines.append("")
    lines.append("## Recent runs")
    lines.append("")
    lines.append("| Timestamp (UTC) | Mode | Passed | Total | Pass rate | Gold |")
    lines.append("|---|---|---:|---:|---:|---|")
    for r in rows[-20:][::-1]:
        lines.append(
            f"| {r.get('timestamp','')} | {r.get('retrieval_mode','')} | {r.get('passed',0)} | {r.get('total',0)} | {float(r.get('pass_rate',0)):.2f}% | `{r.get('gold','')}` |"
        )

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
