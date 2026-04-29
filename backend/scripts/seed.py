"""Seed three sample documents.

Goal: prove the data layer (Supabase + PGVector + Redis path) works end-to-end
*without* spending OpenAI tokens. We insert documents and chunks with NULL
embeddings; Phase 2's ingestion pipeline backfills them.

Run:
    python -m scripts.seed
from the backend/ directory with .env populated.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

# Allow running as a script from backend/
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.cache.redis_client import ping as redis_ping  # noqa: E402
from app.db.supabase import get_supabase  # noqa: E402

SAMPLES = [
    {
        "title": "Refund Policy",
        "source_type": "text",
        "body": (
            "Customers may request a refund within 30 days of purchase. "
            "Refunds are issued to the original payment method within 5 business days. "
            "Digital downloads are non-refundable once accessed."
        ),
    },
    {
        "title": "Onboarding Checklist",
        "source_type": "text",
        "body": (
            "Step 1: Create your workspace and invite teammates. "
            "Step 2: Connect your data sources. "
            "Step 3: Run the sample query to verify retrieval. "
            "Step 4: Set rate limits per API key."
        ),
    },
    {
        "title": "Incident Response Runbook",
        "source_type": "text",
        "body": (
            "If query latency exceeds 5 seconds at P50, check the Redis cache hit rate first. "
            "A drop in hit rate usually indicates content changes or a key namespace bump. "
            "If embeddings are healthy, inspect the LLM provider's status page next."
        ),
    },
]


def chunkify(text: str, approx_size: int = 240) -> list[str]:
    """Naive char-based chunker for the seed only. Phase 2 replaces this with the real chunker."""
    words = text.split()
    chunks, current, count = [], [], 0
    for w in words:
        current.append(w)
        count += len(w) + 1
        if count >= approx_size:
            chunks.append(" ".join(current))
            current, count = [], 0
    if current:
        chunks.append(" ".join(current))
    return chunks


def main() -> None:
    if not redis_ping():
        print("[warn] Redis not reachable — seed continues but cache is unavailable.")

    sb = get_supabase()
    inserted_docs = 0
    inserted_chunks = 0

    for sample in SAMPLES:
        doc = (
            sb.table("documents")
            .insert(
                {
                    "title": sample["title"],
                    "source_type": sample["source_type"],
                    "char_count": len(sample["body"]),
                    "metadata": {"seed": True},
                }
            )
            .execute()
        )
        doc_id = doc.data[0]["id"]
        inserted_docs += 1

        for idx, piece in enumerate(chunkify(sample["body"])):
            content_hash = hashlib.sha256(piece.encode("utf-8")).hexdigest()
            sb.table("chunks").insert(
                {
                    "document_id": doc_id,
                    "chunk_index": idx,
                    "content": piece,
                    "token_count": max(1, len(piece) // 4),  # rough estimate
                    "content_hash": content_hash,
                    "metadata": {"seed": True},
                    # embedding intentionally NULL until Phase 2 backfills it
                }
            ).execute()
            inserted_chunks += 1

    print(f"[ok] seeded {inserted_docs} documents, {inserted_chunks} chunks (embeddings NULL).")


if __name__ == "__main__":
    main()
