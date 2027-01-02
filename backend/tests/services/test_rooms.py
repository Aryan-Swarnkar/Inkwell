import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from app.core.auth import Identity
from app.core.config import Settings
from app.core.errors import RoomFullError
from app.game.lobby import (
    KickedFromRoomError,
)
from app.game.models import Player, Room
from app.game.settings import (
    NotHostError,
    RoomSettings,
    SettingsLockedError,
)
from app.services.rooms import JoinOutcome, RoomsService
from app.store.memory import InMemoryRoomStore

CODE = "ABC234"


def _identity(sid: str, nickname: str = "Player") -> Identity:
    return Identity(
        sid=sid,
        nickname=nickname,
        account_id=None,
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )


@pytest.mark.asyncio
async def test_concurrent_joins_never_exceed_max_players(
    settings: Settings,
) -> None:
    store = InMemoryRoomStore()
    await store.create(
        Room(
            code=CODE,
            host_sid="sid-0",
            created_at=datetime.now(UTC),
            settings=RoomSettings(max_players=2),
        )
    )
    service = RoomsService(store, settings)

    results = await asyncio.gather(
        *(
            service.join_room(CODE.lower(), _identity(f"sid-{index}"))
            for index in range(10)
        ),
        return_exceptions=True,
    )

    successes = [result for result in results if isinstance(result, JoinOutcome)]
    full_errors = [result for result in results if isinstance(result, RoomFullError)]
    room = await store.get(CODE)

    assert len(successes) == 2
    assert len(full_errors) == 8
    assert room is not None
    assert len(room.players) == 2
    assert len(successes[0].room_state.players) == 1
    assert len(successes[1].room_state.players) == 2
    await store.close()


@pytest.mark.asyncio
async def test_leave_promotes_oldest_remaining_player(
    settings: Settings,
) -> None:
    store = InMemoryRoomStore()
    base = datetime.now(UTC)
    room = Room(
        code=CODE,
        host_sid="host",
        created_at=base,
        players={
            "host": Player(sid="host", nickname="Host", joined_at=base),
            "second": Player(
                sid="second",
                nickname="Second",
                joined_at=base + timedelta(seconds=1),
            ),
            "third": Player(
                sid="third",
                nickname="Third",
                joined_at=base + timedelta(seconds=2),
            ),
        },
    )
    await store.create(room)
    service = RoomsService(store, settings)

    outcome = await service.leave_room(CODE, "host")
    second_outcome = await service.leave_room(CODE, "second")
    third_outcome = await service.leave_room(CODE, "third")

    assert outcome is not None
    assert outcome.new_host_sid == "second"
    assert second_outcome is not None
    assert second_outcome.new_host_sid == "third"
    assert third_outcome is not None
    assert third_outcome.new_host_sid is None
    assert room.host_sid == ""
    assert room.players == {}
    await store.close()


@pytest.mark.asyncio
async def test_create_room_retries_on_code_collision(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = InMemoryRoomStore()
    existing = Room(code="AAAAAA", host_sid="other", created_at=datetime.now(UTC))
    await store.create(existing)
    codes = iter(["AAAAAA", "BBBBBB"])
    monkeypatch.setattr("app.services.rooms.generate_code", lambda: next(codes))
    service = RoomsService(store, settings)

    room = await service.create_room(_identity("host", "Host"))

    assert room.code == "BBBBBB"
    assert await store.get("BBBBBB") is room
    await store.close()


@pytest.mark.asyncio
async def test_first_join_after_host_left_empty_room_becomes_host(
    settings: Settings,
) -> None:
    store = InMemoryRoomStore()
    room = Room(code=CODE, host_sid="host", created_at=datetime.now(UTC))
    await store.create(room)
    service = RoomsService(store, settings)

    joined = await service.join_room(CODE, _identity("host", "Host"))
    left = await service.leave_room(CODE, "host")
    joined_again = await service.join_room(CODE, _identity("new", "New"))

    assert joined.room_state.host_sid == "host"
    assert left is not None
    assert left.new_host_sid is None
    assert joined_again.room_state.host_sid == "new"
    await store.close()


@pytest.mark.asyncio
async def test_update_settings_validates_host_lobby_and_merges_patch(
    settings: Settings,
) -> None:
    store = InMemoryRoomStore()
    base = datetime.now(UTC)
    room = Room(
        code=CODE,
        host_sid="host",
        created_at=base,
        players={
            "host": Player(sid="host", nickname="Host", joined_at=base),
            "second": Player(
                sid="second",
                nickname="Second",
                joined_at=base + timedelta(seconds=1),
            ),
        },
    )
    await store.create(room)
    service = RoomsService(store, settings)

    updated = await service.update_settings("abc234", "host", {"rounds": 5})

    assert updated == RoomSettings(max_players=8, rounds=5, draw_time=80)
    assert room.settings == updated

    with pytest.raises(NotHostError):
        await service.update_settings(CODE, "second", {"rounds": 6})
    assert room.settings.rounds == 5

    room.phase = "drawing"
    with pytest.raises(SettingsLockedError):
        await service.update_settings(CODE, "host", {"rounds": 6})
    assert room.settings.rounds == 5
    await store.close()


@pytest.mark.asyncio
async def test_kick_player_service_and_kicked_rejoin_refused(
    settings: Settings,
) -> None:
    store = InMemoryRoomStore()
    base = datetime.now(UTC)
    room = Room(
        code=CODE,
        host_sid="host",
        created_at=base,
        players={
            "host": Player(sid="host", nickname="Host", joined_at=base),
            "guest": Player(
                sid="guest",
                nickname="Guest",
                joined_at=base + timedelta(seconds=1),
            ),
        },
    )
    await store.create(room)
    service = RoomsService(store, settings)

    await service.kick_player(CODE.lower(), "host", "guest")

    assert list(room.players) == ["host"]
    assert room.kicked_sids == {"guest"}
    with pytest.raises(KickedFromRoomError):
        await service.join_room(CODE, _identity("guest", "Guest"))
    await store.close()


@pytest.mark.asyncio
async def test_update_settings_stays_locked_outside_lobby(
    settings: Settings,
) -> None:
    store = InMemoryRoomStore()
    base = datetime.now(UTC)
    room = Room(
        code=CODE,
        host_sid="host",
        created_at=base,
        players={"host": Player(sid="host", nickname="Host", joined_at=base)},
    )
    await store.create(room)
    service = RoomsService(store, settings)
    room.phase = "choosing_word"

    with pytest.raises(SettingsLockedError):
        await service.update_settings(CODE, "host", {"rounds": 4})

    room.phase = "lobby"
    updated = await service.update_settings(CODE, "host", {"rounds": 4})
    assert updated.rounds == 4
    await store.close()


@pytest.mark.asyncio
async def test_join_room_censors_nickname_before_duplicate_suffix(
    settings: Settings,
) -> None:
    store = InMemoryRoomStore()
    room = Room(code=CODE, host_sid="", created_at=datetime.now(UTC))
    await store.create(room)
    service = RoomsService(store, settings)

    first = await service.join_room(CODE, _identity("first", "Shit Head"))
    second = await service.join_room(CODE, _identity("second", "Shit Head"))

    assert first.joined_player is not None
    assert first.joined_player.nickname == "**** Head"
    assert second.joined_player is not None
    assert second.joined_player.nickname == "**** Head (2)"
    assert room.players["first"].nickname == "**** Head"
    assert room.players["second"].nickname == "**** Head (2)"

    rejoined = await service.join_room(CODE, _identity("first", "Shit Head"))
    assert rejoined.joined_player is None
    assert room.players["first"].nickname == "**** Head"
    await store.close()
