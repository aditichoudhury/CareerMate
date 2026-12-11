"""Application settings. Everything comes from environment variables."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Local default is SQLite so tests/dev need no server. Production must use Postgres.
    database_url: str = f"sqlite:///{BASE_DIR / 'career_copilot.db'}"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    llm_dry_run: bool = False
    llm_max_retries: int = 3

    app_password: str = ""  # empty = auth disabled (local dev only)
    secret_key: str = "dev-only-change-me"
    token_ttl_seconds: int = 60 * 60 * 24 * 14
    # Cookie flags for the session cookie. Defaults suit a split deployment (static
    # frontend + API on a different subdomain, e.g. Render static site + Render web
    # service): SameSite=None lets the browser send the cookie cross-site, which
    # requires Secure=true (browsers drop None without it). For local HTTP-only dev,
    # override COOKIE_SECURE=false so the cookie is set over plain http://localhost.
    cookie_samesite: str = "none"
    cookie_secure: bool = True

    embedding_backend: str = "auto"  # auto | fastembed | hashing
    embedding_model: str = "BAAI/bge-small-en-v1.5"

    cors_origins: str = "*"
    interview_corpus_dir: str = str(BASE_DIR / "data" / "interview_corpus")

    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "career-copilot/1.0"

    @property
    def cors_list(self) -> list[str]:
        out = []
        for o in self.cors_origins.split(","):
            o = o.strip()
            if not o:
                continue
            # Accept a bare hostname (e.g. from a hosting provider's own env var) and
            # treat it as https:// — every origin in practice for this deployment.
            if not o.startswith("http://") and not o.startswith("https://"):
                o = "https://" + o
            out.append(o)
        return out

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    return Settings()
