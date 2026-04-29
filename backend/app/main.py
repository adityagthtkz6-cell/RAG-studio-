"""FastAPI entrypoint.

Currently exposes only /health. /ingest, /query, /metrics are added in later phases
so each phase boots and is verifiable on its own.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.cache.redis_client import ping as redis_ping
from app.config import settings
from app.db.supabase import get_supabase
from app.routers import ingest, query, metrics

app = FastAPI(
    title="RAG Intelligence Platform",
    version="0.1.0",
    description="Production-style RAG with full observability.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tightened to dashboard origin in Phase 5
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(ingest.router)
app.include_router(query.router)
app.include_router(metrics.router)


@app.get("/health")
def health() -> dict:
    """Liveness + dependency check.

    Returns 200 even on dependency failure but reports per-component status,
    so a load balancer can keep the pod alive while the dashboard surfaces
    the actual problem to a human.
    """
    redis_ok = redis_ping()
    try:
        # cheap query: just count rows we can see
        get_supabase().table("documents").select("id", count="exact").limit(1).execute()
        supabase_ok = True
    except Exception:
        supabase_ok = False

    return {
        "status": "ok",
        "env": settings.app_env,
        "components": {"redis": redis_ok, "supabase": supabase_ok},
    }
