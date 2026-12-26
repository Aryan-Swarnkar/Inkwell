import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.user import User
from app.services.users import get_or_create_user


async def test_get_or_create_user_creates_once_and_is_idempotent(
    db_session: AsyncSession,
) -> None:
    first = await get_or_create_user(db_session, "clerk_123", "Pencil Pete")
    second = await get_or_create_user(db_session, "clerk_123", "Different Name")

    assert first.clerk_id == "clerk_123"
    assert first.display_name == "Pencil Pete"
    assert second.id == first.id
    assert second.display_name == "Pencil Pete"

    count = await db_session.scalar(
        select(func.count()).select_from(User).where(User.clerk_id == "clerk_123")
    )
    assert count == 1


async def test_unique_clerk_id_is_enforced(db_session: AsyncSession) -> None:
    db_session.add(User(clerk_id="clerk_duplicate", display_name=None))
    await db_session.flush()

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(User(clerk_id="clerk_duplicate", display_name=None))
            await db_session.flush()


async def test_updated_at_changes_on_update(db_session: AsyncSession) -> None:
    user = User(clerk_id="clerk_updated", display_name="Before")
    db_session.add(user)
    await db_session.flush()
    await db_session.refresh(user)
    original_updated_at = user.updated_at

    await asyncio.sleep(0.01)
    user.display_name = "After"
    await db_session.flush()
    await db_session.refresh(user)

    assert user.updated_at > original_updated_at


async def test_get_or_create_user_is_safe_under_concurrent_calls(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    clerk_id = f"clerk_{uuid4()}"

    async def create_user() -> User:
        async with session_factory() as session:
            user = await get_or_create_user(session, clerk_id, "Concurrent")
            await session.commit()
            return user

    users = await asyncio.gather(*(create_user() for _ in range(5)))

    assert len({user.id for user in users}) == 1
    async with session_factory() as session:
        count = await session.scalar(
            select(func.count()).select_from(User).where(User.clerk_id == clerk_id)
        )
    assert count == 1
