from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_or_create_user(
    session: AsyncSession,
    clerk_id: str,
    display_name: str | None,
) -> User:
    """Return the user for a Clerk id, creating it once if needed.

    Concurrent callers can both miss the select and try to insert. The insert
    runs in a savepoint so a unique violation only rolls back that attempt, and
    the winner's committed row is returned by the follow-up select.
    """
    existing = await session.scalar(select(User).where(User.clerk_id == clerk_id))
    if existing is not None:
        return existing

    try:
        async with session.begin_nested():
            user = User(clerk_id=clerk_id, display_name=display_name)
            session.add(user)
            await session.flush()
        return user
    except IntegrityError:
        existing = await session.scalar(select(User).where(User.clerk_id == clerk_id))
        if existing is None:
            raise
        return existing
