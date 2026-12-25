import os
from collections.abc import AsyncIterator, Iterator

import pytest
import pytest_asyncio
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

TEST_SESSION_SECRET = "test-session-secret-with-plenty-of-entropy-1234567890"
TEST_CLERK_ISSUER = "https://clerk.example.test"
TEST_CLERK_JWKS_URL = "https://clerk.example.test/.well-known/jwks.json"
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://inkwell:inkwell@127.0.0.1:5432/inkwell_test",
)

# app.main builds the default app at import time; keep tests independent of a
# local backend/.env file.
os.environ.setdefault("SESSION_SECRET", TEST_SESSION_SECRET)
os.environ.setdefault("CLERK_ISSUER", TEST_CLERK_ISSUER)
os.environ.setdefault("CLERK_JWKS_URL", TEST_CLERK_JWKS_URL)
os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(
        session_secret=SecretStr(TEST_SESSION_SECRET),
        clerk_jwks_url=TEST_CLERK_JWKS_URL,
        clerk_issuer=TEST_CLERK_ISSUER,
        database_url=SecretStr(TEST_DATABASE_URL),
        allowed_origins="http://localhost:3000, http://127.0.0.1:3000",
        env="test",
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest_asyncio.fixture
async def db_engine() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    try:
        yield engine
    finally:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with db_engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()


@pytest_asyncio.fixture
async def session_factory(
    db_engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(db_engine, expire_on_commit=False)
