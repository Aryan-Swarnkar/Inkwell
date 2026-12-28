import asyncio
import random
from datetime import UTC, datetime, timedelta

import pytest

from app.game import engine
from app.game.errors import WrongPhaseError
from app.game.lobby import LobbyNotHostError
from app.game.models import Player, Room
from app.game.settings import RoomSettings
from app.game.words import set_builtin_words
from app.services.game import GameService
from app.store.memory import InMemoryRoomStore
from app.ws.manager import ConnectionManager

CODE = "ABC234"
BASE = datetime(2026, 1, 1, tzinfo=UTC)
POOL = [
    "apple",
    "banana",
    "cherry",
    "dragon",
    "eagle",
    "forest",
    "garden",
    "harbor",
    "island",
    "jungle",
]


def _room(*sids: str, rounds: int = 2) -> Room:
    return Room(
        code=CODE,
        host_sid=sids[0],
        created_at=BASE,
        players={
            sid: Player(
                sid=sid,
                nickname=sid.title(),
                joined_at=BASE + timedelta(seconds=index),
            )
            for index, sid in enumerate(sids)
        },
        settings=RoomSettings(rounds=rounds),
    )


@pytest.mark.asyncio
async def test_start_game_rejects_non_host_and_schedules_cancellable_timer() -> None:
    set_builtin_words(POOL)
    store = InMemoryRoomStore()
    room = _room("host", "guest")
    await store.create(room)
    service = GameService(
        store,
        ConnectionManager(),
        now=lambda: BASE,
        rng_factory=lambda: random.Random(4),
    )

    with pytest.raises(LobbyNotHostError) as exc_info:
        await service.start_game(CODE, "guest")
    assert exc_info.value.code == "not_host"
    assert room.phase == "lobby"

    await service.start_game(CODE, "host")

    assert room.phase == "choosing_word"
    runner = service.get_runner(CODE)
    assert runner is not None
    assert runner.active_task_count == 1
    first_task = runner.phase_task
    assert first_task is not None

    with pytest.raises(WrongPhaseError) as exc_info:
        await service.start_game(CODE, "host")
    assert exc_info.value.code == "wrong_phase"

    await service.pick_word(CODE, "host", 0)
    assert room.phase == "drawing"
    assert room.game is not None
    planned_hints = min(len(room.game.reveal_order), 3)
    assert planned_hints >= 2
    assert runner.hint_task_count == planned_hints
    assert runner.active_task_count == 1 + planned_hints
    await asyncio.sleep(0)
    assert first_task.cancelled()

    await service.close_room(CODE)
    await asyncio.sleep(0)
    assert service.get_runner(CODE) is None
    assert runner.active_task_count == 0
    assert not any(
        task.get_name() in {f"game-phase-{CODE}", f"game-hint-{CODE}"}
        for task in asyncio.all_tasks()
        if not task.done()
    )
    await store.close()


@pytest.mark.asyncio
async def test_choosing_word_timeout_auto_picks_first_choice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(engine, "CHOOSING_WORD_SECONDS", 0.05)
    set_builtin_words(POOL)
    store = InMemoryRoomStore()
    room = _room("host", "guest")
    await store.create(room)
    service = GameService(
        store,
        ConnectionManager(),
        rng_factory=lambda: random.Random(9),
    )

    await service.start_game(CODE, "host")
    assert room.phase == "choosing_word"
    assert room.game is not None
    first_choice = room.game.choices[0]

    deadline = asyncio.get_running_loop().time() + 1.5
    while room.phase == "choosing_word" and (
        asyncio.get_running_loop().time() < deadline
    ):
        await asyncio.sleep(0.01)

    assert room.phase == "drawing"
    assert room.game.word == first_choice
    runner = service.get_runner(CODE)
    assert runner is not None
    assert runner.active_task_count == 1 + runner.hint_task_count
    assert runner.hint_task_count == min(len(room.game.reveal_order), 3)
    assert runner.hint_task_count >= 1

    await service.close()
    await asyncio.sleep(0)
    assert runner.active_task_count == 0
    assert not any(
        task.get_name().startswith((f"game-phase-{CODE}", f"game-hint-{CODE}"))
        for task in asyncio.all_tasks()
        if not task.done()
    )
    await store.close()


@pytest.mark.asyncio
async def test_guess_uses_injected_clock_and_updates_scores() -> None:
    set_builtin_words(POOL)
    store = InMemoryRoomStore()
    room = _room("host", "guest")
    await store.create(room)
    service = GameService(
        store,
        ConnectionManager(),
        now=lambda: BASE,
        rng_factory=lambda: random.Random(3),
    )

    await service.start_game(CODE, "host")
    await service.pick_word(CODE, "host", 0)
    assert room.game is not None
    word = room.game.word
    assert word is not None
    runner = service.get_runner(CODE)
    assert runner is not None
    assert runner.hint_task_count >= 1

    await service.send_message(CODE, "guest", word)

    assert room.phase == "turn_end"
    assert room.players["host"].score == 80
    assert room.players["guest"].score == 500
    assert runner.hint_task_count == 0
    await service.close()
    await store.close()


@pytest.mark.asyncio
async def test_join_and_leave_hooks_update_game_state() -> None:
    set_builtin_words(POOL)
    store = InMemoryRoomStore()
    room = _room("host", "guest")
    await store.create(room)
    service = GameService(
        store,
        ConnectionManager(),
        now=lambda: BASE,
        rng_factory=lambda: random.Random(2),
    )
    await service.start_game(CODE, "host")
    await service.pick_word(CODE, "host", 0)
    assert room.phase == "drawing"

    late = Player(sid="late", nickname="Late", joined_at=BASE)
    room.players["late"] = late
    service.on_player_joined_locked(room, late)
    assert late.score == 0
    assert room.game is not None
    assert "late" not in room.game.turn_order

    room.players.pop("host")
    events = service.on_player_left_locked(room, "host")
    assert [event.type for event in events] == ["turn_ended"]
    assert room.phase == "turn_end"

    room.players.clear()
    service.on_room_empty_locked(room)
    assert room.phase == "lobby"
    assert room.game is None
    await service.close()
    await store.close()
