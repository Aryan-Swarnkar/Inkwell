from contextlib import AbstractAsyncContextManager
from typing import Protocol

from app.game.models import Room


class RoomStore(Protocol):
    """Interface for all live room state."""

    async def create(self, room: Room) -> None: ...

    async def get(self, code: str) -> Room | None: ...

    async def delete(self, code: str) -> None: ...

    async def list_codes(self) -> list[str]: ...

    def lock(self, code: str) -> AbstractAsyncContextManager[None]: ...
