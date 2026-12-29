from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.refresh_token import RefreshToken


class RefreshTokenRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def lock(self, user_id: UUID, digest: str) -> RefreshToken | None:
        return await self.db.scalar(select(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.token_hash == digest).with_for_update().execution_options(populate_existing=True))

    async def revoke(self, user_id: UUID, now: datetime, *, family_id: UUID | None = None) -> None:
        stmt = update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        if family_id is not None:
            stmt = stmt.where(RefreshToken.family_id == family_id)
        await self.db.execute(stmt.values(revoked_at=now))
