"""Typed configuration loaded from environment variables.

Why a settings object instead of os.getenv() everywhere:
  * Single source of truth — every module imports `settings` and gets the same view.
  * Fails loudly at startup when a required secret is missing, instead of mid-request.
  * Pydantic coerces types (int, float) so we never accidentally compare strings.
"""

from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Supabase
    supabase_url: str = Field(..., description="Supabase project URL")
    supabase_service_role_key: str = Field(..., description="Server-only service role key")
    supabase_anon_key: str = Field("", description="Anon key (browser-safe)")

    # Redis
    redis_url: str = Field("redis://localhost:6379/0")

    # OpenAI
    openai_api_key: str = Field(..., description="OpenAI API key")
    openai_embedding_model: str = Field("text-embedding-3-small")
    openai_chat_model: str = Field("gpt-4o-mini")

    # App
    app_env: str = Field("dev")
    api_keys: str = Field("demo-key-local", description="Comma-separated accepted API keys")

    # Rate limiting
    rate_limit_requests: int = Field(60)
    rate_limit_window_seconds: int = Field(60)

    # Chunking
    chunk_size_tokens: int = Field(800)
    chunk_overlap_tokens: int = Field(120)

    # Cost (USD per 1M tokens)
    cost_embedding_per_mtok: float = Field(0.02)
    cost_chat_input_per_mtok: float = Field(0.15)
    cost_chat_output_per_mtok: float = Field(0.60)

    @field_validator("chunk_overlap_tokens")
    @classmethod
    def overlap_must_be_smaller_than_chunk(cls, v: int, info) -> int:
        size = info.data.get("chunk_size_tokens", 800)
        if v >= size:
            raise ValueError("CHUNK_OVERLAP_TOKENS must be < CHUNK_SIZE_TOKENS")
        return v

    @property
    def api_key_set(self) -> List[str]:
        return [k.strip() for k in self.api_keys.split(",") if k.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
