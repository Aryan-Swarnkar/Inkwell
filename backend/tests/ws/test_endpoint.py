import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.core.session import SESSION_COOKIE_NAME, SESSION_TTL, create_session_token
from app.game.models import Room
from app.main import create_app
from app.schemas.ws import EmptyPayload, ErrorMessage, ErrorPayload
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
from app.ws.endpoint import room_socket
from app.ws.router import HandlerContext
from tests.conftest import TEST_SESSION_SECRET

ROOM_CODE = "ABCD"
TEST_ORIGIN = "http://localhost:3000"


def _insert_room(client: TestClient, app: FastAPI, code: str = ROOM_CODE) -> None:
    assert client.portal is not None
    room = Room(code=code, host_sid="sid-1", created_at=datetime.now(UTC))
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
        client.websocket_connect(path, headers=headers) as websocket,
        pytest.raises(WebSocketDisconnect) as exc_info,
    ):
        websocket.receive_json()
    assert exc_info.value.code == code


def _expect_handshake_rejection(
    client: TestClient,
    headers: dict[str, str],
    path: str = f"/ws/rooms/{ROOM_CODE}",
) -> None:
    # TestClient surfaces a pre-accept close as WebSocketDisconnect(1008);
    # real ASGI servers turn it into an HTTP handshake rejection.
    with (
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect(path, headers=headers),
    ):
        pass
    assert exc_info.value.code == WS_CLOSE_POLICY_VIOLATION


def test_hello_returns_hello_ok_for_valid_cookie_and_room(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers()
    ) as websocket:
        assert websocket.receive_json()["type"] == "room_state"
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
        assert websocket.receive_json()["type"] == "room_state"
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

    _expect_handshake_rejection(client, _headers(origin="http://evil.example"))


def test_missing_origin_is_rejected(app: FastAPI, client: TestClient) -> None:
    _insert_room(client, app)

    _expect_handshake_rejection(client, _headers(origin=None))


def test_second_connection_same_sid_closes_first_with_4006(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)
    headers = _headers()

    with client.websocket_connect(f"/ws/rooms/{ROOM_CODE}", headers=headers) as first:
        assert first.receive_json()["type"] == "room_state"
        first.send_json({"type": "hello", "payload": {}})
        assert first.receive_json()["type"] == "hello_ok"

        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=headers
        ) as second:
            with pytest.raises(WebSocketDisconnect) as exc_info:
                first.receive_json()
            assert exc_info.value.code == WS_CLOSE_REPLACED

            assert second.receive_json()["type"] == "room_state"
            second.send_json({"type": "hello", "payload": {}})
            assert second.receive_json()["type"] == "hello_ok"


def test_oversized_frame_closes_1009(app: FastAPI, client: TestClient) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers()
    ) as websocket:
        assert websocket.receive_json()["type"] == "room_state"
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
        assert websocket.receive_json()["type"] == "room_state"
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
        assert websocket.receive_json()["type"] == "room_state"
        websocket.send_json({"type": "hello", "payload": {"extra": True}})
        error = websocket.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "invalid_message"


def test_json_safety_limit_failures_return_invalid_message(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers()
    ) as websocket:
        assert websocket.receive_json()["type"] == "room_state"
        for frame in ("9" * 5000, "[" * 3000 + "]" * 3000):
            websocket.send_text(frame)
            error = websocket.receive_json()
            assert error["type"] == "error"
            assert error["payload"]["code"] == "invalid_message"

        websocket.send_json({"type": "hello", "payload": {}})
        assert websocket.receive_json()["type"] == "hello_ok"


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
        assert websocket.receive_json()["type"] == "room_state"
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
            assert websocket.receive_json()["type"] == "room_state"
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
            assert websocket.receive_json()["type"] == "room_state"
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


def test_rejected_room_is_not_registered_in_manager(
    app: FastAPI, client: TestClient
) -> None:
    headers = _headers(sid="rejected-sid")
    _expect_connect_close(
        client,
        headers,
        WS_CLOSE_ROOM_NOT_FOUND,
        path="/ws/rooms/MISSING",
    )

    assert client.portal is not None
    sent = client.portal.call(
        app.state.connection_manager.send_to,
        "rejected-sid",
        ErrorMessage(payload=ErrorPayload(code="test", message="Hello.")),
    )
    assert sent == 0


def test_established_socket_closes_4001_when_session_expires(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)
    token = create_session_token(
        sid="expiring-sid",
        nickname="Pencil Pete",
        account_id=None,
        secret=TEST_SESSION_SECRET,
        now=datetime.now(UTC) - SESSION_TTL + timedelta(seconds=2.5),
    )
    headers = {
        "origin": TEST_ORIGIN,
        "cookie": f"{SESSION_COOKIE_NAME}={token}",
    }

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=headers
    ) as websocket:
        assert websocket.receive_json()["type"] == "room_state"
        websocket.send_json({"type": "hello", "payload": {}})
        assert websocket.receive_json()["type"] == "hello_ok"

        with pytest.raises(WebSocketDisconnect) as exc_info:
            while True:
                websocket.receive_json()
        assert exc_info.value.code == WS_CLOSE_UNAUTHORIZED


@pytest.mark.asyncio
async def test_cancellation_during_manager_connect_cleans_up_registration(
    app: FastAPI,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await app.state.room_store.create(
        Room(code=ROOM_CODE, host_sid="sid-1", created_at=datetime.now(UTC))
    )
    manager = app.state.connection_manager
    started = asyncio.Event()
    original_connect = manager.connect

    async def blocking_connect(room: str, sid: str, websocket: Any) -> None:
        await original_connect(room, sid, websocket)
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(manager, "connect", blocking_connect)
    token = create_session_token(
        sid="sid-1",
        nickname="Pencil Pete",
        account_id=None,
        secret=TEST_SESSION_SECRET,
    )

    class FakeWebSocket:
        def __init__(self) -> None:
            self.app = app
            self.headers = {"origin": TEST_ORIGIN}
            self.cookies = {SESSION_COOKIE_NAME: token}

        async def accept(self) -> None:
            return

    task = asyncio.create_task(room_socket(cast(Any, FakeWebSocket()), ROOM_CODE))
    await started.wait()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert (
        await manager.send_to(
            "sid-1",
            ErrorMessage(payload=ErrorPayload(code="test", message="Hello.")),
        )
        == 0
    )
    room = await app.state.room_store.get(ROOM_CODE)
    assert room is not None
    assert room.players == {}
    await app.state.room_store.close()
