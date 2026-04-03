"""
Shared test fixtures for integration tests.

Strategy: function-scoped engine + session per test. Avoids the asyncpg /
pytest-asyncio cross-loop issue that arises with session-scoped async fixtures.

Each test gets:
  - A fresh engine connected to the test DB
  - Tables created (idempotent — no-op if they already exist)
  - All rows truncated for a clean starting state
  - An AsyncSession to use in the test body

Requires TEST_DATABASE_URL in .env.local:
    TEST_DATABASE_URL=postgresql+asyncpg://federico@localhost:5432/brand_conflict_test
"""

import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import settings
from app.models import Base

_TRUNCATE_SQL = text(
    "TRUNCATE alertas, monitores, marcas, users, inpi_sync_runs RESTART IDENTITY CASCADE"
)


@pytest_asyncio.fixture
async def db() -> AsyncSession:
    """
    Yields an AsyncSession connected to the test DB.
    Tables are created once (idempotent), then all rows are wiped before
    yielding so each test starts with an empty database.
    """
    assert settings.test_database_url, (
        "TEST_DATABASE_URL must be set in .env.local to run integration tests"
    )
    engine = create_async_engine(settings.test_database_url, echo=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(_TRUNCATE_SQL)

    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session

    await engine.dispose()
