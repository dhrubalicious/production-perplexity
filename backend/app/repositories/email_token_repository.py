from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_token import EmailToken


class EmailTokenRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def invalidate(self, user_id: UUID, purpose: str, now: datetime) -> None:
        await self.db.execute(update(EmailToken).where(EmailToken.user_id == user_id, EmailToken.purpose == purpose, EmailToken.used_at.is_(None)).values(used_at=now))

    async def issue(self, user_id: UUID, purpose: str, digest: str, expires_at: datetime, now: datetime) -> None:
        await self.invalidate(user_id, purpose, now)
        self.db.add(EmailToken(user_id=user_id, purpose=purpose, token_hash=digest, expires_at=expires_at))

    async def consume(self, user_id: UUID, purpose: str, digest: str, now: datetime) -> bool:
        # The service already holds the user lock.
        row = await self.db.scalar(
            select(EmailToken)
            .where(
                EmailToken.user_id == user_id,
                EmailToken.purpose == purpose,
                EmailToken.token_hash == digest,
                EmailToken.used_at.is_(None),
                EmailToken.expires_at > now,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None:
            return False
        row.used_at = now
        await self.db.flush()
        return True
