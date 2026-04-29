# Product Requirements Document

## 0A. Problem Statement

Modern teams want to use their internal documents — PDFs, SOPs, sales material, support notes, technical docs — with AI. The users fall into two groups: technical builders who need a reliable RAG backend they can inspect and extend, and business clients who want a trustworthy assistant that answers from their data with visible sources, performance metrics, and usage transparency.

Today, most document-based AI workflows are either too simplistic or too opaque. A basic chatbot generates fluent answers but cannot show which documents informed the answer, how relevant each source was, how much the query cost, whether cached embeddings were reused, or why latency increased. For business users this creates trust issues; for technical users it creates debugging problems. When an answer is wrong, slow, or expensive, there is no clear way to inspect the pipeline and diagnose whether the issue came from chunking, embeddings, vector search, prompt construction, model behavior, or infrastructure.

LangChain-style demos prove RAG can work in a notebook but hide production concerns: auth, rate limiting, logging, cost tracking, cache hit rates, schema design, real-time observability. Basic "chat with PDF" apps demo well but rarely show the operational layer that makes an AI system credible: source traceability, latency monitoring, request logs, token/cost estimates, access control, dashboard visibility.

The RAG Intelligence Platform solves this by combining a production-style ingestion pipeline, vector search, streamed generation, Redis-backed caching and rate limiting, Supabase-backed persistence/auth/logging, PGVector similarity search, and a dashboard that exposes how every API call behaves. Instead of only answering questions, the platform explains and observes the full lifecycle of a RAG request.

**"Solved" means** the platform reliably ingests sample documents, retrieves relevant chunks for user questions, generates grounded answers with visible sources, and records every important operational detail. The measurable outcome is a live demo where a user can upload or seed documents, ask questions, see streamed answers with citations, inspect retrieved chunks and similarity scores, and view dashboard metrics: total queries, average latency, cache hit rate, estimated cost.

---

## 0B. PRD

### 1. Vision & Goal
Deliver a production-grade RAG platform that ingests documents, answers questions with cited sources, and exposes every operational detail (latency, cost, cache hits, retrieval quality) through a live dashboard. The goal is a system credible enough to run a paid client pilot and concrete enough to anchor a senior AI engineering resume.

### 2. User Personas

**Persona A — Technical Evaluator** (recruiter, staff engineer, CTO). Visits the live demo and the GitHub repo. Cares about architecture decisions, schema design, observability, and code quality. Wants to see tradeoffs, not just APIs.

**Persona B — Non-Technical Client** (agency prospect, ops lead, founder). Wants to upload documents, ask questions in plain English, see grounded answers with sources, and trust that the system is monitored and cost-controlled. Will judge by UX, answer quality, and dashboard polish.

### 3. Core Features

**P0 — Must have**
- Document ingestion: upload PDF or paste text, chunk, embed, store in PGVector
- Redis embedding cache with hit/miss tracking
- `/query` endpoint: embed question, vector search, prompt assembly, streamed LLM answer
- Source citation: every answer shows the chunks it used with similarity scores
- API key auth on all endpoints
- Redis-based rate limiting
- `api_logs` table capturing every request: endpoint, latency, tokens, cost estimate, cache hit, status
- Dashboard: live API log feed, metric cards, query playground with chunk viewer

**P1 — Should have**
- Keyword re-rank layer
- Per-document and per-user retrieval filtering
- Embedding cost tracker chart over time
- API Inspector panel (raw request/response)
- Supabase Realtime subscription for the live log

**P2 — Nice to have**
- Multi-tenant workspaces
- Evaluation harness (golden Q&A set, retrieval precision)
- Hybrid search with BM25
- Configurable chunking strategies in the UI
- Webhook notifications on errors / cost thresholds

### 4. Non-Functional Requirements
- **Latency:** P50 query end-to-end < 2.5s on cache miss; < 1.2s on cache hit (excluding LLM stream completion).
- **Auth:** API key on all backend endpoints; Supabase Auth on dashboard.
- **Observability:** 100% of `/ingest` and `/query` calls logged with status, latency, tokens, cost.
- **Cost control:** Embedding cache must achieve measurable hit rate; rate limit configurable per key.
- **Reliability:** Failed embed/LLM calls log error and return structured JSON, never 500 with HTML.
- **Security:** No secrets in client bundle; service role key only on server; RLS on user-owned tables.

### 5. Success Metrics
- Live demo URL serves end-to-end query in < 3s P50.
- Dashboard shows non-zero cache hit rate after seed + repeated queries.
- README contains architecture diagram, ADRs, recruiter-facing brief.
- Reviewer can, in under 5 minutes, upload a doc, ask a question, see cited chunks, watch the call in the live log with latency and cost.
- ≥1 ADR per major component.

### 6. Out of Scope
- Training or fine-tuning custom models
- Building our own vector database
- Mobile app
- Full multi-tenant billing
- OCR for scanned PDFs (text-extractable PDFs only in v1)
- Agent frameworks / tool use / function calling
- SOC2 certification (we follow good practices, not certify)
