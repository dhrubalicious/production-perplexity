import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.core.config import get_settings

settings = get_settings()

passwordhash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """password hashing function"""
    return passwordhash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return passwordhash.verify(plain_password, hashed_password)


def create_access_token(subject: str, role: str = "user") -> str:

    now = datetime.now(UTC)
    payload = {
        "sub": subject,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }

    return jwt.encode(payload, settings.JWT_SECRET_KEY.get_secret_value(), algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.JWT_SECRET_KEY.get_secret_value(),
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "exp", "iat", "type", "role"]},
        )

        if payload.get("type") != "access" or payload.get("role") not in ("user", "admin"):
            return None
        return payload

    except (InvalidTokenError, ValueError, TypeError, OverflowError):
        return None


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(64)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
