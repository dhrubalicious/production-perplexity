import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.repositories.user_repository import UserRepository


async def test_user_repository_crud_and_unique_email(
    db_session: AsyncSession,
) -> None:
    repo = UserRepository(db_session)
    user = User(email="dhrub@example.com", password_hash="hashed_secret")
    created = await repo.add(user)

    assert created.id is not None
    assert await repo.email_exists("DHRUB@example.com") is True

    fetched = await repo.get_by_email("dhrub@example.com")
    assert fetched is not None
    assert fetched.id == created.id

    duplicate = User(email="dhrub@example.com", password_hash="other_hash")
    with pytest.raises(IntegrityError):
        await repo.add(duplicate)
    await db_session.rollback()
