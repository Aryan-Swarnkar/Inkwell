import json
import random
from datetime import UTC, datetime, timedelta

from app.game import chat, engine
from app.game.events import SCOPE_DRAWER
from app.game.hints import build_pattern
from app.game.models import Player, Room
from app.game.words import get_builtin_words, set_builtin_words
from app.schemas.ws import RoomStateMessage
from app.services.game import _to_server_message
from app.services.snapshots import build_room_state

BASE = datetime(2026, 1, 1, tzinfo=UTC)
CODE = "ABC234"
POOL = ["pineapple", "banana", "cherry"]


def _room(*sids: str) -> Room:
    return Room(
        code=CODE,
        host_sid=sids[0],
        created_at=BASE,
        players={
            sid: Player(
                sid=sid,
                nickname=sid.title(),
                joined_at=BASE + timedelta(seconds=index),
            )
            for index, sid in enumerate(sids)
        },
    )


def test_room_state_shows_current_pattern_to_guesser_and_word_to_drawer() -> None:
    previous = get_builtin_words()
    set_builtin_words(POOL)
    try:
        room = _room("p1", "p2")
        rng = random.Random(1)
        engine.start_game(room, BASE, rng)
        assert room.game is not None
        index = room.game.choices.index("pineapple")
        engine.pick_word(room, "p1", index, BASE, rng)
        assert room.game.reveal_order
        engine.reveal_next_hint(room)
        expected_pattern = build_pattern("pineapple", [room.game.reveal_order[0]])

        guesser = build_room_state(room, "p2", BASE)
        drawer = build_room_state(room, "p1", BASE)

        assert guesser.word is None
        assert guesser.pattern == expected_pattern
        assert expected_pattern.count("_") == 8
        assert drawer.word == "pineapple"
        assert drawer.pattern is None

        guesser_json = RoomStateMessage(payload=guesser).model_dump_json()
        drawer_json = RoomStateMessage(payload=drawer).model_dump_json()
        assert "pineapple" not in guesser_json
        assert expected_pattern in guesser_json
        assert "pineapple" in drawer_json
    finally:
        set_builtin_words(previous)


def test_serialized_guesser_traffic_before_turn_end_hides_word() -> None:
    previous = get_builtin_words()
    set_builtin_words(POOL)
    try:
        room = _room("p1", "p2", "p3")
        rng = random.Random(2)
        events = engine.start_game(room, BASE, rng)
        assert room.game is not None
        index = room.game.choices.index("pineapple")
        events.extend(engine.pick_word(room, "p1", index, BASE, rng))
        events.extend(engine.reveal_next_hint(room))
        events.extend(engine.reveal_next_hint(room))
        events.extend(chat.route_message(room, "p2", "PINEAPPLE", BASE))
        assert room.phase == "drawing"
        assert "turn_ended" not in [event.type for event in events]

        guesser_messages: list[str] = []
        for event in events:
            if event.scope == SCOPE_DRAWER or event.type == "room_state":
                continue
            serialized = _to_server_message(event).model_dump_json()
            guesser_messages.append(serialized)

        snapshot = RoomStateMessage(
            payload=build_room_state(room, "p2", BASE)
        ).model_dump_json()
        guesser_messages.append(snapshot)

        assert any('"type":"hint_update"' in message for message in guesser_messages)
        for message in guesser_messages:
            assert "pineapple" not in message.lower()
        hint_payloads = [
            json.loads(message)["payload"]["pattern"]
            for message in guesser_messages
            if '"type":"hint_update"' in message
        ]
        assert len(hint_payloads) == 2
        assert all(pattern.count("_") >= 7 for pattern in hint_payloads)
        assert hint_payloads[0] != hint_payloads[1]
    finally:
        set_builtin_words(previous)


def test_room_state_filters_chat_history_by_private_channel_access() -> None:
    previous = get_builtin_words()
    set_builtin_words(POOL)
    try:
        room = _room("p1", "p2", "p3")
        rng = random.Random(3)
        engine.start_game(room, BASE, rng)
        assert room.game is not None
        index = room.game.choices.index("pineapple")

        chat.route_message(room, "p3", "lobby-ish note", BASE)
        engine.pick_word(room, "p1", index, BASE, rng)
        chat.route_message(room, "p1", "drawer secret", BASE)
        chat.route_message(room, "p2", "pineapple", BASE)
        chat.route_message(room, "p2", "guessed secret", BASE)
        chat.route_message(room, "p3", "public wrong", BASE)

        drawer_state = build_room_state(room, "p1", BASE)
        guessed_state = build_room_state(room, "p2", BASE)
        guesser_state = build_room_state(room, "p3", BASE)

        assert [(m.text, m.channel) for m in drawer_state.chat_history] == [
            ("lobby-ish note", "public"),
            ("drawer secret", "private"),
            ("guessed secret", "private"),
            ("public wrong", "public"),
        ]
        assert [(m.text, m.channel) for m in guessed_state.chat_history] == [
            (m.text, m.channel) for m in drawer_state.chat_history
        ]
        assert [(m.text, m.channel) for m in guesser_state.chat_history] == [
            ("lobby-ish note", "public"),
            ("public wrong", "public"),
        ]
        serialized_guesser = RoomStateMessage(payload=guesser_state).model_dump_json()
        assert "secret" not in serialized_guesser
        assert "pineapple" not in serialized_guesser

        # Once the turn is over nobody is currently allowed in the private
        # channel, so private history drops out of every snapshot.
        chat.route_message(room, "p3", "pineapple", BASE + timedelta(seconds=1))
        assert room.phase == "turn_end"
        ended_state = build_room_state(room, "p2", BASE)
        assert all(m.channel == "public" for m in ended_state.chat_history)
    finally:
        set_builtin_words(previous)
