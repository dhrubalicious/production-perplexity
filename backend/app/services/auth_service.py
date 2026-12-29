import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError, ValidationFailedError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.email_token import EmailToken
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.repositories.email_token_repository import EmailTokenRepository
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.services import email_service

settings = get_settings()

DUMMY_PASSWORD_HASH = hash_password(generate_refresh_token())


def _utcnow_naive() -> datetime:
    """Return a naive UTC timestamp for MySQL."""
    return datetime.now(UTC).replace(tzinfo=None)


def _refresh_ttl_days() -> int:
    return settings.REFRESH_TOKEN_EXPIRE_DAYS


async def _lock_refresh_token(
    db: AsyncSession,
    token_hash: str,
) -> tuple[RefreshToken, User] | None:
    """Serialize refresh and logout operations for the same user."""

    user_id = await db.scalar(select(RefreshToken.user_id).where(RefreshToken.token_hash == token_hash))

    if user_id is None:
        return None

    # Lock the user first to serialize operations across token families.
    user = await db.get(
        User,
        user_id,
        with_for_update=True,
        populate_existing=True,
    )

    if user is None:
        return None

    stored = await RefreshTokenRepository(db).lock(user.id, token_hash)
    return (stored, user) if stored is not None else None


async def issue_token_pair(
    db: AsyncSession,
    user: User,
    *,
    user_agent: str | None = None,
    ip_address: str | None = None,
    family_id: uuid.UUID | None = None,
) -> tuple[str, str, RefreshToken]:
    """Create an access JWT and persist a hashed refresh token."""

    now = _utcnow_naive()

    access_token = create_access_token(str(user.id), user.role)
    raw_refresh = generate_refresh_token()

    token_kwargs: dict[str, object] = {
        "user_id": user.id,
        "token_hash": hash_refresh_token(raw_refresh),
        "expires_at": now + timedelta(days=_refresh_ttl_days()),
        "user_agent": user_agent[:512] if user_agent else None,
        "ip_address": ip_address[:45] if ip_address else None,
    }

    if family_id is not None:
        token_kwargs["family_id"] = family_id

    refresh_row = RefreshToken(**token_kwargs)

    db.add(refresh_row)
    await db.flush()

    return access_token, raw_refresh, refresh_row


async def register_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    full_name: str | None = None,
) -> User:
    """Register a new email/password user."""

    normalized_email = email.strip().lower()

    existing = await db.scalar(select(User.id).where(User.email == normalized_email))

    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    hashed_password = await run_in_threadpool(
        hash_password,
        password,
    )

    user = User(
        email=normalized_email,
        full_name=full_name.strip() if full_name else None,
        password_hash=hashed_password,
    )

    db.add(user)

    try:
        await db.flush()
        await db.refresh(user)
        await db.commit()

    except IntegrityError as exc:
        await db.rollback()

        # MySQL error 1062 indicates a duplicate key.
        if exc.orig.args and exc.orig.args[0] == 1062:
            existing = await db.scalar(select(User.id).where(User.email == normalized_email))

            if existing is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists.",
                ) from exc

        raise

    return user


async def login_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[str, str]:
    """Authenticate a user and issue an access/refresh token pair."""

    normalized_email = email.strip().lower()

    user = await db.scalar(select(User).where(User.email == normalized_email))

    stored_hash = user.password_hash if user is not None else None

    password_valid = await run_in_threadpool(
        verify_password,
        password,
        stored_hash or DUMMY_PASSWORD_HASH,
    )

    invalid = UnauthorizedError("Invalid email or password.")
    if user is None or stored_hash is None:
        raise invalid
    user = await db.get(User, user.id, with_for_update=True, populate_existing=True)
    now = _utcnow_naive()
    if user is None or not user.is_active or user.password_hash != stored_hash:
        raise invalid
    if user.locked_until and user.locked_until > now:
        raise invalid
    if user.locked_until:
        user.failed_login_count = 0
        user.locked_until = None
    if not password_valid:
        user.failed_login_count += 1
        if user.failed_login_count >= settings.LOGIN_MAX_FAILURES:
            user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
        await db.commit()
        raise invalid

    user.failed_login_count = 0
    user.last_login_at = _utcnow_naive()

    access_token, raw_refresh, _ = await issue_token_pair(
        db,
        user,
        user_agent=user_agent,
        ip_address=ip_address,
    )

    await db.commit()

    return access_token, raw_refresh


async def rotate_refresh_token(
    db: AsyncSession,
    *,
    raw_refresh_token: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[str, str]:
    """Rotate a refresh token and detect token reuse."""

    token_hash = hash_refresh_token(raw_refresh_token)

    result = await _lock_refresh_token(db, token_hash)

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    stored, user = result
    now = _utcnow_naive()

    # Reuse detection: revoke the entire compromised token family.
    if stored.revoked_at is not None:
        await RefreshTokenRepository(db).revoke(user.id, now, family_id=stored.family_id)

        # Commit before raising so the revocation is not rolled back.
        await db.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. Please log in again.",
        )

    if stored.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive.",
        )

    access_token, new_raw_refresh, new_row = await issue_token_pair(
        db,
        user,
        user_agent=user_agent,
        ip_address=ip_address,
        family_id=stored.family_id,
    )

    stored.revoked_at = now
    stored.replaced_by_id = new_row.id

    await db.commit()

    return access_token, new_raw_refresh


async def revoke_refresh_token(
    db: AsyncSession,
    *,
    raw_refresh_token: str,
) -> None:
    """Revoke the refresh-token family during logout."""

    token_hash = hash_refresh_token(raw_refresh_token)

    result = await _lock_refresh_token(db, token_hash)

    if result is None:
        return

    stored, _ = result

    await RefreshTokenRepository(db).revoke(stored.user_id, _utcnow_naive(), family_id=stored.family_id)

    await db.commit()


async def send_account_email(factory: async_sessionmaker[AsyncSession], email: str, purpose: email_service.Purpose, expected_user_id: uuid.UUID | None = None) -> None:
    """Run after response, independently of the request's database session."""
    try:
        async with factory() as db:
            user = await db.scalar(select(User).where(User.email == email.strip().lower()).with_for_update())
            if user is None or not user.is_active or (expected_user_id and user.id != expected_user_id):
                return
            if (purpose == "verify" and user.is_verified) or (purpose == "reset" and user.password_hash is None):
                return
            now = _utcnow_naive()
            raw = secrets.token_urlsafe(48)
            ttl = settings.VERIFY_TTL_MINUTES if purpose == "verify" else settings.RESET_TTL_MINUTES
            recipient = user.email
            await EmailTokenRepository(db).issue(user.id, purpose, hash_refresh_token(raw), now + timedelta(minutes=ttl), now)
            await db.commit()
        await email_service.send_email(recipient, purpose, raw)
    except Exception as exc:
        # Never include email addresses, tokens, SQL parameters or SMTP payloads.
        logging.getLogger(__name__).error("Account email failed (%s): %s", purpose, type(exc).__name__)


async def forgot_password(factory: async_sessionmaker[AsyncSession], email: str) -> None:
    await send_account_email(factory, email, "reset")


async def _consume_email_token(db: AsyncSession, raw: str, purpose: email_service.Purpose) -> User:
    digest = hash_refresh_token(raw)
    user_id = await db.scalar(select(EmailToken.user_id).where(EmailToken.token_hash == digest, EmailToken.purpose == purpose))
    invalid = ValidationFailedError("Invalid or expired link.")
    if user_id is None:
        raise invalid
    user = await db.get(User, user_id, with_for_update=True, populate_existing=True)
    if user is None or not user.is_active or not await EmailTokenRepository(db).consume(user_id, purpose, digest, _utcnow_naive()):
        raise invalid
    return user


async def verify_email(db: AsyncSession, token: str) -> None:
    user = await _consume_email_token(db, token, "verify")
    user.is_verified = True
    await db.commit()


async def _replace_password(db: AsyncSession, user: User, new_password: str) -> None:
    user.password_hash = await run_in_threadpool(hash_password, new_password)
    user.failed_login_count = 0
    user.locked_until = None
    now = _utcnow_naive()
    await EmailTokenRepository(db).invalidate(user.id, "reset", now)
    await RefreshTokenRepository(db).revoke(user.id, now)
    await db.commit()


async def reset_password(db: AsyncSession, token: str, new_password: str) -> None:
    user = await _consume_email_token(db, token, "reset")
    if user.password_hash is None:
        raise ValidationFailedError("Invalid or expired link.")
    user.is_verified = True
    await EmailTokenRepository(db).invalidate(user.id, "verify", _utcnow_naive())
    await _replace_password(db, user, new_password)


async def change_password(db: AsyncSession, user_id: uuid.UUID, current_password: str, new_password: str) -> None:
    user = await db.get(User, user_id, with_for_update=True, populate_existing=True)
    if user is None or not user.is_active or not user.password_hash or not await run_in_threadpool(verify_password, current_password, user.password_hash):
        raise UnauthorizedError("Incorrect current password.")
    if current_password == new_password:
        raise ValidationFailedError("Choose a different password.")
    await _replace_password(db, user, new_password)


async def logout_all(db: AsyncSession, user_id: uuid.UUID) -> None:
    user = await db.get(User, user_id, with_for_update=True, populate_existing=True)
    if user is None:
        raise UnauthorizedError()
    await RefreshTokenRepository(db).revoke(user.id, _utcnow_naive())
    await db.commit()
