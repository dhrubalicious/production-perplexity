from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)

settings = get_settings()


def test_hash_and_verify_password() -> None:
    plain = "SuperSecret123!"
    hashed = hash_password(plain)

    assert hashed != plain
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_create_and_decode_access_token() -> None:
    token = create_access_token("user-123")
    payload = decode_access_token(token)

    assert payload is not None
    assert payload["sub"] == "user-123"
    assert payload["type"] == "access"
    assert "iat" in payload
    assert "exp" in payload


def test_decode_invalid_token() -> None:
    assert decode_access_token("not.a.real.token") is None


def test_decode_wrong_type_token() -> None:
    now = datetime.now(UTC)
    fake_payload = {
        "sub": "user-123",
        "type": "refresh",
        "role": "user",
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    bad_token = jwt.encode(
        fake_payload,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM,
    )
    assert decode_access_token(bad_token) is None


def test_generate_and_hash_refresh_token() -> None:
    token_1 = generate_refresh_token()
    token_2 = generate_refresh_token()

    assert token_1 != token_2
    assert len(token_1) > 40

    hash_1 = hash_refresh_token(token_1)
    assert hash_1 == hash_refresh_token(token_1)
    assert hash_1 != hash_refresh_token(token_2)
    assert len(hash_1) == 64


def test_expiry_and_tamper() -> None:
    now = datetime.now(UTC)
    expired = jwt.encode(
        {"sub": "abc", "role": "user", "type": "access", "iat": now - timedelta(minutes=20), "exp": now - timedelta(minutes=1)},
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm=settings.JWT_ALGORITHM,
    )
    assert decode_access_token(expired) is None
    token = create_access_token("abc", "admin")
    assert decode_access_token(token)["role"] == "admin"
    header, body, signature = token.split(".")
    changed = ("B" if signature.startswith("A") else "A") + signature[1:]
    assert decode_access_token(f"{header}.{body}.{changed}") is None
