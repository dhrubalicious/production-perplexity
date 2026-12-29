from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# config.py -> core -> app -> backend (adjust to .parent.parent if .env is inside app/)
BASE_DIR = Path(__file__).resolve().parents[2]


class Environment(StrEnum):
    LOCAL = "local"
    STAGING = "staging"
    PRODUCTION = "production"
    TEST = "test"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "production-perplexity"
    APP_ENV: Environment
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    ALLOWED_CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    # Database
    DATABASE_URL: SecretStr
    TEST_DATABASE_URL: SecretStr | None = None
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE: int = 1800
    DB_ECHO: bool = False

    # Google credentials
    GOOGLE_CLIENT_ID: str
    GOOGLE_CLIENT_SECRET: SecretStr
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/google/callback"

    # JWT credentials
    JWT_SECRET_KEY: SecretStr
    JWT_ALGORITHM: str = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # OAuth
    OAUTH_SESSION_SECRET: SecretStr
    GOOGLE_LOGIN_SUCCESS_URL: str = "http://localhost:8000/docs"

    # Frontend & cookie settings
    FRONTEND_BASE_URL: str = "http://localhost:5173"
    COOKIE_SAMESITE: str = "lax"
    COOKIE_SECURE: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
