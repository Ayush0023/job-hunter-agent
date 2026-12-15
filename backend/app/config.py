"""App settings, read from environment variables or a .env file.

Nothing secret is written in code. Copy .env.example to .env and fill in your own key.
"""
import os
from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Job Hunter Agent"
    # SQLite works out of the box. For PostgreSQL use e.g.
    # postgresql+psycopg://user:password@localhost:5432/jobhunter
    database_url: str = "sqlite:///./data/jobhunter.db"
    chroma_dir: str = "./data/chroma"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # LLM provider: auto | gemini | groq | pollinations | ollama | offline (no AI, template drafts) | fake (tests)
    # auto (default) tries, per request: Groq (if GROQ_API_KEY is set) -> Gemini (if GEMINI_API_KEY is set)
    # -> Pollinations (free, no key) -> offline rule-based answers. Any failure (bad key, quota,
    # timeout, outage, unreadable answer) moves on to the next, so the app never stops working.
    llm_provider: Literal["auto", "gemini", "groq", "pollinations", "ollama", "offline", "fake"] = "auto"
    llm_model: str = ""  # empty = provider default
    llm_timeout_seconds: float = 15.0
    # After an AI failure, skip the AI for this many seconds and answer offline straight away.
    llm_cooldown_seconds: float = 60.0
    llm_temperature: float = 0.4

    gemini_api_key: str = ""
    groq_api_key: str = ""
    pollinations_enabled: bool = True  # used by auto; set false to skip it
    pollinations_api_key: str = ""  # optional; without it the free public endpoint is used
    pollinations_timeout_seconds: float = 15.0
    ollama_base_url: str = "http://localhost:11434"

    # Embeddings: local (free, offline, no key) | gemini
    embedding_provider: Literal["local", "gemini"] = "local"
    embedding_model: str = ""

    max_upload_mb: int = 5

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, v: str) -> str:
        """Accept plain postgres URLs as Neon/Render give them (postgresql://...?sslmode=require)
        by pointing SQLAlchemy at the installed psycopg 3 driver."""
        for prefix in ("postgresql://", "postgres://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()  # set by Render automatically
        if render_host and f"https://{render_host}" not in origins:
            origins.append(f"https://{render_host}")
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
