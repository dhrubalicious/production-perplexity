from datetime import UTC, datetime
from typing import Any

from email_validator import EmailNotValidError, validate_email
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.oauth_account import OAuthAccount
from app.models.user import User
from app.services.auth_service import issue_token_pair


async def login_with_google(
    db: AsyncSession,
    *,
    claims: dict[str, Any],
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[str, str]:
    """Authenticate a user using validated Google OIDC claims."""

    subject = claims.get("sub")
    email = claims.get("email")

    if not isinstance(subject, str) or not subject or len(subject) > 255 or not subject.isascii() or not isinstance(email, str) or claims.get("email_verified") is not True:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google account information.",
        )

    try:
        normalized_email = validate_email(
            email,
            check_deliverability=False,
        ).normalized.lower()
    except EmailNotValidError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google email address.",
        ) from exc

    if len(normalized_email) > 255:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google email address.",
        )

    name = claims.get("name")
    picture = claims.get("picture")

    full_name = name.strip()[:200] if isinstance(name, str) else None

    avatar_url = picture if isinstance(picture, str) and picture.startswith("https://") and len(picture) <= 500 else None

    # Google is authoritative for Gmail and Workspace addresses.
    email_authoritative = normalized_email.endswith("@gmail.com") or bool(claims.get("hd"))

    try:
        account = await db.scalar(
            select(OAuthAccount).where(
                OAuthAccount.provider == "google",
                OAuthAccount.provider_user_id == subject,
            )
        )

        if account is not None:
            # Do not rely on MySQL's case-insensitive collation
            # when comparing external identity identifiers.
            if account.provider_user_id != subject:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid Google account identity.",
                )

            user = await db.get(
                User,
                account.user_id,
                with_for_update=True,
                populate_existing=True,
            )

            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User account not found.",
                )

            account.provider_email = normalized_email

        else:
            existing = await db.scalar(select(User.id).where(User.email == normalized_email))

            if existing is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=("An account with this email already exists. Please use your original login method."),
                )

            user = User(
                email=normalized_email,
                full_name=full_name,
                avatar_url=avatar_url,
                password_hash=None,
                is_verified=email_authoritative,
            )

            db.add(user)
            await db.flush()

            account = OAuthAccount(
                user_id=user.id,
                provider="google",
                provider_user_id=subject,
                provider_email=normalized_email,
            )

            db.add(account)

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive.",
            )

        user.last_login_at = datetime.now(UTC).replace(tzinfo=None)

        access_token, raw_refresh, _ = await issue_token_pair(
            db,
            user,
            user_agent=user_agent,
            ip_address=ip_address,
        )

        await db.commit()

    except IntegrityError as exc:
        await db.rollback()

        if exc.orig.args and exc.orig.args[0] == 1062:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Account already exists. Please try signing in again.",
            ) from exc

        raise

    return access_token, raw_refresh
