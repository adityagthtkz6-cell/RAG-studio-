-- =============================================================
-- RAG Intelligence Platform — initial schema
-- Run this in the Supabase SQL editor (or via psql).
--
-- Notes:
--  * Embedding dimension is 1536 to match OpenAI text-embedding-3-small (ADR-004).
--    Changing this later requires re-embedding every chunk.
--  * We use HNSW (ADR-010) for sub-linear approximate nearest-neighbor search.
--  * api_logs is the single source of truth for the dashboard.
-- =============================================================

create extension if not exists vector;
create extension if not exists pgcrypto;  -- gen_random_uuid()

-- -------------------------------------------------------------
-- documents: one row per uploaded source (PDF, pasted text, ...)
-- -------------------------------------------------------------
create table if not exists public.documents (
    id            uuid primary key default gen_random_uuid(),
    user_id       uuid,                              -- nullable for seed/demo data
    title         text not null,
    source_type   text not null check (source_type in ('text', 'pdf', 'url')),
    char_count    integer not null default 0,
    metadata      jsonb not null default '{}'::jsonb,
    created_at    timestamptz not null default now()
);

create index if not exists documents_user_idx       on public.documents (user_id);
create index if not exists documents_created_at_idx on public.documents (created_at desc);

-- -------------------------------------------------------------
-- chunks: embedded slices of a document. This is what we search.
-- -------------------------------------------------------------
create table if not exists public.chunks (
    id            uuid primary key default gen_random_uuid(),
    document_id   uuid not null references public.documents(id) on delete cascade,
    chunk_index   integer not null,                  -- order within the document
    content       text not null,
    token_count   integer not null default 0,
    embedding     vector(1536),                      -- nullable until embed succeeds
    content_hash  text not null,                     -- sha256(content) — drives Redis cache key
    metadata      jsonb not null default '{}'::jsonb,
    created_at    timestamptz not null default now(),
    unique (document_id, chunk_index)
);

create index if not exists chunks_document_idx on public.chunks (document_id);
create index if not exists chunks_hash_idx     on public.chunks (content_hash);

-- HNSW index for cosine similarity. m / ef_construction tuned for small-to-mid
-- corpora (tens of thousands of chunks). Increase ef_construction for higher
-- recall at the cost of build time.
create index if not exists chunks_embedding_hnsw_idx
    on public.chunks
    using hnsw (embedding vector_cosine_ops)
    with (m = 16, ef_construction = 64);

-- -------------------------------------------------------------
-- api_logs: every request lands here. The dashboard reads this.
-- -------------------------------------------------------------
create table if not exists public.api_logs (
    id              uuid primary key default gen_random_uuid(),
    created_at      timestamptz not null default now(),
    endpoint        text not null,                   -- '/ingest', '/query', ...
    method          text not null default 'POST',
    api_key_id      text,                            -- hashed/prefixed identifier, never the raw key
    user_id         uuid,
    status_code     integer not null,
    latency_ms      integer not null,
    request_payload jsonb,                           -- redacted as needed
    response_summary jsonb,                          -- e.g. { answer_preview, top_k_ids }
    model           text,                            -- e.g. 'gpt-4o-mini', 'text-embedding-3-small'
    prompt_tokens   integer,
    completion_tokens integer,
    embedding_tokens integer,
    cost_usd        numeric(12, 6),                  -- our estimate, computed server-side
    cache_hit       boolean,                         -- embedding cache hit/miss for this call
    error_message   text
);

create index if not exists api_logs_created_at_idx on public.api_logs (created_at desc);
create index if not exists api_logs_endpoint_idx   on public.api_logs (endpoint);
create index if not exists api_logs_user_idx       on public.api_logs (user_id);

-- -------------------------------------------------------------
-- match_chunks: cosine similarity search with optional filters.
-- Returning similarity (= 1 - cosine_distance) keeps the API intuitive:
-- higher is better, range roughly [0, 1].
-- -------------------------------------------------------------
create or replace function public.match_chunks(
    query_embedding   vector(1536),
    match_count       integer default 5,
    similarity_threshold float default 0.0,
    filter_document_id uuid default null
)
returns table (
    id           uuid,
    document_id  uuid,
    chunk_index  integer,
    content      text,
    similarity   float,
    metadata     jsonb
)
language sql stable
as $$
    select
        c.id,
        c.document_id,
        c.chunk_index,
        c.content,
        1 - (c.embedding <=> query_embedding) as similarity,
        c.metadata
    from public.chunks c
    where c.embedding is not null
      and (filter_document_id is null or c.document_id = filter_document_id)
      and 1 - (c.embedding <=> query_embedding) >= similarity_threshold
    order by c.embedding <=> query_embedding
    limit match_count;
$$;

-- -------------------------------------------------------------
-- Realtime: dashboard subscribes to api_logs inserts.
-- (Supabase enables Realtime per-table from the dashboard UI as well;
--  this publication membership is the SQL-level equivalent.)
-- -------------------------------------------------------------
do $$
begin
    if not exists (
        select 1 from pg_publication_tables
        where pubname = 'supabase_realtime' and tablename = 'api_logs'
    ) then
        execute 'alter publication supabase_realtime add table public.api_logs';
    end if;
exception when others then
    -- publication may not exist in non-Supabase Postgres; safe to ignore.
    null;
end $$;
