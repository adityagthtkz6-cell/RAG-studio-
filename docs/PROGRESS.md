# Build Progress

## Phase 0 — PRD & ADRs
- [x] 0A Problem Statement
- [x] 0B PRD
- [x] 0C ADRs

## Phase 1 — Data Layer
- [x] Supabase schema (`documents`, `chunks`, `api_logs`) — `infra/sql/0001_init.sql`
- [x] PGVector extension + HNSW index on `chunks.embedding`
- [x] Redis client + cache key structure — `backend/app/cache/redis_client.py`
- [x] Seed script (3 sample documents) — `backend/scripts/seed.py`
- [ ] **You:** create Supabase project, run `0001_init.sql`, fill `backend/.env`, run seed

## Phase 2 — Ingestion Pipeline
- [ ] `/ingest` endpoint (PDF + plain text)
- [ ] Chunker (fixed size + overlap)
- [ ] Embedding call with Redis cache check
- [ ] Upsert to PGVector
- [ ] api_logs entry per ingest

## Phase 3 — Retrieval + Generation
- [ ] `/query` endpoint
- [ ] Cosine similarity retrieval
- [ ] Prompt builder
- [ ] Streamed LLM call
- [ ] Full call logging

## Phase 4 — API Layer
- [ ] API key auth middleware
- [ ] Redis token-bucket rate limit
- [ ] `/metrics` endpoint

## Phase 5 — Dashboard
- [x] Next.js scaffold
- [x] Live log via Supabase Realtime — `app/logs/page.tsx`
- [x] Metric cards — `app/page.tsx` (Overview)
- [x] Query playground with chunk viewer — `app/query/page.tsx`
- [x] Cost tracker chart — `app/cost/page.tsx`
- [x] API Inspector panel — `app/logs/page.tsx` (right-hand panel)

## Phase 6 — Polish
- [x] Architecture diagram — ASCII art in `README.md`
- [x] Recruiter brief — `docs/RECRUITER_BRIEF.md`
- [x] Client pitch — `docs/CLIENT_PITCH.md`
- [x] README with setup guide, API reference, stack table, request flow diagram
- [ ] Live demo deploy (optional — Vercel for dashboard, Railway/Render for backend)
