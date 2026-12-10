"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve repository root so .env and uploads work regardless of cwd
ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Central configuration object for the FastAPI backend."""

    APP_NAME: str = "QR Code and Digital Business Card Generator"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    BACKEND_BASE_URL: str = "http://127.0.0.1:8000"
    FRONTEND_BASE_URL: str = "http://localhost:8501"
    CORS_ORIGINS: str = "http://localhost:8501,http://127.0.0.1:8501"
    RENDER_EXTERNAL_URL: str = ""

    # Supports MySQL (mysql+pymysql://...) in production and SQLite for quick local runs
    DATABASE_URL: str = f"sqlite:///{(ROOT_DIR / 'qr_card_dev.db').as_posix()}"

    JWT_SECRET_KEY: str = "dev-secret-change-in-production-min-32-chars"
    JWT_REFRESH_SECRET_KEY: str = "dev-refresh-secret-change-in-production-32"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    REMEMBER_ME_REFRESH_DAYS: int = 30

    UPLOAD_DIR: str = str(ROOT_DIR / "uploads")
    MAX_UPLOAD_MB: int = 5

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@qrcardgenerator.local"

    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    AI_PROVIDER: str = "auto"

    SEED_SUPERADMIN_EMAIL: str = ""
    SEED_SUPERADMIN_PASSWORD: str = ""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def effective_backend_url(self) -> str:
        url = self.BACKEND_BASE_URL.strip().rstrip("/")
        if ("127.0.0.1" in url or "localhost" in url) and self.RENDER_EXTERNAL_URL.strip():
            return self.RENDER_EXTERNAL_URL.strip().rstrip("/")
        return url

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def normalized_database_url(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
