import asyncio
from datetime import UTC, datetime

import pytest

from app.game.models import Player, Room
from app.store.memory import InMemoryRoomStore


def _room(code: str = "ABCD") -> Room:
    return Room(
        code=code,
        created_at=datetime.now(UTC),
        players={"sid-1": Player(sid="sid-1", nickname="Pencil Pete")},
    )


@pytest.mark.asyncio
async def test_create_get_list_and_delete() -> None:
    store = InMemoryRoomStore()
    room = _room("ABCD")

    await store.create(room)
    await store.create(_room("EFGH"))

    assert await store.get("ABCD") is room
    assert await store.get("ZZZZ") is None
    assert await store.list_codes() == ["ABCD", "EFGH"]

    await store.delete("ABCD")
    assert await store.get("ABCD") is None
    assert await store.list_codes() == ["EFGH"]

    await store.delete("MISSING")


@pytest.mark.asyncio
async def test_create_rejects_duplicate_code() -> None:
    store = InMemoryRoomStore()
    await store.create(_room("ABCD"))

    with pytest.raises(ValueError, match="already exists"):
        await store.create(_room("ABCD"))


@pytest.mark.asyncio
async def test_lock_rejects_unknown_room() -> None:
    store = InMemoryRoomStore()

    with pytest.raises(KeyError):
        async with store.lock("MISSING"):
            pass


@pytest.mark.asyncio
async def test_concurrent_mutations_on_same_room_are_serialized() -> None:
    store = InMemoryRoomStore()
    await store.create(_room("ABCD"))
    events: list[str] = []
    first_started = asyncio.Event()
    release_first = asyncio.Event()

    async def first_mutation() -> None:
        async with store.lock("ABCD"):
            events.append("first-start")
            first_started.set()
            await release_first.wait()
            events.append("first-end")

    async def second_mutation() -> None:
        await first_started.wait()
        async with store.lock("ABCD"):
            events.append("second-start")

    first_task = asyncio.create_task(first_mutation())
    second_task = asyncio.create_task(second_mutation())

    await first_started.wait()
    await asyncio.sleep(0.02)
    assert events == ["first-start"]

    release_first.set()
    await asyncio.gather(first_task, second_task)

    assert events == ["first-start", "first-end", "second-start"]
