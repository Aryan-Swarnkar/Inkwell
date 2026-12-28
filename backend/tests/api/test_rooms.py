from datetime import UTC, datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.game.models import Room
from app.game.rooms import ROOM_CODE_ALPHABET, ROOM_CODE_LENGTH
from app.game.settings import RoomSettings


def _authenticate(client: TestClient) -> None:
    response = client.post("/api/session", json={"nickname": "Pencil Pete"})
    assert response.status_code == 200


def test_create_room_requires_session(client: TestClient) -> None:
    response = client.post("/api/rooms")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_create_room_returns_six_char_code_from_alphabet(
    app: FastAPI, client: TestClient
) -> None:
    _authenticate(client)

    response = client.post("/api/rooms")

    assert response.status_code == 200
    code = response.json()["data"]["code"]
    assert len(code) == ROOM_CODE_LENGTH
    assert set(code) <= set(ROOM_CODE_ALPHABET)
    assert client.portal is not None
    room = client.portal.call(app.state.room_store.get, code)
    assert room is not None
    assert room.code == code
    assert room.settings.max_players == 8
    assert room.phase == "lobby"
    assert room.is_public is False
    assert room.players == {}


def test_get_room_info_resolves_lowercase_code(
    app: FastAPI, client: TestClient
) -> None:
    _authenticate(client)
    code = client.post("/api/rooms").json()["data"]["code"]

    response = client.get(f"/api/rooms/{code.lower()}")

    assert response.status_code == 200
    assert response.json() == {
        "data": {
            "code": code,
            "playerCount": 0,
            "maxPlayers": 8,
        }
    }


def test_get_room_info_returns_live_max_players(
    app: FastAPI, client: TestClient
) -> None:
    _authenticate(client)
    code = client.post("/api/rooms").json()["data"]["code"]
    assert client.portal is not None
    room = client.portal.call(app.state.room_store.get, code)
    assert room is not None
    room.settings = RoomSettings(max_players=4)

    response = client.get(f"/api/rooms/{code}")

    assert response.status_code == 200
    assert response.json()["data"]["maxPlayers"] == 4


def test_get_unknown_room_returns_404(client: TestClient) -> None:
    response = client.get("/api/rooms/MISSING")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "room_not_found", "message": "Room not found."}
    }


def test_create_room_returns_503_when_200_live_rooms_exist(
    app: FastAPI, client: TestClient
) -> None:
    assert client.portal is not None
    now = datetime.now(UTC)
    for index in range(200):
        code = f"R{index:05d}"
        client.portal.call(
            app.state.room_store.create,
            Room(code=code, host_sid=f"sid-{index}", created_at=now),
        )
    _authenticate(client)

    response = client.post("/api/rooms")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "rooms_full"
    codes = client.portal.call(app.state.room_store.list_codes)
    assert len(codes) == 200
