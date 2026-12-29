import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User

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

    stored = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update().execution_options(populate_existing=True))

    if stored is None:
        return None

    return stored, user


async def _revoke_token_family(
    db: AsyncSession,
    family_id: uuid.UUID,
    now: datetime,
) -> None:
    """Revoke all unrevoked refresh tokens in a session family."""

    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.family_id == family_id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )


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

    access_token = create_access_token(str(user.id))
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

    if user is None or stored_hash is None or not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Re-read the user under a lock before issuing credentials.
    user = await db.get(
        User,
        user.id,
        with_for_update=True,
        populate_existing=True,
    )

    if user is None or user.password_hash != stored_hash:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )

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
        await _revoke_token_family(
            db,
            stored.family_id,
            now,
        )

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

    await _revoke_token_family(
        db,
        stored.family_id,
        _utcnow_naive(),
    )

    await db.commit()
