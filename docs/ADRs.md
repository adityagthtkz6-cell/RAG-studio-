# Architecture Decision Records

Each ADR documents a major technology choice and why it was selected over the obvious alternatives.

## ADR-001: Supabase (Postgres) over Firebase / raw Postgres / PlanetScale
Supabase gives us managed Postgres, auth, row-level security, and Realtime in one product. Firebase is document-based and would fight us on relational queries (joins between `documents`, `chunks`, `api_logs`). Raw Postgres requires building auth and realtime ourselves — wasted effort. PlanetScale is MySQL and has no PGVector. Supabase Realtime directly powers the dashboard's live log, a P0 feature.

## ADR-002: PGVector over Pinecone / Weaviate / Chroma
PGVector keeps vectors, metadata, and relational data in one database, so a single SQL query filters by user, document, and similarity. Pinecone adds a separate service, separate billing, extra failure surface. Weaviate and Chroma add operational overhead we don't need at this scale. PGVector with an HNSW index is fast enough for tens of thousands of chunks and showcases real database engineering, not just an API call.

## ADR-003: Redis for embedding cache, rate limiting, sessions
Embedding the same text twice is the biggest avoidable cost in RAG. Redis gives O(1) lookups keyed by a hash of chunk content, so repeated ingests/queries hit the cache. Redis is also the standard primitive for rate limiting (atomic INCR with TTL) and ephemeral session data. Postgres would be slow (cache) or contended (rate limiting). Memcached lacks TTLs-with-counters and sorted sets we may use later.

## ADR-004: OpenAI `text-embedding-3-small` over `3-large` / open-source
`3-small` is ~5x cheaper than `3-large` with strong retrieval quality on general text, matching our mixed business/technical document use case. Open-source embeddings (`bge`, `e5`) require GPU hosting or serverless inference, adding latency and infra complexity. The PGVector embedding column is sized for `3-small`'s 1536 dims; we can A/B against `3-large` later.

## ADR-005: Streamed LLM responses over batch
Streaming drops perceived latency dramatically — first token in a few hundred ms even when full completion takes seconds. For a demo where a non-technical client judges "feel," this is the difference between snappy and broken. It also lets the UI render partial answers above the source list.

## ADR-006: Token bucket rate limiting over sliding window log
Token bucket is cheap (one Redis key, one INCR, one TTL) and forgiving of bursts, matching API key usage where a client issues several queries then idles. Sliding window log is more accurate but stores per-request timestamps — overkill at our scale. We document the tradeoff so reviewers see the alternative was considered.

## ADR-007: Next.js for the dashboard over plain React / SvelteKit
Next.js gives server components for fast initial paint, API routes for a BFF if needed, and first-class Vercel deploys. Supabase has the most mature Next.js integration including SSR auth helpers, which matters for the dashboard's protected pages.

## ADR-008: FastAPI over Express
FastAPI has native async, Pydantic validation, automatic OpenAPI docs, and is the dominant Python AI ecosystem choice (OpenAI SDK, embedding tooling, evaluation libraries assume Python). Express would force a Python bridge for any future evaluation or fine-tuning work.

## ADR-009: Fixed chunk size with overlap over semantic chunking
Fixed chunking (~800 tokens, 120 overlap) is predictable, debuggable, fast. Semantic chunking introduces nondeterminism and another model call per document. We start with fixed chunking, log enough metadata to evaluate retrieval quality, and leave semantic chunking as a P2 experiment.

## ADR-010: Cosine similarity with HNSW over exact L2
HNSW gives sub-linear query time at the cost of approximate results. For RAG, "approximate top-k" is acceptable because the LLM tolerates retrieval noise and a re-rank layer (P1) cleans the rest. Exact search does not scale past a few thousand chunks without visible latency. Cosine is the standard for embedding similarity because embedding magnitude carries no semantic meaning.
