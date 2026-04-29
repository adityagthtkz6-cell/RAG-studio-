"""api_logs writer.

Every /ingest and /query call writes one row here. The dashboard reads this table
via Supabase Realtime for the live log, and via REST for aggregate metrics.

We keep this in a dedicated module so the logging contract is obvious:
every public endpoint MUST call log_request() exactly once, at the end,
with the final status code and latency. Middleware would be cleaner but
we need per-call fields (model, tokens, cost) that only the handler knows.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Generator

from app.db.supabase import get_supabase


def log_request(
    *,
    endpoint: str,
    method: str = "POST",
    api_key_id: str | None = None,
    status_code: int,
    latency_ms: int,
    request_payload: dict[str, Any] | None = None,
    response_summary: dict[str, Any] | None = None,
    model: str | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    embedding_tokens: int | None = None,
    cost_usd: float | None = None,
    cache_hit: bool | None = None,
    error_message: str | None = None,
) -> None:
    """Insert one row into api_logs. Fire-and-forget — errors are swallowed so a
    logging failure never causes the actual API response to fail."""
    try:
        get_supabase().table("api_logs").insert(
            {
                "endpoint": endpoint,
                "method": method,
                "api_key_id": api_key_id,
                "status_code": status_code,
                "latency_ms": latency_ms,
                "request_payload": request_payload,
                "response_summary": response_summary,
                "model": model,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "embedding_tokens": embedding_tokens,
                "cost_usd": cost_usd,
                "cache_hit": cache_hit,
                "error_message": error_message,
            }
        ).execute()
    except Exception:
        pass  # intentional: observability must not break the product


@contextmanager
def timed() -> Generator[dict[str, Any], None, None]:
    """Context manager that measures wall-clock latency in ms.

    Usage:
        with timed() as t:
            do_work()
        latency = t['ms']
    """
    ctx: dict[str, Any] = {}
    start = time.monotonic()
    try:
        yield ctx
    finally:
        ctx["ms"] = int((time.monotonic() - start) * 1000)
