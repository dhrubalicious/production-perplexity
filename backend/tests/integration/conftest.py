from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.base import Base
from app.main import create_app
from app.services import email_service


@pytest.fixture
async def sessions() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    settings = get_settings()
    if not settings.TEST_DATABASE_URL:
        pytest.fail("Set TEST_DATABASE_URL to the migrated test database.")
    url = make_url(settings.TEST_DATABASE_URL.get_secret_value())
    memory = url.drivername == "sqlite+aiosqlite" and url.database == ":memory:"
    if not memory and (url.drivername != "mysql+asyncmy" or not (url.database or "").endswith("_test")):
        pytest.fail("Use a dedicated MySQL schema ending in _test.")
    if url.database == make_url(settings.DATABASE_URL.get_secret_value()).database:
        pytest.fail("Test and app database names must differ.")
    engine = create_async_engine(url)
    if memory:

        @event.listens_for(engine.sync_engine, "connect")
        def setup_sqlite(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            if memory:
                await connection.exec_driver_sql("BEGIN")
            try:
                yield async_sessionmaker(connection, expire_on_commit=False, autoflush=False, join_transaction_mode="create_savepoint")
            finally:
                if transaction.is_active:
                    await transaction.rollback()
    finally:
        await engine.dispose()


@pytest.fixture
async def db_session(sessions) -> AsyncIterator[AsyncSession]:
    async with sessions() as session:
        yield session


@pytest.fixture
def mail(monkeypatch):
    sender = AsyncMock()
    monkeypatch.setattr(email_service, "send_email", sender)
    return sender


@pytest.fixture
def api_application(sessions, mail):
    app = create_app()
    app.state.session_factory = sessions
    return app


@pytest.fixture
async def api(api_application) -> AsyncIterator[AsyncClient]:
    app = api_application
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client:
        yield client
