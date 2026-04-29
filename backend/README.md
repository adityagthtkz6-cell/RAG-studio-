# Backend — FastAPI

Production-style ingestion, retrieval, and generation service. Talks to Supabase (Postgres + PGVector), Redis (cache + rate limit), and OpenAI.

## Quickstart

```powershell
# from repo root
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # then fill in values
```

## Required env vars

See `.env.example`. At minimum you need:
- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`
- `REDIS_URL`
- `OPENAI_API_KEY`

## Run the API

```powershell
uvicorn app.main:app --reload --port 8000
```

Health check: <http://localhost:8000/health> — should report `redis: true, supabase: true`.

## Seed the database

After running `infra/sql/0001_init.sql` in Supabase:

```powershell
python -m scripts.seed
```

This inserts 3 sample documents with NULL embeddings. Phase 2's ingestion pipeline backfills them.

## Layout

```
app/
  config.py            typed settings loaded from .env
  main.py              FastAPI entrypoint, /health
  db/supabase.py       Supabase service-role client
  cache/redis_client.py Redis client + key namespacing + embedding cache helpers
scripts/
  seed.py              data-layer smoke test (no OpenAI calls)
```

## Phase status

Phase 1 — Data Layer: in progress. See `../docs/PROGRESS.md`.
