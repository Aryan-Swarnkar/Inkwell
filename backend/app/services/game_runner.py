import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import UTC, datetime

from app.store.base import RoomStore

logger = logging.getLogger(__name__)

Clock = Callable[[], datetime]
TaskCallback = Callable[[], Awaitable[None]]


def utc_now() -> datetime:
    return datetime.now(UTC)


async def _cancel_task(task: asyncio.Task[None] | None) -> None:
    if task is None or task is asyncio.current_task():
        return
    if not task.done():
        task.cancel()
    with suppress(asyncio.CancelledError):
        await task


class GameRunner:
    """Owns the server-side per-room game timers."""

    def __init__(
        self,
        room_code: str,
        store: RoomStore,
        *,
        now: Clock = utc_now,
    ) -> None:
        self.room_code = room_code
        self._store = store
        self._now = now
        self._phase_task: asyncio.Task[None] | None = None
        self._phase_deadline: datetime | None = None

    @property
    def active_task_count(self) -> int:
        task = self._phase_task
        return 1 if task is not None and not task.done() else 0

    @property
    def phase_task(self) -> asyncio.Task[None] | None:
        return self._phase_task

    def schedule(self, deadline: datetime, callback: TaskCallback) -> None:
        """Replace the phase-deadline task with one that fires at deadline."""
        if (
            self._phase_task is not None
            and not self._phase_task.done()
            and self._phase_deadline == deadline
        ):
            return
        self.cancel_phase()
        self._phase_deadline = deadline
        delay = max(0.0, (deadline - self._now()).total_seconds())
        self._phase_task = asyncio.create_task(
            self._run_phase(delay, callback),
            name=f"game-phase-{self.room_code}",
        )

    def cancel_phase(self) -> None:
        task, self._phase_task = self._phase_task, None
        self._phase_deadline = None
        if task is not None and not task.done() and task is not asyncio.current_task():
            task.cancel()

    async def cancel_all(self) -> None:
        task, self._phase_task = self._phase_task, None
        self._phase_deadline = None
        await _cancel_task(task)

    async def _run_phase(self, delay: float, callback: TaskCallback) -> None:
        try:
            await asyncio.sleep(delay)
            if self._phase_task is not asyncio.current_task():
                return
            self._phase_task = None
            self._phase_deadline = None
            try:
                async with self._store.lock(self.room_code):
                    await callback()
            except KeyError:
                # The room was deleted before the timer fired.
                return
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Phase timer failed for room=%s.", self.room_code)
