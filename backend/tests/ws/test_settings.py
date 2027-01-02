from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.session import SESSION_COOKIE_NAME, create_session_token
from app.game.models import Room
from app.game.settings import RoomSettings
from app.ws.close_codes import WS_CLOSE_ROOM_FULL
from tests.conftest import TEST_SESSION_SECRET
from tests.ws.helpers import receive_join_snapshot

ROOM_CODE = "ABC234"
TEST_ORIGIN = "http://localhost:3000"


def _headers(sid: str, nickname: str) -> dict[str, str]:
    token = create_session_token(
        sid=sid,
        nickname=nickname,
        account_id=None,
        secret=TEST_SESSION_SECRET,
    )
    return {
        "cookie": f"{SESSION_COOKIE_NAME}={token}",
        "origin": TEST_ORIGIN,
    }


def _insert_room(
    client: TestClient,
    app: FastAPI,
    *,
    settings: RoomSettings | None = None,
    host_sid: str = "sid-1",
) -> None:
    assert client.portal is not None
    client.portal.call(
        app.state.room_store.create,
        Room(
            code=ROOM_CODE,
            host_sid=host_sid,
            created_at=datetime.now(UTC),
            settings=settings or RoomSettings(),
        ),
    )


def _get_room(client: TestClient, app: FastAPI) -> Room:
    assert client.portal is not None
    room = client.portal.call(app.state.room_store.get, ROOM_CODE)
    assert room is not None
    return room


def _settings(
    max_players: int = 8,
    rounds: int = 3,
    draw_time: int = 80,
    custom_words: list[str] | None = None,
    custom_only: bool = False,
) -> dict[str, Any]:
    return {
        "max_players": max_players,
        "rounds": rounds,
        "draw_time": draw_time,
        "custom_words": custom_words or [],
        "custom_only": custom_only,
    }


def _send_update(websocket: Any, payload: dict[str, Any]) -> None:
    websocket.send_json({"type": "update_settings", "payload": payload})


def test_host_updates_settings_and_broadcast_reaches_everyone(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        state = receive_join_snapshot(host)
        assert state["type"] == "room_state"
        assert state["payload"]["max_players"] == 8
        assert state["payload"]["settings"] == _settings()

        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            second_state = receive_join_snapshot(second)
            assert second_state["type"] == "room_state"
            assert second_state["payload"]["settings"] == _settings()
            assert host.receive_json()["type"] == "player_joined"

            _send_update(host, {"max_players": 4})

            expected = {
                "type": "settings_updated",
                "payload": _settings(max_players=4),
            }
            assert host.receive_json() == expected
            assert second.receive_json() == expected
            assert _get_room(client, app).settings == RoomSettings(max_players=4)

            _send_update(host, {"rounds": 5, "draw_time": 120})

            expected = {
                "type": "settings_updated",
                "payload": _settings(max_players=4, rounds=5, draw_time=120),
            }
            assert host.receive_json() == expected
            assert second.receive_json() == expected
            assert _get_room(client, app).settings == RoomSettings(
                max_players=4, rounds=5, draw_time=120
            )

            info = client.get(f"/api/rooms/{ROOM_CODE.lower()}")
            assert info.status_code == 200
            assert info.json()["data"]["maxPlayers"] == 4


def test_non_host_update_gets_not_host_and_nothing_changes(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        receive_join_snapshot(host)
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            receive_join_snapshot(second)
            assert host.receive_json()["type"] == "player_joined"

            _send_update(second, {"max_players": 5})

            error = second.receive_json()
            assert error["type"] == "error"
            assert error["payload"]["code"] == "not_host"
            assert error["payload"]["message"]
            assert _get_room(client, app).settings == RoomSettings()

            # The host's next message is the broadcast from its own valid
            # update, proving the rejected update was not broadcast.
            _send_update(host, {"rounds": 4})
            assert host.receive_json() == {
                "type": "settings_updated",
                "payload": _settings(rounds=4),
            }
            assert second.receive_json() == {
                "type": "settings_updated",
                "payload": _settings(rounds=4),
            }


@pytest.mark.parametrize(
    ("payload", "field"),
    [
        ({"max_players": 13}, "max_players"),
        ({"max_players": "8"}, "max_players"),
        ({"max_players": 8.0}, "max_players"),
        ({"max_players": None}, "max_players"),
        ({"max_players": True}, "max_players"),
        ({"rounds": 1}, "rounds"),
        ({"rounds": 11}, "rounds"),
        ({"rounds": "3"}, "rounds"),
        ({"draw_time": 20}, "draw_time"),
        ({"draw_time": 185}, "draw_time"),
        ({"draw_time": 35}, "draw_time"),
        ({"draw_time": "80"}, "draw_time"),
    ],
)
def test_invalid_settings_return_error_only_to_sender(
    app: FastAPI,
    client: TestClient,
    payload: dict[str, Any],
    field: str,
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        receive_join_snapshot(host)
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            receive_join_snapshot(second)
            assert host.receive_json()["type"] == "player_joined"

            _send_update(host, payload)

            error = host.receive_json()
            assert error["type"] == "error"
            assert error["payload"]["code"] == "invalid_settings"
            assert field in error["payload"]["message"]
            assert _get_room(client, app).settings == RoomSettings()

            _send_update(host, {"rounds": 4})
            assert host.receive_json()["type"] == "settings_updated"
            assert second.receive_json() == {
                "type": "settings_updated",
                "payload": _settings(rounds=4),
            }


def test_empty_update_payload_returns_invalid_settings(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        receive_join_snapshot(host)
        _send_update(host, {})

        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "invalid_settings"
        assert "max_players" in error["payload"]["message"]
        assert _get_room(client, app).settings == RoomSettings()


def test_max_players_below_current_count_is_rejected(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        receive_join_snapshot(host)
        with (
            client.websocket_connect(
                f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
            ) as second,
            client.websocket_connect(
                f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Third")
            ) as third,
        ):
            receive_join_snapshot(second)
            host.receive_json()
            receive_join_snapshot(third)
            host.receive_json()
            second.receive_json()

            _send_update(host, {"max_players": 2})

            error = host.receive_json()
            assert error["type"] == "error"
            assert error["payload"]["code"] == "max_players_below_current"
            assert _get_room(client, app).settings.max_players == 8

            _send_update(host, {"max_players": 3})
            expected = {
                "type": "settings_updated",
                "payload": _settings(max_players=3),
            }
            assert host.receive_json() == expected
            assert second.receive_json() == expected
            assert third.receive_json() == expected


def test_update_settings_is_locked_outside_lobby(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        receive_join_snapshot(host)
        room = _get_room(client, app)
        room.phase = "drawing"

        _send_update(host, {"max_players": 5})

        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "settings_locked"
        assert _get_room(client, app).settings == RoomSettings()


def test_new_player_gets_current_settings_and_new_limit_is_enforced(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        receive_join_snapshot(host)
        _send_update(host, {"max_players": 2, "rounds": 4, "draw_time": 60})
        assert host.receive_json() == {
            "type": "settings_updated",
            "payload": _settings(max_players=2, rounds=4, draw_time=60),
        }

        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            state = receive_join_snapshot(second)
            assert state["type"] == "room_state"
            assert state["payload"]["max_players"] == 2
            assert state["payload"]["settings"] == _settings(
                max_players=2, rounds=4, draw_time=60
            )
            assert host.receive_json()["type"] == "player_joined"

            with (
                pytest.raises(WebSocketDisconnect) as exc_info,
                client.websocket_connect(
                    f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Third")
                ) as third,
            ):
                third.receive_json()
            assert exc_info.value.code == WS_CLOSE_ROOM_FULL
            assert list(_get_room(client, app).players) == ["sid-1", "sid-2"]


def test_custom_words_round_trip_through_lobby_and_are_read_only_for_others(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        receive_join_snapshot(host)
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            receive_join_snapshot(second)
            assert host.receive_json()["type"] == "player_joined"

            _send_update(
                host,
                {
                    "custom_words": [
                        "  Ice   Cream ",
                        "Robot",
                        "robot",
                        "Dragon",
                    ],
                    "custom_only": True,
                },
            )

            expected_settings = _settings(
                custom_words=["ice cream", "robot", "dragon"],
                custom_only=True,
            )
            expected = {
                "type": "settings_updated",
                "payload": expected_settings,
            }
            assert host.receive_json() == expected
            assert second.receive_json() == expected
            assert _get_room(client, app).settings == RoomSettings(
                custom_words=["ice cream", "robot", "dragon"],
                custom_only=True,
            )

            _send_update(
                second,
                {"custom_words": ["apple", "banana", "cherry"]},
            )
            error = second.receive_json()
            assert error["type"] == "error"
            assert error["payload"]["code"] == "not_host"

            with client.websocket_connect(
                f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Third")
            ) as third:
                third_state = receive_join_snapshot(third)
                assert third_state["type"] == "room_state"
                assert third_state["payload"]["settings"] == expected_settings
                assert host.receive_json()["type"] == "player_joined"
                assert second.receive_json()["type"] == "player_joined"


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        ({"custom_only": True}, "custom_words_too_few"),
        (
            {"custom_words": ["apple"], "custom_only": True},
            "custom_words_too_few",
        ),
        (
            {"custom_words": ["apple", "banana"], "custom_only": True},
            "custom_words_too_few",
        ),
        (
            {"custom_words": ["apple", "bad!"]},
            "invalid_custom_words",
        ),
        ({"custom_words": ["x"]}, "invalid_custom_words"),
        ({"custom_words": "apple,banana"}, "invalid_custom_words"),
        ({"custom_only": "yes"}, "invalid_settings"),
    ],
)
def test_invalid_custom_word_updates_return_error_only_to_sender(
    app: FastAPI,
    client: TestClient,
    payload: dict[str, Any],
    code: str,
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        receive_join_snapshot(host)
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            receive_join_snapshot(second)
            assert host.receive_json()["type"] == "player_joined"

            _send_update(host, payload)

            error = host.receive_json()
            assert error["type"] == "error"
            assert error["payload"]["code"] == code
            assert error["payload"]["message"]
            assert _get_room(client, app).settings == RoomSettings()

            _send_update(host, {"custom_words": ["apple", "banana", "cherry"]})
            expected = {
                "type": "settings_updated",
                "payload": _settings(custom_words=["apple", "banana", "cherry"]),
            }
            assert host.receive_json() == expected
            assert second.receive_json() == expected


def test_custom_words_update_is_locked_outside_lobby(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        receive_join_snapshot(host)
        room = _get_room(client, app)
        room.phase = "drawing"

        _send_update(
            host,
            {"custom_words": ["apple", "banana", "cherry"], "custom_only": True},
        )

        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "settings_locked"
        assert _get_room(client, app).settings == RoomSettings()
