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


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
