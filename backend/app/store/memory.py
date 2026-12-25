import asyncio
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass, field

from app.game.models import Room


@dataclass(slots=True)
class _RoomEntry:
    room: Room
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class InMemoryRoomStore:
    """Single-process room store. One asyncio lock per room serializes mutations."""

    def __init__(self) -> None:
        self._rooms: dict[str, _RoomEntry] = {}

    async def create(self, room: Room) -> None:
        if room.code in self._rooms:
            raise ValueError(f"Room {room.code!r} already exists.")
        self._rooms[room.code] = _RoomEntry(room=room)

    async def get(self, code: str) -> Room | None:
        entry = self._rooms.get(code)
        return entry.room if entry is not None else None

    async def delete(self, code: str) -> None:
        self._rooms.pop(code, None)

    async def list_codes(self) -> list[str]:
        return sorted(self._rooms)

    def lock(self, code: str) -> AbstractAsyncContextManager[None]:
        return self._lock_entry(code)

    @asynccontextmanager
    async def _lock_entry(self, code: str) -> AsyncIterator[None]:
        entry = self._rooms.get(code)
        if entry is None:
            raise KeyError(code)
        async with entry.lock:
            yield
