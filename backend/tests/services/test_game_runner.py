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


@pytest.mark.asyncio
async def test_runner_runs_hint_tasks_and_waits_for_room_lock() -> None:
    store = InMemoryRoomStore()
    room = Room(code=CODE, host_sid="host", created_at=datetime.now(UTC))
    await store.create(room)
    runner = GameRunner(CODE, store)
    fired = asyncio.Event()
    count = 0

    async def callback() -> None:
        nonlocal count
        count += 1
        if count == 2:
            fired.set()

    lock = store.lock(CODE)
    await lock.__aenter__()
    now = datetime.now(UTC)
    runner.schedule_hints([now, now + timedelta(seconds=0.03)], callback)
    assert runner.hint_task_count == 2
    assert runner.active_task_count == 2
    await asyncio.sleep(0.03)
    assert not fired.is_set()
    await lock.__aexit__(None, None, None)

    await asyncio.wait_for(fired.wait(), timeout=1.0)
    await asyncio.sleep(0)
    assert count == 2
    assert runner.hint_task_count == 0
    assert runner.active_task_count == 0
    await store.close()


@pytest.mark.asyncio
async def test_runner_reschedule_hints_keeps_valid_and_cancels_removed() -> None:
    store = InMemoryRoomStore()
    room = Room(code=CODE, host_sid="host", created_at=datetime.now(UTC))
    await store.create(room)
    runner = GameRunner(CODE, store)

    async def callback() -> None:
        raise AssertionError("cancelled hint timers must not fire")

    now = datetime.now(UTC)
    first_deadline = now + timedelta(seconds=5)
    removed_deadline = now + timedelta(seconds=6)
    added_deadline = now + timedelta(seconds=7)
    runner.schedule_hints([first_deadline, removed_deadline], callback)
    initial_tasks = runner.hint_tasks
    assert len(initial_tasks) == 2
    first_task, removed_task = initial_tasks

    runner.schedule_hints([first_deadline, added_deadline], callback)
    rescheduled_tasks = runner.hint_tasks
    assert len(rescheduled_tasks) == 2
    assert first_task in rescheduled_tasks
    await asyncio.sleep(0)
    assert removed_task.cancelled()
    assert not first_task.cancelled()

    runner.cancel_hints()
    assert runner.hint_task_count == 0
    await asyncio.sleep(0)
    assert all(task.cancelled() for task in rescheduled_tasks)

    runner.schedule(now + timedelta(seconds=5), callback)
    runner.schedule_hints([first_deadline], callback)
    assert runner.active_task_count == 2
    await runner.cancel_all()
    assert runner.active_task_count == 0
    await asyncio.sleep(0)
    assert not any(
        task.get_name() in {f"game-phase-{CODE}", f"game-hint-{CODE}"}
        for task in asyncio.all_tasks()
        if not task.done()
    )
    await store.close()
