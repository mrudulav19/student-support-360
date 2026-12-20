import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"

_API_SUFFIX = re.compile(r"/(rest|auth|storage|realtime|functions)/v1/?.*$")


def normalize_supabase_url(value: str) -> str:
    """Accepts the project URL even when pasted with an API path such as /rest/v1/."""
    url = value.strip().rstrip("/")
    url = _API_SUFFIX.sub("", url).rstrip("/")
    if not re.match(r"^https?://[^/\s]+$", url):
        raise ValueError(
            f"SUPABASE_URL should look like https://<project-ref>.supabase.co (got {value!r})"
        )
    return url


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables or backend/.env."""

    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    environment: str = "development"
    supabase_url: str = Field(..., description="https://<project-ref>.supabase.co")
    # Only needed for projects still signing tokens with the legacy HS256 secret.
    supabase_jwt_secret: str | None = None
    jwt_audience: str = "authenticated"
    database_url: str = Field(..., description="Postgres connection string (Supabase pooler)")
    # Comma-separated list in the environment, e.g. "http://localhost:5173,https://app.example.com"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]

    @field_validator("supabase_url")
    @classmethod
    def clean_supabase_url(cls, value: str) -> str:
        return normalize_supabase_url(value)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip().startswith("["):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def jwt_issuer(self) -> str:
        return f"{self.supabase_url}/auth/v1"

    @property
    def jwks_url(self) -> str:
        return f"{self.supabase_url}/auth/v1/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
