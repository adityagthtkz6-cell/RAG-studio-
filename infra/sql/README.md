# Database migrations

Apply in numeric order against your Supabase project.

## How to run

**Option A — Supabase SQL editor (recommended for the demo)**
1. Open your Supabase project → SQL Editor → New query.
2. Paste the contents of `0001_init.sql`.
3. Run. Verify the `documents`, `chunks`, and `api_logs` tables exist under Table Editor.

**Option B — psql**
```bash
psql "$SUPABASE_DB_URL" -f infra/sql/0001_init.sql
```

## What `0001_init.sql` does

- Enables `vector` (PGVector) and `pgcrypto`.
- Creates `documents`, `chunks` (with `vector(1536)` embedding), `api_logs`.
- Builds an HNSW cosine index on `chunks.embedding`.
- Defines `match_chunks(query_embedding, match_count, similarity_threshold, filter_document_id)` so the backend issues a single round-trip per query.
- Adds `api_logs` to the `supabase_realtime` publication so the dashboard live log works.

## Embedding dimension

Locked at **1536** to match `text-embedding-3-small` (see `docs/ADRs.md` ADR-004). Changing requires a new migration and re-embedding every chunk.
