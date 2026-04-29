"""Vector retrieval via PGVector + optional keyword re-rank (P1, ADR-010).

Why we embed the query too:
  The embedding model maps both documents and queries into the same semantic space.
  Cosine similarity is only meaningful when both vectors share that space.
  Embedding the query lets us find chunks that are semantically related even when
  they use completely different words (e.g. "refund" matches "money back guarantee").

HNSW vs exact search tradeoff (ADR-010):
  Exact search is O(n) — every chunk is compared. At 10k chunks that's fast enough,
  but at 100k+ it becomes the bottleneck. HNSW builds a graph index that lets us
  skip most comparisons, finding approximate top-k in O(log n). For RAG the slight
  recall loss (≈1-3%) is acceptable because the LLM tolerates some retrieval noise
  and the re-rank layer below catches obvious mistakes.

Why keyword re-rank on top of vector search (P1):
  Pure vector search can miss exact matches. If a user asks "what is article 4.2?"
  and the chunk contains the literal string "4.2", cosine similarity may rank it
  lower than a semantically similar but textually different chunk. The re-rank
  scores each candidate for substring/keyword overlap and blends it with the
  vector score. Simple but effective for business documents with proper nouns,
  IDs, and codes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.db.supabase import get_supabase
from app.services.embedder import embed_text


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    chunk_index: int
    content: str
    similarity: float           # cosine similarity from PGVector, range [0, 1]
    rerank_score: float         # blended score after keyword re-rank
    metadata: dict


def retrieve(
    query: str,
    top_k: int = 5,
    similarity_threshold: float = 0.0,
    document_id: str | None = None,
    rerank: bool = True,
) -> tuple[list[RetrievedChunk], bool]:
    """Embed the query, run cosine similarity search, optionally re-rank.

    Returns:
        (chunks, cache_hit) where cache_hit indicates whether the query embedding
        was served from Redis (zero cost) or required an OpenAI call.
    """
    embed_result = embed_text(query)
    query_vector = embed_result.vector

    sb = get_supabase()
    resp = sb.rpc(
        "match_chunks",
        {
            "query_embedding": query_vector,
            "match_count": top_k * 2 if rerank else top_k,  # fetch extras for re-rank to cull
            "similarity_threshold": similarity_threshold,
            "filter_document_id": document_id,
        },
    ).execute()

    rows = resp.data or []

    chunks = [
        RetrievedChunk(
            chunk_id=r["id"],
            document_id=r["document_id"],
            chunk_index=r["chunk_index"],
            content=r["content"],
            similarity=float(r["similarity"]),
            rerank_score=float(r["similarity"]),  # overwritten below if rerank=True
            metadata=r.get("metadata") or {},
        )
        for r in rows
    ]

    if rerank and chunks:
        chunks = _keyword_rerank(query, chunks, top_k)

    return chunks[:top_k], embed_result.cache_hit


def _keyword_rerank(
    query: str,
    chunks: list[RetrievedChunk],
    top_k: int,
) -> list[RetrievedChunk]:
    """Blend cosine similarity with keyword overlap score.

    Blending formula: rerank_score = 0.7 * similarity + 0.3 * keyword_score
    The 70/30 split keeps semantic meaning dominant but surfaces exact-match
    candidates that vector search deprioritised. In production this weight
    would be A/B tested against a golden evaluation set.
    """
    query_tokens = set(_tokenize(query))

    for chunk in chunks:
        chunk_tokens = set(_tokenize(chunk.content))
        if not query_tokens:
            kw_score = 0.0
        else:
            overlap = query_tokens & chunk_tokens
            kw_score = len(overlap) / len(query_tokens)
        chunk.rerank_score = round(0.7 * chunk.similarity + 0.3 * kw_score, 6)

    return sorted(chunks, key=lambda c: c.rerank_score, reverse=True)[:top_k]


def _tokenize(text: str) -> list[str]:
    return re.findall(r"\b\w+\b", text.lower())
