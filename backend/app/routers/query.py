"""POST /query — retrieval + generation endpoint.

Two response modes:
  1. Streamed (default): tokens arrive as SSE chunks. The client renders them
     progressively. Source chunks and metadata are sent as a final SSE event
     after generation completes.
  2. Blocking (?stream=false): full answer + sources returned as JSON.
     Used by the dashboard's query playground so it can display everything at once.

Flow:
  1. Embed the query (Redis cache checked — zero cost on repeated questions).
  2. PGVector cosine similarity search via match_chunks().
  3. Keyword re-rank blends similarity with token overlap.
  4. Prompt builder assembles system + context + question.
  5. LLM called with stream=True; tokens yielded as SSE.
  6. Final SSE event sends source chunk metadata (id, similarity, rerank_score, preview).
  7. api_logs row written with full call details.
"""

from __future__ import annotations

import hashlib
import json
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.middleware.auth import require_api_key
from app.services.generator import GenerationMeta, stream_answer
from app.services.logger import log_request, timed
from app.services.retriever import RetrievedChunk, retrieve

router = APIRouter(prefix="/query", tags=["query"])


class QueryRequest(BaseModel):
    question: str
    top_k: int = 5
    similarity_threshold: float = 0.0
    document_id: str | None = None
    rerank: bool = True


class SourceChunk(BaseModel):
    chunk_id: str
    document_id: str
    chunk_index: int
    content_preview: str        # first 200 chars
    similarity: float
    rerank_score: float


class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceChunk]
    model: str
    prompt_tokens: int
    completion_tokens: int
    embedding_cache_hit: bool
    cost_usd: float
    latency_ms: int


@router.post("")
async def query(
    body: QueryRequest,
    stream: bool = Query(default=True, description="Stream tokens via SSE (true) or return JSON (false)"),
    api_key: str = Depends(require_api_key),
):
    """Ask a question against ingested documents."""
    if stream:
        return StreamingResponse(
            _stream_response(body, api_key),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return await _blocking_response(body, api_key)


async def _stream_response(body: QueryRequest, api_key: str) -> AsyncGenerator[str, None]:
    with timed() as t:
        chunks, cache_hit = retrieve(
            query=body.question,
            top_k=body.top_k,
            similarity_threshold=body.similarity_threshold,
            document_id=body.document_id,
            rerank=body.rerank,
        )

        if not chunks:
            yield _sse("token", {"text": "I could not find relevant context for that question."})
            yield _sse("done", {"sources": [], "meta": {}})
            log_request(
                endpoint="/query",
                api_key_id=_key_id(api_key),
                status_code=200,
                latency_ms=t.get("ms", 0),
                request_payload={"question": body.question[:200]},
                response_summary={"chunks_found": 0},
                cache_hit=cache_hit,
            )
            return

        gen = stream_answer(question=body.question, chunks=chunks)
        answer_parts: list[str] = []
        meta: GenerationMeta | None = None

        for token in gen:
            if token.startswith("__META__:"):
                meta = _parse_meta(token)
            else:
                answer_parts.append(token)
                yield _sse("token", {"text": token})

        sources = _format_sources(chunks)
        yield _sse("sources", {"sources": [s.model_dump() for s in sources]})

        if meta:
            yield _sse("meta", {
                "model": meta.model,
                "prompt_tokens": meta.prompt_tokens,
                "completion_tokens": meta.completion_tokens,
                "cost_usd": meta.cost_usd,
                "embedding_cache_hit": cache_hit,
            })

    log_request(
        endpoint="/query",
        api_key_id=_key_id(api_key),
        status_code=200,
        latency_ms=t["ms"],
        request_payload={"question": body.question[:200], "top_k": body.top_k},
        response_summary={
            "chunks_found": len(chunks),
            "answer_preview": "".join(answer_parts)[:200],
        },
        model=meta.model if meta else None,
        prompt_tokens=meta.prompt_tokens if meta else None,
        completion_tokens=meta.completion_tokens if meta else None,
        cost_usd=meta.cost_usd if meta else None,
        cache_hit=cache_hit,
    )


async def _blocking_response(body: QueryRequest, api_key: str) -> QueryResponse:
    with timed() as t:
        chunks, cache_hit = retrieve(
            query=body.question,
            top_k=body.top_k,
            similarity_threshold=body.similarity_threshold,
            document_id=body.document_id,
            rerank=body.rerank,
        )

        answer_parts: list[str] = []
        meta: GenerationMeta | None = None

        if chunks:
            gen = stream_answer(question=body.question, chunks=chunks)
            for token in gen:
                if token.startswith("__META__:"):
                    meta = _parse_meta(token)
                else:
                    answer_parts.append(token)

    answer = "".join(answer_parts) or "I could not find relevant context for that question."

    log_request(
        endpoint="/query",
        api_key_id=_key_id(api_key),
        status_code=200,
        latency_ms=t["ms"],
        request_payload={"question": body.question[:200], "top_k": body.top_k},
        response_summary={
            "chunks_found": len(chunks),
            "answer_preview": answer[:200],
        },
        model=meta.model if meta else None,
        prompt_tokens=meta.prompt_tokens if meta else None,
        completion_tokens=meta.completion_tokens if meta else None,
        cost_usd=meta.cost_usd if meta else None,
        cache_hit=cache_hit,
    )

    return QueryResponse(
        answer=answer,
        sources=_format_sources(chunks),
        model=meta.model if meta else "",
        prompt_tokens=meta.prompt_tokens if meta else 0,
        completion_tokens=meta.completion_tokens if meta else 0,
        embedding_cache_hit=cache_hit,
        cost_usd=meta.cost_usd if meta else 0.0,
        latency_ms=t["ms"],
    )


def _format_sources(chunks: list[RetrievedChunk]) -> list[SourceChunk]:
    return [
        SourceChunk(
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            chunk_index=c.chunk_index,
            content_preview=c.content[:200],
            similarity=round(c.similarity, 4),
            rerank_score=round(c.rerank_score, 4),
        )
        for c in chunks
    ]


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def _key_id(api_key: str) -> str:
    return hashlib.sha256(api_key.encode()).hexdigest()[:12]


def _parse_meta(sentinel: str) -> GenerationMeta:
    _, pt, ct, cost, model = sentinel.split(":", 4)
    return GenerationMeta(
        prompt_tokens=int(pt),
        completion_tokens=int(ct),
        cost_usd=float(cost),
        model=model,
    )
