"""Embedding service with Redis cache (ADR-003, ADR-004).

Cache strategy:
  1. Hash the chunk content with SHA-256.
  2. Check Redis for key emb:v1:{hash}.
  3. On hit  → return cached vector, record cache_hit=True, spend $0.
  4. On miss → call OpenAI, store result in Redis for 30 days, record cache_hit=False.

Why this matters financially:
  text-embedding-3-small costs $0.02 / 1M tokens.
  A 10-page document (~4000 tokens, ~5 chunks of 800) costs ~$0.00008 to embed.
  Re-ingesting the same document (common in demos) costs $0 after the first run.
  At scale (hundreds of documents, frequent re-ingests), savings compound.

Why SHA-256 as the key:
  Content-addressable — the same text always maps to the same key regardless of
  which document it came from or when it was ingested. This means two different
  documents that share a paragraph (e.g. boilerplate legal text) share a cache entry.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from openai import OpenAI

from app.cache.redis_client import get_cached_embedding, set_cached_embedding
from app.config import settings

_client = OpenAI(api_key=settings.openai_api_key)


@dataclass
class EmbedResult:
    vector: list[float]
    cache_hit: bool
    tokens_used: int       # 0 on cache hit (no API call made)
    cost_usd: float        # 0.0 on cache hit


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def embed_text(text: str) -> EmbedResult:
    """Return the embedding for *text*, using Redis cache to avoid redundant API calls."""
    h = content_hash(text)
    cached = get_cached_embedding(h)

    if cached is not None:
        return EmbedResult(vector=cached, cache_hit=True, tokens_used=0, cost_usd=0.0)

    response = _client.embeddings.create(
        input=text,
        model=settings.openai_embedding_model,
    )
    vector = response.data[0].embedding
    tokens = response.usage.total_tokens
    cost = (tokens / 1_000_000) * settings.cost_embedding_per_mtok

    set_cached_embedding(h, vector)

    return EmbedResult(vector=vector, cache_hit=False, tokens_used=tokens, cost_usd=cost)


def embed_batch(texts: list[str]) -> list[EmbedResult]:
    """Embed multiple texts, checking cache individually and batching only cache misses.

    Batching only the misses means we never pay to re-embed a chunk we've seen before,
    even within the same ingest job.
    """
    hashes = [content_hash(t) for t in texts]
    results: list[EmbedResult | None] = [None] * len(texts)
    miss_indices: list[int] = []

    for i, (text, h) in enumerate(zip(texts, hashes)):
        cached = get_cached_embedding(h)
        if cached is not None:
            results[i] = EmbedResult(vector=cached, cache_hit=True, tokens_used=0, cost_usd=0.0)
        else:
            miss_indices.append(i)

    if miss_indices:
        miss_texts = [texts[i] for i in miss_indices]
        response = _client.embeddings.create(
            input=miss_texts,
            model=settings.openai_embedding_model,
        )
        total_tokens = response.usage.total_tokens
        cost_per_item = (total_tokens / len(miss_texts) / 1_000_000) * settings.cost_embedding_per_mtok

        for batch_pos, original_idx in enumerate(miss_indices):
            vector = response.data[batch_pos].embedding
            h = hashes[original_idx]
            set_cached_embedding(h, vector)
            results[original_idx] = EmbedResult(
                vector=vector,
                cache_hit=False,
                tokens_used=total_tokens // len(miss_indices),
                cost_usd=cost_per_item,
            )

    return results  # type: ignore[return-value]
