# RAG Intelligence Platform

> **Production-grade Retrieval-Augmented Generation with full operational visibility.**
> Ask questions against your documents. See grounded answers with source citations, similarity scores, token counts, cost estimates, and cache hit rates — all in a live dashboard.

[![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688?style=flat-square)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/dashboard-Next.js%2016-black?style=flat-square)](https://nextjs.org)
[![Supabase](https://img.shields.io/badge/database-Supabase%20%2B%20PGVector-3ECF8E?style=flat-square)](https://supabase.com)
[![Redis](https://img.shields.io/badge/cache-Redis%20(Upstash)-DC382D?style=flat-square)](https://upstash.com)

---

## Why this exists

Most "chat with your documents" demos prove RAG works in a notebook. They hide the operational layer that makes an AI system credible for real clients: source traceability, latency monitoring, cost tracking, embedding cache hit rates, API auth, rate limiting, and real-time observability.

This platform makes the **entire RAG lifecycle observable and explainable** — from document upload through chunking, embedding, vector search, prompt assembly, and streamed generation, to a live dashboard showing every call's behaviour.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        CLIENT / DEMO                        │
│                   Next.js Dashboard :3000                   │
│  Overview · Playground · Ingest · Live Logs · Cost Chart    │
└────────────────────────┬────────────────────────────────────┘
                         │ REST + SSE
┌────────────────────────▼────────────────────────────────────┐
│                   FastAPI Backend :8000                      │
│                                                             │
│  POST /ingest/text   POST /ingest/pdf                       │
│  POST /query         GET  /metrics    GET /health           │
│                                                             │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │  Chunker    │  │  Embedder    │  │  Retriever       │   │
│  │ 800 tok /   │  │ text-embed-  │  │ PGVector cosine  │   │
│  │ 120 overlap │  │ 3-small      │  │ HNSW + re-rank   │   │
│  └─────────────┘  └──────┬───────┘  └────────┬─────────┘   │
│                          │                   │              │
│              ┌───────────▼───────────────────▼──────────┐  │
│              │           Redis (Upstash TLS)             │  │
│              │  emb:v1:{sha256}  →  vector (30d TTL)     │  │
│              │  rl:v1:{key_id}   →  token bucket         │  │
│              └──────────────────────────────────────────┘  │
└──────────────┬──────────────────────────────────────────────┘
               │ supabase-py (service role)
┌──────────────▼──────────────────────────────────────────────┐
│              Supabase (Postgres + PGVector)                  │
│                                                             │
│  documents   chunks(embedding vector(1536))  api_logs       │
│                                                             │
│  HNSW cosine index · match_chunks() SQL fn                  │
│  Realtime publication → dashboard live log                  │
└─────────────────────────────────────────────────────────────┘
```

### Request flow — /query

```
User question
  → embed (Redis cache check → OpenAI if miss)
  → match_chunks(query_embedding, top_k=5)   [PGVector HNSW]
  → keyword re-rank (70% cosine + 30% token overlap)
  → build prompt  [system + numbered context + question]
  → stream gpt-4o-mini  [SSE tokens to dashboard]
  → log to api_logs  [latency, tokens, cost, cache_hit]
  → return answer + sources + metadata
```

---

## Stack & key decisions

| Layer | Technology | Why (see [`docs/ADRs.md`](docs/ADRs.md)) |
|---|---|---|
| Vector DB | PGVector (Supabase) | Keeps vectors + relational data in one DB; single SQL query filters by user, doc, and similarity |
| Embedding cache | Redis (Upstash) | O(1) SHA-256 key lookup; same text costs $0 after the first embed |
| Rate limiting | Redis token bucket | 1 INCR + TTL per request; burst-friendly, operationally trivial |
| Embeddings | `text-embedding-3-small` | 5× cheaper than `3-large`; strong recall on business text |
| Generation | `gpt-4o-mini` streamed | First token in ~300ms; streaming critical for demo UX |
| Backend | FastAPI (Python) | Native async, Pydantic validation, OpenAPI docs; native to AI ecosystem |
| Dashboard | Next.js 16 + Tailwind | Server components, Supabase SSR auth helpers, Vercel deploys |
| Realtime logs | Supabase Realtime | Postgres CDC → dashboard live log; no polling |

---

## Repo layout

```
backend/
  app/
    config.py               typed settings (Pydantic BaseSettings)
    main.py                 FastAPI app + router wiring
    routers/
      ingest.py             POST /ingest/text  POST /ingest/pdf
      query.py              POST /query  (SSE stream + blocking JSON)
      metrics.py            GET  /metrics
    services/
      chunker.py            token-based fixed-size chunker (tiktoken)
      embedder.py           OpenAI embed + Redis cache (batch-aware)
      retriever.py          PGVector cosine + keyword re-rank
      generator.py          streamed LLM with cost tracking
      logger.py             api_logs writer + timed() context manager
    middleware/
      auth.py               X-API-Key dependency
      rate_limit.py         Redis token bucket
    db/supabase.py          service-role Supabase client
    cache/redis_client.py   namespaced Redis client + embed cache helpers
  scripts/seed.py           seeds 3 sample docs (no OpenAI calls)

dashboard/
  app/
    page.tsx                Overview: metric cards + recent log table
    query/page.tsx          Query playground: answer + chunk viewer
    ingest/page.tsx         Text ingest form
    logs/page.tsx           Live log (Supabase Realtime) + API Inspector
    cost/page.tsx           Cumulative cost chart + per-call chart
  components/Sidebar.tsx    Navigation
  lib/api.ts                Typed fetch wrappers for the backend
  lib/supabase.ts           Supabase browser client

infra/
  sql/0001_init.sql         Schema, HNSW index, match_chunks(), Realtime

docs/
  PRD.md                    Problem statement + product requirements
  ADRs.md                   10 architecture decision records
  RECRUITER_BRIEF.md        What this demonstrates (technical hiring)
  CLIENT_PITCH.md           One-paragraph client-facing pitch
```

---

## Local setup

### Prerequisites
- Python 3.12, Node 18+
- Supabase project (free tier works)
- Upstash Redis (free tier works)
- OpenAI API key

### 1. Database

```sql
-- Supabase SQL editor → paste and run:
-- infra/sql/0001_init.sql
```

Then: Supabase → Database → Replication → enable `api_logs`.

### 2. Backend

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # fill in values
python -m scripts.seed   # verify data layer
uvicorn app.main:app --reload --port 8000
```

Health check: http://localhost:8000/health → `{"redis":true,"supabase":true}`

Auto-generated API docs: http://localhost:8000/docs

### 3. Dashboard

```powershell
cd dashboard
npm install
# fill in dashboard/.env.local (SUPABASE_URL, ANON_KEY, API_BASE, API_KEY)
npm run dev
```

Open: http://localhost:3000

---

## API reference (quick)

```
POST /ingest/text        { title, content }               → IngestResponse
POST /ingest/pdf         multipart: title + file          → IngestResponse
POST /query?stream=true  { question, top_k, rerank }      → SSE stream
POST /query?stream=false { question, top_k, rerank }      → QueryResponse (JSON)
GET  /metrics                                             → MetricsSummary
GET  /health                                              → component status

All endpoints require:  X-API-Key: <key>
Rate limit:             60 req / 60s per key (token bucket, configurable)
```

---

## Documentation

- [`docs/PRD.md`](docs/PRD.md) — problem statement, personas, P0/P1/P2 features, success metrics
- [`docs/ADRs.md`](docs/ADRs.md) — 10 architecture decision records with explicit tradeoff analysis
- [`docs/RECRUITER_BRIEF.md`](docs/RECRUITER_BRIEF.md) — what this project demonstrates for technical hiring
- [`docs/CLIENT_PITCH.md`](docs/CLIENT_PITCH.md) — client-facing one-paragraph pitch
