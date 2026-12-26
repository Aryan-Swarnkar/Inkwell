import asyncio
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager, suppress
from dataclasses import dataclass, field

from app.game.models import Room


@dataclass(slots=True)
class _RoomEntry:
    room: Room
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    delete_task: asyncio.Task[None] | None = None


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
        entry = self._rooms.pop(code, None)
        if entry is None:
            return
        await _cancel_task(entry.delete_task, exclude=asyncio.current_task())

    async def list_codes(self) -> list[str]:
        return sorted(self._rooms)

    def lock(self, code: str) -> AbstractAsyncContextManager[None]:
        return self._lock_entry(code)

    async def schedule_delete(self, code: str, delay_seconds: float) -> None:
        entry = self._rooms.get(code)
        if entry is None:
            return
        await _cancel_task(entry.delete_task, exclude=asyncio.current_task())
        entry.delete_task = asyncio.create_task(self._delete_after(code, delay_seconds))

    async def cancel_delete(self, code: str) -> None:
        entry = self._rooms.get(code)
        if entry is None:
            return
        await _cancel_task(entry.delete_task, exclude=asyncio.current_task())
        entry.delete_task = None

    async def close(self) -> None:
        entries = list(self._rooms.values())
        self._rooms.clear()
        tasks: list[asyncio.Task[None]] = []
        for entry in entries:
            task = entry.delete_task
            entry.delete_task = None
            if task is not None and not task.done():
                task.cancel()
                tasks.append(task)
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    @asynccontextmanager
    async def _lock_entry(self, code: str) -> AsyncIterator[None]:
        entry = self._rooms.get(code)
        if entry is None:
            raise KeyError(code)
        async with entry.lock:
            yield

    async def _delete_after(self, code: str, delay_seconds: float) -> None:
        try:
            await asyncio.sleep(delay_seconds)
            async with self.lock(code):
                room = await self.get(code)
                if room is None:
                    return
                if room.players:
                    entry = self._rooms.get(code)
                    if (
                        entry is not None
                        and entry.delete_task is asyncio.current_task()
                    ):
                        entry.delete_task = None
                    return
                await self.delete(code)
        except KeyError:
            return


async def _cancel_task(
    task: asyncio.Task[None] | None,
    *,
    exclude: asyncio.Task[object] | None,
) -> None:
    if task is None or task is exclude or task is asyncio.current_task():
        return
    if task.done():
        return
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
