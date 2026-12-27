import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.game.models import Room
from app.services.game_runner import GameRunner
from app.store.memory import InMemoryRoomStore

CODE = "ABC234"


@pytest.mark.asyncio
async def test_runner_fires_callback_and_clears_active_task() -> None:
    store = InMemoryRoomStore()
    room = Room(code=CODE, host_sid="host", created_at=datetime.now(UTC))
    await store.create(room)
    runner = GameRunner(CODE, store)
    fired = asyncio.Event()

    async def callback() -> None:
        fired.set()

    runner.schedule(datetime.now(UTC) + timedelta(seconds=0.02), callback)
    assert runner.active_task_count == 1

    await asyncio.wait_for(fired.wait(), timeout=1.0)
    await asyncio.sleep(0)
    assert runner.active_task_count == 0
    await store.close()


@pytest.mark.asyncio
async def test_runner_callback_waits_for_room_lock() -> None:
    store = InMemoryRoomStore()
    room = Room(code=CODE, host_sid="host", created_at=datetime.now(UTC))
    await store.create(room)
    runner = GameRunner(CODE, store)
    fired = asyncio.Event()

    async def callback() -> None:
        fired.set()

    lock = store.lock(CODE)
    await lock.__aenter__()
    runner.schedule(datetime.now(UTC), callback)
    await asyncio.sleep(0.03)
    assert not fired.is_set()
    await lock.__aexit__(None, None, None)

    await asyncio.wait_for(fired.wait(), timeout=1.0)
    await runner.cancel_all()
    await store.close()


@pytest.mark.asyncio
async def test_reschedule_phase_change_and_cancel_all_leave_no_tasks() -> None:
    store = InMemoryRoomStore()
    room = Room(code=CODE, host_sid="host", created_at=datetime.now(UTC))
    await store.create(room)
    runner = GameRunner(CODE, store)

    async def callback() -> None:
        raise AssertionError("cancelled timers must not fire")

    now = datetime.now(UTC)
    runner.schedule(now + timedelta(seconds=5), callback)
    first = runner.phase_task
    assert first is not None
    runner.schedule(now + timedelta(seconds=6), callback)
    second = runner.phase_task
    assert second is not None and second is not first
    await asyncio.sleep(0)
    assert first.cancelled()
    assert runner.active_task_count == 1

    runner.cancel_phase()
    assert runner.active_task_count == 0
    await asyncio.sleep(0)
    assert second.cancelled()

    runner.schedule(now + timedelta(seconds=5), callback)
    third = runner.phase_task
    assert third is not None
    await runner.cancel_all()
    assert runner.active_task_count == 0
    assert third.cancelled()
    assert not any(
        task.get_name() == f"game-phase-{CODE}"
        for task in asyncio.all_tasks()
        if not task.done()
    )
    await store.close()
