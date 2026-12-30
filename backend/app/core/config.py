from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import EmailStr, PositiveInt, SecretStr, model_validator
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
    ALLOWED_CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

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
    JWT_ALGORITHM: Literal["HS256", "HS384", "HS512"] = "HS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: PositiveInt = 15
    REFRESH_TOKEN_EXPIRE_DAYS: PositiveInt = 7

    # OAuth
    OAUTH_SESSION_SECRET: SecretStr
    GOOGLE_LOGIN_SUCCESS_URL: str = "http://localhost:8000/docs"

    # Frontend & cookie settings
    FRONTEND_BASE_URL: str = "http://localhost:5173"
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    COOKIE_SECURE: bool = False
    REFRESH_COOKIE_NAME: str = "refresh_token"
    COOKIE_DOMAIN: str | None = None
    SMTP_HOST: str = "127.0.0.1"
    SMTP_PORT: PositiveInt = 1025
    SMTP_USER: str | None = None
    SMTP_PASSWORD: SecretStr | None = None
    SMTP_FROM: EmailStr = "no-reply@example.com"
    SMTP_STARTTLS: bool = False
    VERIFY_TTL_MINUTES: PositiveInt = 1440
    RESET_TTL_MINUTES: PositiveInt = 30
    LOGIN_MAX_FAILURES: PositiveInt = 5
    LOGIN_LOCK_MINUTES: PositiveInt = 15

    @model_validator(mode="after")
    def validate_auth(self) -> Self:
        if not self.JWT_SECRET_KEY.get_secret_value() or not self.OAUTH_SESSION_SECRET.get_secret_value():
            raise ValueError("Configure JWT and OAuth secrets")
        if self.COOKIE_SAMESITE == "none" and not self.COOKIE_SECURE:
            raise ValueError("SameSite=None requires secure cookies")
        if self.APP_ENV in (Environment.PRODUCTION, Environment.STAGING) and (not self.COOKIE_SECURE or not self.FRONTEND_BASE_URL.startswith("https://") or not self.SMTP_STARTTLS):
            raise ValueError("Enable secure cookies, HTTPS frontend and SMTP STARTTLS")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
