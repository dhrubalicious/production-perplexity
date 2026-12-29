from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.user import User
from app.schemas.user import ProfileUpdate


async def get_profile(db: AsyncSession, user_id: UUID, *, for_update: bool = False) -> User:
    user = await db.get(User, user_id, with_for_update=for_update, populate_existing=True)
    if user is None or not user.is_active:
        raise NotFoundError()
    if for_update and not user.is_verified:
        raise ForbiddenError("Verify your email first.")
    return user


async def update_profile(db: AsyncSession, user_id: UUID, payload: ProfileUpdate) -> User:
    user = await get_profile(db, user_id, for_update=True)
    if "full_name" in payload.model_fields_set:
        user.full_name = payload.full_name
    if "avatar_url" in payload.model_fields_set:
        user.avatar_url = str(payload.avatar_url) if payload.avatar_url else None
    await db.commit()
    return user


async def delete_account(db: AsyncSession, user_id: UUID) -> None:
    user = await get_profile(db, user_id, for_update=True)
    await db.delete(user)
    await db.commit()
