"""
Shared fixtures for the SSO test suite.

Uses an in-memory SQLite database with async sessions so that SSO service
classes can be tested without a running server.
"""
import os
import pytest
import pytest_asyncio

# Force test DB URL before anything imports app modules
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("AUTH_ENABLED", "true")

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base


@pytest_asyncio.fixture
async def db_session():
    """
    Yields an async SQLAlchemy session backed by an in-memory SQLite database.
    All SSO + auth tables are created fresh for each test.
    """
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()
