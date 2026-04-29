"""Redis client + key namespacing.

Key conventions (documented so we never collide):
  emb:v1:{sha256}            -> JSON-encoded embedding vector for content hash
  rl:v1:{api_key_id}:{bucket} -> rate limit counter (token bucket; INCR + EXPIRE)
  sess:v1:{session_id}        -> ephemeral session data (future use)

We version every namespace ('v1') so we can roll forward without flushing.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import List, Optional

import redis

from app.config import settings

EMBED_NAMESPACE = "emb:v1"
RATE_LIMIT_NAMESPACE = "rl:v1"
EMBED_TTL_SECONDS = 60 * 60 * 24 * 30  # 30 days; embeddings rarely change for stable content


@lru_cache(maxsize=1)
def get_redis() -> redis.Redis:
    # decode_responses=True so we get str back, not bytes — embeddings are stored as JSON.
    return redis.Redis.from_url(settings.redis_url, decode_responses=True)


def embed_key(content_hash: str) -> str:
    return f"{EMBED_NAMESPACE}:{content_hash}"


def get_cached_embedding(content_hash: str) -> Optional[List[float]]:
    raw = get_redis().get(embed_key(content_hash))
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Corrupted entry — drop it so the next call repopulates.
        get_redis().delete(embed_key(content_hash))
        return None


def set_cached_embedding(content_hash: str, vector: List[float]) -> None:
    get_redis().setex(embed_key(content_hash), EMBED_TTL_SECONDS, json.dumps(vector))


def ping() -> bool:
    try:
        return bool(get_redis().ping())
    except redis.RedisError:
        return False
