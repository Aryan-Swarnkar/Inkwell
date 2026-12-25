import logging
from datetime import UTC, datetime
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.core.session import SESSION_COOKIE_NAME, create_session_token
from app.game.models import Room
from app.main import create_app
from app.schemas.ws import EmptyPayload
from app.ws import router as ws_router
from app.ws.close_codes import (
    WS_CLOSE_IDLE_TIMEOUT,
    WS_CLOSE_MESSAGE_TOO_BIG,
    WS_CLOSE_POLICY_VIOLATION,
    WS_CLOSE_REPLACED,
    WS_CLOSE_ROOM_NOT_FOUND,
    WS_CLOSE_TOO_MANY_STRIKES,
    WS_CLOSE_UNAUTHORIZED,
)
from app.ws.router import HandlerContext
from tests.conftest import TEST_SESSION_SECRET

ROOM_CODE = "ABCD"
TEST_ORIGIN = "http://localhost:3000"


def _insert_room(client: TestClient, app: FastAPI, code: str = ROOM_CODE) -> None:
    assert client.portal is not None
    room = Room(code=code, created_at=datetime.now(UTC))
    client.portal.call(app.state.room_store.create, room)


def _headers(
    sid: str = "sid-1",
    nickname: str = "Pencil Pete",
    *,
    origin: str | None = TEST_ORIGIN,
) -> dict[str, str]:
    token = create_session_token(
        sid=sid,
        nickname=nickname,
        account_id=None,
        secret=TEST_SESSION_SECRET,
    )
    headers = {"cookie": f"{SESSION_COOKIE_NAME}={token}"}
    if origin is not None:
        headers["origin"] = origin
    return headers


def _expect_connect_close(
    client: TestClient,
    headers: dict[str, str],
    code: int,
    path: str = f"/ws/rooms/{ROOM_CODE}",
) -> None:
    with (
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect(path, headers=headers),
    ):
        pass
    assert exc_info.value.code == code


def test_hello_returns_hello_ok_for_valid_cookie_and_room(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers()
    ) as websocket:
        websocket.send_json({"type": "hello", "payload": {}})
        assert websocket.receive_json() == {
            "type": "hello_ok",
            "payload": {
                "sid": "sid-1",
                "nickname": "Pencil Pete",
                "room": ROOM_CODE,
            },
        }


def test_pong_is_accepted_without_error(app: FastAPI, client: TestClient) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers()
    ) as websocket:
        websocket.send_json({"type": "pong", "payload": {}})
        websocket.send_json({"type": "hello", "payload": {}})
        assert websocket.receive_json()["type"] == "hello_ok"


def test_missing_cookie_closes_4001(client: TestClient) -> None:
    _expect_connect_close(
        client,
        {"origin": TEST_ORIGIN},
        WS_CLOSE_UNAUTHORIZED,
    )


def test_tampered_cookie_closes_4001(app: FastAPI, client: TestClient) -> None:
    _insert_room(client, app)
    headers = _headers()
    headers["cookie"] = headers["cookie"] + "tampered"

    _expect_connect_close(client, headers, WS_CLOSE_UNAUTHORIZED)


def test_unknown_room_closes_4002(client: TestClient) -> None:
    _expect_connect_close(
        client,
        _headers(),
        WS_CLOSE_ROOM_NOT_FOUND,
        path="/ws/rooms/MISSING",
    )


def test_bad_origin_is_rejected(app: FastAPI, client: TestClient) -> None:
    _insert_room(client, app)

    _expect_connect_close(
        client,
        _headers(origin="http://evil.example"),
        WS_CLOSE_POLICY_VIOLATION,
    )


def test_missing_origin_is_rejected(app: FastAPI, client: TestClient) -> None:
    _insert_room(client, app)

    _expect_connect_close(
        client,
        _headers(origin=None),
        WS_CLOSE_POLICY_VIOLATION,
    )


def test_second_connection_same_sid_closes_first_with_4006(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)
    headers = _headers()

    with client.websocket_connect(f"/ws/rooms/{ROOM_CODE}", headers=headers) as first:
        first.send_json({"type": "hello", "payload": {}})
        assert first.receive_json()["type"] == "hello_ok"

        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=headers
        ) as second:
            with pytest.raises(WebSocketDisconnect) as exc_info:
                first.receive_json()
            assert exc_info.value.code == WS_CLOSE_REPLACED

            second.send_json({"type": "hello", "payload": {}})
            assert second.receive_json()["type"] == "hello_ok"


def test_oversized_frame_closes_1009(app: FastAPI, client: TestClient) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers()
    ) as websocket:
        websocket.send_text("x" * (8 * 1024 + 1))
        with pytest.raises(WebSocketDisconnect) as exc_info:
            websocket.receive_json()
        assert exc_info.value.code == WS_CLOSE_MESSAGE_TOO_BIG


def test_malformed_and_unknown_messages_return_errors_and_ten_strikes_close_4007(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers()
    ) as websocket:
        websocket.send_text("{not json")
        malformed = websocket.receive_json()
        assert malformed["type"] == "error"
        assert malformed["payload"]["code"] == "invalid_message"

        for _ in range(8):
            websocket.send_json({"type": "mystery", "payload": {}})
            unknown = websocket.receive_json()
            assert unknown["type"] == "error"
            assert unknown["payload"]["code"] == "unknown_message"

        websocket.send_text("[]")
        tenth = websocket.receive_json()
        assert tenth["type"] == "error"
        assert tenth["payload"]["code"] == "invalid_message"

        with pytest.raises(WebSocketDisconnect) as exc_info:
            websocket.receive_json()
        assert exc_info.value.code == WS_CLOSE_TOO_MANY_STRIKES


def test_known_type_with_invalid_payload_returns_error(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers()
    ) as websocket:
        websocket.send_json({"type": "hello", "payload": {"extra": True}})
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "invalid_message"


def test_handler_exception_returns_error_and_keeps_connection_open(
    app: FastAPI,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _insert_room(client, app)
    calls: list[str] = []

    async def failing_handler(_ctx: HandlerContext, _payload: EmptyPayload) -> None:
        calls.append("called")
        raise RuntimeError("handler exploded")

    monkeypatch.setitem(
        ws_router._HANDLERS,
        "hello",
        cast(Any, failing_handler),
    )

    with (
        caplog.at_level(logging.ERROR),
        client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers()
        ) as websocket,
    ):
        websocket.send_json({"type": "hello", "payload": {}})
        first = websocket.receive_json()
        assert first["type"] == "error"
        assert first["payload"]["code"] == "internal_error"

        websocket.send_json({"type": "pong", "payload": {}})
        websocket.send_json({"type": "hello", "payload": {}})
        second = websocket.receive_json()
        assert second["type"] == "error"
        assert second["payload"]["code"] == "internal_error"

    assert calls == ["called", "called"]
    assert "WebSocket handler failed" in caplog.text


def test_silent_client_is_dropped_after_idle_timeout(settings: Settings) -> None:
    short_settings = settings.model_copy(
        update={
            "ws_ping_interval_seconds": 0.05,
            "ws_idle_timeout_seconds": 0.25,
        }
    )
    short_app = create_app(short_settings)
    with TestClient(short_app) as client:
        _insert_room(client, short_app)
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers()
        ) as websocket:
            first = websocket.receive_json()
            assert first == {"type": "ping", "payload": {}}

            with pytest.raises(WebSocketDisconnect) as exc_info:
                while True:
                    websocket.receive_json()
            assert exc_info.value.code == WS_CLOSE_IDLE_TIMEOUT


def test_answering_pings_keeps_connection_alive(settings: Settings) -> None:
    short_settings = settings.model_copy(
        update={
            "ws_ping_interval_seconds": 0.05,
            "ws_idle_timeout_seconds": 0.25,
        }
    )
    short_app = create_app(short_settings)
    with TestClient(short_app) as client:
        _insert_room(client, short_app)
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers()
        ) as websocket:
            for _ in range(2):
                ping = websocket.receive_json()
                assert ping == {"type": "ping", "payload": {}}
                websocket.send_json({"type": "pong", "payload": {}})

            websocket.send_json({"type": "hello", "payload": {}})
            while True:
                message = websocket.receive_json()
                if message["type"] == "ping":
                    websocket.send_json({"type": "pong", "payload": {}})
                    continue
                assert message["type"] == "hello_ok"
                break


def test_store_dependency_returns_app_scoped_instance(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)
    assert client.portal is not None
    assert client.portal.call(app.state.room_store.list_codes) == [ROOM_CODE]
