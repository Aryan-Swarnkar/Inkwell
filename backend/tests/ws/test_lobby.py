from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.session import SESSION_COOKIE_NAME, create_session_token
from app.game.models import Room
from app.ws.close_codes import WS_CLOSE_KICKED
from tests.conftest import TEST_SESSION_SECRET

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


def _insert_room(client: TestClient, app: FastAPI) -> None:
    assert client.portal is not None
    client.portal.call(
        app.state.room_store.create,
        Room(
            code=ROOM_CODE,
            host_sid="sid-1",
            created_at=datetime.now(UTC),
        ),
    )


def _get_room(client: TestClient, app: FastAPI) -> Room:
    assert client.portal is not None
    room = client.portal.call(app.state.room_store.get, ROOM_CODE)
    assert room is not None
    return room


def _send(websocket: Any, message_type: str, payload: dict[str, Any]) -> None:
    websocket.send_json({"type": message_type, "payload": payload})


def test_host_kick_closes_target_4004_broadcasts_and_blocks_rejoin(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        assert host.receive_json()["type"] == "room_state"
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            assert second.receive_json()["type"] == "room_state"
            assert host.receive_json()["payload"]["sid"] == "sid-2"
            with client.websocket_connect(
                f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Third")
            ) as third:
                assert third.receive_json()["type"] == "room_state"
                assert host.receive_json()["payload"]["sid"] == "sid-3"
                assert second.receive_json()["payload"]["sid"] == "sid-3"

                _send(host, "kick_player", {"sid": "sid-2"})

                expected_left = {
                    "type": "player_left",
                    "payload": {"sid": "sid-2"},
                }
                assert host.receive_json() == expected_left
                assert third.receive_json() == expected_left
                assert host.receive_json() == {
                    "type": "player_kicked",
                    "payload": {"sid": "sid-2"},
                }
                with pytest.raises(WebSocketDisconnect) as exc_info:
                    second.receive_json()
                assert exc_info.value.code == WS_CLOSE_KICKED

                # The kicked socket's cleanup must not emit another player_left,
                # and only the acting host receives the kicked acknowledgement.
                _send(host, "hello", {})
                assert host.receive_json()["type"] == "hello_ok"
                _send(third, "hello", {})
                assert third.receive_json()["type"] == "hello_ok"

                room = _get_room(client, app)
                assert list(room.players) == ["sid-1", "sid-3"]
                assert room.kicked_sids == {"sid-2"}

                # Reconnecting with the kicked session is refused with 4004.
                with (
                    client.websocket_connect(
                        f"/ws/rooms/{ROOM_CODE}",
                        headers=_headers("sid-2", "Second"),
                    ) as retry,
                    pytest.raises(WebSocketDisconnect) as exc_info,
                ):
                    retry.receive_json()
                assert exc_info.value.code == WS_CLOSE_KICKED
                assert list(_get_room(client, app).players) == ["sid-1", "sid-3"]


def test_kick_after_natural_leave_returns_player_not_found_only_to_sender(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        assert host.receive_json()["type"] == "room_state"
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            assert second.receive_json()["type"] == "room_state"
            assert host.receive_json()["payload"]["sid"] == "sid-2"

        # Natural departure updates the roster before the host's kick arrives.
        assert host.receive_json() == {
            "type": "player_left",
            "payload": {"sid": "sid-2"},
        }
        _send(host, "kick_player", {"sid": "sid-2"})

        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "player_not_found"

        # No kick acknowledgement follows, and the departed session is not banned.
        _send(host, "hello", {})
        assert host.receive_json()["type"] == "hello_ok"
        room = _get_room(client, app)
        assert list(room.players) == ["sid-1"]
        assert room.kicked_sids == set()


def test_non_host_kick_returns_not_host_only_to_sender(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        host.receive_json()
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            second.receive_json()
            host.receive_json()

            _send(second, "kick_player", {"sid": "sid-1"})

            error = second.receive_json()
            assert error["type"] == "error"
            assert error["payload"]["code"] == "not_host"

            # The host's next message proves no broadcast/error was sent to it.
            _send(host, "hello", {})
            assert host.receive_json()["type"] == "hello_ok"
            assert list(_get_room(client, app).players) == ["sid-1", "sid-2"]
            assert _get_room(client, app).kicked_sids == set()


def test_kick_self_and_unknown_target_errors(app: FastAPI, client: TestClient) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        host.receive_json()
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            second.receive_json()
            host.receive_json()

            _send(host, "kick_player", {"sid": "sid-1"})
            self_error = host.receive_json()
            assert self_error["type"] == "error"
            assert self_error["payload"]["code"] == "invalid_target"

            _send(host, "kick_player", {"sid": "missing"})
            missing_error = host.receive_json()
            assert missing_error["type"] == "error"
            assert missing_error["payload"]["code"] == "player_not_found"

            room = _get_room(client, app)
            assert list(room.players) == ["sid-1", "sid-2"]
            assert room.kicked_sids == set()

            _send(host, "hello", {})
            assert host.receive_json()["type"] == "hello_ok"


def test_start_game_validates_host_count_and_wrong_phase(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        host.receive_json()

        _send(host, "start_game", {})
        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "not_enough_players"

        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            second.receive_json()
            host.receive_json()

            _send(second, "start_game", {})
            non_host_error = second.receive_json()
            assert non_host_error["type"] == "error"
            assert non_host_error["payload"]["code"] == "not_host"

            _send(host, "start_game", {})
            assert host.receive_json()["type"] == "game_started"
            assert second.receive_json()["type"] == "game_started"
            host_choosing = host.receive_json()
            second_choosing = second.receive_json()
            assert host_choosing["type"] == "room_state"
            assert host_choosing["payload"]["phase"] == "choosing_word"
            assert second_choosing["type"] == "room_state"
            assert second_choosing["payload"]["phase"] == "choosing_word"
            assert second_choosing["payload"]["choices"] is None
            assert host.receive_json()["type"] == "choose_word"
            assert _get_room(client, app).phase == "choosing_word"

            _send(host, "start_game", {})
            wrong_phase = host.receive_json()
            assert wrong_phase["type"] == "error"
            assert wrong_phase["payload"]["code"] == "wrong_phase"


def test_invalid_kick_and_start_payloads_return_invalid_message(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        host.receive_json()

        _send(host, "kick_player", {})
        missing_sid = host.receive_json()
        assert missing_sid["type"] == "error"
        assert missing_sid["payload"]["code"] == "invalid_message"

        _send(host, "kick_player", {"sid": "sid-2", "extra": True})
        extra_field = host.receive_json()
        assert extra_field["type"] == "error"
        assert extra_field["payload"]["code"] == "invalid_message"

        _send(host, "start_game", {"unexpected": True})
        bad_start = host.receive_json()
        assert bad_start["type"] == "error"
        assert bad_start["payload"]["code"] == "invalid_message"
