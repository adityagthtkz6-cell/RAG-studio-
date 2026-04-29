"""GET /metrics — aggregated api_logs for the dashboard.

Why a dedicated /metrics endpoint instead of letting the dashboard query Supabase directly:
  * The dashboard uses the anon key — it should not have raw access to api_logs which
    could contain request payloads or partial API key identifiers.
  * Server-side aggregation keeps the SQL off the client and lets us add caching later.
  * This endpoint is the single contract between backend and dashboard; changing the
    DB schema doesn't break the UI as long as this response shape stays stable.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.db.supabase import get_supabase
from app.middleware.auth import require_api_key

router = APIRouter(prefix="/metrics", tags=["metrics"])


class MetricsSummary(BaseModel):
    total_queries: int
    total_ingests: int
    avg_latency_ms: float
    cache_hit_rate: float       # 0.0–1.0
    total_cost_usd: float
    total_embedding_tokens: int
    total_prompt_tokens: int
    total_completion_tokens: int
    recent_logs: list[dict]     # last 20 api_log rows, redacted


@router.get("", response_model=MetricsSummary)
def get_metrics(api_key: str = Depends(require_api_key)) -> MetricsSummary:
    """Aggregate api_logs and return dashboard-ready metrics."""
    sb = get_supabase()

    rows = (
        sb.table("api_logs")
        .select(
            "endpoint, latency_ms, cache_hit, cost_usd, "
            "embedding_tokens, prompt_tokens, completion_tokens, status_code"
        )
        .execute()
        .data
    ) or []

    recent = (
        sb.table("api_logs")
        .select(
            "id, created_at, endpoint, status_code, latency_ms, "
            "model, prompt_tokens, completion_tokens, embedding_tokens, "
            "cost_usd, cache_hit, error_message"
        )
        .order("created_at", desc=True)
        .limit(20)
        .execute()
        .data
    ) or []

    total_queries = sum(1 for r in rows if r["endpoint"] == "/query")
    total_ingests = sum(1 for r in rows if "/ingest" in r["endpoint"])

    latencies = [r["latency_ms"] for r in rows if r["latency_ms"] is not None]
    avg_latency = round(sum(latencies) / len(latencies), 1) if latencies else 0.0

    cache_eligible = [r for r in rows if r["cache_hit"] is not None]
    cache_hits = sum(1 for r in cache_eligible if r["cache_hit"])
    cache_hit_rate = round(cache_hits / len(cache_eligible), 4) if cache_eligible else 0.0

    total_cost = sum(float(r["cost_usd"] or 0) for r in rows)
    total_embed_tok = sum(int(r["embedding_tokens"] or 0) for r in rows)
    total_prompt_tok = sum(int(r["prompt_tokens"] or 0) for r in rows)
    total_completion_tok = sum(int(r["completion_tokens"] or 0) for r in rows)

    return MetricsSummary(
        total_queries=total_queries,
        total_ingests=total_ingests,
        avg_latency_ms=avg_latency,
        cache_hit_rate=cache_hit_rate,
        total_cost_usd=round(total_cost, 6),
        total_embedding_tokens=total_embed_tok,
        total_prompt_tokens=total_prompt_tok,
        total_completion_tokens=total_completion_tok,
        recent_logs=recent,
    )
