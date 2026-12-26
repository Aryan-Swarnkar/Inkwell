from datetime import UTC, datetime, timedelta

from app.game.models import Player, Room
from app.game.rooms import (
    ROOM_CODE_ALPHABET,
    ROOM_CODE_LENGTH,
    add_player,
    generate_code,
    next_host,
    normalize_code,
    remove_player,
    unique_nickname,
)


def _room() -> Room:
    return Room(
        code="ABC234",
        host_sid="sid-1",
        created_at=datetime.now(UTC),
    )


def test_generate_code_length_and_alphabet() -> None:
    codes = [generate_code() for _ in range(200)]

    assert all(len(code) == ROOM_CODE_LENGTH for code in codes)
    assert all(set(code) <= set(ROOM_CODE_ALPHABET) for code in codes)


def test_normalize_code_uppercases_and_trims() -> None:
    assert normalize_code(" abc234 ") == "ABC234"
    assert normalize_code("AbCdEf") == "ABCDEF"


def test_add_player_orders_by_join_and_makes_nicknames_unique() -> None:
    room = _room()
    base = datetime.now(UTC)

    first = add_player(
        room,
        Player(
            sid="sid-1",
            nickname="Pencil Pete",
            joined_at=base,
            account_id="clerk-1",
        ),
    )
    second = add_player(
        room,
        Player(
            sid="sid-2",
            nickname="Pencil Pete",
            joined_at=base + timedelta(seconds=1),
        ),
    )
    third = add_player(
        room,
        Player(
            sid="sid-3",
            nickname="Pencil Pete",
            joined_at=base + timedelta(seconds=2),
        ),
    )

    assert first.nickname == "Pencil Pete"
    assert second.nickname == "Pencil Pete (2)"
    assert third.nickname == "Pencil Pete (3)"
    assert list(room.players) == ["sid-1", "sid-2", "sid-3"]
    assert first.account_id == "clerk-1"
    assert first.connected is True
    assert first.score == 0


def test_unique_nickname_skips_existing_suffix() -> None:
    room = _room()
    now = datetime.now(UTC)
    for index, nickname in enumerate(["Name", "Name (2)", "Name (3)"]):
        add_player(
            room,
            Player(
                sid=f"sid-{index}",
                nickname=nickname,
                joined_at=now + timedelta(seconds=index),
            ),
        )

    assert unique_nickname(room, "Name") == "Name (4)"
    assert unique_nickname(room, "Other") == "Other"


def test_add_player_reuses_existing_session_slot() -> None:
    room = _room()
    now = datetime.now(UTC)
    first = add_player(
        room,
        Player(sid="sid-1", nickname="Pencil Pete", joined_at=now),
    )
    first.score = 7
    add_player(
        room,
        Player(
            sid="sid-2",
            nickname="Pencil Pete",
            joined_at=now + timedelta(seconds=1),
        ),
    )

    replacement = add_player(
        room,
        Player(
            sid="sid-1",
            nickname="Pencil Pete",
            joined_at=now + timedelta(seconds=2),
            account_id="clerk-1",
        ),
    )

    assert replacement is first
    assert replacement.nickname == "Pencil Pete"
    assert replacement.score == 7
    assert replacement.joined_at == now
    assert replacement.account_id == "clerk-1"
    assert list(room.players) == ["sid-1", "sid-2"]


def test_remove_player_and_next_host() -> None:
    room = _room()
    base = datetime.now(UTC)
    add_player(room, Player(sid="sid-1", nickname="Host", joined_at=base))
    add_player(
        room,
        Player(
            sid="sid-2",
            nickname="Second",
            joined_at=base + timedelta(seconds=1),
        ),
    )
    add_player(
        room,
        Player(
            sid="sid-3",
            nickname="Third",
            joined_at=base + timedelta(seconds=2),
        ),
    )

    removed = remove_player(room, "sid-1")

    assert removed is not None
    assert removed.sid == "sid-1"
    assert remove_player(room, "missing") is None
    assert next_host(room) == "sid-2"

    remove_player(room, "sid-2")
    remove_player(room, "sid-3")
    assert next_host(room) is None
