# What This Project Demonstrates

*Written for a technical recruiter, engineering hiring manager, or staff engineer evaluating this repo.*

---

## The one-sentence version

This project builds a production-grade Retrieval-Augmented Generation platform from scratch — not a LangChain wrapper, not a notebook demo — with a real database schema, an async API backend, an embedding cost cache, a vector search layer, a streamed LLM endpoint, and a live observability dashboard.

---

## What a senior engineer looks for, and where to find it here

**Database design**
The schema (`infra/sql/0001_init.sql`) shows foreign keys, jsonb metadata columns, a vector(1536) embedding column, an HNSW index with tuned parameters (`m=16, ef_construction=64`), and a SQL function (`match_chunks`) that runs the cosine similarity search server-side so embeddings never travel over the wire to the application. This is the kind of schema decision a senior engineer makes; a junior engineer would load all rows into Python and filter there.

**System design with explicit tradeoffs**
Every major decision has a written rationale in `docs/ADRs.md`. PGVector over Pinecone (keep vectors and relational data in one query). Redis token bucket over sliding window log (burst-friendly, O(1) cost). Fixed chunking over semantic chunking (predictable, debuggable, no extra model call). `text-embedding-3-small` over `3-large` (5× cheaper, adequate recall). These are the decisions a technical interviewer asks about. The answers are documented before being asked.

**Production patterns, not notebook patterns**
- Typed configuration via Pydantic `BaseSettings` — fails at startup on a missing env var, not mid-request
- API key auth on every endpoint — even a demo should not be an open proxy to OpenAI at the builder's expense
- Redis rate limiting with `nx=True` on EXPIRE — atomic, no race condition between INCR and TTL set
- `api_logs` captures 100% of calls with latency, tokens, cost, cache hit, status — the observability table most demos omit entirely
- Error handling that logs and returns structured JSON, never leaks 500s with HTML

**AI engineering specifics**
- Embedding cache keyed by SHA-256 of chunk content — content-addressable, so two documents sharing a paragraph share a cache entry
- Batch embedding with per-item cache check — misses are batched to OpenAI in a single request, hits return immediately at $0
- Cosine similarity via HNSW (approximate, fast) with an optional keyword re-rank layer (70/30 cosine/token-overlap blend) that catches exact-string matches vector search deprioritises
- Streamed LLM responses with `include_usage` flag — actual token counts, not estimates, logged per call
- Prompt structured with system instruction, numbered context passages, and explicit "I don't know" fallback — reduces hallucination without a fine-tuned model

**Full-stack delivery**
The backend is a complete FastAPI service with OpenAPI docs (`/docs`), async endpoints, Pydantic validation, and a router structure that maps cleanly to product phases. The dashboard is a Next.js 16 app with five pages: Overview (metric cards), Playground (answer + chunk viewer with similarity/rerank scores), Ingest, Live Logs (Supabase Realtime subscription, not polling), and Cost Tracker (Recharts area charts of cumulative and per-call spend). A recruiter can open the live demo, ask a question, watch the call appear in the log in real time, and click it to see full request/response metadata.

**What this is not**
This is not a fine-tuned model. It is not a multi-agent system. It is not a UI framework showcase. It is a backend-first, database-first, observability-first AI engineering project that demonstrates the skills required to take an LLM integration from prototype to something a real client can trust.

---

## Relevant roles

This project is directly relevant for:
- AI/ML Engineer, AI Platform Engineer
- Senior Backend Engineer (Python, FastAPI, async)
- Full-Stack Engineer with AI integration experience
- Solutions Engineer or Technical Account Manager at an AI tooling company
- Founding Engineer at an AI-native startup

---

## Time to evaluate

A reviewer who wants to form a technical opinion in under 10 minutes:
1. Read `docs/ADRs.md` — 10 decisions, each with an explicit alternative considered.
2. Read `infra/sql/0001_init.sql` — 130 lines that show database and vector search thinking.
3. Read `backend/app/services/embedder.py` — 80 lines that show cache design and cost awareness.
4. Open `http://localhost:3000` and ask a question — watch it appear in the live log.
