import asyncio
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.session import SESSION_COOKIE_NAME, create_session_token
from app.game import canvas as canvas_game
from app.game.models import Room
from app.game.settings import RoomSettings
from app.ws.close_codes import WS_CLOSE_TOO_MANY_STRIKES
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


def _insert_room(client: TestClient, app: FastAPI, *, max_players: int = 8) -> None:
    assert client.portal is not None
    client.portal.call(
        app.state.room_store.create,
        Room(
            code=ROOM_CODE,
            host_sid="sid-1",
            created_at=datetime.now(UTC),
            settings=RoomSettings(max_players=max_players),
        ),
    )


def _get_room(client: TestClient, app: FastAPI) -> Room:
    assert client.portal is not None
    room = client.portal.call(app.state.room_store.get, ROOM_CODE)
    assert room is not None
    return room


def _send(websocket: Any, message_type: str, payload: dict[str, Any]) -> None:
    websocket.send_json({"type": message_type, "payload": payload})


def _receive_snapshot(websocket: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    room_state = websocket.receive_json()
    assert room_state["type"] == "room_state"
    canvas_state = websocket.receive_json()
    assert canvas_state["type"] == "canvas_state"
    return room_state, canvas_state


def _assert_player_joined(message: dict[str, Any], sid: str) -> None:
    assert message["type"] == "player_joined"
    assert message["payload"]["sid"] == sid


@contextmanager
def _connected_players(client: TestClient, count: int) -> Iterator[list[Any]]:
    with ExitStack() as stack:
        sockets: list[Any] = []
        for index in range(count):
            sid = f"sid-{index + 1}"
            socket = stack.enter_context(
                client.websocket_connect(
                    f"/ws/rooms/{ROOM_CODE}",
                    headers=_headers(sid, f"Player {index + 1}"),
                )
            )
            room_state, canvas_state = _receive_snapshot(socket)
            assert room_state["payload"]["you"] == sid
            assert canvas_state["payload"] == {
                "operations": [],
                "active_stroke": None,
            }
            for existing in sockets:
                _assert_player_joined(existing.receive_json(), sid)
            sockets.append(socket)
        yield sockets


def _start_choosing(sockets: list[Any]) -> list[str]:
    _send(sockets[0], "start_game", {})
    for socket in sockets:
        message = socket.receive_json()
        assert message["type"] == "game_started"
    for socket in sockets:
        message = socket.receive_json()
        assert message["type"] == "room_state"
        assert message["payload"]["phase"] == "choosing_word"
    choose = sockets[0].receive_json()
    assert choose["type"] == "choose_word"
    choices = choose["payload"]["choices"]
    assert isinstance(choices, list)
    return choices


def _start_drawing(sockets: list[Any]) -> str:
    choices = _start_choosing(sockets)
    drawer = sockets[0]
    _send(drawer, "pick_word", {"index": 0})
    word = drawer.receive_json()
    assert word == {"type": "your_word", "payload": {"word": choices[0]}}
    for socket in sockets:
        message = socket.receive_json()
        assert message["type"] == "turn_started"
    return str(choices[0])


def _advance_phase(client: TestClient, app: FastAPI) -> None:
    assert client.portal is not None

    async def advance() -> None:
        async with app.state.room_store.lock(ROOM_CODE):
            await app.state.game_service._handle_phase_deadline(ROOM_CODE)

    client.portal.call(advance)


def _set_operations(
    client: TestClient,
    app: FastAPI,
    operations: list[canvas_game.CanvasOperation],
) -> None:
    assert client.portal is not None

    async def mutate() -> None:
        async with app.state.room_store.lock(ROOM_CODE):
            room = await app.state.room_store.get(ROOM_CODE)
            assert room is not None and room.game is not None
            room.game.canvas.operations = operations

    client.portal.call(mutate)


def _expect_to(sockets: list[Any], expected: dict[str, Any]) -> None:
    for socket in sockets:
        assert socket.receive_json() == expected


def _canvas_operations(room: Room) -> list[canvas_game.CanvasOperation]:
    assert room.game is not None
    return room.game.canvas.operations


def test_three_clients_stream_stroke_in_order_and_drawer_gets_no_echo(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 3) as sockets:
        host, second, third = sockets
        _start_drawing(sockets)

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 3,
                "size": 8,
                "point": {"x": 10.5, "y": 20.2, "p": 0.5},
            },
        )
        _expect_to(
            [second, third],
            {
                "type": "canvas_stroke_started",
                "payload": {
                    "kind": "stroke",
                    "ink": 3,
                    "size": 8,
                    "point": {"x": 10.5, "y": 20.2, "p": 0.5},
                },
            },
        )

        _send(
            host,
            "stroke_points",
            {
                "points": [
                    {"x": 11.0, "y": 21.0, "p": None},
                    {"x": 12.0, "y": 22.0},
                ]
            },
        )
        _expect_to(
            [second, third],
            {
                "type": "canvas_stroke_points",
                "payload": {
                    "points": [
                        {"x": 11.0, "y": 21.0, "p": None},
                        {"x": 12.0, "y": 22.0, "p": None},
                    ]
                },
            },
        )

        _send(host, "stroke_end", {})
        _expect_to(
            [second, third],
            {
                "type": "canvas_stroke_ended",
                "payload": {"cancel": False},
            },
        )

        # The drawer receives nothing for its own operations.
        _send(host, "hello", {})
        assert host.receive_json()["type"] == "hello_ok"

        room = _get_room(client, app)
        operations = _canvas_operations(room)
        assert len(operations) == 1
        assert operations[0] == canvas_game.Stroke(
            ink=3,
            size=8,
            points=(
                canvas_game.Point(10.5, 20.2, 0.5),
                canvas_game.Point(11.0, 21.0),
                canvas_game.Point(12.0, 22.0),
            ),
        )


def test_erase_stroke_and_cancel_wire_payloads(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, second = sockets
        _start_drawing(sockets)

        _send(
            host,
            "stroke_start",
            {
                "kind": "erase",
                "size": 24,
                "point": {"x": 50.0, "y": 60.0},
            },
        )
        _expect_to(
            [second],
            {
                "type": "canvas_stroke_started",
                "payload": {
                    "kind": "erase",
                    "ink": None,
                    "size": 24,
                    "point": {"x": 50.0, "y": 60.0, "p": None},
                },
            },
        )
        _send(host, "stroke_points", {"points": [{"x": 51.0, "y": 61.0}]})
        _expect_to(
            [second],
            {
                "type": "canvas_stroke_points",
                "payload": {"points": [{"x": 51.0, "y": 61.0, "p": None}]},
            },
        )
        _send(host, "stroke_end", {"cancel": True})
        _expect_to(
            [second],
            {
                "type": "canvas_stroke_ended",
                "payload": {"cancel": True},
            },
        )

        room = _get_room(client, app)
        assert room.game is not None
        assert room.game.canvas.operations == []
        assert room.game.canvas.active is None
        assert room.game.canvas.total_points == 0


def test_forged_and_invalid_canvas_messages_rejected_without_state_change(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, second = sockets
        _start_drawing(sockets)

        _send(
            second,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 1,
                "size": 8,
                "point": {"x": 1.0, "y": 1.0},
            },
        )
        error = second.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "not_drawer"

        _send(second, "canvas_op", {"op": {"kind": "clear"}})
        error = second.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "not_drawer"

        _send(second, "canvas_undo", {})
        error = second.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "not_drawer"

        _send(
            host,
            "canvas_op",
            {
                "op": {
                    "kind": "stroke",
                    "ink": 1,
                    "size": 8,
                    "points": [{"x": 1.0, "y": 1.0}],
                }
            },
        )
        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "invalid_message"

        _send(
            host,
            "canvas_op",
            {
                "op": {
                    "kind": "shape",
                    "shape": "triangle",
                    "ink": 1,
                    "size": 8,
                    "x1": 0,
                    "y1": 0,
                    "x2": 10,
                    "y2": 10,
                }
            },
        )
        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "invalid_message"

        _send(
            host,
            "canvas_op",
            {
                "op": {
                    "kind": "shape",
                    "shape": "rect",
                    "ink": 1,
                    "size": 8,
                    "x1": 0,
                    "y1": 0,
                    "x2": 801,
                    "y2": 10,
                }
            },
        )
        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "invalid_message"

        _send(host, "stroke_points", {"points": [{"x": 1.0, "y": 1.0}]})
        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "no_active_stroke"

        _send(host, "stroke_end", {})
        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "no_active_stroke"

        _send(host, "hello", {})
        assert host.receive_json()["type"] == "hello_ok"
        _send(second, "hello", {})
        assert second.receive_json()["type"] == "hello_ok"

        room = _get_room(client, app)
        assert room.game is not None
        assert room.game.canvas.operations == []
        assert room.game.canvas.active is None


def test_canvas_intents_outside_drawing_return_wrong_phase(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, _second = sockets
        _start_choosing(sockets)

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 1,
                "size": 8,
                "point": {"x": 1.0, "y": 1.0},
            },
        )
        error = host.receive_json()
        assert error["payload"]["code"] == "wrong_phase"

        _send(host, "canvas_op", {"op": {"kind": "clear"}})
        error = host.receive_json()
        assert error["payload"]["code"] == "wrong_phase"

        _send(host, "canvas_undo", {})
        error = host.receive_json()
        assert error["payload"]["code"] == "wrong_phase"

        room = _get_room(client, app)
        assert room.game is not None
        assert room.game.canvas.operations == []


def test_stroke_points_flood_rate_limits_and_disconnects(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, second = sockets
        _start_drawing(sockets)

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 0,
                "size": 4,
                "point": {"x": 1.0, "y": 1.0},
            },
        )
        assert second.receive_json()["type"] == "canvas_stroke_started"

        # Burst is 60 messages; enough flood to earn 10 strikes even if a few
        # tokens refill while the frames cross the test transport.
        for index in range(200):
            _send(
                host,
                "stroke_points",
                {"points": [{"x": float(index % 800), "y": 1.0}]},
            )

        errors = 0
        with pytest.raises(WebSocketDisconnect) as exc_info:
            while True:
                message = host.receive_json()
                assert message["type"] == "error"
                assert message["payload"]["code"] == "rate_limited"
                errors += 1
        assert errors == 10
        assert exc_info.value.code == WS_CLOSE_TOO_MANY_STRIKES


def test_drawer_ops_sync_and_undo_match_across_clients(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 3) as sockets:
        host, second, third = sockets
        _start_drawing(sockets)

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 1,
                "size": 8,
                "point": {"x": 2.0, "y": 3.0},
            },
        )
        _expect_to(
            [second, third],
            {
                "type": "canvas_stroke_started",
                "payload": {
                    "kind": "stroke",
                    "ink": 1,
                    "size": 8,
                    "point": {"x": 2.0, "y": 3.0, "p": None},
                },
            },
        )
        _send(host, "stroke_points", {"points": [{"x": 4.0, "y": 5.0}]})
        _expect_to(
            [second, third],
            {
                "type": "canvas_stroke_points",
                "payload": {"points": [{"x": 4.0, "y": 5.0, "p": None}]},
            },
        )
        _send(host, "stroke_end", {})
        _expect_to(
            [second, third],
            {"type": "canvas_stroke_ended", "payload": {"cancel": False}},
        )

        fill = {"kind": "fill", "ink": 2, "x": 100.5, "y": 200.5}
        _send(host, "canvas_op", {"op": fill})
        _expect_to(
            [second, third],
            {"type": "canvas_op_applied", "payload": {"op": fill}},
        )

        shape = {
            "kind": "shape",
            "shape": "rect",
            "ink": 4,
            "size": 14,
            "x1": 10.0,
            "y1": 20.0,
            "x2": 300.0,
            "y2": 400.0,
        }
        _send(host, "canvas_op", {"op": shape})
        _expect_to(
            [second, third],
            {"type": "canvas_op_applied", "payload": {"op": shape}},
        )

        clear = {"kind": "clear"}
        _send(host, "canvas_op", {"op": clear})
        _expect_to(
            [second, third],
            {"type": "canvas_op_applied", "payload": {"op": clear}},
        )

        room = _get_room(client, app)
        assert [op.kind for op in _canvas_operations(room)] == [
            "stroke",
            "fill",
            "shape",
            "clear",
        ]

        _send(host, "canvas_undo", {})
        _expect_to(
            [second, third],
            {"type": "canvas_undone", "payload": {}},
        )
        assert [op.kind for op in _canvas_operations(room)] == [
            "stroke",
            "fill",
            "shape",
        ]

        _send(host, "canvas_undo", {})
        _expect_to(
            [second, third],
            {"type": "canvas_undone", "payload": {}},
        )
        assert [op.kind for op in _canvas_operations(room)] == [
            "stroke",
            "fill",
        ]

        # Drawer still gets no echo of any operation or undo.
        _send(host, "hello", {})
        assert host.receive_json()["type"] == "hello_ok"

        # A snapshot request shows the same operations both guessers applied.
        _send(third, "request_canvas", {})
        state = third.receive_json()
        assert state["type"] == "canvas_state"
        assert state["payload"]["active_stroke"] is None
        assert [op["kind"] for op in state["payload"]["operations"]] == [
            "stroke",
            "fill",
        ]
        assert state["payload"]["operations"][1] == fill
        assert state["payload"]["operations"][0]["points"] == [
            {"x": 2.0, "y": 3.0, "p": None},
            {"x": 4.0, "y": 5.0, "p": None},
        ]


def test_undo_empty_is_silent_and_undo_active_is_rejected(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, second = sockets
        _start_drawing(sockets)

        _send(host, "canvas_undo", {})
        _send(host, "hello", {})
        assert host.receive_json()["type"] == "hello_ok"

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 1,
                "size": 8,
                "point": {"x": 1.0, "y": 1.0},
            },
        )
        assert second.receive_json()["type"] == "canvas_stroke_started"

        _send(host, "canvas_undo", {})
        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "stroke_in_progress"

        room = _get_room(client, app)
        assert room.game is not None
        assert room.game.canvas.operations == []
        assert room.game.canvas.active is not None

        _send(second, "hello", {})
        assert second.receive_json()["type"] == "hello_ok"

        _send(host, "stroke_end", {})
        assert second.receive_json()["type"] == "canvas_stroke_ended"
        assert len(_canvas_operations(room)) == 1


def test_canvas_full_errors_reject_new_ops_and_strokes(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, second = sockets
        _start_drawing(sockets)
        _set_operations(client, app, [canvas_game.Clear()] * 300)

        _send(host, "canvas_op", {"op": {"kind": "clear"}})
        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "canvas_full"

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 1,
                "size": 8,
                "point": {"x": 1.0, "y": 1.0},
            },
        )
        error = host.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "canvas_full"

        _send(second, "hello", {})
        assert second.receive_json()["type"] == "hello_ok"
        assert len(_canvas_operations(_get_room(client, app))) == 300


def test_late_join_mid_turn_gets_snapshot_with_active_stroke(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, second = sockets
        _start_drawing(sockets)

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 2,
                "size": 8,
                "point": {"x": 1.0, "y": 2.0},
            },
        )
        assert second.receive_json()["type"] == "canvas_stroke_started"
        _send(host, "stroke_points", {"points": [{"x": 3.0, "y": 4.0}]})
        assert second.receive_json()["type"] == "canvas_stroke_points"
        _send(host, "stroke_end", {})
        assert second.receive_json()["type"] == "canvas_stroke_ended"

        fill = {"kind": "fill", "ink": 6, "x": 200.0, "y": 300.0}
        _send(host, "canvas_op", {"op": fill})
        assert second.receive_json()["type"] == "canvas_op_applied"

        opened = {
            "kind": "stroke",
            "ink": 5,
            "size": 14,
            "point": {"x": 50.0, "y": 60.0},
        }
        _send(host, "stroke_start", opened)
        assert second.receive_json()["type"] == "canvas_stroke_started"
        _send(host, "stroke_points", {"points": [{"x": 51.0, "y": 61.0}]})
        assert second.receive_json()["type"] == "canvas_stroke_points"

        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Late")
        ) as late:
            room_state, canvas_state = _receive_snapshot(late)
            assert room_state["payload"]["phase"] == "drawing"
            assert room_state["payload"]["you"] == "sid-3"
            assert room_state["payload"]["drawer_sid"] == "sid-1"
            assert canvas_state["payload"] == {
                "operations": [
                    {
                        "kind": "stroke",
                        "ink": 2,
                        "size": 8,
                        "points": [
                            {"x": 1.0, "y": 2.0, "p": None},
                            {"x": 3.0, "y": 4.0, "p": None},
                        ],
                    },
                    fill,
                ],
                "active_stroke": {
                    "kind": "stroke",
                    "ink": 5,
                    "size": 14,
                    "points": [
                        {"x": 50.0, "y": 60.0, "p": None},
                        {"x": 51.0, "y": 61.0, "p": None},
                    ],
                },
            }
            for existing in (host, second):
                _assert_player_joined(existing.receive_json(), "sid-3")

            _send(
                host,
                "stroke_points",
                {"points": [{"x": 52.0, "y": 62.0, "p": 0.75}]},
            )
            expected_points = {
                "type": "canvas_stroke_points",
                "payload": {"points": [{"x": 52.0, "y": 62.0, "p": 0.75}]},
            }
            _expect_to([second, late], expected_points)

            _send(host, "stroke_end", {})
            _expect_to(
                [second, late],
                {"type": "canvas_stroke_ended", "payload": {"cancel": False}},
            )

            _send(late, "request_canvas", {})
            full = late.receive_json()
            assert full["type"] == "canvas_state"
            assert full["payload"]["active_stroke"] is None
            assert [op["kind"] for op in full["payload"]["operations"]] == [
                "stroke",
                "fill",
                "stroke",
            ]
            assert len(full["payload"]["operations"][2]["points"]) == 3


def test_join_during_choosing_word_shows_empty_canvas(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, second = sockets
        _start_choosing(sockets)

        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Late")
        ) as late:
            room_state, canvas_state = _receive_snapshot(late)
            assert room_state["payload"]["phase"] == "choosing_word"
            assert room_state["payload"]["you"] == "sid-3"
            assert canvas_state["payload"] == {
                "operations": [],
                "active_stroke": None,
            }
            for existing in (host, second):
                _assert_player_joined(existing.receive_json(), "sid-3")


def test_turn_end_commits_stroke_shows_snapshot_and_next_turn_clears(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, second = sockets
        _start_drawing(sockets)

        fill = {"kind": "fill", "ink": 4, "x": 10.0, "y": 20.0}
        _send(host, "canvas_op", {"op": fill})
        assert second.receive_json()["type"] == "canvas_op_applied"

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 7,
                "size": 24,
                "point": {"x": 5.0, "y": 6.0},
            },
        )
        assert second.receive_json()["type"] == "canvas_stroke_started"
        _send(host, "stroke_points", {"points": [{"x": 7.0, "y": 8.0}]})
        assert second.receive_json()["type"] == "canvas_stroke_points"

        _advance_phase(client, app)

        assert host.receive_json()["type"] == "turn_ended"
        ended_stroke = second.receive_json()
        assert ended_stroke == {
            "type": "canvas_stroke_ended",
            "payload": {"cancel": False},
        }
        assert second.receive_json()["type"] == "turn_ended"
        room = _get_room(client, app)
        assert room.phase == "turn_end"
        assert room.game is not None
        assert room.game.canvas.active is None
        assert [op.kind for op in room.game.canvas.operations] == [
            "fill",
            "stroke",
        ]

        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Late")
        ) as late:
            room_state, canvas_state = _receive_snapshot(late)
            assert room_state["payload"]["phase"] == "turn_end"
            assert room_state["payload"]["you"] == "sid-3"
            scheduled = canvas_state["payload"]
            assert scheduled["active_stroke"] is None
            assert [op["kind"] for op in scheduled["operations"]] == [
                "fill",
                "stroke",
            ]
            assert scheduled["operations"][0] == fill
            for existing in (host, second):
                _assert_player_joined(existing.receive_json(), "sid-3")

            _advance_phase(client, app)

            for socket in (host, second, late):
                message = socket.receive_json()
                assert message["type"] == "room_state"
                assert message["payload"]["phase"] == "choosing_word"
                assert message["payload"]["drawer_sid"] == "sid-2"
            assert second.receive_json()["type"] == "choose_word"

            # New drawer picks a word, starting the next turn with an empty canvas.
            _send(second, "pick_word", {"index": 0})
            assert second.receive_json()["type"] == "your_word"
            for socket in (host, second, late):
                assert socket.receive_json()["type"] == "turn_started"

            for socket in (host, second, late):
                _send(socket, "request_canvas", {})
                snapshot = socket.receive_json()
                assert snapshot["type"] == "canvas_state"
                assert snapshot["payload"] == {
                    "operations": [],
                    "active_stroke": None,
                }


def test_request_canvas_returns_snapshot_and_is_rate_limited(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        host, second = sockets
        _start_drawing(sockets)

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 1,
                "size": 8,
                "point": {"x": 3.0, "y": 4.0},
            },
        )
        assert second.receive_json()["type"] == "canvas_stroke_started"
        _send(host, "stroke_end", {})
        assert second.receive_json()["type"] == "canvas_stroke_ended"

        _send(second, "request_canvas", {})
        state = second.receive_json()
        assert state["type"] == "canvas_state"
        assert len(state["payload"]["operations"]) == 1
        assert state["payload"]["active_stroke"] is None

        _send(second, "request_canvas", {})
        error = second.receive_json()
        assert error["type"] == "error"
        assert error["payload"]["code"] == "rate_limited"

        # The drawer may also request its own snapshot; limits are per connection.
        _send(host, "request_canvas", {})
        state = host.receive_json()
        assert state["type"] == "canvas_state"
        assert len(state["payload"]["operations"]) == 1

        _send(host, "hello", {})
        assert host.receive_json()["type"] == "hello_ok"
        _send(second, "hello", {})
        assert second.receive_json()["type"] == "hello_ok"


def test_large_snapshot_with_300_operations_delivers_quickly(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)

    with _connected_players(client, 2) as sockets:
        _start_drawing(sockets)
        operations: list[canvas_game.CanvasOperation] = []
        for stroke_index in range(300):
            points = tuple(
                canvas_game.Point(
                    x=float((point_index * 13 + stroke_index) % 800),
                    y=float((point_index * 7 + stroke_index) % 600),
                    p=0.5 if point_index % 2 == 0 else None,
                )
                for point_index in range(60)
            )
            operations.append(
                canvas_game.Stroke(
                    ink=stroke_index % 12,
                    size=8,
                    points=points,
                )
            )
        _set_operations(client, app, operations)

        started = time.perf_counter()
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Late")
        ) as late:
            room_state, canvas_state = _receive_snapshot(late)
            elapsed = time.perf_counter() - started
            assert room_state["payload"]["phase"] == "drawing"
            payload = canvas_state["payload"]
            assert payload["active_stroke"] is None
            assert len(payload["operations"]) == 300
            assert (
                sum(len(operation["points"]) for operation in payload["operations"])
                == 18_000
            )
            assert payload["operations"][0]["points"][0] == {
                "x": 0.0,
                "y": 0.0,
                "p": 0.5,
            }
            assert payload["operations"][0]["points"][1] == {
                "x": 13.0,
                "y": 7.0,
                "p": None,
            }

        assert elapsed < 2.0


def test_stalled_socket_does_not_delay_other_clients(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)
    assert client.portal is not None

    with _connected_players(client, 3) as sockets:
        host, stalled_client, healthy = sockets
        _start_drawing(sockets)

        manager = app.state.connection_manager
        connection = manager._connections[ROOM_CODE]["sid-2"]
        gate = client.portal.call(asyncio.Event)
        original_send_text = connection.websocket.send_text

        async def stalled_send_text(data: str) -> None:
            await gate.wait()
            await original_send_text(data)

        websocket: Any = connection.websocket
        websocket.send_text = stalled_send_text
        try:
            _send(
                host,
                "stroke_start",
                {
                    "kind": "stroke",
                    "ink": 1,
                    "size": 8,
                    "point": {"x": 1.0, "y": 2.0},
                },
            )
            started = healthy.receive_json()
            assert started["type"] == "canvas_stroke_started"
            _send(host, "stroke_points", {"points": [{"x": 5.0, "y": 6.0}]})
            points = healthy.receive_json()
            assert points["type"] == "canvas_stroke_points"
            _send(host, "stroke_end", {})
            ended = healthy.receive_json()
            assert ended == {
                "type": "canvas_stroke_ended",
                "payload": {"cancel": False},
            }

            # The stalled writer held the earlier frames back; once released,
            # they arrive in order and the healthy socket was never blocked.
            client.portal.call(gate.set)
            for expected in (started, points, ended):
                assert stalled_client.receive_json() == expected
        finally:
            client.portal.call(gate.set)


def test_twelve_connection_stroke_batch_handling_stays_under_5ms(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app, max_players=12)

    with _connected_players(client, 12) as sockets:
        host, *guessers = sockets
        _start_drawing(sockets)

        _send(
            host,
            "stroke_start",
            {
                "kind": "stroke",
                "ink": 0,
                "size": 8,
                "point": {"x": 0.0, "y": 0.0},
            },
        )
        _expect_to(
            guessers,
            {
                "type": "canvas_stroke_started",
                "payload": {
                    "kind": "stroke",
                    "ink": 0,
                    "size": 8,
                    "point": {"x": 0.0, "y": 0.0, "p": None},
                },
            },
        )

        service: Any = app.state.game_service
        original = service.stroke_points
        durations: list[float] = []

        async def timed_stroke_points(
            room_code: str, actor_sid: str, points: list[canvas_game.Point]
        ) -> None:
            started_at = time.perf_counter()
            try:
                await original(room_code, actor_sid, points)
            finally:
                durations.append(time.perf_counter() - started_at)

        service.stroke_points = timed_stroke_points
        batch_count = 20
        points_per_batch = 50
        try:
            for batch in range(batch_count):
                points = [
                    {
                        "x": float((batch * points_per_batch + index) % 800),
                        "y": float((index * 3) % 600),
                    }
                    for index in range(points_per_batch)
                ]
                _send(host, "stroke_points", {"points": points})

            for guesser in guessers:
                for _ in range(batch_count):
                    message = guesser.receive_json()
                    assert message["type"] == "canvas_stroke_points"
                    assert len(message["payload"]["points"]) == points_per_batch
        finally:
            service.stroke_points = original

        assert len(durations) == batch_count
        average_ms = sum(durations) / len(durations) * 1000
        max_ms = max(durations) * 1000
        assert average_ms < 5.0
        assert max_ms < 5.0

        _send(host, "stroke_end", {})
        _expect_to(
            guessers,
            {"type": "canvas_stroke_ended", "payload": {"cancel": False}},
        )
        room = _get_room(client, app)
        assert room.game is not None
        assert room.game.canvas.total_points == 1 + batch_count * points_per_batch
