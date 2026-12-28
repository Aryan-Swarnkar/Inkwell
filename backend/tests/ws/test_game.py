import json
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.session import SESSION_COOKIE_NAME, create_session_token
from app.game import engine
from app.game import hints as game_hints
from app.game.hints import build_pattern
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

            host_choosing = host.receive_json()
            second_choosing = second.receive_json()
            assert host_choosing["type"] == "room_state"
            assert second_choosing["type"] == "room_state"
            host_payload = host_choosing["payload"]
            second_payload = second_choosing["payload"]
            assert host_payload["phase"] == "choosing_word"
            assert host_payload["round"] == 1
            assert host_payload["total_rounds"] == 3
            assert host_payload["drawer_sid"] == "sid-1"
            assert host_payload["guessed_sids"] == []
            assert second_payload["phase"] == "choosing_word"
            assert second_payload["drawer_sid"] == "sid-1"
            assert second_payload["choices"] is None
            assert host_payload["ends_at_ms"] == second_payload["ends_at_ms"]
            choose = host.receive_json()
            assert choose["type"] == "choose_word"
            choices = choose["payload"]["choices"]
            assert isinstance(choices, list) and len(choices) == 3
            assert len(set(choices)) == 3
            assert host_payload["choices"] == choices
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


def test_correct_guess_updates_both_scores_ends_turn_and_hides_word(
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

            _send(
                host,
                "update_settings",
                {
                    "custom_words": ["pineapple", "banana", "cherry"],
                    "custom_only": True,
                },
            )
            settings_message = host.receive_json()
            assert settings_message["type"] == "settings_updated"
            assert second.receive_json()["type"] == "settings_updated"

            _send(host, "start_game", {})
            assert host.receive_json() == {
                "type": "game_started",
                "payload": {"total_rounds": 3},
            }
            assert second.receive_json() == {
                "type": "game_started",
                "payload": {"total_rounds": 3},
            }
            assert host.receive_json()["type"] == "room_state"
            second_choosing = second.receive_json()
            assert second_choosing["type"] == "room_state"
            guesser_traffic: list[dict[str, Any]] = [second_choosing]

            choose = host.receive_json()
            assert choose["type"] == "choose_word"
            choices = choose["payload"]["choices"]
            assert sorted(choices) == ["banana", "cherry", "pineapple"]
            index = choices.index("pineapple")

            _send(host, "pick_word", {"index": index})
            assert host.receive_json() == {
                "type": "your_word",
                "payload": {"word": "pineapple"},
            }
            assert host.receive_json()["type"] == "turn_started"
            guesser_traffic.append(second.receive_json())
            assert guesser_traffic[-1]["type"] == "turn_started"

            _send(second, "guess", {"text": "zzzz"})
            wrong = second.receive_json()
            assert wrong == {
                "type": "guess_result",
                "payload": {"result": "wrong"},
            }
            guesser_traffic.append(wrong)

            _send(second, "guess", {"text": "  PINEAPPLE!  "})
            correct = second.receive_json()
            assert correct == {
                "type": "guess_result",
                "payload": {"result": "correct"},
            }
            guesser_traffic.append(correct)

            host_guessed = host.receive_json()
            assert host_guessed == {
                "type": "player_guessed",
                "payload": {"sid": "sid-2"},
            }
            second_guessed = second.receive_json()
            assert second_guessed == host_guessed
            guesser_traffic.append(second_guessed)

            host_scores = host.receive_json()
            second_scores = second.receive_json()
            assert host_scores == second_scores
            assert host_scores["type"] == "score_update"
            scores = host_scores["payload"]["scores"]
            assert set(scores) == {"sid-1", "sid-2"}
            assert scores["sid-1"] == 80
            assert 100 <= scores["sid-2"] <= 500
            guesser_traffic.append(second_scores)

            host_ended = host.receive_json()
            second_ended = second.receive_json()
            assert host_ended == second_ended
            assert host_ended["type"] == "turn_ended"
            payload = host_ended["payload"]
            assert payload["word"] == "pineapple"
            assert payload["deltas"] == scores
            assert payload["scores"] == scores

            serialized_before_end = json.dumps(guesser_traffic).lower()
            assert "pineapple" not in serialized_before_end
            assert "zzzz" not in serialized_before_end

            room = _get_room(client, app)
            assert room.phase == "turn_end"
            assert room.game is not None
            assert room.game.word == "pineapple"
            assert {sid: player.score for sid, player in room.players.items()} == (
                scores
            )


def test_forged_guesses_are_rejected(app: FastAPI, client: TestClient) -> None:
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
            with client.websocket_connect(
                f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Third")
            ) as third:
                assert third.receive_json()["type"] == "room_state"
                assert host.receive_json()["type"] == "player_joined"
                assert second.receive_json()["type"] == "player_joined"

                _send(host, "start_game", {})
                for socket in (host, second, third):
                    assert socket.receive_json()["type"] == "game_started"
                    choosing = socket.receive_json()
                    assert choosing["type"] == "room_state"
                    assert choosing["payload"]["phase"] == "choosing_word"
                choose = host.receive_json()
                assert choose["type"] == "choose_word"
                word = choose["payload"]["choices"][0]

                _send(second, "guess", {"text": word})
                wrong_phase = second.receive_json()
                assert wrong_phase["type"] == "error"
                assert wrong_phase["payload"]["code"] == "wrong_phase"

                _send(host, "pick_word", {"index": 0})
                assert host.receive_json() == {
                    "type": "your_word",
                    "payload": {"word": word},
                }
                assert host.receive_json()["type"] == "turn_started"
                assert second.receive_json()["type"] == "turn_started"
                assert third.receive_json()["type"] == "turn_started"

                _send(host, "guess", {"text": word})
                drawer_error = host.receive_json()
                assert drawer_error["type"] == "error"
                assert drawer_error["payload"]["code"] == "not_allowed"

                _send(second, "guess", {"text": "x" * 101})
                too_long = second.receive_json()
                assert too_long["type"] == "error"
                assert too_long["payload"]["code"] == "invalid_message"

                _send(second, "guess", {"text": word})
                assert second.receive_json() == {
                    "type": "guess_result",
                    "payload": {"result": "correct"},
                }
                for socket in (host, second, third):
                    assert socket.receive_json()["type"] == "player_guessed"
                    assert socket.receive_json()["type"] == "score_update"
                assert _get_room(client, app).phase == "drawing"

                _send(second, "guess", {"text": word})
                already_guessed = second.receive_json()
                assert already_guessed["type"] == "error"
                assert already_guessed["payload"]["code"] == "not_allowed"


def test_hint_updates_reach_guessers_only_and_late_joiner_gets_pattern(
    app: FastAPI,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(game_hints, "REVEAL_FRACTIONS", (0.002, 0.004, 0.006))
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

            _send(
                host,
                "update_settings",
                {
                    "custom_words": ["pineapple", "banana", "cherry"],
                    "custom_only": True,
                },
            )
            assert host.receive_json()["type"] == "settings_updated"
            assert second.receive_json()["type"] == "settings_updated"

            _send(host, "start_game", {})
            assert host.receive_json()["type"] == "game_started"
            assert second.receive_json()["type"] == "game_started"
            assert host.receive_json()["type"] == "room_state"
            assert second.receive_json()["type"] == "room_state"
            choose = host.receive_json()
            assert choose["type"] == "choose_word"
            index = choose["payload"]["choices"].index("pineapple")

            _send(host, "pick_word", {"index": index})
            assert host.receive_json() == {
                "type": "your_word",
                "payload": {"word": "pineapple"},
            }
            host_turn = host.receive_json()
            second_turn = second.receive_json()
            assert host_turn == second_turn
            assert host_turn["type"] == "turn_started"
            assert host_turn["payload"]["pattern"] == "_________"

            room = _get_room(client, app)
            assert room.game is not None
            assert len(room.game.reveal_order) == 4
            expected_patterns = [
                build_pattern("pineapple", room.game.reveal_order[:count])
                for count in (1, 2, 3)
            ]
            guesser_messages: list[dict[str, Any]] = [second_turn]
            for expected_pattern in expected_patterns:
                hint = second.receive_json()
                assert hint["type"] == "hint_update"
                assert hint["payload"] == {"pattern": expected_pattern}
                guesser_messages.append(hint)
            guesser_bytes = json.dumps(guesser_messages).lower()
            assert "pineapple" not in guesser_bytes

            with client.websocket_connect(
                f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-3", "Late")
            ) as late:
                late_state = late.receive_json()
                assert late_state["type"] == "room_state"
                payload = late_state["payload"]
                assert payload["you"] == "sid-3"
                assert payload["phase"] == "drawing"
                assert payload["word"] is None
                assert payload["pattern"] == expected_patterns[-1]

                # The drawer receives no hint_update events before player_joined.
                host_joined = host.receive_json()
                assert host_joined["type"] == "player_joined"
                assert host_joined["payload"]["sid"] == "sid-3"
                assert second.receive_json()["type"] == "player_joined"


def test_full_game_end_to_end_scores_game_end_lobby_and_settings_lock(
    app: FastAPI,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(engine, "TURN_END_SECONDS", 0.05)
    monkeypatch.setattr(engine, "GAME_END_SECONDS", 0.05)
    _insert_room(client, app)
    cumulative = {"sid-1": 0, "sid-2": 0}
    chosen_words: list[str] = []

    with client.websocket_connect(
        f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-1", "Host")
    ) as host:
        assert host.receive_json()["type"] == "room_state"
        with client.websocket_connect(
            f"/ws/rooms/{ROOM_CODE}", headers=_headers("sid-2", "Second")
        ) as second:
            sockets = {"sid-1": host, "sid-2": second}
            assert second.receive_json()["type"] == "room_state"
            assert host.receive_json()["type"] == "player_joined"

            _send(host, "update_settings", {"rounds": 2})
            host_settings = host.receive_json()
            second_settings = second.receive_json()
            assert host_settings["type"] == "settings_updated"
            assert host_settings["payload"]["rounds"] == 2
            assert second_settings["type"] == "settings_updated"

            _send(host, "start_game", {})
            assert host.receive_json() == {
                "type": "game_started",
                "payload": {"total_rounds": 2},
            }
            assert second.receive_json() == {
                "type": "game_started",
                "payload": {"total_rounds": 2},
            }

            for turn in range(4):
                drawer_sid = "sid-1" if turn % 2 == 0 else "sid-2"
                guesser_sid = "sid-2" if drawer_sid == "sid-1" else "sid-1"
                drawer = sockets[drawer_sid]
                guesser = sockets[guesser_sid]
                expected_round = turn // 2 + 1

                for sid, socket in ((drawer_sid, drawer), (guesser_sid, guesser)):
                    choosing = socket.receive_json()
                    assert choosing["type"] == "room_state"
                    choosing_payload = choosing["payload"]
                    assert choosing_payload["phase"] == "choosing_word"
                    assert choosing_payload["round"] == expected_round
                    assert choosing_payload["total_rounds"] == 2
                    assert choosing_payload["drawer_sid"] == drawer_sid
                    if sid == drawer_sid:
                        assert choosing_payload["choices"] is not None
                    else:
                        assert choosing_payload["choices"] is None

                choose = drawer.receive_json()
                assert choose["type"] == "choose_word"
                word = choose["payload"]["choices"][0]
                chosen_words.append(word)

                _send(drawer, "pick_word", {"index": 0})
                assert drawer.receive_json() == {
                    "type": "your_word",
                    "payload": {"word": word},
                }
                drawer_turn = drawer.receive_json()
                guesser_turn = guesser.receive_json()
                assert drawer_turn == guesser_turn
                assert drawer_turn["type"] == "turn_started"
                turn_payload = drawer_turn["payload"]
                assert turn_payload["round"] == expected_round
                assert turn_payload["total_rounds"] == 2
                assert turn_payload["drawer_sid"] == drawer_sid
                assert turn_payload["pattern"] == build_pattern(word, [])
                assert word not in json.dumps(guesser_turn)

                if turn == 0:
                    _send(host, "update_settings", {"draw_time": 50})
                    locked = host.receive_json()
                    assert locked["type"] == "error"
                    assert locked["payload"]["code"] == "settings_locked"

                _send(guesser, "guess", {"text": word})
                result = guesser.receive_json()
                assert result == {
                    "type": "guess_result",
                    "payload": {"result": "correct"},
                }
                drawer_guessed = drawer.receive_json()
                drawer_scores = drawer.receive_json()
                drawer_ended = drawer.receive_json()
                guesser_guessed = guesser.receive_json()
                guesser_scores = guesser.receive_json()
                guesser_ended = guesser.receive_json()
                assert (
                    drawer_guessed
                    == guesser_guessed
                    == {
                        "type": "player_guessed",
                        "payload": {"sid": guesser_sid},
                    }
                )
                assert drawer_scores == guesser_scores
                assert drawer_ended == guesser_ended
                assert drawer_scores["type"] == "score_update"
                assert drawer_ended["type"] == "turn_ended"
                ended_payload = drawer_ended["payload"]
                assert ended_payload["word"] == word
                deltas = ended_payload["deltas"]
                assert deltas[drawer_sid] == 80
                assert 100 <= deltas[guesser_sid] <= 500
                for sid in cumulative:
                    cumulative[sid] += deltas[sid]
                assert drawer_scores["payload"]["scores"] == cumulative
                assert ended_payload["scores"] == cumulative

            assert len(chosen_words) == 4
            assert len(set(chosen_words)) == 4

            host_ended = host.receive_json()
            second_ended = second.receive_json()
            assert host_ended == second_ended
            assert host_ended["type"] == "game_ended"
            ranking = host_ended["payload"]["ranking"]
            assert {entry["sid"] for entry in ranking} == {"sid-1", "sid-2"}
            assert {entry["sid"]: entry["score"] for entry in ranking} == cumulative
            ordered_scores = [entry["score"] for entry in ranking]
            assert ordered_scores == sorted(ordered_scores, reverse=True)
            for entry in ranking:
                expected_rank = 1 + sum(
                    1 for score in ordered_scores if score > entry["score"]
                )
                assert entry["rank"] == expected_rank

            host_state = host.receive_json()
            second_state = second.receive_json()
            for state, sid in ((host_state, "sid-1"), (second_state, "sid-2")):
                assert state["type"] == "room_state"
                state_payload = state["payload"]
                assert state_payload["you"] == sid
                assert state_payload["phase"] == "lobby"
                assert state_payload["round"] is None
                assert state_payload["total_rounds"] is None
                assert state_payload["drawer_sid"] is None
                assert state_payload["pattern"] is None
                assert state_payload["word"] is None
                assert state_payload["ends_at_ms"] is None
                assert state_payload["scores"] == {"sid-1": 0, "sid-2": 0}
                assert {
                    player["sid"]: player["score"]
                    for player in state_payload["players"]
                } == {"sid-1": 0, "sid-2": 0}
                assert state_payload["settings"]["rounds"] == 2

            room = _get_room(client, app)
            assert room.phase == "lobby"
            assert room.game is None

            _send(host, "update_settings", {"rounds": 4})
            for socket in (host, second):
                updated = socket.receive_json()
                assert updated["type"] == "settings_updated"
                assert updated["payload"]["rounds"] == 4
            assert _get_room(client, app).settings.rounds == 4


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
