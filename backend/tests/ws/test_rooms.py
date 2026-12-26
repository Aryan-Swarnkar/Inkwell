import time
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.core.session import SESSION_COOKIE_NAME, create_session_token
from app.game.models import Room
from app.game.settings import RoomSettings
from app.main import create_app
from app.ws.close_codes import WS_CLOSE_REPLACED, WS_CLOSE_ROOM_FULL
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


def _insert_room(
    client: TestClient,
    app: FastAPI,
    *,
    max_players: int = 8,
    host_sid: str = "sid-1",
) -> None:
    assert client.portal is not None
    client.portal.call(
        app.state.room_store.create,
        Room(
            code=ROOM_CODE,
            host_sid=host_sid,
            created_at=datetime.now(UTC),
            settings=RoomSettings(max_players=max_players),
        ),
    )


def _wait_for_absent(client: TestClient, app: FastAPI) -> bool:
    assert client.portal is not None
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        if client.portal.call(app.state.room_store.get, ROOM_CODE) is None:
            return True
        time.sleep(0.02)
    return False


def _player(sid: str, nickname: str) -> dict[str, Any]:
    return {"sid": sid, "nickname": nickname, "score": 0, "connected": True}


def test_players_join_and_leave_live(app: FastAPI, client: TestClient) -> None:
    _insert_room(client, app)
    first_headers = _headers("sid-1", "Pencil Pete")
    second_headers = _headers("sid-2", "Inkwell Ivy")

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE.lower()}", headers=first_headers
    ) as first:
        assert first.receive_json() == {
            "type": "room_state",
            "payload": {
                "code": ROOM_CODE,
                "host_sid": "sid-1",
                "phase": "lobby",
                "max_players": 8,
                "settings": {
                    "max_players": 8,
                    "rounds": 3,
                    "draw_time": 80,
                },
                "players": [_player("sid-1", "Pencil Pete")],
                "you": "sid-1",
            },
        }
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=second_headers
        ) as second:
            assert second.receive_json() == {
                "type": "room_state",
                "payload": {
                    "code": ROOM_CODE,
                    "host_sid": "sid-1",
                    "phase": "lobby",
                    "max_players": 8,
                    "settings": {
                        "max_players": 8,
                        "rounds": 3,
                        "draw_time": 80,
                    },
                    "players": [
                        _player("sid-1", "Pencil Pete"),
                        _player("sid-2", "Inkwell Ivy"),
                    ],
                    "you": "sid-2",
                },
            }
            assert first.receive_json() == {
                "type": "player_joined",
                "payload": _player("sid-2", "Inkwell Ivy"),
            }

        assert first.receive_json() == {
            "type": "player_left",
            "payload": {"sid": "sid-2"},
        }


def test_duplicate_nicknames_get_numbered_suffix(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Pencil Pete")
    ) as first:
        first.receive_json()
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Pencil Pete")
        ) as second:
            state = second.receive_json()
            assert state["payload"]["players"][1]["nickname"] == "Pencil Pete (2)"
            joined = first.receive_json()
            assert joined["payload"]["nickname"] == "Pencil Pete (2)"

            with client.websocket_connect(
                f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Pencil Pete")
            ) as third:
                third_state = third.receive_json()
                assert (
                    third_state["payload"]["players"][2]["nickname"]
                    == "Pencil Pete (3)"
                )
                assert first.receive_json()["payload"]["nickname"] == "Pencil Pete (3)"
                assert second.receive_json()["payload"]["nickname"] == "Pencil Pete (3)"


def test_full_room_closes_4003_without_adding_player(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app, max_players=2)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Pencil Pete")
    ) as first:
        first.receive_json()
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Inkwell Ivy")
        ) as second:
            second.receive_json()
            first.receive_json()

            with (
                pytest.raises(WebSocketDisconnect) as exc_info,
                client.websocket_connect(
                    f"/ws/rooms/{ROOM_CODE}",
                    headers=_headers("sid-3", "Third Player"),
                ) as third,
            ):
                third.receive_json()
            assert exc_info.value.code == WS_CLOSE_ROOM_FULL

            assert client.portal is not None
            room = client.portal.call(app.state.room_store.get, ROOM_CODE)
            assert room is not None
            assert list(room.players) == ["sid-1", "sid-2"]


def test_host_leaving_promotes_oldest_player_and_broadcasts(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)
    host_cm = client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    )
    second_cm = client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
    )
    third_cm = client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Third")
    )
    host = host_cm.__enter__()
    try:
        host.receive_json()
        second = second_cm.__enter__()
        try:
            second.receive_json()
            host.receive_json()
            third = third_cm.__enter__()
            try:
                third.receive_json()
                host.receive_json()
                second.receive_json()

                host.close()
                assert second.receive_json() == {
                    "type": "player_left",
                    "payload": {"sid": "sid-1"},
                }
                assert second.receive_json() == {
                    "type": "host_changed",
                    "payload": {"host_sid": "sid-2"},
                }
                assert third.receive_json() == {
                    "type": "player_left",
                    "payload": {"sid": "sid-1"},
                }
                assert third.receive_json() == {
                    "type": "host_changed",
                    "payload": {"host_sid": "sid-2"},
                }
            finally:
                third_cm.__exit__(None, None, None)
        finally:
            second_cm.__exit__(None, None, None)
    finally:
        host_cm.__exit__(None, None, None)


def test_replacement_connection_does_not_remove_player(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)
    host_headers = _headers("sid-1", "Host")

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=host_headers
    ) as first:
        first.receive_json()
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            second.receive_json()
            first.receive_json()

            with client.websocket_connect(
                f"/ws/rooms/{ROOM_CODE}", headers=host_headers
            ) as replacement:
                with pytest.raises(WebSocketDisconnect) as exc_info:
                    first.receive_json()
                assert exc_info.value.code == WS_CLOSE_REPLACED

                state = replacement.receive_json()
                assert state["payload"]["players"] == [
                    _player("sid-1", "Host"),
                    _player("sid-2", "Second"),
                ]
                assert state["payload"]["you"] == "sid-1"

                assert client.portal is not None
                room = client.portal.call(app.state.room_store.get, ROOM_CODE)
                assert room is not None
                assert list(room.players) == ["sid-1", "sid-2"]

            # Closing the replacement host hands the room to the second player.
            assert second.receive_json() == {
                "type": "player_left",
                "payload": {"sid": "sid-1"},
            }
            assert second.receive_json() == {
                "type": "host_changed",
                "payload": {"host_sid": "sid-2"},
            }


def test_empty_room_delete_timer_and_join_cancels_it(
    settings: Settings,
) -> None:
    short_settings = settings.model_copy(update={"room_empty_delete_seconds": 0.25})
    short_app = create_app(short_settings)
    headers = _headers("sid-1", "Pencil Pete")

    with TestClient(short_app) as client:
        _insert_room(client, short_app)
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=headers
        ) as websocket:
            websocket.receive_json()

        # The room is empty and scheduled for deletion; join again before it fires.
        time.sleep(0.1)
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=headers
        ) as websocket:
            websocket.receive_json()
            time.sleep(0.35)
            assert client.portal is not None
            room = client.portal.call(short_app.state.room_store.get, ROOM_CODE)
            assert room is not None
            assert "sid-1" in room.players

        assert _wait_for_absent(client, short_app)


def test_created_room_without_players_is_deleted_after_timer(
    settings: Settings,
) -> None:
    short_settings = settings.model_copy(update={"room_empty_delete_seconds": 0.15})
    short_app = create_app(short_settings)

    with TestClient(short_app) as client:
        assert client.post("/api/session", json={"nickname": "Host"}).status_code == 200
        response = client.post("/api/rooms")
        assert response.status_code == 200
        code = response.json()["data"]["code"]
        assert client.portal is not None

        deadline = time.monotonic() + 2.0
        deleted = False
        while time.monotonic() < deadline:
            if client.portal.call(short_app.state.room_store.get, code) is None:
                deleted = True
                break
            time.sleep(0.02)
        assert deleted
