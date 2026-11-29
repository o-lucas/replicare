"""In-process capture of raw LLM exchanges.

The capture is a context variable holding a list. Providers append what they
sent and received; the orchestrator appends the schema verdict of each attempt.
The buffer is owned by ``service.execute_simulation`` and persisted only in the
local SQLite, never in ``resultado_json``: raw answers cite the client's art
and caption.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

_SINK: ContextVar[list[dict[str, Any]] | None] = ContextVar("replicare_capture", default=None)


@contextmanager
def capture_into(sink: list[dict[str, Any]]) -> Iterator[list[dict[str, Any]]]:
    """Route records made in this context (including worker threads) to ``sink``."""
    token = _SINK.set(sink)
    try:
        yield sink
    finally:
        _SINK.reset(token)


def record(**fields: Any) -> None:
    """Append one exchange record when a capture is active; otherwise no-op."""
    sink = _SINK.get()
    if sink is not None:
        sink.append(fields)
