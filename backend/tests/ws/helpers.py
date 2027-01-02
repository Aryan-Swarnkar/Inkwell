from typing import Any


def receive_join_snapshot(websocket: Any) -> dict[str, Any]:
    """Consume a join's room_state plus canvas_state; return room_state."""
    room_state = websocket.receive_json()
    assert room_state["type"] == "room_state"
    canvas_state = websocket.receive_json()
    assert canvas_state["type"] == "canvas_state"
    assert canvas_state["payload"] == {"operations": [], "active_stroke": None}
    return room_state


def assert_lobby_room_state(
    message: dict[str, Any],
    *,
    code: str,
    host_sid: str,
    players: list[dict[str, Any]],
    you: str,
    max_players: int = 8,
    settings: dict[str, Any] | None = None,
) -> None:
    assert message["type"] == "room_state"
    payload = dict(message["payload"])
    server_now_ms = payload.pop("server_now_ms")
    assert isinstance(server_now_ms, int) and not isinstance(server_now_ms, bool)
    assert payload == {
        "code": code,
        "host_sid": host_sid,
        "phase": "lobby",
        "max_players": max_players,
        "settings": settings
        or {
            "max_players": max_players,
            "rounds": 3,
            "draw_time": 80,
            "custom_words": [],
            "custom_only": False,
        },
        "players": players,
        "you": you,
        "round": None,
        "total_rounds": None,
        "drawer_sid": None,
        "pattern": None,
        "word": None,
        "choices": None,
        "guessed_sids": [],
        "scores": {player["sid"]: player["score"] for player in players},
        "chat_history": [],
        "ends_at_ms": None,
    }
