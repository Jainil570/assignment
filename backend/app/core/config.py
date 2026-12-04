"""Application settings, loaded from environment variables and an optional .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_DIR / ".env"),
        extra="ignore",
    )

    anthropic_api_key: str | None = None
    # auto: use Anthropic when an API key is configured, otherwise the mock provider.
    recon_llm_provider: str = "auto"  # auto | anthropic | mock
    recon_model: str = "claude-opus-5-5"
    recon_knowledge_dir: Path = REPO_ROOT / "knowledge"
    recon_db_path: Path = BACKEND_DIR / "data" / "recon.db"
    recon_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.recon_cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
