"""POST /ingest — document ingestion endpoint.

Flow:
  1. Accept plain text (JSON body) or PDF (multipart upload).
  2. Extract text from PDF if needed.
  3. Chunk with fixed-size token chunker (ADR-009).
  4. Embed each chunk — Redis cache checked before every OpenAI call (ADR-003).
  5. Upsert document + chunks to Supabase; store embedding in PGVector column.
  6. Write one row to api_logs with status, latency, tokens used, cost, cache hit rate.
"""

from __future__ import annotations

import hashlib
import io
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel

from app.db.supabase import get_supabase
from app.middleware.auth import require_api_key
from app.services.chunker import chunk_text
from app.services.embedder import embed_batch, content_hash
from app.services.logger import log_request, timed
from app.services.parsers import detect_type, extract_text, EXTENSION_MAP

router = APIRouter(prefix="/ingest", tags=["ingestion"])


class TextIngestRequest(BaseModel):
    title: str
    content: str
    metadata: dict = {}


class IngestResponse(BaseModel):
    document_id: str
    chunks_created: int
    embedding_tokens: int
    cache_hits: int
    cost_usd: float
    latency_ms: int


@router.post("/text", response_model=IngestResponse)
def ingest_text(
    body: TextIngestRequest,
    api_key: str = Depends(require_api_key),
) -> IngestResponse:
    """Ingest plain text — accepts a JSON body with title + content."""
    with timed() as t:
        try:
            result = _ingest(
                title=body.title,
                text=body.content,
                source_type="text",
                metadata=body.metadata,
                api_key=api_key,
            )
        except Exception as exc:
            log_request(
                endpoint="/ingest/text",
                api_key_id=_key_id(api_key),
                status_code=500,
                latency_ms=t.get("ms", 0),
                error_message=str(exc),
            )
            raise HTTPException(status_code=500, detail=str(exc))

    log_request(
        endpoint="/ingest/text",
        api_key_id=_key_id(api_key),
        status_code=200,
        latency_ms=t["ms"],
        request_payload={"title": body.title, "char_count": len(body.content)},
        response_summary={"document_id": result["document_id"], "chunks": result["chunks_created"]},
        model=None,
        embedding_tokens=result["embedding_tokens"],
        cost_usd=result["cost_usd"],
        cache_hit=result["cache_hits"] > 0,
    )
    return IngestResponse(latency_ms=t["ms"], **result)


@router.post("/pdf", response_model=IngestResponse)
async def ingest_pdf(
    title: Annotated[str, Form()],
    file: Annotated[UploadFile, File()],
    api_key: str = Depends(require_api_key),
) -> IngestResponse:
    """Ingest a text-extractable PDF via multipart upload."""
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(status_code=415, detail="Only PDF files are accepted.")

    raw = await file.read()
    text = _extract_pdf_text(raw)

    if not text.strip():
        raise HTTPException(status_code=422, detail="No extractable text found in PDF.")

    with timed() as t:
        try:
            result = _ingest(
                title=title,
                text=text,
                source_type="pdf",
                metadata={"filename": file.filename},
                api_key=api_key,
            )
        except Exception as exc:
            log_request(
                endpoint="/ingest/pdf",
                api_key_id=_key_id(api_key),
                status_code=500,
                latency_ms=t.get("ms", 0),
                error_message=str(exc),
            )
            raise HTTPException(status_code=500, detail=str(exc))

    log_request(
        endpoint="/ingest/pdf",
        api_key_id=_key_id(api_key),
        status_code=200,
        latency_ms=t["ms"],
        request_payload={"title": title, "filename": file.filename, "char_count": len(text)},
        response_summary={"document_id": result["document_id"], "chunks": result["chunks_created"]},
        embedding_tokens=result["embedding_tokens"],
        cost_usd=result["cost_usd"],
        cache_hit=result["cache_hits"] > 0,
    )
    return IngestResponse(latency_ms=t["ms"], **result)


def _ingest(
    *,
    title: str,
    text: str,
    source_type: str,
    metadata: dict,
    api_key: str,
) -> dict:
    sb = get_supabase()

    doc_resp = sb.table("documents").insert({
        "title": title,
        "source_type": source_type,
        "char_count": len(text),
        "metadata": metadata,
    }).execute()
    document_id: str = doc_resp.data[0]["id"]

    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("Document produced zero chunks after splitting.")

    embed_results = embed_batch([c.content for c in chunks])

    total_tokens = sum(r.tokens_used for r in embed_results)
    total_cost = sum(r.cost_usd for r in embed_results)
    cache_hits = sum(1 for r in embed_results if r.cache_hit)

    rows = []
    for chunk, emb in zip(chunks, embed_results):
        rows.append({
            "document_id": document_id,
            "chunk_index": chunk.index,
            "content": chunk.content,
            "token_count": chunk.token_count,
            "content_hash": content_hash(chunk.content),
            "embedding": emb.vector,
            "metadata": {"source_type": source_type},
        })

    sb.table("chunks").insert(rows).execute()

    return {
        "document_id": document_id,
        "chunks_created": len(chunks),
        "embedding_tokens": total_tokens,
        "cache_hits": cache_hits,
        "cost_usd": round(total_cost, 8),
    }


def _extract_pdf_text(raw: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(raw))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _key_id(api_key: str) -> str:
    return hashlib.sha256(api_key.encode()).hexdigest()[:12]


@router.post("/file", response_model=IngestResponse)
async def ingest_file(
    title: Annotated[str, Form()],
    file: Annotated[UploadFile, File()],
    api_key: str = Depends(require_api_key),
) -> IngestResponse:
    """Universal file upload — accepts PDF, DOCX, XLSX, CSV."""
    import os
    filename = file.filename or ""
    ext = os.path.splitext(filename)[-1].lower()

    try:
        fmt = detect_type(filename, file.content_type or "")
    except ValueError:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{ext}'. Accepted: .pdf, .docx, .xlsx, .xls, .csv",
        )

    raw = await file.read()
    try:
        text = extract_text(raw, fmt)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not extract text: {exc}")

    if not text.strip():
        raise HTTPException(status_code=422, detail="No extractable text found in file.")

    with timed() as t:
        try:
            result = _ingest(
                title=title,
                text=text,
                source_type=fmt,
                metadata={"filename": filename, "format": fmt},
                api_key=api_key,
            )
        except Exception as exc:
            log_request(
                endpoint="/ingest/file",
                api_key_id=_key_id(api_key),
                status_code=500,
                latency_ms=t.get("ms", 0),
                error_message=str(exc),
            )
            raise HTTPException(status_code=500, detail=str(exc))

    log_request(
        endpoint="/ingest/file",
        api_key_id=_key_id(api_key),
        status_code=200,
        latency_ms=t["ms"],
        request_payload={"title": title, "filename": filename, "format": fmt, "char_count": len(text)},
        response_summary={"document_id": result["document_id"], "chunks": result["chunks_created"]},
        embedding_tokens=result["embedding_tokens"],
        cost_usd=result["cost_usd"],
        cache_hit=result["cache_hits"] > 0,
    )
    return IngestResponse(latency_ms=t["ms"], **result)
