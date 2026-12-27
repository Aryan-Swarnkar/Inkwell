import json
from datetime import UTC, datetime
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.session import SESSION_COOKIE_NAME, create_session_token
from app.game.models import Room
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
        Room(code=ROOM_CODE, host_sid="sid-1", created_at=datetime.now(UTC)),
    )


def _get_room(client: TestClient, app: FastAPI) -> Room:
    assert client.portal is not None
    room = client.portal.call(app.state.room_store.get, ROOM_CODE)
    assert room is not None
    return room


def _send(websocket: Any, message_type: str, payload: dict[str, Any]) -> None:
    websocket.send_json({"type": message_type, "payload": payload})


def test_two_clients_start_game_only_drawer_gets_choose_word_and_word(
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
            assert host.receive_json()["type"] == "player_joined"

            _send(host, "start_game", {})
            assert host.receive_json() == {
                "type": "game_started",
                "payload": {"total_rounds": 3},
            }
            assert second.receive_json() == {
                "type": "game_started",
                "payload": {"total_rounds": 3},
            }

            choose = host.receive_json()
            assert choose["type"] == "choose_word"
            choices = choose["payload"]["choices"]
            assert isinstance(choices, list) and len(choices) == 3
            assert len(set(choices)) == 3
            assert isinstance(choose["payload"]["ends_at_ms"], int)
            assert isinstance(choose["payload"]["server_now_ms"], int)
            assert _get_room(client, app).phase == "choosing_word"

            _send(host, "pick_word", {"index": 2})
            assert host.receive_json() == {
                "type": "your_word",
                "payload": {"word": choices[2]},
            }
            host_turn = host.receive_json()
            second_turn = second.receive_json()

            assert host_turn["type"] == "turn_started"
            assert second_turn == host_turn
            payload = host_turn["payload"]
            assert payload["round"] == 1
            assert payload["total_rounds"] == 3
            assert payload["drawer_sid"] == "sid-1"
            expected_pattern = "".join(
                char if char in " -" else "_" for char in choices[2]
            )
            assert payload["pattern"] == expected_pattern
            assert payload["ends_at_ms"] > payload["server_now_ms"]
            assert choices[2] not in json.dumps(second_turn)
            assert _get_room(client, app).phase == "drawing"


def test_pick_word_errors_for_non_drawer_bad_index_and_wrong_phase(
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
            _send(host, "start_game", {})
            host.receive_json()
            second.receive_json()
            host.receive_json()

            _send(second, "pick_word", {"index": 0})
            non_drawer = second.receive_json()
            assert non_drawer["type"] == "error"
            assert non_drawer["payload"]["code"] == "not_drawer"

            _send(host, "pick_word", {"index": 3})
            invalid = host.receive_json()
            assert invalid["type"] == "error"
            assert invalid["payload"]["code"] == "invalid_choice"

            _send(host, "pick_word", {"index": 0})
            assert host.receive_json()["type"] == "your_word"
            assert host.receive_json()["type"] == "turn_started"
            assert second.receive_json()["type"] == "turn_started"

            _send(host, "pick_word", {"index": 1})
            wrong_phase = host.receive_json()
            assert wrong_phase["type"] == "error"
            assert wrong_phase["payload"]["code"] == "wrong_phase"

            _send(second, "pick_word", {"index": 1})
            non_drawer_after = second.receive_json()
            assert non_drawer_after["type"] == "error"
            assert non_drawer_after["payload"]["code"] == "wrong_phase"


def test_host_leaving_during_game_broadcasts_player_left_host_changed_and_game_ended(
    app: FastAPI, client: TestClient
) -> None:
    _insert_room(client, app)
    host_cm = client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    )
    second_cm = client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
    )
    host = host_cm.__enter__()
    try:
        host.receive_json()
        second = second_cm.__enter__()
        try:
            second.receive_json()
            host.receive_json()
            _send(host, "start_game", {})
            host.receive_json()
            second.receive_json()
            host.receive_json()

            host.close()

            assert second.receive_json() == {
                "type": "player_left",
                "payload": {"sid": "sid-1"},
            }
            assert second.receive_json() == {
                "type": "host_changed",
                "payload": {"host_sid": "sid-2"},
            }
            ended = second.receive_json()
            assert ended == {
                "type": "game_ended",
                "payload": {
                    "ranking": [
                        {
                            "sid": "sid-2",
                            "nickname": "Second",
                            "score": 0,
                            "rank": 1,
                        }
                    ]
                },
            }
            assert _get_room(client, app).phase == "game_end"
        finally:
            second_cm.__exit__(None, None, None)
    finally:
        host_cm.__exit__(None, None, None)


def test_kick_during_game_emits_game_ended_after_kick_ack(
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
            _send(host, "start_game", {})
            host.receive_json()
            second.receive_json()
            host.receive_json()

            _send(host, "kick_player", {"sid": "sid-2"})

            assert host.receive_json() == {
                "type": "player_left",
                "payload": {"sid": "sid-2"},
            }
            assert host.receive_json() == {
                "type": "player_kicked",
                "payload": {"sid": "sid-2"},
            }
            ended = host.receive_json()
            assert ended["type"] == "game_ended"
            assert ended["payload"]["ranking"][0]["sid"] == "sid-1"
            assert _get_room(client, app).phase == "game_end"
