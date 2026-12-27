from datetime import UTC, datetime, timedelta

import pytest

from app.game.lobby import (
    GameNotAvailableError,
    InvalidKickTargetError,
    LobbyNotHostError,
    NotEnoughPlayersError,
    PlayerNotFoundError,
    kick_player,
    validate_start_game,
)
from app.game.models import Player, Room


def _room_with_players(*sids: str) -> Room:
    base = datetime.now(UTC)
    players = {
        sid: Player(
            sid=sid,
            nickname=sid.title(),
            joined_at=base + timedelta(seconds=index),
        )
        for index, sid in enumerate(sids)
    }
    return Room(
        code="ABC234",
        host_sid=sids[0] if sids else "",
        players=players,
        created_at=base,
    )


def test_validate_start_game_requires_host_and_two_players() -> None:
    room = _room_with_players("host")

    with pytest.raises(NotEnoughPlayersError) as exc_info:
        validate_start_game(room, "host")
    assert exc_info.value.code == "not_enough_players"

    room = _room_with_players("host", "guest")
    with pytest.raises(LobbyNotHostError) as exc_info:
        validate_start_game(room, "guest")
    assert exc_info.value.code == "not_host"


def test_kick_player_validates_host_self_and_target() -> None:
    room = _room_with_players("host", "guest")

    with pytest.raises(LobbyNotHostError) as exc_info:
        kick_player(room, "guest", "host")
    assert exc_info.value.code == "not_host"

    with pytest.raises(InvalidKickTargetError) as exc_info:
        kick_player(room, "host", "host")
    assert exc_info.value.code == "invalid_target"

    with pytest.raises(PlayerNotFoundError) as exc_info:
        kick_player(room, "host", "missing")
    assert exc_info.value.code == "player_not_found"

    assert list(room.players) == ["host", "guest"]
    assert room.kicked_sids == set()


def test_kick_player_records_kicked_sid_and_removes_player() -> None:
    room = _room_with_players("host", "guest")

    removed = kick_player(room, "host", "guest")

    assert removed.sid == "guest"
    assert list(room.players) == ["host"]
    assert room.kicked_sids == {"guest"}


def test_game_not_available_error_code() -> None:
    assert GameNotAvailableError().code == "game_not_available"
