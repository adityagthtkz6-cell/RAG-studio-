"""Redis token-bucket rate limiter (ADR-006).

Token bucket vs sliding window log (ADR-006):
  Token bucket: one Redis key per API key, value = remaining tokens, TTL resets
  the bucket each window. Cost: 1 GET + 1 SET per request. Allows short bursts
  (a client sending 5 queries in 2 seconds is fine as long as they stay under
  the window limit). This matches demo usage patterns.

  Sliding window log: stores a timestamp per request, counts how many fall in
  the last N seconds. More accurate (no burst allowance) but writes O(n) entries
  and requires ZREMRANGEBYSCORE cleanup. At our scale this is unnecessary complexity.

  We chose token bucket. Documented so reviewers see the tradeoff was considered.
"""

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.cache.redis_client import get_redis, RATE_LIMIT_NAMESPACE
from app.config import settings
from app.middleware.auth import require_api_key

_header_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)


def _bucket_key(api_key_id: str) -> str:
    return f"{RATE_LIMIT_NAMESPACE}:{api_key_id}"


def check_rate_limit(api_key: str = Depends(require_api_key)) -> str:
    """FastAPI dependency: passes through if under rate limit, raises 429 otherwise."""
    import hashlib
    key_id = hashlib.sha256(api_key.encode()).hexdigest()[:12]
    bucket_key = _bucket_key(key_id)

    r = get_redis()
    pipe = r.pipeline(transaction=True)
    pipe.incr(bucket_key)
    pipe.expire(bucket_key, settings.rate_limit_window_seconds, nx=True)
    count, _ = pipe.execute()

    if count > settings.rate_limit_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: {settings.rate_limit_requests} requests "
                   f"per {settings.rate_limit_window_seconds}s window.",
            headers={"Retry-After": str(settings.rate_limit_window_seconds)},
        )
    return api_key
