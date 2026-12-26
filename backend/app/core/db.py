import asyncio
from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings

# Reserve part of the health-check deadline for session cleanup so a hung
# query cannot consume the whole budget and leave close() unbounded.
HEALTH_CHECK_CLEANUP_RESERVE = 0.2


def create_db_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        settings.database_url.get_secret_value(),
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        echo=settings.db_echo,
        pool_pre_ping=True,
        connect_args={"command_timeout": settings.db_command_timeout_seconds},
    )


def create_session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    session_factory: async_sessionmaker[AsyncSession] = (
        request.app.state.session_factory
    )
    async with session_factory() as session:
        yield session


async def ping_database(session: AsyncSession) -> None:
    await session.execute(text("SELECT 1"))


async def check_database(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    command_timeout: float,
    health_timeout: float,
) -> None:
    operation_timeout = min(
        command_timeout,
        health_timeout * (1 - HEALTH_CHECK_CLEANUP_RESERVE),
    )
    async with asyncio.timeout(health_timeout):
        async with session_factory() as session:
            async with asyncio.timeout(operation_timeout):
                await ping_database(session)
