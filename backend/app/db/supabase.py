"""Supabase client wrapper.

The backend always uses the service role key. RLS still applies to the dashboard
(which uses the anon key + Supabase Auth), but the backend is a trusted server
that needs to write to api_logs and chunks regardless of the requesting user.
"""

from functools import lru_cache

from supabase import Client, create_client

from app.config import settings


@lru_cache(maxsize=1)
def get_supabase() -> Client:
    return create_client(settings.supabase_url, settings.supabase_service_role_key)
