"""API key authentication dependency (Phase 4 — wired here early so /ingest is protected).

Why even a demo needs auth (ADR — Phase 4):
  * Without auth, anyone who finds the URL can spam the OpenAI embedding API at
    your expense. Rate limiting alone doesn't help if there are unlimited callers.
  * A static API key list is the simplest scheme that still demonstrates the concept.
    In production this becomes a DB lookup with per-key scopes and rate limit tiers.

Usage:
    @router.post("/ingest")
    def ingest(api_key: str = Depends(require_api_key)):
        ...
"""

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.config import settings

_header_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(api_key: str | None = Security(_header_scheme)) -> str:
    if not api_key or api_key not in settings.api_key_set:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key. Pass X-API-Key header.",
        )
    return api_key
