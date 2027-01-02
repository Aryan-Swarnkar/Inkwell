import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence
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
        self._hint_tasks: dict[datetime, asyncio.Task[None]] = {}

    @property
    def active_task_count(self) -> int:
        phase_active = self._phase_task is not None and not self._phase_task.done()
        return (1 if phase_active else 0) + self.hint_task_count

    @property
    def hint_task_count(self) -> int:
        return sum(1 for task in self._hint_tasks.values() if not task.done())

    @property
    def hint_tasks(self) -> list[asyncio.Task[None]]:
        return list(self._hint_tasks.values())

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

    def schedule_hints(
        self,
        deadlines: Sequence[datetime],
        callback: TaskCallback,
    ) -> None:
        """Make the hint tasks match deadlines, keeping still-valid ones."""
        wanted = set(deadlines)
        kept: dict[datetime, asyncio.Task[None]] = {}
        for deadline, task in self._hint_tasks.items():
            if deadline in wanted and not task.done():
                kept[deadline] = task
            elif not task.done() and task is not asyncio.current_task():
                task.cancel()
        self._hint_tasks = {}
        for deadline in deadlines:
            if deadline in self._hint_tasks:
                continue
            existing = kept.get(deadline)
            if existing is not None:
                self._hint_tasks[deadline] = existing
                continue
            delay = max(0.0, (deadline - self._now()).total_seconds())
            task = asyncio.create_task(
                self._run_hint(deadline, delay, callback),
                name=f"game-hint-{self.room_code}",
            )
            self._hint_tasks[deadline] = task

    def cancel_phase(self) -> None:
        task, self._phase_task = self._phase_task, None
        self._phase_deadline = None
        if task is not None and not task.done() and task is not asyncio.current_task():
            task.cancel()

    def cancel_hints(self) -> None:
        tasks = list(self._hint_tasks.values())
        self._hint_tasks = {}
        current = asyncio.current_task()
        for task in tasks:
            if not task.done() and task is not current:
                task.cancel()

    async def cancel_all(self) -> None:
        task, self._phase_task = self._phase_task, None
        self._phase_deadline = None
        hint_tasks = list(self._hint_tasks.values())
        self._hint_tasks = {}
        await _cancel_task(task)
        for hint_task in hint_tasks:
            await _cancel_task(hint_task)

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

    async def _run_hint(
        self,
        deadline: datetime,
        delay: float,
        callback: TaskCallback,
    ) -> None:
        try:
            await asyncio.sleep(delay)
            if self._hint_tasks.get(deadline) is not asyncio.current_task():
                return
            self._hint_tasks.pop(deadline, None)
            try:
                async with self._store.lock(self.room_code):
                    await callback()
            except KeyError:
                # The room was deleted before the timer fired.
                return
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Hint timer failed for room=%s.", self.room_code)
