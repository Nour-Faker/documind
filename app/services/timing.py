"""Lightweight per-stage timing collection for the RAG pipeline.

Timings are additive metadata: they never affect retrieval, reranking, or the
generated answer. Values are rounded milliseconds for readable UI/API output.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Dict, Iterator, List, Optional

_current_timer: ContextVar[Optional["StageTimer"]] = ContextVar("documind_stage_timer", default=None)


def active_timer() -> Optional["StageTimer"]:
    """Return the StageTimer bound to the current request context, if any."""
    return _current_timer.get()


@contextmanager
def stage_context(timer: "StageTimer") -> Iterator["StageTimer"]:
    """Bind a timer for the duration of a synchronous preparation step."""
    token = _current_timer.set(timer)
    try:
        yield timer
    finally:
        _current_timer.reset(token)


class StageTimer:
    """Collect wall-clock durations for named pipeline stages."""

    def __init__(self) -> None:
        self._stages: List[Dict[str, Any]] = []
        self._start = time.perf_counter()
        self.first_token_ms: Optional[float] = None
        self._first_token_recorded = False

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        started = time.perf_counter()
        try:
            yield
        finally:
            elapsed = round((time.perf_counter() - started) * 1000, 1)
            self._stages.append({"stage": name, "ms": elapsed})

    def mark_first_token(self) -> None:
        if not self._first_token_recorded:
            self.first_token_ms = round((time.perf_counter() - self._start) * 1000, 1)
            self._first_token_recorded = True

    def stages(self) -> List[Dict[str, Any]]:
        return list(self._stages)

    def to_dict(self, *, include_first_token: bool = False) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "stages": self.stages(),
            "total_ms": round((time.perf_counter() - self._start) * 1000, 1),
        }
        if include_first_token and self.first_token_ms is not None:
            out["first_token_ms"] = self.first_token_ms
        return out


def format_timing(timing: Optional[Dict[str, Any]]) -> str:
    """Compact human-readable timing line, e.g. 'retrieve 42ms · rerank 180ms · generate 3.1s · total 3.4s'."""
    if not timing:
        return ""

    def fmt(ms: float) -> str:
        if ms >= 1000:
            return f"{ms / 1000:.1f}s"
        return f"{ms:.0f}ms"

    parts = [f"{s['stage']} {fmt(float(s['ms']))}" for s in timing.get("stages", [])]
    if timing.get("first_token_ms") is not None:
        parts.append(f"first token {fmt(float(timing['first_token_ms']))}")
    parts.append(f"total {fmt(float(timing.get('total_ms', 0)))}")
    return " · ".join(parts)
